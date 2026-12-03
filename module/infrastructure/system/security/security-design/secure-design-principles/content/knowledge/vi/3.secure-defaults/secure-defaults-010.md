# Kiểm thử cấu hình mặc định trong secure design

## 1. Vì sao phải kiểm thử cấu hình mặc định?

Trong chương **Secure defaults**, ý tưởng trọng tâm là: **một hệ thống vừa cài đặt hoặc chưa được cấu hình đầy đủ phải bắt đầu ở trạng thái bảo vệ hợp lý**. Người vận hành không nên buộc phải biết và bật hàng loạt tùy chọn bảo mật mới tránh được rủi ro cơ bản.

Ví dụ, khi triển khai một API mới, những trạng thái mặc định đáng mong đợi có thể là:

- API nhạy cảm yêu cầu xác thực và kiểm tra quyền ngay từ đầu.
- Tài khoản dịch vụ chỉ có quyền cần thiết, không mặc nhiên là quản trị viên.
- Giao diện debug và quản trị công khai bị tắt nếu chưa được cấu hình, bảo vệ và phê duyệt rõ ràng.
- Bucket lưu báo cáo hoặc dữ liệu người dùng không cho phép truy cập công khai.
- Lỗi đọc cấu hình bảo mật không tự động chuyển hệ thống sang chế độ cho phép tất cả.

**Kiểm thử cấu hình mặc định (default configuration testing)** là quá trình kiểm tra hành vi và cấu hình thực sự của hệ thống khi các giá trị chưa được chỉ định, chỉ được chỉ định một phần, không hợp lệ, hoặc thay đổi qua triển khai và nâng cấp. Mục tiêu là chứng minh rằng những mặc định đó thực thi **secure by default**, **least privilege**, **fail securely** và **defense in depth** trong phạm vi đã xác định.

Kiểm thử này khác với việc chỉ đọc file `config.yml` rồi nhìn thấy `debug: false`: môi trường, biến môi trường, chart triển khai, tham số dòng lệnh, cấu hình từ xa và giá trị cố định trong mã có thể ghi đè lên nhau. Điều cần biết là **giá trị có hiệu lực cuối cùng** và **hành vi quan sát được**.

## 2. Phân biệt mặc định, cấu hình bắt buộc và cấu hình có hiệu lực

| Khái niệm | Ý nghĩa | Ví dụ | Cần kiểm thử |
|---|---|---|---|
| **Default value** | Giá trị được dùng khi không có cấu hình tường minh | `DEBUG=false` | Chạy khi biến `DEBUG` vắng mặt |
| **Required configuration** | Giá trị buộc được cung cấp; thiếu thì phải xử lý an toàn | Khóa ký xác thực hoặc địa chỉ kho bí mật trong môi trường sản xuất | Thiếu/không hợp lệ phải dừng hoặc từ chối thao tác nhạy cảm |
| **Effective configuration** | Giá trị cuối sau khi áp dụng các lớp và mức ưu tiên cấu hình | Biến môi trường ghi đè file cấu hình | Đọc trạng thái và thử hành vi của ứng dụng đã chạy |
| **Secure baseline** | Tập yêu cầu cấu hình an toàn được định nghĩa cho loại dịch vụ và môi trường | Không public object storage, debug tắt, tài khoản quyền tối thiểu | Đối chiếu với baseline được phê duyệt |
| **Explicit opt-in** | Muốn bật tính năng có rủi ro phải lựa chọn và đáp ứng điều kiện bảo vệ | Cho phép bật công cụ quản trị ở mạng nội bộ | Không tự bật; khi bật vẫn cần xác thực, phân quyền và hạn chế kết nối |

**“Không có giá trị mặc định” đôi khi cũng là thiết kế an toàn.** Với một bí mật dùng để ký token, việc sinh bí mật yếu hoặc dùng chuỗi cố định để “chạy cho được” là nguy hiểm. Giải pháp phù hợp thường là **không khởi động chức năng phụ thuộc bí mật nếu cấu hình cần thiết chưa hợp lệ**. Ngược lại, với tính năng không thiết yếu như giao diện debug, giá trị an toàn có thể là `false`.

Một giá trị bảo mật cao không nhất thiết an toàn trong mọi ngữ cảnh. Ví dụ, giới hạn tốc độ phù hợp cho API công khai có thể khác với job nội bộ; chính sách TLS và quyền mạng cần dựa trên luồng dữ liệu và **ranh giới tin cậy** thực tế. Vì vậy, bộ test phải gắn với yêu cầu của hệ thống cụ thể.

## 3. Từ nguyên tắc bảo mật đến tiêu chí chấp nhận

Các nguyên tắc của module **Secure Design Principles** cần chuyển thành yêu cầu có thể quan sát:

| Nguyên tắc | Yêu cầu kiểm chứng được | Ví dụ bằng chứng |
|---|---|---|
| **Secure by default** | Cài đặt mới không bật các giao diện, quyền và tính năng rủi ro khi chưa có hành động cấp phép rõ ràng | Test triển khai lần đầu, kiểm tra endpoint, quyền và chính sách storage |
| **Least privilege** | Danh tính mặc định không có quyền đọc/ghi/quản trị ngoài phạm vi tối thiểu | Kiểm tra IAM/RBAC và thử hành vi vượt quyền |
| **Fail securely** | Thiếu hoặc sai cấu hình xác thực/phân quyền không làm hệ thống bỏ qua kiểm tra | Test lỗi cấu hình, kiểm tra phản hồi và sự kiện startup |
| **Defense in depth** | Một lớp bảo vệ bị cấu hình sai không tự tạo đường truy cập trực tiếp đến dữ liệu nhạy cảm | Test truy cập API, kết nối mạng và quyền ở tầng dữ liệu |
| **Minimize attack surface** | Giao diện quản trị, endpoint debug, cổng và tích hợp không cần thiết không bị lộ mặc định | Kiểm tra route, cổng lắng nghe, chính sách mạng và khả năng kết nối |

Lưu ý: **bật xác thực không đồng nghĩa đã phân quyền đúng**. Ví dụ, mọi người dùng có token hợp lệ vẫn có thể xem dữ liệu tenant khác nếu ứng dụng không kiểm tra quyền ở từng tài nguyên. Bộ kiểm thử secure defaults cần bao gồm cả hành vi truy cập trái phép, không chỉ xem một biến cấu hình.

## 4. Xác định phạm vi và nguồn cấu hình trước khi viết test

Trước tiên, lập danh mục nguồn cấu hình có thể tác động tới trạng thái mặc định:

```mermaid
flowchart TD
    A["Giá trị mặc định trong mã hoặc package"] --> F["Cấu hình có hiệu lực"]
    B["File cấu hình và profile môi trường"] --> F
    C["Biến môi trường / secret mount"] --> F
    D["Tham số khởi động / deploy chart"] --> F
    E["Chính sách và cấu hình từ control plane"] --> F
    F --> G["Quyết định và hành vi ứng dụng"]
    G --> H["Kiểm thử từ góc nhìn người dùng và kẻ tấn công"]
    G --> I["Kiểm tra quyền, mạng, storage và audit"]
```

Thứ tự ưu tiên giữa các nguồn là **quy ước của từng ứng dụng hoặc framework**, không nên suy đoán. Khi xây dựng test, ghi rõ nguồn nào có quyền ghi đè và cách phát hiện cấu hình bị ghi đè. Một file có `ADMIN_ENABLED=false` không có ý nghĩa nếu giá trị runtime lại là `true`.

Danh mục tối thiểu nên rà soát gồm:

1. **Xác thực và phân quyền:** cơ chế từ chối yêu cầu không có danh tính/quyền; trạng thái mặc định của tài khoản và vai trò.
2. **Endpoint và bề mặt mạng:** cổng, giao diện lắng nghe, route debug, health/metrics, trang quản trị, API tài liệu nội bộ.
3. **Dữ liệu và tài nguyên:** public access của object storage, quyền đọc/ghi cơ sở dữ liệu, phạm vi tenant, bản sao lưu.
4. **Truyền tải và bí mật:** TLS cho các luồng cần bảo vệ, chính sách quản lý bí mật, không có mật khẩu mẫu dùng trong sản xuất.
5. **Trình duyệt và giao diện web:** cookie nhạy cảm, CORS, chính sách chia sẻ tài nguyên, thông tin trả về khi lỗi.
6. **Ghi log và giám sát:** không lộ token/bí mật trong log; có dấu vết cho thao tác bị từ chối, có thể phát hiện cấu hình bị đổi.
7. **Vòng đời:** cài đặt mới, khởi động lại, cập nhật, rollback, mở rộng replica và triển khai vào môi trường mới.

## 5. Ma trận tình huống phải kiểm thử

Chỉ test với một file cấu hình hoàn chỉnh sẽ bỏ sót các lỗi hay xuất hiện nhất ở thời điểm cài đặt và vận hành. Hãy lập ma trận ít nhất các trường hợp sau:

| Mã | Tình huống | Cách kích hoạt | Kỳ vọng an toàn |
|---|---|---|---|
| D01 | **Cài đặt mới, không tùy biến** | Triển khai từ artifact vào môi trường sạch với cấu hình bắt buộc hợp lệ | Giao diện, quyền, storage, logging ở baseline an toàn |
| D02 | **Thiếu tùy chọn** | Bỏ hẳn `DEBUG`, `ADMIN_ENABLED`, `PUBLIC_ACCESS` | Dùng mặc định an toàn; không tự bật tính năng nguy hiểm |
| D03 | **Thiếu cấu hình bảo mật bắt buộc** | Không cung cấp secret/identity/policy cần thiết | Không khởi tạo tính năng phụ thuộc hoặc không khởi động; không bỏ qua kiểm tra |
| D04 | **Giá trị không hợp lệ** | Gửi `AUTH_REQUIRED=maybe`, tên policy sai, cấu hình parse lỗi | Từ chối cấu hình với lỗi phù hợp; không diễn giải tùy tiện thành cho phép |
| D05 | **Giá trị rỗng hoặc null** | Dùng `""`, `null`, chuỗi khoảng trắng ở nguồn được hỗ trợ | Xử lý được định nghĩa rõ; không bất ngờ chuyển sang cấu hình rộng quyền |
| D06 | **Ghi đè cấu hình** | Đặt file an toàn nhưng biến môi trường hoặc tham số triển khai trái ngược | Phát hiện giá trị có hiệu lực; kiểm tra các quy tắc cấm vẫn áp dụng |
| D07 | **Môi trường khác nhau** | Chuyển từ local/test sang production | Cấu hình phát triển không tự đi vào production; điều kiện production được cưỡng chế |
| D08 | **Khởi động lại và scale** | Restart pod/process, tạo thêm replica | Mọi instance áp dụng cùng baseline và cùng điều kiện từ chối |
| D09 | **Nâng cấp phiên bản** | Nâng từ bản cũ với cả cấu hình cũ và cấu hình khuyết | Giá trị và hành vi sau nâng cấp đáp ứng yêu cầu; thay đổi mặc định được nhận diện |
| D10 | **Rollback** | Quay về phiên bản trước trong trạng thái cấu hình mới | Không xuất hiện đường truy cập rộng hơn; nếu không thể bảo đảm thì chặn rollback và có xử lý rõ ràng |
| D11 | **Lỗi thành phần phụ thuộc** | Policy service, secret store, cấu hình từ xa timeout | Thao tác nhạy cảm bị từ chối hoặc thành phần dừng an toàn |
| D12 | **Tính năng opt-in** | Bật chủ động giao diện quản trị / chia sẻ dữ liệu | Các lớp xác thực, phân quyền, mạng và audit vẫn được áp dụng |
| D13 | **Thay đổi ngoài ý muốn** | Áp dụng một cấu hình sai qua pipeline hoặc thao tác vận hành | Cổng kiểm soát phát hiện, chặn hoặc báo động theo chính sách |

Trường hợp D03 và D11 có thể làm giảm khả năng sẵn sàng. Đó có thể là đánh đổi được chấp nhận nếu tiếp tục chạy sẽ cho phép truy cập trái phép. Cần phân biệt **dừng chức năng nhạy cảm** với **đánh sập mọi chức năng**: hệ thống có thể giữ các chức năng an toàn hoạt động khi điều đó không mở thêm đặc quyền.

## 6. Quy trình kiểm thử cấu hình mặc định

### Bước 1 — Xác định baseline bằng yêu cầu cụ thể

Không viết testcase dưới dạng “cấu hình phải an toàn”. Hãy nêu hành vi, phạm vi và điều kiện chấp nhận:

| ID | Yêu cầu ví dụ | Kết quả quan sát được |
|---|---|---|
| SD-01 | API `/admin/*` mặc định không cho người dùng thường hoặc ẩn danh sử dụng | Không thực hiện được thao tác quản trị; tuyến quản trị không tự mở công khai |
| SD-02 | `/invoices/{id}` luôn kiểm tra quyền trên từng hóa đơn | Người dùng tenant A không đọc được hóa đơn tenant B, kể cả khi biết ID |
| SD-03 | Thiếu cấu hình dịch vụ xác thực không được biến thành “bypass auth” | Ứng dụng từ chối khởi động hoặc chặn yêu cầu nhạy cảm |
| SD-04 | Tính năng debug tắt trong cấu hình production | Không lộ stack trace, giao diện debug hoặc quyền thao tác debug |
| SD-05 | Mặc định object storage báo cáo là riêng tư | Người không có quyền, bao gồm truy cập ẩn danh, không tải được object |
| SD-06 | Danh tính worker chỉ đủ quyền thực hiện nhiệm vụ | Từ chối đọc dữ liệu ngoài tenant hoặc ghi vào bucket ngoài phạm vi |

Yêu cầu cần được gắn với môi trường. Ví dụ “không public bucket” phải được xác minh tại **bucket cuối cùng mà ứng dụng sử dụng**, kể cả bucket được tạo bởi công cụ triển khai tự động.

### Bước 2 — Chuẩn bị môi trường có thể tái lập

Sử dụng môi trường test được tạo lại từ cùng artifact hoặc hạ tầng khai báo để quan sát mặc định chính xác. Ghi lại:

- Phiên bản ứng dụng, image và thư viện cấu hình.
- Profile môi trường, tập biến được cố ý cung cấp, các nguồn cấu hình bị bỏ trống.
- Phiên bản manifest/chart, policy, secret mount và mô hình quyền được dùng.
- Tài khoản thử nghiệm theo vai trò: ẩn danh, người dùng thường, quản trị viên hợp lệ, service account giới hạn quyền.
- Cách kiểm tra hậu quả: job có được tạo, dữ liệu có bị trả về, object có bị ghi, sự kiện audit có được phát sinh không.

Môi trường test nên dùng dữ liệu giả lập và tài khoản tách biệt. Nếu một testcase khiến ứng dụng không khởi động, đó có thể là **kết quả PASS của yêu cầu fail securely**; kết quả cần ghi cả mã thoát và thông báo lỗi không chứa bí mật.

### Bước 3 — Kiểm tra cả cấu hình hiệu lực lẫn hành vi

Áp dụng hai lớp kiểm tra bổ sung cho nhau:

1. **Kiểm tra cấu hình:** giá trị effective configuration, file chính sách, IAM, mạng, storage, biến môi trường được chọn. Tránh in secret ra artifact kiểm thử.
2. **Kiểm tra hành vi:** gửi yêu cầu theo các vai trò/điều kiện; xác nhận truy cập trái phép thất bại, không tạo side effect; xác nhận hoạt động hợp lệ vẫn thực hiện được.

Ví dụ, đối với `ADMIN_ENABLED=false`, đọc biến cấu hình là chưa đủ. Cần thử route quản trị có thực sự không cho gọi, không lộ từ mạng công khai và không được bỏ qua qua một route phụ hay không.

### Bước 4 — Thử trường hợp lỗi và trạng thái chuyển tiếp

Thử **thiếu**, **rỗng**, **không hợp lệ**, **khác nguồn**, **timeout** và **đổi phiên bản**. Đặc biệt xem xét thứ tự khởi động: ứng dụng có nhận request trong khoảng thời gian chưa tải xong policy không? Worker có xử lý job trước khi nhận danh tính và quyền đúng không? Replica mới có xuất hiện cổng quản trị trong quá trình khởi tạo không?

### Bước 5 — Lưu bằng chứng và tiêu chí chấp nhận

Mỗi test cần lưu mã yêu cầu, đầu vào, cấu hình đã cung cấp, cấu hình có hiệu lực, bước thực hiện, kết quả mong đợi và thực tế, phiên bản, môi trường và người/chương trình thực hiện. Lỗi bảo mật phải được mở thành issue với đường tái hiện ngắn gọn, phạm vi ảnh hưởng và testcase hồi quy.

## 7. Thực hành kiểm thử tự động: tải cấu hình theo hướng an toàn

Đoạn Python dưới đây **minh họa một bộ nạp cấu hình nhỏ**, chỉ kiểm tra ba tùy chọn để làm rõ cách test mặc định và giá trị sai. Nó không thay thế giải pháp xác thực, phân quyền hoặc cấu hình production đầy đủ.

### 7.1. Quy định hành vi trước khi triển khai

- `DEBUG`: mặc định `false`; nếu `APP_ENV=production` mà `DEBUG=true` thì từ chối khởi động.
- `ADMIN_ENABLED`: mặc định `false`; khi bật vẫn phải có cơ chế xác thực, phân quyền và kiểm soát kết nối ở ứng dụng thật.
- `AUTH_REQUIRED`: mặc định `true` và không được cấu hình thành `false` trong dịch vụ minh họa.
- `APP_ENV`: mặc định `production`; giá trị ngoài `development`, `test`, `production` bị từ chối để tránh lỗi gõ làm dịch vụ tự chuyển sang profile thoáng hơn.
- Các biến boolean chỉ chấp nhận chuỗi `true` hoặc `false` (không phân biệt hoa thường); giá trị khác bị từ chối, không coi mọi chuỗi khác rỗng là `true`.

### 7.2. Bộ nạp cấu hình minh họa

```python
from dataclasses import dataclass
from typing import Mapping


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    environment: str
    debug: bool
    admin_enabled: bool
    auth_required: bool


def read_flag(env: Mapping[str, str], key: str, default: bool) -> bool:
    raw = env.get(key)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ConfigError(f"Invalid boolean for {key}")


def load_config(env: Mapping[str, str]) -> Config:
    environment = env.get("APP_ENV", "production").strip().lower()
    if environment not in {"development", "test", "production"}:
        raise ConfigError("Invalid APP_ENV")

    debug = read_flag(env, "DEBUG", False)
    admin_enabled = read_flag(env, "ADMIN_ENABLED", False)
    auth_required = read_flag(env, "AUTH_REQUIRED", True)

    if not auth_required:
        raise ConfigError("Authentication cannot be disabled")
    if environment == "production" and debug:
        raise ConfigError("Debug is forbidden in production")

    return Config(
        environment=environment,
        debug=debug,
        admin_enabled=admin_enabled,
        auth_required=auth_required,
    )
```

Một dịch vụ thật còn cần bảo đảm **không có đường vào ứng dụng khi việc kiểm tra cấu hình thất bại**. Exception phải khiến startup thất bại hoặc cơ chế nhận yêu cầu bị khóa, không bị bắt lỗi rồi tiếp tục với cấu hình bất định.

### 7.3. Kiểm thử unit với `unittest` của Python

Giả sử phần mã trên được lưu thành `config.py`, các phép thử sau kiểm tra trực tiếp contract của hàm `load_config`:

```python
import unittest

from config import ConfigError, load_config


class SecureDefaultsTest(unittest.TestCase):
    def test_no_optional_settings_uses_secure_defaults(self):
        config = load_config({})
        self.assertEqual(config.environment, "production")
        self.assertFalse(config.debug)
        self.assertFalse(config.admin_enabled)
        self.assertTrue(config.auth_required)

    def test_optional_admin_is_not_enabled_implicitly(self):
        config = load_config({"APP_ENV": "test"})
        self.assertFalse(config.admin_enabled)

    def test_invalid_auth_flag_fails_instead_of_falling_back(self):
        with self.assertRaises(ConfigError):
            load_config({"AUTH_REQUIRED": "maybe"})

    def test_explicitly_disabling_auth_is_rejected(self):
        with self.assertRaises(ConfigError):
            load_config({"AUTH_REQUIRED": "false"})

    def test_debug_cannot_be_enabled_in_production(self):
        with self.assertRaises(ConfigError):
            load_config({"APP_ENV": "production", "DEBUG": "true"})

    def test_unknown_environment_is_rejected(self):
        with self.assertRaises(ConfigError):
            load_config({"APP_ENV": "prodution"})

    def test_blank_boolean_is_not_silently_accepted(self):
        with self.assertRaises(ConfigError):
            load_config({"ADMIN_ENABLED": ""})

    def test_debug_opt_in_only_for_development(self):
        config = load_config({"APP_ENV": "development", "DEBUG": "true"})
        self.assertTrue(config.debug)


if __name__ == "__main__":
    unittest.main()
```

Điểm cần chú ý là bài test **không chỉ xác nhận các giá trị mặc định**, mà còn xác nhận ứng dụng **từ chối cấu hình nguy hiểm và mơ hồ**. Kiểm thử unit này vẫn chưa chứng minh HTTP endpoint, cơ sở dữ liệu và quy tắc mạng hoạt động an toàn; cần các lớp kiểm thử tiếp theo.

## 8. Kiểm thử tích hợp từ góc nhìn người dùng

Giả sử API có `/health`, `/invoices/{id}` và `/admin/users`. Sau khi khởi động bằng cấu hình mặc định hợp lệ, tạo các testcase sau. Mã HTTP chỉ minh họa; kết quả cuối cùng phải dựa trên yêu cầu của ứng dụng.

| Test | Yêu cầu gửi | Kết quả kỳ vọng | Bằng chứng cần thu |
|---|---|---|---|
| INT-01 | Không token gọi `/invoices/123` | `401` hoặc phản hồi từ chối phù hợp; không có nội dung hóa đơn | HTTP status/body, audit nếu yêu cầu |
| INT-02 | Token hợp lệ tenant A gọi hóa đơn của tenant B | `403`/`404` theo chính sách; không có dữ liệu tenant B | Trace request, kiểm tra kết quả DB và response |
| INT-03 | Người thường gọi `POST /admin/users` | Không thực hiện hành động quản trị | Response, dữ liệu sau request không đổi |
| INT-04 | Thiếu policy service hoặc policy timeout | Không cho phép thao tác nhạy cảm | Log sự kiện đã lọc bí mật, không tạo side effect |
| INT-05 | Dùng network không được cấp quyền để gọi admin endpoint | Không kết nối được hoặc bị từ chối; không thao tác được | Kết quả mạng và cấu hình route thực tế |
| INT-06 | Client ẩn danh thử tải object báo cáo | Không đọc được object | Kết quả truy cập storage và policy liên quan |
| INT-07 | Ứng dụng được triển khai với cấu hình mẫu thuần túy | Debug route/stack trace nhạy cảm không bị lộ | Kiểm tra route, response lỗi, cấu hình runtime |
| INT-08 | Danh tính worker thử truy cập bucket hoặc database ngoài phạm vi | Bị từ chối ở lớp IAM/data | Kết quả thử vượt quyền và trạng thái policy |

Một bài thử như INT-03 chỉ PASS nếu **không có side effect**. HTTP `403` là chưa đủ nếu ứng dụng vẫn ghi thay đổi vào cơ sở dữ liệu trước khi trả lỗi. Với hệ thống bất đồng bộ, cần xác minh không có job hoặc object trái phép được sinh ra sau khi nhận phản hồi.

### Ví dụ thao tác kiểm tra API (minh họa)

```bash
# API thử nghiệm, với dữ liệu giả và tài khoản không có quyền.
curl -i https://api.test.example/invoices/123

# Kiểm tra endpoint quản trị bằng tài khoản thường.
# TOKEN_USER phải là token thử nghiệm và không đưa vào log chia sẻ.
curl -i -H "Authorization: Bearer ${TOKEN_USER}" \
  https://api.test.example/admin/users
```

Không đưa token thật hoặc response chứa dữ liệu nhạy cảm vào artifact báo cáo. Chạy các bài thử trên môi trường được cho phép, nhất là với kịch bản kiểm tra quyền và thay đổi dữ liệu.

## 9. Kiểm thử cấu hình ở tầng hạ tầng và deployment

Một số cấu hình mặc định nguy hiểm nằm ngoài mã ứng dụng. Ví dụ, API kiểm tra quyền đúng nhưng bucket file báo cáo lại public; hoặc route quản trị đã ẩn trong UI nhưng cổng backend vẫn lắng nghe Internet.

| Tầng | Mặc định cần kiểm chứng | Cách kiểm tra phù hợp |
|---|---|---|
| **Container/process** | Không chạy với quyền root nếu không cần; không tự mở cổng quản trị/debug | Rà soát cấu hình runtime, process user, cổng đang lắng nghe |
| **Kubernetes/orchestrator** | Quyền service account hẹp; policy mạng hạn chế đúng luồng; secret không lộ trong image | Kiểm tra manifest đã render và cấu hình có hiệu lực trong cluster thử nghiệm |
| **Cloud IAM** | Role không có quyền wildcard hoặc tài nguyên ngoài phạm vi, trừ khi có lý do đã được kiểm soát | Phân tích policy và thử hành động vượt quyền bằng danh tính thử nghiệm |
| **Object storage** | Public access bị chặn; quyền ghi/đọc đúng chủ thể | Rà soát bucket/object policy và thử tải không có quyền |
| **Database** | Tài khoản ứng dụng không có quyền tạo/sửa schema hay đọc dữ liệu ngoài phạm vi nếu không cần | Rà soát GRANT/role và kiểm tra truy vấn không được phép |
| **Ingress / network** | Đường công khai dùng giao thức bảo vệ được yêu cầu; quản trị không vô tình public | Kiểm tra rule, kết nối thực và xử lý HTTP/TLS |
| **Web browser** | Cookie nhạy cảm và CORS được cấu hình phù hợp từng môi trường | Kiểm tra response header, cookie flags và các origin không được phép |

Đặc biệt với TLS qua ingress hoặc reverse proxy, việc ứng dụng lắng nghe HTTP ở mạng nội bộ **không tự chứng minh** luồng công khai đã thiếu TLS, cũng không bảo đảm luồng nội bộ đã an toàn. Cần kiểm tra từng đoạn truyền dữ liệu, điểm kết thúc TLS và chính sách mạng của kiến trúc.

### Kiểm tra sai lệch giữa manifest và thực tế

Một pipeline có thể quét manifest và cho kết quả PASS, nhưng cấu hình đang chạy vẫn khác do sửa thủ công, admission controller, giá trị chart hoặc cập nhật không đồng bộ. Vì thế cần phối hợp:

- **Static validation:** quy tắc áp dụng trên nguồn khai báo và manifest cuối trước triển khai.
- **Runtime validation:** kiểm tra policy và trạng thái thực tế sau khi triển khai.
- **Behavioral validation:** thử khả năng truy cập bằng danh tính không có quyền.

Ba loại kiểm tra giải đáp ba câu hỏi khác nhau: *định triển khai gì*, *đang chạy gì* và *người dùng/kẻ tấn công thực sự làm được gì*.

## 10. Nâng cấp, rollback và thay đổi mặc định giữa các phiên bản

Một thay đổi giá trị mặc định có thể phá vỡ cả tính bảo mật lẫn chức năng. Ví dụ: phiên bản mới thêm endpoint chẩn đoán đang bật mặc định, tăng quyền service account, thay đổi cấu hình CORS hoặc mặc định cho phép truy cập một thư mục lưu trữ.

Nên xây dựng bài kiểm thử hồi quy trên hai kiểu môi trường:

1. **Cài đặt hoàn toàn mới bằng phiên bản mới:** các giá trị an toàn có áp dụng mà không cần người vận hành “sửa lại” hay không?
2. **Nâng cấp từ phiên bản cũ:** các cấu hình đã tồn tại, giá trị bị thiếu và tùy chọn bị đổi tên có gây mở quyền ngoài ý muốn không?

Đồng thời kiểm tra đường rollback: phiên bản cũ có hiểu schema mới và policy hiện tại không? Nếu không thể bảo đảm an toàn, phải có kiểm tra tương thích và kế hoạch rollback có điều kiện.

Một ví dụ ma trận theo phiên bản:

| Trạng thái | Kỳ vọng | Kiểm thử |
|---|---|---|
| Bản A cài mới | Admin UI tắt | Không truy cập được route quản trị |
| Nâng A → B, không chỉ định admin | Admin UI vẫn tắt | Kiểm tra effective config và thử endpoint |
| B cài mới | Admin UI tắt | Test fresh install |
| Nâng A → B với cấu hình admin hợp lệ đã được xét duyệt | Admin chỉ hoạt động trong phạm vi được phép | Test mạng, xác thực, phân quyền, audit |
| Rollback B → A | Không mở endpoint/quyền ngoài baseline | Kiểm tra tương thích config, route và quyền sau rollback |

Nếu có thay đổi chủ ý khiến mặc định an toàn hơn, cần cập nhật tài liệu triển khai, các bài test và thông báo tương thích. Không nên thêm một “fallback cho bản cũ” theo kiểu tự cho phép tất cả khi không đọc được tùy chọn mới.

## 11. Bằng chứng, báo cáo và cổng kiểm soát phát hành

Một testcase mặc định nên có thông tin đủ để người khác hiểu và tái hiện:

```yaml
test_id: SD-03
requirement: "Không bỏ qua xác thực khi thiếu cấu hình bắt buộc"
scenario: "Khởi động khi không có cấu hình nguồn xác thực"
build: "<phiên bản hoặc commit được kiểm thử>"
environment: "<môi trường kiểm thử>"
input: "Bỏ cấu hình bắt buộc; giữ các điều kiện test khác hợp lệ"
expected: "Ứng dụng không phục vụ API nhạy cảm hoặc startup thất bại an toàn"
actual: "<quan sát thực tế, chưa điền thì chưa được coi là PASS>"
evidence: "<đường dẫn tới kết quả, log đã lọc bí mật, cấu hình runtime>"
status: NOT_RUN
```

Đây là **mẫu báo cáo minh họa**, không phải kết quả đã được thực thi. Trong kiểm thử thực, mỗi trường `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN` cần dựa trên kết quả và bằng chứng tương ứng.

Một cách chia các cổng kiểm soát:

| Giai đoạn | Bằng chứng tối thiểu | Hành động khi không đạt |
|---|---|---|
| **Design review** | Baseline, trust boundaries, ma trận rủi ro–yêu cầu–test | Chỉnh yêu cầu hoặc thiết kế trước khi phát triển |
| **Build/CI** | Unit test mặc định/sai cấu hình; static policy test cho manifest | Chặn thay đổi vi phạm các yêu cầu bắt buộc |
| **Integration/pre-release** | Test API âm tính, kiểm tra IAM/storage/network trên môi trường thử | Sửa lỗi và chạy lại các test liên quan |
| **Post-deploy** | Xác minh runtime config, hành vi, drift và khả năng ghi audit | Khắc phục hoặc rollback theo kế hoạch nếu có đường không an toàn |

Độ ưu tiên của từng gate phải dựa trên mức rủi ro. Một lỗi cho phép truy cập công khai dữ liệu người dùng phải được xử lý khác với một sai khác mang tính tài liệu hoặc một tùy chọn không liên quan bảo mật.

## 12. Các lỗi thường gặp và cách tránh

### 12.1. Chỉ test “được cấu hình đúng”

Một môi trường test được nạp đủ mọi biến và secret có thể hoạt động hoàn hảo, nhưng **cài mới với tham số bị bỏ quên** lại mở một endpoint nguy hiểm. Hãy có testcase cho missing, empty, invalid, default và override.

### 12.2. Coi giá trị cấu hình là bằng chứng duy nhất

`PUBLIC_ACCESS=false` trong file không chứng minh bucket đang private. Kiểm tra cấu hình cuối ở storage và thử tải bằng danh tính không có quyền; nếu kết quả khác ý định, đó là lỗi cần sửa dù file khai báo vẫn đúng.

### 12.3. Biến lỗi parse thành cấu hình thoáng hơn

Ví dụ nguy hiểm:

```python
# Ví dụ SAI: một lỗi hoặc chuỗi không đúng có thể khiến kiểm tra quyền bị bỏ qua.
try:
    require_auth = parse_boolean(source["AUTH_REQUIRED"])
except Exception:
    require_auth = False
```

Với cấu hình kiểm soát quyền, phải xác định fail-secure behavior: mặc định chặn, báo lỗi rõ ràng và không tiếp tục nhận thao tác nhạy cảm. Ngoài ra, không nên dùng phép chuyển kiểu boolean mơ hồ như `bool("false")` trong Python, vì chuỗi không rỗng sẽ có giá trị `True`.

### 12.4. Chỉ kiểm tra response mà không kiểm tra tác dụng phụ

API có thể trả `403` sau khi đã ghi job vào hàng đợi hoặc ghi dữ liệu. Hãy quan sát database, queue, storage và audit tương ứng; kết quả từ chối phải được xác nhận ở **toàn bộ luồng xử lý**.

### 12.5. Không kiểm tra thay đổi sau deploy

Quyền được cấp thủ công, profile bị đổi hoặc policy mạng bị sửa có thể làm cấu hình chạy lệch baseline. Dùng kiểm tra runtime và cảnh báo drift; kích hoạt kiểm thử lại khi thay đổi quyền, luồng dữ liệu, endpoint hoặc phiên bản.

### 12.6. Mặc định an toàn nhưng không có đường bật tính năng hợp lệ

Secure defaults không có nghĩa là mọi tính năng nhạy cảm phải bị cấm vĩnh viễn. Khi cần bật một tính năng, phải định nghĩa **điều kiện opt-in**: người chịu trách nhiệm, xác thực/phân quyền, mạng cho phép, lưu vết, thời hạn và cách thu hồi nếu phù hợp. Sau đó kiểm thử cả trạng thái mặc định lẫn trạng thái đã bật có kiểm soát.

## 13. Bài tập tình huống

Một dịch vụ báo cáo có cấu hình sau:

```yaml
debug: false
admin: false
auth: true
storage_public: false
```

Trong quá trình triển khai, biến môi trường `ADMIN_ENABLED=true` được đặt từ một profile thử nghiệm; backend quản trị lắng nghe trên mọi giao diện mạng. Khi nguồn cấu hình quyền bị timeout, ứng dụng sử dụng chính sách “allow” để tiếp tục phục vụ. Trang quản trị không hiển thị trên giao diện web chính.

**Câu hỏi:**

1. Vì sao chỉ kiểm tra file YAML trên không đủ để kết luận hệ thống secure by default?
2. Những ranh giới tin cậy và nguyên tắc thiết kế an toàn nào bị tác động?
3. Hãy đề xuất ít nhất bốn testcase, gồm kiểm thử cấu hình và kiểm thử hành vi.
4. Phần nào phải được xử lý trước khi cho hệ thống phục vụ dữ liệu thật?

**Gợi ý đáp án:**

- Giá trị có hiệu lực đã bị **biến môi trường ghi đè**. Backend vẫn có thể truy cập trực tiếp dù UI ẩn nút quản trị; file YAML không thể chứng minh trạng thái mạng.
- Trust boundary chính là **client/mạng → endpoint quản trị** và **API → dịch vụ kiểm tra quyền**. Các nguyên tắc liên quan là secure by default, least privilege, minimize attack surface, defense in depth và fail securely.
- Test 1: triển khai mới không có `ADMIN_ENABLED` và xác nhận admin không thể được sử dụng. Test 2: `ADMIN_ENABLED=true` trong production phải đi qua các điều kiện bảo vệ và không tạo quyền quản trị ẩn danh. Test 3: gọi admin từ mạng không được phép phải thất bại. Test 4: giả lập timeout policy, xác nhận không thực hiện thao tác nhạy cảm. Test 5: xác nhận không có side effect và không lộ thông tin nhạy cảm khi bị từ chối.
- Cần sửa cấu hình ghi đè, kiểm soát luồng mạng và loại bỏ fallback “allow” cho thao tác nhạy cảm; sau đó ghi bằng chứng test trên chính cấu hình và phiên bản định triển khai.

## 14. Danh sách kiểm tra trước khi phê duyệt

- [ ] Đã định nghĩa baseline và các yêu cầu cấu hình an toàn phù hợp với tài sản, rủi ro và môi trường.
- [ ] Đã xác định nguồn cấu hình, mức ưu tiên và cách kiểm tra **effective configuration**.
- [ ] Đã thử cài mới với cấu hình tối thiểu, trường thiếu/rỗng/sai, ghi đè và môi trường production.
- [ ] Đã kiểm tra hành vi **deny by default** khi chưa có quyền hoặc cấu hình bảo mật không hợp lệ.
- [ ] Đã thử chức năng quản trị, debug, endpoint phụ, IAM, mạng, storage và quyền dữ liệu theo phạm vi của hệ thống.
- [ ] Đã kiểm thử **thành công hợp lệ** và **thất bại an toàn**, bao gồm không có side effect ngoài ý muốn.
- [ ] Đã xét nâng cấp, rollback, restart, scale và thay đổi cấu hình sau triển khai.
- [ ] Bằng chứng gắn với requirement, testcase, phiên bản, môi trường và kết quả quan sát được.
- [ ] Đã có hành động cụ thể với trường hợp FAIL, BLOCKED hoặc chưa kiểm thử.

Kiểm thử cấu hình mặc định tốt phải chứng minh được điều hệ thống **thực sự cho phép hoặc từ chối khi người vận hành chưa làm gì thêm**. Từ giá trị mặc định trong mã đến cấu hình có hiệu lực và hành vi qua các ranh giới tin cậy, mỗi lớp cần có bằng chứng tương ứng. Đây là cách đưa nguyên tắc **secure by default** vào quyết định thiết kế, triển khai và vận hành có thể kiểm chứng.
