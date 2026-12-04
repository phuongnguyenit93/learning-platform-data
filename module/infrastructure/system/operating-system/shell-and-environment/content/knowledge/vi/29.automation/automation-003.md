# Môi trường của bước CI và tiến trình do bước đó tạo

Một pipeline CI có hai bước liên tiếp. Bước thứ nhất chạy:

~~~bash
export APP_MODE=test
echo "APP_MODE=$APP_MODE"
~~~

và in `APP_MODE=test`. Nhưng bước thứ hai lại thấy biến `APP_MODE` chưa được đặt. Ngược lại, trong cùng bước, một chương trình Python do Bash khởi chạy có thể nhận được giá trị đó. Không có mâu thuẫn: **environment thuộc về tiến trình**, được cung cấp cho tiến trình con tại thời điểm khởi tạo, còn runner thường chạy mỗi step trong một process/shell riêng.

Đây là bài **“Môi trường của bước CI và tiến trình do bước đó tạo”**, thuộc chương **Tự động hóa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Phạm vi module gồm shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, viết script, kiểm soát tiến trình, cấu hình `PATH` và phân biệt Bash với PowerShell. Bài này kết nối các kiến thức đó trong thực tế CI/CD (continuous integration/continuous delivery): khi runner khởi tạo lệnh, biến nào có ở đâu, biến nào được con kế thừa, và cấu hình cần truyền giữa các step/job theo cơ chế nào.

> **Quy tắc nền tảng:** `export`, `$env:NAME = ...` hay `set NAME=...` thay môi trường ở **process đang chạy** và có thể ảnh hưởng **các process con được tạo sau đó**; chúng không tự cập nhật environment của runner cha, bước CI độc lập hoặc job khác. Để truyền dữ liệu qua ranh giới đó, dùng **giao diện chính thức của CI provider**, như step outputs, environment-file commands, job artifacts hoặc workflow variables theo đúng phạm vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt workflow/pipeline, job, step, runner, shell process và child process.
- Hiểu environment được truyền như một **snapshot tại thời điểm tạo process** và có thể được chỉnh riêng trong child.
- Giải thích tại sao `export APP_MODE=test` ảnh hưởng process con trong cùng bước nhưng không nhất thiết ảnh hưởng bước sau.
- Đọc đúng scope của các biến khai báo ở cấp workflow, job, step và command.
- Phân biệt **shell variable**, **exported environment variable**, **CI expression/context**, **step output** và **artifact**.
- Chẩn đoán biến bị ghi đè bởi shell setup, build tool, container hoặc runtime.
- Hiểu phạm vi `env:`, `GITHUB_ENV`, `GITHUB_PATH`, `GITHUB_OUTPUT` trong GitHub Actions và giới hạn của từng cơ chế.
- Phân biệt các provider CI về cơ chế truyền biến, không sao chép cú pháp giữa GitHub Actions, GitLab CI, Azure Pipelines và Jenkins.
- Dùng `PATH`, working directory và đường dẫn executable có chủ đích trong steps.
- Giải thích cách Python `subprocess`, Node.js `spawn` và PowerShell tạo tiến trình con với environment.
- Biết sự khác nhau giữa runner host, container process, service container, build process và deployment target.
- Nhận biết biến có sẵn dưới dạng chuỗi: `"false"` không tự thành Boolean false.
- Xác định biến đến từ file `.env`, environment của runner, CI secrets hay bước phát sinh output.
- Tránh lộ secret khi kiểm tra môi trường, chạy lệnh debug hoặc lưu artifacts.
- Hiểu các rủi ro injection khi nhúng giá trị do người dùng/PR cung cấp vào shell source.
- Thiết kế cách truyền trạng thái và thông tin giữa steps/jobs bằng cơ chế rõ ràng, không dựa vào side effects ngầm.
- Thực hành các ví dụ chỉ dùng dummy values và tạo một mô hình chẩn đoán môi trường CI dễ tái hiện.

## 2. Bốn đối tượng dễ bị gọi chung là “môi trường CI”

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Runner/agent** | Phần mềm điều phối việc thực thi các jobs/steps | GitHub Actions runner, GitLab Runner, Azure agent |
| **Job** | Đơn vị công việc của pipeline được scheduler chạy trong một execution context | Job build/test, có thể trên VM hoặc container |
| **Step** | Một hành động, script hay tool được chạy theo cấu hình job | Một phần tử `run:` hoặc `script:` |
| **Process environment** | Các cặp tên–giá trị được truyền cho một OS process | `PATH`, `APP_MODE`, `CI` |

Ngoài ra còn có **shell state** như current directory, aliases, functions, non-exported variables, traps và shell options. Chúng có thể tồn tại trong một shell của step nhưng **không phải environment variables**.

### Đừng đánh đồng “cùng job” với “cùng shell”

Một job có thể có nhiều step:

~~~text
job: build-and-test
  step A: shell process A
  step B: shell process B
  step C: shell process C
~~~

Các bước cùng job có thể dùng chung workspace và một số filesystem state, nhưng thường **không chia sẻ trạng thái bộ nhớ của cùng một shell process**.

### Cùng tên biến nhưng khác nguồn

`APP_MODE=test` có thể do workflow config, step config, shell assignment, `.env` parser, container runtime hoặc application code. Câu hỏi “APP_MODE là gì?” phải đi kèm **ở process nào, do ai đặt và tại thời điểm nào**.

## 3. Mô hình tiến trình cha–con trong CI

~~~mermaid
flowchart TD
    A["Runner/agent process"] --> B["Step 1 shell process"]
    A --> C["Step 2 shell process"]
    B --> D["Build command process"]
    B --> E["Python test process"]
    E --> F["Python child subprocess"]
    C --> G["Deploy/verify command"]
    B -. "Thay đổi environment không truyền ngược" .-> A
    A --> H["CI provider state, env files, outputs"]
    H --> C
~~~

Runner có thể xây environment cho mỗi bước từ nhiều nguồn: host runner, workflow/job/step config, secrets được cấp phép và outputs đã được ghi. Bước sau nhận environment **runner xây tại lúc khởi tạo**, không phải trực tiếp lấy những thay đổi tùy ý trong bộ nhớ của Bash step trước.

### Một chiều kế thừa mặc định

Trên nhiều hệ điều hành, khi tạo child process, parent/launcher cung cấp một bộ environment strings. Sau khi đã tạo:

- Parent thay biến của chính nó **không tự sửa** environment trong child đang chạy.
- Child có thể thay biến môi trường của chính child.
- Child không có API phổ quát để cập nhật environment của **parent đang sống**.
- Nếu child tạo thêm process, nó có thể cung cấp environment mới cho process cháu.
- CI runner có thể **chủ động đọc** dữ liệu từ file/API sau khi step kết thúc để xây environment cho step sau — đó là cơ chế của **runner**, không phải việc child “ghi ngược” environment.

## 4. Bước CI không nhất thiết là process duy nhất

Trong một step:

~~~bash
export APP_MODE=test
python -c 'import os; print(os.getenv("APP_MODE"))'
node -e 'console.log(process.env.APP_MODE)'
~~~

Nếu cả `python` và `node` đã được cài và có trên `PATH`, các child processes này thường thấy `APP_MODE=test` vì Bash đã **export** biến trước khi khởi chạy chúng.

### Shell variable chưa export

~~~bash
APP_MODE=test
printf 'shell=%s\n' "$APP_MODE"
python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Nếu `APP_MODE` trước đó chưa mang thuộc tính export, Python thường **không** nhận giá trị mới chỉ vì shell variable tồn tại. Tuy nhiên cần cẩn thận khi demo: nếu biến từng được **export sẵn** trong shell, assignment tiếp theo thường giữ thuộc tính export. Để kiểm tra thuần túy, dùng một tên biến riêng và shell con sạch theo chính sách test.

### Assignment gắn trực tiếp với command

~~~bash
APP_MODE=test python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Dạng này làm environment có `APP_MODE=test` cho đúng lần gọi command trong POSIX-like shell mà không nhất thiết sửa giá trị của biến trong parent shell. Đây là lựa chọn hữu ích cho test ngắn với dummy value.

## 5. Thay environment trong child không làm shell của step thay đổi

Ví dụ Bash step gọi Python:

~~~bash
export APP_MODE=test

python -c '
import os
os.environ["APP_MODE"] = "changed-inside-python"
print("child:", os.getenv("APP_MODE"))
'

printf 'parent shell: %s\n' "$APP_MODE"
~~~

Python có thể in `changed-inside-python`, còn Bash shell sau khi child kết thúc vẫn giữ `test`. Python chỉ sửa environment của chính process Python.

### Vì sao điều này quan trọng với tools

Một chương trình cài đặt SDK có thể in “run this command to configure your environment” hoặc đề xuất sửa PATH. Nếu nó chỉ chỉnh environment của **process installer**, một shell step đã chạy không tự nhận giá trị sau khi installer kết thúc. Cần xem tool có tạo file cấu hình, ghi vào CI provider-specific env file hay yêu cầu shell source một setup script được tin cậy không.

### Chỉ đọc output không đồng nghĩa import environment

~~~bash
setup-tool
build-tool
~~~

Nếu `setup-tool` xuất dòng `PATH=...` ra stdout, Bash **không tự diễn giải stdout thành biến môi trường**. Phải có cơ chế parser/contract rõ ràng; tránh `eval "$(setup-tool)"` trừ khi output là trusted shell source đã được thiết kế và review.
## 6. Bước CI tách biệt: export ở step A không tự còn ở B

Trong một workflow có hai `run` steps, mỗi step thường chạy trong **shell process riêng**:

~~~yaml
steps:
  - name: Step A
    run: |
      export APP_MODE=test
      echo "value in A: $APP_MODE"

  - name: Step B
    run: |
      echo "value in B: ${APP_MODE-<unset>}"
~~~

Đây là **đoạn cấu hình minh họa kiểu GitHub Actions**, chưa phải workflow độc lập. Step B có thể thấy biến unset nếu không có cấu hình khác đặt `APP_MODE`. Export từ shell của A **không sửa environment của runner**.

### Những thứ có thể còn giữa hai steps cùng job

- File được ghi vào workspace có thể còn, tùy executor và mount.
- CI provider có thể hỗ trợ **environment files/runner commands** để đặt biến cho steps sau.
- Job/workflow env và secrets được runner inject cho cả hai nếu cấu hình như vậy.
- Outputs của step có thể được cung cấp cho step sau qua expression/API provider.

Những thứ thường **không còn**: shell-local variable, `cd`, alias, function, trap, working shell options của step trước. Đừng coi “cùng job” là “cùng Bash session”.

## 7. Biến cấp workflow, job, step và command

Một biến có thể được khai báo với các phạm vi:

1. **Workflow/pipeline**: vùng cấu hình lớn cho nhiều jobs/steps.
2. **Job**: chỉ job cụ thể, thường được inject cho các steps của job.
3. **Step**: chỉ một step.
4. **Command**: chỉ process con được gọi với environment được đặt tạm.

### Ví dụ GitHub Actions

~~~yaml
name: Environment scopes
on: [push]

env:
  APP_MODE: workflow

jobs:
  sample:
    runs-on: ubuntu-latest
    env:
      APP_MODE: job
    steps:
      - name: Step override
        env:
          APP_MODE: step
        run: |
          printf 'APP_MODE=%s\n' "$APP_MODE"

      - name: Job value again
        run: |
          printf 'APP_MODE=%s\n' "$APP_MODE"
~~~

Step đầu nhận `step`; step thứ hai lại nhận `job` theo quy tắc scope của GitHub Actions. Đó là **override cấu hình ở cấp step**, không phải thay đổi job environment vĩnh viễn.

Các hệ thống CI khác có rules riêng; không sao chép bảng ưu tiên GitHub Actions sang GitLab CI, Jenkins hoặc Azure Pipelines mà chưa kiểm tra tài liệu đúng phiên.

## 8. CI expression và shell expansion là hai ngôn ngữ

GitHub Actions có expression:

~~~yaml
env:
  BUILD_LABEL: ${{ github.ref_name }}
~~~

`${{ github.ref_name }}` là cú pháp của **workflow expression engine**. Trong Bash:

~~~bash
printf 'label=%s\n' "$BUILD_LABEL"
~~~

`$BUILD_LABEL` là **shell expansion**. Trong PowerShell:

~~~powershell
Write-Output "label=$env:BUILD_LABEL"
~~~

Trong CMD:

~~~bat
echo label=%BUILD_LABEL%
~~~

dùng cú pháp CMD tương ứng. Ba interpreter có syntax khác nhau dù nhận cùng một environment variable.

### Hai giai đoạn phân tích có thể tạo injection

Nếu workflow engine chèn trực tiếp nội dung PR title/branch name vào **source code** của `run:`, shell có thể hiểu dấu quote, command substitution hoặc operators trong dữ liệu như cú pháp. Hướng an toàn hơn: map nguồn không tin cậy vào `env:`, rồi dùng shell variable đã được quote như **argument/data**.

### Không phải mọi context tự thành environment

Một GitHub expression như `${{ steps.build.outputs.version }}` nằm trong **runner expression namespace**. Nó không tự biến thành process environment key `version` trừ khi cấu hình map value vào `env:` hoặc shell script xử lý expression an toàn.

## 9. Pipeline environment có nhiều nguồn

~~~text
Workflow/job/step configuration
            +
Runner host / image / inherited environment
            +
Provider secrets / variables / outputs
            |
            v
    Runner resolves step configuration
            |
            v
   Starts shell process for step
            |
            +----> shell uses variables
            +----> starts Python/Node/native tool
                          |
                          +----> child receives environment at creation
                          +----> child may change its own environment
~~~

Một biến trên GitHub, GitLab hoặc một secret store không có nghĩa ứng dụng đã nhận nó. Tùy CI provider, phải map context, job variable hoặc secret đúng scope và execution permission.

### Tám câu hỏi chẩn đoán

- Biến đang nằm trong CI metadata hay OS process environment?
- Runner có inject nó vào **step hiện tại** không?
- Step shell có gán lại hoặc unset biến không?
- Shell variable có được export cho child chưa?
- Child được gọi bằng API với **custom environment map** có bỏ sót key không?
- Đang dùng host runner, container job hay service container?
- Loader `.env` có chỉnh environment hay chỉ trả object config?
- Biến được ghi ở step trước đã qua protocol truyền giữa steps chưa?
## 10. GitHub Actions: `GITHUB_ENV` cho các bước kế tiếp trong cùng job

GitHub Actions runner cung cấp path đến một environment file qua `GITHUB_ENV`. Một step có thể **ghi dòng `NAME=value`** để runner xử lý **sau khi step kết thúc**.

~~~yaml
name: Passing environment between steps
on: [push]

jobs:
  example:
    runs-on: ubuntu-latest
    steps:
      - name: Produce dummy value
        shell: bash
        run: |
          printf 'APP_MODE=test\n' >> "$GITHUB_ENV"
          printf 'value in current shell: %s\n' "${APP_MODE-<unset>}"

      - name: Consume in next step
        shell: bash
        run: |
          printf 'next-step value: %s\n' "$APP_MODE"
~~~

Bước **ghi** `GITHUB_ENV` không tự nhận `APP_MODE` vừa ghi trong environment process của nó. Bước kế tiếp được runner cung cấp biến đã được đọc.

### Nếu cần dùng ngay trong bước hiện tại

~~~bash
export APP_MODE=test
printf 'APP_MODE=%s\n' "$APP_MODE"
printf 'APP_MODE=%s\n' "$APP_MODE" >> "$GITHUB_ENV"
~~~

Hai thao tác giải quyết hai phạm vi:

- `export`: shell hiện tại và child processes sinh sau đó.
- Append vào `GITHUB_ENV`: những steps tiếp theo của job theo rules runner.

### Không phải tên biến nào cũng ghi đè được

GitHub Actions có bảo vệ các biến `GITHUB_*`/`RUNNER_*`, và có hạn chế riêng với `NODE_OPTIONS` khi thiết lập qua `GITHUB_ENV`. Không coi environment file là quyền sửa mọi provider-defined variable.

## 11. Ghi `GITHUB_ENV` đúng định dạng, đúng encoding và an toàn

Dòng phổ biến:

~~~bash
printf 'BUILD_CHANNEL=canary\n' >> "$GITHUB_ENV"
~~~

Đây là một **runner file-command protocol**, không phải shell đang source `GITHUB_ENV` như Bash code.

### Các trường hợp dễ sai

- Giá trị có newline được ghi thành nhiều dòng key/value ngoài ý định.
- Ghi text bằng encoding không được runner chấp nhận; trên Windows PowerShell 5.1 phải đặc biệt lưu ý `UTF-8`.
- Ghi key từ input không tin cậy mà không validate tên biến.
- Vô tình chứa `\r` khi tự tạo file từ CRLF sai parser.
- Đặt `APP_MODE` vào `GITHUB_ENV` rồi kỳ vọng bước đang chạy thấy nó ngay.
- Ghi dữ liệu nhạy cảm vào stdout trước khi append, gây lộ secrets.

### Giá trị nhiều dòng

GitHub Actions hỗ trợ cú pháp delimiter dạng:

~~~text
NAME<<DELIMITER
multiple
lines
DELIMITER
~~~

Nhưng delimiter phải **không xuất hiện một mình trên dòng trong nội dung**; nếu dữ liệu tùy ý không thể dự đoán, ưu tiên lưu file riêng rồi truyền path/artifact theo cơ chế phù hợp. Đừng ghép raw PR/user input thành file command có thể chứa dòng mới bất ngờ.

### Trên PowerShell

Đối với PowerShell 7+ trong GitHub Actions, mẫu thông dụng cho dòng đơn:

~~~powershell
"BUILD_CHANNEL=canary" >> $env:GITHUB_ENV
~~~

Trong Windows PowerShell 5.1, sử dụng encoding UTF-8 tường minh theo hướng dẫn runner:

~~~powershell
"BUILD_CHANNEL=canary" |
    Out-File -FilePath $env:GITHUB_ENV -Encoding utf8 -Append
~~~

Cần kiểm tra encoding/BOM semantics theo phiên PowerShell và tài liệu GitHub Actions đang sử dụng. Không chuyển cú pháp Bash `>> "$GITHUB_ENV"` nguyên xi sang PowerShell.

## 12. `GITHUB_OUTPUT`: step output khác process environment

Nếu một step cần tạo output để step khác tham chiếu:

~~~yaml
jobs:
  version:
    runs-on: ubuntu-latest
    steps:
      - name: Produce version
        id: buildmeta
        shell: bash
        run: |
          printf 'version=1.2.3-demo\n' >> "$GITHUB_OUTPUT"

      - name: Consume output
        env:
          BUILD_VERSION: ${{ steps.buildmeta.outputs.version }}
        shell: bash
        run: |
          printf 'version=%s\n' "$BUILD_VERSION"
~~~

`$GITHUB_OUTPUT` là path tới file command của **step producer**. `steps.buildmeta.outputs.version` là giá trị trong **GitHub Actions expression context**. `BUILD_VERSION` chỉ có trong environment của step consumer vì YAML đã map output qua `env:`.

### Để output đến job khác

Trong GitHub Actions, phải ánh xạ **step output → job output**, rồi job sau khai báo `needs` và sử dụng `needs.<job>.outputs.<name>`. `GITHUB_ENV` không làm việc xuyên jobs theo cơ chế đó.

### Không dùng outputs làm kho secrets

Outputs có giới hạn, có thể xuất hiện trong metadata/logs, và GitHub Actions có quy định xử lý những output nghi chứa secrets. Dùng secret management/permission flows chính thức thay vì biến secrets thành ordinary outputs rồi chuyển khắp workflow.

## 13. `GITHUB_PATH`: cập nhật PATH cho các bước sau

Để yêu cầu runner thêm một thư mục executable cho **steps kế tiếp trong job**:

~~~bash
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

Nhưng file command này **không tự sửa `PATH` của shell hiện tại**. Nếu cần chạy tool ngay trong step, đặt PATH thêm cho shell đó:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
mytool --version
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

Ví dụ giả định `mytool` có thật, đáng tin và đang nằm trong directory đã chọn. Không thêm directory world-writable hay thư mục chứa executable không được kiểm soát vào PATH của job có secrets.

| Cơ chế | Phạm vi |
| --- | --- |
| `export PATH=...` | Shell hiện tại và những child processes tạo sau |
| `GITHUB_PATH` | Cấu hình PATH do runner áp dụng cho steps tiếp theo |
| `GITHUB_ENV` | Environment variables nói chung cho steps tiếp theo |
| `GITHUB_OUTPUT` | Step output để workflow tham chiếu bằng context |

Cả `GITHUB_ENV`, `GITHUB_PATH` và `GITHUB_OUTPUT` đều là **đường dẫn file command** runner cấp, không phải biến chứa chính giá trị bạn định truyền.

## 14. GitHub Actions: job outputs và ranh giới giữa jobs

Đây là một workflow độc lập dùng dummy value:

~~~yaml
name: Job output example
on: [push]

jobs:
  produce:
    runs-on: ubuntu-latest
    outputs:
      release_label: ${{ steps.calc.outputs.label }}
    steps:
      - name: Produce
        id: calc
        shell: bash
        run: |
          printf 'label=demo-001\n' >> "$GITHUB_OUTPUT"

  consume:
    needs: produce
    runs-on: ubuntu-latest
    steps:
      - name: Consume
        env:
          RELEASE_LABEL: ${{ needs.produce.outputs.release_label }}
        shell: bash
        run: |
          printf 'release label=%s\n' "$RELEASE_LABEL"
~~~

### Vì sao phải map hai lần?

1. Step `calc` xuất `label` qua `GITHUB_OUTPUT`.
2. Job `produce` ánh xạ `steps.calc.outputs.label` thành `release_label`.
3. Job `consume` khai báo dependency `needs: produce`.
4. Step consumer map job output thành process environment `RELEASE_LABEL`.

Có thể hai jobs chạy trên **hai runner hosts khác nhau**, nên `export` hay file workspace thông thường của job produce không đủ để chuyển dữ liệu sang consume.

### File artifacts là cơ chế khác

Nếu cần chuyển một file lớn hoặc binary (ví dụ compiled package), dùng artifact upload/download hoặc hệ thống lưu trữ theo quyền phù hợp. Step/job outputs là để **giá trị nhỏ, rõ schema, không phải secrets hoặc raw binary**.

## 15. File workspace có thể còn; `cd` và shell functions thường không

Trong một job GitHub Actions có hai shell steps:

~~~yaml
steps:
  - name: First
    shell: bash
    run: |
      mkdir -p ./tmp-demo
      printf 'ready\n' > ./tmp-demo/status.txt
      cd ./tmp-demo
      local_note=hello

  - name: Second
    shell: bash
    run: |
      pwd
      cat ./tmp-demo/status.txt
      printf '%s\n' "${local_note-<unset>}"
~~~

Trong mô hình runner thông thường, file `tmp-demo/status.txt` còn trong workspace cùng job và step 2 có thể đọc được. Nhưng **`cd` trong step 1 không đổi working directory của step 2**, và biến `local_note` không tự được truyền.

### Cảnh báo về file có thể bị ghi đè

Việc file vẫn còn trên workspace không làm nó bất biến: một step khác hoặc tool chạy song song có thể sửa file. Nếu workflow cần dữ liệu đáng tin, xác định owner, đường dẫn, quyền và kiểm tra nội dung/định dạng.

### Trường hợp workspace không được giữ

Các providers/executors có thể chạy steps trong containers cô lập, hoặc jobs hoàn toàn khác máy. Đừng chuyển giả định workspace continuity giữa **cùng-job same-runner steps** sang mọi CI platform.

## 16. `working-directory` và đường dẫn trong CI

Một step có thể chạy từ directory khác directory chứa script:

~~~yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Run from project subdir
        working-directory: ./service
        shell: bash
        run: |
          pwd
          ./scripts/test.sh
~~~

Nếu repository được checkout và thư mục `service` tồn tại, `./scripts/test.sh` được giải **theo working directory của step**.

### Những lỗi path thường bị nhầm là lỗi PATH

- Tool `./build.sh` không tồn tại vì step cwd không phải project root.
- Script tìm `.env` từ cwd nhưng tệp nằm cạnh script.
- Python/Node resolve relative filenames từ cwd của process.
- Container dùng một working directory khác host.
- Shell script thay `cd` trong step và lệnh sau hiểu relative paths khác.
- Windows path separator/drive letter không giống Unix path.

**Sửa đúng:** xác định absolute path, repo root, current working directory và path thực tế tool dùng. Đừng thêm một directory vào `PATH` để chữa lỗi **đối số file input** bị sai.
## 17. Python `subprocess`: mặc định kế thừa hay tự cung cấp environment?

Một Python process được tạo trong CI có thể khởi chạy một child program bằng `subprocess.run`:

~~~python
import os
import subprocess
import sys

os.environ["APP_MODE"] = "test"

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    check=True,
)
~~~

Khi `env` không được chỉ định, Python thường cung cấp environment của process cha cho child. Vì vậy child Python có thể in `test`.

### Truyền environment được kiểm soát

~~~python
child_env = os.environ.copy()
child_env["APP_MODE"] = "integration-test"

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

Ở đây, `env=child_env` chỉ định environment của child. Việc thay `child_env` không tự thay `os.environ` hoặc environment của runner CI.

### Khi custom env map làm mất biến

~~~python
subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env={"APP_MODE": "isolated"},
    check=True,
)
~~~

Child có thể **không còn `PATH`, `HOME` và các biến khác** nếu bạn thay toàn bộ environment bằng một map quá nhỏ; trên một số OS/runtime, việc thiếu những biến này còn làm runtime hoặc subprocess launch hoạt động khác. Hãy chọn **copy rồi override** nếu muốn giữ các biến cần thiết, hoặc xây allowlist rõ nếu mục tiêu là cách ly.

### Đừng bật `shell=True` để chữa lỗi env

`shell=True` thêm một lớp shell parsing, có thể tạo command injection nếu bạn ghép input không tin cậy. Thay vì nối command string, ưu tiên list arguments và environment map có validate.

## 18. Node.js `spawn` và `execFile`: truyền env đúng scope

Trong Node.js:

~~~javascript
const { spawnSync } = require("node:child_process");

const result = spawnSync(
  process.execPath,
  ["-e", "console.log(process.env.APP_MODE)"],
  {
    env: { ...process.env, APP_MODE: "test" },
    encoding: "utf8"
  }
);

if (result.error) throw result.error;
if (result.status !== 0) throw new Error("Child process failed");
console.log(result.stdout.trim());
~~~

Ví dụ dùng chính executable của Node hiện tại (`process.execPath`), không cần đoán tên `node` trên PATH. Environment được xây bằng cách copy `process.env` rồi override `APP_MODE` **cho child**.

### Những điểm dễ nhầm

- `process.env.APP_MODE` của parent không tự đổi khi child chỉnh `process.env`.
- Nếu bạn truyền `env: { APP_MODE: "test" }` mà bỏ `PATH`, child program có thể không tìm được tool phụ thuộc.
- `spawn` mặc định không yêu cầu shell; shell invocation là một option riêng có nguy cơ parsing.
- Lỗi `ENOENT` khi spawn có thể là **executable path không tìm được**, không phải environment variable thiếu.
- Nếu child chỉ log một biến demo, kết quả an toàn hơn việc in `JSON.stringify(process.env)` ra toàn bộ CI logs.

### Tránh ép dữ liệu nhạy cảm vào argv

Secrets đặt trực tiếp vào command-line arguments có thể xuất hiện trong process listings/logging/diagnostics. Truyền thông tin nhạy cảm qua kênh được nhà cung cấp khuyến nghị và giới hạn process access, thay vì in vào log hoặc arguments.

## 19. PowerShell: biến process và child process

Trong PowerShell:

~~~powershell
$env:APP_MODE = 'test'
& python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Nếu `python` tồn tại trên PATH, child Python thường kế thừa `APP_MODE`. Việc gán `$env:APP_MODE` ảnh hưởng **PowerShell process hiện tại** cùng child processes mới; nó không sửa runner hay bước CI sau.

### Một phép thử phân biệt parent và child

~~~powershell
$env:APP_MODE = 'test'
& python -c 'import os; os.environ["APP_MODE"]="child"; print(os.getenv("APP_MODE"))'
Write-Output "parent=$env:APP_MODE"
~~~

Python in `child`, còn PowerShell parent thường vẫn là `test`.

### `Start-Process` cần xét phiên

PowerShell có API và tham số khác nhau theo phiên. Ví dụ tham số `Start-Process -Environment` được thêm ở các phiên PowerShell 7.4+, **không được mặc định dùng trên Windows PowerShell 5.1**.

Trong automation cần kiểm soát env của child mà không sửa PowerShell hiện tại, có thể dùng `System.Diagnostics.ProcessStartInfo` hoặc các API hỗ trợ trên runtime của bạn. Tuy nhiên cần xử lý quoting, redirected streams, exit status và tên executable cẩn thận.

## 20. CMD: `SET` và `SETLOCAL` khi tạo process con

Trong CMD/batch:

~~~bat
@echo off
setlocal
set "APP_MODE=test"
where.exe python >NUL 2>&1
if errorlevel 1 (
    echo Python not found in PATH 1>&2
    exit /b 2
)
python -c "import os; print(os.getenv('APP_MODE'))"
endlocal
~~~

`SETLOCAL` giúp giới hạn thay đổi environment cho batch scope; command `python` tạo child nhận environment với `APP_MODE=test` nếu executable được tìm. `ENDLOCAL` khôi phục environment của CMD parent/scope theo rules batch.

### Một cảnh báo quan trọng

Trong khối `(...)`, CMD `%VAR%` có thể được mở rộng **lúc parse cả khối**, trước các câu lệnh bên trong thay biến. Khi cần cập nhật biến trong loop/block, phải hiểu delayed expansion `!VAR!` và nguy cơ với dữ liệu chứa `!`.

### Không trộn Bash với CMD

~~~bash
export APP_MODE=test
~~~

không phải câu lệnh đặt biến của CMD. Tương tự:

~~~bat
set APP_MODE=test
~~~

không phải cú pháp nên dùng để export biến cho các child processes trong Bash.

## 21. Runner shell và cách workflow chọn shell

Một job trên Windows không đồng nghĩa mọi step chạy trong CMD. Ví dụ GitHub Actions có thể chạy PowerShell/Pwsh hoặc Bash khi chỉ định, và cách quote/variable syntax phải phù hợp với interpreter đã chọn.

~~~yaml
jobs:
  windows-demo:
    runs-on: windows-latest
    steps:
      - name: PowerShell step
        shell: pwsh
        env:
          APP_MODE: test
        run: |
          Write-Output "mode=$env:APP_MODE"

      - name: CMD step
        shell: cmd
        env:
          APP_MODE: test
        run: |
          echo mode=%APP_MODE%
~~~

### Đừng nhầm shell với OS

- `runs-on: windows-latest` xác định runner image family, nhưng `shell: pwsh` dùng PowerShell.
- `shell: bash` trên Windows (khi được cung cấp) vẫn dùng Bash syntax, nhưng Windows path/process environment có những khác biệt.
- `shell: cmd` dùng CMD parser, gồm `%VAR%` và các rules quoting.
- `shell: powershell` có thể là Windows PowerShell 5.1; `pwsh` là PowerShell 7+ nếu runner có.

### Các shell có default flags khác nhau

CI runner có thể thêm strict/error behavior, ví dụ bật `-e` hoặc `pipefail` đối với Bash theo cấu hình mặc định của provider. Khi phát triển local, shell interactive có thể không có flags ấy. Hãy xác định exact shell invocation của runner và version/flags nếu exit status khác nhau.

## 22. Environment được kế thừa nhưng không nhất thiết giống nhau giữa OS

Một số điểm khác nhau:

| Khía cạnh | Linux/Unix-like | Windows |
| --- | --- | --- |
| Convention var name case | Thường phân biệt case | Environment variable names thường không phân biệt case theo API Windows |
| PATH delimiter | `:` | `;` |
| Path separator | `/` | `\` phổ biến |
| Shell env access | `$NAME`/`export` trong Bash | `$env:NAME` trong PowerShell; `%NAME%` trong CMD |
| Script permissions | Execute bits/interpreter, mount policy | ACL, script policy/launcher, file type |
| Locale/encoding | UTF-8 locale phổ biến, tùy distro | Windows console/API/PowerShell encoding tùy phiên |
| Child process | exec/spawn với env | CreateProcess và env block, wrapper-specific semantics |

### Đừng thiết kế test dựa vào tên biến chỉ khác chữ hoa/thường

Trên POSIX, `APP_MODE` và `app_mode` thường là hai environment keys khác nhau. Trên Windows APIs, sự phân biệt này có thể khác. Dùng tên biến uppercase nhất quán theo naming policy của dự án.

### Dữ liệu binary không thuộc environment trực tiếp

Environment variables truyền qua OS API dưới dạng strings, với các hạn chế ký tự và size. Không cố nhét một artifact binary hoặc dữ liệu nhiều megabytes vào một biến CI; dùng file/artifact/storage có hợp đồng phù hợp.

## 23. CI runner host, job container và service container

Một workflow có thể có nhiều môi trường thực thi:

~~~mermaid
flowchart TD
    A["Runner host"] --> B["Job shell/process"]
    A --> C["Job container"]
    C --> D["Build/test process trong container"]
    A --> E["Service container"]
    D --> F["Client connects over network"]
    E --> F
~~~

Tùy CI provider/executor, job steps có thể chạy trong host hoặc một container, còn service container chạy process riêng và thường không chia sẻ environment tự động với job.

### Ví dụ vấn đề

Step của job đặt:

~~~bash
export DATABASE_HOST=127.0.0.1
~~~

Child test process trong **cùng execution context** có thể nhận biến đó, nhưng database service container không tự được đặt biến ấy. Nếu job chạy **trong container**, `127.0.0.1` là loopback của container/job, không nhất thiết trỏ tới service container.

### Mô hình đúng

- Xác định nơi app/test process chạy.
- Xác định nơi database/service process chạy.
- Dùng hostname/network alias theo CI orchestration.
- Khai báo environment của từng service trong cấu hình service tương ứng.
- Không assume export trong Bash step thay container service env hoặc image `ENV`.

## 24. Docker `-e`, `--env-file` và biến của runner

Khi CI step chạy:

~~~bash
export APP_MODE=test
docker run --rm -e APP_MODE example.invalid/team/app:demo
~~~

đây là **ví dụ cú pháp**, không yêu cầu chạy image. Trong Docker CLI, `-e APP_MODE` có thể lấy giá trị từ environment của process gọi Docker và đưa vào container theo semantics của Docker.

Nhưng nếu container được start không có `-e`/`--env-file` hay image config tương ứng, **việc biến tồn tại trên host runner không bảo đảm container thấy nó**.

### File .env không tự nạp

- Docker `run --env-file` đọc file theo Docker parser.
- Docker Compose `.env` có thể dùng cho **Compose interpolation**.
- Compose service `environment`/`env_file` mô tả container environment.
- `source .env` trong Bash là **thực thi shell code** (không phải parser dotenv tổng quát).

### Ranh giới với secret

Truyền secret vào container environment vẫn có nguy cơ bị process trong container và người có quyền quản trị/debug quan sát. Dùng secret delivery mechanism do CI/orchestrator hỗ trợ khi thích hợp.

## 25. Biến trong container build khác biến runtime

Dockerfile có `ARG` và `ENV`, có những semantics khác nhau. Một CI job có:

~~~text
BUILD_VERSION=1.2.3
~~~

không tự làm một `docker build` thấy mọi biến host. Nếu build cần thông tin, phải chỉ định cơ chế truyền phù hợp, và tránh truyền secret qua build arguments vốn có thể bị lộ trong history/metadata.

### Phân biệt ba thời điểm

1. **CI runner time**: runner tạo step environment.
2. **Image build time**: Docker build frontend/BuildKit có arguments, environment và secret mounts riêng.
3. **Container runtime**: docker run/Compose/orchestrator quyết định environment của process trong container.

### Khi nào biến không tự đi qua ranh giới?

- Host `export` không tự thành `Dockerfile ENV`.
- Build argument không tự thành runtime environment.
- Container runtime env không tự sửa image đã build.
- File được CI workspace ghi không tự nằm trong image/container trừ khi được COPY/mount theo cơ chế cụ thể.

Với secret trong build, dùng secret mounts/facilities được platform hỗ trợ, không serialize secrets vào Dockerfile layer hay image metadata.
## 26. GitLab CI: job-level variables và từng shell trong job

GitLab CI thường định nghĩa pipeline trong `.gitlab-ci.yml`:

~~~yaml
variables:
  APP_MODE: "test"

test:
  image: python:3.12
  variables:
    TEST_LEVEL: "smoke"
  script:
    - echo "APP_MODE=$APP_MODE"
    - echo "TEST_LEVEL=$TEST_LEVEL"
~~~

Đây là ví dụ minh họa: runner/executor/image phải hỗ trợ môi trường và shell phù hợp. `APP_MODE` ở cấp pipeline config và `TEST_LEVEL` ở cấp job được runner truyền theo semantics GitLab.

### Đừng suy rằng mỗi dòng `script` là một process shell mới

Trong những GitLab Runner configurations phổ biến, `before_script` và `script` được ghép vào cùng shell script để chạy, nên một `export` ở dòng trước có thể ảnh hưởng các dòng sau **trong cùng job script**:

~~~yaml
test:
  script:
    - export APP_MODE=step-local
    - python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Điều này **khác** GitHub Actions, nơi mỗi phần tử `run:` thường chạy trong một shell process độc lập. Không thể dùng quy tắc "mỗi dòng YAML là một step tách biệt" cho mọi provider.

### `after_script` có thể là shell context riêng

Trong GitLab CI, `after_script` chạy trong context riêng so với `before_script`/`script` theo runner semantics; environment changes/cwd trong main script không nhất thiết còn. Nếu cần truyền dữ liệu, dùng file/artifacts hoặc biến do GitLab hỗ trợ thay vì trông đợi shell memory vẫn giữ.

## 27. GitLab CI: truyền dữ liệu qua jobs bằng dotenv report artifact

GitLab có tính năng artifact reports `dotenv` để truyền những key/value được tạo trong một job sang job tiếp nhận theo quy tắc của GitLab.

Ví dụ phần producer:

~~~yaml
build_metadata:
  script:
    - printf 'BUILD_LABEL=demo-001\n' > build.env
  artifacts:
    reports:
      dotenv: build.env
~~~

File `build.env` ở đây là **artifact report có grammar/giới hạn riêng**, không phải shell script để source. Downstream jobs chỉ nhận những biến này theo cơ chế phụ thuộc/artifact download và precedence của GitLab, tùy cấu hình pipeline.

### Những giới hạn phải xem

- GitLab dotenv report có quy tắc về tên biến, quotes, comments, multiline, encoding và size.
- Không tự suy nó hiểu tất cả cú pháp của Python dotenv hoặc Docker Compose.
- Report artifacts và variables có thể được người có quyền trong dự án quan sát theo policy.
- **Không dùng dotenv report để truyền secrets**; ưu tiên protected/masked variables hoặc secret manager.
- Job khác có thể chạy trên host/executor khác, nên plain `export` từ job trước không tự truyền qua.

### `needs`/`dependencies` thay đổi artifact availability

Nếu downstream job không thấy dotenv report, kiểm tra graph dependencies, artifact retrieval, stage/job relationship và runner/project settings. Không sửa file env bằng cách thêm `sudo` khi nguyên nhân là pipeline dependency.

## 28. Azure Pipelines: logging command tạo biến cho task sau

Azure Pipelines có một số logging commands để agent xử lý. Một ví dụ Bash task có thể in:

~~~bash
echo '##vso[task.setvariable variable=BUILD_LABEL]demo-001'
~~~

Agent có thể đọc logging command từ stdout và tạo pipeline variable cho **các task tiếp theo** theo scope/configuration; nó **không tự sửa environment của shell đang chạy**.

### Cần dùng biến ngay trong cùng task?

~~~bash
export BUILD_LABEL=demo-001
echo '##vso[task.setvariable variable=BUILD_LABEL]demo-001'
printf 'current task=%s\n' "$BUILD_LABEL"
~~~

Tương tự GitHub Actions `GITHUB_ENV`, một thao tác phục vụ current shell, một thao tác phục vụ agent.

### Output variables giữa jobs có scope khác

Azure cho phép đánh dấu `isOutput=true` rồi tham chiếu qua task/job/stage output expressions tùy vị trí. Cú pháp producer/consumer khác GitHub `GITHUB_OUTPUT` và GitLab dotenv artifacts.

### Bảo mật

Đừng in logging command có dữ liệu từ nguồn không tin cậy chưa validate, đặc biệt khi chứa delimiters/control characters. Khi cần secret variable, sử dụng secret handling và masking theo hướng dẫn Azure; không trông chờ một stdout string là secret store an toàn.

## 29. Jenkins Pipeline: `environment`, `withEnv` và shell steps

Jenkins Pipeline có thể dùng Declarative `environment`:

~~~groovy
pipeline {
  agent any
  environment {
    APP_MODE = 'test'
  }
  stages {
    stage('Inspect') {
      steps {
        sh 'printf "mode=%s\\n" "$APP_MODE"'
      }
    }
  }
}
~~~

Ví dụ trên giả định agent có Unix shell thích hợp. Jenkins còn có `bat` cho Windows và `powershell`/`pwsh` ở những installations hỗ trợ.

### `withEnv` giới hạn scope trong Pipeline block

~~~groovy
node {
  withEnv(['APP_MODE=integration']) {
    sh 'printf "mode=%s\\n" "$APP_MODE"'
  }
}
~~~

`withEnv` cung cấp environment cho các steps bên trong block theo Jenkins semantics. Nó khác việc `sh` tự `export` biến trong một process và kỳ vọng Groovy Pipeline environment bên ngoài được cập nhật.

### Jenkins `sh` ở các steps riêng

Hai `sh` steps thường không dùng chung một shell session; export trong `sh` đầu không tự thành exported environment cho `sh` sau. Nếu muốn chia sẻ giá trị, dùng Jenkins Pipeline variables/configuration hoặc file/artifact có hợp đồng thích hợp.

### Groovy interpolation cần cẩn thận

Jenkins Pipeline code có thể xử lý Groovy strings trước khi shell parse. Không nhúng secrets hoặc untrusted input trực tiếp vào command source thông qua interpolation mà thiếu quoting/validation. Tách environment, command arguments và CI DSL theo đúng ngôn ngữ.

## 30. CircleCI và các provider khác: học mô hình, không sao chép syntax

Một số CircleCI Bash executor workflows sử dụng file `$BASH_ENV`; shell khởi tạo cho step có thể source file được chỉ định theo cơ chế CircleCI, cho phép cung cấp environment cho các bước sau:

~~~bash
printf 'export APP_MODE=test\n' >> "$BASH_ENV"
~~~

Nhưng cơ chế này:

- Có điều kiện về executor, shell và runner configuration.
- Có thể là **shell code được source**; không ghi giá trị untrusted như một lệnh shell.
- Không nhất thiết portable sang `pwsh`, `cmd` hoặc một executor không dùng Bash.
- Không tự đồng nghĩa với GitHub `GITHUB_ENV`, vốn là runner file-command data format.
- Không phải cách truyền an toàn mặc định giữa jobs khác nhau.

### Bản đồ khái niệm

| Provider/tool | Ví dụ giao diện truyền biến | Phạm vi thường gặp |
| --- | --- | --- |
| GitHub Actions | `GITHUB_ENV` | Steps sau trong cùng job |
| GitHub Actions | `GITHUB_OUTPUT` + job outputs | Steps/jobs qua contexts |
| GitLab CI | `artifacts:reports:dotenv` | Downstream jobs theo artifact flow |
| Azure Pipelines | `##vso[task.setvariable ...]` | Tasks sau, output expressions tùy scope |
| Jenkins | `environment`/`withEnv` | Pipeline/job/block scope |
| CircleCI (Bash phù hợp) | `$BASH_ENV` | Shells/steps theo executor-specific behavior |

Bảng này **không thay tài liệu provider**: name, restrictions, encoding, secret policies, inheritance và dependency graph cần được xác minh với runner/version thực tế.

## 31. Runner image và môi trường mặc định có thể thay đổi

Một job khai báo:

~~~yaml
runs-on: ubuntu-latest
~~~

thường sử dụng một runner image được provider quản lý và cập nhật qua thời gian. Vì vậy:

- PATH có thể khác khi image update.
- Python/Node/Java version preinstalled có thể thay.
- Locale, HOME, shell default, permissions và thư mục công cụ có thể khác.
- Một command có trên máy developer không nhất thiết có trên runner.
- Self-hosted runner có thể có môi trường tùy chỉnh và state còn từ runs trước.

### Hướng thiết kế reproducible

- Cài/chọn toolchain qua action/setup step hoặc image được kiểm soát.
- Pin versions quan trọng, tránh phụ thuộc ngẫu nhiên vào `latest` khi tương thích nhạy.
- Xác định absolute path/tool provenance nếu có nhiều installations.
- Kiểm tra exit status và expected version qua lệnh **chỉ đọc**.
- Không assume environment variables do user profile đặt sẽ có trong non-interactive CI shell.
- Với self-hosted runner, chú ý **state leakage** giữa jobs: process con còn sống, workspace và caches có thể giữ dữ liệu nếu isolation không tốt.

## 32. `HOME`, profile, login shell và non-interactive shell

Một CI shell thường không nạp những startup files giống interactive terminal của developer.

~~~bash
printf 'HOME=%s\n' "$HOME"
printf 'PATH=%s\n' "$PATH"
printf 'SHELL=%s\n' "${SHELL-<unset>}"
~~~

Đây là **dummy diagnostic**, nhưng in `HOME`/`PATH` ở môi trường có thông tin nhạy cảm vẫn cần cân nhắc policy logs.

### Các file cấu hình thường bị nhầm

- `~/.bashrc`: thường liên quan interactive Bash, không tự được mọi CI invocation nạp.
- `~/.profile` hoặc `~/.bash_profile`: liên quan login shell tùy distro/shell.
- PowerShell `$PROFILE`: không chắc được chạy khi runner dùng no-profile mode.
- CMD AutoRun/registry settings: không phải một hợp đồng portable để thiết kế CI.
- Tool virtual environment: cần activate hoặc dùng executable path phù hợp trong đúng shell.

### Tư duy tốt

Đừng yêu cầu người vận hành “thêm export vào ~/.bashrc” như giải pháp cho mọi job CI. Chọn **workflow-level/step-level env**, dependency setup và explicit tool paths để pipeline có thể tái hiện.

## 33. Biến môi trường có thể là “tên trùng nhưng khác kiểu dữ liệu mong đợi”

Ví dụ:

~~~yaml
env:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  SERVICE_PORT: "8080"
~~~

Khi process nhận environment, các giá trị thường là **strings**. Trong Python:

~~~python
import os

flag = os.getenv("FEATURE_ENABLED", "false").lower()
if flag not in {"true", "false"}:
    raise ValueError("FEATURE_ENABLED must be true or false")

feature_enabled = flag == "true"
retry_count = int(os.getenv("RETRY_COUNT", "3"))
~~~

### Sai lầm phổ biến

~~~python
# Sai nếu kỳ vọng False cho string "false":
feature_enabled = bool(os.getenv("FEATURE_ENABLED"))
~~~

Trong JavaScript:

~~~javascript
Boolean("false") // true
~~~

**Parse và validate typed config** sau khi đã merge mọi nguồn: CI env, `.env`, CLI flags, defaults. Không tự suy giá trị chuỗi `null`, `false`, `0` có semantics kiểu dữ liệu JSON.

## 34. `.env` và CI environment là hai nguồn khác nhau

Có file `.env` trong repository không có nghĩa CI shell tự load nó. Một ứng dụng có thể:

- Tự gọi dotenv parser.
- Được runtime khởi động với tùy chọn `--env-file` khi hỗ trợ.
- Được Docker/Compose cấp env theo cấu hình container.
- Được CI job inject biến trực tiếp mà **không cần file**.
- Đọc file thành settings object riêng, không sửa environment.

### Rủi ro override

Giả sử CI đặt `APP_MODE=production`, còn file `.env` là `development`. Kết quả phụ thuộc precedence của loader/framework; một loader có `override=true` có thể thay giá trị CI.

### Quyết định đúng

- Định nghĩa thứ tự ưu tiên rõ.
- Trong production, cân nhắc không đọc local `.env` nếu đã có deployment variables/secrets.
- Test xung đột key bằng dummy values.
- Đừng in full environment hoặc config object có thể chứa credentials.
- Xác định **process nào** thực hiện loader và liệu child có nhận biến hay không.

## 35. Cache, artifacts và outputs là những kênh khác environment

Một job có thể tạo:

- **Step output**: chuỗi metadata nhỏ qua CI expression.
- **Environment**: key/value của một process/step.
- **Artifact**: file/binary được lưu và chuyển giữa jobs/runs theo permissions.
- **Cache**: dữ liệu tối ưu build, có key và invalidation riêng.
- **Workspace file**: file tạm tồn tại trong job theo executor behavior.

### Vì sao không dùng nhầm?

Một job export `PACKAGE_PATH=build/app.zip` không có nghĩa job khác có **file `build/app.zip`**. Phải upload/download artifact hoặc chia sẻ storage theo hợp đồng. Ngược lại, tải artifact về không tự tạo biến environment chỉ tới đường dẫn mới.

### Không dùng cache để truyền dữ liệu nghiệp vụ đáng tin

Cache có thể bị invalidation/eviction, key collision hoặc chứa dữ liệu cũ. Với build outputs cần correctness, artifact và dependency flow phải có semantics rõ, còn cache chỉ tối ưu hiệu năng.
## 36. CI secrets và environment: không in toàn bộ biến để debug

Một job có thể được cấp API token, signing key hoặc cloud credentials qua secret store của CI provider. Secrets có thể được inject vào environment của step được cho phép, chẳng hạn:

~~~yaml
steps:
  - name: Call trusted CLI
    env:
      SERVICE_TOKEN: ${{ secrets.SERVICE_TOKEN }}
    run: |
      trusted-cli verify
~~~

Đây là mẫu cấu hình minh họa. Không chạy một executable không tin cậy trong cùng step rồi mặc định token được bảo vệ.

### Các đường lộ secret có thể gặp

- `env`/`printenv` in toàn bộ environment vào log.
- `set -x` hoặc shell tracing hiển thị command và giá trị sau expansion.
- `Write-Host $env:SERVICE_TOKEN` hoặc exception chứa raw input.
- Truyền secret qua CLI arguments để chúng xuất hiện trong process listings/logging.
- Child process không cần thiết được kế thừa toàn bộ environment.
- Third-party action/package postinstall script đọc secrets có sẵn trong scope.
- Build artifact, test report, debug bundle hoặc crash dump chứa environment.
- Container env metadata hay tool inspect có quyền hiển thị cấu hình.

### Masking không phải phép bảo mật tuyệt đối

CI providers có thể tự che một số secret strings trong logs, nhưng **không nên dựa vào masking như cơ chế bảo mật duy nhất**. Giá trị biến đổi, encoding, cắt chuỗi hoặc format không quen thuộc có thể không được che hoàn chỉnh. Tối ưu thiết kế là **không in secrets ngay từ đầu**.

## 37. Biến của PR, branch hay commit message có thể là untrusted input

Một workflow được kích hoạt bởi pull request có thể nhận nội dung do contributor kiểm soát, như branch name, title hoặc file source. Khi nội dung đi qua CI expression rồi được nhúng trực tiếp vào **shell source**, nó có thể thay đổi cách shell parse câu lệnh.

### Thiết kế dễ gặp vấn đề

Không nên nhúng raw PR title trực tiếp vào lệnh:

~~~yaml
# Avoid direct expression interpolation inside shell source:
# run: echo "PR title: ${{ github.event.pull_request.title }}"
~~~

Dữ liệu có dấu quote hoặc shell metacharacters có thể gây lỗi parsing hoặc injection.

### Dùng environment để giữ vai trò dữ liệu

~~~yaml
steps:
  - name: Inspect pull request title safely
    if: ${{ github.event_name == 'pull_request' }}
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      printf 'PR title length: %s\n' "${#PR_TITLE}"
~~~

Ví dụ chỉ in **độ dài** thay vì raw title; `PR_TITLE` là environment data đã được shell lấy trong double quotes, không trực tiếp chèn văn bản vào source của `run:`.

### Vẫn phải validate theo nơi sử dụng

Dùng `env:` không tự làm mọi thứ an toàn. Nếu `PR_TITLE` được ghép vào path, URL, SQL hoặc shell command string rồi gọi `eval`, lỗi có thể quay lại. Treat untrusted input as data, dùng argument arrays, API parameters và validation theo context.

## 38. Events từ fork và quyền truy cập secret thay đổi theo policy

Một workflow nhận PR từ fork không nhất thiết có cùng quyền với workflow chạy trên trusted branch. Ví dụ GitHub Actions có rules đặc biệt về:

- Secrets có được cung cấp cho workflows từ forks không.
- Quyền của `GITHUB_TOKEN` theo event, repository settings và permissions.
- Approval cho contributors bên ngoài.
- Context của `pull_request` so với `pull_request_target`.
- Quyền đọc/ghi repository, packages, deployments hoặc cloud credentials.

### Rủi ro của `pull_request_target`

Workflow chạy trong context có quyền cao hơn nhưng lại **checkout và thực thi source code không tin cậy của PR** có thể làm lộ credentials. Không dùng `pull_request_target` để “giải quyết việc secret bị thiếu” mà bỏ qua threat model.

### Least privilege

Trong GitHub Actions, khai báo permissions cần thiết thay vì mặc định token có mọi quyền:

~~~yaml
permissions:
  contents: read
~~~

Workflow ví dụ chỉ cần đọc metadata/code; khi deploy thật, xác định scopes, environments, approvals và credential identity theo policy riêng.

## 39. Custom environment map có thể vô tình cắt mất PATH hoặc credentials

Khi child process có environment được **thay hoàn toàn** thay vì merge, các biến quan trọng có thể biến mất:

~~~python
import os
import subprocess

# Cẩn thận: chỉ một key; nhiều biến khác không còn trong child.
subprocess.run(["mytool"], env={"APP_MODE": "test"})
~~~

`mytool` có thể không được tìm thấy hoặc fail vì thiếu `HOME`, `PATH`, locale, temporary directory, runtime-specific variables hoặc credentials cần thiết.

### Hai chiến lược

**Giữ môi trường và override một key**:

~~~python
child_env = os.environ.copy()
child_env["APP_MODE"] = "test"
~~~

**Dùng allowlist** khi muốn cách ly:

~~~python
allowed = {"PATH", "HOME", "LANG"}
child_env = {k: os.environ[k] for k in allowed if k in os.environ}
child_env["APP_MODE"] = "test"
~~~

Không có một allowlist đúng cho mọi OS/runtime. Trong CI, cũng phải bảo đảm không vô tình giữ secrets cho child không cần chúng.

### Kiểm tra đúng lỗi

Một lỗi `ENOENT` khi spawn có thể do executable path, PATH hoặc loader; lỗi permission có thể do file mode/policy. Đừng mặc định nguyên nhân là giá trị `APP_MODE`.

## 40. CI shell exit status: biến đúng nhưng job vẫn “xanh” sai

Một pipeline Bash:

~~~bash
build-tool | tee build.log
~~~

nếu không bật cơ chế kiểm tra stage status thích hợp, exit status của pipeline có thể chỉ phản ánh `tee`, không phản ánh `build-tool` đã lỗi.

Trong Bash:

~~~bash
set -o pipefail
build-tool | tee build.log
~~~

`pipefail` giúp pipeline không che các stage failures theo Bash semantics, nhưng không đồng nghĩa mọi error sẽ tự dừng script. CI provider có thể chạy Bash với flags khác và xử lý exit code theo policy của runner.

### Khi capture `PIPESTATUS`

~~~bash
build-tool | tee build.log
stage_codes=( "${PIPESTATUS[@]}" )
printf 'exit codes: %s\n' "${stage_codes[*]}"
~~~

Cần capture **ngay** sau pipeline trước khi lệnh khác làm thay đổi `PIPESTATUS`. Đây là Bash-specific; PowerShell native pipeline và CMD error propagation có semantics khác.

### Không làm mất lỗi vì in debug

~~~bash
mytool
echo "checking result"
echo "$?"
~~~

Cách trên in status của `echo` gần nhất, không phải `mytool`. Capture ngay:

~~~bash
mytool
code=$?
printf 'mytool exit=%s\n' "$code"
exit "$code"
~~~

Với `set -e`, một lệnh thất bại có thể khiến shell thoát trước khi đến `code=$?`; dùng `if mytool; then ... else ... fi` theo thiết kế kiểm soát lỗi.

## 41. Không coi biến tồn tại là cấu hình đúng

Bước CI có thể thấy:

~~~bash
APP_PORT=abc
FEATURE_ENABLED=false
~~~

Điều đó chỉ chứng minh **string values** đã được cung cấp, không chứng minh application dùng được.

### Một validator Bash cho dummy config

~~~bash
port="${APP_PORT-}"

case "$port" in
  ''|*[!0-9]*)
    printf 'APP_PORT must be decimal digits\n' >&2
    exit 2
    ;;
esac

# Tránh diễn giải số octal bằng cú pháp số học không kiểm soát.
port_num=$((10#$port))
if (( port_num < 1 || port_num > 65535 )); then
  printf 'APP_PORT out of range\n' >&2
  exit 2
fi
~~~

Đây là ví dụ ý tưởng, nhưng có những giới hạn với input rất dài, leading zeros và overflow. Trong ứng dụng thực, parse bằng language-specific numeric parser có kiểm soát độ dài và range.

### Với secrets

Validator nên báo **tên key missing/invalid** thay vì in actual secret. Đặc biệt, tránh sử dụng `set -x` gần các bước xử lý credentials.

## 42. Chẩn đoán environment mà không lộ dữ liệu

Thay vì in `env | sort` trong job có secrets, hãy log thông tin **tối thiểu**:

~~~bash
if [[ -v APP_MODE ]]; then
  printf 'APP_MODE present\n'
else
  printf 'APP_MODE missing\n'
fi

if command -v python >/dev/null 2>&1; then
  printf 'Python command resolves\n'
else
  printf 'Python command missing\n'
fi
~~~

`[[ -v NAME ]]` là cú pháp Bash (có tính version-dependent), không portable `sh`; dùng các cách kiểm tra khác khi shell không phải Bash.

### Để kiểm tra child có nhận key không

~~~bash
export DEMO_SCOPE=child-check
bash -c '
  if [[ -v DEMO_SCOPE ]]; then
    printf "child received DEMO_SCOPE\n"
  else
    printf "child did not receive DEMO_SCOPE\n"
  fi
'
~~~

Đây là phép thử với **key dummy**. Không log biến secrets hay toàn bộ environment. Nếu cần xác định precedence, dùng dummy value riêng chứ không tiết lộ giá trị production.

### Không ghi raw PATH ở log công khai khi không cần

PATH có thể chứa thông tin cấu trúc workspace, username hoặc đường dẫn nội bộ. Tùy chính sách, chỉ ghi `command -v tool` và expected version hoặc kiểm tra membership mà không dump toàn bộ.

## 43. Tình huống A: step một export thành công, step hai thiếu biến

### Bằng chứng

- Cả hai steps thuộc cùng GitHub Actions job.
- Step A in `APP_MODE=test`.
- Step B nhận `<unset>`.
- Step A chỉ chạy `export APP_MODE=test`.

### Phân tích

Step A và B có **hai shell processes**. Export của A không cập nhật runner state. Đây là expected behavior nếu không dùng environment-file protocol hay job env.

### Sửa đúng

Nếu giá trị cố định: khai báo ở `job.env`/`step.env`. Nếu giá trị được tính trong A và B cần nhận:

~~~bash
export APP_MODE=test
printf 'APP_MODE=%s\n' "$APP_MODE" >> "$GITHUB_ENV"
~~~

Step A dùng `export` khi cần chạy child ngay; runner dùng `GITHUB_ENV` cho steps tiếp theo. Nếu cần job B ở runner khác, dùng **job outputs**, không `GITHUB_ENV`.

## 44. Tình huống B: child nhận sai biến dù shell thấy đúng

### Bằng chứng

Bash trong CI in:

~~~bash
printf '%s\n' "$APP_MODE"
~~~

và nhận `test`. Nhưng Python child nhận `None`.

### Những giả thuyết

- `APP_MODE` là shell variable chưa export.
- Python process được gọi với explicit environment map thiếu `APP_MODE`.
- Container launcher không truyền `APP_MODE` vào container.
- Module Python đọc config ở process khác hoặc đọc trước khi biến được đặt.
- Code unset/override biến trong child.
- CI đang dùng process/step khác với shell được quan sát.

### Trình tự chẩn đoán

1. Xác nhận exact shell, command và process.
2. Kiểm tra shell variable có thuộc tính export không, không in secret values.
3. Nếu có subprocess/container API, kiểm tra env mapping.
4. Dùng key dummy và child nhận key presence để test.
5. Xác định thứ tự initialize/config loader.
6. Sửa tại **đúng ranh giới truyền environment**, không mở quyền filesystem vô cớ.
## 45. Tình huống C: PATH đã được ghi nhưng tool vẫn báo command not found

### Bằng chứng

Một GitHub Actions step tải tool vào một thư mục được quản lý, sau đó ghi:

~~~bash
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
mytool --version
~~~

Lệnh `mytool` ngay trong **cùng step** báo không tìm thấy.

### Giải thích

`GITHUB_PATH` được runner áp dụng cho các steps kế tiếp, không tự sửa shell environment của step ghi file.

### Cách sửa

Nếu command phải chạy ngay trong step:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
mytool --version
printf '%s\n' "$HOME/.local/bin" >> "$GITHUB_PATH"
~~~

Nhưng trước đó cần xác minh executable thật tồn tại, architecture đúng, có quyền thực thi, directory được kiểm soát và không chứa binary không tin cậy.

Nếu command chỉ được dùng ở step sau, ghi vào `GITHUB_PATH` là đủ theo workflow semantics. Không chỉnh global runner PATH để chữa một job đã có giải pháp scoped.

## 46. Tình huống D: job B không thấy file hoặc biến của job A

### Bằng chứng

Job A tạo:

~~~bash
export PACKAGE_PATH=./build/app.zip
~~~

và thực sự ghi file `./build/app.zip`. Job B chạy trên runner khác, không thấy `PACKAGE_PATH` lẫn file.

### Hai thứ khác nhau đã mất

1. **Biến** `PACKAGE_PATH` là environment của shell thuộc job A.
2. **Tệp** `./build/app.zip` là filesystem state của workspace job A.

### Kênh truyền tương ứng

- Để chuyển tên file/version nhỏ: dùng step output rồi job output/`needs`.
- Để chuyển file artifact: upload ở job A và download ở job B, kèm integrity/provenance checks nếu quan trọng.
- Để chuyển credentials: dùng secret manager và scope/job access thích hợp, không serialize credentials vào artifact hay ordinary outputs.

### Ví dụ thiết kế

~~~text
Job A
  build archive
  upload artifact
  output artifact name/version
       |
       v
Job B (needs A)
  download artifact
  verify metadata/integrity
  deploy/inspect under scoped credential
~~~

Đừng dùng CI cache làm nguồn duy nhất cho một release artifact cần tính đúng đắn.

## 47. Tình huống E: workflow chạy trên laptop nhưng sai trên Windows runner

### Bằng chứng

Một Bash script dùng:

~~~bash
export TOOL_HOME=/opt/tool
PATH="$TOOL_HOME/bin:$PATH"
~~~

Nhưng bước PowerShell trên Windows sử dụng `$env:TOOL_HOME` và path separator/command lookup khác.

### Điều cần xác định

- Shell thật là `bash`, `pwsh` hay `cmd`?
- Process đang chạy trên Linux host, Windows host hay container?
- Variable key được đặt ở workflow/job/step hay trong Bash process khác?
- `PATH` dùng delimiter `:` hay `;`?
- User profile/virtual environment có được nạp không?
- Tool có đúng binary cho CPU/OS đang chạy không?
- Windows `PATHEXT`, PowerShell command precedence và file extension có ảnh hưởng không?

### Ví dụ cấu hình PowerShell riêng

~~~yaml
steps:
  - name: PowerShell process env
    shell: pwsh
    env:
      TOOL_HOME: 'C:\Tools\Example'
    run: |
      Write-Output "tool configured: $([bool]$env:TOOL_HOME)"
~~~

Không dùng Bash `export` trong PowerShell và không giả định script Bash được shell khác đọc theo cùng rules.

## 48. Workflow GitHub Actions mẫu: quan sát scope mà không dùng secrets

Ví dụ đầy đủ dưới đây dùng **dummy variables**, không checkout code và không cần cài thư viện ngoài:

~~~yaml
name: CI Environment Scope Demo

on:
  workflow_dispatch:

permissions:
  contents: read

env:
  WORKFLOW_LABEL: demo

jobs:
  inspect:
    runs-on: ubuntu-latest
    env:
      JOB_LABEL: integration

    steps:
      - name: A - Environment in current step and its child
        shell: bash
        run: |
          set -euo pipefail
          export STEP_ONLY=visible-to-child
          bash -c 'printf "child=%s\n" "$STEP_ONLY"'
          printf 'GENERATED_LABEL=demo-001\n' >> "$GITHUB_ENV"

      - name: B - Consume runner environment and produce output
        id: prepare
        shell: bash
        run: |
          set -euo pipefail
          printf 'workflow=%s job=%s\n' "$WORKFLOW_LABEL" "$JOB_LABEL"
          printf 'generated=%s\n' "$GENERATED_LABEL"
          printf 'step-only=%s\n' "${STEP_ONLY-<unset>}"
          printf 'label=demo-001\n' >> "$GITHUB_OUTPUT"

      - name: C - Consume step output and prove new scope
        shell: bash
        env:
          LABEL_FROM_OUTPUT: ${{ steps.prepare.outputs.label }}
        run: |
          set -euo pipefail
          printf 'output=%s\n' "$LABEL_FROM_OUTPUT"
          printf 'job=%s\n' "$JOB_LABEL"
~~~

### Kết quả cần hiểu

- `WORKFLOW_LABEL` và `JOB_LABEL` được runner inject vào các steps phù hợp.
- Step A export `STEP_ONLY` cho Bash child của **A**.
- Step B **không nhận** `STEP_ONLY` từ shell A nếu không có nguồn khác cung cấp.
- Step A ghi `GENERATED_LABEL` vào `GITHUB_ENV`; runner cung cấp biến đó cho B/C.
- Step B ghi output `label` vào `GITHUB_OUTPUT`.
- Step C map `steps.prepare.outputs.label` thành env variable `LABEL_FROM_OUTPUT`.
- Cả workflow không cần tạo secret hoặc in danh sách environment.

### Giới hạn của ví dụ

Workflow phải được đặt trong đường dẫn workflows hợp lệ của repository và chạy với quyền/event cho phép. Đây là **mã ví dụ** để nghiên cứu, không phải yêu cầu sửa repository đã có hoặc chạy deployment thật.

Không thêm các secret values vào demo chỉ để quan sát. GitHub Actions syntax/availability có thể thay đổi; kiểm tra quy định workflow settings của repository khi áp dụng.

## 49. Bảng chẩn đoán tổng hợp: môi trường ở đâu, lỗi thuộc lớp nào?

| Triệu chứng | Giả thuyết ưu tiên | Kiểm tra |
| --- | --- | --- |
| Export ở step A, step B mất biến | Shell processes tách biệt | Job/step config, provider env-file command |
| Shell thấy biến, Python child không | Chưa export hoặc custom env map | Export attribute, `subprocess.run(env=...)` |
| Python child sửa biến, Bash không đổi | Không truyền ngược environment | Parent–child process boundary |
| `GITHUB_ENV` ghi xong nhưng cùng step chưa thấy | Runner xử lý sau step | Export nếu cần dùng ngay |
| `GITHUB_PATH` ghi xong mà tool vẫn not found trong step | PATH chưa đổi trong shell hiện tại | `export PATH=...` trong cùng step |
| Job B thiếu value từ A | `GITHUB_ENV` không xuyên jobs | Job outputs/needs |
| Job B thiếu build artifact | Workspace tách theo job | Upload/download artifact |
| CI expression có giá trị nhưng process không thấy | Chưa map expression thành env | `env:`/runner config |
| PowerShell không thấy `$NAME` | Dùng sai cú pháp | `$env:NAME` |
| CMD không thấy biến sau Bash export | Khác process/shell | Scope và syntax mỗi interpreter |
| GitLab `script` vẫn thấy export từ dòng trước | Runner ghép commands trong một shell | Phân biệt GitLab với GitHub steps |
| GitLab `after_script` mất cwd/biến | Separate shell context | File/artifact/explicit config |
| Azure task kế tiếp thấy biến, task hiện tại không | `task.setvariable` qua agent | Set current shell env riêng |
| Jenkins `sh` sau mất biến từ `sh` trước | Shell steps khác nhau | `withEnv`/Pipeline scope |
| CircleCI `BASH_ENV` không có tác dụng | Shell/executor/hook khác | Runner config, Bash loading |
| Tool chạy local nhưng không chạy CI | PATH/image/version khác | Exact tool/runner shell/version |
| Relative file path sai | Working directory khác | `pwd`, absolute path, checkout state |
| Container service không thấy env của job | Process/container boundary | Service environment config |
| Docker build không thấy host env | Build/run boundary | Build args/secrets/config |
| `APP_PORT` là string sai kiểu | Chưa validate value | Schema parse/range checks |
| Biến đã ghi nhưng app dùng giá trị cũ | Load/merge precedence hoặc snapshot | App initialization/override |
| Step in toàn bộ env lộ secrets | Debug output quá rộng | Log tối thiểu, redaction, access scope |
| PR title phá script | Expression nhúng thẳng vào source | Map qua env, quote và validate |
| Pipeline status xanh dù build fail | Last-stage pipeline status | `pipefail`/stage exit code |
| Child process không tìm được executable | Custom env map bỏ PATH | Copy/allowlist env, check executable |
| Biến chỉ có trong User profile | Non-interactive shell không load profile | Runner config và explicit env |
| Secret không có ở fork PR | Provider trust/secret policies | Event, token permissions, approvals |

Bảng này dùng để **đặt giả thuyết**, không thay việc đọc error record, stdout/stderr, process exit code và tài liệu runner/provider. Cùng một biểu hiện có thể đến từ nhiều lớp khác nhau.
## 50. Bài tập thực hành có đáp án

Các bài tập sau dùng **giá trị giả lập**, không cần tạo secret thật, không sửa cấu hình runner hoặc quyền hệ thống. Các ví dụ YAML thuộc CI provider được nêu; Bash, PowerShell và CMD có cú pháp khác nhau. Khi chưa cài một tool như Python/Node, học viên có thể phân tích đường đi của biến thay vì thực thi tool.
### Bài 1 — Runner, job, step và process

**Câu hỏi:** Các khái niệm “job”, “step” và “process” có phải đồng nghĩa không?

**Đáp án:** Không. Job là đơn vị lịch chạy của CI; step là thao tác trong job; process là OS execution instance. Một step thường có shell process và có thể tạo nhiều child processes.

### Bài 2 — Export ở step đầu

**Tình huống:** Step A trong GitHub Actions chạy `export APP_MODE=test`. Step B cùng job có tự thấy giá trị ấy không?

**Đáp án:** Không nhất thiết; thông thường không, vì hai `run:` steps có shells riêng. Muốn truyền, khai báo job/step env hoặc dùng `GITHUB_ENV`.

### Bài 3 — Export trong cùng step

**Yêu cầu:** Đặt `APP_MODE=test` trong Bash để Python child sinh sau đó nhận.

**Đáp án:**

~~~bash
export APP_MODE=test
python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Giả định `python` tồn tại trên PATH. Python nhận exported env của Bash parent.

### Bài 4 — Shell variable không export

**Tình huống:** `APP_MODE=test` được gán trong shell và Bash in đúng, nhưng Python child thấy unset.

**Đáp án:** Nếu biến chưa có thuộc tính export, child không được cung cấp qua environment. Dùng `export APP_MODE` hoặc scoped assignment.

### Bài 5 — Scoped assignment

**Yêu cầu:** Chạy một command trong Bash với biến demo chỉ cho lần gọi đó.

**Đáp án:**

~~~bash
APP_MODE=test python -c 'import os; print(os.getenv("APP_MODE"))'
~~~

Không có nghĩa là environment của runner hoặc step sau đã được sửa.

### Bài 6 — Child không sửa parent

**Câu hỏi:** Python child đặt `os.environ["APP_MODE"]="new"` có làm Bash parent thay đổi không?

**Đáp án:** Không. Child chỉ sửa environment của chính mình và có thể truyền nó cho grandchildren; không cập nhật ngược Bash parent.

### Bài 7 — Cấp workflow và step

**Tình huống:** GitHub Actions workflow env đặt `APP_MODE=workflow`; job env đặt `job`, step A env đặt `step`. A thường thấy gì?

**Đáp án:** `step` theo precedence cấp step. Step B không override thường thấy `job`.

### Bài 8 — GitHub expression khác shell

**Câu hỏi:** `${{ github.ref_name }}` và `$BRANCH` được phân tích bởi cùng hệ thống không?

**Đáp án:** Không. Biểu thức trước do GitHub Actions expression engine xử lý; `$BRANCH` do Bash shell mở rộng nếu value đã được truyền vào environment.

### Bài 9 — GITHUB_ENV cho step sau

**Yêu cầu:** Từ một GitHub Actions Bash step, đặt `BUILD_LABEL=demo-001` cho steps tiếp theo trong job.

**Đáp án:**

~~~bash
printf 'BUILD_LABEL=demo-001\n' >> "$GITHUB_ENV"
~~~

Không tự làm biến xuất hiện trong environment của **step producer** ngay lúc ghi.

### Bài 10 — Dùng được cả hiện tại và bước sau

**Yêu cầu:** Đặt biến cho shell/child hiện tại và cả steps sau.

**Đáp án:**

~~~bash
export BUILD_LABEL=demo-001
printf 'BUILD_LABEL=%s\n' "$BUILD_LABEL" >> "$GITHUB_ENV"
~~~

`export` và environment-file command có scope khác nhau.

### Bài 11 — GITHUB_OUTPUT

**Câu hỏi:** Ghi `version=1.2.3` vào `GITHUB_OUTPUT` có tạo biến shell `version` ngay không?

**Đáp án:** Không. Nó tạo step output được runner nhận và tham chiếu qua `steps.<id>.outputs.version`, sau đó có thể map thành `env:`.

### Bài 12 — Truyền xuyên jobs

**Tình huống:** Job A cần đưa chuỗi build label sang job B.

**Đáp án:** Xuất step output, map thành job output, khai báo `needs` ở B và map `needs.A.outputs...` thành env của step consumer; không dùng `GITHUB_ENV` của job A.
### Bài 13 — GITHUB_PATH

**Tình huống:** Step ghi `/home/runner/.local/bin` vào `GITHUB_PATH`, ngay sau đó chạy `mytool` nhưng báo không tìm thấy.

**Đáp án:** `GITHUB_PATH` được runner xử lý cho bước sau. Trong bước hiện tại, cần cập nhật `PATH` của shell và xác minh executable:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

### Bài 14 — Không nhầm PATH và cwd

**Câu hỏi:** `./scripts/test.sh` bị not found dù tool `test.sh` có ở repository. Có chắc PATH thiếu không?

**Đáp án:** Không. Tên command có path `./` được giải theo **working directory**, không phải tìm tên trần trong PATH. Kiểm tra cwd và file location.

### Bài 15 — Python custom child environment

**Yêu cầu:** Giữ environment hiện hành, chỉ override `APP_MODE` cho Python child.

**Đáp án:**

~~~python
import os
child_env = os.environ.copy()
child_env["APP_MODE"] = "integration"
~~~

Sau đó truyền `env=child_env` cho `subprocess.run`. Map này không sửa `os.environ` của parent.

### Bài 16 — Mất PATH vì env map

**Tình huống:** `subprocess.run(["tool"], env={"APP_MODE":"test"})` báo executable not found.

**Đáp án:** Custom env map có thể bỏ `PATH` cùng nhiều biến khác. Dùng absolute executable path hoặc thiết kế merge/allowlist môi trường phù hợp, không mặc định lỗi ở `APP_MODE`.

### Bài 17 — Node spawn env

**Yêu cầu:** Truyền environment đã copy từ Node parent và override một key.

**Đáp án:**

~~~javascript
const childEnv = { ...process.env, APP_MODE: "test" };
~~~

Truyền `env: childEnv` vào `spawn`/`execFile`; không nhúng untrusted input vào shell command strings.

### Bài 18 — PowerShell syntax

**Yêu cầu:** Trong PowerShell step, đọc `APP_MODE` được runner inject.

**Đáp án:**

~~~powershell
Write-Output $env:APP_MODE
~~~

`$APP_MODE` là PowerShell variable, không tự tương đương environment variable.

### Bài 19 — CMD syntax

**Yêu cầu:** Trong CMD step, in `APP_MODE`.

**Đáp án:**

~~~bat
echo %APP_MODE%
~~~

Cẩn thận percent expansion trong `(...)` blocks.

### Bài 20 — Windows runner và Bash step

**Câu hỏi:** Job có `runs-on: windows-latest` nhưng `shell: bash`. Dùng `$env:APP_MODE` trong script có đúng không?

**Đáp án:** Không. `$env:...` là PowerShell syntax; Bash đọc `$APP_MODE` hoặc `${APP_MODE}`. OS và shell là hai lựa chọn riêng.

### Bài 21 — GitLab script

**Tình huống:** Hai dòng liên tiếp trong `script:` của cùng GitLab job, dòng đầu export biến, dòng sau đọc biến. Có thể thấy không?

**Đáp án:** Có thể, vì `before_script`/`script` được runner thường ghép chạy trong một shell script. Đây không phải mô hình mỗi `run:` step tách shell của GitHub Actions.

### Bài 22 — GitLab after_script

**Câu hỏi:** Có nên giả định `after_script` giữ nguyên biến shell-local và cwd từ `script` không?

**Đáp án:** Không. `after_script` thường chạy trong shell context riêng; dùng file/artifact hoặc configuration interface phù hợp.

### Bài 23 — Azure task.setvariable

**Tình huống:** Một Azure Bash task in `##vso[task.setvariable variable=APP_MODE]test`. Biến có tự thay trong current Bash shell không?

**Đáp án:** Không. Logging command để agent xử lý cho tasks sau theo scope; current shell cần `export` riêng nếu muốn dùng ngay.

### Bài 24 — Jenkins withEnv

**Yêu cầu:** Chọn API Jenkins Pipeline cung cấp env có scope cho các steps bên trong một block.

**Đáp án:** `withEnv(['APP_MODE=test']) { ... }`. Nó khác `export` trong một lần gọi `sh`. Không lấy workflow syntax của provider khác thay thế.
### Bài 25 — CircleCI BASH_ENV

**Câu hỏi:** Ghi dòng `export APP_MODE=test` vào `$BASH_ENV` có portable sang GitHub Actions hay PowerShell không?

**Đáp án:** Không. Đó là một cơ chế của CircleCI/Bash executor phù hợp, nơi shell có thể source file theo hook; GitHub Actions dùng runner environment files với grammar khác.

### Bài 26 — Service container

**Tình huống:** Job shell export `DATABASE_PASSWORD=demo` rồi database service container vẫn không thấy.

**Đáp án:** Service container là process/container khác, không tự kế thừa mọi shell changes của job. Cấu hình environment của service trực tiếp theo CI/container orchestration; chỉ sử dụng dummy value trong lab.

### Bài 27 — Docker build vs runtime

**Câu hỏi:** Host runner có `APP_MODE=test`. Image build và container chạy có tự nhận biến đó không?

**Đáp án:** Không mặc định. Build arguments/secrets và container runtime environment được truyền theo cơ chế riêng; host export không tự biến thành `Dockerfile ENV`.

### Bài 28 — Artifact vs output

**Tình huống:** Job A đặt `PACKAGE_PATH=build/a.zip` và job B đọc được tên `build/a.zip` qua output, nhưng file không có.

**Đáp án:** Output chỉ chuyển **metadata/path string**; phải upload/download artifact hoặc dùng storage phù hợp để chuyển bytes của file.

### Bài 29 — Cache có thay artifact được không?

**Câu hỏi:** Có nên dựa vào CI cache như nguồn duy nhất cho release artifact?

**Đáp án:** Không. Cache có thể bị eviction/invalidation và không đảm bảo semantics phân phối artifact; dùng artifact/release storage cùng integrity/provenance validation.

### Bài 30 — PR title untrusted

**Yêu cầu:** Trong GitHub Actions, tránh chèn raw PR title trực tiếp vào Bash source.

**Đáp án:**

~~~yaml
env:
  PR_TITLE: ${{ github.event.pull_request.title }}
run: |
  printf 'title length: %s\n' "${#PR_TITLE}"
~~~

Dữ liệu được nhận qua environment, chỉ đọc bằng shell variable đã quote; nếu dùng làm path/command tiếp vẫn phải validate theo context.

### Bài 31 — Secret log

**Câu hỏi:** Vì sao không debug bằng `env | sort` trong job có credentials?

**Đáp án:** Có thể in secrets cùng thông tin nội bộ ra logs, artifacts hoặc hỗ trợ. CI masking không hoàn hảo; kiểm tra **presence/status** trên dummy key, không dump nguyên environment.

### Bài 32 — Fork PR secrets

**Tình huống:** Một pull request từ fork không có secret đã cấu hình ở repository. Có nên đổi event sang quyền cao hơn để có secret mà vẫn chạy untrusted code?

**Đáp án:** Không. Secrets/token có trust/permission policies; cần thiết kế workflow tách untrusted validation và privileged operations, tránh cấp credentials cho untrusted PR code.

### Bài 33 — Bash pipeline exit code

**Câu hỏi:** `build-tool | tee build.log` có thể trả status 0 dù build-tool lỗi không?

**Đáp án:** Có. Nếu shell lấy status từ lệnh cuối `tee`, lỗi build-tool có thể bị che. Trong Bash dùng `pipefail` hoặc capture `PIPESTATUS` ngay sau pipeline.

### Bài 34 — Exit code bị ghi đè

**Tình huống:** Sau `mytool` chạy lỗi, script chạy `echo "done"` rồi in `$?` ra 0.

**Đáp án:** `$?` là status command gần nhất. Phải capture ngay sau `mytool` hoặc dùng `if mytool; then ... else ... fi` theo error policy của shell.

### Bài 35 — Environment Boolean

**Tình huống:** `FEATURE_ENABLED=false` được CI inject, Node `Boolean(process.env.FEATURE_ENABLED)` cho `true`.

**Đáp án:** Environment là string, `"false"` không rỗng. Dùng parser typed chấp nhận `true`/`false` và reject những giá trị khác.

### Bài 36 — Chẩn đoán tối thiểu

**Yêu cầu:** Nêu sáu câu hỏi trước khi kết luận “step CI không nhận biến”.

**Đáp án:** Cần biết **provider và runner/executor**, **job/step/shell**, **source/scope của key**, **process đang đọc**, **cơ chế truyền qua step/job/container boundaries**, **thời điểm khởi tạo/override**, cùng **error/exit status**. Dùng dummy values, tránh log raw secrets.
## 51. Checklist kiểm soát environment của CI step và child process

- [ ] Tôi biết runner/agent, job, step, shell process và child process là các đối tượng khác nhau.
- [ ] Tôi xác định CI provider, runner/executor và shell thật của step.
- [ ] Tôi hiểu mỗi `run:` step GitHub Actions thường là shell process riêng.
- [ ] Tôi không suy mọi dòng YAML của GitLab `script:` là shell độc lập.
- [ ] Tôi biết parent truyền environment cho child khi process được tạo.
- [ ] Tôi không kỳ vọng child thay environment của parent đã tồn tại.
- [ ] Tôi phân biệt shell-local variable và exported environment variable.
- [ ] Tôi kiểm tra variable có export trước lúc tạo child chưa.
- [ ] Tôi biết `NAME=value command` có scope khác `export NAME=value`.
- [ ] Tôi phân biệt workflow/job/step-level `env:` với lệnh shell `export`.
- [ ] Tôi không coi GitHub CI contexts tự đồng nghĩa process environment variables.
- [ ] Tôi hiểu GitHub expression `${{ ... }}` khác Bash `$VAR`.
- [ ] Tôi dùng `env:` map dữ liệu untrusted thành shell data thay vì chèn vào source code.
- [ ] Tôi quote shell variable khi truyền nó làm argument và validate theo context.
- [ ] Tôi không `eval` hoặc `Invoke-Expression` dữ liệu đến từ PR/title/branch.
- [ ] Tôi biết `GITHUB_ENV` cho runner thiết lập biến ở steps **tiếp theo**.
- [ ] Tôi không mong `GITHUB_ENV` sửa current shell ngay lập tức.
- [ ] Tôi dùng `export` riêng khi cùng step cũng cần biến để gọi child.
- [ ] Tôi tuân thủ reserved variable restrictions của GitHub Actions.
- [ ] Tôi kiểm soát encoding UTF-8 khi ghi runner environment files.
- [ ] Tôi tránh newline injection vào file-command protocols và multiline delimiters.
- [ ] Tôi biết `GITHUB_OUTPUT` cung cấp step output, không tự tạo shell variable.
- [ ] Tôi dùng job output và `needs` khi truyền metadata qua GitHub jobs.
- [ ] Tôi dùng artifacts/storage khi cần chuyển file bytes giữa jobs.
- [ ] Tôi không dùng CI cache làm nguồn duy nhất cho release artifact.
- [ ] Tôi hiểu `GITHUB_PATH` có tác động đến steps sau, không tự PATH của current shell.
- [ ] Tôi kiểm tra executable path/permissions trước khi thay PATH.
- [ ] Tôi không thêm untrusted hoặc world-writable directories vào đầu PATH.
- [ ] Tôi biết `working-directory` quyết định giải relative paths trong step.
- [ ] Tôi phân biệt workspace continuity với shell memory continuity.
- [ ] Tôi không lấy giả định “cùng job cùng filesystem” áp lên mọi executor.
- [ ] Tôi hiểu Python `subprocess.run(env=...)` có thể thay thế toàn bộ environment.
- [ ] Tôi biết cách copy/override environment map khi tạo child.
- [ ] Tôi tránh `shell=True` và command string concatenation với input không tin cậy.
- [ ] Tôi phân biệt Node.js `process.env` với `spawn` child `env`.
- [ ] Tôi dùng `$env:NAME` trong PowerShell, `%NAME%` trong CMD và `$NAME` trong Bash.
- [ ] Tôi chú ý PowerShell version khi dùng `Start-Process -Environment`.
- [ ] Tôi biết CMD `SETLOCAL`/`ENDLOCAL` và parse-time expansion trong blocks.
- [ ] Tôi hiểu Windows và Linux khác PATH delimiters và env name casing.
- [ ] Tôi phân biệt runner host, job container và service container environments.
- [ ] Tôi không cho rằng host `export` tự truyền biến vào mọi container.
- [ ] Tôi phân biệt Docker build args/secrets với container runtime environment.
- [ ] Tôi biết GitLab dotenv report artifact dùng grammar/scope riêng.
- [ ] Tôi phân biệt Azure `task.setvariable` và current shell variable.
- [ ] Tôi dùng Jenkins `environment`/`withEnv` theo đúng Pipeline scope.
- [ ] Tôi không coi CircleCI `$BASH_ENV` như portable dotenv grammar.
- [ ] Tôi không phụ thuộc user interactive profile của developer cho CI.
- [ ] Tôi kiểm soát runner/toolchain version và không dựa ngẫu nhiên vào `latest`.
- [ ] Tôi phân biệt `.env` file, CI environment, step output và application config object.
- [ ] Tôi validate env values như strings trước khi parse Boolean/number.
- [ ] Tôi kiểm soát precedence và không để local dotenv override CI credentials bất ngờ.
- [ ] Tôi chỉ cấp secrets cho đúng job/step/process cần dùng.
- [ ] Tôi không in toàn bộ `env`/`printenv`/`process.env`/`os.environ` vào logs.
- [ ] Tôi không dựa vào secret masking như hàng rào bảo mật duy nhất.
- [ ] Tôi phân biệt pull request từ fork và workflow có quyền cao.
- [ ] Tôi không chạy untrusted PR code với secrets từ privileged context.
- [ ] Tôi kiểm tra exit status của từng bước quan trọng, kể cả pipeline stages.
- [ ] Tôi dùng `pipefail`/`PIPESTATUS` theo Bash semantics khi cần.
- [ ] Tôi capture exit code trước khi một lệnh debug khác ghi đè.
- [ ] Tôi ghi lại nguyên nhân thật ở đúng boundary thay vì sửa quyền/PATH tùy tiện.
- [ ] Tôi có thử nghiệm dummy key minh họa parent → child → next step → next job.
- [ ] Tôi có thể giải thích biến đến từ đâu, được truyền cho ai và khi nào.

## 52. Ghi nhớ

**Environment gắn với process, còn CI có các tầng điều phối riêng.** Runner xây environment cho một step khi khởi tạo process của step đó. Shell có thể export biến cho những child processes nó khởi chạy, nhưng **không thể tự cập nhật ngược runner**. Do vậy một biến vừa export trong Bash step thường không có ở GitHub Actions step kế tiếp. File workspace có thể còn; `cd`, aliases, shell-local variables và process memory thì không tự truyền qua.

**Đúng kênh truyền tùy ranh giới.** Trong GitHub Actions, `env:` khai báo biến theo scope; `GITHUB_ENV` tạo biến cho steps tiếp theo cùng job; `GITHUB_PATH` thay PATH cho steps sau; `GITHUB_OUTPUT` tạo step outputs; job outputs cùng `needs` cho metadata xuyên jobs; artifacts cho file bytes. GitLab dotenv artifacts, Azure `task.setvariable`, Jenkins `withEnv` hay CircleCI `BASH_ENV` có cú pháp và giới hạn riêng. **Không copy một cơ chế từ CI provider này sang provider khác** mà không xem mô hình shell/executor.

**Tạo child process là ranh giới mới.** Python `subprocess` và Node.js `spawn` có thể copy environment hoặc truyền một map tùy chỉnh; nếu map thay thế thiếu `PATH`, chương trình con có thể không tìm executable. PowerShell dùng `$env:NAME`, CMD dùng `%NAME%` và Bash dùng `$NAME`. Host runner, container build, job container và service container còn là những môi trường độc lập khác; một biến trong host shell không tự nằm ở mọi container process.

**Bảo mật và tính đúng đắn phải đi cùng nhau.** Secrets trong CI environment vẫn có thể bị child/third-party actions, logs và artifacts quan sát. Không in raw environment để debug, không nhúng untrusted PR data trực tiếp vào shell source, không chạy privileged workflow trên code không tin cậy. Với lỗi trong pipeline, phải kiểm tra status đúng command/stage và dùng `pipefail` hoặc cơ chế tương ứng khi thích hợp. Environment strings cần **validate type/range**, không mặc định `"false"` là Boolean false.

Một pipeline đáng tin có thể trả lời rõ: **biến bắt nguồn từ đâu; runner nào và step nào nhận nó; shell nào đọc nó; child process nào kế thừa; giá trị có bị override ở giữa; và nếu truyền sang step/job khác thì dùng hợp đồng nào?** Chỉ khi đường đi đó được xác định, automation mới có thể tái hiện, dễ chẩn đoán và an toàn với dữ liệu/credentials.
