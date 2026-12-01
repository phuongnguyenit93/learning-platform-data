# Thiết kế script có thể chạy lại ngoài môi trường CI

Một job GitLab CI/CD chỉ mô tả cách Runner gọi các lệnh trong một môi trường cụ thể. Nếu toàn bộ logic kiểm tra, build hoặc đóng gói bị viết trực tiếp vào trường **script** của file **.gitlab-ci.yml**, việc chạy lại cùng quy trình trên máy lập trình viên thường khó hơn: lệnh bị phân tán trong cấu hình CI, phụ thuộc vào thư mục làm việc của Runner hoặc sử dụng biến môi trường chỉ GitLab mới cung cấp.

Một cách tổ chức dễ bảo trì là đưa logic của job vào các script được lưu trong repository. GitLab Runner và người phát triển cùng gọi một lệnh giống nhau. Nhờ vậy, bạn có thể tái hiện lỗi trên máy cá nhân, kiểm tra thay đổi trước khi push và giữ cho cấu hình pipeline ngắn gọn.

## 1. Phân biệt job và script

Job là đơn vị công việc mà GitLab lập lịch và giao cho Runner. Job quy định stage, image, điều kiện chạy, biến môi trường, artifact và lệnh khởi chạy. Script là chương trình hoặc tập lệnh thực hiện một phần công việc cụ thể, chẳng hạn cài dependency, kiểm thử hay tạo gói phát hành.

Hai thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| Job trong .gitlab-ci.yml | Chọn thời điểm chạy, môi trường, Runner và đầu ra cần lưu. |
| Script trong repository | Thực hiện logic kiểm tra, build hoặc triển khai theo các đầu vào đã xác định. |
| Người phát triển | Chạy cùng script trên máy cục bộ để kiểm tra và điều tra lỗi. |

Ví dụ, job có thể chỉ cần gọi **sh scripts/verify.sh**. Các lệnh cài đặt và kiểm thử nằm trong file verify.sh. Khi thay đổi quy trình kiểm thử, bạn sửa script một lần và cả local lẫn CI đều sử dụng phiên bản được commit đó.

## 2. Các nguyên tắc để script chạy được ở nhiều môi trường

Một script dùng được ngoài CI cần có các đặc điểm sau:

1. **Xác định thư mục dự án rõ ràng.** Script tự tìm đường dẫn repository dựa trên vị trí của chính nó, không giả định Runner hoặc người dùng đã đứng sẵn ở thư mục gốc.
2. **Khai báo phụ thuộc cụ thể.** Nêu rõ runtime và công cụ cần có, kiểm tra sự tồn tại của chúng trước khi chạy, đồng thời báo lỗi dễ hiểu nếu thiếu.
3. **Dùng đầu vào có mặc định hợp lý.** Biến cấu hình phải có giá trị mặc định để chạy local; CI có thể truyền giá trị khác khi cần.
4. **Không phụ thuộc trực tiếp vào biến riêng của CI.** Script không nên yêu cầu CI_PROJECT_DIR, CI_JOB_ID hoặc CI_COMMIT_SHA để có thể bắt đầu chạy.
5. **Trả mã thoát chính xác.** Thành công trả mã 0; lỗi trả mã khác 0 để cả terminal và GitLab đều nhận biết.
6. **Kiểm soát tác động lên file.** Tạo đầu ra ở vị trí xác định, không xóa thư mục tùy ý và không để lần chạy trước làm sai kết quả lần chạy sau.
7. **Không làm lộ bí mật.** Không in token, mật khẩu hoặc toàn bộ môi trường ra log; nhận bí mật qua cơ chế quản lý phù hợp.

Một script có thể chạy lặp lại nên tạo ra kết quả nhất quán khi nhận cùng đầu vào. Với thao tác thay đổi trạng thái, hãy hướng đến tính idempotent: chạy nhiều lần vẫn đưa hệ thống về cùng trạng thái mong muốn. Đây là yêu cầu đặc biệt quan trọng với script triển khai hoặc tạo tài nguyên.

## 3. Tổ chức script trong repository

Với một dự án Node.js minh họa, có thể đặt các script dùng chung trong thư mục **scripts/**:

~~~
my-project/
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── scripts/
│   └── verify.sh
├── src/
└── test/
~~~

Thư mục scripts chứa các thao tác có thể gọi độc lập như verify.sh, build.sh hoặc package.sh. Hãy đặt tên theo mục đích và giới hạn trách nhiệm của từng file. Nếu một script vừa kiểm thử, vừa phát hành, vừa triển khai, việc chạy lại hoặc xác định lỗi ở một bước sẽ khó kiểm soát.

Ví dụ bên dưới sử dụng Node.js 22 và npm. Nếu dự án dùng Python, Java, Go hoặc công cụ khác, hãy thay runtime và lệnh kiểm thử cho phù hợp; nguyên tắc tổ chức script vẫn giữ nguyên.

## 4. Viết script kiểm thử độc lập

Tạo file **scripts/verify.sh** với nội dung:

~~~sh
#!/bin/sh
set -eu

# Resolve the repository root from this script's location.
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd "$SCRIPT_DIR/.." && pwd)
cd "$REPO_ROOT"

# Fail early with a useful message when prerequisites are missing.
if ! command -v node >/dev/null 2>&1; then
  printf '%s\n' "Node.js is required but was not found in PATH." >&2
  exit 127
fi

if ! command -v npm >/dev/null 2>&1; then
  printf '%s\n' "npm is required but was not found in PATH." >&2
  exit 127
fi

if [ ! -f package.json ] || [ ! -f package-lock.json ]; then
  printf '%s\n' "package.json and package-lock.json are required." >&2
  exit 2
fi

# Supply a local default while allowing callers to override it.
if [ -z "${NODE_ENV:-}" ]; then
  NODE_ENV=test
fi
export NODE_ENV

printf 'Node.js: %s\n' "$(node --version)"
printf 'Test environment: %s\n' "$NODE_ENV"

# Install exactly the dependency versions recorded in the lock file.
npm ci

# Propagate the test command's exit status to the caller.
npm test
~~~

Script dùng **#!/bin/sh** để khai báo shell tương thích POSIX và **set -eu** để dừng khi lệnh thất bại hoặc khi sử dụng biến chưa được gán. Nó không dùng cú pháp riêng của Bash như mảng, [[ ... ]] hoặc process substitution, vì vậy có thể chạy bằng các shell POSIX phổ biến.

Hai dòng tính **SCRIPT_DIR** và **REPO_ROOT** giúp script tìm đúng repository dù người gọi đang đứng ở thư mục nào. Việc chuyển đến root trước khi gọi npm cũng làm cho đường dẫn package.json và package-lock.json luôn nhất quán.

Script kiểm tra Node.js, npm và hai file manifest trước khi cài dependency. Nếu thiếu công cụ, người chạy nhận thông báo cụ thể và mã thoát phù hợp. **npm ci** cài các phiên bản đã khóa trong package-lock.json và tạo lại thư mục dependency theo lockfile; **npm test** chạy lệnh test được định nghĩa trong package.json. Nếu một lệnh thất bại, trạng thái lỗi được trả về cho terminal hoặc Runner.

Để ví dụ chạy được, package.json cần có script test. Ví dụ tối thiểu sử dụng bộ kiểm thử tích hợp sẵn của Node.js:

~~~json
{
  "scripts": {
    "test": "node --test"
  }
}
~~~

Hãy tạo và commit package-lock.json bằng phiên bản npm phù hợp với dự án. Khi lockfile thay đổi, review thay đổi dependency cùng với thay đổi mã nguồn để các máy chạy cùng một tập phiên bản.

## 5. Chạy script trên máy phát triển

Người phát triển cần cài Node.js và npm cùng phiên bản tương thích với môi trường CI. Từ thư mục repository, kiểm tra cú pháp và chạy script:

~~~sh
node --version
npm --version
sh -n scripts/verify.sh
sh scripts/verify.sh
~~~

Bạn cũng có thể gọi script bằng đường dẫn đầy đủ khi đang đứng ở thư mục khác:

~~~sh
sh /path/to/my-project/scripts/verify.sh
~~~

Vì script tự xác định root từ vị trí file, lệnh vẫn tìm đúng package.json. Đây là một phép kiểm tra hữu ích cho giả định về working directory. Nếu muốn gọi trực tiếp bằng **./scripts/verify.sh**, hãy cấp quyền thực thi cho file trên hệ thống Unix và commit quyền file cùng repository. Cách gọi bằng **sh** không yêu cầu bit thực thi.

## 6. Gọi cùng script từ GitLab CI/CD

Job trong **.gitlab-ci.yml** chỉ cần chọn môi trường Node.js và gọi script:

~~~yaml
stages:
  - test

verify_project:
  stage: test
  image: node:22-alpine
  script:
    - sh -n scripts/verify.sh
    - sh scripts/verify.sh
~~~

Runner dùng image Node.js 22 để cung cấp Node.js, npm và shell. Câu lệnh thực thi chính giống với lệnh mà người phát triển chạy trên máy. GitLab bổ sung việc lập lịch job, thu thập log và hiển thị trạng thái pipeline; logic kiểm thử vẫn nằm trong repository.

Để giảm khác biệt giữa hai môi trường, hãy giữ các yếu tố sau tương thích:

- Cùng phiên bản Node.js và npm hoặc các phiên bản được dự án hỗ trợ rõ ràng.
- Cùng lockfile và lệnh cài dependency.
- Cùng lệnh kiểm thử và các tham số có ảnh hưởng đến kết quả.
- Cùng giả định về hệ điều hành, shell và công cụ hệ thống.
- Cùng cấu hình cần thiết, nhưng cung cấp bí mật bằng cơ chế riêng cho từng môi trường.

Nếu Runner dùng image khác hoặc dự án cần thêm công cụ hệ thống, hãy cài chúng trong image đã chuẩn bị sẵn hoặc trong bước thiết lập có thể tái lập. Tránh phụ thuộc vào một gói tình cờ đã có trên máy Runner.

## 7. Quản lý tham số và biến môi trường

Script dùng được ở nhiều nơi nên phân biệt biến cấu hình của ứng dụng với biến do nền tảng CI cung cấp. Một biến như NODE_ENV có thể có mặc định local là test và được người gọi ghi đè khi cần. Người phát triển truyền biến trực tiếp:

~~~sh
NODE_ENV=test sh scripts/verify.sh
~~~

GitLab cũng có thể truyền cùng biến trong job:

~~~yaml
verify_project:
  stage: test
  image: node:22-alpine
  variables:
    NODE_ENV: "test"
  script:
    - sh scripts/verify.sh
~~~

Nếu một thao tác cần mã commit hoặc mã pipeline, hãy truyền giá trị đó thành đầu vào có tên rõ ràng cho script. Chẳng hạn job có thể gọi script đóng gói với biến BUILD_REVISION lấy từ CI_COMMIT_SHORT_SHA; trên máy phát triển, người dùng có thể truyền mã commit từ Git hoặc dùng giá trị local. Nhờ vậy script chỉ phụ thuộc vào hợp đồng đầu vào của nó, không phải tên biến riêng của GitLab.

Không đưa token hoặc mật khẩu vào tham số dòng lệnh nếu chúng có thể xuất hiện trong danh sách tiến trình hoặc log. Dùng biến môi trường được bảo vệ, secret store hoặc cơ chế xác thực của công cụ. Trong GitLab, lưu giá trị nhạy cảm trong CI/CD Variables với các thuộc tính bảo vệ và che log phù hợp; trên máy phát triển, dùng kho bí mật hoặc biến môi trường của phiên làm việc. Script chỉ đọc biến cần thiết và không in giá trị của nó.

## 8. Thiết kế để chạy lại an toàn

Chạy lại script là tình huống bình thường: một job thất bại do lỗi tạm thời, một lập trình viên muốn kiểm tra lại sau khi sửa mã hoặc một pipeline được chạy lại từ giao diện GitLab. Hãy xem xét từng tác động của script:

| Tác động | Cách làm an toàn khi chạy lại |
|---|---|
| Cài dependency | Dùng lockfile và lệnh cài đặt nhất quán như npm ci. |
| Tạo thư mục đầu ra | Dùng mkdir -p và một đường dẫn đầu ra xác định. |
| Ghi file kết quả | Ghi nội dung xác định vào file đích để lần chạy sau cập nhật cùng một kết quả. |
| Tạo tài nguyên bên ngoài | Kiểm tra tài nguyên đã tồn tại và cập nhật theo trạng thái mong muốn. |
| Tạm thời tạo file hoặc thư mục | Dùng thư mục tạm riêng và dọn dẹp bằng trap khi script kết thúc. |
| Gửi thông báo hoặc kích hoạt hành động | Dùng khóa chống lặp hoặc mã định danh duy nhất nếu hành động không thể lặp tùy ý. |

Không dùng lệnh xóa đệ quy trên đường dẫn lấy trực tiếp từ biến chưa kiểm tra. Nếu cần làm sạch thư mục build, xác thực rằng đường dẫn đúng là thư mục đầu ra dự kiến trước khi xóa. Tránh dùng **rm -rf** với biến có thể rỗng hoặc có giá trị do người gọi tùy ý cung cấp.

Một thư mục tạm có thể được tạo và dọn dẹp như sau:

~~~sh
TMP_DIR=$(mktemp -d)
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup 0
trap 'exit 1' HUP INT TERM

# Use files under "$TMP_DIR" for temporary work.
~~~

Lệnh **mktemp -d** tạo thư mục riêng cho lần chạy hiện tại. Trap ở mã thoát đảm bảo thư mục tạm được dọn khi script kết thúc bình thường hoặc do tín hiệu. Chỉ xóa đúng đường dẫn được lệnh tạo ra và lưu trong biến này; không thay bằng một thư mục tùy chọn mà chưa xác thực.

Tính idempotent có nghĩa là chạy cùng thao tác nhiều lần vẫn đưa hệ thống về cùng trạng thái đích. Không phải script nào cũng có thể idempotent hoàn toàn: gửi email hoặc tạo một bản phát hành mới có thể tạo tác động mới ở mỗi lần chạy. Với các thao tác đó, hãy xác định rõ điều kiện chạy lại, kiểm tra trạng thái hiện có hoặc dùng khóa chống lặp. Với script kiểm thử, mục tiêu thường là không thay đổi mã nguồn và trả cùng kết quả với cùng đầu vào.

## 9. Xử lý lỗi và bảo vệ đầu ra

Một script tốt phải làm rõ lệnh nào thất bại và trả lỗi cho bên gọi. **set -e** giúp dừng ở nhiều trường hợp lệnh trả mã khác 0; **set -u** phát hiện biến chưa được gán. Trong shell POSIX, không nên thêm **set -o pipefail** vì tùy chọn đó không thuộc chuẩn POSIX và có thể không được hỗ trợ bởi /bin/sh trên một số image. Nếu dùng pipeline shell và cần phát hiện lỗi ở lệnh trước dấu |, hãy kiểm tra mã thoát theo cách tương thích với shell đã chọn hoặc dùng tệp tạm để tách bước.

Tránh làm mất lỗi bằng cách thêm **|| true** vào lệnh kiểm thử hoặc build. Chỉ bỏ qua lỗi khi đó là hành vi đã được thiết kế và có kiểm tra thay thế rõ ràng. Nếu một script gọi script khác, hãy giữ mã thoát của lệnh con để GitLab có thể đánh dấu job thất bại.

Log nên nêu bước đang thực hiện và thông tin đủ để điều tra, chẳng hạn phiên bản runtime, tên môi trường hoặc đường dẫn đầu ra. Không ghi toàn bộ biến môi trường, nội dung file bí mật hoặc token. Artifact cũng cần được xem là dữ liệu có thể tải xuống: không đưa khóa riêng, file cấu hình chứa mật khẩu hoặc dữ liệu nhạy cảm vào thư mục artifact.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Script chạy trong CI nhưng lỗi ở máy cá nhân | Script sử dụng biến CI, thư mục làm việc hoặc công cụ chỉ có trên Runner. | Tìm và loại bỏ giả định về CI; khai báo đầu vào, runtime và công cụ cần thiết. |
| Script chạy local nhưng thất bại trên Runner | Khác phiên bản runtime, hệ điều hành, shell hoặc quyền truy cập. | Đồng bộ phiên bản và image; kiểm tra log, quyền file và phụ thuộc hệ thống. |
| Chạy từ thư mục khác thì không tìm thấy file | Đường dẫn tương đối dựa vào working directory của người gọi. | Xác định root từ vị trí script rồi chuyển đến root trước khi dùng đường dẫn dự án. |
| Lần chạy thứ hai thất bại | Script giả định đầu ra chưa tồn tại hoặc không dọn dữ liệu tạm. | Thiết kế thao tác có thể lặp, ghi đè đầu ra đã xác định hoặc dọn thư mục tạm. |
| Job báo thành công dù test lỗi | Mã thoát bị bỏ qua hoặc lỗi bị che bởi lệnh cuối cùng thành công. | Dùng chế độ dừng khi lỗi và kiểm tra cách script truyền mã thoát. |
| Lệnh chạy không đúng trên shell của Runner | Dùng cú pháp Bash trong khi image gọi /bin/sh. | Chọn shell rõ ràng và kiểm tra cú pháp bằng đúng shell đó. |
| Log chứa thông tin nhạy cảm | Script in giá trị biến hoặc bật chế độ trace không phù hợp. | Bỏ log bí mật, tắt trace khi xử lý secrets và dùng biến được bảo vệ. |

Khi điều tra lỗi, hãy chạy đúng script với cùng phiên bản runtime, biến cấu hình và đầu vào mà job đã sử dụng. So sánh các điều kiện này trước khi kết luận nguyên nhân nằm ở GitLab hay ở mã nguồn.

## 11. Bài thực hành

1. Tạo file **scripts/verify.sh** và chuyển lệnh kiểm thử của dự án vào file đó.
2. Bổ sung kiểm tra runtime, manifest và lockfile; khi thiếu công cụ, in thông báo dễ hiểu và trả mã thoát khác 0.
3. Xác định thư mục repository từ vị trí script, rồi chạy script khi terminal đang ở một thư mục khác.
4. Gọi cùng script từ job GitLab CI bằng image có phiên bản runtime tương ứng.
5. Cố ý làm một kiểm thử thất bại và xác nhận terminal cũng như GitLab đều nhận trạng thái lỗi.
6. Chạy lại script sau khi sửa lỗi và xác nhận đầu ra nhất quán, không bị ảnh hưởng bởi file tạm từ lần trước.

## 12. Tự kiểm tra

- [ ] Tôi phân biệt được trách nhiệm của job và script.
- [ ] Script tự xác định thư mục dự án và không phụ thuộc working directory của Runner.
- [ ] Tôi biết runtime, công cụ và file manifest mà script cần.
- [ ] Tôi có thể chạy cùng script trên máy phát triển và trong GitLab CI.
- [ ] Tôi hiểu cách biến môi trường truyền cấu hình mà không buộc script phụ thuộc vào biến CI riêng.
- [ ] Script trả mã thoát đúng, không che lỗi và không ghi bí mật vào log.
- [ ] Tôi đã xem xét tác động của việc chạy lại và xử lý file tạm an toàn.
