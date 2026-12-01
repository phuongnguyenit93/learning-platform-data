# Chuỗi lệnh, pipeline của shell và nguy cơ che mất lỗi

Trong một job GitLab CI/CD, runner thực thi các lệnh shell được khai báo trong `script` và các phần chuẩn bị như `before_script`. Mỗi lệnh có thể trả về một mã thoát (exit status) để cho biết kết quả. GitLab dựa vào kết quả thực thi để xác định job thành công hay thất bại.

Một lỗi thường gặp là lệnh quan trọng đã thất bại nhưng job vẫn kết thúc với mã thoát `0`. Điều này có thể xảy ra khi nhiều lệnh được nối bằng `;`, khi lệnh cuối cùng ghi đè kết quả của lệnh trước, hoặc khi một shell pipeline chỉ trả về trạng thái của chương trình đứng cuối. Log vẫn có thể chứa thông báo lỗi, nhưng pipeline lại hiển thị thành công. Hiểu cách shell truyền mã thoát giúp thiết kế job đáng tin cậy và tránh phát hành sản phẩm chưa được kiểm thử.

## 1. Job thực thi chuỗi lệnh như thế nào?

Một job thường khai báo các lệnh trong `script`:

```yaml
unit_tests:
  stage: verify
  script:
    - npm ci
    - npm test
```

Runner chuẩn bị môi trường, thực thi các lệnh theo thứ tự và gửi log cùng trạng thái về GitLab. `before_script` thường chứa các bước chuẩn bị chung; `script` chứa công việc chính. Trong cấu hình job, hai phần này được thực thi như phần script của job. Nếu lệnh kiểm thử trả về mã khác `0`, job cần được đánh dấu thất bại để pipeline có thể dừng hoặc xử lý theo chính sách đã cấu hình.

Có thể viết nhiều lệnh trong một phần tử YAML bằng block scalar `|`:

```yaml
build_app:
  stage: build
  script:
    - |
      echo "Prepare build"
      npm ci
      npm run build
```

Dấu `|` giữ các dòng lệnh trong một khối nhiều dòng. Đây vẫn là một đoạn script do shell xử lý; vì vậy các quy tắc về toán tử, mã thoát và pipeline của shell vẫn áp dụng.

`after_script` thường dùng để thu thập log, dọn dẹp hoặc thực hiện thao tác hậu xử lý. Phần này chạy trong một shell context riêng, không chia sẻ các biến shell hay thư mục hiện hành đã thay đổi trong `script`. Lỗi trong `after_script` không làm thay đổi trạng thái thành công/thất bại của job. Do đó, không đặt kiểm tra bắt buộc quyết định chất lượng phát hành trong `after_script`.

## 2. Mã thoát (exit status)

Hầu hết chương trình dòng lệnh trả về một số nguyên khi kết thúc:

- `0`: lệnh hoàn tất thành công.
- Khác `0`: lệnh báo lỗi hoặc một tình huống đặc biệt.

Ví dụ:

```bash
mkdir -p build
test -f package.json
npm test
```

Nếu `package.json` không tồn tại, `test -f` trả về mã khác `0`. Khi viết script, điều quan trọng là giữ được mã thoát của bước có ý nghĩa. Nếu một lệnh thất bại nhưng sau đó có một lệnh thành công chạy tiếp, mã thoát cuối cùng có thể không còn phản ánh lỗi ban đầu.

Kiểm tra mã thoát ngay sau lệnh:

```bash
npm test
test_status=$?

if [ "$test_status" -ne 0 ]; then
  echo "Unit tests failed with exit code $test_status" >&2
  exit "$test_status"
fi
```

`$?` chứa mã thoát của lệnh vừa chạy gần nhất. Phải lưu giá trị ngay sau lệnh cần kiểm tra; nếu chạy thêm một lệnh trước khi đọc `$?`, giá trị đó sẽ bị thay thế.

## 3. Các toán tử nối lệnh và cách chúng ảnh hưởng đến lỗi

Shell cung cấp một số toán tử để điều khiển thứ tự và điều kiện thực thi.

| Cú pháp | Hành vi | Ảnh hưởng đến lỗi |
|---|---|---|
| `cmd1; cmd2` | Chạy `cmd1`, sau đó luôn chạy `cmd2`. | Mã thoát của cả chuỗi thường là mã của `cmd2`; lỗi `cmd1` có thể bị che. |
| `cmd1 && cmd2` | Chạy `cmd2` chỉ khi `cmd1` thành công. | Nếu `cmd1` lỗi, chuỗi dừng tại đó và giữ trạng thái thất bại. |
| `cmd1 || cmd2` | Chạy `cmd2` chỉ khi `cmd1` thất bại. | Thường dùng để xử lý lỗi; nếu `cmd2` thành công, trạng thái cuối có thể là thành công. |
| `! cmd` | Đảo trạng thái thành công/thất bại của lệnh. | Hữu ích khi kiểm tra điều kiện phủ định; cần hiểu rằng mã thoát đã bị đảo. |
| `cmd1 \| cmd2` | Chuyển stdout của `cmd1` thành stdin của `cmd2`. | Mặc định trạng thái pipeline lấy từ lệnh cuối; lỗi ở lệnh trước có thể bị che. |

### Dùng `;` khi cần chạy mọi lệnh

Ví dụ sau có nguy cơ che mất lỗi:

```bash
npm test; echo "Tests finished"
```

Nếu `npm test` thất bại nhưng `echo` thành công, mã thoát của chuỗi là `0`. Một bước kiểm thử lỗi có thể bị hiểu nhầm là thành công nếu script chỉ dựa vào trạng thái cuối.

Nếu bước sau chỉ được chạy khi bước trước thành công, dùng `&&`:

```bash
npm test && npm run build
```

Nếu muốn chạy nhiều lệnh độc lập nhưng vẫn phải dừng khi có lỗi, có thể dùng cơ chế kiểm soát lỗi rõ ràng hoặc chế độ phù hợp của shell, thay vì nối bằng `;` rồi chỉ xem kết quả lệnh cuối.

### Dùng `||` để xử lý tình huống dự kiến

Ví dụ kiểm tra file cache có tồn tại hay không:

```bash
test -f .cache/dependencies.tar || echo "Cache file not found; continue with fresh install"
npm ci
```

Ở đây, file cache không tồn tại là tình huống có thể chấp nhận. Tuy nhiên, không nên dùng `|| true` đại trà:

```bash
npm test || true
```

Cách viết này biến cả lỗi kiểm thử thật sự thành trạng thái thành công ở cấp shell. Chỉ bỏ qua lỗi khi đó là điều đã được dự kiến, có lý do cụ thể và có thông tin log đủ để người vận hành nhận biết.

## 4. Shell pipeline và lỗi bị che bởi lệnh cuối

Shell pipeline kết nối nhiều chương trình bằng dấu `|`. Output của chương trình bên trái được chuyển vào input của chương trình bên phải:

```bash
cat application.log | grep "ERROR" | sort
```

Trong Bash và nhiều shell kiểu Unix, trạng thái mặc định của pipeline là trạng thái của lệnh cuối cùng. Ví dụ:

```bash
false | tee command.log
```

`false` luôn trả về mã khác `0`, nhưng `tee` có thể ghi file thành công và trả về `0`. Khi đó, shell có thể báo pipeline thành công dù chương trình đầu tiên đã thất bại.

Tình huống tương tự xuất hiện khi ghi log kiểm thử:

```bash
npm test 2>&1 | tee reports/test.log
```

`tee` giúp vừa hiển thị output vừa lưu log. Nhưng nếu shell chỉ lấy mã thoát của `tee`, lỗi từ `npm test` có thể biến mất khỏi trạng thái job. Log có thể ghi rõ test thất bại trong khi GitLab lại hiển thị job thành công.

```mermaid
flowchart LR
    A["npm test<br/>Exit 1"] --> B["tee test.log<br/>Exit 0"]
    B --> C["Pipeline status mặc định<br/>Exit 0"]
```

Lệnh cuối thành công có thể che mất lỗi của lệnh kiểm thử khi chưa bật `pipefail`.

## 5. Dùng `pipefail` để giữ lỗi trong pipeline

Trong Bash, `set -o pipefail` thay đổi cách tính trạng thái pipeline. Khi bật `pipefail`, pipeline trả về mã khác `0` nếu có một lệnh trong pipeline thất bại; trạng thái được lấy từ lệnh thất bại nằm xa nhất về bên phải. Nếu tất cả lệnh thành công, pipeline trả về `0`.

Ví dụ:

```bash
set -o pipefail
npm test 2>&1 | tee reports/test.log
```

Nếu `npm test` thất bại và `tee` thành công, pipeline vẫn trả về trạng thái thất bại. Đây là cách quan trọng để ghi log mà không che lỗi của chương trình tạo ra log.

Có thể kết hợp với `set -e` trong Bash để dừng script khi một lệnh không được xử lý lỗi trả về mã khác `0`:

```bash
set -e -o pipefail
mkdir -p reports
npm test 2>&1 | tee reports/test.log
echo "Tests passed"
```

Nếu pipeline test thất bại, shell sẽ dừng trước dòng `echo` trong luồng thực thi thông thường. `set -e` có các ngoại lệ theo ngữ cảnh, chẳng hạn lệnh được dùng làm điều kiện trong `if`, `while`, hoặc nằm ở vị trí điều kiện của `&&`/`||`. Vì vậy, không nên xem `set -e` là cơ chế phát hiện mọi lỗi trong mọi cấu trúc shell; với các nhánh xử lý lỗi quan trọng, hãy kiểm tra và xử lý mã thoát tường minh.

`pipefail` là tùy chọn của Bash và một số shell khác, không có trong mọi shell POSIX tối giản. Ví dụ, shell `sh` dựa trên `dash` có thể không hỗ trợ `set -o pipefail`. Hãy xác định shell mà runner sử dụng trước khi đưa tùy chọn này vào script. Nếu job chạy trên Windows PowerShell, phải dùng cách kiểm tra mã thoát của PowerShell và chương trình native, không thể dùng cú pháp Bash.

## 6. Ví dụ GitLab CI an toàn hơn khi ghi log

Ví dụ sau giả định runner Linux sử dụng Bash. Job tạo thư mục báo cáo, chạy kiểm thử, đồng thời ghi output ra file và lưu artifact kể cả khi test thất bại:

```yaml
unit_tests:
  stage: verify
  script:
    - |
      set -e -o pipefail
      mkdir -p reports
      npm test 2>&1 | tee reports/test.log
  artifacts:
    when: always
    paths:
      - reports/test.log
    expire_in: 1 week
```

Trong ví dụ:

1. `set -e -o pipefail` bật dừng khi gặp lỗi thông thường và giữ lỗi của mọi thành phần trong pipeline Bash.
2. `mkdir -p reports` chuẩn bị thư mục chứa log; nếu thao tác này thất bại, script dừng.
3. `npm test 2>&1` gộp stderr vào stdout để cả hai luồng được gửi đến `tee`.
4. `tee reports/test.log` hiển thị log trong giao diện job và ghi bản sao vào file.
5. `artifacts: when: always` yêu cầu GitLab lưu log khi job thất bại, giúp nhóm xem nguyên nhân mà không cần chạy lại ngay.

Nếu runner không sử dụng Bash, hãy chọn shell tương thích hoặc chuyển đoạn xử lý sang cú pháp của shell đang dùng. Không nên sao chép `set -o pipefail` sang PowerShell hay một shell không hỗ trợ tùy chọn này.

### Khi cần xử lý lỗi có chủ đích

Đôi khi cần in thông báo hoặc thu thập dữ liệu sau khi một lệnh thất bại. Có thể dùng `if` để xử lý rõ ràng:

```bash
set -o pipefail
mkdir -p reports

if npm test 2>&1 | tee reports/test.log; then
  echo "Unit tests passed"
else
  test_status=$?
  echo "Unit tests failed with exit code $test_status" >&2
  exit "$test_status"
fi
```

Nhờ `pipefail`, điều kiện `if` nhận được trạng thái thất bại nếu `npm test` thất bại dù `tee` ghi log thành công. Nhánh `else` lưu mã lỗi của pipeline, ghi thông báo ra stderr và trả mã lỗi về GitLab.

Nếu cần phân biệt chính xác mã thoát của từng thành phần trong pipeline Bash, có thể đọc mảng `PIPESTATUS` ngay sau pipeline:

```bash
npm test 2>&1 | tee reports/test.log
statuses=("${PIPESTATUS[@]}")
test_status=${statuses[0]}
tee_status=${statuses[1]}

if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi

if [ "$tee_status" -ne 0 ]; then
  echo "Could not write test log" >&2
  exit "$tee_status"
fi
```

`PIPESTATUS` là tính năng riêng của Bash. Phải sao chép mảng ngay sau pipeline vì bất kỳ lệnh tiếp theo nào cũng có thể thay đổi nội dung của nó.

## 7. Phân biệt lỗi shell với chính sách của GitLab

Có hai lớp quyết định kết quả job:

- **Shell exit status** cho biết các lệnh thực thi có thành công hay không. Script nên trả mã khác `0` khi công việc bắt buộc thất bại.
- **Cấu hình GitLab** quyết định GitLab phản ứng thế nào với trạng thái job, ví dụ có cho phép job thất bại hay không, có thử lại hoặc có chạy thủ công.

Ví dụ `allow_failure: true`:

```yaml
security_scan:
  stage: verify
  script:
    - ./run-security-scan.sh
  allow_failure: true
```

Job vẫn có thể hiển thị thất bại, nhưng GitLab cho phép pipeline tiếp tục và không coi thất bại đó là thất bại chặn toàn pipeline theo chính sách `allow_failure`. Đây là quyết định có chủ đích ở cấp workflow. Nó khác với `|| true`, vốn có thể làm shell báo thành công ngay cả khi lệnh thực tế thất bại.

Chỉ bật `allow_failure` cho công việc thực sự không chặn phát hành, ví dụ một kiểm tra thử nghiệm hoặc một bước đánh giá có tính cảnh báo. Không dùng nó để che lỗi ở build, test bắt buộc, ký gói hoặc triển khai.

`retry` có thể yêu cầu GitLab chạy lại job trong những điều kiện nhất định, nhưng không sửa nguyên nhân lỗi. Nếu job thường xuyên thất bại do lệnh kiểm thử hoặc pipeline shell trả mã sai, cần xử lý nguyên nhân thay vì chỉ tăng số lần retry.

## 8. Một số tình huống dễ che mất lỗi

| Cách viết | Nguy cơ | Cách xử lý |
|---|---|---|
| `npm test; echo done` | `echo` trả `0` và che lỗi test. | Dùng `npm test && echo done` hoặc kiểm tra mã thoát. |
| `npm test \| tee test.log` | Mặc định Bash có thể lấy trạng thái của `tee`. | Bật `set -o pipefail` trước pipeline. |
| `build.sh \| grep warning` | Lệnh `grep` có thể thành công dù `build.sh` thất bại. | Dùng `pipefail` và đánh giá riêng trường hợp không có warning. |
| `deploy.sh || true` | Mọi lỗi triển khai đều bị chuyển thành thành công ở cấp shell. | Chỉ xử lý các mã lỗi dự kiến và trả lỗi cho trường hợp còn lại. |
| Đặt kiểm tra bắt buộc trong `after_script` | Lỗi của `after_script` không làm job thất bại. | Đưa kiểm tra vào `script`; dùng `after_script` cho dọn dẹp và thu thập log. |
| Dùng `set -o pipefail` trên shell không hỗ trợ | Script có thể thất bại ngay ở bước thiết lập shell. | Xác nhận shell runner hoặc dùng cú pháp tương ứng với môi trường. |

### Trường hợp pipeline có `grep`

Lệnh `grep` thường trả mã `1` khi không tìm thấy dòng phù hợp. Đây có thể là kết quả bình thường hoặc là lỗi tùy mục đích của job:

```bash
if grep -q "WARN" application.log; then
  echo "Warnings found; review the report"
else
  echo "No warning found"
fi
```

Đặt lệnh trong `if` thể hiện rõ việc không tìm thấy chuỗi là một nhánh kết quả được xử lý. Nếu `grep` được dùng trong pipeline dài, hãy cân nhắc cả mã thoát của các lệnh khác và ý nghĩa của trường hợp không có kết quả.

## 9. Lưu ý khi runner sử dụng PowerShell

Trên Windows, GitLab Runner có thể thực thi job bằng PowerShell hoặc PowerShell Core. Các biến và tùy chọn Bash như `$?`, `set -e` và `pipefail` không có cùng ý nghĩa trong PowerShell.

Với chương trình native như `npm`, cần kiểm tra `$LASTEXITCODE` ngay sau khi gọi chương trình:

```yaml
windows_tests:
  stage: verify
  script:
    - |
      npm test
      $testExitCode = $LASTEXITCODE
      if ($testExitCode -ne 0) {
        Write-Error "Unit tests failed with exit code $testExitCode"
        exit $testExitCode
      }
```

`$ErrorActionPreference = 'Stop'` có thể giúp biến một số lỗi không kết thúc của cmdlet thành lỗi dừng, nhưng không thay thế việc kiểm tra `$LASTEXITCODE` của chương trình native. Khi dùng `Tee-Object` hoặc pipeline PowerShell, hãy xác minh cách phiên bản PowerShell và runner đang dùng truyền mã thoát của chương trình native; không giả định cơ chế của Bash tự động áp dụng.

## 10. Cách điều tra khi job báo thành công dù log có lỗi

Khi log có thông báo lỗi nhưng GitLab hiển thị job thành công, hãy lần theo các bước sau:

1. Xác định lệnh thực sự phát ra thông báo lỗi và mã thoát của nó.
2. Kiểm tra lệnh đó có nằm trong pipeline shell (`|`) hay chuỗi nối bằng `;` không.
3. Xem lệnh cuối của chuỗi hoặc pipeline có thể trả `0` sau khi lệnh trước thất bại hay không.
4. Kiểm tra có `|| true`, `!`, `allow_failure` hoặc nhánh điều kiện nào làm thay đổi cách diễn giải lỗi không.
5. Xác nhận shell của runner là Bash, sh hay PowerShell và dùng đúng cơ chế kiểm tra mã thoát.
6. Sửa script để trả mã lỗi phù hợp, chạy lại pipeline và xác nhận job chuyển sang `failed` khi cố tình tạo ra một lỗi kiểm thử.

Ví dụ, có thể tạm thay lệnh test bằng `false` trong một nhánh kiểm tra để xác minh rằng job không còn báo thành công khi thành phần đầu của pipeline thất bại. Chỉ dùng phép thử này trong môi trường phù hợp, không đưa lệnh giả lập lỗi vào quy trình phát hành thật.

## 11. Ghi nhớ

Mã thoát là tín hiệu để GitLab biết một job có hoàn thành đúng hay không. Khi nối lệnh bằng `;`, trạng thái của lệnh trước có thể bị lệnh sau che mất; khi dùng shell pipeline, trạng thái mặc định có thể chỉ phản ánh lệnh cuối. Hãy dùng `&&` cho các bước phụ thuộc thành công, xử lý `||` có chủ đích, bật `pipefail` khi chạy Bash pipeline và kiểm tra mã thoát theo đúng shell của runner. Khi cần lưu log, hãy kết hợp `tee` với cơ chế giữ lỗi và cấu hình artifact phù hợp để vừa có thông tin điều tra vừa bảo toàn trạng thái chính xác của job.
