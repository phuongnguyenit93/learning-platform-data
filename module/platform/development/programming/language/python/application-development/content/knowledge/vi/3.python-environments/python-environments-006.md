# Tách môi trường phát triển, kiểm thử, staging và production

> **Trọng tâm bài học:** Tách development, test, staging và production ở cả cấu hình, dữ liệu, tài nguyên và quyền truy cập, không chỉ ở các gói Python. **Nguyên tắc cốt lõi:** kiểm thử và diễn tập phát hành không được có đường tác động tới dữ liệu hay khách hàng thật; cùng artifact đã kiểm chứng được chuyển tiếp giữa các môi trường với cấu hình và danh tính riêng.

## Mục tiêu học tập

- Phân biệt vai trò, vòng đời và loại dữ liệu phù hợp của bốn môi trường.
- Thiết kế ranh giới database, queue, email và bí mật có thể cưỡng chế bằng quyền truy cập.
- Áp dụng bộ nạp cấu hình Python để từ chối giá trị thiếu hoặc tổ hợp nguy hiểm ngay lúc khởi động.
- Lựa chọn tài nguyên cho unit test, integration test và kiểm thử đầu-cuối mà không tác động production.
- Kiểm chứng kế hoạch promotion cùng artifact, migration và khôi phục trước khi phát hành.

Một ứng dụng Python không chỉ gồm mã nguồn và một thư mục `.venv`. Khi chạy, nó còn sử dụng cơ sở dữ liệu, bộ nhớ đệm, hàng đợi, kho tệp, khóa bí mật, tài khoản dịch vụ và cấu hình vận hành. Hai tiến trình dùng hai virtual environment khác nhau nhưng cùng trỏ vào cơ sở dữ liệu production vẫn có thể gây ra cùng một sự cố.

Tách môi trường là tổ chức những thành phần đó thành các phạm vi độc lập, phù hợp với mục đích sử dụng. Mục tiêu là cho phép lập trình, kiểm thử và diễn tập triển khai mà không làm thay đổi dữ liệu hay gây tác động ngoài ý muốn lên người dùng thật.

Trong bài này, ví dụ xuyên suốt là ứng dụng `donhang`: cung cấp API tạo đơn hàng, một lệnh CLI quản trị và worker xử lý email. Các nguyên tắc cũng áp dụng cho ứng dụng chỉ có CLI, ứng dụng WSGI hoặc ASGI, công cụ xử lý dữ liệu và tác vụ chạy theo lịch.

## 1. Phân biệt bốn môi trường

| Môi trường | Mục đích chính | Người hoặc hệ thống sử dụng | Dữ liệu phù hợp | Cách thay đổi thường gặp |
|---|---|---|---|---|
| Phát triển, `development` | Viết mã, chạy thử, gỡ lỗi nhanh | Lập trình viên | Dữ liệu tự tạo hoặc dữ liệu đã khử nhận dạng | Thay đổi thường xuyên, có thể cài editable |
| Kiểm thử, `test` | Chạy các phép kiểm tra có thể lặp lại | Bộ kiểm thử trên máy cá nhân và CI | Fixture, dữ liệu tổng hợp, dữ liệu tạm | Dựng mới, chạy kiểm thử rồi dọn bỏ |
| Tiền sản xuất, `staging` | Kiểm tra bản phát hành và quy trình triển khai gần điều kiện thật | Nhóm phát triển, QA, vận hành, người nghiệm thu được cấp quyền | Dữ liệu tổng hợp có quy mô phù hợp hoặc bản sao đã xử lý an toàn | Triển khai artifact ứng viên theo quy trình kiểm soát |
| Sản xuất, `production` | Phục vụ người dùng và công việc thật | Người dùng, hệ thống đối tác, đội vận hành | Dữ liệu thật được bảo vệ | Phát hành có kiểm soát, theo dõi và khả năng khôi phục |

`test` không đồng nghĩa với `staging`. Bộ kiểm thử thường cần môi trường sạch, tạm thời và có thể phá hủy. Staging thường tồn tại lâu hơn để nhiều người kiểm tra luồng nghiệp vụ, tích hợp và phát hành. Một số phép kiểm thử tự động chạy trên staging, nhưng staging không nên trở thành nơi duy nhất chứng minh phần mềm đúng.

Tên môi trường chỉ là quy ước. Trong bài, dùng thống nhất bốn giá trị trên để tránh trường hợp một nơi hiểu `prod`, nơi khác hiểu `production` và vô tình chọn cấu hình mặc định.

### Tách môi trường đem lại điều gì?

- Một kiểm thử xóa toàn bộ dữ liệu chỉ có thể xóa dữ liệu kiểm thử.
- Việc chạy lại worker trong staging không gửi email tới khách hàng thật.
- Một thay đổi thư viện trên máy phát triển không tự thay đổi bản đang phục vụ người dùng.
- Lỗi cấu hình hoặc migration có cơ hội được phát hiện trước khi đi vào production.
- Nhóm có thể xác định bản mã nào, cấu hình nào và dữ liệu nào liên quan đến sự cố.

Sự tách biệt không bảo đảm ứng dụng không có lỗi. Nó giới hạn phạm vi tác động và giúp phát hiện lỗi ở nơi ít gây thiệt hại hơn.

## 2. Virtual environment chỉ giải quyết một lớp của vấn đề

Cần phân biệt ít nhất bốn lớp:

1. **Interpreter và phụ thuộc Python:** phiên bản Python, gói cài bằng pip, thư viện native mà gói cần.
2. **Tiến trình và nền tảng chạy:** biến môi trường, người dùng hệ điều hành, container, máy chủ, giới hạn tài nguyên.
3. **Tài nguyên ứng dụng:** cơ sở dữ liệu, Redis, queue, object storage, hệ thống tìm kiếm.
4. **Quyền và tác động bên ngoài:** khóa API, gửi email, thanh toán, webhook, tài khoản quản trị.

`venv` chủ yếu cô lập các gói Python. Nó không phải sandbox an ninh, không chặn truy cập mạng, không tự tách cơ sở dữ liệu và không ngăn chương trình xóa các tệp mà tài khoản chạy có quyền ghi. Container cũng không tự tạo ra sự tách biệt nếu vẫn được cấp cùng bí mật và cùng tài nguyên production.

Ví dụ trên một máy phát triển có thể tạo hai virtual environment:

```bash
python -m venv .venv-dev
python -m venv .venv-test

# Các lệnh bên dưới dùng đường dẫn kiểu POSIX.
.venv-dev/bin/python -m pip install -e '.[dev,test]'
.venv-test/bin/python -m pip install -e '.[test]'
```

Ví dụ giả định dự án đã khai báo các extra `dev` và `test` trong `pyproject.toml`. Trên Windows, interpreter thường nằm tại `.venv-dev\Scripts\python.exe` thay vì `.venv-dev/bin/python`.

Tách hai venv là một lựa chọn, không phải điều kiện bắt buộc để gọi một lần chạy là kiểm thử. Một nhóm nhỏ có thể chạy unit test trong venv phát triển và chạy lại trong môi trường CI sạch. Điều quan trọng là bộ kiểm thử không phụ thuộc vào trạng thái cài đặt ngẫu nhiên của một máy và không truy cập tài nguyên thật.

## 3. Thiết kế ranh giới tài nguyên trước khi thiết kế tệp cấu hình

Một sơ đồ đơn giản cho `donhang`:

```mermaid
flowchart TD
    Source["Mã nguồn và phụ thuộc được chốt"] --> Build["Xây artifact bất biến"]
    Build --> Staging["Staging với cấu hình và danh tính riêng"]
    Staging --> StgDB["Database staging"]
    Staging --> StgQueue["Queue staging"]
    Staging --> MailSink["Hộp thư hứng"]
    Staging --> StgBucket["Bucket staging"]
    Staging --> Gate["Kiểm thử và duyệt phát hành"]
    Gate --> Promote["Promotion chính artifact đã kiểm chứng"]
    Promote --> Production["Production với cấu hình và danh tính riêng"]
    Production --> ProdDB["Database production"]
    Production --> ProdQueue["Queue production"]
    Production --> RealMail["Nhà cung cấp email thật"]
    Production --> ProdBucket["Bucket production"]
```

Staging và production nhận cùng artifact đã kiểm tra, nhưng được cấp cấu hình và tài khoản khác nhau. Dữ liệu production không đi ngược về staging một cách tự động.

| Thành phần | Cách tách đề xuất | Hậu quả nếu dùng chung không kiểm soát |
|---|---|---|
| Database | Database và tài khoản riêng; mức rủi ro cao có thể cần máy chủ hoặc tài khoản hạ tầng riêng | Kiểm thử sửa hoặc xóa dữ liệu thật |
| Redis/cache | Instance riêng hoặc ranh giới được hệ thống và quyền truy cập thực sự bảo đảm | Xóa cache chéo, đọc nhầm phiên đăng nhập |
| Broker/hàng đợi | Tài khoản và queue/vhost riêng, worker nhận đúng hàng đợi | Worker thử nghiệm nhận công việc production |
| Object storage | Bucket/container lưu trữ và quyền truy cập riêng | Ghi đè hoặc công khai tệp thật |
| Email/SMS | Hộp thư hứng, nhà cung cấp giả lập hoặc sandbox; có thể chặn egress ngoài danh sách cho phép | Gửi thông báo cho khách hàng thật |
| Thanh toán | Tài khoản hoặc khóa sandbox của nhà cung cấp | Phát sinh giao dịch thật |
| Bí mật ứng dụng | Bộ khóa độc lập cho từng môi trường | Token hoặc cookie từ môi trường thử được chấp nhận ở production |
| Log và cảnh báo | Gắn nhãn môi trường, phân quyền và tuyến cảnh báo rõ ràng | Không phân biệt lỗi thật với kiểm thử |

Tiền tố như `staging:order:42` trong Redis giúp tổ chức tên, nhưng không phải ranh giới bảo mật nếu một tài khoản vẫn có thể đọc hoặc xóa mọi khóa. Tương tự, tách schema database nhưng dùng chung tài khoản có quyền cao chỉ cung cấp mức cô lập hạn chế.

Ưu tiên ranh giới mà quyền truy cập có thể cưỡng chế: tài khoản, database, bucket, queue và chính sách mạng. Nhãn tên là lớp hỗ trợ nhận biết, không thay thế các ranh giới đó.

## 4. Giữ mã nguồn nhất quán, đưa khác biệt vào cấu hình

Một dấu hiệu thiết kế không tốt là mỗi môi trường có một nhánh mã lâu dài:

```text
nhánh dev     -> mã A
nhánh staging -> mã B
nhánh prod    -> mã C
```

Sau một thời gian, kết quả trên staging không còn chứng minh được điều gì về production. Hướng phù hợp hơn là cùng một phiên bản ứng dụng, khác giá trị cấu hình:

| Cấu hình | Development | Test | Staging | Production |
|---|---|---|---|---|
| `APP_ENV` | `development` | `test` | `staging` | `production` |
| Debug | Có thể bật có chủ đích | Thường tắt; bật nếu bài kiểm tra cần | Tắt | Tắt |
| Database | Cục bộ hoặc tài nguyên dev riêng | Tạm thời, riêng từng lần chạy khi cần | Riêng, gần với hệ quản trị thật | Riêng, dữ liệu thật |
| Email | Hộp thư hứng cục bộ | Adapter giả | Hộp thư hứng/sandbox | Nhà cung cấp thật |
| Log | Thuận tiện đọc khi phát triển | Phục vụ chẩn đoán kiểm thử | Cấu trúc gần production | Cấu trúc ổn định, có lọc dữ liệu nhạy cảm |
| Bí mật | Khóa dùng riêng cho dev | Khóa tạm | Kho bí mật staging | Kho bí mật production |
| Mã bản phát hành | Nhãn cục bộ | Mã của lần chạy CI | Mã ứng viên phát hành | Đúng mã đã được duyệt |

Không nhất thiết phải có bốn tệp cấu hình chứa các bản sao của mọi giá trị. Cách này dễ khiến cấu hình bị lệch khi thêm một trường mới. Có thể dùng một mô hình cấu hình chung, giá trị mặc định an toàn và các giá trị bắt buộc được cấp từ bên ngoài.

Các điểm cần xác định rõ:

- Thứ tự ưu tiên của nguồn cấu hình.
- Cấu hình nào bắt buộc, cấu hình nào có mặc định.
- Kiểu dữ liệu và miền giá trị hợp lệ.
- Những tổ hợp không được phép, chẳng hạn debug ở production.
- Thời điểm nạp và kiểm tra cấu hình, thường là lúc khởi động tiến trình.

Nếu có cả tệp, biến môi trường và tham số CLI, phải mô tả rõ nguồn nào thắng. Với công cụ quản trị có thể ghi dữ liệu, không nên để một tham số CLI tùy tiện ghi đè ranh giới môi trường mà không có kiểm soát tương ứng.

## 5. Ví dụ hoàn chỉnh: nạp cấu hình và từ chối cấu hình nguy hiểm

**Kịch bản:** trước khi API, CLI hoặc worker của `donhang` khởi tạo client bên ngoài, nhóm cần một phép kiểm tra cấu hình có thể chạy độc lập. Đầu vào development gồm `APP_ENV=development`, debug bật, SQLite cục bộ, mã phát hành `local` và khóa sinh riêng; staging/production phải tắt debug, dùng PostgreSQL và có khóa đủ dài theo hợp đồng mẫu. Đầu ra là một dòng JSON không chứa bí mật khi hợp lệ, hoặc mã thoát khác không trước mọi kết nối nếu cấu hình bị từ chối.

Ví dụ sau chỉ dùng thư viện chuẩn, dành cho Python 3.10 trở lên; phần kiểm thử riêng dùng pytest. Nó minh họa việc kiểm tra cấu hình; không phải toàn bộ hệ thống bảo mật hay cấu hình máy chủ web. Đặt hai tệp Python được trình bày trong thư mục `donhang/`, thêm tệp `donhang/__init__.py` rỗng để tạo package và đặt kiểm thử trong `tests/test_settings.py`. Chạy các lệnh từ thư mục cha của `donhang/`.

```python
# donhang/settings.py
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
import os
from urllib.parse import urlsplit


class AppEnv(str, Enum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


@dataclass(frozen=True)
class Settings:
    environment: AppEnv
    debug: bool
    release_id: str
    database_url: str = field(repr=False)
    signing_key: str = field(repr=False)


def load_settings(values: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if values is None else values

    def required(name: str) -> str:
        value = source.get(name, "").strip()
        if not value:
            raise ValueError(f"Thiếu cấu hình bắt buộc: {name}")
        return value

    environment = AppEnv(required("APP_ENV"))

    raw_debug = source.get("APP_DEBUG", "false").strip().lower()
    if raw_debug not in {"true", "false"}:
        raise ValueError("APP_DEBUG chỉ nhận true hoặc false")
    debug = raw_debug == "true"

    database_url = required("DATABASE_URL")
    signing_key = required("APP_SIGNING_KEY")
    release_id = required("RELEASE_ID")

    protected = environment in {AppEnv.STAGING, AppEnv.PRODUCTION}
    if protected:
        if debug:
            raise ValueError("Không bật debug ở staging hoặc production")
        parsed = urlsplit(database_url)
        if parsed.scheme != "postgresql" or not parsed.hostname:
            raise ValueError("Môi trường này yêu cầu URL PostgreSQL hợp lệ")
        if len(signing_key) < 32:
            raise ValueError("APP_SIGNING_KEY quá ngắn")

    return Settings(
        environment=environment,
        debug=debug,
        release_id=release_id,
        database_url=database_url,
        signing_key=signing_key,
    )
```

Các quyết định đáng chú ý:

- `APP_ENV` là bắt buộc. Thiếu nó thì dừng, không âm thầm chạy với cấu hình development.
- Không dùng `bool(os.getenv("APP_DEBUG"))`, vì `bool("false")` vẫn là `True`.
- Khởi động thất bại khi cấu hình không phù hợp tốt hơn việc tiếp tục chạy với một tổ hợp nguy hiểm.
- `repr=False` hạn chế việc vô tình in bí mật khi in đối tượng cấu hình. Nó không mã hóa giá trị và không ngăn chương trình khác truy cập giá trị đó.
- Kiểm tra độ dài khóa chỉ là hàng rào tối thiểu. Khóa thật phải có độ ngẫu nhiên đủ tốt, được sinh và quản lý bằng cơ chế phù hợp, không phải chuỗi lặp cho đủ ký tự.
- Chỉ chấp nhận URL `postgresql://` trong ví dụ là một quy ước của ứng dụng mẫu. Nếu thư viện database dùng định dạng DSN khác, cần điều chỉnh bộ kiểm tra cho đúng hợp đồng của thư viện đó.

**Giới hạn quan trọng:** nhìn vào URL không chứng minh được database thuộc môi trường nào. Một URL production vẫn có thể được đưa nhầm vào cấu hình staging. Cần tài khoản và chính sách mạng độc lập để staging không thể truy cập production, kể cả khi một người nhập nhầm giá trị.

Hàm cấu hình không tự kết nối database hay chạy migration. Khi khởi động ứng dụng, tầng lắp ráp thành phần gọi `load_settings()`, sau đó mới tạo connection pool, client queue và các dịch vụ. Cách này cho phép kiểm thử bộ nạp cấu hình mà không cần dịch vụ bên ngoài.

Tệp CLI sau hoàn tất đường đi từ biến môi trường đến kết quả kiểm tra. Nó không mở database, gửi thư hoặc chạy migration:

```python
# donhang/__main__.py
import json
import sys

from .settings import load_settings


def main() -> int:
    try:
        settings = load_settings()
    except ValueError:
        print("Cấu hình không hợp lệ, tiến trình dừng.", file=sys.stderr)
        return 2

    print(json.dumps({
        "event": "configuration_valid",
        "environment": settings.environment.value,
        "release_id": settings.release_id,
        "debug": settings.debug,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Chạy thử ở development

Ví dụ trong Bash, từ môi trường phát triển của dự án:

```bash
export APP_ENV=development
export APP_DEBUG=true
export DATABASE_URL='sqlite:///./dev-orders.db'
export RELEASE_ID=local
export APP_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python -m donhang
```

Kết quả mong đợi là mã thoát `0` và đúng các trường không nhạy cảm sau:

```json
{"event": "configuration_valid", "environment": "development", "release_id": "local", "debug": true}
```

Đây là biến của phiên shell hiện tại. Nếu sinh khóa mới mỗi lần khởi động, các token/cookie ký bằng khóa cũ có thể không còn hợp lệ. Cần chủ động quyết định vòng đời khóa ngay cả trong development; production phải có kế hoạch cấp và luân chuyển khóa rõ ràng.

Thư viện chuẩn Python không tự nạp `.env`. Nếu dự án dùng công cụ nạp `.env`, cần khai báo công cụ đó và quy tắc nạp. Tệp `.env` thật không đưa vào kho mã; `.env.example` chỉ chứa tên biến và giá trị mẫu không nhạy cảm. `.gitignore` không xóa được bí mật đã từng bị commit, và cũng không ngăn bí mật bị sao chép vào image hoặc gói phát hành.

### Kiểm thử các ràng buộc cấu hình

Có thể truyền trực tiếp một mapping thay vì sửa biến môi trường toàn tiến trình:

```python
# tests/test_settings.py
import pytest

from donhang.settings import AppEnv, load_settings


def base_values():
    return {
        "APP_ENV": "test",
        "APP_DEBUG": "false",
        "DATABASE_URL": "sqlite:///:memory:",
        "APP_SIGNING_KEY": "key-for-tests-only",
        "RELEASE_ID": "test-run",
    }


def test_false_string_is_not_true():
    settings = load_settings(base_values())
    assert settings.debug is False
    assert settings.environment is AppEnv.TEST


def test_missing_environment_is_rejected():
    values = base_values()
    del values["APP_ENV"]
    with pytest.raises(ValueError, match="APP_ENV"):
        load_settings(values)


def test_production_rejects_debug():
    values = base_values()
    values.update({
        "APP_ENV": "production",
        "APP_DEBUG": "true",
        "DATABASE_URL": "postgresql://user:unused@db.example.invalid/orders",
        "APP_SIGNING_KEY": "x" * 48,
    })
    with pytest.raises(ValueError, match="debug"):
        load_settings(values)


def test_production_rejects_sqlite():
    values = base_values()
    values.update({
        "APP_ENV": "production",
        "APP_SIGNING_KEY": "x" * 48,
    })
    with pytest.raises(ValueError, match="PostgreSQL"):
        load_settings(values)
```

Tên miền `example.invalid`, mật khẩu `unused` và khóa lặp trong kiểm thử là dữ liệu giả; các kiểm thử này không mở kết nối mạng. Chúng xác nhận một phần hợp đồng cấu hình, không xác nhận database thật có được tách đúng hay không.

Trong venv kiểm thử có pytest đã được cài theo phụ thuộc test của dự án, chạy:

```bash
python -m pytest -q tests/test_settings.py
```

Với đúng bốn hàm kiểm thử trên, kết quả mong đợi là `4 passed`. Các điều kiện nghiệm thu của sản phẩm mẫu:

| Đầu vào / thao tác | Kết quả bắt buộc | Ý nghĩa thiết kế |
|---|---|---|
| Bộ biến development ở trên | JSON hợp lệ, mã thoát `0`, không chứa DSN hay khóa | Tách việc báo trạng thái khỏi dữ liệu nhạy cảm |
| Bỏ `APP_ENV` khỏi môi trường tiến trình | CLI báo cấu hình không hợp lệ trên stderr, mã thoát `2`, không có JSON thành công | Không đoán môi trường khi thiếu dữ kiện |
| `APP_ENV=staging`, `APP_DEBUG=true`, các biến bắt buộc khác có giá trị | Bị từ chối trước khi khởi tạo dịch vụ | Chặn tổ hợp nguy hiểm thay vì chỉ ghi cảnh báo |
| `APP_ENV=production`, debug tắt nhưng dùng SQLite | Bị từ chối theo hợp đồng PostgreSQL của mẫu | Phát hiện sai loại tài nguyên, không giả vờ xác nhận danh tính tài nguyên |

Ba lựa chọn thiết kế xuyên suốt là **tách hàm đọc cấu hình khỏi kết nối** để kiểm thử không cần mạng; **tiêm mapping vào bộ nạp** để mỗi ca kiểm thử độc lập, không làm bẩn biến môi trường của ca khác; và **dừng sớm, chỉ xuất trường cho phép** để lỗi cấu hình không trở thành tác động ngoài ý muốn hay rò rỉ bí mật. Nhánh thiếu `APP_ENV` là trường hợp biên có chủ đích: tiến trình dừng thay vì chọn development ngầm. CLI giữ thông báo lỗi tổng quát; kiểm thử trực tiếp xác minh nguyên nhân cụ thể mà không cần in toàn bộ cấu hình.

Một cấu hình staging có URL PostgreSQL đúng cú pháp nhưng thực ra trỏ production vẫn có thể qua bộ nạp này. Trước khi chạy ứng dụng thật, cần nghiệm thu riêng việc credential staging bị từ chối trên database production và tuyến email/webhook thật bị chặn bằng quyền hoặc mạng; phép kiểm tra JSON không thay thế các ranh giới đó.

## 6. Quản lý phụ thuộc để tránh “máy tôi chạy được”

Có thể phân chia phụ thuộc thành:

- **Runtime:** framework web, driver database, thư viện HTTP, thư viện queue mà ứng dụng thực sự cần khi chạy.
- **Test:** pytest, công cụ tạo dữ liệu kiểm thử, công cụ đo độ bao phủ.
- **Development:** formatter, linter, công cụ hỗ trợ phát triển và gỡ lỗi.

Staging và production nên dùng cùng tập runtime đã được chốt phiên bản. Không nên triển khai production bằng cách sao chép toàn bộ `.venv` của một lập trình viên. Venv có thể chứa đường dẫn tuyệt đối, gói native phụ thuộc hệ điều hành, công cụ dư thừa hoặc phiên bản được cài thủ công.

Một quy trình đáng tin cậy gồm:

1. Khai báo phụ thuộc trực tiếp trong cấu hình dự án.
2. Dùng công cụ quản lý phụ thuộc của dự án để chốt cả phụ thuộc bắc cầu.
3. Lưu đầu vào và kết quả chốt phiên bản cần thiết vào quản lý phiên bản.
4. Cài đặt và kiểm thử trong môi trường sạch.
5. Xây artifact với interpreter, hệ điều hành nền và công cụ xây dựng đã xác định.
6. Lưu mã nhận dạng hoặc digest của artifact để dùng ở các bước phát hành.

Nếu dự án xuất tệp requirements tương thích pip, có thể dùng cách cài sau trong bước xây dựng:

```bash
python -m pip install --require-hashes -r requirements-runtime.txt
```

Lệnh giả định tệp đã ghi đủ phiên bản cố định và hash phù hợp cho toàn bộ phụ thuộc được cài, kể cả phụ thuộc bắc cầu. Một tệp bất kỳ có tên `lock` không đương nhiên dùng được với `pip -r`; định dạng phụ thuộc vào công cụ. Hash kiểm tra nội dung gói khớp với dữ liệu đã chốt, không tự chứng minh gói an toàn về mặt bảo mật.

Bản cài editable thuận tiện khi phát triển nhưng không nên là hình thức phát hành production. Để tránh chỉ kiểm thử mã nguồn rồi phát hành một gói thiếu tệp, pipeline nên có bước kiểm tra gói đã xây dựng trong môi trường sạch.

Nếu artifact là wheel, môi trường chạy và các thư viện hệ thống vẫn phải tương thích. Nếu artifact là container image, nó bao gồm nhiều thành phần runtime hơn nhưng vẫn cần cấu hình và tài nguyên bên ngoài. Không dùng một tag có thể bị ghi đè như `latest` làm bằng chứng rằng hai môi trường đang chạy cùng nội dung; dùng phiên bản bất biến hoặc digest.

## 7. Kiểm thử với dữ liệu và dịch vụ nào?

### Unit test: nhanh, ít phụ thuộc

Unit test kiểm tra một đơn vị logic, thường dùng đối tượng giả cho email, đồng hồ hoặc client dịch vụ. Ví dụ kiểm tra quy tắc tính tổng đơn không cần gửi email và không cần truy cập PostgreSQL.

Giả lập hữu ích khi nó thể hiện rõ hợp đồng mong muốn. Nếu mock mọi chi tiết nội bộ, kiểm thử có thể chỉ chứng minh cách viết mock thay vì hành vi ứng dụng.

### Integration test: kiểm tra biên kết nối thật

Integration test cần xác nhận những điều mà đối tượng giả không chứng minh được, chẳng hạn:

- Migration thực sự tạo được schema trên PostgreSQL.
- Driver và connection pool hoạt động với cấu hình triển khai.
- Transaction, khóa, ràng buộc và chỉ mục đáp ứng yêu cầu.
- Worker nhận đúng định dạng thông điệp từ broker.
- Quyền truy cập object storage cho phép đúng các thao tác cần thiết.

Nếu production dùng PostgreSQL, SQLite có thể tiện cho một số kiểm thử nhưng không thay thế toàn bộ integration test với PostgreSQL. Hai hệ khác nhau về kiểu dữ liệu, SQL hỗ trợ, hành vi đồng thời và chi tiết transaction.

### End-to-end: kiểm tra luồng xuyên hệ thống

Ví dụ luồng tạo đơn:

```text
Gửi yêu cầu API
    -> ghi đơn vào database kiểm thử
    -> phát thông điệp vào queue kiểm thử
    -> worker kiểm thử xử lý
    -> email xuất hiện trong hộp thư hứng
```

Không gọi “đã kiểm thử thành công” chỉ vì API trả mã thành công nếu công việc nền chưa hoàn thành. Cần tiêu chí chờ có giới hạn thời gian, kiểm tra trạng thái cuối và dọn dữ liệu sau đó.

### Cô lập các lần chạy kiểm thử

Trong CI hoặc khi chạy song song, mỗi lần chạy có thể dùng database, schema hoặc namespace riêng được tạo từ một mã lần chạy. Ví dụ `orders_test_run_123` dễ nhận biết hơn một database dùng chung mang tên `test`.

Chọn mức cô lập theo hành vi kiểm thử:

- Transaction rollback phù hợp với nhiều kiểm thử đồng bộ trên cùng kết nối.
- Worker dùng kết nối khác có thể không thấy dữ liệu chưa commit của fixture.
- Kiểm thử migration, transaction hoặc luồng bất đồng bộ có thể cần database riêng và quy trình tạo/dọn rõ ràng.
- Tài nguyên tạm cần thời hạn tồn tại và cơ chế dọn lại nếu CI bị hủy giữa chừng.

Không cho script dọn dữ liệu chấp nhận tùy ý một URL bất kỳ rồi xóa. Ngoài kiểm tra `APP_ENV=test`, nên dùng tài khoản chỉ có quyền trên tài nguyên kiểm thử và danh sách đích cho phép. Một biến tên `test` không đủ bảo vệ khi tài khoản vẫn có quyền xóa production.

## 8. Dùng staging như buổi diễn tập phát hành

Staging có giá trị khi đủ giống production ở những điểm quyết định hành vi:

- Cùng artifact và tập phụ thuộc runtime.
- Cùng dòng phiên bản Python và runtime nền đã được kiểm soát.
- Cùng hệ quản trị database, các tính năng mở rộng quan trọng và quy trình migration.
- Cùng cách chạy máy chủ WSGI/ASGI, reverse proxy, worker và lịch tác vụ ở mức cần kiểm chứng.
- Cùng dạng cấu hình bảo mật, timeout, retry, health check và log.
- Cùng cơ chế triển khai, cấp bí mật và cấp quyền.

Giống không có nghĩa là dùng chung. Staging có thể dùng ít tài nguyên hơn, ít replica hơn và dữ liệu tổng hợp, nhưng những khác biệt đó phải được ghi nhận. Staging có một worker không thể chứng minh production có nhiều worker sẽ không gặp tranh chấp dữ liệu. Staging chỉ có vài chục bản ghi không chứng minh migration sẽ nhanh trên bảng rất lớn.

Các việc đáng diễn tập trước phát hành:

1. Cấp cấu hình từ nguồn chuẩn, không chỉnh tay một tệp bí mật ngoài quy trình.
2. Chạy migration theo đúng thứ tự dự kiến.
3. Khởi động API/CLI/worker bằng entry point triển khai thật.
4. Thực hiện smoke test cho luồng quan trọng bằng dữ liệu tổng hợp.
5. Kiểm tra log, metric, trace và cảnh báo có gắn đúng môi trường, phiên bản.
6. Kiểm tra quy trình quay lại bản ứng dụng trước, trong giới hạn tương thích dữ liệu.

Staging thường chứa cấu hình và quyền đáng chú ý nên cũng phải được bảo vệ, không phải một website công khai để nguyên debug. Tuy vậy, chạy debug tắt không tự bảo đảm mọi cấu hình bảo mật của framework đã đúng; vẫn cần thiết lập host, TLS, cookie, CORS và các yêu cầu riêng của ứng dụng.

## 9. Chạy web server, worker và lịch tác vụ theo đúng vai trò

Đổi `APP_ENV=production` không biến máy chủ phát triển thành máy chủ phục vụ production. Ứng dụng web cần entry point WSGI hoặc ASGI, máy chủ triển khai thích hợp và cấu hình vòng đời tiến trình riêng. Bộ tự tải lại khi đổi mã chỉ nên dùng trong phát triển.

Với tác vụ nền, một môi trường gồm nhiều tiến trình có thể độc lập nhưng phải thống nhất hợp đồng:

```text
API production    -> queue production -> worker production
CLI production    -> database production, với quyền được cấp riêng
scheduler prod    -> phát công việc production theo lịch đã định
```

Những lỗi thường gặp:

- API staging phát vào queue production vì sao chép nhầm broker URL.
- Worker production mới đọc thông điệp cũ có cấu trúc chưa được hỗ trợ.
- Scheduler được khởi động ở mỗi replica, làm công việc chạy nhiều lần.
- Một bản clone môi trường tự gửi lại webhook hoặc chạy công việc đến hạn.

Biện pháp tương ứng:

- Dùng credential và queue riêng cho từng môi trường, không chỉ một biến nhãn.
- Thiết kế tương thích định dạng thông điệp trong giai đoạn hai phiên bản cùng tồn tại.
- Có cơ chế điều phối để lịch tác vụ không phát trùng ngoài ý muốn.
- Thiết kế thao tác lặp an toàn hoặc cơ chế chống xử lý trùng khi nghiệp vụ cần.
- Chặn tác động ra ngoài ở môi trường không phải production bằng cả cấu hình lẫn quyền hoặc chính sách mạng.

CLI quản trị cũng phải nạp cấu hình theo cùng quy tắc với API và worker. Với lệnh có tính phá hủy, nên hiển thị đích thực tế, hỗ trợ dry-run khi khả thi và có bước xác nhận phù hợp. Tuy nhiên, xác nhận bằng chữ không thay cho tài khoản bị giới hạn quyền.

## 10. Promotion: phát hành bản đã kiểm chứng

**Promotion** là đưa cùng một artifact đã đạt điều kiện từ một giai đoạn sang giai đoạn tiếp theo. Ví dụ:

```text
Commit đã duyệt
    -> kiểm tra tĩnh và unit test
    -> xây artifact
    -> kiểm thử artifact và các tích hợp cần thiết
    -> triển khai staging
    -> migration, smoke test, nghiệm thu
    -> duyệt phát hành
    -> triển khai chính artifact đó vào production
    -> smoke test an toàn và theo dõi
```

Nếu sau khi staging đạt yêu cầu lại xây production từ đầu với phụ thuộc không được chốt, artifact production có thể khác. Khi thay mã, runtime nền hoặc thư viện, cần tạo artifact mới và thực hiện lại các cổng kiểm tra thích hợp.

Thông tin tối thiểu nên truy vết được cho một lần phát hành:

| Thông tin | Ý nghĩa |
|---|---|
| Mã commit | Truy ngược nguồn thay đổi |
| Artifact/digest | Xác định chính xác nội dung được triển khai |
| Phiên bản hoặc dấu vết cấu hình không nhạy cảm | Biết cấu hình vận hành đã thay đổi khi nào |
| Phiên bản schema/migration | Biết trạng thái database tương ứng |
| Kết quả kiểm thử và phê duyệt | Biết vì sao bản đó đủ điều kiện phát hành |
| Thời điểm và người/hệ thống triển khai | Hỗ trợ điều tra, phối hợp và khôi phục |

Cấu hình cũng là thay đổi triển khai. Một artifact không đổi nhưng trỏ sang database khác, tăng retry hoặc bật tính năng mới vẫn có thể làm thay đổi hành vi đáng kể. Nên kiểm tra và ghi nhận cấu hình nhưng không ghi giá trị bí mật vào bản ghi phát hành.

Feature flag giúp kiểm soát việc bật tính năng, không thay thế môi trường. Một nhánh mã “chưa bật” vẫn có thể chạy lúc import, đăng ký lịch hoặc migration, nên phải xét đầy đủ các tác động.

## 11. Migration và khôi phục dữ liệu cần kế hoạch riêng

Rollback ứng dụng không đồng nghĩa với rollback database. Nếu migration đã xóa cột hoặc chuyển đổi dữ liệu không đảo ngược, chạy lại bản ứng dụng cũ có thể làm lỗi nặng hơn.

Với phát hành không dừng dịch vụ, một cách phổ biến là thay đổi theo nhiều bước tương thích:

1. **Mở rộng:** thêm cấu trúc mới mà phiên bản cũ vẫn chạy được, chẳng hạn cột có thể rỗng.
2. **Chuyển đổi:** triển khai mã tương thích, chuyển dữ liệu cũ theo kế hoạch và theo dõi tiến độ.
3. **Thu hẹp:** chỉ loại bỏ cấu trúc cũ khi không còn tiến trình cần nó và cửa sổ quay lại đã được xử lý.

Không phải migration nào cũng phù hợp với cách này. Cần đánh giá riêng khóa bảng, thời gian chạy, dung lượng, chỉ mục và hành vi của hệ quản trị database.

Nên có một bước triển khai chịu trách nhiệm migration thay vì để mọi replica tự chạy cùng lúc. Tài khoản ứng dụng phục vụ yêu cầu không nhất thiết có quyền thay schema; có thể cấp quyền đó cho tác vụ migration riêng.

Trước thay đổi rủi ro cao:

- Có backup phù hợp và đã kiểm tra khả năng phục hồi.
- Xác định khoảng dữ liệu có thể mất và thời gian khôi phục chấp nhận được.
- Biết điều kiện nào sẽ dừng phát hành.
- Xác định có thể quay lại bản mã trước hay phải sửa tiến về phía trước.
- Diễn tập với quy mô dữ liệu đủ gần để ước lượng chi phí vận hành.

Việc thấy dòng “backup thành công” không chứng minh dữ liệu chắc chắn khôi phục được. Khôi phục cần được kiểm tra trong một môi trường riêng, không ghi đè production chỉ để thử.

## 12. Bảo vệ dữ liệu, bí mật và đường truy cập

### Không mang dữ liệu thật đi khắp nơi

Bản sao database production có thể chứa email, số điện thoại, địa chỉ, token và dữ liệu nghiệp vụ nhạy cảm. Chỉ đổi tên database thành `staging` không giảm độ nhạy cảm của dữ liệu.

Ưu tiên dữ liệu tổng hợp. Nếu thật sự cần bản sao, phải có quyền sử dụng phù hợp, quy trình lọc hoặc khử nhận dạng, giới hạn truy cập và thời hạn lưu giữ. Xóa tên nhưng giữ email, địa chỉ hoặc các trường có thể liên kết lại vẫn có thể làm lộ danh tính.

Khi phục hồi dữ liệu sang staging, cần ngăn các tác động tự chạy: email chờ gửi, lịch thanh toán, webhook retry, công việc nền và token tích hợp cũ. Kiểm soát này cần được áp dụng trước khi cho ứng dụng và worker hoạt động trên bản phục hồi.

### Bí mật riêng và quyền tối thiểu

- Mỗi môi trường có bộ bí mật và danh tính dịch vụ riêng.
- Người và tiến trình chỉ nhận quyền cần cho nhiệm vụ của mình.
- Development và test không được tự nhận credential production.
- Job CI chạy mã không tin cậy, chẳng hạn thay đổi từ nguồn bên ngoài, không được nhận bí mật production.
- Bí mật được cấp lúc chạy bằng cơ chế của nền tảng; không đóng vào wheel, image, README hoặc fixture.
- Không in toàn bộ biến môi trường, connection string hay cấu hình ra log khi gặp lỗi.

Biến môi trường là một phương tiện truyền cấu hình, không phải kho bí mật hoàn chỉnh. Giá trị có thể lộ qua quyền xem tiến trình, bản dump, log hoặc công cụ quản trị tùy hệ thống. Quyền truy cập nền tảng, cơ chế cấp bí mật và quy trình luân chuyển vẫn cần được thiết kế.

Nếu khóa bị lộ, xóa nó khỏi tệp hoặc lịch sử làm việc chưa đủ. Cần thu hồi hoặc luân chuyển khóa và kiểm tra nơi nó đã được sử dụng.

## 13. Quan sát và nhận diện đúng môi trường

Một log vận hành hữu ích nên giúp trả lời: lỗi xảy ra ở môi trường nào, dịch vụ nào, bản phát hành nào và yêu cầu/công việc nào?

Ví dụ bản ghi không chứa bí mật:

```json
{
  "level": "INFO",
  "environment": "staging",
  "service": "orders-worker",
  "release_id": "release-2025-01",
  "event": "email_job_completed",
  "job_id": "synthetic-job-001"
}
```

Mã bản phát hành trong ví dụ là nhãn minh họa, không phải lịch phát hành bắt buộc. Không đưa khóa ký, DSN có mật khẩu hay toàn bộ nội dung đơn hàng vào log chỉ để nhận diện môi trường.

Nên tách tuyến cảnh báo để lỗi kiểm thử không gọi nhầm người trực production, đồng thời giữ các cảnh báo quan trọng của staging đủ dễ thấy để phát hiện lỗi phát hành. Nếu dùng chung hệ thống thu thập log, cần phân quyền theo mức nhạy cảm thay vì chỉ dựa vào nhãn tìm kiếm.

Health check cũng có phạm vi riêng:

- **Liveness:** tiến trình có còn sống và cần khởi động lại hay không.
- **Readiness:** tiến trình đã sẵn sàng nhận việc theo yêu cầu hệ thống hay chưa.
- **Smoke test:** luồng chức năng tối thiểu có hoạt động sau triển khai hay không.

Không biến mọi health check thành thao tác ghi đơn hoặc gửi email thật. Smoke test trên production phải dùng dữ liệu/tài khoản được kiểm soát, giới hạn tác động và có cách nhận diện, dọn dẹp phù hợp.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao dễ gây lỗi | Hướng sửa |
|---|---|---|
| Chỉ tạo `.venv-dev` và `.venv-prod` | Các tiến trình vẫn có thể dùng chung dữ liệu và khóa | Tách cả tài nguyên, credential và quyền mạng |
| Thiếu `APP_ENV` thì mặc định production hoặc development | Cấu hình thiếu bị che giấu; hành vi thực tế khác dự kiến | Bắt buộc khai báo và kiểm tra lúc khởi động |
| Dùng `DEBUG=False` nhưng đọc qua `bool(string)` | Chuỗi không rỗng được coi là đúng | Parse giá trị boolean theo danh sách hợp lệ |
| Dùng chung signing key cho staging và production | Token từ một môi trường có thể dùng ở môi trường kia | Khóa độc lập, cấu hình phạm vi token/cookie phù hợp |
| Dùng SQLite cho mọi phép kiểm thử dù production dùng PostgreSQL | Bỏ sót khác biệt dữ liệu, SQL và đồng thời | Thêm integration test với hệ quản trị thực tế |
| Chỉnh tay staging rồi ghi nhớ để chỉnh production | Dễ bỏ sót và khó truy vết | Cấu hình có khai báo, kiểm tra và kiểm soát thay đổi |
| Dùng email sandbox nhưng giữ webhook thật | Vẫn tạo tác động bên ngoài qua đường khác | Kiểm kê mọi tích hợp và chặn đường ra không được phép |
| Kiểm thử phá hủy dựa duy nhất vào tên môi trường | Tên đúng nhưng credential có thể trỏ sai | Giới hạn quyền và đích ở nhiều lớp |
| Staging đạt rồi cài lại phụ thuộc mới cho production | Bản được phát hành khác bản được kiểm tra | Promotion cùng artifact với runtime được chốt |
| Có nút rollback nhưng không xét schema | Bản cũ không đọc được dữ liệu mới | Kế hoạch tương thích, migration và phục hồi riêng |

## Bài thực hành

### Bài 1. Gán đúng môi trường và dữ liệu

Đầu vào gồm bốn công việc độc lập: A sửa lệnh CLI với debugger; B CI chạy kiểm thử xóa rồi tạo lại schema; C QA nghiệm thu migration của artifact ứng viên; D phục vụ đơn hàng thật. Hiện cả bốn dùng một tài khoản database và một SMTP server production.

Đầu ra: bảng bốn dòng gồm công việc, `APP_ENV`, loại dữ liệu, đích database và đích email phù hợp. Chỉ ra ít nhất một quyền phải thu hồi để việc gán nhãn môi trường có hiệu lực thực tế. Không cần triển khai hạ tầng.

### Bài 2. Kiểm tra nhánh biên của bộ nạp cấu hình

Dùng `base_values()` trong sản phẩm mẫu làm đầu vào cho từng ca độc lập, không cộng dồn thay đổi: A bỏ `APP_ENV`; B đổi `APP_DEBUG` thành `yes`; C đặt `APP_ENV=staging`, debug tắt, URL `postgresql://user:unused@db.example.invalid/orders` và khóa `x` lặp 48 ký tự; D giống C nhưng khóa chỉ 8 ký tự. Không kết nối host minh họa.

Đầu ra: bảng dự đoán chấp nhận/từ chối và ràng buộc quyết định của từng ca; viết bốn kiểm thử pytest tương ứng. Với ca C, bổ sung một câu phân biệt “cấu hình qua kiểm tra” và “quyền truy cập database đã được xác minh”.

### Bài 3. Thiết kế kiểm thử song song có dọn dẹp an toàn

Hai lần CI `run_501` và `run_502` chạy đồng thời. Mỗi lần có API và worker riêng nhưng đang dùng chung database `orders_test`, queue `orders_test` và hộp thư hứng; mỗi lần đều xóa toàn bộ dữ liệu khi kết thúc. Luồng tạo đơn cần worker đọc bản ghi đã commit; hạn chờ kết quả là 10 giây. Có thể tạo database và queue tạm riêng nhưng một lần CI có thể bị hủy bất chợt.

Đầu ra: bảng tên database, queue và nhãn thư theo từng lần chạy; mô tả tạo dữ liệu, commit, phát việc, chờ kết quả và dọn dẹp. Nêu quyền của tài khoản dọn, tiêu chí timeout và cơ chế dọn tài nguyên bị bỏ lại để `run_501` không thể phá kết quả `run_502` hoặc production.

### Bài 4. Rà soát tổng hợp thiết kế phát hành

Nhóm phát triển `donhang` có cấu hình sau:

- Mỗi lập trình viên có venv riêng.
- CI chạy unit test với SQLite trong bộ nhớ.
- Staging và production dùng cùng PostgreSQL server, cùng database và cùng tài khoản ghi.
- Staging dùng khóa thanh toán sandbox nhưng giữ nguyên SMTP và webhook production.
- Sau khi nghiệm thu staging, production cài lại thư viện từ các ràng buộc phiên bản chưa chốt hoàn toàn.
- Mọi replica tự chạy migration khi khởi động.

Đầu ra cần nộp là bản rà soát gồm năm phần tương ứng:

1. Xác định các ranh giới chưa được tách. Với mỗi ranh giới, nêu ít nhất một sự cố có thể xảy ra.
2. Đề xuất mức tách tối thiểu để kiểm thử không thể sửa dữ liệu hoặc phát thông báo tới khách hàng thật.
3. Bổ sung các loại kiểm thử còn thiếu và chỉ rõ môi trường hoặc tài nguyên chúng cần.
4. Mô tả một luồng phát hành giúp production nhận đúng bản đã nghiệm thu.
5. Nêu hai điều cần chuẩn bị trước khi migration làm thay đổi cấu trúc dữ liệu thật.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Một phương án đạt yêu cầu:

| Công việc | `APP_ENV` | Dữ liệu | Database | Email |
|---|---|---|---|---|
| A sửa CLI | `development` | Tự tạo | Database dev riêng | Hộp thư hứng dev |
| B CI phá hủy schema | `test` | Fixture tạm | Database tạm của lần CI | Adapter giả hoặc hộp thư hứng test |
| C QA nghiệm thu | `staging` | Tổng hợp hoặc đã xử lý an toàn | Database staging riêng, cùng loại với production | Sandbox/hộp thư hứng staging |
| D đơn hàng thật | `production` | Dữ liệu thật được bảo vệ | Database production | Đích thật được cấp quyền |

Thu hồi credential production khỏi A, B, C và chặn các tài khoản đó truy cập đích production. Nhờ vậy, ngay cả khi người chạy nhập nhầm URL, quyền vẫn giới hạn được tác động; đổi `APP_ENV` đơn thuần không làm được điều này.

**Bài 2.** A bị từ chối vì thiếu môi trường bắt buộc; B bị từ chối vì boolean chỉ nhận `true`/`false`; C được chấp nhận về cú pháp và các ràng buộc mẫu; D bị từ chối vì khóa dưới 32 ký tự ở staging. Bốn kiểm thử có thể thêm vào `tests/test_settings.py`, dùng chung `base_values()`:

```python
def test_exercise_missing_app_env():
    values = base_values()
    values.pop("APP_ENV")
    with pytest.raises(ValueError, match="APP_ENV"):
        load_settings(values)


def test_exercise_invalid_debug():
    values = base_values()
    values["APP_DEBUG"] = "yes"
    with pytest.raises(ValueError, match="APP_DEBUG"):
        load_settings(values)


def test_exercise_staging_accepts_valid_shape():
    values = base_values()
    values.update({
        "APP_ENV": "staging",
        "DATABASE_URL": "postgresql://user:unused@db.example.invalid/orders",
        "APP_SIGNING_KEY": "x" * 48,
    })
    settings = load_settings(values)
    assert settings.environment is AppEnv.STAGING
    assert settings.debug is False


def test_exercise_staging_rejects_short_key():
    values = base_values()
    values.update({
        "APP_ENV": "staging",
        "DATABASE_URL": "postgresql://user:unused@db.example.invalid/orders",
        "APP_SIGNING_KEY": "x" * 8,
    })
    with pytest.raises(ValueError, match="APP_SIGNING_KEY"):
        load_settings(values)
```

Mỗi kiểm thử tạo mapping mới nên không thừa hưởng thay đổi của ca trước. Ca C không thử quyền hay danh tính database vì bộ nạp không mở kết nối; kiểm chứng việc cô lập thật cần lớp hạ tầng riêng. Nếu thêm cả bốn hàm này vào bốn hàm của sản phẩm mẫu, tệp kiểm thử sẽ có tám ca.

**Bài 3.** Một bảng cấp phát rõ ràng:

| Lần CI | Database | Queue | Nhãn thư tổng hợp |
|---|---|---|---|
| `run_501` | `orders_test_run_501` | `orders_test_run_501` | `run_501` |
| `run_502` | `orders_test_run_502` | `orders_test_run_502` | `run_502` |

Mỗi API/worker nhận credential chỉ cho tài nguyên của lần mình. Fixture ghi rồi commit đơn trước khi phát việc để worker ở kết nối khác đọc được; kiểm thử đợi trạng thái cuối và thư mang đúng nhãn, tối đa 10 giây. Hết hạn là thất bại có chẩn đoán đã lọc bí mật, không đợi vô hạn. Cleanup chỉ nhận danh sách tài nguyên đã cấp cho chính lần chạy và tài khoản bị giới hạn quyền trên các đích đó. Nhãn thư giúp lọc nhưng không cô lập quyền: nếu hộp thư không hỗ trợ giới hạn xóa theo lần chạy, không cấp quyền xóa toàn hộp thư cho job; dùng hộp thư riêng hoặc bộ dọn tập trung. Gắn chủ sở hữu và thời hạn cho tài nguyên tạm, có bộ dọn lại khi job bị hủy; bộ dọn tập trung chỉ được quản lý vùng tài nguyên test. Cách này vừa tránh xóa chéo vừa không cấp quyền production cho tiện dọn.

**Bài 4.** Năm phần rà soát tương ứng với yêu cầu:

- Venv chỉ tách gói Python. Database, tài khoản ghi, SMTP và webhook vẫn tạo đường tác động trực tiếp đến production.
- Tách database và credential, hạn chế quyền truy cập; SMTP chuyển sang hộp thư hứng; webhook dùng đích kiểm thử hoặc adapter giả. Khi cần, dùng chính sách mạng để không thể gọi đích thật.
- Bổ sung integration test với PostgreSQL, kiểm thử migration, kiểm thử queue/worker và luồng tạo đơn đến kết quả cuối. Mỗi lần chạy cần dữ liệu và phạm vi dọn riêng.
- Chốt phụ thuộc, xây artifact, kiểm tra artifact, triển khai staging rồi promotion chính artifact đã đạt yêu cầu sang production.
- Migration cần có chủ thể chạy rõ ràng, kế hoạch tương thích giữa các phiên bản, backup/khôi phục đã được kiểm tra và tiêu chí dừng hoặc khắc phục.

</details>

Không nhất thiết tách mọi thành phần thành máy chủ vật lý riêng. Mức tách phụ thuộc vào rủi ro, khả năng cưỡng chế quyền và giới hạn hạ tầng. Điều không được đánh đổi âm thầm là quyền tác động lên dữ liệu thật.

## Câu hỏi tự kiểm tra

1. Vì sao `venv` không phải sandbox an ninh dù mỗi môi trường có bộ gói riêng?
2. Staging chỉ được đọc bản sao dữ liệu production thì đã đủ an toàn để cấp cho mọi lập trình viên chưa? Vì sao?
3. Vì sao khóa ký dùng chung có thể làm mất ranh giới giữa staging và production ngay cả khi database đã tách?
4. Artifact không đổi nhưng sửa cấu hình retry hoặc bật feature flag có cần được xem như thay đổi triển khai không?
5. Vì sao khởi động lại bản mã cũ không phải lúc nào cũng khôi phục được dịch vụ sau migration?
6. Readiness thành công có chứng minh luồng tạo đơn đến email đã chạy đúng không? Cần thêm bằng chứng gì?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Venv tách vị trí cài gói, không thu hồi quyền tệp hay quyền mạng của tài khoản chạy. Chương trình vẫn có thể tác động production nếu được cấp credential và đường truy cập tương ứng.
2. Chưa đủ: quyền chỉ đọc giảm nguy cơ sửa dữ liệu nhưng không loại bỏ nguy cơ lộ email, token hoặc thông tin nghiệp vụ. Cần dữ liệu tổng hợp hoặc xử lý an toàn, phân quyền theo nhu cầu và thời hạn lưu giữ rõ ràng.
3. Nếu bên xác minh chấp nhận cùng khóa và phạm vi token/cookie không tách đúng, token được tạo ở một môi trường có thể được chấp nhận ở môi trường kia. Tách khóa cùng phạm vi xác minh phù hợp bảo vệ lớp xác thực, độc lập với tách database.
4. Có, vì hành vi thực tế có thể đổi mà không thay mã: retry tăng tải hoặc cờ bật nhánh chức năng mới. Cần kiểm tra, duyệt và truy vết phiên bản cấu hình không nhạy cảm để chẩn đoán và khôi phục được.
5. Schema hoặc dữ liệu đã bị thay đổi theo cách bản cũ không hỗ trợ, nhất là khi cột bị xóa hay dữ liệu bị chuyển đổi không đảo ngược. Phải có kế hoạch tương thích, phục hồi đã diễn tập hoặc sửa tiến, thay vì chỉ một nút rollback mã.
6. Không: readiness chỉ xác nhận điều kiện sẵn sàng mà hệ thống đã định nghĩa. Cần kiểm thử đầu-cuối với đơn tổng hợp, trạng thái cuối của worker, email trong hộp thư hứng và thời gian chờ hữu hạn để chứng minh cả chuỗi xử lý.

</details>

## Checklist trước khi xuất bản

- [ ] Bốn giá trị `APP_ENV` được thống nhất; thiếu hoặc sai giá trị làm tiến trình dừng trước khi khởi tạo dịch vụ.
- [ ] API, CLI và worker dùng cùng hợp đồng cấu hình; staging/production từ chối debug và giá trị bắt buộc không hợp lệ.
- [ ] Danh sách database, queue, bucket và tài khoản của từng môi trường đã được lập; phép thử quyền staging truy cập production bị từ chối trong quy trình được kiểm soát.
- [ ] Email, SMS, thanh toán và webhook ngoài production đều dùng đích thử; đường ra tới đích thật bị giới hạn theo quyền hoặc mạng.
- [ ] Các bộ khóa tách riêng; không có bí mật trong kho mã, fixture, artifact hoặc log; khóa từng bị lộ đã được thu hồi/luân chuyển.
- [ ] Mỗi lần kiểm thử song song có tài nguyên và phạm vi dọn riêng; có timeout và cơ chế xử lý tài nguyên bị bỏ lại khi CI bị hủy.
- [ ] Integration test chạy với hệ quản trị database thật cần hỗ trợ; kiểm thử đầu-cuối xác nhận kết quả worker chứ không chỉ phản hồi API.
- [ ] Staging chạy đúng artifact và runtime mục tiêu; các khác biệt về replica, dữ liệu và tài nguyên so với production được ghi rõ.
- [ ] Promotion dùng chính artifact đã nghiệm thu với mã nhận dạng bất biến; không xây lại tùy ý hoặc chỉ đối chiếu tag `latest`.
- [ ] Có một chủ thể chạy migration, kiểm tra tương thích phiên bản và tiêu chí dừng; kế hoạch khôi phục đã được thử ở môi trường riêng.
- [ ] Log/cảnh báo ghi đúng môi trường và mã phát hành, không ghi DSN hay khóa; smoke test chỉ dùng dữ liệu và tài khoản được kiểm soát.
- [ ] Job CI xử lý mã không tin cậy không nhận bí mật production; mọi thay đổi cấu hình cũng có dấu vết rà soát như thay đổi triển khai.

## Kết luận

Tách development, test, staging và production là tách **mục đích chạy, phụ thuộc, cấu hình, dữ liệu, tài nguyên, quyền truy cập và tác động bên ngoài**. Venv là một phần nhỏ trong thiết kế đó.

Một nền tảng tốt cho ứng dụng Python gồm: cấu hình được kiểm tra khi khởi động; bí mật và tài nguyên riêng; kiểm thử sạch và lặp lại được; staging đủ gần production ở các điểm quan trọng; cùng artifact được đưa qua các cổng kiểm tra; và kế hoạch migration, quan sát, khôi phục rõ ràng. Nhờ vậy, nhóm có thể phát triển nhanh mà không biến mỗi lần chạy thử thành một lần đánh cược với production.

## Tài liệu tham khảo

- [Python: venv](https://docs.python.org/3/library/venv.html): Tra cứu phạm vi cô lập của virtual environment, cấu trúc interpreter và các giới hạn khi di chuyển môi trường.
- [The Twelve-Factor App: Config](https://12factor.net/config): Tra cứu nguyên tắc tách cấu hình theo lần triển khai khỏi mã nguồn và tránh nhóm cấu hình cứng dễ bị lệch.
- [The Twelve-Factor App: Dev/prod parity](https://12factor.net/dev-prod-parity): Tra cứu cách giảm khác biệt giữa môi trường phát triển và production, đặc biệt với các dịch vụ phụ trợ.
- [pytest: How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html): Tra cứu thiết lập, phạm vi và dọn dẹp fixture để xây dựng các lần kiểm thử có trạng thái được kiểm soát.
