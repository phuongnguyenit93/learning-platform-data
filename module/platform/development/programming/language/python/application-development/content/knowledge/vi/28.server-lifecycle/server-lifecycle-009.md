# Tránh lặp tác vụ khởi tạo hoặc lịch chạy khi có nhiều worker

> **Trọng tâm bài học:** Phân biệt khởi tạo theo từng worker với công việc dùng chung để không nhân số lần áp dụng dữ liệu khi tăng số worker hoặc khởi động lại. **Nguyên tắc cốt lõi:** Tách chủ sở hữu lịch khỏi worker web, đồng thời dùng định danh công việc bền vững và ranh giới giao dịch đúng để nhiều lần thử không tạo nhiều hiệu ứng.

## Mục tiêu học tập

- Phân loại tài nguyên và tác vụ theo phạm vi đối tượng ứng dụng, worker, kỳ nghiệp vụ hoặc toàn dịch vụ.
- Giải thích vì sao startup, cờ RAM và khóa cục bộ không bảo đảm một lần cho nhiều tiến trình.
- Thiết kế khóa kỳ ổn định và transaction gắn biên nhận với hiệu ứng trong cùng cơ sở dữ liệu.
- Dự đoán hậu điều kiện của fixture khi cạnh tranh, rollback và thử lại qua kết nối mới.
- Đề xuất chính sách cho kỳ bị bỏ lỡ, chạy chồng và phục hồi sau khi worker dừng.

Một ứng dụng Python có thể chạy đúng khi chỉ có một tiến trình nhưng tạo nhiều bản tổng hợp giống nhau ngay sau khi tăng số worker. Nguyên nhân thường nằm ở phạm vi thực thi: đoạn mã được gọi một lần trong mỗi tiến trình đã bị hiểu thành một lần cho toàn bộ dịch vụ.

Trong vòng đời máy chủ WSGI hoặc ASGI, cần tách tài nguyên riêng của worker khỏi công việc dùng chung của ứng dụng. Bài này trình bày cách phân loại, chọn nơi điều phối và bảo vệ kết quả trước khởi động lại, chạy chồng và thử lại. Ví dụ chỉ xử lý dữ liệu tổng hợp giả lập trong cơ sở dữ liệu tạm trên máy; không kết nối API, không gửi thông báo, không khởi động lịch nền và không tác động hệ thống đang hoạt động.

## Phạm vi của “một lần”

Trước khi thêm cờ `initialized`, hãy hoàn thành câu: “Công việc này cần diễn ra một lần trong phạm vi nào?”. Các câu trả lời khác nhau dẫn đến thiết kế khác nhau.

| Phạm vi | Ví dụ trong ứng dụng Python | Nơi phù hợp để quản lý |
| --- | --- | --- |
| Mỗi đối tượng ứng dụng | Gắn cấu hình hoặc bộ định tuyến | Hàm tạo ứng dụng, hạn chế tác dụng phụ |
| Mỗi worker hoặc event loop | Mở và đóng pool kết nối riêng, nạp bộ nhớ đệm cục bộ | Hook vòng đời phù hợp của máy chủ/framework |
| Mỗi đợt thay đổi lược đồ | Chuyển đổi cấu trúc bảng sang phiên bản yêu cầu | Bước migration có kiểm soát trong quy trình phát hành |
| Mỗi khóa dữ liệu nghiệp vụ | Thêm bản ghi cấu hình mặc định nếu chưa tồn tại | Ràng buộc duy nhất và thao tác ghi có tính lặp an toàn |
| Mỗi kỳ công việc | Lập bản tổng hợp nội bộ cho một ngày UTC xác định | Bộ điều phối và sổ ghi nhận kỳ đã áp dụng |
| Tại một thời điểm | Không cho hai lần tổng hợp cùng sửa một tài nguyên | Khóa hoặc cơ chế cấp quyền sở hữu có phạm vi dùng chung |

Khởi tạo sáu pool kết nối cho sáu worker có thể hoàn toàn đúng. Chạy cùng một migration hoặc tạo sáu bản tổng hợp cho cùng một ngày thì không. Mục tiêu không phải giảm mọi hàm khởi tạo xuống một lần, mà là bảo vệ đúng phạm vi sở hữu.

Ba thuật ngữ cần phân biệt:

- **Điều phối**: quyết định bên nào được nhận việc hoặc được bắt đầu ở thời điểm hiện tại.
- **Chống trùng**: nhận ra nhiều lần thử cùng đại diện cho một công việc logic.
- **Tính lặp an toàn, hay idempotency**: áp dụng lại cùng một công việc không làm tăng thêm tác dụng nghiệp vụ ngoài dự kiến.

Khóa thường hỗ trợ điều phối. Khóa không tự tạo lịch sử hoàn thành. Một hàm gán tổng số bằng kết quả tính lại có thể lặp an toàn; hàm cộng thêm vào tổng số thường cần bảo vệ chống trùng.

## Vì sao hook khởi động bị lặp?

Một cấu hình giả định có hai bản sao dịch vụ, mỗi bản sao chứa ba worker web:

```mermaid
flowchart TD
    A["Bản sao A"] --> A1["Worker A1: startup"]
    A --> A2["Worker A2: startup"]
    A --> A3["Worker A3: startup"]
    B["Bản sao B"] --> B1["Worker B1: startup"]
    B --> B2["Worker B2: startup"]
    B --> B3["Worker B3: startup"]
    A1 --> DB["Cơ sở dữ liệu chung: phân xử khóa kỳ"]
    A2 --> DB
    A3 --> DB
    B1 --> DB
    B2 --> DB
    B3 --> DB
```

Nếu cả sáu worker đều chạy hàm tạo bản tổng hợp trong startup, có sáu lần thử. Khi thay worker, khởi động lại dịch vụ hoặc có giai đoạn bản cũ và bản mới cùng tồn tại, số lần gọi còn có thể tăng. Không nên dùng một số đếm cố định về startup làm điều kiện đúng của ứng dụng.

Với Uvicorn, lifespan chạy độc lập trong từng worker. Vì thế lifespan thích hợp để quản lý tài nguyên của từng instance ứng dụng, không phải cơ chế bầu một bên đại diện cho toàn cụm. [Tài liệu Uvicorn về lifespan](https://uvicorn.dev/concepts/lifespan/).

Các điểm đặt mã sau cần được xem xét riêng:

- **Khi import module**: công cụ kiểm thử, lệnh quản trị hoặc worker đều có thể import. Module nên định nghĩa hàm và cấu hình thay vì âm thầm bắt đầu công việc dùng chung.
- **Trong hàm tạo ứng dụng**: factory có thể được gọi nhiều lần. Tránh gắn việc thay đổi dữ liệu toàn cục vào việc tạo đối tượng ứng dụng.
- **Trong startup/lifespan**: hiểu phạm vi của hook theo server và framework đang dùng. Không suy ra tính duy nhất toàn dịch vụ từ tên “startup”.
- **Trong hook của tiến trình quản lý worker**: dù hook chỉ chạy ở tiến trình quản lý của một máy chủ, vẫn có thể tồn tại nhiều máy chủ hoặc bản sao.
- **Trong lệnh phát hành riêng**: đây là cách tách trách nhiệm tốt, nhưng hai lần phát hành đồng thời vẫn cần cơ chế tuần tự hóa hoặc kiểm tra phiên bản ở nguồn dữ liệu chung.

Django cũng cảnh báo tránh truy vấn cơ sở dữ liệu trong `AppConfig.ready()` vì phương thức này chạy khi khởi động các lệnh quản trị; một số tình huống kiểm thử có thể gọi lại nó. Không chuyển migration hoặc tác vụ định kỳ vào `ready()` để tìm một điểm “chạy duy nhất”. [Tài liệu Django 5.2 về AppConfig.ready](https://docs.djangoproject.com/en/5.2/ref/applications/#django.apps.AppConfig.ready).

### Các cách sửa chỉ có hiệu lực cục bộ

```python
# Minh họa sai nếu mục tiêu là bảo vệ toàn dịch vụ.
initialized = False


def startup():
    global initialized
    if not initialized:
        initialized = True
        # Một thay đổi dùng chung đặt ở đây vẫn có thể bị lặp.
```

Mỗi tiến trình có bộ nhớ riêng. Hai worker có thể đều thấy `False`; cờ cũng mất khi worker kết thúc. Đặt cờ trước công việc còn có thể khiến lần gọi tiếp theo trong chính tiến trình đó bỏ qua một lần thực hiện đã thất bại.

`threading.Lock` chỉ điều phối những luồng cùng chia sẻ đối tượng khóa đó; `asyncio.Lock` không phải khóa liên tiến trình. Biến môi trường giống nhau ở tất cả bản sao chỉ làm tất cả cùng bật một vai trò. Khóa tệp cục bộ cũng không tự mở rộng thành khóa giữa các máy hoặc các filesystem riêng biệt.

`if __name__ == "__main__":` hữu ích để kiểm soát mã khi chạy trực tiếp một module. Nó không cung cấp quyền lãnh đạo cho toàn cụm và có thể không chạy khi server import ứng dụng.

## Tách vòng đời web khỏi vòng đời công việc dùng chung

Một phân chia dễ kiểm soát là:

```text
Quy trình phát hành
  -> bước migration có kiểm soát
  -> xác nhận phiên bản lược đồ phù hợp
  -> cho các worker web sẵn sàng phục vụ

Các worker web
  -> tài nguyên riêng của worker
  -> xử lý yêu cầu
  -> đóng tài nguyên riêng khi dừng

Vai trò điều phối công việc định kỳ
  -> xác định các kỳ cần xử lý
  -> đưa ra các lần thử mang cùng định danh kỳ
  -> bên xử lý bảo vệ kết quả bằng dữ liệu dùng chung
```

Đây là sơ đồ trách nhiệm, không phải hướng dẫn khởi động dịch vụ thật. Số bản sao web không nên quyết định số bộ lập lịch đang hoạt động.

### Khởi tạo cần thực hiện ở đâu?

- **Pool kết nối, bộ nhớ đệm cục bộ**: tạo trong phạm vi worker phù hợp, đóng đúng tài nguyên do worker đó sở hữu. Không dùng khóa toàn cụm để chỉ một worker có pool, vì các worker còn lại vẫn phải phục vụ yêu cầu.
- **Migration**: tách khỏi startup của mọi worker. Theo dõi phiên bản, lỗi và điều kiện cho phép phát hành tiếp. Nếu hai đợt triển khai có thể đồng thời chạy migration, cần cơ chế điều phối của công cụ hoặc quy trình phát hành, không chỉ giả định “thường chỉ có một”.
- **Dữ liệu mặc định**: dùng khóa nghiệp vụ duy nhất và quy tắc cập nhật rõ ràng. Việc tạo lại giá trị mặc định không được ghi đè cấu hình mà người quản trị đã thay đổi.
- **Lịch tổng hợp nội bộ**: có vai trò riêng với chủ sở hữu lịch rõ ràng. Bên xử lý vẫn phải chịu được việc nhận lại cùng kỳ.

Nếu dùng Celery beat, tài liệu 5.5 yêu cầu chỉ có một scheduler hoạt động cho cùng lịch để tránh tạo tác vụ trùng. Tài liệu cũng lưu ý các lần tác vụ định kỳ có thể chồng nhau nếu lần trước chưa xong. Hai vấn đề này cần được giải quyết riêng. [Tài liệu Celery 5.5 về periodic tasks](https://docs.celeryq.dev/en/v5.5.0/userguide/periodic-tasks.html).

Chỉ cấu hình một bản sao scheduler chưa đủ để tuyên bố luôn có một bên hoạt động: thay phiên bản, chuyển quyền sở hữu và khôi phục sau lỗi đều cần được tính đến. Ngược lại, một bộ lập lịch duy nhất cũng không chứng minh một công việc không bao giờ được thử lại.

### Không để mọi worker cùng chờ một công việc không thuộc về mình

Khả năng sẵn sàng phục vụ yêu cầu nên phụ thuộc các điều kiện thật sự cần cho worker đó. Ví dụ, worker không nên tự nhận làm scheduler chỉ vì không thấy scheduler khác, cũng không nên báo sẵn sàng nếu lược đồ bắt buộc chưa phù hợp. Nếu migration thất bại, ghi nhận rõ lỗi của bước phát hành thay vì để nhiều worker lần lượt thử lại một thay đổi lược đồ không an toàn.

## Định danh kỳ chạy và bảo vệ kết quả

Giả sử ứng dụng tạo một bản tổng hợp dữ liệu cục bộ của chính nó cho từng ngày UTC. Có thể định nghĩa:

```text
job_name = local-summary-v1
slot_utc = 2025-02-01T00:00:00Z
run_key  = (job_name, slot_utc)
```

`slot_utc` ở đây là định danh đầu kỳ được quy ước, không phải thời gian thật lúc một worker bắt đầu. Một lần thử bị trễ hoặc thử lại phải giữ nguyên khóa đó.

### Những thành phần nên và không nên nằm trong khóa

| Thành phần | Cách quyết định |
| --- | --- |
| Tên công việc logic | Có, để phân biệt các loại công việc |
| Đơn vị hoặc phạm vi dữ liệu | Có nếu mỗi đơn vị cần kết quả độc lập |
| Kỳ dữ liệu chuẩn hóa | Có, để các lần thử cùng hiểu một kỳ |
| Mã phiên bản nghiệp vụ | Chỉ thay khi muốn chủ động phân biệt cách tính hoặc kết quả |
| PID, hostname, mã worker | Để trong log hoặc thông tin chủ sở hữu, không dùng làm định danh chống trùng |
| UUID mới của mỗi lần thử | Dùng làm `attempt_id`, không thay `run_key` |
| Thời gian hiện tại mỗi lần retry | Không, vì sẽ biến cùng công việc thành khóa mới |
| Mã bản phát hành bất kỳ | Không tự động đưa vào; đổi bản phát hành không nhất thiết có nghĩa phải chạy lại nghiệp vụ |

Nếu cùng `run_key` lại đi kèm đầu vào khác nhau, không nên âm thầm gọi đó là bản sao hợp lệ. Có thể lưu mã phiên bản dữ liệu hoặc dấu vân tay đầu vào để phát hiện xung đột. Khi cần tính lại có chủ đích, hãy định nghĩa chính sách sửa kết quả hoặc phiên bản nghiệp vụ thay vì tùy tiện thêm hậu tố ngẫu nhiên.

### Hai cửa sổ lỗi quan trọng

Một sổ ghi nhận chỉ có ích khi hiểu thời điểm ghi so với hiệu ứng:

```text
Ghi "đã xong" -> commit -> thực hiện thay đổi
                         ^ lỗi tại đây: có thể mất việc

Thực hiện thay đổi -> commit -> ghi "đã xong"
                              ^ lỗi tại đây: có thể lặp thay đổi
```

Nếu cả sổ ghi nhận và hiệu ứng đều nằm trong cùng một cơ sở dữ liệu giao dịch, thiết kế ưu tiên là:

```text
BEGIN
  thử thêm khóa kỳ chưa tồn tại
  nếu đã tồn tại: bỏ qua hiệu ứng
  nếu thêm được: áp dụng hiệu ứng dữ liệu
COMMIT
```

Ràng buộc duy nhất phân xử các bên cạnh tranh; transaction gắn việc ghi nhận với hiệu ứng. Nếu transaction bị rollback thì cả hai cùng mất. Đây là bảo đảm cho thay đổi đã commit trong phạm vi giao dịch đó, không phải lời hứa hàm Python chỉ được gọi một lần.

Không dùng chuỗi “SELECT thấy chưa có, rồi INSERT” làm cơ chế duy nhất. Hai phiên có thể đều đọc thấy chưa có trước khi bên nào ghi. Kiểm tra trước có thể phục vụ hiển thị, nhưng quyết định cuối cùng phải dựa vào thao tác nguyên tử hoặc ràng buộc ở nơi dùng chung.

### Tránh lặp cùng kỳ khác với tránh chạy chồng

Giả sử kỳ ngày thứ nhất chạy lâu sang ngày thứ hai:

- Khóa duy nhất theo `run_key` chặn việc áp dụng lại ngày thứ nhất.
- Nó không chặn ngày thứ hai chạy song song vì đó là khóa khác.
- Nếu hai kỳ đụng cùng tài nguyên không chịu được chạy song song, cần thêm giới hạn đồng thời theo tài nguyên hoặc theo `job_name`.
- Nếu hai kỳ độc lập, không nên khóa toàn bộ ứng dụng chỉ để ngăn trùng từng kỳ.

Hãy chọn riêng chính sách khi kỳ trước chưa xong: chờ, bỏ kỳ mới, xếp hàng hay gộp. “Không chạy chồng” mà không có chính sách cho kỳ bị hoãn dễ biến thành mất công việc âm thầm.

## Sản phẩm mẫu: fixture ngoại tuyến, mỗi kỳ chỉ cộng một lần

Ví dụ sau minh họa một hiệu ứng vốn không lặp an toàn: cộng `1` vào bộ đếm tổng hợp. Sổ `applied_slots` biến nhiều lần thử cùng kỳ thành tối đa một lần cộng đã commit.

Phạm vi và điều kiện của fixture:

- Python 3.12 với module `sqlite3`; SQLite đi kèm phải từ 3.24.0 để hỗ trợ cú pháp UPSERT dùng ở đây.
- Hai tên worker chỉ mô phỏng hai bên xử lý bằng các luồng, mỗi lần thử dùng kết nối riêng. Đây không phải phép kiểm chứng mô hình tiến trình của WSGI/ASGI hay hệ thống phân tán.
- Chỉ có hai kỳ cố định và số lần gọi hữu hạn; không dùng đồng hồ hệ thống để phát lịch, không có vòng lặp nền.
- Tất cả ghi dữ liệu nằm trong thư mục tạm và cùng một cơ sở dữ liệu. Không thay đường dẫn bằng cơ sở dữ liệu của ứng dụng thật.
- Kết quả bên dưới là kết quả kỳ vọng để đối chiếu, không phải bản ghi đã thực thi trên một dịch vụ.

Ba quyết định thiết kế của sản phẩm mẫu:

1. **Khóa chính gồm công việc và kỳ UTC:** Hai bên xử lý cùng kỳ gặp cùng ràng buộc; tên worker chỉ là thông tin truy vết nên không biến mỗi lần thử thành công việc mới.
2. **Biên nhận và phép cộng cùng transaction:** Chỉ commit khi cả hai thành công; nhánh `fail_before_commit` kiểm tra trường hợp biên sau hiệu ứng nhưng trước commit, tránh sổ ghi thành công giả.
3. **Kết nối riêng và nguồn dữ liệu chung:** Mỗi lần thử mở kết nối riêng tới cùng tệp tạm để nơi lưu trữ phân xử cạnh tranh. Không truyền kết nối SQLite giữa các luồng và không dựa vào khóa trong RAM.

Đầu ra hoàn chỉnh gồm mã fixture bên dưới, hai biên nhận và bộ đếm bằng `2` sau bốn lần thử không lỗi; replay không đổi trạng thái. Đây là hợp đồng kỳ vọng, không phải kết quả đã chạy thử.

Ở cấp SQLite, `BEGIN IMMEDIATE` yêu cầu bắt đầu giao dịch ghi ngay và có thể gặp `SQLITE_BUSY` khi có bên ghi khác. `timeout` không loại bỏ khả năng hết thời gian chờ. [Tài liệu SQLite về transaction](https://www.sqlite.org/lang_transaction.html).

Fixture chủ động dùng `autocommit=True` và các câu SQL `BEGIN`, `COMMIT`, `ROLLBACK` tường minh. Không thay chúng bằng `Connection.commit()` hoặc `rollback()` trong chế độ này vì hai phương thức đó không có tác dụng khi `autocommit=True`. [Tài liệu Python 3.12 về điều khiển transaction](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute).

```python
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3


JOB_NAME = "local-summary-v1"
SLOTS = (
    "2025-02-01T00:00:00Z",
    "2025-02-02T00:00:00Z",
)


class FixtureFailure(RuntimeError):
    pass


def connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path, timeout=3.0, autocommit=True)


def prepare_fixture(path: Path) -> None:
    # Chỉ chuẩn bị fixture trước khi tạo các lần thử cạnh tranh.
    with closing(connect(path)) as con:
        con.executescript("""
            CREATE TABLE applied_slots (
                job_name TEXT NOT NULL,
                slot_utc TEXT NOT NULL,
                first_worker TEXT NOT NULL,
                PRIMARY KEY (job_name, slot_utc)
            );
            CREATE TABLE local_summary (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                applied_count INTEGER NOT NULL
            );
            INSERT INTO local_summary VALUES (1, 0);
        """)


def read_state(path: Path) -> tuple[int, int]:
    with closing(connect(path)) as con:
        receipts = con.execute(
            "SELECT COUNT(*) FROM applied_slots"
        ).fetchone()[0]
        total = con.execute(
            "SELECT applied_count FROM local_summary WHERE id = 1"
        ).fetchone()[0]
        return receipts, total


def apply_slot(
    path: Path,
    slot: str,
    worker: str,
    *,
    fail_before_commit: bool = False,
) -> str:
    con = connect(path)
    try:
        con.execute("BEGIN IMMEDIATE")
        cursor = con.execute(
            """
            INSERT INTO applied_slots (job_name, slot_utc, first_worker)
            VALUES (?, ?, ?)
            ON CONFLICT (job_name, slot_utc) DO NOTHING
            """,
            (JOB_NAME, slot, worker),
        )
        if cursor.rowcount == 0:
            con.execute("COMMIT")
            return "duplicate"

        con.execute(
            "UPDATE local_summary "
            "SET applied_count = applied_count + 1 WHERE id = 1"
        )
        if fail_before_commit:
            raise FixtureFailure("Loi gia lap truoc commit")
        con.execute("COMMIT")
        return "applied"
    except BaseException:
        # Hoàn tác rồi chuyển tiếp lỗi, không biến lỗi DB thành 'duplicate'.
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def main() -> None:
    if sqlite3.sqlite_version_info < (3, 24, 0):
        raise RuntimeError("Fixture can SQLite >= 3.24.0")

    with TemporaryDirectory(prefix="own-summary-fixture-") as directory:
        path = Path(directory) / "fixture.sqlite3"
        prepare_fixture(path)

        # Cả biên nhận và phép cộng phải mất khi giao dịch thất bại.
        try:
            apply_slot(path, SLOTS[0], "failure-case", fail_before_commit=True)
        except FixtureFailure:
            pass
        else:
            raise AssertionError("Thieu loi gia lap")
        assert read_state(path) == (0, 0)

        # Bốn lần thử, nhưng chỉ có hai công việc logic.
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(apply_slot, path, slot, worker)
                for slot in SLOTS
                for worker in ("worker-a", "worker-b")
            ]
            outcomes = [future.result() for future in futures]

        assert Counter(outcomes) == Counter({"applied": 2, "duplicate": 2})
        assert read_state(path) == (2, 2)

        # Thử lại bằng các kết nối mới vẫn dùng cùng khóa kỳ.
        for slot in SLOTS:
            assert apply_slot(path, slot, "replay") == "duplicate"
        assert read_state(path) == (2, 2)

        print(sorted(Counter(outcomes).items()))
        print("receipts,total:", read_state(path))


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng nếu fixture hoàn thành mà không có lỗi môi trường:

```text
[('applied', 2), ('duplicate', 2)]
receipts,total: (2, 2)
```

Không có điều kiện nào yêu cầu `worker-a` luôn thắng. Thứ tự được hệ điều hành lập lịch không phải một phần hợp đồng. Các kết nối độc lập đại diện cho bên cạnh tranh; sự phân xử diễn ra trong cơ sở dữ liệu, không dựa vào biến dùng chung của Python.

`ON CONFLICT (job_name, slot_utc) DO NOTHING` chỉ bỏ thao tác khi trùng ràng buộc mục tiêu; không phải cách nuốt mọi lỗi dữ liệu. Cú pháp này dựa trên tính duy nhất được khai báo ở bảng. [Tài liệu SQLite về UPSERT](https://www.sqlite.org/lang_upsert.html).

### Đọc đúng điều fixture đã chứng minh

1. Trường hợp lỗi được chèn sau phép cộng nhưng trước commit. Biên nhận và phép cộng đều rollback, nên lần sau còn có thể áp dụng kỳ đó.
2. Sau khi một transaction commit, lần thử cùng khóa không cộng nữa.
3. Kết nối mới vẫn nhìn thấy sổ trong cùng tệp, nên cơ chế không phụ thuộc cờ trong RAM.
4. Fixture không bảo đảm mọi kỳ luôn được hoàn thành. Nếu tất cả lần thử của một kỳ đều lỗi, kỳ đó chưa được áp dụng và cần chính sách phục hồi.
5. SQLite ở đây tuần tự hóa các giao dịch ghi, kể cả khác kỳ. Không suy ra đặc tính thông lượng, khóa hay sẵn sàng của cụm máy chủ từ ví dụ nhỏ này.

`read_state()` được gọi khi không còn thao tác ghi song song trong fixture. Nó chỉ hỗ trợ kiểm tra hậu điều kiện, không phải API đọc ảnh chụp nhất quán tùy ý giữa hai câu SELECT lúc hệ thống đang thay đổi.

Nếu gặp lỗi khóa hoặc lỗi I/O, ví dụ đưa lỗi ra ngoài. Hệ thống thật cần phân loại lỗi có thể thử lại, giới hạn số lần thử, giữ nguyên khóa kỳ và có đường kiểm tra thủ công sau khi hết giới hạn. Tuyệt đối không ghi “thành công” chỉ vì lần thử không lấy được quyền ghi.

## Từ fixture tới thiết kế dùng chung giữa nhiều worker

### Khi hiệu ứng nằm trong một cơ sở dữ liệu giao dịch

Một triển khai dùng PostgreSQL có thể giữ cùng nguyên tắc: khóa duy nhất theo công việc logic, thêm biên nhận có điều kiện và thực hiện thay đổi trong cùng transaction. Với PostgreSQL 17, `ON CONFLICT (job_name, slot_utc) DO NOTHING` và `RETURNING` có thể giúp xác định thao tác có thêm được hàng hay không. Đây là tính năng cụ thể của PostgreSQL, không phải cú pháp bảo đảm giống nhau ở mọi hệ quản trị. [Tài liệu PostgreSQL 17 về INSERT](https://www.postgresql.org/docs/17/sql-insert.html).

Những điều phải giữ nguyên khi chuyển công nghệ:

- Tất cả worker liên quan phải dùng cùng nguồn sự thật và cùng cách tạo khóa.
- Có ràng buộc duy nhất thật trong cơ sở dữ liệu, không chỉ kiểm tra trong ORM.
- Biên nhận và hiệu ứng phải cùng ranh giới commit.
- Lỗi timeout hoặc mất kết nối khi commit có thể khiến bên gọi không biết kết quả. Lần đối chiếu hoặc thử lại phải dùng khóa cũ, không tạo công việc mới.
- Cần giữ biên nhận đủ lâu cho cửa sổ có thể nhận lại công việc. Xóa biên nhận quá sớm có thể cho phép áp dụng lại một kỳ cũ.

Một câu lệnh ghi có `ON CONFLICT` không tự làm mọi nghiệp vụ lặp an toàn. Ví dụ, nếu mỗi lần trùng lại thực hiện `counter = counter + 1`, kết quả vẫn tăng nhiều lần dù bản thân câu lệnh chạy nguyên tử.

### Khi cần thêm khóa chống chạy chồng

Nếu nhiều kỳ cùng sửa một tài nguyên không thể cập nhật đồng thời, có thể dùng khóa theo tài nguyên, ngoài sổ chống trùng theo kỳ. Quyền sở hữu phải bao trùm đúng vùng thao tác, không được thả khóa ngay sau bước kiểm tra rồi mới làm công việc cần bảo vệ.

PostgreSQL có advisory lock ở mức session và mức transaction. Khóa mức transaction được nhả khi giao dịch kết thúc; khóa mức session tồn tại đến khi nhả tường minh hoặc session kết thúc, không bị hoàn tác theo rollback. Khi có connection pool, cần đặc biệt tránh trả kết nối còn giữ khóa session về pool. [Tài liệu PostgreSQL 17 về advisory locks](https://www.postgresql.org/docs/17/explicit-locking.html#ADVISORY-LOCKS).

Một sai lầm điển hình:

```text
A lấy khóa -> làm xong -> nhả khóa
B lấy được cùng khóa sau A -> làm lại cùng kỳ
```

Hai bên không chạy cùng lúc nhưng vẫn làm hai lần. Vì vậy, khi yêu cầu là “mỗi kỳ chỉ áp dụng một lần”, kiểm tra sổ chống trùng vẫn cần thiết. Khóa chỉ ngăn chạy chồng không thay thế định danh công việc.

### Khi công việc dài hoặc quyền sở hữu có thể hết hạn

Giữ transaction mở suốt công việc dài làm tăng thời gian giữ tài nguyên và phạm vi ảnh hưởng khi lỗi. Có thể cần mô hình trạng thái bền vững như:

```text
pending -> running(owner, lease_until, generation) -> succeeded
               |
               +-> failed hoặc chờ tiếp quản sau khi hết quyền sở hữu
```

Đây là mô hình thiết kế, không phải một bảng trạng thái đã đủ để triển khai. Cần giải quyết đồng thời các câu hỏi:

- Bên nào được đổi `pending` sang `running` bằng thao tác nguyên tử?
- Chỉ chủ sở hữu hiện tại mới được gia hạn và ghi hoàn thành bằng cách nào?
- Khi máy dừng quá lâu, chủ cũ còn khả năng ghi sau khi chủ mới đã tiếp quản không?
- Nguồn thời gian nào xác định hết hạn và cơ chế nào phát hiện công việc bị bỏ dở?

`lease_until` là thời hạn quyền sở hữu, không phải bằng chứng chủ cũ đã dừng. Nếu dùng số thế hệ tăng dần làm **fencing token**, nơi nhận ghi phải từ chối thế hệ cũ. Chỉ thêm cột `generation` vào log mà không kiểm tra ở điểm ghi không ngăn được chủ cũ tạo hiệu ứng muộn. Với thao tác không hỗ trợ fencing, vẫn cần cơ chế lặp an toàn hoặc đối chiếu phù hợp.

Không tự chế một cơ chế lease cho tác vụ ngắn chỉ cần một transaction. Chọn thiết kế đơn giản nhất đáp ứng cả lỗi cạnh tranh lẫn lỗi dừng giữa chừng.

### Khi hiệu ứng nằm ngoài transaction

Ví dụ SQLite không bao gồm hiệu ứng ở dịch vụ khác. Nếu một thao tác bên ngoài đã thành công nhưng worker dừng trước khi ghi biên nhận, thử lại có thể lặp hiệu ứng. Nếu ghi biên nhận trước rồi mới thực hiện, có thể mất hiệu ứng.

Ở mức kiến trúc, có thể cần idempotency key được nơi nhận hỗ trợ hoặc mô hình outbox: commit ý định cùng dữ liệu nội bộ, sau đó xử lý ý định theo một hợp đồng giao nhận rõ ràng. Outbox vẫn cần chống trùng ở phía áp dụng vì việc chuyển giao có thể lặp. Không suy rộng bảo đảm của một transaction cục bộ thành “exactly once” trên nhiều hệ thống độc lập.

## Kỳ bị bỏ lỡ, thay phiên bản và dừng worker

### Định nghĩa chính sách thời gian trước khi phục hồi

Một lịch “mỗi ngày” còn thiếu nhiều thông tin: ngày theo UTC hay múi giờ nghiệp vụ, dữ liệu lấy đến thời điểm nào, xử lý ngày không tồn tại hoặc lặp giờ do DST ra sao, và có chạy bù hay không.

Các chính sách phổ biến cần được chọn có chủ đích:

| Tình huống | Lựa chọn cần định nghĩa |
| --- | --- |
| Scheduler ngừng qua nhiều kỳ | Chạy bù từng kỳ, chỉ xử lý kỳ mới nhất hoặc ghi nhận bỏ qua |
| Kỳ trước vẫn đang xử lý | Chờ có giới hạn, xếp hàng, gộp hoặc bỏ kỳ mới |
| Chạy lại dữ liệu cũ | Giữ nguyên khóa và bỏ qua, sửa kết quả hoặc tạo phiên bản tính mới có chủ đích |
| Đổi múi giờ hoặc biểu thức lịch | Xác định ánh xạ kỳ cũ và kỳ mới để tránh tạo hai định danh cho cùng ý nghĩa |
| Lỗi kéo dài | Có giới hạn thử lại, trạng thái thất bại và kênh để người vận hành kiểm tra |

Với công việc tổng hợp từng ngày, nên lưu định danh kỳ chuẩn hóa tách khỏi thời điểm bắt đầu, kết thúc và thời gian quan sát được ở worker. Không lấy `now()` của lần thử lại làm kỳ dữ liệu. Nếu muốn chạy bù, nguồn xác định các kỳ còn thiếu phải bền vững, không chỉ là bộ nhớ của scheduler trước khi nó dừng.

### Thay phiên bản có khoảng chồng

Trong một đợt thay phiên bản, worker cũ có thể vẫn đang hoàn tất công việc khi worker mới đã sẵn sàng. Cả hai phải hiểu cùng định danh kỳ và giao thức sở hữu. Nếu thay cách tính, hãy quyết định trước liệu kết quả cũ còn hợp lệ hay cần quy trình tính lại riêng.

Đối với thay đổi lược đồ, cần xét tính tương thích giữa mã cũ và mới trong khoảng chồng. “Chỉ chạy migration một lần” không tự giải quyết việc worker cũ không đọc được lược đồ mới.

### Dừng có trật tự không thay thế phục hồi sau lỗi

Khi dừng bình thường, bên xử lý có thể ngừng nhận việc mới, hoàn tất hoặc hủy công việc theo thời hạn và đóng tài nguyên riêng. Nhưng không được dựa duy nhất vào `finally` hoặc shutdown hook để trả quyền sở hữu: tiến trình có thể kết thúc đột ngột.

Với transaction ngắn, cơ sở dữ liệu chịu trách nhiệm hoàn tất hoặc rollback theo trạng thái giao dịch. Với quyền sở hữu dài hạn, cần chính sách khôi phục khi không có thông báo dừng. Không xóa biên nhận thành công lúc shutdown; biên nhận đó phải tiếp tục bảo vệ khi worker khác bắt đầu.

## Quan sát và kiểm tra tính đúng

Một dòng “job started” từ mỗi worker chưa đủ để kết luận có hiệu ứng trùng. Cần phân biệt lần thử với kết quả đã áp dụng.

Các trường log hữu ích gồm `job_name`, `slot_utc`, `attempt_id`, vai trò, mã worker, phiên bản ứng dụng, kết quả, thời lượng và mã lỗi. `run_key` giúp nối các lần thử của cùng kỳ. Không ghi bí mật hoặc toàn bộ dữ liệu nghiệp vụ vào log chỉ để chẩn đoán trùng.

Có thể theo dõi các số đo tổng hợp:

- Số lần thử được bắt đầu, áp dụng, bỏ qua do trùng và thất bại.
- Số kỳ đến hạn nhưng chưa thành công, cùng tuổi của kỳ còn thiếu lâu nhất.
- Thời gian chờ quyền sở hữu và số lần hết thời gian chờ.
- Số lần quyền sở hữu hết hạn hoặc ghi từ thế hệ cũ bị từ chối nếu có lease.

Không dùng định danh từng kỳ hoặc UUID từng lần thử làm nhãn metric không giới hạn; để chúng trong log hoặc kho lịch sử. Tỷ lệ bỏ qua trùng tăng sau khi nâng số worker gợi ý có nhiều nguồn tạo lần thử, nhưng cần kiểm tra dữ liệu để biết hiệu ứng có thật sự bị lặp hay không.

### Ma trận đối chiếu lỗi

| Ca cần xem xét | Hậu điều kiện mong muốn |
| --- | --- |
| Hai bên cùng nhận một khóa kỳ | Tối đa một hiệu ứng đã commit cho khóa đó |
| Lỗi trước commit | Không còn biên nhận thành công tách rời hiệu ứng |
| Dừng sau commit, trước khi bên gọi biết kết quả | Đối chiếu hoặc thử lại cùng khóa không tăng hiệu ứng |
| Khởi động worker mới | Không quên các kỳ đã áp dụng còn trong cửa sổ bảo vệ |
| Hai kỳ khác nhau chạy đồng thời | Không xung đột nếu nghiệp vụ cho phép; nếu không phải có điều phối theo tài nguyên |
| Cơ sở dữ liệu không truy cập được | Báo lỗi hoặc chờ có giới hạn, không giả vờ đã xử lý |
| Chủ cũ tiếp tục sau khi mất lease | Điểm ghi từ chối quyền cũ hoặc hiệu ứng vẫn lặp an toàn |
| Không có bên nào chạy thành công | Kỳ còn thiếu được nhìn thấy, không nhầm chống trùng với bảo đảm hoàn thành |

Fixture chỉ bao phủ một phần ma trận: rollback có chủ đích, các lần thử cạnh tranh và replay qua kết nối mới. Trường hợp mất tiến trình hoặc sự cố commit cần kiểm thử tích hợp riêng trên môi trường kiểm thử được kiểm soát; không giả định một ngoại lệ Python đã mô phỏng toàn bộ các lỗi đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tăng từ một lên nhiều worker thì cùng công việc được gọi ở mọi startup. | Hook có phạm vi từng worker; tác vụ dùng chung bị nhân số lần thử theo số worker và lần khởi động. | Giữ pool riêng trong lifespan; chuyển migration sang bước phát hành có kiểm soát và lịch sang vai trò điều phối riêng. |
| Dùng cờ `initialized` hoặc `asyncio.Lock` để bảo vệ cả cụm. | Các tiến trình không chia sẻ cờ hay đối tượng khóa; restart còn xóa trạng thái RAM. | Dùng ràng buộc duy nhất tại nguồn dữ liệu chung cho khóa nghiệp vụ; chỉ dùng khóa cục bộ cho đúng phạm vi của nó. |
| `SELECT` không thấy biên nhận rồi cộng dữ liệu trước khi `INSERT`. | Hai bên có thể cùng đọc thấy chưa có và cùng tạo hiệu ứng. | Để thao tác thêm có điều kiện dựa trên khóa duy nhất quyết định quyền áp dụng, rồi ghi hiệu ứng trong cùng transaction. |
| Giữ khóa suốt công việc nhưng cùng kỳ vẫn được áp dụng hai lần nối tiếp. | Khóa chặn chạy chồng, không lưu lịch sử hoàn thành. | Sau khi có quyền thao tác vẫn kiểm tra/ghi sổ kỳ nguyên tử; lần đến sau thấy biên nhận thì bỏ qua hiệu ứng. |
| Ghi `succeeded` ở transaction khác với phép cập nhật tổng hợp. | Ghi trước có thể mất việc; ghi sau có thể lặp hiệu ứng nếu dừng giữa hai commit. | Với hiệu ứng nội bộ, đưa cả biên nhận và cập nhật vào một transaction; rollback cả hai khi lỗi. |
| Retry dùng `now()`, UUID mới hoặc mã bản phát hành làm khóa kỳ. | Mỗi lần thử trông như công việc mới, khiến chống trùng không còn hiệu lực. | Giữ `run_key` theo công việc và kỳ chuẩn hóa; để UUID trong `attempt_id`, chỉ đổi phiên bản nghiệp vụ khi có quyết định tính lại. |
| Bắt mọi lỗi SQLite và trả `duplicate`. | Timeout, lỗi I/O hoặc lỗi dữ liệu bị che thành kết quả bình thường, làm kỳ còn thiếu biến mất khỏi giám sát. | Chỉ trả `duplicate` khi thêm biên nhận không được do trùng khóa mục tiêu; rollback và chuyển tiếp các lỗi khác, sau đó phân loại retry có giới hạn. |

## Bài thực hành

Các bài dùng dữ kiện giả định độc lập. Nộp bảng, phép tính hoặc thiết kế văn bản; không khởi động server, scheduler hay kết nối cơ sở dữ liệu thật.

1. **Phân loại phạm vi:** Một ứng dụng có hai bản sao, mỗi bản sao bốn worker. Mỗi startup mở pool riêng và thử thêm cùng bản ghi cấu hình mặc định. Đầu ra: bảng hai dòng nêu phạm vi, số pool cần có, ràng buộc cho bản ghi mặc định và một lý do cờ `initialized` không đủ.
2. **Tính kết quả fixture:** Một tệp fixture mới có bộ đếm bằng `0`, hai kỳ UTC cố định, mỗi kỳ được thử ba lần. Mọi giao dịch hoàn thành không lỗi và sổ không bị xóa. Đầu ra: bốn số `applied`, `duplicate`, số biên nhận và bộ đếm, kèm bất biến dùng để suy ra. Không sửa chương trình thành lịch nền.
3. **Xử lý biên khóa nối tiếp:** Hai bên A và B cùng nhận khóa kỳ `(local-summary-v1, 2025-02-01T00:00:00Z)`. A giữ khóa theo `job_name` suốt lúc cộng rồi nhả; B lấy cùng khóa và cộng tiếp. Đầu ra: chỉ ra điều kiện còn thiếu và viết chuỗi bước sửa để tổng chỉ tăng một lần dù hai bên chạy nối tiếp.
4. **Phân tích lỗi giao dịch:** Hệ thống ghi `succeeded` rồi commit ở bước thứ nhất; cập nhật tổng hợp và commit ở bước thứ hai. Worker dừng giữa hai bước. Cả hai bảng ở cùng cơ sở dữ liệu. Đầu ra: mô tả trạng thái bị bỏ lại và thiết kế lại ranh giới transaction, gồm kết quả mong đợi nếu lỗi trước commit cuối.
5. **Thiết kế qua lần đổi phiên bản:** Kỳ K đã hoàn thành ở bản ứng dụng A. Bản B tự thêm mã bản phát hành vào mọi `run_key`; nguồn đầu vào và cách tính của K không đổi. Đầu ra: nêu nguy cơ và lập bảng quyết định hai trường hợp “chỉ đổi mã triển khai” và “chủ động đổi công thức tính”, ghi chính sách khóa/kết quả cũ cho từng trường hợp.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Bảng có thể gồm: pool thuộc từng worker, cần tám pool với giả định mỗi worker mở một pool; bản ghi mặc định thuộc khóa dữ liệu dùng chung, cần khóa nghiệp vụ duy nhất và quy tắc không ghi đè thay đổi hợp lệ. Cờ RAM không chia sẻ giữa các tiến trình và không sống qua khởi động lại, nên không bảo vệ bản ghi chung.
2. `applied = 2`, `duplicate = 4`, hai biên nhận và bộ đếm bằng `2`. Có sáu lần thử cho hai công việc logic; bất biến là mỗi khóa đã commit tương ứng đúng một lần cộng trong cùng transaction.
3. Còn thiếu sổ hoàn thành theo kỳ. Chuỗi sửa: lấy quyền thao tác nếu cần chống chạy chồng → bắt đầu transaction → thêm biên nhận theo khóa kỳ có ràng buộc duy nhất → chỉ cộng nếu thêm được → commit → nhả quyền. Bên B sau khi lấy khóa thấy biên nhận cũ nên không cộng. Khóa riêng lẻ chỉ ngăn hai bên chạy cùng lúc.
4. Sau bước một có `succeeded` nhưng chưa có cập nhật tổng hợp; retry nhìn sổ sẽ bỏ qua công việc chưa làm. Gộp thêm biên nhận có điều kiện và thay đổi tổng hợp vào một transaction. Nếu lỗi trước commit cuối, cả hai rollback nên retry còn có thể áp dụng kỳ; nếu commit thành công thì cả hai tồn tại.
5. Khóa mới khiến K trông như công việc chưa từng làm và có thể tạo hiệu ứng lần nữa. Bảng quyết định: chỉ đổi mã triển khai → giữ khóa nghiệp vụ và biên nhận cũ, bỏ qua K đã hoàn thành; chủ động đổi công thức → định nghĩa phiên bản tính mới và chính sách thay thế hoặc lưu kết quả riêng. Không cộng thêm vào kết quả cũ một cách vô điều kiện, vì tính lại có chủ đích vẫn cần hợp đồng dữ liệu rõ ràng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một pool riêng cho mỗi worker có thể đúng nhưng một scheduler trong mỗi worker lại sai?
2. Nếu `attempt_id` đổi ở mỗi lần thử, `run_key` có cần đổi theo không? Vì sao?
3. Một khóa kỳ duy nhất có ngăn hai kỳ khác nhau đụng cùng tài nguyên không?
4. Nếu đã hết thời hạn lease, có thể kết luận chủ cũ không còn khả năng ghi không? Điểm ghi cần kiểm tra gì?
5. Vì sao log “job started” không đủ chứng minh có hiệu ứng trùng hoặc công việc đã hoàn thành?
6. Một transaction cục bộ có bảo đảm “exactly once” cho hiệu ứng tại dịch vụ bên ngoài không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Pool là tài nguyên phục vụ yêu cầu của chính worker nên thường được tạo/đóng theo worker. Scheduler tạo lần thử cho lịch dùng chung; nhiều scheduler cho cùng lịch có thể nhân số lần phát tác vụ, nên phải xác định quyền sở hữu lịch riêng.
2. Không. `attempt_id` định danh lần thử để quan sát; `run_key` định danh cùng công việc logic để chống trùng. Đổi cả hai sẽ làm retry vượt qua sổ bảo vệ.
3. Không, hai kỳ là hai khóa khác nhau. Nếu chúng tranh cùng tài nguyên không chịu được đồng thời, cần điều phối theo tài nguyên và chính sách chờ, xếp hàng, gộp hoặc bỏ kỳ rõ ràng.
4. Không. Chủ cũ có thể chỉ tạm dừng rồi hoạt động trở lại; nơi nhận ghi phải kiểm tra fencing token và từ chối thế hệ cũ nếu thiết kế dùng fencing. Chỉ lưu số thế hệ vào log không đủ ngăn ghi muộn.
5. Đó mới là dấu vết bắt đầu một lần thử. Cần đối chiếu `run_key`, kết quả `applied`/`duplicate`/lỗi và dữ liệu đã commit để phân biệt số lần thử với số hiệu ứng thực sự.
6. Không, commit cục bộ không bao trùm dịch vụ ngoài. Cần hợp đồng chống trùng nơi nhận hoặc thiết kế như outbox kèm xử lý lặp an toàn; nếu mất phản hồi vẫn phải đối chiếu bằng cùng khóa nghiệp vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Đã ghi phạm vi sở hữu của từng khởi tạo: worker, thay đổi lược đồ, khóa dữ liệu hoặc kỳ công việc.
- [ ] Startup/lifespan chỉ tạo và đóng tài nguyên thuộc worker, không âm thầm khởi động lịch dùng chung.
- [ ] Migration có bước riêng và điều kiện dừng phát hành khi lỗi, không để mọi worker tự thử sửa lược đồ.
- [ ] Có chủ sở hữu lịch rõ ràng; thay phiên bản hoặc chuyển quyền không tạo hai scheduler cho cùng lịch ngoài chính sách.
- [ ] Mọi lần thử cùng công việc tạo cùng khóa kỳ chuẩn hóa; PID, UUID và mã bản phát hành không tự làm đổi khóa.
- [ ] Nguồn dữ liệu chung có ràng buộc duy nhất thật; biên nhận và hiệu ứng nội bộ cùng ranh giới commit.
- [ ] Đã đối chiếu hậu điều kiện cho cạnh tranh, rollback trước commit và replay qua kết nối mới bằng fixture hữu hạn.
- [ ] Lỗi khóa/timeout không bị báo thành công; retry có giới hạn và giữ nguyên khóa kỳ.
- [ ] Chính sách chạy chồng, kỳ bị bỏ lỡ và thời hạn giữ biên nhận được ghi rõ, có cách phát hiện kỳ còn thiếu.
- [ ] Nếu dùng lease, điểm ghi từ chối quyền cũ; nếu có hiệu ứng bên ngoài, không áp dụng bảo đảm transaction cục bộ cho nó.
- [ ] Log phân biệt lần thử với hiệu ứng đã commit, không chứa bí mật và không đưa UUID vô hạn vào nhãn metric.
- [ ] Ví dụ và bài tập chỉ dùng dữ liệu giả lập, thư mục tạm và số lần thử hữu hạn; không có lịch nền hay lệnh triển khai thật.

## Tổng kết

Điểm cần giữ khi thiết kế vòng đời máy chủ là: **tài nguyên cục bộ thuộc worker; công việc dùng chung cần định danh và nguồn sự thật dùng chung**. Tách vai trò giúp giảm số lần thử không cần thiết. Ràng buộc dữ liệu, transaction và hợp đồng phục hồi mới quyết định kết quả có chịu được cạnh tranh và khởi động lại hay không.

## Tài liệu tham khảo

1. [Uvicorn – Lifespan](https://uvicorn.dev/concepts/lifespan/): Tra phạm vi lifespan theo từng instance và việc mỗi worker thực thi độc lập.
2. [Django 5.2 – AppConfig.ready](https://docs.djangoproject.com/en/5.2/ref/applications/#django.apps.AppConfig.ready): Tra cảnh báo truy vấn cơ sở dữ liệu khi khởi động và trường hợp hook được gọi lại.
3. [Celery 5.5 – Periodic Tasks](https://docs.celeryq.dev/en/v5.5.0/userguide/periodic-tasks.html): Tra yêu cầu một scheduler cho cùng lịch, múi giờ và nguy cơ các lần chạy chồng nhau.
4. [Python 3.12 – sqlite3 transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute): Tra `autocommit`, `in_transaction` và hành vi các phương thức commit/rollback.
5. [SQLite – Transactions](https://www.sqlite.org/lang_transaction.html): Tra `BEGIN IMMEDIATE`, giới hạn một bên ghi và lỗi bận khi cạnh tranh.
6. [SQLite – UPSERT](https://www.sqlite.org/lang_upsert.html): Tra ràng buộc duy nhất làm mục tiêu `ON CONFLICT` và phạm vi áp dụng của `DO NOTHING`.
