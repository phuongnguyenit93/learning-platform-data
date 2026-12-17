# Đóng gói thực thi bằng PyInstaller và xử lý tài nguyên kèm theo

> **Trọng tâm bài học:** thiết kế bundle cho CLI nghiệp vụ của nhóm, ghép đúng vị trí tài nguyên và xác định đơn vị bàn giao. **Nguyên tắc cốt lõi:** tài nguyên đi kèm chỉ để đọc, dữ liệu người dùng phải nằm ngoài bundle và kết luận sẵn sàng phát hành phải dựa trên bằng chứng thực tế, không dựa riêng vào cấu hình hay cây tệp dự kiến.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phân phối gói Python với phân phối ứng dụng thực thi.
- Chọn `onedir` hoặc `onefile` dựa trên cách bàn giao và khả năng hỗ trợ.
- Lập danh mục mã, phụ thuộc, tài nguyên chỉ đọc và dữ liệu người dùng.
- Ghép đúng đích `--add-data` với cách tìm tài nguyên từ `__file__`.
- Đọc cấu hình `.spec`, cây phát hành dự kiến và tiêu chí chấp nhận mà không nhầm đó là bằng chứng đã chạy.
- Giải thích vì sao gói chạy được trên máy phát triển chưa đủ để kết luận đã sẵn sàng phát hành.

## Bối cảnh và kiến thức cần có

Một nhóm vận hành có công cụ Python đọc CSV đơn hàng và in tổng tiền. Người nhận chỉ cần dùng công cụ, không muốn tự cài Python, tạo môi trường ảo hay cài thư viện. PyInstaller là một lựa chọn để phân phối công cụ đó dưới dạng ứng dụng thực thi.

Bài này thuộc chương **Phân phối ứng dụng** của mô-đun phát triển ứng dụng Python. Trọng tâm là đưa **CLI nghiệp vụ do chính nhóm viết** đến máy người dùng, giữ đúng tài nguyên đi kèm và tách chúng khỏi dữ liệu phát sinh. Đóng gói CLI không thay thế việc vận hành API, cơ sở dữ liệu, tác vụ nền hay máy chủ WSGI/ASGI của một hệ thống web.

> **Phạm vi minh chứng:** toàn bộ mã, lệnh và cây thư mục dưới đây là mẫu để đọc và đối chiếu tĩnh. Không có chương trình mẫu, trình đóng gói hay tệp thực thi nào được chạy khi biên soạn bài. Các kết quả được ghi rõ là **dự kiến**, không phải nhật ký kiểm thử thực tế. Người học có thể hoàn thành phần thực hành của bài bằng hồ sơ văn bản ngoại tuyến, không cần tạo hoặc chạy tệp thực thi.

Điều kiện đầu vào: biết dùng `venv`, `pip`, `argparse`, `pathlib`, đọc JSON/CSV và phân biệt đường dẫn tuyệt đối với đường dẫn tương đối.

**Mốc phiên bản của ví dụ:** Python 3.11 và PyInstaller **6.11.1**. Đây là mốc cố định để đối chiếu tài liệu, không phải tuyên bố rằng 6.11.1 là bản mới nhất hay lựa chọn mặc định cho dự án mới. Khi triển khai thật, nhóm phải chọn phiên bản đang được tổ chức chấp thuận và rà lại các thay đổi tương thích. Tài liệu 6.11.1 xác nhận hỗ trợ nhánh Python này và không xem PyInstaller là công cụ biên dịch chéo hệ điều hành. [PyInstaller Manual 6.11.1](https://pyinstaller.org/en/v6.11.1/index.html)

## PyInstaller giải quyết việc gì?

PyInstaller phân tích chương trình, thu thập các mô-đun và thành phần thời gian chạy cần thiết rồi tạo một bundle. Người nhận bundle phù hợp không phải tự cài Python cho ứng dụng đó. Tuy nhiên, vẫn tồn tại yêu cầu tương thích hệ điều hành, kiến trúc và thư viện hệ thống. Không nên mô tả kết quả là “một tệp chạy được trên mọi máy”. [Cơ chế đóng gói](https://pyinstaller.org/en/v6.11.1/operating-mode.html)

| Cách phân phối | Người nhận thường cần gì? | Phù hợp với |
|---|---|---|
| Wheel/sdist | Python và quy trình cài phụ thuộc | Thư viện hoặc công cụ dành cho người dùng Python |
| Bundle PyInstaller | Hệ điều hành/kiến trúc được hỗ trợ | Ứng dụng độc lập, CLI nội bộ |
| Bộ cài hệ điều hành | Quy trình cài đặt theo nền tảng | Tạo shortcut, đăng ký gỡ cài đặt, quản lý triển khai |
| Dịch vụ web | Máy chủ, cấu hình triển khai, giám sát | API hoặc ứng dụng phục vụ nhiều người qua mạng |

Một bundle không tự trở thành bộ cài hay cơ chế cập nhật. Nó cũng không tự cấp quyền sử dụng thư viện, ảnh, phông chữ hoặc mẫu tài liệu. Nhóm phát hành vẫn chịu trách nhiệm về giấy phép và nguồn gốc các thành phần.

Không đưa khóa API, mật khẩu, dữ liệu khách hàng hoặc cấu hình production vào tài nguyên đóng gói. Một tệp đã đưa vào bundle phải được xem là có thể được người nhận tiếp cận. Tài nguyên trong bài chỉ gồm JSON mặc định và mẫu văn bản do nhóm tự viết.

### Chọn một thư mục trước, một tệp sau

| Tiêu chí | `onedir` | `onefile` |
|---|---|---|
| Đơn vị bàn giao | Cả thư mục ứng dụng | Một tệp thực thi, kèm tài liệu ngoài nếu có |
| Quan sát tài nguyên | Có thể đối chiếu cây thư mục | Tài nguyên nằm trong tệp và được giải nén khi khởi động |
| Khởi động | Không có bước giải nén kiểu onefile | Có thêm chi phí giải nén |
| Dữ liệu sửa trong tài nguyên | Không nên sửa tại chỗ | Không dùng để lưu bền vững |
| Chẩn đoán ban đầu | Lựa chọn nên ưu tiên | Chỉ cân nhắc sau khi bản onedir đạt yêu cầu |

Trong `onefile`, tài nguyên được giải nén vào thư mục tạm khi chạy. Việc sửa bản tài nguyên đó không phải cách lưu cấu hình lâu dài. Tài liệu PyInstaller khuyên xác nhận bản `onedir` trước vì dễ chẩn đoán hơn. [One-folder và one-file](https://pyinstaller.org/en/v6.11.1/operating-mode.html#bundling-to-one-folder), [Dữ liệu trong bundle](https://pyinstaller.org/en/v6.11.1/spec-files.html#adding-files-to-the-bundle)

## Phân loại tệp trước khi viết lệnh đóng gói

Giả sử ứng dụng tên `banhang`, nhận CSV đơn hàng và tạo báo cáo tổng tiền. Danh mục đầu vào như sau:

| Thành phần | Ví dụ | Đưa vào bundle? | Có sửa khi dùng? |
|---|---|---|---|
| Mã của ứng dụng | `banhang.py` | Có | Không |
| Thư viện được import | `csv`, `decimal` | Do trình phân tích xử lý | Không |
| Mặc định của sản phẩm | `resources/defaults.json` | Có, khai báo rõ | Không |
| Mẫu báo cáo của nhóm | `resources/report.txt` | Có, khai báo rõ | Không |
| CSV do người dùng cung cấp | `sample/orders.csv` trong ví dụ | Không | Có thể |
| Báo cáo được tạo | `ket-qua.txt` | Không | Là dữ liệu đầu ra |
| Bí mật triển khai | Token, mật khẩu | Không | Cấp từ bên ngoài theo chính sách |

Không thu gom cả thư mục dự án để “chắc là đủ”. Cách đó có thể đưa nhầm dữ liệu, môi trường ảo và tệp không liên quan vào gói. Nên chọn từng tài nguyên có chủ đích và kiểm tra giấy phép trước khi phát hành.

### Luồng thiết kế hồ sơ phân phối

```mermaid
flowchart TD
    A["Danh mục mã và tệp của CLI"] --> B{"Loại tệp?"}
    B -->|Mã và tài nguyên chỉ đọc| C["Khai báo bundle và ánh xạ resources"]
    B -->|CSV và báo cáo người dùng| D["Giữ ngoài bundle theo input và output"]
    C --> E["Đối chiếu cây onedir dự kiến"]
    D --> F["Tính kết quả và xét nhánh lỗi bằng đọc mã"]
    E --> G["Hoàn thiện hồ sơ tĩnh và ghi điều chưa xác nhận"]
    F --> G
    G --> H["Chờ kiểm thử thực tế được phê duyệt trước phát hành"]
```

Sơ đồ mô tả quan hệ giữa các quyết định, không phải nhật ký build hay chạy ứng dụng. Hai nhánh phải thống nhất: bundle chứa đủ tài nguyên nhưng không chứa CSV hoặc báo cáo của người dùng.

### Bốn gốc đường dẫn khác nhau

| Gốc đường dẫn | Ý nghĩa | Dùng trong bài |
|---|---|---|
| `Path(__file__).resolve().parent` | Vị trí logic của mô-đun trong nguồn hoặc bundle | Tìm tài nguyên chỉ đọc |
| `Path.cwd()` | Thư mục làm việc do người gọi chọn | Diễn giải đường dẫn tương đối của CSV/đầu ra |
| `Path(sys.executable).parent` | Khi đã đóng gói: thư mục chứa tệp thực thi | Chỉ khi thiết kế cần tệp nằm ngoài, cạnh executable |
| Thư mục dữ liệu người dùng | Nơi được cấp quyền để lưu dữ liệu bền vững | Cấu hình, log, SQLite của ứng dụng mở rộng |

Khi chạy từ nguồn, `sys.executable` là Python interpreter, không phải `banhang.py`. Không dùng nó làm gốc tài nguyên chung cho cả hai chế độ. Với PyInstaller hiện đại, `__file__` được thiết lập phù hợp bên trong bundle; từ phiên bản 4.3, đây là cách được khuyến nghị để tìm tài nguyên tương đối với script chính. Trong bố cục onedir mặc định của nhánh 6.x, thư mục hỗ trợ là `_internal`; nó không phải thư mục làm việc hiện tại. [Thông tin đường dẫn khi chạy](https://pyinstaller.org/en/v6.11.1/runtime-information.html)

## Sản phẩm mẫu: hồ sơ CLI tổng hợp bán hàng

Tất cả tệp sau là **nội dung mẫu trong bài**, không phải tệp đã được tạo và chạy.

### Cây nguồn dự kiến

```text
banhang-cli/
├── banhang.py
├── resources/
│   ├── defaults.json
│   └── report.txt
├── sample/
│   └── orders.csv
└── requirements-build.txt
```

`sample/` là dữ liệu thực hành ngoài bundle. Không dùng dữ liệu giao dịch thực.

Nội dung `requirements-build.txt` dùng cho mốc minh họa:

```text
PyInstaller==6.11.1
```

Ứng dụng chỉ dùng thư viện chuẩn. Tệp trên cố định phiên bản công cụ đóng gói, **chưa khóa đầy đủ** phụ thuộc bắc cầu của môi trường build. Hồ sơ phát hành thật cần bổ sung danh sách phiên bản đã giải quyết và nguồn cung cấp được phép; chỉ một dòng này không bảo đảm tái lập bit-for-bit.

Nội dung `resources/defaults.json`:

```json
{
  "title": "BAO CAO BAN HANG",
  "currency": "VND"
}
```

Nội dung `resources/report.txt`, có ký tự xuống dòng ở cuối:

```text
${title}
So dong: ${row_count}
Tong tien: ${total} ${currency}
```

Nội dung `sample/orders.csv`:

```csv
sku,quantity,unit_price_vnd
BUT,3,12000
VO,2,18000
```

Các giá trị đơn giá là số nguyên không âm, đơn vị VND. Số lượng phải là số nguyên dương. “Số dòng” là số dòng hàng, không phải tổng số sản phẩm.

### Mã `banhang.py`

```python
import argparse
import csv
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from string import Template

RESOURCE_DIR = Path(__file__).resolve().parent / "resources"
EXPECTED_COLUMNS = ["sku", "quantity", "unit_price_vnd"]


def load_resources():
    defaults = json.loads(
        (RESOURCE_DIR / "defaults.json").read_text(encoding="utf-8")
    )
    if not isinstance(defaults, dict):
        raise ValueError("defaults.json phai la mot object")
    for key in ("title", "currency"):
        if not isinstance(defaults.get(key), str) or not defaults[key]:
            raise ValueError(f"Thieu gia tri chuoi: {key}")
    if defaults["currency"] != "VND":
        raise ValueError("Vi du nay chi ho tro VND")

    template = Template(
        (RESOURCE_DIR / "report.txt").read_text(encoding="utf-8")
    )
    return defaults, template


def summarize(input_path):
    row_count = 0
    total = Decimal("0")
    with input_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError("CSV phai co cot sku,quantity,unit_price_vnd")
        for line_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Dong {line_number}: sai so cot")
            if not row["sku"].strip():
                raise ValueError(f"Dong {line_number}: thieu sku")
            try:
                quantity = int(row["quantity"])
                price = Decimal(row["unit_price_vnd"])
            except (ValueError, InvalidOperation) as exc:
                raise ValueError(
                    f"Dong {line_number}: so luong hoac don gia sai"
                ) from exc
            if quantity <= 0:
                raise ValueError(f"Dong {line_number}: so luong phai duong")
            if not price.is_finite():
                raise ValueError(f"Dong {line_number}: don gia khong huu han")
            if price < 0 or price != price.to_integral_value():
                raise ValueError(
                    f"Dong {line_number}: don gia VND phai nguyen, khong am"
                )
            row_count += 1
            total += quantity * price
    return row_count, total


def main():
    parser = argparse.ArgumentParser(
        description="Tong hop CSV ban hang thanh bao cao van ban."
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        defaults, template = load_resources()
        row_count, total = summarize(args.input)
        report = template.substitute(
            title=defaults["title"],
            currency=defaults["currency"],
            row_count=row_count,
            total=f"{total:.0f}",
        )
        if args.output is None:
            print(report, end="")
        else:
            with args.output.open("x", encoding="utf-8", newline="") as target:
                target.write(report)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(f"Khong tao duoc bao cao: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Các quyết định đáng chú ý:

- `RESOURCE_DIR` không phụ thuộc vào nơi người dùng mở terminal.
- Đường dẫn do người dùng truyền vẫn theo quy tắc thông thường: nếu tương đối thì tính từ thư mục làm việc.
- JSON và mẫu chỉ được đọc; báo cáo đi ra stdout hoặc đường dẫn `--output`.
- Chế độ mở `"x"` từ chối ghi đè tệp đã tồn tại. Thư mục cha của đầu ra phải có sẵn và có quyền ghi.
- `Decimal` tránh phép tính nhị phân kiểu `float` cho ví dụ tiền tệ. Đây vẫn là ví dụ có giới hạn, chưa đặt hạn mức kích thước CSV hoặc số chữ số cho dữ liệu sản xuất.
- Template chỉ thay biến văn bản, không thực thi nội dung như mã Python. Mẫu sai biến sẽ báo lỗi thay vì âm thầm tạo báo cáo thiếu trường.
- CLI giữ console để stdout, stderr và thông báo `argparse` còn dùng được.

**Kịch bản đầu-cuối để đối chiếu tĩnh:** nhóm giao CLI cho nhân viên vận hành dùng CSV gồm `BUT,3,12000` và `VO,2,18000`. Bộ hồ sơ hoàn chỉnh gồm mã, hai tài nguyên, CSV mẫu và khai báo công cụ ở trên; các mục tiếp theo bổ sung cấu hình onedir và cây bàn giao dự kiến. Với `--input` trỏ tới CSV đó, mã suy ra hai dòng hàng và tổng `72000 VND`; stdout hoặc tệp `--output` mới phải có đúng báo cáo ở mục “Tự tính kết quả nghiệp vụ”. Tách tài nguyên khỏi đầu vào giúp thay CSV mà không sửa sản phẩm; neo tài nguyên theo `__file__` tránh phụ thuộc CWD; mở đầu ra bằng `"x"` bảo vệ tệp người dùng đã có. **Nhánh biên:** nếu `--output` đã tồn tại, `OSError` được chuyển thành lỗi CLI, không ghi đè và không coi lần xử lý đó là thành công. Đây là sản phẩm mẫu bằng văn bản và suy luận từ mã, chưa phải bundle đã được kiểm thử.

## Kế hoạch môi trường build và lệnh khai báo

Các lệnh trong mục này là **tài liệu cho một đợt build được phê duyệt sau này**, không phải minh chứng đã thực hiện và không cần chạy để làm bài ngoại tuyến. Chỉ áp dụng với mã nguồn và tài nguyên do nhóm kiểm soát.

Mỗi nền tảng đích cần hồ sơ riêng, ví dụ `windows-x64` và `linux-x86_64`. Không tạo gói Windows bằng cách chỉ đổi tên tệp xuất ra từ Linux. Ghi rõ phiên bản Python, kiến trúc, hệ điều hành build và hệ điều hành được hỗ trợ. Với Linux, cần chú ý tính tương thích thư viện hệ thống, không suy luận rằng mọi bản phân phối đều tương đương. [Phạm vi nền tảng](https://pyinstaller.org/en/v6.11.1/operating-mode.html), [Yêu cầu hệ thống](https://pyinstaller.org/en/v6.11.1/requirements.html)

Ví dụ chuẩn bị môi trường ở gốc `banhang-cli/`, khi được phép thực hiện:

**POSIX shell:**

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python -m PyInstaller --version
```

**PowerShell trên Windows:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller --version
```

Không cần kích hoạt môi trường ảo khi đã gọi interpreter bằng đường dẫn rõ ràng. Dòng `--version` dự kiến trả `6.11.1` nếu đúng môi trường minh họa; chưa có kết quả quan sát trong bài này.

### Lệnh onedir dự kiến

Ví dụ dưới đây viết trên một dòng để tránh trộn cú pháp nối dòng giữa shell. Tại POSIX shell:

```sh
.venv/bin/python -m PyInstaller --onedir --console --noupx --name banhang --contents-directory _internal --add-data "resources/defaults.json:resources" --add-data "resources/report.txt:resources" banhang.py
```

Với PowerShell, chỉ thay interpreter:

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --onedir --console --noupx --name banhang --contents-directory _internal --add-data "resources/defaults.json:resources" --add-data "resources/report.txt:resources" banhang.py
```

Ý nghĩa phần khai báo:

- `--onedir`: tạo bundle một thư mục.
- `--console`: giữ giao diện dòng lệnh.
- `--noupx`: không dùng bước nén UPX trong ví dụ.
- `--name banhang`: đặt tên ứng dụng và tệp spec.
- `--contents-directory _internal`: ghi rõ bố cục thư mục hỗ trợ cho onedir.
- `--add-data "nguồn:đích"`: thêm một tài nguyên, với đích là thư mục tương đối trong vùng tài nguyên bundle.

**Theo tài liệu phiên bản 6.11.1, dấu phân cách của `--add-data` là dấu hai chấm `:`.** Không sao chép máy móc cú pháp dấu chấm phẩy từ hướng dẫn phiên bản cũ. Dấu ngoặc kép giữ toàn bộ cặp nguồn/đích thành một đối số. Nguồn tương đối trong ví dụ được chọn từ gốc dự án. [Các tùy chọn PyInstaller 6.11.1](https://pyinstaller.org/en/v6.11.1/usage.html#what-to-bundle-where-to-search)

### Đối chiếu ánh xạ tài nguyên

```text
Tệp nguồn:     resources/defaults.json
Đích khai báo: resources
Tệp logic:    <gốc tài nguyên bundle>/resources/defaults.json
Mã đọc:       RESOURCE_DIR / "defaults.json"
```

Đích là thư mục, không phải tên tệp mới. Khai báo đích `.` sẽ làm JSON nằm ở gốc tài nguyên, trong khi mã vẫn tìm trong `resources/`. Khai báo đích `resources/resources` lại tạo thêm một cấp không đúng.

Không sửa mã để gắn cứng `dist/banhang/_internal`. Đó là vị trí vật lý của một cách đóng gói, không phải giao ước đường dẫn của mã nghiệp vụ. [Ghép vị trí dữ liệu với mã đọc](https://pyinstaller.org/en/v6.11.1/runtime-information.html#placing-data-files-at-expected-locations-inside-the-bundle)

## Đọc và quản lý tệp spec

Khi đưa script cho PyInstaller, công cụ tạo tệp `.spec`. Có thể quản lý tệp này cùng mã nguồn để việc xem xét thay đổi cấu hình dễ hơn. Spec là **mã Python được PyInstaller thực thi**, không phải tệp cấu hình thuần dữ liệu; chỉ sử dụng spec đã được nhóm xem xét. [Using Spec Files](https://pyinstaller.org/en/v6.11.1/spec-files.html)

Mẫu `banhang.spec` cho cùng thiết kế onedir, đặt ở gốc dự án:

```python
a = Analysis(
    ["banhang.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("resources/defaults.json", "resources"),
        ("resources/report.txt", "resources"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="banhang",
    debug=False,
    strip=False,
    upx=False,
    console=True,
    contents_directory="_internal",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="banhang",
)
```

`Analysis`, `PYZ`, `EXE` và `COLLECT` được PyInstaller cung cấp khi xử lý spec. Đây không phải script để chạy trực tiếp bằng `python banhang.spec`.

Đường dẫn tài nguyên trong spec trên được hiểu tương đối với vị trí spec. Vì thế giữ spec ở gốc dự án là một phần giao ước của ví dụ. Mẫu không thu thập thêm chương trình bên ngoài; `binaries=[]` không có nghĩa là gói không cần runtime, vì kết quả phân tích vẫn có `a.binaries`.

Lệnh build theo spec, chỉ để tham khảo cho giai đoạn được phép thực hiện:

```sh
.venv/bin/python -m PyInstaller banhang.spec
```

Khi dùng spec, thay đổi `datas`, tên, console và kiểu bundle trong spec thay vì hy vọng các cờ CLI tương ứng sẽ ghi đè. Trong 6.11.1, phần lớn tùy chọn đã được lưu trong spec; chỉ một số tùy chọn điều khiển quá trình build như `--distpath`, `--workpath`, `--clean` còn có hiệu lực. Không chỉnh spec rồi lại đưa `banhang.py` vào một lệnh tạo spec mới mà không xem xét nguy cơ mất thay đổi. [Quy tắc tùy chọn khi dùng spec](https://pyinstaller.org/en/v6.11.1/spec-files.html)

### Nếu ứng dụng có import động

Ví dụ này chỉ có import tĩnh nên không cần khai báo `hiddenimports`. Với một ứng dụng khác dùng tên mô-đun được chọn động, cần lập danh sách mô-đun thật sự được hỗ trợ rồi mới xem xét khai báo bổ sung. Không thêm hàng loạt thư viện chỉ vì một cảnh báo chưa được phân tích. [Phân tích import](https://pyinstaller.org/en/v6.11.1/operating-mode.html#analysis-finding-the-files-your-program-needs)

Nếu tài nguyên nằm bên trong một package Python, vị trí đích phải phản ánh đường dẫn package mà mã tài nguyên sử dụng. Ví dụ này cố ý dùng một script chính và thư mục `resources/` để giữ giao ước rõ ràng, không trộn thêm cơ chế đóng gói package.

## Cây đầu ra dự kiến và đơn vị bàn giao

Đây là **cây rút gọn dự kiến**, không phải kết quả liệt kê tệp đã build:

```text
banhang-cli/
├── banhang.spec
├── build/
│   └── banhang/
│       ├── warn-banhang.txt
│       ├── xref-banhang.html
│       └── [các tệp trung gian khác do công cụ tạo]
└── dist/
    └── banhang/
        ├── banhang.exe                # Windows; POSIX thường là banhang
        └── _internal/
            ├── resources/
            │   ├── defaults.json
            │   └── report.txt
            └── [runtime và thư viện do công cụ thu thập]
```

Tên runtime cụ thể thay đổi theo nền tảng và môi trường. Hai nhãn trong ngoặc vuông mô tả nhóm thành phần được lược khỏi cây minh họa, không phải tên tệp thật hay cho phép bỏ qua chúng khi bàn giao. Với onedir, đơn vị phát hành là **toàn bộ `dist/banhang/`**, không phải chỉ `banhang.exe`. Không gửi `build/` hay `.venv/` cho người sử dụng.

`warn-banhang.txt` và `xref-banhang.html` là các hiện vật chẩn đoán dự kiến ở giai đoạn build. Cảnh báo mô-đun thiếu không đồng nghĩa mọi mô-đun đó đều cần thêm; phải đối chiếu nhánh mã sử dụng và nền tảng. [Hiện vật chẩn đoán](https://pyinstaller.org/en/v6.11.1/when-things-go-wrong.html#build-time-messages)

### Khi nào mới cân nhắc onefile?

Khi hồ sơ chấp nhận của onedir đã hoàn tất và yêu cầu bàn giao thật sự cần một tệp, có thể thiết kế biến thể riêng. Ví dụ lệnh tương đương trên POSIX, không thực hiện trong bài:

```sh
.venv/bin/python -m PyInstaller --onefile --console --noupx --name banhang-single --add-data "resources/defaults.json:resources" --add-data "resources/report.txt:resources" banhang.py
```

Dùng tên riêng để tránh nhầm spec và đầu ra của hai biến thể. Không mang `--contents-directory` vào thiết kế onefile vì tùy chọn đó dành cho onedir. Cây phát hành dự kiến là `dist/banhang-single` hoặc `dist/banhang-single.exe`; không kỳ vọng thư mục `_internal` bền vững nằm cạnh nó. Giao ước `RESOURCE_DIR` vẫn giữ nguyên. [Tùy chọn kiểu bundle](https://pyinstaller.org/en/v6.11.1/usage.html#what-to-generate)

Chạy một tệp không có nghĩa tài nguyên không bao giờ được ghi ra đĩa. Không đặt dữ liệu bền vững trong vùng giải nén. Nếu chính sách của máy đích không cho phép mô hình này, ưu tiên bản onedir được phê duyệt thay vì thay đổi cơ chế bảo vệ của máy.

## Hồ sơ kiểm chứng ngoại tuyến

Bài này yêu cầu **lập kế hoạch và chứng minh tính nhất quán tĩnh**, không yêu cầu build hay chạy. Cần tách ba loại nhận định:

1. **Đã xác nhận từ tài liệu:** ý nghĩa tùy chọn và cơ chế đường dẫn của phiên bản đã dẫn.
2. **Đã suy ra từ mã/dữ liệu mẫu:** tổng tiền, đường dẫn tài nguyên và nhánh từ chối ghi đè.
3. **Chưa xác nhận bằng thực thi:** bundle khởi động trên máy sạch, phụ thuộc runtime đầy đủ, thời gian khởi động và quyền truy cập thực tế.

### Tự tính kết quả nghiệp vụ

```text
BUT: 3 × 12000 = 36000 VND
VO:  2 × 18000 = 36000 VND
Tong:           72000 VND
So dong hang:   2
```

Nếu một đợt kiểm thử hợp lệ sau này dùng đúng dữ liệu mẫu, nội dung báo cáo **dự kiến** là:

```text
BAO CAO BAN HANG
So dong: 2
Tong tien: 72000 VND
```

Không thêm dòng “đã kiểm thử thành công” vào hồ sơ chỉ vì tính tay ra đúng kết quả.

### Ma trận kiểm tra dự kiến

| Tình huống | Điều có thể kiểm tra ngay bằng đọc mã/cấu hình | Tiêu chí thực thi cần xác nhận sau này |
|---|---|---|
| CSV mẫu hợp lệ | Tổng 72000, hai dòng hàng | Exit 0, nội dung đúng |
| Gọi từ thư mục khác với đường dẫn CSV tuyệt đối | Tài nguyên neo theo `__file__`, không theo CWD | Không lỗi mất JSON/mẫu |
| CSV không tồn tại | `OSError` đi qua `parser.error` | Stderr có lỗi, exit 2 |
| Số lượng bằng 0 | Mã từ chối `quantity <= 0` | Không tạo báo cáo thành công |
| Đơn giá `NaN` | Mã từ chối giá trị không hữu hạn | Báo lỗi dữ liệu |
| `--output` trỏ đến tệp đã có | Chế độ mở `x` từ chối ghi đè | Tệp cũ không đổi, exit 2 |
| Thư mục đầu ra không có quyền ghi | Không có ghi ngầm vào bundle | Báo lỗi quyền, không báo thành công |
| Máy đích không cài Python | Bundle được thiết kế chứa runtime cần thiết | Cần kiểm thử độc lập trên nền tảng đích |
| Bản onefile | Không có đường ghi vào tài nguyên | Kết quả tương đương, đầu ra tồn tại ngoài vùng tạm |

Một biểu mẫu ghi nhận tốt có các cột: **mã ca, đầu vào, kết quả dự kiến, loại bằng chứng, kết quả quan sát, người kiểm tra, môi trường**. Trong bài này, cột kết quả quan sát ghi “chưa thực hiện”, không điền giá trị giả lập như đã quan sát.

Sau này, người phát hành phải kiểm tra bản nguồn và bundle bằng cùng dữ liệu, thử từ thư mục làm việc khác và trên môi trường đích không dựa vào Python phát triển. Đó là công việc của đợt kiểm thử thực sự, không thể thay thế bằng cây thư mục dự kiến.

## Lỗi thường gặp và cách sửa

| Biểu hiện trong một đợt kiểm thử sau này | Nguyên nhân cần xét và hệ quả | Bằng chứng nên xem | Cách sửa cụ thể trong thiết kế |
|---|---|---|---|
| Không thấy `defaults.json` | Thiếu khai báo hoặc sai đích khiến bước nạp tài nguyên thất bại | `datas`, cây tài nguyên, phép ghép đường dẫn | Khai báo `("resources/defaults.json", "resources")` và đối chiếu với `RESOURCE_DIR / "defaults.json"`; không dùng đích `resources/resources` |
| Chỉ đúng khi mở terminal ở thư mục dự án | Mã hoặc tài nguyên còn phụ thuộc CWD, nên đổi nơi gọi là mất tệp | Mọi lệnh mở tệp và giao ước đường dẫn | Đổi gốc đọc tài nguyên sang `Path(__file__).resolve().parent / "resources"`; vẫn giữ input/output theo đường dẫn người dùng truyền |
| Có executable nhưng thiếu thành phần hỗ trợ | Chỉ bàn giao một phần onedir khiến gói thiếu runtime hoặc dữ liệu | Danh mục trọn thư mục phát hành | Sửa đơn vị bàn giao thành toàn bộ `dist/banhang/`, gồm `_internal/`, không chỉ `banhang.exe` |
| `ModuleNotFoundError` ở nhánh ít dùng | Import động chưa được khai báo làm nhánh nghiệp vụ đó không dùng được | Mã nhánh đó và tệp cảnh báo liên quan | Đối chiếu tên mô-đun được ứng dụng hỗ trợ rồi bổ sung đúng tên cần thiết vào `hiddenimports`; không thu gom mọi thư viện |
| Không thấy lỗi CLI trên Windows | Chọn sai chế độ giao diện khiến người dùng không thấy stdout/stderr cần thiết | `console=True` hoặc cờ `--console` | Giữ `console=True` trong spec của CLI hoặc `--console` khi khai báo từ script; không áp dụng chế độ GUI cho ví dụ này |
| Cấu hình sửa xong bị mất ở onefile | Ghi nhầm vào tài nguyên giải nén, không có lưu trữ bền vững | Vị trí lưu cấu hình bền vững | Giữ defaults chỉ đọc; thiết kế cấu hình người dùng ở thư mục dữ liệu ngoài bundle có quyền ghi |
| Chạy trên máy build nhưng không trên máy đích | Khác nền tảng hoặc thư viện hệ thống làm giả định tương thích không còn đúng | Hồ sơ môi trường build/đích, lỗi đầy đủ | Tách hồ sơ theo hệ điều hành/kiến trúc, ghi giới hạn hỗ trợ và giữ trạng thái chưa đạt cho tới khi có kiểm thử đích được phép |

Không khắc phục lỗi “không tìm thấy tệp” bằng cách cố định đường dẫn cá nhân của người phát triển. Không giải quyết lỗi quyền bằng yêu cầu mọi người chạy quản trị viên. Nếu hệ thống bảo vệ chặn gói, giữ nguyên biện pháp bảo vệ, dừng phát hành và đưa gói qua quy trình kiểm tra nguồn gốc, phụ thuộc và duyệt phần mềm của tổ chức.

## Bài thực hành

Mỗi bài là một hồ sơ văn bản độc lập, tăng dần từ phân loại đến tổng hợp. Không cài công cụ, không build, không chạy mã và không nộp executable.

### Bài 1 — Phân loại tài sản

Đầu vào gồm `banhang.py`, `resources/defaults.json`, `resources/report.txt`, CSV do nhân viên cung cấp, báo cáo đầu ra, thư mục `.venv/` và token truy cập của môi trường thật. Ứng dụng chỉ cần hai tài nguyên của nhóm để đọc mặc định và mẫu báo cáo.

Lập bảng bảy dòng với các cột: thành phần, có bàn giao trong bundle hay không, có được ứng dụng ghi vào hay không và lý do. Phân biệt mã được đóng gói với dữ liệu người dùng; không đưa token vào tài nguyên.

### Bài 2 — Sửa ánh xạ tài nguyên

Mã dùng `RESOURCE_DIR = Path(__file__).resolve().parent / "resources"` rồi đọc `defaults.json` và `report.txt`. Bản spec đang khai báo `("resources/defaults.json", ".")` và `("resources/report.txt", "resources/resources")`.

Với từng tài nguyên, ghi đường dẫn logic sai hiện tại, đường dẫn logic mà mã yêu cầu và cặp `datas` sửa đúng. Giải thích vì sao thay CWD không sửa được lỗi này. Đầu ra là bảng hai dòng và một đoạn giải thích, không phải tệp spec được thực thi.

### Bài 3 — Suy luận kết quả và nhánh lỗi

CSV hợp lệ có header `sku,quantity,unit_price_vnd` và hai dòng `BUT,4,7500`, `VO,1,18000`. Dùng đúng quy tắc trong mã mẫu: số lượng dương, giá VND nguyên không âm và hữu hạn, đầu ra mở bằng chế độ `"x"`.

Lập bảng bốn ca độc lập: CSV hợp lệ không chỉ định output; đổi số lượng của BUT thành `0`; đổi giá của BUT thành `NaN`; CSV hợp lệ nhưng output đã tồn tại. Với mỗi ca, nêu nhánh mã quyết định, nội dung báo cáo hoặc lỗi dự kiến và trạng thái tệp đầu ra. Tính tay tổng tiền cho ca hợp lệ; ghi rõ đây là suy luận chứ chưa quan sát thực thi.

### Bài 4 — Nộp hồ sơ phát hành tổng hợp, không nộp executable

Dựa vào đúng CLI và dữ liệu mẫu ở trên, soạn hồ sơ văn bản gồm:

1. Một bảng tài sản: cái gì vào bundle, cái gì nằm ngoài, cái gì được phép ghi.
2. Ánh xạ của hai tài nguyên từ cây nguồn đến vị trí logic khi chạy.
3. Lựa chọn onedir hay onefile cho lần bàn giao đầu, kèm lý do.
4. Cây phát hành Windows dự kiến, chỉ rõ phần bắt buộc phải bàn giao.
5. Báo cáo dự kiến cho CSV mẫu và phép tính tay.
6. Ba ca âm: tệp đầu vào không tồn tại, đơn giá không hợp lệ, đầu ra đã tồn tại.
7. Những điều **chưa thể khẳng định** khi mới có bằng chứng tĩnh.

Không cài công cụ, không build, không chạy mã trong bài thực hành này. Không bổ sung dữ liệu thực hoặc thành phần thực thi không liên quan.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Bảng phân loại:

| Thành phần | Trong bundle? | Ứng dụng ghi vào? | Lý do |
|---|---|---|---|
| `banhang.py` | Có, dưới dạng mã được đóng gói | Không | Là logic sản phẩm, không phải tệp dữ liệu để chỉnh khi dùng |
| `resources/defaults.json` | Có | Không | Mặc định đọc cùng phiên bản ứng dụng |
| `resources/report.txt` | Có | Không | Mẫu báo cáo do nhóm quản lý |
| CSV của nhân viên | Không | Không trong CLI mẫu | Là đầu vào được mở để đọc, nằm ngoài bản phát hành |
| Báo cáo đầu ra | Không | Có, tạo tệp mới khi có `--output` | Là kết quả người dùng cần giữ độc lập với bundle |
| `.venv/` | Không bàn giao nguyên thư mục | Không | Là môi trường phát triển/build; PyInstaller thu thập thành phần cần thiết thay vì gửi cả venv |
| Token môi trường thật | Không | Không trong CLI mẫu | Không cần cho nghiệp vụ CSV và không được chứa trong tài nguyên phân phối |

**Bài 2.** Gọi gốc tài nguyên logic là `R`:

| Tài nguyên | Khai báo sai đặt tại | Mã yêu cầu | Cặp `datas` đúng |
|---|---|---|---|
| JSON | `R/defaults.json` | `R/resources/defaults.json` | `("resources/defaults.json", "resources")` |
| Mẫu | `R/resources/resources/report.txt` | `R/resources/report.txt` | `("resources/report.txt", "resources")` |

Không đổi `RESOURCE_DIR` để khớp hai lỗi khác nhau. CWD không tham gia phép ghép dựa trên `__file__`, nên đổi CWD không làm các đích sai trở thành đúng.

**Bài 3.** Kết quả suy luận từ mã:

| Ca | Nhánh quyết định | Kết quả dự kiến | Tệp đầu ra |
|---|---|---|---|
| Hợp lệ, không có `--output` | `summarize` hoàn tất rồi `print` | Hai dòng hàng, `4 × 7500 + 1 × 18000 = 48000 VND` | Không tạo tệp, ghi báo cáo ra stdout |
| Số lượng BUT là `0` | `quantity <= 0` | Lỗi số lượng phải dương qua `parser.error` | Chưa tới bước mở đầu ra nên không tạo báo cáo |
| Giá BUT là `NaN` | `not price.is_finite()` | Lỗi đơn giá không hữu hạn qua `parser.error` | Chưa tới bước mở đầu ra nên không tạo báo cáo |
| Output đã có | Mở tệp bằng chế độ `"x"` phát sinh `OSError` | Lỗi không tạo được báo cáo qua `parser.error` | Tệp cũ giữ nguyên, không ghi đè |

Báo cáo của ca hợp lệ có ba dòng `BAO CAO BAN HANG`, `So dong: 2`, `Tong tien: 48000 VND`. Ba ca lỗi dự kiến kết thúc bằng lỗi CLI thay vì thông báo thành công; bảng này không phải kết quả chạy thật.

**Bài 4.** Hồ sơ cần trả lời đủ bảy phần trong đề:

- Hai tệp JSON và mẫu văn bản vào `resources/` trong vùng tài nguyên bundle; CSV đầu vào và báo cáo đầu ra nằm ngoài.
- Bản đầu nên dùng onedir để dễ kiểm tra danh mục và hỗ trợ người nhận.
- Trên Windows, cần cả `banhang.exe` và toàn bộ `_internal/` do đợt build hợp lệ tạo ra.
- `__file__` tìm tài nguyên; `--input` và `--output` xác định dữ liệu làm việc. Không hoán đổi hai vai trò.
- Kết quả suy luận là 72000 VND và hai dòng hàng.
- Không có cơ sở ghi “máy sạch đã chạy được”, “không còn cảnh báo” hoặc “mọi nền tảng đều hỗ trợ” khi chưa có bằng chứng thực thi tương ứng.

Ánh xạ phải ghi đủ `resources/defaults.json` → `resources/defaults.json` và `resources/report.txt` → `resources/report.txt` dưới gốc logic; cây Windows dự kiến là `dist/banhang/banhang.exe` cùng `dist/banhang/_internal/`, trong đó có `resources/` và toàn bộ runtime được thu thập. Phép tính tay là `3 × 12000 + 2 × 18000 = 72000`. Với ba ca âm: input không có gây `OSError`; giá `NaN` bị từ chối bởi `is_finite`; output đã tồn tại bị chế độ `"x"` từ chối. Cả ba đi qua `parser.error`, không được ghi là báo cáo thành công. Đây là lý do hồ sơ phải tách kết quả dự kiến khỏi kết quả quan sát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao wheel không phải đơn vị thay thế tương đương cho bundle gửi tới người không cài Python?
2. `__file__`, CWD và `sys.executable` khác vai trò thế nào khi chạy từ nguồn? Đại lượng nào mã mẫu dùng để đọc tài nguyên?
3. Vì sao không dùng tệp mặc định được giải nén bởi onefile làm nơi lưu cấu hình đã sửa của người dùng?
4. Vì sao phải xem xét spec như mã, và vì sao không kỳ vọng mọi cờ CLI ghi đè nội dung spec?
5. Nếu chỉ bàn giao `banhang.exe` của bản onedir, giao ước bàn giao nào bị vi phạm? Vì sao không sửa bằng cách gắn cứng đường dẫn `_internal` trong mã nghiệp vụ?
6. Tính tay ra đúng 72000 VND và đối chiếu đúng `datas` đã đủ để ghi “sẵn sàng phát hành” chưa? Còn thiếu loại bằng chứng gì?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Wheel là gói cho hệ sinh thái cài đặt Python, còn bundle phù hợp chứa thành phần chạy cần thiết cho ứng dụng. Người nhận wheel vẫn cần Python và quy trình phụ thuộc, trái với yêu cầu bàn giao trong bài.
2. `__file__` chỉ vị trí mô-đun, CWD là nơi làm việc do người gọi chọn, còn `sys.executable` ở chế độ nguồn chỉ Python interpreter. Mã mẫu neo tài nguyên theo thư mục chứa `__file__`, nên không suy từ vị trí interpreter hay terminal.
3. Vùng giải nén phục vụ tài nguyên của lần chạy, không phải giao ước lưu trữ bền vững. Mặc định phải chỉ đọc; cấu hình sửa được cần vị trí dữ liệu người dùng ngoài bundle để không mất khi vùng tạm được dọn hoặc khi thay bản ứng dụng.
4. PyInstaller thực thi spec dưới dạng mã Python, vì thế chỉ dùng spec được xem xét. Phần lớn tùy chọn đã nằm trong spec; sửa `datas` hoặc console tại đó để tránh hiểu nhầm rằng cờ CLI không có hiệu lực đã thay đổi cấu hình.
5. Đơn vị bàn giao là toàn bộ `dist/banhang/`, không phải executable đứng riêng; bỏ `_internal/` có thể thiếu runtime và tài nguyên. Gắn cứng bố cục vật lý không bổ sung các tệp bị thiếu và làm mã phụ thuộc một kiểu bundle, trong khi `__file__` giữ giao ước logic.
6. Chưa đủ: đó chỉ là bằng chứng tĩnh về dữ liệu mẫu và ánh xạ. Còn cần kết quả thực thi được phép trên môi trường đích, gồm khởi động, runtime, đường dẫn và quyền thực tế; chưa có thì ghi “chưa xác nhận”, không tự nhận đã đạt.

</details>

## Checklist trước khi xuất bản

Hồ sơ tĩnh đạt yêu cầu mới là điểm khởi đầu. Chỉ đánh dấu khi có bằng chứng đúng loại; các điều kiện kiểm thử thực tế còn để trống trong phạm vi ngoại tuyến của bài. Đợt phát hành thực tế còn cần:

- [ ] Ghi phiên bản ứng dụng, mã nguồn tham chiếu, công cụ build và danh sách phụ thuộc đã giải quyết, không coi một dòng yêu cầu là khóa đầy đủ.
- [ ] Có ma trận hệ điều hành/kiến trúc được hỗ trợ và kết quả kiểm thử thực tế tương ứng, không suy từ máy build sang mọi máy đích.
- [ ] Có danh mục tệp, giấy phép, hướng dẫn sử dụng và cách xác định nguồn phát hành chính thức.
- [ ] Đối chiếu danh mục để xác nhận không có dữ liệu riêng tư, khóa hoặc tệp phát triển lẫn trong bundle.
- [ ] Hoàn tất ký ứng dụng và phê duyệt theo chính sách nền tảng/tổ chức khi áp dụng; ghi rõ lý do nếu không áp dụng.
- [ ] Mô tả cách thay thế toàn bộ bản phát hành, giữ dữ liệu người dùng riêng và quay lại phiên bản trước nếu cần.
- [ ] Ghép đủ hai tài nguyên với đích `resources` và đối chiếu từng tên tệp với phép đọc từ `__file__`, không gắn cứng đường dẫn máy phát triển.
- [ ] Ghi rõ đơn vị bàn giao onedir là toàn bộ `dist/banhang/`; không bỏ runtime được lược trong cây dự kiến.
- [ ] Có ca kiểm tra cho input thiếu, giá không hữu hạn, output đã tồn tại và thư mục không có quyền ghi; ghi kỳ vọng không ghi đè dữ liệu cũ.
- [ ] Tách kết quả suy luận khỏi kết quả quan sát; các ca chưa thực hiện ghi đúng “chưa thực hiện”, gồm kiểm tra từ CWD khác và trên máy đích.

Điểm mấu chốt: **tài nguyên chỉ đọc đi cùng mã; dữ liệu người dùng đi theo giao ước lưu trữ riêng; kết luận phát hành đi theo bằng chứng thực tế**. Chỉ một lệnh PyInstaller hoàn tất chưa chứng minh được cả ba điều đó.

## Tài liệu tham khảo

- [PyInstaller 6.11.1 — Operating Mode](https://pyinstaller.org/en/v6.11.1/operating-mode.html): tra cơ chế phân tích chương trình, khác biệt one-folder/one-file và giới hạn phân phối theo nền tảng.
- [PyInstaller 6.11.1 — Using PyInstaller](https://pyinstaller.org/en/v6.11.1/usage.html): tra tùy chọn `--add-data`, `--console`, `--onedir`, `--onefile` và bố cục thư mục hỗ trợ.
- [PyInstaller 6.11.1 — Run-time Information](https://pyinstaller.org/en/v6.11.1/runtime-information.html): tra ý nghĩa `__file__`, `sys.executable` và vị trí tài nguyên trong bundle.
- [PyInstaller 6.11.1 — Using Spec Files](https://pyinstaller.org/en/v6.11.1/spec-files.html): tra vai trò spec, `datas` và những tùy chọn CLI còn hiệu lực khi dùng spec.
- [PyInstaller 6.11.1 — When Things Go Wrong](https://pyinstaller.org/en/v6.11.1/when-things-go-wrong.html): tra tệp cảnh báo, đồ thị import và cách phân biệt hiện vật chẩn đoán với dữ liệu bàn giao.
