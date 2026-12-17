# Tài liệu cấu hình, biến môi trường và dịch vụ phụ trợ

> **Trọng tâm bài học:** Viết hợp đồng cấu hình và dịch vụ phụ trợ để người nhận xác định được đầu vào, thành phần tiêu thụ, giới hạn và hành vi khi lỗi của từng vai trò Python. **Nguyên tắc cốt lõi:** Tách giá trị bí mật khỏi tài liệu, ghi rõ nguồn cấu hình có thẩm quyền và chỉ kết luận điều mà bằng chứng thực sự xác nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt cấu hình ứng dụng, cấu hình máy chủ, bí mật và dữ liệu nghiệp vụ.
- Viết bảng biến môi trường có kiểu, đơn vị, mặc định, điều kiện bắt buộc và cách áp dụng thay đổi.
- Mô tả thứ tự nạp cấu hình, kiểm tra lỗi sớm và thông tin được phép ghi log.
- Bàn giao hợp đồng cơ sở dữ liệu và hàng đợi, bao gồm quyền, timeout, dữ liệu, lỗi và tương thích phiên bản.
- Dùng dữ kiện giả lập để phát hiện tài liệu thiếu hoặc mâu thuẫn mà không truy cập dịch vụ thật.

Một ứng dụng Python có thể chạy đúng trên máy người viết nhưng vẫn không bàn giao được: người nhận không biết biến nào bắt buộc, cấu hình nào đang thắng, Redis lưu dữ liệu gì hoặc khi cơ sở dữ liệu gián đoạn thì hệ thống phải phản ứng thế nào. Danh sách `KEY=value` không trả lời được những câu hỏi đó.

Tài liệu cấu hình tốt là một **hợp đồng vận hành có phiên bản** giữa mã ứng dụng, người triển khai và bên cung cấp dịch vụ phụ trợ. Nó mô tả giá trị được phép, nguồn cấp, phạm vi ảnh hưởng, cách nhận biết sai và cách thay đổi an toàn. Trong phát triển ứng dụng Python, hợp đồng này phải nối được công cụ dòng lệnh, API, cơ sở dữ liệu, tác vụ nền và máy chủ WSGI hoặc ASGI với cùng một bản phát hành.

## Bối cảnh và phạm vi

**Tình huống xuyên suốt:** DeskNotes là ứng dụng ghi chú nội bộ giả định do nhóm sở hữu. API Python ASGI tạo ghi chú và yêu cầu xuất bản tóm tắt. PostgreSQL là nơi lưu dữ liệu gốc; một dispatcher chuyển yêu cầu đã lưu sang hàng đợi Redis; worker Python xử lý tác vụ bằng Celery rồi lưu kết quả trở lại PostgreSQL. Công cụ CLI dùng chung lớp cấu hình để nhập dữ liệu mẫu. Không có email, thanh toán hay dịch vụ bên ngoài.

Mọi tên, phiên bản hợp đồng, giới hạn và số liệu DeskNotes trong bài là **quy ước thiết kế của ví dụ**, không phải cấu hình mặc định của Python, PostgreSQL, Redis hay Celery. Mọi fixture là dữ liệu tĩnh, không chứa bí mật. Các đường dẫn và nhãn placeholder không trỏ tới tài nguyên cần truy cập. Bài tập chỉ yêu cầu đọc và đối chiếu, không chạy ứng dụng, dò địa chỉ hay kết nối dịch vụ.

## 1. Bàn giao điều gì ngoài một tệp `.env`?

### 1.1. Bốn loại thông tin cần tách riêng

| Loại | Ví dụ trong DeskNotes | Nơi mô tả và quản lý |
|---|---|---|
| Cấu hình ứng dụng | Bật xuất tóm tắt, timeout truy vấn, tên queue | Schema cấu hình và tài liệu theo release |
| Cấu hình tiến trình/máy chủ | Số process ASGI, cổng lắng nghe, thời gian shutdown | Manifest triển khai hoặc cấu hình process manager |
| Bí mật | Nội dung chuỗi kết nối có thông tin xác thực | Kho bí mật và cơ chế cấp cho đúng danh tính chạy |
| Dữ liệu nghiệp vụ | Nội dung ghi chú, yêu cầu xuất, kết quả tác vụ | Cơ sở dữ liệu, chính sách lưu trữ và sao lưu |

Không dùng biến môi trường để chứa danh sách ghi chú. Không coi mật khẩu là giá trị mặc định. Không cho rằng một biến `PORT` tự được mọi ASGI hoặc WSGI server đọc: tài liệu phải nói rõ thành phần nào đọc biến nào và chuyển thành tùy chọn nào.

### 1.2. Gói tài liệu tối thiểu cho một release

Trong một dự án thực tế, nên bàn giao những phần sau cùng với mã nguồn; đây là cấu trúc đề xuất, không phải các tệp cần tạo trong bài tập:

```text
Tài liệu cấu hình
  - release áp dụng và revision của hợp đồng
  - bảng biến và quy tắc kiểm tra
  - mẫu cấu hình chỉ có placeholder
  - bảng nguồn nạp và thứ tự ưu tiên
Tài liệu phụ trợ
  - sơ đồ phụ thuộc theo vai trò
  - hợp đồng database, broker và payload
  - giới hạn tài nguyên, hành vi khi lỗi
Hồ sơ triển khai
  - phiên bản dependency lấy từ lockfile của release
  - revision manifest và mã phiên bản bí mật, không có giá trị bí mật
  - người chịu trách nhiệm và tiêu chí nghiệm thu
```

Tài liệu release phải ghi phiên bản đã xác nhận từ lockfile hoặc artifact, không ghi chung chung “Python mới nhất” hay tự suy phiên bản tương thích. Riêng ví dụ này chỉ cần Python 3.12 để diễn đạt đoạn mã; nó không xác nhận một tổ hợp triển khai thực tế.

## 2. Quy định đường đi và thứ tự ưu tiên của cấu hình

### 2.1. Tách hai tầng quyết định

**Tầng triển khai** quyết định môi trường và tệp nào được cấp cho tiến trình. **Tầng ứng dụng** quyết định cách chuyển các đầu vào đó thành đối tượng cấu hình đã kiểm tra.

```text
Manifest + cấu hình không bí mật + tham chiếu kho bí mật
                         |
             bộ triển khai cấp đầu vào
                         |
          môi trường tiến trình + tệp bí mật
                         |
             loader cấu hình Python
                         |
       kiểm tra kiểu, điều kiện, quan hệ chéo
                         |
            Settings dùng chung cho vai trò
```

Đối với DeskNotes, quy ước nạp tại tầng ứng dụng như sau:

1. Giá trị có mặt trong môi trường tiến trình thắng mặc định trong mã.
2. Mặc định trong mã chỉ áp dụng cho biến được ghi rõ là có mặc định.
3. Biến bắt buộc không có mặc định: thiếu hoặc rỗng đều là lỗi.
4. Ứng dụng không tự đọc `.env`, không nội suy `${OTHER_VAR}` và không tìm tệp ở thư mục cha.
5. Với bí mật, ứng dụng chỉ nhận **đường dẫn tệp** qua biến có hậu tố `_FILE`; không có cơ chế đọc một biến giá trị trực tiếp để dự phòng.
6. Khi phát hiện một tên bắt đầu bằng `APP_` nhưng không thuộc schema, loader báo lỗi để bắt lỗi gõ sai. Các biến hệ điều hành không thuộc tiền tố này không bị ảnh hưởng.

Đây là chính sách riêng của ứng dụng, không phải quy tắc toàn cục của Python. `os.getenv()` trả về chuỗi khi biến tồn tại hoặc giá trị mặc định khi không tồn tại; ứng dụng phải tự chuyển kiểu và quy định cách hiểu chuỗi rỗng. Xem [tài liệu Python về `os.getenv` và `os.environ`](https://docs.python.org/3.12/library/os.html#os.getenv).

Nếu dự án dùng thư viện settings, cần ghi đúng phiên bản và thứ tự nguồn thực tế của thư viện hoặc phần tùy biến. Không chép chính sách trên sang một dự án đọc đồng thời constructor, môi trường, dotenv và secret file rồi cho rằng thứ tự vẫn giống nhau.

### 2.2. `.env` không đồng nghĩa với môi trường của ứng dụng

Trong Docker Compose, tệp `.env` có thể cung cấp giá trị cho **nội suy Compose**. Để cấp biến cho container, cấu hình service còn phải chỉ rõ `environment` hoặc `env_file`. Đây là hai công việc khác nhau; một biến xuất hiện trong `.env` chưa đủ chứng minh Python trong container nhìn thấy nó. Xem [Compose: nội suy biến](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) và [cấp biến cho container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

Ví dụ tĩnh dưới đây chỉ truyền hai biến không bí mật, không phải manifest hoàn chỉnh:

```yaml
services:
  api:
    environment:
      APP_ENV: "${DEPLOY_ENV:?DEPLOY_ENV must be set}"
      APP_DEBUG: "false"
```

`DEPLOY_ENV` là đầu vào của Compose; `APP_ENV` mới là đầu vào của loader Python. Dạng `${VAR:?message}` yêu cầu biến có giá trị không rỗng trong bước nội suy. Khi dùng Compose thật, tài liệu triển khai phải ghi cả thứ tự ưu tiên tại tầng Compose; không lấy thứ tự của loader ứng dụng để giải thích tầng này. Xem [cú pháp nội suy chính thức](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/#interpolation-syntax).

### 2.3. Quy tắc thiếu, rỗng và thay đổi

DeskNotes phân biệt:

| Đầu vào | Kết quả mong muốn |
|---|---|
| Không có `APP_DEBUG` | Dùng mặc định `false` |
| `APP_DEBUG=false` | Giá trị Boolean `False` |
| `APP_DEBUG=` | Lỗi cấu hình, không âm thầm dùng mặc định |
| `APP_DB_DSN_FILE=__DB_DSN_FILE_PLACEHOLDER__` | Lỗi placeholder chưa được thay |
| `APP_DB_POOL_SIZE=five` | Lỗi kiểu; chỉ thông báo tên biến và yêu cầu |
| Đổi biến trong manifest nhưng process cũ vẫn chạy | Process cũ chưa được coi là đã áp dụng cấu hình mới |

Quy ước của ví dụ là nạp một lần lúc khởi động, không hot reload. Thay biến hoặc đổi phiên bản tệp bí mật phải tạo lại tiến trình theo quy trình triển khai. `os.environ` là ánh xạ môi trường trong tiến trình, không phải kênh theo dõi liên tục mọi thay đổi bên ngoài; tài liệu Python cũng nêu thời điểm ánh xạ này được ghi nhận. Xem [Python: môi trường tiến trình](https://docs.python.org/3.12/library/os.html#os.environ).

## 3. Viết từ điển biến môi trường đủ để người khác sử dụng

### 3.1. Quy ước schema DeskNotes, revision `cfg-v1`

Các vai trò là `api`, `dispatcher`, `worker`, `cli`. Ký hiệu “mọi vai trò” dưới đây chỉ các tiến trình ứng dụng, không bao gồm công cụ migration có quyền riêng.

- Tên biến phải đúng như bảng, dùng chữ hoa.
- Boolean chỉ chấp nhận `true` hoặc `false` viết thường.
- Số nguyên không kèm đơn vị trong giá trị; hậu tố tên biến và bảng xác định đơn vị.
- Không khoảng trắng đầu/cuối ở enum, Boolean, số và đường dẫn.
- Biến tùy chọn khi không dùng thì **bỏ hẳn**, không gán chuỗi rỗng.
- Mọi biến trong bảng được nạp và kiểm tra lúc khởi động; nếu được cấp thì phải hợp lệ kể cả khi tính năng liên quan đang tắt.

| Tên | Kiểu, miền giá trị | Mặc định | Bắt buộc, thành phần dùng | Ý nghĩa |
|---|---|---|---|---|
| `APP_ENV` | Enum `demo`, `test`, `staging`, `production` | Không | Mọi vai trò | Nhãn môi trường, không tự suy từ hostname |
| `APP_ROLE` | Enum `api`, `dispatcher`, `worker`, `cli` | Không | Mọi vai trò | Khớp entrypoint thực tế |
| `APP_CONFIG_REV` | Chuỗi nhãn không rỗng | Không | Mọi vai trò | Revision của bộ giá trị, ví dụ `demo-cfg-07` |
| `APP_DEBUG` | Boolean | `false` | Không | Cấm `true` ở staging/production |
| `APP_LOG_LEVEL` | Enum `DEBUG`, `INFO`, `WARNING`, `ERROR` | `INFO` | Không | Không cho phép ghi bí mật ở bất kỳ mức nào |
| `APP_EXPORTS_ENABLED` | Boolean | `false` | Không | Cho phép nhận và xử lý yêu cầu xuất mới |
| `APP_DB_DSN_FILE` | Đường dẫn tuyệt đối tới tệp được cấp riêng | Không | Mọi vai trò | Chứa DSN; cả nội dung lẫn đường dẫn cấp thật không đưa vào mẫu công khai |
| `APP_DB_CONNECT_TIMEOUT_S` | Số nguyên 1–30, giây | `3` | Không | Ngân sách cho một lần kết nối, adapter chuyển sang tham số driver |
| `APP_DB_STATEMENT_TIMEOUT_MS` | Số nguyên 100–30000, mili giây | `1500` | Không | Giới hạn câu lệnh theo hợp đồng adapter database |
| `APP_DB_POOL_SIZE` | Số nguyên 1–20 | `5` | Không | Số kết nối cơ sở tối đa mỗi process có truy cập DB |
| `APP_DB_MAX_OVERFLOW` | Số nguyên 0–10 | `0` | Không | Số kết nối vượt pool mỗi process |
| `APP_BROKER_URL_FILE` | Đường dẫn tuyệt đối tới tệp được cấp riêng | Không | Dispatcher/worker khi bật xuất | URL broker; không dùng cho dữ liệu gốc |
| `APP_EXPORT_QUEUE` | Chuỗi đúng `desknotes.<APP_ENV>.exports.v1` | Không | Dispatcher/worker khi bật xuất | Tách queue theo môi trường và phiên bản hợp đồng |
| `APP_JOB_MAX_RETRIES` | Số nguyên 0–5 | `3` | Không | Số lần thử lại sau lần đầu tiên |
| `APP_JOB_TIMEOUT_S` | Số nguyên 5–300, giây | `30` | Không | Deadline của một lượt xử lý, không phải tổng thời gian mọi lần thử |
| `APP_RETRY_BASE_DELAY_S` | Số nguyên 1–10, giây | `2` | Không | Mốc cơ sở cho chính sách retry của tác vụ |

**Phân loại nhạy cảm:** các enum, số và nhãn trong bảng không phải bí mật. Nội dung hai tệp DSN/URL phải coi là bí mật vì có thể mang thông tin xác thực. Đường dẫn cấp thật và topology triển khai cũng chỉ chia sẻ cho người cần vận hành. Với bản tài liệu rộng hơn, dùng tên tham chiếu logic thay vì sao chép manifest riêng tư.

**Quan hệ chéo cần ghi rõ:**

- `APP_ROLE` phải khớp tiến trình: entrypoint worker không được nhận `APP_ROLE=api`.
- Nếu vai trò là dispatcher/worker và `APP_EXPORTS_ENABLED=true`, phải có cả broker file và queue; thiếu một trong hai thì không khởi động.
- API dùng outbox trong PostgreSQL, không trực tiếp gửi broker nên không bắt buộc broker file. CLI trong ví dụ chỉ nhập dữ liệu mẫu, không tạo yêu cầu xuất.
- Staging/production bắt buộc tắt debug. Không suy điều này từ mức log.
- Cùng môi trường phải dùng đúng namespace queue; có URL broker hợp lệ không đồng nghĩa được phép dùng queue môi trường khác.
- Tắt tính năng không xóa công việc đã lưu. Trước khi tắt dispatcher/worker, phải có quyết định drain hoặc tạm dừng backlog; không dùng cờ để bỏ quên tác vụ.

Tên `APP_DB_STATEMENT_TIMEOUT_MS` không phải biến PostgreSQL tự đọc. Adapter của dự án phải thực sự áp dụng nó trong transaction, kể cả sau khi lấy lại kết nối từ pool. Tương tự, `APP_EXPORT_QUEUE` phải được ánh xạ rõ sang cấu hình queue của Celery. Tài liệu bàn giao cần trỏ đến vị trí adapter hoặc cấu hình trong release, không chỉ có tên biến đẹp nhưng không ai sử dụng.

### 3.2. Mẫu cấu hình chỉ để đọc

Mẫu dưới đây dành cho vai trò worker ở môi trường demo. Hai giá trị bọc bằng `__...__` là **placeholder không hợp lệ có chủ đích**, không phải đường dẫn thật, mật khẩu hay URL có thể dùng. Không nạp mẫu này để khởi động dịch vụ.

```dotenv
# DeskNotes cfg-v1 — mau tai lieu, khong chua bi mat
APP_ENV=demo
APP_ROLE=worker
APP_CONFIG_REV=demo-cfg-07
APP_DEBUG=false
APP_LOG_LEVEL=INFO
APP_EXPORTS_ENABLED=true
APP_DB_DSN_FILE=__DB_DSN_FILE_PLACEHOLDER__
APP_DB_CONNECT_TIMEOUT_S=3
APP_DB_STATEMENT_TIMEOUT_MS=1500
APP_DB_POOL_SIZE=5
APP_DB_MAX_OVERFLOW=0
APP_BROKER_URL_FILE=__BROKER_URL_FILE_PLACEHOLDER__
APP_EXPORT_QUEUE=desknotes.demo.exports.v1
APP_JOB_MAX_RETRIES=3
APP_JOB_TIMEOUT_S=30
APP_RETRY_BASE_DELAY_S=2
```

Một mẫu an toàn phải nói rõ vì sao nó chưa chạy được và ai cấp giá trị còn thiếu. Trong hồ sơ bàn giao DeskNotes, nhóm nền tảng sở hữu việc cấp tệp chỉ đọc theo danh tính process; nhóm ứng dụng sở hữu schema, thông báo lỗi và ánh xạ adapter. Người nhận không cần được gửi nội dung bí mật qua tài liệu để hiểu cách cấu hình.

## 4. Chuyển chuỗi thành cấu hình có kiểm tra

Một lỗi phổ biến là dùng `bool(value)` cho Boolean lấy từ môi trường. Chuỗi `"false"` vẫn không rỗng nên cách đó cho kết quả `True`. Tài liệu nên nêu tập giá trị được chấp nhận, thay vì để mỗi module tự chuyển kiểu.

Đoạn Python sau là **minh họa thuần xử lý dữ liệu**, chỉ bao phủ bốn biến đầu vào cốt lõi. Nó nhận mapping do người gọi cung cấp, không đọc môi trường máy, không mở tệp và không tạo kết nối. Đây không phải loader đầy đủ cho bảng biến ở trên.

```python
from dataclasses import dataclass
from typing import Mapping


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class CoreSettings:
    environment: str
    role: str
    debug: bool
    pool_size: int


def read_core(values: Mapping[str, str]) -> CoreSettings:
    def text(name: str, default: str | None = None) -> str:
        value = values.get(name, default)
        if value is None or value == "" or value != value.strip():
            raise ConfigError(f"{name}: thieu hoac sai dinh dang")
        return value

    environment = text("APP_ENV")
    if environment not in {"demo", "test", "staging", "production"}:
        raise ConfigError("APP_ENV: gia tri khong duoc ho tro")

    role = text("APP_ROLE")
    if role not in {"api", "dispatcher", "worker", "cli"}:
        raise ConfigError("APP_ROLE: gia tri khong duoc ho tro")

    debug_text = text("APP_DEBUG", "false")
    if debug_text not in {"true", "false"}:
        raise ConfigError("APP_DEBUG: can true hoac false")
    debug = debug_text == "true"
    if environment in {"staging", "production"} and debug:
        raise ConfigError("APP_DEBUG: phai tat o moi truong nay")

    pool_text = text("APP_DB_POOL_SIZE", "5")
    if not pool_text.isascii() or not pool_text.isdecimal():
        raise ConfigError("APP_DB_POOL_SIZE: can so nguyen 1..20")
    pool_size = int(pool_text)
    if not 1 <= pool_size <= 20:
        raise ConfigError("APP_DB_POOL_SIZE: can so nguyen 1..20")

    return CoreSettings(environment, role, debug, pool_size)


# Fixture de doc va doi chieu, khong phai moi truong dang chay.
fixture = {
    "APP_ENV": "demo",
    "APP_ROLE": "api",
    "APP_DEBUG": "false",
    "APP_DB_POOL_SIZE": "5",
}
# Ket qua mong doi khi ap dung read_core vao fixture:
# CoreSettings(environment='demo', role='api', debug=False, pool_size=5)
```

Phần loader đầy đủ còn phải kiểm tra toàn bộ bảng biến, biến lạ `APP_`, revision, điều kiện broker, queue, placeholder và chính sách tệp bí mật. Với tệp bí mật, đặc tả cần nói rõ: cách kiểm tra quyền đọc, giới hạn kích thước, có cho phép một newline cuối tệp hay không, thiếu/rỗng xử lý ra sao và cách tránh đưa nội dung vào ngoại lệ. DeskNotes quy định tệp UTF-8 một dòng, cho phép bỏ đúng một dấu xuống dòng cuối, không tự xóa khoảng trắng khác, thiếu hoặc rỗng thì dừng khởi động. Không ghi nội dung tệp vào log khi kiểm tra thất bại.

Đừng hứa “cấu hình hợp lệ nghĩa là kết nối được”. Cần phân biệt ba mức:

1. **Hợp lệ tĩnh:** đúng tên, kiểu, miền giá trị, quan hệ chéo.
2. **Đầu vào được cấp đúng:** tệp cần thiết tồn tại và đọc được bởi đúng process.
3. **Phụ thuộc sẵn sàng:** dịch vụ tương thích, quyền và schema đáp ứng hợp đồng.

Bài học này chỉ dùng dữ kiện cho mức thứ nhất và mô tả hai mức còn lại. Việc nghiệm thu một hệ thống thật phải có quy trình được phép riêng, trong môi trường sở hữu; không suy kết quả từ các fixture của bài.

## 5. Ghi hợp đồng dịch vụ phụ trợ, không chỉ tên sản phẩm

### 5.1. Bản đồ phụ thuộc theo vai trò

```mermaid
flowchart LR
    API["API ASGI"] -->|"Transaction yêu cầu và outbox"| DB["PostgreSQL: dữ liệu gốc"]
    CLI["CLI nhập dữ liệu mẫu"] --> DB
    DB -->|"Đọc outbox chưa chuyển"| DSP["Dispatcher"]
    DSP -->|"Gửi task exports-v1"| QUEUE["Redis: queue theo môi trường"]
    QUEUE -->|"Giao hoặc giao lại"| WORKER["Worker Celery"]
    WORKER -->|"Đọc ghi chú, ghi trạng thái và kết quả"| DB
```

Các cạnh biểu diễn luồng dữ liệu theo hợp đồng, không phải địa chỉ kết nối hay yêu cầu thao tác với dịch vụ. Bản văn dưới đây giữ cách nhìn rút gọn theo vai trò:

```text
API --------> PostgreSQL: notes, export_requests, outbox
                              ^               |
                              |          dispatcher
                              |               |
                              |            Redis queue
                              |               |
                              +------------ worker
CLI --------> PostgreSQL: du lieu mau
```

API chỉ trả lời đã nhận yêu cầu xuất sau khi transaction lưu yêu cầu và outbox thành công. Dispatcher chuyển từng outbox event sang queue. Worker ghi kết quả và trạng thái vào PostgreSQL. Redis không phải nơi duy nhất giữ thông tin “cần xuất gì”. Sơ đồ này giải thích vì sao API không cần thông tin broker và vì sao có thể đối soát công việc sau gián đoạn broker.

### 5.2. Mẫu hợp đồng PostgreSQL

| Mục | Nội dung hợp đồng DeskNotes |
|---|---|
| Vai trò dữ liệu | Nguồn dữ liệu gốc cho ghi chú, yêu cầu, outbox và kết quả |
| Giao diện | Driver PostgreSQL được khóa theo release; DSN do bộ cấp bí mật cung cấp |
| Định danh dữ liệu | Database/schema và revision migration ghi trong hồ sơ môi trường, không đoán từ tên ứng dụng |
| Quyền runtime | API/CLI chỉ quyền bảng cần dùng; dispatcher truy cập outbox; worker truy cập yêu cầu và kết quả; không dùng quyền superuser |
| Quyền migration | Danh tính riêng; một bước triển khai có kiểm soát, không mọi worker tự migration khi khởi động |
| Bảo mật truyền tải | Staging/production yêu cầu xác thực máy chủ theo chính sách TLS; bộ CA được quản lý theo release vận hành |
| Giới hạn | Connect timeout 3 giây; statement timeout 1500 ms theo cấu hình mẫu; pool tính trên từng process |
| Tương thích | Release ví dụ yêu cầu schema `db-contract-v3`; chỉ đánh dấu sẵn sàng nếu schema thuộc tập phiên bản release hỗ trợ |
| Khi lỗi | Không ghi thay vào SQLite, không tạo schema mới để che lỗi; thao tác cần DB trả lỗi có kiểm soát |
| Sao lưu | PostgreSQL nằm trong phạm vi sao lưu; mục tiêu phục hồi và bằng chứng diễn tập phải do chủ dịch vụ chốt, không tự ghi “không mất dữ liệu” |
| Chủ trách nhiệm | Nhóm ứng dụng sở hữu schema/adapter; nhóm dữ liệu sở hữu cấp quyền, dung lượng, sao lưu và phục hồi |

Với driver dựa trên libpq, `sslmode=verify-full` vừa kiểm tra chuỗi chứng chỉ tin cậy vừa đối chiếu hostname; chỉ ghi “bật SSL” chưa mô tả cùng mức kiểm tra. Chính sách cụ thể còn phải khớp driver thực tế, CA và hạ tầng xác thực của dự án. Xem [PostgreSQL: tham số kết nối `sslmode`](https://www.postgresql.org/docs/16/libpq-connect.html#LIBPQ-CONNECT-SSLMODE).

Cần ghi rõ các tham số DSN và tham số do adapter cấp có được trùng nhau không. DeskNotes yêu cầu một nguồn có thẩm quyền cho timeout, không để DSN và biến ứng dụng đưa hai giá trị trái nhau rồi phụ thuộc ngẫu nhiên vào driver. Không sao chép toàn bộ DSN vào biên bản để giải thích sự khác biệt.

### 5.3. Ngân sách kết nối phải tính toàn hệ thống

Giả sử hồ sơ giả lập có:

- Hai replica API, mỗi replica hai process: tổng cộng bốn process.
- Hai process worker và một process dispatcher.
- Mỗi process dùng pool tối đa 5, overflow 0.
- Ngân sách dành cho ứng dụng là 40 kết nối, chưa gồm phần dành riêng cho quản trị và migration.

Giới hạn cấu hình là:

```text
(4 process API + 2 worker + 1 dispatcher) × (5 + 0) = 35 ket noi
Du dia trong ngan sach ung dung: 40 - 35 = 5 ket noi
```

Nếu cho phép thêm một CLI đồng thời với pool 5 thì đạt 40. Nếu tăng API từ hai lên ba replica mà giữ các thành phần khác, tổng thành chín process, tức 45 kết nối, vượt ngân sách 5 trước cả khi có CLI. Đây là giới hạn cấu hình, không phải khẳng định mọi kết nối luôn mở.

Tài liệu phải ghi số process thực sự sở hữu pool, kể cả process con của worker, và số phiên bản cũ/mới cùng tồn tại khi rolling deploy. Một thay đổi “chỉ tăng số worker” có thể vi phạm hợp đồng database. Không tính riêng một container rồi bỏ quên các replica.

### 5.4. Mẫu hợp đồng Redis và tác vụ nền

| Mục | Nội dung hợp đồng DeskNotes |
|---|---|
| Vai trò | Broker cho task xuất tóm tắt, không phải cache và không phải nguồn dữ liệu gốc |
| Thành phần dùng | Dispatcher gửi, worker nhận; API không truy cập trực tiếp |
| Kết nối | Tham chiếu tệp broker URL theo môi trường; ACL và TLS do nhóm nền tảng cấp đúng danh tính |
| Tên queue | `desknotes.<APP_ENV>.exports.v1`, ví dụ demo là `desknotes.demo.exports.v1` |
| Tên task | `desknotes.exports.generate.v1` được producer và worker cùng biết |
| Dữ liệu nghiệp vụ | JSON chỉ mang `schema_version`, `job_id`, `note_id`; worker đọc nội dung từ DB |
| Dữ liệu bền vững | Trạng thái và kết quả ở DB; không cấu hình result backend Redis trong ví dụ |
| Giao nhận | Thiết kế phải chịu được gửi/làm lại; không tuyên bố exactly-once |
| Chống trùng | `job_id` duy nhất trong DB; cập nhật trạng thái có điều kiện/transaction, không chỉ “kiểm tra rồi ghi” tách rời |
| Retry | Lỗi tạm thời được thử lại tối đa 3 lần sau lần đầu; lỗi schema/quyền không retry vô hạn |
| Quá hạn | Deadline mỗi lượt 30 giây; timeout I/O bên trong phải hữu hạn và nằm trong ngân sách |
| Thất bại cuối | Ghi trạng thái `failed` và mã lỗi đã làm sạch trong DB; có hàng công việc chờ người vận hành xem xét, không giả định broker tự tạo dead-letter queue |
| Dung lượng | Có chủ sở hữu theo dõi độ dài queue, tuổi công việc cũ nhất và pending outbox; không dùng chính sách cache tùy ý loại bỏ message |

Celery có tùy chọn `acks_late` để xác nhận sau khi task trả về, nhưng yêu cầu thiết kế idempotent và có các tình huống kết thúc process vẫn được xác nhận. Vì vậy không dùng một cờ này để cam kết “không thể mất hoặc trùng việc”; thời điểm ack, retry và phục hồi là các mục riêng cần bàn giao. Xem [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

Payload nghiệp vụ giả lập dưới đây là **kwargs do lớp ứng dụng chuyển cho task**, không phải toàn bộ wire message của Celery và không phải nội dung để gửi trực tiếp vào Redis:

```json
{
  "schema_version": 1,
  "job_id": "demo-job-001",
  "note_id": "demo-note-004"
}
```

Hợp đồng `v1` quy định cả ba trường bắt buộc; phiên bản phải là số nguyên `1`; hai ID là chuỗi không rỗng; trường không biết bị từ chối. Không có nội dung ghi chú hay bí mật trong payload. Khi cần thêm trường tùy chọn, phải thay đổi quy tắc chấp nhận trước hoặc phát hành hợp đồng mới; không thêm trường rồi cho rằng worker cũ chắc chắn bỏ qua.

Đối với lỗi tạm thời, lịch retry giả định là 2, 4, 8 giây sau ba lần thất bại đầu. Với cấu hình mẫu, tối đa bốn lượt xử lý là 120 giây và tổng chờ chủ động là 14 giây. **134 giây không phải thời hạn hoàn tất cam kết**, vì còn thời gian nằm queue và gián đoạn dịch vụ. Nếu triển khai thêm jitter hoặc cơ chế giao lại của broker, tài liệu phải cập nhật cách tính thay vì giữ con số này như một SLA.

Outbox giải quyết khoảng trống giữa commit DB và ý định gửi message, nhưng không tự biến hai hệ thống thành một transaction. Nếu dispatcher gửi thành công rồi chưa kịp đánh dấu outbox, lần sau có thể gửi lại. Worker phải xử lý trùng an toàn. Nếu broker mất message sau đó, cơ chế đối soát từ yêu cầu chưa hoàn tất trong DB và chính sách phát lại có giới hạn phải được mô tả; không mặc định “có outbox là không cần phục hồi”.

## 6. Bàn giao hành vi khi phụ thuộc lỗi và cách quan sát

Tài liệu không chỉ mô tả trạng thái tốt. Người nhận cần biết khi nào dừng khởi động, khi nào nhận ít chức năng hơn và khi nào phải giữ nguyên dữ liệu để điều tra.

| Tình huống giả lập | Hành vi DeskNotes yêu cầu | Bằng chứng không nhạy cảm |
|---|---|---|
| Boolean sai hoặc thiếu tệp cấu hình bắt buộc | Dừng trước khi phục vụ; báo tên biến và loại lỗi | Mã `CONFIG_INVALID`, revision cấu hình |
| DB không sẵn sàng | Các vai trò cần DB chưa được đánh dấu sẵn sàng | Trạng thái phụ thuộc và loại lỗi đã làm sạch |
| Broker gián đoạn, DB còn hoạt động | API tiếp tục ghi chú; chỉ nhận yêu cầu xuất nếu backlog còn trong ngưỡng được duyệt; dispatcher giữ outbox | Tuổi outbox, số pending, trạng thái degraded của chức năng xuất |
| Worker không chạy | Không báo yêu cầu xuất là đã hoàn tất | Tuổi job chưa xử lý và số worker theo hồ sơ vận hành |
| Worker gặp payload sai phiên bản | Không retry cùng payload vô hạn; ghi nhận lỗi hợp đồng | Mã lỗi và ID giả danh/phù hợp chính sách log |
| Task được giao lại | Không sinh hai kết quả có tác dụng phụ cho cùng `job_id` | Trạng thái deduplication và kết quả DB |
| Chạm giới hạn pool | Chờ hữu hạn rồi trả lỗi có kiểm soát; không mở kết nối vô hạn | Số timeout lấy kết nối, dung lượng pool |

Ngưỡng backlog là một tham số vận hành cần được chốt trước khi đưa tính năng xuất vào sử dụng; bài không bịa một ngưỡng sản xuất. Nếu hồ sơ bàn giao chưa có ngưỡng hoặc chưa mô tả cổng chặn nhận yêu cầu, đó là thiếu sót cần xử lý, không phải bằng chứng hệ thống chịu tải tốt.

Phân biệt **liveness** của process với **readiness** của vai trò. Đừng coi một phản hồi HTTP “còn sống” là bằng chứng worker xử lý được công việc. Ngược lại, broker tạm gián đoạn không nên khiến cơ chế liveness liên tục khởi động lại một API vốn không cần broker trực tiếp. Khi nghiệm thu thật, tiêu chí readiness phải dựa trên khả năng cần thiết của từng vai trò và chính sách suy giảm đã thống nhất.

Bản tóm tắt cấu hình hiệu lực chỉ nên chứa danh sách trường cho phép:

```json
{
  "event": "configuration_loaded",
  "contract": "cfg-v1",
  "config_revision": "demo-cfg-07",
  "environment": "demo",
  "role": "worker",
  "debug": false,
  "database_configured": true,
  "broker_configured": true
}
```

Đây là fixture, không phải log thu từ hệ thống. Không ghi toàn bộ `os.environ`, DSN, nội dung tệp bí mật hay exception thô có chứa URL. Cờ `configured=true` chỉ nói đầu vào đã được cấp và kiểm tra theo loader, **không khẳng định kết nối thành công**. Tránh tạo fingerprint bằng cách băm bí mật; một revision không nhạy cảm từ bộ triển khai đủ để đối chiếu thay đổi.

## 7. Thay đổi cấu hình và bàn giao quyền sở hữu

### 7.1. Ma trận thay đổi

| Thay đổi | Cần làm rõ trước khi áp dụng | Cách áp dụng theo quy ước ví dụ |
|---|---|---|
| Tăng pool | Ngân sách DB, replica, rolling overlap và CLI | Cập nhật revision rồi tạo lại process có dùng DB |
| Đổi bí mật DB | Chủ sở hữu, thời gian chồng lấn quyền nếu có, cách thu hồi cũ | Cấp tệp phiên bản mới, tạo lại process, xác nhận rồi thu hồi cũ |
| Đổi tên queue | Producer/consumer nào còn dùng tên cũ, backlog ở đâu | Kế hoạch chuyển tiếp hoặc drain có phê duyệt; không chỉ đổi một biến |
| Đổi schema payload | Worker cũ có hiểu không, có task còn chờ không | Consumer tương thích trước producer hoặc tách queue/phiên bản |
| Đổi schema DB | Release cũ có tiếp tục đọc/ghi khi rolling deploy không | Migration có kiểm soát, ưu tiên thay đổi tương thích chuyển tiếp |
| Tắt chức năng xuất | Xử lý yêu cầu đã nhận thế nào | Dừng nhận mới, drain hoặc tạm dừng có ghi nhận, không xóa backlog |

Rollback cấu hình không nhất thiết rollback dữ liệu được tạo dưới cấu hình mới. Một migration phá tương thích hoặc đổi ý nghĩa message cần kế hoạch dữ liệu riêng. Đối với bí mật đã thu hồi, đưa revision cũ trở lại không làm nó có hiệu lực; người vận hành phải theo quy trình cấp lại được cho phép, không lấy bản sao từ log hay tài liệu cũ.

### 7.2. Một biên bản bàn giao ngắn nhưng có thể kiểm chứng

Biên bản giả lập có thể dùng khung sau:

```text
Ung dung: DeskNotes
Release: demo-release-12
Hop dong cau hinh: cfg-v1
Revision gia tri: demo-cfg-07
Hop dong DB: db-contract-v3
Hop dong task: exports-v1
Danh sach vai tro: api / dispatcher / worker / cli
Dependency versions: lay tu lockfile cua release, chua xac nhan trong fixture
Secret references: nhan logic do nhom nen tang quan ly, khong co gia tri
Chu so huu schema/loader: nhom ung dung
Chu so huu dich vu/bi mat: nhom nen tang va nhom du lieu
Bang chung: doi chieu fixture tinh; CHUA co nghiem thu ket noi
Ton dong: can chot nguong backlog va muc tieu phuc hoi
```

Dòng “chưa xác nhận” có giá trị hơn một dấu hoàn tất không có bằng chứng. Bản release thật phải thay các mục còn thiếu bằng dữ liệu đã được người có trách nhiệm xác nhận trước khi nghiệm thu. Người nhận cũng cần biết nơi tìm lockfile, manifest, hợp đồng schema và quy trình sự cố trong kho tài liệu được phép truy cập; không nhúng liên kết riêng tư hoặc bí mật vào bản chia sẻ rộng.

## 8. Sản phẩm mẫu: biên bản rà soát cấu hình đầu-cuối

### 8.1. Đầu vào và phạm vi kết luận

Nhóm sở hữu DeskNotes chuẩn bị bàn giao hồ sơ của `demo-release-12` cho người nhận vận hành. Người rà soát được cấp **bản mẫu tĩnh** tại mục 3.2, hai bảng hợp đồng tại mục 5, ngân sách 40 kết nối với bảy process tại mục 5.3 và khung biên bản tại mục 7.2. Không có tệp bí mật, manifest đang chạy hay bằng chứng kết nối. Mục tiêu là tạo một **biên bản đủ thông tin để quyết định bước tiếp theo**, không phải làm mẫu cấu hình chạy được.

Quy trình đọc đầu-cuối gồm: xác định release và vai trò worker; đối chiếu 16 biến với schema; ghi nhận hai placeholder không hợp lệ; tính ngân sách pool toàn hệ thống; kiểm tra queue và payload theo hợp đồng; cuối cùng xuất kết luận tách riêng kiểm tra tĩnh với nghiệm thu triển khai. Hai placeholder vẫn giữ nguyên vì không có lý do đưa bí mật hoặc đường dẫn thật vào sản phẩm bàn giao này.

### 8.2. Sản phẩm đầu ra hoàn chỉnh

JSON sau là **biên bản giả lập đã điền đủ cho lượt rà soát tĩnh**, không phải cấu hình nạp vào ứng dụng. Các khóa trong biên bản chỉ là trường báo cáo; chúng không bổ sung biến `APP_` hay thay thế schema `cfg-v1`.

```json
{
  "application": "DeskNotes",
  "release": "demo-release-12",
  "review_scope": "static_documentation_only",
  "configuration": {
    "contract": "cfg-v1",
    "revision": "demo-cfg-07",
    "environment": "demo",
    "role": "worker",
    "debug": false,
    "exports_enabled": true,
    "db_secret_input": "__DB_DSN_FILE_PLACEHOLDER__",
    "broker_secret_input": "__BROKER_URL_FILE_PLACEHOLDER__",
    "source_policy": "process_environment_then_documented_defaults",
    "reload_policy": "restart_required"
  },
  "dependencies": {
    "database_contract": "db-contract-v3",
    "task_contract": "exports-v1",
    "queue": "desknotes.demo.exports.v1",
    "task_name": "desknotes.exports.generate.v1",
    "payload_fixture": {
      "schema_version": 1,
      "job_id": "demo-job-001",
      "note_id": "demo-note-004"
    },
    "result_store": "PostgreSQL",
    "duplicate_rule": "one_business_result_per_job_id",
    "retry_delays_s": [2, 4, 8],
    "attempt_deadline_s": 30
  },
  "capacity_review": {
    "processes_with_pool": 7,
    "pool_size_per_process": 5,
    "max_overflow_per_process": 0,
    "configured_upper_bound": 35,
    "application_budget": 40,
    "remaining_for_additional_processes": 5,
    "scope": "baseline_without_cli_or_rolling_overlap"
  },
  "owners": {
    "schema_loader_and_adapters": "application_team",
    "secret_delivery_and_broker": "platform_team",
    "database_permissions_backup_and_restore": "data_team"
  },
  "evidence": {
    "queue_namespace_matches": true,
    "payload_fixture_matches": true,
    "baseline_capacity_within_budget": true,
    "full_configuration_valid": false,
    "secret_files_verified": false,
    "live_connections_verified": false
  },
  "decision": "BLOCKED_FOR_DEPLOYMENT_ACCEPTANCE",
  "open_items": [
    "Replace placeholders through the approved secret delivery process",
    "Confirm dependency versions from the release lockfile",
    "Agree backlog admission limits and recovery objectives",
    "Complete separately authorized deployment acceptance evidence"
  ]
}
```

Người nhận đọc biên bản cùng bảng biến ở mục 3 và hợp đồng ở mục 5, nên không phải suy giá trị mặc định hoặc quyền runtime từ tên sản phẩm. `false` trong hai trường `verified` nghĩa là **chưa có bằng chứng trong phạm vi này**, không phải đã thử và xác nhận dịch vụ hỏng. Quyết định chặn nghiệm thu là kết quả đúng của đầu vào chưa đủ, không phải lỗi của người rà soát.

### 8.3. Lý do thiết kế và nhánh ngoại lệ

1. **Tách hợp đồng với bộ giá trị:** `cfg-v1` định danh schema, còn `demo-cfg-07` định danh bộ giá trị. Có thể thay pool trong cùng schema nhưng vẫn phải tăng revision để lần bàn giao sau đối chiếu đúng thay đổi.
2. **Tách bằng chứng theo mức:** queue đúng, payload đúng và 35 không vượt 40 chỉ là kết quả đọc hồ sơ. Không nâng chúng thành kết luận tệp bí mật đọc được hoặc DB sẵn sàng; nhờ đó báo cáo không tạo dấu nghiệm thu giả.
3. **Giữ trách nhiệm và ranh giới bí mật:** biên bản giữ nhãn placeholder cùng đội cấp phát, không có DSN, thông tin xác thực hay đường dẫn cấp thật. Người tiếp nhận biết ai giải quyết tồn đọng mà không cần nhận bản sao bí mật.
4. **Giới hạn kết luận tài nguyên:** 35 chỉ áp dụng cho bảy process nền đã nêu. CLI hoặc rolling overlap làm thay đổi phép tính nên phải mở lại rà soát ngân sách, không tận dụng dư địa 5 cho nhiều thay đổi đồng thời.

**Nhánh ngoại lệ độc lập:** Nếu một bản fixture khác chỉ đổi queue thành `desknotes.production.exports.v1` nhưng giữ `APP_ENV=demo`, người rà soát đặt `queue_namespace_matches=false`, bổ sung tồn đọng sai namespace và vẫn chặn nghiệm thu. Sửa lại nhãn queue trong bản mẫu giúp tiêu chí này đạt, nhưng **không** xóa các tồn đọng placeholder, phiên bản dependency hay bằng chứng dịch vụ.

Các tiêu chí chấp nhận của sản phẩm tài liệu là:

| Given | When | Then |
|---|---|---|
| Chỉ có mẫu tại mục 3.2 | Rà soát đầu vào worker bật xuất | Báo rõ cả hai placeholder không dùng được; không thử mở tệp |
| Bảy process, pool 5, overflow 0 | Đối chiếu ngân sách 40 | Ghi 35 kết nối và dư địa 5 cho đúng phạm vi nền |
| Chưa có chứng cứ triển khai | Kết thúc lượt rà soát tĩnh | Giữ kết luận chặn nghiệm thu và danh sách chủ sở hữu/tồn đọng |
| Queue khác môi trường | Đối chiếu namespace | Ghi riêng lỗi queue; không cho rằng DB hợp lệ sẽ bù được |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có `APP_ENV` trong `.env` nên đánh dấu đã cấp cho Python | Nhầm đầu vào nội suy Compose với môi trường container; process có thể thiếu biến bắt buộc | Ghi riêng nguồn nội suy và trường `environment`/`env_file` của service; đối chiếu manifest được bàn giao, không suy từ riêng `.env` |
| Dùng `bool("false")` để tắt debug | Chuỗi không rỗng cho `True`, có thể bật debug trái chính sách | Chỉ nhận `true`/`false`, chuyển bằng phép so sánh với `"true"`; từ chối rỗng hoặc sai chữ hoa theo schema |
| Đánh dấu mẫu chứa `__DB_DSN_FILE_PLACEHOLDER__` là triển khai được | Placeholder chỉ là ký hiệu tài liệu, không phải tệp đã cấp; bỏ qua nó làm sai kết luận kiểm tra | Giữ mẫu được gắn nhãn không dùng để chạy; ghi tồn đọng cấp tệp theo danh tính và không đưa giá trị bí mật vào biên bản |
| Lấy pool 5 của một process làm giới hạn cả ứng dụng | Bỏ qua replica, worker, dispatcher và overlap; tổng có thể vượt ngân sách DB | Liệt kê process sở hữu pool rồi tính tổng `process × (pool + overflow)` theo từng nhóm; rà lại khi đổi số process |
| Ghi `database_configured=true` là “DB sẵn sàng” | Cấp đầu vào và khả năng truy cập DB là hai mức bằng chứng khác nhau; readiness bị báo xanh giả | Tách `configured`, bằng chứng cấp tệp và readiness của vai trò; ghi rõ chưa nghiệm thu kết nối trong fixture |
| Cam kết outbox hoặc `acks_late` sẽ loại bỏ mọi tác vụ trùng | Khoảng dừng giữa gửi và đánh dấu có thể khiến gửi lại; hiệu ứng nghiệp vụ bị lặp | Ghi chính sách idempotency theo `job_id`, ràng buộc/cập nhật nguyên tử và cách đối soát; không mô tả là exactly-once |
| Dùng queue production cho worker demo vì broker URL đã hợp lệ | Kiểm tra cú pháp kết nối không kiểm tra quan hệ với môi trường; công việc bị trộn namespace | Đối chiếu `APP_EXPORT_QUEUE` với đúng `desknotes.<APP_ENV>.exports.v1`; sai thì chặn cấu hình dù các biến khác hợp lệ |

## Bài thực hành

Không thực hiện kết nối, tạo tài khoản, gửi tác vụ hoặc chạy code. Dùng đúng quy tắc DeskNotes đã nêu để phân tích các ca độc lập dưới đây.

### Đề bài

**Bài 1 (Ca A) — Giá trị và mặc định**

```text
APP_ENV=production
APP_ROLE=api
APP_CONFIG_REV=case-a
APP_DEBUG=false
APP_DB_POOL_SIZE=8
APP_EXPORTS_ENABLED=false
```

Hồ sơ chỉ chứa các dòng trên, không có tệp bí mật được cấp. Hãy xác định cấu hình có đủ để API khởi động không; `APP_DEBUG` phải là kiểu gì sau chuyển đổi? Nếu chỉ dùng `bool("false")` thì sai ở đâu?

**Bài 2 (Ca B) — Phụ thuộc theo vai trò**

Một worker có `APP_ENV=demo`, bật xuất, DB file được ghi là “đã cấp theo danh tính worker”, nhưng không có broker file. Queue được ghi là `desknotes.production.exports.v1`. Tìm hai lỗi hợp đồng độc lập; việc DB file đã được cấp có giải quyết chúng không?

**Bài 3 (Ca C) — Retry và trùng tác vụ**

Dispatcher đã gửi `demo-job-001` nhưng dừng trước khi đánh dấu outbox. Worker đã lưu kết quả cho ID này. Sau đó cùng task được đưa tới worker lần nữa. Hãy mô tả trạng thái mong đợi và cho biết có nên tạo thêm một kết quả chỉ vì có message mới hay không.

**Bài 4 (Ca D) — Tài nguyên và bằng chứng**

Giữ pool 5, overflow 0. Có ba replica API, mỗi replica hai process, hai worker và một dispatcher. Ngân sách ứng dụng vẫn là 40, không có CLI. Tính giới hạn kết nối và phần vượt. Một dòng `database_configured=true` có chứng minh hệ thống đủ kết nối hay không? Sau đó đề xuất một giá trị pool chung thuộc miền schema để đưa cấu hình nền về trong ngân sách mà không giảm số process. Ghi thêm ít nhất hai điều kiện phải rà soát trước khi chấp nhận thay đổi; chỉ lập phương án trên giấy, không áp dụng vào hệ thống.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

- **Bài 1 (Ca A):** Chưa đủ. `APP_DB_DSN_FILE` bắt buộc cho API nhưng chưa có. `APP_DEBUG` phải chuyển thành Boolean `False`; `bool("false")` lại là `True` vì kiểm tra độ rỗng của chuỗi. Các trường hợp hợp lệ riêng lẻ không bù cho biến bắt buộc bị thiếu.
- **Bài 2 (Ca B):** Thiếu broker file cho worker đang bật xuất; queue sai môi trường. Queue đúng phải là `desknotes.demo.exports.v1`. Có DB file không cấp quyền hay cấu hình broker và cũng không sửa được namespace queue. Không thể từ ghi chú “đã cấp” suy luôn kết nối DB thành công.
- **Bài 3 (Ca C):** Kết quả đã hoàn tất cho cùng `job_id` phải được nhận biết bằng ràng buộc và cập nhật nguyên tử trong DB; không sinh thêm hiệu ứng nghiệp vụ. Ghi nhận giao lại theo chính sách quan sát. Outbox có thể dẫn đến gửi trùng nên consumer phải chịu được trùng, không dựa vào số message để đếm số yêu cầu duy nhất.
- **Bài 4 (Ca D):** `(3 × 2 + 2 + 1) × 5 = 45`, vượt 5 kết nối. Chưa tính rolling overlap nếu có. Cờ cấu hình không đo khả năng kết nối, dung lượng thực tế hay quyền DB. Một phương án tĩnh là pool 4, overflow 0: chín process cho giới hạn 36, còn dư 4 và vẫn nằm trong miền 1–20. Trước khi chấp nhận cần tính cả rolling overlap/CLI có thể đồng thời và đánh giá ảnh hưởng giảm pool tới thời gian chờ theo quy trình riêng được phép. Ngoài ra phải ghi revision mới và kế hoạch tạo lại process; phép tính 36 không tự chứng minh đáp ứng tải hoặc readiness.

</details>

## Câu hỏi tự kiểm tra

1. `cfg-v1` và `demo-cfg-07` mô tả hai thứ gì khác nhau? Có thể thay một giá trị mà không đổi schema không?
2. Vì sao tài liệu phải mô tả hai tầng ưu tiên cấu hình thay vì chỉ nói “biến môi trường luôn thắng”?
3. Tài liệu đã có tên biến `_FILE`; có cần chép nội dung tệp bí mật để bàn giao đủ không? Nên ghi gì thay thế?
4. Vì sao tổng 134 giây tính từ deadline và lịch retry không phải thời hạn hoàn tất của một yêu cầu xuất?
5. Điều gì làm cho việc đưa revision cấu hình cũ trở lại không đủ để rollback sau migration phá tương thích hoặc thu hồi bí mật?
6. Vì sao API có thể không cần broker file trong khi worker bật xuất lại bắt buộc có, dù cả hai cùng dùng DB?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `cfg-v1` là phiên bản hợp đồng cấu hình; `demo-cfg-07` là revision của bộ giá trị được cấp. Có thể đổi giá trị trong miền cho phép mà giữ hợp đồng, nhưng cần revision giá trị mới để truy vết chính xác lần triển khai.
2. Bộ triển khai quyết định đầu vào tới process, còn loader quyết định chuyển chúng thành settings. Một biến dùng nội suy chưa chắc được cấp cho container; vì vậy một thứ tự chung không giải thích được cả hai tầng.
3. Không. Chép nội dung làm lộ bí mật và tạo bản sao dễ lỗi thời. Ghi nhãn tham chiếu logic, đội cấp phát, danh tính được đọc, quy tắc định dạng và hành vi khi thiếu; bản chia sẻ rộng không chứa đường dẫn cấp thật.
4. Con số đó chỉ cộng tối đa bốn lượt 30 giây và các khoảng chờ 2, 4, 8 giây của chính sách giả lập. Nó không gồm thời gian nằm queue, gián đoạn và cơ chế giao lại khác, nên không đủ làm SLA.
5. Dữ liệu/schema có thể không còn tương thích với mã cũ và bí mật đã thu hồi không tự hợp lệ trở lại. Cần kế hoạch dữ liệu tương thích và quy trình cấp lại được phép, không chỉ đổi một nhãn revision.
6. API ghi yêu cầu và outbox trong transaction DB; dispatcher mới gửi sang broker. Worker cần nhận message để xử lý nên điều kiện phụ thuộc theo vai trò khác nhau; việc cùng dùng DB không khiến mọi vai trò phải có cùng đầu vào broker.

</details>

## Checklist trước khi xuất bản

Dùng các câu hỏi này để phát hiện thiếu sót của tài liệu, không dùng chúng thay cho bằng chứng triển khai thật:

- [ ] Ghi rõ release, phiên bản hợp đồng, revision giá trị và danh sách vai trò để người nhận xác định đúng phạm vi.
- [ ] Đối chiếu từng biến với tên, kiểu, đơn vị, mặc định/điều kiện bắt buộc, thành phần tiêu thụ và quy tắc áp dụng thay đổi.
- [ ] Có quy tắc riêng cho thiếu, rỗng, Boolean sai và biến lạ; ghi nguồn nạp triển khai tách với nguồn nạp ứng dụng.
- [ ] Mẫu chỉ chứa placeholder được gắn nhãn không dùng để chạy; không có bí mật hoặc đường dẫn cấp thật.
- [ ] Chỉ rõ ánh xạ tùy chọn ứng dụng sang driver, framework tác vụ và cấu hình máy chủ trong release; đánh dấu phần chưa xác nhận thay vì đoán.
- [ ] Hợp đồng DB phân biệt quyền runtime/migration, tập schema hỗ trợ, timeout và chủ sở hữu sao lưu/phục hồi; phép tính pool bao gồm mọi nhóm process và trường hợp overlap dự kiến.
- [ ] Hợp đồng broker có producer/consumer, queue đúng môi trường, task name, schema payload, chống trùng, retry và hành vi khi thất bại cuối.
- [ ] Có quyết định cụ thể cho DB lỗi, broker lỗi, worker dừng, payload sai và task trùng; ngưỡng backlog chưa chốt được ghi thành tồn đọng chặn nghiệm thu liên quan.
- [ ] Log/biên bản dùng danh sách trường cho phép, không có giá trị bí mật; phân biệt kết quả đọc fixture, cấp đầu vào và readiness thực tế.
- [ ] Ma trận thay đổi queue, schema, pool và bí mật ghi chủ sở hữu, thành phần cần đổi, cách áp dụng và giới hạn rollback.

## Kết luận

Bàn giao cấu hình là bàn giao **cách hệ thống được quyết định và ràng buộc**, không phải chuyển một tệp chứa các giá trị đang dùng. Một bảng biến có kiểu và điều kiện, một sơ đồ phụ thuộc theo vai trò, cùng hợp đồng dữ liệu và hành vi lỗi sẽ giúp người nhận vận hành có căn cứ. Giữ bí mật ở cơ chế cấp riêng, giữ các số liệu giả lập được gắn nhãn và chỉ đánh dấu điều đã có bằng chứng. Nhờ đó tài liệu Python tiếp tục hữu ích khi ứng dụng mở rộng từ CLI sang API và tác vụ nền, thay vì trở thành bản chụp cấu hình mau lỗi thời.

## Tài liệu tham khảo

- [Python 3.12: `os.getenv` và `os.environ`](https://docs.python.org/3.12/library/os.html#os.getenv): Tra cứu cách Python biểu diễn môi trường tiến trình và trả giá trị chuỗi/mặc định; làm cơ sở mô tả loader, không thay thế schema của dự án.
- [Docker Compose: Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): Tra cứu nội suy, nguồn giá trị và biểu thức yêu cầu biến để tài liệu không nhầm `.env` với đầu vào Python.
- [Docker Compose: Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): Tra cứu cách cấp biến cho container qua `environment` và `env_file`, phục vụ đối chiếu tầng triển khai.
- [PostgreSQL 16: libpq connection parameters](https://www.postgresql.org/docs/16/libpq-connect.html#LIBPQ-CONNECT-SSLMODE): Tra cứu ý nghĩa `sslmode`, nhất là `verify-full`, khi mô tả hợp đồng kết nối và xác thực máy chủ.
- [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): Tra cứu xác nhận task, `acks_late`, idempotency và retry để ghi hợp đồng giao nhận; bản triển khai phải đối chiếu đúng phiên bản khóa theo release.
