# Phân loại cấu hình theo môi trường và tách cấu hình khỏi mã nguồn

> **Trọng tâm bài học:** Phân loại các giá trị triển khai theo môi trường, độ nhạy cảm và thời điểm áp dụng để dùng cùng một gói Python ở nhiều nơi. **Nguyên tắc cốt lõi:** Cấp giá trị riêng từ bên ngoài, nạp và kiểm tra một lần trước khi phục vụ, đồng thời không để bí mật đi vào mã nguồn hoặc đầu ra chẩn đoán.

## Mục tiêu học tập

- Phân biệt mã nghiệp vụ, cấu hình triển khai và dữ liệu ứng dụng qua các ví dụ cụ thể.
- Phân loại cấu hình theo môi trường, mức nhạy cảm và thời điểm thay đổi.
- Thiết kế hợp đồng cấu hình có tên biến, kiểu dữ liệu, mặc định, ràng buộc và nguồn cấp rõ ràng.
- Cài đặt bộ nạp tập trung, chuyển kiểu và từ chối cấu hình sai trước khi tạo các thành phần phụ thuộc.
- Kiểm chứng mặc định, trường hợp biên và việc che bí mật bằng kiểm thử không phụ thuộc môi trường của máy chạy.

Một ứng dụng Python thường đi qua nhiều nơi trước khi phục vụ người dùng: máy lập trình viên, bộ kiểm thử tự động, môi trường thử nghiệm tích hợp và hệ thống vận hành thật. Mã xử lý nghiệp vụ có thể giống nhau, nhưng địa chỉ cơ sở dữ liệu, thông tin xác thực, mức ghi log và giới hạn tài nguyên không giống nhau.

Nếu sửa mã nguồn mỗi lần chuyển môi trường, bạn đang tạo nhiều biến thể của cùng một ứng dụng. Một bản sửa lỗi đã kiểm thử ở staging có thể khác bản chạy ở production; một mật khẩu dùng để thử nghiệm có thể vô tình đi theo gói phát hành. Cách bền vững hơn là giữ cùng mã và cùng gói ứng dụng, rồi cung cấp cấu hình phù hợp khi khởi chạy.

Bài học này xây dựng cách phân loại cấu hình, quy tắc lựa chọn nguồn cấu hình và một bộ nạp cấu hình thuần thư viện chuẩn Python. Cách tổ chức áp dụng được cho công cụ dòng lệnh, tiến trình nền và dịch vụ web chạy bằng WSGI hoặc ASGI.

## 1. Phân biệt mã nguồn, cấu hình và dữ liệu

**Mã nguồn** mô tả ứng dụng làm gì: kiểm tra quyền truy cập, tính toán, gọi lớp lưu trữ, xử lý HTTP hoặc chạy một tác vụ. **Cấu hình** mô tả ứng dụng được triển khai như thế nào: kết nối đến đâu, sử dụng danh tính nào, chờ bao lâu và sử dụng bao nhiêu tài nguyên.

Một câu hỏi phân loại hữu ích là:

> Giá trị này có thể thay đổi giữa hai lần triển khai trong khi cách xử lý nghiệp vụ vẫn giữ nguyên không?

Nếu có, đó là ứng viên cho cấu hình triển khai. Câu hỏi này là điểm khởi đầu, không phải lý do để biến mọi hằng số thành biến môi trường.

| Ví dụ | Phân loại thường phù hợp | Lý do |
|---|---|---|
| Địa chỉ máy chủ cơ sở dữ liệu | Cấu hình triển khai | Mỗi môi trường dùng hệ thống lưu trữ riêng |
| Mật khẩu, khóa gọi API | Bí mật triển khai | Phụ thuộc danh tính chạy ứng dụng, phải được bảo vệ |
| Thời gian chờ gọi dịch vụ khác | Cấu hình vận hành | Phụ thuộc điều kiện mạng và yêu cầu vận hành |
| Số tiến trình phục vụ web | Cấu hình máy chủ | Phụ thuộc CPU, bộ nhớ và mô hình triển khai |
| Quy tắc chỉ chủ sở hữu mới được sửa báo cáo | Mã nghiệp vụ | Là quy tắc bảo mật, không phải tùy chọn của từng máy |
| Danh sách báo cáo của khách hàng | Dữ liệu ứng dụng | Phát sinh trong quá trình sử dụng, cần lưu và quản lý như dữ liệu |
| Trạng thái thử nghiệm một tính năng cho một nhóm người dùng | Cấu hình tính năng hoặc dữ liệu điều khiển | Cần chủ sở hữu, lịch sử thay đổi và vòng đời riêng |

Đừng đặt dữ liệu người dùng vào biến môi trường. Cũng đừng dùng một biến cấu hình để tùy tiện vô hiệu hóa kiểm tra quyền ở production. Một tùy chọn có tác động đến bảo mật cần được thiết kế và đánh giá như một phần của hệ thống, không chỉ như một chuỗi đọc từ hệ điều hành.

“Cấu hình theo môi trường” cũng không đồng nghĩa với môi trường ảo Python. `.venv` giúp cô lập trình thông dịch và các gói cài đặt. `APP_ENV=staging` xác định hồ sơ triển khai của ứng dụng. Chọn đúng `.venv` không tự chọn đúng cơ sở dữ liệu hay đúng khóa API.

## 2. Phân loại cấu hình theo nhiều trục

Chỉ chia cấu hình thành “dev” và “prod” là chưa đủ. Một giá trị còn có mức nhạy cảm, chủ thể quản lý và thời điểm áp dụng riêng.

### 2.1. Theo nơi sử dụng

| Môi trường | Mục đích | Cấu hình điển hình | Ranh giới cần giữ |
|---|---|---|---|
| Development | Phát triển trên máy cá nhân | Cơ sở dữ liệu cục bộ, dịch vụ giả lập, log dễ đọc | Không mặc định trỏ vào dữ liệu thật |
| Test | Kiểm thử tự động | Cơ sở dữ liệu dùng riêng cho kiểm thử, API giả, thời gian chờ ngắn có kiểm soát | Không gửi thư thật hoặc gọi dịch vụ tính tiền thật |
| Staging | Kiểm tra bản phát hành trong điều kiện gần production | Cùng kiểu hạ tầng, cấu hình máy chủ tương tự, tài khoản thử nghiệm riêng | Không sao chép dữ liệu nhạy cảm nếu chưa có quy trình bảo vệ phù hợp |
| Production | Phục vụ hoạt động thật | Dịch vụ thật, danh tính giới hạn quyền, chế độ debug tắt | Không cho phép giá trị mặc định nguy hiểm hoặc bí mật dùng chung với môi trường khác |

Staging nên giống production về hành vi và cách triển khai, không phải dùng chung mọi tài nguyên. Đặc biệt, việc hai môi trường cùng dùng một cơ sở dữ liệu không phải là một cách làm staging “giống thật” an toàn.

Tên môi trường không thay thế toàn bộ cấu hình. Biết ứng dụng là `production` vẫn chưa biết nó thuộc vùng triển khai nào, dùng cụm dữ liệu nào hoặc có hạn mức bao nhiêu. Vì vậy, tên môi trường dùng để chọn mặc định hợp lý và bật các kiểm tra bắt buộc; những giá trị cụ thể vẫn được cung cấp riêng.

### 2.2. Theo mức nhạy cảm

- **Không bí mật:** tên môi trường, định dạng log, thời gian chờ, cờ tính năng công khai. Có thể đưa vào tệp cấu hình được quản lý phiên bản nếu điều đó phù hợp.
- **Nhạy cảm về vận hành:** địa chỉ nội bộ, tên tài nguyên, đường dẫn triển khai. Không nhất thiết là mật khẩu, nhưng cũng không nên mặc định công khai.
- **Bí mật:** mật khẩu, khóa API, khóa ký, token dịch vụ. Không đưa giá trị thật vào mã nguồn, tài liệu, ảnh chụp hoặc tệp mẫu.

Một URL kết nối có thể chứa cả phần không bí mật và phần bí mật. Ví dụ, URL có tên người dùng và mật khẩu phải được bảo vệ như một bí mật nguyên vẹn, không chỉ bảo vệ riêng trường mật khẩu.

### 2.3. Theo thời điểm đọc và cách thay đổi

| Thời điểm | Ví dụ | Cách quản lý |
|---|---|---|
| Khi xây dựng gói | Tùy chọn tạo tài nguyên tĩnh | Tránh gắn địa chỉ môi trường hoặc bí mật vào sản phẩm xây dựng nếu muốn dùng một gói cho nhiều nơi |
| Khi khởi động tiến trình | URL cơ sở dữ liệu, timeout, mức log | Nạp một lần, kiểm tra rồi tạo các thành phần phụ thuộc |
| Khi ứng dụng đang chạy | Cờ tính năng thay đổi trực tiếp | Cần cơ chế cập nhật, cache, kiểm toán và xử lý lỗi riêng |

Không nên hứa rằng “sửa biến môi trường là ứng dụng đổi ngay”. Tiến trình đã chạy thường giữ cấu hình và các kết nối đã tạo từ lúc khởi động. Thay đổi trong hệ thống triển khai thường cần tạo lại hoặc khởi động lại tiến trình theo quy trình của nền tảng.

## 3. Tách cấu hình khỏi mã nguồn nhưng không tách khỏi thiết kế

Tách cấu hình không có nghĩa là loại bỏ mọi tệp cấu hình khỏi Git. Điều cần tách là **giá trị riêng của lần triển khai**, đặc biệt là bí mật, khỏi mã xử lý và gói phát hành dùng chung.

Ví dụ không nên dùng:

```python
# Không dùng: môi trường và thông tin kết nối bị đóng vào mã.
DATABASE_URL = "postgresql://app:example-password@production-db/reports"
DEBUG = True
```

Cách tổ chức nên hướng tới: mỗi môi trường nhận cùng một gói phát hành, nhưng được cấp một tập cấu hình riêng và phải kiểm tra tập đó trước khi chạy.

```mermaid
flowchart TD
    A["Mã và phụ thuộc đã chốt"] --> B["Một gói phát hành"]
    B --> C["Khởi động ở môi trường đích"]
    D["Cấu hình development, staging hoặc production"] --> C
    C --> E["Hợp nhất nguồn, chuyển kiểu và kiểm tra"]
    E --> F{"Hợp đồng hợp lệ?"}
    F -->|Có| G["Tạo client, chạy CLI, web hoặc worker"]
    F -->|Không| H["Dừng sớm, báo tên biến và quy tắc"]
    G --> I["Ghi tóm tắt theo danh sách cho phép"]
```

Có thể lưu trong kho mã:

- Lược đồ cấu hình: tên trường, kiểu, mặc định, điều kiện bắt buộc.
- Tệp mẫu không chứa bí mật.
- Giá trị mặc định an toàn và các cấu hình không bí mật đã được xét duyệt.
- Kiểm thử chứng minh cấu hình sai sẽ bị từ chối.

Không nên lưu:

- Tệp `.env` cá nhân có token thật.
- Khóa riêng hoặc bản sao thông tin xác thực lấy từ hệ thống vận hành.
- Bản chụp đầy đủ cấu hình production để “dễ gỡ lỗi”.

Việc chia thành `settings_dev.py` và `settings_prod.py` không tự bảo đảm đã tách cấu hình. Nếu hai tệp chứa mật khẩu thật hoặc sao chép nhiều logic khác nhau, vấn đề vẫn còn. Ngược lại, một lược đồ cấu hình chung với giá trị được cấp từ bên ngoài vừa dễ kiểm thử vừa dễ kiểm toán hơn.

## 4. Chọn nguồn cấu hình và công bố thứ tự ưu tiên

Ứng dụng có thể nhận cấu hình từ nhiều nơi:

| Nguồn | Điểm mạnh | Điều phải kiểm soát |
|---|---|---|
| Giá trị mặc định trong mã | Dễ hiểu, có phiên bản, thuận tiện cho giá trị không nhạy cảm | Không dùng mặc định giả cho bí mật bắt buộc |
| Tệp JSON, TOML hoặc định dạng khác | Diễn đạt cấu trúc lồng nhau rõ ràng | Quyền đọc tệp, đường dẫn, nội dung có bí mật và lỗi phân tích |
| Biến môi trường | Thuận tiện cho trình khởi chạy, container và CI | Mọi giá trị là chuỗi; có thể bị lộ qua công cụ chẩn đoán hoặc tài khoản có quyền phù hợp |
| Tham số dòng lệnh | Ghi đè rõ ràng cho từng lệnh | Bí mật có thể lộ trong lịch sử lệnh hoặc danh sách tiến trình |
| Kho bí mật hoặc tệp bí mật được cấp khi chạy | Tách quản lý bí mật khỏi kho mã | Quyền truy cập, cách cấp, khả năng sẵn sàng và quy trình xoay vòng |

Không có một thứ tự ưu tiên đúng cho mọi ứng dụng. Điều quan trọng là chọn **một quy tắc rõ ràng**, không để thứ tự import hoặc một thư viện tự động quyết định ngầm.

Ví dụ, một công cụ dòng lệnh có thể chọn:

```text
Mặc định < tệp cấu hình được chỉ định < biến môi trường < tham số dòng lệnh
```

Dấu `<` nghĩa là nguồn bên phải được ghi đè nguồn bên trái. Quy tắc này chỉ áp dụng khi đã được thiết kế và ghi lại. Với bí mật, thường nên chỉ định rõ một nguồn có thẩm quyền, thay vì cho nhiều nguồn âm thầm ghi đè nhau.

Trong ví dụ thực hành dưới đây, quy tắc được cố ý thu gọn:

```text
Mặc định an toàn < biến môi trường
```

Không có tự động tìm `.env`, không tải tệp cấu hình, không gọi kho bí mật. Bộ nạp chỉ làm một nhiệm vụ: chuyển tập giá trị đầu vào thành đối tượng cấu hình đã kiểm tra. Nếu sau này thêm nguồn khác, hãy hợp nhất đầu vào theo quy tắc đã công bố rồi mới kiểm tra một lần.

## 5. Thiết kế hợp đồng cấu hình cho ứng dụng báo cáo

Giả sử chúng ta xây dựng một ứng dụng Python quản lý báo cáo. Phần xử lý có thể được gọi từ CLI, từ một dịch vụ web hoặc từ worker chạy nền. Bài này chưa tạo máy chủ, chưa kết nối cơ sở dữ liệu và chưa xác thực HTTP; chúng ta chuẩn bị lớp cấu hình chung cho các điểm khởi chạy đó.

Hợp đồng cấu hình:

| Biến | Kiểu sau khi nạp | Mặc định | Ràng buộc |
|---|---|---|---|
| `APP_ENV` | Chuỗi thuộc tập cho phép | `development` | Chỉ nhận `development`, `test`, `staging`, `production` |
| `APP_DEBUG` | Boolean | `false` | Chỉ nhận chữ `true` hoặc `false`, không bật ở staging/production |
| `APP_DATABASE_URL` | Chuỗi | URL SQLite minh họa ở development/test | Bắt buộc ở staging/production; không chấp nhận chuỗi rỗng |
| `APP_REQUEST_TIMEOUT_MS` | Số nguyên, mili giây | `3000` | Từ `100` đến `60000` |
| `APP_SERVICE_TOKEN` | Chuỗi hoặc `None` | Không có | Bắt buộc ở staging/production; không chấp nhận rỗng nếu đã khai báo |

Các giới hạn timeout ở đây là lựa chọn cho ví dụ, không phải chuẩn chung của mọi hệ thống. Đơn vị được đưa vào tên để tránh nhầm giữa giây và mili giây.

`APP_SERVICE_TOKEN` minh họa một bí mật mà ứng dụng sẽ dùng để gọi dịch vụ khác. Việc trường này tồn tại không tự triển khai cơ chế bảo mật cho API của ứng dụng.

URL chỉ được kiểm tra có giá trị trong bài này. Việc URL có đúng định dạng mà driver hỗ trợ, kết nối được hay có đúng quyền là các kiểm tra tiếp theo của lớp tích hợp. Không nên báo “kết nối cơ sở dữ liệu hợp lệ” chỉ vì đã đọc được chuỗi.

## 6. Sản phẩm mẫu: bộ cấu hình cho ứng dụng báo cáo

**Kịch bản đầu-cuối:** Nhóm phát hành cùng gói ứng dụng báo cáo sang development và staging. Lượt chạy development không có biến `APP_*`; lượt staging nhận `APP_ENV=staging`, `APP_DEBUG=false`, `APP_DATABASE_URL=postgresql://test-host/reports` và `APP_SERVICE_TOKEN=fake-token-for-unit-tests`. URL và token staging ở đây chỉ là dữ liệu giả để kiểm chứng bộ nạp, không phải cấu hình triển khai thật.

**Sản phẩm bàn giao:** `settings.py` dưới đây, `app.py` ở mục 7 và `test_settings.py` ở mục 9, đặt cạnh nhau trong một thư mục minh họa. Chạy `python app.py` để nạp cấu hình và `python -m unittest -v test_settings` để kiểm tra hợp đồng. Không cần cài thư viện ngoài; chương trình chưa kết nối cơ sở dữ liệu, chưa gọi API và chưa khởi chạy máy chủ.

Tạo tệp `settings.py` trong dự án ứng dụng minh họa:

```python
import os
from dataclasses import dataclass, field
from typing import Mapping, Optional


class ConfigurationError(ValueError):
    """Cấu hình không đáp ứng hợp đồng của ứng dụng."""


@dataclass(frozen=True)
class Settings:
    environment: str
    debug: bool
    request_timeout_ms: int
    database_url: str = field(repr=False)
    service_token: Optional[str] = field(repr=False)


def _text(
    source: Mapping[str, str],
    name: str,
    default: Optional[str] = None,
) -> Optional[str]:
    raw = source.get(name)
    if raw is None:
        return default
    if not raw.strip():
        raise ConfigurationError(f"{name}: không được rỗng")
    return raw


def _boolean(source: Mapping[str, str], name: str, default: bool) -> bool:
    raw = _text(source, name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ConfigurationError(f"{name}: chỉ nhận true hoặc false")


def _bounded_int(
    source: Mapping[str, str],
    name: str,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    raw = _text(source, name)
    if raw is None:
        value = default
    else:
        try:
            value = int(raw)
        except ValueError:
            raise ConfigurationError(f"{name}: phải là số nguyên") from None
    if not minimum <= value <= maximum:
        raise ConfigurationError(
            f"{name}: phải nằm trong khoảng {minimum}..{maximum}"
        )
    return value


def load_settings(source: Optional[Mapping[str, str]] = None) -> Settings:
    # Chụp đầu vào để các trường được đọc từ cùng một tập giá trị.
    values = dict(os.environ if source is None else source)

    environment_raw = _text(values, "APP_ENV", "development")
    assert environment_raw is not None
    environment = environment_raw.strip().lower()
    allowed = {"development", "test", "staging", "production"}
    if environment not in allowed:
        raise ConfigurationError("APP_ENV: môi trường không được hỗ trợ")

    protected_environment = environment in {"staging", "production"}
    debug = _boolean(values, "APP_DEBUG", default=False)
    if protected_environment and debug:
        raise ConfigurationError(
            "APP_DEBUG: phải là false ở staging và production"
        )

    if environment == "development":
        database_default = "sqlite:///./data/reports-dev.db"
    elif environment == "test":
        database_default = "sqlite:///:memory:"
    else:
        database_default = None

    database_url = _text(values, "APP_DATABASE_URL", database_default)
    if database_url is None:
        raise ConfigurationError(
            "APP_DATABASE_URL: bắt buộc ở staging và production"
        )

    service_token = _text(values, "APP_SERVICE_TOKEN")
    if protected_environment and service_token is None:
        raise ConfigurationError(
            "APP_SERVICE_TOKEN: bắt buộc ở staging và production"
        )

    request_timeout_ms = _bounded_int(
        values,
        "APP_REQUEST_TIMEOUT_MS",
        default=3000,
        minimum=100,
        maximum=60000,
    )

    return Settings(
        environment=environment,
        debug=debug,
        request_timeout_ms=request_timeout_ms,
        database_url=database_url,
        service_token=service_token,
    )


def safe_summary(settings: Settings) -> dict:
    # Chỉ đưa những trường đã chủ động cho phép vào chẩn đoán.
    return {
        "environment": settings.environment,
        "debug": settings.debug,
        "request_timeout_ms": settings.request_timeout_ms,
    }
```

Những quyết định quan trọng trong đoạn mã:

1. **Phân biệt thiếu với rỗng.** Không khai báo `APP_DATABASE_URL` có thể cho phép dùng mặc định ở development. Khai báo biến nhưng để rỗng là lỗi cần phát hiện, không âm thầm quay về mặc định.
2. **Chuẩn hóa có chọn lọc.** Tên môi trường và boolean được bỏ khoảng trắng ngoài, chuyển chữ thường. URL và token được giữ nguyên giá trị, chỉ bị từ chối nếu toàn khoảng trắng. Không tự `strip()` bí mật rồi làm thay đổi thông tin xác thực.
3. **Kiểm tra kiểu trước khi sử dụng.** Timeout trở thành số nguyên; debug trở thành boolean. Phần nghiệp vụ không cần tự chuyển đổi lặp lại.
4. **Có kiểm tra kết hợp.** `debug=True` có thể dùng khi phát triển, nhưng không hợp lệ trong hai môi trường được bảo vệ của ví dụ.
5. **Không đưa giá trị đầu vào vào thông báo lỗi.** Lỗi nêu tên biến và điều kiện cần đáp ứng, không in token hoặc URL.
6. **Cho phép truyền đầu vào khi kiểm thử.** `load_settings({})` không đọc cấu hình thật của máy chạy kiểm thử.
7. **Hạn chế sửa cấu hình sau khi tạo.** `frozen=True` ngăn việc gán lại trường theo cách thông thường. Đây là thiết kế chống thay đổi vô ý, không phải ranh giới bảo mật.

`repr=False` chỉ giúp các trường nhạy cảm không xuất hiện trong biểu diễn mặc định của đối tượng. Nó không mã hóa dữ liệu và không ngăn mã khác đọc trường đó. Chẳng hạn, chuyển toàn bộ dataclass thành dictionary rồi ghi log vẫn có thể làm lộ bí mật. Do đó cần hàm chẩn đoán theo danh sách cho phép như `safe_summary()`, thay vì chỉ trông cậy vào cách hiển thị mặc định.

**Kết quả nghiệm thu của kịch bản:** Development nhận `Settings` với URL `sqlite:///./data/reports-dev.db`, không có token và phần tóm tắt `{'environment': 'development', 'debug': False, 'request_timeout_ms': 3000}`. Với đầu vào staging đã nêu, phần tóm tắt phải là `{'environment': 'staging', 'debug': False, 'request_timeout_ms': 3000}`; cả URL lẫn token không xuất hiện trong phần này. Hai lượt chạy hợp lệ đều trả mã thoát `0` qua `app.py`.

**Nhánh ngoại lệ:** Nếu bỏ `APP_SERVICE_TOKEN` khỏi đầu vào staging trong khi URL vẫn có, bộ nạp phát sinh `ConfigurationError` với thông báo `APP_SERVICE_TOKEN: bắt buộc ở staging và production`. `app.py` phải ghi thông báo này rồi trả mã `2`, trước khi tạo client. Nếu token có mặt nhưng rỗng, lỗi là `APP_SERVICE_TOKEN: không được rỗng`; không được âm thầm chuyển sang giá trị mặc định. Đây là hai trường hợp khác nhau của hợp đồng, không phải lỗi kết nối mạng.

### Vì sao không dùng `bool(os.getenv("APP_DEBUG"))`?

Trong Python, mọi chuỗi không rỗng đều được coi là đúng:

```python
bool("false")  # True
bool("0")      # True
```

Bởi vậy, cách viết `bool(os.getenv("APP_DEBUG"))` có thể bật debug ngay khi người vận hành muốn tắt. Cần một bộ phân tích với tập giá trị được chấp nhận rõ ràng.

Tương tự, `os.getenv("APP_REQUEST_TIMEOUT_MS", "3000")` trả về chuỗi, không phải số nguyên. Nếu không chuyển đổi và kiểm tra tại một điểm chung, lỗi thường xuất hiện muộn ở một thao tác mạng khó truy nguyên hơn.

## 7. Nạp cấu hình tại điểm khởi động

Tạo `app.py` cạnh `settings.py`:

```python
import logging

from settings import ConfigurationError, load_settings, safe_summary


logger = logging.getLogger(__name__)


def main() -> int:
    logging.basicConfig(level=logging.INFO)

    try:
        settings = load_settings()
    except ConfigurationError as exc:
        # Thông báo lỗi do bộ nạp tạo ra chỉ chứa tên biến và quy tắc.
        logger.error("Không thể khởi động: %s", exc)
        return 2

    logging.getLogger().setLevel(
        logging.DEBUG if settings.debug else logging.INFO
    )
    logger.info("Cấu hình được chấp nhận: %s", safe_summary(settings))

    # Từ đây mới tạo database client, API client hoặc khởi chạy nghiệp vụ.
    # Đây chỉ là điểm ghép cấu hình, chưa mở kết nối và chưa chạy web server.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy cục bộ trong shell tương thích POSIX:

```bash
APP_ENV=development APP_DEBUG=false python app.py
```

Nếu không có biến `APP_*` khác được kế thừa, cấu hình được chấp nhận có môi trường `development`, debug tắt và timeout `3000` mili giây. Chương trình kết thúc thành công sau khi in phần tóm tắt an toàn; nó chưa tạo tệp cơ sở dữ liệu.

Thử một cấu hình sai:

```bash
APP_ENV=development APP_REQUEST_TIMEOUT_MS=abc python app.py
```

Bộ nạp từ chối timeout không phải số nguyên và `main()` trả mã thoát `2`. Mục tiêu của kiểm tra lúc khởi động là **dừng sớm với nguyên nhân rõ ràng**, thay vì để ứng dụng chạy một phần rồi thất bại khi có yêu cầu đầu tiên.

Khi chạy ở production, nền tảng triển khai phải cung cấp `APP_ENV=production`, `APP_DATABASE_URL` và `APP_SERVICE_TOKEN` phù hợp trước khi tạo tiến trình. Không dán giá trị bí mật vào lệnh ví dụ hay lưu vào script được đưa lên kho mã. Dùng cơ chế cấp bí mật của nền tảng, hoặc tệp bí mật có quyền đọc phù hợp với tài khoản chạy ứng dụng.

### Gắn cùng thiết kế vào CLI, web và worker

- **CLI:** nạp cấu hình trong `main()`, báo lỗi có mã thoát, sau đó mới thực hiện lệnh.
- **Web WSGI/ASGI:** nạp và kiểm tra trong điểm tạo ứng dụng hoặc giai đoạn khởi động thích hợp của framework, trước khi nhận lưu lượng. Truyền đối tượng cấu hình vào các thành phần cần dùng.
- **Worker nền:** nạp trước khi nhận công việc từ hàng đợi. Worker và web có thể dùng cùng lược đồ nhưng phải nhận đúng danh tính, quyền và tài nguyên của chúng.

Không nên gọi `load_settings()` trong mỗi request hoặc mỗi hàm nghiệp vụ. Điều đó làm nguồn cấu hình trở nên phân tán và có thể khiến các thành phần dùng những ảnh chụp khác nhau.

Một lớp nghiệp vụ nên nhận đúng thứ nó cần. Ví dụ, lớp tạo báo cáo có thể nhận một đối tượng lưu trữ đã được tạo ở điểm khởi động, thay vì tự đọc `APP_DATABASE_URL`. Cách này giảm phụ thuộc vào hệ điều hành và giúp kiểm thử đơn giản hơn.

Với nhiều tiến trình web, mỗi tiến trình có bản cấu hình trong bộ nhớ riêng. Đổi biến ở bên ngoài không cập nhật đồng loạt các đối tượng đã tạo; cần một quy trình triển khai lại hoặc cơ chế cấu hình động được thiết kế riêng.

## 8. Tệp `.env`: tiện cho phát triển, không phải cơ chế bảo mật

Tệp `.env` thường chứa các dòng dạng `TEN_BIEN=gia_tri`. Python không tự đọc tệp này chỉ vì nó tồn tại trong thư mục dự án. Cần một trình khởi chạy hoặc thư viện có chức năng nạp tệp. Bộ nạp trong bài này chỉ đọc `os.environ`, nên **không tự tải `.env`**.

Một tệp mẫu `.env.example` có thể trông như sau:

```dotenv
APP_ENV=development
APP_DEBUG=false
APP_REQUEST_TIMEOUT_MS=3000
# APP_DATABASE_URL có mặc định cục bộ khi không được cung cấp.
# APP_SERVICE_TOKEN chỉ được điền trong nguồn cấu hình riêng nếu cần.
```

Để tránh đưa tệp cá nhân lên Git, có thể dùng quy tắc:

```gitignore
.env
.env.*
!.env.example
```

Đây là biện pháp phòng ngừa cho những tệp chưa được theo dõi. `.gitignore` không loại bỏ bí mật đã được commit và không xóa lịch sử. Nếu một khóa thật đã bị đưa vào kho mã hoặc log, cần xử lý như tình huống lộ bí mật: thu hồi hoặc xoay vòng khóa, kiểm tra phạm vi ảnh hưởng và làm sạch theo quy trình của nhóm. Chỉ xóa dòng hiện tại là chưa đủ.

Nếu dự án bổ sung thư viện nạp `.env`, cần quyết định rõ:

- Tệp được tìm theo đường dẫn nào, có phụ thuộc thư mục đang chạy không?
- Tệp có được phép ghi đè biến do nền tảng đã cấp không?
- Có cho phép đọc `.env` trong production không?
- Ai được đọc tệp, và nó có thể lọt vào gói phát hành hoặc ảnh container không?

Đừng giả định biến môi trường là “kho bí mật”. Nó là một kênh cấp giá trị cho tiến trình. Người hoặc công cụ có quyền phù hợp vẫn có thể xem môi trường, bản chụp tiến trình hoặc đầu ra chẩn đoán. Mức an toàn phụ thuộc vào phân quyền và toàn bộ quy trình vận hành.

## 9. Kiểm thử hợp đồng cấu hình mà không phụ thuộc máy chạy

Kiểm thử cấu hình phải kiểm soát hoàn toàn đầu vào. Nếu một bài kiểm thử vô tình dùng `os.environ` thật, biến còn sót từ một lần chạy trước có thể làm nó thành công hoặc thất bại khác nhau giữa máy cá nhân và CI.

Tệp `test_settings.py` sau dùng `unittest` của thư viện chuẩn:

```python
import unittest

from settings import ConfigurationError, load_settings, safe_summary


class SettingsTests(unittest.TestCase):
    def test_development_defaults(self):
        settings = load_settings({})
        self.assertEqual(settings.environment, "development")
        self.assertFalse(settings.debug)
        self.assertEqual(settings.request_timeout_ms, 3000)
        self.assertIsNone(settings.service_token)

    def test_test_environment_uses_its_own_default(self):
        settings = load_settings({"APP_ENV": "test"})
        self.assertEqual(settings.database_url, "sqlite:///:memory:")

    def test_false_is_not_true(self):
        settings = load_settings({"APP_DEBUG": "false"})
        self.assertFalse(settings.debug)

    def test_explicit_empty_value_is_invalid(self):
        with self.assertRaisesRegex(ConfigurationError, "APP_DATABASE_URL"):
            load_settings({"APP_DATABASE_URL": "   "})

    def test_invalid_scalar_values_are_rejected(self):
        cases = [
            {"APP_ENV": "prodution"},
            {"APP_DEBUG": "sometimes"},
            {"APP_REQUEST_TIMEOUT_MS": "abc"},
            {"APP_REQUEST_TIMEOUT_MS": "99"},
            {"APP_REQUEST_TIMEOUT_MS": "60001"},
        ]
        for values in cases:
            with self.subTest(values=values):
                with self.assertRaises(ConfigurationError):
                    load_settings(values)

    def test_production_requires_explicit_resources_and_secret(self):
        # Các chuỗi trong kiểm thử này là dữ liệu giả, không phải bí mật thật.
        with self.assertRaisesRegex(ConfigurationError, "APP_DATABASE_URL"):
            load_settings({"APP_ENV": "production"})

        with self.assertRaisesRegex(ConfigurationError, "APP_SERVICE_TOKEN"):
            load_settings({
                "APP_ENV": "production",
                "APP_DATABASE_URL": "postgresql://test-host/reports",
            })

    def test_production_rejects_debug(self):
        with self.assertRaisesRegex(ConfigurationError, "APP_DEBUG"):
            load_settings({
                "APP_ENV": "production",
                "APP_DEBUG": "true",
                "APP_DATABASE_URL": "postgresql://test-host/reports",
                "APP_SERVICE_TOKEN": "fake-token-for-unit-tests",
            })

    def test_sensitive_fields_are_not_in_safe_summary_or_repr(self):
        settings = load_settings({
            "APP_ENV": "production",
            "APP_DATABASE_URL": "postgresql://fake-user:fake-pass@test-host/db",
            "APP_SERVICE_TOKEN": "fake-token-for-unit-tests",
        })
        summary = safe_summary(settings)
        self.assertEqual(
            set(summary),
            {"environment", "debug", "request_timeout_ms"},
        )
        self.assertNotIn("fake-pass", repr(settings))
        self.assertNotIn("fake-token-for-unit-tests", repr(settings))


if __name__ == "__main__":
    unittest.main()
```

Chạy trong dự án minh họa:

```bash
python -m unittest -v test_settings
```

Các kiểm thử này chỉ xác minh việc nạp và từ chối cấu hình. Chúng không chứng minh cơ sở dữ liệu sẵn sàng, driver đã cài hoặc token có quyền hợp lệ. Đó là nhiệm vụ của các kiểm thử tích hợp và kiểm tra triển khai riêng.

Cũng cần có ca cho staging, các biên timeout được chấp nhận, token rỗng và chính sách ghi đè nếu bổ sung nguồn mới. Khi một tùy chọn được thêm vào ứng dụng, hãy cập nhật cả hợp đồng, tệp mẫu và kiểm thử thay vì chỉ thêm một lệnh `getenv()` ở nơi cần dùng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đọc `os.getenv()` rải rác trong lớp cơ sở dữ liệu, HTTP handler và tác vụ nền | Mỗi nơi có thể tự đặt mặc định và chuyển kiểu khác nhau; cùng một timeout bị hiểu theo giây ở nơi này và mili giây ở nơi khác | Gom đọc, chuyển kiểu và kiểm tra vào `load_settings()`; truyền `Settings` hoặc client đã tạo xuống dưới. Dùng tên có đơn vị như `request_timeout_ms` |
| Production thiếu URL nhưng vẫn dùng SQLite cục bộ, tài khoản giả hoặc khóa dùng chung | Mặc định phát triển được áp dụng không có điều kiện; ứng dụng có thể ghi nhầm dữ liệu hoặc chạy với danh tính sai | Chỉ chọn mặc định cục bộ khi môi trường thuộc development/test; với staging/production, thiếu `APP_DATABASE_URL` hoặc `APP_SERVICE_TOKEN` phải làm khởi động thất bại |
| `APP_ENV=prodution` vẫn được xem là development | Nhánh `else` coi mọi tên lạ là môi trường an toàn, khiến lỗi gõ bỏ qua kiểm tra bảo vệ | Dùng tập tên cho phép và từ chối giá trị ngoài tập; không suy môi trường từ hostname hay tên thư mục |
| Ghi `dict(os.environ)` hoặc toàn bộ dataclass đã chuyển thành dictionary vào log | Thông tin xác thực lọt vào log và bản chụp chẩn đoán; `repr=False` không bảo vệ những đường xuất dữ liệu này | Chỉ log `safe_summary(settings)` theo danh sách cho phép. Kiểm tra thêm log lỗi của driver/client để bảo đảm chúng không đính kèm URL hay token |
| Tắt `APP_DEBUG` rồi cho rằng debugger, log SQL và tự tải lại đều đã tắt | Biến của ứng dụng chưa được ghép vào đúng tùy chọn framework/máy chủ; production vẫn có thể lộ chẩn đoán | Ánh xạ rõ từng tùy chọn khi tạo ứng dụng và khởi động máy chủ; nghiệm thu cả debugger, SQL logging và reloader ở cấu hình triển khai, không chỉ kiểm tra giá trị boolean |
| Thay URL, khóa ký hoặc tên hàng đợi mà không quản lý tác động | Tiến trình cũ giữ cấu hình cũ; các phiên bản chạy song song có thể mất khả năng đọc dữ liệu hoặc xử lý công việc đúng tuyến | Ghi rõ thay đổi nào cần tạo lại tiến trình, kế hoạch tương thích tạm thời và người chịu trách nhiệm xoay vòng bí mật. Đổi biến bên ngoài không tự cập nhật client đang chạy |
| Gói phát hành mang theo `.env` cá nhân dù Git đã bỏ qua tệp này | Quy tắc Git không tự trở thành quy tắc đóng gói source, ảnh container hay artifact CI; bí mật có thể đi theo gói | Cấu hình loại trừ ở công cụ đóng gói tương ứng và kiểm tra danh sách tệp trong sản phẩm cuối. Nếu bí mật đã lộ, thu hồi/xoay vòng và kiểm tra ảnh hưởng, không chỉ xóa tệp hiện tại |

## Bài thực hành

Các bài độc lập, dùng hợp đồng và bộ nạp gốc ở mục 5–6, không cần kết quả của bài trước. Dùng dữ liệu giả, không ghi bí mật thật vào bài làm.

1. **Lập bảng nguồn cấp (cơ bản).** Đầu vào là năm biến `APP_ENV`, `APP_DEBUG`, `APP_DATABASE_URL`, `APP_REQUEST_TIMEOUT_MS`, `APP_SERVICE_TOKEN` trong một lần triển khai production. Giả định nhóm vận hành quản lý trình khởi chạy và kho bí mật, nhóm ứng dụng quản lý hợp đồng. Lập bảng năm dòng với các cột: tên biến, mức nhạy cảm, nguồn cấp, chủ thể chịu trách nhiệm và có cần tạo lại tiến trình khi đổi không. Phải phân biệt nơi giữ bí mật với kênh chuyển giá trị tới tiến trình.
2. **Chẩn đoán lỗi khởi động.** Đầu vào độc lập là `{"APP_ENV": "staging", "APP_DEBUG": "true"}`. Ghi chính xác lỗi đầu tiên và giải thích vì sao URL chưa được xét. Sau đó đưa ra một mapping staging hợp lệ bằng dữ liệu giả; nêu phần tóm tắt an toàn và mã thoát mong đợi khi `app.py` nhận tập biến tương đương. Không sửa mã để bỏ kiểm tra debug.
3. **Kiểm tra biên timeout.** Xét riêng bốn mapping có `APP_ENV=test` và `APP_REQUEST_TIMEOUT_MS` lần lượt là chuỗi `"100"`, `"99"`, `"60000"`, `"60001"`. Lập bảng kết quả nhận/từ chối; với ca được nhận, ghi môi trường, URL mặc định và timeout có kiểu. Nêu mã thoát tương ứng nếu chạy qua `app.py`.
4. **Kiểm thử token rỗng.** Với bộ nạp gốc, thêm một phương thức `unittest` kiểm chứng ba đầu vào: development có token `""`, development có token toàn khoảng trắng, production có URL giả hợp lệ và token `""`. Đầu ra phải là kiểm thử dùng mapping tường minh, xác nhận cả ba ca phát sinh `ConfigurationError` chứa tên biến, không phụ thuộc `os.environ` của máy chạy.
5. **Mở rộng hợp đồng có kiểm soát.** Trong một bản sao minh họa của sản phẩm, thêm `APP_BATCH_SIZE`: số nguyên, mặc định `100`, miền hợp lệ `1`–`1000` ở mọi môi trường. Nêu các điểm cần cập nhật rồi đưa ra phần thay đổi mã cho trường mới, bộ nạp và constructor. Viết kiểm thử cho mặc định, hai biên hợp lệ, hai giá trị ngoài biên `0`, `1001` và chuỗi không phải số `"many"`. Không làm yếu các kiểm tra hiện có; không đưa thêm trường vào log một cách tự động.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Một phương án nguồn cấp nhất quán cho production:

| Biến | Mức nhạy cảm | Nguồn cấp và kênh tới tiến trình | Chủ thể | Tạo lại tiến trình khi đổi |
|---|---|---|---|---|
| `APP_ENV` | Không bí mật | Cấu hình triển khai → biến môi trường | Vận hành; nhóm ứng dụng quy định tập tên | Có |
| `APP_DEBUG` | Không bí mật nhưng có tác động an toàn | Cấu hình triển khai → biến môi trường, bắt buộc false | Vận hành; nhóm ứng dụng kiểm tra ràng buộc | Có |
| `APP_DATABASE_URL` | Nhạy cảm; là bí mật nếu chứa thông tin xác thực | Kho bí mật → cơ chế cấp của nền tảng → biến môi trường | Vận hành quản lý tài nguyên và quyền truy cập | Có |
| `APP_REQUEST_TIMEOUT_MS` | Không bí mật | Cấu hình triển khai → biến môi trường | Nhóm ứng dụng chọn giới hạn; vận hành cấp giá trị | Có |
| `APP_SERVICE_TOKEN` | Bí mật | Kho bí mật → cơ chế cấp của nền tảng → biến môi trường | Vận hành quản lý danh tính và xoay vòng token | Có |

Bảng không chứa giá trị bí mật thật. Biến môi trường chỉ là kênh cấp, không thay thế chức năng bảo vệ và xoay vòng của kho bí mật. Tất cả cần tạo lại tiến trình trong thiết kế này vì `Settings` và các client được tạo tại khởi động; đây không phải hệ thống cấu hình động.

**Bài 2.** Lỗi đầu tiên là `APP_DEBUG: phải là false ở staging và production`. Bộ nạp đã nhận diện staging rồi kiểm tra debug trước khi đọc URL, nên không tổng hợp thêm lỗi URL ở lượt đó. Mapping sửa hợp lệ:

```python
values = {
    "APP_ENV": "staging",
    "APP_DEBUG": "false",
    "APP_DATABASE_URL": "postgresql://test-host/reports",
    "APP_SERVICE_TOKEN": "fake-token-for-unit-tests",
}
```

`safe_summary(load_settings(values))` trả `{'environment': 'staging', 'debug': False, 'request_timeout_ms': 3000}`. Khi `app.py` nhận đúng tập biến tương đương, mã thoát là `0`; tập đầu vào sai ban đầu cho mã `2`. Không có kết nối cơ sở dữ liệu nào được kiểm chứng bởi kết quả này.

**Bài 3.** Mỗi dòng là một lần nạp độc lập:

| Timeout đầu vào | Kết quả | Cấu hình hoặc lỗi | Mã thoát qua `app.py` |
|---|---|---|---|
| `"100"` | Nhận | `test`, `sqlite:///:memory:`, timeout là số nguyên `100` | `0` |
| `"99"` | Từ chối | `APP_REQUEST_TIMEOUT_MS: phải nằm trong khoảng 100..60000` | `2` |
| `"60000"` | Nhận | `test`, `sqlite:///:memory:`, timeout là số nguyên `60000` | `0` |
| `"60001"` | Từ chối | `APP_REQUEST_TIMEOUT_MS: phải nằm trong khoảng 100..60000` | `2` |

Điều kiện so sánh gồm cả hai đầu mút; nạp URL mặc định không tạo kết nối SQLite. Test có tài nguyên riêng, không kế thừa mặc định URL của development.

**Bài 4.** Thêm phương thức sau vào `SettingsTests` trong `test_settings.py`:

```python
def test_explicit_empty_tokens_are_rejected(self):
    cases = [
        {"APP_ENV": "development", "APP_SERVICE_TOKEN": ""},
        {"APP_ENV": "development", "APP_SERVICE_TOKEN": "   "},
        {
            "APP_ENV": "production",
            "APP_DATABASE_URL": "postgresql://test-host/reports",
            "APP_SERVICE_TOKEN": "",
        },
    ]
    for values in cases:
        with self.subTest(environment=values["APP_ENV"]):
            with self.assertRaisesRegex(
                ConfigurationError, "APP_SERVICE_TOKEN: không được rỗng"
            ):
                load_settings(values)
```

Khi chèn vào lớp, thụt lề toàn bộ phương thức thêm bốn dấu cách. Development cho phép *thiếu* token nhưng không cho phép token *đã khai báo rỗng*: `_text()` từ chối trước bước kiểm tra theo môi trường. Mapping tường minh ngăn biến trên máy ảnh hưởng kết quả; `subTest` chỉ ghi tên môi trường, không ghi token.

**Bài 5.** Cập nhật bảng hợp đồng, `Settings`, bước phân tích trong `load_settings()`, constructor, `.env.example` và kiểm thử. Tệp mẫu thêm `APP_BATCH_SIZE=100`. Thêm trường sau vào `Settings`:

```python
batch_size: int
```

Trong `load_settings()`, trước lời gọi constructor ở cuối hàm, thêm:

```python
batch_size = _bounded_int(
    values, "APP_BATCH_SIZE", default=100, minimum=1, maximum=1000
)
```

Trong lời gọi constructor `Settings`, thêm đối số `batch_size=batch_size`. Các dòng này phải được thụt lề tương ứng với thân lớp, thân hàm và lời gọi hiện có. Giữ `safe_summary()` theo danh sách cũ trừ khi có quyết định rõ ràng về việc công bố trường mới. Kiểm thử bổ sung vào `SettingsTests`:

```python
def test_batch_size_contract(self):
    self.assertEqual(load_settings({}).batch_size, 100)
    for raw, expected in [("1", 1), ("1000", 1000)]:
        with self.subTest(raw=raw):
            settings = load_settings({"APP_BATCH_SIZE": raw})
            self.assertEqual(settings.batch_size, expected)
    for raw in ["0", "1001", "many"]:
        with self.subTest(raw=raw):
            with self.assertRaisesRegex(ConfigurationError, "APP_BATCH_SIZE"):
                load_settings({"APP_BATCH_SIZE": raw})
```

Thụt lề phương thức thêm bốn dấu cách khi đặt trong lớp. Tái sử dụng `_bounded_int()` giúp trường mới có cùng quy tắc chuyển kiểu và lỗi như timeout; chỉ sửa tệp mẫu không tạo hành vi mới. Chạy lại toàn bộ kiểm thử gốc để chứng minh các bảo vệ staging/production và log an toàn vẫn còn.

</details>

## Câu hỏi tự kiểm tra

1. Một quy tắc chỉ chủ sở hữu được sửa báo cáo có nên trở thành biến môi trường để mỗi lần triển khai tự chọn không? Vì sao?
2. `.venv` và `APP_ENV` giải quyết hai vấn đề khác nhau như thế nào?
3. Vì sao `bool("false")` không phải cách tắt debug đáng tin cậy?
4. Nếu dùng quy tắc mặc định < tệp < biến môi trường < CLI, nguồn nào thắng khi cùng cung cấp một giá trị? Vì sao cần chính sách riêng cho bí mật?
5. `repr=False` có ngăn bí mật xuất hiện khi chuyển toàn bộ `Settings` thành dictionary rồi ghi log không?
6. Sau khi tiến trình web đã tạo database client, sửa biến môi trường ở trình khởi chạy có cập nhật ngay client đó không? Tệp `.env` mới có được bộ nạp trong bài tự đọc không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không tùy tiện biến thành tùy chọn triển khai.** Đây là quy tắc phân quyền thuộc mã nghiệp vụ; cho phép mỗi môi trường tự tắt có thể phá ranh giới bảo mật. Một cơ chế ngoại lệ nếu thật sự cần phải được thiết kế, giới hạn quyền và đánh giá riêng.
2. **`.venv` cô lập trình thông dịch và phụ thuộc; `APP_ENV` chọn hồ sơ triển khai.** Cùng một môi trường ảo vẫn có thể chạy với database hoặc token sai nếu tập cấu hình bên ngoài sai.
3. **Chuỗi không rỗng luôn có giá trị truthy.** `bool("false")` trả `True`, nên phải phân tích tập chữ được phép thành boolean và từ chối giá trị lạ ngay khi nạp.
4. **CLI thắng theo đúng thứ tự đã công bố.** Tuy nhiên, bí mật trên CLI có thể lộ qua lịch sử lệnh hoặc danh sách tiến trình; chỉ định một nguồn có thẩm quyền giúp tránh ghi đè nhầm và dễ kiểm toán. Bộ nạp gốc trong bài chỉ thực hiện mặc định < biến môi trường, chưa thực hiện chuỗi bốn nguồn này.
5. **Không.** `repr=False` chỉ bỏ trường khỏi biểu diễn `repr` do dataclass sinh ra, không xóa giá trị khỏi đối tượng hay thao tác chuyển đổi. Dùng `safe_summary()` và kiểm tra cả các đường log khác thay vì ghi toàn bộ cấu hình.
6. **Không cho cả hai.** Thiết kế giữ ảnh chụp cấu hình lúc khởi động và client đã tạo; cần tạo lại tiến trình hoặc cơ chế cập nhật động riêng. Python và bộ nạp này không tự đọc `.env`; cần một bước nạp tệp được thiết kế rõ nếu muốn hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng hợp đồng liệt kê đủ tên biến, kiểu sau khi nạp, mặc định, đơn vị và ràng buộc theo môi trường.
- [ ] Cùng một gói phát hành được dùng ở các môi trường; địa chỉ và bí mật riêng không bị đóng vào mã hoặc artifact.
- [ ] Nguồn cấp và thứ tự ghi đè đã được ghi rõ; hành vi thực tế không tự tải thêm `.env` ngoài chính sách.
- [ ] Tên môi trường ngoài tập cho phép bị từ chối, không tự rơi về development.
- [ ] Development/test có mặc định tách biệt; staging/production thiếu URL hoặc token làm khởi động thất bại.
- [ ] Ca thiếu biến và ca đã khai báo rỗng được kiểm thử riêng, kể cả token toàn khoảng trắng.
- [ ] Debug chuỗi `"false"` trở thành `False`; debug bật ở staging/production bị từ chối trước khi phục vụ.
- [ ] Kiểm thử timeout gồm chuyển kiểu sai, hai biên `100`, `60000` và hai giá trị ngoài biên `99`, `60001`.
- [ ] Mọi kiểm thử bộ nạp truyền mapping tường minh; không sử dụng ngầm cấu hình của máy cá nhân hoặc CI.
- [ ] Log chỉ dùng trường được cho phép; thông báo lỗi, `repr` và các lớp client được kiểm tra để không làm lộ URL chứa mật khẩu hay token.
- [ ] Danh sách tệp trong gói cuối không chứa `.env` cá nhân hoặc khóa thật; bí mật đã lộ có quy trình thu hồi/xoay vòng.
- [ ] Quy trình đổi cấu hình nêu rõ việc tạo lại tiến trình, kiểm tra sau triển khai và trách nhiệm khi xoay vòng bí mật.

## Chốt lại nguyên tắc thiết kế

Một lớp cấu hình tốt giúp người vận hành biết phải cung cấp gì và giúp người viết nghiệp vụ không cần biết giá trị đến từ đâu.

Giữ mã xử lý chung cho mọi môi trường. Phân loại rõ giá trị theo nơi dùng, độ nhạy cảm và thời điểm thay đổi. Công bố nguồn và thứ tự ưu tiên, chuyển kiểu và kiểm tra ngay tại điểm khởi động, dùng mặc định an toàn chỉ ở nơi thích hợp. Cung cấp cấu hình riêng khi triển khai thay vì sửa mã để phát hành, và luôn xem bảo vệ bí mật là trách nhiệm của cả quy trình chứ không chỉ của một tệp `.env`.

## Tài liệu tham khảo

- [The Twelve-Factor App — Config](https://12factor.net/config): Tra cứu nguyên tắc tách giá trị thay đổi giữa các lần triển khai khỏi mã nguồn, và phân biệt cấu hình triển khai với cấu trúc nội bộ của ứng dụng.
- [Python — `os.environ`](https://docs.python.org/3/library/os.html#os.environ): Tra cứu giao diện mapping môi trường tiến trình, cách đọc giá trị và các lưu ý về thời điểm chụp môi trường.
- [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen`, `field(repr=False)` và giới hạn của biểu diễn đối tượng khi thiết kế cấu hình có kiểu.
- [Python — `unittest`](https://docs.python.org/3/library/unittest.html): Tra cứu `TestCase`, `subTest` và kiểm tra ngoại lệ để kiểm chứng hợp đồng cấu hình với đầu vào kiểm soát được.
