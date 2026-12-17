# Quản lý secret, tránh ghi vào Git và hạn chế xuất hiện trong log

> **Trọng tâm bài học:** kiểm soát toàn bộ đường đi của secret từ nguồn cấp tới tiến trình Python, Git, log và artifact. **Nguyên tắc cốt lõi:** chỉ cấp đúng quyền cho đúng thành phần, không thu thập giá trị bí mật vào dữ liệu chẩn đoán và thu hồi credential ngay khi có nguy cơ lộ.

## Mục tiêu học tập

- Phân loại secret và xác định các đường rò rỉ trong CLI, web service, worker và CI/CD.
- Thiết kế nguồn cấp credential theo môi trường, thành phần và quyền tối thiểu.
- Áp dụng quy tắc Git, loader Python thất bại an toàn và hợp đồng log theo danh sách được phép.
- Kiểm chứng đầu ra ở luồng thành công và ngoại lệ bằng marker giả, không dùng secret production.
- Lập trình tự thu hồi, xoay vòng và xác nhận mọi tiến trình đã chuyển sang credential mới.

Một ứng dụng Python có thể cần mật khẩu cơ sở dữ liệu, khóa gọi API, thông tin ký phiên hoặc chứng chỉ riêng để hoạt động. Các giá trị này phải đến được đúng tiến trình, nhưng không nên đi theo mã nguồn, bản đóng gói hay dữ liệu chẩn đoán. Bài học tập trung vào đường đi đó: đưa secret vào ứng dụng, ngăn chúng vào Git, kiểm soát log và xử lý khi đã lộ.

Các nguyên tắc áp dụng cho công cụ dòng lệnh, dịch vụ web chạy WSGI/ASGI và worker xử lý tác vụ nền. Cách triển khai có thể khác nhau, nhưng yêu cầu cốt lõi không đổi: chỉ thành phần được phép mới nhận secret cần dùng, trong thời gian cần dùng, và có thể thu hồi quyền đó.

## 1. Nhận diện secret và phạm vi cần bảo vệ

Secret là dữ liệu mà việc nắm giữ có thể cho phép xác thực, cấp quyền, giải mã hoặc giả mạo một chủ thể. Nó không nhất thiết có tên chứa `PASSWORD` hoặc `SECRET`.

| Dữ liệu | Cách nhìn nhận |
|---|---|
| Mật khẩu, API token, refresh token, private key | Secret, cần kiểm soát truy cập và thu hồi hoặc thay thế khi lộ |
| Khóa ký cookie hoặc token | Secret; lộ khóa có thể cho phép tạo dữ liệu giả có chữ ký hợp lệ |
| Cookie phiên, đường dẫn đặt lại mật khẩu, URL tải xuống có chữ ký | Có thể là thông tin cấp quyền tạm thời; vẫn phải bảo vệ trong thời hạn hiệu lực |
| Chuỗi kết nối cơ sở dữ liệu | Có thể chứa tên người dùng, mật khẩu hoặc token; không coi toàn bộ chuỗi là cấu hình vô hại |
| OAuth client ID, public key, chứng chỉ công khai | Thường không phải secret; phân biệt với client secret và private key |
| Tên môi trường, cổng HTTP, mức log | Cấu hình thông thường, nhưng không vì thế mà được phép in toàn bộ cấu hình |

Thông tin cá nhân và secret không phải cùng một loại dữ liệu. Địa chỉ email có thể không cấp quyền truy cập, nhưng vẫn không nên xuất hiện tùy tiện trong log. Ngược lại, token có thể không chứa tên ai mà vẫn cấp quyền rất lớn. Khi thiết kế log, cần bảo vệ cả hai nhóm theo mục đích sử dụng.

### Các đường rò rỉ thường bị bỏ quên

- Mã nguồn, file cấu hình, notebook, fixture kiểm thử hoặc tài liệu hướng dẫn.
- Commit đã xóa, nhánh cũ, tag, bản fork, bản sao repository và phần bình luận trong công cụ cộng tác.
- Lịch sử shell, tham số dòng lệnh, bản ghi phiên terminal và ảnh chụp màn hình.
- Log ứng dụng, log proxy, trace, hệ thống thu thập lỗi và bản dump bộ nhớ.
- Image container, lớp image cũ, cache xây dựng, gói phát hành hoặc artifact CI.
- Payload hàng đợi, kết quả tác vụ nền, file tạm, bản sao lưu và dữ liệu hỗ trợ khách hàng.

Vì vậy, “không commit file `.env`” chỉ là một kiểm soát trong nhiều kiểm soát, không phải toàn bộ giải pháp.

## 2. Thiết kế nơi lưu và cách cấp secret

Nên tách cấu hình không nhạy cảm khỏi secret ngay từ thiết kế. Ví dụ, timeout và tên vùng triển khai có thể nằm trong cấu hình được quản lý phiên bản; mật khẩu cơ sở dữ liệu được cấp riêng khi ứng dụng chạy.

Luồng mong muốn là:

```mermaid
flowchart TD
    A["Danh tính workload và quyền tối thiểu"] --> B["Kho secret"]
    B --> C["Biến môi trường hoặc file được mount"]
    C --> D["Loader kiểm tra khi khởi động"]
    D --> E{"Đủ cấu hình bắt buộc?"}
    E -->|Có| F["Đối tượng cấu hình nội bộ"]
    F --> G["Thư viện cần dùng secret"]
    G -->|Chỉ kết quả đã phân loại| I["Log theo danh sách được phép"]
    E -->|Không| H["Dừng khởi động; chỉ nêu tên trường thiếu"]
    H --> I
```

### Chọn cơ chế theo môi trường

| Môi trường | Cách tiếp cận phù hợp | Điều cần tránh |
|---|---|---|
| Phát triển cá nhân | Secret thử nghiệm riêng, biến môi trường hoặc file local bị loại khỏi Git | Dùng chung tài khoản production hoặc gửi token qua tin nhắn để cả nhóm dùng |
| Kiểm thử tự động | Giá trị giả; nếu cần tích hợp thật thì cấp credential ngắn hạn, phạm vi hẹp | Đưa secret thật vào fixture, log thất bại hoặc artifact kiểm thử |
| CI/CD | Kho secret của nền tảng, danh tính workload và quyền theo job/môi trường | Cấp secret production cho job chạy mã chưa tin cậy |
| Production | Kho secret tập trung, thông tin xác thực ngắn hạn khi có thể, hoặc file mount được bảo vệ | Đóng secret vào image, repository hoặc gói cài đặt |

Kho secret hữu ích vì có thể kiểm soát ai được đọc, ghi nhận truy cập, quản lý phiên bản và hỗ trợ xoay vòng. Tuy nhiên, đưa giá trị vào kho không tự động bảo vệ mọi nơi mà giá trị đã được sao chép tới.

Khi hạ tầng hỗ trợ, ưu tiên danh tính workload: dịch vụ được nhận diện bởi môi trường chạy và đổi danh tính đó lấy quyền hoặc credential ngắn hạn. Cách này giảm nhu cầu lưu một khóa dài hạn chỉ để lấy những khóa khác. Vẫn phải giới hạn danh tính đó vào đúng tài nguyên và đúng thao tác.

### Biến môi trường không phải két mã hóa

Biến môi trường thuận tiện vì ứng dụng Python đọc được bằng thư viện chuẩn và không phải lưu giá trị trong mã. Nhưng nó vẫn là dữ liệu dạng rõ trong môi trường chạy:

- Có thể bị lộ qua công cụ chẩn đoán, trang debug, script hỗ trợ hoặc việc in toàn bộ môi trường.
- Tiến trình con thường kế thừa môi trường của tiến trình cha nếu không được cấu hình lại.
- Người hoặc tiến trình đủ quyền trên máy có thể quan sát thông tin của tiến trình, tùy hệ điều hành và cấu hình bảo vệ.
- Việc thay đổi giá trị ở nền tảng triển khai không nhất thiết cập nhật môi trường của tiến trình đang chạy.

File secret được mount cũng cần quyền đọc phù hợp, không nằm trong thư mục phục vụ file tĩnh và không bị gom vào bản sao lưu hoặc artifact ngoài ý muốn. Không mặc định rằng một file có tên lạ hay được mã hóa trên đĩa sẽ an toàn sau khi ứng dụng đọc nó.

### Giới hạn thiệt hại trước khi nói tới che giấu

Một credential nên có phạm vi theo dịch vụ, môi trường và nhiệm vụ. Ví dụ:

- Web API chỉ đọc và ghi dữ liệu nghiệp vụ cần thiết, không dùng tài khoản quản trị cơ sở dữ liệu.
- Job migration dùng quyền thay đổi schema trong thời gian triển khai; không đưa quyền đó cho mọi web worker.
- Worker gửi email nhận token gửi email, không nhận khóa ký phiên nếu không cần.
- Môi trường thử nghiệm không dùng chung credential với production.

Quyền tối thiểu làm giảm hậu quả khi lộ. Nó không thay thế yêu cầu giữ bí mật.

## 3. Phát triển local mà không đưa secret vào repository

Một quy ước dễ duy trì là commit file mẫu chỉ có tên biến và hướng dẫn, còn giá trị thật nằm ngoài Git.

Ví dụ nội dung `.env.example`:

```dotenv
# Chỉ là danh sách biến cần cấp, không chứa credential hoạt động.
APP_ENV=development
APP_DATABASE_URL=
APP_PARTNER_API_TOKEN=
```

Giá trị để trống có chủ đích: ứng dụng phải báo thiếu cấu hình, thay vì vô tình dùng một mật khẩu mẫu trong môi trường thật. Không điền một token “đã hết hạn” vào file mẫu; nó vẫn là dữ liệu không cần thiết và có thể làm lộ cấu trúc hay thói quen cấp quyền.

Ví dụ các quy tắc trong `.gitignore`:

```gitignore
.env
.env.*
!.env.example
.secrets/
```

Điều chỉnh theo cấu trúc dự án, đồng thời bảo đảm các file cấu hình cần chia sẻ không bị loại nhầm. Không đặt secret thật trong `.env.example` chỉ vì file này được phép commit.

Python không tự động đọc `.env`. Nếu dùng thư viện hoặc framework để nạp file đó, cần cấu hình rõ nơi nạp và chỉ bật hành vi local khi phù hợp. Tránh tự tìm một file `.env` bất kỳ theo thư mục làm việc trong production: vị trí khởi chạy không nên âm thầm quyết định credential nào được sử dụng.

### `.gitignore` không tác động hồi tố

Một file đã được theo dõi vẫn có thể được commit dù sau đó được thêm vào `.gitignore`.

Các lệnh sau chỉ kiểm tra đường dẫn, không yêu cầu in nội dung secret:

```bash
# Có đường dẫn trong kết quả nghĩa là Git đang theo dõi file đó.
git ls-files -- .env

# Kiểm tra quy tắc ignore cho file chưa được theo dõi.
git check-ignore -v -- .env

# Xem tóm tắt các file chuẩn bị commit.
git diff --cached --stat
```

Nếu cần ngừng theo dõi `.env`, lệnh sau bỏ file khỏi chỉ mục cho commit tiếp theo nhưng giữ file trong thư mục làm việc:

```bash
git rm --cached -- .env
```

Lệnh này **không xóa secret khỏi lịch sử Git**, không thu hồi credential và không làm mất các bản sao đã có. Nếu giá trị thật từng được commit, phải xử lý như một sự cố lộ secret, không chỉ như lỗi ignore.

### Thêm lớp kiểm tra tự động

Nên kết hợp:

1. Quy tắc repository và file mẫu không chứa secret.
2. Bộ quét secret trước commit hoặc trước khi push để phản hồi sớm.
3. Kiểm tra độc lập ở máy chủ hoặc CI, với quyền và dữ liệu đầu vào được giới hạn.
4. Rà soát cấu hình build, artifact và tài liệu, không chỉ file `.py`.

Hook local có thể bị bỏ qua; bộ quét cũng có thể bỏ sót hoặc báo nhầm. Không coi một lần quét sạch là bằng chứng tuyệt đối. Với phát hiện cần ngoại lệ, ghi nhận theo dấu vết cụ thể và có lý do, thay vì bỏ qua cả thư mục cấu hình.

Bản thân báo cáo quét cũng có thể chứa đoạn khớp secret. Cấu hình che giá trị trong kết quả và hạn chế nơi lưu báo cáo. Không đưa toàn bộ kết quả chưa được làm sạch vào issue hoặc log CI công khai.

## 4. Nạp secret trong Python và thất bại an toàn

Ứng dụng nên có một điểm nạp cấu hình rõ ràng. Điểm này kiểm tra sự hiện diện của secret và chỉ báo tên trường bị thiếu, không đưa giá trị đã nhận vào thông báo lỗi.

Ví dụ dưới đây chỉ dùng thư viện chuẩn. Tên `APP_PARTNER_API_TOKEN` đại diện cho token của một dịch vụ bên ngoài, không gắn với nhà cung cấp cụ thể.

```python
from collections.abc import Mapping
from dataclasses import dataclass, field
import os


class ConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Secrets:
    database_url: str = field(repr=False)
    partner_api_token: str = field(repr=False)


def require_secret(env: Mapping[str, str], name: str) -> str:
    value = env.get(name)
    if value is None or value == "":
        raise ConfigurationError(f"Missing required setting: {name}")
    return value


def load_secrets(env: Mapping[str, str] | None = None) -> Secrets:
    source = os.environ if env is None else env
    return Secrets(
        database_url=require_secret(source, "APP_DATABASE_URL"),
        partner_api_token=require_secret(source, "APP_PARTNER_API_TOKEN"),
    )
```

Các quyết định trong ví dụ:

- Không có token hoặc mật khẩu mặc định. Thiếu cấu hình thì dừng khởi động, không chuyển sang credential dùng chung hoặc chế độ không xác thực.
- Hàm nhận một `Mapping` để kiểm thử bằng dữ liệu giả mà không sửa môi trường toàn tiến trình.
- Không gọi `strip()` lên secret. Khoảng trắng hoặc ký tự xuống dòng có thể là một phần của giá trị; chỉ chuẩn hóa khi định dạng và nhà cung cấp cho phép rõ ràng.
- `repr=False` ngăn các trường xuất hiện trong biểu diễn mặc định của dataclass. Nó **không mã hóa** dữ liệu và không ngăn đọc thuộc tính, dùng `vars()`, `dataclasses.asdict()` hoặc công cụ thu thập biến cục bộ.
- `frozen=True` hạn chế gán lại thuộc tính theo cách thông thường, không phải cơ chế bảo mật hay bảo đảm xóa dữ liệu khỏi bộ nhớ.

Kiểm tra trên mới xác nhận trường không rỗng. Với URL cơ sở dữ liệu, ứng dụng còn cần kiểm tra định dạng và scheme mà driver hỗ trợ; với token dạng opaque, không nên tự suy ra cấu trúc bên trong. Nếu trình phân tích hoặc thư viện trả lỗi có kèm giá trị đầu vào, chỉ chuyển thông tin lỗi an toàn ra kênh vận hành.

### Đặt điểm nạp ở vòng đời phù hợp

**CLI:** nạp trước khi bắt đầu thao tác cần xác thực. Nếu thật sự cần nhập trực tiếp, dùng `getpass.getpass()` thay vì `input()` để hạn chế hiện giá trị trên terminal. Không truyền token qua đối số như `--token GIA_TRI_BI_MAT` khi có lựa chọn an toàn hơn, vì đối số có thể đi vào lịch sử shell hoặc công cụ quan sát tiến trình. Nếu terminal không thể tắt echo hoặc có cảnh báo từ `getpass`, không tiếp tục nhập secret mà chưa xử lý điều kiện đó.

**Dịch vụ WSGI/ASGI:** nạp và kiểm tra trong quá trình khởi tạo ứng dụng hoặc giai đoạn startup đã được chọn rõ ràng. Không để request đầu tiên mới phát hiện thiếu credential. Với ASGI, tránh thực hiện truy vấn kho secret có I/O chặn trong từng request; dùng client phù hợp và cơ chế cache/làm mới có kiểm soát. Với nhiều process, mỗi process có trạng thái bộ nhớ riêng.

**Worker nền:** kiểm tra trước khi nhận tác vụ. Không bỏ token vào payload chỉ để chuyển nó từ web server sang worker; worker nên tự nhận credential bằng danh tính của mình. Payload và kết quả tác vụ thường được lưu lâu hơn thời gian xử lý.

**Job triển khai:** cấp riêng secret mà job cần. Không cung cấp toàn bộ secret của ứng dụng cho mọi bước lint, kiểm thử hay build.

Đối với lỗi cấu hình, thông báo như `Missing required setting: APP_DATABASE_URL` thường đủ để vận hành sửa nguồn cấp. Không in `os.environ`, đối tượng settings, chuỗi kết nối hoặc nội dung file secret để chứng minh ứng dụng đã đọc thành công.

## 5. Thiết kế log theo danh sách được phép

Mục tiêu không phải “ghi mọi thứ rồi thay dấu sao”. Mục tiêu là chỉ tạo ra sự kiện vận hành với các trường thực sự cần thiết.

Ví dụ một lỗi gọi dịch vụ ngoài thường cần:

- Sự kiện nào thất bại.
- Phụ thuộc nào liên quan, dưới tên đã quy ước.
- Loại kết quả, mã trạng thái nếu phù hợp và thời lượng.
- Request ID hoặc trace ID do hệ thống tạo, không dùng token làm định danh.

Nó thường không cần authorization header, mật khẩu, cookie, toàn bộ URL có query hay request body.

### Ví dụ hàm ghi sự kiện có giới hạn giá trị

```python
import logging


logger = logging.getLogger("app.dependencies")

ALLOWED_DEPENDENCIES = frozenset({"database", "partner_api"})
ALLOWED_OUTCOMES = frozenset({"ok", "timeout", "unavailable", "denied"})


def log_dependency_result(dependency: str, outcome: str) -> None:
    if dependency not in ALLOWED_DEPENDENCIES:
        raise ValueError("Unsupported dependency label")
    if outcome not in ALLOWED_OUTCOMES:
        raise ValueError("Unsupported outcome label")

    logger.info(
        "dependency_result dependency=%s outcome=%s",
        dependency,
        outcome,
    )
```

Hàm không nhận secret, URL hoặc đối tượng lỗi. Các nhãn được giới hạn thành tập hữu hạn nên không thể vô tình truyền token vào dưới tên `dependency`. Thông báo `ValueError` cũng không lặp lại giá trị không hợp lệ.

Đây là một mẫu cho một loại sự kiện, không phải lớp bảo vệ tự động cho mọi log của ứng dụng. Trong ứng dụng thực tế, cấu hình định dạng structured log và bổ sung trường vận hành cần thiết theo hợp đồng rõ ràng. Nếu bổ sung một trường chuỗi tự do, phải xem lại khả năng chứa dữ liệu nhạy cảm và ký tự điều khiển.

### Những cách tưởng an toàn nhưng chưa đủ

```python
# KHÔNG dùng các mẫu sau với dữ liệu thật:
# logger.debug("settings=%r", settings)
# logger.info("request headers=%s", request.headers)
# logger.error("connection failed: %s", database_url)
# logger.exception("partner request failed")
```

- `%s`, `%r` và tham số hóa log không tự che secret. Chúng giúp định dạng, không phân loại hay bảo vệ dữ liệu.
- Log mức `DEBUG` vẫn có thể được bật trong sự cố hoặc bị thu thập tập trung.
- `logger.exception()` ghi thông tin ngoại lệ và traceback; nội dung ngoại lệ của thư viện có thể chứa URL, header hoặc phản hồi nhạy cảm.
- Tắt debug của web framework không đồng nghĩa đã tắt thu thập biến cục bộ ở dịch vụ báo lỗi.
- Chỉ giữ bốn ký tự cuối hay băm token không phải lựa chọn mặc định tốt. Nó vẫn tạo dữ liệu liên kết được; giá trị ít entropy còn có thể bị đoán. Nếu cần đối chiếu phiên bản credential, ưu tiên ID hoặc version do hệ thống quản lý cung cấp và đã được xác định là không bí mật.

Không cần loại bỏ hoàn toàn khả năng chẩn đoán lỗi. Có thể ghi mã lỗi nội bộ, loại lỗi đã được phân loại, tên dependency và ID lần gọi; sau đó dùng số liệu về tỉ lệ lỗi và thời lượng để tìm nguyên nhân. Chỉ bổ sung dữ liệu chi tiết qua một quy trình chẩn đoán có phạm vi, người truy cập và thời hạn rõ ràng.

## 6. Che dữ liệu là lớp dự phòng, không phải nguồn bảo đảm

Trong hệ thống lớn, vẫn cần lớp lọc trước khi dữ liệu đi tới log hoặc telemetry. Tuy nhiên, lọc theo tên trường hay biểu thức chính quy đều có giới hạn.

### Danh sách trường cần xem xét

Các tên như `password`, `secret`, `token`, `authorization`, `cookie`, `set-cookie`, `api_key` là điểm bắt đầu, không phải danh sách hoàn chỉnh. Một khóa tên `value`, `payload` hay `url` vẫn có thể chứa secret. Dữ liệu lồng trong danh sách, object, JSON dạng chuỗi hoặc chuỗi kết nối cũng cần được xem xét.

Nếu xây bộ làm sạch cho một cấu trúc dữ liệu xác định:

1. Ưu tiên chọn trường được phép ghi thay vì duyệt và ghi mọi trường không nằm trong danh sách cấm.
2. Quy định cách xử lý object lạ, dữ liệu lồng nhau và giới hạn kích thước.
3. Không gọi `str()` hoặc `repr()` trên object chưa rõ cách biểu diễn để “làm sạch” nó.
4. Khi lỗi làm sạch xảy ra, bỏ phần payload nhạy cảm thay vì quay lại ghi dữ liệu thô.
5. Kiểm tra đầu ra thực tế ở từng đích thu thập.

### Không giả định một logging filter chặn được mọi thứ

Một filter đặt ở một logger hoặc handler không mặc nhiên bao phủ mọi handler, logger con hay đường xuất dữ liệu khác. Trace exporter, công cụ báo lỗi, log của reverse proxy và mã `print()` có thể không đi qua filter đó. Log ngoại lệ còn có trường và bước định dạng riêng cần xem xét.

Cần lập danh sách đường xuất thực tế:

| Đường xuất | Nội dung cần kiểm tra |
|---|---|
| Log ứng dụng | `message`, trường `extra`, đối tượng được serialize, traceback |
| Access log | Đường dẫn, query string, thông tin người dùng, header được thêm vào mẫu |
| HTTP client và driver DB | Chế độ debug, DSN, SQL có tham số nhạy cảm, request/response |
| Trace và báo lỗi | Span attribute, breadcrumb, biến cục bộ, request context |
| CI và công cụ triển khai | Echo lệnh, biến môi trường, log build và thông báo thất bại |
| Giao diện web và CLI | Trang debug, thông báo lỗi cho khách, stdout/stderr |

Không gửi secret trong URL nếu giao thức cho phép dùng header hoặc cơ chế xác thực khác. Query string dễ xuất hiện ở nhiều tầng log, trình duyệt và công cụ theo dõi. Chuyển sang header giảm một đường rò rỉ, nhưng vẫn phải bảo đảm header đó không bị ghi lại.

Giới hạn người đọc log, thời gian lưu và quyền xuất dữ liệu. Log đã được làm sạch vẫn có thể chứa thông tin nội bộ hoặc dữ liệu cá nhân. Mã hóa lưu trữ và truyền tải là cần thiết ở nơi phù hợp, nhưng không thay thế việc không thu thập secret ngay từ đầu.

## 7. Cẩn trọng trong CI/CD, image và tác vụ nền

### CI không nên chạy mã không tin cậy cùng secret

Một job có secret có thể bị mã đang chạy trong job đọc được. Việc nền tảng che token trong màn hình log không ngăn job gửi token đi nơi khác, ghi nó vào artifact hoặc biến đổi nó để né bộ che.

Tách kiểm thử mã đóng góp chưa tin cậy khỏi triển khai có quyền cao. Chỉ cấp credential cho bước cần dùng, giới hạn quyền theo môi trường và kiểm soát ai có thể thay đổi workflow. Không coi yêu cầu phê duyệt triển khai là đủ nếu một bước trước đó đã nhận secret và thực thi mã không đáng tin.

### Không đưa secret vào artifact

- Không `COPY` file `.env` vào image. Dùng cơ chế loại file khỏi build context thích hợp; `.gitignore` không tự quyết định nội dung build context.
- Không đặt credential trong `Dockerfile`, lệnh build hoặc cấu hình mặc định của image.
- Nếu phải truy cập dependency riêng lúc build, dùng cơ chế secret dành cho build và kiểm tra công cụ không ghi credential vào cấu hình, cache hoặc output.
- Xóa một file ở lớp image sau không bảo đảm nó biến mất khỏi lớp image trước.
- Xây wheel hoặc source distribution cũng cần kiểm tra danh sách file đóng gói. File không được Git theo dõi vẫn có thể bị công cụ đóng gói lấy vào theo quy tắc riêng.

### Giữ secret ngoài hàng đợi và kết quả job

Một tác vụ gửi báo cáo có thể chỉ cần `report_id`, không cần nhận nguyên token trong tham số. Worker lấy token khi chạy. Điều này tránh token xuất hiện trong giao diện quản trị job, log retry, bản lưu kết quả và message broker.

Nếu cần hoạt động nhân danh người dùng, phải thiết kế riêng cơ chế tham chiếu credential và kiểm soát quyền đọc tại lúc thực thi. Không mặc định rằng mã hóa kết nối tới broker làm payload trở thành nơi lưu secret thích hợp.

## 8. Xoay vòng, thu hồi và vòng đời tiến trình

Mỗi secret nên có chủ sở hữu, mục đích, quyền, nơi tiêu thụ và cách thay thế. Có thể lưu metadata này, nhưng không lưu kèm giá trị secret trong tài liệu vận hành.

Một lần xoay vòng có kiểm soát thường gồm:

1. Tạo credential mới với quyền cần thiết, không mở rộng quyền chỉ để tránh lỗi triển khai.
2. Cấp phiên bản mới tới đúng môi trường chạy.
3. Nạp phiên bản mới bằng triển khai lại, khởi động lại hoặc cơ chế làm mới đã thiết kế.
4. Kiểm tra các web process, worker, job định kỳ và pool kết nối đã dùng phiên bản mới.
5. Xác nhận chức năng hoạt động bằng kết quả nghiệp vụ, không bằng việc in token.
6. Thu hồi phiên bản cũ và kiểm tra rằng nó không còn sử dụng được.

Trình tự này giả định hệ thống cho phép một khoảng chuyển tiếp. Không phải nhà cung cấp nào cũng cho hai credential cùng hiệu lực. Với cơ sở dữ liệu chỉ hỗ trợ một mật khẩu cho một tài khoản, có thể cần tài khoản chuyển tiếp được giới hạn quyền hoặc một kế hoạch gián đoạn đã thống nhất. Nếu đang bị khai thác, thu hồi ngay có thể quan trọng hơn việc tránh gián đoạn.

### Những trạng thái cũ dễ bị bỏ sót

- Biến môi trường của tiến trình đang chạy không tự đổi theo kho secret.
- Worker WSGI/ASGI và worker nền có thể khởi động ở các thời điểm khác nhau.
- Pool kết nối có thể giữ kết nối đã xác thực bằng credential cũ; việc cấp giá trị mới chưa chắc đã thử được kết nối mới.
- Cache credential cần thời hạn, chiến lược làm mới và cách ứng xử khi nguồn cấp tạm lỗi.
- Lần rollback ứng dụng không nên tự đưa secret đã thu hồi trở lại.

Không tự động chuyển về credential cũ hoặc bỏ xác thực khi làm mới thất bại. Quyết định dùng bản đang còn hiệu lực tới khi hết hạn hay dừng phục vụ phải là chính sách rõ ràng, phù hợp với loại secret và rủi ro.

Khóa ký cần kế hoạch riêng. Một số hệ thống cho phép ký bằng khóa mới nhưng tiếp tục xác minh bằng khóa cũ trong một khoảng chuyển tiếp. Khi khóa cũ đã lộ, giữ nó để xác minh cũng có thể tiếp tục chấp nhận dữ liệu giả mạo; không áp dụng quy trình chuyển tiếp thông thường một cách máy móc.

## 9. Khi phát hiện secret đã lộ

Secret từng nằm trong repository, log hay artifact mà người không được phép có thể đọc nên được coi là đã bị lộ. Không cần chờ bằng chứng có người đã sử dụng nó mới giảm thiệt hại.

### Thứ tự xử lý thực tế

**1. Khoanh vùng và hạn chế phát tán.** Ghi nhận loại secret, dịch vụ, môi trường, thời điểm có thể đã lộ và nơi xuất hiện. Trong ticket, dùng định danh secret hoặc phiên bản, không dán giá trị. Hạn chế truy cập tới log hoặc artifact liên quan theo quy trình ứng phó.

**2. Thu hồi hoặc thay thế.** Xoay vòng credential, vô hiệu phiên hoặc khóa liên quan nếu cần. Cân nhắc quyền mà secret cấp và khả năng kẻ khác đã tạo thêm quyền truy cập. Đổi một mật khẩu không tự thu hồi mọi token hoặc phiên đã phát hành trước đó.

**3. Cập nhật các nơi tiêu thụ.** Cấp phiên bản mới, triển khai lại đúng thành phần và kiểm tra các luồng nghiệp vụ. Không kiểm tra bằng cách ghi credential vào log.

**4. Điều tra phạm vi sử dụng.** Kiểm tra audit log của dịch vụ, hoạt động bất thường và quyền đã được cấp thêm. Giữ bằng chứng cần thiết trong vùng được kiểm soát; không tạo thêm bản sao chứa secret chỉ để chia sẻ tiến độ.

**5. Dọn dấu vết theo từng hệ thống.** Gỡ khỏi mã hiện tại, lịch sử Git khi cần, artifact, cache, image, log và tài liệu. Viết lại lịch sử Git cần phối hợp vì thay đổi commit ID và ảnh hưởng người cộng tác. Nó không xóa được mọi clone, fork, bản sao lưu hay bản đã được người khác tải xuống.

**6. Chặn tái diễn.** Bổ sung bộ quét, cải thiện loader, thu hẹp quyền, chỉnh pipeline hoặc sửa hợp đồng log. Xác định nguyên nhân khiến secret đi sai đường, không chỉ xử lý một chuỗi ký tự.

Đừng đặt việc “làm sạch Git cho đẹp” trước việc vô hiệu hóa credential đang cấp quyền. Ngược lại, thu hồi xong cũng chưa đủ nếu cùng lỗi đó sẽ làm lộ credential mới ngay lần triển khai tiếp theo.

Với log, xóa một dòng ở giao diện không có nghĩa dữ liệu biến mất khỏi bộ chỉ mục, bản lưu trữ, hệ thống nhận chuyển tiếp hoặc bản sao lưu. Xử lý theo khả năng của từng hệ thống và chính sách lưu giữ, đồng thời giảm quyền truy cập trong lúc chờ.

## 10. Kiểm thử bằng dữ liệu giả và kiểm tra đầu ra

Không dùng secret production để kiểm tra xem bộ lọc có hoạt động hay không. Tạo các giá trị đánh dấu giả, dễ tìm, chỉ tồn tại trong môi trường kiểm thử.

Ví dụ kiểm thử loader và đường log đã thiết kế ở trên, giả sử chúng được đặt trong `app_config.py` và `app_events.py`:

```python
from io import StringIO
import logging
import unittest

from app_config import ConfigurationError, load_secrets
from app_events import log_dependency_result


class SecretHandlingTests(unittest.TestCase):
    def test_missing_setting_mentions_only_setting_name(self):
        with self.assertRaises(ConfigurationError) as caught:
            load_secrets({})

        self.assertEqual(
            str(caught.exception),
            "Missing required setting: APP_DATABASE_URL",
        )

    def test_secret_fields_are_not_in_repr(self):
        marker = "TEST_ONLY_SECRET_MARKER_7Q"
        secrets = load_secrets({
            "APP_DATABASE_URL": "postgresql://example.invalid/test",
            "APP_PARTNER_API_TOKEN": marker,
        })

        self.assertNotIn(marker, repr(secrets))
        self.assertNotIn(secrets.database_url, repr(secrets))

    def test_dependency_log_has_only_operational_labels(self):
        output = StringIO()
        handler = logging.StreamHandler(output)
        logger = logging.getLogger("app.dependencies")
        old_handlers = logger.handlers[:]
        old_level = logger.level
        old_propagate = logger.propagate
        old_disabled = logger.disabled

        try:
            logger.handlers = [handler]
            logger.setLevel(logging.INFO)
            logger.propagate = False
            logger.disabled = False

            log_dependency_result("partner_api", "timeout")
            self.assertEqual(
                output.getvalue().strip(),
                "dependency_result dependency=partner_api outcome=timeout",
            )

            marker = "TEST_ONLY_SECRET_MARKER_7Q"
            with self.assertRaises(ValueError) as caught:
                log_dependency_result(marker, "ok")
            self.assertNotIn(marker, str(caught.exception))
            self.assertNotIn(marker, output.getvalue())
        finally:
            logger.handlers = old_handlers
            logger.setLevel(old_level)
            logger.propagate = old_propagate
            logger.disabled = old_disabled
            handler.close()


if __name__ == "__main__":
    unittest.main()
```

Các chuỗi trong ví dụ là dữ liệu giả, không có credential hoạt động. Kiểm thử cấu hình logging nên chạy trong môi trường kiểm thử cô lập, không đồng thời sửa cùng logger từ các bài kiểm thử khác. Ví dụ này kiểm tra hành vi nhỏ đã định nghĩa; nó không chứng minh mọi đường log đều an toàn.

Để kiểm tra tích hợp, dùng một tập marker giả khác nhau cho mật khẩu, token, cookie và chuỗi kết nối. Cho chúng đi qua cả luồng thành công lẫn thất bại, rồi kiểm tra các đầu ra:

- stdout/stderr của CLI và tiến trình web.
- Access log, log ứng dụng, log HTTP client và driver cơ sở dữ liệu.
- Dữ liệu trace và sự kiện gửi tới hệ thống báo lỗi trong môi trường thử nghiệm.
- Payload, kết quả và trang quản trị tác vụ nền.
- Log CI, artifact, file đóng gói và nội dung image tạo trong bài kiểm thử.

Thử cả lỗi kết nối, timeout, phản hồi không hợp lệ và cấu hình thiếu. Nhiều rò rỉ chỉ xuất hiện ở đường ngoại lệ. Nếu bộ lọc có xử lý dữ liệu lồng nhau hoặc dữ liệu đã encode, cần ca kiểm thử riêng cho đúng những định dạng đó; tìm marker nguyên dạng không bao phủ mọi biến thể.

Không in marker thật từ môi trường vận hành để kiểm tra bằng mắt. Với dữ liệu kiểm thử, cũng nên thiết kế báo cáo chỉ nêu tên bài kiểm tra và nơi phát hiện, tránh hình thành thói quen sao chép nội dung nhạy cảm vào báo cáo.

## 11. Ví dụ hoàn chỉnh: cổng kiểm tra khởi động không làm lộ secret

**Bối cảnh và đầu vào:** API báo cáo cần cả `APP_DATABASE_URL` và `APP_PARTNER_API_TOKEN`. Trước khi nhận request, tiến trình phải nạp đủ hai trường, thử từng phụ thuộc và trả mã thoát khác không nếu chưa sẵn sàng. Bản mẫu dưới đây mô phỏng thao tác kết nối bằng hàm được truyền vào, chỉ dùng credential giả và không gọi mạng; nó kiểm chứng luồng kiểm soát và log, không xác nhận credential thật còn hiệu lực.

**Sản phẩm:** lưu nguyên khối loader ở mục 4 thành `app_config.py`, khối ghi sự kiện ở mục 5 thành `app_events.py`, rồi lưu file sau cùng thư mục với tên `startup_probe.py`. Ba file tạo thành chương trình chạy được bằng thư viện chuẩn Python 3.10 trở lên; bộ kiểm thử ở mục 10 là phần bổ sung độc lập.

```python
import argparse
from collections.abc import Callable, Mapping
import logging

from app_config import ConfigurationError, load_secrets
from app_events import log_dependency_result


logger = logging.getLogger("app.startup")
Probe = Callable[[str], None]


def startup_check(
    env: Mapping[str, str],
    database_probe: Probe,
    partner_probe: Probe,
) -> int:
    try:
        secrets = load_secrets(env)
    except ConfigurationError:
        logger.error("startup_failed reason=missing_setting")
        return 2

    checks = (
        ("database", secrets.database_url, database_probe),
        ("partner_api", secrets.partner_api_token, partner_probe),
    )
    for dependency, credential, probe in checks:
        try:
            probe(credential)
        except TimeoutError:
            log_dependency_result(dependency, "timeout")
            return 1
        except Exception:
            # Không nội suy ngoại lệ từ driver/client vào log.
            log_dependency_result(dependency, "unavailable")
            return 1
        log_dependency_result(dependency, "ok")

    logger.info("startup_ready service=report_api")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline secret-handling demo")
    parser.add_argument("scenario", choices=("ok", "missing", "timeout"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    env = {
        "APP_DATABASE_URL": "postgresql://example.invalid/report_demo",
        "APP_PARTNER_API_TOKEN": "TEST_ONLY_TOKEN_MARKER_K9",
    }
    if args.scenario == "missing":
        del env["APP_PARTNER_API_TOKEN"]

    def database_probe(database_url: str) -> None:
        # Mô phỏng kết nối thành công; không tạo kết nối thật.
        return None

    def partner_probe(token: str) -> None:
        if args.scenario == "timeout":
            # Cố ý tạo ngoại lệ chứa marker giả để thử nhánh chống rò rỉ.
            raise TimeoutError(f"Upstream timed out; credential={token}")

    return startup_check(env, database_probe, partner_probe)


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy `python startup_probe.py ok`. Kết quả trên stderr có đúng ba sự kiện dưới đây và mã thoát là `0`; không có token hay chuỗi kết nối:

```text
dependency_result dependency=database outcome=ok
dependency_result dependency=partner_api outcome=ok
startup_ready service=report_api
```

**Nhánh ngoại lệ và biên:** với `python startup_probe.py missing`, mã thoát là `2`, chỉ ghi `startup_failed reason=missing_setting` và không gọi probe nào. Với `python startup_probe.py timeout`, mã thoát là `1`; hai dòng log lần lượt có `database outcome=ok` và `partner_api outcome=timeout`, không có `startup_ready`, traceback hoặc marker `TEST_ONLY_TOKEN_MARKER_K9`. Chuỗi rỗng cũng bị loader từ chối; giá trị không rỗng nhưng sai định dạng cần kiểm tra bổ sung theo driver, không được xem một lần chạy demo thành công là xác thực thật.

**Phân tích thiết kế:**

1. Tách loader khỏi probe cho phép truyền mapping giả và mô phỏng sự cố, không sửa môi trường production hoặc gọi dịch vụ thật khi kiểm thử. Khi tích hợp, lớp khởi tạo truyền `os.environ` cùng các adapter kết nối có timeout rõ ràng; không dùng các probe mô phỏng để đánh dấu production sẵn sàng.
2. Chỉ API này cần cả DB và partner API nên mới nhận hai secret. Worker chỉ gọi partner API phải có loader riêng cho token của nó, không tái sử dụng loader này rồi cấp thêm quyền DB không cần thiết.
3. Log dùng nhãn cố định và không nhận đối tượng ngoại lệ. Nhánh bắt `Exception` dừng khởi động bằng mã khác không thay vì tiếp tục phục vụ hoặc in traceback; cần giám sát sự kiện `unavailable` và điều tra qua kênh chẩn đoán được kiểm soát.
4. `startup_ready` chỉ được phát sau khi mọi probe hoàn thành. Trong WSGI/ASGI nhiều process, mỗi process phải chạy kiểm tra phù hợp; kết quả của một process không chứng minh pool kết nối và worker khác đã dùng credential mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thêm `.env` vào `.gitignore` rồi cho rằng đã hết lộ | Git vẫn theo dõi file cũ và giữ giá trị trong lịch sử; credential có thể còn hoạt động | Kiểm tra `git ls-files -- .env`, ngừng theo dõi bằng `git rm --cached -- .env`; thu hồi hoặc xoay vòng trước khi dọn lịch sử có phối hợp |
| Cài token mặc định để tránh lỗi startup | Môi trường thiếu cấu hình vẫn chạy bằng credential dùng chung, khó truy vết quyền | Sai: `env.get("TOKEN", "shared-password")`. Đúng: trường thiếu/rỗng gây lỗi cấu hình an toàn trước khi phục vụ |
| In `settings`, `os.environ` hoặc dùng `%r` để debug | Tham số hóa log không che dữ liệu; một field mới có thể mang secret mà người rà soát bỏ sót | Chỉ ghi sự kiện và trường được phép, chẳng hạn `dependency=partner_api outcome=timeout`; kiểm tra output thật bằng marker giả |
| Dùng `logger.exception()` với mọi lỗi HTTP/DB | Thông báo ngoại lệ có thể chứa DSN, token hoặc phản hồi; traceback đi tiếp tới telemetry | Phân loại lỗi rồi ghi nhãn hữu hạn; kiểm thử cả log và dịch vụ báo lỗi, chỉ bật chẩn đoán chi tiết theo quy trình kiểm soát |
| Đưa token vào payload job để worker khỏi phải nạp cấu hình | Broker, giao diện job, retry và result backend tạo thêm bản sao secret | Payload chỉ mang ID nghiệp vụ theo schema; cấp token trực tiếp cho danh tính worker và kiểm thử tập trường payload |
| Xóa `.env` ở lớp image cuối hoặc tin rằng `.gitignore` bảo vệ image | Lớp image cũ và build context vẫn có thể chứa file; quy tắc Git không chi phối công cụ đóng gói | Loại file bằng quy tắc build context, cấp build secret đúng cơ chế nếu cần và rà soát artifact/image trước phát hành |
| Đổi secret trong kho rồi thu hồi bản cũ ngay mà không kiểm tra process | Web worker, job định kỳ và pool kết nối còn giữ trạng thái cũ nên phát sinh lỗi hoặc gián đoạn | Theo dõi phiên bản không bí mật theo nhóm tiến trình, làm mới/restart theo thiết kế và thử kết nối mới trước khi kết thúc chuyển tiếp; ưu tiên thu hồi ngay nếu đang bị khai thác |

## Bài thực hành

### Bài 1. Sửa quy tắc Git mà không nhầm với thu hồi credential

**Đầu vào:** repository đã theo dõi `.env` và `.env.example`. Commit trước chứa API token thật trong `.env`; chưa có `.gitignore`. Người khác có thể đã clone repository. Không dùng giá trị token thật trong bài làm.

**Đầu ra:** viết nội dung `.gitignore`, nội dung `.env.example` cho hai biến `APP_DATABASE_URL` và `APP_PARTNER_API_TOKEN`, hai lệnh kiểm tra/ngừng theo dõi `.env`, và thứ tự ba việc ứng phó. Nêu rõ tác dụng của thao tác Git đối với lịch sử và clone đã tồn tại.

### Bài 2. Kiểm thử loader ở trường hợp biên

**Đầu vào:** dùng loader mục 4 với ba mapping độc lập: (A) thiếu `APP_DATABASE_URL`; (B) có URL giả `postgresql://example.invalid/test` nhưng token là chuỗi rỗng; (C) có URL giả trên và token `TEST_ONLY_TOKEN_MARKER_P2`.

**Đầu ra:** viết ba kiểm thử `unittest`: A/B xác nhận đúng thông báo chỉ nêu tên trường thiếu/rỗng, C xác nhận giá trị được nạp nguyên vẹn và `repr()` không chứa cả URL lẫn token. Không sửa `os.environ` và không truy cập mạng.

### Bài 3. Chặn rò rỉ ở đường lỗi

**Đầu vào:** dùng `startup_check()` ở mục 11, mapping đầy đủ chứa token giả `TEST_ONLY_TOKEN_MARKER_E3`. Database probe trả về bình thường; partner probe ném `TimeoutError` với thông báo chứa token giả. Thử thêm trường hợp người gọi đưa token vào tham số `dependency` của `log_dependency_result()`.

**Đầu ra:** nêu kết quả/mã thoát mong đợi và viết các assertion kiểm tra output log, ngoại lệ bị từ chối và việc không có marker. Thu log từ cả `app.startup` và `app.dependencies` trong môi trường cô lập; hoàn nguyên cấu hình logging khi kết thúc. Giải thích vì sao chỉ kiểm tra đường thành công là thiếu.

### Bài 4. Bảo vệ một dịch vụ Python nhiều tiến trình

**Tình huống**

Một nhóm phát triển có ba thành phần: CLI quản trị, API chạy ASGI và worker xử lý tác vụ nền. API dùng cơ sở dữ liệu và tạo tác vụ gửi thông báo. Worker gọi một dịch vụ thông báo bên ngoài. CLI có một lệnh migration dành cho triển khai.

Hiện trạng:

- `.env` chứa các credential đang được Git theo dõi.
- API in toàn bộ settings khi khởi động để tiện kiểm tra.
- Mỗi payload tác vụ mang theo token dịch vụ thông báo.
- Job build image nhận toàn bộ secret production dù không cần truy cập dịch vụ thật.
- Nhóm chưa có quy trình xoay vòng hoặc kiểm tra worker đã nhận credential mới.

**Yêu cầu**

1. Chỉ ra nơi nào đang làm lộ hoặc mở rộng phạm vi tiếp cận secret.
2. Thiết kế lại nguồn cấp secret cho ba thành phần theo quyền cần thiết.
3. Đề xuất quy tắc Git và một file mẫu không chứa giá trị thật.
4. Thay log settings bằng tối đa ba trường vận hành không bí mật.
5. Thiết kế một bài kiểm thử chứng minh token không đi vào payload tác vụ và một bài kiểm thử cho đường lỗi gọi dịch vụ ngoài.
6. Nêu cách xử lý credential từng nằm trong Git và cách kiểm tra xoay vòng đã tới tất cả tiến trình.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Quy tắc và file mẫu phù hợp là:

```gitignore
.env
.env.*
!.env.example
.secrets/
```

```dotenv
APP_DATABASE_URL=
APP_PARTNER_API_TOKEN=
```

Kiểm tra bằng `git ls-files -- .env`, sau đó `git rm --cached -- .env` để bỏ khỏi chỉ mục, không xóa file local. Ba việc ứng phó là: (1) hạn chế phát tán và thu hồi/xoay vòng token đã lộ, (2) cấp bản mới và kiểm chứng các nơi tiêu thụ, (3) dọn mã/lịch sử/artifact có phối hợp, thêm quét để ngăn tái diễn. Gitignore và ngừng theo dõi chỉ bảo vệ các commit tiếp theo; không vô hiệu credential hay xóa clone cũ.

**Bài 2.** Một bộ kiểm thử có thể lưu trong file riêng với nội dung sau:

```python
import unittest

from app_config import ConfigurationError, load_secrets


class LoaderBoundaryTests(unittest.TestCase):
    def test_missing_database(self):
        with self.assertRaises(ConfigurationError) as caught:
            load_secrets({"APP_PARTNER_API_TOKEN": "TEST_ONLY_OTHER"})
        self.assertEqual(
            str(caught.exception),
            "Missing required setting: APP_DATABASE_URL",
        )

    def test_empty_token(self):
        with self.assertRaises(ConfigurationError) as caught:
            load_secrets({
                "APP_DATABASE_URL": "postgresql://example.invalid/test",
                "APP_PARTNER_API_TOKEN": "",
            })
        self.assertEqual(
            str(caught.exception),
            "Missing required setting: APP_PARTNER_API_TOKEN",
        )

    def test_complete_mapping(self):
        source = {
            "APP_DATABASE_URL": "postgresql://example.invalid/test",
            "APP_PARTNER_API_TOKEN": "TEST_ONLY_TOKEN_MARKER_P2",
        }
        secrets = load_secrets(source)
        self.assertEqual(secrets.database_url, source["APP_DATABASE_URL"])
        self.assertEqual(secrets.partner_api_token, source["APP_PARTNER_API_TOKEN"])
        self.assertNotIn(source["APP_DATABASE_URL"], repr(secrets))
        self.assertNotIn(source["APP_PARTNER_API_TOKEN"], repr(secrets))


if __name__ == "__main__":
    unittest.main()
```

A/B kiểm tra fail-closed theo đúng thứ tự loader đọc trường; C kiểm tra không biến đổi dữ liệu và giảm lộ qua biểu diễn mặc định. Không có assertion nào khẳng định `repr=False` ngăn mọi cách truy cập secret.

**Bài 3.** Dùng `unittest.TestCase.assertLogs("app", level="INFO")` trong môi trường kiểm thử cô lập để thu cả hai logger con mà không phải sửa logger toàn cục thủ công. Cấu trúc assertion trong một phương thức kiểm thử là:

```python
marker = "TEST_ONLY_TOKEN_MARKER_E3"
env = {
    "APP_DATABASE_URL": "postgresql://example.invalid/test",
    "APP_PARTNER_API_TOKEN": marker,
}

def database_probe(value):
    return None

def partner_probe(value):
    raise TimeoutError(f"Timeout with credential={value}")

with self.assertLogs("app", level="INFO") as captured:
    code = startup_check(env, database_probe, partner_probe)

messages = [record.getMessage() for record in captured.records]
self.assertEqual(code, 1)
self.assertEqual(messages, [
    "dependency_result dependency=database outcome=ok",
    "dependency_result dependency=partner_api outcome=timeout",
])
self.assertNotIn(marker, "\n".join(captured.output))
self.assertTrue(all(record.exc_info is None for record in captured.records))

with self.assertNoLogs("app", level="INFO"):
    with self.assertRaises(ValueError) as caught:
        log_dependency_result(marker, "ok")
self.assertEqual(str(caught.exception), "Unsupported dependency label")
self.assertNotIn(marker, str(caught.exception))
```

Đặt đoạn trên trong lớp kế thừa `unittest.TestCase`, import hai hàm từ `startup_probe` và `app_events`. Các context `assertLogs`/`assertNoLogs` hoàn nguyên handler/level/propagation khi kết thúc; bài kiểm thử giả định không có handler tùy chỉnh trên các logger con. Có đúng hai sự kiện, không có sự kiện sẵn sàng hay traceback; nhãn không hợp lệ không tạo log ở mức INFO trở lên. Kiểm tra thông báo `ValueError` bảo đảm đường từ chối cũng không phản chiếu dữ liệu đầu vào; với hệ thống thật cần thu thêm mọi đích telemetry, không chỉ hai logger này. Đường thành công không tạo thông báo lỗi chứa token nên không thể phát hiện rò rỉ chỉ xuất hiện ở ngoại lệ.

**Bài 4.** Gợi ý tự đối chiếu:

- API chỉ nhận quyền DB và các quyền thật sự cần cho việc tạo tác vụ. Token thông báo được cấp trực tiếp cho worker, không truyền qua broker.
- CLI migration có danh tính hoặc credential riêng với quyền schema; API không sử dụng quyền này.
- Build image không nhận secret runtime. Job triển khai hoặc job tích hợp cần credential thì nhận riêng theo phạm vi.
- File `.env` được ngừng theo dõi, quy tắc ignore được thêm và file mẫu chỉ giữ tên biến. Credential đã commit phải được thu hồi hoặc xoay vòng; thao tác Git không thay thế việc đó.
- Log khởi động có thể gồm tên sự kiện, tên môi trường đã được kiểm soát và mã phiên bản ứng dụng. Không dùng DSN hoặc giá trị token để xác nhận cấu hình.
- Kiểm thử payload xác nhận tập trường đúng hợp đồng, chẳng hạn `notification_id`, thay vì chỉ kiểm tra không có một token cụ thể.
- Kiểm thử đường lỗi dùng credential giả và kiểm tra cả log lẫn telemetry. Không mặc định traceback hay thông báo từ HTTP client đã an toàn.
- Sau khi cấp phiên bản mới, kiểm tra từng nhóm process, worker và job định kỳ; buộc thử kết nối mới khi phù hợp, theo dõi kết quả, rồi vô hiệu phiên bản cũ theo kế hoạch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biến môi trường không phải một két mã hóa, dù giá trị không có trong mã nguồn?
2. `.gitignore` và thu hồi credential giải quyết hai vấn đề khác nhau như thế nào?
3. `repr=False` khác gì với mã hóa hoặc ngăn quyền truy cập thuộc tính?
4. Vì sao log theo danh sách được phép nên là lớp chính, còn bộ che theo tên trường chỉ là lớp dự phòng?
5. Điều gì có thể xảy ra nếu kho secret đã đổi nhưng một worker và pool kết nối vẫn giữ trạng thái cũ?
6. Chuyển token từ query string sang authorization header đã đủ để bỏ kiểm thử log chưa? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Biến môi trường là dữ liệu rõ mà tiến trình có thể đọc; công cụ chẩn đoán, tiến trình con hoặc người đủ quyền vẫn có thể tiếp cận. Nó tách giá trị khỏi mã chứ không tự mã hóa hay giới hạn mọi đường xuất.
2. Ignore ngăn file chưa được theo dõi đi vào các commit mới theo quy tắc; thu hồi làm credential mất khả năng cấp quyền ở hệ thống đích. Secret đã commit cần thu hồi/xoay vòng dù file đã bị loại khỏi chỉ mục, vì lịch sử và clone có thể vẫn chứa nó.
3. `repr=False` chỉ loại field khỏi biểu diễn dataclass mặc định. Giá trị vẫn tồn tại ở thuộc tính và có thể lộ qua `asdict()`, công cụ debug hoặc dump bộ nhớ; mã hóa và kiểm soát quyền là các lớp khác.
4. Danh sách được phép không tạo dữ liệu nhạy cảm ngay từ nguồn. Bộ che phải nhận diện mọi biến thể và mọi đường log, dễ bỏ sót tên trường mới, dữ liệu lồng hoặc traceback nên không đủ làm bảo đảm chính.
5. Worker có thể tiếp tục dùng bản cũ hoặc lỗi sau khi bản cũ bị thu hồi; kết nối cũ còn sống có thể làm phép thử sức khỏe báo thành công giả. Cần xác nhận mọi nhóm process làm mới và kiểm tra kết nối mới, không chỉ kiểm tra giá trị trong kho.
6. Chưa. Header giảm rò rỉ qua URL nhưng HTTP client, proxy, framework và công cụ báo lỗi vẫn có thể ghi header. Phải kiểm tra cả log và telemetry ở các đường thành công/ngoại lệ bằng dữ liệu giả.

</details>

## Checklist trước khi xuất bản

- [ ] Không có secret thật trong mã, file mẫu, fixture, tài liệu hoặc lịch sử được phép phát hành.
- [ ] Secret từng bị lộ đã được thu hồi hoặc thay thế, không chỉ bị xóa khỏi commit mới nhất.
- [ ] Mỗi môi trường và thành phần nhận đúng credential với quyền tối thiểu.
- [ ] Ứng dụng không có mật khẩu mặc định và báo thiếu cấu hình bằng thông tin an toàn.
- [ ] `.gitignore`, kiểm tra secret và quy tắc build/đóng gói được kiểm tra độc lập.
- [ ] Không dump settings, environment, header, cookie, DSN hay payload nhạy cảm.
- [ ] Đã kiểm tra log và telemetry ở cả đường thành công lẫn đường ngoại lệ bằng dữ liệu giả.
- [ ] Worker nền không nhận secret trong tham số job nếu có thể nhận trực tiếp bằng danh tính của mình.
- [ ] Có cách làm mới credential cho mọi process, không chỉ thay giá trị trong kho secret.
- [ ] Người chịu trách nhiệm, cách thu hồi và cách kiểm tra sau xoay vòng đã rõ ràng.

## Tổng kết

Quản lý secret tốt là quản lý cả vòng đời và mọi bản sao có thể phát sinh. Giữ chúng ngoài Git, nạp có kiểm soát, không tạo log chứa chúng và có khả năng thu hồi nhanh quan trọng hơn việc chỉ thêm một hàm che chuỗi vào cuối hệ thống.

## Tài liệu tham khảo

- [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/): tra cứu **Secrets Management Cheat Sheet** về vòng đời, cấp quyền tối thiểu, xoay vòng và thu hồi secret.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): đối chiếu dữ liệu không nên ghi, kiểm soát truy cập log và kiểm thử chống rò rỉ ở đường lỗi.
- [Git: gitignore](https://git-scm.com/docs/gitignore): tra quy tắc ignore, ngoại lệ theo pattern và giới hạn đối với file đã được theo dõi.
- [Python: logging](https://docs.python.org/3/library/logging.html): tra logger, handler, filter, propagation và tham số thông tin ngoại lệ để kiểm tra đúng đường xuất log.
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/): tra cơ chế cấp secret lúc build và lý do không truyền secret bằng build argument hoặc biến môi trường trong image.
