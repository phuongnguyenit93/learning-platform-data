# Tránh công việc chạy sót sau khi script đã kết thúc

Một script Bash có thể in `Hoàn tất` rồi thoát, nhưng tiến trình `sleep`, trình biên dịch, máy chủ thử nghiệm hoặc lệnh tải dữ liệu do nó khởi chạy vẫn tiếp tục chạy. Trong PowerShell cũng có tình huống tương tự khi tạo background job, thread job hoặc tiến trình ngoài mà không chờ và thu dọn. Hậu quả là cổng mạng vẫn bị chiếm, tệp còn bị ghi, CPU/RAM tiếp tục tiêu thụ, CI báo xong khi công việc chưa hoàn tất, hoặc lần chạy sau xung đột với lần trước.

Trong chương **Tiến trình và tác vụ** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn quản lý vòng đời công việc theo nguyên tắc: **script chịu trách nhiệm rõ ràng với mọi công việc nó chủ động khởi chạy**. Trọng tâm là Bash `&`, `$!`, `wait`, `trap`, tín hiệu và process group; PowerShell `Start-Job`, `Wait-Job`, `Stop-Job` và `Start-Process`. Các ví dụ kết hợp quoting, đường dẫn, biến môi trường, pipeline, luồng vào ra và mã thoát để tự động hóa an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt script kết thúc, job hoàn tất, child/grandchild còn chạy, orphan và zombie.
- Theo dõi PID hoặc job handle **ngay khi tạo**, rồi chủ động chờ hoặc dừng.
- Dùng `wait` để thu trạng thái tiến trình nền trực tiếp trong Bash; hiểu giới hạn với pipeline và tiến trình cháu.
- Dùng `trap` dọn dẹp khi thoát bình thường hoặc nhận `SIGINT`/`SIGTERM` mà vẫn giữ mã thoát.
- Hiểu `SIGTERM`, `SIGKILL`, process group/session và rủi ro hủy theo PID.
- Quản lý PowerShell job và tiến trình native kèm timeout.
- Phân biệt công việc phải kết thúc cùng script với dịch vụ **cố ý được bàn giao** cho supervisor.
- Kiểm thử kịch bản hoàn tất, lỗi, hủy, timeout và thực thi lại trong terminal, IDE, CI/CD, container.

## 1. Công việc “chạy sót” nghĩa là gì?

**Công việc chạy sót** là tiến trình, job hoặc hoạt động bất đồng bộ mà script đã tạo nhưng **không chờ, không kiểm soát, cũng không chuyển giao quyền sở hữu vòng đời** trước khi kết thúc.

Ví dụ Bash:

```bash
#!/usr/bin/env bash

sleep 30 &
printf 'Script đã kết thúc\n'
```

`sleep 30` chạy nền nhờ `&`. Shell có thể in thông báo rồi kết thúc trước khi `sleep` ngừng. Dòng thông báo **không chứng minh công việc nền đã hoàn tất**.

| Biểu hiện | Nguyên nhân có thể | Tác động |
| --- | --- | --- |
| CI báo thành công sớm | Không `wait` các worker | Kết quả build/test thiếu |
| Cổng local vẫn bị chiếm | Server thử nghiệm không được dừng | Lần chạy sau lỗi bind port |
| Tệp tiếp tục thay đổi | Worker nền vẫn ghi | Dữ liệu khó tái hiện |
| CPU/RAM còn tiêu thụ | Child/grandchild chưa bị hủy | Lãng phí tài nguyên |
| Script bị cancel nhưng job vẫn chạy | Tín hiệu không đến đúng tiến trình | Công việc ngoài ý muốn |
| Tệp PID/lock bị bỏ lại | Không thu dọn hoặc khóa sai thiết kế | Lần chạy mới hiểu nhầm |

Không phải mọi công việc sống lâu hơn script đều sai: một dịch vụ được **cố ý bàn giao** cho `systemd`, Windows Service hoặc scheduler thuộc một mô hình quản lý khác. Điều quan trọng là **ai chịu trách nhiệm dừng và giám sát nó**.

## 2. Script, process, job và tiến trình cháu khác nhau

- **Script:** mã được interpreter thực thi; khi interpreter thoát, không có bảo đảm tổng quát mọi process nó khởi chạy cũng thoát.
- **Process:** thực thể hệ điều hành có PID và tài nguyên riêng.
- **Child process:** tiến trình do một tiến trình khác tạo.
- **Grandchild/descendant:** tiến trình được child tiếp tục tạo ra.
- **Shell job:** đơn vị theo dõi của shell, có thể là **một pipeline nhiều process**; job ID khác PID.
- **PowerShell job:** đối tượng quản lý công việc bất đồng bộ trong hệ sinh thái PowerShell; không tương đương job control của Bash.

```text
script/runner
  |-- worker-A (child)
  |     '-- helper (grandchild)
  '-- worker-B (child)

Script kết thúc không tự chứng minh cả ba tiến trình còn lại đã kết thúc.
```

Runner có thể lưu PID của child trực tiếp, nhưng không mặc nhiên có handle đáng tin cậy của **mọi descendant**. Vì vậy `kill "$pid"` có thể đủ với `sleep` đơn giản nhưng **không phải giải pháp tổng quát hủy cả cây tiến trình**.

## 3. Orphan không phải zombie

Trên Unix-like:

- **Orphan process:** còn sống nhưng tiến trình cha ban đầu đã thoát; có thể được tiến trình khác nhận nuôi theo cơ chế OS. Nó vẫn chạy, giữ cổng, ghi tệp hoặc dùng CPU.
- **Zombie process:** đã kết thúc thực thi, nhưng trạng thái thoát vẫn chờ cha thu nhận (*reap*). Nó không còn chạy code như worker đang sống.

| Trạng thái | Còn chạy code? | Xử lý chính |
| --- | --- | --- |
| Child đang chạy | Có | Theo dõi, `wait` hoặc yêu cầu dừng |
| Orphan còn sống | Có | Quản lý bằng supervisor hoặc tập tiến trình phù hợp |
| Zombie | Không | Cha phải `wait`/reap; sửa logic thu trạng thái |

**Không dùng `kill -9` để “dừng zombie”**: zombie đã dừng, chỉ còn thông tin trạng thái chưa được reap. Windows có mô hình đối tượng process khác; không tự gán mọi hiện tượng tương tự cho đúng thuật ngữ zombie POSIX.

## 4. Nguyên tắc vòng đời: tạo, giữ handle, chờ, dọn dẹp

Đối với công việc không được cố ý tách khỏi script:

1. **Tạo** process/job bằng cơ chế hỗ trợ.
2. **Lưu PID/job handle ngay** và xác định ai sở hữu nó.
3. **Chờ** hoàn tất để lấy trạng thái, hoặc đặt giới hạn thời gian có chủ đích.
4. Nếu cần hủy, **gửi yêu cầu dừng có kiểm soát**, rồi đợi tiến trình ngừng.
5. **Thu output, đóng luồng, dọn tài nguyên**, sau đó mới báo thành công.
6. Nếu phải chạy độc lập, **bàn giao tường minh** cho service manager/scheduler.

Hai chính sách đều có thể hợp lý: **chờ mọi worker** hoặc **dừng tất cả khi có một worker lỗi**. Điều quan trọng là có hợp đồng rõ và kiểm thử được.

## 5. Bash: `&` tạo công việc nền và `$!` trả định danh liên quan

Ví dụ ngắn:

```bash
sleep 3 &
worker_pid=$!

printf 'Đã khởi chạy PID=%s\n' "$worker_pid"
wait "$worker_pid"
status=$?
printf 'Worker kết thúc với mã %s\n' "$status"
```

Với một lệnh `sleep` trực tiếp, `$!` thường là PID của tiến trình bất đồng bộ vừa khởi chạy. `wait "$worker_pid"` chờ và thu trạng thái của child/job đó.

Điểm cần nhớ:

- Lưu `$!` **ngay sau lệnh nền**; khởi chạy job khác sẽ cập nhật thông tin này.
- `$!` khác `$$` (PID liên quan shell gọi) và `$?` (trạng thái lệnh gần nhất).
- Với `producer | consumer &`, job có thể chứa **nhiều tiến trình**; `$!` không phải handle tổng quát cho mọi descendant.
- `wait` chỉ chờ các child/job mà shell có thể theo dõi; `wait 12345` không tự chờ được một PID tùy ý của hệ thống.

Đoạn thử trên không bật `set -e` để còn lấy mã sau `wait`. Với `errexit`, nên đặt `wait` trong `if ...; then ... else ... fi`.

## 6. `wait` riêng từng worker để biết ai thất bại

Giả sử hai tác vụ chạy song song:

```bash
#!/usr/bin/env bash

sleep 1 &
first_pid=$!

false &
second_pid=$!

if wait "$first_pid"; then
    printf 'Worker 1 thành công\n'
else
    status=$?
    printf 'Worker 1 lỗi: %s\n' "$status" >&2
fi

if wait "$second_pid"; then
    printf 'Worker 2 thành công\n'
else
    status=$?
    printf 'Worker 2 lỗi: %s\n' "$status" >&2
fi
```

`false` trả trạng thái thất bại; child nền đó **không tự khiến script cha thất bại** chỉ vì nó chạy bất đồng bộ. Phải thu mã thoát rồi quyết định mã cuối của script.

Không nên chỉ gọi `wait` **không đối số** rồi coi mã trả về là kết quả tổng hợp đáng tin cậy của mọi child. Trong Bash, nó chờ các job bất đồng bộ đang theo dõi và thường trả `0` sau khi chờ, dù một child đã thất bại. Muốn biết **worker nào lỗi**, lưu PID và kiểm tra riêng.

## 7. Bash: mảng PID giúp thu trạng thái nhiều worker

```bash
#!/usr/bin/env bash

pids=()

sleep 1 &
pids+=("$!")

sleep 2 &
pids+=("$!")

failures=0
for pid in "${pids[@]}"; do
    if wait "$pid"; then
        printf 'PID %s hoàn thành\n' "$pid"
    else
        status=$?
        printf 'PID %s thất bại (%s)\n' "$pid" "$status" >&2
        ((failures += 1))
    fi
done

if (( failures > 0 )); then
    exit 1
fi
```

Mẫu này bảo đảm **không báo thành công trước khi mọi worker trực tiếp được theo dõi hoàn tất**. Mỗi worker có trạng thái riêng để ghi log và xác định lỗi.

`pids` là mảng Bash, không thuộc POSIX `sh`. Với script POSIX đơn giản, lưu từng PID vào biến riêng và `wait` phù hợp; với pool worker phức tạp, dùng API tiến trình của runtime hoặc supervisor.

## 8. `wait -n` để phản ứng với worker hoàn tất trước

Chờ theo thứ tự `wait "$pid1"` rồi `wait "$pid2"` có thể trì hoãn phát hiện worker 2 thất bại sớm. Bash có `wait -n` trên phiên bản hỗ trợ (Bash 4.3+):

```bash
# Minh họa: có các worker nền do shell hiện tại quản lý.
if wait -n; then
    printf 'Một worker đã hoàn tất thành công\n'
else
    printf 'Một worker kết thúc với lỗi\n' >&2
fi
```

Một lần gọi `wait -n` chỉ thu kết quả **một** job/child đủ điều kiện. Để nhận mọi kết quả, biết worker nào hoàn tất và xử lý worker kết thúc rất nhanh đòi hỏi quản lý trạng thái cẩn thận. `wait -p` giúp ghi định danh hoàn tất trong các Bash có hỗ trợ (5.1+), không phù hợp script cần chạy trên Bash cũ.

Với pool worker phức tạp cần hủy tất cả khi một worker lỗi, sử dụng bộ giám sát rõ ràng hoặc thư viện concurrency thay vì lặp `wait -n` tùy tiện.

## 9. `jobs`, `ps` và `pstree` chỉ là công cụ quan sát

Trong Bash:

```bash
sleep 3 &
worker_pid=$!

jobs -l
ps -p "$worker_pid" -o pid,ppid,stat,command
wait "$worker_pid"
```

`jobs -l` hiển thị job mà **shell hiện tại** theo dõi. `ps` truy vấn hệ điều hành tại một thời điểm; cột `PPID` mô tả cha/con tại thời điểm đó, không bảo đảm mọi descendant sẽ bị dừng nếu cha thoát. `pstree` (nếu có) giúp quan sát cây process nhưng không có sẵn trên mọi Unix tối giản.

Không dùng vòng `kill -0` như thay thế `wait`:

```bash
# Không đủ để giám sát vòng đời hoặc thu exit status:
# while kill -0 "$worker_pid"; do sleep 1; done
```

`kill -0` chỉ kiểm tra sự tồn tại/khả năng gửi tín hiệu theo PID tại thời điểm đó. Nó không cho mã thoát, không loại trừ zombie và không chống **PID reuse**. Để chờ child trực tiếp của shell, ưu tiên `wait`.

## 10. Tín hiệu `SIGINT`, `SIGTERM` và `SIGKILL`

Trên Unix, một script có thể ngừng vì hoàn tất bình thường, nhận tín hiệu hoặc gặp lỗi nghiêm trọng.

| Cơ chế | Thường đến từ | Ý nghĩa vận hành |
| --- | --- | --- |
| `SIGINT` | Ctrl+C trong terminal | Người dùng yêu cầu ngắt |
| `SIGTERM` | `kill -TERM PID` hoặc supervisor | Yêu cầu dừng có kiểm soát |
| `SIGKILL` | `kill -KILL PID` hoặc hệ thống | Dừng bắt buộc; **không thể trap hoặc bỏ qua** |
| `SIGHUP` | Phiên terminal đóng hoặc hệ thống yêu cầu | Cách xử lý tùy ứng dụng và bối cảnh |

Một process có thể **xử lý hoặc bỏ qua** `SIGTERM`; nó không phải cam kết sẽ dừng ngay. `SIGKILL` loại bỏ cơ hội dọn dẹp trong ứng dụng nên chỉ dùng như biện pháp cuối theo chính sách quản lý tiến trình.

Tín hiệu có thể được gửi tới **một PID**, **một process group** hoặc các đối tượng khác qua API hệ điều hành. Gửi tới PID của shell **không tự có nghĩa mọi child/grandchild nhận cùng tín hiệu**.

Ctrl+C do terminal tạo thường nhắm **foreground process group**, có thể chứa nhiều process. Điều đó khác với việc supervisor gửi `SIGTERM` tới **một PID cụ thể**. Kết quả hủy phụ thuộc job control, nhóm tiến trình và ứng dụng.

## 11. Bash `trap`: dọn dẹp khi thoát hoặc bị yêu cầu dừng

`trap` gắn hàm xử lý với các sự kiện như `EXIT`, `INT` và `TERM`. Mẫu nhỏ sau quản lý **một child trực tiếp**:

```bash
#!/usr/bin/env bash
set -u

worker_pid=''

cleanup() {
    local original_status=$?
    trap - EXIT

    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || :
        wait "$worker_pid" 2>/dev/null || :
        worker_pid=''
    fi

    return "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 15 &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'Worker hoàn thành\n'
else
    status=$?
    worker_pid=''
    printf 'Worker thất bại: %s\n' "$status" >&2
    exit "$status"
fi
```

Trong script này:

- Khi `wait` thu được trạng thái, `worker_pid` được xóa; cleanup không cố dừng worker đã nhận kết quả.
- Khi script thoát **trước khi worker hoàn thành**, `EXIT` trap cố gửi `SIGTERM` rồi `wait` để thu child.
- `SIGINT`/`SIGTERM` được ánh xạ minh họa thành mã thoát `130`/`143` trước khi kích hoạt cleanup qua `EXIT`.
- `$?` được lưu ở **đầu cleanup**, tránh kết quả `kill`/`wait` thay thế thông tin về lỗi gốc.

**Giới hạn:** `trap EXIT` không chạy khi process bị `SIGKILL` hoặc máy mất điện. Hơn nữa, nó **không bảo đảm hủy tiến trình cháu** mà worker khác tạo. Nếu child bỏ qua `SIGTERM`, việc `wait` không timeout có thể chờ vô hạn. Mẫu trên phù hợp child đơn giản như `sleep`, không phải supervisor toàn diện.

Nếu viết thư viện Bash được `source` vào môi trường khác, đừng tự ghi đè `EXIT` trap của bên gọi. Nên có cơ chế đăng ký callback cleanup hoặc trách nhiệm dọn dẹp được quy định rõ.

## 12. Vì sao `trap EXIT` không tự dừng child?

Đoạn:

```bash
trap 'printf "Đang thoát\n"' EXIT
```

chỉ định một **hành động của shell** khi thoát. Nó **không tìm và hủy công việc nền**. Nếu cleanup chỉ in log, worker có thể tiếp tục chạy.

Lời gọi `trap 'cleanup_one' EXIT` rồi `trap 'cleanup_two' EXIT` có thể làm handler thứ hai **thay thế** handler thứ nhất. Bash không tự ghép những thao tác dọn dẹp độc lập thành một chuỗi an toàn.

Một script nhiều phần nên có **một chủ sở hữu dọn dẹp chung** hoặc cơ chế quản lý callback rõ ràng. Đồng thời phải đặt cleanup đủ sớm: nếu worker được tạo **trước khi** đăng ký trap và script gặp lỗi ngay, cửa sổ bị bỏ sót sẽ xuất hiện.

## 13. `set -e` không chờ child và có thể che xử lý lỗi

`set -e` (*errexit*) có các ngoại lệ cú pháp, và **không biến mọi child nền thành tác vụ được chờ**.

```bash
#!/usr/bin/env bash
set -e

false &
printf 'Lệnh nền đã được khởi chạy\n'
```

Script có thể kết thúc thành công ngay cả khi job `false` trả lỗi, vì chưa có `wait` thu trạng thái.

Để thu trạng thái an toàn khi `set -e` bật:

```bash
false &
pid=$!

if wait "$pid"; then
    printf 'Child thành công\n'
else
    status=$?
    printf 'Child thất bại: %s\n' "$status" >&2
    exit "$status"
fi
```

Tương tự, `set -o pipefail` thay đổi cách tổng hợp mã thoát **pipeline**, nhưng không tự theo dõi mọi descendant của `producer | consumer &` hoặc bảo đảm cleanup.

Với `wait -n` và `set -e` cũng nên dùng cấu trúc `if` để nhận rõ trạng thái thay vì để shell thoát trước khi bạn kịp quyết định dừng các worker còn lại.

## 14. Pipeline nền và process substitution làm trách nhiệm phức tạp hơn

Ví dụ:

```bash
producer | consumer &
pipeline_id=$!
```

Pipeline có thể chứa **hai hoặc nhiều process**, trong khi shell hiển thị một job. `pipeline_id` không phải bằng chứng rằng việc gửi `kill -TERM "$pipeline_id"` sẽ tới mọi phần tử hoặc mọi child mà chúng sinh ra.

Với process substitution:

```bash
while IFS= read -r line; do
    printf 'Đọc: %s\n' "$line"
done < <(producer)
```

`producer` chạy trong bối cảnh riêng. Dù vòng `while` ở shell cha giữ được biến, **trạng thái thất bại của producer không tự trở thành trạng thái vòng lặp**. Một producer được spawn độc lập cũng cần chính sách theo dõi khi script cần bảo đảm nó đã hoàn tất.

Command substitution `$(command)`, subshell `( ... )` và một chương trình ngoài tự fork/daemonize đều tạo những bối cảnh thực thi khác. Không nên dùng một PID duy nhất và mặc định “đã bao phủ cả cây”.

Khi cần quản lý nhiều process thành một đơn vị hủy, hãy cân nhắc **process group/session riêng hoặc API supervisor** thay vì chỉ ghép các toán tử shell.

## 15. Process group và session: phạm vi dừng phải được tạo rõ

Unix có khái niệm **process group ID (PGID)** và **session ID (SID)**. Một process group có thể gồm nhiều tiến trình, ví dụ các thành phần pipeline trong một phiên shell có job control. Nhưng **quan hệ cha/con không đồng nghĩa mọi descendant luôn nằm chung một process group**.

Một cách gửi tín hiệu cho process group trên những shell/OS hỗ trợ là sử dụng **PGID âm**:

```bash
# CHỈ LÀ CÚ PHÁP MINH HỌA — KHÔNG CHẠY VỚI PGID CHƯA XÁC MINH:
# kill -TERM -- "-$pgid"
```

Đây là thao tác có **phạm vi ảnh hưởng rộng**, không phải mẹo dọn dẹp dùng ở mọi script. Nếu `pgid` là nhóm của terminal, shell hiện tại hoặc nhiều ứng dụng không thuộc quyền quản lý của bạn, lệnh có thể dừng **cả các tiến trình khác**. Không giả định `$$` luôn bằng PGID hoặc `$!` luôn là trưởng nhóm process.

Muốn hủy theo nhóm an toàn hơn, cần:

1. **Tạo nhóm/session riêng** chỉ cho công việc mình sở hữu bằng công cụ/API thích hợp.
2. **Lưu handle/PGID được xác minh**, không đoán hoặc lấy từ tệp PID cũ.
3. **Chỉ gửi tín hiệu trong phạm vi đã cô lập**, không trộn nhóm với terminal/người dùng khác.
4. **Chờ/reap** những child trực tiếp mà script sở hữu; với descendant khác, quản lý qua supervisor phù hợp.

Các công cụ như `setsid` trên một số Unix hỗ trợ tạo session, nhưng không phải chuẩn chung của mọi hệ và còn phụ thuộc cách chương trình tự fork. Nếu nhóm tiến trình cần tồn tại xuyên vòng đời ứng dụng, nên dùng service manager hoặc API quản lý tiến trình thay vì tự triển khai nhóm một cách tùy tiện.

## 16. Dừng mềm, thời gian ân hạn và dừng cưỡng bức

Một chính sách shutdown thường có ba giai đoạn:

1. **Yêu cầu dừng:** gửi `SIGTERM` hoặc tín hiệu/command mà ứng dụng hỗ trợ; ngừng nhận việc mới.
2. **Chờ có giới hạn:** cho worker thời gian hoàn tất yêu cầu đang xử lý và giải phóng tài nguyên.
3. **Leo thang có chủ đích:** nếu hết thời gian, dùng cơ chế cưỡng bức ở phạm vi đã được cô lập, rồi thu trạng thái.

Không được chỉ viết:

```bash
kill -TERM "$pid"
printf 'Dừng xong\n'
```

Gửi tín hiệu **không phải xác nhận tiến trình đã kết thúc**. Nó có thể đang xử lý signal handler, vẫn ghi tệp, hoặc bỏ qua tín hiệu. Khi script sở hữu child, cần `wait` hoặc API tương đương để xác nhận trạng thái.

Trên GNU coreutils có tiện ích `timeout`:

```bash
timeout --signal=TERM --kill-after=2s 10s sleep 30
status=$?
printf 'Trạng thái timeout/worker: %s\n' "$status"
```

Ví dụ yêu cầu dừng khi quá 10 giây và có thời gian ân hạn 2 giây trước tín hiệu cưỡng bức theo cách triển khai của GNU `timeout`. Nó **không thuộc POSIX**, có thể không có trên macOS/BSD mặc định, và không bảo đảm bắt mọi descendant đã tách session. Các mã thoát đặc biệt như `124`, `125`, `126`, `127` tùy lỗi/timeout phải đọc theo tài liệu công cụ sử dụng.

Khi timeout là yêu cầu nghiêm ngặt, ưu tiên supervisor/runtime có cơ chế deadline và cô lập tập process được hỗ trợ, thay vì chỉ ghép `sleep` với `kill -0`.

## 17. `nohup`, `disown` và `setsid`: tồn tại sau shell là một lựa chọn khác

Một số công cụ **cố ý tách công việc khỏi phiên gọi**:

| Cách làm | Tác dụng thường gặp | Không bảo đảm |
| --- | --- | --- |
| `nohup command &` | Giảm ảnh hưởng `SIGHUP` do terminal đóng | Không phải service supervisor; không tự restart/giám sát |
| Bash `disown` | Bỏ job khỏi danh sách shell quản lý, có biến thể hạn chế HUP | Không chuyển nó thành service có health check |
| `setsid command` trên hệ hỗ trợ | Tạo session mới trong điều kiện thích hợp | Không quản lý vòng đời như systemd |
| `systemd` / service manager | Quản lý unit, restart, signals, logs theo cấu hình | Cần khai báo và quyền triển khai đúng |

**Đừng dùng `nohup ... &` hoặc `disown` để chữa script chạy sót.** Chúng có thể khiến việc theo dõi/hủy **khó hơn**, vì về bản chất bạn đang chọn cho công việc sống ngoài phiên gọi.

Nếu mục tiêu là khởi động **dịch vụ lâu dài**, hãy bàn giao cho hệ thống vận hành và công bố cách xem trạng thái/dừng service. Nếu mục tiêu là build/test/backup hoàn tất, thông thường phải **chờ** hoặc **dừng** trước khi script kết thúc.

## 18. `exec` thay shell bằng một chương trình khác

Trong Bash, `exec command` có thể **thay thế tiến trình shell hiện tại** bằng chương trình được gọi khi thành công:

```bash
#!/usr/bin/env bash

exec sleep 2
```

Với một tác vụ foreground duy nhất, cách này loại bỏ một lớp shell trung gian; mã thoát/chuyển tín hiệu có thể được quản lý trực tiếp hơn bởi tiến trình ở vị trí đó.

**Không dùng `exec` bừa bãi sau khi tạo các worker nền**:

```bash
sleep 30 &
worker_pid=$!

# Không nên thay shell khi còn child chưa được quản lý:
# exec some_other_program
```

Khi `exec` thành công, shell bị thay thế nên **không thực hiện logic `wait`/cleanup còn nằm phía sau**. `EXIT` trap Bash cũng không phải cơ chế có thể tin cậy để dọn child khi shell bị thay thế bởi `exec` thành công.

Trong container, `exec` thường được dùng ở cuối entrypoint để process chính nhận tín hiệu từ runtime. Nhưng nếu entrypoint đã spawn nhiều worker cần giám sát, phải có supervisor/init hoặc thiết kế forward signal/reap rõ, không chỉ thêm `exec` vào một vị trí bất kỳ.

## 19. PowerShell: `Start-Job` không giống `Start-Process`

PowerShell có các cơ chế bất đồng bộ:

- `Start-Job` tạo một **background job** do PowerShell quản lý, thường được thực thi trong process PowerShell riêng.
- `Start-ThreadJob` (khi module/tính năng có sẵn) tạo job trong các **runspace cùng process**, khác mô hình cô lập process.
- `Start-Process` khởi chạy một **native process**, không tự tạo background job PowerShell kiểu `Start-Job`.
- `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job`, `Remove-Job` thao tác với **job PowerShell**, không phải mọi PID trên Windows/Linux.

Ví dụ:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Kết quả từ job'
}

Write-Output "State ban đầu: $($job.State)"
$completedJob = Wait-Job -Job $job
$result = Receive-Job -Job $job
Write-Output $result
Remove-Job -Job $job
```

`Wait-Job` chờ job chuyển đến trạng thái kết thúc thích hợp; **không tự chứng minh job thành công**. Cần kiểm tra `State`, error stream và kết quả, thay vì chỉ kiểm tra việc `Wait-Job` trả về.

Khả năng job sống sau khi **PowerShell session khởi tạo nó kết thúc** không tương đương một service được quản lý độc lập. Đừng xem `Start-Job` là cơ chế triển khai daemon/service mặc định.

## 20. PowerShell: `Wait-Job`, `Stop-Job` và `Remove-Job`

Mẫu job có timeout và cleanup:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    [pscustomobject]@{ Success = $true; Count = 3 }
}

try {
    $finished = Wait-Job -Job $job -Timeout 5

    if ($null -eq $finished) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
        throw 'Job không hoàn tất trong 5 giây'
    }

    if ($job.State -ne 'Completed') {
        throw "Job kết thúc bất thường: $($job.State)"
    }

    $result = Receive-Job -Job $job -ErrorAction Stop
    $result
}
finally {
    if ($job.State -in @('Running', 'NotStarted')) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

Chuỗi trách nhiệm: **Start → Wait → Check state → Receive → Stop (nếu cần) → Remove**. `Remove-Job` dọn job record, không phải cách thay thế `Stop-Job`/`Wait-Job`. `Stop-Job` cũng không bảo đảm mọi native descendant do scriptblock tạo đều đã ngừng; phải kiểm tra riêng với ứng dụng thật.

Khi có nhiều job, giữ danh sách **job object**, không chỉ tên. Tên job dùng ghi log có thể lặp lại ở các phiên chạy và không nên được coi là handle duy nhất.

## 21. `Start-ThreadJob` và `ForEach-Object -Parallel` cần chú ý tài nguyên

PowerShell 7+ có pipeline song song qua `ForEach-Object -Parallel`:

```powershell
$results = 1..3 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    $_ * 2
}

$results
```

Các tác vụ song song dùng runspace khác pipeline tuần tự, thường có phạm vi biến riêng. **Không giả định biến thường trong script cha được mọi runspace cập nhật an toàn.** Thu output rồi tổng hợp kết quả thay vì dựa trên side effect lên biến dùng chung.

Với `Start-ThreadJob`, phải bảo đảm cmdlet/module khả dụng trong runtime đích. Các thread job có thể chia sẻ object tham chiếu hoặc tài nguyên process, nên cần tránh race condition, khóa sai và truy cập đồng thời không kiểm soát.

Trong cả hai trường hợp cần biết: đã chờ tất cả worker chưa, có lỗi chưa thu không, khi cancel có yêu cầu dừng các job chưa, và tài nguyên mở trong job đã được đóng chưa. Một pipeline có vài kết quả không chứng minh mọi process khác được nó spawn đã ngừng.

## 22. PowerShell `Start-Process`: giữ Process handle và chờ

Khi khởi chạy chương trình ngoài, `Start-Process -PassThru` có thể trả đối tượng `System.Diagnostics.Process`:

```powershell
$process = Start-Process -FilePath 'pwsh' -ArgumentList @(
    '-NoProfile', '-Command', 'Start-Sleep -Seconds 2'
) -PassThru

try {
    $process.WaitForExit()
    Write-Output "ExitCode: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
```

Ví dụ cần `pwsh` có trên `PATH`; trên máy chỉ có Windows PowerShell 5.1 phải chọn executable thích hợp. Chuỗi `Start-Sleep -Seconds 2` là mã cố định do người viết kiểm soát. **Không ghép dữ liệu người dùng** thành một chuỗi `-Command` rồi mặc định an toàn về quoting.

`-PassThru` giúp giữ handle; nếu không, script có thể không biết process nào cần chờ hoặc dừng. `Start-Process -Wait` cũng là lựa chọn khi muốn PowerShell chờ ngay trong lệnh gọi, nhưng hành vi đối với **process tree** có chi tiết tùy phiên bản/nền tảng.

`Start-Process` khác `Start-Job`: `Wait-Job` không chờ `Process` object, và `Process.WaitForExit()` không thay cho `Receive-Job` khi cần nhận kết quả của job PowerShell.

## 23. PowerShell: timeout đối với native process

`Process.WaitForExit(milliseconds)` giúp đặt giới hạn chờ cho **process trực tiếp**:

```powershell
$process = Start-Process -FilePath 'pwsh' -ArgumentList @(
    '-NoProfile', '-Command', 'Start-Sleep -Seconds 30'
) -PassThru

try {
    $completed = $process.WaitForExit(3000)

    if (-not $completed) {
        if (-not $process.HasExited) {
            $process.Kill()
        }
        $process.WaitForExit()
        throw 'Process vượt quá 3 giây'
    }

    if ($process.ExitCode -ne 0) {
        throw "Process lỗi: $($process.ExitCode)"
    }
}
finally {
    try {
        if (-not $process.HasExited) {
            $process.Kill()
            $process.WaitForExit()
        }
    }
    finally {
        $process.Dispose()
    }
}
```

Đây là ví dụ cưỡng bức hủy **process được giữ trong handle**, kể cả khi một bước khác trong khối `try` gặp exception; nó chưa phải mẫu graceful shutdown toàn diện. Ứng dụng thật nên thử gửi yêu cầu dừng mềm nếu chương trình có giao thức phù hợp, sau đó mới cưỡng bức khi hết thời gian; đồng thời bắt exception/race khi process vừa tự thoát trước lệnh hủy.

`Kill()` trên như viết không bảo đảm dừng mọi descendant. Các phiên bản .NET hiện đại có API hỗ trợ hủy process tree trong những tình huống/nền tảng nhất định, nhưng phải kiểm tra runtime và phạm vi thật. Windows còn có **Job Objects** do OS/supervisor quản lý tập process; chúng **không đồng nghĩa** PowerShell `Start-Job`.

## 24. Windows: kết thúc process cha không luôn dừng process con

Trên Windows, một native process có thể tạo process khác bằng API hệ điều hành. Khi process cha kết thúc, **không có quy tắc tổng quát rằng toàn bộ process con tự bị dừng**.

Ví dụ một script gọi:

```powershell
Start-Process -FilePath 'some-worker.exe'
Write-Output 'Script kết thúc'
```

Đây là ví dụ minh họa: `some-worker.exe` là tên giả định, không phải chương trình cài sẵn. Nếu worker được khởi chạy độc lập và không có cơ chế giám sát, nó có thể còn chạy sau thông báo.

Để quản lý đúng vòng đời:

- Dùng `-PassThru` và `Wait-Process`/`WaitForExit()` khi cần chờ process đã khởi chạy.
- Dùng `Stop-Process` hoặc `Process.Kill()` chỉ với đúng process thuộc quyền quản lý, không phải mọi PID trùng tên executable.
- Nếu ứng dụng tự spawn descendant, ưu tiên **Windows Job Objects**, service manager hoặc API hủy process tree phù hợp và được kiểm chứng.
- Với Windows Service, dùng **Service Control Manager** và cmdlet dịch vụ phù hợp, không chỉ hủy tiến trình ngẫu nhiên.

Không dùng `Get-Process | Where-Object ProcessName -eq ... | Stop-Process` để “dọn mọi worker” khi có nguy cơ trùng tên với process của người dùng hoặc ứng dụng khác.

## 25. Định nghĩa “hoàn tất” theo toàn bộ workflow, không theo một PID

Giả sử script:

1. Khởi động database thử nghiệm.
2. Chờ database sẵn sàng.
3. Chạy unit/integration tests.
4. Thu log.
5. Dừng database.

Nếu bước 3 kết thúc, **workflow chưa hoàn tất** cho đến khi bước 4 và 5 được xử lý theo chính sách. Một exit code `0` từ test runner không chứng minh database đã dừng.

Một thiết kế vòng đời phù hợp:

```text
START test service
  -> WAIT readiness
  -> RUN tests (theo timeout)
  -> COLLECT result/logs
  -> STOP test service (grace period)
  -> WAIT for confirmed shutdown
  -> RETURN overall status
```

Khi test thất bại, cleanup vẫn chạy; nhưng **lỗi dọn dẹp** cũng cần được ghi nhận, không được thay thế hoàn toàn mã lỗi gốc hay im lặng bỏ qua nếu nó dẫn đến tài nguyên bị bỏ lại.

Nếu dịch vụ không khởi động thành công, phải dọn phần tài nguyên **đã tạo được**. Điều này đòi hỏi đăng ký cleanup **ngay sau khi tạo**, thay vì chỉ đặt ở cuối nhánh thành công.

## 26. CI/CD: shell đã thoát nhưng runner vẫn còn tài nguyên

Hệ thống CI thường chạy nhiều bước trên một máy/VM/container. Khi bước khởi động server test bằng `&` rồi kết thúc ngay, có thể xuất hiện:

- Server test tiếp tục giữ cổng khiến bài kiểm thử của bước sau xung đột.
- Worker ghi log sau thời điểm CI đã lưu artifact.
- Công việc nền bị runner dừng bất ngờ khi job kết thúc mà chưa nhận được kết quả.
- Một process cháu giữ stdout/stderr mở khiến bước thu log không nhận EOF, dù process cha đã thoát.
- Job báo xanh nhưng quá trình build/test ở nền vẫn thất bại.

Một mẫu đáng ngờ:

```bash
#!/usr/bin/env bash

run-integration-tests &
printf 'CI step completed\n'
```

Nếu `run-integration-tests` là function/chương trình thật được chạy nền, phải giữ định danh và `wait`; nếu muốn hủy khi hết giờ, dùng timeout/supervisor được runner hỗ trợ.

Trong CI, **không nên phụ thuộc vào việc runner chắc chắn sẽ dọn tất cả process** theo cùng cách ở mọi nhà cung cấp. Cơ chế cancel, timeout, sandbox, process group và cleanup có thể khác nhau giữa runner, OS và container.

Khi pipeline báo thành công, hãy kiểm tra **mã thoát của bước chính**, **trạng thái từng worker** và **việc dọn dịch vụ tạm**, không chỉ dựa vào dòng chữ “done” trên màn hình.

## 27. Container, PID 1 và cơ chế reap

Trong Linux container, process có PID 1 ở namespace PID có trách nhiệm đặc biệt trong quản lý tiến trình và nhận tín hiệu. Nếu entrypoint shell spawn nhiều child, không chờ/reap và không forward signal đúng, container có thể gặp vấn đề khi dừng hoặc tồn tại zombie.

Một container chỉ chạy **một ứng dụng chính** có thể dùng kiểu gọi cuối:

```bash
#!/usr/bin/env bash
set -e

# Chuẩn bị cấu hình ở đây...
exec /app/server
```

`exec` thay shell bằng server sau khi phần chuẩn bị đã xong; không còn shell trung gian cần forward tín hiệu cho một child duy nhất. `/app/server` là đường dẫn minh họa, không phải chương trình có sẵn.

Nhưng khi một container chạy **nhiều tiến trình** hoặc ứng dụng có khả năng spawn child, nên dùng **init nhỏ hoặc process supervisor** có quy tắc reaping, signal forwarding và shutdown được kiểm thử.

Khi runtime yêu cầu dừng container, thường có **khoảng thời gian ân hạn** trước khi cưỡng bức kết thúc theo chính sách triển khai. Không xây dựng giả định rằng `trap EXIT` chắc chắn chạy sau một lần kết thúc cưỡng bức hoặc khi node mất điện.

## 28. Đầu ra stdout/stderr và pipe được kế thừa có thể giữ job “treo”

Một tiến trình nền có thể thừa hưởng **file descriptor 0, 1, 2** (stdin/stdout/stderr) từ shell:

```bash
sleep 30 &
```

Ví dụ `sleep` không chủ động ghi gì, nhưng process khác có thể giữ pipe kết nối tới hệ thống thu log. Khi parent thoát, một **descendant vẫn giữ đầu ghi của pipe**, khiến bên nhận chưa thấy EOF và đợi dù parent đã kết thúc.

Nếu công việc **cố ý được tách khỏi terminal**, cần xác định rõ luồng vào ra:

```bash
# Chỉ minh họa cú pháp redirect cho tác vụ cố ý tách:
# long_running_command </dev/null >>./worker.log 2>&1 &
```

Ở đây:

- `</dev/null` khiến lệnh không chờ input từ terminal.
- `>>./worker.log` ghi thêm stdout vào một tệp.
- `2>&1` trộn stderr của worker vào cùng đích stdout.

**Redirect không phải quản lý vòng đời.** Lệnh vẫn có thể chạy sót; tệp log có thể chứa thông tin nhạy cảm; nếu đường dẫn log không được kiểm soát, có thể ghi vào vị trí sai. Với công việc phải hoàn tất cùng script, **chờ hoặc dừng worker**, không chỉ chuyển hướng output.

Đối với CLI trả dữ liệu máy đọc được, nên giữ **stdout cho dữ liệu**, stderr cho chẩn đoán và mã thoát cho trạng thái. Không nên trộn log vào một pipeline JSON/CSV khi bên nhận không được thiết kế đọc dữ liệu trộn.

## 29. PID file và lock file không thay thế supervisor

Một số script viết PID vào tệp:

```bash
# Ví dụ minh họa, không phải giải pháp locking an toàn:
# printf '%s\n' "$worker_pid" > ./worker.pid
```

Rủi ro:

- **PID reuse:** sau khi process cũ thoát, PID ấy có thể được hệ điều hành cấp lại cho process khác.
- **Tệp cũ:** script bị `SIGKILL`/mất điện không chạy cleanup, để lại PID file.
- **Race condition:** hai lần chạy có thể cùng kiểm tra “chưa có file” rồi cùng tạo.
- **Quyền và symlink:** tệp do bên khác tạo có thể dẫn script tới đối tượng không mong muốn.
- **CWD:** `./worker.pid` trỏ khác nhau giữa terminal và CI.

Không đọc PID file không tin cậy rồi gọi `kill` trực tiếp mà không xác minh chủ sở hữu và bối cảnh. Với tác vụ không được chạy trùng, ưu tiên **khóa có tính nguyên tử** do OS hoặc thư viện quản lý, hoặc scheduler/service manager có chính sách concurrency.

Trên Linux, `flock` (nếu có) thường được dùng để kiểm soát khóa, nhưng nó không thuộc POSIX shell và còn phụ thuộc cách **file descriptor được kế thừa** bởi child. Một lock có thể tồn tại lâu hơn script nếu descendant vẫn giữ descriptor liên quan; cần thiết kế/kiểm thử phạm vi thực tế.

Tệp PID hoặc lock chỉ là **một phần của hệ thống phối hợp**, không phải bằng chứng công việc đã ngừng.

## 30. Case study Bash: khởi động dịch vụ thử nghiệm và luôn dọn

Giả sử bài kiểm thử cần một dịch vụ tạm thời chạy trong lúc test, nhưng không được sống tiếp sau script. Để không phụ thuộc một máy chủ thật, dùng `sleep 30` làm **dịch vụ giả lập**.

Tạo tệp `test-with-service.bash`:

```bash
#!/usr/bin/env bash
set -u

service_pid=''

cleanup() {
    local original_status=$?
    trap - EXIT

    if [[ -n $service_pid ]]; then
        printf 'Dừng dịch vụ giả lập PID=%s\n' "$service_pid" >&2
        kill -TERM "$service_pid" 2>/dev/null || :
        wait "$service_pid" 2>/dev/null || :
        service_pid=''
    fi
    return "$original_status"
}

# Đăng ký cleanup trước khi khởi động dịch vụ.
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 30 &
service_pid=$!
printf 'Đã khởi động dịch vụ giả lập PID=%s\n' "$service_pid" >&2

# Công việc kiểm thử giả lập trong 1 giây.
if sleep 1; then
    printf 'TEST_OK\n'
else
    status=$?
    printf 'TEST_ERROR=%s\n' "$status" >&2
    exit "$status"
fi
```

Khi phần test thành công, script đi tới `EXIT` và cleanup gửi tín hiệu dừng tới `sleep` giả lập rồi `wait`. Nếu người dùng yêu cầu dừng qua các tín hiệu được trap, cleanup cũng được gọi.

**Bốn giới hạn của mẫu:**

1. Nó quản lý **một child trực tiếp** mà Bash đã spawn, không kiểm soát toàn bộ cây tiến trình của một ứng dụng phức tạp.
2. Nó dựa trên child có thể dừng với `SIGTERM`; một server có handler treo cần timeout và chính sách leo thang riêng.
3. Nó không vượt qua được `SIGKILL`, mất điện hoặc một lần runner buộc dừng không cho thời gian ân hạn.
4. Nếu process được tạo trong môi trường khác (job control, terminal, container), cần kiểm tra lại cách forward signal, PID và trách nhiệm dọn dẹp.

Nếu thay `sleep 30` bằng server thật, **không nên mặc định rằng “đã spawn” = “đã sẵn sàng”**. Hãy dùng readiness probe/health check hoặc giao thức khởi động của server; đồng thời kiểm tra rằng worker test không chạy khi service chưa sẵn sàng.

## 31. Case study PowerShell: thu kết quả và dọn job test

PowerShell có thể quản lý một job thử nghiệm trong phạm vi script:

```powershell
$job = $null

try {
    $job = Start-Job -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{
            TestSuite = 'smoke'
            Success = $true
        }
    }

    $finished = Wait-Job -Job $job -Timeout 10
    if ($null -eq $finished) {
        throw 'Smoke test quá thời gian'
    }

    if ($job.State -ne 'Completed') {
        throw "Smoke test không hoàn tất thành công: $($job.State)"
    }

    $result = Receive-Job -Job $job -ErrorAction Stop
    if (-not $result.Success) {
        throw 'Smoke test trả trạng thái thất bại'
    }

    Write-Output $result
}
finally {
    if ($null -ne $job) {
        if ($job.State -in @('Running', 'NotStarted')) {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }
}
```

Điểm khác với việc chỉ `Start-Job` rồi thoát:

- Script **lưu job object** và giữ nó trong phạm vi `try/finally`.
- Có **timeout**, kiểm tra `State` và **thu output**.
- Khi xảy ra lỗi, `finally` cố dừng job còn chạy và xóa record.

Với một job thật sinh **native child processes**, vẫn cần quản lý riêng những child đó hoặc đặt toàn bộ công việc dưới supervisor phù hợp. `Stop-Job` không được coi là bảo đảm hủy mọi tiến trình cháu.

## 32. Ma trận kiểm thử vòng đời công việc

Trước khi dùng script trong CI/production, nên thử ít nhất:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Không có worker nào được tạo | Script thoát mà cleanup không gửi tín hiệu tới PID rỗng |
| Một worker chạy thành công | `wait` trả 0; script báo thành công sau khi worker xong |
| Một worker thất bại | Script thu mã khác 0 và báo lỗi đúng |
| Hai worker, một worker thất bại | Chính sách chờ/hủy worker còn lại được thực thi |
| Ctrl+C khi script đang chờ | Handler được kích hoạt nếu shell nhận tín hiệu; cleanup chạy |
| Supervisor gửi `SIGTERM` tới PID script | Không phụ thuộc việc child tự nhận cùng tín hiệu |
| Child bỏ qua `SIGTERM` | Có giới hạn chờ và chính sách cưỡng bức được kiểm soát |
| Worker spawn grandchild | Grandchild không bị bỏ sót, hoặc được supervisor nhận ownership |
| Script bị `SIGKILL` | Hệ thống ngoài có thể dọn, không kỳ vọng `trap` chạy |
| Job PowerShell timeout | Có `Stop-Job` và xử lý trạng thái |
| Native process PowerShell timeout | Stop/Kill đúng process, kiểm tra descendant và output |
| Chạy trong IDE khác terminal | Interpreter, `PATH`, CWD, quyền và tín hiệu được xác minh |
| Runner CI cancel job | Theo dõi process, log, cổng và tệp sau cancel |
| Chạy lại ngay sau một lần lỗi | Không trùng job, không còn port/lock ngoài ý muốn |
| Tên tệp/log có khoảng trắng | Quoting đúng, không parse sai đối số |

**Không thử bằng cách gửi tín hiệu hủy tới PID hệ thống bất kỳ.** Chỉ dùng worker thử nghiệm do chính bài tập tạo và xác minh process thuộc phạm vi của mình, ưu tiên sandbox/container thử nghiệm.

Một bài kiểm tra tốt có thể đo số lượng process **trước, trong và sau** khi chạy, nhưng kết luận phải dựa trên **handle/PID hoặc phạm vi cô lập đã được kiểm chứng**. Đừng chỉ nhìn `ps | grep tên`: tên process trùng nhau và PID reuse có thể gây kết luận sai.

## 33. Quy trình chẩn đoán khi script thoát mà việc vẫn chạy

Khi gặp worker chạy sót, nên kiểm tra theo thứ tự:

1. **Xác định môi trường:** script chạy trong Bash, POSIX `sh`, PowerShell, WSL, container hay CI runner nào? Có job control, init/supervisor hoặc giới hạn signal riêng không?
2. **Xác định nơi spawn:** lệnh có `&`, `Start-Job`, `Start-Process`, pipeline nền, process substitution hoặc chương trình native tự fork không?
3. **Xác định chủ sở hữu vòng đời:** script có phải đợi công việc không, hay công việc được cố ý chuyển cho service manager?
4. **Kiểm tra handle:** ngay khi spawn có lưu `$!`, job object hoặc Process handle không? Có khả năng chúng đã bị ghi đè hoặc mất phạm vi?
5. **Kiểm tra chờ:** có `wait`/`Wait-Job`/`WaitForExit()` thật không? Có đọc mã thoát và thu lỗi từng worker không?
6. **Kiểm tra hủy:** `SIGINT`/`SIGTERM` có đến **đúng process** không? Có handler cleanup nhưng chưa được đăng ký hoặc bị ghi đè không?
7. **Kiểm tra descendant:** parent có spawn helper/daemon khác không? Process group hoặc Job Object có cô lập đúng tập công việc không?
8. **Kiểm tra thời gian:** worker có thể bỏ qua `SIGTERM` hoặc treo trong cleanup không? Timeout/leo thang đã được định nghĩa chưa?
9. **Kiểm tra tài nguyên:** cổng, file handle, pipe stdout/stderr, temp files, lock và log còn mở bởi process nào?
10. **Kiểm tra trạng thái:** lỗi của worker có bị shell nền hoặc pipeline che khuất không? `wait` có trả lỗi nhưng script vẫn `exit 0` không?
11. **Kiểm tra chính sách runner:** khi cancel CI/container, ai gửi tín hiệu, thời gian ân hạn là bao nhiêu và process nào bị cưỡng bức dừng?
12. **Kiểm tra an toàn:** mọi PID/PGID dùng để gửi tín hiệu có được tạo và xác minh trong phạm vi sở hữu không?

Trong Bash có thể quan sát các giá trị không nhạy cảm:

```bash
printf 'shell PID=%s, current Bash PID=%s\n' "$$" "$BASHPID"
printf 'worker PID=%s\n' "$worker_pid"
```

`BASHPID` là biến Bash, không portable sang POSIX `sh`; `$$` và `BASHPID` còn có hành vi khác trong subshell. Những giá trị này hỗ trợ chẩn đoán, **không đủ để chứng minh toàn bộ cây tiến trình đã được quản lý**.

Tránh bật `set -x` trong môi trường có secrets nếu không có biện pháp bảo vệ: trace có thể ghi đối số, biến môi trường, URL và token vào log.

## 34. Bài tập thực hành

**Bài 1 — Công việc nền.** Tạo script Bash khởi chạy `sleep 5 &` rồi in `done`. Giải thích vì sao `done` không chứng minh child đã hoàn tất. Chỉ thực hiện với `sleep` do bạn tạo.

**Bài 2 — `$!`.** Khởi chạy hai lệnh `sleep` nền; lưu `$!` ngay sau mỗi lệnh. Vì sao không thể chỉ dùng giá trị `$!` cuối để đại diện cả hai?

**Bài 3 — Thu mã thoát.** Dùng `false &`, rồi `wait "$pid"`. Tạo nhánh `if/else` để script trả lỗi khi child thất bại.

**Bài 4 — Nhiều worker.** Dùng mảng PID trong Bash để khởi chạy ba worker thử, chờ từng worker và đếm bao nhiêu worker lỗi. Vì sao `wait` không đối số chưa phải cơ chế tổng hợp lỗi đầy đủ?

**Bài 5 — Orphan và zombie.** Giải thích khác biệt giữa process vẫn chạy sau khi parent thoát và process đã kết thúc nhưng chưa được reap. Vì sao không nên `kill -9` một zombie?

**Bài 6 — Tín hiệu.** Phân biệt `SIGINT`, `SIGTERM`, `SIGKILL` và những tình huống `trap` không thể chạy. Khi nào cần dừng mềm trước?

**Bài 7 — Cleanup.** Dùng mẫu `trap EXIT` ở mục 11 với một worker `sleep` do bạn tạo. Kiểm tra trạng thái sau khi worker hoàn tất và sau một lần yêu cầu script dừng.

**Bài 8 — Thứ tự đăng ký trap.** Vì sao phải đăng ký cleanup ngay khi chuẩn bị tạo worker? Điều gì xảy ra nếu script lỗi sau khi khởi chạy child nhưng trước khi tạo handler?

**Bài 9 — `set -e`.** Chạy script có `false &` và `set -e`. Giải thích vì sao shell cha chưa chắc biết lỗi nếu không `wait`.

**Bài 10 — `wait -n`.** Trong Bash phiên bản hỗ trợ, so sánh chờ lần lượt từng PID với `wait -n`. Nêu tại sao một lần `wait -n` chưa thu đủ kết quả của mọi worker.

**Bài 11 — Process tree.** Vẽ cây process gồm script, worker và grandchild. Vì sao `kill -TERM "$worker_pid"` không mặc định bảo đảm grandchild dừng?

**Bài 12 — Process group.** Giải thích vì sao tín hiệu gửi tới một PGID âm có phạm vi rộng và không nên dùng khi chưa tạo/xác minh nhóm riêng.

**Bài 13 — Timeout.** So sánh dừng mềm có thời gian ân hạn với dừng cưỡng bức ngay. Trên hệ có GNU `timeout`, giải thích ý nghĩa `--signal` và `--kill-after` mà không giả định tiện ích có mặt trên mọi Unix.

**Bài 14 — `nohup`/`disown`.** Một nhóm đang dùng `nohup server &` để tránh server bị tắt khi script thoát. Với server thử nghiệm chỉ dùng trong test, vì sao đó thường là lựa chọn sai?

**Bài 15 — `exec`.** Khi chỉ có một foreground server, `exec server` có thể giúp gì? Vì sao `exec` sau khi spawn nhiều worker cần dọn dẹp có thể phá vỡ thiết kế?

**Bài 16 — PowerShell job.** Tạo `Start-Job` trả một đối tượng. Dùng `Wait-Job`, kiểm tra `State`, `Receive-Job` và `Remove-Job`. Nêu khác biệt giữa “job đã kết thúc” và “job thành công”.

**Bài 17 — PowerShell timeout.** Dùng `Wait-Job -Timeout` với job `Start-Sleep`, rồi `Stop-Job` nếu cần. Vì sao `Remove-Job` không thay thế quá trình dừng?

**Bài 18 — PowerShell native process.** Khởi chạy một process thử bằng `Start-Process -PassThru` và chờ bằng `WaitForExit()`. So sánh với `Wait-Job`; chú ý descendant không tự được quản lý.

**Bài 19 — Container.** Một entrypoint khởi chạy hai worker và chạy như PID 1. Hãy đề xuất cơ chế xử lý `SIGTERM`, reaping và timeout shutdown. Khi nào cần init/supervisor?

**Bài 20 — CI/CD.** Một pipeline khởi động server test ở nền, chạy test rồi thoát. Thiết kế các bước readiness, test, thu log, dừng server và xác minh cổng đã được giải phóng.

**Bài 21 — Pipe bị giữ mở.** Một child/grandchild thừa hưởng stdout kết nối với bộ thu log. Vì sao script có thể thoát nhưng hệ thống thu output vẫn chưa nhận EOF?

**Bài 22 — Lock/PID file.** Tệp `worker.pid` còn tồn tại nhưng process cũ đã thoát. Vì sao không thể tin số PID trong file để hủy một process mới? Đề xuất cơ chế khóa/supervisor tốt hơn.

**Bài 23 — Ma trận thử nghiệm.** Tạo bảng cho các tình huống: thành công, child lỗi, Ctrl+C, SIGTERM, timeout, grandchild và chạy lại. Với mỗi tình huống, ghi trạng thái mong đợi và cách xác minh mà không gây ảnh hưởng process khác.

**Bài 24 — Thiết kế tổng hợp.** Xây dựng một mô tả giao diện `start → wait → stop → collect` cho công cụ chạy hai worker, hỗ trợ timeout, log tách stdout/stderr và mã thoát nhất quán. Chọn Bash hoặc PowerShell, giải thích những giới hạn của giải pháp.

## 35. Ghi nhớ

- **Script đã thoát không có nghĩa tất cả công việc nó tạo đã hoàn tất.** Mọi worker cần được **chờ, hủy hoặc bàn giao ownership** theo chính sách rõ ràng.
- Trong Bash, **`&` tạo lệnh nền; `$!` giúp lưu định danh liên quan; `wait` thu trạng thái**. Khi có nhiều child, cần giữ danh sách PID/job và kiểm tra từng kết quả.
- **`wait` không đối số và `set -e` không thay thế kiểm tra lỗi từng worker.** `pipefail` chỉ điều chỉnh trạng thái pipeline, không quản lý toàn bộ cây tiến trình.
- **`trap EXIT` giúp cleanup nhưng không tự tìm/hủy child**, không chạy sau `SIGKILL` và không bảo đảm mọi descendant được dừng.
- **`SIGTERM` là yêu cầu dừng, không phải xác nhận đã dừng**. Shutdown đáng tin cậy cần chờ, timeout và cơ chế leo thang đúng phạm vi.
- **Process group/session khác cây cha–con**. Không gửi tín hiệu đến PGID hoặc PID lấy từ nguồn không đáng tin cậy.
- **`nohup`, `disown` và `setsid` nhằm tách công việc**, không phải cách chữa lỗi chạy sót trong build/test.
- Trong PowerShell, **`Start-Job` khác `Start-Process`**. Dùng `Wait-Job`/`Receive-Job`/`Stop-Job`/`Remove-Job` cho job, và `Process` handle/`WaitForExit()` cho native process.
- **Windows Job Objects, Unix service manager, init trong container và CI supervisor** giúp quản lý nhiều process tốt hơn một script tự gửi `kill` theo tên.
- **Log, pipe, port, lock và temp file là một phần vòng đời**; còn tài nguyên mở có thể là dấu hiệu worker chưa thực sự được dọn.
- **Thử cả thành công, thất bại, hủy, timeout và chạy lại**, trên đúng interpreter/OS/runner đích trước khi triển khai.

Tránh **công việc chạy sót sau khi script đã kết thúc** là bài toán **sở hữu và kiểm soát vòng đời**, không chỉ thêm `&` hoặc gọi `kill`. Một workflow Bash–PowerShell đáng tin cậy luôn biết công việc nào đang chạy, ai chịu trách nhiệm thu kết quả, khi nào cần dừng và cách xác minh toàn bộ tài nguyên đã được bàn giao hoặc dọn dẹp.
