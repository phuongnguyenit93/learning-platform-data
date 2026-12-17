# Ghi nhận ngoại lệ và bảo toàn ngữ cảnh thay vì nuốt lỗi

> **Trọng tâm bài học:** bảo toàn nguyên nhân và ngữ cảnh khi ngoại lệ đi qua các tầng của ứng dụng Python, thay vì che giấu thất bại bằng giá trị trả về giả. **Nguyên tắc cốt lõi:** giữ quan hệ nhân quả trong ngoại lệ, chỉ ghi sự kiện thất bại cuối cùng tại ranh giới sở hữu quyết định, và chọn dữ liệu phát ra theo danh sách cho phép.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt xử lý lỗi có chủ đích với che giấu thất bại.
- Chọn giữa để lỗi truyền lên, `raise`, chuyển loại ngoại lệ bằng `raise ... from ...` và chuyển lỗi thành kết quả thất bại tại ranh giới.
- Chọn `logger.exception()` hoặc `exc_info` khi cần thông tin ngoại lệ, thay vì chỉ ghi chuỗi thông báo.
- Xác định nơi sở hữu bản ghi lỗi cuối cùng, tránh ghi trùng qua nhiều tầng.
- Thiết kế trường log theo danh sách cho phép và kiểm tra cả hành vi lẫn nội dung được phát ra.

Trong ứng dụng Python, một lỗi chuyển đổi dữ liệu có thể đi qua hàm tiện ích, lớp nghiệp vụ rồi mới tới điểm vào của công cụ dòng lệnh hoặc tác vụ. Nếu mỗi lớp chỉ trả `None`, người vận hành không biết thao tác nào thất bại. Nếu mọi lớp đều ghi traceback, một sự cố lại trông giống nhiều sự cố. Mục tiêu là **giữ nguyên bằng chứng nguyên nhân trong luồng ngoại lệ, ghi nhận đúng nơi và không đưa dữ liệu nhạy cảm vào log**.

Bài thuộc chương **Log và quan sát** của module xây dựng và phát hành ứng dụng Python. Cách phân chia trách nhiệm ở đây dùng được khi thiết kế CLI, API hoặc tác vụ nền, nhưng mọi mã minh họa chỉ xử lý fixture do người học sở hữu trong bộ nhớ. Không có cơ sở dữ liệu, dịch vụ web, thông tin đăng nhập hay hệ thống giám sát thật.

Kiến thức trước: hàm, `try`/`except`, lớp ngoại lệ và cấu hình logger cơ bản. Các API trong bài đối chiếu theo tài liệu **Python 3.12**. Riêng `BaseException.add_note()` có từ **Python 3.11**. Các đoạn mã và kiểm thử là tài liệu minh họa tĩnh, chưa được thực thi trong bài; kết quả nêu bên dưới là kỳ vọng để tự đối chiếu, không phải báo cáo chạy thử.

## 1. “Không văng lỗi” chưa có nghĩa là thành công

Xét một fixture mô tả số lượng bằng chuỗi:

```python
# Phản ví dụ: toàn bộ dữ liệu đều là fixture giả.
def read_count_bad(text: str):
    try:
        return int(text)
    except Exception:
        return None
```

Với chuỗi `"not-a-count"`, hàm trả `None`. Người gọi không biết đó là “không có dữ liệu”, “không đọc được” hay “lỗi lập trình”. Khi dùng giá trị này ở bước tính tổng, lỗi mới có thể xuất hiện cách xa nguyên nhân ban đầu. Đổi `return None` thành `pass` cũng không giải quyết vấn đề: hàm vẫn kết thúc với `None`.

Một khối `except` chỉ thực sự xử lý xong lỗi khi nó đưa hệ thống về trạng thái đã định nghĩa. Ví dụ: trường tùy chọn vắng mặt được thay bằng giá trị mặc định hợp lệ; một bản ghi fixture bị từ chối có kết quả từ chối rõ ràng; tác vụ dừng với trạng thái thất bại. Việc in ra một dòng rồi tiếp tục như thành công không đáp ứng điều kiện này.

| Phản ứng | Hệ quả với người gọi | Có phải xử lý đúng không? |
|---|---|---|
| `except: pass` | Không nhận được dấu hiệu thất bại đáng tin cậy | Không, nếu chưa có chính sách phục hồi |
| Ghi `ERROR` rồi trả giá trị thành công giả | Log và hợp đồng hàm mâu thuẫn | Không |
| Bắt lỗi dự kiến, trả một kết quả từ chối có kiểu rõ ràng | Người gọi phân biệt được hai nhánh | Có thể, nếu hợp đồng cho phép |
| Thêm ngữ cảnh an toàn rồi phát lại ngoại lệ | Tầng trên vẫn quyết định được | Có |
| Ghi một lần tại ranh giới rồi trả trạng thái thất bại | CLI/tác vụ biết thao tác không hoàn tất | Có, nếu ranh giới sở hữu quyết định đó |

**Nguyên tắc thiết kế:** log là bằng chứng về một quyết định, không thay thế quyết định điều khiển luồng.

## 2. Ngoại lệ mang những lớp ngữ cảnh nào?

Để điều tra được lỗi, cần phân biệt các thành phần sau:

| Thành phần | Câu hỏi được trả lời | Ví dụ trong fixture |
|---|---|---|
| Loại ngoại lệ | Lỗi thuộc nhóm nào? | `ValueError`, `FixtureImportError` |
| Thông điệp ngoại lệ | Điều kiện cụ thể được mô tả ra sao? | Chuỗi cố định do ứng dụng kiểm soát |
| Traceback | Lỗi đi qua những vị trí mã nào? | Điểm gọi hàm chuyển đổi và điểm chuyển loại lỗi |
| Quan hệ nguyên nhân | Lỗi nghiệp vụ bắt nguồn từ lỗi nào? | `FixtureImportError` do `ValueError` |
| Ngữ cảnh thao tác | Lần xử lý nào và bước nào thất bại? | `fixture_id=case-bad-count`, `stage=parse_count` |

Không phải mọi thành phần đều được phép phát ra mọi nơi. Có thể giữ traceback trong đối tượng ngoại lệ để kiểm tra luồng, nhưng chỉ phát mã lỗi đã chuẩn hóa ra log của một kênh bị giới hạn dữ liệu.

### 2.1. `raise` để phát lại, `from` để chỉ rõ nguyên nhân

Trong một `except`, `raise` không có đối số phát lại ngoại lệ đang được xử lý. `raise exc` nêu lại đối tượng một cách tường minh và thêm điểm phát sinh đó vào traceback, vì vậy không phải lựa chọn mặc định khi chỉ muốn chuyển tiếp. `raise` ngoài ngữ cảnh có ngoại lệ đang hoạt động gây `RuntimeError`. Xem [quy tắc của câu lệnh `raise`](https://docs.python.org/3.12/reference/simple_stmts.html#the-raise-statement).

```python
# Mẫu chuyển tiếp: không thay đổi hợp đồng lỗi.
try:
    count = int("not-a-count")
except ValueError:
    # Có thể thực hiện một bước dọn dẹp cần thiết tại đây.
    raise
```

Khi đổi từ lỗi kỹ thuật sang lỗi thuộc hợp đồng của tầng hiện tại, chỉ rõ nguyên nhân:

```python
class FixtureImportError(Exception):
    pass


def import_count(text: str) -> int:
    try:
        return int(text)
    except ValueError as exc:
        raise FixtureImportError("fixture count conversion failed") from exc
```

Người gọi có thể bắt `FixtureImportError` mà không cần phụ thuộc trực tiếp vào chi tiết chuyển đổi. Đồng thời, nguyên nhân `ValueError` vẫn có thể được truy ra để chẩn đoán.

### 2.2. Ngữ cảnh ngầm định không giống nguyên nhân tường minh

Python đặt `__context__` khi một ngoại lệ mới được phát sinh trong lúc đang xử lý ngoại lệ khác. Với `raise new_error from original_error`, `__cause__` diễn đạt nguyên nhân tường minh. Bộ hiển thị mặc định ưu tiên nguyên nhân này; nếu không có, nó có thể hiển thị ngữ cảnh ngầm định chưa bị chặn. `from None` chặn việc hiển thị ngữ cảnh ngầm định, **không xóa** ngoại lệ cũ khỏi `__context__`. Xem [Exception context](https://docs.python.org/3.12/library/exceptions.html#exception-context).

Vì vậy, không dùng `from None` như công cụ xóa dữ liệu nhạy cảm. Nó cũng không nên là cách thường xuyên làm traceback “gọn hơn” trong đường lỗi nội bộ. Nếu thực sự cần ẩn chi tiết ở giao diện người dùng, hãy tạo thông báo công khai riêng và áp dụng chính sách phát log riêng.

## 3. Chọn API ghi log đúng mục đích

| Lời gọi | Dùng khi nào? | Điều dễ nhầm |
|---|---|---|
| `logger.error("fixture_failed")` | Chỉ cần sự kiện mức lỗi, không kèm ngoại lệ | Không tự mang theo traceback |
| `logger.exception("fixture_failed")` | Trong khối xử lý ngoại lệ, cần ghi ngoại lệ hiện tại ở mức `ERROR` | Không phải chỉ là cách viết dài của một thông báo văn bản |
| `logger.warning("fixture_degraded", exc_info=True)` | Có ngoại lệ nhưng chính sách xác định đây là suy giảm đã kiểm soát | Mức log và việc kèm ngoại lệ là hai quyết định riêng |
| `logger.error("fixture_failed", exc_info=exc)` | Đã giữ một đối tượng ngoại lệ cụ thể | Phải biết đối tượng nào đang được ghi |
| `logger.error("fixture_failed", stack_info=True)` | Cần ngăn xếp tại điểm gọi log | Không thay thế traceback của ngoại lệ |

`exc_info=True` lấy thông tin ngoại lệ đang được xử lý. Nó cũng nhận đối tượng ngoại lệ hoặc bộ ba thông tin ngoại lệ. `stack_info` mô tả ngăn xếp hiện tại ở điểm log, không phải cùng thông tin đó. Dùng `logger.exception()` ngay trong `except` là cách rõ ràng nhất cho mẫu thông thường. Xem [tham số ghi log](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug) và [`Logger.exception`](https://docs.python.org/3.12/library/logging.html#logging.Logger.exception).

Phản ví dụ sau vừa không nêu ngữ cảnh thao tác vừa có thể làm lộ dữ liệu trong chuỗi ngoại lệ:

```python
# Không dùng cho dữ liệu không được kiểm soát.
try:
    count = int("not-a-count")
except ValueError as exc:
    logger.error("failed: %s", exc)
```

Ở đây, chuyển `exc` sang chuỗi không bảo toàn traceback. Tuy nhiên, sửa thành `logger.exception(...)` cũng **chưa đủ để bảo đảm an toàn dữ liệu**. Bộ định dạng mặc định sẽ đưa thông điệp của ngoại lệ và chuỗi nguyên nhân vào đầu ra. Chỉ dùng dạng đó khi toàn bộ nội dung được phép ghi, như fixture cố định trong phần tiếp theo.

## 4. Phân chia trách nhiệm theo tầng

Một thiết kế dễ kiểm tra là tách nơi biết chi tiết lỗi khỏi nơi quyết định kết quả cuối cùng:

```text
Hàm chuyển đổi fixture
  │ ValueError
  ▼
Bộ nhập fixture
  │ FixtureImportError, có __cause__
  ▼
Tầng thao tác
  │ thêm ngữ cảnh an toàn, rồi raise
  ▼
Ranh giới xử lý fixture
  ├─ ghi một bản ghi lỗi theo chính sách
  └─ trả kết quả thất bại rõ ràng
```

Sơ đồ sau mở rộng nhánh thất bại trên bằng quyết định chọn dữ liệu được phép phát ra; hai nhánh log là lựa chọn thay thế, không thực hiện đồng thời:

```mermaid
flowchart TD
    A["Chuyển đổi fixture: ValueError"] --> B["Chuyển hợp đồng: FixtureImportError từ nguyên nhân gốc"]
    B --> C["Thêm note an toàn rồi phát lại"]
    C --> D["Ranh giới chọn chính sách ghi"]
    D -->|"Fixture đã kiểm soát"| E["Ghi một sự kiện kèm ngoại lệ"]
    D -->|"Kênh chỉ nhận mã"| F["Ghi một tóm tắt theo danh sách cho phép"]
    E --> G["Trả kết quả thất bại rõ ràng"]
    F --> G
```

- **Hàm lá:** để ngoại lệ truyền lên khi không có cách phục hồi có nghĩa.
- **Tầng chuyển đổi hợp đồng:** bắt đúng loại lỗi cần chuyển và dùng `from`.
- **Tầng thêm ngữ cảnh:** thêm một chú thích đã cho phép hoặc giữ nguyên ngoại lệ; không nhất thiết ghi log.
- **Ranh giới:** chọn phản hồi, trạng thái tác vụ hoặc mã thoát, đồng thời sở hữu việc ghi nhận thất bại cuối cùng.

Đây là quy ước kiến trúc của bài, không phải yêu cầu của ngôn ngữ. “Một lần” nghĩa là một sự kiện thất bại cuối cùng cho một thao tác, không cấm các sự kiện tiến trình khác có ý nghĩa riêng.

Khối `try` nên đủ hẹp để biết thao tác nào được bảo vệ. Không đặt cả chuyển đổi, tính toán, định dạng và cập nhật trạng thái trong cùng một `try` rồi quy mọi `ValueError` thành “dữ liệu sai”. Khi cần xử lý bước sau chỉ nếu bước trước thành công, có thể đặt bước sau ở `else`. Tài liệu [Handling Exceptions](https://docs.python.org/3.12/tutorial/errors.html#handling-exceptions) giải thích việc bắt theo loại và truyền ngoại lệ chưa được xử lý lên ngoài.

## 5. Ví dụ hoàn chỉnh: nhập fixture hoàn toàn ngoại tuyến

Fixture chỉ có hai trường hợp do bài định nghĩa:

| Mã fixture | Chuỗi số lượng | Kết quả mong đợi |
|---|---|---|
| `case-ok` | `"3"` | Thành công, số lượng `3`, không có log `ERROR` |
| `case-bad-count` | `"not-a-count"` | Thất bại, một log `ERROR`, giữ nguyên nhân `ValueError` |

Mã dưới đây là một mô-đun minh họa, có thể gọi là `fixture_demo` khi làm bài trong môi trường học riêng. Không cần tải dữ liệu, gọi mạng hay kết nối hệ thống nào. Không thay fixture bằng dữ liệu người dùng thật.

```python
import logging
from dataclasses import dataclass


logger = logging.getLogger("fixture_app.importer")

# Danh mục cố định do người viết ví dụ sở hữu.
FIXTURES = {
    "case-ok": "3",
    "case-bad-count": "not-a-count",
}


class FixtureImportError(Exception):
    """Không thể chuyển đổi số lượng của fixture."""


@dataclass(frozen=True)
class ImportResult:
    ok: bool
    count: int | None
    error_code: str | None


def parse_fixture_count(text: str) -> int:
    return int(text)


def import_fixture(text: str) -> int:
    try:
        return parse_fixture_count(text)
    except ValueError as exc:
        raise FixtureImportError(
            "fixture count conversion failed"
        ) from exc


def perform_fixture_import(text: str) -> int:
    try:
        return import_fixture(text)
    except FixtureImportError as exc:
        # Python 3.11+: chú thích chỉ chứa nhãn cố định an toàn.
        exc.add_note("operation=import_count; stage=parse_count")
        raise


def run_fixture(fixture_id: str) -> ImportResult:
    # Ngoài try: mã fixture không tồn tại là lỗi dùng ví dụ,
    # không được phân loại nhầm thành lỗi chuyển đổi số lượng.
    text = FIXTURES[fixture_id]
    try:
        count = perform_fixture_import(text)
    except FixtureImportError:
        # Chỉ an toàn ở đây vì cả đầu vào, thông điệp và note
        # đều thuộc bộ fixture cố định đã được xem xét.
        logger.exception(
            "fixture_import_failed",
            extra={
                "fixture_id": fixture_id,
                "operation": "import_count",
                "stage": "parse_count",
            },
        )
        return ImportResult(
            ok=False,
            count=None,
            error_code="FIXTURE_IMPORT_FAILED",
        )
    return ImportResult(ok=True, count=count, error_code=None)
```

### 5.1. Vì sao đây không phải nuốt lỗi?

1. **Hợp đồng kết quả rõ ràng:** ranh giới `run_fixture` chủ động chuyển ngoại lệ thành hợp đồng kết quả: `ok=False`, không có số lượng và có mã lỗi ổn định. Nó ghi nhận lỗi trước khi kết thúc xử lý. Người gọi phải kiểm tra `ok`; không được thay `count=None` bằng `0` rồi coi đó là số lượng nhập thành công.

2. **Một nơi sở hữu việc ghi:** tầng bên trong không ghi log, nên một lời gọi thất bại chỉ phát một sự kiện ứng dụng. Nếu người gọi muốn tự sở hữu việc ghi log và chính sách thất bại, nó nên gọi `perform_fixture_import` rồi tự bắt `FixtureImportError`, thay vì gọi `run_fixture` và ghi lại cùng lỗi.

3. **Thêm ngữ cảnh mà không đổi hợp đồng lỗi:** `add_note()` thêm chú thích vào ngoại lệ mà không cần đổi loại; chú thích xuất hiện trong traceback chuẩn. Vì API có từ Python 3.11, dự án dùng bản cũ hơn phải bỏ dòng chú thích hoặc dùng giải pháp tương thích đã xác định, không giả định API tồn tại. Xem [`BaseException.add_note`](https://docs.python.org/3.12/library/exceptions.html#BaseException.add_note).

### 5.2. Cấu hình đích ghi trong bộ nhớ

Ví dụ cấu hình riêng cho logger fixture, không đụng root logger và không mở tệp:

```python
import io


def configure_fixture_log() -> io.StringIO:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter(
        "%(levelname)s event=%(message)s "
        "fixture_id=%(fixture_id)s "
        "operation=%(operation)s stage=%(stage)s"
    ))

    # Chỉ áp dụng cho logger do fixture này sở hữu.
    for old_handler in list(logger.handlers):
        logger.removeHandler(old_handler)
        old_handler.close()
    logger.addHandler(handler)
    logger.setLevel(logging.ERROR)
    logger.propagate = False
    return stream
```

Các trường `extra` phải khớp formatter; không dùng tên trùng thuộc tính chuẩn của `LogRecord`. Logger trên dành riêng cho sự kiện có đủ ba trường. Không dùng formatter này cho một logger khác phát bản ghi thiếu trường. Cơ chế `extra` được mô tả trong [API logging](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug).

Ứng dụng thật nên cấu hình logging ở điểm khởi động, thay vì để mỗi thư viện tự thêm handler. Cùng một sự kiện có thể bị phát trùng nếu cả logger con lẫn logger cha có handler và bản ghi còn được truyền lên. Cách tổ chức logger theo mô-đun và handler theo đích được trình bày trong [Logging Cookbook](https://docs.python.org/3.12/howto/logging-cookbook.html#using-logging-in-multiple-modules). Không sao chép việc xóa handler của fixture vào logger đang dùng chung trong dịch vụ.

### 5.3. Đọc kết quả theo thứ tự nguyên nhân

Sau khi ghép các định nghĩa ở mục 5 vào cùng mô-đun, phần nối đầu-cuối dưới đây chỉ minh họa thứ tự gọi, không được thực thi trong bài:

```python
stream = configure_fixture_log()
ok_result = run_fixture("case-ok")
failed_result = run_fixture("case-bad-count")
log_text = stream.getvalue()
```

`ok_result` phải có `ok=True`, `count=3`, `error_code=None`; lời gọi đầu không tạo log `ERROR`. Lời gọi sau tạo `failed_result` và phần văn bản `log_text` theo kỳ vọng sau.

Kỳ vọng khi xử lý `case-bad-count` với cấu hình fixture:

1. Dòng sự kiện nêu `ERROR`, `fixture_import_failed` và ba nhãn an toàn.
2. Phần ngoại lệ cho thấy `ValueError` tại bước `int(text)`.
3. Phần tiếp theo cho thấy `FixtureImportError` có nguyên nhân tường minh là lỗi chuyển đổi đó.
4. Chú thích nêu thao tác và giai đoạn.
5. Giá trị trả về là `ImportResult(ok=False, count=None, error_code="FIXTURE_IMPORT_FAILED")`.

Đây là mô tả kỳ vọng, không phải bản sao nguyên văn một traceback đã chạy. Số dòng và hình thức đánh dấu vị trí có thể khác theo môi trường. Khi điều tra, bắt đầu từ lỗi cuối cùng để biết hợp đồng nào thất bại, rồi lần theo nguyên nhân để tìm vị trí cần sửa. Không chỉ tìm chuỗi `ERROR` và bỏ qua quan hệ giữa các ngoại lệ.

**Trường hợp biên:** với mã fixture không có trong danh mục, chẳng hạn `case-missing`, phép tra `FIXTURES[fixture_id]` phát sinh `KeyError` trước khối `try`. Nó truyền lên thay vì bị gắn nhãn `FIXTURE_IMPORT_FAILED`, và đường này không tạo sự kiện `fixture_import_failed`. Đây là cách giữ phân biệt lỗi dùng bộ ví dụ với lỗi chuyển đổi của fixture hợp lệ, không phải nhánh phục hồi thành công.

## 6. Giữ ngữ cảnh không đồng nghĩa với ghi mọi dữ liệu

Thông điệp lỗi từ bộ phân tích hoặc thư viện có thể chứa đầu vào. Traceback có thể lộ đường dẫn và dòng mã; note cũng là dữ liệu sẽ được hiển thị. Vì vậy, **không đưa `str(exc)`, `repr(exc)`, `exc.args`, request body hoặc đối tượng cấu hình vào log chỉ vì chúng hữu ích khi gỡ lỗi**.

Ngay cả `capture_locals=False` của `TracebackException` cũng chỉ tránh thu thập biến cục bộ, không loại thông điệp ngoại lệ hay các nguồn dữ liệu khác. `TracebackException` hỗ trợ giữ thông tin để định dạng sau mà không giữ đối tượng traceback sống; điều đó là đặc tính lưu trữ, không phải bộ lọc bí mật. Xem [tài liệu `traceback`](https://docs.python.org/3.12/library/traceback.html#traceback.TracebackException).

### 6.1. Chọn trường bằng danh sách cho phép

| Trường được cân nhắc | Quy tắc trong bài | Không thay bằng |
|---|---|---|
| `event_code` | Tên sự kiện cố định | Toàn bộ thông điệp ngoại lệ |
| `operation` | Nhãn thao tác hữu hạn | Chuỗi lệnh thật hoặc câu truy vấn |
| `stage` | Nhãn giai đoạn hữu hạn | Đường dẫn tùy ý do đầu vào cung cấp |
| `fixture_id` | Mã nằm trong danh mục fixture | Email, số điện thoại hay mã khách hàng |
| `error_code` | Mã hợp đồng của ứng dụng | `repr()` của đối tượng lỗi |
| `cause_code` | Ánh xạ từ nhóm lỗi đã biết | Nội dung gốc của nguyên nhân |

Không ghi mật khẩu, token, cookie, header xác thực, chuỗi kết nối, nội dung hồ sơ cá nhân, biến môi trường hoặc dump đối tượng. Không dùng giá trị người dùng nhập làm tên logger. Một chuỗi đã cắt ngắn vẫn có thể chứa bí mật; thay vài từ khóa bằng dấu sao cũng không bảo đảm xử lý hết mọi thông điệp trong chuỗi nguyên nhân.

### 6.2. Kênh chỉ được phép nhận tóm tắt an toàn

Khi không thể chứng minh thông điệp gốc được phép ghi, có thể phát bản tóm tắt theo mã thay cho traceback thô. Hàm sau áp dụng cho các ngoại lệ đơn trong fixture, không phải bộ tuần tự hóa tổng quát cho mọi ngoại lệ:

```python
summary_logger = logging.getLogger("fixture_app.safe_summary")


def exception_code(exc: BaseException | None) -> str:
    if exc is None:
        return "none"
    if isinstance(exc, FixtureImportError):
        return "fixture_import_error"
    if isinstance(exc, ValueError):
        return "invalid_count"
    return "unclassified"


def log_safe_summary(exc: BaseException) -> None:
    # Tôn trọng quan hệ hiển thị: ưu tiên cause tường minh.
    cause = exc.__cause__
    if cause is None and not exc.__suppress_context__:
        cause = exc.__context__

    summary_logger.error(
        "fixture_failed operation=%s stage=%s "
        "error_code=%s cause_code=%s",
        "import_count",
        "parse_count",
        exception_code(exc),
        exception_code(cause),
    )
```

Hàm không gọi `str(exc)`, không truyền `exc_info` và không thu thập biến cục bộ. Đối tượng ngoại lệ vẫn còn quan hệ nhân quả trong lúc xử lý, nhưng **đầu ra tóm tắt không chứa traceback đầy đủ**. Đó là đánh đổi minh bạch: ít chi tiết hơn để đáp ứng giới hạn dữ liệu của kênh.

Chọn một chính sách ghi tại ranh giới: hoặc bản ghi ngoại lệ cho fixture đã kiểm soát, hoặc bản tóm tắt theo mã. Không gọi cả hai rồi đếm chúng thành hai lần thất bại. Với ứng dụng thật, việc giữ chẩn đoán chi tiết phải có thiết kế riêng về làm sạch, phân quyền, thời hạn lưu và tất cả đích xuất. Bài này không thiết lập hoặc gửi dữ liệu tới đích như vậy.

Nếu một ngoại lệ được giữ quá lâu chỉ để ghi sau, nó có thể giữ các frame và dữ liệu liên quan trong bộ nhớ. Ưu tiên ghi theo chính sách ngay khi xử lý, hoặc giữ một bản tóm tắt hữu hạn đã cho phép; không tạo danh sách ngoại lệ sống không giới hạn. Tài liệu [mệnh đề `except`](https://docs.python.org/3.12/reference/compound_stmts.html#except-clause) giải thích vòng tham chiếu giữa ngoại lệ, traceback và frame.

## 7. Chọn mức độ và tránh ghi trùng

Mức log phản ánh tác động của sự kiện, không chỉ tên lớp ngoại lệ. Theo [Logging HOWTO](https://docs.python.org/3.12/howto/logging.html#when-to-use-logging), `ERROR` phù hợp khi một chức năng không thực hiện được; `WARNING` mô tả vấn đề khi phần mềm vẫn tiếp tục làm việc như kỳ vọng; `CRITICAL` dành cho vấn đề nghiêm trọng hơn ở khả năng tiếp tục của chương trình.

Trong thiết kế fixture:

- Một lần nhập phải hoàn tất nhưng thất bại: một sự kiện `ERROR` ở ranh giới.
- Từ chối một đầu vào dự kiến theo hợp đồng: có thể là sự kiện nghiệp vụ mức `INFO`, không nhất thiết là lỗi hệ thống.
- Dùng giá trị mặc định được cho phép cho trường tùy chọn: không giả làm lỗi nghiêm trọng; nêu rõ trạng thái suy giảm nếu nó có ý nghĩa vận hành.
- Một lần thử trung gian chưa phải kết quả cuối: nếu cần ghi, đặt tên sự kiện khác và kèm số lần thử an toàn; chỉ một sự kiện mô tả thất bại cuối cùng.

Hai nguồn trùng cần phân biệt:

1. **Trùng lời gọi:** hàm lá, tầng nghiệp vụ và ranh giới đều gọi `logger.exception()` cho cùng ngoại lệ. Sửa bằng quy ước sở hữu.
2. **Trùng đường xuất:** chỉ gọi log một lần nhưng nhiều handler cùng phát vào một đích do cấu hình truyền lên. Sửa bằng kiểm tra cấu hình logger/handler.

Khi áp dụng vào API chạy dưới WSGI hoặc ASGI, cần xác định rõ ứng dụng hay framework/máy chủ sở hữu bản ghi ngoại lệ chưa xử lý. Không vừa ghi ở middleware rồi phát lại để máy chủ ghi thêm mà chưa có quy ước. Với tác vụ nền, trạng thái thất bại của tác vụ và bản ghi lỗi phải thống nhất; việc ghi log không tự đánh dấu thành công hoặc thất bại cho bộ chạy tác vụ.

Những nhận định này là nguyên tắc tích hợp, không phải cam kết về hành vi mặc định của một framework cụ thể. Trước khi áp dụng, kiểm tra tài liệu và cấu hình đúng phiên bản framework đang dùng. Không cần dựng máy chủ để thực hiện bài học này.

## 8. Lỗi thường gặp và cách sửa

### 8.1. Bắt quá rộng ở nơi không có quyền quyết định

`except Exception` chỉ hợp lý khi ranh giới có chính sách cho nhóm lỗi bất ngờ và vẫn bảo đảm kết quả thất bại. Trong một hàm chuyển đổi, nó có thể biến lỗi lập trình thành “đầu vào không hợp lệ”. Ưu tiên loại cụ thể ở tầng đó.

Không dùng `except:` hoặc `except BaseException` để gom mọi thứ thành lỗi nghiệp vụ. Chúng bao gồm cả những tín hiệu điều khiển như `KeyboardInterrupt` và `SystemExit`. Riêng `asyncio.CancelledError` kế thừa `BaseException` từ Python 3.8; tài liệu yêu cầu phát lại trong gần như mọi trường hợp sau khi thực hiện bước cần thiết. Xem [ngoại lệ asyncio](https://docs.python.org/3.12/library/asyncio-exceptions.html#asyncio.CancelledError). Hủy tác vụ không nên bị đổi thành một kết quả nhập fixture thành công.

**Sai → Đúng:** `except Exception` quanh phép `int(text)` → `except ValueError as exc` và chuyển thành lỗi hợp đồng bằng `from exc`; lỗi ngoài dự kiến tiếp tục truyền lên để không bị phân loại sai.

### 8.2. Dọn dẹp rồi vô tình xóa thất bại

```python
# Phản ví dụ: return trong finally che kết quả và ngoại lệ trước đó.
def hidden_failure():
    try:
        return int("not-a-count")
    finally:
        return 0
```

Không dùng `return`, `break` hay `continue` trong `finally` để làm chương trình “chạy tiếp” qua lỗi. Nếu bước dọn dẹp cũng phát sinh ngoại lệ, lỗi mới có thể trở thành ngoại lệ cuối cùng. Khi đó phải đọc cả chuỗi ngữ cảnh, không mặc định lỗi cuối là nguyên nhân đầu tiên. Quy tắc này được mô tả ở [mệnh đề `finally`](https://docs.python.org/3.12/reference/compound_stmts.html#finally-clause).

**Sai → Đúng:** `finally: return 0` → chỉ thực hiện bước dọn dẹp cần thiết trong `finally`, không trả giá trị thay thế; ngoại lệ chuyển đổi vì thế không bị che bằng số `0`.

### 8.3. Ghi log sau khi đã mất ngoại lệ đang hoạt động

Gọi `logger.exception()` ở một nhánh bình thường sau `except` không tự tìm lại lỗi trước. Trong mẫu thông thường, ghi ngay trong `except`. Nếu có lý do phải ghi một đối tượng đã giữ, dùng `exc_info=that_exception` rõ ràng và kiểm soát thời gian giữ nó. Không giữ riêng chuỗi `str(exc)` rồi mong tái tạo được traceback từ chuỗi đó.

**Sai → Đúng:** gọi `logger.exception("fixture_import_failed")` sau khi thoát nhánh xử lý → đặt lời gọi bên trong `except FixtureImportError`, với các trường an toàn cần thiết; như vậy bản ghi gắn đúng ngoại lệ đang hoạt động.

### 8.4. Đưa lỗi vào thông báo công khai

Người dùng CLI cần biết thao tác thất bại và cách nhận diện lần xử lý; không cần đường dẫn nội bộ. Người gọi API cần mã lỗi ổn định; không cần traceback trong phản hồi. Dữ liệu công khai và chẩn đoán nội bộ là hai đầu ra có đối tượng nhận khác nhau. Không dùng cùng một chuỗi chứa `exc` cho cả hai.

**Sai → Đúng:** trả `str(exc)` ra giao diện có thể lộ thông tin nội bộ → chỉ trả `error_code="FIXTURE_IMPORT_FAILED"` theo hợp đồng; ranh giới chọn riêng chính sách ghi ngoại lệ hay tóm tắt cho đích được phép.

### 8.5. “Có traceback” nhưng không có ngữ cảnh thao tác

Chỉ một traceback có thể cho biết dòng mã mà không cho biết thao tác nào tạo ra nó. Bổ sung nhãn đã chuẩn hóa như tên thao tác và giai đoạn. Nếu ứng dụng có mã tương quan, mã đó phải được tạo/kiểm tra theo chính sách dữ liệu; không sao chép tùy ý một header vào log. Không dùng mỗi mã tương quan khác nhau làm nhãn của bộ đếm vì số tổ hợp sẽ tăng không giới hạn.

**Sai → Đúng:** chỉ ghi sự kiện tên `failed`, không biết bước nào lỗi → dùng `fixture_import_failed` cùng `operation=import_count`, `stage=parse_count` và mã fixture thuộc danh mục; người đọc phân biệt được ngữ cảnh mà không cần đầu vào thô.

## 9. Kiểm thử điều gì ngoài việc “có dòng log”?

Một bộ kiểm thử tốt cho ví dụ cần xác nhận bốn lớp:

1. **Hành vi:** kết quả thành công và thất bại không bị nhầm.
2. **Nguyên nhân:** tầng chuyển đổi còn giữ đúng loại ngoại lệ gốc.
3. **Số lượng sự kiện:** một thao tác thất bại không tạo nhiều bản ghi lỗi cuối cùng.
4. **Dữ liệu đầu ra:** trường cho phép có mặt và văn bản không được phép vắng mặt.

`unittest` cung cấp `assertRaises`, `assertLogs` và `assertNoLogs` để diễn đạt các điều kiện này. `assertLogs` cho phép xem cả bản ghi lẫn chuỗi đã định dạng; kiểm tra các thuộc tính ổn định thường bền hơn so với so sánh toàn bộ traceback. Xem [các assertion của `unittest`](https://docs.python.org/3.12/library/unittest.html#unittest.TestCase.assertLogs).

Đoạn dưới giả định các định nghĩa của ví dụ và hàm tóm tắt ở cùng mô-đun kiểm thử, hoặc đã được nhập từ mô-đun minh họa. Không có lệnh chạy test trong bài.

```python
import unittest


class FixtureLoggingTests(unittest.TestCase):
    def test_success_has_no_error_event(self):
        with self.assertNoLogs("fixture_app.importer", level="ERROR"):
            result = run_fixture("case-ok")
        self.assertTrue(result.ok)
        self.assertEqual(result.count, 3)
        self.assertIsNone(result.error_code)

    def test_translation_keeps_cause(self):
        with self.assertRaises(FixtureImportError) as caught:
            perform_fixture_import("not-a-count")
        self.assertIsInstance(caught.exception.__cause__, ValueError)
        self.assertIn(
            "operation=import_count; stage=parse_count",
            caught.exception.__notes__,
        )

    def test_boundary_emits_one_error_with_exception(self):
        with self.assertLogs("fixture_app.importer", level="ERROR") as logs:
            result = run_fixture("case-bad-count")
        self.assertFalse(result.ok)
        self.assertIsNone(result.count)
        self.assertEqual(result.error_code, "FIXTURE_IMPORT_FAILED")
        self.assertEqual(len(logs.records), 1)

        record = logs.records[0]
        self.assertEqual(record.getMessage(), "fixture_import_failed")
        self.assertEqual(record.fixture_id, "case-bad-count")
        self.assertEqual(record.stage, "parse_count")
        self.assertIsNotNone(record.exc_info)
        error = record.exc_info[1]
        self.assertIsInstance(error, FixtureImportError)
        self.assertIsInstance(error.__cause__, ValueError)

    def test_summary_does_not_emit_raw_exception_text(self):
        # Đây là marker vô hại, không phải bí mật thật.
        marker = "RAW_FIXTURE_TEXT_SHOULD_NOT_APPEAR"
        with self.assertLogs("fixture_app.safe_summary", level="ERROR") as logs:
            try:
                try:
                    raise ValueError(marker)
                except ValueError as cause:
                    raise FixtureImportError("controlled message") from cause
            except FixtureImportError as exc:
                log_safe_summary(exc)

        self.assertEqual(len(logs.records), 1)
        self.assertIn("cause_code=invalid_count", logs.output[0])
        self.assertNotIn(marker, logs.output[0])
        self.assertIsNone(logs.records[0].exc_info)
```

Kiểm thử cuối không chứng minh mọi đích logging của ứng dụng thật đều an toàn. Nó chỉ chứng minh điều kiện mong muốn của hàm tóm tắt với fixture đã định nghĩa. Cần kiểm thử riêng formatter và handler thực tế vì chúng có thể thêm dữ liệu hoặc phát ra đích khác. `assertLogs` bắt bản ghi bằng cơ chế riêng của nó; không dùng kết quả đó làm bằng chứng cấu hình handler ở môi trường triển khai đã đúng.

Không khóa kiểm thử vào số dòng hay toàn bộ câu tiếng Anh do trình thông dịch tạo ra. Đối với nhánh có traceback đã kiểm soát, kiểm tra có thông tin ngoại lệ, đúng loại lỗi và đúng quan hệ nguyên nhân; đối với kênh chỉ nhận tóm tắt, kiểm tra không truyền `exc_info` và không phát văn bản gốc.

## Bài thực hành

Không truy cập dịch vụ thật và không dùng dữ liệu thật. Có thể hoàn thành phần này bằng đọc mã và viết nhận xét, không cần thực thi.

### Bài A: tìm ba quyết định còn thiếu

```python
# Phản ví dụ trên fixture.
def total_bad():
    try:
        return int("not-a-count") + 1
    except Exception as exc:
        logger.error("could not calculate: %s", exc)
        return 1
```

Nêu vấn đề về hợp đồng trả về, phạm vi bắt lỗi và bằng chứng nguyên nhân. Đề xuất vị trí chuyển loại lỗi và vị trí ghi cuối cùng. Không chỉ thay tên phương thức log.

**Đầu ra cần nộp:** ba nhận xét tương ứng ba vấn đề trên và một mô tả luồng sửa gồm tầng chuyển đổi, ranh giới ghi, kết quả thất bại; không cần chạy mã.

### Bài B: chọn chính sách phát dữ liệu

Có hai đích giả định độc lập:

- Đích F chỉ dùng để xem fixture cố định đã được kiểm soát như trong bài.
- Đích S chỉ được nhận `operation`, `stage`, `error_code`, `cause_code` thuộc danh sách cho phép; không được nhận thông điệp hay traceback thô.

Chọn cách ghi cho từng đích và giải thích tại sao gọi `logger.exception("safe text")` vẫn chưa đáp ứng điều kiện của S. Không phát dữ liệu tới bất kỳ đích thật nào.

**Đầu ra cần nộp:** bảng hai hàng F/S, mỗi hàng ghi API hoặc hàm chọn dùng, dữ liệu được phép xuất và lý do; F và S là hai phương án độc lập, không gọi cả hai cho cùng thất bại.

### Bài C: phát hiện log trùng

Tầng `import_fixture` được sửa để ghi `logger.exception()` rồi vẫn `raise ... from exc`; `run_fixture` vẫn ghi như trước. Hãy xác định số lời gọi ghi lỗi ở một lần thất bại và chọn tầng nên bỏ lời gọi. Sau đó giải thích vì sao một lời gọi vẫn có thể thành hai dòng ở cùng đích nếu cấu hình handler sai.

**Đầu ra cần nộp:** số lời gọi trước/sau sửa, tên tầng sở hữu log cuối, và một mô tả đường logger con → logger cha gây trùng khi cả hai handler cùng xuất vào một đích.

### Bài D: bảo toàn hủy tác vụ

Một bản thiết kế tác vụ bất đồng bộ định thêm `except BaseException: return ImportResult(True, 0, None)` quanh toàn bộ xử lý. Giải thích vì sao mẫu này làm sai cả hợp đồng kết quả lẫn việc dừng tác vụ. Chỉ đề xuất nguyên tắc sửa, không dựng bộ chạy tác vụ hay máy chủ.

**Đầu ra cần nộp:** hai nhánh của thiết kế sửa: lỗi chuyển đổi dự kiến trả kết quả gì, tín hiệu hủy được chuyển tiếp ra sao; nêu nơi ghi lỗi cuối và lý do không trả thành công ở cả hai nhánh.

<details>
<summary>Đáp án gợi ý bài thực hành A–D</summary>

- **A:** `1` trông giống kết quả hợp lệ dù chuyển đổi thất bại; bắt `Exception` rộng hơn nhu cầu; nội dung chuỗi lỗi không có traceback. Chuyển đúng `ValueError` sang lỗi hợp đồng bằng `from`, rồi để ranh giới ghi theo chính sách và trả kết quả thất bại rõ ràng.
- **B:** F có thể dùng `logger.exception()` trong `except` để ghi ngoại lệ vì toàn bộ fixture và mã nguồn minh họa đã kiểm soát. S dùng `log_safe_summary(exc)` để chỉ xuất bốn trường đã cho phép, không có `exc_info`; thông báo sự kiện an toàn không làm thông điệp của ngoại lệ gốc tự trở nên an toàn.
- **C:** Có hai lời gọi ghi lỗi cho cùng thất bại. Theo thiết kế bài, bỏ lời gọi trong tầng chuyển đổi và để ranh giới sở hữu sự kiện cuối, còn một lời gọi sau sửa. Kiểm tra riêng đường truyền logger và handler để loại trùng cấu hình: nếu handler con và cha cùng xuất ra một đích, `propagate=True` vẫn có thể làm trùng đường xuất.
- **D:** `BaseException` bắt cả tín hiệu điều khiển, trong đó có hủy tác vụ asyncio; trả `ok=True` còn báo thành công giả. Thu hẹp việc bắt lỗi, giữ trạng thái thất bại và để tín hiệu hủy truyền tiếp sau dọn dẹp cần thiết. Nhánh chuyển đổi dùng `ValueError` → lỗi hợp đồng; ranh giới ghi một lần và trả `ImportResult(False, None, "FIXTURE_IMPORT_FAILED")`. Nhánh hủy phát lại tín hiệu, không đổi thành lỗi nhập liệu và không báo thành công.

</details>

## Câu hỏi tự kiểm tra

1. Khi chỉ muốn chuyển tiếp ngoại lệ đang được xử lý, vì sao nên chọn `raise` thay vì `raise exc`?
2. `__cause__` và `__context__` diễn đạt hai loại quan hệ nào? `from None` có xóa ngoại lệ gốc không?
3. `logger.error("fixture_failed")`, `logger.exception("fixture_failed")` trong `except`, và `stack_info=True` khác nhau ở loại bằng chứng nào?
4. Vì sao `capture_locals=False` chưa đủ để khẳng định văn bản traceback được phép ghi?
5. Với `run_fixture("case-missing")`, lỗi nào truyền ra và vì sao không được báo là lỗi chuyển đổi số lượng?
6. `assertLogs` đã xác nhận một bản ghi ứng dụng thì còn cần xem xét điều gì ở cấu hình đích ghi trước khi nghiệm thu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. `raise` phát lại ngoại lệ đang hoạt động, còn `raise exc` thêm điểm phát sinh tường minh vào traceback. Chọn `raise` giữ mạch chuyển tiếp rõ hơn khi không đổi hợp đồng lỗi.
2. `__cause__` là nguyên nhân tường minh do `from`, còn `__context__` là ngữ cảnh lỗi đang được xử lý khi lỗi mới phát sinh. `from None` chỉ chặn hiển thị ngữ cảnh ngầm định, không xóa nó, nên không phải cơ chế làm sạch dữ liệu.
3. `error` mặc định chỉ ghi sự kiện; `exception` trong `except` ghi mức `ERROR` và thông tin ngoại lệ hiện tại. `stack_info` ghi ngăn xếp tại điểm log, không thay thế đường traceback của ngoại lệ đã phát sinh.
4. Tùy chọn đó không thu thập biến cục bộ nhưng vẫn có thể còn thông điệp ngoại lệ, nguyên nhân, note và đường dẫn. Vì các phần ấy cũng là dữ liệu đầu ra, phải chọn chính sách ghi cho toàn bộ nội dung, không chỉ cho biến cục bộ.
5. `KeyError` phát ra từ bước tra danh mục nằm ngoài `try`. Mã fixture không tồn tại là lỗi dùng ví dụ, không có lần chuyển đổi số lượng nào để gắn mã `FIXTURE_IMPORT_FAILED`.
6. Cần kiểm tra formatter, handler, đường truyền lên logger cha và mọi đích xuất. `assertLogs` bắt bản ghi bằng cơ chế riêng, nên một bản ghi không tự chứng minh đầu ra triển khai không bị trùng hay thêm dữ liệu ngoài chính sách.

</details>

## Checklist trước khi xuất bản

Trước khi chấp nhận một nhánh xử lý lỗi, rà soát mã và tiêu chí kiểm thử sau; đây không phải báo cáo đã thực thi bài học:

- [ ] Khối `try` chỉ bao quanh thao tác có loại lỗi dự kiến đã xác định; phép đổi số fixture bắt `ValueError`, không gom mọi lỗi thành đầu vào sai.
- [ ] Tầng không có chính sách phục hồi để ngoại lệ truyền lên, không trả `None` hoặc số `0` như kết quả thành công thay thế.
- [ ] Điểm chuyển loại dùng `from exc`, và tiêu chí kiểm tra xác nhận ngoại lệ `FixtureImportError` có `__cause__` thuộc kiểu `ValueError`.
- [ ] Điểm chỉ chuyển tiếp dùng `raise`, không dựng lỗi chung làm mất bằng chứng nguyên nhân.
- [ ] Một ranh giới được chỉ định sở hữu sự kiện lỗi cuối, đồng thời kết quả trả về có `ok=False`, `count=None` và mã lỗi ổn định khi nhập thất bại.
- [ ] Sự kiện có nhãn thao tác, giai đoạn và mã nhận diện thuộc danh mục cho phép; formatter nhận đủ các trường `extra` mà nó yêu cầu.
- [ ] Chính sách dữ liệu xét cả thông điệp gốc, chuỗi nguyên nhân, note, traceback và mọi handler; kênh chỉ nhận mã không có `exc_info` hay văn bản ngoại lệ thô.
- [ ] Tiêu chí kiểm thử phủ cả thành công không có `ERROR`, thất bại có đúng một sự kiện, quan hệ nguyên nhân, và marker vô hại không xuất hiện ở bản tóm tắt.
- [ ] Không có điều khiển luồng trong `finally` che lỗi; tín hiệu dừng hoặc hủy không bị đổi thành kết quả thành công.
- [ ] Trường hợp mã fixture không tồn tại được nhận diện là `KeyError` truyền lên, không bị gắn nhầm thành lỗi chuyển đổi; logger/handler không tạo bản ghi cuối trùng ở cùng đích.

**Điểm cần nhớ:** giữ nguyên nhân bằng cơ chế ngoại lệ; bổ sung ngữ cảnh bằng nhãn có kiểm soát; ghi tại nơi quyết định kết quả. Khi một kênh không được nhận chi tiết, giảm dữ liệu phát ra một cách tường minh, đừng che giấu thất bại hoặc giả vờ một bản tóm tắt là traceback đầy đủ.

## Tài liệu tham khảo

Các liên kết dưới đây đều là tài liệu Python 3.12, dùng để kiểm tra lại hợp đồng API và hành vi ngôn ngữ:

- [Errors and Exceptions](https://docs.python.org/3.12/tutorial/errors.html): xử lý theo loại và truyền ngoại lệ.
- [The `raise` statement](https://docs.python.org/3.12/reference/simple_stmts.html#the-raise-statement): phát lại và chuyển nguyên nhân.
- [Built-in Exceptions](https://docs.python.org/3.12/library/exceptions.html#exception-context): ngữ cảnh, nguyên nhân và chú thích ngoại lệ.
- [`logging`](https://docs.python.org/3.12/library/logging.html): `exception`, `exc_info`, `extra`, formatter.
- [Logging HOWTO](https://docs.python.org/3.12/howto/logging.html): lựa chọn mức độ sự kiện.
- [Logging Cookbook](https://docs.python.org/3.12/howto/logging-cookbook.html): tổ chức logger và handler.
- [The `try` statement](https://docs.python.org/3.12/reference/compound_stmts.html#the-try-statement): `except`, `else`, `finally` và vòng tham chiếu.
- [`traceback`](https://docs.python.org/3.12/library/traceback.html): trích xuất và định dạng thông tin ngoại lệ.
- [`unittest`](https://docs.python.org/3.12/library/unittest.html#unittest.TestCase.assertLogs): assertion cho hành vi và logging.
- [Exceptions in asyncio](https://docs.python.org/3.12/library/asyncio-exceptions.html): tín hiệu hủy tác vụ.
