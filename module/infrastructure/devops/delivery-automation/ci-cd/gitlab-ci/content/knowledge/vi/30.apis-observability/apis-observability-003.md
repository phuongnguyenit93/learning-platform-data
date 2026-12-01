# Đọc trace log để tìm bước gây lỗi đầu tiên

Bài học này thuộc chương **API và quan sát** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một job thất bại, dòng cuối thường chỉ cho biết GitLab đã đánh dấu job failed, ví dụ `Job failed: exit code 1`. Nguyên nhân thường nằm ở phía trên: một lệnh trả mã khác 0, một test thất bại, một dependency không tải được hoặc executor không tạo được môi trường. Đọc trace log có phương pháp giúp tìm bước đầu tiên làm công việc không thể tiếp tục, phân biệt lỗi gốc với các thông báo dây chuyền và chọn đúng nơi cần sửa.

Bài học này hướng dẫn cách mở job trace từ giao diện và REST API, nhận diện các phase của GitLab Runner, đọc command/exit code, điều tra shell script và pipeline command, phân biệt `before_script`, `script`, `after_script`, retry và parallel jobs, đồng thời bảo vệ dữ liệu nhạy cảm trong log.

## 1. Trace log ghi lại điều gì?

Trace log là luồng đầu ra mà GitLab lưu cho một job. Nó thường chứa:

- Các bước chuẩn bị executor và môi trường.
- Checkout source code và khôi phục cache/artifact.
- Các lệnh từ `before_script` và `script`.
- Output của compiler, test runner, package manager và script.
- Các bước `after_script`, upload artifact/cache và cleanup.
- Thông báo kết thúc job cùng exit code hoặc lý do bị hủy.

Trace không phải lúc nào cũng là một bản ghi hoàn chỉnh của mọi hoạt động trên host. Nó không tự chứa tất cả system log của runner, log Docker/Kubernetes node hoặc audit của cloud API. Khi trace cho thấy lỗi ở executor, cần đối chiếu runner service log hoặc hệ thống hạ tầng nếu có quyền.

```mermaid
flowchart TD
    A[Job được runner nhận] --> B[Prepare executor/environment]
    B --> C[Get sources và restore cache/artifact]
    C --> D[before_script]
    D --> E[script commands]
    E --> F{Lệnh có lỗi?}
    F -- Có --> G[Job chuyển sang xử lý lỗi]
    F -- Không --> H[after_script]
    G --> H
    H --> I[Upload artifact/cache và cleanup]
    I --> J[Runner gửi kết quả về GitLab]
```

Sơ đồ mô tả luồng khái quát. Các phase cụ thể có thể khác theo executor, loại job, cache/artifact được khai báo và phiên bản GitLab Runner.

## 2. Mở trace log từ giao diện GitLab

Để tìm lỗi của một lần chạy cụ thể:

1. Mở project và vào **Build → Pipelines** hoặc mục CI/CD tương ứng trên phiên bản GitLab đang dùng.
2. Chọn pipeline theo đúng branch/tag, commit SHA và thời điểm.
3. Mở job có trạng thái failed, canceled hoặc job đang chạy cần điều tra.
4. Đọc trace từ đầu để xác định phase; sau đó tập trung vào vùng log quanh lệnh lỗi đầu tiên.
5. Mở các tab artifact, test report hoặc thông tin runner nếu có.
6. Nếu job đã retry, xác nhận đang xem attempt nào.

Đừng chỉ chọn job cuối cùng trong pipeline. Job cuối có thể thất bại vì artifact từ job trước không tồn tại; nguyên nhân gốc có thể là build job đã fail từ trước. Hãy lần theo dependency graph và tìm job đầu tiên làm chuỗi công việc không thể tiếp tục.

### Xác nhận đúng job và đúng attempt

Trước khi đọc log, ghi nhận:

| Thông tin | Vì sao cần |
| --- | --- |
| Project ID/path | Tránh điều tra nhầm repository |
| Pipeline ID và URL | Xác định đúng lần chạy |
| Ref và commit SHA | Xác định chính xác source code được kiểm tra |
| Pipeline source | Phân biệt push, merge request, tag, schedule, API hoặc downstream |
| Job ID và tên job | Dùng để mở trace và artifact đúng job |
| Retry attempt | Job retry có thể có ID mới và log riêng |
| Runner/executor | Giúp phân biệt lỗi script với lỗi môi trường thực thi |

Hai job cùng tên trong matrix/parallel hoặc hai lần retry không nhất thiết có cùng log. Dùng job ID của attempt cụ thể khi gọi API.

## 3. Nhận diện các phase trong trace

GitLab Runner thường chia trace thành các section để dễ đọc và thu gọn/mở rộng trong giao diện. Tên section có thể thay đổi theo phiên bản và executor, nhưng các nhóm dưới đây thường gặp:

| Phase/section | Nội dung thường thấy | Dạng lỗi cần tìm |
| --- | --- | --- |
| Prepare executor | Khởi tạo Shell/Docker/Kubernetes/VM executor | Runner offline, Docker daemon lỗi, pod không schedule được, thiếu quyền |
| Prepare environment | Tạo workspace, container/pod và biến môi trường | Image pull thất bại, thiếu disk, lỗi mount hoặc permission |
| Get sources | Clone/fetch repository, checkout commit | Authentication Git, shallow clone, DNS/TLS, ref không tồn tại |
| Restore cache | Tải cache trước khi chạy job | Cache backend lỗi, permission, archive hỏng |
| Download artifacts | Tải artifact từ job upstream | Artifact hết hạn, job producer không thành công, quyền truy cập |
| Step script | Chạy `before_script` và `script` | Command trả mã lỗi, test fail, dependency thiếu, cấu hình sai |
| After script | Chạy `after_script` | Cleanup hoặc thu thập thông tin gặp lỗi |
| Upload artifacts | Đóng gói và upload artifact/report | File path sai, file quá lớn, object storage hoặc quyền upload lỗi |
| Archive cache | Đóng gói và lưu cache | Disk/network/backend lỗi |
| Cleanup | Xóa workspace, file variables và tài nguyên tạm | Permission, process còn giữ file hoặc lỗi executor cleanup |

Tên section thực tế có thể xuất hiện dưới dạng `prepare_executor`, `prepare_script`, `get_sources`, `restore_cache`, `download_artifacts`, `step_script`, `after_script`, `upload_artifacts_on_success`, `upload_artifacts_on_failure` hoặc `cleanup_file_variables`. Dùng chúng như gợi ý để phân vùng log; không giả định mọi job đều có đủ tất cả section.

### Bắt đầu từ phase thất bại

- Nếu lỗi trước `step_script`, xem runner/executor, network, checkout, cache hoặc artifact upstream.
- Nếu lỗi trong `step_script`, tìm command đầu tiên trả mã khác 0 và xem output của công cụ.
- Nếu lỗi trong `after_script`, xác định đó là cleanup hay nguyên nhân chính; semantics của phase này khác với `script`.
- Nếu lỗi ở upload artifact/cache, script có thể đã chạy thành công nhưng job vẫn không hoàn tất theo yêu cầu lưu kết quả.
- Nếu lỗi trong cleanup, kiểm tra tài nguyên và executor; đừng vội sửa source code.

## 4. Tìm bước gây lỗi đầu tiên, không dừng ở dòng báo lỗi cuối

Ví dụ trace rút gọn:

```text
$ ./gradlew clean test
> Task :compileJava
> Task :test
OrderServiceTest > createsOrder() FAILED
    java.lang.AssertionError: expected: <201> but was: <500>

3 tests completed, 1 failed

FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':test'.
> There were failing tests. See the report at: ...

ERROR: Job failed: exit code 1
```

Dòng `Job failed: exit code 1` là kết quả cuối cùng. Dòng `Execution failed for task ':test'` giải thích task Gradle thất bại. Bằng chứng gần nguyên nhân hơn là assertion của `OrderServiceTest`: endpoint trả 500 thay vì 201. Việc cần làm tiếp theo là mở test report và trace của test để tìm vì sao service trả 500.

### Quy tắc đọc theo thứ tự

1. Tìm thông báo kết thúc job: exit code, timeout, canceled hoặc executor error.
2. Xác định phase chứa lỗi cuối cùng có ý nghĩa.
3. Tìm ngược lên command hoặc test đầu tiên thất bại trong phase đó.
4. Đọc thêm log ngay trước command để tìm input, cấu hình và bước chuẩn bị liên quan.
5. Xem các lỗi xuất hiện sau đó là hậu quả hay lỗi độc lập.
6. Đối chiếu với test report, artifact và runner log nếu cần.

“Lỗi đầu tiên” ở đây là lỗi đầu tiên làm luồng công việc không thể tiếp tục theo thiết kế. Không phải mọi dòng `ERROR`, `WARNING` hoặc stack trace xuất hiện sớm nhất đều là nguyên nhân. Một ứng dụng có thể ghi cảnh báo không nghiêm trọng rồi tiếp tục; một lệnh `grep` có thể trả 1 vì không tìm thấy kết quả theo thiết kế; một script có thể bắt lỗi và xử lý tiếp.

## 5. Phân biệt lỗi gốc và lỗi dây chuyền

Một lỗi ban đầu có thể tạo ra nhiều thông báo tiếp theo:

```text
Could not resolve dependency: com.example:shared-lib:2.1.0
Compilation failed because required classes are missing
Tests could not start
Artifact dist/app.jar not found
ERROR: Job failed: exit code 1
```

Trong chuỗi này, lỗi resolve dependency có thể là nguyên nhân gốc. Compile/test và artifact missing là hậu quả do build không tạo ra sản phẩm. Sửa đường dẫn artifact trước sẽ không giải quyết được dependency bị thiếu.

### Cách nhận diện lỗi dây chuyền

- Nhiều lỗi sau cùng nhắc đến cùng một file, class, package hoặc service không được tạo.
- Các bước sau báo “not found”, “connection refused” hoặc “no such file” sau một bước setup đã fail.
- Job downstream thất bại vì artifact của upstream không tồn tại.
- Log cuối chứa thông báo tổng quát, còn lỗi cụ thể xuất hiện sớm hơn.
- Một test fail kéo theo hàng loạt test khác do shared fixture hoặc service chưa khởi động.

### Khi có nhiều lỗi độc lập

Không phải mọi log đều có một nguyên nhân duy nhất. Ví dụ lint có thể phát hiện lỗi format ở một file, trong khi integration test cũng không kết nối được database. Hãy tách các nhánh lỗi theo job/phase và ghi nhận từng nguyên nhân độc lập. Sửa lỗi đầu tiên rồi chạy lại có thể làm lộ lỗi tiếp theo; điều đó không có nghĩa chẩn đoán trước sai.

## 6. Đọc exit code và hành vi của shell

GitLab đánh dấu job theo kết quả của script và các phase thực thi. Exit code `0` thường biểu thị lệnh thành công; mã khác `0` biểu thị lỗi theo quy ước của command. Tuy nhiên, script có thể chủ động bắt lỗi, bỏ qua hoặc thay đổi cách truyền exit code.

Ví dụ:

```bash
./scripts/build.sh
echo "Build command returned: $?"
```

`$?` là exit code của lệnh gần nhất. Nếu chạy một lệnh khác trước khi đọc `$?`, giá trị đã bị thay đổi. Vì vậy, nếu cần ghi lại mã lỗi, phải capture ngay sau command.

### `set -e` và các trường hợp shell tiếp tục chạy

Một script có thể dùng:

```bash
set -euo pipefail
```

- `-e`: yêu cầu shell thoát khi một command thất bại trong các ngữ cảnh mà quy tắc errexit áp dụng.
- `-u`: coi biến chưa được gán là lỗi khi mở rộng.
- `pipefail`: trả mã lỗi nếu một lệnh trong pipeline thất bại, thay vì chỉ dùng exit code của lệnh cuối.

`set -e` có ngoại lệ theo ngữ cảnh, ví dụ command nằm trong điều kiện `if`, một phần của `&&`/`||`, hoặc một số cấu trúc pipeline/function. Vì vậy, không kết luận rằng mọi command trả khác 0 đều tự động dừng script. Hãy đọc control flow và xem script có bắt lỗi hay không.

### `|| true` và `allow_failure`

```bash
grep -q "optional-feature" config.txt || true
```

Ở đây, `grep` không tìm thấy chuỗi sẽ trả 1, nhưng `|| true` biến kết quả toàn biểu thức thành thành công. Đây có thể là hành vi mong muốn nếu chuỗi là tùy chọn; cũng có thể che lỗi nếu dùng rộng rãi.

`allow_failure: true` là cấu hình ở cấp job: job có thể mang trạng thái failed nhưng pipeline tổng thể vẫn có thể được coi là thành công theo chính sách GitLab. Nó không sửa exit code của shell và không làm log biến mất.

### Pipeline command và `pipefail`

Nếu dùng pipe:

```bash
curl --fail --silent --show-error "$URL" | tar -xz -C dist
```

Không có `pipefail`, shell có thể chỉ nhận exit code của `tar`; nếu `curl` thất bại nhưng `tar` vẫn trả mã 0 do nhận input rỗng hoặc xử lý khác, lỗi tải dữ liệu có thể bị che. Dùng:

```bash
set -o pipefail
curl --fail --silent --show-error "$URL" | tar -xz -C dist
```

`curl --fail` cũng giúp HTTP 4xx/5xx trở thành lỗi command thay vì chỉ nhận body response như một lần tải thành công.

## 7. Ghi rõ bước và exit code trong script

Khi script có nhiều command, log có nhãn bước giúp tìm lỗi nhanh hơn. Ví dụ Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

run_step() {
  local step_name="$1"
  shift

  printf '\n==> START: %s\n' "$step_name"
  if "$@"; then
    printf '<== PASS: %s\n' "$step_name"
  else
    local rc=$?
    printf '<== FAIL: %s (exit=%s)\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}

run_step "install dependencies" ./scripts/install-dependencies.sh
run_step "compile application" ./scripts/compile.sh
run_step "run unit tests" ./scripts/test-unit.sh
run_step "package release" ./scripts/package.sh
```

Khi một bước thất bại, log ghi rõ tên bước và exit code; `run_step` trả lại mã lỗi để job không tiếp tục sang bước tiếp theo. Không truyền secrets như tham số của `run_step` nếu chúng có thể xuất hiện trong log hoặc process listing.

### Không lạm dụng `set -x`

`set -x` in command sau khi shell mở rộng biến. Nếu command chứa token, password, URL có credential hoặc nội dung nhạy cảm, trace có thể lộ dữ liệu. Ưu tiên log tên bước, mã lỗi và thông tin đã lọc. Chỉ bật xtrace trong một phạm vi nhỏ, trên dữ liệu không nhạy cảm và sau khi đánh giá quyền truy cập log.

## 8. Đọc `before_script`, `script` và `after_script`

Trong một job GitLab CI:

- `before_script` chạy các lệnh chuẩn bị trước phần `script`.
- `script` chứa công việc chính của job.
- `after_script` chạy phần cleanup hoặc thu thập thông tin sau phần script.

`before_script` và `script` được ghép để chạy trong cùng shell context, vì vậy biến shell hoặc thay đổi thư mục được tạo ở `before_script` có thể được dùng trong `script`. Điều này không áp dụng cho `after_script`, vì phase đó dùng shell context riêng.

Ví dụ:

```yaml
integration-tests:
  stage: test
  before_script:
    - ./scripts/start-test-dependencies.sh
    - ./scripts/wait-for-services.sh
  script:
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/collect-test-diagnostics.sh
    - ./scripts/stop-test-dependencies.sh
```

Khi trace thất bại trong `wait-for-services.sh`, test chính có thể chưa chạy. Đừng sửa test assertion nếu service dependency chưa sẵn sàng. Nếu `run-integration-tests.sh` fail, xem log test. Nếu lỗi chỉ xuất hiện trong `after_script`, xác định cleanup có thất bại hay không và job status được quyết định bởi phase nào.

### `after_script` có shell context riêng

`after_script` chạy trong một shell context riêng với working directory được đặt lại theo quy định của Runner; biến shell được tạo trong `script` không tự tồn tại ở `after_script`. Nếu cần chia sẻ dữ liệu, dùng file trong workspace hoặc CI/CD variable phù hợp.

Lỗi trong `after_script` không làm thay đổi exit code của `script` và không tự biến một job đã thành công thành failed. Tuy nhiên, log vẫn có thể ghi lỗi cleanup. Vì vậy cần phân biệt:

- `script` fail: nguyên nhân trực tiếp làm job thất bại theo command.
- `after_script` fail: cleanup/diagnostic không hoàn tất; có thể cần điều tra dù job status không đổi.
- Artifact upload fail: job có thể thất bại ở phase upload dù script chính đã chạy thành công.

### Cleanup khi job bị hủy hoặc timeout

Không giả định `after_script` luôn chạy trong mọi trường hợp. Runner/host có thể bị kill, mất kết nối hoặc hết thời gian cho cleanup. Resource tạm nên có TTL, tên gắn với pipeline/job ID và thao tác xóa idempotent để dọn được cả khi job không hoàn tất bình thường.

## 9. Tìm lỗi theo phase và loại thông báo

| Dấu hiệu trong trace | Vùng cần xem | Câu hỏi chẩn đoán |
| --- | --- | --- |
| `Preparing the "docker" executor` rồi fail | Prepare executor | Docker daemon có chạy? Runner có quyền? |
| `Pulling docker image` rồi fail | Image pull | Image/tag có tồn tại? Registry credential và network có đúng? |
| `Getting source from Git repository` rồi fail | Get sources | Token/SSH key, ref, DNS/TLS hoặc clone depth có vấn đề? |
| `Restoring cache` rồi fail | Cache | Backend, permission, archive và disk có ổn? |
| `Downloading artifacts` rồi fail | Artifact download | Job upstream có artifact? Artifact đã hết hạn? |
| `$ ./gradlew test` rồi task failed | Script/test | Test nào fail đầu tiên? Có report/stack trace không? |
| `command not found` | Script environment | Image có cài binary? PATH có đúng? |
| `Permission denied` | Filesystem/process | User runner, executable bit, mount hoặc file permission? |
| `Connection refused`/timeout | Service/network | Service đã ready? Hostname, port và network đúng? |
| `Uploading artifacts` rồi fail | Artifact upload | File path, size, expiry, credentials hoặc storage backend? |
| `Job failed: exit code 1` | Kết quả cuối | Tìm command/phase đã trả exit code khác 0 ở phía trên |

### Artifact upload fail sau khi test pass

Ví dụ:

```text
$ ./scripts/test.sh
All tests passed

Uploading artifacts...
WARNING: reports/junit.xml: no matching files
ERROR: No files to upload
ERROR: Job failed: exit code 1
```

Trong trường hợp này, test đã pass nhưng job không lưu được report theo cấu hình. Kiểm tra working directory, đường dẫn artifact, file có được tạo và glob có khớp không. Không sửa test chỉ vì job tổng thể failed.

## 10. Đọc test report để tìm test fail đầu tiên

Trace thường cho biết test runner đã thất bại, nhưng test report giúp tìm tên test, suite và lỗi assertion. Nếu job xuất JUnit:

```yaml
unit-tests:
  stage: test
  script:
    - ./gradlew test
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/reports/tests/
```

`when: always` yêu cầu upload artifact bất kể job thành công hay thất bại (trong giới hạn của lifecycle/timeout và khả năng runner). Report path phải đúng với working directory thực tế.

Khi test fail:

1. Xem trace để xác định test task nào chạy và exit code.
2. Mở test report để tìm suite/test đầu tiên có failure.
3. Đọc assertion message và stack trace đầy đủ.
4. Kiểm tra test setup/fixture/service dependency trước khi sửa production code.
5. So sánh với lần chạy thành công hoặc chạy lại test riêng trên cùng commit.

Một test report có thể chứa nhiều failure độc lập. Ưu tiên failure đầu tiên theo thứ tự thực thi hoặc dependency, nhưng vẫn ghi nhận các lỗi độc lập khác.

## 11. Lấy trace bằng REST API v4

GitLab REST API cung cấp endpoint lấy trace của job:

```http
GET /projects/:id/jobs/:job_id/trace
```

Với GitLab.com, base URL thường là `https://gitlab.com/api/v4`; với self-managed, thay bằng domain instance. Dùng project ID hoặc project path đã URL-encode và job ID của đúng attempt.

Ví dụ:

```bash
export GITLAB_URL="https://gitlab.example.com"
export PROJECT_ID="12345"
export JOB_ID="98765"
export GITLAB_READ_API_TOKEN="<token-read-api>"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

Trace endpoint trả nội dung văn bản thô, không phải JSON. Không pipe response này vào `jq`. Nếu job vẫn đang chạy, trace có thể chỉ chứa phần đã được ghi tới thời điểm truy vấn; gọi lại sau nếu cần phần mới hơn.

### Tìm dấu hiệu lỗi trong file trace

```bash
grep -n -E 'ERROR|FAILED|FATAL|exit code|command not found|Permission denied|Connection refused' job-trace.log
```

Lệnh này tạo danh sách vị trí có từ khóa đáng chú ý, nhưng không tự xác định lỗi gốc. Một dòng `ERROR` có thể là cảnh báo được xử lý; một lỗi không chứa các từ khóa trên có thể bị bỏ qua. Sau khi tìm vị trí, đọc ngữ cảnh trước và sau bằng `sed`:

```bash
sed -n '120,190p' job-trace.log
```

Đừng chỉ lấy các dòng có từ `ERROR` rồi bỏ phần context; thông tin nguyên nhân thường nằm ở lệnh chạy trước đó hoặc input được in ra ngay trước lỗi.

### Lấy trace qua API cần quyền gì?

Token cần quyền đọc job/pipeline và project theo chính sách GitLab. Dùng token read-only có scope nhỏ nhất đáp ứng endpoint. `CI_JOB_TOKEN` chỉ hỗ trợ một số endpoint và project access nhất định; không giả định token này đọc được mọi job trace ở mọi project. Không đặt token vào URL query string hoặc log.

## 12. ANSI color và section markers trong raw trace

Trace trong giao diện có thể hiển thị màu và section có thể thu gọn. Khi tải raw trace qua API, dữ liệu có thể chứa ANSI escape sequences hoặc marker phân đoạn do Runner tạo.

Ví dụ ký tự ANSI có thể làm log trông như có mã lạ:

```text
\x1b[31mERROR\x1b[0m: compilation failed
```

Đây là mã màu terminal; nó không phải nội dung lỗi. Khi xử lý log bằng script, có thể cần loại ANSI escape sequence trước khi tìm kiếm hoặc lập báo cáo. Giữ bản raw nếu cần audit; tạo bản đã chuẩn hóa riêng để phân tích.

Section marker có thể có dạng `section_start`/`section_end` cùng timestamp và tên section. Chúng giúp giao diện biết vùng nào có thể thu gọn. Không coi marker là lỗi command. Khi phân tích bằng công cụ, nhận diện marker để nhóm log theo phase, nhưng vẫn giữ dòng command và output gốc.

## 13. Đọc trace khi có retry, parallel và child pipeline

### Retry

Retry tạo attempt mới. Khi job lần đầu failed rồi retry thành công:

- Lần đầu có thể vẫn xuất hiện trong lịch sử.
- Job ID của attempt retry có thể khác.
- Trace và artifact gắn với attempt cụ thể.
- Pipeline tổng thể phản ánh trạng thái theo lần chạy/logic hiện tại của GitLab.

Khi báo cáo lỗi, ghi rõ attempt nào thất bại và attempt nào thành công. Nếu chỉ gửi trace của attempt cuối, người đọc có thể không thấy lỗi ban đầu; nếu chỉ gửi attempt đầu, họ có thể nghĩ job vẫn đang failed.

### Parallel và `parallel:matrix`

Mỗi instance của parallel/matrix job có thể chạy trên runner, biến và input khác nhau. Đừng gộp log các instance thành một chuỗi rồi kết luận dòng đầu tiên là nguyên nhân cho tất cả. Ghi nhận job ID, tên instance và matrix variables để so sánh trường hợp fail với trường hợp pass.

### Child và multi-project pipeline

Parent pipeline có thể chỉ thất bại ở trigger/bridge job do downstream pipeline fail. Mở downstream pipeline và tìm job thực sự gây lỗi. Ghi nhận cả parent pipeline ID, child pipeline ID và job ID để người khác có thể lần theo toàn bộ đường đi.

## 14. Runner/executor log khi trace chưa đủ

Nếu trace dừng ở phase chuẩn bị môi trường hoặc chỉ báo lỗi tổng quát, cần xem log runner/host theo quyền vận hành:

| Executor | Nguồn log bổ sung | Ví dụ vấn đề |
| --- | --- | --- |
| Shell | GitLab Runner service log, system journal | User permission, shell path, host dependency |
| Docker | Runner log, Docker daemon log, container events | Image pull, daemon, mount, disk, privileged setting |
| Kubernetes | Runner log, pod events, container logs, node events | Pod pending, quota, RBAC, image pull, OOMKilled |
| Autoscaler/VM | Runner manager, cloud control plane, instance bootstrap logs | IAM, quota, machine startup, network và cleanup |

Ví dụ trên Linux systemd:

```bash
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

Không có quyền truy cập runner host thì không nên suy đoán từ trace. Hãy ghi rõ job ID, pipeline ID, thời điểm và phase thất bại để người quản trị runner đối chiếu. Che token, URL có credential và thông tin nội bộ trước khi chia sẻ log hạ tầng.

## 15. Bật debug trace có kiểm soát

Khi log bình thường không đủ chi tiết, GitLab hỗ trợ debug trace qua biến `CI_DEBUG_TRACE` trong một số cấu hình runner/GitLab:

```yaml
diagnostic-job:
  stage: test
  variables:
    CI_DEBUG_TRACE: "true"
  script:
    - ./scripts/reproduce-failure.sh
```

Debug trace có thể ghi lại nhiều chi tiết shell hơn, bao gồm command sau khi mở rộng biến. Điều này có thể làm lộ token, password, URL chứa credential hoặc dữ liệu nhạy cảm dù variable đã được đánh dấu masked. Không bật debug trace cho pipeline từ fork/MR không tin cậy hoặc job có production secrets.

Chỉ bật khi:

- Có quyền truy cập log phù hợp và lý do điều tra cụ thể.
- Job chạy trên ref/project tin cậy, với secrets đã được loại bỏ hoặc thay bằng credential thử nghiệm.
- Phạm vi bật nhỏ, tốt nhất chỉ một job/lần chạy.
- Người điều tra biết log có thể chi tiết hơn và giới hạn người xem.
- Tắt ngay sau khi thu thập đủ dữ liệu.
- Kiểm tra và redact log trước khi chia sẻ; rotate credential nếu có dấu hiệu lộ.

Nếu vấn đề nằm ở executor hoặc network của runner, debug trace trong job có thể không cung cấp đủ dữ liệu; cần runner/service log theo quy trình quản trị.

## 16. Các lỗi thường gặp và cách tìm bước đầu tiên

| Dấu hiệu | Bước cần xem đầu tiên | Nguyên nhân có thể |
| --- | --- | --- |
| `command not found` | Lệnh đầu tiên không tìm thấy binary | CI image thiếu tool, PATH sai hoặc dependency chưa cài |
| `Permission denied` | Command/file operation bị từ chối | Executable bit, user, mount hoặc filesystem permission |
| HTTP 401/403 | Request đầu tiên tới registry/API | Token sai, hết hạn hoặc thiếu scope/role |
| HTTP 404 khi tải dependency | URL/package path đầu tiên không tìm thấy | Repository URL, package version hoặc quyền truy cập |
| DNS lookup failed | Request đầu tiên cần hostname | DNS resolver, network policy hoặc hostname sai |
| Connection refused | Lần gọi service đầu tiên | Service chưa ready, port sai hoặc process không chạy |
| Out of memory/OOMKilled | Phase build/test có memory peak | Runner/container memory limit quá thấp hoặc workload quá lớn |
| No space left on device | Lệnh ghi file đầu tiên thất bại | Workspace/cache/log đầy hoặc disk quota |
| Test assertion failed | Test đầu tiên có expected/actual mismatch | Regression, fixture hoặc môi trường test |
| Artifact path không khớp | Phase upload artifacts | Working directory hoặc glob path sai |
| Job timeout | Lệnh đang chạy tại thời điểm timeout | Deadlock, network wait, test chậm hoặc timeout quá thấp |
| Runner system failure | Phase executor/prepare/cleanup | Runner host, executor, container hoặc cluster lỗi |

### Quy trình phân tích mẫu

Giả sử trace cho thấy:

```text
$ ./scripts/start-db.sh
Database container started

$ ./scripts/wait-db.sh
Waiting for database...
ERROR: database did not become ready within 30 seconds

$ ./scripts/run-integration-tests.sh
ERROR: cannot connect to database at db:5432
```

Lỗi đầu tiên có ý nghĩa là database không ready trong thời gian chờ. Lỗi kết nối của integration test là hậu quả. Hướng điều tra:

1. Kiểm tra log container/service database.
2. Kiểm tra health check, credentials và initialization.
3. Xác nhận service alias `db` và port 5432 trong job network.
4. Kiểm tra timeout/startup duration.
5. Chỉ chạy test sau khi health check xác nhận service sẵn sàng.

Không tăng timeout ngay lập tức nếu database đang crash do cấu hình sai; cần tìm lý do service không ready.

## 17. Checklist đọc trace log

- Xác định đúng project, pipeline ID, ref, commit SHA và pipeline source.
- Xác định job ID và retry attempt đang điều tra.
- Đọc phase/section để biết lỗi nằm ở executor, source, cache, artifact, script hay cleanup.
- Tìm command đầu tiên trả exit code khác 0.
- Đọc context trước/sau command, không chỉ tìm từ khóa `ERROR`.
- Phân biệt lỗi gốc với lỗi dây chuyền và các lỗi độc lập.
- Kiểm tra `set -e`, `pipefail`, `|| true`, điều kiện shell và logic bắt lỗi.
- Phân biệt `before_script`, `script`, `after_script` và upload artifact.
- Mở test report/artifact để xác định test hoặc file gây lỗi.
- Với retry/parallel/child pipeline, ghi đúng job ID và pipeline ID.
- Khi trace chưa đủ, yêu cầu runner/executor logs từ người có quyền.
- Chỉ bật `CI_DEBUG_TRACE` có kiểm soát và tắt sau điều tra.
- Redact token, secrets, URL credential và dữ liệu nhạy cảm trước khi chia sẻ.
- Ghi lại nguyên nhân, bằng chứng, bước sửa và kết quả chạy lại.

Đọc trace log hiệu quả là lần theo luồng thực thi từ phase đến command, rồi xác định lỗi đầu tiên làm pipeline không thể tiếp tục. Khi phân biệt đúng lỗi gốc với thông báo dây chuyền, hiểu exit code và shell behavior, đồng thời đối chiếu test report/runner log khi cần, nhóm có thể sửa đúng bước gây lỗi thay vì xử lý những triệu chứng xuất hiện ở cuối job.
