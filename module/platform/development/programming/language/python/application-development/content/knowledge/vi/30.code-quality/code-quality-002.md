# Chạy `ruff check .` và `ruff check --fix .` với quy tắc lint, import và bước xem diff

> **Trọng tâm bài học:** Dùng Ruff để phát hiện lỗi lint, tổ chức import và giới hạn bản sửa tự động trong mã nguồn học tập có thể đọc hết. **Nguyên tắc cốt lõi:** Xác nhận phạm vi và cấu hình trước, duyệt diff dự kiến trước khi cho phép sửa, rồi đọc diff thực tế và kiểm tra lại thay vì coi hết lỗi lint là đúng chức năng.

## Mục tiêu học tập

- Phân biệt nhiệm vụ của `ruff check`, `ruff check --fix` và `ruff format`.
- Xác định tệp và cấu hình hiệu lực trước khi cho công cụ ghi thay đổi vào nguồn.
- Diễn giải `I001`, `F401`, `F821` và phân biệt quy tắc được kiểm tra với bản sửa được phép áp dụng.
- Đối chiếu diff xem trước với diff thực tế để phát hiện thay đổi ngoài phạm vi đã duyệt.
- Đề xuất cách xử lý lỗi còn lại theo yêu cầu chức năng và ghi bằng chứng mà không nhận đã chạy kiểm thử khi chưa chạy.

Một ứng dụng Python có thể bắt đầu bằng một công cụ dòng lệnh, rồi phát triển thành API, dịch vụ WSGI/ASGI hoặc tác vụ nền. Ở mọi hình thức đó, những lỗi nhỏ như tên chưa được định nghĩa, import thừa và khối import thiếu nhất quán đều làm việc sửa đổi khó kiểm soát hơn. Ruff giúp phát hiện một phần các vấn đề này ngay trên mã nguồn.

Điểm quan trọng không phải là chạy lệnh sửa cho đến khi màn hình hết báo lỗi. Đó là biết **đang kiểm tra tệp nào, áp dụng quy tắc nào, công cụ được phép sửa gì và diff có đúng ý định không**. Bài này xây dựng quy trình:

```mermaid
flowchart TD
    A["Xác nhận nguồn thuộc sở hữu và phạm vi nhỏ"] --> B["Đọc phiên bản và cấu hình hiệu lực"]
    B --> C["Kiểm tra không sửa và đọc chẩn đoán"]
    C --> D["Xem diff dự kiến của bản sửa được phép"]
    D --> E{"Diff đúng phạm vi và giải thích được?"}
    E -->|Không| F["Dừng và thu hẹp phạm vi hoặc làm rõ cấu hình"]
    F --> B
    E -->|Có| G["Áp dụng bản sửa đã duyệt"]
    G --> H["Đọc diff thực tế và xử lý lỗi cần quyết định"]
    H --> I["Kiểm tra lại và ghi bằng chứng bàn giao"]
```

Sau bài học, bạn có thể phân biệt lint với format, bật kiểm tra import một cách tường minh, đọc mã quy tắc, dùng bản sửa an toàn trong phạm vi nhỏ và giải thích vì sao một lần chạy `--fix` vẫn có thể trả về lỗi.

## 1. Phạm vi và điều kiện làm việc

Các tệp minh họa dưới đây là mã học tập do người học tự tạo và sở hữu trong thư mục riêng `ruff-review-lab`. Không dùng kho mã của người khác, thư mục sản xuất, mã tải ngẫu nhiên, cơ sở dữ liệu hay thông tin bí mật. Không cần mạng, API, máy chủ web hoặc tiến trình nền. Hàm ví dụ chỉ xử lý chuỗi và danh sách; `Path` được dùng để lấy tên từ chuỗi đường dẫn, không đọc thư mục thật.

Các lệnh trong bài là hướng dẫn cho môi trường học tập, không phải bản ghi một phiên đã thực thi. Chỉ thực hiện bước có ghi mã nguồn sau khi đã kiểm tra phạm vi và duyệt diff.

Chuẩn bị:

- Ruff đã có sẵn trong môi trường phát triển, với phiên bản được dự án chốt. Bài không yêu cầu tải hay nâng cấp gói qua mạng.
- Ví dụ chọn Python mục tiêu 3.11. Đây là giả định của ví dụ, không phải khẳng định máy đang dùng Python 3.11.
- Có Git để xem thay đổi. Hai tệp mẫu cần được lưu thành một mốc gốc đã theo dõi trước khi sửa, để `git diff` có cơ sở so sánh. Nếu đang có công việc chưa lưu, dùng bản sao riêng thay vì trộn thay đổi.
- Tạm tắt chức năng tự sửa khi lưu của trình soạn thảo trong bài thực hành, nếu có. Nếu một công cụ khác đồng thời sửa tệp, sẽ khó xác định ai tạo ra từng thay đổi.

Trong thư mục mẫu, xác nhận công cụ bằng:

```bash
ruff --version
ruff check --help
```

Ghi lại phiên bản cùng kết quả thực hành. Khi làm việc nhóm, dùng cùng phiên bản ở máy cá nhân và CI. Không suy rằng bản mới hơn sẽ cho chẩn đoán và bản sửa giống hệt: Ruff có chính sách thay đổi quy tắc, tập mặc định và khả năng sửa theo phiên bản. Xem [chính sách phiên bản của Ruff](https://docs.astral.sh/ruff/versioning/).

## 2. Tạo một tình huống nhỏ, có thể đọc hết

Cấu trúc mã học tập chỉ có hai tệp sau; thông tin quản lý Git không được thể hiện:

```text
ruff-review-lab/
├── pyproject.toml
└── report.py
```

### 2.1. Cấu hình tường minh

Nội dung `pyproject.toml`:

```toml
[tool.ruff]
target-version = "py311"
fix = false
unsafe-fixes = false
preview = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
fixable = ["F401", "I001"]
```

Ý định của cấu hình:

| Thành phần | Quyết định trong bài |
| --- | --- |
| `target-version` | Phân tích mã với mức Python mục tiêu đã nêu |
| `fix = false` | Kiểm tra thông thường không tự sửa nguồn |
| `unsafe-fixes = false` | Không bật nhóm bản sửa có thể thay đổi ý nghĩa |
| `preview = false` | Không chủ động dùng hành vi thử nghiệm |
| `select` | Chọn các tiền tố lint cụ thể, trong đó `F` thuộc Pyflakes và `I` thuộc isort |
| `fixable` | Chỉ cho phép tự sửa đối với `F401` và `I001` khi yêu cầu sửa |

`select` quyết định **kiểm tra gì**; `fixable` giới hạn **được tự sửa gì**. Đưa `F821` vào phạm vi kiểm tra không có nghĩa Ruff biết phải tạo biến nào cho ứng dụng. Ngược lại, đưa mã vào `fixable` không tự bật quy tắc đó và không tạo ra một cách sửa khi công cụ chưa hỗ trợ.

Bài chọn bộ quy tắc riêng, không dựa vào suy đoán về tập mặc định của một phiên bản Ruff. Danh sách nguồn gốc quy tắc và ký hiệu khả năng sửa có trong [bảng quy tắc chính thức](https://docs.astral.sh/ruff/rules/). Ý nghĩa các tùy chọn `fix`, `fixable` và các thiết lập liên quan có trong [tham chiếu Settings](https://docs.astral.sh/ruff/settings/).

Không sao chép nguyên cấu hình này đè lên cấu hình của ứng dụng thật. Cấu hình trong dự án còn có thể phục vụ phiên bản Python khác, kiểm thử, mã sinh tự động hoặc yêu cầu tương thích đã được nhóm thống nhất.

### 2.2. Mã nguồn cố ý có lỗi

Nội dung `report.py`:

```python
from pathlib import Path
import os
import json


def build_payload(folder: str, labels: list[str]) -> str:
    return json.dumps(
        {"folder": Path(folder).name, "count": total, "labels": sorted(labels)},
        sort_keys=True,
    )
```

Yêu cầu chức năng của ví dụ:

- `folder` là tên đường dẫn giả, chẳng hạn `samples`.
- `labels` là danh sách nhãn nhận vào.
- Kết quả là chuỗi JSON gồm tên cuối của đường dẫn, số nhãn và danh sách nhãn đã sắp xếp.
- `count` phải bằng số phần tử của `labels`, kể cả nhãn trùng; không phải số nhãn duy nhất.

Mã đang vi phạm yêu cầu vì `total` chưa được định nghĩa. Trong khi đó, `os` không được dùng và khối import chưa được sắp xếp theo cấu hình. Đây là ba vấn đề khác nhau; không nên gom tất cả thành “lỗi định dạng”.

Sau khi lưu hai tệp, tạo mốc gốc Git cho đúng hai tệp đó bằng quy trình quen thuộc của bạn. Trước bước tiếp theo, `git status --short` cần không còn thay đổi nguồn chưa ghi nhận. Đặc biệt, tệp còn ở trạng thái chưa theo dõi sẽ không xuất hiện trong `git diff` thông thường.

## 3. Kiểm tra trước khi cho phép sửa

Đứng tại chính thư mục `ruff-review-lab`, không phải thư mục cha chứa nhiều dự án:

```bash
git status --short
ruff check --show-files .
ruff check --show-settings report.py
ruff check .
```

Dấu `.` là thư mục làm việc hiện tại. Ruff tìm tệp theo phạm vi được cung cấp và quy tắc phát hiện tệp; đừng hiểu nó là “một tệp đang mở”. Dùng `--show-files` để đọc danh sách thực tế, còn `--show-settings` để kiểm tra cấu hình hiệu lực của tệp mẫu. Nếu thấy mã không thuộc thư mục học tập hoặc cấu hình khác mong đợi, dừng trước bước sửa.

Ruff hỗ trợ `pyproject.toml`, `ruff.toml` và `.ruff.toml`. Cấu hình gần tệp có thể quyết định kết quả; không nên suy ra rằng đứng ở gốc kho mã thì mọi tệp đều dùng cùng cấu hình. Các cờ dòng lệnh cũng có thể ghi đè thiết lập. Xem [cơ chế cấu hình và các cờ kiểm tra phạm vi](https://docs.astral.sh/ruff/configuration/).

Với cấu hình mẫu, `ruff check .` là bước phát hiện, không sửa `report.py`. Khi chưa tin cấu hình của một dự án khác, có thể yêu cầu rõ chế độ không sửa:

```bash
ruff check --no-fix .
```

Ruff có thể dùng bộ nhớ đệm của công cụ; “không sửa” ở đây nói về mã nguồn, không phải lời cam kết rằng không có tệp cache nào được tạo.

### Đọc chẩn đoán theo từng vấn đề

Đối với mã mẫu ban đầu, những vấn đề cần quan sát là:

| Mã | Ý nghĩa trong `report.py` | Quyết định cần đưa ra |
| --- | --- | --- |
| `I001` | Khối import chưa được tổ chức đúng | Duyệt việc sắp xếp lại import |
| `F401` | `os` được import nhưng không dùng | Xác nhận đây là import thừa rồi xóa |
| `F821` | Tên `total` chưa được định nghĩa | Sửa theo yêu cầu `count = len(labels)` |

Đây là dự đoán phục vụ đọc hiểu, không phải output đã chạy. Số dòng, vị trí dấu chỉ, cách trình bày và thứ tự thông báo có thể khác theo phiên bản. Khi đọc kết quả thực tế, giữ lại ít nhất đường dẫn, dòng/cột, mã quy tắc và mô tả vấn đề. Đừng chỉ nhìn dòng tổng kết.

Có thể xem giải thích quy tắc mà không chạy ứng dụng:

```bash
ruff rule F401
ruff rule I001
ruff rule F821
```

`F401` kiểm tra import không dùng; trường hợp xuất lại tên công khai cần được xử lý có chủ đích, chẳng hạn khai báo `__all__` hoặc alias xuất lại phù hợp. Không suy từ ví dụ `os` này rằng mọi import bị báo đều có thể xóa khỏi một gói ứng dụng. Xem [tài liệu F401](https://docs.astral.sh/ruff/rules/unused-import/).

`F821` chỉ ra tên chưa được định nghĩa, một nguyên nhân có thể dẫn tới `NameError`. Việc cần khai báo biến, sửa tên hay sửa biểu thức phụ thuộc yêu cầu của chương trình. Xem [tài liệu F821](https://docs.astral.sh/ruff/rules/undefined-name/).

## 4. Xem bản sửa dự kiến rồi mới áp dụng

### 4.1. Không biến kiểm tra thành sửa hàng loạt ngay lập tức

Một lần chạy kiểm tra có thể phát hiện hàng trăm vấn đề trong một ứng dụng lâu năm. Điều đó không có nghĩa phải lập tức chạy sửa toàn bộ. Với bài này, phạm vi đã được giới hạn ở thư mục có hai tệp mẫu và cho phép tự sửa hai mã đã chọn.

Xem trước phần thay đổi có thể thực hiện:

```bash
ruff check --diff --no-unsafe-fixes .
```

Cờ `--diff` hiển thị thay đổi dự kiến mà không ghi bản sửa vào nguồn. Nó ngụ ý chế độ chỉ xử lý phần sửa được, vì vậy **không dùng output của lệnh này làm danh sách đầy đủ mọi lỗi còn lại**. Một diff trống không chứng minh mã đã đạt lint. Cần giữ riêng bước `ruff check .`. Ngữ nghĩa của các cờ này được mô tả trong [CLI chính thức](https://docs.astral.sh/ruff/configuration/#full-command-line-interface).

Đối với tệp mẫu, bản sửa mong đợi về mặt nội dung là xóa `os` và tổ chức lại hai import còn dùng. Một diff minh họa:

```diff
--- a/report.py
+++ b/report.py
@@ -1,6 +1,5 @@
-from pathlib import Path
-import os
 import json
+from pathlib import Path
 
 
 def build_payload(folder: str, labels: list[str]) -> str:
```

Trong diff:

- Dòng bắt đầu bằng `-` là nội dung bị bỏ khỏi bản cũ.
- Dòng bắt đầu bằng `+` là nội dung thêm vào bản mới.
- Dòng không có hai dấu trên cung cấp ngữ cảnh.
- Việc một dòng xuất hiện ở cả phần xóa và thêm có thể là di chuyển, không phải thay đổi cách gọi.

Chưa có dòng nào xử lý `total`. Đó là điều đúng với ranh giới đã đặt ra: công cụ sắp xếp và dọn import, còn con người quyết định nội dung biểu thức đếm.

Trước khi đồng ý áp dụng, trả lời:

1. Chỉ có đúng tệp thuộc phạm vi học tập thay đổi không?
2. Có đúng import không dùng bị bỏ, còn `json` và `Path` vẫn tồn tại không?
3. Thân hàm, tham số và khóa JSON có bị đổi ngoài dự kiến không?
4. Có bình luận quan trọng nào đi kèm dòng bị xóa mà cần giữ lại không?
5. Có thay đổi nào không giải thích được bằng hai mã được phép sửa không?

Nếu một câu trả lời không rõ, chưa áp dụng. Thu hẹp về tệp cụ thể và điều tra thay vì mở thêm quyền sửa.

### 4.2. Áp dụng phần đã duyệt

Trong cấu hình mẫu, `unsafe-fixes` đã tắt và chỉ có hai mã được phép tự sửa. Sau khi duyệt bản xem trước, lệnh trọng tâm của bài là:

```bash
ruff check --fix .
```

Khi muốn thể hiện rõ ranh giới an toàn ngay trên lệnh:

```bash
ruff check --fix --no-unsafe-fixes .
```

Đây là hai cách cho cùng bước trong bối cảnh mẫu, không phải yêu cầu chạy liên tiếp cả hai. `--fix` cho phép ghi thay đổi trực tiếp vào nguồn; nó không chỉ in gợi ý.

Ruff phân loại bản sửa thành safe và unsafe. Mục tiêu của safe fix là giữ nguyên hành vi; unsafe fix có thể đổi hành vi hoặc làm mất bình luận. Phân loại đó không thay thế việc đọc diff, nhất là khi import có vai trò ngoài sự tham chiếu tên đơn giản. Không bật `--unsafe-fixes` chỉ để giảm số lỗi. Xem [cơ chế sửa và mức an toàn của Ruff](https://docs.astral.sh/ruff/linter/#fix-safety).

Sau bước sửa import, tệp dự kiến có dạng:

```python
import json
from pathlib import Path


def build_payload(folder: str, labels: list[str]) -> str:
    return json.dumps(
        {"folder": Path(folder).name, "count": total, "labels": sorted(labels)},
        sort_keys=True,
    )
```

Tệp vẫn còn `F821`. Không phải mọi lỗi lint đều có bản sửa tự động; và không phải mọi bản sửa có sẵn đều được cấu hình cho phép.

### 4.3. Xem diff thực tế ngay sau sửa

Bản xem trước là dự báo trên nội dung tại thời điểm xem. Bản diff sau sửa mới phản ánh thay đổi đang có trong thư mục làm việc:

```bash
git status --short
git diff --stat
git diff -- report.py pyproject.toml
```

Đối chiếu diff thực tế với bản vừa duyệt. `pyproject.toml` không được tự nhiên thay đổi chính sách lint trong quá trình sửa nguồn. Nếu một tệp lạ xuất hiện hoặc thân hàm bị thay đổi, dừng để xác định nguyên nhân.

Không dùng lệnh xóa toàn bộ thay đổi để “làm sạch” khi đang có công việc của người khác. Với bài mẫu có mốc gốc riêng, có thể hoàn nguyên từng đoạn bằng công cụ Git hoặc trình soạn thảo sau khi xem rõ đoạn nào do mình tạo. Lưu lại phần chỉnh tay còn cần dùng trước khi hoàn nguyên.

## 5. Sản phẩm mẫu hoàn chỉnh: sửa phần công cụ không thể quyết định

**Kịch bản đầu-cuối:** Bàn giao bản sửa cho hàm tạo báo cáo JSON trong thư mục `ruff-review-lab` đã giới hạn ở mục 2. Đầu vào cụ thể là `folder = "samples"` và `labels = ["beta", "alpha"]`; mốc gốc có `os` thừa, import sai thứ tự và `total` chưa định nghĩa. Sau các bước kiểm tra, duyệt và sửa import ở mục 3–4, sản phẩm cần bàn giao là toàn bộ `report.py` dưới đây, cùng diff chỉ gồm dọn import và sửa biểu thức đếm; `pyproject.toml` giữ nguyên.

Yêu cầu nói rằng `count` là số phần tử trong danh sách nhận vào. Vì vậy sửa `total` thành `len(labels)`, không tạo biến toàn cục giả hay tắt `F821`:

```python
import json
from pathlib import Path


def build_payload(folder: str, labels: list[str]) -> str:
    return json.dumps(
        {"folder": Path(folder).name, "count": len(labels), "labels": sorted(labels)},
        sort_keys=True,
    )
```

Diff chỉnh tay cần tập trung vào đúng quyết định đó:

```diff
-        {"folder": Path(folder).name, "count": total, "labels": sorted(labels)},
+        {"folder": Path(folder).name, "count": len(labels), "labels": sorted(labels)},
```

Sau khi chỉnh, kiểm tra lại nguồn và diff:

```bash
ruff check --no-fix .
git diff --check
git diff -- report.py pyproject.toml
```

`git diff --check` là kiểm tra bổ sung về vấn đề khoảng trắng trong diff, không phải kiểm thử chức năng của Python.

Các ca để tự đối chiếu hoặc chuyển thành kiểm thử trong dự án:

| `folder` | `labels` | Các trường JSON mong đợi sau khi giải mã |
| --- | --- | --- |
| `samples` | `["beta", "alpha"]` | `folder = "samples"`, `count = 2`, `labels = ["alpha", "beta"]` |
| `samples` | `[]` | `folder = "samples"`, `count = 0`, `labels = []` |
| `samples` | `["a", "a"]` | `folder = "samples"`, `count = 2`, `labels = ["a", "a"]` |

Các giá trị trên được suy ra từ yêu cầu; chúng không phải lời xác nhận đã thực thi kiểm thử. Khi đưa thay đổi vào ứng dụng thật, kiểm thử chức năng theo quy trình sẵn có là một bước độc lập. Lint đạt không xác nhận việc đếm đúng, JSON phù hợp hợp đồng API hay dịch vụ khởi động được.

**Phân tích thiết kế của sản phẩm:**

1. Giữ nguyên chữ ký hàm và ba khóa JSON để việc dọn lint không âm thầm đổi giao diện sử dụng; `sort_keys=True` giữ cách biểu diễn khóa nhất quán.
2. Tách bản sửa import do Ruff đề xuất khỏi biểu thức `len(labels)` do người học quyết định. Điều này giúp người duyệt thấy ranh giới giữa thay đổi cơ học và quyết định theo yêu cầu.
3. Dùng phép đếm số phần tử, không chuyển sang tập hợp, vì nhãn trùng vẫn phải được tính; `sorted(labels)` tạo danh sách đã sắp xếp thay vì sửa danh sách đầu vào tại chỗ.
4. Dùng `Path(folder).name` trên chuỗi đường dẫn giả, không đọc tệp hoặc gọi dịch vụ. Nhờ đó toàn bộ luồng minh họa nằm trong phạm vi thuần xử lý dữ liệu, không cần tài nguyên bên ngoài.

**Nhánh biên và điều kiện bàn giao:** Với danh sách rỗng, giữ đủ ba khóa và trả `count = 0`; với nhãn trùng, giữ cả hai phần tử như bảng trên. Nếu sau bước `--fix` vẫn còn `F821`, chưa coi sản phẩm hoàn tất: cần quyết định biểu thức đếm rồi kiểm tra lại. Không báo đã kiểm thử các ca này chỉ vì đã suy luận được kết quả.

Tách phần dọn import khỏi phần đổi logic trong mô tả thay đổi. Người duyệt nên thấy ngay: “Ruff bỏ import thừa và sắp xếp import; chỉnh tay biểu thức đếm theo số nhãn”. Không trộn một đợt dọn lint với thay đổi cơ sở dữ liệu, điểm cuối API hoặc cấu hình phát hành không liên quan.

## 6. Import, lint và format không phải một việc

### Sắp xếp import là quy tắc lint riêng

`I001` tổ chức import dựa trên thiết lập isort. Thứ tự nhóm thông thường gồm import từ `__future__`, thư viện chuẩn, bên thứ ba, mã của dự án và import tương đối; các nhóm được tách theo cấu hình. Ở ví dụ này chỉ có thư viện chuẩn nên không cần tạo nhóm phụ thuộc bên ngoài. Xem [quy tắc I001](https://docs.astral.sh/ruff/rules/unsorted-imports/).

Trong ứng dụng có bố cục `src/`, việc Ruff nhận diện mô-đun nội bộ có thể cần được cấu hình phù hợp. Nếu import của dự án bị xếp nhầm nhóm, kiểm tra bố cục và cấu hình nguồn trước, không di chuyển import qua lại bằng tay sau mỗi lần công cụ chạy.

### Định dạng mã dùng một lệnh khác

`ruff check --fix .` áp dụng các bản sửa lint được phép, không phải lời yêu cầu định dạng toàn bộ mã. `ruff format` xử lý định dạng; formatter không tự thay thế quy tắc sắp xếp import. Nếu dự án dùng cả hai, chính sách có thể yêu cầu sửa lint/import trước rồi format, sau đó kiểm tra lại. Bài này không mở rộng thay đổi sang định dạng hàng loạt. Xem [Ruff Formatter](https://docs.astral.sh/ruff/formatter/).

### Import có chủ đích cần được giữ có giải thích

Trong mã thực tế, import có thể dùng để xuất lại API của gói hoặc phục vụ cơ chế đăng ký khi nạp mô-đun. Trước khi bỏ một import bị báo không dùng, đọc vai trò của nó trong ứng dụng. Không áp dụng máy móc kết luận từ tệp thuần tính toán sang `__init__.py`, điểm khởi tạo dịch vụ hay mô-đun đăng ký tác vụ.

Nếu ngoại lệ thực sự cần thiết, chọn cơ chế hẹp và có lý do, ví dụ một suppression đúng mã ở đúng vị trí. Không tắt cả nhóm `F` cho toàn dự án để che một import đặc biệt. Trong tệp mẫu không có trường hợp đặc biệt nào: `os` là import thừa được cố ý đặt vào bài.

## 7. Diễn giải kết quả và xử lý tình huống thường gặp

Với `ruff check` thông thường, không dùng cờ thay đổi chính sách mã thoát:

| Mã thoát | Cách hiểu |
| --- | --- |
| `0` | Không còn vi phạm được báo; có thể là không có từ đầu hoặc đã sửa hết |
| `1` | Còn vi phạm |
| `2` | Ruff gặp lỗi chạy, chẳng hạn cấu hình hoặc tùy chọn không hợp lệ |

Sau `--fix`, mã `1` không đồng nghĩa “không sửa được gì”. Tệp có thể đã đổi nhưng vẫn còn lỗi như `F821` trong ví dụ. Luôn đọc diff kể cả khi lệnh không thành công. Với `--diff`, hãy nhớ nó có ngữ nghĩa riêng về thay đổi dự kiến và không đại diện cho toàn bộ vi phạm. Xem [mã thoát của linter](https://docs.astral.sh/ruff/linter/#exit-codes).

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Không thấy báo import lộn xộn nên nghĩ thứ tự đã đúng | Quy tắc `I` có thể chưa bật hoặc tệp đang dùng cấu hình khác; không có cảnh báo chưa chứng minh đã kiểm tra import | Xác nhận `I` hoặc `I001` được bật bằng cấu hình hiệu lực của đúng tệp, thay vì chỉ nhìn tệp cấu hình vừa mở |
| Báo `F401` nhưng `--fix` không bỏ import, rồi bật unsafe để ép sửa | Khả năng sửa còn phụ thuộc `fixable`/`unfixable`, ngữ cảnh và phiên bản; mở rộng quyền có thể đổi hành vi ngoài ý muốn | Đọc tài liệu quy tắc ở phiên bản đã chốt và vai trò import; giữ ngoại lệ có lý do, chỉ xóa khi đã xác nhận thừa |
| Diff xem trước không chứa `F821` nên coi mã không còn lỗi | `--diff` chỉ trình bày bản sửa dự kiến, không phải danh sách đầy đủ vi phạm; tên chưa định nghĩa vẫn còn | Dùng `ruff check --no-fix .` để đọc toàn bộ chẩn đoán; ở mẫu này sửa `total` thành `len(labels)` theo yêu cầu |
| Số lỗi khác máy đồng nghiệp rồi sửa nguồn cho khớp con số | Phiên bản, cấu hình hiệu lực, thư mục chạy, tập tệp hoặc mốc nguồn có thể khác; hai kết quả chưa so sánh được | Đối chiếu đủ các yếu tố đó trước; dùng cùng phiên bản và cùng mốc nguồn rồi mới so chẩn đoán |
| `ruff check .` lại sửa nguồn trong dự án khác | Cấu hình tự sửa hoặc tích hợp trình soạn thảo có thể đang bật; kiểm tra bị biến thành ghi nguồn | Kiểm tra thiết lập `fix`, tắt tác nhân tự sửa đồng thời và yêu cầu `--no-fix` cho bước chỉ phát hiện |
| Diff quá lớn nhưng vẫn áp dụng toàn bộ | Phạm vi quá rộng hoặc trộn thay đổi thủ công khiến người duyệt không giải thích được từng đoạn | Dừng sửa diện rộng, giới hạn về tệp cụ thể và chia nhóm nhỏ; không xóa hàng loạt thay đổi để che diff |
| Báo cấu hình không hợp lệ nhưng coi là nguồn không có lỗi | Ruff chưa kiểm tra thành công; mã thoát `2` không tương đương cổng lint đạt | Sửa cấu hình theo phiên bản đã chốt rồi kiểm tra lại; chỉ diễn giải kết quả khi công cụ chạy hợp lệ |

Ở CI, ưu tiên phát hiện lỗi thay vì tự sửa âm thầm. Chẳng hạn, nếu dự án đã cài Ruff đúng phiên bản và cấu hình báo cáo bình thường:

```bash
ruff check --no-fix .
```

Không dùng `--exit-zero` để làm một cổng chất lượng luôn xanh, không dùng `--fix-only` thay cho kiểm tra đầy đủ, và không lấy việc file được tự sửa trong CI làm bằng chứng thay đổi đó đã được duyệt. Bản sửa nên xuất hiện trong diff mà người phát triển có thể xem và đưa vào thay đổi nguồn một cách có chủ đích.

## Bài thực hành

Bốn bài độc lập dưới đây là bài phân tích trên giấy hoặc trong bản nháp; không cần thực thi Python, Ruff hay áp dụng bản sửa thật để trả lời. Mỗi bộ nguồn là mã học tập lành tính do người học tự tạo và sở hữu trong một thư mục riêng, dùng cấu hình mục 2, không lấy mã ngoài và không truy cập mạng. Những mã chẩn đoán hoặc diff được yêu cầu là **dự đoán**, không phải kết quả chạy.

### Bài 1. Đọc chẩn đoán và tách lint khỏi format

Đầu vào là `names.py` duy nhất bên cạnh `pyproject.toml` mẫu:

```python
import os
from pathlib import Path


def leaf(value: str) -> str:
    return Path(value).name
```

Đầu ra: lập bảng gồm mã quy tắc dự kiến, dòng nguồn liên quan và phần được phép tự sửa; viết diff tối thiểu dự kiến. Nêu có cần dùng formatter để xử lý vấn đề đó không và vì sao. Không thêm yêu cầu đọc thư mục hoặc kiểm tra đường dẫn tồn tại.

### Bài 2. Tách lỗi còn lại khỏi bản sửa an toàn

Đầu vào là `summary.py` độc lập:

```python
import json
import os


def summarize(values: list[int]) -> str:
    return json.dumps({"total": sum(items)})
```

Yêu cầu: `total` là tổng mọi số nhận vào, gồm cả phần tử trùng và số âm; danh sách rỗng cho tổng bằng 0. Đầu ra: liệt kê lỗi trước sửa, mô tả nguồn sau bước chỉ dọn import, rồi đưa toàn bộ hàm sau quyết định thủ công. Ghi giá trị trường `total` mong đợi cho `[2, 2, -1]` và `[]`; giải thích vì sao mã thoát `1` sau `--fix` không chứng minh tệp chưa thay đổi.

### Bài 3. Giữ API khi import có chủ đích

Một gói học tập độc lập có đúng hai tệp nguồn sau. `helpers.py` chứa:

```python
def normalize(value: str) -> str:
    return value.strip().lower()
```

`__init__.py` chứa:

```python
from .helpers import normalize
```

Hợp đồng của gói yêu cầu xuất công khai tên `normalize`. Giả sử kết quả lint ở phiên bản đang dùng báo `F401` cho dòng import trên. Đầu ra: đề xuất toàn bộ `__init__.py` với khai báo xuất lại tường minh bằng `__all__`, nêu vì sao không duyệt diff chỉ xóa dòng import và nêu một điều cần xác minh trước khi cho tự sửa. Không thêm plugin, tác vụ đăng ký hoặc dịch vụ thật.

### Bài 4. Thiết kế bộ bằng chứng duyệt diff

Đầu vào là `labels.py` độc lập đã được Git theo dõi, cùng cấu hình mẫu không có thay đổi:

```python
from pathlib import Path
import json
import os


def describe(names: list[str]) -> str:
    return json.dumps({"names": sorted(names), "count": len(names)}, sort_keys=True)
```

Yêu cầu giữ số phần tử kể cả tên trùng. Diff xem trước dự kiến chỉ dọn import, nhưng bản diff thực tế được đưa cho bạn còn đổi `len(names)` thành `len(set(names))`. Đầu ra: mô tả diff import có thể chấp nhận; đưa quyết định với diff thực tế và một đầu vào chứng minh; thiết kế thứ tự kiểm tra trước/sau và danh sách bằng chứng bàn giao. Ghi rõ phần nào mới là dự đoán và phần nào chưa được chạy, không bịa log đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Dự kiến có `F401` ở `import os`, được phép tự sửa theo `fixable`. Hai import thư viện chuẩn đã đúng thứ tự nên không dự đoán `I001` chỉ vì có import thừa. Diff tối thiểu xóa dòng `import os`, không đổi hàm. Đây là sửa lint về import không dùng, không cần formatter để loại bỏ tên thừa.

2. **Bài 2:** Dự kiến có `F401` cho `os` và `F821` cho `items`. Sau bước sửa tự động chỉ còn `import json` và hàm ban đầu vẫn tham chiếu `items`; vì còn vi phạm nên mã `1` có thể đi cùng một tệp đã được sửa import. Phần hàm sau quyết định theo yêu cầu là:

   ```python
   def summarize(values: list[int]) -> str:
       return json.dumps({"total": sum(values)})
   ```

   Giữ `import json` ở đầu tệp. Trường `total` mong đợi lần lượt là `3` và `0`; không dùng tập hợp vì sẽ loại phần tử trùng. Đây là kết quả suy luận, cần kiểm tra lại riêng nếu thực hiện thay đổi thật.

3. **Bài 3:** Giữ import và công bố tên xuất:

   ```python
   from .helpers import normalize

   __all__ = ["normalize"]
   ```

   Việc không tham chiếu tên ngay trong tệp không đồng nghĩa import vô dụng: người dùng gói cần API xuất lại đó. Trước khi tự sửa, xác minh hợp đồng API và cách phiên bản Ruff đang chốt xử lý `F401` trong `__init__.py`; không duyệt xóa tên chỉ để giảm cảnh báo.

4. **Bài 4:** Bản sửa import dự kiến bỏ `Path`, bỏ `os`, giữ `import json` và không đổi thân hàm. Chưa chấp nhận diff thực tế vì `["a", "a"]` cần `count = 2`, trong khi `len(set(names))` cho 1. Xác định tác nhân tạo đoạn đổi logic và tách hoặc hoàn nguyên riêng đoạn đó sau khi đã giữ an toàn các thay đổi đang có. Trình tự đề xuất: xác nhận mốc Git và phạm vi; ghi phiên bản, cấu hình hiệu lực, danh sách tệp; kiểm tra không sửa; xem diff dự kiến; chỉ khi duyệt mới cho sửa; đọc diff thực tế; kiểm tra không sửa lại và đối chiếu yêu cầu chức năng. Bộ bằng chứng gồm các thông tin phạm vi/cấu hình trên, chẩn đoán trước/sau, diff đã duyệt, lý do chỉnh tay và trạng thái kiểm thử. Vì bài chỉ phân tích, ghi các kết quả là dự đoán và kiểm thử là chưa chạy, không tự ghi lint hoặc chức năng đã đạt.

</details>

## Câu hỏi tự kiểm tra

Dùng chính hai tệp mẫu `report.py` và `pyproject.toml` ở mục 2, không mở rộng sang mã ngoài thư mục học tập:

1. Trước khi yêu cầu sửa, dự đoán các mã liên quan đến khối import và tên `total`.
2. Giải thích vì sao cấu hình kiểm tra nhóm `F`, nhưng chỉ cho tự sửa `F401` trong nhóm đó.
3. Vẽ lại hai trạng thái: sau sửa import và sau sửa biểu thức đếm. Ở mỗi trạng thái, lỗi nào còn tồn tại?
4. Nếu bản xem trước chỉ thay đổi hai dòng import nhưng diff thực tế đổi thêm tham số hàm, bạn có tiếp tục đưa thay đổi vào kho mã không? Cần kiểm tra gì?
5. Một người sửa `total` thành `len(set(labels))`. Lint có thể đạt; yêu cầu chức năng có còn đúng không?
6. Nêu bằng chứng cần giữ khi báo rằng thay đổi đã sẵn sàng cho người khác duyệt.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khối import liên quan `I001`, import `os` liên quan `F401`, tên `total` liên quan `F821`.
2. Kiểm tra rộng giúp phát hiện vấn đề; giới hạn bản sửa giúp kiểm soát phần công cụ được phép ghi. Không đánh đồng phát hiện lỗi với biết ý định nghiệp vụ.
3. Sau sửa import vẫn còn tên chưa được định nghĩa. Sau thay bằng `len(labels)`, ba vấn đề ban đầu đã được xử lý về mặt nội dung; kết quả thật vẫn cần được xác nhận bằng bước kiểm tra lại với môi trường đã chốt.
4. Chưa tiếp tục. So sánh với mốc gốc, kiểm tra thay đổi từ trình soạn thảo hoặc người khác và tách phần ngoài dự kiến trước khi duyệt.
5. Không. Danh sách `["a", "a"]` phải có `count = 2`; lấy số phần tử của tập hợp cho kết quả 1. Đây là ví dụ lỗi yêu cầu mà lint không quyết định thay bạn.
6. Giữ phiên bản Ruff, cấu hình và phạm vi đã dùng, kết quả kiểm tra trước/sau, diff có thể đọc hết, lý do cho chỉnh tay và kết quả kiểm thử chức năng nếu đã thực hiện. Không ghi kiểm thử “đạt” khi chưa chạy.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi tệp được xét là nguồn học tập tự sở hữu trong đúng thư mục riêng; không có bí mật hoặc nguồn sản xuất.
- [ ] Ghi phiên bản Ruff đã chốt và Python mục tiêu; không so kết quả của hai phiên bản như thể cùng môi trường.
- [ ] Đối chiếu danh sách `--show-files` với phạm vi dự kiến và kiểm tra cấu hình hiệu lực của tệp cần sửa.
- [ ] Xác nhận bộ quy tắc kiểm tra gồm `F`, `I` như chủ đích; phân biệt `select` với `fixable` và giữ unsafe tắt.
- [ ] Có mốc nguồn được Git theo dõi cho tệp sẽ sửa, hoặc bản sao riêng đã kiểm soát; không bỏ sót tệp chưa theo dõi khi xem diff.
- [ ] Giữ chẩn đoán kiểm tra không sửa trước thay đổi, không dùng diff trống thay cho bằng chứng lint sạch.
- [ ] Duyệt từng đoạn diff dự kiến: chỉ đúng import thừa được bỏ, import cần dùng và bình luận quan trọng được giữ.
- [ ] So diff thực tế với bản đã duyệt; cấu hình, chữ ký hàm và thân hàm không đổi ngoài ý định đã giải thích.
- [ ] Xử lý `F821` theo yêu cầu chức năng; đối chiếu cả danh sách rỗng lẫn phần tử trùng, không che lỗi bằng suppression rộng.
- [ ] Sau thay đổi thật, lưu kết quả kiểm tra lại và kiểm tra khoảng trắng; ghi riêng trạng thái kiểm thử chức năng, dùng “chưa chạy” nếu chỉ mới suy luận.

## Ghi nhớ

Nguyên tắc cần mang sang dự án thật: **kiểm tra trước, xem trước, sửa có giới hạn, đọc diff thực tế, rồi xác nhận lại**. Ruff giảm công việc lặp lại, còn trách nhiệm về thay đổi nguồn và hành vi ứng dụng vẫn cần một quy trình duyệt rõ ràng.

## Tài liệu tham khảo

- [Ruff Configuration](https://docs.astral.sh/ruff/configuration/) — Tra cơ chế phát hiện tệp/cấu hình và ý nghĩa các cờ CLI như `--no-fix`, `--diff`, `--show-files`.
- [Ruff Settings](https://docs.astral.sh/ruff/settings/) — Tra `select`, `fixable`, `fix`, `unsafe-fixes` và Python mục tiêu khi giới hạn chính sách kiểm tra/sửa.
- [Ruff Rules](https://docs.astral.sh/ruff/rules/) — Tra mã quy tắc, nguồn gốc và khả năng sửa; dùng các mục `F401`, `F821`, `I001` để giải thích chẩn đoán trong bài.
- [Ruff Linter](https://docs.astral.sh/ruff/linter/) — Tra phân loại safe/unsafe fix và mã thoát để diễn giải đúng kết quả sau khi sửa.
- [Ruff Formatter](https://docs.astral.sh/ruff/formatter/) — Tra phạm vi của formatter và quan hệ với linter, tránh nhầm định dạng với sắp xếp import.
- [Ruff Versioning](https://docs.astral.sh/ruff/versioning/) — Tra chính sách thay đổi theo phiên bản để thống nhất kết quả giữa máy phát triển và CI.
