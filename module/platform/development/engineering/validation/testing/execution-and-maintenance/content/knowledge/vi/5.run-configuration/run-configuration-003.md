# Tách cấu hình dùng chung khỏi cấu hình riêng của từng máy

Một test suite có thể chạy trên máy lập trình viên, máy kiểm thử chuyên dụng và nhiều runner trong CI/CD. Các máy này thường khác nhau về hệ điều hành, đường dẫn, cổng mạng, trình duyệt, tài nguyên và cách truy cập dịch vụ. Nếu những khác biệt đó bị trộn vào cùng một file cấu hình, test dễ chạy được trên máy này nhưng thất bại trên máy khác; việc đổi máy cũng có thể buộc nhóm sửa mã nguồn hoặc ghi đè cấu hình của người khác.

Trong vận hành kiểm thử, cần tách cấu hình mô tả hành vi và quy tắc chung của suite khỏi cấu hình mô tả tài nguyên cục bộ của từng máy. Đồng thời, cần nhận diện riêng cấu hình theo môi trường như QA hoặc staging. Cách phân lớp rõ ràng giúp nhóm chuẩn bị lần chạy nhất quán, cô lập tài nguyên giữa các worker, bảo vệ thông tin nhạy cảm và lưu lại chính xác điều kiện đã tạo ra kết quả.

## 1. Phân biệt các phạm vi cấu hình

Không phải mọi giá trị thay đổi giữa hai lần chạy đều là cấu hình riêng của máy. Trước khi quyết định đặt một giá trị ở đâu, hãy xác định phạm vi và chủ thể sở hữu giá trị đó.

| Phạm vi | Mô tả | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|---|
| Dùng chung | Quy tắc và giá trị áp dụng nhất quán cho test suite hoặc dự án. | Timeout mặc định, retry policy, tên suite, chuẩn log, browser mặc định. | File cấu hình được quản lý trong repository hoặc hệ thống cấu hình dùng chung. |
| Theo môi trường | Giá trị thay đổi theo QA, staging hoặc môi trường tích hợp. | Base URL, loại database, endpoint sandbox, feature flag theo môi trường. | File/record cấu hình môi trường được quản lý và phê duyệt. |
| Riêng máy/runner | Thông tin gắn với máy hoặc worker thực thi cụ thể. | Đường dẫn trình duyệt cài đặt, thư mục tạm, cổng local, device ID, số worker khả dụng. | File local bị loại khỏi version control, biến môi trường của runner hoặc cơ chế cấp phát tài nguyên. |
| Bí mật | Giá trị cần kiểm soát truy cập và vòng đời. | Password, token, private key, credential database. | Secret manager hoặc cơ chế cấp phát bí mật của nền tảng chạy. |
| Theo lần chạy | Thông tin chỉ có ý nghĩa với một lần thực thi. | Run ID, build ID, thời điểm, commit SHA, danh sách test được chọn. | Metadata của test run, pipeline hoặc execution record. |

Ví dụ: base URL của API QA là cấu hình theo môi trường, còn cổng local mà mock server bind trên một runner là cấu hình riêng của runner. Timeout mặc định của suite có thể dùng chung; một timeout tăng tạm thời để điều tra một test cần được ghi nhận như override có phạm vi và lý do rõ ràng.

Không nên đưa mọi khác biệt vào file local. Nếu hai runner cùng chạy trong môi trường QA nhưng một runner vô tình trỏ sang endpoint khác, kết quả giữa hai máy sẽ không còn so sánh được. Cấu hình riêng của máy chỉ nên chứa khác biệt thật sự bắt nguồn từ tài nguyên hoặc khả năng của máy đó.

## 2. Nguyên tắc thiết kế cấu hình dùng chung

Cấu hình dùng chung mô tả cách test suite hoạt động theo mặc định. Nó cần dễ đọc, có phiên bản, có người sở hữu và có thể được dùng trên nhiều máy mà không chứa đường dẫn hoặc thông tin xác thực của một cá nhân.

### 2.1. Chỉ lưu các giá trị có ý nghĩa chung

Những giá trị thường phù hợp với cấu hình dùng chung gồm:

- Quy ước tên suite, nhóm test và mức log mặc định.
- Timeout mặc định cho thao tác hoặc nhóm test, cùng đơn vị đo.
- Chính sách retry được phê duyệt và giới hạn số lần thử lại.
- Browser hoặc runtime mặc định ở mức logic, ví dụ `chromium`, không phải đường dẫn executable trên máy cụ thể.
- Quy tắc chụp ảnh, lưu trace, log và báo cáo khi test thất bại.
- Quy tắc tạo dữ liệu, dọn dữ liệu và cô lập test.
- Các cờ bật/tắt tính năng kiểm thử không chứa bí mật và được áp dụng thống nhất.
- Schema cấu hình, giá trị mặc định và các giới hạn hợp lệ.

Giá trị dùng chung nên được chọn để hoạt động trong điều kiện hỗ trợ chính thức của dự án. Không lấy cấu hình mạnh nhất của một máy cá nhân làm mặc định cho toàn bộ runner nếu các máy khác không có cùng tài nguyên.

### 2.2. Tránh thông tin phụ thuộc máy

Không đưa các giá trị sau vào file dùng chung nếu chúng chỉ đúng trên một máy:

- Đường dẫn tuyệt đối như `C:\Users\An\Downloads\chromedriver.exe` hoặc `/home/dev/tools/browser`.
- Tên máy, địa chỉ IP cục bộ, username hoặc thư mục home của cá nhân.
- Cổng local được chọn thủ công và có thể đang được tiến trình khác sử dụng.
- Device ID, serial number hoặc tên thiết bị gắn với một runner.
- Số CPU, số worker hoặc giới hạn bộ nhớ được suy ra từ cấu hình của một máy.
- Đường dẫn file log, screenshot hoặc thư mục tạm mang tính cá nhân.

Thay vì ghi đường dẫn executable cụ thể, cấu hình dùng chung có thể chỉ định browser logic và để lớp machine config hoặc cơ chế discovery tìm executable trên máy. Thay vì cố định cổng `8080` cho mọi tiến trình, có thể yêu cầu hệ điều hành cấp cổng trống rồi truyền cổng thực tế vào test.

### 2.3. Có schema và kiểm tra đầu vào

Mỗi khóa cấu hình cần có tên, kiểu dữ liệu, ý nghĩa, đơn vị, giá trị mặc định và quy tắc hợp lệ. Ví dụ `request_timeout_seconds` phải là số dương; `browser` chỉ nhận giá trị trong danh sách được hỗ trợ; `parallel_workers` phải phù hợp với năng lực runner.

Nên kiểm tra cấu hình ngay khi khởi tạo test run. Nếu thiếu một giá trị bắt buộc, sai kiểu hoặc trỏ tới đường dẫn không tồn tại, báo lỗi sớm với tên khóa và nguồn cấu hình. Tránh để test chạy một thời gian dài rồi thất bại vì một giá trị cấu hình không hợp lệ.

### 2.4. Quản lý thay đổi và phiên bản

Cấu hình dùng chung ảnh hưởng đến nhiều người và nhiều pipeline. Vì vậy, cần review thay đổi như thay đổi mã nguồn: nêu lý do, đánh giá tác động tới suite, kiểm tra schema, xác nhận tương thích và ghi revision. Khi đổi tên hoặc loại bỏ khóa, cần có giai đoạn chuyển tiếp hoặc cập nhật đồng bộ các nơi sử dụng.

Nếu cấu hình dùng chung được lưu trong repository, test run nên ghi commit/revision của file đó. Nếu lấy từ hệ thống cấu hình bên ngoài, lưu ID hoặc version record mà hệ thống cung cấp.

## 3. Quản lý cấu hình riêng của máy và runner

Cấu hình riêng của máy cung cấp thông tin để test suite sử dụng tài nguyên cục bộ. Nó không nên thay đổi quy tắc nghiệp vụ hoặc tiêu chí đạt/trượt của test.

### 3.1. Những giá trị có thể thuộc machine config

Ví dụ thường gặp:

- Đường dẫn cài đặt browser, driver, SDK hoặc tool hỗ trợ.
- Đường dẫn thư mục cache, thư mục tạm và nơi lưu artifact cục bộ.
- Cổng local cho mock server, proxy, web server hoặc database tạm.
- Device ID, simulator ID, tên thiết bị hoặc capability của thiết bị gắn với runner.
- Số worker tối đa, CPU/memory limit hoặc giới hạn concurrency được runner công bố.
- Địa chỉ dịch vụ giả lập chạy trên loopback của máy.
- Thông tin proxy cục bộ hoặc chứng chỉ tin cậy được cấp riêng cho runner.

Machine config có thể được lưu trong file như `config.local.yaml`, file `.env.local` hoặc cấu hình của agent. File này thường không được commit nếu chứa đường dẫn, tên máy hay giá trị riêng của cá nhân. Cần cung cấp một file mẫu đã loại bỏ giá trị riêng để thành viên mới biết cần khai báo những khóa nào.

### 3.2. Phát hiện tài nguyên thay vì cố định giá trị

Ưu tiên discovery khi giá trị có thể lấy từ hệ điều hành hoặc runner:

- Dùng biến môi trường do runner cấp để xác định workspace hoặc thư mục artifact.
- Tìm executable qua `PATH` hoặc cấu hình browser manager thay vì mã hóa đường dẫn cá nhân.
- Yêu cầu hệ điều hành cấp cổng trống cho service cục bộ, sau đó truyền cổng đã cấp cho test.
- Lấy số worker từ giới hạn tài nguyên của container/agent thay vì mặc định theo máy phát triển.
- Lấy thiết bị từ device farm hoặc scheduler thay vì ghim serial number vào test code.

Discovery cần có quy tắc dự phòng rõ ràng. Nếu không tìm thấy browser hoặc thiết bị tương thích, test run phải báo thiếu capability trước khi thực thi. Không âm thầm chuyển sang browser hoặc thiết bị khác vì điều đó có thể làm thay đổi phạm vi kiểm thử.

### 3.3. Cô lập tài nguyên giữa các máy và worker

Khi nhiều runner chạy đồng thời, không nên dùng chung một đường dẫn tạm, cổng cố định, tên database hoặc tài khoản có trạng thái thay đổi. Mỗi worker nên có vùng làm việc riêng hoặc tên tài nguyên được tạo từ run ID và worker ID.

Ví dụ:

```text
artifacts/
  run-2026-12-11-001/
    worker-01/
      logs/
      screenshots/
      temp/
    worker-02/
      logs/
      screenshots/
      temp/
```

Việc cô lập giúp tránh test ghi đè file, đọc nhầm bằng chứng hoặc xóa dữ liệu của worker khác. Sau khi chạy, artifact cần được chuyển về nơi lưu trữ chung với định danh run/worker rõ ràng.

### 3.4. File local và quy tắc version control

Nếu dự án dùng file machine-specific, cần xác định:

- Tên file local và vị trí tìm kiếm.
- File mẫu được commit, file giá trị thật bị ignore.
- Cách tạo file local lần đầu và cách cập nhật khi schema thay đổi.
- Quy tắc phân quyền và xử lý dữ liệu nhạy cảm.
- Cách CI cung cấp giá trị tương ứng mà không cần tạo file thủ công.

Ví dụ cấu trúc:

```text
config/
  shared.yaml             # Cấu hình dùng chung, được commit
  environments/
    qa.yaml               # Cấu hình QA được quản lý
    staging.yaml          # Cấu hình staging được quản lý
  machine.example.yaml    # File mẫu cho cấu hình riêng của máy
  machine.local.yaml      # Giá trị cục bộ, không commit
```

Quy tắc ignore phải nhắm đúng file local. Không ignore toàn bộ thư mục cấu hình vì có thể làm mất các file dùng chung cần được review và quản lý phiên bản.

## 4. Tách cấu hình theo môi trường khỏi cấu hình riêng của máy

Đây là điểm dễ nhầm khi tổ chức nhiều lớp cấu hình. Môi trường QA là một phạm vi logic có endpoint, dữ liệu và chính sách chung cho nhóm; máy runner chỉ là nơi thực thi test trong môi trường đó.

Ví dụ:

- `api_base_url=https://qa-api.example.test` là cấu hình QA.
- `browser=chromium` có thể là cấu hình dùng chung.
- `browser_binary=/opt/browser/chrome` là cấu hình riêng của runner nếu không thể tự discovery.
- `local_mock_port=0` có thể yêu cầu hệ điều hành cấp cổng tự do trên từng runner.
- `payment_provider_token` là secret được cấp theo môi trường và quyền của job.

Không nên đặt endpoint QA trong file local của từng máy nếu mọi thành viên đều cần cùng một endpoint. Cách làm đó tạo ra nhiều bản sao dễ lệch và khiến người mới phải tự tìm giá trị. Cũng không nên đặt đường dẫn executable của runner vào file QA vì cùng một môi trường có thể được kiểm thử từ nhiều hệ điều hành.

## 5. Xác định thứ tự nạp và ghi đè cấu hình

Khi có nhiều lớp cấu hình, ứng dụng kiểm thử cần một quy tắc ưu tiên xác định. Nếu thứ tự ghi đè không rõ, hai người có thể đọc cùng một file nhưng chạy với giá trị hiệu lực khác nhau.

### 5.1. Một thứ tự ưu tiên tham khảo

Một mô hình có thể dùng theo thứ tự từ thấp tới cao như sau:

1. Giá trị mặc định trong schema hoặc code.
2. Cấu hình dùng chung của dự án.
3. Cấu hình theo môi trường được chọn.
4. Cấu hình riêng của máy/runner.
5. Override tường minh của lần chạy, ví dụ tham số CLI hoặc biến môi trường do pipeline truyền.
6. Secret được resolve từ secret manager theo quyền của job.

Đây là ví dụ về cách tổ chức, không phải thứ tự bắt buộc cho mọi framework. Dự án cần công bố thứ tự thực tế, đặc biệt với secret và các giá trị do nền tảng quản lý. Một số hệ thống không nên cho phép machine config ghi đè endpoint môi trường hoặc tiêu chí an toàn.

### 5.2. Quy tắc ghi đè phải có giới hạn

Không nên cho phép mọi lớp ghi đè mọi khóa. Có thể chia khóa thành các nhóm:

- Khóa dùng chung không được ghi đè cục bộ, ví dụ quy tắc assertion hoặc tiêu chí release gate.
- Khóa theo môi trường chỉ được chọn bằng environment profile được phê duyệt.
- Khóa machine-specific được phép thay đổi đường dẫn, cổng, device và giới hạn tài nguyên.
- Khóa bí mật chỉ được resolve từ secret provider được cho phép.
- Khóa theo lần chạy chỉ được truyền bởi pipeline hoặc người vận hành có quyền.

Nếu cần override một giá trị dùng chung để điều tra, hãy ghi rõ lý do, người yêu cầu, phạm vi test, thời hạn và giá trị hiệu lực. Không để override tạm thời tồn tại vô thời hạn trong file local.

### 5.3. Ghi lại cấu hình hiệu lực

Khi khởi tạo test run, hệ thống nên tạo một bản ghi cấu hình hiệu lực đã loại bỏ dữ liệu nhạy cảm. Bản ghi cần cho biết giá trị đến từ lớp nào, revision nào và override nào đã được áp dụng.

Ví dụ, báo cáo có thể ghi:

```text
browser = chromium                 source=shared.yaml@rev-42
api_base_url = https://qa-api...   source=environment/qa.yaml@rev-18
browser_binary = /opt/chrome       source=machine.local.yaml
parallel_workers = 4               source=runner capability
request_timeout_seconds = 20       source=run override; reason=QA-218
payment_provider_token = [REDACTED] source=secret-manager@version-7
```

Không cần lưu mọi khóa nếu không liên quan, nhưng các giá trị có thể ảnh hưởng tới kết quả phải truy xuất được. Giá trị secret chỉ nên được biểu diễn bằng tên tham chiếu, version hoặc trạng thái đã resolve, không lưu nội dung thực.

## 6. Bảo vệ secret và dữ liệu nhạy cảm

Tách file local khỏi version control không tự động làm cho secret an toàn. File local có thể bị sao chép, đồng bộ lên cloud, đính kèm vào issue hoặc vô tình đưa vào log. Secret cần có cơ chế quản lý riêng.

### 6.1. Không lưu secret trong file cấu hình dùng chung

Không commit password, token, private key, cookie, credential database hoặc connection string chứa thông tin xác thực. File dùng chung chỉ nên khai báo tên tham chiếu hoặc khóa cần resolve, ví dụ:

```yaml
services:
  payment_provider:
    base_url: "${PAYMENT_PROVIDER_URL}"
    token_secret_ref: "qa/payment-provider/token"
```

Token được cấp bởi secret manager hoặc cơ chế credential binding của pipeline. Không đặt giá trị token thật vào `${PAYMENT_PROVIDER_URL}` hay bất kỳ file mẫu nào.

### 6.2. Cấp secret theo môi trường và danh tính job

CI job nên nhận quyền tối thiểu cần thiết và chỉ được truy cập secret dành cho môi trường tương ứng. Ví dụ, job QA chỉ cần token sandbox, không cần credential staging hoặc production. Nếu nền tảng hỗ trợ danh tính workload ngắn hạn, ưu tiên cơ chế đó thay cho credential dài hạn được lưu trong runner.

### 6.3. Redact log và artifact

Trước khi lưu cấu hình hiệu lực, log hoặc báo cáo, cần loại bỏ secret và dữ liệu cá nhân. Cần kiểm tra cả trường lồng nhau, header HTTP, query parameter và exception message vì token có thể xuất hiện ngoài khóa mang tên `password`.

Nếu phát hiện secret bị lộ, xử lý theo quy trình ứng phó của tổ chức: thu hồi hoặc xoay vòng credential, đánh giá phạm vi truy cập và làm sạch nơi lưu trữ theo quyền hạn. Không chỉ xóa dòng log hiển thị rồi tiếp tục dùng credential đã lộ.

## 7. Ví dụ cấu hình nhiều lớp

Ví dụ dưới đây minh họa cấu hình dùng chung, cấu hình QA và file riêng của máy. Tên khóa và cấu trúc cần điều chỉnh theo framework của dự án.

**Cấu hình dùng chung — `config/shared.yaml`:**

```yaml
test_run:
  default_timeout_seconds: 20
  retry:
    max_attempts: 1
    retry_on_infrastructure_error: false
  artifacts:
    save_screenshot_on_failure: true
    save_trace_on_failure: true

browser:
  name: "chromium"
  headless: true

execution:
  parallel_workers: 2
  log_level: "INFO"
```

**Cấu hình môi trường — `config/environments/qa.yaml`:**

```yaml
environment:
  name: "qa"
  api_base_url: "https://qa-api.example.test"
  web_base_url: "https://qa.example.test"

services:
  payment_provider:
    mode: "sandbox"
    base_url: "https://sandbox-payments.example.test"

features:
  payment_callback_v2: true
```

**File mẫu machine-specific — `config/machine.example.yaml`:**

```yaml
machine:
  browser_binary: ""       # Để trống nếu runner tự discovery
  artifact_root: ""        # Lấy từ workspace nếu để trống
  local_mock_port: 0        # 0 yêu cầu hệ điều hành cấp cổng trống

execution:
  parallel_workers: 2       # Không vượt năng lực runner
  device_id: ""             # Chỉ khai báo khi test cần thiết bị cố định
```

**File cục bộ — `config/machine.local.yaml`:**

```yaml
machine:
  browser_binary: "/opt/chromium/chrome"
  artifact_root: "/var/tmp/test-artifacts"
  local_mock_port: 0

execution:
  parallel_workers: 4
  device_id: ""
```

Trong ví dụ này, machine config cung cấp vị trí browser và artifact trên runner Linux, còn base URL và feature flag đến từ profile QA. Giá trị `parallel_workers` hiệu lực cần tuân theo cả giới hạn dùng chung và năng lực runner; không nên mặc định lấy giá trị lớn hơn chỉ vì lớp machine config có thể ghi đè.

## 8. Cách nạp cấu hình trong chương trình kiểm thử

Một loader cấu hình nên làm các việc sau theo thứ tự rõ ràng:

1. Đọc schema và giá trị mặc định.
2. Nạp cấu hình dùng chung.
3. Nạp profile môi trường đã chọn.
4. Nạp machine config nếu có và được phép.
5. Nhận override của lần chạy từ pipeline/CLI theo allowlist.
6. Resolve secret reference qua provider được cấu hình.
7. Kiểm tra kiểu, giá trị hợp lệ, khóa bắt buộc và quy tắc tương thích.
8. Tạo snapshot cấu hình hiệu lực đã redact và khởi tạo test run.

Nếu file machine config không tồn tại, loader có thể dùng discovery hoặc giá trị mặc định cho các khóa tùy chọn. Nếu một khóa bắt buộc không thể discovery, phải báo lỗi rõ ràng thay vì âm thầm dùng giá trị của máy khác.

### 8.1. Mã giả cho cơ chế hợp nhất

```python
def load_run_config(shared, environment, machine, cli_overrides, secret_provider):
    config = load_defaults_and_schema()
    config = merge_allowed(config, shared, source="shared")
    config = merge_allowed(config, environment, source="environment")
    config = merge_allowed(config, machine, source="machine")
    config = merge_allowed(config, cli_overrides, source="run")

    validate_schema(config)
    config = resolve_secret_references(config, secret_provider)
    validate_runtime_requirements(config)

    return config
```

`merge_allowed` cần kiểm tra allowlist theo từng khóa và ghi lại nguồn của giá trị cuối cùng. Không dùng phép merge đệ quy chung mà không giới hạn, vì machine config có thể vô tình ghi đè khóa môi trường hoặc chính sách kiểm thử quan trọng.

### 8.2. Ví dụ kiểm tra cấu hình đầu vào

```python
from pathlib import Path

def validate_machine_config(config):
    binary = config["machine"].get("browser_binary", "")
    if binary and not Path(binary).is_file():
        raise ValueError("machine.browser_binary does not exist")

    workers = config["execution"]["parallel_workers"]
    if not isinstance(workers, int) or workers < 1:
        raise ValueError("execution.parallel_workers must be a positive integer")

    port = config["machine"].get("local_mock_port", 0)
    if not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("machine.local_mock_port must be between 0 and 65535")
```

Đây là minh họa kiểm tra cấu trúc. Trong triển khai thực tế, cần xác minh quyền truy cập, khả năng bind cổng, phiên bản browser và tương thích giữa browser với driver trước khi chạy test.

## 9. Tích hợp cấu hình vào CI/CD

Runner CI thường được tạo mới hoặc tái sử dụng theo chính sách của nền tảng. Không nên phụ thuộc vào file local còn sót lại từ lần chạy trước.

### 9.1. Tạo cấu hình runner một cách xác định

Pipeline nên khai báo rõ:

- Profile môi trường được phép sử dụng.
- Image hoặc loại runner có browser/runtime cần thiết.
- Biến môi trường không nhạy cảm và secret binding.
- Thư mục workspace/artifact được nền tảng cấp.
- Giới hạn worker, CPU, memory và timeout job.
- Các bước kiểm tra cấu hình trước khi chạy test.

Với runner dùng lâu dài, cần có bước kiểm tra drift để phát hiện browser, driver, SDK hoặc file local đã thay đổi ngoài quy trình. Với runner tạm thời, nên khởi tạo từ image được quản lý và chỉ cấp các giá trị cần thiết cho job.

### 9.2. Không dùng lại file local không rõ nguồn gốc

Một runner được tái sử dụng có thể giữ file `machine.local.yaml` từ job trước. Nếu file chứa endpoint, device ID hoặc override cũ, job mới có thể chạy với cấu hình sai. Cần tạo file local từ template hoặc secret binding cho từng job, kiểm tra quyền và xóa dữ liệu tạm theo chính sách sau khi hoàn tất.

### 9.3. Lưu cấu hình hiệu lực cùng kết quả

Mỗi pipeline run nên lưu:

- Revision cấu hình dùng chung.
- Tên và revision profile môi trường.
- Loại runner/image và capability đã cấp.
- Các khóa machine-specific có ảnh hưởng tới test, sau khi loại bỏ dữ liệu nhạy cảm.
- Các override được truyền cho lần chạy và lý do.
- Kết quả validate cấu hình, thời điểm và test run ID.

Không cần lưu toàn bộ biến môi trường của runner vì có thể chứa secret hoặc thông tin nội bộ không liên quan. Chỉ lưu allowlist các giá trị cần truy vết và snapshot đã redact.

## 10. Xử lý lỗi và sai lệch cấu hình

Khi test thất bại, kiểm tra nguồn cấu hình trước khi quy kết lỗi cho sản phẩm. Một lỗi có thể đến từ cấu hình dùng chung sai, profile môi trường sai, machine config lỗi thời, runner thiếu capability hoặc override không được ghi nhận.

| Dấu hiệu | Nguyên nhân cấu hình có thể có | Hướng kiểm tra |
|---|---|---|
| Chỉ một máy không tìm thấy browser | Đường dẫn executable hoặc browser version riêng máy sai. | Kiểm tra machine config, PATH, browser discovery và capability runner. |
| Nhiều máy cùng gọi nhầm endpoint | Profile môi trường hoặc thứ tự nạp cấu hình sai. | Kiểm tra environment selector và giá trị hiệu lực của base URL. |
| Test chạy song song bị ghi đè file | Thư mục artifact hoặc dữ liệu dùng chung giữa worker. | Tạo workspace riêng theo run/worker ID và kiểm tra cleanup. |
| Lỗi bind cổng ngẫu nhiên hoặc cổng đã dùng | Cổng local cố định hoặc tiến trình cũ chưa dừng. | Dùng cổng do hệ điều hành cấp, ghi lại cổng thực tế và dọn tiến trình đúng chủ sở hữu. |
| CI khác máy lập trình viên | Runner image, biến môi trường, capability hoặc local override khác nhau. | So sánh snapshot cấu hình đã redact và phiên bản runner. |
| Tính năng đi vào nhánh xử lý khác | Feature flag hoặc environment profile không đồng nhất. | Kiểm tra giá trị hiệu lực, phạm vi flag và thời điểm cập nhật. |
| Lỗi xác thực với dịch vụ ngoài | Secret reference, quyền hoặc secret version sai. | Kiểm tra binding và quyền qua secret manager; không in secret ra log. |
| Chỉ một worker có kết quả bất thường | Machine config hoặc tài nguyên worker bị drift. | Đối chiếu runner identity, config revision, resource limits và artifact của worker. |

Nếu cần thay đổi cấu hình để điều tra, tạo override có phạm vi rõ ràng, ghi lý do và thời hạn, rồi chạy lại trong điều kiện đã lưu. Không thay đổi âm thầm file dùng chung chỉ để làm cho một test cụ thể đạt.

## 11. Checklist tổ chức cấu hình trước lần chạy

Trước khi bắt đầu test run, xác nhận:

- [ ] Đã phân loại từng khóa là dùng chung, theo môi trường, riêng máy, bí mật hoặc theo lần chạy.
- [ ] Cấu hình dùng chung không chứa đường dẫn cá nhân, tên máy hoặc secret.
- [ ] Cấu hình theo môi trường được chọn đúng và có revision/nguồn xác định.
- [ ] Machine config chỉ chứa giá trị phụ thuộc máy/runner và có file mẫu tương ứng.
- [ ] File local được loại khỏi version control đúng phạm vi; file dùng chung vẫn được quản lý phiên bản.
- [ ] Thứ tự nạp và allowlist ghi đè được định nghĩa rõ.
- [ ] Schema validation kiểm tra khóa bắt buộc, kiểu, đơn vị và giá trị hợp lệ.
- [ ] Browser, driver, SDK, thiết bị và các capability đã sẵn sàng.
- [ ] Cổng, thư mục tạm, workspace và dữ liệu được cô lập giữa các worker.
- [ ] Secret được cấp từ nguồn an toàn theo quyền tối thiểu và log đã redact.
- [ ] Snapshot cấu hình hiệu lực có nguồn/revision, đã loại bỏ secret và được gắn với test run.
- [ ] Runner không tái sử dụng override hoặc file local lỗi thời từ job trước.

Nếu điều kiện bắt buộc chưa đạt, dừng phần test phụ thuộc vào cấu hình đó và ghi nhận blocker. Có thể tiếp tục các phần độc lập nếu kế hoạch kiểm thử cho phép và giới hạn được nêu rõ trong kết quả.

## 12. Duy trì cấu hình khi test suite phát triển

Khi thêm framework, browser, môi trường hoặc loại runner mới, hãy cập nhật schema và file mẫu trước khi yêu cầu thành viên tự tạo khóa. Review tác động tới các profile đang dùng, quy tắc ghi đè, secret binding và pipeline. Không để một khóa mới có ý nghĩa khác nhau giữa máy cá nhân và CI.

Định kỳ rà soát khóa không còn được dùng, override tồn tại lâu, machine config không khớp schema, runner drift và profile môi trường lỗi thời. Khi đổi tên hoặc loại bỏ khóa, cập nhật loader, tài liệu, file mẫu và pipeline trong cùng một thay đổi có thể review.

Khi một test flaky, so sánh cấu hình hiệu lực của các lần chạy, gồm runner image, browser, worker count, endpoint, feature flag và dependency. Nếu điều kiện khác nhau, cần xác định yếu tố nào tác động trước khi sửa assertion hoặc tăng retry. Ghi lại snapshot giúp nhóm phân biệt lỗi của sản phẩm với khác biệt từ môi trường thực thi.

Tách cấu hình dùng chung khỏi cấu hình riêng của từng máy giúp một test suite chạy trên nhiều loại runner mà vẫn giữ được quy tắc nhất quán. Khi cấu hình theo môi trường, machine config và secret được quản lý đúng phạm vi, mỗi lần chạy có thể được dựng lại, so sánh và truy vết bằng những bằng chứng cụ thể.
