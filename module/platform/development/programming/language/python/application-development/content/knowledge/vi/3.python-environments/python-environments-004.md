# Cài đặt và chạy công cụ bằng đúng trình thông dịch với `python -m`

> **Trọng tâm bài học:** Dùng `python -m` để gắn việc cài phụ thuộc và chạy công cụ với một trình thông dịch đã xác minh, thay vì để từng lệnh trên `PATH` tự chọn môi trường. **Nguyên tắc cốt lõi:** Chọn đúng executable trước, kiểm tra đường dẫn của nó, rồi dùng cùng executable cho cài đặt, kiểm thử và chạy ứng dụng; `-m` không tự chọn Python hay sửa đường dẫn import cho dự án.

## Mục tiêu học tập

- Giải thích điều gì được chọn khi gõ `python`, `pip` hoặc `pytest`.
- Dùng một trình thông dịch xác định để cài và chạy công cụ trong cùng môi trường.
- Phân biệt tên gói cài đặt, tên mô-đun và tên lệnh.
- Tìm nguyên nhân các lỗi như “đã cài rồi nhưng không import được” mà không vội cài lại vào Python hệ thống.

Một ứng dụng Python có thể chạy tốt trên máy người viết nhưng thất bại khi kiểm thử, chạy tác vụ nền hoặc khởi động dịch vụ web. Một nguyên nhân rất thường gặp là **gói được cài vào một môi trường, còn ứng dụng lại chạy bằng trình thông dịch của môi trường khác**.

Bài học này thuộc chương **Môi trường Python**, tập trung vào cách dùng `python -m` để nối liền ba việc: chọn Python, cài phụ thuộc và chạy công cụ. Kỹ năng này áp dụng cho ứng dụng dòng lệnh, bộ kiểm thử và công cụ khởi động dịch vụ trong quá trình xây dựng, đóng gói và phát hành ứng dụng Python.

## 1. Vì sao `pip install` và `python` có thể không đi cùng nhau?

Máy phát triển có thể chứa nhiều bản Python:

```text
Python của hệ điều hành
Python được cài riêng cho người dùng
Python trong .venv của dự án A
Python trong .venv của dự án B
```

Khi gõ một tên lệnh không kèm đường dẫn, shell tìm lệnh theo cơ chế của nó, bao gồm alias, hàm và các thư mục trong biến `PATH`. Vì vậy, hai tên lệnh trông có vẻ liên quan chưa chắc thuộc cùng bản cài đặt.

```sh
pip install pytest
python -m pytest
```

Trong ví dụ trên:

- Shell chọn một chương trình tên `pip` để thực hiện dòng đầu.
- Shell chọn một chương trình tên `python` để thực hiện dòng sau.
- Không có ràng buộc nào trong hai dòng lệnh buộc chúng phải thuộc cùng môi trường.

Giả sử `pip` cài `pytest` vào Python toàn cục, nhưng `python` đang là Python trong `.venv`. Khi đó, `.venv` vẫn có thể báo `No module named pytest`. Việc cài đã thành công, nhưng **thành công ở sai nơi**.

Cách viết có chủ đích hơn là:

```sh
python -m pip install pytest
python -m pytest
```

Ở cả hai dòng, Python đã được chọn trước rồi mới tìm mô-đun cần chạy. Cách này loại bỏ sự chọn nhầm một lệnh `pip` hoặc `pytest` độc lập trên `PATH`, với điều kiện `python` ở hai lần gọi vẫn trỏ đến đúng môi trường.

> `python -m` không tự tìm “Python phù hợp nhất cho dự án”. Nó chạy mô-đun bằng **Python mà bạn đã chọn**. Nếu chọn sai `python`, bạn vẫn cài hoặc chạy trong môi trường sai.

## 2. `-m` thực sự làm gì?

Cú pháp tổng quát:

```text
<python-executable> -m <module_name> [đối số của mô-đun]
```

Có thể đọc theo luồng sau. Việc xác minh là một bước chủ động trước khi cài hoặc chạy công cụ, không phải chức năng tự động của `-m`:

```mermaid
flowchart TD
    A["Chọn executable Python"] --> B["Kiểm tra sys.executable và môi trường đích"]
    B --> C{"Đúng môi trường dự án?"}
    C -->|Không| A
    C -->|Có| D["Gọi executable đó với -m và tên mô-đun"]
    D --> E["Tìm mô-đun qua đường dẫn import"]
    E --> F{"Có mô-đun và điểm vào phù hợp?"}
    F -->|Có| G["Chạy mô-đun và chuyển đối số cho công cụ"]
    F -->|Không| H["Kiểm tra gói đã cài, tên mô-đun và thư mục làm việc"]
    H --> D
```

Ví dụ:

```sh
python -m pip --version
python -m pytest -q
python -m unittest discover
```

- `python` là trình thông dịch được shell phân giải.
- `-m` là tùy chọn của Python.
- `pip`, `pytest`, `unittest` là tên mô-đun hoặc package có thể chạy.
- `--version`, `-q`, `discover` là đối số được xử lý bởi công cụ phía sau.

Các tùy chọn của Python cần đặt trước `-m`. Chẳng hạn, `python -B -m unittest discover` dùng tùy chọn `-B` của Python; không nên mặc định rằng tùy chọn đặt sau tên mô-đun vẫn được Python xử lý.

### 2.1. Mô-đun, package và điểm vào

Một mô-đun có thể là tệp Python. Một package có thể chứa nhiều mô-đun. Khi chạy một package bằng `-m`, Python sử dụng mô-đun `__main__` của package đó, thường là tệp `__main__.py`.

Ví dụ cấu trúc:

```text
project/
└── billing/
    ├── __init__.py
    └── __main__.py
```

Từ thư mục `project`, lệnh sau chạy điểm vào trong `billing/__main__.py`:

```sh
python -m billing
```

Nếu cần chạy một mô-đun bên trong package, dùng tên theo dấu chấm:

```sh
python -m billing.report
```

Lệnh này chỉ hợp lệ khi `billing.report` thực sự tồn tại và có thể được tìm thấy trong môi trường đang dùng.

Không viết tên tệp hoặc đường dẫn thay cho tên mô-đun:

```sh
# Sai khi muốn chạy bằng -m:
python -m billing/report.py

# Đúng về dạng tên mô-đun:
python -m billing.report
```

`python path/to/script.py` vẫn là cách hợp lệ để chạy một tệp. Tuy nhiên, nó không hoàn toàn tương đương với `python -m package.module`: cách thiết lập ngữ cảnh package và đường dẫn import khác nhau. Với mô-đun nằm trong package, `-m` thường là lựa chọn rõ ràng hơn khi mã dùng import tương đối.

### 2.2. Không phải package nào cũng chạy được bằng `-m`

Cài một thư viện không có nghĩa là thư viện đó cung cấp giao diện dòng lệnh. Ví dụ, một package chỉ chứa các hàm để import có thể không có `__main__.py`.

Thông báo dạng sau cho biết package không cung cấp điểm vào mà cách gọi này cần:

```text
No module named some_package.__main__; 'some_package' is a package and cannot be directly executed
```

Đó không nhất thiết là lỗi cài đặt. Hãy kiểm tra cách chạy được tài liệu của công cụ hỗ trợ. Với một lệnh không có giao diện `-m`, có thể gọi trực tiếp executable được cài trong thư mục `bin` hoặc `Scripts` của môi trường đích.

## 3. Chọn và xác minh đúng Python trước

### 3.1. Xem đường dẫn thực thi, không chỉ xem phiên bản

Các lệnh sau giúp kiểm tra môi trường:

```sh
python --version
python -c "import sys; print(sys.executable)"
python -m pip --version
```

`python --version` cho biết phiên bản, nhưng hai môi trường có thể dùng cùng phiên bản. `sys.executable` cho biết đường dẫn trình thông dịch hiện tại, hữu ích hơn khi phân biệt các môi trường.

Kết quả minh họa trên máy kiểu Unix:

```text
Python 3.x.y
/home/dev/billing/.venv/bin/python
pip X.Y from /home/dev/billing/.venv/lib/python3.x/site-packages/pip (python 3.x)
```

Số phiên bản và đường dẫn thực tế sẽ khác. Điều cần kiểm tra là Python có đúng phiên bản dự án yêu cầu không, và `pip` có được nạp từ môi trường bạn định sử dụng không.

Có thể xem thêm hai tiền tố môi trường:

```sh
python -c "import sys; print('prefix:', sys.prefix); print('base:', sys.base_prefix)"
```

Với môi trường tạo bởi `venv`, `sys.prefix` thường chỉ đến môi trường ảo, còn `sys.base_prefix` chỉ đến Python nền dùng để tạo môi trường. Hai giá trị khác nhau là dấu hiệu hữu ích của một `venv` đang được sử dụng. Đây không phải phép nhận diện tổng quát cho mọi công cụ quản lý môi trường.

### 3.2. Dùng đường dẫn tường minh khi cần tính chắc chắn

Không bắt buộc kích hoạt môi trường để dùng Python của môi trường đó.

**Linux/macOS, shell kiểu POSIX:**

```sh
./.venv/bin/python -c "import sys; print(sys.executable)"
./.venv/bin/python -m pip --version
./.venv/bin/python -m pytest
```

**Windows PowerShell:**

```powershell
.\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pytest
```

Nếu đường dẫn executable được đặt trong dấu nháy, PowerShell cần toán tử gọi `&`:

```powershell
& "C:\Work Projects\billing\.venv\Scripts\python.exe" -m pip --version
```

Trong shell POSIX, đường dẫn chứa khoảng trắng được gọi trực tiếp sau khi đặt trong dấu nháy:

```sh
"/home/dev/Work Projects/billing/.venv/bin/python" -m pip --version
```

Kích hoạt môi trường chủ yếu giúp shell ưu tiên các executable của môi trường trên `PATH`. Nó làm lệnh ngắn hơn nhưng không thay đổi nguyên tắc lựa chọn trình thông dịch. Khi thiết lập CI, lịch chạy tác vụ hoặc dịch vụ, đường dẫn tường minh giúp giảm phụ thuộc vào trạng thái của shell tương tác.

### 3.3. IDE và terminal là hai nơi cần kiểm tra riêng

Chọn interpreter trong IDE không bảo đảm một terminal đã mở trước đó cũng chuyển sang interpreter ấy. Ngược lại, kích hoạt `.venv` trong terminal không bảo đảm nút chạy của IDE dùng cùng môi trường.

Khi kết quả khác nhau, chạy đoạn sau bằng cả hai cách:

```python
import sys

print(sys.executable)
print(sys.prefix)
```

So sánh đường dẫn trước khi sửa mã hoặc cài lại thư viện.

## 4. Cài phụ thuộc bằng `python -m pip`

`pip` quản lý các gói cho môi trường Python. Dạng lệnh nên ưu tiên khi cần gắn việc cài đặt với một interpreter là:

```sh
python -m pip install <distribution-name>
```

Ví dụ, sau khi xác minh đúng `python`:

```sh
python -m pip install pytest
python -m pip show pytest
python -m pytest --version
```

Ba dòng có mục đích khác nhau:

1. Cài distribution `pytest` vào môi trường đích.
2. Xem thông tin gói, bao gồm vị trí cài đặt.
3. Chạy công cụ bằng chính interpreter đang chọn.

Khi dự án đã có tệp phụ thuộc được duyệt, dùng tệp đó thay vì cài các gói tùy ý:

```sh
python -m pip install -r requirements.txt
```

Lệnh này chỉ có ý nghĩa khi `requirements.txt` tồn tại tại vị trí được chỉ định. `python -m` giải quyết việc chọn môi trường; nó không tự khóa phiên bản, không chọn phiên bản Python cho dự án và không biến một danh sách phụ thuộc chưa cố định thành môi trường có thể tái tạo hoàn toàn.

### 4.1. Tên cài đặt khác tên import hoặc tên lệnh

Ba tên sau không có quy tắc bắt buộc phải giống nhau:

| Loại tên | Được dùng ở đâu? | Ví dụ |
|---|---|---|
| Distribution | `python -m pip install Pillow` | `Pillow` |
| Mô-đun/package import | `import PIL` | `PIL` |
| Lệnh console | Shell thực thi executable | Do package khai báo |

Vì vậy, không suy ra rằng `python -m <tên-trên-pip>` luôn chạy được. Việc một thư viện được import bằng `PIL` cũng không có nghĩa `python -m PIL` là một giao diện dòng lệnh được hỗ trợ.

### 4.2. Nếu Python báo không có `pip`

Thông báo:

```text
No module named pip
```

nghĩa là interpreter đang dùng không tìm thấy mô-đun `pip`. Trước hết kiểm tra `sys.executable`, vì chọn nhầm Python cũng tạo ra lỗi này.

Nếu đúng là môi trường đích chưa có `pip`, một số bản Python cung cấp mô-đun `ensurepip` để khởi tạo nó:

```sh
python -m ensurepip --upgrade
python -m pip --version
```

Chỉ dùng khi bản phân phối Python hỗ trợ `ensurepip`. Một số bản Python do hệ điều hành cung cấp quản lý phần này bằng công cụ riêng. Khi đó cần làm theo hướng dẫn của bản phân phối hoặc tạo môi trường dự án đúng cách, không dùng một `pip` toàn cục khác chỉ để làm cho lệnh cài “chạy được”.

Không mặc định dùng `sudo pip`, cài bằng quyền quản trị hoặc vượt cơ chế bảo vệ môi trường Python hệ thống. Với phụ thuộc của ứng dụng, hãy ưu tiên môi trường riêng của dự án.

## 5. Chạy công cụ bằng chính môi trường ứng dụng

Một số cách dùng phổ biến:

| Mục đích | Lệnh minh họa | Điều kiện |
|---|---|---|
| Quản lý gói | `python -m pip --version` | Môi trường có `pip` |
| Chạy bộ kiểm thử bên thứ ba | `python -m pytest` | Môi trường đã cài `pytest` |
| Chạy bộ kiểm thử thư viện chuẩn | `python -m unittest discover` | Dự án có kiểm thử tương ứng |
| Phục vụ tệp để thử cục bộ | `python -m http.server 8000 --bind 127.0.0.1` | Chạy trong thư mục chứa tệp muốn chia sẻ |
| Chạy ASGI bằng Uvicorn | `python -m uvicorn webapp:app` | Đã cài Uvicorn, import được `webapp` và có đối tượng ASGI `app` |

Lệnh Uvicorn chỉ minh họa mối liên hệ với môi trường Python. `webapp:app` là tham chiếu đến mô-đun và đối tượng ứng dụng, không phải một chuỗi dùng được cho mọi dự án. Các thư viện truy cập cơ sở dữ liệu hoặc xử lý tác vụ nền cũng phải được cài trong đúng môi trường mà tiến trình ứng dụng sử dụng.

`http.server` phù hợp với thử nghiệm tệp tĩnh cục bộ, không phải máy chủ triển khai ứng dụng web sản xuất. Dùng thư mục chỉ chứa tệp muốn phục vụ, tránh để bí mật trong đó, và giới hạn địa chỉ lắng nghe vào `127.0.0.1` khi chỉ thử trên máy mình. Dừng máy chủ trong terminal bằng `Ctrl+C`.

### Thư mục hiện tại vẫn quan trọng

Với cách chạy `-m` thông thường, thư mục làm việc hiện tại tham gia vào việc tìm mô-đun. Vì vậy:

```sh
python -m billing
```

có thể chạy được từ thư mục dự án nhưng không chạy được từ một thư mục khác nếu package chưa được cài vào môi trường.

Cần phân biệt hai điều kiện:

- **Đúng interpreter:** tiến trình có các thư viện cần thiết.
- **Đúng cách tìm mã ứng dụng:** package được cài hoặc có mặt trong đường dẫn import thích hợp.

`python -m` không tự cài mã nguồn, không tự chuyển về thư mục dự án và không sửa cấu trúc package. Khi đóng gói ứng dụng, cần kiểm tra cách cài và chạy package độc lập với việc tình cờ đứng trong thư mục mã nguồn.

Ngoài ra, tránh đặt các tệp cục bộ tên `pip.py`, `pytest.py` hoặc trùng tên thư viện. Chúng có thể che khuất mô-đun cần dùng trong quá trình import. Không chạy công cụ từ một thư mục mã không tin cậy chỉ vì lệnh trông quen thuộc.

## 6. Ví dụ hoàn chỉnh: một ứng dụng dòng lệnh và bộ kiểm thử

Ví dụ dưới đây dùng thư mục `billing-demo` làm thư mục làm việc. Nhóm phát triển cần một CLI tính tiền cho mặt hàng có đơn giá **25.000 đồng**, số lượng **3**, cùng kiểm thử từ chối số lượng âm. Đầu ra cần có là dòng `Tổng tiền: 75000 đồng` và hai kiểm thử đạt trong cùng `.venv`. Không cần cài các thư viện vào Python hệ thống và không cần kích hoạt môi trường.

### 6.1. Tạo môi trường và cài công cụ

Chọn **một** nhóm lệnh tương ứng với hệ điều hành. Trước khi tạo môi trường, kiểm tra phiên bản và đường dẫn của Python nền. Ví dụ giả định `python3` hoặc `py -3` có sẵn và chọn được phiên bản đáp ứng yêu cầu của dự án.

**Linux/macOS:**

```sh
mkdir billing-demo
cd billing-demo
python3 --version
python3 -c "import sys; print(sys.executable)"
python3 -m venv .venv
./.venv/bin/python -m pip install pytest
./.venv/bin/python -m pip --version
```

**Windows PowerShell:**

```powershell
mkdir billing-demo
cd billing-demo
py -3 --version
py -3 -c "import sys; print(sys.executable)"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pip --version
```

Nếu máy không có Python launcher `py`, thay phần `py -3` bằng executable Python đã được xác minh. Không giả định mọi máy Windows đều có launcher này. Nếu dự án yêu cầu một phiên bản cụ thể, chọn đúng phiên bản trước khi tạo `.venv`, thay vì chỉ chọn bất kỳ Python 3 nào.

Cài `pytest` ở đây phục vụ bài thực hành. Trong dự án thật, phiên bản công cụ kiểm thử cần đi theo quy ước quản lý phụ thuộc của dự án.

### 6.2. Tạo mã nguồn

Tạo cấu trúc:

```text
billing-demo/
├── .venv/
├── billing/
│   ├── __init__.py
│   ├── __main__.py
│   └── prices.py
└── tests/
    └── test_prices.py
```

Để trống `billing/__init__.py`.

Nội dung `billing/prices.py`:

```python
def total_amount(unit_price: int, quantity: int) -> int:
    if unit_price < 0 or quantity < 0:
        raise ValueError("Giá và số lượng không được âm")
    return unit_price * quantity
```

Giá được biểu diễn bằng số nguyên đồng trong ví dụ đơn giản này. Không dùng số thực để mô phỏng thêm nghiệp vụ tiền tệ ngoài phạm vi bài.

Nội dung `billing/__main__.py`:

```python
from .prices import total_amount


def main() -> None:
    amount = total_amount(unit_price=25_000, quantity=3)
    print(f"Tổng tiền: {amount} đồng")


if __name__ == "__main__":
    main()
```

Nội dung `tests/test_prices.py`:

```python
import pytest

from billing.prices import total_amount


def test_total_amount() -> None:
    assert total_amount(25_000, 3) == 75_000


def test_negative_quantity_is_rejected() -> None:
    with pytest.raises(ValueError):
        total_amount(25_000, -1)
```

### 6.3. Chạy ứng dụng và kiểm thử

Từ thư mục `billing-demo`, dùng Python của `.venv`.

**Linux/macOS:**

```sh
./.venv/bin/python -m billing
./.venv/bin/python -m pytest -q
```

**Windows PowerShell:**

```powershell
.\.venv\Scripts\python.exe -m billing
.\.venv\Scripts\python.exe -m pytest -q
```

Ứng dụng dự kiến in:

```text
Tổng tiền: 75000 đồng
```

Bộ kiểm thử dự kiến báo hai kiểm thử thành công; thời gian và định dạng chi tiết có thể khác theo phiên bản công cụ.

Luồng này giữ một quy tắc nhất quán:

```text
Python tạo môi trường
        ↓
Python bên trong .venv cài pytest
        ↓
Python bên trong .venv chạy billing
        ↓
Python bên trong .venv chạy pytest
```

Việc chạy `billing` từ thư mục gốc giúp Python tìm package trong mã nguồn. Ví dụ chưa xây dựng wheel, chưa cài package `billing` và chưa chứng minh cách chạy sau khi triển khai. Đó là công việc tiếp theo của quy trình đóng gói, không phải điều `-m` tự thực hiện.

Không thay lệnh ứng dụng bằng `python billing/__main__.py` một cách máy móc. Tệp ví dụ dùng import tương đối `from .prices import total_amount`, vốn cần ngữ cảnh package mà `python -m billing` thiết lập.

### 6.4. Phân tích thiết kế và trường hợp biên

1. **Một executable xuyên suốt:** `.venv/bin/python` hoặc `.venv\Scripts\python.exe` được dùng cho cả `pip`, CLI và kiểm thử. Nhờ vậy việc cài thành công vào Python toàn cục không bị nhầm với việc `.venv` đã đủ phụ thuộc.
2. **Tách nghiệp vụ khỏi điểm vào:** `prices.py` chứa hàm tính tiền, còn `__main__.py` chỉ gọi hàm và trình bày kết quả. Kiểm thử có thể import hàm mà không vô tình in dòng tiền của CLI.
3. **Giữ ngữ cảnh package:** `python -m billing` cho phép `__main__.py` dùng import tương đối. Dùng thư mục gốc dự án làm nơi chạy giải thích được vì sao mã chưa cài thành package vẫn được tìm thấy.
4. **Biểu diễn dữ liệu có giới hạn rõ:** hàm nhận số nguyên và tính tiền bằng đồng nguyên, không thêm sai số số thực. Ví dụ không tự kiểm tra kiểu dữ liệu đầu vào; nếu mở rộng thành CLI nhận đối số, cần phân tích và xác thực chúng trước khi gọi hàm.

**Nhánh ngoại lệ:** với đầu vào `(25_000, -1)`, hàm phát sinh `ValueError` thay vì cho một tổng tiền âm. Kiểm thử `pytest.raises(ValueError)` xác nhận chính hành vi từ chối đó, nên kiểm thử đạt không có nghĩa dữ liệu âm đã được chấp nhận. Với số lượng `0`, kết quả hợp lệ là `0`; tương tự, đơn giá âm bị từ chối bởi cùng điều kiện. CLI mẫu dùng dữ liệu cố định hợp lệ nên chưa cần bắt lỗi để trả thông báo cho người nhập.

## 7. Chẩn đoán lỗi theo bằng chứng

Hãy làm theo thứ tự: **xác định interpreter → xác định vị trí gói → kiểm tra tên mô-đun và thư mục làm việc**.

### 7.1. “Đã cài rồi” nhưng `No module named pytest`

Chạy bằng chính executable mà bạn định dùng cho kiểm thử:

```sh
python -c "import sys; print(sys.executable)"
python -m pip --version
python -m pip show pytest
```

Nếu `pip show` không thấy gói trong môi trường này, việc cài trước đó có thể đã diễn ra ở nơi khác. Cài bằng đúng executable, rồi chạy cũng bằng executable đó:

```sh
python -m pip install pytest
python -m pytest
```

Trong các lệnh chẩn đoán này, thay `python` bằng đường dẫn `.venv` nếu tên ngắn chưa được xác minh.

### 7.2. Lệnh `pytest` không tìm thấy nhưng `python -m pytest` chạy được

Đây có thể là vấn đề tìm executable của shell, không phải package bị thiếu. Không cần sửa `PATH` chỉ để chạy bài kiểm thử nếu `python -m pytest` với đúng Python đã đáp ứng nhu cầu.

Nếu cần dùng lệnh console, kiểm tra executable của nó trong thư mục `bin` hoặc `Scripts` của môi trường. Đừng chọn một bản `pytest` toàn cục khác chỉ vì nó có sẵn trên `PATH`.

### 7.3. `python -m billing` không tìm thấy ứng dụng

Kiểm tra:

- Bạn có đang ở thư mục chứa thư mục `billing` không?
- Tên package và tên trong lệnh có trùng nhau không?
- Package đã được cài vào môi trường chưa, nếu đang chạy bên ngoài cây mã nguồn?
- Bạn có đang dùng Python khác với môi trường dự án không?

Không sửa bằng cách chép ngẫu nhiên mã vào `site-packages` hoặc thêm hàng loạt đường dẫn vào `PYTHONPATH`. Trước hết xác định dự án dự định chạy từ mã nguồn hay từ package đã cài.

### 7.4. Terminal chạy được, tác vụ tự động lại thất bại

Tác vụ tự động có thể có `PATH`, thư mục làm việc và tài khoản chạy khác terminal của bạn. Xác định rõ trong cấu hình tác vụ:

- Đường dẫn interpreter của môi trường ứng dụng.
- Thư mục làm việc hoặc package đã cài để có thể import ứng dụng.
- Các phụ thuộc và biến cấu hình mà tiến trình cần.

Chỉ dùng `python -m billing` trong một lịch chạy mà không xác định `python` là gì chưa đủ để bảo đảm đúng môi trường.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `pip install pytest` báo thành công nhưng Python dự án không chạy được `pytest` | Lệnh `pip` và `python` được shell chọn độc lập; gói có thể nằm ở Python toàn cục | Xem `sys.executable`, rồi dùng executable dự án cho cả `-m pip show pytest`, `-m pip install pytest` và `-m pytest` |
| Gọi `python -m billing/report.py` | `-m` nhận tên mô-đun, không nhận đường dẫn tệp; Python không tìm được tên yêu cầu | Dùng `python -m billing.report` từ nơi tìm được package; với package mẫu có `__main__.py`, dùng `python -m billing` |
| Cứ cài lại một thư viện vì báo thiếu `some_package.__main__` | Import được thư viện không có nghĩa nó có điểm vào CLI; cài lại không tạo ra `__main__.py` | Tra giao diện chính thức của thư viện; nếu chỉ dùng để import thì gọi API từ mã, nếu chỉ có console script thì gọi executable của script trong môi trường đích |
| Đúng `.venv` nhưng chạy `python -m billing` từ thư mục khác lại không tìm thấy `billing` | Package chưa được cài; thư mục hiện tại không còn chứa mã nguồn cần import | Chạy từ thư mục gốc dự án trong ví dụ này; khi triển khai, dùng quy trình đóng gói và cài package được dự án quy định, không chép tay vào `site-packages` |
| Trong dự án có `pytest.py`, công cụ chạy sai mã hoặc lỗi import vòng | Tệp cục bộ che khuất package thật trong đường dẫn import; thậm chí mã ngoài ý muốn có thể được chạy | Đổi tên tệp gây trùng, kiểm tra lại vị trí mô-đun bằng `python -c "import pytest; print(pytest.__file__)"` với đúng interpreter và từ thư mục tin cậy |
| IDE chạy được nhưng terminal hoặc lịch chạy tự động thất bại | Chúng có thể dùng interpreter, `PATH` và thư mục làm việc khác nhau; tên `python` không đủ mô tả cấu hình | In `sys.executable` ở từng nơi; đặt executable tuyệt đối và thư mục làm việc rõ ràng cho tác vụ, rồi chạy lại kiểm thử bằng cấu hình đó |
| Thiếu `pip` nên đổi sang `sudo pip install` hoặc một `pip` toàn cục | Cách chữa này không bổ sung `pip` cho interpreter đang chọn và có thể làm hỏng môi trường hệ thống | Xác minh đúng Python trước; dùng `python -m ensurepip --upgrade` chỉ khi bản phân phối hỗ trợ, nếu không thì làm theo hướng dẫn bản phân phối hoặc tạo lại môi trường dự án |

## Bài thực hành

Các đường dẫn dưới đây là dữ kiện tình huống để viết lệnh; không yêu cầu chúng tồn tại trên máy người học. Với máy khác, thay bằng đường dẫn môi trường thật sau khi xác minh. Mỗi bài độc lập và cần nêu cả lệnh lẫn kết luận dựa trên bằng chứng.

### Bài 1. Cài nhầm nơi

Bạn có hai interpreter:

```text
/usr/bin/python3
/home/dev/billing/.venv/bin/python
```

Lệnh `pip install pytest` báo thành công, nhưng lệnh sau báo `No module named pytest`:

```sh
/home/dev/billing/.venv/bin/python -m pytest
```

Đầu ra cần nộp là các lệnh để:

1. Xem vị trí `pip` mà Python trong `.venv` sử dụng.
2. Kiểm tra `pytest` có được cài trong môi trường đó không.
3. Cài và chạy `pytest` trong đúng môi trường nếu gói đang thiếu.

### Bài 2. Chạy sai kiểu

Trong `/home/dev/billing-demo`, package `billing` có `__main__.py` dùng import tương đối `from .prices import total_amount`. Python dự án là `/home/dev/billing-demo/.venv/bin/python`. Một đồng nghiệp chạy tệp đó trực tiếp và gặp lỗi import.

Đầu ra cần nộp: giải thích vì sao tên tệp `billing/__main__.py` không phải cách viết thay thế tương đương cho tên package sau `-m`, rồi viết lệnh chọn đúng thư mục và executable để chạy package.

### Bài 3. Có import nhưng không có CLI

Thư viện giả định `sample_rules` đã được cài vào `.venv`; `import sample_rules` thành công và `sample_rules.__file__` trỏ vào `.venv`. Lệnh `python -m sample_rules` bằng cùng interpreter báo thiếu `sample_rules.__main__`. Tài liệu của thư viện chỉ mô tả API để import, không công bố CLI.

Đầu ra cần nộp: quyết định có cài lại thư viện hay không, hai bằng chứng phân biệt lỗi môi trường với thiếu điểm vào, và cách sử dụng thư viện phù hợp với dữ kiện này. Không tự tạo một tên lệnh console chưa được tài liệu xác nhận.

### Bài 4. Thiết kế lệnh cho tác vụ tự động

Máy Linux có package `/srv/monthly-report/report_job` với `__main__.py` và thư mục `/srv/monthly-report/tests`. Package chưa được cài vào môi trường. Interpreter đích là `/srv/monthly-report/.venv/bin/python`, đã có `pip` và `pytest`. Lịch chạy bắt đầu ở `/tmp`, còn tên ngắn `python` trỏ đến `/usr/bin/python3`.

Đầu ra cần nộp: một chuỗi lệnh shell đặt đúng thư mục, in executable, xem vị trí `pip`, chạy kiểm thử rồi chỉ chạy `report_job` khi kiểm thử đạt. Nêu hành vi mong muốn nếu kiểm thử thất bại và vì sao chỉ viết `python -m report_job` là chưa đủ. Không thay đổi `PATH` toàn hệ thống hay chép mã vào thư mục Python hệ thống.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Dùng cùng một executable trong mọi bước:

```sh
/home/dev/billing/.venv/bin/python -m pip --version
/home/dev/billing/.venv/bin/python -m pip show pytest
/home/dev/billing/.venv/bin/python -m pip install pytest
/home/dev/billing/.venv/bin/python -m pytest
```

Dòng cài chỉ cần khi gói đang thiếu và việc cài phù hợp với quy định phụ thuộc của dự án; dòng chạy kiểm thử xác nhận công cụ đã dùng được trong môi trường đích. Nếu môi trường thiếu chính `pip`, xử lý việc đó trước thay vì đổi sang `pip` toàn cục.

**Bài 2.** Chọn thư mục và Python tường minh:

```sh
cd /home/dev/billing-demo && /home/dev/billing-demo/.venv/bin/python -m billing
```

`-m` nhận tên mô-đun/package và thiết lập ngữ cảnh package cho import tương đối. Chạy tệp `billing/__main__.py` trực tiếp không thiết lập cùng ngữ cảnh đó; thêm đuôi `.py` hoặc dấu `/` sau `-m` cũng không biến tên đường dẫn thành tên mô-đun.

**Bài 3.** Không cài lại chỉ vì lỗi này. Hai bằng chứng là import thành công bằng chính interpreter đích và vị trí `sample_rules.__file__` nằm trong `.venv`: package đã tìm được trong môi trường mong muốn. Thông báo thiếu `sample_rules.__main__` cùng tài liệu chỉ mô tả API cho thấy package không cung cấp điểm vào `-m`. Viết mã import và gọi API đã công bố, không đoán tên CLI hoặc thêm `__main__.py` vào gói bên thứ ba.

**Bài 4.** Một cấu hình lệnh cho shell POSIX:

```sh
cd /srv/monthly-report &&
/srv/monthly-report/.venv/bin/python -c "import sys; print(sys.executable)" &&
/srv/monthly-report/.venv/bin/python -m pip --version &&
/srv/monthly-report/.venv/bin/python -m pytest -q &&
/srv/monthly-report/.venv/bin/python -m report_job
```

`cd` giúp tìm package chưa cài và thư mục kiểm thử, còn executable tuyệt đối loại bỏ sự phụ thuộc vào tên `python` của lịch chạy. Toán tử `&&` chỉ chạy bước tiếp theo nếu bước trước có mã thoát `0`; kiểm thử thất bại sẽ chặn việc chạy tác vụ. Khi đưa vào hệ thống lập lịch, lưu các dòng trên trong cấu hình shell thích hợp và thu thập đầu ra cùng mã thoát. `python -m report_job` đơn lẻ vẫn chọn sai Python và đứng sai thư mục theo dữ kiện đề bài.

</details>

## Câu hỏi tự kiểm tra

1. `python -m pip` loại bỏ sự lựa chọn độc lập nào của shell, và còn sự lựa chọn nào bạn phải tự xác minh?
2. Vì sao hai kết quả `python --version` giống nhau chưa chứng minh hai tiến trình dùng cùng môi trường?
3. Một distribution có tên `Pillow` được import bằng `PIL`. Có thể suy ra `python -m Pillow` hoặc `python -m PIL` là CLI hợp lệ không? Vì sao?
4. Có bắt buộc kích hoạt `.venv` trước khi dùng executable bên trong nó không? Kích hoạt chủ yếu thay đổi điều gì?
5. Đúng hay sai: dùng `python -m pip install -r requirements.txt` tự bảo đảm mọi máy tái tạo cùng môi trường, bất kể nội dung tệp và phiên bản Python?
6. Vì sao một tệp `pytest.py` trong thư mục làm việc có thể gây lỗi ngay cả khi đã chọn đúng `.venv`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Shell không còn phải chọn thêm một executable `pip` độc lập trên `PATH`; Python được gọi sẽ tìm mô-đun `pip`. Bạn vẫn phải xác minh executable `python` đã chọn đúng môi trường, vì `-m` không biết dự án cần Python nào.
2. Nhiều môi trường có thể được tạo từ cùng phiên bản Python nhưng có thư viện riêng. So sánh `sys.executable` và vị trí gói bằng `python -m pip --version` cho biết nơi thực thi và nơi nạp công cụ rõ hơn số phiên bản.
3. Không. Distribution, tên import và tên lệnh là ba giao diện khác nhau. Chỉ dùng `-m` khi tài liệu xác nhận một mô-đun/package có điểm vào phù hợp, không suy tên chạy từ tên cài đặt.
4. Không bắt buộc; gọi đường dẫn `.venv/bin/python` hoặc `.venv\Scripts\python.exe` là đủ để chọn Python đó. Kích hoạt chủ yếu sửa môi trường shell, đặc biệt là `PATH`, để tên lệnh ngắn ưu tiên executable của `.venv`.
5. Sai. Lệnh gắn việc cài với interpreter đã chọn nhưng không tự khóa phiên bản Python hay toàn bộ phụ thuộc. Khả năng tái tạo còn phụ thuộc nội dung tệp, ràng buộc phiên bản và quy trình quản lý môi trường của dự án.
6. Khi chạy `-m` thông thường, thư mục làm việc tham gia đường dẫn import; tên cục bộ có thể che package thật. Đổi tên tệp gây trùng và kiểm tra `pytest.__file__` từ thư mục tin cậy để xác nhận công cụ được nạp từ nơi dự định.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi nhận phiên bản Python và `sys.executable` thực tế, đối chiếu với phiên bản và môi trường dự án yêu cầu.
- [ ] Xác minh `python -m pip --version` nạp `pip` từ môi trường đích trước khi cài phụ thuộc.
- [ ] Dùng cùng executable đã xác minh cho cài đặt, kiểm thử và chạy ứng dụng; không để một `pip` hoặc `pytest` toàn cục xen vào.
- [ ] Dùng đúng tên mô-đun/package sau `-m`, không dùng đường dẫn tệp hoặc suy tên mô-đun từ tên distribution.
- [ ] Kiểm tra công cụ có hỗ trợ `-m`; với package chạy trực tiếp, xác nhận có điểm vào `__main__` phù hợp.
- [ ] Đặt rõ thư mục làm việc khi chạy từ mã nguồn; nếu chạy ở nơi khác, xác minh package đã được cài theo quy trình dự án.
- [ ] Rà các tệp trùng tên `pip.py`, `pytest.py` và tên thư viện; xác minh vị trí mô-đun khi có dấu hiệu che khuất.
- [ ] Kiểm thử luồng bình thường và ít nhất một nhánh biên của ứng dụng mẫu, như số lượng âm phải phát sinh `ValueError`.
- [ ] Với CI hoặc lịch chạy, kiểm tra executable tuyệt đối, thư mục làm việc và mã thoát; không chạy bước ứng dụng sau khi kiểm thử thất bại.
- [ ] Không dùng quyền quản trị hay bỏ bảo vệ Python hệ thống để sửa lỗi chọn sai môi trường; nếu thiếu `pip`, kiểm tra cơ chế được bản phân phối hỗ trợ.

## Kết luận

`python -m` là cách để nói rõ: **hãy dùng trình thông dịch này để chạy mô-đun kia**. Nó đặc biệt hữu ích khi cài phụ thuộc, chạy kiểm thử và khởi động công cụ phục vụ ứng dụng trong một môi trường xác định.

Thói quen cốt lõi là chọn đúng executable trước, kiểm tra bằng `sys.executable`, rồi dùng cùng executable cho các lệnh `-m pip`, công cụ kiểm thử và ứng dụng. Khi môi trường phải chạy ổn định ngoài terminal cá nhân, ghi rõ cả interpreter lẫn cách tìm mã ứng dụng, thay vì dựa vào việc “máy mình đang kích hoạt sẵn”.

## Tài liệu tham khảo

- [Python Documentation — Command line and environment](https://docs.python.org/3/using/cmdline.html): tra tùy chọn `-m`, cách tìm mô-đun và cách chuyển đối số cho mã được thực thi.
- [Python Documentation — venv](https://docs.python.org/3/library/venv.html): tra cách tạo, dùng môi trường ảo, vai trò kích hoạt và quan hệ giữa `sys.prefix` với `sys.base_prefix`.
- [pip Documentation — User Guide](https://pip.pypa.io/en/stable/user_guide/): tra cách chạy `pip` bằng interpreter đã chọn, cài từ tệp requirements và xem thông tin gói.
- [pytest Documentation — How to invoke pytest](https://docs.pytest.org/en/stable/how-to/usage.html): tra các cách gọi bộ kiểm thử, gồm `python -m pytest`, và khác biệt liên quan đến đường dẫn tìm mô-đun.
