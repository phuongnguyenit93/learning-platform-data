# Cấu hình logging, cấp độ log và đích ghi phù hợp môi trường

> **Trọng tâm bài học:** Chọn cấp độ, đường đi và đích nhận log để giải thích được kết quả của một tác vụ Python trong từng môi trường. **Nguyên tắc cốt lõi:** Cấu hình tại điểm khởi động, kiểm soát ngưỡng ở đúng logger/handler và chỉ ghi dữ liệu tối thiểu được phép, thay vì ghi mọi thứ để chẩn đoán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt logger, handler, formatter và filter; giải thích vì sao một sự kiện không xuất hiện hoặc xuất hiện hai lần.
- Đặt mức log theo ý nghĩa của sự kiện, không theo mong muốn “cho dễ nhìn”.
- Chọn luồng console hoặc tệp có xoay vòng theo nơi triển khai.
- Đọc và kiểm tra cấu hình môi trường trước khi khởi tạo logging.
- Thiết kế log đủ để đối chiếu một tác vụ mà không ghi bí mật hay toàn bộ dữ liệu đầu vào.

Một công cụ dòng lệnh có thể trả đúng kết quả nhưng vẫn rất khó hỗ trợ nếu không biết bước nào đã thất bại. Một dịch vụ web có thể trả lỗi mà log chỉ ghi “có lỗi”. Trong cả hai trường hợp, vấn đề không được giải quyết bằng cách in thêm mọi dữ liệu đang có. Cần chọn **sự kiện đáng ghi, mức độ nghiêm trọng, nơi nhận và dữ liệu được phép xuất hiện**.

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python: cùng một phần nghiệp vụ có thể được gọi từ CLI, API hoặc tác vụ nền, nhưng cách cấu hình log phải theo môi trường chạy. Đóng gói mã nghiệp vụ không nên đồng thời áp đặt nơi lưu log cho mọi ứng dụng sử dụng nó.

Ví dụ dùng API thư viện chuẩn được đối chiếu với tài liệu **Python 3.14**. Toàn bộ dữ liệu minh họa là fixture giả do ứng dụng sở hữu: ba số nguyên trong bộ nhớ. Không cần cơ sở dữ liệu, thông tin đăng nhập, máy chủ WSGI/ASGI, đích mạng hoặc dịch vụ thu thập log. Các kết quả bên dưới là kết quả dự kiến để tự đối chiếu, không phải báo cáo thực thi.

## 1. Theo dõi sự kiện, không thay thế kết quả nghiệp vụ

Giả sử ứng dụng nhập một lô gồm các giá trị `2, -1, 4`. Quy ước của fixture:

- Số không âm là dòng hợp lệ.
- Số âm bị loại, nhưng không làm dừng cả lô.
- Kết quả cần trả cho người gọi là `accepted=2`, `rejected=1`.

Một thiết kế có ích sẽ tách:

| Thành phần | Nội dung trong fixture | Người sử dụng |
| --- | --- | --- |
| Kết quả nghiệp vụ | Hai dòng nhận, một dòng loại | Mã gọi hàm hoặc người dùng CLI |
| Sự kiện chẩn đoán | Dòng nào được kiểm tra | Người đang điều tra hành vi |
| Sự kiện đáng chú ý | Một dòng bị loại vì giá trị âm | Người hỗ trợ tác vụ |
| Sự kiện tổng kết | Lô hoàn tất cùng các bộ đếm | Người đối chiếu quá trình xử lý |

Ở CLI của bài này, kết quả JSON đi ra `stdout`; log đi ra `stderr`. Nhờ vậy, một chương trình khác đọc kết quả không phải đoán xem dòng nào là dữ liệu, dòng nào là lời chẩn đoán. Với hàm được gọi từ API hoặc worker, kết quả có thể là giá trị trả về thay vì nội dung in ra màn hình.

Không xem “đã gọi logger” là bằng chứng dữ liệu đã được lưu bền, cũng không xem một dòng `ERROR` là thao tác tự động hoàn tác giao dịch. Chính sách xử lý lỗi và chính sách ghi nhận lỗi là hai quyết định riêng.

## 2. Mô hình đường đi của một bản ghi

Trong `logging`, logger nhận lời gọi; handler đưa bản ghi tới đích; formatter định dạng; filter quyết định chi tiết hơn việc giữ bản ghi. Logger có cấp bậc tên, chẳng hạn `fixture_app.importer` thuộc `fixture_app`. [Tài liệu `logging`](https://docs.python.org/3.14/library/logging.html#logger-objects).

```mermaid
flowchart TD
    A["Lời gọi trong mã nghiệp vụ"] --> B["Logger phát sinh: mức hiệu lực"]
    B -->|Qua ngưỡng| C["Filter của logger phát sinh"]
    B -->|Bị chặn| H["Dừng: không tới đích"]
    C -->|Giữ lại| D["Handler tại logger hoặc tổ tiên qua propagation"]
    C -->|Loại| H
    D --> E["Mức và filter của từng handler"]
    E -->|Giữ lại| F["Formatter: text hoặc JSON"]
    E -->|Loại| H
    F --> G["Đích nhận: stderr hoặc bộ nhớ"]
```

Sơ đồ phân biệt hai cửa ngưỡng: một bản ghi phải qua logger phát sinh rồi qua từng handler nhận nó. Handler tổ tiên nhận bản ghi qua propagation, không có bước áp lại mức hoặc filter của logger tổ tiên. Dạng chữ dưới đây diễn đạt cùng đường đi để tiện đối chiếu cấu hình:

```text
Mã nghiệp vụ
    |
    v
Logger: mức hiệu lực + filter của logger phát sinh
    |
    v
Handler được nối vào logger hoặc nhận qua propagation
    |
    +--> mức handler --> filter handler --> formatter --> đích A
    |
    +--> mức handler --> filter handler --> formatter --> đích B
```

**Quy ước thiết kế cho bài này:** chỉ root có handler console; logger của nghiệp vụ chuyển tiếp lên root. Khi tách thành nhiều module, mỗi module lấy `logging.getLogger(__name__)`; việc nối đích ghi thuộc phần khởi động ứng dụng.

Cần phân biệt hai thao tác:

- **Kế thừa mức:** logger không-root có mức `NOTSET` tìm mức hiệu lực từ tổ tiên.
- **Chuyển tiếp bản ghi:** khi `propagate=True`, bản ghi đã qua logger phát sinh được gửi tới handler của tổ tiên; mức và filter của chính logger tổ tiên không được xét lại. [Quy tắc propagation và mức hiệu lực](https://docs.python.org/3.14/library/logging.html#logging.Logger.propagate).

Vì vậy, không dùng mức của root như một “cửa chặn cuối” khi logger con đã được đặt mức thấp hơn. Hãy đặt mức trên handler nếu đó là ngưỡng bắt buộc của đích nhận.

## 3. Cấp độ log là cam kết về ý nghĩa

Các mức chuẩn tăng theo độ nghiêm trọng. Bảng sau ghép mức chuẩn với **quy ước riêng của fixture**, không phải yêu cầu mọi ứng dụng phải xử lý số âm giống nhau. [Hướng dẫn chọn mức của Python](https://docs.python.org/3.14/howto/logging.html#when-to-use-logging).

| Mức | Giá trị | Ví dụ trong ứng dụng nhập lô |
| --- | ---: | --- |
| `DEBUG` | 10 | Đã kiểm tra dòng thứ mấy |
| `INFO` | 20 | Lô hoàn tất, kèm số dòng nhận và loại |
| `WARNING` | 30 | Loại một dòng, lô vẫn tiếp tục |
| `ERROR` | 40 | Không hoàn thành được một lô |
| `CRITICAL` | 50 | Ứng dụng không thể tiếp tục phục vụ chức năng chính |

Mức mặc định của root là `WARNING`. `NOTSET` là cơ chế xác định ngưỡng, không phải tên gọi cho lỗi ít nghiêm trọng nhất. [Giá trị mức và mặc định](https://docs.python.org/3.14/library/logging.html#logging-levels).

Một số quyết định cần thống nhất trong nhóm:

- Nếu dòng âm là dữ liệu bị loại đúng theo hợp đồng thông thường và xuất hiện thường xuyên, có thể chỉ cần bộ đếm tổng kết thay vì cảnh báo từng dòng. Bài chọn `WARNING` để minh họa, không khuyến khích tạo hàng triệu cảnh báo.
- Khi tác vụ còn được thử lại theo chính sách, không nhất thiết ghi cùng một lỗi ở mọi tầng gọi. Chọn một nơi chịu trách nhiệm báo kết quả cuối và những lần chuyển trạng thái quan trọng.
- Không đổi mọi sự kiện thành `ERROR` để vượt cấu hình `WARNING`. Sửa ngưỡng cấu hình nếu cần xem `INFO`.
- Không chọn `CRITICAL` chỉ vì người viết muốn một dòng nổi bật. Hãy xác định rõ chức năng nào không còn hoạt động.

### Bài suy luận ngưỡng

Giả sử không có filter bổ sung và không có cơ chế tắt log toàn cục. Từ mô hình ở trên, có thể suy ra:

| Mức logger hiệu lực | Mức handler | Bản ghi | Tới đích? | Chỗ bị chặn |
| --- | --- | --- | --- | --- |
| `INFO` | `DEBUG` | `DEBUG` | Không | Logger |
| `DEBUG` | `INFO` | `DEBUG` | Không | Handler |
| `DEBUG` | `INFO` | `WARNING` | Có | Không bị chặn |
| `WARNING` | `ERROR` | `WARNING` | Không | Handler |

Trường hợp dễ nhầm: logger `fixture_app.importer` được đặt riêng `DEBUG`, root đặt `WARNING`, handler root đặt `DEBUG`. Một bản ghi `DEBUG` vẫn có thể tới handler root. Đó là hệ quả của propagation, không phải Python bỏ qua cấu hình.

## 4. Đích ghi phải phù hợp nơi chạy

`StreamHandler` ghi vào stream, mặc định là `stderr`. `FileHandler` ghi tệp nhưng không tự giới hạn dung lượng. `RotatingFileHandler` hỗ trợ xoay theo kích thước; cần `maxBytes` và `backupCount` khác không để bật xoay. `TimedRotatingFileHandler` hỗ trợ xoay theo thời gian. [Các handler chuẩn](https://docs.python.org/3.14/library/logging.handlers.html).

| Nơi chạy | Lựa chọn thiết kế đề xuất | Điều cần quyết định trước khi phát hành |
| --- | --- | --- |
| CLI cá nhân, dữ liệu giả | `stderr`, văn bản ngắn | Giữ `stdout` sạch cho kết quả |
| Kiểm thử fixture | Stream trong bộ nhớ | Kiểm tra sự kiện mà không tạo tệp |
| Dịch vụ trong môi trường đã thu luồng console | Stream theo hợp đồng triển khai, có thể là `stdout` hoặc `stderr` | Ai thu, lưu bao lâu, ai đọc được |
| Ứng dụng một tiến trình cần tệp cục bộ | Handler xoay vòng | Thư mục được phép ghi, ngân sách dung lượng, sao lưu |
| Nhiều worker WSGI/ASGI hoặc tác vụ nền | Đầu ra do nền tảng thu, hoặc một đầu mối ghi duy nhất | Không để từng worker tự xoay cùng một tệp |

Bảng là định hướng lựa chọn, không khẳng định môi trường của bạn đã có hệ thống thu log. Ghi ra console mà không có nơi lưu phù hợp vẫn có thể mất lịch sử khi tiến trình kết thúc.

Với một ứng dụng **một tiến trình** giả định, bộ cấu hình tệp có thể chọn:

```python
# Mảnh cấu hình để đọc, không được gắn vào fixture bên dưới.
# Thư mục fixture-logs phải được chuẩn bị trong vùng do ứng dụng sở hữu.
"local_file": {
    "class": "logging.handlers.RotatingFileHandler",
    "filename": "fixture-logs/application.log",
    "encoding": "utf-8",
    "maxBytes": 1_048_576,
    "backupCount": 3,
    "level": "INFO",
    "formatter": "text",
}
```

Ba bản lưu cộng tệp hiện tại cho khoảng bốn tệp thuộc vòng xoay. Đây không phải hạn ngạch đĩa tuyệt đối: phải dự trù kích thước từng sự kiện, tệp khác, bản sao và cơ chế quản lý dung lượng của môi trường. Đường dẫn tương đối còn phụ thuộc thư mục làm việc, nên bản phát hành phải quy định rõ vị trí thay vì trông chờ vị trí khởi chạy luôn giống máy phát triển.

Thư viện logging hỗ trợ nhiều thread trong một tiến trình, nhưng các file handler chuẩn không giải quyết việc nhiều tiến trình cùng ghi một tệp. Cookbook mô tả phương án queue chuyển về một đầu mối ghi. Bài này không mở queue, socket hay worker thật. [Logging nhiều tiến trình](https://docs.python.org/3.14/howto/logging-cookbook.html#logging-to-a-single-file-from-multiple-processes).

## 5. Một chính sách môi trường rõ ràng

Không để nghiệp vụ tự đọc biến môi trường ở mỗi lời gọi log. Hãy kiểm tra cấu hình một lần tại điểm khởi động rồi dùng cùng chính sách cho CLI, điểm vào API và worker tương ứng.

Bài chọn chính sách sau để có thể suy luận đầu ra:

| `APP_ENV` | Mức mặc định | Định dạng mặc định | Lý do thiết kế |
| --- | --- | --- | --- |
| `dev` | `DEBUG` | Văn bản | Dễ xem từng bước fixture |
| `test` | `WARNING` | Văn bản | Giảm nhiễu; từng ca kiểm thử có thể yêu cầu mức khác |
| `prod` | `INFO` | JSON | Giữ tổng kết và sự kiện đáng chú ý, thuận tiện xử lý theo trường |

Ba biến này là **quy ước của ví dụ**, không phải biến logging tự động hiểu:

- `APP_ENV`: nhận `dev`, `test`, `prod`; nếu vắng thì dùng `dev`.
- `APP_LOG_LEVEL`: nếu có, phải là một trong năm mức ở bảng trên; áp dụng sau mặc định môi trường.
- `APP_LOG_FORMAT`: nếu có, phải là `text` hoặc `json`; áp dụng sau mặc định môi trường.

Chuỗi rỗng hoặc tên không hợp lệ phải bị từ chối; không âm thầm biến lỗi gõ thành cấu hình khác. Cấu hình thật của bản phát hành nên chỉ rõ môi trường, tránh vô tình lấy mặc định phát triển.

`dictConfig()` nối các đối tượng bằng ID trong dictionary. `version: 1` là phiên bản lược đồ cấu hình, không phải Python 1. Tham số `disable_existing_loggers` mặc định là `True` nếu bỏ qua; ví dụ ghi rõ `False`. Cấu hình có thể tham chiếu và khởi tạo đối tượng, nên chỉ nhận cấu hình do ứng dụng kiểm soát, không nạp cấu hình do người gọi API gửi lên. [Lược đồ và lưu ý bảo mật `logging.config`](https://docs.python.org/3.14/library/logging.config.html#configuration-dictionary-schema).

## 6. Ví dụ hoàn chỉnh: fixture chỉ dùng bộ nhớ và console

Đoạn dưới là một chương trình minh họa độc lập. Khi đưa vào dự án nhiều module, phần cấu hình ở điểm khởi động; hàm nghiệp vụ chỉ giữ logger và các lời gọi ghi sự kiện. Không đưa việc cấu hình root vào mã import của thư viện dùng chung.

**Kịch bản đầu-cuối:** Với mapping `{"APP_ENV": "prod"}` và lô cố định `(2, -1, 4)`, điểm khởi động kiểm tra môi trường, chọn `INFO`/JSON, cấu hình console rồi xử lý lô. Sản phẩm đầu ra gồm kết quả JSON `{"accepted": 2, "rejected": 1}` trên `stdout` và hai bản ghi JSON trên `stderr`: một `WARNING` loại dòng thứ hai, một `INFO` tổng kết. Phần 7 cho toàn bộ nội dung đầu ra dự kiến của cùng chương trình theo từng cấu hình.

**Nhánh biên:** Nếu mapping có `APP_ENV=qa` hoặc `APP_LOG_FORMAT` là chuỗi rỗng, hàm cấu hình ném `ValueError` trước khi xử lý lô; không trả kết quả thành công giả và không in lại mapping. Nếu ghi đè mức thành `ERROR`, lô vẫn trả `(2, 1)` nhưng không phát log nghiệp vụ tới đích, vì không có sự kiện đủ ngưỡng.

```python
import json
import logging
import logging.config
import os
import sys
from collections.abc import Mapping
from typing import TextIO


LEVEL_NAMES = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
DEFAULTS = {
    "dev": ("DEBUG", "text"),
    "test": ("WARNING", "text"),
    "prod": ("INFO", "json"),
}


class FixtureJSONFormatter(logging.Formatter):
    def __init__(self, environment: str) -> None:
        super().__init__()
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:
        event = {
            "schema": 1,
            "service": "fixture-importer",
            "env": self.environment,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Chỉ xuất các trường bổ sung mà hợp đồng fixture cho phép.
        for field in ("batch_id", "accepted", "rejected"):
            value = getattr(record, field, None)
            if value is not None:
                event[field] = value
        # Không xuất nội dung exception hoặc stack trace sang JSON ở ví dụ này.
        if record.exc_info and record.exc_info[0] is not None:
            event["exception_type"] = record.exc_info[0].__name__
        return json.dumps(event, ensure_ascii=False)


def configure_logging(
    environ: Mapping[str, str],
    stream: TextIO | None = None,
) -> None:
    environment = environ.get("APP_ENV", "dev").strip().lower()
    if environment not in DEFAULTS:
        raise ValueError("APP_ENV must be dev, test or prod")

    default_level, default_format = DEFAULTS[environment]
    level = environ.get("APP_LOG_LEVEL", default_level).strip().upper()
    output_format = environ.get(
        "APP_LOG_FORMAT", default_format
    ).strip().lower()
    if level not in LEVEL_NAMES:
        raise ValueError("APP_LOG_LEVEL is not an allowed level")
    if output_format not in {"text", "json"}:
        raise ValueError("APP_LOG_FORMAT must be text or json")

    destination = sys.stderr if stream is None else stream
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "text": {
                "format": "%(levelname)s %(name)s %(message)s",
            },
            "json": {
                "()": FixtureJSONFormatter,
                "environment": environment,
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": level,
                "formatter": output_format,
                "stream": destination,
            },
        },
        "loggers": {
            "fixture_app": {
                "level": "NOTSET",
                "handlers": [],
                "propagate": True,
            },
        },
        "root": {
            "level": level,
            "handlers": ["console"],
        },
    })


logger = logging.getLogger("fixture_app.importer")


def summarize_fixture() -> tuple[int, int]:
    accepted = 0
    rejected = 0
    for index, units in enumerate((2, -1, 4), start=1):
        is_valid = units >= 0
        logger.debug(
            "row_checked index=%d accepted=%s", index, is_valid
        )
        if not is_valid:
            rejected += 1
            logger.warning(
                "row_rejected index=%d reason=negative_units", index
            )
            continue
        accepted += 1

    logger.info(
        "batch_completed accepted=%d rejected=%d", accepted, rejected,
        extra={
            "batch_id": "fixture-01",
            "accepted": accepted,
            "rejected": rejected,
        },
    )
    return accepted, rejected


if __name__ == "__main__":
    configure_logging(os.environ)
    accepted, rejected = summarize_fixture()
    print(json.dumps({"accepted": accepted, "rejected": rejected}))
```

### Đọc thiết kế, không chỉ đọc cú pháp

1. Hàm cấu hình nhận một mapping thay vì tự phụ thuộc hoàn toàn vào môi trường máy. Nhờ vậy, đề kiểm thử có thể truyền một dictionary chứa đúng ba lựa chọn cần xét.
2. Kiểm tra giá trị xảy ra **trước** `dictConfig()`. Lỗi gõ tên mức không làm chương trình bắt đầu xử lý rồi mới phát hiện không có log như mong đợi.
3. Logger `fixture_app` không có handler riêng; handler root chịu trách nhiệm console. Đây là một đồ thị đơn giản để tránh trùng bản ghi.
4. Cả mức root và mức console được đặt bằng `level`. Nếu sau này có nhiều đích với ngưỡng khác nhau, cần thiết kế lại hai ngưỡng thay vì chỉ thêm handler.
5. Formatter JSON tạo đối tượng theo danh sách trường được phép. Nó không xuất toàn bộ `record.__dict__` và cũng không xuất toàn bộ dictionary của dòng nhập.
6. Tên trường `accepted` và `rejected` giữ kiểu số trong JSON. Văn bản `message` vẫn đọc được bằng mắt; máy không cần tách chuỗi để lấy bộ đếm tổng kết.

Mẫu thông điệp cố định như `"row_checked index=%d accepted=%s"` giúp giữ tên sự kiện ổn định. Truyền giá trị riêng còn cho phép logging trì hoãn ghép thông điệp. Điều đó không trì hoãn việc tính các biểu thức đối số: đừng truyền một phép tính rất đắt chỉ để tạo dữ liệu `DEBUG` ít khi cần. [Lời gọi logger và đối số thông điệp](https://docs.python.org/3.14/library/logging.html#logging.Logger.debug).

## 7. Tự đối chiếu đầu ra theo từng cấu hình

Giả định ví dụ chạy trong một tiến trình mới, không có cấu hình logging bên ngoài thay đổi đồ thị.

### Trường hợp A: không có ba biến cấu hình

Mặc định là `dev`, `DEBUG`, `text`. `stderr` dự kiến có năm bản ghi:

```text
DEBUG fixture_app.importer row_checked index=1 accepted=True
DEBUG fixture_app.importer row_checked index=2 accepted=False
WARNING fixture_app.importer row_rejected index=2 reason=negative_units
DEBUG fixture_app.importer row_checked index=3 accepted=True
INFO fixture_app.importer batch_completed accepted=2 rejected=1
```

`stdout` chỉ có kết quả:

```json
{"accepted": 2, "rejected": 1}
```

### Trường hợp B: `APP_ENV=prod`, không có ghi đè

Mức `INFO` loại ba bản ghi `DEBUG`. `stderr` dự kiến còn hai dòng JSON độc lập:

```json
{"schema": 1, "service": "fixture-importer", "env": "prod", "level": "WARNING", "logger": "fixture_app.importer", "message": "row_rejected index=2 reason=negative_units"}
{"schema": 1, "service": "fixture-importer", "env": "prod", "level": "INFO", "logger": "fixture_app.importer", "message": "batch_completed accepted=2 rejected=1", "batch_id": "fixture-01", "accepted": 2, "rejected": 1}
```

`stdout` vẫn giống trường hợp A. Đây là **một JSON object trên mỗi dòng**, không phải một mảng JSON bao toàn bộ luồng. Không cần dựa vào thứ tự khóa khi kiểm tra nội dung.

### Trường hợp C: `APP_ENV=prod`, `APP_LOG_LEVEL=ERROR`

Fixture không có sự kiện `ERROR` hoặc `CRITICAL`, nên không có log từ hàm nghiệp vụ. Kết quả `2, 1` vẫn được trả về. “Không thấy log” trong trường hợp này không chứng minh hàm chưa chạy.

### Trường hợp D: `APP_LOG_LEVEL=VERBOSE`

Cấu hình bị từ chối bằng `ValueError` trước khi gọi `summarize_fixture()`. Thông báo lỗi cấu hình dùng câu cố định, không in lại toàn bộ môi trường.

## 8. Vệ sinh log và giới hạn của formatter minh họa

Không ghi mật khẩu, token, cookie phiên, chuỗi kết nối chứa bí mật hoặc toàn bộ payload cá nhân. Chuẩn hóa/escape ký tự điều khiển và giới hạn dữ liệu đầu vào trước khi ghi; mẫu thông điệp có tham số tự nó không giải quyết mọi vấn đề chèn dòng log. Hạn chế quyền đọc và đặt thời hạn lưu phù hợp. [Hướng dẫn logging của OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Trong fixture, những lựa chọn cụ thể là:

- Log chỉ có chỉ số dòng, mã lý do cố định và bộ đếm. Không đưa đối tượng dữ liệu nhập vào thông điệp.
- `batch_id` là mã giả được đặt trong mã, không phải mã người dùng hay token truy cập.
- JSON formatter chỉ lấy ba trường `extra` đã thỏa thuận. Tuy vậy, danh sách trường **không tự làm sạch `message`**: nếu người viết log đưa bí mật vào thông điệp, formatter này vẫn xuất bí mật đó.
- Văn bản dùng để đọc fixture có dữ liệu kiểm soát được. Nếu chuyển sang đầu vào ngoài ứng dụng, cần hợp đồng về kiểu, chiều dài và escape, không được coi mẫu này đã xử lý mọi trường hợp.
- Không xuất tên biến môi trường cùng toàn bộ giá trị để “kiểm tra cấu hình”. Chỉ các lựa chọn không nhạy cảm đã qua kiểm tra mới nên được báo khi cần.

Formatter JSON ở đây cố ý tối giản để đầu ra có thể đối chiếu bằng mắt. Nó chưa có timestamp, phiên bản bản phát hành, mã liên kết đầy đủ hay cơ chế đảm bảo chuyển giao tới kho lưu. Khi thiết kế bản phát hành thật, bổ sung các trường cần cho câu hỏi hỗ trợ của bạn; quy định UTC và định dạng thời gian rõ ràng nếu bổ sung timestamp. Đừng gọi đây là hệ thống quan sát hoàn chỉnh.

### Khi cần ghi nhận exception

Chỉ dùng fixture giả để đọc ví dụ này:

```python
try:
    raise ValueError("synthetic fixture failure")
except ValueError:
    logger.exception("batch_failed batch_id=%s", "fixture-02")
```

`logger.exception()` là lời gọi mức `ERROR` kèm thông tin exception, thường dùng bên trong `except`. Nó không tự ném lại exception. [API `Logger.exception`](https://docs.python.org/3.14/library/logging.html#logging.Logger.exception).

Với formatter văn bản của ví dụ, thông tin exception được nối vào log. Với formatter JSON tự viết ở trên, chỉ `exception_type` được thêm; không có stack trace hay nội dung exception. Đây là quyết định giảm dữ liệu của ví dụ, không phải hành vi mặc định của mọi JSON logger. Không sao chép cấu hình rồi mặc nhiên cho rằng production đã lưu đủ traceback để điều tra.

Nếu một tầng gọi đã ghi exception và tầng trên cũng ghi lại cùng lỗi, người đọc có thể tưởng có hai lỗi độc lập. Trong dự án thật, hãy quy định tầng nào ghi kết quả thất bại cuối cùng, tầng nào chỉ bổ sung ngữ cảnh rồi chuyển lỗi lên.

## 9. Kiểm tra thiết kế bằng fixture, không cần dịch vụ thật

Có thể mô tả một ca kiểm tra thu log vào bộ nhớ như sau. Đoạn này dùng lại các định nghĩa ở ví dụ hoàn chỉnh và dành cho tiến trình kiểm thử biệt lập vì nó cấu hình root logger.

```python
import io

captured = io.StringIO()
configure_logging(
    {
        "APP_ENV": "test",
        "APP_LOG_LEVEL": "INFO",
        "APP_LOG_FORMAT": "json",
    },
    stream=captured,
)
result = summarize_fixture()
events = [json.loads(line) for line in captured.getvalue().splitlines()]

assert result == (2, 1)
assert [event["level"] for event in events] == ["WARNING", "INFO"]
assert all(event["env"] == "test" for event in events)
assert events[1]["accepted"] == 2
assert events[1]["rejected"] == 1
assert events[1]["batch_id"] == "fixture-01"
```

Các phép đối chiếu này kiểm tra hợp đồng sự kiện của fixture, không đo được độ bền lưu trữ, năng lực xử lý tải hoặc việc hệ thống triển khai đã thu log. Khi dùng trong bộ kiểm thử lớn, cần cô lập hoặc khôi phục cấu hình thay vì để một ca thay đổi root rồi ảnh hưởng các ca khác.

Một bảng kiểm tra bổ sung nên bao gồm:

| Dữ kiện giả định | Kết quả cần đối chiếu |
| --- | --- |
| `APP_ENV=test`, không ghi đè | Chỉ cảnh báo dòng thứ hai |
| `APP_ENV=prod`, mức `DEBUG`, JSON | Năm sự kiện; không thay đổi kết quả nghiệp vụ |
| `APP_ENV=qa` | Từ chối cấu hình, không xử lý fixture |
| `APP_LOG_FORMAT` rỗng | Từ chối, không tự chuyển về text |
| Cùng lời gọi tổng kết nhưng lắp handler ở cả logger con và root | Phát hiện nguy cơ trùng, sửa đồ thị |

Không cần mở kết nối cơ sở dữ liệu hay tạo request tới một hệ thống thật để kiểm tra các thuộc tính này.

## Lỗi thường gặp và cách sửa

Thực hiện theo đường đi của bản ghi thay vì thay ngẫu nhiên nhiều mức cùng lúc:

1. **Xác định sự kiện có được tạo không:** fixture đi vào nhánh nào, mức nào, tên logger nào?
2. **Xác định ngưỡng hiệu lực:** logger có mức riêng hay đang kế thừa? Có cấu hình bên ngoài làm thay đổi trạng thái logger không?
3. **Vẽ đích nhận:** logger có handler riêng không, có propagation không, root có những handler nào?
4. **Xét từng handler:** mức, filter, formatter, stream hoặc quyền ghi tệp có đúng không?
5. **Phân biệt lỗi ứng dụng và lỗi thu thập:** bản ghi đã ra stream không đồng nghĩa hệ thống triển khai đã lưu hoặc hiển thị nó.

Các tình huống thường gặp trong chính fixture:

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ thấy `WARNING`, mất tổng kết `INFO` | Đang dùng mặc định test hoặc handler có ngưỡng cao; dễ nhầm thiếu log với thiếu xử lý | Đối chiếu mức hiệu lực và mức handler; muốn thấy tổng kết thì cả hai phải cho qua `INFO`, chẳng hạn ghi đè `APP_LOG_LEVEL=INFO` trong fixture |
| Tổng kết xuất hiện hai lần | Handler ở logger con và root cùng nhận bản ghi qua propagation; một tác vụ có vẻ bị chạy hai lần | Với đồ thị của bài, bỏ handler ở logger con, giữ `propagate=True` và một handler console ở root; không tắt propagation khi con không có đích nhận |
| Đọc `event["accepted"]` ở mọi dòng JSON gây `KeyError` | Sự kiện loại dòng không có bộ đếm, chỉ tổng kết mới có; giả định mọi sự kiện cùng lược đồ nghiệp vụ làm hỏng trình đọc | Phân loại sự kiện theo tên thông điệp cố định trong fixture, chỉ yêu cầu bộ đếm ở tổng kết; kiểm tra kiểu số của hai trường trước khi dùng |
| Log rơi vào dữ liệu CLI | Console handler bị đổi sang `stdout`; chương trình đọc JSON nhận thêm dòng chẩn đoán | Đặt `StreamHandler` vào `sys.stderr`, để kết quả nghiệp vụ trên `stdout`; đối chiếu riêng hai luồng thay vì trộn chúng |
| Không còn log từ một thư viện sau cấu hình | Bỏ qua `disable_existing_loggers` có thể dùng mặc định `True`, hoặc logger đó bị tắt bởi cấu hình khác; thư viện vẫn có thể đang chạy | Ghi rõ `disable_existing_loggers=False` như ví dụ, kiểm tra trạng thái và mức logger cần dùng sau cấu hình; không suy ra thư viện đã ngừng hoạt động |
| Chương trình nhiều worker có tệp xoay không nhất quán | Các tiến trình dùng chung file handler mà không có đầu mối ghi; có thể tranh chấp xoay tệp và mất dấu vết | Không chỉ tăng `backupCount`: chọn hợp đồng thu console của nền tảng hoặc kiến trúc một đầu mối ghi; chỉ dùng mẫu xoay tệp của bài cho một tiến trình |

Trong ứng dụng web có bộ cấu hình riêng của máy chủ, hãy thỏa thuận ai sở hữu cấu hình logging và kiểm tra lại sau bước khởi tạo máy chủ. Không sao chép tên logger của một framework bất kỳ vào cấu hình rồi cho rằng mọi phiên bản WSGI/ASGI server đều giống nhau.

## Bài thực hành

Các bài dưới đây độc lập, chỉ yêu cầu thiết kế và suy luận trên dữ kiện giả do bài sở hữu. Không cần chạy chương trình, tạo tệp log, khởi động worker hoặc kết nối dịch vụ.

1. **Cơ bản: phân loại hai cửa ngưỡng.** Một logger `fixture_audit` phát lần lượt bốn sự kiện `DEBUG row_checked`, `INFO batch_started`, `WARNING row_rejected`, `ERROR batch_failed`. Không có filter hoặc handler khác, logger không propagation. Với cấu hình A: logger `INFO`, handler bộ nhớ `WARNING`; cấu hình B: logger `DEBUG`, handler bộ nhớ `ERROR`, hãy lập bảng bốn hàng cho biết mỗi sự kiện qua logger không, tới bộ nhớ không và bị chặn ở đâu. Ghi số sự kiện ở đích cho từng cấu hình.
2. **Biên cấu hình: chuẩn hóa trước khi cấu hình.** Xét độc lập bốn mapping đầu vào của `configure_logging`: A là `{"APP_ENV": "qa"}`; B là `{"APP_LOG_LEVEL": " "}`; C là `{"APP_ENV": "prod", "APP_LOG_FORMAT": "JSON "}`; D là `{"APP_ENV": "test", "APP_LOG_FORMAT": "yaml"}`. Lập bảng đầu ra nêu cấu hình hợp lệ hay không, lựa chọn chuẩn hóa nếu hợp lệ hoặc thông báo `ValueError` đầu tiên nếu không hợp lệ, và liệu điểm vào có được gọi `summarize_fixture()` tiếp hay không. Không thực hiện lời gọi thật.
3. **Vệ sinh nội dung: thiết kế trường được phép.** Một lô giả khác có `batch_id="fixture-09"`, `accepted=3`, `rejected=0`, cùng trường `note` chứa chuỗi giả `dòng minh họa\nngắt dòng` và `raw_row` chứa `[1, 2, 3]`. Hợp đồng chỉ cho xuất phần nội dung nghiệp vụ gồm `message`, `batch_id`, `accepted`, `rejected`; bỏ qua metadata chung của formatter. Viết đối tượng JSON tổng kết hoàn chỉnh cho hợp đồng này, không xuất `note`/`raw_row`, rồi nêu hai điều kiện kiểm chứng để một dòng ghi mới không vô tình đưa dữ liệu ngoài hợp đồng vào log.
4. **Tổng hợp: sửa đồ thị không tạo bản ghi trùng.** Logger `fixture_app.importer` đặt `DEBUG`, nối handler bộ nhớ `H` mức `INFO`, `propagate=True`; root đặt `WARNING` và cũng nối chính `H`. Không có filter, handler hay logger trung gian nào khác. Một lần gọi nghiệp vụ phát đúng ba sự kiện theo thứ tự `DEBUG row_checked`, `WARNING row_rejected`, `INFO batch_completed`. Hãy ghi danh sách sự kiện thực tới bộ nhớ trước sửa; đề xuất đồ thị chỉ ghi một lần mỗi `WARNING` và `INFO` nhưng không ghi `DEBUG`, giữ nguyên các mức và `propagate=True`; ghi danh sách sau sửa và một điều kiện nghiệm thu chống tái phát trùng. Chỉ cấu hình tại điểm khởi động, không cấu hình root lúc import module nghiệp vụ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Kết quả theo thứ tự phát sự kiện:

| Sự kiện | Cấu hình A: qua logger / tới đích / chỗ chặn | Cấu hình B: qua logger / tới đích / chỗ chặn |
| --- | --- | --- |
| `DEBUG row_checked` | Không / không / logger | Có / không / handler |
| `INFO batch_started` | Có / không / handler | Có / không / handler |
| `WARNING row_rejected` | Có / có / không | Có / không / handler |
| `ERROR batch_failed` | Có / có / không | Có / có / không |

A có hai sự kiện ở đích, B có một. Hạ ngưỡng logger không buộc handler phải nhận mọi sự kiện: hai cửa được xét riêng.

**Bài 2.** Với điểm vào gọi nghiệp vụ ngay sau cấu hình thành công như ví dụ:

| Mapping | Kết quả kiểm tra | Gọi nghiệp vụ tiếp? |
| --- | --- | --- |
| A | `ValueError("APP_ENV must be dev, test or prod")` | Không |
| B | `ValueError("APP_LOG_LEVEL is not an allowed level")` | Không |
| C | Hợp lệ: `prod`, `INFO`, `json` | Có |
| D | `ValueError("APP_LOG_FORMAT must be text or json")` | Không |

Khoảng trắng ở hai đầu và chữ hoa được chuẩn hóa; chuỗi toàn khoảng trắng thành rỗng nên vẫn không hợp lệ. Việc từ chối xảy ra trước `dictConfig()` và trước xử lý nghiệp vụ, không phải âm thầm dùng một mức khác.

**Bài 3.** Phần nội dung nghiệp vụ có thể là:

```json
{"message": "batch_completed accepted=3 rejected=0", "batch_id": "fixture-09", "accepted": 3, "rejected": 0}
```

Điều kiện thứ nhất: tập khóa đúng bốn trường được phép, bộ đếm là số nguyên không âm và mã lô thuộc hợp đồng fixture. Điều kiện thứ hai: `message` được tạo từ mẫu cố định cùng các bộ đếm đã kiểm tra, không chứa `note`, `raw_row` hoặc ký tự xuống dòng lấy từ đầu vào. Danh sách trường không bảo vệ được nếu người gọi tự nhét `note` vào `message`; phải kiểm tra cả nguồn tạo thông điệp, không chỉ tên khóa.

**Bài 4.** Trước sửa, đích nhận lần lượt `WARNING row_rejected`, `WARNING row_rejected`, `INFO batch_completed`, `INFO batch_completed`. `DEBUG` bị `H` chặn ở cả hai lượt; `INFO` vẫn tới handler root dù mức root là `WARNING`, vì mức logger tổ tiên không xét lại khi propagation. Sửa bằng cách bỏ `H` khỏi logger con và giữ `H` duy nhất ở root; con vẫn `DEBUG` và propagation. Sau sửa, bộ nhớ nhận đúng `WARNING row_rejected`, `INFO batch_completed`. Một điều kiện nghiệm thu là với đúng ba sự kiện đầu vào, danh sách ở đích có độ dài hai và tên sự kiện theo đúng thứ tự trên; kiểm tra danh sách thay vì chuyển thành tập để không che mất bản ghi trùng.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng fixture `(2, -1, 4)`, không thêm đích ghi mạng và không thay đổi dữ liệu nghiệp vụ.

1. Với `APP_ENV=test`, `APP_LOG_LEVEL=INFO`, có bao nhiêu bản ghi? Kết quả nghiệp vụ là gì?
2. Nếu muốn console chỉ có `WARNING` trở lên nhưng một đích trong bộ nhớ nhận cả `DEBUG`, nên đặt ngưỡng của logger và hai handler thế nào? Giả định namespace của fixture không có mức riêng khác.
3. Một người đề nghị ghi toàn bộ `os.environ` để điều tra vì sao thiếu `INFO`. Hãy thay bằng một cách quan sát an toàn hơn.
4. Vì sao đặt root `ERROR` chưa đủ chặn một bản ghi `DEBUG` từ logger con đã đặt `DEBUG` nếu handler root vẫn là `DEBUG`?
5. Chọn thiết kế cho một CLI xuất JSON và cho một dịch vụ nhiều worker. Nêu nơi dữ liệu nghiệp vụ đi ra và ai chịu trách nhiệm nhận log.

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hai bản ghi: cảnh báo loại dòng và tổng kết `INFO`; kết quả vẫn là `(2, 1)`. Ba sự kiện `DEBUG` nằm dưới ngưỡng `INFO` nên bị loại, không làm thay đổi kết quả nghiệp vụ.
2. Logger cho qua `DEBUG`; handler console đặt `WARNING`; handler bộ nhớ đặt `DEBUG`. Chỉ nối các handler ở một cấp thích hợp để cùng đích không bị lặp.
3. Quan sát tên môi trường, mức đã chuẩn hóa, định dạng đã chọn và sơ đồ handler sau cấu hình. Không cần giá trị bí mật hay toàn bộ môi trường để giải thích ngưỡng `INFO`.
4. Bản ghi được chuyển tới handler tổ tiên mà không qua lại ngưỡng root. Ngưỡng đích nhận phải đặt trên handler.
5. CLI giữ kết quả JSON trên `stdout`, log chẩn đoán trên `stderr`. Dịch vụ nhiều worker cần hợp đồng thu luồng hoặc đầu mối ghi chung; không mặc định để mọi worker xoay một tệp. Nếu chưa có bên chịu trách nhiệm lưu thì thiết kế chưa hoàn chỉnh.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu từng tên sự kiện với mức log; không nâng `INFO` thành `ERROR` chỉ để vượt ngưỡng cấu hình.
- [ ] Kiểm tra cả mức hiệu lực logger và mức handler; trường hợp logger con `DEBUG` không dựa vào mức root để chặn đích.
- [ ] Xác nhận namespace nghiệp vụ chỉ có một đường tới mỗi đích cần ghi, không lặp tổng kết qua handler con và root.
- [ ] Xác nhận CLI giữ JSON kết quả trên `stdout`, log trên `stderr`; tài liệu triển khai nêu rõ ai thu và lưu luồng log.
- [ ] Đối chiếu mặc định `dev`/`test`/`prod`, quy tắc ghi đè và việc từ chối giá trị rỗng hoặc ngoài danh sách trước xử lý nghiệp vụ.
- [ ] Đối chiếu fixture prod: đúng một `WARNING`, một `INFO`, không có `DEBUG`; bộ đếm kết quả vẫn là hai nhận, một loại.
- [ ] Rà cả thông điệp và `extra`: chỉ có dữ liệu được phép, không có bí mật, toàn bộ môi trường hay payload; nguồn ngoài fixture có giới hạn kiểu, độ dài và ký tự điều khiển rõ ràng.
- [ ] Kiểm tra JSON theo từng dòng và kiểu trường, không giả định mọi sự kiện có `accepted`/`rejected` hoặc phụ thuộc thứ tự khóa.
- [ ] Ghi rõ chính sách exception: formatter text có thể nối traceback, formatter JSON minh họa chỉ xuất loại exception; một lỗi cuối không bị nhiều tầng ghi trùng.
- [ ] Nếu thiết kế chọn tệp, xác nhận một tiến trình, đường dẫn thuộc ứng dụng, `maxBytes`/`backupCount` khác không, quyền đọc và thời hạn lưu; nhiều worker không tự xoay chung một tệp.
- [ ] Cấu hình logging chỉ ở điểm khởi động, nêu rõ `disable_existing_loggers`; ca kiểm thử thu vào bộ nhớ được cô lập hoặc khôi phục cấu hình để không ảnh hưởng ca khác.

## Kết luận

Một cấu hình logging tốt không phải cấu hình ghi được nhiều nhất. Nó giúp trả lời đúng câu hỏi: **tác vụ nào đã xảy ra, kết quả ra sao, cần chú ý điều gì và bản ghi nằm ở đâu**. Bắt đầu từ mức có ý nghĩa, đồ thị handler đơn giản, chính sách môi trường có kiểm tra và trường dữ liệu tối thiểu. Sau đó mới mở rộng cách thu thập và lưu trữ theo nơi triển khai ứng dụng Python.

## Tài liệu tham khảo

1. [Python 3.14 — logging](https://docs.python.org/3.14/library/logging.html#logger-objects): Tra cứu logger, handler, mức hiệu lực, propagation và các API ghi sự kiện.
2. [Python 3.14 — Logging HOWTO](https://docs.python.org/3.14/howto/logging.html#when-to-use-logging): Đối chiếu cách chọn cấp độ theo ý nghĩa sự kiện thay vì độ nổi bật mong muốn.
3. [Python 3.14 — logging.config](https://docs.python.org/3.14/library/logging.config.html#configuration-dictionary-schema): Tra lược đồ `dictConfig`, các đối tượng cấu hình và lưu ý chỉ nhận cấu hình tin cậy.
4. [Python 3.14 — logging.handlers](https://docs.python.org/3.14/library/logging.handlers.html): Tra hành vi của handler luồng, tệp, xoay theo kích thước hoặc thời gian.
5. [Python 3.14 — Logging Cookbook: nhiều tiến trình](https://docs.python.org/3.14/howto/logging-cookbook.html#logging-to-a-single-file-from-multiple-processes): Đối chiếu giới hạn ghi chung tệp và thiết kế một đầu mối ghi thay vì nhiều worker tự xoay tệp.
6. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude): Tra dữ liệu không nên ghi, xử lý dữ liệu sự kiện và các biện pháp bảo vệ log.
