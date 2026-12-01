# Mã thoát của lệnh và cách làm job thất bại đúng nguyên nhân

Trong GitLab CI/CD, runner xác định kết quả thực thi của job dựa trên trạng thái kết thúc của script và cách cấu hình job xử lý kết quả đó. Một lệnh kiểm thử phát hiện lỗi phải truyền được mã thoát thất bại về job; ngược lại, một lệnh tìm kiếm không có kết quả hoặc một bước tùy chọn có thể trả mã khác 0 mà không nhất thiết là lỗi của toàn bộ công việc. Hiểu đúng mã thoát giúp pipeline phản ánh trung thực chất lượng build, kiểm thử và đóng gói.

Bài học thuộc chương **Job và script** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ tìm hiểu quy ước mã thoát, cách shell truyền trạng thái của lệnh, các trường hợp lỗi bị che khuất, cách kiểm tra và chuyển tiếp mã lỗi, rồi áp dụng vào job GitLab CI/CD.

## 1. Mã thoát cho biết điều gì?

Mỗi tiến trình khi kết thúc thường trả về một số nguyên gọi là mã thoát (exit status hoặc exit code). Theo quy ước phổ biến của shell Unix:

- `0`: lệnh hoàn thành thành công.
- Khác `0`: lệnh báo rằng đã xảy ra lỗi hoặc điều kiện mà lệnh kiểm tra không đạt.

Mã khác `0` không có cùng ý nghĩa ở mọi chương trình. Một số lệnh dùng các giá trị khác nhau để biểu thị từng tình huống. Vì vậy, khi xử lý lỗi, cần hiểu hợp đồng của lệnh đang gọi thay vì mặc định rằng mọi mã khác `0` đều là sự cố nghiêm trọng.

Ví dụ với lệnh `test`:

```sh
test -f package.json
echo $?
```

Nếu file `package.json` tồn tại và là file thông thường, `test` trả về `0`; nếu điều kiện không đúng, nó trả về mã khác `0`. Biến đặc biệt `$?` chứa mã thoát của lệnh vừa chạy gần nhất. Vì `echo` cũng là một lệnh, hãy đọc `$?` ngay sau lệnh cần kiểm tra:

```sh
test -f package.json
status=$?
echo "Mã thoát của test: $status"
```

Lệnh `exit` kết thúc shell script và trả mã được chỉ định cho tiến trình gọi:

```sh
#!/usr/bin/env bash

echo "Bắt đầu kiểm tra"
exit 0
```

Nếu script kết thúc bằng `exit 1`, shell gọi script sẽ nhận mã `1`. Trong GitLab CI/CD, mã thoát thất bại của script thường làm job chuyển sang `failed`, trừ khi cấu hình job cho phép lỗi hoặc có cơ chế xử lý khác.

### Một số mã thoát thường gặp

| Mã | Ý nghĩa thường gặp | Cách diễn giải |
|---|---|---|
| `0` | Thành công | Điều kiện hoặc thao tác được yêu cầu đã hoàn thành |
| `1` | Lỗi chung hoặc điều kiện không đạt | Cần đọc thông báo của chương trình để biết nguyên nhân |
| `2` | Thường là cách dùng sai hoặc lỗi cú pháp đối số | Kiểm tra tham số, tùy chương trình |
| `126` | Có thể tìm thấy lệnh nhưng không thực thi được | Kiểm tra quyền thực thi hoặc định dạng file |
| `127` | Không tìm thấy lệnh | Kiểm tra tên lệnh, PATH và công cụ trong image |

Đây là các quy ước thường thấy, không phải bảng chuẩn bắt buộc cho mọi chương trình. Tài liệu của công cụ cụ thể luôn là căn cứ để giải thích mã thoát.

## 2. GitLab Runner sử dụng mã thoát của script

Trong file `.gitlab-ci.yml`, phần `script` khai báo các lệnh runner cần thực thi. Khi script kết thúc, runner nhận trạng thái từ shell và báo kết quả job về GitLab.

Ví dụ đơn giản:

```yaml
stages:
  - verify

check_files:
  stage: verify
  script:
    - echo "Kiểm tra file đầu vào"
    - test -f package.json
    - echo "Đã tìm thấy package.json"
```

Nếu `package.json` tồn tại, lệnh `test` trả về `0` và script có thể hoàn tất thành công. Nếu file không tồn tại, `test` trả mã khác `0`. Trong môi trường thực thi CI, runner thường chạy script với cơ chế dừng khi có lệnh thất bại; job sẽ được đánh dấu failed. Cách runner tạo script và tùy chọn shell có thể khác nhau theo executor và cấu hình, vì vậy không nên dựa vào giả định ngầm về shell khi viết logic quan trọng.

Một script cũng có thể tự kiểm soát mã trả về. Ví dụ sau chỉ kết thúc thành công khi cả hai bước đều hoàn tất:

```sh
#!/usr/bin/env bash
set -e

./ci/install-dependencies.sh
./ci/run-tests.sh
echo "Các bước đã hoàn tất"
```

Với Bash, `set -e` yêu cầu shell thoát khi một lệnh đơn giản trả mã khác `0` trong phần lớn trường hợp. Tuy nhiên, `set -e` có ngoại lệ trong các ngữ cảnh như điều kiện `if`, một số biểu thức `&&` hoặc `||`, và các thành phần của pipeline tùy cấu hình. Vì thế, `set -e` không thay thế cho việc hiểu mã thoát và kiểm tra các tình huống dự kiến.

Nếu dùng cú pháp Bash như `set -o pipefail`, hãy bảo đảm job chạy bằng Bash. Không phải shell nào mà runner hỗ trợ cũng có đầy đủ tùy chọn này.

## 3. Lỗi có thể bị che khuất như thế nào?

Một pipeline CI/CD có thể báo thành công dù một lệnh quan trọng đã thất bại, nếu script vô tình bỏ qua hoặc ghi đè mã thoát. Các trường hợp sau rất thường gặp.

### Lệnh sau ghi đè mã thoát của lệnh trước

Xét một script shell không bật cơ chế dừng khi lỗi:

```sh
./ci/run-tests.sh
echo "Đã chạy xong"
```

Nếu `run-tests.sh` trả mã `1`, lệnh `echo` sau đó vẫn có thể chạy thành công và trả mã `0`. Mã thoát cuối cùng của script khi đó là mã của `echo`, khiến tiến trình gọi có thể nhận kết quả thành công.

Có thể xử lý bằng cách dừng ngay khi lệnh thất bại:

```sh
set -e
./ci/run-tests.sh
echo "Đã chạy xong"
```

Hoặc kiểm tra và chuyển tiếp mã lỗi một cách tường minh:

```sh
./ci/run-tests.sh
status=$?

if [ "$status" -ne 0 ]; then
  echo "Kiểm thử thất bại với mã $status" >&2
  exit "$status"
fi

echo "Kiểm thử thành công"
```

Cách thứ hai hữu ích khi cần ghi log hoặc thực hiện xử lý riêng trước khi trả lỗi.

### Pipeline lệnh có thể chỉ giữ mã của lệnh cuối

Trong Bash, nếu không bật `pipefail`, mã thoát của một pipeline lệnh mặc định là mã của lệnh cuối cùng. Ví dụ:

```sh
curl -fsS "$ARCHIVE_URL" | tar -xz
```

Nếu `curl` thất bại nhưng `tar` kết thúc với mã `0` trong một tình huống nào đó, shell có thể trả kết quả thành công cho cả pipeline lệnh. Khi đó nguyên nhân tải dữ liệu thất bại bị che khuất.

Với Bash, có thể bật `pipefail` để pipeline lệnh trả mã khác `0` khi có một thành phần thất bại:

```bash
set -o pipefail
curl -fsS "$ARCHIVE_URL" | tar -xz
```

Nếu cần kết hợp cơ chế dừng khi lỗi và kiểm tra biến chưa được khai báo, Bash thường dùng:

```bash
set -euo pipefail
```

Trong đó:

- `-e`: dừng khi lệnh thất bại trong các ngữ cảnh áp dụng.
- `-u`: báo lỗi khi tham chiếu biến chưa được đặt.
- `-o pipefail`: phát hiện lỗi trong các thành phần của pipeline lệnh.

Đây là thiết lập cho Bash; hãy gọi script bằng Bash và kiểm thử với image thực tế. Khi dùng shell khác, chọn cách xử lý tương thích với shell đó.

### Dùng `|| true` để che mọi lỗi

Một cách viết có thể khiến lỗi bị bỏ qua:

```sh
./ci/run-tests.sh || true
```

Toán tử `||` chạy lệnh bên phải khi lệnh bên trái trả mã khác `0`. `true` luôn trả mã `0`, nên toàn bộ biểu thức có thể kết thúc thành công ngay cả khi kiểm thử thất bại.

Chỉ dùng cách này nếu thất bại của lệnh thực sự là điều được dự kiến và không ảnh hưởng tới tiêu chí thành công của job. Nếu kiểm thử là bắt buộc, không được thêm `|| true` để làm pipeline xanh. Hãy xử lý riêng trường hợp ngoại lệ thay vì bỏ qua mọi lỗi.

## 4. Xử lý lệnh có mã khác 0 nhưng không phải lỗi cần dừng

Không phải mọi lệnh trả mã khác `0` đều có nghĩa là job cần thất bại. Một số công cụ dùng mã thoát để biểu thị một kết quả nghiệp vụ hợp lệ.

Ví dụ, `grep` thường trả:

- `0` nếu tìm thấy nội dung phù hợp.
- `1` nếu không tìm thấy nội dung phù hợp.
- `2` nếu có lỗi khi đọc hoặc xử lý dữ liệu.

Giả sử job cần xác nhận file cấu hình không chứa chuỗi `DEBUG`. Không tìm thấy chuỗi là kết quả mong muốn; nhưng lỗi đọc file vẫn phải làm job thất bại.

```bash
config_file="config/app.conf"

if grep -q "DEBUG" "$config_file"; then
  echo "Không đạt: cấu hình vẫn chứa DEBUG" >&2
  exit 1
else
  grep_status=$?

  if [ "$grep_status" -eq 1 ]; then
    echo "Đạt: không tìm thấy DEBUG"
  else
    echo "Không thể đọc hoặc kiểm tra $config_file" >&2
    exit "$grep_status"
  fi
fi
```

Lệnh `grep` nằm trong điều kiện `if`, nên có thể kiểm tra mã thoát mà không để cơ chế `set -e` kết thúc script trước khi xử lý. Trong nhánh `else`, cần lưu `$?` ngay lập tức để không bị một lệnh khác ghi đè giá trị đó.

Một ví dụ khác là lệnh kiểm tra sự tồn tại của file:

```sh
if [ -f dist/app.zip ]; then
  echo "Đã tạo artifact"
else
  echo "Thiếu artifact dist/app.zip" >&2
  exit 1
fi
```

Ở đây, file không tồn tại là lỗi thực sự của bước đóng gói, nên script chủ động kết thúc với mã thất bại. Hãy chọn mã thoát và thông báo giúp người đọc log hiểu điều kiện nào không đạt.

## 5. Viết script có kiểm soát lỗi rõ ràng

Một script CI tốt cần cho biết nó đang làm gì, dừng ở bước bắt buộc nào và trả mã lỗi về runner. Có thể tổ chức theo ba nguyên tắc:

1. Dùng mã thoát `0` khi tất cả điều kiện bắt buộc đạt.
2. Khi điều kiện bắt buộc không đạt, in thông báo ra standard error (`>&2`) và kết thúc với mã khác `0`.
3. Khi một lệnh có thể trả mã khác `0` như một kết quả bình thường, xử lý từng mã theo hợp đồng của lệnh.

Ví dụ script kiểm tra artifact:

```bash
#!/usr/bin/env bash
set -euo pipefail

artifact="dist/application.zip"

echo "Bước 1: kiểm tra thư mục đầu ra"
if [ ! -d "dist" ]; then
  echo "Lỗi: thư mục dist không tồn tại" >&2
  exit 1
fi

echo "Bước 2: kiểm tra file đóng gói"
if [ ! -s "$artifact" ]; then
  echo "Lỗi: artifact không tồn tại hoặc có kích thước bằng 0: $artifact" >&2
  exit 1
fi

echo "Đạt: artifact đã sẵn sàng"
exit 0
```

Script này dùng `set -euo pipefail` trong Bash, kiểm tra thư mục và file đầu ra, ghi lỗi vào standard error và trả mã thất bại khi điều kiện không đạt. Lệnh `exit 0` ở cuối là tùy chọn vì nếu script kết thúc sau lệnh `echo` thành công, mã thoát cuối cùng cũng là `0`; tuy nhiên viết rõ có thể giúp người mới hiểu tiêu chí kết thúc.

Đưa script vào pipeline:

```yaml
stages:
  - verify

verify_package:
  stage: verify
  image: bash:5.2
  script:
    - bash ./ci/verify-package.sh
```

Image được chọn phải có Bash và các công cụ mà script sử dụng. Nếu job dùng image tối giản không có Bash, lệnh gọi script sẽ thất bại vì không tìm thấy trình thông dịch. Khi đó hãy chọn image phù hợp hoặc viết script theo shell có sẵn và tránh cú pháp riêng của Bash.

## 6. Bảo toàn nguyên nhân khi gọi chương trình con

Khi gọi một script hoặc chương trình khác, job nên giữ mã thoát của chương trình đó. Nếu cần ghi thêm thông báo, hãy lưu mã ngay sau khi lệnh kết thúc.

```bash
if ./ci/run-integration-tests.sh; then
  echo "Kiểm thử tích hợp thành công"
else
  status=$?
  echo "Kiểm thử tích hợp thất bại (exit code: $status)" >&2
  exit "$status"
fi
```

Trong ví dụ, nếu chương trình kiểm thử trả mã `7`, script cha cũng trả mã `7`. Điều này giúp log và hệ thống theo dõi giữ được thông tin của công cụ kiểm thử.

Nếu chỉ cần job báo thất bại chung, có thể chuẩn hóa thành `exit 1`; tuy nhiên giữ mã gốc thường hữu ích khi chương trình dùng nhiều mã khác nhau để mô tả nguyên nhân. Không nên chạy lệnh ghi log hoặc thông báo trước khi lưu `$?`, vì chúng có thể thay đổi giá trị đó.

Với lệnh chạy nền, mã thoát của lệnh khởi chạy thường chỉ cho biết tiến trình đã được tạo, chưa cho biết công việc nền đã thành công. Nếu kết quả của tiến trình nền là điều kiện bắt buộc, script cần đợi tiến trình hoàn thành và kiểm tra mã trả về, ví dụ bằng `wait` trong Bash.

## 7. Kết hợp xử lý lỗi với cấu hình GitLab CI/CD

Mã thoát là tín hiệu từ script; các thuộc tính GitLab quyết định cách job và pipeline sử dụng tín hiệu đó. Cần tách bạch trách nhiệm:

- Script chịu trách nhiệm phát hiện điều kiện và trả mã thoát phù hợp.
- Runner thực thi script và báo trạng thái job.
- Cấu hình job xác định liệu một lỗi có được phép hay không, và pipeline có thể tiếp tục qua các job tiếp theo theo điều kiện nào.

Ví dụ:

```yaml
stages:
  - verify
  - package

unit_tests:
  stage: verify
  image: bash:5.2
  script:
    - bash ./ci/run-tests.sh

package:
  stage: package
  script:
    - ./ci/package.sh
```

Nếu `run-tests.sh` trả mã khác `0`, job `unit_tests` thất bại. Vì đây là job bắt buộc theo cấu hình mặc định, pipeline không tiếp tục stage `package` theo luồng stage thông thường.

Nếu một job thực sự mang tính tùy chọn, có thể cấu hình `allow_failure: true`. Khi đó job vẫn có thể hiển thị thất bại nhưng lỗi được cho phép khi GitLab tổng hợp trạng thái pipeline. Thuộc tính này không sửa mã thoát và không làm cho script thành công; nó chỉ thay đổi tác động của lỗi job lên pipeline. Không sử dụng `allow_failure` để che lỗi ở kiểm thử bắt buộc, kiểm tra bảo mật hoặc xác minh artifact phát hành.

Một bước cần xử lý lỗi để thu thập log vẫn phải trả kết quả cuối cùng đúng với tiêu chí. Ví dụ:

```bash
if ./ci/run-tests.sh; then
  echo "Test pass"
else
  status=$?
  echo "Lưu thông tin chẩn đoán trước khi trả lỗi" >&2
  ./ci/collect-diagnostics.sh || echo "Không thu thập được diagnostics" >&2
  exit "$status"
fi
```

Trong ví dụ, lỗi của bước thu thập diagnostics được ghi nhận như lỗi phụ; mã thoát của kiểm thử gốc vẫn được giữ lại. Nếu diagnostics là điều kiện bắt buộc của job, cần thiết kế logic riêng để phản ánh cả hai kết quả thay vì bỏ qua lỗi phụ.

## 8. Bài thực hành: tìm và sửa lỗi bị che khuất

Thực hiện trên nhánh thử nghiệm hoặc project sandbox. Không dùng script này cho job triển khai production.

**Bước 1 — Tạo script có lỗi.**

Tạo file `ci/run-check.sh`:

```sh
#!/usr/bin/env bash

echo "Bắt đầu kiểm tra"
exit 1
```

**Bước 2 — Quan sát trường hợp che khuất lỗi.**

Tạo tạm script wrapper:

```sh
#!/usr/bin/env bash

./ci/run-check.sh
echo "Thông báo hoàn tất"
```

Chạy wrapper và quan sát mã thoát cuối. Trong shell không bật cơ chế dừng khi lỗi, lệnh `echo` thành công có thể khiến wrapper trả `0` dù bước kiểm tra trước đó trả `1`.

**Bước 3 — Sửa wrapper.**

Dùng một trong hai cách:

```bash
#!/usr/bin/env bash
set -e

./ci/run-check.sh
echo "Thông báo hoàn tất"
```

Hoặc giữ nguyên mã thoát:

```bash
#!/usr/bin/env bash

./ci/run-check.sh
status=$?

if [ "$status" -ne 0 ]; then
  echo "Bước kiểm tra thất bại với mã $status" >&2
  exit "$status"
fi

echo "Thông báo hoàn tất"
```

Chạy lại và xác nhận wrapper trả mã khác `0`.

**Bước 4 — Thử lỗi trong pipeline lệnh.**

Dùng Bash để so sánh:

```bash
set +e
set +o pipefail
false | true
status=$?
echo "Mã khi chưa bật pipefail: $status"

set -o pipefail
false | true
status=$?
echo "Mã khi đã bật pipefail: $status"
```

Lần đầu, pipeline lệnh trả mã của `true`, tức `0`. Sau khi bật `pipefail`, pipeline lệnh trả mã thất bại vì `false` đã thất bại.

**Bước 5 — Xử lý mã thoát có ý nghĩa riêng.**

Dùng `grep -q` để kiểm tra một chuỗi có xuất hiện hay không. Thử cả ba trường hợp: tìm thấy, không tìm thấy và file không đọc được. Xác định mã thoát và bảo đảm chỉ trường hợp được mong đợi mới được xem là thành công.

**Bước 6 — Đưa kiểm tra vào job GitLab.**

Gọi script từ `.gitlab-ci.yml`, chạy pipeline trên nhánh thử nghiệm, đọc log và xác nhận job failed khi điều kiện bắt buộc không đạt. Sau đó sửa nguyên nhân, chạy lại và xác nhận job passed.

Khi hoàn thành, người học cần giải thích được:

1. Mã thoát `0` và mã khác `0` biểu thị điều gì?
2. Vì sao lệnh cuối có thể che mã lỗi của lệnh trước?
3. `pipefail` thay đổi kết quả của pipeline lệnh trong Bash như thế nào?
4. Vì sao `grep` trả mã `1` không phải lúc nào cũng là lỗi cần dừng?
5. Cách nào giữ được mã thoát gốc khi script cha gọi chương trình con?

## 9. Những lỗi thiết kế thường gặp

- **Luôn kết thúc script bằng một lệnh thành công sau khi kiểm tra.** Lệnh sau có thể che mã lỗi trước đó nếu script không dừng hoặc không lưu mã.
- **Dùng `|| true` cho lệnh kiểm thử.** Job có thể thành công dù kiểm thử đã thất bại.
- **Không bật `pipefail` trong Bash khi cần kiểm tra toàn bộ pipeline lệnh.** Lỗi ở lệnh đầu có thể bị mã thành công của lệnh cuối che khuất.
- **Xem mọi mã khác `0` là lỗi nghiêm trọng.** Một số công cụ dùng mã thoát để biểu thị kết quả bình thường, ví dụ `grep` không tìm thấy chuỗi.
- **In log trước khi lưu `$?`.** Lệnh ghi log làm thay đổi mã thoát gần nhất; hãy lưu vào biến ngay sau lệnh cần kiểm tra.
- **Dùng cú pháp Bash trong shell khác.** Job có thể thất bại do tùy chọn hoặc cú pháp không được shell hỗ trợ.
- **Cho phép lỗi để pipeline chuyển xanh.** `allow_failure` có thể làm pipeline thành công dù job thất bại; chỉ dùng cho bước thực sự tùy chọn.

Khi job thất bại, hãy tìm lệnh đầu tiên trả mã khác `0` có liên quan tới tiêu chí bắt buộc. Kiểm tra xem mã đó có được xử lý hoặc ghi đè hay không, sau đó xem trạng thái cuối mà runner gửi về GitLab. Cách này giúp xác định đúng nguyên nhân thay vì chỉ nhìn dòng cuối của log.

## 10. Kết luận

Mã thoát là giao ước giữa lệnh, shell script và GitLab Runner. Mã `0` thường báo thành công; mã khác `0` báo lỗi hoặc một kết quả đặc biệt theo quy ước của chương trình. Một job chỉ phản ánh đúng kết quả khi script giữ được trạng thái của các bước bắt buộc, xử lý riêng những mã thoát được dự kiến và không vô tình che lỗi bằng lệnh tiếp theo hoặc `|| true`.

Khi viết job, hãy kiểm tra điều kiện thực sự cần bảo đảm, lưu và chuyển tiếp mã thoát khi xử lý lỗi, dùng `pipefail` khi phù hợp với Bash, và đọc log để xác định lệnh gây lỗi. Script được thiết kế rõ ràng giúp pipeline GitLab CI/CD báo đúng nguyên nhân, hỗ trợ xử lý sự cố và bảo vệ chất lượng của phần mềm trước khi đóng gói hoặc phát hành.

