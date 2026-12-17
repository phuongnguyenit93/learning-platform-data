# Tạo ứng dụng zip bằng zipapp và hiểu điều kiện chạy

> **Trọng tâm bài học:** thiết kế ứng dụng `.pyz` có điểm vào ở gốc, đủ mã và tài nguyên, đồng thời xác định chính xác điều kiện của máy nhận. **Nguyên tắc cốt lõi:** zipapp gom thành phần ứng dụng chứ không cung cấp trình thông dịch hay tự giải quyết phụ thuộc; phải đối chiếu cấu trúc và hợp đồng môi trường cùng với kết quả nghiệp vụ dự kiến.

## Mục tiêu học tập

Trong chương **Phân phối ứng dụng** của module `PYTHON_APPLICATION_DEVELOPMENT`, bài này xét một cách chuyển ứng dụng Python nhiều tệp thành một tệp ứng dụng `.pyz`. Trọng tâm không phải làm tệp nhỏ nhất, mà là trả lời đúng hai câu hỏi: **điểm bắt đầu nằm ở đâu** và **máy nhận cần có gì**.

Sau bài học, bạn có thể:

- Đọc cấu trúc thư mục nguồn và xác định cấu trúc tương ứng bên trong ứng dụng zip.
- Phân biệt `python -m zipapp` với việc gọi Python để chạy một tệp `.pyz`.
- Chọn giữa `__main__.py` tự viết và điểm vào do tùy chọn `--main` sinh ra.
- Giải thích vai trò của trình thông dịch, phụ thuộc, tài nguyên và giới hạn của module native.
- Tính kết quả dự kiến của một CLI báo cáo hóa đơn từ dữ liệu giả lập.

**Kiến thức cần có:** hàm, package, `import`, JSON và tham số dòng lệnh cơ bản. Ví dụ được thiết kế theo tài liệu **CPython 3.13**, không tuyên bố đã kiểm thử trên các phiên bản hay hệ điều hành khác.

**Hình thức học:** toàn bộ cây thư mục, mã và lệnh dưới đây là tài liệu mô phỏng để đọc và đối chiếu. Không có bước thực thi mã, tạo archive thật hoặc phát hành ứng dụng trong bài. Kết quả hiển thị là kết quả suy luận tĩnh, không phải nhật ký chạy. Mã và dữ liệu đều được tạo riêng cho bài học, thuộc fixture do người học kiểm soát; không dùng archive tải về hay dữ liệu nghiệp vụ thật.

## 1. `.pyz` giải quyết điều gì?

Giả sử nhóm kế toán có một công cụ gồm một module xử lý số liệu và một tệp JSON mẫu. Khi chuyển công cụ dưới dạng nhiều tệp rời, người nhận có thể đặt thiếu tệp hoặc xếp sai thư mục. Mục tiêu của ví dụ là giữ các thành phần của công cụ trong cùng một đơn vị bàn giao, nhưng vẫn nhìn rõ điều kiện chạy của nó.

Python Zip Application là archive ZIP có `__main__.py` tại gốc; `.pyz` là phần mở rộng dành cho dạng ứng dụng này. Nó vẫn cần một Python phù hợp ở máy nhận, không biến chương trình thành mã máy độc lập. [PEP 441](https://peps.python.org/pep-0441/#a-new-python-zip-application-extension)

Phân biệt ba đối tượng:

| Đối tượng trong ví dụ | Vai trò |
|---|---|
| `billing_src/` | Thư mục nguồn giả định, chứa mã và dữ liệu của ứng dụng |
| `billing-report.pyz` | Tên đầu ra giả định của thao tác đóng gói |
| Trình thông dịch CPython 3.13 | Môi trường dự kiến dùng để hiểu và chạy mã Python |

Tư duy đúng là **một tệp ứng dụng cộng với hợp đồng môi trường**, không phải “một tệp thay thế toàn bộ máy tính”. Với một dịch vụ web có cơ sở dữ liệu, tác vụ nền và máy chủ WSGI/ASGI, việc gom mã cũng không tự cung cấp những thành phần vận hành đó. CLI ngoại tuyến nhỏ là tình huống gọn để học ranh giới này trước.

## 2. Đường đi từ lệnh gọi đến mã nghiệp vụ

Sơ đồ dưới đây mô tả luồng dự kiến, không phải một lần chạy đã xảy ra:

```text
CPython 3.13 nhận đường dẫn billing-report.pyz
    -> tìm __main__.py tại gốc archive
    -> import billing_report.cli
    -> gọi main()
    -> đọc invoices.json thuộc package billing_report
    -> chọn hóa đơn và cộng số tiền
    -> in báo cáo ra stdout
```

Biểu diễn có nhánh của cùng luồng dự kiến:

```mermaid
flowchart TD
    A["CPython 3.13 nhận billing-report.pyz"] --> B["Tìm __main__.py tại gốc archive"]
    B --> C["Import billing_report.cli và gọi main"]
    C --> D["Phân tích tham số dòng lệnh"]
    D --> E["Đọc invoices.json bằng importlib.resources"]
    E --> F{"Có --unpaid?"}
    F -->|Có| G["Chọn hóa đơn có paid bằng false"]
    F -->|Không| H["Giữ toàn bộ hóa đơn"]
    G --> I["Đếm và cộng trên cùng tập selected"]
    H --> I
    I --> J["In invoices và total_vnd ra stdout"]
    J --> K["Điểm vào chuyển return 0 thành mã kết thúc"]
```

Khi đối số chương trình của CPython là một ZIP, đường dẫn ZIP được đưa vào đầu `sys.path`, rồi `__main__.py` ở đó được thực thi. Các đối số phía sau tên chương trình dành cho ứng dụng; vì vậy `--unpaid` trong ví dụ là lựa chọn của CLI, không phải tùy chọn của trình đóng gói. [CPython 3.13: giao diện dòng lệnh](https://docs.python.org/3.13/using/cmdline.html#interface-options)

Trong cây nguồn chuẩn bị cho ví dụ, `__main__.py` phải là con trực tiếp của `billing_src/`. Không đặt toàn bộ cây ấy thêm một lần dưới một thư mục bao ngoài trong archive rồi mong Python tự tìm điểm vào ở mọi cấp.

## 3. Sản phẩm mẫu: fixture ngoại tuyến báo cáo hóa đơn

**Kịch bản đầu-cuối:** nhóm kế toán cần thiết kế một CLI ngoại tuyến để đọc ba hóa đơn giả bên dưới và in báo cáo tổng hoặc chỉ các hóa đơn chưa thanh toán. Đầu vào là cây nguồn, JSON cố định và lựa chọn `--unpaid`; sản phẩm mẫu gồm toàn bộ mã ở mục này, danh sách thành viên archive và stdout dự kiến ở mục 4. Hợp đồng máy nhận là CPython 3.13 với các thành phần thư viện chuẩn đã nêu, không có phụ thuộc bên ngoài hay dịch vụ mạng.

### 3.1. Cây nguồn giả định

```text
lesson_workspace/
├── billing_src/
│   ├── __main__.py
│   └── billing_report/
│       ├── __init__.py
│       ├── cli.py
│       └── invoices.json
└── billing-report.pyz       # đầu ra dự kiến, chưa được tạo
```

`billing_src/` chỉ là thư mục bao để chọn nội dung đưa vào ứng dụng. `billing_report/` mới là package được import. Đầu ra được đặt bên ngoài nguồn để bản thiết kế không lẫn đầu vào với sản phẩm đầu ra.

**`billing_src/billing_report/__init__.py`** chỉ chứa chú thích sau, không có hành vi nghiệp vụ:

```python
"""Package báo cáo hóa đơn của fixture học tập."""
```

**`billing_src/billing_report/invoices.json`:**

```json
[
  {"invoice": "INV-001", "amount_vnd": 120000, "paid": true},
  {"invoice": "INV-002", "amount_vnd": 80000, "paid": false},
  {"invoice": "INV-003", "amount_vnd": 50000, "paid": false}
]
```

Các mã hóa đơn là dữ liệu giả. Đơn vị là đồng Việt Nam; số tiền dùng số nguyên. Dữ liệu đã có cấu trúc cố định, không có thuế, tỷ giá, thời gian hay quy tắc làm tròn cần suy đoán. CLI chỉ in báo cáo, không sửa trạng thái thanh toán.

### 3.2. Module nghiệp vụ và CLI

**`billing_src/billing_report/cli.py`:**

```python
import argparse
import json
from importlib.resources import files


def load_invoices():
    text = (
        files("billing_report")
        .joinpath("invoices.json")
        .read_text(encoding="utf-8")
    )
    return json.loads(text)


def summarize(rows, unpaid_only=False):
    selected = [
        row for row in rows
        if not unpaid_only or not row["paid"]
    ]
    return len(selected), sum(row["amount_vnd"] for row in selected)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="billing-report")
    parser.add_argument(
        "--unpaid",
        action="store_true",
        help="Chỉ tổng hợp hóa đơn chưa thanh toán",
    )
    args = parser.parse_args(argv)
    count, total = summarize(load_invoices(), args.unpaid)
    print(f"invoices={count}")
    print(f"total_vnd={total}")
    return 0
```

Có ba phần được tách rõ:

1. `load_invoices()` biết dữ liệu mẫu nằm trong package.
2. `summarize()` chỉ nhận dữ liệu và trả kết quả, không biết archive hay dòng lệnh.
3. `main()` nối tham số dòng lệnh, dữ liệu và định dạng báo cáo.

Biểu thức chọn dữ liệu có hai trạng thái. Khi `unpaid_only=False`, vế `not unpaid_only` đúng nên mọi hóa đơn được giữ lại. Khi `unpaid_only=True`, một dòng chỉ được giữ nếu `paid` là `false`. Cách tách này giúp đọc thuật toán mà không cần tạo ứng dụng zip.

### 3.3. Điểm vào do ứng dụng sở hữu

**`billing_src/__main__.py`:**

```python
from billing_report.cli import main

raise SystemExit(main())
```

Tệp điểm vào ngắn để việc xử lý dữ liệu không bị trộn vào cơ chế khởi động. `SystemExit(main())` chuyển giá trị trả về của `main()` thành trạng thái kết thúc; ở đường thành công của fixture, giá trị đó là `0`. Đây là cách ứng dụng tự kiểm soát hợp đồng kết thúc của mình. [CPython 3.13: quy ước hàm main](https://docs.python.org/3.13/library/__main__.html#packaging-considerations)

### 3.4. Phân tích thiết kế và trường hợp biên

- **Tách tính toán khỏi thao tác đọc và CLI:** `summarize()` nhận danh sách thay vì tự tìm tệp. Nhờ dùng cùng tập `selected` cho đếm và cộng, báo cáo chưa thanh toán không thể vô tình đếm một tập nhưng cộng một tập khác trong đoạn mã này.
- **Gắn tài nguyên với package:** `files("billing_report")` giữ quan hệ giữa mã và `invoices.json`, không phụ thuộc thư mục làm việc do người gọi chọn. Cách này phù hợp với cả biểu diễn package trong thư mục và trong ZIP.
- **Sở hữu điểm vào rõ ràng:** `__main__.py` tại gốc chỉ nối đến `main()` và chuyển giá trị trả về qua `SystemExit`. Người đọc thấy ngay hợp đồng kết thúc của fixture thay vì suy đoán hành vi từ một điểm vào sinh tự động.

**Trường hợp biên độc lập:** nếu nội dung JSON là danh sách rỗng `[]`, cả hai chế độ đều tạo `selected=[]`; `summarize()` trả `(0, 0)` và `main()` vẫn trả `0`. Stdout dự kiến là:

```text
invoices=0
total_vnd=0
```

Đây là đầu vào rỗng hợp lệ, không phải lỗi cần tự thêm hóa đơn. Các kết quả ba hóa đơn ở mục 4 không thay đổi vì ca biên này được xét riêng. Fixture giả định JSON có cấu trúc cố định; nó không có mã bắt lỗi tệp thiếu hoặc JSON sai, nên không được coi các lỗi đó là báo cáo rỗng thành công.

## 4. Đọc thao tác đóng gói và kết quả dự kiến

### 4.1. Lệnh mô tả, không thực thi

Giả định thư mục làm việc là `lesson_workspace/`, và tên `python` đã được quy ước trỏ đến CPython 3.13. Hai dòng sau thể hiện **hai công việc khác nhau**, không phải yêu cầu chạy chúng:

```text
python -m zipapp billing_src -o billing-report.pyz
python billing-report.pyz --unpaid
```

- Dòng đầu mô tả việc gọi module thư viện chuẩn `zipapp` để tạo đầu ra từ nguồn.
- Dòng sau mô tả việc đưa đầu ra đó cho trình thông dịch cùng tham số nghiệp vụ.

Trong bản thiết kế này, các tệp dự kiến ở gốc archive là:

```text
__main__.py
billing_report/__init__.py
billing_report/cli.py
billing_report/invoices.json
```

Không có tiền tố `billing_src/` trong tên thành viên. `zipapp` lấy **nội dung** thư mục nguồn. Tùy chọn `-o` đặt tên tệp đầu ra; nếu chỉ định tên thì công cụ dùng đúng tên đó, không tự bắt buộc thêm đuôi `.pyz`. [CPython 3.13: CLI zipapp](https://docs.python.org/3.13/library/zipapp.html#command-line-interface)

### 4.2. Kết quả đối chiếu tĩnh

Với lời gọi không có `--unpaid`, dự kiến stdout là:

```text
invoices=3
total_vnd=250000
```

Phép tính: `120000 + 80000 + 50000 = 250000` đồng.

Với lời gọi có `--unpaid`, dự kiến stdout là:

```text
invoices=2
total_vnd=130000
```

Hai dòng được chọn là `INV-002` và `INV-003`: `80000 + 50000 = 130000` đồng. `INV-001` không thuộc tập chưa thanh toán. Cả hai đường thành công đều trả `0` theo mã fixture; đây là suy luận từ mã, không phải bằng chứng chương trình đã chạy.

### 4.3. Những tùy chọn thường gặp

Các tùy chọn dưới đây thuộc `zipapp`, không thuộc CLI báo cáo:

| Tùy chọn | Ý nghĩa khi đọc tài liệu CPython 3.13 |
|---|---|
| `-m package.module:callable` | Sinh `__main__.py` gọi callable; chỉ dùng khi nguồn chưa có tệp điểm vào |
| `-p interpreter` | Ghi shebang chỉ định trình thông dịch; trên POSIX còn đặt quyền thực thi cho đầu ra |
| `-c` | Dùng nén Deflate thay vì lưu không nén như mặc định |
| `--info` | Xem thông tin trình thông dịch trong shebang, không phải xem mọi điều kiện tương thích |

Đây là các ý nghĩa được mô tả trong [tài liệu zipapp 3.13](https://docs.python.org/3.13/library/zipapp.html#command-line-interface). Không cần dùng tùy chọn nén cho fixture nhỏ này. Deflate cần hỗ trợ `zlib`; khả năng xử lý một ZIP không đồng nghĩa mọi môi trường đều có cùng thành phần nén. [CPython 3.13: ZIP_DEFLATED](https://docs.python.org/3.13/library/zipfile.html#zipfile.ZIP_DEFLATED)

## 5. Hai cách định nghĩa điểm vào, không trộn lẫn

### Cách A: giữ `__main__.py` như fixture

Đây là lựa chọn chính của bài. Khi đọc lệnh đóng gói ở mục 4, không thêm `--main`, bởi nguồn đã có `__main__.py`.

Ưu điểm trong ví dụ là nhìn thấy đầy đủ luồng `main()` rồi `SystemExit(...)`. Mã khởi động do ứng dụng sở hữu; logic báo cáo vẫn ở package riêng.

### Cách B: để zipapp sinh điểm vào

Chỉ xét một **biến thể trên giấy**, trong đó không có `billing_src/__main__.py` còn ba tệp của package vẫn giữ nguyên. Cú pháp mô tả biến thể là:

```text
python -m zipapp billing_src -o billing-report.pyz -m "billing_report.cli:main"
```

`billing_report.cli` là tên module, không phải đường dẫn `billing_report/cli.py`; `main` là tên hàm, không có `()` trong chuỗi tùy chọn.

Ở CPython 3.13, mẫu điểm vào sinh tự động import module rồi gọi hàm không có đối số. Nó không tự bọc giá trị trả về trong `SystemExit`. Vì vậy không được suy luận rằng `return 5` từ hàm được chỉ định bằng `--main` chắc chắn biến thành mã thoát `5`. Fixture chính dùng cách A để quy ước này hiện rõ trong mã. [Mã nguồn chính thức zipapp của CPython 3.13](https://github.com/python/cpython/blob/3.13/Lib/zipapp.py)

Hai tình trạng không hợp lệ cần nhận diện ngay trên bản thiết kế:

- Vừa có `__main__.py` trong nguồn, vừa chỉ định `--main`.
- Không có `__main__.py` và cũng không chỉ định `--main`.

`create_archive()` cũng tuân theo lựa chọn điểm vào đó. Nếu thay biểu diễn CLI bằng API, cách A tương ứng với đoạn mã mô tả sau; đoạn này **không được thực thi trong bài**:

```python
import zipapp

zipapp.create_archive(
    source="billing_src",
    target="billing-report.pyz",
    interpreter=None,
    compressed=False,
)
```

Các tham số ở đây diễn đạt rõ nguồn, đích, không shebang và không nén. API này không tải phụ thuộc hay phân tích tính đúng của nghiệp vụ; việc nó viết được archive không phải là kết luận rằng báo cáo đúng. Cơ chế chọn điểm vào và ghi archive có thể đối chiếu trực tiếp trong [mã nguồn zipapp 3.13](https://github.com/python/cpython/blob/3.13/Lib/zipapp.py).

## 6. Tài nguyên không nhất thiết là đường dẫn tệp thông thường

`invoices.json` là tài nguyên đi cùng package. Không dùng `open("invoices.json")`, vì biểu thức đó tìm theo thư mục làm việc của tiến trình, không theo package. Cũng không coi đường dẫn dạng `billing-report.pyz/billing_report/invoices.json` là một thư mục vật lý thông thường.

Trong fixture, `files("billing_report")` cung cấp đối tượng truy cập tài nguyên qua hệ thống import. `joinpath(...).read_text(encoding="utf-8")` đọc nội dung mà không yêu cầu ứng dụng biết package ở thư mục hay ZIP. Tài liệu gọi giao diện này là `Traversable`; không nên mặc định nó là `pathlib.Path`. [CPython 3.13: importlib.resources](https://docs.python.org/3.13/library/importlib.resources.html#importlib.resources.files)

Nếu một thư viện bắt buộc nhận đường dẫn vật lý, `importlib.resources.as_file()` có thể cung cấp đường dẫn trong phạm vi một context manager. Tài nguyên lấy ra tạm thời có thể được dọn khi thoát phạm vi đó; không giữ đường dẫn để dùng sau. Fixture này chỉ cần đọc văn bản nên không có bước ấy. [CPython 3.13: as_file](https://docs.python.org/3.13/library/importlib.resources.html#importlib.resources.as_file)

Về thiết kế, hóa đơn mẫu trong bài là đầu vào bất biến. Nếu mở rộng thành ứng dụng dùng hằng ngày, báo cáo xuất ra, cấu hình người dùng và cơ sở dữ liệu thay đổi phải có vị trí bên ngoài ứng dụng được quy định riêng. Không thiết kế thao tác “cập nhật hóa đơn” bằng cách ghi ngược vào tài nguyên đã đóng gói.

## 7. Hợp đồng môi trường và giới hạn tương thích

### 7.1. Chỉ định rõ trình thông dịch

Hợp đồng của fixture là CPython 3.13 cùng thư viện chuẩn cần thiết. Tên lệnh `python` trong tài liệu chỉ là tên đại diện đã được quy ước, không phải bằng chứng phiên bản trên một máy cụ thể.

Shebang là chỉ dẫn chọn trình thông dịch khi khởi động trực tiếp, không phải một bản Python được nhúng vào tệp. Chuỗi như `/usr/bin/env python3` cũng không biểu diễn ràng buộc “3.13 trở lên”. Cách gọi Python kèm đường dẫn `.pyz` tách bạch lựa chọn môi trường với tên ứng dụng. [PEP 441: Python Zip Application](https://peps.python.org/pep-0441/#a-new-python-zip-application-extension), [zipapp: chỉ định interpreter](https://docs.python.org/3.13/library/zipapp.html#specifying-the-interpreter)

Trên POSIX, khởi động trực tiếp còn liên quan đến shebang và quyền thực thi. Trên Windows, không nên mặc định nhấp đúp hay liên kết đuôi tệp đã được cấu hình. Bài này không dựa vào các cách khởi động trực tiếp ấy; hợp đồng là chọn Python phù hợp rồi truyền đường dẫn ứng dụng. Đây là lựa chọn thiết kế để giảm phụ thuộc vào cấu hình máy nhận, không phải tuyên bố mọi hệ điều hành đã được thử.

### 7.2. Phụ thuộc không tự xuất hiện

Fixture chỉ import thư viện chuẩn và package do nó sở hữu. Nếu thêm một package bên ngoài, bản thiết kế phải nêu package đó sẽ do môi trường cung cấp hay được đưa cùng ứng dụng. Một dòng `import` không phải là khai báo tải/cài phụ thuộc tự động. Trong bài này không thêm phụ thuộc, không dùng mạng và không có bước cài đặt.

`zipimport` hỗ trợ module Python và package trong ZIP nhưng không import trực tiếp extension động như `.so` hay `.pyd` từ bên trong đó. Do đó, việc nhìn thấy một thư viện có tệp native trong danh sách thành viên không đủ để kết luận nó dùng được. Một thư viện thuần Python cũng cần xem cách truy cập tài nguyên và yêu cầu môi trường của chính nó. [CPython 3.13: zipimport](https://docs.python.org/3.13/library/zipimport.html)

### 7.3. Bảng quyết định cho các tình huống giả định

| Tình huống | Kết luận ở mức thiết kế |
|---|---|
| CLI này, CPython 3.13, đủ bốn tệp đã nêu | Phù hợp để minh họa zipapp; chưa có kết quả chạy thực tế |
| Máy nhận chưa có Python | Chưa đáp ứng hợp đồng môi trường |
| Package phụ thuộc chứa extension native chỉ nằm trong ZIP | Không đáp ứng khả năng import trực tiếp của zipimport |
| Mã mở JSON bằng đường dẫn tương đối từ thư mục làm việc | Thiết kế tài nguyên chưa phù hợp cho việc di chuyển ứng dụng |
| Ứng dụng cần cơ sở dữ liệu hoặc dịch vụ bên ngoài | Phải xác định các dịch vụ đó riêng; việc gom mã chưa giải quyết xong triển khai |
| Muốn tuyên bố hỗ trợ thêm phiên bản Python | Cần kế hoạch xác minh riêng; bài này không cung cấp chứng nhận tương thích đó |

“Một tệp” là đặc tính của cách gom thành phần ứng dụng. “Chạy được ở máy nhận” là kết luận về cả mã lẫn môi trường. Hai mệnh đề không thay thế cho nhau.

## 8. Lỗi thường gặp và cách sửa

Bảng dưới đây là bài tập phân tích cấu trúc của fixture do người học sở hữu. Không phải hướng dẫn mở, sửa hay chạy archive từ bên ngoài.

| Dấu hiệu trong bản mô tả | Nguyên nhân có thể nhận diện | Hệ quả thực tế | Cách sửa bản thiết kế |
|---|---|---|---|
| Gốc archive dự kiến chỉ có `billing_src/` | Chọn nhầm cấp thư mục bao | Python không tìm thấy điểm vào ở gốc archive | Lấy nội dung `billing_src/` làm gốc như mục 4 |
| Nguồn có `__main__.py` và lệnh có thêm `--main` | Trộn hai cách chọn điểm vào | Cấu hình không hợp lệ, zipapp từ chối tạo ứng dụng | Giữ đúng cách A hoặc cách B |
| Điểm vào import `billing_report`, cây lại ghi `billing_reports/` | Tên package không khớp | Import tại điểm vào không tìm thấy package mong đợi | Thống nhất tên trong cây và mã |
| Tệp JSON có trong cây nguồn nhưng thiếu ở danh sách đầu ra dự kiến | Danh sách thành phần chưa đầy đủ | Không thể đọc đủ đầu vào; chưa thể có báo cáo như đã tính | Giữ đủ tài nguyên mà `load_invoices()` tham chiếu |
| Dữ liệu ghi `"paid": "false"` | Chuỗi khác giá trị boolean JSON | Chuỗi không rỗng là giá trị đúng trong điều kiện Python, nên hóa đơn bị loại nhầm khỏi tập chưa thanh toán | Giữ boolean `false` đúng như fixture |
| Đếm đúng hai hóa đơn chưa thanh toán nhưng tổng bằng `250000` | Chọn tập để đếm khác tập để cộng | Báo cáo tự mâu thuẫn, tổng đúng của tập được đếm phải là `130000` đồng | Cả hai phép phải dùng cùng `selected` |
| Ghi “không cần Python vì đã có `.pyz`” | Nhầm ứng dụng zip với trình thông dịch | Người nhận thiếu môi trường dù đã nhận đủ tệp ứng dụng | Sửa hợp đồng môi trường, không đổi kỳ vọng bằng tên tệp |

Lỗi nghiệp vụ và lỗi phân phối là hai lớp khác nhau. Ví dụ `250000` thay vì `130000` ở báo cáo chưa thanh toán là vấn đề chọn dữ liệu, không phải vấn đề nén. Ngược lại, đặt sai cấp `__main__.py` không được giải quyết bằng cách đổi công thức cộng tiền.

## 9. Bài thực hành

Chỉ dùng cây nguồn, mã và ba hóa đơn giả đã cung cấp; không chạy mã hoặc tạo archive. Mỗi bài là một ca độc lập, không cộng dồn thay đổi giữa các bài. Đầu ra đều là phần phân tích viết trên giấy hoặc trong ghi chú, không phải tệp archive thật.

1. **Cấu trúc cơ bản.** Dữ kiện: cây `billing_src/` ở mục 3.1 và cách A ở mục 5. Liệt kê bốn đường dẫn tệp dự kiến trong `billing-report.pyz`. Đường dẫn nào là điểm vào?
2. **Đối chiếu nghiệp vụ.** Dữ kiện: ba hóa đơn gốc và mã `summarize()` giữ nguyên. Tự tính stdout khi có và khi không có `--unpaid`, kèm phép cộng và đơn vị.
3. **Mở rộng dữ liệu.** Trong một ca độc lập, thêm hóa đơn giả `INV-004` có `amount_vnd=20000`, `paid=false`. Tính lại báo cáo chưa thanh toán. Không dùng ca này cho các câu khác. Đầu ra cần đủ hai dòng stdout dự kiến và phép cộng tương ứng.
4. **Đầu vào rỗng.** Ở ca độc lập khác, danh sách hóa đơn rỗng. Hàm `summarize()` trả gì? Nêu cả hai chế độ lọc, stdout dự kiến và lý do không coi đây là lỗi.
5. **Rà soát thiết kế tổng hợp.** Một bản thiết kế giả độc lập giữ mã nghiệp vụ của fixture nhưng đề xuất ba thay đổi: đặt điểm vào dưới `billing_src/__main__.py` bên trong archive, thay cách đọc tài nguyên bằng `open("invoices.json")`, và ghi lại trạng thái `paid` trực tiếp vào JSON đã đóng gói. Máy nhận có CPython 3.13 nhưng thư mục làm việc tùy ý. Viết ba quyết định thay thế kèm lý do, chỉ rõ phần nào thuộc cấu trúc archive, phần nào thuộc tài nguyên và phần nào nằm ngoài phạm vi CLI chỉ đọc. Không thực hiện các thay đổi đó.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. `__main__.py`, `billing_report/__init__.py`, `billing_report/cli.py`, `billing_report/invoices.json`. Tệp đầu tiên là điểm vào ở gốc. Không thêm tiền tố `billing_src/`, vì nội dung thư mục nguồn trở thành gốc archive.
2. Không lọc: `invoices=3`, `total_vnd=250000`, từ `120000 + 80000 + 50000`. Có lọc: `invoices=2`, `total_vnd=130000`, từ `80000 + 50000`. Đơn vị đều là đồng Việt Nam. Chế độ chưa thanh toán chỉ chọn `INV-002` và `INV-003`, nên cả đếm lẫn cộng phải dùng hai dòng này.
3. Ba hóa đơn chưa thanh toán, tổng `80000 + 50000 + 20000 = 150000` đồng. Hai dòng dự kiến là `invoices=3` và `total_vnd=150000`. Hóa đơn mới chưa thanh toán nên được thêm vào cả số lượng và tổng của riêng ca này.
4. `(0, 0)`: không có phần tử được chọn, tổng trên tập rỗng của đoạn mã này là `0`. Điều này đúng với cả `unpaid_only=False` và `True`. Stdout gồm `invoices=0` rồi `total_vnd=0`; danh sách rỗng vẫn là JSON hợp lệ theo hình dạng đầu vào đã chọn và `main()` trả `0`.
5. Về **cấu trúc**, đưa `__main__.py` lên gốc archive và giữ `billing_report/` cạnh nó, vì Python tìm điểm vào tại gốc. Về **tài nguyên**, giữ `files("billing_report").joinpath("invoices.json").read_text(encoding="utf-8")`, vì thư mục làm việc không bảo đảm trỏ đến dữ liệu. Về **phạm vi**, không ghi vào JSON đã đóng gói: CLI hiện tại chỉ đọc; nếu sau này có yêu cầu cập nhật trạng thái, phải thiết kế nơi lưu bên ngoài riêng thay vì coi tài nguyên bất biến là kho dữ liệu ghi được.

</details>

## 10. Câu hỏi tự kiểm tra

1. Giải thích vì sao lệnh chính không có `-m "billing_report.cli:main"`.
2. Vì sao việc dùng `files("billing_report")` phù hợp hơn việc đoán đường dẫn từ thư mục làm việc?
3. `--info` cho biết shebang của ứng dụng có đủ để khẳng định máy nhận có đúng CPython 3.13 và đủ phụ thuộc không? Vì sao?
4. Nếu hàm được gọi bằng điểm vào do `--main` sinh ra trả `5`, có thể suy ra mã thoát là `5` như cách A không? Điểm khác biệt nào quyết định câu trả lời?
5. Người nhận có Python khác phiên bản đã chọn và một package native chỉ nằm trong archive. Có đủ cơ sở tuyên bố ứng dụng tương thích không? Nêu hai điều kiện còn thiếu.

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nguồn đã có `__main__.py`; fixture dùng cách A để thể hiện rõ `SystemExit(main())`. Thêm `--main` sẽ trộn hai cách chọn điểm vào vốn không được dùng đồng thời.
2. Tài nguyên gắn với package, còn thư mục làm việc do cách gọi chương trình quyết định. Giao diện tài nguyên không bắt buộc package phải ở một thư mục vật lý.
3. Không. Shebang chỉ là chỉ dẫn chọn trình thông dịch, không cung cấp Python hoặc kiểm chứng phiên bản và thư viện ở máy nhận; `--info` không phải báo cáo đầy đủ về tương thích.
4. Không thể suy ra. Mẫu sinh của CPython 3.13 gọi hàm nhưng không chuyển giá trị trả về vào `SystemExit`; cách A có `raise SystemExit(main())` nên mới thể hiện rõ việc chuyển giá trị trả về thành mã kết thúc.
5. Chưa đủ. Chưa xác minh mã và thư viện với phiên bản Python nhận; extension native không được import trực tiếp từ ZIP. Việc đóng gói không thay thế hai yêu cầu này.

</details>

**Điểm cần giữ lại:** một ứng dụng zip có điểm vào ở gốc, có đủ mã và tài nguyên cần thiết, đồng thời có hợp đồng môi trường rõ ràng. Với fixture này, thành công về mặt lập luận là giải thích được cấu trúc ấy và tính đúng báo cáo, không phải chỉ viết ra tên một tệp `.pyz`.

## 11. Checklist nghiệm thu

- [ ] Danh sách thành viên dự kiến có đúng bốn đường dẫn ở mục 4.1, với `__main__.py` tại gốc và không có tiền tố `billing_src/`.
- [ ] Bản thiết kế chọn đúng một cách vào chương trình: fixture giữ `__main__.py` tự viết và không thêm `--main`.
- [ ] Tên package trong cây, câu lệnh import và `files("billing_report")` đều khớp chính xác.
- [ ] `invoices.json` có đủ trong danh sách thành viên; cách đọc dùng tài nguyên package với UTF-8, không dựa vào thư mục làm việc.
- [ ] Dữ liệu gốc giữ số tiền nguyên theo đồng Việt Nam và `paid` kiểu boolean; không thay `false` bằng chuỗi `"false"`.
- [ ] Kết quả đối chiếu gốc ghi đủ `3 / 250000` cho toàn bộ hóa đơn và `2 / 130000` cho chưa thanh toán, với đếm và cộng trên cùng tập.
- [ ] Ca rỗng được đối chiếu riêng, cho `(0, 0)` ở cả hai chế độ; không nhầm lỗi thiếu tài nguyên hoặc JSON sai với tập hóa đơn rỗng.
- [ ] Hợp đồng ghi CPython 3.13 và thư viện chuẩn cần thiết; không tuyên bố `.pyz` chứa sẵn Python hay tự cài phụ thuộc, không giả định extension native import trực tiếp từ ZIP.
- [ ] Tên đầu ra dự kiến ở ngoài cây nguồn; JSON đóng gói là tài nguyên chỉ đọc, không kiêm nơi lưu trạng thái thanh toán thay đổi.
- [ ] Mọi cây, lệnh và stdout đều được ghi rõ là mô tả hoặc kết quả dự kiến; không trình bày chúng thành bằng chứng đã đóng gói, chạy thử hay phát hành.

## 12. Tài liệu tham khảo

- [CPython 3.13: zipapp](https://docs.python.org/3.13/library/zipapp.html): Tra cú pháp CLI và API, hai cách chọn điểm vào, tùy chọn nén và chỉ định trình thông dịch.
- [PEP 441: Improving Python ZIP Application Support](https://peps.python.org/pep-0441/): Tra định dạng Python Zip Application, phần mở rộng `.pyz` và vai trò của trình thông dịch.
- [CPython 3.13: importlib.resources](https://docs.python.org/3.13/library/importlib.resources.html): Tra `files()`, giao diện tài nguyên qua hệ thống import và phạm vi dùng `as_file()`.
- [CPython 3.13: zipimport](https://docs.python.org/3.13/library/zipimport.html): Tra khả năng import module từ ZIP và giới hạn đối với extension động như `.so` hoặc `.pyd`.
- [Mã nguồn zipapp của CPython 3.13](https://github.com/python/cpython/blob/3.13/Lib/zipapp.py): Đối chiếu mẫu `__main__.py` sinh tự động và lý do giá trị trả về không tự trở thành mã thoát.
