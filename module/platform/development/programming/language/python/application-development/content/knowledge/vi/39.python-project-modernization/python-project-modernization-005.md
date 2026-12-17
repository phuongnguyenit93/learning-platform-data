# Thực hành nâng cú pháp bằng quy tắc UP của Ruff hoặc pyupgrade, xem diff từng nhóm và chạy kiểm thử hành vi để phát hiện thay đổi runtime

> **Trọng tâm bài học:** tách các đề xuất nâng cú pháp Python thành từng nhóm `UP` và đối chiếu mỗi diff với hợp đồng dữ liệu, ngoại lệ, metadata của ứng dụng. **Nguyên tắc cốt lõi:** cú pháp mới hoặc lint sạch không chứng minh hành vi đã được bảo toàn; chỉ kết luận trong phạm vi bằng chứng thực sự có, và hoãn nhóm chưa rõ tương thích.

## Mục tiêu học tập

- Chọn mốc Python tối thiểu theo phạm vi ứng dụng, không theo phiên bản mới nhất trên máy cá nhân.
- Tách đề xuất nâng cú pháp thành từng nhóm có lý do độc lập.
- Đọc diff để phát hiện thay đổi vượt phạm vi, kể cả thay đổi annotation.
- Phân biệt kiểm tra tĩnh, dự đoán hành vi và bằng chứng từ một lần kiểm thử thực sự.

Hiện đại hóa cú pháp nên tạo ra những thay đổi nhỏ, giải thích được và có hợp đồng hành vi để đối chiếu. Một ứng dụng Python có thể dùng chung hàm nghiệp vụ cho công cụ dòng lệnh, API, tác vụ nền hoặc dịch vụ WSGI/ASGI. Nếu chỉ nhìn số cảnh báo giảm, ta có thể bỏ sót việc thông báo trả về, kiểu dữ liệu hoặc metadata mà lớp tích hợp đang sử dụng đã thay đổi.

Bài này chọn **Ruff với một số quy tắc `UP`**, thay vì chạy nhiều công cụ nối tiếp. Mục tiêu là đọc đề xuất nâng cú pháp theo từng nhóm, xác định điều phải giữ nguyên và thiết kế kiểm thử hành vi tương ứng.

> **Phạm vi thực hành:** chỉ phân tích tĩnh mã tổng hợp do người học sở hữu. Tất cả mã, lệnh và diff dưới đây là minh họa, chưa được thực thi. Không có lần chạy Ruff, pyupgrade, formatter hay kiểm thử nào được báo cáo trong bài. Không ghi lại mã nguồn mẫu bằng công cụ, không sửa CI, không gọi API, cơ sở dữ liệu, máy chủ hay dịch vụ bên ngoài. Các kết quả hành vi đều là **kỳ vọng, chưa chạy**.

## 1. Xác định hợp đồng trước khi chọn quy tắc

### Ba lớp quyết định khác nhau

| Lớp | Câu hỏi phải trả lời | Ví dụ trong bài |
| --- | --- | --- |
| Khả năng ngôn ngữ | Cú pháp mới được phép trên mốc nào? | Ví dụ đặt mốc tối thiểu Python 3.11 |
| Phạm vi chuyển đổi | Nhóm quy tắc nào đang được xem xét? | `UP025` trước, rồi mới đến nhóm khác |
| Hợp đồng ứng dụng | Người gọi có quan sát thấy khác biệt không? | Chuỗi thông báo, danh sách, ngoại lệ, annotation |

`target-version` của Ruff là mốc Python tối thiểu mà mã phải hỗ trợ. Nó không cài Python, không đổi trình thông dịch đang dùng và không chứng minh một ứng dụng sẽ chạy đúng. Bài dùng `py311` như một giả định học tập đã chốt, không phải đề xuất nâng môi trường của dự án thật. [Tài liệu CLI của Ruff](https://docs.astral.sh/ruff/configuration/#full-command-line-interface).

Trong dự án thật, cần đối chiếu mốc này với khai báo hỗ trợ Python, môi trường CLI, web worker, tác vụ nền và nơi đóng gói ứng dụng. Một thành phần còn cần mốc thấp hơn là lý do dừng nhóm chuyển đổi chưa tương thích, không phải lý do âm thầm nâng mốc của cả dự án.

### Safe fix vẫn cần người đọc

Ruff phân biệt fix `safe` và `unsafe`. Fix an toàn được thiết kế để giữ hành vi; fix không an toàn có thể đổi hành vi hoặc làm mất chú thích. Đây là phân loại của công cụ, không phải bằng chứng kiểm thử của ứng dụng. Không bật unsafe fixes để làm hết cảnh báo trong bài này. [Cơ chế fix safety của Ruff](https://docs.astral.sh/ruff/linter/#fix-safety).

## 2. Mã đầu vào tự chứa và dữ kiện đối chiếu

Giả sử nhóm đang duy trì hàm tạo nội dung thông báo. Hàm chỉ làm việc với danh sách chuỗi trong bộ nhớ. Tên `notice_demo.py` bên dưới là **tên tệp giả định để đọc ví dụ**, không phải một tệp đã được tạo hoặc thay đổi.

Giả định của ví dụ:

- Python tối thiểu là 3.11; các tên dựng sẵn như `int` không bị định nghĩa lại.
- `names` là danh sách chuỗi, `limit` là số nguyên theo hợp đồng đầu vào.
- Hàm bỏ tên trắng, cắt khoảng trắng hai đầu, giữ thứ tự và tên trùng.
- `limit` âm gây `ValueError`; `limit` bằng không trả danh sách rỗng.
- Hàm không sửa danh sách đầu vào và không thực hiện I/O.
- Không có thư viện đọc annotation trong tình huống gốc. Nếu gắn hàm vào một framework, phải đánh giá lại giả định này.

**Trước hiện đại hóa, mã minh họa chưa chạy:**

```python
from typing import Dict, List

DEFAULT_LABEL = u"Danh sách"


def build_notice(names: List[str], limit: int = 2) -> Dict[str, object]:
    if limit < 0:
        raise ValueError("limit must be non-negative")

    cleaned = []
    for name in names:
        text = name.strip()
        if text:
            cleaned.append(text)

    selected = cleaned[:limit]
    count = int(0)
    for _ in selected:
        count += 1

    message = "{}: {} mục".format(DEFAULT_LABEL, count)
    return {
        "message": message,
        "items": selected,
        "count": count,
    }
```

Hàm cố ý có vài cách viết cũ để đọc diff. Không gộp việc thay vòng lặp bằng `len`, đổi tên biến, thêm kiểm tra đầu vào hoặc thiết kế lại kiểu trả về vào lần nâng cú pháp này. Những thay đổi đó có lý do riêng và cần được đánh giá riêng.

### Hợp đồng hành vi dùng làm mốc

**Toàn bộ bảng là kết quả kỳ vọng, chưa chạy.**

| Đầu vào | Kết quả hoặc ngoại lệ kỳ vọng | Điều cần bảo vệ |
| --- | --- | --- |
| `names=[" An ", " ", "Bình", "Chi"]`, `limit=2` | `items=["An", "Bình"]`, `count=2`, `message="Danh sách: 2 mục"` | Lọc trước khi giới hạn; giữ tiếng Việt |
| `names=[]`, `limit=2` | `items=[]`, `count=0`, `message="Danh sách: 0 mục"` | Nhánh rỗng |
| `names=["An"]`, `limit=0` | `items=[]`, `count=0` | Không coi số không là thiếu tham số |
| `names=[" Lan ", "Lan"]`, `limit=5` | `items=["Lan", "Lan"]`, `count=2` | Không tự loại trùng |
| `names=[" An "]`, `limit=1` | Danh sách đầu vào vẫn là `[" An "]` | Không làm biến đổi dữ liệu của người gọi |
| `names=["An"]`, `limit=-1` | `ValueError`, thông báo `limit must be non-negative` | Loại và nội dung ngoại lệ |

Không dùng phiên bản sau chuyển đổi làm nguồn sinh đáp án cho chính nó. Bảng hợp đồng phải được quyết định trước khi xem bản sau. Nếu cần thay đổi hợp đồng, đó là thay đổi chức năng, không còn là nâng cú pháp thuần túy.

## 3. Chia nhóm và đọc đề xuất, chưa áp dụng

`ruff check` là lệnh kiểm tra lint; nhóm mã `UP` gắn với các quy tắc bắt nguồn từ pyupgrade. Trong bài chỉ chọn mã cụ thể, không giả định mọi quy tắc `UP` đều thích hợp cho ứng dụng. [Tài liệu Ruff linter](https://docs.astral.sh/ruff/linter/), [danh sách quy tắc Ruff](https://docs.astral.sh/ruff/rules/).

Kế hoạch xem xét:

| Nhóm | Quy tắc | Biến đổi được phép | Điều giữ ngoài nhóm |
| --- | --- | --- | --- |
| A | `UP025` | Bỏ tiền tố Unicode `u` dư trong chuỗi | Không đổi nội dung hay encoding |
| B | `UP018` | Rút gọn lời gọi dựng literal dư thừa | Không bỏ chuyển kiểu dữ liệu đầu vào |
| C | `UP032` | Đổi `.format` đơn giản thành f-string | Không đổi thông báo hoặc đưa thêm lời gọi hàm |
| D | `UP006` | Dùng generic của collection chuẩn | Không tự đổi cách đánh giá annotation |

### Sơ đồ ra quyết định cho từng nhóm

Đây là luồng lập kế hoạch và review, không phải những bước đã được chạy trong bài. Nhánh chưa có bằng chứng quay về trạng thái chờ, không đi thẳng tới phát hành.

```mermaid
flowchart TD
    A["Chốt mốc Python và hợp đồng gốc"] --> B["Chọn một nhóm UP"]
    B --> C["Đọc diff minh họa của nhóm"]
    C --> D{"Có thay đổi ngoài phạm vi?"}
    D -->|Có| E["Tách hoặc loại đề xuất ngoài nhóm"]
    E --> B
    D -->|Không| F["Lập ca đối chiếu dữ liệu và ngoại lệ"]
    F --> G{"Có người đọc annotation?"}
    G -->|Có hoặc chưa rõ| H["Bổ sung kế hoạch kiểm tra metadata"]
    G -->|Không| I["Ghi kết luận review và bằng chứng còn thiếu"]
    H --> I
    I --> J["Chờ lượt kiểm chứng được phép trước khi phát hành"]
```

### Lệnh tham khảo chỉ để hiểu quy trình

**Các lệnh dưới đây chưa chạy; không phải nhật ký hay yêu cầu thực thi trong bài.** Nếu tên tệp giả định không tồn tại, không thể lấy các lệnh này làm bằng chứng kiểm tra.

```bash
ruff check --isolated --target-version py311 --select UP025,UP018,UP032,UP006 --no-fix notice_demo.py
ruff check --isolated --target-version py311 --select UP025 --diff --no-unsafe-fixes notice_demo.py
```

`--isolated` bỏ qua tệp cấu hình; ở đây dùng để minh họa độc lập, không phải thay thế cấu hình của dự án thật. `--select` chọn quy tắc. `--no-fix` không áp dụng fix. `--diff` xuất đề xuất mà không ghi lại tệp mã nguồn, nhưng ngầm dùng chế độ `--fix-only`: **diff rỗng không đồng nghĩa không còn vi phạm**. Luôn tách lượt chẩn đoán khỏi lượt xem bản sửa đề xuất. [Tham chiếu CLI chính thức](https://docs.astral.sh/ruff/configuration/#full-command-line-interface).

Để hình dung các lượt tiếp theo, chỉ thay `UP025` trong lệnh thứ hai bằng `UP018`, `UP032`, rồi `UP006`. Không thêm formatter hoặc một nhóm lint không liên quan vào giữa. Với quy trình thật, ghi lại phiên bản công cụ, phạm vi tệp, mốc Python và cấu hình có hiệu lực; kết quả ở phiên bản khác có thể không giống cách trình bày trong bài.

Các diff sau là **bản đề xuất biên soạn để học**, không phải output Ruff đã thu được. Chúng chỉ nêu phần có ý nghĩa của từng nhóm; thứ tự, khoảng trắng và việc dọn import của output thực tế có thể khác. Không có lời khẳng định công cụ đã tạo hoặc áp dụng chính xác các hunk này.

## 4. Đọc từng diff và đặt câu hỏi hành vi

### Nhóm A: bỏ tiền tố Unicode dư với `UP025`

`UP025`, tên `unicode-kind-prefix`, nhận diện tiền tố `u` trong chuỗi. Chuỗi văn bản Python 3 vốn là Unicode nên không cần tiền tố này. [Tài liệu `UP025`](https://docs.astral.sh/ruff/rules/unicode-kind-prefix/).

**Diff trước/sau dự kiến, chưa áp dụng:**

```diff
-DEFAULT_LABEL = u"Danh sách"
+DEFAULT_LABEL = "Danh sách"
```

Khi đọc, đối chiếu toàn bộ ký tự giữa hai dấu nháy. Chữ `á`, khoảng trắng và chữ hoa phải giữ nguyên. Bỏ `u` không có nghĩa là đổi chuỗi sang `bytes`, đổi chuẩn hóa Unicode, bỏ dấu tiếng Việt hoặc sửa encoding tệp.

**Đối chiếu kỳ vọng, chưa chạy:** trường `message` vẫn là `str` và vẫn có giá trị `Danh sách: 2 mục` cho ca hai tên. Không chấp nhận một diff đồng thời làm thành `Danh sach` vì đó là thay nội dung người dùng nhìn thấy.

### Nhóm B: literal thay cho lời gọi dư với `UP018`

`UP018`, tên `native-literals`, kiểm tra những lời gọi dư tới các kiểu dựng sẵn như `str`, `int`, `float`, `bool`, `bytes`, `complex`. Tài liệu cũng lưu ý fix có thể bị phân loại unsafe nếu làm mất chú thích. Vì vậy không suy ra mọi vị trí của cùng một quy tắc đều có mức an toàn giống nhau. [Tài liệu `UP018`](https://docs.astral.sh/ruff/rules/native-literals/).

**Diff trước/sau dự kiến, chưa áp dụng:**

```diff
-    count = int(0)
+    count = 0
```

Ở vị trí này, đầu vào của lời gọi là literal nguyên `0`; không có chuyển đổi dữ liệu nhận từ CLI hoặc API. Theo giả định không che khuất tên `int`, đây là việc bỏ một lớp viết dư.

Đừng tổng quát thành “bỏ mọi `int(...)`”. Một đoạn khác như `limit = int(raw_limit)` có nhiệm vụ chuyển chuỗi thành số; bỏ nó là thay chức năng. Tương tự, `str(value)` với dữ liệu bất kỳ không tương đương việc bỏ lời gọi rồi giữ nguyên `value`.

**Đối chiếu kỳ vọng, chưa chạy:** `count` vẫn là số nguyên, nhánh rỗng vẫn bằng không và mỗi phần tử được chọn vẫn tăng bộ đếm một lần. Vòng lặp không đổi trong nhóm này. Nếu xuất hiện thêm thay đổi cách đếm, tách nó ra khỏi đề xuất.

### Nhóm C: biểu thức định dạng rõ hơn với `UP032`

`UP032`, tên hiện dùng trong tài liệu là `str-format`, xét các lời gọi `str.format` có thể viết bằng f-string; không phải trường hợp nào cũng có fix. [Tài liệu `UP032`](https://docs.astral.sh/ruff/rules/str-format/).

**Diff trước/sau dự kiến, chưa áp dụng:**

```diff
-    message = "{}: {} mục".format(DEFAULT_LABEL, count)
+    message = f"{DEFAULT_LABEL}: {count} mục"
```

Hãy đánh dấu hai giá trị được nội suy: `DEFAULT_LABEL` là chuỗi, `count` là số nguyên tính sẵn. Không có hàm lấy dữ liệu, cập nhật trạng thái hay truy vấn trong biểu thức định dạng này. Dấu hai chấm và từng khoảng trắng là một phần của thông báo cần giữ.

Quy trình đọc diff phải khắt khe hơn khi một biểu thức có lời gọi hàm, cùng giá trị được dùng nhiều lần hoặc trường định dạng đặc biệt. Khi đó cần xem lại số lần đánh giá, thứ tự đánh giá và kiểu đối tượng. Không tự viết lại các trường hợp phức tạp cho giống f-string chỉ vì ví dụ đơn giản có vẻ tương đương.

**Đối chiếu kỳ vọng, chưa chạy:** cả ca không tên và ca nhiều tên giữ đúng chuỗi đầu ra. Nếu chuỗi được lớp CLI in ra, cần phân biệt nội dung chuỗi với ký tự xuống dòng do lớp in thêm. Nếu lớp API dùng nó làm trường JSON, so sánh giá trị trường trước; chỉ so sánh toàn bộ chuỗi JSON khi đó là hợp đồng thật của ứng dụng.

### Nhóm D: annotation collection với `UP006`

`UP006`, tên `non-pep585-annotation`, liên quan đến generic của collection chuẩn, ví dụ `List[str]` thành `list[str]`. PEP 585 đưa khả năng này vào Python 3.9. [Tài liệu `UP006`](https://docs.astral.sh/ruff/rules/non-pep585-annotation/), [PEP 585](https://peps.python.org/pep-0585/).

**Diff trước/sau dự kiến tại mốc Python 3.11, chưa áp dụng:**

```diff
-def build_notice(names: List[str], limit: int = 2) -> Dict[str, object]:
+def build_notice(names: list[str], limit: int = 2) -> dict[str, object]:
```

Diff này chỉ mô tả chữ ký; không cam kết `UP006` sẽ xử lý import theo một cách cụ thể. Sau khi annotation không còn dùng `Dict` và `List`, việc xử lý import dư cần được đọc riêng. Bài không chạy một nhóm dọn import để che khuất việc đang đánh giá annotation.

Có hai kết luận phải tách biệt:

1. Với thân hàm này, mục tiêu là không đổi dictionary, danh sách hay ngoại lệ được tạo ra.
2. Biểu diễn annotation **có thể quan sát được và đã thay đổi**. Không được nói toàn bộ đối tượng hàm hoàn toàn giống bản cũ.

Một thư viện sinh schema, bộ kiểm tra kiểu lúc chạy hoặc bộ đăng ký tác vụ có thể đọc annotation. Nếu ứng dụng có thành phần như vậy, việc kiểm thử thân hàm đơn thuần chưa đủ. PEP 585 mô tả generic lưu thông tin kiểu để truy xuất lúc chạy; do đó cần biết ai đang đọc thông tin đó. [PEP 585, thông tin kiểu ở runtime](https://peps.python.org/pep-0585/#parameters-to-generics-are-available-at-runtime).

Không thêm `from __future__ import annotations` để ép vượt qua câu hỏi tương thích. Tài liệu `UP006` nêu rằng trên các mốc trước 3.9, future import có thể làm quy tắc được xét, trong khi thư viện đọc annotation lúc chạy vẫn có nguy cơ không tương thích; `keep-runtime-typing` là một tùy chọn liên quan. Bài này không cần cơ chế đó vì đã giả định mốc 3.11. [Điều kiện và độ an toàn của `UP006`](https://docs.astral.sh/ruff/rules/non-pep585-annotation/).

Đừng gộp các đổi mới typing khác vào nhóm D. Chẳng hạn `Union[int, str]` sang `int | str` là nhánh PEP 604, được hỗ trợ từ Python 3.10; nó không phải `UP006`. Với tài liệu Ruff hiện tại, `UP007` xét `typing.Union`, còn `typing.Optional` được xét bởi `UP045`. [PEP 604](https://peps.python.org/pep-0604/), [tài liệu `UP007`](https://docs.astral.sh/ruff/rules/non-pep604-annotation-union/).

## Sản phẩm mẫu: bản đề xuất hoàn chỉnh cho hàm thông báo

**Kịch bản đầu-cuối:** người duy trì nhận đúng hàm tổng hợp ở mục 2, mốc Python 3.11, không có thành phần đọc annotation và không che khuất tên dựng sẵn. Đầu vào chính là `names=[" An ", " ", "Bình", "Chi"]`, `limit=2`. Sau khi review riêng A, B, C, D, người duy trì biên soạn bản mã ứng viên dưới đây để đối chiếu với hợp đồng đã chốt. Đây là sản phẩm văn bản đầy đủ, **chưa tạo tệp mã nguồn, chưa áp dụng fix và chưa chạy**.

```python
DEFAULT_LABEL = "Danh sách"


def build_notice(names: list[str], limit: int = 2) -> dict[str, object]:
    if limit < 0:
        raise ValueError("limit must be non-negative")

    cleaned = []
    for name in names:
        text = name.strip()
        if text:
            cleaned.append(text)

    selected = cleaned[:limit]
    count = 0
    for _ in selected:
        count += 1

    message = f"{DEFAULT_LABEL}: {count} mục"
    return {
        "message": message,
        "items": selected,
        "count": count,
    }
```

Import `Dict, List` được bỏ trong bản biên soạn vì không còn vị trí sử dụng. Đây là quyết định dọn import riêng đã chỉ rõ, **không phải cam kết rằng `UP006` tự tạo thay đổi này**. Bản ứng viên không phải output thu được từ Ruff hoặc pyupgrade.

**Sản phẩm đối chiếu kèm theo, tất cả đều là kỳ vọng chưa chạy:**

| Ca đầu vào | Giá trị hoặc ngoại lệ phải giữ |
| --- | --- |
| `([" An ", " ", "Bình", "Chi"], 2)` | `{"message": "Danh sách: 2 mục", "items": ["An", "Bình"], "count": 2}`; danh sách gốc không đổi |
| `([], 2)` | `{"message": "Danh sách: 0 mục", "items": [], "count": 0}` |
| `(["An"], 0)` | `{"message": "Danh sách: 0 mục", "items": [], "count": 0}` |
| `(["An"], -1)` | `ValueError("limit must be non-negative")`, không trả dictionary |

**Phân tích thiết kế:**

1. Giữ nguyên thứ tự lọc rồi cắt danh sách: tên trắng không chiếm chỗ trong giới hạn hai mục. Đổi thứ tự hai bước sẽ là thay đổi chức năng, không thuộc các nhóm `UP` này.
2. Giữ nguyên vòng lặp đếm, tên biến và cấu trúc dictionary: người review truy được mỗi thay đổi về đúng nhóm, không phải đồng thời đánh giá một thuật toán mới.
3. Dùng hai giá trị đã tính sẵn trong f-string và giữ nguyên tiếng Việt, dấu hai chấm, khoảng trắng: việc review tập trung vào cách viết, không làm lẫn thay đổi thông báo của CLI/API.
4. Tách quyết định annotation khỏi dữ liệu trả về: mốc 3.11 và giả định không có người đọc annotation cho phép đề xuất D trong tình huống này, nhưng không biến nó thành bằng chứng tương thích với framework khác.

**Nhánh ngoại lệ và điểm dừng:** với `limit=-1`, bản ứng viên vẫn phải ném đúng `ValueError` trước khi xử lý tên; không đổi thành danh sách rỗng để làm kết quả dễ chấp nhận hơn. Nếu sau review phát hiện bộ sinh schema đang đọc annotation, giữ nguyên đề xuất A–C để phân tích riêng, hoãn D và lập kế hoạch đối chiếu metadata với thành phần đó. Trạng thái cuối của case vẫn là **đã có bản ứng viên và bảng kỳ vọng, chưa có kết quả thực thi để phát hành**.

## 5. Thiết kế lượt kiểm thử hành vi cho từng nhóm

Một lượt kiểm tra có giá trị phải chỉ ra **đã kiểm tra phiên bản nào, đầu vào nào và quan sát điều gì**. Kết quả lint, kể cả không còn cảnh báo, không trả lời đủ các câu hỏi đó.

### Đặc tả kiểm thử tối thiểu

Đoạn sau là **mã đặc tả kỳ vọng, chưa chạy**. Nó chỉ dùng hàm tổng hợp và dữ liệu trong bộ nhớ; không phải tệp kiểm thử đã được tạo. Các phép kiểm tra sẽ cần được thực hiện trên bản gốc và bản sau từng nhóm trong một lượt thực hành có cho phép thực thi riêng.

```python
names = [" An ", " ", "Bình", "Chi"]
original = names.copy()
result = build_notice(names, limit=2)

assert result == {
    "message": "Danh sách: 2 mục",
    "items": ["An", "Bình"],
    "count": 2,
}
assert names == original
assert type(result["message"]) is str
assert type(result["items"]) is list
assert type(result["count"]) is int

assert build_notice([], limit=2) == {
    "message": "Danh sách: 0 mục",
    "items": [],
    "count": 0,
}
assert build_notice(["An"], limit=0)["items"] == []
assert build_notice([" Lan ", "Lan"], limit=5)["items"] == ["Lan", "Lan"]

try:
    build_notice(["An"], limit=-1)
except ValueError as exc:
    assert str(exc) == "limit must be non-negative"
else:
    raise AssertionError("expected ValueError")
```

Các phép so sánh kiểu ở đây là chủ đích của hợp đồng minh họa, không phải quy tắc dùng `type(...) is ...` cho mọi ứng dụng. Chúng giúp phát hiện trường hợp giá trị vẫn so sánh bằng nhau nhưng kiểu trả về đã khác.

Không thay expected thành giá trị mới chỉ để làm bài kiểm tra qua. Khi kết quả khác, cần xác định bản gốc đã vi phạm hợp đồng từ trước hay đề xuất mới làm thay đổi hành vi. Bất kỳ điều chỉnh chức năng nào cũng cần quyết định riêng.

### Thứ tự kiểm chứng khi được phép thực thi sau này

Trong một môi trường thử nghiệm độc lập đã được cho phép, quy trình cần có các điểm dừng sau. **Bài hiện tại chỉ lập kế hoạch, không thực hiện các bước chạy.**

1. **Mốc gốc:** kiểm tra hợp đồng trên mã gốc và các phiên bản Python ứng dụng cam kết hỗ trợ. Nếu chưa có kết quả gốc, ghi “chưa có bằng chứng”, không ghi “đã ổn”.
2. **Sau nhóm A:** kiểm tra chuỗi Unicode và các ca đầu ra chính. Chỉ kết luận về nhóm A khi không có thay đổi của nhóm khác xen vào.
3. **Sau nhóm B:** kiểm tra kiểu và giá trị bộ đếm, đặc biệt nhánh rỗng.
4. **Sau nhóm C:** kiểm tra chính xác nội dung thông báo với số không, một và nhiều phần tử.
5. **Sau nhóm D:** kiểm tra hợp đồng dữ liệu như trên, đồng thời kiểm tra thành phần thực sự đọc annotation nếu ứng dụng có thành phần đó.
6. **Tích hợp cuối:** đối chiếu toàn bộ các ca trên tổ hợp được chấp nhận. Các nhóm riêng lẻ đúng chưa tự chứng minh tổ hợp đúng.

Nên giữ nguyên phiên bản phụ thuộc và dữ liệu thử trong các lần so sánh, để khi có khác biệt ta không phải đoán nó đến từ nâng cú pháp hay nâng thư viện. Không thay môi trường, cơ sở dữ liệu, framework web và cú pháp cùng một lượt.

### Kiểm tra annotation phải đúng người tiêu thụ

Với nhóm D, không mặc định so sánh nguyên văn `__annotations__` rồi sửa snapshot cho giống bản mới. Trước hết hỏi hệ thống đang cần thông tin gì:

| Thành phần giả định | Điều cần kiểm tra trong một lượt thực thi được phép | Cách hiểu khác biệt |
| --- | --- | --- |
| Hàm thuần túy không đọc annotation | Dữ liệu trả về và ngoại lệ theo hợp đồng | Chưa cần mở dịch vụ để kiểm tra hàm |
| Thành phần đọc kiểu đã chuẩn hóa | Kiểu gốc và tham số phần tử mà nó thực sự sử dụng | Biểu diễn khác chưa chắc làm thay đổi ý nghĩa nó cần |
| Thành phần lưu chuỗi annotation làm giao diện | Chuỗi metadata và cách nó được dùng | Có thể là thay đổi giao diện, cần quyết định riêng |
| Lớp tích hợp sinh schema | Schema và hành vi xử lý mẫu dữ liệu thuộc sở hữu | Không suy ra tương thích chỉ từ một lần gọi hàm |

Bảng này là kế hoạch đánh giá, không khẳng định có framework nào trong bài đã được kiểm tra. Khi thiếu thông tin về người tiêu thụ annotation, có thể tạm giữ nguyên nhóm D và tiếp tục phân tích các nhóm A đến C. Không cần ép mọi đề xuất vào cùng một lần thay đổi.

## 6. Đọc kết quả và dừng đúng chỗ

### Không trộn ba loại kết quả

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Chẩn đoán liệt kê một quy tắc | Công cụ thấy một mẫu thuộc quy tắc đó | Có fix phù hợp và an toàn cho ứng dụng |
| Diff có một thay đổi nhỏ | Có đề xuất để người đọc xem xét | Đề xuất đã được áp dụng hoặc kiểm thử |
| Một nhóm đặc tả có đáp án dự kiến | Đã xác định điều muốn giữ nguyên | Các phép kiểm tra đã được thực thi |
| Một lần kiểm thử thực sự qua ở một môi trường | Các ca đã chạy không phát hiện khác biệt ở môi trường đó | Mọi đầu vào và mọi phiên bản Python đều đúng |

Với `ruff check` thông thường, mã thoát mặc định `0` biểu thị không còn vi phạm, `1` biểu thị có vi phạm, `2` biểu thị lỗi như cấu hình hoặc tùy chọn không hợp lệ. Cần đọc cùng chế độ đã chọn, nhất là `--diff`, thay vì diễn giải một mã thoát thành kết quả kiểm thử nghiệp vụ. [Mã thoát Ruff](https://docs.astral.sh/ruff/linter/#exit-codes).

## Lỗi thường gặp và cách sửa

- **Biểu hiện: có chẩn đoán nhưng không thấy hunk tương ứng.** **Nguyên nhân/hệ quả:** có thể không có bản sửa phù hợp hoặc đề xuất không nằm trong nhóm fix đang được phép; coi diff rỗng là hết lỗi sẽ bỏ sót vi phạm. **Cách sửa:** xem tài liệu quy tắc và chế độ fix, tách kết luận chẩn đoán khỏi đề xuất. Không bật unsafe fixes theo phản xạ.
- **Biểu hiện: diff sửa cả phần không thuộc nhóm.** **Nguyên nhân/hệ quả:** phạm vi thay đổi bị trộn khiến không truy được nguồn hồi quy. **Cách sửa:** thu hẹp phạm vi và đọc lại. Không chấp nhận đổi chuỗi thông báo, thuật toán đếm hay xử lý lỗi trong một nhóm bỏ tiền tố chuỗi.
- **Biểu hiện: lỗi đã tồn tại ở mốc gốc nhưng bị gọi là hồi quy mới.** **Nguyên nhân/hệ quả:** thiếu kết quả gốc hoặc không đối chiếu cùng đầu vào sẽ quy trách nhiệm sai cho nhóm `UP`. **Cách sửa:** ghi rõ lỗi có từ trước, giữ riêng việc sửa chức năng; không trình bày lỗi đó là bằng chứng nhóm nâng cú pháp gây hồi quy.
- **Biểu hiện: chỉ nhánh rỗng khác.** **Nguyên nhân/hệ quả:** giá trị khởi tạo, giới hạn hoặc kiểu dữ liệu có thể đã đổi; chỉ nhìn ca nhiều tên sẽ bỏ lọt sai lệch này. **Cách sửa:** đối chiếu `names=[]` và `limit=0`, tập trung vào giá trị khởi tạo, giới hạn và kiểu dữ liệu; không vội đổ lỗi cho encoding hoặc framework.
- **Biểu hiện: dữ liệu đúng nhưng metadata khác.** **Nguyên nhân/hệ quả:** người đọc chỉ xem dictionary, bỏ qua biểu diễn annotation mà lớp tích hợp có thể dùng, nên kết luận tương thích quá sớm. **Cách sửa:** xác định thành phần đọc metadata và hợp đồng của nó. Có thể cần hoãn nhóm annotation dù các nhóm khác được chấp nhận.
- **Biểu hiện: chưa có môi trường kiểm thử thích hợp nhưng báo sẵn sàng phát hành.** **Nguyên nhân/hệ quả:** đánh đồng review tĩnh với kết quả chạy làm mất dấu bằng chứng còn thiếu trên các phiên bản hỗ trợ. **Cách sửa:** giữ trạng thái chưa kiểm chứng, liệt kê các lượt chạy cần có khi được phép. Bản đề xuất vẫn có ích cho việc review nhưng chưa đủ cơ sở phát hành.

Khi một nhóm có vấn đề, bỏ riêng đề xuất của nhóm đó khỏi bản dự kiến, không xóa hay khôi phục hàng loạt thay đổi không thuộc sở hữu của mình. Tách nhóm tốt ngay từ đầu giúp việc quyết định giữ hay hoãn không kéo theo thay đổi ngoài phạm vi.

### Nếu chọn pyupgrade thay cho Ruff

pyupgrade là công cụ nâng cú pháp có tài liệu riêng. Các cờ như `--py311-plus` thể hiện mốc ngôn ngữ cho những chuyển đổi tương ứng; tài liệu cũng nêu tùy chọn `--keep-runtime-typing` cho các chuyển đổi typing trong ngữ cảnh future annotations. Không lấy cờ `--select` hoặc `--diff` của Ruff rồi mặc định áp dụng cho pyupgrade. [Kho tài liệu chính thức của pyupgrade](https://github.com/asottile/pyupgrade).

Trong bài này, dùng Ruff thuận tiện cho việc chỉ đích danh từng mã quy tắc. Nếu quy trình của nhóm đã chọn pyupgrade, vẫn cần các ranh giới như trên: biết mốc Python, đọc các thay đổi theo nhóm ý nghĩa và đối chiếu hành vi. Không chạy cả hai công cụ nối tiếp rồi gán toàn bộ diff cho một công cụ, vì khi đó khó quy nguồn một khác biệt.

## Bài thực hành

Dùng đúng mã tổng hợp và giả định ở mục 2. Mỗi bài là một nhiệm vụ đọc độc lập; chỉ viết đáp án trên giấy hoặc trong phần trả lời, **không tạo tệp mã nguồn, không chạy công cụ hay kiểm thử**. Các bài đi từ nhận diện thay đổi đến lập kế hoạch và tổng hợp bằng chứng.

1. **Phân loại bốn diff:** đầu vào là A–D ở mục 4. Viết bốn dòng, mỗi dòng nêu quy tắc, phần thay đổi và lý do vì sao nằm trong phạm vi nâng cú pháp; chỉ rõ nhóm nào còn phải xét metadata.
2. **Phát hiện thay đổi chức năng:** với dữ kiện `raw_limit="2"` từ CLI, một người đề nghị gộp diff sau vào nhóm B. Viết quyết định chấp nhận/từ chối và nêu kiểu, giá trị của `limit` trước/sau dự kiến, giải thích tác động nếu truyền nó vào `build_notice`.

```diff
-limit = int(raw_limit)
+limit = raw_limit
```

3. **Lập ma trận đối chiếu:** đầu vào là bảng hợp đồng ở mục 2 và bốn nhóm A–D. Tạo bảng bốn hàng, mỗi hàng chọn ít nhất hai ca, nêu kết quả kỳ vọng cần quan sát và lý do chọn. Với D, bổ sung điều cần hỏi về người tiêu thụ annotation; không ghi các ca là đã chạy.
4. **Đánh giá bằng chứng thiếu:** dữ kiện duy nhất là một diff minh họa rỗng, không có nhật ký chẩn đoán hay kết quả kiểm thử. Một người nói “không còn diff tức là kiểm thử đã qua”. Nêu hai điểm sai và viết một câu kết luận phù hợp với dữ kiện này.
5. **Xử lý rủi ro tích hợp:** ứng dụng giả định mới có lớp đọc chữ ký hàm để sinh schema, nhưng chưa biết lớp đó hỗ trợ annotation mới ra sao. Lập quyết định giữ/hoãn cho A–D, nêu hai đầu ra phải đối chiếu khi có lượt kiểm chứng được phép và điều kiện để xem xét lại nhóm bị hoãn.
6. **Tổng hợp bàn giao:** dùng dữ kiện đã review A–D nhưng chưa áp dụng sửa, chưa chạy bất kỳ kiểm thử nào. Viết bảng bốn hàng, mỗi hàng gồm nhóm, thay đổi dự kiến, bằng chứng hiện có và bằng chứng còn thiếu. Kết thúc bằng hai câu phân biệt đề xuất với kết quả chạy, không tuyên bố đủ điều kiện phát hành.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** A/`UP025` giữ nguyên chuỗi Unicode, chỉ bỏ tiền tố dư. B/`UP018` trong mã gốc chỉ rút gọn literal `int(0)` thành `0`, không đổi thuật toán đếm. C/`UP032` đổi cách biểu đạt nội suy với hai giá trị đơn giản thành f-string. D/`UP006` đổi `List`/`Dict` thành generic chuẩn; D cần đánh giá thêm metadata và người tiêu thụ annotation vì chữ ký hàm có thể được đọc lúc chạy.
2. **Bài 2:** từ chối. Trước diff, `limit` dự kiến là số nguyên `2`; sau diff nó vẫn là chuỗi `"2"`. Khi truyền chuỗi vào hàm, phép `limit < 0` không còn đáp ứng hợp đồng số nguyên và dự kiến gây `TypeError`, thay vì trả thông báo hai mục. Phép chuyển kiểu là chức năng đầu vào, không phải lời gọi literal dư; vì thế không được tổng quát hóa từ `int(0)` sang mọi `int(...)`.
3. **Bài 3:** một ma trận hợp lệ là:

   | Nhóm | Hai ca và kết quả kỳ vọng | Lý do |
   | --- | --- | --- |
   | A | Ca chính có `message="Danh sách: 2 mục"`; nhánh rỗng có `message="Danh sách: 0 mục"` | Bảo vệ tiếng Việt và kiểu `str` ở các giá trị đếm khác nhau |
   | B | Nhánh rỗng có `count=0`; ca chính có `count=2`, đều kiểu `int` | Bảo vệ giá trị khởi tạo và tăng đếm |
   | C | Nhánh rỗng có `message="Danh sách: 0 mục"`; ca tên trùng có `message="Danh sách: 2 mục"` | Bảo vệ nội suy, dấu và khoảng trắng khi số lượng thay đổi |
   | D | Ca chính giữ dictionary; `limit=-1` giữ đúng `ValueError` và thông báo | Bảo vệ dữ liệu và ngoại lệ, nhưng chưa đủ kết luận metadata |

   Với D còn phải hỏi có bộ sinh schema, bộ đăng ký tác vụ hoặc thư viện nào đọc annotation không, và nó dùng biểu diễn nào. Nhánh rỗng và ca có tiếng Việt hữu ích cho A và C; nhánh rỗng và ca nhiều tên hữu ích cho B. D cần ca dữ liệu cộng với kế hoạch kiểm tra thành phần đọc annotation nếu có, không chỉ ca đầu ra. Mọi kết quả trong bảng vẫn là kỳ vọng chưa chạy.
4. **Bài 4:** thứ nhất, không có diff chỉ nói về đề xuất sửa trong chế độ đang dùng; vẫn có thể còn chẩn đoán không có fix. Thứ hai, công cụ lint không thực hiện các ca kiểm thử nghiệp vụ. Kết luận phù hợp: “Chưa thấy đề xuất trong diff được cung cấp; chưa có bằng chứng về chẩn đoán đầy đủ hoặc kết quả kiểm thử.”
5. **Bài 5:** hoãn D khi chưa biết người tiêu thụ annotation. A, B, C vẫn có thể được phân tích độc lập, nhưng cũng chưa được coi là đã kiểm thử. Hai đầu ra cần đối chiếu là dictionary/ngoại lệ theo hợp đồng và schema do thành phần tích hợp tạo ra trên cùng dữ liệu thuộc sở hữu. Chỉ xem xét lại D sau khi xác định khả năng hỗ trợ của thành phần đó và có bằng chứng đối chiếu trên môi trường hỗ trợ, vì kết quả hàm đúng chưa chứng minh schema tương thích.
6. **Bài 6:** bảng bàn giao có thể viết như sau:

   | Nhóm | Thay đổi dự kiến | Bằng chứng hiện có | Còn thiếu |
   | --- | --- | --- | --- |
   | A | Bỏ tiền tố `u` | Diff biên soạn, hợp đồng chuỗi | Kết quả gốc và sau A cho các ca chuỗi |
   | B | `int(0)` thành `0` | Diff biên soạn, hợp đồng bộ đếm | Kết quả gốc và sau B cho số không/nhiều tên |
   | C | `.format` thành f-string | Diff biên soạn, hợp đồng thông báo | Kết quả gốc và sau C cho nội dung thông báo |
   | D | `List`/`Dict` thành `list`/`dict` | Diff biên soạn, giả định không có người đọc annotation | Kết quả dữ liệu và xác nhận giả định tích hợp; kiểm tra metadata nếu có người đọc |

   Trạng thái trung thực ở cuối bài: “Đã đọc các diff minh họa và xác định hợp đồng đối chiếu. Chưa áp dụng bản sửa, chưa chạy kiểm thử và chưa có bằng chứng đủ để phát hành.” Tách bằng chứng hiện có khỏi phần còn thiếu ngăn việc biến một bản review thành báo cáo chạy thành công.

</details>

## Câu hỏi tự kiểm tra

1. `target-version=py311` có cài hoặc chọn trình thông dịch Python 3.11 cho ứng dụng không? Vì sao vẫn cần biết các môi trường hỗ trợ?
2. Phân loại fix `safe` khác gì bằng chứng kiểm thử hành vi của chính ứng dụng?
3. Bỏ tiền tố `u` trong chuỗi có cho phép bỏ dấu tiếng Việt hoặc đổi giá trị sang `bytes` không? Nêu ranh giới cần giữ.
4. Vì sao dictionary trả về giống nhau chưa đủ chứng minh thay đổi annotation tương thích?
5. Có thể dùng nguyên cờ `--select` và `--diff` của Ruff khi chuyển sang pyupgrade không? Cần tra cứu điều gì trước?
6. Vì sao cần đối chiếu cả bản tổ hợp cuối, dù từng nhóm riêng lẻ đã có kết quả kiểm chứng trong một lượt thực thi được phép?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Đây là mốc cú pháp tối thiểu cho công cụ phân tích, không phải lệnh quản lý trình thông dịch; môi trường CLI, web và tác vụ nền vẫn phải hỗ trợ cú pháp đã chọn.
2. `Safe` là phân loại của công cụ nhằm giữ hành vi; kiểm thử ứng dụng mới cung cấp quan sát cho các ca, phiên bản và cấu hình cụ thể. Không thể dùng nhãn safe để thay bằng chứng còn thiếu.
3. Không. Giá trị chuỗi Unicode, kiểu `str` và nội dung người dùng thấy phải được giữ; bỏ tiền tố dư không phải đổi dữ liệu hay encoding.
4. Metadata của hàm có thể được thư viện sinh schema hoặc thành phần tích hợp đọc. Khi biểu diễn annotation đổi, phải đối chiếu đúng thứ thành phần đó sử dụng, không chỉ thân hàm.
5. Không được mặc định dùng chung cờ. Cần tra tài liệu pyupgrade về mốc Python và tùy chọn tương ứng, vì hai công cụ có giao diện và cách tạo thay đổi riêng.
6. Các thay đổi có thể tương tác trong bản tổ hợp hoặc chịu cấu hình khác nhau. Kết quả từng nhóm giúp truy nguồn sai lệch nhưng không thay thế việc đối chiếu bản cuối với cùng hợp đồng và môi trường hỗ trợ.

</details>

## Checklist trước khi xuất bản

Checklist này áp dụng trước khi phát hành **thay đổi mã nguồn thật**. Trong bài tĩnh, các mục đòi kết quả chạy phải để chưa đạt và ghi rõ phần bằng chứng còn thiếu, không đánh dấu nhờ đọc mã.

- [ ] Đã chốt mốc Python tối thiểu và đối chiếu với khai báo hỗ trợ cùng mọi môi trường chạy của ứng dụng.
- [ ] Đã ghi phiên bản công cụ, cấu hình có hiệu lực, phạm vi tệp và mã quy tắc của từng nhóm đề xuất.
- [ ] Diff của A–D không lẫn thay đổi thuật toán, thông báo, xử lý lỗi hoặc nâng thư viện ngoài phạm vi.
- [ ] Mọi vị trí bỏ lời gọi dựng sẵn đã được phân biệt với chuyển kiểu dữ liệu đầu vào; tên dựng sẵn không bị che khuất.
- [ ] Tiếng Việt, dấu phân cách, khoảng trắng và kiểu `str` của thông báo được giữ trong hợp đồng đối chiếu.
- [ ] Hợp đồng bao phủ nhánh rỗng, `limit=0`, giới hạn âm, tên trùng và việc không sửa danh sách đầu vào.
- [ ] Đã xác định người tiêu thụ annotation; D được hoãn nếu tương thích metadata chưa rõ, không thêm future import để lách quyết định.
- [ ] Đã có kết quả gốc và kết quả sau từng nhóm trên các phiên bản Python hỗ trợ, không sửa expected để che sai lệch.
- [ ] Đã đối chiếu bản tổ hợp cuối và lớp tích hợp thực sự bị ảnh hưởng trong lượt kiểm chứng được phép.
- [ ] Báo cáo tách rõ review tĩnh, kỳ vọng và kết quả chạy; mọi mục chưa kiểm chứng được ghi rõ, không coi lint sạch hay diff rỗng là đủ phát hành.

## 7. Kết luận áp dụng cho phát triển ứng dụng

Một lượt hiện đại hóa có thể nhỏ mà vẫn đáng làm: mã dễ đọc hơn, nguồn gốc thay đổi rõ hơn và việc tìm hồi quy dễ hơn. Điều quan trọng là giữ riêng các quyết định: mốc ngôn ngữ, nhóm quy tắc, hợp đồng dữ liệu và tương thích của lớp tích hợp.

Trước khi một thay đổi thật được xem là sẵn sàng, người duy trì cần có diff đúng phạm vi, kết quả gốc, kết quả sau từng nhóm và kiểm tra trên các môi trường hỗ trợ. Với CLI, API, tác vụ nền hoặc dịch vụ WSGI/ASGI, chỉ mở rộng kiểm chứng tới ranh giới thực sự bị ảnh hưởng. Không dùng một lần lint sạch để thay cho bằng chứng ứng dụng hoạt động.

**Kết quả của bài thực hành tĩnh này:** bốn nhóm đề xuất đã được giải thích cùng các ca hành vi kỳ vọng. Không có bản sửa nào được thực thi; toàn bộ kiểm thử vẫn ở trạng thái **chưa chạy**.

## Tài liệu tham khảo

1. [Ruff: cấu hình và tham chiếu dòng lệnh](https://docs.astral.sh/ruff/configuration/#full-command-line-interface) — Tra `target-version`, `--isolated`, chọn quy tắc và các tùy chọn xem diff để hiểu đúng phạm vi đề xuất.
2. [Ruff linter](https://docs.astral.sh/ruff/linter/) — Tra phân loại độ an toàn của fix, chế độ kiểm tra và cách diễn giải mã thoát, không nhầm với kiểm thử ứng dụng.
3. [Ruff: danh sách quy tắc](https://docs.astral.sh/ruff/rules/) — Tra chi tiết `UP025`, `UP018`, `UP032`, `UP006` cùng điều kiện và giới hạn bản sửa của từng quy tắc.
4. [PEP 585: Type Hinting Generics In Standard Collections](https://peps.python.org/pep-0585/) — Tra generic của collection chuẩn, mốc ngôn ngữ và thông tin kiểu có thể được truy xuất lúc chạy.
5. [pyupgrade: tài liệu trong kho chính thức](https://github.com/asottile/pyupgrade) — Tra các cờ mốc Python và tùy chọn typing khi chọn công cụ này thay cho Ruff; không sao chép tùy chọn giữa hai công cụ.
