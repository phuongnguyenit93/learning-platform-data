# Thay đổi cấu hình, cờ tính năng và hành vi khi thiếu giá trị bắt buộc

> **Trọng tâm bài học:** Thiết kế hợp đồng cấu hình, phát hành hành vi mới bằng cờ tính năng và xác định phản ứng khi thiếu giá trị hoặc nạp lại thất bại. **Nguyên tắc cốt lõi:** Kiểm tra toàn bộ bản ứng viên trước khi áp dụng, để mỗi thao tác dùng một ảnh chụp nhất quán và chỉ quay về nhánh đã được kiểm chứng là an toàn.

## Mục tiêu học tập

- Xác định giá trị bắt buộc, tùy chọn và bắt buộc có điều kiện.
- Chọn thay đổi cần khởi động lại hoặc có thể nạp lại khi đang chạy.
- Kiểm tra toàn bộ bộ cấu hình trước khi đưa nó vào sử dụng.
- Phát hành tính năng theo nhóm ổn định và giữ lối quay về luồng cũ.
- Quyết định rõ hành vi khi thiếu giá trị, nạp lại thất bại hoặc nguồn cờ không truy cập được.

Một ứng dụng Python có thể chạy đúng mã nguồn nhưng vẫn phục vụ sai hành vi: bật nhầm luồng xuất báo cáo, dùng địa chỉ cơ sở dữ liệu cũ hoặc âm thầm lấy giá trị mặc định khi thiếu cấu hình bắt buộc. Vì vậy, cấu hình không chỉ là thao tác đọc biến môi trường. Nó là một hợp đồng đầu vào, có thời điểm áp dụng, quy tắc kiểm tra và cách xử lý khi không thể tạo được trạng thái hợp lệ.

Bài học này dùng tình huống một dịch vụ Python có luồng xuất báo cáo `v1` đang hoạt động và luồng `v2` cần phát hành dần. Các nguyên tắc cũng áp dụng cho công cụ dòng lệnh, tiến trình tác vụ nền, ứng dụng WSGI và ASGI.

## 1. Phân biệt thay đổi giá trị với thay đổi hành vi

Có bốn khái niệm cần tách riêng:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Giá trị cấu hình | Ứng dụng cần thông số nào để hoạt động? | Địa chỉ cơ sở dữ liệu, thời gian chờ |
| Cấu hình bắt buộc | Thiếu giá trị nào thì không thể hoạt động đúng? | `DATABASE_URL` của dịch vụ cần lưu dữ liệu |
| Cờ tính năng | Luồng hành vi nào được phép chạy? | Có cho phép xuất báo cáo bằng `v2` không? |
| Phiên bản cấu hình | Một tiến trình đang sử dụng bộ giá trị nào? | `CONFIG_REVISION=cfg-042` |

Cờ tính năng thường là một phần của cấu hình, nhưng có vòng đời riêng: tạo cờ, phát hành dần, chọn trạng thái cuối rồi xóa cờ cùng nhánh mã không còn cần thiết. Một cờ tồn tại vĩnh viễn có thể làm số tổ hợp cần kiểm thử tăng lên mà không còn đem lại lợi ích phát hành.

Không dùng cờ tính năng thay cho phân quyền. Việc người dùng được chọn vào nhóm thử nghiệm không chứng minh rằng họ có quyền đọc báo cáo. Luồng mới vẫn phải thực hiện xác thực, kiểm tra quyền và giới hạn dữ liệu giống luồng cũ.

## 2. Viết hợp đồng cấu hình trước khi viết bộ nạp

### 2.1. Bắt buộc, tùy chọn và bắt buộc có điều kiện

Giả sử dịch vụ xuất báo cáo có hợp đồng sau:

| Khóa | Quy tắc | Khi thiếu hoặc không hợp lệ |
|---|---|---|
| `APP_ENV` | Bắt buộc; chỉ nhận `development`, `test`, `production` | Không khởi động |
| `DATABASE_URL` | Bắt buộc, không được rỗng | Không khởi động |
| `CONFIG_REVISION` | Bắt buộc, định danh bộ cấu hình | Không khởi động hoặc từ chối nạp lại |
| `EXPORT_V2_ENABLED` | Boolean; mặc định `false` khi không có khóa | Từ chối giá trị ngoài tập `true`/`false` |
| `EXPORT_V2_PERCENT` | Số nguyên từ 0 đến 100; mặc định 0 | Từ chối giá trị rỗng, sai kiểu hoặc ngoài khoảng |
| `EXPORT_V2_KILL` | Boolean; mặc định `false` | Khi `true`, không chọn thêm yêu cầu mới vào `v2` |
| `EXPORT_V2_TEMPLATE_ID` | Bắt buộc khi cờ được bật và phần trăm lớn hơn 0 | Không chấp nhận bộ cấu hình đó |

Trong ví dụ, công tắc dừng khẩn cấp không miễn kiểm tra mẫu báo cáo: nếu `EXPORT_V2_ENABLED=true` và phần trăm lớn hơn 0, mẫu vẫn phải tồn tại trong cấu hình ngay cả khi `EXPORT_V2_KILL=true`. Đây là lựa chọn có chủ đích để sau này bỏ công tắc dừng không làm lộ một cấu hình tiềm ẩn bị thiếu.

Bộ nạp chỉ kiểm tra được những gì nó biết. Kiểm tra chuỗi `DATABASE_URL` không rỗng chưa chứng minh kết nối được cơ sở dữ liệu; kiểm tra có mã mẫu chưa chứng minh mẫu đã được phát hành. Kiểm tra kết nối, quyền truy cập và tài nguyên phụ thuộc là bước tiếp theo trong quá trình chuẩn bị ứng dụng hoặc phát hành tính năng.

### 2.2. Không có khóa khác với có khóa nhưng rỗng

Ba đầu vào sau không đồng nghĩa:

```text
# Không có EXPORT_V2_PERCENT: dùng mặc định đã công bố là 0.

EXPORT_V2_PERCENT=
# Có khóa nhưng giá trị rỗng: lỗi cấu hình.

EXPORT_V2_PERCENT=0
# Có giá trị hợp lệ: không đưa yêu cầu nào vào v2.
```

Nếu áp dụng `value = raw.get("KEY") or default`, chuỗi rỗng có thể bị đổi thành mặc định, che giấu lỗi triển khai. Quy tắc nên là:

1. Không có khóa: dùng mặc định chỉ khi hợp đồng cho phép.
2. Có khóa nhưng rỗng: xử lý theo hợp đồng của chính khóa đó.
3. Có giá trị nhưng sai kiểu hoặc ngoài miền: báo lỗi, không tự sửa thành giá trị có vẻ hợp lý.

Riêng mã mẫu tùy chọn trong ví dụ, chuỗi rỗng hoặc chỉ có khoảng trắng được chuẩn hóa thành `None`; nếu điều kiện bắt buộc có hiệu lực thì `None` sẽ gây lỗi. Không áp dụng quy tắc chuẩn hóa này một cách máy móc cho mọi loại bí mật hoặc nội dung văn bản.

### 2.3. Giá trị mặc định cũng là một quyết định sản phẩm

Mặc định `false` cho một tính năng mới có thể giữ nguyên hành vi cũ. Nhưng không có một quy tắc chung rằng mọi cờ đều nên mặc định `false`:

- Cờ `ENABLE_PERMISSION_CHECK` mặc định `false` có thể bỏ qua kiểm tra quyền.
- Cờ `DISABLE_EXPORT` mặc định `false` có thể cho phép tiếp tục xuất báo cáo.
- Cờ `ALLOW_NEW_CHECKOUT` mặc định `false` có thể chặn hoạt động kinh doanh.

Tên cờ và nhánh mặc định phải được đọc cùng nhau. Với tính năng ảnh hưởng đến quyền truy cập, dữ liệu hoặc tiền, cần quyết định rõ trạng thái an toàn của nghiệp vụ thay vì suy ra từ tên kiểu boolean. Trong ví dụ báo cáo, nhánh `v1` được giả định vẫn hợp lệ và an toàn để làm đường dự phòng.

## 3. Chọn thời điểm áp dụng cấu hình

### 3.1. Cấu hình khởi động và cấu hình động

Không phải giá trị nào cũng có thể đổi bằng cách thay một trường trong đối tượng Python.

| Loại thay đổi | Cách áp dụng thường phù hợp | Lý do |
|---|---|---|
| Địa chỉ cơ sở dữ liệu | Tạo tài nguyên mới và khởi động lại theo đợt | Connection pool cũ không tự chuyển sang địa chỉ mới |
| Cổng lắng nghe, số worker | Cấu hình lại máy chủ hoặc khởi động lại | Thuộc vòng đời tiến trình hoặc máy chủ |
| Khóa ký phiên | Quy trình luân chuyển khóa có giai đoạn chuyển tiếp | Phiên đã phát hành có thể vẫn cần khóa cũ để xác minh |
| Phần trăm thử nghiệm `v2` | Có thể nạp lại theo phiên bản | Không nhất thiết phải tái tạo tài nguyên nền |
| Công tắc dừng `v2` | Cập nhật động nếu hệ thống hỗ trợ | Cần giảm thời gian ngừng chọn luồng lỗi |

Sửa tệp `.env`, ConfigMap hoặc biến môi trường ở bảng điều khiển triển khai không đồng nghĩa tiến trình Python đã nhận thay đổi. Một tiến trình không tự nhận lại môi trường của tiến trình cha sau khi đã chạy. Việc gán vào `os.environ` trong chính tiến trình cũng không tự cập nhật các đối tượng cấu hình hay client đã được tạo trước đó.

Phải có cơ chế rõ ràng: tạo tiến trình mới, đọc lại tệp, nhận sự kiện hoặc thăm dò dịch vụ cấu hình. Tín hiệu tải lại cũng chỉ là lời yêu cầu; ứng dụng cần tự triển khai việc đọc, kiểm tra và áp dụng.

### 3.2. Áp dụng toàn bộ ảnh chụp cấu hình

Không cập nhật từng trường trực tiếp lên đối tượng đang phục vụ yêu cầu:

```text
Cách nguy hiểm:
  đổi enabled → yêu cầu đọc cấu hình → đổi percent → đổi template_id

Cách nên dùng:
  đọc một bản ứng viên đầy đủ
      → kiểm tra kiểu, miền và quan hệ giữa các trường
      → thay toàn bộ ảnh chụp đang dùng
```

Ảnh chụp cấu hình là một đối tượng bất biến đại diện cho một bộ giá trị nhất quán. Mỗi yêu cầu lấy một ảnh chụp ở đầu luồng và dùng ảnh chụp đó đến hết thao tác. Một yêu cầu đã chọn `v2` không nên đọc lại mã mẫu từ phiên bản cấu hình khác giữa chừng.

```mermaid
flowchart TD
    A["Đọc bản ứng viên đầy đủ từ nguồn có phiên bản"] --> B{"Hợp đồng dữ liệu hợp lệ?"}
    B -->|Không| C["Từ chối bản ứng viên và ghi lỗi đã lọc"]
    C --> D["Giữ ảnh chụp hợp lệ đang dùng"]
    B -->|Có| E{"Revision kỳ vọng còn đúng và thay đổi được nạp nóng?"}
    E -->|Không| C
    E -->|Có| F["Thay toàn bộ ảnh chụp trong khóa"]
    F --> G["Thao tác mới lấy một ảnh chụp"]
    D --> G
    G --> H{"Cờ cho phép, không dừng và tài khoản thuộc nhóm?"}
    H -->|Có| I["Dùng v2 và mã mẫu từ cùng ảnh chụp"]
    H -->|Không| J["Dùng v1 và giữ kiểm tra quyền"]
```

Sơ đồ mô tả **nạp lại** khi đã có ảnh chụp hợp lệ. Lúc khởi động chưa có bản cũ để giữ; nếu hợp đồng thất bại, tiến trình phải dừng trước khi nhận công việc.

Điều này đảm bảo tính nhất quán trong phạm vi một tiến trình và một thao tác, không tạo ra giao dịch phân tán giữa tất cả worker. Với nhiều tiến trình WSGI, nhiều bản sao ASGI hoặc nhiều worker tác vụ nền, mỗi tiến trình có trạng thái bộ nhớ riêng. Cần theo dõi phiên bản ở từng nơi và chấp nhận một khoảng chuyển tiếp hoặc dùng cơ chế đồng bộ thích hợp.

## 4. Sản phẩm mẫu: kiểm tra trước, thay thế sau

Ví dụ dưới đây dùng thư viện chuẩn. Có thể đặt mã vào `config_model.py` trong một dự án thử nghiệm. Nó không tạo kết nối cơ sở dữ liệu và không gọi dịch vụ bên ngoài.

Các điểm thiết kế chính:

- `Settings` bất biến; không có `dict` lồng bên trong để bị sửa ngoài ý muốn.
- Bộ nạp nhận một bộ giá trị hoàn chỉnh, không tự ghép bản vá với cấu hình cũ.
- Boolean chỉ chấp nhận `true` và `false`, không dùng độ đúng/sai của chuỗi.
- Nạp lại không được đổi môi trường hoặc địa chỉ cơ sở dữ liệu.
- So sánh phiên bản hiện tại trước khi thay thế để tránh một lần cập nhật cũ ghi đè lần mới.
- Thông báo lỗi chỉ nêu tên khóa hoặc quy tắc, không đưa giá trị nhạy cảm vào lỗi.

```python
from dataclasses import dataclass
from hashlib import sha256
from threading import Lock
from typing import Mapping, Optional


class ConfigError(ValueError):
    """Bộ cấu hình không đáp ứng hợp đồng."""


@dataclass(frozen=True)
class Settings:
    revision: str
    app_env: str
    database_url: str
    export_v2_enabled: bool
    export_v2_percent: int
    export_v2_kill: bool
    export_v2_template_id: Optional[str]


def required_text(raw: Mapping[str, str], key: str) -> str:
    value = raw.get(key)
    if value is None or not value.strip():
        raise ConfigError(f"Thiếu giá trị bắt buộc: {key}")
    return value.strip()


def read_bool(
    raw: Mapping[str, str], key: str, default: bool
) -> bool:
    if key not in raw:
        return default
    value = raw[key].strip().lower()
    if value not in {"true", "false"}:
        raise ConfigError(f"{key} phải là true hoặc false")
    return value == "true"


def read_percent(raw: Mapping[str, str], key: str) -> int:
    value = raw[key].strip() if key in raw else "0"
    if not value or not value.isascii() or not value.isdigit():
        raise ConfigError(f"{key} phải là số nguyên từ 0 đến 100")
    # Giới hạn độ dài trước int(), tránh đầu vào số dài bất thường.
    if len(value) > 3:
        raise ConfigError(f"{key} phải là số nguyên từ 0 đến 100")
    result = int(value)
    if not 0 <= result <= 100:
        raise ConfigError(f"{key} phải nằm trong khoảng 0..100")
    return result


def load_settings(raw: Mapping[str, str]) -> Settings:
    revision = required_text(raw, "CONFIG_REVISION")
    app_env = required_text(raw, "APP_ENV")
    if app_env not in {"development", "test", "production"}:
        raise ConfigError("APP_ENV không thuộc tập giá trị cho phép")

    database_url = required_text(raw, "DATABASE_URL")
    enabled = read_bool(raw, "EXPORT_V2_ENABLED", False)
    percent = read_percent(raw, "EXPORT_V2_PERCENT")
    kill = read_bool(raw, "EXPORT_V2_KILL", False)
    template_id = raw.get("EXPORT_V2_TEMPLATE_ID", "").strip() or None

    if enabled and percent > 0 and template_id is None:
        raise ConfigError(
            "EXPORT_V2_TEMPLATE_ID bắt buộc khi bật v2 với phần trăm > 0"
        )

    return Settings(
        revision=revision,
        app_env=app_env,
        database_url=database_url,
        export_v2_enabled=enabled,
        export_v2_percent=percent,
        export_v2_kill=kill,
        export_v2_template_id=template_id,
    )


class SettingsStore:
    def __init__(self, initial: Settings) -> None:
        self._current = initial
        self._lock = Lock()

    def snapshot(self) -> Settings:
        with self._lock:
            return self._current

    def reload(
        self, raw: Mapping[str, str], expected_revision: str
    ) -> Settings:
        # Chưa thay trạng thái đang dùng nếu bước này thất bại.
        candidate = load_settings(dict(raw))
        with self._lock:
            current = self._current
            if current.revision != expected_revision:
                raise ConfigError("Phiên bản đang dùng đã thay đổi; cần đọc lại")
            if candidate == current:
                return current
            if candidate.revision == current.revision:
                raise ConfigError("Thay giá trị phải cấp CONFIG_REVISION mới")
            if (
                candidate.app_env != current.app_env
                or candidate.database_url != current.database_url
            ):
                raise ConfigError(
                    "Đổi APP_ENV hoặc DATABASE_URL cần khởi động lại"
                )
            self._current = candidate
            return candidate


def use_export_v2(settings: Settings, account_key: str) -> bool:
    if settings.export_v2_kill:
        return False
    if not settings.export_v2_enabled:
        return False
    if settings.export_v2_percent == 0 or not account_key:
        return False

    # account_key là định danh tài khoản đã được chuẩn hóa ở tầng nghiệp vụ.
    # Giữ nguyên tiền tố để thành viên nhóm không đổi qua các lần triển khai.
    digest = sha256(f"export-v2:v1:{account_key}".encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:8], "big") % 100
    return bucket < settings.export_v2_percent


def choose_export_path(store: SettingsStore, account_key: str) -> str:
    settings = store.snapshot()
    if use_export_v2(settings, account_key):
        # Luồng tạo báo cáo phải dùng template_id từ chính settings này.
        return f"v2:{settings.export_v2_template_id}"
    return "v1"
```

Không viết `bool(os.getenv("EXPORT_V2_ENABLED"))`: trong Python, `bool("false")` là `True` vì đây là chuỗi không rỗng. Cũng không viết `int(value or 0)` nếu muốn phát hiện giá trị rỗng thay vì âm thầm biến nó thành 0.

Ở điểm khởi động, có thể truyền `dict(os.environ)` vào `load_settings()`, bắt `ConfigError`, ghi lỗi đã lọc và kết thúc với mã thoát khác 0. Đối với CLI, không thực hiện công việc có tác dụng phụ trước khi cấu hình được kiểm tra. Đối với máy chủ, hoàn tất kiểm tra trước khi đánh dấu sẵn sàng nhận lưu lượng. Bộ nạp đọc các khóa thuộc hợp đồng, không coi tất cả biến môi trường khác của hệ điều hành là khóa cấu hình sai.

Bộ nạp này dừng ở lỗi đầu tiên. Một hệ thống lớn có thể thu thập nhiều lỗi để người vận hành sửa trong một lần, nhưng vẫn phải tránh đưa bí mật vào danh sách lỗi.

### 4.1. Khởi tạo và nạp lại bằng bộ giá trị hoàn chỉnh

Kịch bản đầu-cuối: dịch vụ thử nghiệm bắt đầu với `cfg-041` dùng `v1`, mở thử nghiệm 10% ở `cfg-042`, từ chối một bản thiếu mẫu, sau đó kiểm chứng biên 100% và bật công tắc dừng. Lưu phần dưới thành `demo_config.py` cạnh `config_model.py`; chạy `python demo_config.py` sẽ chỉ kiểm tra và chọn luồng, không tạo báo cáo hay kết nối cơ sở dữ liệu.

```python
from config_model import (
    ConfigError,
    SettingsStore,
    choose_export_path,
    load_settings,
)

initial_values = {
    "CONFIG_REVISION": "cfg-041",
    "APP_ENV": "test",
    "DATABASE_URL": "sqlite:///example.db",
    "EXPORT_V2_ENABLED": "false",
    "EXPORT_V2_PERCENT": "0",
}
store = SettingsStore(load_settings(initial_values))
print("Khởi động:", choose_export_path(store, "account-17"))

next_values = {
    **initial_values,
    "CONFIG_REVISION": "cfg-042",
    "EXPORT_V2_ENABLED": "true",
    "EXPORT_V2_PERCENT": "10",
    "EXPORT_V2_TEMPLATE_ID": "report-template-v2",
}
store.reload(next_values, expected_revision="cfg-041")
print("Rollout:", store.snapshot().revision,
      store.snapshot().export_v2_percent)

invalid_values = {
    **next_values,
    "CONFIG_REVISION": "cfg-invalid",
}
invalid_values.pop("EXPORT_V2_TEMPLATE_ID")
try:
    store.reload(invalid_values, expected_revision="cfg-042")
except ConfigError:
    print("Từ chối thiếu mẫu; giữ:", store.snapshot().revision)
else:
    raise AssertionError("Bản thiếu mẫu không được phép áp dụng")

full_values = {
    **next_values,
    "CONFIG_REVISION": "cfg-043",
    "EXPORT_V2_PERCENT": "100",
}
store.reload(full_values, expected_revision="cfg-042")
print("Biên 100%:", choose_export_path(store, "account-17"))

stopped_values = {
    **full_values,
    "CONFIG_REVISION": "cfg-044",
    "EXPORT_V2_KILL": "true",
}
store.reload(stopped_values, expected_revision="cfg-043")
print("Sau lệnh dừng:", choose_export_path(store, "account-17"))
```

Đầu ra hoàn chỉnh:

```text
Khởi động: v1
Rollout: cfg-042 10
Từ chối thiếu mẫu; giữ: cfg-042
Biên 100%: v2:report-template-v2
Sau lệnh dừng: v1
```

Ba quyết định thiết kế giúp giải thích kết quả: **(1)** kiểm tra quan hệ cờ–phần trăm–mẫu trước khi thay ảnh chụp nên bản thiếu mẫu không phá `cfg-042`; **(2)** `expected_revision` buộc người cập nhật dựa trên trạng thái hiện tại thay vì ghi đè mù; **(3)** tách cờ dừng khỏi phần trăm giúp dừng chọn `v2` mà vẫn giữ đủ cấu hình để kiểm tra hoặc phục hồi có chủ đích. Ca 100% kiểm chứng nhánh `v2` mà không giả định `account-17` có thuộc nhóm 10% hay không. Ca dừng chỉ tác động tới lần chọn luồng tiếp theo, không tuyên bố hủy công việc đang chạy.

Giá trị cơ sở dữ liệu trên chỉ là dữ liệu minh họa, không được kết nối trong ví dụ. Mã gọi `reload()` phải lấy bản ứng viên nhất quán từ nguồn cấu hình, chẳng hạn đọc một tài liệu có phiên bản. Sao chép `dict` trong mã không thể sửa một nguồn bên ngoài vốn đang bị ghi từng phần.

`CONFIG_REVISION` là định danh, không phải số để so sánh thứ tự từ điển. Ví dụ không suy luận rằng `cfg-9` lớn hơn hoặc nhỏ hơn `cfg-10`. Tham số `expected_revision` chỉ kiểm tra bộ cấu hình mà người cập nhật nghĩ đang dùng có còn là bộ hiện hành hay không.

Trong quy trình này, không tái sử dụng một revision cho nội dung khác. Khi quay lại giá trị cũ, vẫn cấp revision mới để lịch sử áp dụng không mơ hồ. Nếu nhiều người hoặc nhiều bộ điều khiển có thể cập nhật đồng thời, nguồn cấu hình trung tâm cũng cần cơ chế kiểm soát phiên bản; khóa trong Python chỉ bảo vệ đối tượng trong một tiến trình.

### 4.2. Nhóm thử nghiệm phải ổn định

Không dùng `random.random()` trên từng yêu cầu để quyết định tài khoản có vào nhóm `v2` hay không. Người dùng có thể nhận lúc `v1`, lúc `v2`; một tác vụ thử lại cũng có thể rơi vào nhánh khác.

Không dùng `hash(account_key)` làm hàm chia nhóm bền vững giữa các tiến trình Python. Giá trị băm của chuỗi có thể khác giữa các lần chạy. Ví dụ dùng SHA-256 với tiền tố cố định, sau đó lấy một nhóm từ 0 đến 99:

- 0%: không nhóm nào được chọn.
- 10%: chọn các nhóm 0 đến 9.
- 25%: vẫn giữ các nhóm đã chọn, thêm nhóm 10 đến 24.
- 100%: chọn mọi tài khoản có định danh hợp lệ, nếu cờ cho phép và công tắc dừng không bật.

Đây là tỷ lệ gần đúng trên một tập tài khoản, không bảo đảm chính xác 10 trong 100 tài khoản bất kỳ. Nếu vài tài khoản lớn tạo phần lớn lưu lượng, 10% tài khoản cũng không nhất thiết tương đương 10% yêu cầu. Chọn đơn vị chia nhóm theo ranh giới cần nhất quán: người dùng, tài khoản doanh nghiệp hoặc toàn bộ tenant.

Hàm băm trong ví dụ phục vụ tính ổn định, không mã hóa định danh người dùng. Không vì đã băm mà mặc nhiên coi dữ liệu là không nhạy cảm.

## 5. Xác định hành vi khi có lỗi cấu hình

### 5.1. Lỗi lúc khởi động khác lỗi lúc đang phục vụ

| Tình huống | Hành vi phù hợp trong tình huống báo cáo |
|---|---|
| Thiếu `DATABASE_URL` lúc khởi động | Báo tên khóa, thoát khác 0, không nhận công việc |
| Thiếu mẫu khi bật `v2` cho 10% tài khoản | Từ chối toàn bộ bộ cấu hình ứng viên |
| Nạp lại phần trăm bằng `abc` | Giữ ảnh chụp hợp lệ đang dùng, ghi nhận lần nạp thất bại |
| Bản cập nhật muốn đổi cơ sở dữ liệu | Từ chối nạp nóng, yêu cầu quy trình khởi động lại |
| Hai lần cập nhật cùng dựa trên revision cũ | Lần đến sau đọc lại trạng thái, không ghi đè mù |
| Không có định danh tài khoản để chia nhóm | Dùng `v1`; vẫn giữ nguyên các kiểm tra quyền |
| Công tắc dừng được bật thành công | Yêu cầu mới chọn `v1`; công việc `v2` đang chạy không tự biến mất |

Không đặt giá trị giả cho khóa bắt buộc chỉ để tiến trình khởi động được. Một chuỗi như `DATABASE_URL=todo` chỉ chuyển lỗi từ giai đoạn triển khai sang lúc người dùng thực hiện công việc. Tương tự, không âm thầm rơi về cơ sở dữ liệu cục bộ khi cấu hình production bị thiếu.

Trong ứng dụng nhiều thành phần, có thể cô lập một tính năng không thiết yếu thay vì dừng toàn bộ dịch vụ. Điều đó cần hợp đồng riêng: endpoint nào không sẵn sàng, hàng đợi nào ngừng nhận việc, người dùng nhận thông báo gì. Không được báo khỏe toàn bộ trong khi một chức năng bắt buộc đã không thể hoạt động.

### 5.2. Khi không đọc được dịch vụ cờ từ xa

Nạp lại lỗi vì dữ liệu sai và không liên lạc được với nguồn cấu hình là hai vấn đề khác nhau. Cả hai đều cần chính sách, không chỉ một khối `except` trả về `False`.

Có ba hướng chính:

1. **Giữ bản hợp lệ gần nhất:** phù hợp khi tính năng có thể tiếp tục với trạng thái đã biết. Cần theo dõi tuổi cấu hình và thời điểm đồng bộ thành công cuối.
2. **Chuyển về một nhánh dự phòng đã kiểm thử:** chỉ dùng khi nhánh đó thực sự an toàn và còn tương thích dữ liệu.
3. **Từ chối thao tác liên quan:** phù hợp khi không thể xác định điều kiện cho phép mà tiếp tục sẽ gây rủi ro không chấp nhận được.

Giữ bản cũ vô thời hạn không phải lúc nào cũng an toàn. Nếu mục tiêu của công tắc dừng là phản ứng trong vài phút, một worker mất kết nối nhiều giờ không thể được coi là đã nhận lệnh dừng. Hãy quy định độ cũ tối đa, cách cảnh báo và hành vi khi quá hạn. Giá trị thời hạn phải xuất phát từ yêu cầu nghiệp vụ và khả năng vận hành của hệ thống.

Ví dụ `SettingsStore` chỉ minh họa giữ bản hợp lệ khi một lần nạp lại bị từ chối. Nó chưa triển khai kết nối từ xa, bộ nhớ đệm có thời hạn, chữ ký cấu hình hay đồng bộ nhiều tiến trình. Khi bổ sung các cơ chế đó, cần quyết định chính sách trước khi chọn SDK hoặc thư viện.

### 5.3. Công tắc dừng không phải nút hủy mọi thứ

Trong ví dụ, cờ được đọc ở đầu thao tác. Sau khi một tác vụ đã bắt đầu dùng `v2`, cập nhật cờ không hủy tác vụ đó. Tác vụ nền kéo dài có thể cần lưu quyết định phiên bản, revision và khóa chống xử lý trùng cùng bản ghi công việc. Khi thử lại, nó cần biết có tiếp tục cùng luồng hay được phép tính lại quyết định.

Nếu nghiệp vụ cần ngắt giữa chừng, phải thiết kế điểm kiểm tra, hủy bỏ, giải phóng tài nguyên và xử lý kết quả dở dang. Không chèn việc đọc cờ tại mọi dòng mã rồi coi đó là cơ chế hủy an toàn.

## 6. Phát hành và quay lui có kiểm soát

Một quy trình phát hành `v2` có thể đi theo các bước sau:

1. **Triển khai mã hỗ trợ cả hai nhánh, cờ còn tắt.** Xác minh mọi phiên bản ứng dụng có thể đọc cấu hình mới. Nếu còn bản cũ, thay đổi schema cấu hình phải tương thích trong khoảng chuyển tiếp.
2. **Chuẩn bị phụ thuộc.** Phát hành mẫu báo cáo, kiểm tra quyền truy cập, xác minh dữ liệu đầu vào và đường trả kết quả. Cấu hình hợp lệ về cú pháp chưa đủ.
3. **Bật cho nhóm nội bộ hoặc nhóm nhỏ.** Với cách chia nhóm trong mã, 1% tài khoản là một điểm bắt đầu có thể lựa chọn, không phải mức bắt buộc. Cần biết tài khoản kiểm thử có thực sự nằm trong nhóm được chọn hay không.
4. **Tăng dần phần trăm sau khi quan sát.** So sánh lỗi, thời gian xử lý, chất lượng đầu ra và chi phí tài nguyên giữa hai nhánh. Đặt điều kiện tăng hoặc dừng trước khi triển khai.
5. **Dừng chọn `v2` khi tín hiệu xấu.** Áp dụng revision mới có `EXPORT_V2_KILL=true` hoặc tắt cờ theo hợp đồng. Xác minh các tiến trình đã nhận revision đó.
6. **Kết thúc thử nghiệm.** Khi đã chọn `v2` làm hành vi mặc định và hết giai đoạn cần quay lui, xóa cờ cùng nhánh cũ trong một thay đổi riêng, có kiểm thử.

Không tăng phần trăm chỉ vì tổng tỷ lệ lỗi của toàn dịch vụ trông ổn. Lỗi của nhóm `v2` nhỏ có thể bị lượng lưu lượng `v1` lớn che khuất. Đồng thời, hai nhóm có thể khác nhau về mức sử dụng; không suy ra quan hệ nhân quả chỉ từ chênh lệch thô.

### Quay lui cấu hình có giới hạn

Quay về `v1` không hoàn tác dữ liệu mà `v2` đã ghi, không thu hồi tệp đã gửi và không đảo ngược một giao dịch bên ngoài. Nếu `v2` đổi schema cơ sở dữ liệu hoặc định dạng dữ liệu, phải duy trì khả năng tương thích của `v1` trong cửa sổ quay lui. Có thể cần triển khai theo hướng thêm trường mới trước, hỗ trợ đọc cả hai dạng rồi mới bỏ dạng cũ.

Nạp lại cấu hình cũng không đảm bảo mọi yêu cầu chuyển đồng thời. Một số yêu cầu đang chạy tiếp tục dùng ảnh chụp trước đó, còn một số worker có thể nhận cập nhật muộn. Vì vậy, hệ thống phải hoạt động được khi cả `v1` và `v2` cùng tồn tại trong một khoảng thời gian.

## 7. Kiểm thử hợp đồng và hành vi chuyển trạng thái

Kiểm thử cấu hình cần bao phủ cả dữ liệu đầu vào và trạng thái trước/sau lần cập nhật. Các ca quan trọng gồm:

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Chuỗi `false` | Được đọc thành `False` |
| Không có khóa tùy chọn | Nhận đúng mặc định đã công bố |
| Khóa bắt buộc mất hoặc chỉ có khoảng trắng | Báo `ConfigError` |
| Boolean là `yes`, số phần trăm là chuỗi rỗng | Báo lỗi, không tự đoán ý người nhập |
| Phần trăm 0 và 100 | Đúng ở hai biên |
| Phần trăm -1 và 101 | Bị từ chối |
| Bật `v2` có lưu lượng nhưng không có mẫu | Bị từ chối, kể cả đang bật công tắc dừng |
| Nạp lại cấu hình lỗi | Ảnh chụp cũ không thay đổi |
| Nạp lại hợp lệ, revision mới | Ảnh chụp mới được dùng cho thao tác tiếp theo |
| Cùng tài khoản, cùng quy tắc chia nhóm | Quyết định ổn định |
| Tăng phần trăm | Nhóm đã vào thử nghiệm không bị đẩy ra |
| Cờ dừng bật | Không chọn yêu cầu mới vào `v2` |

Một số kiểm thử có thể đặt vào `test_config_model.py` bên cạnh mô-đun minh họa:

```python
import unittest
from dataclasses import replace

from config_model import (
    ConfigError,
    SettingsStore,
    load_settings,
    use_export_v2,
)


BASE = {
    "CONFIG_REVISION": "cfg-001",
    "APP_ENV": "test",
    "DATABASE_URL": "sqlite:///example.db",
}


class ConfigTests(unittest.TestCase):
    def test_false_is_not_a_truthy_string(self):
        settings = load_settings({**BASE, "EXPORT_V2_ENABLED": "false"})
        self.assertFalse(settings.export_v2_enabled)
        self.assertEqual(settings.export_v2_percent, 0)

    def test_missing_or_blank_required_value(self):
        for value in (None, "", "   "):
            raw = dict(BASE)
            if value is None:
                raw.pop("DATABASE_URL")
            else:
                raw["DATABASE_URL"] = value
            with self.subTest(value=value):
                with self.assertRaises(ConfigError):
                    load_settings(raw)

    def test_invalid_optional_values_are_not_defaults(self):
        cases = [
            ("EXPORT_V2_ENABLED", "yes"),
            ("EXPORT_V2_ENABLED", ""),
            ("EXPORT_V2_PERCENT", ""),
            ("EXPORT_V2_PERCENT", "-1"),
            ("EXPORT_V2_PERCENT", "101"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                with self.assertRaises(ConfigError):
                    load_settings({**BASE, key: value})

    def test_template_required_even_with_kill_switch(self):
        with self.assertRaises(ConfigError):
            load_settings({
                **BASE,
                "EXPORT_V2_ENABLED": "true",
                "EXPORT_V2_PERCENT": "10",
                "EXPORT_V2_KILL": "true",
            })

    def test_rejected_reload_keeps_current_snapshot(self):
        store = SettingsStore(load_settings(BASE))
        before = store.snapshot()
        with self.assertRaises(ConfigError):
            store.reload(
                {**BASE, "CONFIG_REVISION": "cfg-002",
                 "EXPORT_V2_PERCENT": "bad"},
                expected_revision="cfg-001",
            )
        self.assertIs(store.snapshot(), before)

    def test_successful_reload_and_stale_update(self):
        store = SettingsStore(load_settings(BASE))
        applied = store.reload(
            {**BASE, "CONFIG_REVISION": "cfg-002"},
            expected_revision="cfg-001",
        )
        self.assertEqual(store.snapshot(), applied)
        with self.assertRaises(ConfigError):
            store.reload(
                {**BASE, "CONFIG_REVISION": "cfg-003"},
                expected_revision="cfg-001",
            )
        self.assertIs(store.snapshot(), applied)

    def test_rollout_boundaries_and_kill_switch(self):
        settings = load_settings({
            **BASE,
            "EXPORT_V2_ENABLED": "true",
            "EXPORT_V2_PERCENT": "100",
            "EXPORT_V2_TEMPLATE_ID": "report-template-v2",
        })
        self.assertTrue(use_export_v2(settings, "account-17"))
        self.assertFalse(use_export_v2(settings, ""))
        self.assertFalse(use_export_v2(
            replace(settings, export_v2_percent=0), "account-17"
        ))
        self.assertFalse(use_export_v2(
            replace(settings, export_v2_kill=True), "account-17"
        ))

    def test_increasing_percent_preserves_selected_accounts(self):
        settings = load_settings({
            **BASE,
            "EXPORT_V2_ENABLED": "true",
            "EXPORT_V2_PERCENT": "10",
            "EXPORT_V2_TEMPLATE_ID": "report-template-v2",
        })
        expanded = replace(settings, export_v2_percent=25)
        for number in range(1000):
            account = f"account-{number}"
            if use_export_v2(settings, account):
                self.assertTrue(use_export_v2(expanded, account))


if __name__ == "__main__":
    unittest.main()
```

Chạy trong dự án thử nghiệm bằng `python -m unittest -v`. Các kiểm thử trên không chứng minh hệ thống nhiều tiến trình đã đồng bộ. Cần bổ sung kiểm thử tích hợp cho cơ chế nhận cập nhật, việc khởi tạo tài nguyên, yêu cầu đang chạy và tác vụ nền thử lại. Với ứng dụng WSGI/ASGI, cũng cần kiểm tra giai đoạn khởi động thất bại có thực sự ngăn nhận lưu lượng hay không.

Không kiểm thử rollout bằng cách khẳng định đúng 100 trong 1.000 tài khoản được chọn ở mức 10%; một mẫu hữu hạn không có cam kết như vậy. Hãy kiểm tra tính quyết định, biên 0/100 và tính bao hàm khi tăng phần trăm, sau đó đo phân bố trên dữ liệu phù hợp.

## 8. Quan sát thay đổi mà không làm lộ cấu hình

Sau khi nhận lệnh cập nhật, cần phân biệt ba trạng thái:

- Bản cấu hình đã được xuất bản ở nguồn.
- Một tiến trình đã tải và kiểm tra thành công.
- Các thao tác mới trong tiến trình đó đang dùng bản vừa áp dụng.

Một thông báo “đã lưu” ở bảng điều khiển chỉ chứng minh trạng thái đầu tiên. Nên có các tín hiệu như revision đang dùng, thời điểm áp dụng thành công cuối, số lần nạp thất bại và tuổi cấu hình. Nếu có nhiều worker, cần nhìn được nơi nào còn ở revision cũ.

Ví dụ bản ghi tối thiểu sau khi áp dụng:

```text
config_apply outcome=success revision=cfg-042
feature_decision feature=export_v2 variant=v1 reason=kill_switch
config_reload outcome=rejected reason=invalid_percent current_revision=cfg-042
```

Không ghi nguyên `os.environ`, đối tượng `Settings`, URL kết nối có mật khẩu hoặc toàn bộ tài liệu cấu hình vào log. `dataclass` mặc định có biểu diễn chứa giá trị các trường, nên việc vô tình ghi `repr(settings)` cũng có thể làm lộ dữ liệu. Nếu cần endpoint chẩn đoán, chỉ trả danh sách trường cho phép, bảo vệ bằng quyền phù hợp và không công khai bí mật.

Theo dõi số yêu cầu, lỗi và thời gian xử lý theo biến thể với tập nhãn hữu hạn. Không dùng định danh tài khoản làm nhãn metric. Revision thường thay đổi liên tục; cân nhắc đặt nó ở bản ghi sự kiện áp dụng hoặc thông tin trạng thái thay vì gắn vào mọi chuỗi metric và làm tăng số chuỗi thời gian không cần thiết.

Đường cập nhật cấu hình cần kiểm soát quyền và dấu vết người thay đổi. Tách quyền xem bí mật khỏi quyền bật một cờ nếu có thể. Ghi lý do, revision trước/sau và kết quả áp dụng mà không chép bí mật vào lịch sử.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `bool("false")` lại bật tính năng | Mọi chuỗi không rỗng đều có giá trị đúng khi chuyển sang `bool`, nên cờ có thể bật ngoài ý muốn | Sai: `bool(raw[key])`. Đúng: chỉ nhận `true`/`false` sau chuẩn hóa như `read_bool()`, từ chối `yes` và chuỗi rỗng |
| Dùng `raw.get(key) or default` cho mọi khóa | Gộp “không có” và “có nhưng rỗng”, làm mất dấu lỗi triển khai hoặc che thiếu bí mật | Kiểm tra sự hiện diện của khóa trước; chỉ dùng mặc định cho khóa tùy chọn bị thiếu, còn khóa bắt buộc phải qua `required_text()` |
| Sửa `enabled`, `percent`, `template_id` lần lượt trên đối tượng dùng chung | Yêu cầu chen giữa có thể thấy cờ mới cùng mẫu cũ hoặc không có mẫu | Tạo `Settings` bất biến từ bản ứng viên hoàn chỉnh, kiểm tra xong mới thay trong khóa; mỗi thao tác lấy một `snapshot()` |
| Ghi `.env` rồi coi mọi worker đã đổi hành vi | Môi trường tiến trình và đối tượng đã tạo không tự nạp lại; một số worker vẫn dùng cấu hình cũ | Chọn cơ chế khởi động lại hoặc nạp động rõ ràng, rồi xác minh revision ở từng worker thay vì chỉ kiểm tra nguồn đã lưu |
| Dùng `hash(account_key)` hoặc chọn ngẫu nhiên ở mỗi yêu cầu | Băm chuỗi có thể đổi giữa tiến trình; lựa chọn ngẫu nhiên làm cùng tài khoản đổi nhóm khi thử lại | Dùng hàm băm ổn định với tiền tố và định danh chuẩn hóa cố định; kiểm tra tính quyết định và tính bao hàm khi tăng phần trăm |
| Nhận mọi bản nạp lại vì revision trông “mới hơn” | Chuỗi định danh không phải số thứ tự; bản dựa trên trạng thái cũ có thể ghi đè thay đổi vừa áp dụng | So sánh `expected_revision` với bản hiện hành, từ chối cập nhật cũ và đọc lại trước khi đề xuất; kiểm soát phiên bản cả ở nguồn trung tâm |
| Ghi `repr(settings)` hoặc toàn bộ `os.environ` để tìm lỗi | URL kết nối và bí mật có thể lọt vào log hoặc endpoint chẩn đoán | Chỉ ghi trường cho phép như revision, kết quả và mã lý do; không ghi giá trị khóa lỗi, đồng thời giới hạn quyền xem chẩn đoán |

## Bài thực hành

Các bài độc lập và tăng dần từ kiểm tra dữ liệu đến xử lý sự cố nhiều worker. Dịch vụ nền cho bài 2–4 bắt đầu ở revision `cfg-010`, `v2` tắt, phần trăm 0; `APP_ENV=test` và `DATABASE_URL=sqlite:///example.db` hợp lệ.

1. **Kiểm tra hợp đồng đầu vào.** Cho mapping gốc chỉ có `CONFIG_REVISION=cfg-010`, `APP_ENV=test`, `DATABASE_URL=sqlite:///example.db`. Lập bảng kết quả `load_settings()` cho bốn biến thể độc lập: (a) giữ nguyên; (b) thêm `EXPORT_V2_ENABLED=false`, `EXPORT_V2_PERCENT=0`; (c) thêm `EXPORT_V2_PERCENT=` rỗng; (d) xóa `DATABASE_URL`. Đầu ra cần ghi nhận thành công hay `ConfigError`, cùng giá trị `enabled`/`percent` nếu thành công và tên khóa lỗi nếu thất bại.
2. **Từ chối bản ứng viên thiếu điều kiện.** Đề xuất `cfg-011` bật `v2`, phần trăm 20 nhưng không có `EXPORT_V2_TEMPLATE_ID`. Bộ phận vận hành muốn vẫn áp dụng các trường còn lại để “không mất lần cập nhật”. Có nên làm không? Nêu kết quả nạp lại, revision còn dùng và một bản sửa đầy đủ, hợp lệ có revision `cfg-012`.
3. **Tách nạp nóng khỏi khởi động lại.** Trong bài này, đề xuất `cfg-011` đầy đủ dữ liệu đã được áp dụng thành công, có `v2=true`, phần trăm 20 và mẫu `report-template-v2`. Bản `cfg-012` muốn tăng lên 40% và đổi `DATABASE_URL` sang `sqlite:///replacement.db` qua `reload()`. Viết kết quả mong đợi của lần nạp lại và kế hoạch hai bước nếu cần tăng rollout ngay nhưng chỉ đổi cơ sở dữ liệu sau một cửa sổ bảo trì.
4. **Thiết kế nghiệm thu công tắc dừng.** `v2` đã phát sinh báo cáo lỗi. Lệnh dừng `cfg-020` có `EXPORT_V2_KILL=true` đã xuất bản; worker A đã áp dụng, worker B vẫn ở `cfg-019` vì mất kết nối, một tác vụ `v2` đang chạy từ trước. Chính sách của tình huống này cho phép dùng bản cũ tối đa 60 giây; B đã quá hạn và cả `v1` lẫn `v2` đều đang được duy trì tương thích dữ liệu. Lập bảng gồm trạng thái A, B, tác vụ đang chạy; hành động cần làm; bằng chứng cần có trước khi tuyên bố không còn chọn yêu cầu mới vào `v2`. Nêu riêng điều kiện bổ sung để kết luận mọi công việc `v2` đã kết thúc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bảng kết quả:**

   | Biến thể | Kết quả | Giải thích |
   |---|---|---|
   | (a) Giữ nguyên | Thành công: `enabled=False`, `percent=0` | Hai khóa tùy chọn bị thiếu nên nhận mặc định đã công bố |
   | (b) Chuỗi `false` và `0` | Thành công: `enabled=False`, `percent=0` | Đây là hai giá trị hợp lệ, không phải độ đúng/sai của chuỗi |
   | (c) Phần trăm rỗng | `ConfigError`, khóa `EXPORT_V2_PERCENT` | Có khóa nhưng rỗng không được đổi thành mặc định |
   | (d) Thiếu cơ sở dữ liệu | `ConfigError`, khóa `DATABASE_URL` | Không có giá trị bắt buộc nên chưa tạo được `Settings` |

2. **Không áp dụng từng phần.** Quan hệ giữa cờ, phần trăm và mã mẫu bị vi phạm nên từ chối toàn bộ bản ứng viên; `cfg-010` tiếp tục hoạt động. Một mapping sửa hợp lệ là:

   ```python
   corrected = {
       "CONFIG_REVISION": "cfg-012",
       "APP_ENV": "test",
       "DATABASE_URL": "sqlite:///example.db",
       "EXPORT_V2_ENABLED": "true",
       "EXPORT_V2_PERCENT": "20",
       "EXPORT_V2_KILL": "false",
       "EXPORT_V2_TEMPLATE_ID": "report-template-v2",
   }
   ```

   Gọi `store.reload(corrected, expected_revision="cfg-010")`. Phải kiểm tra mẫu thực sự sẵn sàng ở bước chuẩn bị phụ thuộc vì bộ nạp chỉ xác nhận có mã mẫu. Dùng revision mới theo quy ước để phân biệt bản sửa với bản đề xuất thiếu dữ liệu.

3. **Từ chối toàn bộ `cfg-012`, giữ `cfg-011`.** Bộ cấu hình có thể hợp lệ về dữ liệu nhưng không hợp lệ đối với nạp nóng. Bước một: xuất bản bộ đầy đủ `cfg-013`, giữ URL cũ, tăng phần trăm lên 40 và giữ mẫu; nạp với `expected_revision="cfg-011"`. Bước hai: chuẩn bị dữ liệu, quyền và tài nguyên cho URL mới; phát hành bộ đầy đủ `cfg-014` qua quy trình tạo kết nối mới và khởi động lại theo đợt trong cửa sổ bảo trì. Không gán URL mới vào pool cũ, vì đổi chuỗi cấu hình không tái tạo tài nguyên đã mở.

4. **Nghiệm thu theo nơi áp dụng, không theo nơi xuất bản:**

   | Thành phần | Hành động | Bằng chứng cần thu thập |
   |---|---|---|
   | A đã nhận `cfg-020` | Xác nhận thao tác mới đi `v1` | Revision hiện hành và quyết định chọn luồng có lý do `kill_switch` |
   | B còn `cfg-019`, quá 60 giây | Với giả định `v1` còn an toàn, buộc chọn `v1` theo chính sách quá hạn đã triển khai; nếu chưa có cơ chế này, ngừng B nhận công việc mới cho đến khi cập nhật được | Tuổi bản cũ, trạng thái nguồn và xác nhận B không còn nhận hoặc chọn yêu cầu mới vào `v2` |
   | Tác vụ `v2` đang chạy | Xác định tiếp tục an toàn hay cần quy trình hủy có kiểm soát; xem cả thử lại trong hàng đợi | Revision/nhánh lưu cùng công việc, trạng thái hoàn tất hoặc hủy và xử lý kết quả dở dang |

   Chỉ kết luận không còn chọn mới vào `v2` sau khi mọi nơi nhận công việc đã áp dụng dừng hoặc bị cô lập đúng chính sách. Muốn kết luận **mọi công việc `v2` đã kết thúc**, còn phải kiểm tra tác vụ đang chạy, tác vụ chờ và lần thử lại, cùng trạng thái kết quả. Xuất bản cờ thành công chưa chứng minh hai điều đó; `SettingsStore` trong bài cũng chưa tự thực hiện chính sách quá hạn 60 giây.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `bool("false")` không phải cách đọc một cờ boolean? Có nên tự chấp nhận thêm `yes` khi hợp đồng chỉ nhận `true`/`false` không?
2. Thay biến môi trường trong bảng điều khiển triển khai có tự cập nhật các `Settings` và connection pool đã tồn tại không? Vì sao?
3. Giữ cùng thuật toán băm nhưng đổi tiền tố `export-v2:v1:` có thể làm gì với nhóm thử nghiệm? Tại sao cần chọn đơn vị chia nhóm trước?
4. Vì sao đưa phần trăm về 0 hoặc chuyển về `v1` chưa hoàn tác toàn bộ tác động của `v2`?
5. `expected_revision` có chứng minh revision lớn hơn và mọi worker đã cập nhật đồng thời không? Nó thực sự bảo vệ điều gì?
6. Tài khoản được chọn vào nhóm `v2` có thể bỏ qua kiểm tra quyền đọc báo cáo không? Giải thích sự khác nhau giữa cờ tính năng và phân quyền.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chuỗi `"false"` không rỗng nên `bool()` trả `True`; bộ đọc phải phân tích nội dung. Không tự nhận `yes` khi chưa đổi hợp đồng, vì đoán ý đầu vào có thể che lỗi triển khai và làm các thành phần diễn giải không nhất quán.
2. Không. Tiến trình đang chạy không tự nhận lại môi trường cha và đối tượng đã tạo không tự đọc lại giá trị. Cần cơ chế nạp lại hoặc khởi động lại rõ ràng; pool cần được tái tạo theo vòng đời tài nguyên tương ứng.
3. Đầu vào hàm băm thay đổi nên nhiều tài khoản có thể đổi bucket và ra/vào thử nghiệm. Đơn vị chia nhóm phải khớp ranh giới nhất quán nghiệp vụ, chẳng hạn mọi thành viên cùng tenant nhận cùng phiên bản; không nên đổi nó giữa đợt rollout mà không đánh giá tác động.
4. Cờ chỉ điều khiển việc chọn luồng trong phạm vi đã thiết kế. Dữ liệu đã ghi, tệp đã gửi và giao dịch ngoài hệ thống không bị đảo ngược; công việc đang chạy có thể tiếp tục dùng ảnh chụp cũ, nên cần kế hoạch tương thích và xử lý tác động riêng.
5. Không cho biết thứ tự lớn/nhỏ hay tạo đồng bộ phân tán. Nó kiểm tra người cập nhật có đang dựa vào revision hiện hành trong store hay không, nhờ đó từ chối ghi đè từ trạng thái cũ; các worker khác vẫn cần cơ chế phân phối và xác minh riêng.
6. Không. Cờ quyết định luồng hành vi có được dùng cho tài khoản đó; phân quyền quyết định tài khoản được đọc dữ liệu nào. Cả hai luồng phải kiểm tra quyền, nếu không rollout có thể biến thành đường vượt kiểm soát truy cập.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng ghi đủ khóa bắt buộc, mặc định, miền giá trị và điều kiện bắt buộc của mã mẫu; phân biệt rõ khóa thiếu với giá trị rỗng.
- [ ] Thử khởi động thiếu `DATABASE_URL` cho kết quả thoát khác 0 trước tác dụng phụ hoặc trạng thái sẵn sàng nhận lưu lượng.
- [ ] Kiểm thử nhận `true`/`false`, từ chối boolean sai và phần trăm rỗng/ngoài khoảng; kiểm tra riêng hai biên 0 và 100.
- [ ] Bản bật `v2` với phần trăm lớn hơn 0 nhưng thiếu mẫu bị từ chối, kể cả khi `EXPORT_V2_KILL=true`.
- [ ] Nạp lại lỗi giữ nguyên ảnh chụp cũ; nạp hợp lệ thay toàn bộ ảnh chụp và từng thao tác dùng duy nhất một bản.
- [ ] Cập nhật từ revision cũ hoặc thay nội dung nhưng giữ revision bị từ chối; đổi URL cơ sở dữ liệu đi qua quy trình khởi động lại.
- [ ] Cùng định danh chuẩn hóa cho kết quả chia nhóm ổn định; tăng phần trăm không đẩy thành viên cũ ra nếu các điều kiện khác giữ nguyên.
- [ ] Mẫu, quyền và dữ liệu phụ thuộc đã được kiểm tra thực tế; cả `v1` lẫn `v2` duy trì phân quyền và tương thích trong cửa sổ quay lui.
- [ ] Chính sách mất nguồn và độ cũ tối đa có hành động đã triển khai, được thử nghiệm; revision thực tế được xác minh ở từng worker khi áp dụng dừng.
- [ ] Tách nghiệm thu yêu cầu mới khỏi công việc đang chạy/thử lại; có cách kiểm tra hàng đợi, xử lý hủy và kết quả dở dang khi cần.
- [ ] Log và chẩn đoán chỉ chứa trường cho phép, không chứa bí mật hay định danh tài khoản làm nhãn metric; ghi được kết quả và lý do cập nhật.
- [ ] Cờ có người chịu trách nhiệm, điều kiện tăng/dừng rollout và thời điểm xem xét xóa cờ cùng nhánh cũ sau khi kết thúc thử nghiệm.

## 9. Những nguyên tắc cần giữ

Một lần thay đổi cấu hình an toàn có bốn phần: **hợp đồng rõ ràng, kiểm tra bản ứng viên, áp dụng nhất quán và xác minh kết quả thực tế**.

Trước khi đưa thay đổi vào vận hành, hãy trả lời được:

- Giá trị nào bắt buộc và lỗi nào phải ngăn khởi động?
- Không có khóa khác gì giá trị rỗng hoặc sai kiểu?
- Thay đổi cần khởi động lại hay được phép nạp nóng?
- Mỗi thao tác có dùng duy nhất một ảnh chụp cấu hình không?
- Khi nguồn cờ lỗi, hệ thống giữ bản cũ được bao lâu và sau đó làm gì?
- Luồng dự phòng có còn tương thích với dữ liệu do luồng mới tạo không?
- Làm sao biết mọi tiến trình đã áp dụng, thay vì chỉ biết cấu hình đã được lưu?
- Khi thử nghiệm kết thúc, ai xóa cờ và nhánh mã không còn cần thiết?

Cờ tính năng giúp tách việc triển khai mã khỏi việc cho phép hành vi mới. Nó không thay thế kiểm thử, phân quyền, quản lý dữ liệu hay một kế hoạch quay lui có thể thực hiện được.

## Tài liệu tham khảo

- [Python — `os.environ`](https://docs.python.org/3/library/os.html#os.environ): Tra cứu mapping môi trường của tiến trình và giới hạn khi môi trường thay đổi bên ngoài, để thiết kế thời điểm đọc cấu hình.
- [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen=True`, đối tượng dữ liệu và biểu diễn `repr`, liên quan đến ảnh chụp bất biến và nguy cơ ghi giá trị nhạy cảm.
- [Python — `hashlib`](https://docs.python.org/3/library/hashlib.html): Tra cứu SHA-256 và giao diện `digest()` dùng để chia nhóm ổn định; không nhầm việc băm với mã hóa bí mật.
- [OpenFeature — Specification](https://openfeature.dev/specification/): Tra cứu hợp đồng đánh giá cờ, ngữ cảnh đánh giá và hành vi giá trị mặc định/lỗi khi tích hợp một nhà cung cấp cờ thay cho bộ nạp minh họa.
