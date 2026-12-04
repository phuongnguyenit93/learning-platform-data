# Chạy script với môi trường và thư mục làm việc xác định

## 1. Vì sao một script chạy đúng ở máy phát triển nhưng sai trong CI?

Một script tự động hóa có thể chạy thành công khi bạn mở terminal ở thư mục dự án, nhưng thất bại khi được gọi bởi cron, CI, Docker, PowerShell, Task Scheduler hay một service manager. Đôi khi script không thay đổi; **môi trường khởi chạy** đã thay đổi.

Xét một script shell:

```sh
#!/bin/sh
set -eu

printf 'Mode: %s\n' "$APP_MODE"
cat ./input.txt > ./output.txt
```

Script phụ thuộc ít nhất vào ba điều kiện bên ngoài:

1. **Environment**: `APP_MODE` đã được cung cấp chưa? `PATH` có tìm được `cat` không?
2. **Thư mục làm việc hiện tại (*current working directory — CWD*)**: `./input.txt` được tìm ở đâu? `./output.txt` sẽ được ghi vào thư mục nào?
3. **Interpreter và cơ chế khởi chạy**: script chạy bằng `sh`, Bash, PowerShell hay CMD? Có chế độ startup, profile hoặc shell option nào ảnh hưởng không?

Chạy thử từ terminal “đang hoạt động tốt” không tự chứng minh script đã được kiểm thử. Nếu terminal tình cờ có `APP_MODE=test`, PATH tùy chỉnh, file `input.txt` hoặc profile thiết lập biến, thử nghiệm có thể **pass vì trạng thái có sẵn**, chứ không phải vì script thực sự độc lập với môi trường.

Bài học thuộc chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới hiểu shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và PATH, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Trong bài này, ta xây dựng **phép kiểm thử có điều kiện khởi chạy xác định**, tập trung vào **environment, CWD, interpreter và cách thu thập kết quả**.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa **CWD**, thư mục chứa script, thư mục chứa executable và thư mục cấu hình của user.
- Gọi script trong **thư mục làm việc đã chỉ định** mà không vô tình thay đổi trạng thái terminal dùng để chạy test.
- Xây dựng một **tập biến môi trường tường minh** thay vì kế thừa toàn bộ môi trường một cách không kiểm soát.
- Phân biệt biến shell cục bộ, biến đã `export` và environment của process con.
- Chọn `PATH`, `HOME`, `TMPDIR`, `LC_ALL`, `TZ` và các biến khác theo **hợp đồng test**.
- Dùng POSIX shell/Bash, PowerShell, CMD, Python hoặc Node.js để chạy process với CWD và environment rõ ràng.
- Hiểu `cwd`/`env` trong API process, `working-directory` và `env` trong CI, cùng `WORKDIR`/`--workdir` trong container.
- Thiết kế test case thiếu biến, đường dẫn có khoảng trắng, cwd không đúng, PATH thiếu tool, environment chứa cấu hình bất ngờ.
- Thu đúng stdout, stderr, mã thoát và file output; không nhầm “lệnh probe không chạy” với “script được kiểm thử thất bại”.
- Viết test cô lập, có cleanup và không làm thay đổi file/dữ liệu của người dùng.

### 1.2. Nguyên tắc quan trọng nhất

**Một test tốt kiểm soát đầu vào và bối cảnh thực thi rồi đo kết quả, chứ không dựa vào trạng thái ngẫu nhiên của terminal.**

Với mỗi test case, hãy biết:

```text
Executable/interpreter : đã chọn và xác minh
Script path            : đã xác định
Arguments             : đã xác định
Working directory     : đã tạo/đặt rõ
Environment           : tập biến cụ thể, không in secrets
Input files           : fixtures có nội dung được kiểm soát
Expected stdout/stderr: chính sách so khớp rõ
Expected exit status  : mã đã định nghĩa
Expected side effects : file nào được tạo/thay đổi
Cleanup               : chỉ tài nguyên do test sở hữu
```

Không có một lựa chọn CWD hoặc environment “đúng mặc định” cho mọi script. Mục tiêu là **định nghĩa và kiểm soát chúng phù hợp với contract của script**.

## 2. Mô hình một process được kiểm thử

Có thể hình dung một process được khởi chạy qua bộ thông số:

```text
ProcessInvocation = {
    executable,
    argv,
    cwd,
    environment,
    stdin,
    stdout,
    stderr,
    user_or_security_context,
    limits_and_deadline
}
```

Trong bài này, trọng tâm là **cwd** và **environment**. Các thông số còn lại vẫn ảnh hưởng đến tính tái lập và an toàn.

```mermaid
flowchart TD
    A["Test runner"] --> B["Tạo sandbox/fixture riêng"]
    B --> C["Chọn executable và arguments"]
    C --> D["Gán CWD cho child"]
    D --> E["Cấu hình environment của child"]
    E --> F["Khởi chạy child process"]
    F --> G["Thu stdout, stderr và exit code"]
    G --> H["Kiểm tra file/kết quả trong sandbox"]
    H --> I["Báo PASS/FAIL, cleanup tài nguyên test"]
```

### 2.1. CWD là một thuộc tính của process

Nếu một process có CWD là `/tmp/case-01`, đường dẫn tương đối `./input.txt` thường được giải quyết dựa trên thư mục đó. Nếu CWD là `/home/developer/project`, **cùng một chuỗi đường dẫn** chỉ tới file khác.

CWD **không tự đồng nghĩa** với:

- Thư mục đặt file shell script.
- Thư mục chứa `python`, `bash` hoặc `pwsh`.
- Thư mục người dùng (`HOME` hay `USERPROFILE`).
- Thư mục root của Git repository.
- Thư mục chứa Dockerfile hay một volume mount.

Script muốn đọc file ở “bên cạnh script” phải xác định **script directory** một cách có chủ đích; script muốn đọc file từ workspace của người gọi phải được kiểm thử trên CWD.

### 2.2. Environment là dữ liệu được cấp cho process

Một process thường nhận tập environment từ launcher/parent; nhiều API cho phép **thay hoặc điều chỉnh toàn bộ map** ấy trước khi spawn. Lời gọi có environment xác định có thể tránh tác động của biến bất ngờ như `PYTHONPATH`, `NODE_OPTIONS`, `CDPATH` hoặc proxy settings.

Tuy nhiên, **một environment tối thiểu không tự tạo sandbox bảo mật**. Process vẫn có thể đọc file hệ thống, dùng network, nhận clock thực, nhìn thấy user/permissions và phụ thuộc executable/libraries của OS.

### 2.3. Thông số process khác với script source

Hai lời gọi:

```sh
/bin/sh /opt/project/job.sh
```

và:

```sh
cd /opt/project && /bin/sh ./job.sh
```

có thể cùng gọi nội dung script nhưng **CWD của child không giống nhau** nếu lời gọi đầu được thực hiện từ thư mục khác. Thậm chí script có `#!/bin/sh` cũng không buộc CWD tự nhảy sang thư mục của script.

### 2.4. Parent và child không nên dùng chung trạng thái kiểm thử không cần thiết

Một test thay CWD của shell tương tác rồi quên quay lại có thể ảnh hưởng các lệnh tiếp theo. Một test gán biến export trực tiếp trong terminal có thể khiến test sau pass sai.

Tốt hơn là tạo **process con** với environment và CWD riêng. Sau khi child kết thúc, trạng thái terminal không bị thay đổi bởi `cd` hoặc `export` bên trong child.

### 2.5. Mức độ cô lập khác nhau

| Mức | Ví dụ | Kiểm soát | Giới hạn |
| --- | --- | --- | --- |
| Thay CWD trước khi chạy | `cd workdir && ./script` | Đường dẫn tương đối | Vẫn kế thừa env |
| CWD + biến riêng theo process | `env NAME=value sh script` | Một số biến | Biến khác vẫn kế thừa |
| CWD + environment gần như mới | `env -i ... sh script` | Map environment được chọn | Không đồng nghĩa cô lập OS |
| API spawn với `cwd` và `env` | Python/Node/.NET | Định nghĩa invocation cụ thể | Còn phụ thuộc platform/clock/filesystem |
| Container test | Docker/CI image pin | Image/process filesystem phần nào | Host kernel, mounts, network/runtime vẫn ảnh hưởng |
| VM/sandbox chuyên dụng | Runner cách ly | Kiểm soát OS/privilege mạnh hơn | Tốn chi phí; vẫn cần fixture/clock/output contract |

**Tính tái lập (reproducibility) là mục tiêu của bài**, còn bảo mật/cô lập tuyệt đối là yêu cầu riêng cần thiết kế theo threat model.

## 3. Viết hợp đồng test trước khi viết harness

Một test case nên mô tả rõ **được cấp gì** và **phải tạo ra gì**.

### 3.1. Ví dụ hợp đồng cho script nhỏ

Giả sử ta sẽ kiểm thử một script có chức năng:

- Đọc file `input.txt` ở **CWD**.
- Chỉ chạy khi environment `APP_MODE=test`.
- Ghi file `result.txt` trong **CWD**.
- Trả mã `0` khi thành công, `2` nếu mode sai/thiếu, `3` nếu input không có hoặc không đọc được.

Đây là các giá trị **do bài học tự định nghĩa** để làm thí nghiệm; không phải mã lỗi tiêu chuẩn của mọi shell.

| Trường | Case thành công |
| --- | --- |
| Interpreter | `/bin/sh` có sẵn |
| CWD | Thư mục test riêng, có quyền ghi |
| Environment | `APP_MODE=test`; `PATH` được xác định |
| Input fixture | `input.txt` chứa text demo |
| Kết quả | `result.txt` có nội dung đúng |
| Exit status | `0` |
| Không được thay đổi | File ngoài thư mục test |

### 3.2. Viết cả case âm tính

Một test chỉ có “happy path” dễ bỏ sót phụ thuộc ẩn:

| Case | CWD | APP_MODE | input.txt | Kỳ vọng |
| --- | --- | --- | --- | --- |
| T1 | Case riêng A | `test` | Có | Thành công, tạo result |
| T2 | Case riêng B | Unset | Có | Exit 2, không tạo result |
| T3 | Case riêng C | `prod` | Có | Exit 2, không tạo result |
| T4 | Case riêng D | `test` | Không có | Exit 3, không tạo result |
| T5 | Case riêng E | `test` | Có, tên thư mục chứa dấu cách | Thành công |
| T6 | Case riêng F | `test` | Có | Kết quả không xuất khỏi CWD |

**Mỗi case dùng workspace riêng.** Nếu chạy test T2 sau T1 trong cùng thư mục, file `result.txt` còn từ case T1 có thể gây **false positive**.

### 3.3. Test fixture phải là dữ liệu có thể tái tạo

Fixture là dữ liệu đầu vào được test tự tạo hoặc được kiểm soát phiên bản rõ, chẳng hạn:

```text
case-success/
  input.txt     <- "sample-42\n"
  result.txt    <- chưa tồn tại trước khi chạy
```

Không dùng một file `input.txt` tình cờ tồn tại trong thư mục cá nhân. Test không nên đọc secret thật hoặc file production chỉ để xác nhận script “vẫn hoạt động”.

### 3.4. Tiêu chuẩn pass phải được kiểm tra

Một harness nên kiểm tra **cả**:

- **Exit status** của child process.
- **Nội dung file đầu ra** đúng format/giá trị kỳ vọng.
- **Đầu ra không mong muốn** trên stdout/stderr nếu đây là một phần của contract.
- **Side effects ngoài ý muốn** (ví dụ file output xuất hiện trong thư mục khác).

Đừng coi “không có message lỗi” là PASS. Một script có thể exit 0 nhưng ghi output sai thư mục hoặc file cũ làm test tưởng thành công.

## 4. Thư mục làm việc: đường dẫn tương đối có nghĩa gì?

### 4.1. Cùng script, hai CWD, hai kết quả

Giả sử script nằm ở `/opt/project/scripts/job.sh`. Bạn đang ở `/tmp/case-one`:

```sh
/bin/sh /opt/project/scripts/job.sh
```

Trong script, đường dẫn `./input.txt` được tìm ở **`/tmp/case-one`**, không tự động ở `/opt/project/scripts`.

Nếu muốn chạy với CWD là `/opt/project`:

```sh
(
    cd /opt/project || exit 1
    /bin/sh ./scripts/job.sh
)
```

Dấu ngoặc tròn tạo một **subshell environment** trong các shell thông dụng; việc `cd` bên trong không đổi CWD của shell cha sau khi khối kết thúc.

### 4.2. Tại sao nên dùng subshell khi test từ terminal?

So sánh:

```sh
# Thay đổi CWD của shell hiện tại:
cd /tmp
/bin/sh /opt/project/scripts/job.sh
```

với:

```sh
# CWD bên ngoài không đổi:
(
    cd /tmp || exit 1
    /bin/sh /opt/project/scripts/job.sh
)
```

Cách thứ hai ít có khả năng làm thay đổi ngữ cảnh lệnh về sau. Tuy nhiên, subshell **không cô lập filesystem**: script vẫn có quyền đọc/ghi các đường dẫn mà OS cho phép.

### 4.3. `pwd`, `PWD` và vị trí thực

Trong nhiều shell, `pwd` in CWD, còn biến `PWD` có thể chứa đường dẫn logic (theo symlink) được shell duy trì. Tùy shell/OS, `pwd -P` hướng tới đường dẫn vật lý đã resolve symlink.

Ví dụ:

```sh
printf 'Current directory: '
pwd -P
```

Nếu ghi log trong CI, cân nhắc **đường dẫn workspace có thể chứa tên user, dự án hoặc thông tin nội bộ**. Dùng nhãn case như `case_01` trong báo cáo công khai, không mặc định dump absolute path.

Đừng coi tự gán `PWD=/some/path` là tương đương gọi API đổi thư mục của process. Trong test, chọn CWD bằng `cd` hoặc `cwd` của process launcher, không chỉ thay chuỗi environment.

### 4.4. `CDPATH` có thể làm `cd` hành xử khác dự đoán

Trên POSIX shell, `CDPATH` có thể ảnh hưởng cách tìm thư mục khi gọi `cd` với path tương đối, thậm chí làm `cd` in đường dẫn ra stdout. Điều này có thể làm hỏng output mà test nghĩ chỉ chứa JSON.

Với harness, nên:

- Dùng **absolute path** được tạo trong sandbox.
- Đặt/loại bỏ `CDPATH` theo contract.
- Không xây logic dựa vào một `cd` được ảnh hưởng bởi profile người dùng.

### 4.5. Thư mục script không đồng nghĩa CWD

Trong Bash, người ta hay xác định thư mục chứa source script qua `BASH_SOURCE[0]`. Nhưng cần lưu ý:

- Khi script được **source**, ngữ nghĩa `$0` khác chạy process riêng.
- Symlink tới script có thể khiến “vị trí script” chưa phải target file thực.
- `dirname "$0"` không đồng nghĩa CWD, đặc biệt khi launcher chạy từ nơi khác.
- PowerShell dùng `$PSScriptRoot` cho script, khác `(Get-Location).Path`.

**Một bài kiểm thử tốt có thể cố tình chạy script từ CWD khác thư mục script** để phát hiện code vô tình phụ thuộc vào vị trí đặt file.

### 4.6. Đường dẫn có khoảng trắng và ký tự đặc biệt

Một harness nên thử CWD như:

```text
/tmp/case with spaces/
```

Trong POSIX shell:

```sh
workdir='/tmp/case with spaces'
(
    cd "$workdir" || exit 1
    /bin/sh /absolute/path/to/script.sh
)
```

Phải quote `"$workdir"`. Nếu dùng `cd $workdir`, giá trị có dấu cách có thể bị word splitting.

Không dùng đường dẫn production như `/var/lib/service` hay `C:\Program Files` làm nơi test ghi file, trừ khi đó là môi trường thử nghiệm được cấp riêng.

### 4.7. CWD không có hoặc không thể truy cập

Một lỗi “No such file or directory” có thể là:

- Script path sai.
- Interpreter trong shebang không tồn tại.
- CWD không tồn tại hoặc đã bị xóa.
- File input tương đối không tồn tại trong CWD mới.
- Permission trên thư mục cha hoặc file bị từ chối.

Không kết luận mọi lỗi mở file đều do `PATH`. Cần xác định **file nào, trong ngữ cảnh cwd nào và ở giai đoạn nào** bị từ chối.

## 5. Environment: kế thừa, ghi đè một phần, hay tạo tập tối thiểu?

### 5.1. Một phép gán trước command có phạm vi của command

Trong POSIX shell:

```sh
APP_MODE=test /bin/sh /absolute/path/to/job.sh
```

Cách viết trên đưa `APP_MODE=test` vào environment dành cho lời gọi command đó theo ngữ nghĩa shell. Nó **không có nghĩa toàn bộ environment đã được làm sạch**: `PATH`, `HOME`, `TZ` và các biến khác vẫn có thể được kế thừa.

### 5.2. `export` ảnh hưởng tới process con

```sh
APP_MODE=test
export APP_MODE
/bin/sh /absolute/path/to/job.sh
```

Biến shell chỉ được gán bằng `APP_MODE=test` không chắc truyền vào child nếu chưa export. Một biến **đã có export attribute** từ trước có thể vẫn được kế thừa sau khi gán lại.

Để viết test dễ hiểu, hãy tạo environment ở chính lệnh spawn thay vì tùy thuộc vào trạng thái export tích lũy của terminal.

### 5.3. `env -i` giúp bắt đầu với ít biến hơn

Trên nhiều bản Unix/Linux có tiện ích `env` hỗ trợ `-i`:

```sh
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp/test-home \
    APP_MODE=test \
    LC_ALL=C \
    TZ=UTC \
    /bin/sh /absolute/path/to/job.sh
```

Ý tưởng: `env -i` khởi chạy process với environment ban đầu rỗng rồi thêm những cặp key/value đã nêu.

**Lưu ý về tính di động:** kiểm tra tùy chọn `env -i` trên hệ đang dùng; không coi cú pháp của GNU coreutils, BusyBox, macOS, POSIX sh hay Windows CMD là hoàn toàn giống nhau. Ví dụ trên giả định `/bin/sh` và directories được cấu hình thực sự tồn tại.

Không đặt `HOME=/tmp/test-home` vào một thư mục chung rồi cho test ghi file tùy tiện; tạo **HOME riêng dưới workspace của chính test**.

### 5.4. Tập tối thiểu không phải lúc nào cũng đủ

Một chương trình có thể cần:

- `PATH` để tìm các executable con.
- `HOME`/`USERPROFILE` để tìm config/cache.
- `TMPDIR`/`TMP`/`TEMP` cho file tạm.
- `LANG`/`LC_ALL` cho locale/encoding.
- `TZ` cho cách diễn giải timezone.
- Biến nền tảng như `SystemRoot` trên Windows.
- Các biến đặc thù của runtime hoặc toolchain.

Nếu thiếu một biến hệ thống cần thiết, process có thể **không khởi động được**. Một test tốt không nhất thiết có đúng 0 biến kế thừa; nó có một **hợp đồng environment có kiểm soát** và ghi rõ những ngoại lệ phải giữ lại.

### 5.5. Không kế thừa secrets vô tội vạ

Một lỗi phổ biến là xây:

```python
# Rủi ro nếu vô tình đưa tất cả secrets của parent vào child:
# child_env = dict(os.environ)
# child_env["APP_MODE"] = "test"
```

Việc sao chép toàn bộ environment có thể truyền credentials, proxy passwords, paths nội bộ hoặc biến debug tới chương trình test. Với code chưa tin cậy hoặc third-party executable, hậu quả càng đáng chú ý.

Ưu tiên một map **chỉ gồm các biến đã review**, rồi bổ sung đúng các biến nền tảng thực sự cần. Dùng **fake credentials** trong test, không dùng token production.

### 5.6. Không in toàn bộ environment để debug

Các lệnh:

```sh
# KHÔNG CHẠY ở môi trường có secrets:
# env
# printenv
# export -p
```

và các bản tương tự `Get-ChildItem Env:`, `print(dict(os.environ))` có thể làm lộ bí mật ra console/log. Hãy viết probe chỉ báo **tên cấu hình đã duyệt và trạng thái PRESENT/MISSING/INVALID** nếu cần.

### 5.7. Environment sạch không đồng nghĩa runtime sạch

Khi `env -i` chạy xong:

- Filesystem vẫn tồn tại.
- Executable được gọi có thể đọc config trong directory hệ thống.
- Network và DNS vẫn có thể hoạt động.
- Clock, random source và kernel vẫn như trước.
- Các variables có thể được chính shell/runtime **khởi tạo lại**.

Vì vậy, đừng mô tả test này là “hermetic tuyệt đối”. Gọi nó là **kiểm soát phần environment của process**.

## 6. Một script mẫu để kiểm thử hành vi phụ thuộc CWD và environment

Để minh họa từ đầu đến cuối, sử dụng một script nhỏ tên `app.sh`. **Chỉ đặt nó trong thư mục bài tập/test**, không chạy trên dữ liệu thật.

```sh
#!/bin/sh
set -eu

# Contract: chỉ chạy ở mode test.
case "${APP_MODE-}" in
    test) ;;
    *)
        printf 'configuration: invalid APP_MODE\n' >&2
        exit 2
        ;;
esac

# Contract: đọc input từ CWD, không phải từ script directory.
if [ ! -f ./input.txt ] || [ ! -r ./input.txt ]; then
    printf 'input: missing or unreadable\n' >&2
    exit 3
fi

# Contract: ghi output trong CWD.
if ! cat ./input.txt > ./result.txt; then
    printf 'output: failed\n' >&2
    exit 4
fi

printf 'job: completed\n'
exit 0
```

### 6.1. Điều được bảo đảm bởi chính script

- `APP_MODE` unset hoặc khác `test`: thoát trước khi ghi file output.
- Không có `input.txt` có thể đọc: trả mã 3.
- Có input và mode đúng: cố gắng ghi `result.txt` trong CWD.
- Nếu `cat` hoặc ghi file thất bại: trả mã 4.
- Nội dung thành công trên stdout là một thông báo cố định, **không chứa secrets**.

### 6.2. Điều chưa được bảo đảm

- `cat` thực sự được tìm thấy trên PATH nếu `PATH` thiếu hoặc bị thay.
- `input.txt` có thể là symlink đến file ngoài sandbox nếu fixture không được kiểm soát.
- CWD có quyền ghi hoặc dung lượng đủ.
- Không có process khác đang ghi vào cùng `result.txt`.
- Việc ghi file là atomic/durable sau mất điện.

Các điều kiện đó là lý do ta cần **harness tạo workspace và environment rõ ràng**.

### 6.3. Không dùng script mẫu làm chương trình xử lý file production

Script chủ ý ghi đè `./result.txt` trong CWD. Nó chỉ an toàn khi được chạy trong **thư mục test riêng, sạch**, nơi toàn bộ output thuộc quyền sở hữu của test. Trước khi dùng một script tương tự trong production, cần thiết kế staging, xử lý symlink/race, quyền, validation và publish phù hợp.

## 7. Harness POSIX shell: chạy test với CWD và environment xác định

Harness là một script **tạo môi trường test, chạy đối tượng được kiểm thử và so khớp kết quả**. Mẫu dưới dùng một test root riêng, một case thành công và hai case âm tính.

### 7.1. Điều kiện thực hành

Mẫu hướng tới Linux/macOS hoặc hệ có:

- `/bin/sh`.
- `env -i`, `mktemp -d`, `mkdir`, `cat`, `cmp` và `rm` theo hành vi thông dụng.
- Quyền tạo thư mục tạm riêng.

Một số tiện ích/option không được bảo đảm giống hệt trên mọi bản POSIX/minimal image. **Kiểm tra toolchain của runner thật**. Chỉ thử trên script `app.sh` demo đã lưu, không truyền đường dẫn script production bất kỳ vào harness.

### 7.2. Harness hoàn chỉnh

Lưu file sau dưới tên `test-app.sh` trong thư mục bài tập:

```sh
#!/bin/sh
# Demo harness. Chỉ dùng với app.sh thuộc bài tập.
set -u
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: test-app.sh /absolute/path/to/app.sh\n' >&2
    exit 64
fi

script_path=$1
case "$script_path" in
    /*) ;;
    *)
        printf 'Script path must be absolute\n' >&2
        exit 64
        ;;
esac

if [ ! -f "$script_path" ] || [ ! -r "$script_path" ]; then
    printf 'Demo script not readable\n' >&2
    exit 64
fi

# mktemp -d creates a unique test-owned workspace.
test_root=$(mktemp -d "${TMPDIR:-/tmp}/script-test.XXXXXX") || exit 70

cleanup() {
    old_status=$?
    trap - 0
    case "$test_root" in
        /*)
            if [ -d "$test_root" ]; then
                rm -rf "$test_root" || {
                    printf 'Cleanup failed\n' >&2
                    if [ "$old_status" -eq 0 ]; then old_status=70; fi
                }
            fi
            ;;
        *)
            printf 'Refusing cleanup of a non-absolute path\n' >&2
            if [ "$old_status" -eq 0 ]; then old_status=70; fi
            ;;
    esac
    exit "$old_status"
}
trap cleanup 0

ok_dir="$test_root/case with spaces"
missing_mode_dir="$test_root/case-missing-mode"
missing_input_dir="$test_root/case-missing-input"

mkdir -p "$ok_dir/home" "$ok_dir/tmp" \
         "$missing_mode_dir/home" "$missing_mode_dir/tmp" \
         "$missing_input_dir/home" "$missing_input_dir/tmp" || exit 70

# Tạo dữ liệu demo do test sở hữu.
printf 'sample-42\n' > "$ok_dir/input.txt" || exit 70
printf 'sample-42\n' > "$missing_mode_dir/input.txt" || exit 70

# T1: thành công, có mode test và input tại đúng CWD.
(
    cd "$ok_dir" || exit 90
    env -i \
        PATH=/usr/bin:/bin \
        HOME="$ok_dir/home" \
        TMPDIR="$ok_dir/tmp" \
        LC_ALL=C TZ=UTC APP_MODE=test \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 0 ] ||
   [ ! -f "$ok_dir/result.txt" ] ||
   ! cmp -s "$ok_dir/input.txt" "$ok_dir/result.txt"; then
    printf 'T1: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T1: PASS\n'

# T2: không có APP_MODE; kết quả mong đợi exit 2.
(
    cd "$missing_mode_dir" || exit 90
    env -i PATH=/usr/bin:/bin \
        HOME="$missing_mode_dir/home" \
        TMPDIR="$missing_mode_dir/tmp" \
        LC_ALL=C TZ=UTC \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 2 ] || [ -e "$missing_mode_dir/result.txt" ]; then
    printf 'T2: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T2: PASS\n'

# T3: mode đúng nhưng không có input.txt ở CWD.
(
    cd "$missing_input_dir" || exit 90
    env -i PATH=/usr/bin:/bin \
        HOME="$missing_input_dir/home" \
        TMPDIR="$missing_input_dir/tmp" \
        LC_ALL=C TZ=UTC APP_MODE=test \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 3 ] || [ -e "$missing_input_dir/result.txt" ]; then
    printf 'T3: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T3: PASS\n'
printf 'All demo cases: PASS\n'
```

Chạy **trong môi trường bài tập**:

```sh
# Từ thư mục chứa app.sh và test-app.sh:
/bin/sh ./test-app.sh "$PWD/app.sh"
```

### 7.3. Tại sao test được coi là có kiểm soát?

- **Script path:** truyền dưới dạng absolute path, được quote.
- **CWD:** từng case chạy trong subshell và `cd` vào thư mục fixture riêng.
- **Environment:** `env -i` tạo map được chỉ định, không kế thừa token của shell cha theo cách thông thường.
- **HOME/TMPDIR:** mỗi case dùng directory riêng dưới test root.
- **Locale/timezone:** `LC_ALL=C`, `TZ=UTC` giảm một số khác biệt môi trường.
- **Input:** `input.txt` được test tự tạo.
- **Output:** `result.txt` được so khớp với fixture và nằm trong case directory.
- **Exit:** cả case thành công và case lỗi đều kiểm tra mã thoát.
- **Cleanup:** chỉ xóa `test_root` do `mktemp` trả về, khi path là absolute.

**Hạn chế:** test không bảo đảm filesystem bất biến, clock cố định, network đóng, child process không còn chạy hoặc cleanup được khi `SIGKILL`/mất điện. Mô hình an toàn ở đây giả định **workspace thử nghiệm không bị đối thủ cạnh tranh thay thế bằng symlink**. Với threat model có đối thủ và quyền cao, cần API file descriptor/namespace/permissions mạnh hơn.

### 7.4. Đọc status chính xác

Sau khi child thoát, `$?` chứa status lệnh vừa chạy. Harness lưu ngay:

```sh
(
    cd "$case_dir" || exit 90
    /bin/sh "$script_path"
)
rc=$?
```

Nếu bạn chạy `echo "Finished"` trước khi lưu `$?`, giá trị có thể trở thành status của `echo` thay vì script. Trong Bash, `set -e` cũng có ngữ nghĩa tinh tế trong `if`, pipeline và function; harness trên cố ý dùng **kiểm tra status tường minh**.

### 7.5. Không in stdout/stderr của child một cách vô điều kiện

Ở ví dụ demo, file `stdout.log` và `stderr.log` được ghi bên trong case directory và cleanup sau test. Nếu chương trình được kiểm thử có thể vô tình in token hoặc dữ liệu riêng tư, **không đẩy nội dung nguyên bản của những file ấy ra CI log khi fail**.

Đối với test production, xác định phần log nào được phép công bố, redact nội dung nhạy cảm và đặt retention/permissions cho artifact. Một báo cáo **T1: FAIL (exit=4)** thường đã đủ để bắt đầu điều tra.

### 7.6. Tại sao không giữ test root mãi sau khi fail?

Giữ artifact để debug có thể hữu ích, nhưng file tạm có thể chứa đầu vào nhạy cảm. Default an toàn là **dọn workspace demo**, và nếu cần giữ lại thì:

- Chỉ áp dụng cho dữ liệu giả.
- Có cơ chế opt-in và đường dẫn lưu thuộc quyền test.
- Không giữ credential thật.
- Có retention/ACL rõ.

Không tắt cleanup của cả hệ thống chỉ để tiện xem một test thất bại.

## 8. Làm rõ `env -i`, `PATH` và các biến có thể ảnh hưởng test

### 8.1. `PATH` là một dependency quan trọng

Trong script mẫu:

```sh
cat ./input.txt > ./result.txt
```

Lệnh `cat` thường được shell tìm theo `PATH`. Nếu runner đặt PATH trỏ vào nơi chứa một executable khác cùng tên hoặc không chứa `cat`, kết quả có thể sai.

Ba lựa chọn:

1. **PATH cố định:** ví dụ `/usr/bin:/bin` trên runner Unix phù hợp.
2. **Absolute executable:** gọi `/bin/cat` nếu thật sự có đúng binary ấy trong image/OS đã pin.
3. **Không cần executable ngoài:** dùng API của ngôn ngữ ứng dụng để đọc/ghi file nếu yêu cầu cho phép.

PATH cố định **không tự pin phiên bản công cụ**; hai runner có `/usr/bin/cat` khác phiên bản vẫn có thể có khác biệt.

### 8.2. Không đặt PATH thành giá trị trống rồi suy mọi lệnh thất bại

Trong Bash hoặc nhiều shell:

```sh
PATH='' /bin/sh /absolute/path/to/job.sh
```

Script vẫn có thể chạy shell qua absolute path, còn lệnh con `cat` có thể không được tìm thấy. Một số shell/công cụ có cơ chế tìm kiếm đặc biệt đối với builtins hoặc default path; muốn test PATH rõ ràng, hãy **xác định command nào là builtin và command nào là executable ngoài**.

### 8.3. `HOME`, XDG config và thư mục tạm

Nhiều tool tìm config hoặc cache theo:

- `HOME`, `USERPROFILE`.
- `XDG_CONFIG_HOME`, `XDG_CACHE_HOME` và các biến XDG khác.
- `TMPDIR` trên Unix; `TEMP`/`TMP` trên Windows.

Khi test, cho chúng trỏ vào **directory riêng** nếu ứng dụng dùng. Nếu không, một config file đã có ở home người phát triển có thể làm test pass giả, còn CI lại không có.

### 8.4. `LC_ALL=C` giảm một số nguồn khác biệt

Locale có thể ảnh hưởng:

- Thứ tự sort/collation.
- Thông báo lỗi của công cụ.
- Cách xử lý chữ hoa/thường.
- Phân loại ký tự và text encoding của một số tool.

Đặt `LC_ALL=C` có thể phù hợp với test so khớp byte ASCII; nhưng nếu script cần hỗ trợ **Unicode/tiếng Việt**, phải có **ca test riêng với locale UTF-8 được runner hỗ trợ**. Không cho rằng locale `C` đại diện mọi tình huống người dùng.

### 8.5. `TZ=UTC` không đóng băng đồng hồ

`TZ=UTC` thường giúp thống nhất cách hiển thị/diễn giải múi giờ của process biết dùng `TZ`, nhưng **không khiến thời gian hệ thống đứng yên**.

Nếu script đọc “thời điểm hiện tại”, cần truyền clock giả, tham số ngày giờ hoặc dùng API mocking/fake time phù hợp. Đừng chỉ đặt `TZ` rồi kỳ vọng timestamp sinh ra ở hai lần chạy sẽ giống nhau.

### 8.6. `BASH_ENV`, `ENV` và shell startup files

Shell noninteractive hoặc interactive có quy tắc startup riêng. Một số shell có thể đọc file được chỉ định bởi biến như `BASH_ENV`/`ENV` trong điều kiện nhất định. Bash, POSIX sh, zsh và PowerShell không có cùng chính sách.

Khi test, nếu không muốn profile can thiệp:

- Gọi interpreter có option **không đọc profile** khi được hỗ trợ.
- Bỏ biến startup không cần thiết khỏi environment cấp cho child.
- Không tự source file cấu hình của developer.
- Kiểm tra launcher có mặc định khởi chạy login/interactive shell không.

### 8.7. `umask` và quyền file mới

Trên Unix, `umask` là thuộc tính process được kế thừa qua fork/exec theo cơ chế OS, **không phải một biến environment thông thường**. Chỉ đặt `env -i` không reset `umask`.

Nếu test cần kiểm tra mode của file tạo mới, có thể đặt:

```sh
(
    umask 077
    cd "$workdir" || exit 1
    env -i PATH=/usr/bin:/bin APP_MODE=test /bin/sh "$script_path"
)
```

Ví dụ dùng `umask 077` để giới hạn quyền file mới, nhưng ACL, filesystem và hành vi của ứng dụng vẫn cần được xét khi viết test quyền truy cập.

### 8.8. Những biến tiềm ẩn cần loại bỏ có chủ đích

Tùy công cụ, các biến như `PYTHONPATH`, `PYTHONSTARTUP`, `NODE_OPTIONS`, `GIT_CONFIG_*`, `CDPATH`, `IFS`, proxy settings, `LD_PRELOAD` và các biến runtime tương đương có thể ảnh hưởng hành vi.

Không dùng “danh sách đen các biến nguy hiểm” thay cho thiết kế môi trường rõ. Một map environment **allowlist** dễ review hơn, nhưng vẫn phải bổ sung chính xác các biến hệ thống bắt buộc cho executable ở platform đích.

## 9. PowerShell: `WorkingDirectory` và environment của process

PowerShell có hai hướng chính khi cần test:

1. **Chạy trong phiên PowerShell hiện tại**, dùng `Push-Location`/`Pop-Location` và khôi phục biến ở `finally`.
2. **Tạo process con riêng** bằng .NET `ProcessStartInfo`, đặt `WorkingDirectory` và environment tường minh — thường phù hợp hơn với test cần cô lập.

### 9.1. Thử CWD bằng `Push-Location`

Ví dụ chỉ dành cho một script demo **không tự thoát toàn bộ host**:

```powershell
$caseDir = 'C:\test-work\case with spaces'
$scriptPath = 'C:\test-work\scripts\demo.ps1'

Push-Location -LiteralPath $caseDir
try {
    # Thực thi script bằng đường dẫn tuyệt đối.
    & $scriptPath
}
finally {
    Pop-Location
}
```

Đây là mẫu cấu trúc; hai đường dẫn chỉ là ví dụ, không cần tự tạo thư mục ở ổ C: đang dùng cho hệ thống. Trong test thật, hãy dùng **một directory riêng mà test tự tạo**.

◻Push-Location◻ lưu vị trí để `Pop-Location` phục hồi. Nhưng cách này **không thay thế environment** và dùng cùng PowerShell process, vì thế biến, function, module và state khác vẫn có thể ảnh hưởng.

### 9.2. Gán biến tạm trong PowerShell và khôi phục

Nếu buộc chạy một test trong cùng process:

```powershell
$oldMode = [Environment]::GetEnvironmentVariable(
    'APP_MODE', [EnvironmentVariableTarget]::Process
)

try {
    [Environment]::SetEnvironmentVariable(
        'APP_MODE', 'test', [EnvironmentVariableTarget]::Process
    )
    # Test-only operations, không in nội dung biến nhạy cảm.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'APP_MODE', $oldMode, [EnvironmentVariableTarget]::Process
    )
}
```

Điều này chỉ **khôi phục một biến** trong process hiện tại theo hợp đồng runtime. Nếu script trong `try` sửa thêm nhiều biến/đường dẫn, phải tự khôi phục từng thứ. Hơn nữa, các thread/task chạy đồng thời trong **cùng process** có thể quan sát environment tạm thời; vì vậy không xem cách này là cô lập mạnh.

Không dùng kỹ thuật này để inject secret thật khi process có logging/debug transcript. Với test phức tạp, **spawn child process riêng** thường rõ ràng hơn.

### 9.3. PowerShell 7: dùng `ProcessStartInfo`

Mẫu minh họa **PowerShell 7 chạy trên .NET hiện đại**:

```powershell
# Điều kiện: pwsh 7, script demo và caseDir đã tồn tại.
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source
$scriptPath = 'C:\test-work\scripts\demo.ps1'
$caseDir = 'C:\test-work\case with spaces'

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $pwshExe
$psi.WorkingDirectory = $caseDir
$psi.UseShellExecute = $false

# ArgumentList giữ boundaries của argument theo API .NET.
$psi.ArgumentList.Add('-NoLogo')
$psi.ArgumentList.Add('-NoProfile')
$psi.ArgumentList.Add('-File')
$psi.ArgumentList.Add($scriptPath)

# Tạo environment cho child, không dùng cả Env: vô điều kiện.
$psi.Environment.Clear()
$psi.Environment['APP_MODE'] = 'test'
if ($IsWindows) {
    $psi.Environment['SystemRoot'] = $env:SystemRoot
    $psi.Environment['PATH'] = 'C:\Windows\System32;C:\Windows'
}
else {
    $psi.Environment['PATH'] = '/usr/bin:/bin'
    $psi.Environment['HOME'] = $caseDir
    $psi.Environment['LC_ALL'] = 'C'
}

$child = [System.Diagnostics.Process]::Start($psi)
if ($null -eq $child) {
    throw 'Could not start the test process'
}
try {
    $child.WaitForExit()
    $status = $child.ExitCode
}
finally {
    $child.Dispose()
}
Write-Output ("Child exit: {0}" -f $status)
```

**Giải thích kỹ:**

- `WorkingDirectory` được đặt **trước khi Start**, nên process con dùng CWD đã chọn.
- `Environment.Clear()` rồi thêm các key cần thiết giúp tránh vô tình chuyển toàn bộ environment parent.
- `-NoProfile` giảm tác động của PowerShell profile, nhưng không cô lập OS hoặc config của mọi module/tool con.
- `ArgumentList` thuộc API .NET hiện đại; **Windows PowerShell 5.1 chạy trên .NET Framework cũ không có cùng hỗ trợ này**.
- Ví dụ dùng đường dẫn Windows minh họa; trên Linux/macOS cần dùng đường dẫn thực của script/case.
- Không redirect stdout/stderr trong mẫu ngắn; chúng có thể được kế thừa/hiển thị theo runtime host. Nếu muốn capture bằng pipe, phải đọc **cả hai stream đúng cách** để tránh deadlock.

Những đường dẫn như `C:\test-work` chỉ là **placeholder về mặt ví dụ**, không phải file đã tồn tại. Test thật nên nhận chúng từ fixture root đã được tạo và xác minh.

### 9.4. Kiểm tra executable thật, không tin PATH mù quáng

`Get-Command pwsh` có thể tìm dựa trên PATH/command resolution của shell hiện tại. Trong môi trường cần tin cậy cao, xác định **đường dẫn executable được phê duyệt** và version từ toolchain đã pin. Không để untrusted directory đứng đầu PATH của test launcher.

### 9.5. Windows PowerShell 5.1 có giới hạn khác PowerShell 7

Windows PowerShell 5.1 dùng .NET Framework và cách native-argument passing khác các phiên bản PowerShell hiện đại. Đừng copy mẫu `ProcessStartInfo.ArgumentList` sang Windows PowerShell 5.1 rồi coi chắc chạy.

Nếu cần hỗ trợ 5.1:

- Dùng `Push-Location` và `try/finally` với test script đơn giản, nhận rõ hạn chế cùng process.
- Hoặc dùng một **process launcher tương thích .NET Framework** với quy tắc escape/argument serialization đã được kiểm thử.
- Tránh tạo string `powershell.exe -Command "..."` bằng cách ghép input chưa tin cậy.
- Khi dùng `Start-Process -WorkingDirectory`, kiểm tra ngữ nghĩa chuyển arguments và khả năng set environment trên **phiên bản PowerShell đang chạy**.

### 9.6. `$LASTEXITCODE` và `$?`

Khi chạy **native executable** trong PowerShell, `$LASTEXITCODE` thường phản ánh exit code native process gần nhất; `$?` phản ánh thành công/thất bại của hoạt động gần nhất theo semantics PowerShell.

Không mặc định dùng `$?` thay cho mã lỗi ứng dụng. Nếu cần status child, lưu **ngay sau khi nó hoàn tất**; ở API .NET lấy `Process.ExitCode` sau `WaitForExit()`.

### 9.7. Kiểm thử script PowerShell dùng relative path

Một script `demo.ps1` có thể dùng:

```powershell
$inputFile = Join-Path (Get-Location).Path 'input.txt'
$outputFile = Join-Path (Get-Location).Path 'result.txt'
```

Đây là cách dùng **CWD**. Nếu muốn file nằm cạnh script, `$PSScriptRoot` thường là công cụ phù hợp:

```powershell
$configFile = Join-Path $PSScriptRoot 'defaults.json'
```

Hai ý nghĩa đó khác nhau; test nên bao gồm case **script directory khác working directory**.

## 10. CMD/batch: dùng `setlocal` và quản lý CWD cẩn thận

CMD không có cùng API environment/process như Bash hoặc PowerShell. Trong batch, `setlocal` giúp giới hạn biến và một số state của môi trường CMD, nhưng thay đổi CWD cần `pushd`/`popd` riêng.

### 10.1. Mẫu batch test trên thư mục demo

Một khung batch cho **script test đáng tin**, với hai argument:

- `%~1` là đường dẫn case directory đã tạo.
- `%~2` là đường dẫn script batch cần gọi.

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" exit /b 64
if "%~2"=="" exit /b 64

set "CASE_DIR=%~1"
set "TEST_SCRIPT=%~2"
set "APP_MODE=test"

rem Chỉ dùng với caseDir/scriptPath đã tin cậy và nằm trong test.
pushd "%CASE_DIR%" || exit /b 90
call "%TEST_SCRIPT%"
set "RC=%ERRORLEVEL%"
popd

echo Child exit code: %RC%
endlocal & exit /b %RC%
```

**Cảnh báo ngữ nghĩa:**

- `pushd` đổi CWD và `popd` phục hồi nếu được thực thi.
- `setlocal` giới hạn thay đổi environment của batch context.
- `call` được dùng khi cần quay lại batch caller sau khi script `.cmd`/`.bat` kết thúc.
- Batch con dùng `exit /b` để trở về; lệnh `exit` không có `/b` có thể đóng hẳn CMD process trước khi cleanup.
- CMD có quy tắc `%VAR%`, `!VAR!` và parse lại khác POSIX shell; **không dùng input path do người không tin cậy cung cấp làm command text** chỉ vì đã đặt trong double quotes.
- `pushd` trên UNC path có thể tạo drive mapping tạm trong môi trường hỗ trợ; với test đơn giản, ưu tiên **workspace cục bộ đã kiểm soát**.

Mẫu này chưa tạo test directory và không nên dùng trực tiếp với file production. Trong hệ thống test Windows phức tạp, **launcher bằng PowerShell/.NET hoặc ứng dụng có API spawn** thường kiểm soát CWD/environment rõ ràng hơn.

### 10.2. Bẫy `%ERRORLEVEL%` trong block

CMD có thể mở rộng `%ERRORLEVEL%` **khi parse nguyên một parenthesized block**, trước khi các command bên trong chạy. Ví dụ:

```bat
@echo off
rem Cẩn thận với việc đọc %ERRORLEVEL% nhiều lần
rem bên trong cùng một block IF (...) ELSE (...).
```

Mẫu an toàn hơn về mặt lập luận là **lưu exit status ngay sau lời gọi**, ở ngoài block phức tạp, rồi dùng biến đã lưu. Với job cần semantics chắc chắn và nhiều process con, dùng một launcher có process API rõ thay vì tăng số tầng `cmd /c`/`CALL`.

### 10.3. Thư mục script batch và CWD

Trong batch, `%~dp0` thường chỉ drive+directory của **script batch đang chạy**, còn `%CD%` thường đại diện CWD. Tương tự Bash, hai nơi đó có thể khác nhau.

```bat
@echo off
rem Chi de minh hoa; khong phai production logging.
rem script directory: %~dp0
rem working directory: %CD%
```

Trong test thực, không cần in đường dẫn host nhạy cảm; dùng fixture biết trước để xác nhận file được đọc/ghi đúng nơi.

### 10.4. Environment của process Windows phụ thuộc launcher

Các biến ở User/Machine scope trong registry không đồng nghĩa một process đang chạy đã nhận ngay thay đổi. Test cần kiểm tra **Process environment** của child do runner tạo, không chỉ nhìn giá trị trong Control Panel hoặc terminal khác.

Không giả định CMD, Windows PowerShell 5.1, PowerShell 7 và ứng dụng .NET khác nhau sẽ phân biệt unset/empty hay truyền quoting giống nhau.

## 11. Python: `subprocess.run(cwd=..., env=...)`

Trong Python, `subprocess.run` cho phép định nghĩa process invocation theo kiểu cấu trúc:

- `args` là **danh sách executable và các arguments**, không cần ghép shell string.
- `cwd` là **working directory** của child.
- `env` là **mapping environment** sẽ được dùng cho child.
- `timeout` đặt thời gian chờ.
- `capture_output`/`text` điều khiển cách thu stdout/stderr.

### 11.1. Mẫu cơ bản

```python
from pathlib import Path
import subprocess

script = Path("/absolute/path/to/app.sh")
case_dir = Path("/absolute/path/to/test-case")

child_env = {
    "PATH": "/usr/bin:/bin",
    "APP_MODE": "test",
    "HOME": str(case_dir / "home"),
    "TMPDIR": str(case_dir / "tmp"),
    "LC_ALL": "C",
    "TZ": "UTC",
}

completed = subprocess.run(
    ["/bin/sh", str(script)],
    cwd=case_dir,
    env=child_env,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=10,
    check=False,
)

print("Exit status:", completed.returncode)
```

**Điều kiện:** ví dụ dành cho hệ Unix có `/bin/sh`; `script`, `case_dir`, `home` và `tmp` phải tồn tại hoặc được tạo trước. **Không sao chép placeholder paths vào một script rồi coi ví dụ đã sẵn sàng chạy.**

Lưu ý: script runner chỉ in **exit status**, không tự động in stdout/stderr của child. Nếu child có thể chứa secrets, không copy nguyên `completed.stdout` và `completed.stderr` vào log.

### 11.2. `env=...` thay vì `os.environ.copy()`

Trong Python:

```python
# Kế thừa toàn bộ environment cha:
# child_env = os.environ.copy()

# Đặt chỉ những key cần thiết:
child_env = {
    "APP_MODE": "test",
    "PATH": "/usr/bin:/bin",
}
```

Việc truyền `env=child_env` yêu cầu child nhận mapping ấy theo quy tắc nền tảng. Không có nghĩa OS và runtime không tự sinh thêm biến đặc biệt; quan trọng là **caller không tùy tiện chuyển toàn bộ biến cha sang child**.

Trên Windows, một process có thể cần những key hệ thống như `SystemRoot` và những phần PATH phù hợp. Tập environment tối thiểu phải được **xác định cho OS và executable cụ thể**.

### 11.3. Ví dụ tự chứa, dùng Python làm child

Đây là một test **không cần shell script bên ngoài**. Nó kiểm tra `cwd + env` bằng cách gọi chính Python interpreter. Chỉ tạo file trong thư mục tạm do test quản lý:

```python
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

CHILD_CODE = """
import os
from pathlib import Path
import sys

if os.environ.get("APP_MODE") != "test":
    print("mode: invalid", file=sys.stderr)
    raise SystemExit(2)

source = Path("input.txt")
if not source.is_file():
    print("input: missing", file=sys.stderr)
    raise SystemExit(3)

Path("result.txt").write_bytes(source.read_bytes())
print("job: completed")
"""

def make_environment(case_dir: Path) -> dict[str, str]:
    environment = {"APP_MODE": "test", "PYTHONIOENCODING": "utf-8"}
    if os.name == "nt":
        # Chọn lọc key nền tảng, không copy mọi secret.
        for name in ("SystemRoot", "WINDIR", "ComSpec", "PATH"):
            if name in os.environ:
                environment[name] = os.environ[name]
        environment["TEMP"] = str(case_dir / "tmp")
        environment["TMP"] = str(case_dir / "tmp")
    else:
        environment.update({
            "PATH": "/usr/bin:/bin",
            "HOME": str(case_dir / "home"),
            "TMPDIR": str(case_dir / "tmp"),
            "LC_ALL": "C",
            "TZ": "UTC",
        })
    return environment

with TemporaryDirectory(prefix="cwd-env-test-") as root_name:
    root = Path(root_name)
    case_dir = root / "case with spaces"
    (case_dir / "home").mkdir(parents=True)
    (case_dir / "tmp").mkdir(parents=True)
    (case_dir / "input.txt").write_bytes(b"sample-42\n")

    completed = subprocess.run(
        [sys.executable, "-c", CHILD_CODE],
        cwd=case_dir,
        env=make_environment(case_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, "child exited with an error"
    assert (case_dir / "result.txt").read_bytes() == b"sample-42\n"
    assert completed.stdout == "job: completed\n"
    assert completed.stderr == ""
    print("CWD/environment test: PASS")
```

Trong mã Python, `\n` bên trong literal bytes/string tạo ký tự xuống dòng. Test so khớp **nội dung fixture và output bằng bytes** khi byte-for-byte là yêu cầu. `TemporaryDirectory` tự quản lý cleanup khi thoát `with` thông thường; nó không chạy được khi process bị `SIGKILL` hoặc máy mất điện.

### 11.4. Thu stdout/stderr mà không làm lộ dữ liệu

Với `capture_output=True`, `subprocess.run` thu stdout và stderr rồi chờ child kết thúc. Điều này giúp so sánh kết quả, nhưng **output có thể lớn và chứa secrets**.

Trong ví dụ kiểm thử `app.sh`, có thể kiểm tra status và một dòng text cố định:

```python
assert completed.returncode == 0
assert completed.stdout == "job: completed\n"
assert completed.stderr == ""
```

Không tự động `print(completed.stderr)` nguyên văn mỗi khi FAIL. Với script có thể in token hoặc thông tin nhạy cảm, nên phân loại lỗi rồi chỉ phát hành **một chẩn đoán an toàn**. Muốn giữ log để điều tra, cần quyền đọc và retention rõ.

### 11.5. Output lớn, timeout và descendants

◻capture_output=True◻ thường giữ output trong memory của Python parent. Với công cụ có thể in dữ liệu rất lớn, nên chuyển stdout/stderr vào file riêng trong workspace thử hoặc xử lý streaming có giới hạn.

◻timeout=10◻ giới hạn thời gian của lời gọi trực tiếp, nhưng **không tự bảo đảm mọi grandchild/background process do shell tạo đã dừng**. Khi test script quản lý nhiều process, cần group/job-object/supervisor và cleanup phù hợp OS.

### 11.6. `check=True` không phù hợp với mọi negative test

◻check=True◻ khiến Python raise `CalledProcessError` nếu child exit nonzero. Điều đó hữu ích khi mong thành công, nhưng test âm tính **mong exit 2 hoặc 3** thì `check=False` và assertion chính xác sẽ dễ hiểu hơn:

```python
assert completed.returncode == 2, "expected invalid-mode failure"
```

Trong kiểm thử, một script trả nonzero có thể là **kết quả test đạt**, không phải harness bị lỗi.

### 11.7. Tránh `shell=True` khi chỉ cần đặt cwd/env

```python
# KHÔNG CẦN nối command chứa path từ ngoài:
# subprocess.run("cd " + directory + " && APP_MODE=test ./job.sh",
#                shell=True)
```

Khi API đã có `cwd` và `env`, bạn không cần ghép `cd`, `export` hoặc `&&` vào một chuỗi shell. Argument list dễ kiểm soát hơn, đặc biệt với đường dẫn có dấu cách hoặc ký tự có ý nghĩa với shell.

## 12. Node.js và các API spawn khác

### 12.1. Node.js `spawnSync` với CWD, environment, fixture riêng

```javascript
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cwd-env-demo-'));

try {
  const caseDir = path.join(root, 'case with spaces');
  fs.mkdirSync(caseDir, { recursive: true });
  fs.writeFileSync(path.join(caseDir, 'input.txt'), 'sample-42\n');

  const childCode = [
    "const fs=require('node:fs')",
    "if(process.env.APP_MODE!=='test') process.exit(2)",
    "fs.copyFileSync('input.txt','result.txt')",
    "console.log('job: completed')"
  ].join(';');

  const childEnv = {
    APP_MODE: 'test',
    PATH: process.platform === 'win32'
      ? (process.env.PATH || '')
      : '/usr/bin:/bin'
  };
  if (process.platform === 'win32') {
    if (process.env.SystemRoot) childEnv.SystemRoot = process.env.SystemRoot;
    childEnv.TEMP = caseDir;
    childEnv.TMP = caseDir;
  } else {
    childEnv.HOME = caseDir;
    childEnv.TMPDIR = caseDir;
    childEnv.LC_ALL = 'C';
  }

  const result = spawnSync(
    process.execPath,
    ['-e', childCode],
    {
      cwd: caseDir,
      env: childEnv,
      shell: false,
      encoding: 'utf8',
      timeout: 10000,
      maxBuffer: 1024 * 1024,
      stdio: ['ignore', 'pipe', 'pipe']
    }
  );

  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error('Unexpected child status');
  if (result.stdout !== 'job: completed\n') {
    throw new Error('Unexpected stdout');
  }
  if (fs.readFileSync(path.join(caseDir, 'result.txt'), 'utf8') !==
      'sample-42\n') {
    throw new Error('Unexpected file output');
  }
  console.log('Node cwd/env test: PASS');
} finally {
  // Chỉ xóa root do mkdtempSync vừa tạo.
  fs.rmSync(root, { recursive: true, force: true });
}
```

Đây là ví dụ dành cho **Node.js hiện đại** có `fs.rmSync`. `spawnSync` dễ minh họa nhưng chặn event loop; service Node thường dùng `spawn` bất đồng bộ khi chạy job dài.

### 12.2. Lời gọi bất đồng bộ cần đợi completion

Với `spawn()`, caller cần:

- Xử lý event `error` nếu child không tạo được.
- Thu hoặc chuyển tiếp stdout/stderr có giới hạn.
- Đợi event hoàn tất phù hợp và kiểm tra exit code/signal.
- Dọn workspace sau khi các process/file handle liên quan thật sự đóng.

Không coi một Promise resolve khi **spawn bắt đầu** là bằng chứng script **đã chạy xong và pass**. Nếu job có descendants, cleanup có thể cần policy quản lý process tree.

### 12.3. `shell: false` không thay việc kiểm tra executable

◻spawn(executable, args, {cwd,env,shell:false})◻ không tự gọi shell, nhưng executable có thể được tìm qua PATH, hoặc có parser arguments riêng. Với môi trường cần tin cậy, chọn path/version đã pin thay vì thư mục user không đáng tin.

### 12.4. Go: `exec.Cmd.Dir` và `exec.Cmd.Env`

```go
package main

import (
    "os"
    "os/exec"
)

func main() {
    // Linux/Unix illustration: các path phải tồn tại trong test thực.
    script := "/absolute/path/to/app.sh"
    workdir := "/absolute/path/to/test-case"

    cmd := exec.Command("/bin/sh", script)
    cmd.Dir = workdir
    cmd.Env = []string{
        "PATH=/usr/bin:/bin",
        "APP_MODE=test",
        "HOME=" + workdir,
        "LC_ALL=C",
        "TZ=UTC",
    }
    cmd.Stdin = nil
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr
    if err := cmd.Run(); err != nil {
        os.Exit(1)
    }
}
```

◻cmd.Dir◻ xác định CWD và `cmd.Env` là environment được cấp cho child. Đây là ví dụ minh họa API, **chưa phải harness hoàn chỉnh**: khi kiểm thử thật phải phân biệt lỗi spawn/exit, xác minh output và cleanup. Nếu định capture output thay vì nối ra terminal, không tự in raw stderr có thể chứa secret.

### 12.5. Java: `ProcessBuilder.directory` và `environment`

```java
import java.io.File;

class Example {
    static ProcessBuilder configure(String scriptPath, String workDir) {
        ProcessBuilder pb = new ProcessBuilder("/bin/sh", scriptPath);
        pb.directory(new File(workDir));
        pb.environment().clear();
        pb.environment().put("APP_MODE", "test");
        pb.environment().put("PATH", "/usr/bin:/bin");
        return pb;
    }
}
```

Đây chỉ là hàm **cấu hình process**, chưa gọi `pb.start()`. Khi dùng thật, cần đọc/consume stdout và stderr theo cơ chế tránh deadlock, chờ exit và đóng tài nguyên.

### 12.6. .NET: `ProcessStartInfo.WorkingDirectory`

Trong C#/.NET hiện đại:

```csharp
using System;
using System.Diagnostics;

public static class Launcher
{
    public static int Run(string trustedExecutable, string scriptPath,
                          string workDir)
    {
        var psi = new ProcessStartInfo
        {
            FileName = trustedExecutable,
            UseShellExecute = false,
            WorkingDirectory = workDir
        };
        psi.ArgumentList.Add(scriptPath);
        psi.Environment.Clear();
        psi.Environment["APP_MODE"] = "test";
        psi.Environment["PATH"] = "/usr/bin:/bin";

        using var child = Process.Start(psi)
            ?? throw new InvalidOperationException("Could not start");
        child.WaitForExit();
        return child.ExitCode;
    }
}
```

Đây là **mẫu Linux/Unix** có PATH `/usr/bin:/bin`. Trên Windows cần environment nền tảng và executable/interpreter phù hợp. `UseShellExecute=false` ở đây tránh shell launcher ngầm; `ArgumentList` thuộc .NET hiện đại, không giả định mọi bản .NET Framework cũ hỗ trợ giống nhau.

### 12.7. Quy tắc chung của các ngôn ngữ

```text
executable = approved_interpreter_or_binary
args       = [script_path, arg1, arg2, ...]
cwd        = isolated_case_directory
env        = reviewed_environment_map
stdin      = controlled_fixture_or_closed
stdout     = captured_or_streamed_with_limit
stderr     = captured_or_streamed_with_limit
timeout    = finite_deadline
result     = exit_status + outputs + side_effects
```

Nếu API hỗ trợ `cwd` và `env`, **không cần ghép một chuỗi command chứa `cd`, `set` hoặc `export`** để đạt được hai hiệu ứng đó.

## 13. CI/CD: định nghĩa environment và working directory của job

CI runner thường có working directory mặc định, environment được cấp bởi platform, và một shell/interpreter cho từng step. **Đừng dựa vào việc developer gõ test từ repository root**: CI có thể chạy trong working directory khác hoặc image khác.

### 13.1. Thiết lập working directory theo step

Ví dụ cấu trúc YAML kiểu GitHub Actions:

```yaml
jobs:
  demo-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run script fixture tests
        working-directory: ./scripts
        shell: bash
        env:
          APP_MODE: test
          LC_ALL: C
          TZ: UTC
        run: |
          ./test-app.sh "$PWD/app.sh"
```

Điều này **chọn một working directory và một số biến**, nhưng chưa bảo đảm environment hoàn toàn sạch: runner có thể cấp thêm CI variables, PATH, tokens hoặc configuration. Khi test yêu cầu ít biến nhất có thể, harness phía trong nên tạo **child environment riêng**, chẳng hạn dùng `env -i` hoặc API spawn.

**Ví dụ không tự chạy** nếu repository không có hai script trong `scripts/` hoặc file không có quyền execute. Trong trường hợp chưa muốn phụ thuộc executable bit, có thể gọi `/bin/sh ./test-app.sh "$PWD/app.sh"` trên runner Unix có POSIX sh.

### 13.2. Không nên đặt secrets thật vào test logic

Test về environment nên sử dụng **giá trị giả** như `APP_MODE=test`, `DEMO_API_KEY=not-a-real-secret`. Nếu script cần kiểm tra behavior có credential, tách:

- **Unit test:** fake value; không network.
- **Integration test:** credential hạn chế quyền trên test account/service, không in vào log.
- **Production smoke test:** cơ chế kiểm soát quyền và audit riêng.

Chỉ vì CI cho phép `env: API_KEY: ...` không có nghĩa mọi test cần nhận key ấy.

### 13.3. Shell của step ảnh hưởng semantics

`shell: bash` và `shell: pwsh` không sử dụng cùng cú pháp:

| Mục | Bash step | PowerShell step |
| --- | --- | --- |
| Truy cập env | `$APP_MODE` | `$env:APP_MODE` |
| Đổi CWD | `cd "$dir"` | `Set-Location -LiteralPath $dir` |
| Kiểm tra file | `[ -f "$file" ]` | `Test-Path -LiteralPath $file -PathType Leaf` |
| Exit nonzero | `exit 2` | `exit 2` |
| Arrays | `args=(...)` | `$args = @(...)` |
| Quoting | POSIX/Bash rules | PowerShell rules |

Không chuyển nguyên một script Bash có `export` và `[[ ... ]]` vào step PowerShell mà không biên dịch lại cú pháp/hợp đồng.

### 13.4. `working-directory` của job không thay CWD của mọi dịch vụ

CI có thể chạy:

- Một step trực tiếp trên runner.
- Một process trong Docker container.
- Một command được gửi qua SSH.
- Một Pod ở Kubernetes.

Working directory của **runner step** không tự đảm bảo CWD của **process trong container hoặc máy từ xa**. Nếu gọi `docker run` từ CI, bạn phải đặt working directory **bên trong container** theo semantics Docker; nếu gọi `ssh`, phải kiểm soát CWD **phía máy từ xa**.

### 13.5. Pin phiên bản công cụ và image

Environment và CWD đã xác định nhưng toolchain có thể khác:

- Bash 3.2 so với Bash 5.
- PowerShell 5.1 so với PowerShell 7.
- Python/Node runtime version.
- `grep`, `sed`, `find` của GNU, BSD hoặc BusyBox.
- Locale hỗ trợ trên runner.

Một test tái lập tốt cần **tài liệu hóa hoặc pin interpreter/toolchain/image** theo chính sách. `PATH=/usr/bin:/bin` chỉ chọn nơi tìm executable, **không pin version**.

### 13.6. Không kết luận lỗi môi trường từ một exit code CI tổng

Nếu step có:

```sh
test-command
printf 'done\n'
```

thì, tùy shell options/wrapper và cách xử lý lỗi, step có thể có status khác status của `test-command`. Test runner cần thu **mã thoát của script được kiểm thử**, không để một lệnh `echo`/`printf` sau đó che mất lỗi.

Tại những môi trường CI có sẵn shell flags, cần hiểu chính xác chế độ execution; đừng chỉ đoán runner luôn bật hoặc tắt `set -e` hay `pipefail`.

### 13.7. Parallel jobs cần workspace riêng

Hai job cùng ghi `result.txt` vào một shared working directory có thể race. Đặt **mỗi job/case một directory riêng**, không dùng path chỉ dựa vào timestamp/PID nếu cần khả năng chống trùng mạnh.

Artifact và cache cũng cần được key theo job/run/platform khi phù hợp; không để job A đọc file tồn dư của job B rồi báo PASS.

## 14. Docker/container: đặt `WORKDIR`, `--workdir` và `-e` đúng tầng

Trong Docker có ít nhất hai filesystem/cwd khác nhau:

- CWD của shell/CLI **trên host hoặc runner**.
- CWD của **process được chạy trong container**.

Một host path có thể được mount vào container, nhưng hai bên **không dùng chung quy tắc đường dẫn hay CWD** nếu không được cấu hình.

### 14.1. Dockerfile `WORKDIR` xác định mặc định

```dockerfile
FROM alpine:3
WORKDIR /work
COPY app.sh /usr/local/bin/app.sh
CMD ["/bin/sh", "/usr/local/bin/app.sh"]
```

Khi image được build và container chạy không override, `WORKDIR /work` xác định working directory mặc định cho lệnh runtime, và còn ảnh hưởng một số instruction Dockerfile sau nó theo semantics Docker.

**Điều chưa đủ:** file `/work/input.txt` phải thực sự tồn tại, và environment `APP_MODE` phải được cấp. Image chỉ định WORKDIR **không tự đảm bảo fixture hoặc biến môi trường**.

### 14.2. Override working directory khi `docker run`

Ví dụ giả định image `demo-app` đã được build:

```sh
docker run --rm \
    --workdir /work \
    --env APP_MODE=test \
    demo-app
```

`--workdir` đặt CWD **trong container**, còn `--env` truyền biến môi trường được chỉ định cho process trong container theo hợp đồng runtime.

Image phải chứa executable và fixture mà script cần. Với test sử dụng file `input.txt`, cần cung cấp fixture qua build context, volume hoặc cơ chế copy đã kiểm soát; không mặc định file host xuất hiện trong container.

### 14.3. Bind mount là một quyết định bảo mật và tính tái lập

Giả sử test runner có `/home/runner/cases/case01` và muốn mount vào container tại `/work`:

```sh
# Chỉ ví dụ trên Linux host với Docker context đã xác minh.
docker run --rm \
    --mount type=bind,source=/home/runner/cases/case01,target=/work \
    --workdir /work \
    --env APP_MODE=test \
    demo-app
```

Điều kiện:

- Host path phải có thật và thuộc workspace test được phép.
- Docker daemon/context có quyền truy cập nguồn mount.
- Container có quyền đọc/ghi phù hợp.
- Test không mount dữ liệu người dùng/production chỉ để có `input.txt`.

Nếu Docker daemon chạy **trên máy khác**, source bind mount được hiểu theo **host của daemon**, không tự là path laptop đang gõ Docker CLI.

### 14.4. Dùng `docker exec -w` chỉ tạo process bổ sung

Một container đang chạy có thể được chẩn đoán bằng:

```sh
docker exec \
    --workdir /work \
    --env APP_MODE=test \
    demo-container \
    /bin/sh /usr/local/bin/app.sh
```

Tùy phiên bản Docker CLI/runtime, `--workdir`/`--env` cho process được exec chỉ ảnh hưởng **lời gọi bổ sung ấy**. Nó không viết lại Dockerfile, không sửa environment của PID 1 và không thay cấu hình startup của container.

Đừng coi `docker exec` pass là bằng chứng rằng chính service PID 1 đã nhận cùng env/CWD.

### 14.5. `docker run` không tự thêm shell để phân tích operators

```sh
docker run --rm alpine:3 sh -c 'pwd && printf "ok\n"'
```

Ở đây bạn **chủ động gọi `sh -c`**. Nếu muốn gọi executable trực tiếp, truyền executable và arguments riêng; đừng ghép những path chưa tin cậy vào một chuỗi shell chỉ để đổi CWD. Docker đã có `--workdir`.

### 14.6. Compose `working_dir` và `environment`

Ví dụ cấu trúc:

```yaml
services:
  demo-test:
    image: demo-app
    working_dir: /work
    environment:
      APP_MODE: test
      LC_ALL: C
```

`working_dir` và `environment` thuộc **cấu hình service/container**, không phải CWD và environment của terminal đang gọi `docker compose`.

Compose có cơ chế nội suy biến từ environment/project config riêng; không suy rằng file `.env` tự truyền **mọi** biến vào container, và không in nguyên `docker compose config` khi nó có thể chứa secrets.

### 14.7. Container không có shell

Image distroless/scratch có thể không có `/bin/sh`. Khi ấy lệnh test kiểu `sh -c 'cd /work && ...'` không chạy được.

Nên đặt `WORKDIR`/`--workdir` ở runtime/manifest và gọi executable trực tiếp. Với image không có shell, test vẫn có thể dùng **một executable được thiết kế để nhận path/env rõ**, không cần cài thêm shell vào production image.

## 15. Kubernetes, SSH và môi trường từ xa

### 15.1. Kubernetes `workingDir` và `env`

Một Pod spec có thể định nghĩa:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-test
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: demo-app
      workingDir: /work
      env:
        - name: APP_MODE
          value: "test"
        - name: LC_ALL
          value: "C"
```

Ở đây `workingDir` là CWD cho container process khi runtime khởi chạy nó; `env` cấp environment cho container theo semantics Kubernetes. Dữ liệu fixture vẫn phải nằm ở container filesystem hoặc volume phù hợp.

Không tạo Pod này trên cluster production chỉ để thử; cần namespace test/quyền riêng, quota và image tin cậy.

### 15.2. `kubectl exec` và giới hạn đặt CWD

Khác Docker CLI với `docker exec --workdir`, `kubectl exec` không có một option CWD chung theo cách có thể giả định ở mọi phiên bản. Nếu image có shell:

```sh
kubectl exec demo-test -- sh -c '
  cd /work || exit 90
  APP_MODE=test /bin/sh /usr/local/bin/app.sh
'
```

Nhưng điều này chỉ đặt CWD/environment của **lời gọi exec bổ sung**, không thay configuration `workingDir`/`env` của Pod startup. Nếu image không có shell, ưu tiên đặt ngay trong Pod spec và dùng application-level tests.

### 15.3. SSH từ host sang máy khác

Một câu lệnh:

```sh
ssh test-host '/bin/sh /opt/project/job.sh'
```

được thực thi ở **máy từ xa**, nơi CWD có thể là thư mục home của remote user hoặc một nơi do SSH server/config quy định. Đừng suy rằng CWD của laptop được truyền theo SSH.

Nếu cần đặt CWD trong remote shell:

```sh
ssh test-host '
    cd /opt/project/test-workspace || exit 90
    APP_MODE=test /bin/sh /opt/project/job.sh
'
```

Đây chỉ là mẫu cho **host đã xác thực, shell từ xa tương thích POSIX và workspace thử đã được cấp**. Nó vẫn có thể kế thừa môi trường remote ngoài `APP_MODE`.

Khi cần cô lập tốt hơn, đặt script test cố định ở remote và truyền **tham số/fixture qua kênh dữ liệu**, chứ không tạo một remote shell command bằng cách nối user-provided paths.

### 15.4. Remote command string có rủi ro quote nhiều lớp

Khi lệnh đi từ Bash host qua SSH tới shell remote, có thể có **ít nhất hai parser shell**. Một giá trị được quote đúng cho shell host chưa chắc được quote đúng cho shell đích.

Với bài kiểm thử environment/CWD:

- Hạn chế ghép `"cd " + user_dir + " && ..."`.
- Dùng remote script đã review và workspace cố định.
- Truyền arguments qua cơ chế tách biệt được hỗ trợ hoặc stdin protocol.
- Kiểm tra output/exit của **remote command**, phân biệt lỗi SSH transport.

Không cần tạo shell injection chỉ để kiểm tra script ở remote CWD.

### 15.5. Lỗi kết nối khác lỗi script

Nếu Docker/Kubernetes/SSH client không kết nối được, test target script có thể **chưa chạy**. Đừng báo “script exit 1 vì APP_MODE thiếu” khi thực tế là `kubectl` không có quyền hoặc SSH authentication fail.

Một hệ test từ xa nên phân loại:

```text
LAUNCH_FAILED       <- không spawn/không liên hệ được target
SCRIPT_EXIT_NONZERO  <- script thật đã chạy và trả mã khác 0
SCRIPT_EXIT_ZERO     <- script trả 0
RESULT_INVALID       <- script trả 0 nhưng output không đúng
TIMED_OUT_OR_UNKNOWN <- chưa đủ bằng chứng về trạng thái remote
```

### 15.6. Mất kết nối không chứng minh child đã dừng

Khi SSH/API client đứt kết nối, process từ xa có thể còn chạy hoặc bị tác động theo session/TTY/runtime. Với job có side effects, không tự retry vô điều kiện chỉ vì client báo timeout.

Hãy dùng job ID/attempt ID, idempotency và cơ chế hỏi trạng thái độc lập nếu kiểm thử bao gồm tác vụ dài hoặc remote publish.

### 15.7. Một script “thành công” ở container chưa đủ chứng minh tính di động

Container image có thể pin shell/toolchain/locale, nên test ổn định trong image ấy nhưng khác khi chạy trên Windows, macOS hoặc một Linux distribution khác.

Nếu mục tiêu sản phẩm là hỗ trợ **nhiều nền tảng**, cần ma trận test riêng cho từng OS/shell/version. Đừng chỉ dùng `env -i` trên một image duy nhất rồi tuyên bố script portable mọi nơi.

## 16. Thiết kế ma trận kiểm thử để phát hiện phụ thuộc ẩn

Một lần chạy có CWD và environment đúng chưa đủ chứng minh script hoạt động ổn trong các điều kiện lỗi thường gặp. Cần các **negative tests** và **boundary tests**.

### 16.1. Ma trận biến môi trường

| Case | APP_MODE | PATH | HOME/TMPDIR | Kỳ vọng |
| --- | --- | --- | --- | --- |
| E1 | `test` | Hợp lệ | Case riêng | Thành công |
| E2 | Unset | Hợp lệ | Case riêng | Trả lỗi mode theo contract |
| E3 | Chuỗi rỗng | Hợp lệ | Case riêng | Trả lỗi mode |
| E4 | `prod` | Hợp lệ | Case riêng | Không chạy nhánh test |
| E5 | `TEST` | Hợp lệ | Case riêng | Theo policy case-sensitive của app |
| E6 | `test` | Bỏ `cat` khỏi đường tìm kiếm | Case riêng | Lỗi không tìm được command hoặc theo shell |
| E7 | `test` | Thư mục có binary tên trùng | Case riêng | Test binary identity/allowlist |
| E8 | `test` | Hợp lệ | HOME khác | Không đọc nhầm config user |
| E9 | `test` | Hợp lệ | TMPDIR không ghi được | Xử lý temp error đúng |
| E10 | `test` | Hợp lệ | Không có HOME | Fail rõ nếu app cần HOME |

Không phải mọi script đều cần cả 10 case. Chọn theo **những environment variables mà script thực sự tiêu thụ**.

### 16.2. Ma trận CWD và filesystem

| Case | CWD | File đầu vào | Điều cần kiểm tra |
| --- | --- | --- | --- |
| D1 | Test root bình thường | Có | Thành công |
| D2 | Test root chứa khoảng trắng | Có | Quoting đúng |
| D3 | Test root chứa Unicode | Có | Encoding/path handling |
| D4 | CWD khác script directory | Có | Không lệ thuộc vị trí source |
| D5 | CWD không có input | Không | Error code đúng, không tạo output |
| D6 | CWD có input cũ không được dùng | Có sai nội dung | Test không pass nhờ fixture cũ |
| D7 | CWD không có quyền ghi | Có | Báo lỗi ghi; không sửa data ngoài test |
| D8 | CWD tồn tại nhưng bị đổi/xóa trước spawn | N/A | Phân biệt launch failure |
| D9 | CWD trỏ qua symlink | Có | Quy tắc path resolve theo contract |
| D10 | Hai case chạy đồng thời | Mỗi case có input | Không race/ghi đè result |

Khi test permission, không cần chỉnh quyền folder người dùng thật; hãy dùng **thư mục demo do test sở hữu** hoặc sandbox riêng, và khôi phục quyền sau khi test. Trên Windows, ACL khác POSIX mode bits.

### 16.3. Ma trận shell/runtime

| Nền tảng | Interpreter | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Linux | `/bin/sh` | POSIX syntax, symlink tới dash/BusyBox/khác |
| Linux | Bash | Arrays, `[[ ]]`, startup files |
| macOS | Bash có sẵn | Version có thể cũ so với CI Linux |
| Windows | CMD | `%VAR%`, delayed expansion, path/drive |
| Windows | PowerShell 5.1 | .NET Framework, native argument passing |
| Windows/Linux/macOS | PowerShell 7 | `pwsh`, môi trường và .NET version |
| Container tối giản | Exec binary không shell | Shell utilities có thể không tồn tại |
| CI runner | Shell được job khai báo | CWD/env/profile do runner quản lý |

Mục tiêu không phải “script nào cũng chạy trên mọi shell”; thay vào đó, **công bố rõ supported platforms và kiểm thử đúng tập ấy**.

### 16.4. Test biến môi trường không có nghĩa test secrets thật

Nếu script dùng `API_TOKEN`, một unit test nên dùng:

```text
API_TOKEN=DEMO_NOT_A_REAL_CREDENTIAL
```

và kiểm tra script **không in token** trong stdout/stderr/file output. Chỉ integration test riêng mới cần secret thật với scope hẹp và logging được kiểm soát.

Không nhúng token production vào fixture, test snapshot hoặc file `.env.test` được commit.

### 16.5. Locale, timezone và ký tự Unicode

Hai case có ích:

- **ASCII deterministic:** `LC_ALL=C`, `TZ=UTC` khi test bytes/sort thông thường.
- **Unicode support:** locale UTF-8 được runtime hỗ trợ; fixture có tiếng Việt hoặc tên file Unicode.

Nếu output của app chứa thời gian hiện tại, cần **mock clock**; `TZ=UTC` chỉ là một phần của hợp đồng.

### 16.6. Test thứ tự chạy và side effects

Nếu T2 “thiếu mode” chạy sau T1 trong cùng thư mục, `result.txt` có thể còn từ T1. Vì vậy:

- Mỗi test dùng **directory mới**.
- Khởi tạo fixture trước khi spawn.
- Assert output file **chưa tồn tại trước khi chạy**.
- Assert không tạo file ở nơi ngoài contract.
- Dọn sau khi test, kể cả khi assert fail, trong giới hạn process cleanup có thể thực thi.

### 16.7. Chạy song song cần tránh mutable global state

Không nên:

```python
# Không phù hợp với các test chạy song song trong một process:
# os.chdir(case_dir)
# os.environ["APP_MODE"] = "test"
# run_async_tasks()
```

◻os.chdir()◻ thay CWD **của process hiện tại**; nhiều thread/task cùng process có thể quan sát thay đổi ấy. `os.environ` cũng là state chung của process, không phải biến chỉ riêng một thread.

Ưu tiên:

```python
subprocess.run(
    [trusted_executable, script_path],
    cwd=case_dir,
    env=case_environment,
    check=False,
)
```

Mỗi child có environment/CWD theo invocation của chính nó, tránh race do parent liên tục `chdir`/setenv trong lúc tạo nhiều child.

### 16.8. Random seed, clock, file order và network

Ngay cả khi cwd/env đã cố định, test vẫn có thể thay đổi vì:

- Random number generator chưa đặt seed.
- Clock/system timezone/DST.
- File traversal order không được cam kết.
- Network dependencies và DNS.
- Temporary file names.
- Concurrent processes.
- Version của command và thư viện hệ thống.
- Cache/config tồn tại ngoài HOME đã thay.

**Bài này tập trung CWD và environment**, nhưng tài liệu test phải ghi các nguồn nondeterminism còn lại. Khi mục tiêu là test hermetic mạnh, cần mock clock/network, pin image/toolchain và kiểm soát filesystem/permissions bổ sung.

### 16.9. Đừng kiểm thử bằng cách phá môi trường thật

Không cần:

- Sửa `~/.bashrc` hoặc registry User/Machine env để “tạo case thiếu biến”.
- Xóa file thật để mô phỏng input missing.
- Chỉnh PATH hệ thống vĩnh viễn.
- Tắt security policy hoặc chạy Administrator/root để test permission.
- Kill một process production để test cleanup.

Tất cả những tình huống trên có thể được **mô phỏng trong child process, sandbox hoặc VM test** mà không làm hỏng trạng thái máy làm việc.

## 17. Chẩn đoán lỗi với môi trường/CWD có kiểm soát

### 17.1. Bảng triệu chứng và giả thuyết

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Chạy từ terminal pass, CI fail | Environment/CWD/toolchain khác | Ghi lại contract launcher, không dump secrets |
| `input.txt not found` | CWD không đúng | Xác minh CWD của process thật |
| Script path có thật nhưng file không tìm thấy | Path tương đối dùng sai directory | Phân biệt script directory với CWD |
| `cat: not found` | PATH thiếu hoặc image không có tool | Pin tool hoặc PATH phù hợp |
| Test pass trên macOS, fail Linux | BSD/GNU/tool/shell/locale khác | Test theo platform được hỗ trợ |
| CMD có biến trong terminal, task không có | Process environment của task khác | Probe trong đúng Task Scheduler context |
| Bash biết biến, process Python không | Chưa export/custom environment | Kiểm tra inheritance của child |
| `env -i` làm script lỗi ở bước đầu | Biến nền tảng bị bỏ thiếu | Bổ sung allowlist theo OS/runtime |
| PowerShell `Push-Location` xong shell ở nhầm thư mục | Không chạy `Pop-Location` khi lỗi | Dùng `try/finally` hoặc child process |
| CWD chứa khoảng trắng làm lỗi `cd` | Không quote argument | Dùng `cd "$dir"` |
| CMD chạy nhầm drive | CWD/drive context chưa đổi đúng | Dùng `pushd`/`cd /d` đúng ngữ cảnh |
| `HOME` trỏ vào user thật | Test kế thừa environment quá rộng | Tạo HOME riêng dưới test root |
| `TMPDIR` trỏ nơi không ghi được | Temp path chưa chuẩn bị | Tạo directory và quyền phù hợp |
| `LC_ALL=C` làm test Unicode sai | Locale/encoding khác yêu cầu | Thêm case UTF-8 |
| `TZ=UTC` nhưng timestamp khác | Clock thực vẫn đang chạy | Fake clock hoặc so khớp có tolerance |
| File kết quả có nội dung cũ | Fixture không được reset | Directory mới mỗi case |
| Test chạy song song gây sai output | Chia sẻ CWD/result filename | Workspace theo case/attempt |
| Process exit 0 nhưng output sai | Test chỉ kiểm tra status | Assert file/stdout nội dung |
| Probe trả nonzero nhưng script chưa chạy | Spawn/transport error | Phân biệt LAUNCH_FAILED và SCRIPT_FAILED |
| Docker `--workdir` khác CI working-directory | Hai process/tầng khác nhau | Đặt CWD riêng ở container |
| `kubectl exec` pass, Pod startup fail | Exec là process bổ sung | Kiểm tra Pod command/workingDir/env |
| SSH command đọc config khác | Remote account/profile/CWD khác | Script cố định và remote test workspace |
| CI log lộ token | Xtrace/env dump/verbose | Không in secret, rotate khi lộ |
| Test dừng timeout nhưng child phụ còn | Chỉ kill process trực tiếp | Process tree/supervisor cleanup |
| Thông báo lỗi khác ngôn ngữ | Locale chưa cố định | Pin locale hoặc assert error code |
| `rm -rf` xóa nhầm path | Cleanup lấy input chưa xác minh | Chỉ xóa thư mục do test tạo với guard |
| Script tìm executable giả | PATH có thư mục không tin cậy | Dùng trusted absolute executable |
| Container image tối giản không có `sh` | Không có interpreter | Chạy executable trực tiếp hoặc image test phù hợp |
| File ghi ra nơi khác mà test vẫn pass | Kiểm tra một output cũ | Assert path/side effects trong sandbox |

### 17.2. Quy trình điều tra tám bước

1. **Xác định process đang bị test:** executable, interpreter, script path, version.
2. **Xác định CWD thật:** đâu là working directory được launcher cấp?
3. **Xác định environment thật sự cấp cho child:** chỉ kiểm tra những tên cần thiết, không in giá trị bí mật.
4. **Xác định fixture:** input files nằm ở đâu, ai sở hữu, có được reset mỗi case?
5. **Phân biệt lỗi spawn và lỗi script:** child đã được tạo chưa, exit code do ai trả?
6. **Thu status và output theo contract:** stdout/stderr có chứa dữ liệu nhạy cảm cần redact không?
7. **Thử case tối thiểu trong sandbox:** không sửa user profile, PATH hệ thống hoặc môi trường production.
8. **Sửa đúng tầng:** script, launcher, CI job, container manifest hay remote SSH wrapper; thêm regression test tương ứng.

### 17.3. Khi cần biết “môi trường child có biến X không?”

Không dùng `env`/`printenv` rồi gửi log. Một probe có thể chỉ in:

```text
APP_MODE: PRESENT
SERVICE_TOKEN: MISSING
HOME: PRESENT
configuration_status: FAILED
```

Trong môi trường có secret, **tên biến cũng có thể nhạy cảm**. Hãy dùng nhãn/mã cấu hình đã được duyệt và đừng in raw values, hash, length hoặc prefix của credentials nếu không cần.

### 17.4. Chẩn đoán bằng executable nhỏ đã biết

Khi cần xác nhận CWD và arguments, có thể dùng **một chương trình demo chỉ ghi trạng thái/nhãn** thay vì một tool đọc secrets. Ví dụ Python child có thể tự kiểm tra:

```python
from pathlib import Path
import os

assert Path("input.txt").is_file()
assert os.environ.get("APP_MODE") == "test"
print("context_check: PASSED")
```

Chạy code này với `cwd/env` của cùng launcher giúp phát hiện mismatch trước khi chạy script lớn. **Nhưng test probe pass không đồng nghĩa mọi side effect của script thật đều đúng**.

### 17.5. Báo cáo nên đủ để tái hiện, không chứa secret

Một báo cáo có cấu trúc:

```yaml
case_id: T4
runner_platform: linux
interpreter: /bin/sh
working_directory: isolated-case
environment_profile: minimal-test
input_fixture: absent
expected_exit: 3
actual_exit: 3
result: PASS
secrets_redacted: true
```

Đây là **dữ liệu minh họa**, không phải kết quả máy thật. Ghi trạng thái và ID của fixture, không tự xuất full environment hoặc private absolute paths vào artifact chia sẻ.

### 17.6. Sai lầm khi “sửa” lỗi test bằng cách đổi tất cả

Nếu script chỉ lỗi vì CWD, không cần đồng thời đổi shell, PATH, version Python và Docker image. Làm vậy mất khả năng xác định **nguyên nhân**.

Phương pháp tốt là **mỗi lần thay một điều kiện**, chạy lại cả test thành công và test âm tính rồi giữ test regression đúng nguyên nhân đã phát hiện.

## 18. Phòng thực hành: thiết kế test độc lập và không thay đổi máy thật

Các bài sau hướng tới **môi trường thử nghiệm riêng**, chỉ dùng dữ liệu giả. Không dùng folder production, không sửa profile shell, User/Machine environment hay PATH toàn hệ thống.

### 18.1. Bài thực hành A — cùng script, hai working directory

**Đề:** file `app.sh` trong thư mục scripts, còn fixture `input.txt` nằm ở `case-a`. Bạn có hai lời gọi:

```sh
# Case A: chạy từ thư mục dự án:
/bin/sh ./scripts/app.sh

# Case B: chạy từ fixture directory:
(
    cd ./case-a || exit 90
    /bin/sh /absolute/project/scripts/app.sh
)
```

**Câu hỏi:** cùng source script, `./input.txt` được tìm ở đâu?

**Đáp án:** case A tìm ở CWD của shell gọi (thư mục dự án), case B tìm ở `case-a`. Thư mục chứa script không tự trở thành CWD. Để chạy test chính xác, phải chỉ định **working directory phù hợp contract**.

### 18.2. Bài thực hành B — `env -i` và biến bị thiếu

Với `app.sh` phần 6:

```sh
(
    cd "$case_dir" || exit 90
    env -i PATH=/usr/bin:/bin HOME="$case_dir" \
        /bin/sh "$script_path"
)
```

**Giả sử** `case_dir` đã có `input.txt` và không có `APP_MODE` trong environment được cấp.

**Đáp án:** script trả mã `2` theo hợp đồng của ví dụ, vì điều kiện `APP_MODE=test` không được đáp ứng. Kết quả không phụ thuộc `APP_MODE` tình cờ có trong terminal cha nếu tiện ích `env -i` hoạt động theo semantics đã nêu.

### 18.3. Bài thực hành C — case test có dấu cách

Hãy thiết kế fixture directory:

```text
test-root/
  case with spaces/
    input.txt
```

Trình tự:

1. Tạo root bằng API tạo temp directory của runner.
2. Tạo `case with spaces`.
3. Truyền CWD như **một giá trị riêng**.
4. Dùng `cd "$case_dir"` trong shell hoặc `cwd=case_dir` trong Python.
5. Kiểm tra file result thuộc đúng case.

**Đáp án:** path chứa khoảng trắng phải được giữ thành **một argument**, không ghép thành shell command string hoặc dùng `cd $case_dir` không quote.

### 18.4. Bài thực hành D — một kết quả PASS giả do file tồn dư

Một test chỉ kiểm tra:

```sh
test -f result.txt
```

Trong working directory có file `result.txt` do lần chạy trước tạo, còn script vừa fail.

**Đáp án:** test sẽ **false positive**. Cần tạo fresh case directory, xác nhận file result chưa có trước khi chạy, kiểm tra exit status **và** so sánh nội dung kết quả.

### 18.5. Bài thực hành E — test độc lập khi chạy song song

Giả sử hai test A/B cùng chạy trong một Python test runner. A đặt `os.chdir(path_A)`, B đặt `os.chdir(path_B)` trước khi gọi script.

**Đáp án:** `os.chdir` đổi CWD **của process Python chung**, nên hai test có thể race nếu chạy song song. Mỗi test nên tạo child riêng với `subprocess.run(..., cwd=path_A, env=env_A)` và tương tự B; không sửa global CWD để điều khiển nhiều child.

### 18.6. Bài thực hành F — HOME làm test thay đổi bất ngờ

Một CLI đọc config từ `$HOME/.config/tool/config.yml`. Trên laptop người phát triển, file đó có sẵn; trong CI không có.

**Đáp án:** test có **phụ thuộc vào HOME cá nhân**. Đặt `HOME` tới test-specific directory và tạo config fixture (nếu contract cần), hoặc cung cấp config path tường minh. Không đọc hoặc copy file config production vào test.

### 18.7. Bài thực hành G — PATH không có executable cần thiết

Với `app.sh` gọi `cat`, runner thiết lập PATH không tìm được `cat`.

**Đáp án:** script có thể thất bại vì command resolution dù CWD và `APP_MODE` đúng. Cần test một environment PATH hợp lệ hoặc dùng absolute executable đã xác minh. Không sửa PATH hệ thống vĩnh viễn; chỉ cấu hình **child environment**.

### 18.8. Bài thực hành H — locale khiến output khác

Một script dùng `sort` để sắp xếp tên chứa chữ có dấu. Test trên máy A với `LC_ALL=C`, trên máy B với locale UTF-8 khác cho thứ tự khác.

**Đáp án:** locale là một yếu tố đầu vào. Nếu test yêu cầu thứ tự byte ổn định, pin locale phù hợp; nếu yêu cầu sort theo ngôn ngữ, phải test theo đúng locale supported. Không dùng `LC_ALL=C` làm bảo đảm test mọi trường hợp Unicode.

### 18.9. Bài thực hành I — TZ không làm thời gian cố định

Test tạo filename chứa ngày giờ hiện tại, chỉ đặt `TZ=UTC`.

**Đáp án:** timezone được cố định nhưng **clock vẫn thay đổi**. Cần inject thời điểm giả hoặc fake clock theo API để output lặp lại chính xác.

### 18.10. Bài thực hành J — stderr và exit code

Một script trả mã 3, ghi `input: missing` lên stderr. Harness lại chạy:

```sh
/bin/sh "$script_path"
printf 'after\n'
echo "exit code=$?"
```

**Đáp án:** `$?` sau `printf`/`echo` không còn là status của script. Cần lưu ngay:

```sh
/bin/sh "$script_path"
rc=$?
printf 'script exit=%s\n' "$rc"
```

Với test chạy trong môi trường `set -e`, cần cấu trúc `if ...; then ...; else rc=$?; ... fi` hoặc một cơ chế khác để test âm tính không làm harness kết thúc trước assertion.

### 18.11. Bài thực hành K — container có working directory khác runner

Trong CI, step có CWD `/home/runner/project`, nhưng `docker run` image mặc định chạy ở `/`. Script container dùng `./input.txt`.

**Đáp án:** CWD của host runner không truyền tự động sang container. Dùng `--workdir /work` hoặc `WORKDIR /work`, đồng thời cấp fixture đúng vào filesystem container. Mount hoặc copy input cũng phải được cấp quyền và chọn đúng host của Docker daemon.

### 18.12. Bài thực hành L — phân biệt lỗi remote transport

Runner gọi SSH để chạy script trên server test. SSH authentication fail và trả nonzero.

**Đáp án:** script **có thể chưa chạy**. Test framework cần báo **LAUNCH_FAILED/TRANSPORT_ERROR**, không tự suy script trả mã “thiếu APP_MODE”. Chỉ kiểm tra output contract khi có bằng chứng remote process thực sự được khởi chạy.

### 18.13. Bài thực hành M — kiểm tra bí mật giả không bị in

Tạo biến test:

```text
DEMO_TOKEN=CANARY_VALUE_NOT_REAL
```

Chạy script demo rồi assert:

- `CANARY_VALUE_NOT_REAL` không xuất hiện trong stdout.
- Không xuất hiện trong stderr.
- Không xuất hiện trong những artifact được phép giữ.

**Đáp án:** đây là một kiểm thử chống **regression logging**, không bảo đảm secrets không thể lọt qua mọi kênh khác như xtrace, process arguments hoặc crash dump. Không sử dụng token production.

### 18.14. Bài thực hành N — cleanup khi test thất bại

Harness tạo directory `/tmp/test-unique-xyz` rồi một assertion fail. Có nên chỉ đặt `rm -rf` ở dòng cuối script không?

**Đáp án:** không. Dòng cuối có thể không chạy khi script thoát sớm. Dùng `trap 0`/`finally` cho đường thoát xử lý được, chỉ dọn **directory do test tạo và xác minh**. Crash/kill vẫn cần cơ chế cleanup/reaper riêng; không bao giờ dùng lệnh xóa recursive trên đường dẫn user chưa kiểm chứng.

### 18.15. Bài thực hành O — thiết kế một test matrix tối thiểu

Cho một script cần `APP_MODE=test`, `input.txt` trong CWD, ghi `result.txt` trong CWD.

**Đáp án mẫu:**

| ID | CWD | APP_MODE | Input | Expected code |
| --- | --- | --- | --- | --- |
| 01 | Fresh case | `test` | Có | 0 |
| 02 | Fresh case | Unset | Có | 2 |
| 03 | Fresh case | `prod` | Có | 2 |
| 04 | Fresh case | `test` | Thiếu | 3 |
| 05 | Directory có dấu cách | `test` | Có | 0 |

Với từng case, kiểm tra file result **đúng nội dung và đúng chỗ**, không chỉ exit code.

## 19. Bài tập tự kiểm tra có đáp án

### Bài tập A — CWD khác thư mục script

**Câu hỏi:** script nằm ở `/srv/app/bin/process.sh`, được gọi bằng `/bin/sh /srv/app/bin/process.sh` trong CWD `/tmp/case-a`. File `./input.txt` được tra ở đâu?

**Đáp án:** trong `/tmp/case-a`, vì `./input.txt` là path tương đối với CWD của process shell đang chạy script. Thư mục chứa source file không tự trở thành CWD.

### Bài tập B — Vì sao dùng subshell khi `cd`?

```sh
(
    cd "$test_dir" || exit 90
    /bin/sh "$script_path"
)
```

**Đáp án:** `cd` thay CWD của subshell, không làm shell cha đổi thư mục lâu dài. Điều đó giúp các test liên tiếp ít ảnh hưởng lẫn nhau, nhưng không ngăn child truy cập file ngoài sandbox nếu OS cho phép.

### Bài tập C — Biến gán tạm trước command

```sh
APP_MODE=test /bin/sh "$script_path"
```

**Câu hỏi:** Có thể nói environment của child đã sạch hoàn toàn không?

**Đáp án:** không. Lời gọi đặt/override `APP_MODE` cho process được khởi chạy, nhưng nhiều biến khác vẫn có thể được kế thừa từ launcher. Dùng mapping tường minh hoặc `env -i` trên platform hỗ trợ khi muốn kiểm soát nhiều biến hơn.

### Bài tập D — `env -i` và PATH

Một test chạy:

```sh
env -i APP_MODE=test /bin/sh "$script_path"
```

Script gọi external command `cat` rồi lỗi không tìm thấy. Tại sao?

**Đáp án:** environment ban đầu không có `PATH` do test chỉ cấp `APP_MODE`. Cách tìm tool có thể khác tùy shell, nhưng không nên phụ thuộc mặc định ngoài contract. Cấp `PATH` hợp lệ (hoặc dùng absolute tool path đã xác minh). Không sửa PATH toàn hệ thống.

### Bài tập E — Bash có biến nhưng Python child không có

**Câu hỏi:** `APP_MODE=test` được gán trong Bash mà chưa export; Python process con có chắc nhìn thấy nó?

**Đáp án:** không. Biến shell chưa export thường không được truyền cho process con. Cấp biến qua `APP_MODE=test python3 ...`, `export APP_MODE` hoặc `env` của launcher, tùy contract.

### Bài tập F — Vì sao không `os.chdir` trong test chạy song song?

**Đáp án:** `os.chdir` thay CWD của **toàn Python process**, nên các worker/thread/test chạy đồng thời trong cùng process có thể race. Dùng `subprocess.run(..., cwd=case_dir)` cho từng child riêng.

### Bài tập G — `env=dict(os.environ)` là môi trường sạch?

**Đáp án:** không. Nó sao chép environment của parent, có thể gồm secrets, PATH/debug vars và proxy config không liên quan. Khi test cần kiểm soát, xây map allowlist và chỉ thêm những biến nền tảng cần cho OS/executable.

### Bài tập H — `LC_ALL=C` bảo đảm mọi Unicode đều giống?

**Đáp án:** không. Locale `C` có thể giúp test byte/ASCII ổn định, nhưng không đại diện các case xử lý Unicode hoặc locale ngôn ngữ cụ thể. Thêm các test locale UTF-8 trên runner thực sự hỗ trợ chúng.

### Bài tập I — `TZ=UTC` có làm timestamp luôn giống?

**Đáp án:** không. `TZ` có thể kiểm soát cách xử lý timezone, không đóng băng clock. Với output phụ thuộc thời gian hiện tại, cần fake/injected clock hoặc assertion được thiết kế theo yêu cầu.

### Bài tập J — HOME được dùng để làm gì trong test?

Một tool đọc `~/.config/tool/settings.yml`. Test trên laptop pass nhưng CI fail.

**Đáp án:** tool phụ thuộc vào HOME/user config không được quản lý. Dùng HOME riêng do test tạo, đưa fixture config phù hợp hoặc cho tool nhận config path tường minh. Không copy secret production vào test.

### Bài tập K — `TemporaryDirectory` bảo đảm luôn dọn sau crash?

**Đáp án:** không. Nó dọn khi context được thoát theo các đường có thể thực thi cleanup, không thể tự chạy sau process bị kill cưỡng bức hoặc mất điện. Hệ CI/job workspace cần cơ chế thu hồi tài nguyên sau crash.

### Bài tập L — Negative test trả nonzero có phải FAIL?

Script được thiết kế trả mã 2 nếu thiếu `APP_MODE`. Test chủ động bỏ biến và nhận status 2.

**Đáp án:** test này **PASS** nếu status 2 và side effects đúng theo contract. Framework cần so khớp expected status thay vì chỉ coi exit 0 là success cho mọi case.

### Bài tập M — Status của script bị che bởi `printf`

```sh
/bin/sh "$script_path"
printf 'finished\n'
echo "$?"
```

**Đáp án:** `$?` cuối cùng có thể là status của `printf`, không phải script. Lưu `rc=$?` **ngay sau script**, trước khi chạy command khác; trong môi trường có `set -e` hãy dùng cấu trúc kiểm tra rõ.

### Bài tập N — Kỳ vọng file tồn tại là đủ?

Một test kiểm tra chỉ `[ -f result.txt ]`, nhưng output có từ lần chạy trước.

**Đáp án:** không đủ. Tạo directory mới, xác nhận file output chưa tồn tại, kiểm tra exit code, nội dung và side effects đúng. File cũ là nguồn false positive.

### Bài tập O — `$PSScriptRoot` và `Get-Location`

Một PowerShell script cần đọc file config đặt **cạnh chính script**, không phải từ directory nơi caller đang đứng. Nên dùng giá trị nào?

**Đáp án:** thường dùng `$PSScriptRoot` để tìm directory của script, trong ngữ cảnh script file được chạy. `(Get-Location).Path` đại diện current location/CWD của PowerShell host và có thể khác. Kiểm thử với script directory và CWD khác nhau.

### Bài tập P — `Push-Location` mà không `Pop-Location`

Script test PowerShell đổi vị trí, rồi throw exception trước khi phục hồi.

**Đáp án:** shell parent có thể còn ở CWD mới. Dùng `try/finally` để `Pop-Location`, hoặc tốt hơn chạy child process riêng với `ProcessStartInfo.WorkingDirectory` nếu test yêu cầu cô lập.

### Bài tập Q — `setlocal` có khôi phục CWD trong CMD?

**Đáp án:** không nên dựa vào `setlocal` để phục hồi CWD. Nếu dùng `pushd` cần `popd` khi script còn cơ hội thực thi; với batch có thể `exit` toàn process, nên test launcher cần lựa chọn vòng đời phù hợp.

### Bài tập R — CWD trên Docker host và trong container

**Câu hỏi:** CI step chạy từ `/home/runner/project`. Có chắc `docker run image script` cũng chạy với CWD đó trong container?

**Đáp án:** không. Container dùng WORKDIR mặc định hoặc `--workdir`/cấu hình runtime. Path host không xuất hiện trong container nếu chưa được cung cấp/mount. Cần xác định CWD và fixture **tại container**.

### Bài tập S — SSH thất bại kết nối, script có trả code 255?

Một lời gọi SSH không kết nối được. Runner ghi “script trả code 255, output sai”.

**Đáp án:** không thể khẳng định script đã chạy; đây là **lỗi client/transport hoặc launcher**. Phân loại riêng lỗi không chạy được remote process và lỗi exit của script đã thực thi.

### Bài tập T — Thiết kế harness cho job shell cần reproducibility

**Yêu cầu:** job đọc `input.txt` tương đối, cần `APP_MODE=test`, tạo `result.txt`; phải chạy từ Bash local và CI Linux. Nêu tối thiểu sáu kiểm soát.

**Đáp án mẫu:**

1. Chọn một interpreter được pin/hỗ trợ, ví dụ `/bin/sh` với cú pháp POSIX.
2. Xác định script bằng **absolute path đã tin cậy**.
3. Tạo **directory riêng cho mỗi case** bằng API tạo temp phù hợp.
4. Khởi chạy child với CWD đã chỉ định, không sửa CWD chung của nhiều test.
5. Cấp environment rõ: `APP_MODE=test`, PATH, HOME/TMPDIR, locale/timezone theo contract.
6. Không kế thừa secret production không cần thiết.
7. Tạo fixture `input.txt` trong CWD của case, đảm bảo `result.txt` chưa có.
8. Thu status ngay; so nội dung output bằng bytes hoặc schema phù hợp.
9. Kiểm tra case thiếu mode/input và case directory có khoảng trắng.
10. Phân biệt lỗi spawn/transport, timeout và exit nonzero.
11. Dọn đúng directory do test tạo bằng trap/finally; có recovery cho crash.
12. Pin/ghi phiên bản toolchain/CI runner, không hứa `env -i` làm cô lập toàn OS.

### 19.1. Câu hỏi nối kiến thức

1. **Có thể tái hiện invocation của child bằng executable, argv, cwd và environment cụ thể không?**
2. **Nếu chạy hai test cùng lúc, có trạng thái nào bị chia sẻ ngoài ý muốn không?**
3. **Nếu process không thể spawn, harness có phân biệt với script đã chạy rồi trả nonzero không?**
4. **Nếu file kết quả tồn tại từ lần trước, test có thể báo PASS giả không?**
5. **Nếu CI log được chia sẻ, có biến nhạy cảm nào vô tình được in ra không?**

Một bộ test mạnh không chỉ có nhiều assertion; nó phải **kiểm soát đúng những điều kiện mà assertion đang dựa vào**.

## 20. Checklist vận hành: mỗi lần chạy phải biết environment và CWD

### 20.1. Trước khi chạy test

- **Phạm vi:** script là bài tập/test hay thao tác có side effects thật?
- **Executable:** interpreter/binary nào được gọi, version nào, path có tin cậy không?
- **Script path:** là absolute path được xác minh hay path tương đối phụ thuộc caller?
- **CWD:** child được cấp working directory cụ thể nào?
- **Script directory:** script có phân biệt CWD với vị trí file nguồn không?
- **Arguments:** được truyền theo mảng/argv, không ghép shell string với input không đáng tin?
- **Environment:** có map allowlist với những biến cần thiết không?
- **PATH:** tool con có được tìm đúng phiên bản/đường dẫn không?
- **HOME/TMPDIR:** có trỏ tới workspace test, không đọc config user thật không?
- **Locale/TZ:** đã chọn phù hợp với yêu cầu output và Unicode chưa?
- **Umask/permissions:** có cần kiểm soát các thuộc tính OS ngoài environment không?
- **Secret:** có tránh truyền credential production cho test không?

### 20.2. Khi dựng fixture

- **Test root:** được tạo bởi primitive tạo directory riêng, trong vị trí cho phép?
- **Đường dẫn:** có quote đúng trên Bash/PowerShell/CMD và theo OS đích?
- **Input:** được viết bởi test, có nội dung rõ và encoding/line endings cụ thể?
- **Output:** được xác nhận chưa tồn tại để tránh false positive?
- **Ownership:** chỉ xóa/ghi những file thuộc quyền test?
- **Case isolation:** mỗi case có directory/home/tmp riêng nếu cần?
- **Concurrency:** nhiều case chạy đồng thời có thể ghi đè file nhau không?
- **Permission tests:** không làm hỏng quyền thư mục thật?
- **Expected state:** output/exit/stderr đã được xác định trước khi spawn?

### 20.3. Khi khởi chạy

- **Process mới:** ưu tiên gọi child với `cwd` và `env` tường minh?
- **Host vs child:** CWD/environment của launcher có bị nhầm với target process không?
- **Shell mode:** script được chạy bởi `/bin/sh`, Bash, `pwsh` hay CMD đúng contract?
- **Startup files:** có profile/`BASH_ENV`/module config không mong muốn?
- **Stdin:** được đóng, fixture hoặc stream rõ; không treo vì chờ tương tác?
- **TTY:** có tránh pseudo-TTY cho JSON/stdout cần parse chính xác không?
- **Timeout:** có deadline và cách phân loại timeout so với exit nonzero?
- **Child tree:** có cơ chế dừng descendants nếu script spawn background jobs?
- **Remote:** context/namespace/daemon/SSH host đúng đích?
- **Quyền:** test không cần root/Administrator nếu không có lý do cụ thể?

### 20.4. Khi xác minh

- **Exit code:** lưu trực tiếp từ child, không bị command kế tiếp ghi đè?
- **Spawn status:** phân biệt process không khởi chạy được và script tự trả lỗi?
- **Stdout:** được so khớp đúng contract/encoding?
- **Stderr:** được kiểm tra/redact khi test thất bại?
- **Files:** output tồn tại **đúng CWD** và nội dung đúng?
- **Không dùng file cũ:** kiểm tra result không phải artifact của case trước?
- **Negative tests:** mode unset/sai, input thiếu, CWD không đúng đã được thử?
- **Portability:** platform/shell/locale đã nằm trong ma trận được hỗ trợ?
- **Không rò secret:** log/artifact không chứa canary hoặc credential?
- **Evidence:** có lưu case ID, toolchain/version và status ở mức an toàn?

### 20.5. Sau khi kiểm thử

- **Cleanup:** chỉ dọn test root do chính job tạo?
- **Trạng thái lỗi:** cleanup failure có được báo mà không che mất lỗi gốc?
- **Crash recovery:** workspace orphan sau kill/power loss có cơ chế thu hồi?
- **Logs:** có retention/quyền truy cập phù hợp?
- **Parent state:** terminal/user session có bị đổi CWD/exports không mong muốn?
- **Artifacts:** chỉ giữ dữ liệu được phép, không giữ file chứa secret?
- **Regression:** đã thêm test tương ứng nếu phát hiện phụ thuộc ẩn?
- **Documentation:** mô tả điều kiện nào cố định và điều kiện nào vẫn phụ thuộc OS?

### 20.6. Bảng lựa chọn nhanh theo môi trường

| Môi trường | Cách đặt CWD | Cách đặt environment | Điểm phải nhớ |
| --- | --- | --- | --- |
| POSIX sh | `(cd "$dir" && command)` | `VAR=value command`, `env -i` khi có | Shell con vẫn dùng filesystem/OS thật |
| Bash | Subshell, `cd` có quote | Arrays, `export`, `env -i` | Không dựa vào `.bashrc`/PATH tình cờ |
| Python | `subprocess.run(cwd=dir)` | `env=mapping` | Không sửa `os.chdir` trong parallel tests |
| Node.js | `spawn(...,{cwd:dir})` | `env: mapping` | Không nhầm spawn thành completed |
| .NET | `ProcessStartInfo.WorkingDirectory` | `Environment` | Phiên bản .NET/native args khác nhau |
| PowerShell 7 | Child `ProcessStartInfo` | Process env map | `-NoProfile` không cô lập mọi config |
| PowerShell cùng session | `Push-Location`/`Pop-Location` | `$env:NAME` hoặc Environment API | Dùng `try/finally`, tránh concurrency |
| CMD/batch | `pushd`/`popd`, `cd /d` | `setlocal`/`set` | Parse `%VAR%`/`CALL` và exit semantics |
| CI runner | Step `working-directory` | Step/job `env` | Runner còn cấp env và toolchain riêng |
| Docker | Dockerfile `WORKDIR`, `--workdir` | `--env`, Compose environment | Host cwd khác container cwd |
| Kubernetes | Pod `workingDir` | Container `env` | `kubectl exec` là process bổ sung |
| SSH | `cd` ở remote shell/script | Remote launcher/env được cấp | Local cwd/env không tự truyền sang remote |

### 20.7. Một hợp đồng test ngắn để đưa vào repository

Bạn có thể mô tả bằng Markdown ngay trong tài liệu test của dự án:

```text
Test: verify-report-generation
Interpreter: /bin/sh in pinned Linux runner
CWD: unique per-case workspace, not script directory
Environment allowlist:
  APP_MODE=test
  PATH=/usr/bin:/bin
  HOME=<case>/home
  TMPDIR=<case>/tmp
  LC_ALL=C
  TZ=UTC
Input fixture: <case>/input.txt, UTF-8, deterministic content
Expected exit: 0 for success, 2 mode error, 3 missing input
Expected output: <case>/result.txt, byte-equal to input
Stdout/stderr: checked; secrets must not appear
Cleanup: only owned test workspace
Known gaps: actual clock, OS/kernel/filesystem, toolchain versions
```

Đây là **mẫu cấu trúc khái niệm**; những trường như `<case>` không phải đường dẫn literal để copy nguyên vào script. Người đọc phải biết **đường dẫn test được tạo ở đâu, do ai cấp và lúc nào dọn**.

## 21. Tổng kết: biến “chạy được” thành một kết quả kiểm thử có thể tái hiện

Một script shell phụ thuộc **CWD và environment của process khởi chạy**, không tự sử dụng thư mục chứa script hoặc các biến từ terminal người viết. Nếu test chỉ chạy trong một môi trường đang được cấu hình sẵn, kết quả có thể che giấu các phụ thuộc vào PATH, HOME, locale, file config hoặc fixture cũ.

Muốn kiểm thử có thể tái hiện, hãy:

1. **Chọn interpreter/executable và arguments tường minh.**
2. **Tạo workspace riêng** cho mỗi case và đặt working directory của child chính xác.
3. **Cấp environment theo allowlist**, gồm PATH/HOME/TMPDIR/locale/timezone nếu thực sự cần.
4. **Tạo fixture do test sở hữu**, không phụ thuộc file cá nhân hoặc dữ liệu production.
5. **Đo cả exit status, stdout/stderr và side effects**, bao gồm những case âm tính.
6. **Dọn tài nguyên test an toàn**, nhưng không tuyên bố cleanup luôn chạy được sau crash.

Bash có thể dùng subshell với `cd` và `env -i`; PowerShell có `ProcessStartInfo.WorkingDirectory`; Python dùng `subprocess.run(cwd=..., env=...)`; Node.js dùng `spawn(..., {cwd, env})`. CI, Docker, Kubernetes và SSH cũng có working directory và environment **ở những tầng khác nhau**, phải được xác định riêng.

**Quy tắc thực hành:** *Một lần chạy script đáng tin khi bạn có thể mô tả chính xác executable, argv, CWD, environment, fixture và kết quả mong đợi; sau đó tái tạo cùng điều kiện ở một process mới mà không dựa vào trạng thái ngẫu nhiên của terminal.* Đây là nền tảng để viết tự động hóa shell **an toàn, dễ kiểm tra và có khả năng tái hiện lỗi**.
