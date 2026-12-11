# Tham số hóa môi trường, endpoint và tài khoản kiểm thử

Tham số hóa môi trường, endpoint và tài khoản kiểm thử là cách tách các giá trị thay đổi theo nơi chạy hoặc theo từng lần chạy ra khỏi logic của test. Nhờ đó, cùng một test suite có thể chạy trên máy phát triển, môi trường tích hợp, staging hoặc pipeline CI/CD mà không phải sửa mã kiểm thử mỗi lần đổi môi trường.

Một test có thể kiểm tra đăng nhập, tạo đơn hàng hoặc phân quyền. Logic của test mô tả hành vi cần xác minh; cấu hình cung cấp địa chỉ ứng dụng, endpoint của dịch vụ phụ thuộc, tài khoản có vai trò phù hợp, timeout, locale và các điều kiện chạy. Thông tin xác thực như mật khẩu, token và private key được cấp qua cơ chế quản lý secret có kiểm soát.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, cấu hình là một phần của bằng chứng kiểm thử. Nếu một lần chạy sử dụng sai endpoint, tài khoản có quyền quá cao hoặc feature flag khác dự kiến, kết quả có thể không phản ánh chất lượng của bản dựng. Muốn tái lập và truy vết, nhóm phải biết cấu hình nào đã được chọn, giá trị nào có hiệu lực, nguồn nào đã cung cấp giá trị và phiên bản nào đã được áp dụng.

## 1. Mục tiêu của tham số hóa

Tham số hóa giúp giải quyết các vấn đề thường gặp khi vận hành test suite:

- **Tái sử dụng:** một test suite có thể chạy ở nhiều môi trường bằng các profile phù hợp.
- **Tái lập:** nhóm có thể khôi phục endpoint, tài khoản, feature flag và điều kiện chạy của một test run.
- **Bảo trì:** thay hostname, timeout hoặc tài khoản không buộc phải chỉnh sửa nhiều test.
- **Kiểm soát:** cấu hình được xác thực trước khi test bắt đầu, giúp phát hiện sớm lỗi thiếu giá trị hoặc chọn nhầm môi trường.
- **Cô lập:** mỗi worker hoặc test run có thể nhận tài khoản và namespace dữ liệu riêng.
- **Bảo mật:** credential được lấy từ secret manager hoặc kho secret của CI/CD, không ghi cứng trong mã nguồn.
- **Truy vết:** metadata cấu hình được gắn với build, suite, run ID và bằng chứng.

Nếu URL được ghi trực tiếp trong nhiều test, việc đổi môi trường dễ tạo ra các nhánh mã khác nhau. Nếu một tài khoản quản trị được dùng cho mọi test, các kiểm tra phân quyền có thể cho kết quả sai. Nếu pipeline tự dùng giá trị mặc định khi thiếu cấu hình, test có thể chạy nhầm hệ thống. Tham số hóa tốt phải ngăn được những tình huống này bằng quy tắc rõ ràng và kiểm tra sớm.

## 2. Phân biệt cấu hình môi trường, tham số test và secret

Ba nhóm dữ liệu có mục đích khác nhau và cần được quản lý riêng.

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Cấu hình môi trường | Mô tả nơi và điều kiện test chạy | Environment name, base URL, locale, timezone, timeout |
| Tham số kịch bản | Mô tả dữ liệu hoặc biến thể của tình huống đang kiểm tra | Số lượng sản phẩm, loại tiền, trạng thái mong đợi, feature flag |
| Secret | Cấp quyền xác thực hoặc truy cập | Password, API token, client secret, private key |

Ví dụ, APP_BASE_URL là cấu hình môi trường; ORDER_QUANTITY=3 là tham số kịch bản; PAYMENT_API_TOKEN là secret. Không phải mọi biến môi trường đều là secret. Ngược lại, username, tenant ID hoặc hostname nội bộ có thể bị tổ chức phân loại là thông tin hạn chế dù chúng không phải mật khẩu.

Một quy tắc hữu ích là:

- Cấu hình môi trường xác định **nơi** và **cách** test chạy.
- Tham số kịch bản xác định **tình huống** mà test cần kiểm tra.
- Secret xác định **danh tính** hoặc **quyền truy cập** cần có.

Không lưu secret trong file YAML hoặc JSON thông thường chỉ vì ứng dụng có thể đọc các file đó. Không đưa secret vào tham số dòng lệnh, ví dụ tài liệu, báo cáo hay ảnh chụp màn hình.

## 3. Những giá trị thường cần tham số hóa

Tùy ứng dụng, một profile kiểm thử có thể chứa các nhóm sau:

| Nhóm cấu hình | Ví dụ | Lý do cần quản lý |
|---|---|---|
| Môi trường mục tiêu | local, integration, staging | Chọn đúng nơi chạy và quyền truy cập |
| Endpoint ứng dụng | Web URL, API URL | Ứng dụng có thể triển khai khác nhau giữa môi trường |
| Endpoint phụ thuộc | Identity, inventory, payment, storage | Các dịch vụ có thể có vòng đời triển khai riêng |
| Tham số mạng | Timeout kết nối, request timeout, proxy | Ảnh hưởng khả năng kết nối và thời gian thực thi |
| Cấu hình ứng dụng | Feature flag, locale, timezone | Có thể thay đổi hành vi hoặc định dạng dữ liệu |
| Tài khoản | Reader, buyer, operator, administrator | Mỗi test cần một vai trò xác định |
| Secret reference | Đường dẫn hoặc tên secret | Cho phép lấy credential theo quyền của job |
| Dữ liệu | Tenant, namespace, fixture, seed version | Tránh xung đột và giúp tái lập |
| Thực thi | Worker count, retry policy, test timeout | Kiểm soát thời gian và mức đồng thời |

Không cần đưa mọi thứ vào một file duy nhất. Hãy chọn cấu trúc phù hợp với framework và quy mô hệ thống, nhưng phải có một nguồn cấu hình chuẩn và quy tắc hợp nhất giá trị nhất quán.

## 4. Tổ chức profile theo môi trường

Mỗi môi trường nên có một profile được định danh rõ ràng. Profile chứa giá trị không bí mật và tham chiếu đến secret cần lấy khi chạy.

Ví dụ cấu hình YAML:

~~~yaml
settings:
  request_timeout_seconds: 15
  connect_timeout_seconds: 5
  test_timeout_seconds: 90
  max_workers: 4

environments:
  local:
    application:
      base_url: http://127.0.0.1:3000
    services:
      identity:
        base_url: http://127.0.0.1:8081
      orders:
        base_url: http://127.0.0.1:8082
    allowed_hosts:
      - 127.0.0.1

  staging:
    application:
      base_url: https://staging.example.test
    services:
      identity:
        base_url: https://identity-staging.example.test
      orders:
        base_url: https://orders-staging.example.test
    allowed_hosts:
      - staging.example.test
      - identity-staging.example.test
      - orders-staging.example.test

accounts:
  reader:
    role: read-only
    username_env: TEST_READER_USERNAME
    password_secret_ref: qa/staging/reader-password
  order_operator:
    role: order-operator
    username_env: TEST_ORDER_OPERATOR_USERNAME
    password_secret_ref: qa/staging/order-operator-password
~~~

Các hostname, tên biến và secret reference trong ví dụ là giá trị minh họa. Khi áp dụng, thay bằng profile được tổ chức phê duyệt. Không đưa mật khẩu hoặc token thật vào file này.

Có thể chia cấu hình thành file chung và file override:

~~~text
config/
  defaults.yml
  environments/
    local.yml
    integration.yml
    staging.yml
  schemas/
    test-run-config.schema.json
.env.example
.env.local
~~~

defaults.yml chứa các giá trị mặc định an toàn. File theo môi trường chỉ ghi các giá trị khác biệt. .env.example chỉ liệt kê tên biến và placeholder; .env.local chứa cấu hình riêng của máy cá nhân và phải được loại khỏi repository bằng .gitignore.

Không nên sao chép toàn bộ cấu hình thành nhiều file độc lập nếu điều đó khiến chúng dần lệch nhau. Nên dùng schema hoặc bước xác thực để bảo đảm mọi profile có đủ trường bắt buộc và đúng kiểu.

## 5. Chọn môi trường một cách tường minh

Môi trường phải được chọn bằng tham số hoặc profile có tên rõ ràng, chẳng hạn --target-env=staging hoặc TEST_ENV=staging. Tránh suy luận môi trường từ một phần hostname hoặc tên branch. Một quy tắc ngầm có thể chọn sai môi trường khi tên miền hoặc branch thay đổi.

Một số nguyên tắc:

1. Chỉ chấp nhận các môi trường nằm trong danh sách cho phép.
2. Ghi nhận môi trường được chọn vào test run.
3. Kiểm tra endpoint phải thuộc profile của môi trường đó.
4. Không mặc định local hoặc integration thành staging khi thiếu tham số.
5. Từ chối endpoint production trong test run thông thường.
6. Quyền truy cập secret phải phụ thuộc vào danh tính job và môi trường được chọn.

Với môi trường dùng chung, nên yêu cầu HTTPS và hostname allowlist. Nếu cần một hoạt động kiểm thử production được phê duyệt, hãy dùng quy trình riêng với phạm vi, tài khoản, dữ liệu, endpoint, giới hạn thao tác và người chịu trách nhiệm rõ ràng.

## 6. Tham số hóa endpoint ứng dụng và dịch vụ phụ thuộc

Một hệ thống có thể gồm web frontend, API nghiệp vụ, identity provider, inventory, payment, notification, object storage và message broker. Một biến BASE_URL duy nhất thường không mô tả đủ các đích mà test cần gọi.

Nên đặt tên theo chức năng:

| Endpoint | Tên tham số gợi ý | Mục đích |
|---|---|---|
| Web frontend | TEST_WEB_BASE_URL | Điều hướng browser test |
| API ứng dụng | TEST_API_BASE_URL | Gửi request nghiệp vụ |
| Identity provider | TEST_AUTH_ISSUER_URL | Đăng nhập và cấp token |
| Inventory | TEST_INVENTORY_BASE_URL | Kiểm tra tồn kho |
| Payment sandbox | TEST_PAYMENT_BASE_URL | Kiểm thử thanh toán giả lập |
| Object storage | TEST_STORAGE_ENDPOINT | Đọc/ghi file test |
| Message broker | TEST_BROKER_ENDPOINT | Kiểm thử luồng bất đồng bộ |

Chuẩn hóa cách kết hợp base URL, path và query parameter tại một lớp client. Không nối chuỗi tùy tiện trong từng test vì dễ tạo URL sai khi path có dấu /, base URL có prefix hoặc query cần URL encoding.

Ví dụ JavaScript:

~~~javascript
const baseUrl = new URL(config.services.inventory.base_url);
const stockUrl = new URL("v1/stock/check", ensureTrailingSlash(baseUrl));

stockUrl.searchParams.set("sku", testData.sku);

const response = await fetch(stockUrl, {
  method: "GET",
  headers: { "Accept": "application/json" },
  signal: AbortSignal.timeout(config.settings.request_timeout_seconds * 1000)
});
~~~

ensureTrailingSlash là helper minh họa để chuẩn hóa base path trước khi ghép URL. Trong dự án thật, cần kiểm tra hành vi của thư viện URL đang dùng với path prefix của dịch vụ.

Trước khi chạy, preflight nên xác minh:

- URL hợp lệ và có scheme được phép.
- Hostname thuộc allowlist của profile.
- DNS và kết nối hoạt động từ runner.
- TLS certificate hợp lệ.
- Health endpoint trả trạng thái mong đợi.
- Phiên bản dịch vụ tương thích với bản dựng cần kiểm thử.
- URL không chứa username, password hoặc token.

Không đặt token trong query string hoặc URL dạng https://user:password@host. URL có thể xuất hiện trong log, proxy, browser history và báo cáo lỗi. Credential cần được gửi qua header hoặc cơ chế xác thực phù hợp, sau đó loại bỏ khỏi log.

Không tắt xác minh TLS để vượt qua lỗi chứng chỉ. Nếu môi trường dùng CA nội bộ, hãy cấu hình trust store hoặc certificate bundle đúng cách.

## 7. Chọn mock, sandbox hay dịch vụ thật

Endpoint phải phù hợp với mục tiêu kiểm thử:

- **Mock:** cô lập test khỏi dịch vụ phụ thuộc, phù hợp với unit test hoặc tình huống cần phản hồi xác định.
- **Service virtualization:** mô phỏng hành vi của một dịch vụ phức tạp khi không thể dùng dịch vụ thật.
- **Sandbox:** kiểm tra tích hợp với nhà cung cấp qua môi trường thử nghiệm của họ.
- **Dịch vụ thật trong môi trường test:** xác minh tương tác giữa các thành phần đã triển khai cùng nhau.

Cần ghi rõ chế độ đã dùng trong metadata test run. Một test thanh toán chạy trên sandbox không chứng minh giao dịch production hoạt động. Một test dùng mock cũng không chứng minh rằng dịch vụ thật đang sẵn sàng.

Với các endpoint có thể gây tác động bên ngoài như email, SMS, thanh toán hoặc webhook, mặc định dùng sandbox, sink hoặc mock đã được phê duyệt. Nếu một bài kiểm thử cần gọi dịch vụ thật, phạm vi và giới hạn thao tác phải được xác định trước.

## 8. Tham số hóa tài khoản theo vai trò

Tài khoản kiểm thử đại diện cho danh tính và quyền của người dùng hoặc hệ thống. Mỗi test cần một vai trò phù hợp với hành vi đang kiểm tra.

| Account profile | Quyền dự kiến | Nhóm test phù hợp |
|---|---|---|
| anonymous | Chưa đăng nhập | Truy cập chức năng công khai |
| reader | Chỉ đọc | Xem dữ liệu và xác minh thao tác ghi bị từ chối |
| buyer | Tạo và xem đơn thuộc quyền | Checkout và quản lý đơn |
| order_operator | Xử lý đơn hàng theo phạm vi | Cập nhật trạng thái đơn |
| tenant_admin | Quản trị trong một tenant test | Quản lý thành viên và cấu hình tenant |
| locked_user | Đang bị khóa | Kiểm tra chính sách từ chối đăng nhập |
| service_account | Quyền API tối thiểu | Tích hợp giữa các dịch vụ |

Không dùng một tài khoản administrator cho toàn bộ suite. Làm vậy có thể khiến test phân quyền vượt qua những thao tác mà người dùng thông thường không được phép thực hiện.

Mỗi account profile nên khai báo:

- Alias và vai trò mong đợi.
- Môi trường được phép sử dụng.
- Chủ sở hữu hoặc nhóm chịu trách nhiệm.
- Secret reference hoặc cách lấy credential.
- Thời hạn hiệu lực và quy tắc xoay vòng.
- Trạng thái tài khoản cần có trước test.
- Cách reset, khóa và thu hồi.
- Tenant hoặc namespace dữ liệu tương ứng.

Ví dụ cấu hình tài khoản:

~~~yaml
test_accounts:
  reader:
    username_env: TEST_READER_USERNAME
    password_secret_ref: qa/staging/reader-password
    expected_role: read-only

  buyer:
    username_env: TEST_BUYER_USERNAME
    password_secret_ref: qa/staging/buyer-password
    expected_role: buyer
~~~

Username cũng có thể được coi là dữ liệu hạn chế. Nếu chính sách yêu cầu, lấy cả username từ secret store. Tên alias có thể dùng trong báo cáo để xác định profile mà không tiết lộ danh tính thật.

## 9. Quản lý secret và thông tin xác thực

Secret là dữ liệu có thể cấp quyền truy cập hoặc thay đổi trạng thái hệ thống. Một khi secret xuất hiện trong source code, log hoặc artifact, việc thu hồi và đánh giá phạm vi ảnh hưởng có thể tốn kém.

Các nguyên tắc cần tuân thủ:

1. Lưu secret trong secret manager hoặc kho secret của CI/CD có kiểm soát truy cập.
2. Cấp secret theo job, môi trường và thời gian cần dùng.
3. Ưu tiên credential ngắn hạn hoặc danh tính workload khi nền tảng hỗ trợ.
4. Áp dụng quyền tối thiểu và tách credential giữa các môi trường.
5. Không ghi secret vào source code, file cấu hình đã commit hoặc tài liệu.
6. Không truyền secret qua command line nếu arguments có thể bị ghi lại.
7. Không in toàn bộ object cấu hình khi debug.
8. Che hoặc loại bỏ Authorization header, cookie và trường nhạy cảm trong request/response log.
9. Xoay vòng hoặc thu hồi secret khi hết hạn, nghi ngờ bị lộ hoặc không còn cần thiết.
10. Ghi audit log về việc truy cập secret theo chính sách tổ chức.

Cấu hình chỉ nên chứa tham chiếu, ví dụ qa/staging/payment-token. Runner dùng danh tính workload hoặc cơ chế đã được cấp để đọc secret khi chạy. Không lưu giá trị secret vào snapshot test run.

Nếu phải dùng file .env cho local, file đó phải nằm trong .gitignore. .env.example chỉ chứa tên biến và placeholder. Masking của CI là lớp bảo vệ bổ sung, không phải bảo đảm tuyệt đối; thiết kế logging phải tránh thu thập secret ngay từ đầu.

## 10. Cô lập tài khoản và dữ liệu khi chạy song song

Chạy nhiều worker giúp rút ngắn thời gian pipeline, nhưng có thể tạo race condition nếu nhiều test cùng đăng nhập bằng một tài khoản, sửa cùng một hồ sơ hoặc thao tác trên cùng giỏ hàng.

Các chiến lược thường dùng:

| Chiến lược | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Tài khoản dùng chung chỉ đọc | Nhiều test chỉ đọc trạng thái ổn định | Test tra cứu hoặc kiểm tra quyền không ghi |
| Tài khoản theo worker | Mỗi worker có danh tính riêng | Test có cập nhật dữ liệu hoặc phiên |
| Tài khoản theo test run | Mỗi run tạo nhóm tài khoản riêng | Nhiều run hoạt động đồng thời |
| Tài khoản theo test case | Mỗi test có danh tính độc lập | Test thay đổi nhiều trạng thái |
| Tài khoản tạm thời | Tạo trước test và thu hồi sau test | Có API quản lý danh tính và chi phí tạo thấp |

Dữ liệu cũng cần được cô lập. Một namespace có thể gắn với run ID và worker ID, chẳng hạn qa-run-123-worker-2. Không đưa thông tin cá nhân hoặc secret vào tên namespace.

Nếu không thể cấp tài khoản riêng, có thể khóa tài nguyên, phân chia lịch chạy hoặc thiết kế lại test để không ghi vào cùng trạng thái. Mọi cơ chế khóa phải có timeout và cleanup để worker bị dừng không giữ khóa vô thời hạn.

Test nên tự chuẩn bị dữ liệu cần thiết và dọn dẹp sau khi chạy, kể cả khi assertion thất bại. Tránh để test phụ thuộc vào bản ghi do một test khác tạo ra trừ khi quan hệ đó là một phần có chủ đích của kịch bản.

## 11. Thứ tự ưu tiên và hợp nhất cấu hình

Cấu hình có thể đến từ file chung, profile môi trường, tham số run, biến môi trường và secret store. Nếu không có quy tắc ưu tiên, cùng một biến có thể nhận giá trị khác nhau tùy cách khởi chạy.

Một quy tắc hợp nhất có thể là:

1. Giá trị mặc định an toàn trong framework.
2. File cấu hình chung đã version hóa.
3. Profile của môi trường được chọn.
4. Tham số run không nhạy cảm được truyền tường minh.
5. Biến môi trường do runner hoặc CI/CD cấp để ghi đè các trường được phép.
6. Secret được phân giải riêng từ secret store theo quyền của job.

Đây là một quy ước tham khảo; dự án có thể chọn thứ tự khác. Điều quan trọng là phải ghi thành hợp đồng cấu hình, triển khai nhất quán và có thể xác định nguồn của giá trị cuối cùng.

Không cho phép mọi biến có thể ghi đè mọi trường. Ví dụ, TEST_API_BASE_URL chỉ được phép ghi đè endpoint nếu hostname vẫn thuộc allowlist của môi trường. Một pull request không đáng tin cậy không được tự chọn profile có quyền truy cập secret cao.

Với môi trường và endpoint quan trọng, nên yêu cầu truyền tường minh. Thiếu tham số phải làm preflight thất bại với thông báo tên trường cần bổ sung, thay vì âm thầm dùng giá trị cũ.

## 12. Xác thực cấu hình trước khi thực thi

Kiểm tra cấu hình ngay khi khởi động giúp phát hiện lỗi trước test đầu tiên. Một preflight tốt kiểm tra cả tính đầy đủ, kiểu dữ liệu, tính tương thích và quyền truy cập.

| Hạng mục | Kiểm tra |
|---|---|
| Environment | Nằm trong danh sách cho phép |
| Endpoint | URL hợp lệ, host đúng profile, scheme đúng chính sách |
| Dịch vụ | DNS, kết nối, TLS và health check đạt |
| Account | Profile tồn tại, vai trò và trạng thái đúng |
| Secret | Tham chiếu tồn tại, job có quyền đọc, credential còn hiệu lực |
| Timeout | Số dương và nằm trong giới hạn |
| Concurrency | Không vượt giới hạn runner hoặc môi trường |
| Feature flag | Giá trị phù hợp với mục tiêu test |
| Data namespace | Hợp lệ và không xung đột với run khác |
| Tương thích | Ví dụ payment sandbox phải đi với endpoint sandbox |

Ví dụ kiểm tra rút gọn bằng Python:

~~~python
from urllib.parse import urlparse

ALLOWED_ENVIRONMENTS = {"local", "integration", "staging"}

def validate_run_config(config, allowed_hosts):
    errors = []

    environment = config.get("environment")
    if environment not in ALLOWED_ENVIRONMENTS:
        errors.append("environment is missing or not allowed")

    endpoints = {
        "application": config.get("application", {}).get("base_url"),
        "identity": config.get("services", {}).get("identity", {}).get("base_url"),
        "orders": config.get("services", {}).get("orders", {}).get("base_url"),
    }

    for name, value in endpoints.items():
        if not value:
            errors.append(f"{name}.base_url is required")
            continue

        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            errors.append(f"{name}.base_url must be an absolute HTTP(S) URL")
            continue

        if parsed.username or parsed.password:
            errors.append(f"{name}.base_url must not contain credentials")

        if parsed.hostname not in allowed_hosts:
            errors.append(f"{name}.base_url host is not allowed")

        if environment != "local" and parsed.scheme != "https":
            errors.append(f"{name}.base_url must use HTTPS outside local")

    execution = config.get("execution", {})
    if execution.get("request_timeout_seconds", 0) <= 0:
        errors.append("request_timeout_seconds must be positive")

    if execution.get("max_workers", 0) < 1:
        errors.append("max_workers must be at least 1")

    if errors:
        raise ValueError("Invalid test configuration: " + "; ".join(errors))
~~~

Đây là ví dụ minh họa, cần bổ sung schema validation, giới hạn tối đa, kiểm tra secret reference và xác minh vai trò tài khoản theo hệ thống thực tế. Allowlist phải đến từ nguồn tin cậy, không được lấy từ chính endpoint đang cần xác minh.

Thông báo lỗi nên nêu tên trường và nguyên nhân nhưng không in giá trị nhạy cảm. Ví dụ, “thiếu services.orders.base_url” an toàn hơn việc dump toàn bộ cấu hình đã phân giải.

## 13. Đưa cấu hình vào test framework

Sau khi được nạp và xác thực, cấu hình nên được cung cấp cho test thông qua fixture, dependency injection hoặc đối tượng context dùng chung. Test không nên tự đọc biến môi trường ở từng hàm vì điều đó tạo nhiều nguồn cấu hình khó kiểm soát.

Ví dụ với pytest:

~~~python
import os
import pytest

from test_settings import load_test_settings

def pytest_addoption(parser):
    parser.addoption(
        "--target-env",
        action="store",
        default=os.getenv("TEST_ENV"),
    )
    parser.addoption(
        "--test-account",
        action="store",
        default=os.getenv("TEST_ACCOUNT", "reader"),
    )

@pytest.fixture(scope="session")
def test_settings(pytestconfig):
    environment = pytestconfig.getoption("--target-env")
    if not environment:
        raise pytest.UsageError("--target-env or TEST_ENV is required")

    return load_test_settings(
        environment=environment,
        account_name=pytestconfig.getoption("--test-account"),
    )

@pytest.fixture(scope="session")
def api_client(test_settings):
    return ApiClient(
        base_url=test_settings.api_base_url,
        timeout=test_settings.request_timeout_seconds,
        credentials=test_settings.credentials,
    )
~~~

ApiClient và load_test_settings đại diện cho thành phần của dự án. Credential nên được lấy từ secret provider trong lúc khởi tạo fixture và không được hiển thị trong repr, log hoặc exception.

Test có thể tập trung vào hành vi:

~~~python
def test_reader_cannot_create_order(api_client):
    response = api_client.post(
        "/orders",
        json={"items": ["sample-item"]},
    )

    assert response.status_code == 403
~~~

Lệnh chạy chỉ chọn profile và alias tài khoản:

~~~bash
pytest --target-env=staging --test-account=reader
~~~

Không truyền password trong lệnh. Nếu thiếu credential, endpoint không hợp lệ hoặc account profile không tồn tại, lần chạy phải dừng ở bước chuẩn bị với thông báo không tiết lộ bí mật.

## 14. Snapshot cấu hình và khả năng tái lập test run

Chỉ lưu tên profile như staging có thể không đủ để tái lập một test run, vì nội dung profile có thể được cập nhật sau đó.

Mỗi run nên lưu metadata đã làm sạch gồm:

- Environment name và config version.
- Commit hoặc version của file cấu hình.
- Endpoint đã chọn nếu chính sách cho phép lưu.
- Feature flag, locale, timezone và timeout.
- Phiên bản test suite, runner và dependency.
- Account alias và role identifier, không lưu password.
- Secret reference hoặc version identifier, không lưu giá trị secret.
- Namespace dữ liệu và phương pháp seed.
- Build ID, run ID, thời điểm phân giải cấu hình và worker.

Snapshot phải loại bỏ password, token, cookie, private key và dữ liệu nhạy cảm. Endpoint nội bộ, tên tài khoản hoặc tenant ID cũng cần tuân theo chính sách phân loại dữ liệu.

Cấu hình của một test run nên bất biến sau khi bắt đầu. Nếu cần thay endpoint, tài khoản hoặc feature flag giữa chừng, hãy kết thúc hoặc tách run theo quy tắc của nhóm rồi tạo run mới. Thay đổi âm thầm khiến các test trong cùng run không còn cùng điều kiện.

Có thể lưu config_version, commit cấu hình hoặc config_hash để nhận diện profile. Hash không thay thế snapshot đã lưu và không nên được tính trên dữ liệu chứa secret nếu kết quả có thể làm lộ thông tin qua so sánh hoặc suy đoán.

## 15. Tích hợp vào CI/CD

Pipeline nên chọn môi trường từ nguồn được kiểm soát, xác thực cấu hình, phân giải secret, chuẩn bị tài khoản và dữ liệu, rồi mới chạy test.

Luồng khái niệm:

~~~mermaid
flowchart TD
    A["Commit hoặc trigger"] --> B["Chọn profile môi trường"]
    B --> C["Nạp cấu hình có version"]
    C --> D["Validate endpoint và tham số"]
    D --> E{"Preflight đạt?"}
    E -- "Không" --> F["Dừng và báo lỗi cấu hình"]
    E -- "Có" --> G["Cấp secret theo quyền job"]
    G --> H["Chuẩn bị tài khoản và dữ liệu"]
    H --> I["Thực thi test suite"]
    I --> J["Lưu report đã làm sạch"]
    J --> K["Gắn config metadata với test run"]
~~~

Ví dụ pipeline minh họa:

~~~yaml
test_job:
  inputs:
    environment: integration
    suite: order-regression

  steps:
    - name: Load configuration
      run: load-config --environment integration

    - name: Validate configuration
      run: validate-test-config

    - name: Resolve secrets
      run: resolve-secret-references

    - name: Prepare test accounts and data
      run: prepare-test-fixtures

    - name: Run tests
      run: execute-suite order-regression

    - name: Publish sanitized report
      run: publish-test-report
~~~

Đây là cấu trúc khái niệm, không phải cú pháp dùng trực tiếp cho một nền tảng CI cụ thể. Khi triển khai, cần bảo đảm:

- Cấu hình môi trường đến từ phiên bản được phê duyệt.
- Secret chỉ được cấp cho job cần dùng.
- Job từ pull request không đáng tin cậy không được đọc secret có quyền cao.
- Endpoint được xác minh trước khi test bắt đầu.
- Tài khoản và dữ liệu được cấp theo phạm vi run hoặc worker.
- Report và log được làm sạch trước khi lưu.
- Artifact ghi lại config version, build, suite và metadata run.
- Lỗi preflight được phân loại là lỗi cấu hình hoặc môi trường, không tự động thành defect sản phẩm.

Job test thường chỉ cần quyền gọi API và thao tác dữ liệu trong namespace được cấp. Không cấp quyền quản trị toàn bộ môi trường nếu test không cần.

## 16. Khác biệt giữa local, integration và staging

Cùng một test suite có thể chạy ở nhiều môi trường, nhưng profile và quyền cần phù hợp với mục tiêu.

| Môi trường | Mục đích | Endpoint và phụ thuộc | Tài khoản và dữ liệu |
|---|---|---|---|
| Local | Phát triển và debug nhanh | Localhost, container hoặc mock | Tài khoản giả lập, dữ liệu tạo mới |
| Integration | Kiểm tra giao tiếp giữa thành phần | Dịch vụ tích hợp và sandbox | Tài khoản test riêng, seed có kiểm soát |
| Staging | Xác minh gần với cấu hình phát hành | Endpoint staging và dịch vụ sandbox đã phê duyệt | Tài khoản staging, dữ liệu tổng hợp hoặc đã xử lý theo chính sách |

Một số hệ thống có thêm môi trường ephemeral cho từng pull request hoặc môi trường performance riêng. Hãy thêm profile và allowlist tương ứng, thay vì tái sử dụng staging một cách ngầm định.

Không dùng production làm môi trường mặc định cho test. Nếu có hoạt động kiểm tra production được phê duyệt, phải có quy trình riêng với phạm vi, tài khoản, dữ liệu, endpoint, giới hạn thao tác và người chịu trách nhiệm.

## 17. Phát hiện và xử lý configuration drift

Configuration drift xảy ra khi môi trường thực tế khác với cấu hình đã khai báo. Ví dụ:

- File cấu hình trỏ đến endpoint staging nhưng biến môi trường ghi đè bằng host khác.
- DNS hoặc routing đưa request tới dịch vụ không đúng phiên bản.
- Account alias vẫn là reader nhưng quyền thực tế đã bị nâng lên.
- Feature flag thay đổi giữa hai lần chạy.
- Secret reference trỏ đến credential đã hết hạn hoặc bị thu hồi.
- Worker dùng một profile cũ do cache cấu hình.

Quy trình điều tra:

1. So sánh config version và metadata của hai test run.
2. Kiểm tra giá trị cuối cùng sau khi hợp nhất các nguồn cấu hình.
3. Xác minh endpoint, hostname, TLS và phiên bản dịch vụ.
4. Kiểm tra account alias, role và trạng thái credential mà không in secret.
5. Đối chiếu feature flag và tham số thực thi.
6. So sánh thời điểm sai lệch với lịch sử triển khai hoặc thay đổi cấu hình.
7. Ghi nguyên nhân, cập nhật profile và tạo run mới với cấu hình đúng.

Nên phát hiện drift bằng preflight và kiểm tra định kỳ, không đợi đến khi nhiều test thất bại. Nếu endpoint hoặc quyền tài khoản không khớp với profile đã phê duyệt, dừng run hoặc đánh dấu BLOCKED theo quy ước. Không tiếp tục với điều kiện chưa xác định.

Không sửa lịch sử test run cũ để làm cho nó trông như đã dùng cấu hình mới. Hãy giữ nguyên metadata của lần chạy và gắn bản sửa với run tiếp theo.

## 18. Những sai lầm thường gặp

**Ghi cứng URL trong test:** chuyển môi trường đòi hỏi sửa mã và dễ tạo nhánh khác nhau. Đưa endpoint vào profile có tên.

**Dùng một base URL cho mọi dịch vụ:** làm mờ ranh giới phụ thuộc và khó kiểm tra cấu hình riêng. Định danh endpoint theo dịch vụ.

**Dùng tài khoản admin cho mọi test:** làm mất ý nghĩa của kiểm tra phân quyền. Chọn danh tính theo vai trò cần xác minh.

**Dùng chung tài khoản có thể ghi cho nhiều worker:** tạo xung đột dữ liệu và lỗi không ổn định. Cô lập tài khoản hoặc trạng thái theo worker/run.

**Đặt mật khẩu trong YAML hoặc .env đã commit:** credential có thể tồn tại trong lịch sử repository. Dùng secret manager hoặc kho secret của CI/CD; thu hồi secret nếu đã lộ.

**Dùng fallback ngầm khi thiếu biến bắt buộc:** pipeline có thể chạy với môi trường ngoài ý muốn. Fail fast và nêu tên trường bị thiếu.

**Không kiểm tra endpoint trước khi chạy:** test có thể gọi nhầm hệ thống hoặc dịch vụ chưa sẵn sàng. Xác minh URL, allowlist, TLS và health check.

**In toàn bộ cấu hình để debug:** log có thể làm lộ token hoặc dữ liệu hạn chế. Chỉ log metadata không nhạy cảm.

**Thay đổi cấu hình giữa test run:** các test không còn cùng điều kiện. Tạo run mới hoặc ranh giới thực thi có ghi nhận.

**Chỉ lưu tên profile mà không lưu version:** không thể biết nội dung profile tại thời điểm chạy. Lưu config version hoặc snapshot đã làm sạch.

**Tắt TLS verification để vượt qua lỗi chứng chỉ:** che giấu cấu hình trust sai. Cài CA hoặc certificate bundle phù hợp.

**Dùng dữ liệu thật không kiểm soát:** có thể làm lộ thông tin và khiến kết quả phụ thuộc trạng thái ngoài dự kiến. Dùng dữ liệu tổng hợp hoặc dữ liệu đã xử lý theo chính sách.

## 19. Checklist cấu hình một test run

**Trước khi chạy**

- [ ] Chọn môi trường từ danh sách được phép.
- [ ] Nạp đúng phiên bản file cấu hình và profile override.
- [ ] Kiểm tra trường bắt buộc, kiểu dữ liệu và giới hạn.
- [ ] Xác minh endpoint, allowlist, TLS và health check.
- [ ] Xác định mock, sandbox hay dịch vụ thật cho từng tích hợp.
- [ ] Kiểm tra account alias, vai trò, trạng thái và quyền.
- [ ] Xác minh secret reference bằng danh tính của job.
- [ ] Tạo namespace và dữ liệu riêng theo run/worker khi cần.
- [ ] Xác nhận timeout, concurrency, locale và timezone.
- [ ] Kiểm tra logging không thu thập secret.

**Trong khi chạy**

- [ ] Giữ cấu hình bất biến trong phạm vi test run.
- [ ] Theo dõi lỗi endpoint, xác thực và hết hạn credential.
- [ ] Ghi config version và metadata cần thiết vào run.
- [ ] Không in token, password, cookie hoặc private key.
- [ ] Theo dõi xung đột tài khoản và dữ liệu khi chạy song song.
- [ ] Ghi nhận mọi thay đổi cấu hình có kiểm soát.

**Sau khi chạy**

- [ ] Lưu snapshot cấu hình đã làm sạch hoặc config version.
- [ ] Kiểm tra report và artifact đã loại bỏ dữ liệu nhạy cảm.
- [ ] Thu hồi hoặc dọn tài khoản, token và namespace tạm theo chính sách.
- [ ] Ghi nhận drift hoặc lỗi cấu hình đã phát hiện.
- [ ] Xoay vòng hoặc thu hồi credential nếu có dấu hiệu bị lộ.
- [ ] Giữ liên kết giữa run, build, suite, config version và bằng chứng.

## 20. Nguyên tắc vận hành

Tham số hóa môi trường, endpoint và tài khoản kiểm thử cần duy trì các nguyên tắc sau:

1. **Tách cấu hình khỏi logic test:** thay đổi môi trường không buộc sửa mã kịch bản.
2. **Nguồn cấu hình rõ ràng:** mỗi giá trị có nguồn, thứ tự ưu tiên và kiểu dữ liệu xác định.
3. **Endpoint có giới hạn:** chỉ gọi host được phép cho môi trường đã chọn.
4. **Danh tính đúng vai trò:** tài khoản phản ánh quyền cần kiểm tra và có chủ sở hữu.
5. **Secret được bảo vệ:** credential được cấp qua cơ chế bảo mật và không xuất hiện trong log hoặc snapshot.
6. **Xác thực sớm:** thiếu hoặc sai giá trị phải được phát hiện trước khi thực thi.
7. **Run có thể tái lập:** metadata cấu hình, phiên bản và điều kiện chạy được lưu sau khi loại bỏ dữ liệu nhạy cảm.
8. **Tài nguyên được cô lập:** tài khoản và dữ liệu tránh xung đột giữa worker và test run.
9. **Thay đổi có lịch sử:** cấu hình của run đang chạy không bị thay đổi âm thầm.
10. **Quyền tối thiểu:** runner chỉ có quyền cần thiết trong môi trường và namespace được giao.

Khi cấu hình được tham số hóa và kiểm soát, cùng một test suite có thể chạy trên nhiều môi trường mà vẫn giữ logic nhất quán. Endpoint được xác minh, tài khoản phản ánh đúng vai trò, secret được bảo vệ và phiên bản cấu hình được gắn với test run. Nhờ đó, nhóm có thể tái lập điều kiện kiểm thử, điều tra sai lệch và đánh giá kết quả dựa trên bằng chứng rõ ràng.

