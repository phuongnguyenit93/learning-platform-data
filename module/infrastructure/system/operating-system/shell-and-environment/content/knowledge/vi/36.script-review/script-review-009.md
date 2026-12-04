# Kiểm tra khả năng chạy lại và chạy không tương tác

Một script có thể chạy đúng một lần khi developer ngồi trước terminal, nhưng thất bại khi CI gọi lại, khi job bị retry, khi chạy qua SSH hoặc khi stdin không còn là bàn phím. Một script khác có thể hoàn thành lần đầu nhưng mỗi lần chạy sau lại **tạo thêm thư mục, append trùng dữ liệu, gửi lại thông báo hoặc ghi đè kết quả**. Đây là hai câu hỏi quan trọng khi review script: **chạy lại có an toàn không, và chạy khi không có người trả lời prompt có được không?**

Trong chương **Đánh giá script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này trình bày cách review khả năng chạy lại (*idempotency/rerun safety*) và khả năng chạy không tương tác (*non-interactive execution*). Ta sẽ phân biệt trạng thái cuối với side effects, xây một script mẫu có thể chạy nhiều lần, kiểm soát prompt/stdin, xác định môi trường thực thi, thử dry-run, xử lý lỗi giữa chừng và thiết kế bộ kiểm thử lặp lại. Các ví dụ chính dùng **Bash**, có đối chiếu **PowerShell** và các shell khác.

> **An toàn khi thực hành:** Script mẫu chỉ bảo đảm một thư mục đích tồn tại; không xóa, đổi tên hoặc sửa nội dung file. Hãy dùng đường dẫn trong thư mục thử được phép. Không dùng `sudo`/Administrator chỉ để chạy ví dụ. Không đưa password, token hoặc dữ liệu thật vào argv, history hay logs. Những ví dụ có ghi file tạm/atomic replace được đánh dấu riêng; chỉ thử trong sandbox.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích idempotency bằng mô hình trạng thái \(f(f(S)) = f(S)\), và phân biệt nó với “chạy lại được” hoặc “không có side effects”.
- Review một script theo **trạng thái trước/sau**, số lần chạy, retries, interruption và concurrent executions.
- Nhận diện lệnh dễ tạo side effects lặp như append, increment, gửi email/API, tạo resource, publish và rotate credentials.
- Thiết kế script “ensure desired state” thay vì luôn thực hiện một hành động tạo mới.
- Xác định contract non-interactive: không chờ phím, prompt, GUI, password hoặc confirmation ngoài dự kiến.
- Phân biệt stdin là **dữ liệu pipeline** với stdin là **bàn phím/confirmation**.
- Biết giới hạn của TTY detection; không coi `[[ -t 0 ]]` là bằng chứng tuyệt đối về môi trường tương tác.
- Dùng `--no-input`, `--dry-run`, `--check` và `--yes` với ý nghĩa tách bạch.
- Kiểm soát `PATH`, working directory, locale, timezone, `umask`, environment và config dependencies.
- Xử lý file tạm, atomic replacement, lock và cleanup mà không làm lộ dữ liệu hoặc tạo race conditions.
- Thiết kế retry có idempotency key/transaction khi thao tác ngoài process.
- Kiểm thử lần chạy đầu, lần chạy thứ hai, sau lỗi giữa chừng, đồng thời và trong môi trường không có terminal.
- Review một script Bash/PowerShell theo checklist có thể áp dụng trong code review và CI.

## 2. Hai thuộc tính cần review riêng

### 2.1. Khả năng chạy lại (rerun safety)

Một script có thể được gọi nhiều lần vì:

- Người dùng chạy lại sau khi terminal bị đóng.
- CI retry một job sau lỗi mạng hoặc runner restart.
- Scheduler chạy cùng task mỗi ngày/giờ.
- Deployment tool reconcile trạng thái nhiều lần.
- Process bị kill sau khi đã làm một phần công việc.
- Người vận hành không biết lần trước đã hoàn thành hay chưa.

“Chạy lại được” có nghĩa script có cách xử lý **trạng thái đã tồn tại** và **tác động đã xảy ra**. Nó không tự động có nghĩa chạy lần hai không thay đổi gì.

### 2.2. Khả năng chạy không tương tác (non-interactive)

Một script non-interactive phải có thể hoàn tất hoặc thất bại **mà không cần con người trả lời**. Nó không được treo vô hạn chờ:

- `read`, `select`, `pause`, `Read-Host` hoặc input prompt.
- Confirmation của công cụ bên ngoài.
- Password/credential prompt.
- Host-key confirmation của SSH.
- GUI/browser sign-in hoặc dialog.
- Terminal editor như `vi`/`nano` mở ngoài ý muốn.

Non-interactive không đồng nghĩa “luôn tự đồng ý”. Nếu cần một lựa chọn hoặc quyền xác nhận mà caller chưa cung cấp, script nên **báo lỗi rõ ràng** và trả mã nonzero, thay vì đoán thay người dùng.

### 2.3. Ma trận phân biệt

| Script | Chạy lại an toàn? | Không tương tác? | Vì sao |
| --- | --- | --- | --- |
| `mkdir -p "$dir"` | Thường có về trạng thái thư mục | Có | Đảm bảo thư mục tồn tại, không hỏi |
| `printf '%s\n' x >> log` | Không | Có | Mỗi lần thêm một dòng mới |
| `count=$((count + 1))` lưu ra state | Không nếu chạy lại cùng job | Có | Mỗi lần tăng thêm một |
| `ensure-config` so nội dung rồi chỉ cập nhật khi khác | Có thể có | Có nếu không prompt | Reconcile desired state |
| `rm -i "$file"` | Có thể không có về state cuối | Không | Chờ xác nhận |
| Gửi email mỗi lần chạy | Không mặc định | Có thể | Mỗi retry gửi thêm một email |
| API `POST /resources` không idempotency key | Không mặc định | Có thể | Retry có thể tạo duplicate |
| `Read-Host` lấy tên môi trường | Chưa rõ | Không | Không có câu trả lời trong CI |

**Review cần hỏi cả hai:** Nếu gọi lại, kết quả và side effects ra sao? Nếu không có terminal/keyboard, script có tiếp tục với input đã định hay dừng có kiểm soát?

## 3. Idempotency là gì?

Gọi trạng thái hệ thống là \(S\), thao tác script thực hiện là \(f\). Một thao tác idempotent thỏa:

\[
f(f(S)) = f(S)
\]

Nghĩa là sau lần đầu đạt trạng thái mong muốn, chạy lại thao tác đó không làm **trạng thái đích** thay đổi thêm. Ví dụ `mkdir -p "$target"` bảo đảm thư mục tồn tại; nếu thư mục đã tồn tại, lần gọi tiếp theo vẫn để trạng thái “đã tồn tại”.

### 3.1. Idempotent không có nghĩa là không có bất kỳ side effect nào

Một lệnh đảm bảo thư mục tồn tại vẫn có thể:

- Ghi log “directory is present” mỗi lần.
- Tạo audit event.
- Cập nhật metric hoặc last-run timestamp.
- Kiểm tra quyền truy cập.

Những side effects đó có thể hợp lệ, nhưng cần phân biệt với **trạng thái tài nguyên** mà script quản lý. Vì vậy khi review, định nghĩa chính xác phần nào phải idempotent: file content, resource count, account membership, schema, deployment version hay toàn bộ observable effects.

### 3.2. Rerunnable khác idempotent

Một job có thể **chạy lại được** nhưng tạo thêm một bản report mới mỗi lần, vì report được đặt tên theo timestamp. Đây là rerunnable có chủ đích, nhưng không idempotent về số lượng reports. Một thao tác idempotent có thể vẫn khó chạy lại sau crash nếu trạng thái trung gian không được lưu hoặc không thể nhận biết.

### 3.3. Idempotency khác “exactly once”

Trong hệ thống phân tán, client có thể gửi request, server xử lý xong nhưng response bị mất. Client không biết server đã commit hay chưa; retry có thể tạo tác động lần hai. Chỉ nhìn exit code ở client không chứng minh request chỉ được thực thi đúng một lần.

Thiết kế phổ biến:

- Dùng **idempotency key** ổn định cho cùng một logical operation.
- Đặt unique constraint hoặc deduplication key ở nơi lưu state.
- Ghi nhận operation ID và kết quả để lần retry đọc lại kết quả cũ.
- Dùng transaction/atomic commit nếu hệ thống hỗ trợ.
- Xác minh postcondition trước khi retry một thao tác có side effects.

### 3.4. Các câu hỏi trạng thái

Trước khi review, hãy viết ra:

1. Trạng thái ban đầu hợp lệ là gì?
2. Trạng thái đích mong muốn là gì?
3. Script thay đổi những resource nào?
4. Khi trạng thái đã đúng, script có thể kết thúc mà không sửa thêm không?
5. Nếu bị dừng ở giữa, lần chạy sau nhận biết được phần nào đã hoàn thành không?
6. Nếu hai instance chạy cùng lúc, có tạo duplicate hoặc ghi đè lẫn nhau không?

## 4. Những thao tác thường không idempotent

| Mẫu lệnh/thao tác | Vì sao chạy lại có thể thay đổi thêm | Hướng review |
| --- | --- | --- |
| `>> file` | Append lặp nội dung | Tạo nội dung mong muốn rồi so sánh/replace |
| `count=$((count + 1))` | Mỗi lần tăng thêm | Ghi desired value hoặc dùng operation ID |
| `cp source target` | Ghi lại file, đổi timestamp/metadata | So nội dung trước, xử lý metadata có chủ đích |
| `touch file` | Cập nhật modification time | Chỉ touch khi cần |
| `POST /resource` | Retry có thể tạo resource mới | Idempotency key/unique identity |
| Gửi email/webhook | Retry gửi lại thông báo | Delivery key/deduplication ở receiver |
| `useradd` không kiểm tra | Có thể lỗi hoặc tạo duplicate logic | Kiểm tra desired state trước |
| `chmod`/`chown` | Có thể sửa metadata mỗi lần | Chỉ reconcile quyền cần thiết |
| Migration schema không có version | Áp dụng lặp có thể hỏng | Migration ledger, transactional migration |
| `git commit` trong automation | Có thể tạo commit lặp | Kiểm tra diff/state trước khi commit |
| `kubectl apply` | Có thể reconcile desired state, nhưng hooks/external controllers có side effects | Xem cả manifest, admission hooks và downstream |
| `rm -rf` | Xóa state, có thể không thể khôi phục | Xác minh target, giới hạn phạm vi, backup/approval |

### 4.1. Append khác replace

```bash
# Không idempotent: mỗi lần chạy thêm một bản ghi.
printf 'ready\n' >> status.log
```

Nếu cần một file chỉ chứa trạng thái hiện tại `ready`, append không phải thao tác phù hợp. Hãy xác định **desired content**, so sánh với nội dung hiện tại rồi thay thế an toàn khi khác. Nếu log cần giữ lịch sử, append là mục tiêu nghiệp vụ hợp lệ, nhưng mỗi event phải có **identity/deduplication** nếu retry có thể phát lại.

### 4.2. Tăng bộ đếm khác với đặt bộ đếm

```bash
# Không idempotent nếu job được retry:
counter=$((counter + 1))

# Ý tưởng idempotent hơn khi desired value đã biết:
counter=5
```

Đây chỉ là biến shell minh họa. Với state lưu trong database, thao tác “đặt bằng 5” cũng cần transaction/condition nếu nhiều writers đồng thời. Không lấy phép gán trong process làm bảo đảm cho distributed state.

### 4.3. Tạo tài nguyên cần identity ổn định

Nếu mỗi lần script gọi API để tạo một resource mới, retries có thể tạo nhiều resource. Đặt tên/ID ổn định hoặc dùng idempotency key ở server có thể giúp server nhận ra cùng logical operation. **Tên giống nhau không đủ** nếu API cho phép duplicate; cần đọc contract và kiểm tra uniqueness.

## 5. Thiết kế theo kiểu “ensure desired state”

Thay vì viết:

> “Mỗi lần chạy, hãy tạo một thư mục mới.”

Hãy mô tả:

> “Sau khi chạy thành công, thư mục đích phải tồn tại và là directory.”

Đây là kiểu tư duy *declarative/reconciliation*: kiểm tra trạng thái hiện tại, so với mong muốn, chỉ thực hiện thay đổi cần thiết.

### 5.1. Mô hình

```text
        Nhận desired state
                |
                v
      Kiểm tra current state
                |
       +--------+--------+
       |                 |
   Đã đúng             Chưa đúng
       |                 |
       v                 v
   Không đổi         Thực hiện change
       |                 |
       |                 v
       |           Kiểm tra lại
       |                 |
       +--------+--------+
                |
                v
       Report trạng thái rõ
```

### 5.2. Chỉ sửa khi khác

Với file cấu hình, cách làm có thể là:

1. Xây nội dung mong muốn từ input đã validate.
2. Đọc trạng thái hiện tại theo quyền phù hợp.
3. Nếu nội dung đã đúng, không ghi lại.
4. Nếu khác, ghi vào temporary file an toàn trong cùng filesystem.
5. Xác minh file tạm hoàn chỉnh.
6. Rename/replace atomically nếu nền tảng và filesystem hỗ trợ.
7. Kiểm tra lại postcondition.

Nhờ đó lần chạy thứ hai không nhất thiết đổi nội dung hoặc timestamp của file. Tuy nhiên atomic rename **không phải transaction cho nhiều file**, không bảo đảm durability sau mất điện nếu chưa flush đúng cách, và không ngăn hai writers cạnh tranh nếu thiếu locking.

### 5.3. `mkdir -p` là ví dụ dễ hiểu

```bash
mkdir -p -- "$target_dir"
```

Với target path hợp lệ, lệnh bảo đảm directory tồn tại và các parent directories cần thiết cũng tồn tại. Chạy lại không tạo thêm directory khác. Nhưng nó **không**:

- Đảm bảo permissions/owner hiện tại đúng với policy.
- Sửa permissions của một directory đã tồn tại.
- Giải quyết symlink hoặc path traversal theo mọi threat model.
- Thay thế lock khi nhiều writers cần cùng một tài nguyên.
- Đảm bảo path không bị đổi giữa lúc kiểm tra và lúc dùng.

### 5.4. Kiểm tra state trước không loại bỏ race

Pattern `if [[ ! -e $path ]]; then mkdir ...; fi` có một khoảng thời gian giữa **check** và **use**. Một process khác có thể tạo file/directory trong khoảng đó. Thường nên dùng operation có tính atomic/idempotent của hệ điều hành như `mkdir -p`, bắt lỗi nếu state cạnh tranh không phù hợp, rồi kiểm tra postcondition.

## 6. Bài thực hành Bash: script `ensure-dir.sh`

Ta xây một CLI nhỏ để bảo đảm một directory tồn tại. Nó nhận một path tường minh, không đọc stdin, không hỏi xác nhận và có `--dry-run`.

### 6.1. Hợp đồng

```text
ensure-dir.sh --path DIR [--dry-run]
ensure-dir.sh --help
```

| Đầu vào/trạng thái | Hành vi |
| --- | --- |
| `--path DIR` hợp lệ, directory chưa có | Tạo directory và parent directories |
| `--path DIR` đã là directory | Thành công, không thay đổi state |
| `--path` thiếu value hoặc value rỗng | stderr + exit `2` |
| Path đã tồn tại nhưng không phải directory | stderr + exit `2` |
| `--dry-run` và path chưa có | Không tạo gì; báo `would-create` |
| `--dry-run` và path đã có | Không thay đổi gì; báo `present` |
| Lỗi tạo directory (permission, filesystem, race...) | stderr + exit nonzero |
| `--help` | In usage, exit `0` |

**stdout** là một dòng trạng thái:

```text
status=present path=/example/work
```

Hoặc trong dry-run khi target chưa tồn tại:

```text
status=would-create path=/example/work
```

**stderr** chỉ dùng cho lỗi. Script không in progress/debug ra stdout. Nó không đọc tên path từ stdin, không gọi `read`, và không yêu cầu người dùng xác nhận.

### 6.2. Mã Bash đầy đủ

```bash
#!/usr/bin/env bash
# ensure-dir.sh - ensure one directory exists without prompting.

set -u

usage() {
    printf '%s\n' \
        'Usage: ensure-dir.sh --path DIR [--dry-run]' \
        '       ensure-dir.sh --help' \
        '' \
        'Ensures that DIR exists as a directory.' \
        'Does not read stdin or prompt for confirmation.'
}

usage_error() {
    printf 'error: %s\n' "$1" >&2
    return 2
}

main() {
    local target=''
    local dry_run=0

    while (( $# > 0 )); do
        case "$1" in
            -h|--help)
                usage
                return 0
                ;;
            --path)
                if (( $# < 2 )); then
                    usage_error '--path needs a value'
                    return 2
                fi
                target=$2
                shift 2
                ;;
            --path=*)
                target=${1#--path=}
                shift
                ;;
            --dry-run)
                dry_run=1
                shift
                ;;
            *)
                usage_error 'unknown argument'
                return 2
                ;;
        esac
    done

    if [[ -z $target ]]; then
        usage_error '--path must be non-empty'
        return 2
    fi

    if [[ $target == *[[:cntrl:]]* ]]; then
        usage_error '--path contains a control character'
        return 2
    fi

    # Treat an existing directory (including a symlink to one) as present.
    if [[ -d $target ]]; then
        printf 'status=present path=%s\n' "$target" || return 1
        return 0
    fi

    # A file or dangling symlink at the target path is not a directory.
    if [[ -e $target || -L $target ]]; then
        usage_error 'target exists and is not a directory'
        return 2
    fi

    if (( dry_run )); then
        printf 'status=would-create path=%s\n' "$target" || return 1
        return 0
    fi

    if command mkdir -p -- "$target"; then
        if [[ -d $target ]]; then
            printf 'status=present path=%s\n' "$target" || return 1
            return 0
        fi
    fi

    printf 'error: could not ensure directory exists\n' >&2
    return 1
}

main "$@"
```

### 6.3. Vì sao lần chạy thứ hai không tạo thêm tài nguyên?

Lần đầu, nếu target chưa có, `mkdir -p` tạo target và parent directories cần thiết. Lần hai, `[[ -d $target ]]` đúng nên script trả `status=present` **trước khi gọi `mkdir`**. Desired state là “directory tồn tại”; script không tạo một tên mới hoặc append record vào file.

### 6.4. Idempotency của ví dụ có phạm vi cụ thể

Script bảo đảm **state directory tồn tại**. Nó không bảo đảm owner, permissions, ACL, mount options hoặc nội dung directory đạt một policy nào. Nếu những thuộc tính đó thuộc desired state, phải bổ sung kiểm tra và reconciliation có chủ đích; không nên gọi ví dụ này là idempotent cho toàn bộ cấu hình filesystem.

### 6.5. Tại sao target đã tồn tại nhưng là file thì lỗi?

Nếu path đã tồn tại như một regular file, script không tự xóa hoặc đổi tên file để “nhường chỗ”. Nó báo lỗi usage/state conflict. Đây là nguyên tắc review tốt: **không tự sửa một trạng thái xung đột bằng thao tác phá hủy** khi caller chưa yêu cầu.

### 6.6. Dry-run không phải là kiểm tra khả năng tạo chắc chắn

`--dry-run` chỉ báo hành động dự kiến tại thời điểm kiểm tra. Nó không chứng minh:

- Người chạy có quyền ghi vào parent directory.
- Filesystem còn dung lượng/inode.
- Path vẫn chưa bị process khác tạo trước lúc thực thi thật.
- ACL, symlink, mount hoặc security policy sẽ cho phép thao tác.

Giữa dry-run và execution có thể có **race**. Hãy coi dry-run là công cụ xem trước, không phải transaction hoặc reservation.

## 7. Thử chạy hai lần và xác minh state

Lưu code phần 6 thành `ensure-dir.sh` trong thư mục thực hành riêng, hoặc chạy code trong một shell test tách biệt. Ví dụ sau giả định Git Bash/Linux/WSL có `mktemp`, `mkdir`, `rmdir`.

### 7.1. Chạy dry-run trước

```bash
base=$(mktemp -d) || exit 1
target="$base/work/ready"

bash ./ensure-dir.sh --path "$target" --dry-run
```

Kỳ vọng `status=would-create ...`; sau đó:

```bash
if [[ -d $target ]]; then
    printf 'FAIL: dry-run changed filesystem\n' >&2
else
    printf 'PASS: dry-run left target absent\n'
fi
```

### 7.2. Chạy thật hai lần

```bash
bash ./ensure-dir.sh --path "$target"
first_status=$?

bash ./ensure-dir.sh --path "$target"
second_status=$?

printf 'first=%s second=%s exists=%s\n' \
    "$first_status" "$second_status" "$([[ -d $target ]] && printf yes || printf no)"
```

Kỳ vọng hai exit statuses đều `0`, directory tồn tại và cả hai lần đều in `status=present`. Đây là kiểm thử **rerun safety**. Với script thực tế, còn cần so các thuộc tính quan trọng khác chứ không chỉ `-d`.

### 7.3. Cleanup đúng resource test

Khi đã hoàn tất và chắc chắn target chỉ chứa directory rỗng do bài thử tạo:

```bash
rmdir "$target" "$base/work" "$base"
```

`rmdir` chỉ xóa directory rỗng; nếu có dữ liệu hoặc trạng thái khác, lệnh sẽ báo lỗi thay vì xóa đệ quy. Không thay nó bằng `rm -rf "$base"` nếu không cần thiết. Trong CI, dùng test fixture directory riêng và cleanup được harness quản lý.

### 7.4. Kiểm tra no-input

Một lời gọi không tương tác có thể redirect stdin:

```bash
bash ./ensure-dir.sh --path "$target" </dev/null
```

Script không đọc stdin nên không cần keyboard input. Đây là phép kiểm tra quan trọng hơn việc chỉ nhìn terminal: khi stdin bị đóng, script vẫn phải hoàn tất theo contract hoặc báo lỗi, không chờ `read`.

### 7.5. Không coi lần chạy hai lần là đủ

Hai lần liên tiếp mới kiểm tra được một phần idempotency. Còn phải xem:

- Lần đầu thành công nhưng caller mất response.
- Process bị dừng sau khi tạo parent nhưng trước khi tạo target.
- Hai instances chạy đồng thời.
- Target đổi từ directory sang file/symlink giữa các lần.
- Quyền của parent thay đổi.
- Retry chạy với working directory khác nếu path tương đối.

## 8. Kiểm tra non-interactive execution

### 8.1. Quy tắc mặc định: script không hỏi

Một CLI dành cho automation nên:

- Nhận mọi lựa chọn bắt buộc qua arguments/config đã định.
- Có defaults được tài liệu hóa và ổn định.
- Nếu thiếu input bắt buộc, báo lỗi và trả nonzero.
- Không gọi prompt ngầm.
- Không chờ stdin nếu hợp đồng không khai báo stdin là input data.
- Ghi rõ external commands nào có thể tự hỏi hoặc mở editor.

### 8.2. `stdin` có thể là dữ liệu, không phải terminal

Ví dụ:

```bash
producer | ./process-items.sh
```

Trong trường hợp này stdin là **data stream**. Nếu script dùng `read -p 'Continue?'` để hỏi xác nhận, nó sẽ đọc mất dòng dữ liệu đầu tiên hoặc treo khi pipe không còn input. Không dùng cùng một stream vừa làm data input vừa làm interactive confirmation channel.

Nếu một chương trình thật sự có interactive mode, cần một giao thức riêng để lấy input (terminal/device/API) và phải cho phép caller chọn rõ mode đó. Với non-interactive mode, **không đọc từ terminal**.

### 8.3. `[[ -t 0 ]]` chỉ là một tín hiệu

Trong Bash:

```bash
if [[ -t 0 ]]; then
    printf 'stdin is attached to a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

Điều này cho biết file descriptor `0` có gắn với terminal theo cách kiểm tra hiện tại hay không. Nó không chứng minh người dùng đang sẵn sàng trả lời, có thể nhìn thấy prompt, hoặc không có CI pseudo-terminal. Ngược lại, stdin có thể là pipe dữ liệu nhưng process vẫn có một controlling terminal riêng.

**Không dùng TTY detection để tự động chuyển sang destructive auto-confirm.** Nếu script cần input và stdin không phải terminal, báo lỗi với hướng dẫn truyền tham số rõ ràng.

### 8.4. Không dùng `read` để hỏi trong đường chạy unattended

```bash
# PHẢN DIỆN cho script CI:
read -r -p 'Continue? [y/N] ' answer
```

Trong terminal tương tác, lệnh này có thể chờ người dùng. Trong CI, cron hoặc SSH không cấp terminal, nó có thể đọc EOF, nhận giá trị rỗng hoặc treo tùy cách dùng. Thay bằng **explicit option** như `--dry-run`, `--no-input` hoặc config có giá trị được validate; nếu caller không cung cấp quyết định bắt buộc thì trả lỗi.

### 8.5. Nếu stdin là dữ liệu, dùng `read` chỉ trong contract dữ liệu

Một script xử lý line stream có thể dùng:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '%s\n' "$line"
done
```

Đây là **data processing**, không phải prompt. Nếu cần giữ bytes/NUL hoặc dòng cực dài, shell text `read` không phải binary protocol; dùng công cụ/API phù hợp. Không chèn confirmation prompts vào giữa pipeline dữ liệu.

## 9. Thiết kế chế độ non-interactive rõ ràng

### 9.1. `--no-input` không đồng nghĩa `--yes`

Hai lựa chọn này thường bị gộp nhầm:

| Option | Ý nghĩa hợp lý |
| --- | --- |
| `--no-input` | Không đọc prompt/terminal; nếu thiếu quyết định bắt buộc thì fail rõ |
| `--yes` | Caller chủ động chấp thuận **một nhóm hành động đã mô tả** |
| `--force` | Thường bỏ qua một số guardrails; phải có semantics riêng và rủi ro cao |
| `--dry-run` | Chỉ trình bày kế hoạch, không áp dụng thay đổi được kiểm soát |
| `--check` | Kiểm tra trạng thái/điều kiện, không nhất thiết in kế hoạch thay đổi |

`--no-input` giúp job không treo. Nó **không** tự cấp quyền cho thao tác phá hủy. `--yes` chỉ nên áp dụng khi caller đã biết chính xác hành động và scope; không nên biến thành “tự đồng ý mọi câu hỏi của mọi tool con”.

### 9.2. Default an toàn khi thiếu thông tin

Nếu một thao tác cần tên môi trường, account, region hoặc xác nhận, script nên:

1. Đọc giá trị từ option/config/environment có precedence được tài liệu hóa.
2. Validate giá trị trước khi thực hiện.
3. Nếu thiếu và non-interactive, in message trên stderr chỉ rõ option cần truyền.
4. Trả mã nonzero ổn định.

Không tự chọn `production`, `default account` hoặc `yes` chỉ để CI không bị treo.

### 9.3. TTY detection để chọn thông báo, không để đoán quyết định

Một CLI có thể phát hiện terminal để trình bày usage/color hoặc đưa ra lời khuyên:

```bash
if [[ -t 0 ]]; then
    interactive_hint=yes
else
    interactive_hint=no
fi
```

Nhưng **policy vẫn phải explicit**. Nếu chương trình cần quyết định, caller truyền `--environment staging` hoặc `--no-input`; đừng coi `interactive_hint=yes` là permission để tự động xác nhận.

### 9.4. `CI=true` không phải một chuẩn duy nhất

Nhiều CI providers đặt environment variable như `CI`, nhưng tên/giá trị và semantics không đồng nhất. Một script có thể dùng nó như **hint** để chọn diagnostics, nhưng không nên phụ thuộc duy nhất vào biến này để ngăn prompt. Hãy có option/contract riêng và test bằng stdin đã đóng.

### 9.5. Tránh prompt từ công cụ bên ngoài

Một script không có `read` vẫn có thể treo vì child process. Ví dụ trên Git:

```bash
GIT_TERMINAL_PROMPT=0 git fetch
```

Biến này yêu cầu Git không dùng terminal prompt để hỏi credentials; nếu credential không có sẵn, thao tác sẽ thất bại thay vì chờ input. Với SSH:

```bash
ssh -o BatchMode=yes example-host true
```

`BatchMode=yes` tắt các prompts tương tác của SSH client; key/host trust cần được cấu hình trước. Nó không tự cài host key hoặc cấp quyền truy cập. Với sudo:

```bash
sudo -n some-command
```

`-n` yêu cầu sudo không prompt và fail nếu cần xác thực tương tác. Không dùng `sudo -S` để lén đọc password từ stdin nếu chưa có một thiết kế credential channel được phê duyệt.

Các ví dụ trên phụ thuộc tool/OS và quyền thực tế; không chạy trên production chỉ để kiểm thử. Mục tiêu là **fail fast khi không có credential/config cần thiết**, không tự vượt qua security boundary.

### 9.6. Editor, pager và browser cũng là tương tác

Git, package managers, cloud CLIs và tools khác có thể mở editor/pager/browser. Review các biến như `GIT_EDITOR`, `GIT_PAGER`, `PAGER`, `BROWSER` và flags `--no-pager`/`--no-edit` khi tool hỗ trợ. Đừng đặt chúng global trong profile chỉ để sửa một job; scope chúng ở invocation cần thiết và kiểm tra đúng version.

### 9.7. `stdin` đóng không phải là lỗi duy nhất

Script có thể vẫn nhận input qua environment, file config, socket, secret manager hoặc GUI dù stdin là `/dev/null`. Test non-interactive cần kiểm tra **mọi đường lấy input**, không chỉ `read`. Ngược lại, script xử lý stdin data phải tiếp tục đọc stream nếu contract yêu cầu, kể cả stdin không phải TTY.

## 10. Environment và working directory có ảnh hưởng tới khả năng chạy lại

Một script trông idempotent có thể không còn như vậy khi chạy với **cwd, PATH hoặc config khác**.

### 10.1. Relative path phụ thuộc CWD

```bash
mkdir -p -- ./output/cache
```

Đường dẫn này tương đối với **working directory hiện tại**, không nhất thiết là thư mục chứa script. Nếu lần chạy đầu ở `/workspace/project` và retry ở `/workspace`, script có thể tạo một `output/cache` khác. Review cần xác định path được tính từ cwd, từ vị trí script hay từ một config root tường minh.

### 10.2. PATH có thể chọn executable khác

Một script gọi:

```bash
mkdir -p -- "$target"
```

được resolve qua command lookup. Alias/function/PATH entry khác nhau có thể làm cùng source text chạy utility khác. Dùng `command mkdir` tránh shell function tên `mkdir`, nhưng vẫn dựa vào PATH. Với môi trường kiểm soát, xác minh dependency/version; không hardcode đường dẫn executable tùy tiện nếu platform portability là yêu cầu.

### 10.3. Những environment inputs cần ghi trong contract

| Input | Ảnh hưởng |
| --- | --- |
| `PATH` | Executable được tìm thấy và phiên bản được gọi |
| `HOME` | User config/cache/credential locations |
| `LANG`, `LC_ALL` | Encoding, sort, parsing và thông báo lỗi |
| `TZ` | Timestamps, lịch và ngày chạy |
| `umask` | Permissions mặc định của files/directories mới |
| CWD | Relative paths và file discovery |
| Shell options | `errexit`, `nounset`, globbing, pipefail |
| Config/profile | Aliases, functions, defaults và credentials |
| User/group/ACL | Quyền đọc, ghi, tạo và xóa |

Không dump toàn bộ environment vào log để chẩn đoán. Chỉ ghi các **tên/giá trị không nhạy cảm cần thiết**, hoặc xác nhận biến đã được cấu hình mà không in credential.

### 10.4. Locale và timezone cần ổn định

Nếu script so chuỗi, sort hoặc parse số/ngày, locale có thể làm kết quả thay đổi. Nếu dữ liệu cần format máy đọc, dùng định dạng không phụ thuộc locale hoặc đặt locale ở **scope process** theo contract. Không giả định `date`, `sort`, `awk` có cùng extensions/format trên mọi OS.

### 10.5. Umask và quyền của artifacts

`umask` có thể làm file tạm/artifact được tạo với permissions khác giữa developer machine và CI. Với dữ liệu nhạy cảm, đặt umask hẹp **trước khi tạo file**, và kiểm tra ACL/owner theo nền tảng. Đừng chỉ `chmod` sau khi file đã chứa secret nếu có khoảng thời gian file mở rộng quyền.

### 10.6. Đừng tự động `source` profile để “đồng bộ môi trường”

Profile có thể chứa aliases, prompt, interactive code, network calls hoặc secret loading. Script automation nên nhận dependency rõ ràng từ launcher/config thay vì source profile của người dùng. Khi cần environment cố định, xây allowlist biến và pin runtime/tool versions theo hệ thống triển khai.

## 11. Dry-run, check mode và preview

### 11.1. Ba chế độ có ý nghĩa khác nhau

- **Dry-run:** mô tả các thay đổi dự kiến, không thực hiện những thay đổi đó.
- **Check:** xác minh trạng thái hiện tại có đáp ứng policy không; có thể trả nonzero nếu lệch.
- **Apply:** thực hiện reconciliation để đạt trạng thái đích.

Không nên dùng một option `--dry-run` nhưng vẫn gửi API, tạo cloud resources hoặc sửa file tạm ở vị trí công khai mà không nói rõ. Những thao tác đọc cần thiết cho preview có thể vẫn xảy ra; hãy mô tả phạm vi chính xác.

### 11.2. Preview cần phản ánh cùng logic với apply

Nếu dry-run và apply dùng hai nhánh logic khác nhau, kế hoạch hiển thị có thể không giống hành động thật. Tốt hơn là:

1. Tạo một **plan** từ current state và desired state.
2. Render plan cho dry-run.
3. Apply chính plan đó hoặc tái xác minh preconditions ngay trước apply.
4. Kiểm tra postconditions sau apply.

Với hệ thống thay đổi nhanh, plan có thể stale; cần optimistic concurrency/version check hoặc lock phù hợp.

### 11.3. Dry-run không được giả vờ thành công apply

Một CLI nên ghi rõ `status=would-create`/`would-update` thay vì `status=done`. Nếu CI đang cần đảm bảo trạng thái đã tồn tại, dry-run **không thể** thay thế apply hoặc check. Exit status của dry-run nên được định nghĩa riêng: “plan hợp lệ” không có nghĩa resource đã được tạo.

### 11.4. `--force` không phải dry-run ngược

`--force` thường bỏ qua guardrails như overwrite/confirmation; nó không có nghĩa “thực hiện plan”. Review mọi force flag theo từng thao tác: resource nào bị overwrite, có backup không, target có được xác minh không, và caller có quyền đó không. Tránh `--force` toàn cục cho script có nhiều side effects khác nhau.

### 11.5. Test dry-run bằng postcondition

Không chỉ kiểm tra stdout có chữ `would-create`. Hãy xác minh:

- Target vẫn chưa tồn tại sau dry-run.
- File/metadata không bị đổi.
- Không có external API call/write event.
- Không có prompt hoặc credential request ngoài dự kiến.
- Plan phản ánh đúng current state tại thời điểm test.

## 12. File tạm, atomic replace và cleanup

### 12.1. Tránh ghi đè file đích theo từng phần

Mẫu dễ gây partial state:

```bash
# RỦI RO: process bị dừng giữa chừng có thể để file đích bị cắt cụt.
printf '%s\n' "$desired_content" > "$destination"
```

Shell mở/truncate file trước khi ghi. Nếu disk đầy, process bị kill hoặc ghi lỗi, file đích có thể chỉ còn một phần nội dung.

### 12.2. Ghi file tạm trong cùng directory rồi rename

Mẫu dưới đây minh họa ý tưởng cập nhật **một file văn bản**. Chỉ dùng trong thư mục test được phép; nó có tác dụng ghi file khi được gọi:

```bash
write_if_changed() (
    set -u
    local destination=$1
    local desired_content=$2
    local directory
    local temporary

    directory=${destination%/*}
    [[ $directory == "$destination" ]] && directory=.

    if [[ ! -d $directory ]]; then
        printf 'error: parent directory does not exist\n' >&2
        exit 2
    fi

    if [[ -L $destination ]]; then
        printf 'error: refusing to replace a symbolic link\n' >&2
        exit 2
    fi

    umask 077
    temporary=$(mktemp "$directory/.write.tmp.XXXXXX") || exit 1
    trap 'rm -f -- "$temporary"' EXIT

    printf '%s\n' "$desired_content" > "$temporary" || exit 1

    if [[ -f $destination ]] && cmp -s "$temporary" "$destination"; then
        exit 0
    fi

    mv -f -- "$temporary" "$destination" || exit 1
    trap - EXIT
)
```

### 12.3. Vì sao temporary file ở cùng filesystem?

Rename trên cùng filesystem thường có semantics **atomic visibility**: observer thấy file cũ hoặc file mới, không thấy nửa file đang được copy. Nếu temp nằm ở filesystem khác, `mv` có thể phải copy rồi unlink, không còn bảo đảm atomic rename như mong đợi. Network filesystems và một số storage layers có semantics riêng; cần kiểm tra tài liệu nền tảng.

### 12.4. So sánh trước khi replace

Nếu file đích đã có đúng nội dung, function thoát mà không rename file tạm lên đích. Điều đó giữ nguyên modification time/metadata của file đích. Nó không có nghĩa file tạm chưa được tạo; cleanup trap xóa temp khi function thoát.

### 12.5. Quyền file sau atomic replacement

`umask 077` cùng `mktemp` thường tạo file tạm chỉ user hiện tại đọc/ghi được trên Unix-like systems. Khi rename, file mới kế thừa mode/owner của temp, **không tự giữ** ACL/owner/permissions của file cũ. Nếu đích cần permissions khác, phải xác định policy và set/verify trên temp trước khi publish. Không để secret xuất hiện trong temp có quyền rộng rồi mới siết lại.

### 12.6. Atomic rename không phải transaction hoàn chỉnh

- Không tự cập nhật atomic nhiều file cùng lúc.
- Không tự rollback side effects đã gửi qua network/API.
- Không đảm bảo dữ liệu đã durable qua mất điện nếu chưa xử lý flush/fsync theo yêu cầu.
- Không ngăn hai process cùng replace file; cần lock hoặc version check.
- Không thay thế kiểm tra symlink, parent directory và quyền.

### 12.7. Cleanup khi script bị dừng

`trap` giúp dọn temp khi shell kết thúc bình thường hoặc nhận một số signals:

```bash
temporary=''
cleanup() {
    if [[ -n $temporary ]]; then
        rm -f -- "$temporary"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
```

Đoạn này là **mẫu cleanup**, không phải đảm bảo mọi signal/kill đều được xử lý. `SIGKILL`, mất nguồn, kernel crash hoặc filesystem failure không cho script chạy trap. Vì vậy lần chạy sau vẫn phải nhận diện và xử lý temp files cũ theo **naming, owner, age, lock và policy**; đừng xóa mọi file trông giống temp một cách mù quáng.

## 13. Lock và chạy đồng thời

Idempotency khi chạy tuần tự chưa chứng minh an toàn khi **hai instances chạy cùng lúc**. Cả hai có thể cùng thấy target chưa có rồi cùng cập nhật, hoặc cùng gửi một request.

### 13.1. Check-then-act có race

```text
Process A: kiểm tra resource chưa tồn tại
Process B: kiểm tra resource chưa tồn tại
Process A: tạo resource
Process B: tạo resource lần nữa
```

Một `if` trước command không phải lock. Dùng operation atomic, unique constraint, optimistic concurrency/version hoặc locking được hỗ trợ ở nơi quản lý state.

### 13.2. `flock` trên Linux/Unix khi có hỗ trợ

```bash
# Ví dụ minh họa; cần parent directory/lock path được quản lý đúng.
exec 9>"/var/lock/example-job.lock"
if ! flock -n 9; then
    printf 'error: another instance is running\n' >&2
    exit 75
fi

# Critical section: thao tác đã được kiểm tra và có thể chạy lại.
```

`flock` không phải POSIX builtin và không có sẵn trên mọi OS/filesystem. Lock được giữ qua file descriptor; **sự tồn tại của lock file không chứng minh lock đang được giữ**. Không xóa lock file bừa bãi sau khi dùng, vì process khác có thể đang lock inode đó.

### 13.3. Lock directory

`mkdir "$lockdir"` có thể dùng như một primitive tạo lock directory nguyên tử trên một số filesystem. Nhưng process crash có thể để lại lock directory stale; PID có thể được tái sử dụng; host khác có thể không chia sẻ cùng PID namespace. Cần owner metadata, timeout, stale-lock policy và quy trình xử lý có kiểm soát.

### 13.4. Lock phải bao quanh đúng phần state

Nếu lock chỉ bao quanh bước check mà không bao quanh update, race vẫn tồn tại. Nếu lock quá rộng, job có thể serialize không cần thiết. Đặt lock theo **resource/operation identity**, giữ trong suốt transaction quan trọng và giải phóng tự động khi process kết thúc nếu primitive hỗ trợ.

### 13.5. Distributed lock có thêm giả định

Lock trong một host không bảo vệ hai hosts. Distributed locks phụ thuộc clock/lease/consensus, timeout và failure detection. Nếu hệ thống có thể dùng **unique constraint, compare-and-swap, transaction hoặc idempotency key tại service owner**, các cơ chế đó thường có semantics gần state hơn là tự dựng lock bằng file.

## 14. Retry, interruption và trạng thái một phần

### 14.1. Retry chỉ an toàn khi biết điều gì đã xảy ra

Giả sử script gửi request tạo resource, server commit nhưng response bị timeout. Client nhận timeout không biết request đã commit chưa. Nếu retry với request mới, có thể tạo duplicate.

Trước khi retry:

1. Xác định thao tác có idempotent không.
2. Có operation ID/idempotency key ổn định không?
3. Có cách đọc trạng thái server để xác minh postcondition không?
4. Nếu kết quả không rõ, hành động tiếp theo có thể gây duplicate hay mất dữ liệu không?
5. Backoff/retry policy có giới hạn số lần và thời gian không?

### 14.2. Idempotency key phải ổn định cho cùng một logical operation

Nếu mỗi retry tạo UUID mới, server coi đó là operation mới. Key phải được tạo từ **identity của công việc** (job/run/resource/operation) và giữ qua retry; tránh dùng raw secrets hoặc dữ liệu cá nhân trong key. Server cần lưu key, scope, kết quả và retention phù hợp.

### 14.3. Không retry mọi mã lỗi

| Nhóm kết quả | Xử lý thường phù hợp |
| --- | --- |
| Validation/usage error | Không retry; sửa input |
| Authentication/authorization error | Không retry vô hạn; sửa credential/quyền |
| Rate limit/transient network | Có thể retry theo hướng dẫn server, backoff và jitter |
| Timeout sau request có side effect | Kiểm tra operation ID/state trước retry |
| Disk full/permission | Thường không retry ngay; khắc phục điều kiện |
| Conflict/concurrent update | Đọc state/version rồi quyết định retry |
| User cancellation | Không tự retry |

Mã thoát cụ thể thuộc contract của chương trình; không giả định `1` luôn transient hoặc `2` luôn permanent ở mọi tool.

### 14.4. Backoff có giới hạn

Một retry loop nên có:

- Số lần tối đa hoặc deadline.
- Exponential backoff có jitter khi nhiều clients cùng retry.
- Phân loại lỗi có thể retry.
- Idempotency/deduplication cho side effects.
- Log operation ID và attempt number, không log secrets.
- Cleanup/cancel child processes khi hết deadline.

Retry vô hạn có thể tạo load storm và kéo dài outage.

### 14.5. Interrupted giữa các bước

Một script nhiều bước nên có state/marker đủ để biết bước nào hoàn tất. Nhưng marker phải được cập nhật **sau** khi bước thực sự commit; nếu ghi marker trước, crash có thể làm lần sau tưởng đã xong. Nếu ghi marker sau, crash giữa commit và marker có thể làm lặp bước; cần transaction, idempotency key hoặc reconciliation để giải quyết cửa sổ đó.

### 14.6. `trap` không xử lý mọi dạng dừng

`trap` có thể cleanup khi nhận `INT`/`TERM` tùy shell/context. `SIGKILL`, máy tắt, process bị kill bởi OOM hoặc runtime crash không chạy cleanup. Hãy thiết kế để **stale state có thể được nhận diện và phục hồi**, thay vì giả định trap luôn được gọi.

## 15. PowerShell: `-WhatIf`, `ShouldProcess` và chạy không prompt

PowerShell có mô hình chuẩn để function/cmdlet mô tả thao tác thay đổi: `SupportsShouldProcess` và `$PSCmdlet.ShouldProcess()`.

### 15.1. Function bảo đảm directory tồn tại

```powershell
function Ensure-Directory {
    [CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string] $Path
    )

    if (Test-Path -LiteralPath $Path) {
        if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
            throw [System.IO.IOException]::new(
                'Target exists but is not a directory.'
            )
        }
        "status=present path=$Path"
        return
    }

    if ($PSCmdlet.ShouldProcess($Path, 'Create directory')) {
        New-Item -ItemType Directory -Path $Path -Force -ErrorAction Stop |
            Out-Null
        "status=present path=$Path"
    }
    else {
        "status=would-create path=$Path"
    }
}
```

Đây là function PowerShell chạy trong session hiện tại. `New-Item -Force` được gọi chỉ sau `ShouldProcess`; `-WhatIf` làm function báo dự kiến mà không tạo directory. `Out-Null` ngăn object của `New-Item` đi vào success output và làm hỏng output contract.

### 15.2. Thử `-WhatIf` rồi chạy thật hai lần

```powershell
$target = Join-Path ([System.IO.Path]::GetTempPath()) 'demo-rerun-parent\ready'

Ensure-Directory -Path $target -WhatIf
Test-Path -LiteralPath $target

Ensure-Directory -Path $target
Ensure-Directory -Path $target
```

Kết quả dự kiến:

- Lần `-WhatIf`: báo `would-create`; `Test-Path` trả `$false` nếu target chưa có.
- Lần apply đầu: tạo directory và báo `present`.
- Lần apply sau: không tạo resource mới, vẫn báo `present`.

**Lưu ý:** Đoạn thử dùng một tên dưới temp directory. Nếu tên đó đã được dùng trước đó, hãy chọn tên test riêng thay vì xóa target không rõ nguồn gốc. `-WhatIf` là preview, không tự bảo đảm apply sẽ thành công.

### 15.3. `-Confirm` có thể tạo prompt

`SupportsShouldProcess` hỗ trợ `-Confirm`, vì vậy người gọi có thể yêu cầu confirmation. Trong job unattended, không truyền `-Confirm` và thiết kế function/entrypoint sao cho không cần prompt. `-WhatIf` là chế độ preview. Đừng tắt `ConfirmImpact` hoặc bỏ qua `ShouldProcess` chỉ để che cảnh báo cho một hành động phá hủy.

### 15.4. PowerShell non-interactive invocation

Một script có thể được gọi từ automation bằng `pwsh -NoProfile -NonInteractive -File ...` trên PowerShell 7, hoặc `powershell.exe -NoProfile -NonInteractive -File ...` trên Windows PowerShell. Kiểm tra executable/version thực tế và flags được hỗ trợ. `-NonInteractive` khiến những lời gọi cần tương tác không thể tiếp tục như một phiên người dùng bình thường; nó không tự cung cấp missing parameters.

### 15.5. Error handling và exit status ở entrypoint

Trong PowerShell, function thư viện có thể `throw`; entrypoint `.ps1` chuyển lỗi thành exit code có hợp đồng:

```powershell
try {
    Ensure-Directory -Path $Path
    exit 0
}
catch [System.ArgumentException] {
    [Console]::Error.WriteLine('error: invalid input')
    exit 2
}
catch {
    [Console]::Error.WriteLine('error: operation failed')
    exit 1
}
```

Đây là **mẫu cấu trúc entrypoint**, cần khai báo `$Path`/parse parameters phù hợp trước khi dùng. `exit` kết thúc process/script host; không chạy trong interactive session nếu không muốn kết thúc phiên. Với PowerShell object pipelines, đừng nhầm success output stream với native stdout bytes.

### 15.6. `-Force` không đồng nghĩa `-WhatIf`

`-Force` thay đổi cách cmdlet xử lý một số điều kiện/confirmation; nó không tự preview. `-WhatIf` yêu cầu mô tả thay đổi nhưng không áp dụng. Khi review, phân biệt rõ từng switch và đọc help của cmdlet cụ thể; semantics không đồng nhất cho mọi lệnh.

## 16. Checklist review theo từng lớp

### 16.1. Inputs và defaults

- Mọi input bắt buộc đã có option/config rõ chưa?
- Unset khác empty string thế nào?
- Precedence giữa CLI, environment, config file và default được tài liệu hóa chưa?
- Input có giới hạn kích thước, encoding, path traversal và control characters phù hợp không?
- Khi thiếu input trong non-interactive mode, script **fail fast** hay đang prompt?

### 16.2. Side effects và rerun

- Liệt kê file, directory, account, resource, API, message, database mà script có thể thay đổi.
- Với mỗi side effect, xác định identity và desired state.
- Lần chạy thứ hai có tạo duplicate/append/increment/update timestamp không?
- Nếu process crash sau một bước, lần chạy sau nhận biết và reconcile thế nào?
- Retry có dùng operation ID/idempotency key/transaction không?
- Hai instances chạy cùng lúc có race hoặc overwrite không?
- Nếu cần lock, lock có scope đúng và xử lý stale state không?

### 16.3. Non-interactive behavior

- Có `read`, `select`, `Read-Host`, `pause`, editor, pager hoặc browser dialog không?
- Child tools có thể prompt credentials, host key, confirmation hoặc package configuration không?
- Stdin là data stream hay input tương tác? Có bị đọc nhầm không?
- `--no-input` có được thực thi ở mọi đường gọi không?
- `--yes` có scope hẹp, rõ ràng và do caller chủ động truyền không?
- Khi thiếu quyết định bắt buộc, script có trả mã lỗi và message đủ rõ không?

### 16.4. Outputs và observability

- Stdout có schema ổn định, không chứa progress/debug?
- Stderr có diagnostics, không lẫn dữ liệu?
- Exit statuses có được tài liệu hóa và kiểm tra ngay sau command?
- Log có operation ID, attempt, stage và resource identity nhưng không chứa secrets?
- Dry-run có nói rõ `would-*` thay vì giả vờ đã apply?

### 16.5. Runtime và environment

- Interpreter/version có rõ không?
- PATH/CWD/config/profile có tạo dependency ẩn không?
- Locale/timezone/umask có ảnh hưởng output hoặc permissions không?
- Permissions/ACL/identity có đúng least privilege không?
- Script có chạy trong environment sạch hoặc CI runner tương ứng không?

### 16.6. Recovery và cleanup

- Temp files, locks, child processes và file descriptors có được cleanup không?
- Nếu cleanup không chạy (SIGKILL/crash), lần sau xử lý stale state ra sao?
- Partial outputs có được publish không?
- Retry có thể nhân đôi side effects không?
- Có rollback/compensation hoặc quy trình khôi phục khi bước cuối thất bại không?

## 17. Quy trình review có thể tái lập

### 17.1. Static review

Đọc script từ đầu đến cuối, đánh dấu:

1. Entry point, interpreter, version và options.
2. Nguồn input: argv, stdin, environment, config, network.
3. Tất cả commands tạo/sửa/xóa/gửi/commit.
4. Prompt và external tools có thể tương tác.
5. Exit points, `set -e`, `pipefail`, traps và error handlers.
6. Temporary paths, lock files, background processes.
7. Output channels và log fields.

Search từ khóa `read`, `select`, `Read-Host`, `pause`, `>>`, `touch`, `mkdir`, `rm`, `mv`, `cp`, `curl`, `ssh`, `sudo`, `git`, `trap`, `flock`, `eval` có thể giúp định hướng, nhưng **không thay thế đọc luồng điều khiển**. Một function có tên khác vẫn có thể gọi prompt hoặc side effect.

### 17.2. Test trong fixture riêng

- Dùng temp directory do test tạo và sở hữu.
- Ghi lại trạng thái ban đầu cần so sánh.
- Chạy lần đầu, xác minh postcondition.
- Chạy lần hai, xác minh state không đổi ngoài những effects được tài liệu hóa.
- Chạy `--dry-run`, xác minh không mutation.
- Chạy với stdin đóng và timeout để phát hiện prompt/hang.
- Thử input thiếu, sai, rỗng, có spaces và control characters.
- Chỉ inject failure vào helper/test process do mình sở hữu.
- Dọn đúng resource test; không dùng wildcard hoặc xóa rộng.

### 17.3. Kiểm thử chạy lại sau interruption

Không cần kill process production để thử. Thiết kế fixture có thể dừng có kiểm soát sau mỗi phase:

| Điểm dừng | Trạng thái cần xem | Điều lần sau phải làm |
| --- | --- | --- |
| Trước side effect | Chưa có thay đổi | Chạy bình thường |
| Sau khi tạo parent directory | Parent đã có | Tiếp tục tạo/check child |
| Sau khi tạo temp file | Temp chưa publish | Cleanup/reconcile temp an toàn |
| Sau atomic rename | File đích mới đã có | Xác minh content, không ghi lại nếu đã đúng |
| Sau server commit, trước response | Server có thể đã hoàn thành | Tra operation ID, không tạo operation mới |
| Sau publish, trước ghi marker | Output có thể đã publish | Deduplicate hoặc xác minh publication |

### 17.4. Kiểm thử concurrency

Khi yêu cầu hỗ trợ concurrent runs, chạy hai instances trong fixture và xác minh:

- Chỉ có một resource theo identity yêu cầu.
- File output không bị trộn/truncated.
- Lock loser trả trạng thái được tài liệu hóa hoặc chờ theo timeout.
- Không để lock stale sau process failure mà không có recovery.
- Không có duplicate API events.

Không dùng production resource để inject concurrency. Nếu filesystem/DB/service test không có semantics tương đương production, ghi rõ giới hạn.

### 17.5. Test non-interactive bằng stdin đóng và timeout

Trên hệ có GNU `timeout`:

```bash
timeout 10s bash ./ensure-dir.sh --path "$target" </dev/null
```

Nếu command vẫn chờ input, test timeout sẽ phát hiện. `timeout` không phải POSIX utility phổ quát; trên Windows dùng runner timeout/job control phù hợp. Timeout chỉ xác minh **không treo quá ngưỡng**, không chứng minh không có prompt ẩn nếu script tự chọn default.

### 17.6. Kiểm tra không thay đổi lần hai

Một test có thể chụp:

- Directory tồn tại và là loại resource mong muốn.
- Danh sách child items.
- File contents và checksum.
- Metadata cần giữ (mode/owner/mtime) nếu contract yêu cầu.
- Số lượng resources/events ở service test.
- stdout/stderr/status.

Đừng chỉ so `mtime`: một script có thể ghi lại cùng nội dung nhưng vẫn thay metadata. Ngược lại, log/audit timestamp có thể thay đổi hợp lệ dù resource state idempotent.

### 17.7. Báo cáo kết quả review

Một nhận xét review tốt nêu:

1. **Finding:** hành vi cụ thể có thể lặp hoặc prompt/hang.
2. **Trigger:** điều kiện khiến lỗi xảy ra.
3. **Impact:** duplicate, partial state, job treo, mất dữ liệu hoặc sai status.
4. **Evidence:** test/line/function/process contract.
5. **Recommendation:** operation idempotent, explicit input, lock, transaction hoặc output contract.
6. **Validation:** ca test đã chạy, runtime/version và giới hạn chưa kiểm chứng.

Không viết “script an toàn” chung chung khi chưa định nghĩa threat model, state và environment.

## 18. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Lần đầu thành công, lần hai báo “already exists” | Script không xử lý desired state đã có | Kiểm tra state trước và postcondition |
| Mỗi lần chạy lại tạo thêm dòng | Dùng append thay replace/upsert | Kiểm tra `>>`, API insert, event delivery |
| Retry tạo duplicate resource | Request không có idempotency key | Tra operation ID/server-side uniqueness |
| CI treo ở bước “Continue?” | `read`/child prompt chờ stdin | Đóng stdin, timeout, tìm prompt trong cả child tools |
| Script đọc mất record đầu từ pipe | Dùng stdin cho confirmation | Tách data stream và interaction channel |
| `[[ -t 0 ]]` false nhưng job vẫn chờ | Prompt ở child process/GUI/TTY khác | Review mọi external tools và descriptors |
| Dry-run vẫn tạo resource | Nhánh preview còn side effects | Test postcondition và mock API/write calls |
| Dry-run báo `would-create`, apply thất bại | Preview không kiểm tra permission/quota/race | Kiểm tra apply error; không xem preview là guarantee |
| Chạy ở laptop đúng, CI sai path | Relative path/CWD khác | Ghi rõ cwd hoặc resolve root theo contract |
| Cùng script gọi binary khác | PATH khác/alias/function/profile | Kiểm tra executable resolution/version |
| File bị cắt khi script crash | Ghi thẳng vào destination | Temp + verify + atomic replace nếu hỗ trợ |
| Temp files tồn tại sau crash | SIGKILL/power loss không chạy trap | Stale-temp policy, age/owner/lock validation |
| Hai instances ghi đè lẫn nhau | Check-then-act race | Lock/version/unique constraint |
| Lock file còn sau job | Lock file tồn tại không đồng nghĩa lock đang giữ | Kiểm tra descriptor/primitive, không xóa bừa |
| Job tự chọn `production` khi thiếu input | Default nguy hiểm | Bắt buộc explicit environment, fail fast |
| `--yes` chấp nhận quá nhiều thao tác | Flag xác nhận global không giới hạn | Tách confirmations theo action/scope |
| Chạy lại gửi lại email/webhook | Side effect không deduplicate | Idempotency key/receiver dedupe |
| Lần hai thay mtime dù content giống | Luôn rewrite file | Compare content trước replace |
| File mới có permission khác | Atomic replacement thay inode/metadata | Set/verify mode, owner, ACL trước publish |
| Script source trong shell làm biến/functions rò ra | Source không phải process execution | Chạy executable/process hoặc thiết kế library riêng |
| Output của `-WhatIf` bị hiểu là đã apply | Không phân biệt planned/actual state | Dùng `would-*`, exit contract rõ |

## 19. Bài tập có lời giải

Các bài sử dụng `ensure-dir.sh` ở phần 6 và function `Ensure-Directory` ở phần 15. Nếu chưa lưu file, hãy trả lời bằng cách đọc code; không tạo hoặc xóa tài nguyên thật chỉ để làm bài.

### Bài 1 — Định nghĩa idempotency

**Đề:** Viết công thức cho thao tác idempotent và giải thích bằng một câu.

**Lời giải:** \(f(f(S)) = f(S)\). Sau khi thao tác đưa state tới trạng thái mong muốn, thực hiện lại cùng thao tác không làm state đích thay đổi thêm.

### Bài 2 — `mkdir -p` có thể chạy lại không?

**Đề:** Hai lần `mkdir -p -- "$target"` trên một target directory hợp lệ có tạo hai directory khác nhau không?

**Lời giải:** Không. Cùng một path vẫn trỏ đến một directory đã tồn tại; lệnh bảo đảm directory tồn tại. Tuy nhiên permissions/owner/ACL không tự được reconcile và race/symlink vẫn cần review.

### Bài 3 — Append có idempotent không?

```bash
printf 'ready\n' >> state.log
```

**Lời giải:** Không nếu mỗi lần chạy thêm một dòng. Lần hai tạo thêm record trùng. Nếu log là event history có chủ ý, cần event identity/deduplication khi retry.

### Bài 4 — Chạy lại script `ensure-dir.sh`

**Đề:** Lần đầu target chưa có, lần hai target đã có. Cả hai status mong đợi?

**Lời giải:** Cả hai exit `0`, stdout `status=present path=...`. Lần đầu thực hiện `mkdir -p`, lần sau nhận diện directory đã tồn tại và không tạo thêm resource.

### Bài 5 — Dry-run đã tạo thư mục chưa?

**Đề:** `ensure-dir.sh --path "$target" --dry-run` in `status=would-create`. Có thể kết luận target tồn tại không?

**Lời giải:** Không. Đây chỉ là plan. Kiểm tra `[[ -d $target ]]` sau dry-run để xác minh filesystem không đổi.

### Bài 6 — Target path đã là file

**Đề:** Vì sao script trả `2` thay vì xóa file rồi tạo directory?

**Lời giải:** File hiện hữu là state conflict. Tự xóa là destructive side effect chưa được caller cho phép. Script báo lỗi để người gọi quyết định.

### Bài 7 — Non-interactive có phải auto-confirm?

**Đề:** CI không có terminal. Có nên tự coi mọi prompt là `yes`?

**Lời giải:** Không. `--no-input` nghĩa không prompt; nếu thiếu quyết định bắt buộc thì fail. `--yes` là explicit authorization cho action đã mô tả, không phải bypass mọi guardrail.

### Bài 8 — `stdin` đang chứa records

**Đề:** Script nhận `producer | process-items.sh`, sau đó gọi `read -p 'Continue?'`. Rủi ro?

**Lời giải:** `read` có thể lấy mất record đầu hoặc chờ input; stdin đang là data channel. Tách confirmation khỏi stdin hoặc không hỗ trợ prompt trong non-interactive mode.

### Bài 9 — TTY detection

**Đề:** `[[ -t 0 ]]` trả false. Có chắc toàn bộ process tree không thể prompt?

**Lời giải:** Không. Child có thể mở `/dev/tty`, GUI hoặc một input channel khác; process có thể có pseudo-terminal khác. TTY test chỉ là hint, cần review cả external tools.

### Bài 10 — Vì sao `CI=true` không đủ?

**Lời giải:** `CI` là convention, không có semantics thống nhất cho mọi runner/tool. Hãy có option `--no-input`/contract rõ, test stdin đóng và cấu hình child tools riêng.

### Bài 11 — API timeout sau khi server commit

**Đề:** Client không nhận response. Retry bằng một POST mới có thể gây gì?

**Lời giải:** Server có thể đã commit; request mới tạo duplicate. Dùng idempotency key ổn định và tra trạng thái operation trước khi retry.

### Bài 12 — Temp file khác filesystem

**Đề:** Vì sao tạo temp ở `/tmp` rồi `mv` vào mount đích không bảo đảm atomic rename?

**Lời giải:** Hai path có thể ở hai filesystem; `mv` có thể copy rồi unlink thay vì một rename atomic. Tạo temp cùng directory/filesystem với destination nếu atomic replacement là yêu cầu.

### Bài 13 — Cleanup trap có xử lý SIGKILL không?

**Lời giải:** Không. SIGKILL, mất nguồn hoặc kernel crash không cho shell chạy trap. Cần stale-state recovery ở lần chạy sau và không dựa vào cleanup luôn hoàn tất.

### Bài 14 — Hai process cùng kiểm tra path chưa tồn tại

**Đề:** Cả hai cùng qua `if [[ ! -e $target ]]`. Điều gì có thể xảy ra?

**Lời giải:** Race check-then-act; cả hai cùng tạo hoặc một process gặp conflict. Dùng operation atomic, lock/version check hoặc unique constraint ở nơi quản lý state.

### Bài 15 — `flock` và lock file

**Đề:** File `/var/lock/job.lock` còn sau khi job kết thúc. Có nghĩa job vẫn đang chạy?

**Lời giải:** Không. `flock` thường khóa file descriptor/inode; file path có thể còn tồn tại trong khi không có lock. Không xóa lock file bừa bãi vì có thể tạo race giữa các inode.

### Bài 16 — PowerShell `-WhatIf` khác `-Confirm` thế nào?

**Lời giải:** `-WhatIf` preview và không thực hiện thay đổi được `ShouldProcess` kiểm soát. `-Confirm` yêu cầu confirmation tương tác; không truyền `-Confirm` trong unattended job trừ khi có một cơ chế xử lý xác nhận đã định.

### Bài 17 — Vì sao `New-Item` cần `Out-Null`?

**Lời giải:** Cmdlet phát object ra success output. Nếu CLI muốn một dòng `status=...` ổn định, object không mong muốn sẽ làm bẩn output contract; `Out-Null` bỏ output object đó.

### Bài 18 — Cùng content nhưng mtime đổi

**Đề:** Script rewrite file mỗi lần với nội dung không đổi. Có idempotent không?

**Lời giải:** Có thể idempotent về **file content**, nhưng không idempotent về metadata observable như modification time, audit events hoặc downstream rebuild triggers. Nếu mtime cần ổn định, compare trước khi replace.

### Bài 19 — Relative path trong CI

**Đề:** `mkdir -p ./output` tạo đúng path local nhưng sai path trên runner. Nguyên nhân?

**Lời giải:** CWD khác nhau. Xác định root từ cấu hình/launcher hoặc path được truyền rõ; không giả định script luôn chạy từ directory chứa nó.

### Bài 20 — Review một script deployment

**Tình huống:** Script đọc environment bằng prompt, tạo resource qua API, ghi file config, sau đó gửi notification. Job có thể retry khi timeout.

**Lời giải đề xuất:**

1. Thay prompt bằng parameters/config bắt buộc; non-interactive thiếu input thì fail.
2. Xác định operation ID ổn định và idempotency key cho API; server phải deduplicate.
3. Đọc resource state trước và reconcile desired state, không tạo resource mới mù quáng.
4. Ghi config vào temp an toàn cùng filesystem, validate, compare và atomic replace nếu supported.
5. Đặt permissions/owner/ACL rõ ràng; không để secrets trong logs/temp có quyền rộng.
6. Gửi notification theo event ID/deduplication policy; không gửi lại chỉ vì client timeout.
7. Quản lý concurrency bằng transaction/lock phù hợp; xác định stale-lock recovery.
8. Xác minh postconditions sau mỗi phase; marker chỉ được commit đúng thời điểm.
9. Test dry-run không mutation, stdin đóng, timeout, retry sau partial failure và hai instances đồng thời.
10. Ghi stage status/operation ID/attempt và error category; không log credentials.
11. Chỉ publish deployment/config khi mọi validations đạt; có compensation/rollback theo contract.
12. Chạy regression suite trên đúng shell/OS/runtime/permissions trước khi dùng production.

**Tiêu chí đạt:** Job có thể chạy lại sau timeout mà không tạo duplicate resource/notification, không để config partial, không treo chờ prompt và có bằng chứng để xác minh từng phase.

## 20. Ghi nhớ và checklist bàn giao

### 20.1. Nguyên tắc cốt lõi

- **Rerun safety và non-interactive là hai thuộc tính khác nhau.** Script có thể không prompt nhưng vẫn tạo duplicate; script có thể idempotent nhưng vẫn chờ người dùng.
- **Idempotency xét trạng thái đích:** \(f(f(S)) = f(S)\). Hãy định nghĩa state nào phải ổn định và side effects nào được phép lặp.
- **Ưu tiên reconcile desired state.** Kiểm tra hiện trạng, chỉ sửa phần lệch và xác minh postcondition.
- **Append, increment, create, send và publish thường cần identity/deduplication.** Không retry mù khi không biết server đã commit hay chưa.
- **Non-interactive không có nghĩa tự động đồng ý.** Thiếu input bắt buộc thì fail rõ; `--no-input` khác `--yes`.
- **Stdin có thể là dữ liệu.** Không dùng cùng stream để hỏi xác nhận; TTY detection chỉ là hint.
- **Kiểm tra prompt ở cả child processes.** Git, SSH, sudo, editor, pager, package manager và cloud CLI có thể chờ input dù script không gọi `read`.
- **Dry-run là preview, không phải transaction.** Nó không bảo đảm permissions/quota/race và không được báo “applied” khi chưa thay đổi.
- **Môi trường ảnh hưởng kết quả.** CWD, PATH, HOME, locale, timezone, umask, profile và identity phải được xác định.
- **Temp + compare + atomic replace giảm partial files.** Tạo temp cùng filesystem, quản lý mode/ACL, kiểm tra symlink và giới hạn atomicity.
- **Trap có giới hạn.** SIGKILL, power loss và crash không chạy cleanup; phải có stale-state recovery.
- **Idempotency không loại bỏ concurrency.** Dùng atomic operations, lock, version checks, unique constraints hoặc transaction theo resource owner.
- **Retry cần giới hạn và phân loại lỗi.** Dùng idempotency key ổn định, backoff/jitter và postcondition checks.
- **Đo state chứ không chỉ log.** So content/checksum/resource count/metadata cần thiết; không dựa một message “success”.
- **Test lần đầu, lần hai, dry-run, stdin đóng, timeout, partial failure và concurrent runs** bằng fixture được kiểm soát.
- **Không để secrets trong argv, prompt transcript, temp files hoặc logs.** Dùng secret manager/credential provider và redaction.

### 20.2. Checklist ngắn cho code review

| Nhóm | Câu hỏi PASS |
| --- | --- |
| Hợp đồng | Inputs, defaults, outputs, status và side effects được tài liệu hóa |
| Rerun | Chạy lần hai không tạo duplicate ngoài ý muốn |
| Retry | Timeout sau commit có thể nhận diện operation cũ |
| Partial failure | Lần chạy sau có thể reconcile state trung gian |
| Concurrency | Hai instances không ghi đè/commit trùng |
| Non-interactive | Không có prompt ngoài contract; stdin đóng vẫn kết thúc |
| Explicit decisions | Thiếu input thì fail; không auto-yes |
| Dry-run | Không mutation và không giả vờ apply |
| Environment | CWD/PATH/locale/umask/identity rõ |
| Files | Temp, permissions, atomicity, symlink và cleanup được review |
| Child tools | Prompt/editor/pager/credential flows được kiểm soát |
| Logs | Có operation/stage IDs, không có secrets |
| Validation | Có test lần đầu/lần hai/failure/timeout/CI |
| Recovery | Lock/temp/partial output có stale-state policy |

### 20.3. Mẫu câu hỏi review

Khi đọc một script, hãy hỏi:

1. “Nếu job chạy lại ngay sau khi thành công, **điều gì thay đổi thêm**?”
2. “Nếu server đã commit nhưng client timeout, **làm sao biết trước khi retry**?”
3. “Nếu stdin đóng và không có TTY, **script kết thúc thế nào**?”
4. “Nếu thiếu `--environment`, **nó có đoán production không**?”
5. “Nếu bị dừng sau khi ghi temp nhưng trước rename, **lần sau dọn ra sao**?”
6. “Nếu hai instances chạy đồng thời, **ai bảo vệ critical section**?”
7. “Dry-run có thật sự không mutation, và output có nói rõ chỉ là kế hoạch không?”
8. “Caller kiểm tra status nào, data contract nào và stage nào?”

## Tài liệu tham khảo

Các nguồn chính thức dưới đây giúp kiểm tra semantics theo hệ điều hành, shell và phiên bản cụ thể:

- [GNU Bash Reference Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `read`, `shift`, `getopts`, `trap` và builtins.
- [GNU Bash Reference Manual — Bash Conditional Expressions](https://www.gnu.org/software/bash/manual/html_node/Bash-Conditional-Expressions.html): kiểm tra file/directory, symbolic links và file descriptors.
- [GNU Coreutils — `mkdir` invocation](https://www.gnu.org/software/coreutils/manual/html_node/mkdir-invocation.html): tạo directories và `-p`.
- [GNU Coreutils — `cmp` invocation](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): so sánh nội dung file.
- [Linux man-pages — `rename(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): semantics rename trên Linux và giới hạn liên quan filesystem.
- [Linux man-pages — `flock(2)`](https://man7.org/linux/man-pages/man2/flock.2.html): advisory file locks và file descriptors.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell environment, redirections, traps và command execution.
- [Microsoft Learn — `SupportsShouldProcess`](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/adding-shouldprocess-support-to-cmdlets): `ShouldProcess`, `-WhatIf`, `-Confirm`.
- [Microsoft Learn — `about_Preference_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `ConfirmPreference`, error preferences và behavior liên quan.
- [Microsoft Learn — PowerShell command-line options](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe): options khởi chạy PowerShell trên Windows.
- [Microsoft Learn — `about_Pwsh`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): options khởi chạy PowerShell 7+.
- [RFC 9110 — HTTP Semantics, Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods): idempotency ở mức HTTP method.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): idempotency tokens và retry trong hệ thống phân tán.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): bảo vệ secret lifecycle và hạn chế exposure.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): thiết kế logs, loại trừ dữ liệu nhạy cảm và kiểm soát access.

**Kết luận:** Một script được review tốt phải chứng minh được **lần chạy tiếp theo an toàn** và **không cần người đứng cạnh để tiếp tục**. Hãy xác định desired state, quản lý retries/concurrency/partial failure, thiết kế non-interactive contract rõ ràng, kiểm soát environment và kiểm thử bằng fixtures. Nếu một quyết định hoặc side effect chưa được caller cho phép, dừng có kiểm soát và báo lỗi rõ ràng thay vì tự đoán.
