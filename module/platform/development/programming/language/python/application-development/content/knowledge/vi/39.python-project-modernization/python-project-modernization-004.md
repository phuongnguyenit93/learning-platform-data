# Đồng bộ requires-python, Ruff target-version, cấu hình formatter, bộ kiểm tra kiểu và ma trận CI với cú pháp Python đích

> **Trọng tâm bài học:** Đồng bộ mức Python tối thiểu của sản phẩm với metadata, Ruff, formatter, bộ kiểm tra kiểu và thiết kế ma trận CI. **Nguyên tắc cốt lõi:** quyết định giữ hay nâng nền phải đi trước thay đổi công cụ; đối chiếu tĩnh chỉ phát hiện sự nhất quán, không tạo bằng chứng ứng dụng đã chạy tương thích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chỉ ra phiên bản nào là mức tối thiểu của sản phẩm, phiên bản nào là môi trường chạy công cụ.
- Giải thích vì sao formatter thành công hoặc type check thành công chưa đủ để xác nhận khả năng chạy trên Python thấp nhất.
- Đề xuất một thay đổi cấu hình đồng bộ khi giữ hoặc nâng mức Python tối thiểu.
- Đọc ma trận CI và nhận ra những tuyên bố tương thích chưa có bằng chứng.

## Bối cảnh và phạm vi

Một dự án có thể khai báo cài được trên Python 3.11 nhưng lại chứa cú pháp chỉ Python 3.12 mới hiểu. Nếu máy người phát triển và các job kiểm thử đều dùng 3.12, sự lệch này dễ bị bỏ qua. Lỗi xuất hiện ở người dùng đầu tiên chạy đúng phiên bản thấp nhất mà gói đã công bố.

Trong hiện đại hóa dự án Python, cần thống nhất năm lớp: metadata của gói, đích ngôn ngữ của linter, cấu hình formatter, đích phân tích của bộ kiểm tra kiểu và tập môi trường kiểm thử. Bài này đặt chúng vào một tình huống phát triển ứng dụng dòng lệnh. Cách lập luận cũng áp dụng cho mã ứng dụng web, nhưng không thay thế việc kiểm tra tương thích của framework, trình điều khiển cơ sở dữ liệu hoặc máy chủ WSGI/ASGI.

**Phạm vi thực hành:** chỉ đọc và đối chiếu các đoạn mã, TOML, YAML của CLI hư cấu do nhóm sở hữu. Không cài công cụ, không chạy ứng dụng hoặc CI, không tạo workflow hoạt động, không truy cập hạ tầng. Những lệnh được nhắc đến là đầu vào để thảo luận thiết kế, không phải bước cần thực thi trong bài.

## 1. Mỗi lớp trả lời một câu hỏi khác nhau

| Lớp | Giá trị minh họa | Câu hỏi chính |
| --- | --- | --- |
| Metadata đóng gói | `requires-python = ">=3.11"` | Phiên bản Python nào đáp ứng điều kiện của bản phân phối? |
| Đích Ruff | `target-version = "py311"` | Ruff phải lấy mốc ngôn ngữ nào khi đưa ra các quyết định phụ thuộc phiên bản? |
| Formatter | Dấu nháy kép, thụt bằng khoảng trắng | Mã được trình bày theo quy ước nào? |
| Bộ kiểm tra kiểu | `python_version = "3.11"` trong mypy | Chương trình đích được phân tích theo Python nào? |
| Ma trận CI | `"3.11"`, `"3.12"`, `"3.13"` | Những môi trường nào được chọn để thu thập bằng chứng? |
| Môi trường công cụ | Interpreter chạy mypy; bản phát hành Ruff | Công cụ nào đang thực hiện phép kiểm tra? |

Không có phép gán tự động chung cho cả bảng. Chẳng hạn, sửa metadata không tự sửa tham số dòng lệnh của CI. Cập nhật Python trên máy phát triển cũng không tự thay đổi chính sách hỗ trợ của gói.

### 1.1. Metadata là điều kiện tương thích, không phải kết quả kiểm thử

Trường `[project].requires-python` được dùng để ràng buộc phiên bản Python khi lựa chọn gói. Classifier như `Programming Language :: Python :: 3.11` phục vụ phân loại, không thay thế điều kiện này. Metadata không cài interpreter và không sửa mã nguồn. Xem [hướng dẫn pyproject.toml của PyPA](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#requires-python).

Một khai báo `>=3.11` không có cận trên. Nó không tự giới hạn ở phiên bản cao nhất có trong CI. Ngược lại, thêm `<3.14` sẽ loại cả Python 3.14 trở lên khỏi điều kiện cài đặt, chứ không chỉ ghi rằng nhóm chưa kiểm thử chúng. Không thêm cận trên chỉ để làm khoảng phiên bản trông giống một danh sách CI hữu hạn.

### 1.2. Quan hệ cần giữ cho phần mã được phát hành

Gọi:

- **P** là mức Python tối thiểu do sản phẩm công bố.
- **S** là mức thấp nhất hiểu được cú pháp thực sự có trong mã được phát hành.
- **A** là mức thấp nhất cung cấp các API được dùng mà không có phương án tương thích.

Điều kiện thiết kế cần hướng tới là:

```text
P >= max(S, A)
```

Điều kiện này còn chưa tính hết phụ thuộc, hệ điều hành và hành vi khi chạy. Nó hữu ích để tìm mâu thuẫn, không phải công thức chứng minh ứng dụng đúng. Nếu mã chỉ dùng cú pháp cũ nhưng sản phẩm chủ động yêu cầu Python 3.11, không có nghĩa phải hạ metadata xuống phiên bản cũ hơn.

Đối với một cây mã dùng chung, cách cấu hình dễ giải thích là lấy **P làm đích nền của Ruff và mypy**, đồng thời đưa P vào nhánh kiểm thử bắt buộc. Đích thấp hơn P có thể chỉ khiến công cụ bảo thủ hơn, nhưng phải có lý do. Đích cao hơn P dễ cho phép nhóm chấp nhận những thay đổi vượt khỏi cam kết của sản phẩm.

### 1.3. Sơ đồ đối chiếu từ quyết định đến bằng chứng

```mermaid
flowchart TD
    P["Quyết định sản phẩm: giữ Python 3.11"] --> M["Metadata: requires-python >=3.11"]
    P --> R["Ruff và formatter: đích py311"]
    P --> T["mypy: đích 3.11"]
    P --> C["CI dự kiến: có nhánh nền 3.11"]
    M --> S["Đọc cú pháp và API trong mã phát hành"]
    R --> S
    T --> S
    C --> V["Đối chiếu giá trị ma trận với interpreter được chọn"]
    S --> K["Hồ sơ duyệt tĩnh và bằng chứng còn thiếu"]
    V --> K
    K --> E["Chưa kết luận tương thích khi chưa có kết quả thực thi"]
```

Các nhánh song song thể hiện những trách nhiệm độc lập: đổi metadata không tự đổi đích công cụ hay đường truyền ma trận. Hộp cuối là giới hạn của kết quả bài học, không phải yêu cầu kích hoạt một pipeline.

## 2. Tình huống: hiện đại hóa `so-tay-cli` nhưng giữ nền Python 3.11

Nhóm sở hữu một CLI hư cấu tên `so-tay-cli`. Nó nhận các nhãn văn bản từ tham số dòng lệnh, đếm số lần xuất hiện rồi in kết quả. Ứng dụng không có mạng, cơ sở dữ liệu, tác vụ nền hoặc thao tác thay đổi tệp.

Giả định của tình huống:

- Bản đang chuẩn bị được đặt tên minh họa là `0.4.0`.
- Nhóm giữ mức tối thiểu Python 3.11, chưa quyết định nâng lên 3.12.
- Bộ phiên bản dùng để minh họa kiểm thử là CPython 3.11, 3.12 và 3.13 trên một hệ điều hành.
- Đây là tập mẫu hữu hạn của bài học, không phải danh sách Python mới nhất hoặc tuyên bố đã xác nhận mọi môi trường.
- Không dùng cấu hình con, thiết lập đích theo từng tệp hoặc tham số ghi đè đích ngôn ngữ.

Một bản đề xuất ban đầu có các giá trị sau:

| Nơi đọc | Giá trị ban đầu | Đánh giá với quyết định giữ 3.11 |
| --- | --- | --- |
| Metadata | `>=3.11` | Đúng quyết định sản phẩm |
| Ruff | `py312` | Cao hơn nền sản phẩm |
| mypy | `3.12` | Không phân tích theo nền 3.11 |
| CI runtime | Chỉ 3.12 và 3.13 | Bỏ mất phiên bản tối thiểu |
| Editor | Formatter khác với công cụ dùng trong CI | Có nguy cơ tạo thay đổi định dạng qua lại |
| Mã nguồn | Có đề xuất dùng câu lệnh `type` | Cần đối chiếu với nền 3.11 trước khi chấp nhận |

Không nên chọn cách “đồng bộ” bằng việc sửa tất cả thành 3.12 ngay. Điều đó thay đổi đối tượng sử dụng được sản phẩm. Quyết định nghiệp vụ hiện tại là giữ 3.11, nên cấu hình và mã phải đi theo quyết định ấy.

### 2.1. Phân biệt ba dạng tên phiên bản

Cùng mốc Python 3.11 nhưng mỗi công cụ dùng cách biểu diễn riêng:

```text
Metadata:     ">=3.11"     một biểu thức điều kiện
Ruff:         "py311"     một đích Python
mypy:         "3.11"      chuỗi major.minor
CI matrix:    "3.11"      một phần tử chọn môi trường
```

Không sao chép nguyên văn chuỗi `>=3.11` vào mọi trường. Cũng không nhầm `py311` với số phiên bản bản phát hành Ruff. Một bản Ruff có thể hiểu nhiều đích Python.

## 3. Một cấu hình đề xuất có thể đọc và giải thích được

Đây là **phần trích liên quan** của `pyproject.toml` giả định. Nó không bao gồm build backend, khóa phụ thuộc hay toàn bộ cấu hình đóng gói, nên không phải một dự án hoàn chỉnh để cài đặt.

```toml
[project]
name = "so-tay-cli"
version = "0.4.0"
requires-python = ">=3.11"

[project.scripts]
so-tay = "so_tay_cli.cli:main"

[tool.ruff]
target-version = "py311"
line-length = 88
indent-width = 4
preview = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "UP"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"

[tool.mypy]
python_version = "3.11"
files = ["src/so_tay_cli"]
disallow_untyped_defs = true
warn_unused_ignores = true
```

Các bảng của Ruff trong ví dụ dùng cấu trúc được mô tả ở [Configuring Ruff](https://docs.astral.sh/ruff/configuration/). Phần dưới giải thích quyết định của tình huống, không yêu cầu người học chép cấu hình vào một kho thật.

### 3.1. Ruff: ghi rõ đích hay suy ra từ metadata?

`target-version` là mức Python tối thiểu mà Ruff nhắm tới cho các quyết định phụ thuộc phiên bản; nếu khai báo đồng thời với `requires-python`, giá trị đích tường minh được ưu tiên. Vì vậy `py312` không trở nên an toàn cho nền 3.11 chỉ vì metadata vẫn ghi `>=3.11`. Xem [Ruff target-version](https://docs.astral.sh/ruff/settings/#target-version).

Có hai lựa chọn thiết kế:

1. **Ghi rõ như ví dụ:** người đọc nhìn thấy ngay đích của Ruff. Đổi lại, mỗi lần thay mức tối thiểu phải kiểm tra hai nơi.
2. **Dùng khả năng suy ra:** bỏ `target-version` khi cách tìm cấu hình của dự án cho phép Ruff suy ra từ metadata. Ít lặp dữ liệu hơn, nhưng phải hiểu ngữ cảnh tìm cấu hình.

Đừng giả định khả năng suy ra luôn hoạt động giống nhau: khi cung cấp trực tiếp một tệp bằng `--config`, Ruff không suy ra đích bị thiếu theo cơ chế đó. Cấu hình gần tệp nhất và tham số dòng lệnh cũng có thể làm kết quả khác mong đợi. Xem [cơ chế suy ra phiên bản Python của Ruff](https://docs.astral.sh/ruff/configuration/#inferring-the-python-version).

Trong tình huống này, nhóm chọn cách ghi rõ và coi chênh lệch giữa metadata với Ruff là một mục phải phát hiện khi duyệt thay đổi. Đây là lựa chọn có chủ đích, không phải yêu cầu bắt buộc cho mọi dự án.

### 3.2. Linter và formatter không làm cùng một việc

`select` trong ví dụ chủ động chọn một tập luật thay vì dựa vào cảm giác rằng “bật Ruff” đã bao gồm mọi kiểm tra. `I` liên quan đến sắp xếp import, còn `UP` đến các đề xuất hiện đại hóa. Việc chọn luật thuộc linter; formatter có cấu hình riêng. Xem [cách chọn luật của Ruff](https://docs.astral.sh/ruff/linter/#rule-selection).

Các quyết định trình bày của nhóm là: dấu nháy kép, thụt bằng khoảng trắng và kết thúc dòng LF. Mục tiêu là editor và CI cùng đọc một quy ước. Không cần biến từng lựa chọn trình bày thành một lý do nâng phiên bản Python của sản phẩm.

Đích Python của Ruff còn ảnh hưởng lựa chọn định dạng phụ thuộc phiên bản, không chỉ quyết định lint. Vì thế linter và formatter phải dùng cùng đích có hiệu lực cho phần mã dùng chung. Xem [Ruff về đích phiên bản của linter và formatter](https://docs.astral.sh/ruff/settings/#per-file-target-version).

Lưu ý khi thiết kế quy trình:

- `ruff check` và `ruff format --check` là hai phép kiểm tra riêng. Formatter không tự thay thế việc kiểm tra lint.
- Formatter không đảm nhiệm sắp xếp import. Phần đó thuộc linter khi bật luật tương ứng.
- Tránh bật thêm các luật trình bày xung đột với formatter chỉ vì chúng nằm trong một nhóm luật lớn.

Các khác biệt này được mô tả trong [tài liệu Ruff Formatter](https://docs.astral.sh/ruff/formatter/).

`line-length = 88` cũng không có nghĩa mọi dòng dài hơn 88 ký tự chắc chắn được formatter tách. Ví dụ một chuỗi dài không thể tùy tiện bẻ dòng nếu làm thay đổi giá trị. Nếu nhóm muốn kiểm tra riêng độ dài dòng, cần quyết định về `E501` và các ngoại lệ của nó; ví dụ trên không chọn toàn bộ nhóm `E`. Xem [luật E501](https://docs.astral.sh/ruff/rules/line-too-long/).

### 3.3. mypy: đích phân tích khác môi trường đang chạy công cụ

Trong `[tool.mypy]`, `python_version = "3.11"` khai báo phiên bản chương trình đích. Nếu không đặt, mypy mặc định theo interpreter chạy nó. `files` chỉ định phạm vi đầu vào mặc định; ví dụ chọn phần mã được phát hành. `disallow_untyped_defs` yêu cầu chú thích kiểu cho định nghĩa hàm trong phạm vi áp dụng. Xem [cấu hình mypy](https://mypy.readthedocs.io/en/stable/config_file.html).

Đặt đích phân tích không làm interpreter hiện tại biến thành Python 3.11. Cũng không làm môi trường phụ thuộc mới hơn trở thành môi trường người dùng ở nền thấp nhất. Với dự án có thư viện ngoài, phải đối chiếu cả stub và phụ thuộc dành cho môi trường đích. Tham số `--python-version` và việc tìm các gói có kiểu được giải thích riêng trong [mypy command line](https://mypy.readthedocs.io/en/stable/command_line.html#platform-configuration).

Một job phân tích đặt mục tiêu 3.11 và một job thực sự chạy ứng dụng trên 3.11 trả lời hai câu hỏi khác nhau. Không gạch bỏ job thứ hai chỉ vì job thứ nhất được dự kiến sẽ thành công.

## 4. Sản phẩm mẫu: đồng bộ CLI và đọc mã đích

### 4.1. Phần mã phù hợp với quyết định giữ nền 3.11

Đoạn mã minh họa ở `src/so_tay_cli/cli.py` chỉ làm việc với dữ liệu truyền vào:

```python
import sys
from collections.abc import Sequence
from typing import TypeAlias

ReportRows: TypeAlias = list[tuple[str, int]]


def summarize(labels: Sequence[str]) -> ReportRows:
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    return sorted(counts.items())


def main() -> int:
    for label, count in summarize(sys.argv[1:]):
        print(f"{label}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Đọc bằng tay với đầu vào `python`, `api`, `python`, ta dự kiến danh sách tóm tắt là:

```text
[("api", 1), ("python", 2)]
```

Đây là kết quả suy luận từ mã, không phải nhật ký chạy thử. Dữ liệu rỗng cho danh sách rỗng; một nhãn lặp hai lần cho số đếm hai. Những trường hợp đơn giản này giúp nhóm mô tả hành vi cần giữ khi hiện đại hóa, thay vì chỉ quan tâm tên cấu hình.

### 4.2. Cú pháp mới làm thay đổi mức sàn

Một đề xuất thay riêng dòng khai báo alias bằng:

```python
# Phương án dùng cú pháp Python 3.12+, không phù hợp nền 3.11 của tình huống.
type ReportRows = list[tuple[str, int]]
```

Câu lệnh `type` và cú pháp tham số kiểu mới được đưa vào Python 3.12. Chúng không phải lựa chọn cú pháp cho mã phải được Python 3.11 phân tích. Xem [những thay đổi ngôn ngữ của Python 3.12](https://docs.python.org/3/whatsnew/3.12.html#new-features-related-to-type-hints).

Không sửa vấn đề này bằng cách giấu dòng mới trong `if sys.version_info >= (3, 12)` hoặc `if TYPE_CHECKING`. Interpreter phải phân tích cú pháp toàn bộ tệp trước khi chạy điều kiện. Việc trì hoãn đánh giá annotation cũng không bổ sung ngữ pháp mới cho interpreter cũ. Nếu cần một module riêng chỉ dành cho Python mới hơn, đó là thiết kế phân phối và đường import khác, phải được thẩm định riêng, không phải cách chữa mặc định của bài này.

Ngay cả khi đã nâng nền, alias kiểu mới không nhất thiết có cùng hành vi runtime với phép gán alias cũ. Tài liệu của luật [UP040](https://docs.astral.sh/ruff/rules/non-pep695-type-alias/) nêu khác biệt này và đánh dấu phép sửa của luật là unsafe. Vì vậy “đích phiên bản cho phép” vẫn chưa đồng nghĩa “mọi phép sửa đều giữ nguyên hành vi”. Bài học chỉ yêu cầu đọc đề xuất, không áp dụng tự động.

### 4.3. API mới có thể không tạo lỗi cú pháp

Xét một đoạn đề xuất khác:

```python
# Đoạn để phân tích tương thích, không phải phần cần thêm vào CLI.
from itertools import batched

pairs = list(batched(["a", "b", "c"], 2))
```

`itertools.batched` được bổ sung trong Python 3.12. Dòng import có hình thức cú pháp quen thuộc, nhưng API đó chưa có ở thư viện chuẩn Python 3.11. Xem [tài liệu itertools của Python 3.12](https://docs.python.org/3.12/library/itertools.html#itertools.batched).

Như vậy có hai lỗi độc lập cần suy nghĩ:

| Đề xuất | Điểm không tương thích với nền 3.11 | Hướng xử lý khi chưa được nâng nền |
| --- | --- | --- |
| `type ReportRows = list[tuple[str, int]]` | Ngữ pháp Python | Giữ khai báo alias tương thích |
| Import trực tiếp `batched` | Sự hiện diện của API thư viện chuẩn | Không nhận thay đổi, hoặc thiết kế phương án tương thích có kiểm chứng |
| Thay thuật toán đếm | Có thể đổi kết quả dù cú pháp vẫn hợp lệ | Đối chiếu hành vi đã mô tả |

Ruff có thể đưa ra chẩn đoán theo khả năng của bản công cụ và các luật đang bật. Type checker có thể phát hiện nhiều lỗi API qua thông tin kiểu. Không xem bất kỳ kết quả tĩnh riêng lẻ nào là bảo đảm đầy đủ cho hành vi lúc chạy.

### 4.4. Hồ sơ đầu-cuối của sản phẩm mẫu

**Đầu vào:** bản đề xuất `so-tay-cli` 0.4.0 ở mục 2 có Ruff `py312`, mypy `3.12`, thiếu nhánh CI 3.11 và editor dùng formatter khác; quyết định sản phẩm vẫn giữ 3.11. Mã hoàn chỉnh cần duyệt là tệp `cli.py` ở mục 4.1, không phải hai đề xuất không tương thích ở mục 4.2 và 4.3.

**Đầu ra bàn giao của lần duyệt:** một hồ sơ cấu hình và hành vi nhất quán dưới đây, cùng phần TOML ở mục 3 và tệp mã đầy đủ ở mục 4.1. Người học chỉ đọc hồ sơ, không tạo tệp, cài công cụ hoặc thực thi mã.

| Thành phần bàn giao | Quyết định cuối cùng | Căn cứ nghiệm thu tĩnh |
| --- | --- | --- |
| Metadata bản dự kiến | Giữ `requires-python = ">=3.11"` | Không thay cam kết sản phẩm chỉ để hợp đích Ruff đang sai |
| Lint và định dạng | Ruff `py311`; dấu nháy kép, khoảng trắng, LF; editor và CI cùng quy ước | Đối chiếu các bảng Ruff ở mục 3 và nguồn cấu hình có hiệu lực |
| Phân tích kiểu | mypy `python_version = "3.11"` | Không lấy interpreter chạy công cụ làm đích ngầm định |
| Thiết kế runtime CI | Danh sách chuỗi `"3.11"`, `"3.12"`, `"3.13"`; đầu vào chọn Python lấy từ phần tử ma trận | Không còn tình trạng ba nhãn nhưng chỉ chọn cố định 3.13 |
| Mã phát hành | Giữ `ReportRows: TypeAlias = list[tuple[str, int]]` và thuật toán đếm ở mục 4.1 | Không nhận câu lệnh `type` hay import trực tiếp `batched` vào mã nền 3.11 |
| Tuyên bố kết quả | Đã đối chiếu tĩnh; chưa có kết quả runtime, phụ thuộc hoặc metadata artifact | Không biến ý định cấu hình thành chứng nhận phát hành |

Với nhãn đầu vào theo thứ tự `python`, `api`, `python`, tệp mã hoàn chỉnh ở mục 4.1 cho **đầu ra suy luận** sau ở stdout và giá trị trả về của `main()` là `0`:

```text
api: 1
python: 2
```

**Ba lựa chọn thiết kế cần giải thích:**

1. Giữ mức nền 3.11 và sửa đích công cụ xuống theo nó để không loại người dùng 3.11 ngoài quyết định sản phẩm.
2. Giữ thuật toán đếm rồi sắp xếp theo nhãn, vì việc hiện đại hóa cấu hình không được lẫn với thay đổi ý nghĩa dữ liệu hay thứ tự đầu ra.
3. Dùng một quy ước định dạng chung nhưng thiết kế các nhánh runtime riêng, vì định dạng nhất quán và khả năng thực thi trên từng interpreter là hai loại bằng chứng khác nhau.

**Biên và ngoại lệ:** khi không có nhãn, `summarize([])` cho danh sách rỗng, vòng lặp không in dòng nào và `main()` vẫn trả `0` theo phép đọc mã. Nếu người duyệt nhận đề xuất đổi sang câu lệnh `type`, hồ sơ phải ghi không nhận thay đổi đó khi còn giữ nền 3.11; chỉ chuyển sang nhánh nâng nền ở mục 7 sau một quyết định sản phẩm riêng. Các kết quả hành vi nêu ở đây chưa được chạy thử.

## 5. Ma trận CI phải chứa bằng chứng cho mức tối thiểu

Trong thiết kế này, tách các vai trò giúp đọc kết quả rõ hơn:

| Nhóm job dự kiến | Đích hoặc môi trường | Trách nhiệm |
| --- | --- | --- |
| Lint và định dạng | Một môi trường công cụ đã thống nhất; Ruff đích `py311` | Quy tắc mã và định dạng nhất quán |
| Phân tích kiểu nền | mypy đích `3.11` | Phân tích mã theo nền sản phẩm |
| Runtime tests | CPython 3.11, 3.12, 3.13 trong ví dụ | Khi được thực thi sau này, kiểm tra hành vi trên từng môi trường |
| Kiểm tra gói | Artifact và metadata của bản dự định phát hành | Không để cấu hình nguồn và gói phát hành kể hai câu chuyện khác nhau |

Không nhất thiết chạy formatter riêng cho từng phiên bản Python trong ma trận. Định dạng nên do cùng bản công cụ và cùng cấu hình quyết định. Ngược lại, job runtime cần interpreter thực sự tương ứng với từng phần tử ma trận.

### 5.1. Đọc một mảnh cấu hình ma trận

Đoạn YAML sau chỉ là **mảnh `strategy` của một job giả định**, không phải workflow hoàn chỉnh:

```yaml
strategy:
  fail-fast: false
  matrix:
    python-version: ["3.11", "3.12", "3.13"]
```

Trong bước chọn Python đã được nhóm duyệt, giá trị cần truyền tiếp có dạng:

```yaml
with:
  python-version: ${{ matrix.python-version }}
```

GitHub mô tả cách nối giá trị ma trận vào đầu vào của `setup-python` trong [Building and testing Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python#specifying-a-python-version). Hai đoạn trên không có trigger, action, bước cài đặt hay bước chạy và không được dùng để kích hoạt CI trong bài.

Tên `python-version` trong ma trận chỉ là khóa dữ liệu. Nếu bước chọn interpreter vẫn ghi cứng `"3.13"`, ba job mang nhãn khác nhau có thể đều dùng cùng một Python. Phải đọc đường truyền giá trị, không chỉ đếm số phần tử ma trận.

Giữ số phiên bản trong dấu nháy để biểu diễn chúng dưới dạng chuỗi. Viết phiên bản như số thập phân dễ làm mất ý nghĩa, đặc biệt với ví dụ `3.10`: phiên bản Python không phải số thực để làm tròn hoặc so sánh theo giá trị số.

### 5.2. Điều kiện để một nhánh nền có giá trị

Một nhánh mang nhãn 3.11 chỉ hữu ích nếu thiết kế bảo đảm:

1. Interpreter được chọn thực sự thuộc nhánh 3.11.
2. Phần mã và đầu vào được kiểm tra đúng là phần sẽ phát hành.
3. Bộ phụ thuộc dành cho nhánh này đáp ứng nền 3.11, không chỉ tái dùng một môi trường được tạo cho Python mới hơn.
4. Trường hợp kiểm tra có đi qua việc import và hành vi chính của CLI.
5. Nhánh không bị đặt thành tùy chọn rồi bị bỏ qua khi quyết định cho phát hành.

Ở bước đọc tĩnh, ta chỉ xác nhận được rằng cấu hình **có ý định** đáp ứng các điều kiện. Muốn nói một nhánh đã đạt phải có kết quả thực thi tương ứng. Trong bài này không có kết quả đó.

Không dùng việc bỏ nhánh 3.11 hoặc bỏ kiểm tra lỗi làm giải pháp cho một đề xuất mã không tương thích. Nếu nền không còn phù hợp, cần quyết định nâng nền trước, rồi cập nhật các lớp liên quan một cách minh bạch.

### 5.3. Phần tử ma trận cao nhất không phải cận trên của metadata

Với metadata `>=3.11` và ma trận ví dụ 3.11–3.13:

- Có nhánh dành cho phiên bản tối thiểu, không bị lệch ngay ở mức sàn.
- Metadata không loại 3.14 hoặc các phiên bản cao hơn.
- Không được báo rằng mọi Python được metadata cho phép đã được thử.
- Không được diễn giải 3.13 là phiên bản Python mới nhất chỉ từ ví dụ này.

Khi áp dụng cho dự án thật, nhóm phải chọn các nhánh đang hỗ trợ ở thời điểm phát hành và bổ sung bằng chứng theo chính sách của mình. Một kiểm tra tĩnh có thể phát hiện danh sách thiếu nền tối thiểu; nó không tạo được bằng chứng thực thi còn thiếu ở những nhánh khác.

## 6. Quy trình sửa lệch mà không vô tình đổi cam kết

### Bước A: ghi quyết định sản phẩm trước khi sửa công cụ

Với `so-tay-cli`, quyết định là “giữ Python tối thiểu 3.11”. Từ đó lập bảng đích:

```text
Mức tối thiểu đóng gói:  3.11
Đích Ruff tường minh:    py311
Đích mypy:              3.11
Nhánh CI nền:           3.11, bắt buộc trong thiết kế
Các nhánh mẫu bổ sung:  3.12 và 3.13
```

Không suy quyết định sản phẩm từ interpreter tình cờ đang có trên máy. Nếu nhóm muốn dùng cú pháp 3.12, ghi rõ đó là đề xuất thay chính sách, không chỉ là chỉnh formatter.

### Bước B: tìm nguồn cấu hình có hiệu lực

Trong phạm vi kho do nhóm sở hữu, danh sách cần đọc để thẩm định thiết kế gồm:

- `pyproject.toml` và các tệp cấu hình công cụ đã được dự án sử dụng.
- Cấu hình editor hoặc hook có thể mang một formatter khác.
- Định nghĩa job, thư mục làm việc và tham số truyền cho công cụ.
- Các vùng mã bị loại khỏi phạm vi kiểm tra nhưng vẫn xuất hiện trong bản phân phối.

Cấu hình nhìn đúng ở gốc chưa đủ nếu đường chạy thực tế chọn cấu hình khác. Với Ruff, tệp cấu hình gần hơn có thể thay thế cấu hình cha, không tự cộng dồn tất cả thiết lập. Cần dùng quy tắc tìm cấu hình của [Ruff](https://docs.astral.sh/ruff/configuration/#config-file-discovery) để giải thích trường hợp cụ thể, không phỏng đoán rằng mọi tệp TOML đều được gộp.

Trong bài này chỉ đọc các mảnh đã cung cấp; danh sách trên là tiêu chí cho một lần duyệt dự án có ủy quyền, không yêu cầu tìm kiếm máy hoặc dịch vụ khác.

### Bước C: đồng bộ cấu hình rồi mới cân nhắc đổi cú pháp

Thứ tự đề xuất cho tình huống giữ nền:

1. Giữ metadata `>=3.11`.
2. Sửa Ruff từ `py312` về `py311`.
3. Sửa đích mypy từ `3.12` về `3.11`.
4. Bổ sung phần tử 3.11 vào ma trận và kiểm tra đường truyền sang bước chọn interpreter.
5. Thống nhất editor với formatter đã chọn.
6. Không nhận câu lệnh `type` hoặc import API 3.12 trực tiếp vào mã dùng chung.

Tách thay đổi định dạng khỏi thay đổi hành vi khi cần người duyệt phân biệt chúng. Một bản diff đầy dấu nháy hoặc xuống dòng dễ che mất một dòng làm tăng mức Python tối thiểu.

### Bước D: phân biệt kế hoạch kiểm chứng với kết quả đã có

Các phép kiểm tra thường được thiết kế cho một quy trình đã được duyệt có thể bao gồm:

| Nội dung cần xác nhận | Ví dụ giao diện công cụ được nhắc đến | Giới hạn |
| --- | --- | --- |
| Luật mã trên phạm vi dự định | `ruff check src/so_tay_cli` | Không thay kiểm tra hành vi |
| Định dạng không cần sửa | `ruff format --check src/so_tay_cli` | Không đồng nghĩa đã kiểm tra lint |
| Kiểu theo cấu hình nền | `mypy --config-file pyproject.toml` | Không thực thi CLI |
| Hành vi trên Python nền | Job runtime riêng | Chỉ có bằng chứng sau một lần chạy thực sự |
| Điều kiện của gói phát hành | Đọc metadata artifact dự kiến | Không chỉ nhìn tệp cấu hình nguồn |

**Không thực hiện các lệnh hoặc job trên trong bài này.** Kết quả của bài là một bản đối chiếu tĩnh và danh sách bằng chứng còn cần, không phải chứng nhận pipeline đã đạt. Ngay cả các chế độ không sửa mã nguồn của công cụ cũng không nên được hiểu là cam kết không tạo cache hoặc không có tác động phụ nào khi chạy.

### Bước E: quản lý phiên bản công cụ tách khỏi phiên bản ngôn ngữ

Nhóm cần thống nhất bản Ruff, mypy và nguồn cấu hình được dùng giữa editor, hook và CI theo cơ chế quản lý công cụ sẵn có. Không lấy số phiên bản Ruff để suy ra mức Python tối thiểu của ứng dụng. Cũng không tự nâng công cụ trong cùng một thay đổi chỉ vì đang sửa tên đích ngôn ngữ.

Ruff có chính sách phiên bản riêng, bao gồm khả năng thay đổi tập luật hoặc kiểu định dạng ở các lần nâng phiên bản nhất định. Vì vậy cần đọc thay đổi của bản công cụ và duyệt diff thay vì kỳ vọng mọi lần nâng đều không đổi đầu ra. Xem [Ruff Versioning](https://docs.astral.sh/ruff/versioning/).

Ví dụ không chốt một số bản phát hành Ruff hoặc mypy cụ thể, cũng không hướng dẫn tải chúng. Khi áp dụng thật, chọn bản được dự án chấp thuận, kiểm tra nó hỗ trợ các tùy chọn và đích Python dự định dùng, rồi quản lý nhất quán qua quy trình hiện có.

## 7. Nếu thật sự quyết định nâng nền lên Python 3.12

Đây là **nhánh quyết định thay thế**, không cộng dồn với bài tập giữ nền 3.11. Giả sử nhóm đã chấp thuận bỏ hỗ trợ 3.11 vì một nhu cầu sản phẩm rõ ràng. Bảng thay đổi cần xem xét là:

| Thành phần | Sau quyết định nâng nền |
| --- | --- |
| Metadata | `requires-python = ">=3.12"` |
| Ruff tường minh | `target-version = "py312"` |
| mypy | `python_version = "3.12"` |
| Ma trận | 3.12 trở thành nhánh nền; 3.11 không còn là nhánh hỗ trợ bắt buộc của bản mới |
| Mã | Có thể xem xét cú pháp 3.12, nhưng vẫn duyệt hành vi từng thay đổi |
| Phụ thuộc và tài liệu | Kiểm tra yêu cầu của chúng; thông báo nền mới cho người sử dụng |

Nâng nền không buộc phải viết lại tất cả annotation hoặc alias ngay. Ngược lại, việc Ruff không còn phản đối một đề xuất không xác nhận rằng người dùng đã được thông báo hay môi trường triển khai đã sẵn sàng.

Cần phân biệt lịch sử các bản: bản cũ và bản mới có thể có metadata khác nhau. Không mô tả rằng toàn bộ lịch sử dự án chưa từng hỗ trợ 3.11. Khi chuẩn bị phát hành thật, còn cần kiểm tra metadata đầu ra, khả năng dùng gói ở môi trường đích và chính sách tương thích của sản phẩm. Bài tập này không thực hiện phát hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong tình huống |
| --- | --- | --- |
| Metadata `>=3.11` nhưng Ruff đặt `py312` | Đích tường minh cao hơn nền, dễ chấp nhận đề xuất ngôn ngữ người dùng 3.11 không dùng được | Giữ quyết định 3.11, đổi đích Ruff thành `py311`; không nâng metadata để che lỗi |
| mypy không có đích rõ ràng trong khi máy công cụ dùng Python khác nền | Đích có thể đi theo interpreter chạy công cụ, nên kết luận không trả lời câu hỏi về sản phẩm 3.11 | Khai báo `python_version = "3.11"` và đối chiếu cả cấu hình, phạm vi mã, tham số ghi đè |
| Ma trận có 3.11 nhưng bước chọn interpreter cố định 3.13 | Nhãn job bị nhầm với môi trường thực; nhánh mang tên nền không kiểm tra nền | Thay giá trị cố định bằng `${{ matrix.python-version }}` trong phần thiết kế chọn Python |
| Nhận câu lệnh `type` bên trong một điều kiện phiên bản | Nhầm giai đoạn phân tích cú pháp với chạy nhánh; Python cũ vẫn phải đọc ngữ pháp mới | Giữ khai báo `TypeAlias` như mục 4.1 khi nền còn 3.11; không giấu cú pháp mới trong điều kiện |
| Editor dùng formatter khác CI hoặc xem format là lint | Quy tắc định dạng có thể đổi qua lại; import chưa được sắp xếp chỉ vì đã format | Thống nhất công cụ, cấu hình và bản công cụ; tách trách nhiệm lint có luật `I` khỏi formatter |
| Thêm `<3.14` chỉ vì ma trận dừng ở 3.13 | Nhầm phạm vi bằng chứng với điều kiện cài đặt, vô tình loại phiên bản mà chưa có lý do bất tương thích | Giữ `>=3.11` theo giả định; ghi rõ các môi trường chưa có bằng chứng thay vì tự thêm cận trên |

## Bài thực hành

Các bài độc lập và chỉ yêu cầu viết câu trả lời trên giấy hoặc trong phần trả lời của người học; không chỉnh tệp dự án, không chạy Python, Ruff, mypy hoặc CI.

### Bài 1. Đối chiếu một bản đề xuất

Tiếp tục với quyết định **giữ nền 3.11** của `so-tay-cli`. Người duyệt nhận một bản đề xuất có những dữ kiện độc lập sau:

```text
A. requires-python vẫn là >=3.11.
B. Ruff đặt target-version = py312.
C. mypy đặt python_version = 3.11.
D. Ma trận ghi ["3.11", "3.12", "3.13"], nhưng đầu vào chọn interpreter ghi cứng "3.13".
E. Formatter của editor không phải Ruff; CI dự kiến dùng Ruff Formatter.
F. Mã đề xuất thay TypeAlias bằng câu lệnh type.
G. Một ghi chú đề nghị thêm <3.14 vì ma trận chỉ liệt kê đến 3.13.
```

Không chạy hoặc sửa tệp nào. Hãy viết một nhận xét duyệt gồm:

1. Những điểm nhất quán và những điểm mâu thuẫn với quyết định giữ nền.
2. Những thay đổi cấu hình nhỏ nhất cần đề xuất.
3. Một lý do không thể kết luận “đã tương thích” chỉ từ bản cấu hình sau sửa.
4. Câu thông báo kết quả đúng mức độ chắc chắn của việc đọc tĩnh.

### Bài 2. Tìm lệch giữa cấu hình và phạm vi công cụ

Một CLI khác giữ nền 3.11. Bản duyệt cung cấp đủ dữ kiện: metadata là `>=3.11`, Ruff gốc là `py311`, nhưng tham số gọi Ruff trong thiết kế CI ghi đè thành `py312`; mypy đặt `3.11`; editor và CI đều dùng Ruff Formatter cùng bản công cụ. Không có cấu hình con.

Viết bảng năm lớp gồm metadata, Ruff, formatter, mypy và CI. Đánh dấu phần nhất quán, một điểm ghi đè gây lệch và thông tin runtime còn thiếu. Đề xuất đúng một sửa đổi nhỏ nhất cho cấu hình Ruff có hiệu lực; không đổi quyết định sản phẩm.

### Bài 3. Từ chối hai cách che lỗi tương thích

Một ứng dụng giữ nền 3.11 nhận hai thay đổi độc lập: câu lệnh `type ReportRows = list[tuple[str, int]]` đặt trong `if TYPE_CHECKING`, và import trực tiếp `batched` từ `itertools`. Nhóm khẳng định chỉ cần format thành công là nhận được cả hai. Với đầu vào nhãn rỗng, thuật toán gốc vẫn phải không in dòng nào.

Lập bảng ba hàng: lỗi cú pháp, lỗi API và trường hợp dữ liệu rỗng. Với mỗi hàng, ghi điều gì có thể suy luận bằng tay, hướng xử lý giữ nền và điều chưa thể chứng nhận nếu không có bằng chứng runtime. Không viết hoặc chạy phương án thay thế cho `batched`.

### Bài 4. Thiết kế hồ sơ cho một quyết định nâng nền

Trong một ca độc lập, chủ sản phẩm đã chấp thuận chuyển bản tiếp theo từ nền 3.11 sang 3.12. Hiện metadata là `>=3.11`, Ruff là `py311`, mypy là `3.11`, ma trận dự kiến là `"3.11"`, `"3.12"`, `"3.13"`. Editor và CI đã dùng cùng Ruff Formatter; bản công cụ không đổi trong đề bài.

Viết hồ sơ bàn giao gồm bảng thay đổi năm lớp, cách chọn nhánh nền mới và câu thông báo giới hạn bằng chứng. Nêu thêm hai kiểm tra cần lên kế hoạch cho phụ thuộc và artifact khi triển khai quy trình được duyệt sau này. Không tạo workflow hoặc thực hiện phát hành.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1. Đối chiếu một bản đề xuất**

- A và C thể hiện cùng mức nền. B cần đổi thành `py311` trong lựa chọn cấu hình tường minh của tình huống.
- D có danh sách trông đúng nhưng đường truyền sai. Đề xuất dùng giá trị của phần tử ma trận cho bước chọn interpreter, không chỉ đổi nhãn job.
- E cần thống nhất công cụ và cấu hình. Đây là vấn đề tính lặp lại của định dạng, không phải lý do đổi nền Python.
- F không phù hợp với quyết định giữ 3.11; không nhận thay đổi cú pháp này vào mã dùng chung.
- G không có đủ căn cứ: phạm vi đã chọn kiểm thử không tự tạo ra một bất tương thích trên 3.14. Cận trên cần lý do tương thích thực, không chỉ phục vụ hình thức của bảng.
- Sau khi sửa, vẫn thiếu kết quả kiểm tra hành vi, phụ thuộc và metadata artifact. Đọc tĩnh không thể thay các bằng chứng ấy.

Một kết luận phù hợp:

> Bản đề xuất đã được đối chiếu tĩnh với nền Python 3.11. Các điểm cần sửa là đích Ruff, đường truyền phiên bản trong ma trận, cấu hình formatter của editor và đề xuất cú pháp alias. Chưa có kết quả thực thi hoặc xác minh artifact để kết luận bản phát hành tương thích.

**Bài 2. Tìm lệch giữa cấu hình và phạm vi công cụ**

Metadata, formatter và mypy nhất quán với dữ kiện đã cho. Ruff gốc đúng nhưng đích có hiệu lực trong thiết kế CI là `py312` do tham số ghi đè; đổi tham số đó về `py311` là một sửa đổi nhỏ nhất. Có thể bỏ ghi đè để dùng cấu hình gốc trong một lựa chọn khác, nhưng cần nêu rõ lựa chọn. Chưa có dữ kiện về các interpreter runtime và kết quả job nên cột CI phải ghi chưa đủ thông tin, không đánh dấu đạt chỉ vì formatter cùng bản.

**Bài 3. Từ chối hai cách che lỗi tương thích**

| Hàng cần duyệt | Suy luận và hướng xử lý | Giới hạn bằng chứng |
| --- | --- | --- |
| Cú pháp | Python 3.11 không phân tích câu lệnh `type`; `TYPE_CHECKING` không chữa được ngữ pháp. Giữ `TypeAlias` như mã gốc | Không thể coi format thành công ở một môi trường khác là bằng chứng Python 3.11 import được mã |
| API | `batched` là API 3.12 nên không nhận import trực tiếp vào mã nền 3.11 trong đề này | Nếu thiết kế phương án tương thích sau này, vẫn cần bằng chứng riêng cho phương án ấy; bài không tạo hoặc chạy nó |
| Nhãn rỗng | Từ mã gốc suy ra danh sách tóm tắt rỗng, không có dòng stdout, trả về `0`; giữ hợp đồng này khi duyệt | Đây là kết quả đọc tay, chưa phải kết quả kiểm tra hành vi đã chạy |

**Bài 4. Thiết kế hồ sơ cho một quyết định nâng nền**

| Lớp | Sau quyết định nâng nền | Vì sao |
| --- | --- | --- |
| Metadata | `requires-python = ">=3.12"` | Phản ánh mức tối thiểu mới đã được chấp thuận |
| Ruff | `target-version = "py312"` | Phân tích và định dạng theo nền mới |
| Formatter | Giữ quy ước và cùng bản Ruff giữa editor với CI; đọc lại đích có hiệu lực là `py312` | Nâng nền không yêu cầu đổi dấu nháy hoặc tự nâng công cụ |
| mypy | `python_version = "3.12"` | Chương trình đích nay có nền 3.12 |
| CI | 3.12 là nhánh nền bắt buộc trong thiết kế; 3.13 là nhánh bổ sung của ví dụ; không còn coi 3.11 là nghĩa vụ hỗ trợ của bản mới | Bằng chứng nền phải đi theo cam kết mới, không sửa lịch sử hỗ trợ các bản cũ |

Giá trị chọn interpreter phải đi theo từng phần tử ma trận, không ghi cứng 3.13. Hai kiểm tra cần lên kế hoạch là đối chiếu bộ phụ thuộc phù hợp Python 3.12 và đối chiếu metadata của artifact dự định phát hành với cấu hình nguồn. Câu kết luận phù hợp: “Hồ sơ đã được đối chiếu tĩnh theo quyết định nền 3.12; chưa có kết quả thực thi, xác minh phụ thuộc hoặc artifact để kết luận bản phát hành tương thích.” Lý do là cấu hình chỉ mô tả ý định, không tạo ra các kết quả còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không đặt mọi công cụ theo phiên bản Python cao nhất trong CI?
2. Có được dùng công cụ chạy trên Python mới hơn để phân tích mã nền cũ hơn không?
3. Metadata `requires-python = ">=3.11"` có đồng nghĩa mọi Python từ 3.11 trở lên đã được kiểm thử không?
4. Vì sao nhánh ma trận ghi tên 3.11 chưa đủ để khẳng định có bằng chứng runtime trên 3.11?
5. Khi nào việc bỏ `target-version` tường minh có thể là một lựa chọn thiết kế hợp lý, và cần cảnh giác với ngữ cảnh cấu hình nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–5</summary>

1. Vì mã dùng chung vẫn phải phù hợp mức nền thấp nhất được công bố. Môi trường mới hơn là bằng chứng bổ sung, không tự thay thế trách nhiệm với nền thấp nhất.
2. Có thể, nếu bản công cụ hỗ trợ đích đó và cấu hình đúng. Nhưng phải tách giả định về công cụ khỏi bằng chứng runtime, đặc biệt khi có phụ thuộc hoặc stub theo môi trường. Không vì vậy bỏ nhánh kiểm tra nền.
3. Không. Metadata là điều kiện chọn bản phân phối; nó không ghi nhận kết quả kiểm thử. Ma trận hữu hạn chỉ mô tả những môi trường được chọn và còn cần kết quả thực thi tương ứng.
4. Vì đầu vào chọn interpreter có thể ghi cứng phiên bản khác hoặc nhánh không thực sự kiểm tra mã phát hành. Cần đọc đường truyền giá trị, phạm vi mã, phụ thuộc và tính bắt buộc của nhánh, sau đó mới xét kết quả thực thi.
5. Khi dự án chủ động dựa vào khả năng Ruff suy đích từ metadata và đã hiểu cách tìm cấu hình. Cần kiểm tra cấu hình gần tệp, ghi đè dòng lệnh và trường hợp truyền trực tiếp tệp `--config`, vì không thể mặc định mọi ngữ cảnh đều suy ra giống nhau.

</details>

## Checklist nghiệm thu

Checklist này nghiệm thu **hồ sơ đối chiếu tĩnh**, không phải chứng nhận pipeline đã chạy thành công.

- [ ] Ghi một quyết định sản phẩm rõ ràng: giữ 3.11 hoặc nâng 3.12 trong ca độc lập, không cộng dồn hai ca.
- [ ] Đối chiếu `requires-python` với mức tối thiểu đã quyết định và giải thích mọi cận trên nếu có.
- [ ] Kiểm tra đích Ruff có hiệu lực, kể cả tham số ghi đè và ngữ cảnh tìm cấu hình đã được cung cấp.
- [ ] Xác định formatter và quy ước chung giữa editor với CI; không nhầm định dạng với lint hoặc sắp xếp import.
- [ ] Đối chiếu đích mypy với nền sản phẩm thay vì suy từ interpreter chạy công cụ.
- [ ] Đọc cú pháp và API thư viện chuẩn riêng biệt; không dùng điều kiện runtime để che ngữ pháp không được nền hỗ trợ.
- [ ] Kiểm tra thiết kế ma trận có nhánh nền và giá trị chọn interpreter thực sự lấy từ phần tử ma trận.
- [ ] Giữ hợp đồng đếm, sắp xếp và đầu vào rỗng của CLI trong phần mô tả hành vi cần bảo toàn.
- [ ] Liệt kê bằng chứng còn thiếu cho runtime, phụ thuộc và metadata artifact; không đánh dấu những kiểm tra chưa thực hiện là đạt.
- [ ] Xác nhận phạm vi chỉ đọc tĩnh: không cài công cụ, không chạy CLI hoặc CI và không tạo workflow hoạt động.

## Kết luận

Mốc Python tối thiểu là một quyết định sản phẩm phải được phản ánh ở metadata, mã, đích phân tích và thiết kế kiểm thử. Formatter bổ sung tính nhất quán trình bày; nó không nâng hoặc hạ cam kết tương thích thay cho nhóm phát triển.

Với tình huống giữ Python 3.11, cấu hình nền là `>=3.11`, `py311` và `3.11`; ma trận phải có nhánh nền thực chất, không chỉ nhãn. Chỉ sau khi có bằng chứng tương ứng mới được chuyển từ nhận xét “cấu hình đã được đối chiếu” sang kết luận về một bản phát hành đã được kiểm chứng.

## Tài liệu tham khảo

1. [PyPA: Writing your pyproject.toml — requires-python](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#requires-python): tra cứu vai trò điều kiện phiên bản Python của metadata, phân biệt với classifier và kết quả kiểm thử.
2. [Ruff: Configuring Ruff](https://docs.astral.sh/ruff/configuration/): tra cứu cấu trúc bảng cấu hình, cách tìm cấu hình có hiệu lực và cơ chế suy đích Python từ metadata.
3. [Ruff: The Ruff Formatter](https://docs.astral.sh/ruff/formatter/): đối chiếu trách nhiệm formatter với linter, quy ước trình bày và các điểm cần đồng bộ giữa editor với CI.
4. [mypy: The mypy configuration file](https://mypy.readthedocs.io/en/stable/config_file.html): tra cứu `python_version`, phạm vi `files` và các lựa chọn kiểm tra kiểu trong cấu hình dự án.
5. [GitHub Actions: Building and testing Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python#specifying-a-python-version): tra cứu cách biểu diễn phiên bản, ma trận môi trường và truyền phiên bản vào bước chọn Python; bài chỉ đọc thiết kế, không kích hoạt workflow.
6. [Python 3.12: What's New — Type hints](https://docs.python.org/3/whatsnew/3.12.html#new-features-related-to-type-hints): đối chiếu thời điểm bổ sung câu lệnh `type` và cú pháp tham số kiểu để nhận ra thay đổi vượt nền 3.11.
