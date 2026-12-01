# Tách script nghiệp vụ dài khỏi YAML và kiểm thử độc lập

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD**, người học xây dựng pipeline GitLab CI/CD bằng `.gitlab-ci.yml` để điều phối job, stage, rule, runner, build, kiểm thử, đóng gói và triển khai. Khi pipeline phát triển, phần `script` của một job có thể dài dần với nhiều lệnh shell, điều kiện, vòng lặp và xử lý lỗi. Nếu giữ toàn bộ logic trong YAML, cấu hình khó đọc, khó tái sử dụng và khó kiểm thử ngoài runner.

Bài học này trình bày cách chuyển phần xử lý nghiệp vụ sang các tệp script được quản lý cùng mã nguồn. YAML giữ vai trò điều phối, còn script đảm nhiệm công việc cụ thể. Cách tổ chức này giúp nhóm phát triển kiểm tra cú pháp, phân tích chất lượng shell và kiểm thử logic trước khi chạy pipeline.

## 1. Nhận biết khi nào cần tách script

Một job ngắn với vài lệnh trực tiếp thường vẫn dễ hiểu:

~~~yaml
unit_tests:
  stage: test
  image: node:22
  script:
    - npm ci
    - npm test
~~~

Khi job phải thực hiện nhiều bước như kiểm tra biến đầu vào, chuẩn bị thư mục, tạo phiên bản, gọi nhiều công cụ, xử lý kết quả và dọn dẹp tài nguyên, phần YAML dễ biến thành một chương trình shell khó theo dõi. Các dấu hiệu nên tách script gồm:

- Nhiều job lặp lại cùng một nhóm lệnh.
- Khối lệnh có nhiều điều kiện hoặc xử lý lỗi lồng nhau.
- Cần chạy cùng quy trình trên máy phát triển và trong CI.
- Cần viết kiểm thử cho hàm hoặc quy tắc nghiệp vụ của script.
- Người bảo trì phải đọc một khối YAML dài mới hiểu được mục đích của job.
- Việc sửa logic thường xuyên làm tăng nguy cơ lỗi thụt lề, dấu nháy hoặc cú pháp YAML.

Tách script đặc biệt hữu ích khi logic có thể được mô tả thành một thao tác có đầu vào, đầu ra và mã thoát rõ ràng, ví dụ kiểm tra cấu hình, tạo gói, chạy migration hoặc phát hành phiên bản.

## 2. Phân chia trách nhiệm giữa YAML và script

`.gitlab-ci.yml` nên mô tả pipeline cần chạy khi nào, chạy ở stage nào, dùng môi trường nào và phụ thuộc vào job nào. Script nên mô tả cách thực hiện một công việc cụ thể.

| Thành phần | Trách nhiệm phù hợp |
|---|---|
| `.gitlab-ci.yml` | Stage, job, image, services, rules, needs, cache, artifacts, variables và lệnh gọi script |
| Script nghiệp vụ | Kiểm tra đầu vào, điều phối lệnh, xử lý lỗi, tạo kết quả và trả mã thoát |
| Thư viện script | Hàm dùng chung có thể gọi từ nhiều script |
| Kiểm thử script | Kiểm tra hàm, nhánh điều kiện, đầu vào sai và hành vi khi công cụ thất bại |

YAML không cần biết chi tiết từng bước nội bộ. Ví dụ, job kiểm thử có thể chỉ cần gọi `bash scripts/ci/test.sh`. Người đọc pipeline vẫn thấy rõ job làm gì, trong khi logic chi tiết nằm ở tệp có thể mở, review và chạy độc lập.

Không nên chuyển mọi lệnh ngắn sang một tệp riêng. Giữ các lệnh đơn giản, có ý nghĩa điều phối trực tiếp trong YAML giúp pipeline dễ đọc. Hãy tách khi script có logic đáng kể, được dùng lại hoặc cần kiểm thử riêng.

## 3. Tổ chức thư mục script

Một cấu trúc nhỏ có thể bắt đầu như sau:

~~~text
project/
├── .gitlab-ci.yml
├── scripts/
│   └── ci/
│       ├── lib.sh
│       └── test.sh
└── tests/
    └── ci/
        └── lib.bats
~~~

`scripts/ci/test.sh` là điểm vào cho job kiểm thử. `scripts/ci/lib.sh` chứa hàm dùng chung. `tests/ci/lib.bats` kiểm thử các hàm trong thư viện. Với dự án lớn hơn, có thể tách thư mục theo nhiệm vụ như `build/`, `release/`, `deploy/` hoặc `database/`.

Tên tệp nên thể hiện hành động hoặc mục đích. Tránh đặt tên chung chung như `run.sh` hay `common2.sh` khi dự án đã có nhiều script. Mỗi script nên có một nhiệm vụ chính và tránh tự thực hiện nhiều công việc không liên quan.

## 4. Xác định hợp đồng của script

Trước khi viết script, hãy ghi rõ những điều sau:

1. **Đầu vào:** đối số dòng lệnh, biến môi trường và tệp cấu hình nào được yêu cầu?
2. **Môi trường:** cần Bash hay POSIX shell, công cụ nào phải có, script chạy trong thư mục nào?
3. **Đầu ra:** script tạo tệp, thư mục, image hay báo cáo nào?
4. **Mã thoát:** giá trị nào biểu thị thành công, giá trị nào biểu thị lỗi?
5. **Tác động:** script có thay đổi môi trường, đẩy image, triển khai hay xóa dữ liệu không?

Hợp đồng rõ ràng giúp script chạy được ở cả máy phát triển và runner. Script không nên phụ thuộc ngầm vào thư mục hiện hành, một biến chỉ có trong GitLab hoặc một công cụ chưa được khai báo.

## 5. Ví dụ: đưa logic kiểm thử ra khỏi YAML

Giả sử job cần chọn môi trường chạy, kiểm tra biến đầu vào, cài dependency và chạy bộ kiểm thử. Ta tách hàm kiểm tra biến ra thư viện dùng chung.

**Tệp `scripts/ci/lib.sh`:**

~~~bash
require_env() {
  local variable_name="${1:?Cần truyền tên biến môi trường}"

  if [[ -z "${!variable_name:-}" ]]; then
    printf 'Thiếu biến môi trường bắt buộc: %s\n' "$variable_name" >&2
    return 1
  fi
}
~~~

Hàm `require_env` nhận tên biến, kiểm tra giá trị hiện tại và trả mã lỗi nếu biến chưa được thiết lập hoặc có giá trị rỗng. Hàm ghi thông báo vào stderr để log lỗi được phân biệt với dữ liệu đầu ra thông thường. Vì hàm không gọi npm, Docker hoặc GitLab API, có thể kiểm thử nó nhanh mà không cần dựng môi trường CI.

**Tệp `scripts/ci/test.sh`:**

~~~bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"

# shellcheck source=lib.sh
source "${SCRIPT_DIR}/lib.sh"

cd "${PROJECT_ROOT}"
require_env APP_ENV

npm ci
npm test
~~~

Script xác định thư mục gốc dựa trên vị trí tệp, nên không phụ thuộc job được gọi từ thư mục nào. Biến `APP_ENV` được yêu cầu rõ ràng trước khi chạy kiểm thử. Các lệnh `npm ci` và `npm test` vẫn trả mã thoát về shell; khi một lệnh thất bại, `set -e` khiến script dừng với trạng thái lỗi trong luồng thực thi thông thường.

**Tệp `tests/ci/lib.bats`:**

~~~bash
#!/usr/bin/env bats

setup() {
  local project_root
  project_root="$(cd -- "${BATS_TEST_DIRNAME}/../.." && pwd)"
  # shellcheck disable=SC1091
  source "${project_root}/scripts/ci/lib.sh"
}

@test "require_env succeeds when the variable has a value" {
  APP_ENV="test"
  run require_env APP_ENV
  [ "$status" -eq 0 ]
}

@test "require_env reports a missing variable" {
  unset APP_ENV
  run require_env APP_ENV
  [ "$status" -eq 1 ]
  [[ "$output" == *"APP_ENV"* ]]
}
~~~

Hai trường hợp kiểm thử xác nhận hàm chấp nhận biến có giá trị và từ chối biến chưa được thiết lập. Bats chạy hàm trong môi trường shell riêng và cung cấp `status` cùng `output` để kiểm tra kết quả. Có thể bổ sung trường hợp biến tồn tại nhưng rỗng, tên biến không hợp lệ hoặc đầu vào không được truyền.

## 6. Gọi script từ `.gitlab-ci.yml`

Sau khi tách logic, YAML trở nên ngắn và cho thấy rõ thứ tự kiểm tra script và kiểm thử ứng dụng:

~~~yaml
stages:
  - validate
  - test

validate_ci_scripts:
  stage: validate
  image: alpine:3.21
  before_script:
    - apk add --no-cache bash bats shellcheck
  script:
    - bash -n scripts/ci/*.sh
    - shellcheck scripts/ci/*.sh
    - bats tests/ci

test_app:
  stage: test
  image: node:22
  variables:
    APP_ENV: test
  script:
    - bash scripts/ci/test.sh
~~~

Job `validate_ci_scripts` cài công cụ kiểm tra, xác minh cú pháp Bash, chạy ShellCheck và thực hiện unit test bằng Bats. Job `test_app` cung cấp môi trường Node.js cùng biến `APP_ENV` rồi gọi script nghiệp vụ. Vì job kiểm tra script nằm ở stage trước, lỗi cú pháp hoặc lỗi unit test được phát hiện trước khi chạy kiểm thử ứng dụng.

Trong ví dụ này, runner cần hỗ trợ image container và có thể tải các image/package tương ứng. Nếu tổ chức sử dụng image nội bộ đã đóng gói sẵn Bash, Bats và ShellCheck, hãy dùng image đó để giảm thời gian cài đặt ở mỗi pipeline. Có thể dùng `needs` nếu muốn mô hình hóa phụ thuộc trực tiếp giữa các job; với thứ tự stage đơn giản, pipeline đã tự bảo đảm job ở stage `test` chờ stage `validate` hoàn tất.

## 7. Kiểm thử script độc lập trên máy phát triển

Không cần chạy toàn bộ pipeline để phát hiện mọi lỗi. Từ thư mục gốc dự án, có thể chạy các bước sau:

~~~bash
# Kiểm tra cú pháp Bash, không thực thi script
bash -n scripts/ci/lib.sh scripts/ci/test.sh

# Phân tích các lỗi shell thường gặp
shellcheck scripts/ci/lib.sh scripts/ci/test.sh

# Chạy unit test cho thư viện script
bats tests/ci

# Chạy thử quy trình kiểm thử ứng dụng
APP_ENV=test bash scripts/ci/test.sh
~~~

`bash -n` chỉ phân tích cú pháp, không chạy lệnh trong script. ShellCheck phát hiện nhiều lỗi phổ biến như biến chưa được quote, mở rộng biến không an toàn và cách dùng lệnh dễ gây lỗi. Bats kiểm tra hành vi của các hàm. Lệnh cuối chạy luồng tích hợp thực tế và cần môi trường Node.js cùng quyền truy cập dependency phù hợp.

Nên chia kiểm thử theo phạm vi:

- **Kiểm tra tĩnh:** cú pháp shell, ShellCheck, định dạng và kiểm tra tệp cần thiết.
- **Unit test:** hàm xử lý chuỗi, xác thực biến, chọn môi trường, tạo tên tag và quyết định nhánh.
- **Integration test:** gọi công cụ thật trong môi trường có dependency, kiểm tra tệp đầu ra hoặc báo cáo.
- **CI smoke test:** chạy điểm vào script trong image và runner gần với môi trường sử dụng thực tế.

Khi script có tác động bên ngoài như push image, tạo release hoặc deploy, unit test nên thay thế lệnh bên ngoài bằng mock hoặc stub. Chỉ integration test mới gọi dịch vụ thật, và phải dùng môi trường thử nghiệm được kiểm soát.

## 8. Viết script dễ bảo trì và an toàn

### Chọn shell và xử lý lỗi rõ ràng

Shebang phải khớp với cú pháp script. Nếu dùng mảng Bash, `[[ ... ]]` hoặc `BASH_SOURCE`, hãy khai báo Bash bằng `#!/usr/bin/env bash` và gọi bằng Bash. Nếu cần POSIX shell, dùng `#!/bin/sh` và tránh cú pháp riêng của Bash.

`set -euo pipefail` thường hữu ích cho script Bash:

- `-e` dừng khi lệnh thất bại trong các ngữ cảnh thực thi thông thường. Cần nhớ rằng `-e` có ngoại lệ trong điều kiện `if`, `while`, một số phép thử và danh sách `&&`/`||`; hãy xử lý rõ những lỗi được dự kiến.
- `-u` báo lỗi khi tham chiếu biến chưa được thiết lập.
- `pipefail` làm pipeline lệnh trả lỗi nếu một lệnh thành phần thất bại, thay vì chỉ lấy trạng thái của lệnh cuối.

Không dùng `|| true` để che mọi lỗi. Nếu một lệnh có thể thất bại hợp lệ, xử lý riêng và ghi rõ lý do:

~~~bash
if ! command -v optional-tool >/dev/null 2>&1; then
  printf 'Bỏ qua bước tùy chọn: optional-tool chưa được cài đặt\n'
else
  optional-tool --check
fi
~~~

### Quản lý đường dẫn, biến và đối số

- Quote biến khi truyền đường dẫn hoặc giá trị có thể chứa dấu cách: `"$PROJECT_ROOT"`.
- Xác định đường dẫn từ vị trí script nếu cần truy cập tệp trong repository.
- Truyền đối số thành từng phần tử riêng; tránh ghép chuỗi rồi dùng `eval`.
- Kiểm tra biến bắt buộc ngay đầu script và cung cấp thông báo có ích.
- Không dựa vào thứ tự tình cờ của các job hoặc nội dung còn sót trong workspace.

### Bảo vệ secrets

Token, mật khẩu và khóa truy cập phải được lưu trong CI/CD variables hoặc secret manager phù hợp, với phạm vi và quyền truy cập tối thiểu. Không ghi secret trực tiếp vào script, tham số được log công khai hoặc tệp artifact. Tránh bật `set -x` ở đoạn xử lý thông tin nhạy cảm vì shell tracing có thể in giá trị biến và lệnh đã mở rộng. Việc đánh dấu biến là masked/protected giúp giảm nguy cơ lộ log nhưng không thay thế việc kiểm soát nơi script sử dụng secret.

### Bảo đảm script có thể chạy trên runner

Nếu gọi trực tiếp `./scripts/ci/test.sh`, tệp cần quyền thực thi và shebang hợp lệ. Có thể đặt quyền bằng `chmod +x` rồi commit thay đổi mode của tệp. Nếu gọi `bash scripts/ci/test.sh`, Bash đọc tệp nên không cần quyền thực thi, nhưng shebang vẫn hữu ích khi script được chạy trực tiếp ở nơi khác.

Giữ line ending nhất quán, thường là LF cho script chạy trên Linux. Tệp dùng CRLF có thể làm shebang bị hiểu sai trên runner Unix. Có thể cấu hình `.gitattributes` để chuẩn hóa line ending cho các tệp `.sh` và kiểm tra thay đổi mode/line ending khi review.

## 9. Những lỗi thường gặp khi tách script

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chạy local được nhưng CI báo không tìm thấy tệp | Script giả định thư mục hiện hành | Tính đường dẫn gốc từ vị trí script hoặc đặt working directory rõ ràng |
| `Permission denied` | Gọi trực tiếp script chưa có quyền thực thi | Commit executable bit hoặc gọi bằng đúng interpreter |
| `bad interpreter` hoặc lỗi ở dòng đầu | Shebang sai, Bash chưa có hoặc line ending CRLF | Kiểm tra shebang, image runner và chuẩn hóa LF |
| Biến có giá trị local nhưng rỗng trong CI | Biến chưa được khai báo trong job/project/group hoặc sai phạm vi bảo vệ | Kiểm tra tên, scope và cấu hình CI/CD variables |
| Script báo thành công dù bước giữa thất bại | Pipeline shell che mất mã lỗi hoặc dùng `|| true` | Bật `pipefail`, kiểm tra mã thoát và xử lý lỗi dự kiến |
| Không thể kiểm thử hàm riêng | Hàm gắn chặt với lệnh deploy hoặc biến toàn cục | Tách hàm thuần vào thư viện, truyền đầu vào rõ ràng và mock phụ thuộc |
| Hai job có kết quả khác nhau | Mỗi job dùng image, phiên bản công cụ hoặc biến khác nhau | Khai báo môi trường và dependency nhất quán |

Khi di chuyển một khối lệnh từ YAML sang script, hãy giữ nguyên hành vi trước, sau đó mới refactor cấu trúc. So sánh biến môi trường, working directory, mã thoát, artifact và log để tránh vô tình thay đổi hành vi của job.

## 10. Bài tập thực hành

Một job release đang chứa nhiều lệnh trong `.gitlab-ci.yml`: kiểm tra tag, tạo tên image, build image, đăng nhập registry và push image. Hãy tái cấu trúc theo các bước:

1. Liệt kê đầu vào bắt buộc, công cụ cần dùng, đầu ra và các tác động bên ngoài của quy trình release.
2. Tạo một script điểm vào như `scripts/ci/release.sh` và chuyển phần xử lý ra khỏi YAML.
3. Tách các quy tắc thuần như kiểm tra định dạng tag hoặc tạo tên image thành hàm trong thư viện riêng.
4. Viết unit test cho các trường hợp hợp lệ, dữ liệu rỗng và dữ liệu sai định dạng.
5. Chạy `bash -n`, ShellCheck và Bats trên máy phát triển.
6. Cập nhật job release để chỉ thiết lập môi trường và gọi script.
7. Kiểm thử integration trên registry thử nghiệm, xác minh mã thoát và image được tạo đúng.

Không dùng thông tin xác thực thật trong unit test. Có thể thay lệnh đăng nhập/push bằng mock để xác nhận script gọi đúng lệnh và truyền đúng đối số. Chỉ thực hiện push thật trong job có quyền và điều kiện phát hành phù hợp.

## 11. Checklist trước khi hợp nhất thay đổi

- [ ] YAML tập trung vào điều phối job và gọi script theo nhiệm vụ.
- [ ] Script có shebang, interpreter và hợp đồng đầu vào/đầu ra rõ ràng.
- [ ] Script không phụ thuộc ngầm vào thư mục hiện hành.
- [ ] Biến bắt buộc được xác thực và lỗi có thông báo dễ hiểu.
- [ ] Mã thoát của lệnh quan trọng được giữ nguyên và xử lý đúng.
- [ ] Secrets được lấy từ cơ chế quản lý phù hợp, không ghi vào log hoặc artifact.
- [ ] Hàm nghiệp vụ có unit test; thao tác với công cụ/dịch vụ có integration test phù hợp.
- [ ] Bash syntax check, ShellCheck và bộ test độc lập đều đạt.
- [ ] Runner có đúng interpreter, công cụ, quyền truy cập và line ending.
- [ ] Job CI vẫn tạo đúng artifact và có hành vi tương đương trước khi tái cấu trúc.

Khi YAML giữ phần điều phối và script giữ phần thực thi, pipeline dễ đọc hơn, logic có thể được tái sử dụng và lỗi được phát hiện sớm qua kiểm thử độc lập. Đây là nền tảng để mở rộng pipeline GitLab CI/CD mà vẫn kiểm soát được chất lượng và khả năng bảo trì.
