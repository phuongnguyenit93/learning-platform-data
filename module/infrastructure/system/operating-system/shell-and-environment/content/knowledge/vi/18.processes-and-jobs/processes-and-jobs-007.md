# Giới hạn số tiến trình chạy đồng thời

> **Chương:** Tiến trình và tác vụ
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script cần xử lý 200 tệp log hoặc gọi chương trình kiểm tra cho hàng trăm thư mục. Nếu chạy tuần tự, tác vụ có thể chậm vì phải chờ từng chương trình. Nhưng nếu thêm dấu `&` cho **mọi** lệnh, script có thể tạo cùng lúc hàng trăm tiến trình, làm cạn RAM, file descriptor, kết nối tới dịch vụ hoặc giới hạn tiến trình của tài khoản. Có trường hợp máy vẫn hoạt động nhưng dữ liệu đầu ra bị ghi đè; có trường hợp CI báo thành công trước khi tác vụ nền kết thúc.

Giải pháp là **giới hạn số tác vụ được chạy đồng thời**: cho tối đa \(N\) công việc đang hoạt động, giữ những công việc khác chờ đến khi có chỗ trống, thu đầy đủ **mã thoát** và dọn dẹp an toàn. Đây là bài toán điều phối ở cấp script, khác với giới hạn tổng số PID do hệ điều hành áp đặt hay số lõi CPU hiện có.

Bài học xây nền tảng từ POSIX `sh` và Bash với `&`, `$!`, `wait`, rồi mở rộng sang `wait -n`, `xargs -P`, GNU Parallel, PowerShell 7 và công cụ điều phối Windows. Mọi ví dụ thực hành chính đều dùng công việc giả lập bằng `sleep` và `printf`, không tự gọi mạng, xóa file hoặc khởi chạy tải nặng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tiến trình**, **shell job**, **thread**, **runspace** và **tác vụ logic**.
2. Giải thích vì sao một giới hạn đồng thời cần thiết dù máy có nhiều CPU.
3. Khởi chạy lệnh nền với `&`, lấy PID bằng `$!`, và chờ đúng job bằng `wait "$pid"`.
4. Hiểu vì sao `wait` không đối số không thay thế được kiểm tra status của từng job.
5. Xây một **bộ giới hạn đồng thời portable trong POSIX sh** mà không cần Bash array hoặc `wait -n`.
6. Nhận diện hiệu ứng **head-of-line blocking** của hàng đợi chờ theo thứ tự khởi chạy.
7. Dùng `wait -n` của Bash khi phù hợp, hiểu giới hạn phiên bản và cách thu mã lỗi.
8. Phân biệt `xargs -P`, GNU Parallel và việc tự quản lý job bằng shell.
9. Giải thích `ForEach-Object -Parallel -ThrottleLimit` của PowerShell 7 và khác biệt với `Start-Job`.
10. Phân biệt giới hạn đồng thời, rate limit, CPU quota, memory limit và PID limit.
11. Xử lý lỗi khởi chạy, mã thoát, tín hiệu, log và cleanup mà không bỏ rơi job.
12. Kiểm thử script với giới hạn `1`, giới hạn nhỏ hơn số job, job thất bại và job hoàn thành không theo thứ tự.

## 2. Bài toán: tuần tự, không giới hạn và có giới hạn

Giả sử có tám tác vụ độc lập, mỗi tác vụ cần khoảng một giây để chờ I/O.

**Chạy tuần tự:**

```sh
for item in 1 2 3 4 5 6 7 8; do
    printf 'Start item %s\n' "$item"
    sleep 1
done
```

Lệnh `sleep` chỉ giả lập thời gian chờ; bài toán thực có thể là đọc log, tải dữ liệu hoặc gọi một chương trình đã được xác thực. Mỗi lượt đợi xong mới bắt đầu lượt tiếp theo.

**Chạy nền không giới hạn:**

```sh
for item in 1 2 3 4 5 6 7 8; do
    (
        printf 'Start item %s\n' "$item"
        sleep 1
    ) &
done

wait
```

Tám nhóm công việc có thể được khởi chạy gần như cùng lúc. Với tám job giả lập, điều đó thường không đáng ngại; với 80.000 job thật, cách làm này có thể gây sự cố. Đặc biệt, `wait` không đối số ở cuối **không bảo đảm mã thoát cuối đại diện cho mọi child thất bại**.

**Chạy có giới hạn:** Chỉ khởi chạy tối đa, chẳng hạn, ba job. Khi bộ điều phối chờ được một job hoàn tất, nó mới cho phép khởi chạy job tiếp theo. Kết quả cần đạt là:

- Không có quá ba job được bộ điều phối cho chạy đồng thời.
- Mọi job được đợi hoặc được hủy theo chính sách rõ ràng.
- Lỗi của một job không bị một lệnh `printf` thành công che mất.
- Việc sắp xếp lịch không mặc định làm thay đổi dữ liệu nghiệp vụ.

## 3. Phân biệt process, job và concurrency slot

Một **tiến trình** (*process*) là một thực thể thực thi được hệ điều hành quản lý, có danh tính như PID trên nhiều hệ. **Shell job** là đơn vị mà shell quản lý khi chạy các lệnh ở foreground/background; một job có thể gồm **nhiều tiến trình** nếu nó là pipeline. **Thread** thuộc tiến trình; một chương trình có thể sử dụng nhiều thread dù chỉ được shell tính là một job. **Tác vụ logic** là phần việc ứng dụng cần hoàn thành, có thể chứa nhiều tiến trình, thread hoặc yêu cầu mạng.

| Đơn vị | Ví dụ | Điều một semaphore/job limiter thường kiểm soát |
| --- | --- | --- |
| **Shell job** | `process_one "$file" &` | Số job mà script cho phép bắt đầu. |
| **Tiến trình hệ điều hành** | `gzip`, `sort`, `curl` | Có thể nhiều hơn số shell job vì một job gọi nhiều chương trình con. |
| **Thread** | Một công cụ giải nén dùng tám worker thread. | Không tự bị chặn bởi giới hạn số job shell. |
| **PowerShell runspace** | Một lượt `ForEach-Object -Parallel`. | Số runspace/scriptblock đồng thời theo `ThrottleLimit`. |
| **Yêu cầu dịch vụ** | Một job tạo năm HTTP request song song. | Không nhất thiết bằng số job đang chạy. |

**Hợp đồng cần nêu chính xác:** “Tối đa 4 job được script này khởi chạy đồng thời” không đồng nghĩa “toàn hệ thống chỉ có 4 PID” hay “chỉ có 4 HTTP request”. Mọi kết luận về CPU, RAM và tác vụ con phải xét thêm hành vi của chương trình bên trong từng job.

## 4. Vì sao không chọn N càng lớn càng tốt?

Giới hạn đồng thời là một quyết định cân bằng:

- **CPU-bound:** N quá lớn khiến nhiều tác vụ tranh lõi CPU, gây chuyển ngữ cảnh và tăng RAM.
- **I/O-bound:** N vừa phải có thể che thời gian chờ đĩa/mạng và cải thiện tổng thời gian.
- **Giới hạn bộ nhớ:** Mỗi job có thể dùng vài trăm MB, khiến N=20 không khả thi trên máy nhỏ.
- **Tài nguyên hệ điều hành:** Tiến trình, descriptor, socket và handle đều có giới hạn.
- **Dịch vụ ngoài:** Database, API hoặc server chia sẻ có thể từ chối kết nối hay throttling.
- **Chi phí và an toàn dữ liệu:** Nhiều tác vụ đồng thời có thể ghi cùng file, cùng bảng hoặc cùng đối tượng lưu trữ.

Ví dụ, nếu mỗi job có lúc cần 300 MiB RAM, thì tám job có thể cần xấp xỉ 2.400 MiB **chỉ cho phần bộ nhớ đó**. Đây là phép tính lập kế hoạch thô, không phải cam kết đo chính xác; còn có RAM của hệ điều hành, bộ đệm và các tiến trình con.

Một giá trị khởi đầu hợp lý cho bài lab thường là **2 hoặc 3**, sau đó đo đạc theo workload thực. Không có một con số mặc định đúng cho mọi hệ thống.

## 5. Trực quan hóa bộ giới hạn ba chỗ

```mermaid
flowchart LR
    Q["Hàng đợi: T4, T5, T6, ..."]
    S["Bộ điều phối: tối đa 3 slot"]
    A["Slot 1: T1"]
    B["Slot 2: T2"]
    C["Slot 3: T3"]
    W["Chờ hoàn tất và thu status"]
    N["Nạp tác vụ kế tiếp"]

    Q --> S
    S --> A
    S --> B
    S --> C
    A --> W
    B --> W
    C --> W
    W --> N --> S
```

Mô hình gồm:

1. **Đầu vào hữu hạn hoặc hàng đợi được kiểm soát.**
2. **Giới hạn N** được xác thực và lớn hơn 0.
3. **Bộ theo dõi job đang hoạt động.**
4. **Cơ chế hoàn tất** (`wait`, job status, event/callback).
5. **Chính sách lỗi**: tiếp tục thu kết quả, dừng nhận việc mới hoặc hủy.
6. **Đầu ra và log** không bị các job ghi đè lẫn nhau.

Khi một slot được giải phóng, bộ điều phối có thể mở job mới. Một thiết kế đúng phải giữ bất biến: **số job đã khởi chạy nhưng chưa được bộ điều phối ghi nhận hoàn tất không vượt quá N**.

## 6. `&`: khởi chạy bất đồng bộ trong POSIX sh/Bash

Dấu `&` ở cuối một danh sách lệnh yêu cầu shell không đợi tác vụ hoàn tất trước khi tiếp tục:

```sh
sh -c 'sleep 1; printf "Child completed\n"' &
pid=$!

printf 'Background PID: %s\n' "$pid"
```

Ngay sau `&`, `$!` là PID của job bất đồng bộ gần nhất trong ngữ cảnh shell. **Phải lưu ngay** vì một lệnh nền khác có thể thay đổi `$!`.

Mẫu gọi nhiều job:

```sh
sleep 2 &
pid_a=$!

sleep 1 &
pid_b=$!

printf 'Started jobs: %s, %s\n' "$pid_a" "$pid_b"
```

### Những điểm cần nhớ

- `&` không biến chương trình bên trong thành “chỉ chạy một thread”.
- Lệnh được đặt nền có thể còn gọi nhiều tiến trình con.
- Lệnh khởi chạy nền có thể được shell xem là khởi động thành công, **dù bản thân tác vụ thất bại sau đó**.
- `$!` không phải biến chứa mã thoát; nó chứa **PID/định danh tiến trình** cho việc chờ hoặc quản lý job.
- Nếu quá trình dùng pipeline, cách job/PID được quản lý cần xét theo shell và cấu trúc pipeline.
- `&` không tự làm output trở nên an toàn khi nhiều job in hoặc ghi cùng một nơi.

## 7. `wait "$pid"`: lấy kết quả thật của một job nền

Khi gọi:

```sh
sh -c 'exit 7' &
pid=$!

wait "$pid"
code=$?

printf 'Child status: %s\n' "$code"
```

kết quả thường là `Child status: 7`. Lệnh `wait` đợi job/tiến trình được chỉ định theo cách shell hỗ trợ và trả status của nó.

### Không gộp PID với exit code

| Giá trị | Ý nghĩa |
| --- | --- |
| `$!` | PID của tác vụ nền vừa tạo. |
| `wait "$pid"` | Đồng bộ việc hoàn tất của job được chỉ định. |
| `$?` ngay sau `wait` | Exit status của lần `wait`, thường phản ánh kết quả job đó. |
| `code=$?` | Lưu status để lệnh log tiếp theo không làm mất kết quả. |

Nếu `wait "$pid"` nhận một PID không thuộc danh sách job có thể chờ của shell hiện tại, nó có thể trả lỗi riêng. Vì vậy, không lấy PID từ `ps` hoặc file cũ rồi giả định shell nào cũng có thể `wait` tiến trình đó.

### `wait` không tham số không phải bộ thu lỗi tập thể

```sh
sh -c 'exit 7' &
sh -c 'exit 0' &

wait
printf 'wait returned %s\n' "$?"
```

Trong POSIX shell, `wait` **không đối số** chờ các job bất đồng bộ mà shell biết tới và thường **trả `0` khi hoàn tất bình thường**, không tổng hợp tất cả mã thất bại của từng job. Nếu cần biết job nào lỗi, **lưu từng PID và gọi `wait "$pid"` riêng**.

## 8. Một script không giới hạn là chưa đủ an toàn

Đoạn sau minh họa lỗi điều phối:

```sh
for item in 1 2 3 4 5 6 7 8; do
    process_item "$item" &
done

printf 'All items completed\n'
```

Có ít nhất hai vấn đề:

1. Dòng thông báo có thể chạy khi các job còn đang hoạt động.
2. Không có giới hạn số job được khởi chạy, cũng không có bước thu status của mỗi job.

Nếu thêm một `wait` duy nhất ở cuối, vấn đề **giới hạn đồng thời** vẫn chưa được giải quyết; đồng thời lỗi con có thể chưa được diễn giải đúng.

**Đừng thử đoạn với hàng nghìn job thật** trên máy đang phục vụ người khác. Khi thực hành, dùng một vài job với `sleep` và `printf` như các ví dụ bên dưới.

## 9. Giải pháp dễ hiểu nhất: xử lý theo từng đợt (*batch waves*)

Ý tưởng: khởi chạy tối đa N job, đợi **toàn bộ đợt đó** hoàn tất, rồi mới khởi chạy đợt tiếp theo.

Ví dụ POSIX `sh` với ba job mỗi đợt:

```sh
#!/bin/sh

run_demo() {
    item=$1
    printf 'Start %s\n' "$item"
    sleep 1
    printf 'Done %s\n' "$item"
}

set --                       # Danh sách PID của đợt hiện tại.
batch_count=0
limit=3
overall=0

for item in 1 2 3 4 5 6 7; do
    run_demo "$item" &
    set -- "$@" "$!"
    batch_count=$((batch_count + 1))

    if [ "$batch_count" -ge "$limit" ]; then
        for pid in "$@"; do
            if wait "$pid"; then
                :
            else
                rc=$?
                [ "$overall" -ne 0 ] || overall=$rc
            fi
        done

        set --
        batch_count=0
    fi
done

# Đợi đợt cuối có thể chưa đủ limit job.
for pid in "$@"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        [ "$overall" -ne 0 ] || overall=$rc
    fi
done

exit "$overall"
```

### Vì sao script portable?

- Dùng `for`, `&`, `$!`, `wait`, `set --`, `"$@"`, số học `$((...))` của POSIX shell.
- Không cần mảng Bash hoặc `wait -n`.
- Các PID được giữ như những đối số vị trí của **script mẫu**, không tách theo dấu cách.
- Mỗi job được `wait` **đúng một lần** trong đường chạy bình thường.
- Status khác `0` được chụp ở nhánh `else` của `if wait`.

**Lưu ý:** `set --` thay đổi tập tham số vị trí `$1`, `$2` của shell hiện tại. Ví dụ đã cố ý không cần giữ tham số CLI; khi đưa vào script có tham số, hãy **lưu hoặc xử lý tham số ban đầu trước khi dùng `set --`**, hoặc tổ chức danh sách PID trong function/subshell phù hợp.

## 10. Nhược điểm của batching: chờ job chậm nhất

Giả sử `limit=3` và thời gian mỗi job:

| Job trong đợt | Thời gian giả định |
| --- | ---: |
| A | 5 giây |
| B | 1 giây |
| C | 1 giây |

Với cách chia đợt, job D không được bắt đầu cho tới khi **A, B và C đều xong**. Hai slot đã rảnh sau một giây nhưng vẫn không được dùng để xử lý việc mới.

Cách này vẫn có những ưu điểm đáng kể:

- Dễ triển khai và kiểm thử.
- Tính đúng của giới hạn rất rõ.
- Không cần cơ chế tìm job vừa hoàn tất.
- Phù hợp với tác vụ ít, thời gian tương đương hoặc khi chờ đồng bộ theo đợt là mục đích nghiệp vụ.

Khi tác vụ có thời gian chênh lệch lớn, **sliding window** hoặc **worker pool động** thường tận dụng năng lực tốt hơn.

## 11. Sliding window trong POSIX sh: chờ PID cũ nhất

Có thể giữ tối đa N PID đang được theo dõi. Mỗi khi đạt N, chờ **PID cũ nhất**, bỏ nó khỏi danh sách rồi khởi chạy job mới.

```sh
#!/bin/sh

limit=3
overall=0
set --

run_demo() {
    item=$1
    printf 'Start item=%s\n' "$item"
    sleep 1 || return 9
    printf 'Done item=%s\n' "$item"
    return 0
}

for item in 1 2 3 4 5 6 7 8; do
    run_demo "$item" &
    set -- "$@" "$!"

    if [ "$#" -ge "$limit" ]; then
        oldest=$1
        shift

        if wait "$oldest"; then
            :
        else
            rc=$?
            [ "$overall" -ne 0 ] || overall=$rc
        fi
    fi
done

for pid in "$@"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        [ "$overall" -ne 0 ] || overall=$rc
    fi
done

exit "$overall"
```

### Bất biến của bộ giới hạn

- Sau mỗi lần `set -- "$@" "$!"`, danh sách PID có thể đạt `limit`.
- Trước khi vòng lặp khởi chạy job mới, nếu đủ N, script **đợi và bỏ một PID khỏi danh sách**.
- Vì vậy, số job được giữ trong tập “đã khởi chạy nhưng chưa được thu status” không vượt N.
- Một job có thể hoàn tất từ trước nhưng vẫn nằm trong danh sách cho tới khi được `wait` và loại bỏ. Điều đó **làm giảm thông lượng**, không làm vượt giới hạn.

### Đây chưa phải dynamic worker pool tối ưu

Nếu job đầu rất chậm còn các job sau hoàn tất nhanh, script vẫn đợi PID đầu trước khi dùng lại slot. Đó là **head-of-line blocking**. Để cấp slot ngay khi **bất kỳ** job nào hoàn tất, cần cơ chế `wait -n`, FIFO/semaphore hoặc worker pool/event loop được thiết kế cẩn thận.

Dù chưa tối ưu, sliding window theo thứ tự PID là một bước tiến hữu ích vì có thể triển khai bằng POSIX shell đơn giản và thu status từng child.

## 12. Script hoàn chỉnh: giới hạn đồng thời và truyền lỗi

Ví dụ sau là **bài thực hành chính**. Nó chấp nhận mức đồng thời `1`, `2`, `3` hoặc `4`; chạy tám job mô phỏng, trong đó job `5` **cố ý trả mã `5`** để kiểm tra việc không che lỗi. Không truy cập mạng, không tạo tệp, không xóa dữ liệu.

Lưu thành `bounded-demo.sh`:

```sh
#!/bin/sh

# Demo nhận đúng một tham số thuộc tập nhỏ để tránh nhập sai,
# giới hạn 0, giá trị quá lớn và vấn đề leading zero.
if [ "$#" -ne 1 ]; then
    printf 'Usage: sh %s MAX_JOBS (1..4)\n' "$0" >&2
    exit 2
fi

case $1 in
    1|2|3|4)
        limit=$1
        ;;
    *)
        printf 'MAX_JOBS must be 1, 2, 3 or 4\n' >&2
        exit 2
        ;;
esac

run_demo() {
    job_id=$1
    printf '[%s] START\n' "$job_id"

    case $job_id in
        2|6)
            sleep 2 || return 9
            ;;
        *)
            sleep 1 || return 9
            ;;
    esac

    if [ "$job_id" -eq 5 ]; then
        printf '[%s] DEMO FAILURE\n' "$job_id" >&2
        return 5
    fi

    printf '[%s] DONE\n' "$job_id"
    return 0
}

overall=0
set --

for job_id in 1 2 3 4 5 6 7 8; do
    run_demo "$job_id" &
    child_pid=$!
    set -- "$@" "$child_pid"

    if [ "$#" -ge "$limit" ]; then
        oldest_pid=$1
        shift

        if wait "$oldest_pid"; then
            :
        else
            rc=$?
            printf 'Child PID %s returned %s\n' \
                "$oldest_pid" "$rc" >&2
            if [ "$overall" -eq 0 ]; then
                overall=$rc
            fi
        fi
    fi
done

# Thu trạng thái của các job còn lại.
for child_pid in "$@"; do
    if wait "$child_pid"; then
        :
    else
        rc=$?
        printf 'Child PID %s returned %s\n' \
            "$child_pid" "$rc" >&2
        if [ "$overall" -eq 0 ]; then
            overall=$rc
        fi
    fi
done

printf 'All scheduled jobs accounted for; result=%s\n' \
    "$overall" >&2

exit "$overall"
```

Chạy:

```sh
sh './bounded-demo.sh' 3
result=$?
printf 'Script exit status: %s\n' "$result"
```

### Điều cần quan sát

- Tối đa ba job do script điều phối được khởi chạy trước khi chờ giải phóng slot.
- `START`, `DONE` có thể **xen kẽ, không theo thứ tự item**.
- Job `5` trả mã `5`; tất cả job còn lại vẫn được thu status theo chính sách **continue-on-error** của ví dụ.
- Dòng cuối phải báo `result=5` và caller nhận status `5`, không phải `0`.
- Không có bước gọi `wait` không tham số để “tổng hợp lỗi” một cách mơ hồ.

### Vì sao chỉ cho `MAX_JOBS` bằng 1..4?

Bài mẫu cố ý giới hạn phạm vi đầu vào. Một triển khai tổng quát còn phải xử lý số thập phân có số 0 đầu, số quá lớn, giá trị âm, lỗi số học và mức giới hạn tối đa theo tài nguyên. Việc kiểm tra theo một tập nhỏ khiến ví dụ dễ kiểm toán hơn, không có ý định là thư viện scheduler sản xuất.

## 13. Thiết kế status: lỗi đầu tiên, lỗi cuối hoặc kết quả tổng hợp?

Khi có nhiều child, bạn phải quyết định **trả status nào**:

| Chính sách | Cách diễn đạt | Ưu/nhược điểm |
| --- | --- | --- |
| **Giữ lỗi khác 0 đầu tiên được thu** | `if overall = 0 then overall = rc`. | Đơn giản, trả nonzero nếu có lỗi; mã không nhất thiết là lỗi xảy ra sớm nhất theo thời gian. |
| **Giữ lỗi khác 0 cuối cùng** | Mỗi lần gặp lỗi cập nhật `overall = rc`. | Mất thông tin các lỗi trước đó. |
| **Đếm lỗi, trả mã chuẩn hóa** | Có lỗi thì `exit 1`, không lỗi thì `exit 0`. | Ổn định cho CI, nhưng cần log mã từng child. |
| **Ghi báo cáo chi tiết** | Thu ID, PID, status, thời gian vào dữ liệu riêng. | Mạnh hơn nhưng phức tạp, phải xử lý ghi đồng thời. |
| **Fail-fast** | Khi lỗi, dừng nhận job mới và có thể hủy job đang chạy. | Giảm công việc vô ích, nhưng cleanup/hủy phức tạp. |

Trong `bounded-demo.sh`, `overall` là **mã lỗi đầu tiên theo thứ tự `wait`**, không đảm bảo là job đầu tiên kết thúc lỗi. Đây là một quy ước minh bạch; một hệ thống khác có thể chọn tổng hợp báo cáo rồi trả `1`.

**Không coi job trả `1` lúc nào cũng là lỗi hệ thống.** Chẳng hạn `grep` trả `1` khi không tìm thấy mẫu; trong nghiệp vụ “không có lỗi trong log” nó có thể là **thành công**. Một worker nên chuyển mã công cụ thành hợp đồng trạng thái của tác vụ trước khi đưa cho scheduler.

## 14. Vì sao phải dùng `if wait ...; then ... else ... fi`?

Một số script bật `set -e` (*errexit*) và viết:

```sh
wait "$pid"
rc=$?
```

Nếu child trả nonzero, shell có thể **kết thúc ngay ở `wait`** trong ngữ cảnh chịu tác động của `set -e`, bỏ qua việc thu status của các child còn lại.

Dạng rõ hơn:

```sh
if wait "$pid"; then
    rc=0
else
    rc=$?
fi
```

`wait` được đánh giá như điều kiện của `if`, cho phép **xử lý lỗi có chủ đích**. Đồng thời `rc=$?` ở nhánh `else` bắt đúng mã của lệnh `wait` vừa thất bại.

### Không dùng phủ định để lấy mã gốc

Mẫu dễ sai:

```sh
if ! wait "$pid"; then
    rc=$?
fi
```

Trong nhánh `then`, `$?` thường là trạng thái **sau phép phủ định `!`**, không phải mã lỗi gốc của child. Nếu cần số lỗi, dùng nhánh `else` như trên.

**Lưu ý về `set -e`:** Nó có nhiều ngoại lệ và chi tiết khác nhau giữa shell. Bộ điều phối nên dùng xử lý status tường minh thay vì xem `set -e` là cơ chế bảo đảm tất cả job được quản lý đầy đủ.

## 15. `wait` và lỗi khởi chạy job

Một lệnh có thể bị lỗi **sau khi** đã được khởi chạy nền:

```sh
sh -c 'printf "child failed\n" >&2; exit 7' &
pid=$!

# Dòng này có thể chạy trước hoặc sau khi child in chẩn đoán.
printf 'Launched child %s\n' "$pid"

if wait "$pid"; then
    printf 'Child succeeded\n'
else
    rc=$?
    printf 'Child failed with code=%s\n' "$rc" >&2
fi
```

Dấu `&` không tự xác nhận rằng logic của child thành công. Việc chụp `$!` và gọi `wait "$pid"` là hai phần không thể thiếu.

### Khi tạo process bị từ chối ngay

Nếu máy hết tài nguyên hoặc shell không thể fork/khởi chạy job, lỗi có thể xuất hiện ở bước tạo tiến trình. Bộ điều phối sản xuất cần hiểu và kiểm tra khả năng khởi tạo, nhận diện lỗi và không đánh dấu job là đã chạy thành công chỉ vì có một dòng log “scheduled”.

Đối với workload lớn, tài nguyên cho **bản thân scheduler** và hàng đợi cũng cần giới hạn; một danh sách hàng triệu task name trong RAM có thể hết bộ nhớ trước khi bất kỳ job nào chạy.

## 16. `jobs`, `jobs -p` và sự khác biệt với danh sách PID tự quản lý

Trong Bash và nhiều shell tương tác, `jobs` hiển thị những job thuộc **shell hiện tại**:

```bash
sleep 2 &
sleep 3 &

jobs
jobs -p
```

Các điểm cần nhớ:

- `jobs` **không phải danh sách toàn bộ process hệ điều hành**.
- Job có thể là pipeline, không chỉ một PID.
- Trong shell không tương tác, chế độ job control và cách trình bày trạng thái có thể khác.
- Những job đã hoàn tất có thể được giữ hoặc loại khỏi job table theo quy tắc shell.
- `jobs -p` không tự thu và bảo toàn status để bạn quyết định mã lỗi ứng dụng.
- Dùng một số lượng job trong output `jobs` như bộ semaphore **có thể tạo race hoặc hành vi phụ thuộc shell** nếu không quản lý chặt.

Vì thế, với script cần portable và status đáng tin, **tự lưu PID khi khởi chạy** thường rõ ràng hơn việc đếm các dòng từ `jobs` rồi suy ra bao nhiêu slot còn trống.

### `ps` cũng không phải bộ limiter

`ps` là công cụ quan sát ảnh chụp tiến trình tại một thời điểm. Bạn không thể làm bộ giới hạn vững chắc chỉ bằng:

```sh
# Không xem đây là cách khóa slot:
# while [ "$(ps ... | wc -l)" -ge 4 ]; do sleep 1; done
```

Giữa lúc `ps` trả về và lúc tạo job mới, tiến trình khác có thể xuất hiện hoặc biến mất. Bộ điều phối nên **sở hữu và theo dõi chính những job mình tạo**.

## 17. Bash `wait -n`: chờ bất kỳ job nào hoàn tất

Bash **4.3 trở lên** có builtin `wait -n` để đợi **một** job trong các job hợp lệ hoàn tất. Đây là công cụ quan trọng để xây sliding window có khả năng cấp slot khi một job bất kỳ xong, không nhất thiết phải chờ PID cũ nhất.

Ví dụ Bash:

```bash
#!/usr/bin/env bash

sleep 2 &
first=$!

sleep 1 &
second=$!

if wait -n "$first" "$second"; then
    printf 'One child finished successfully\n'
else
    rc=$?
    printf 'One child returned status %s\n' "$rc" >&2
fi
```

**Không sao chép ví dụ này rồi kết luận đã thu cả hai status.** Nó mới thu kết quả của **một** job. Job còn lại vẫn cần được đợi; đồng thời nếu một job hoàn tất **trước lúc `wait -n` được gọi**, Bash có thể có giới hạn khi chọn các job đủ điều kiện, tùy phiên bản/cách gọi.

### Điểm mạnh

Một scheduler có thể giải phóng slot sớm khi job B hoàn tất dù job A vẫn đang chạy, giúp tăng thông lượng với các công việc có thời gian chênh lệch lớn.

### Những điều phải xử lý thêm

- Bao nhiêu job vẫn đang chạy?
- Job nào vừa hoàn tất, để loại chính xác khỏi tập theo dõi?
- Exit status của job đó là bao nhiêu?
- Nếu `wait -n` trả một status báo lỗi, đó là child thất bại hay không có job hợp lệ?
- Các job đã hoàn tất **trước lúc chờ** có còn được lấy kết quả sau đó không?
- Khi có tín hiệu hủy, còn job nào cần được dọn?
- Kết quả output có được gắn với task ID không?

Do vậy, `wait -n` là **một primitive**, không phải toàn bộ worker pool.

## 18. Bash `wait -p`: nhận diện job vừa được đợi

Trong **Bash 5.1 trở lên**, `wait` hỗ trợ tùy chọn `-p varname` để đặt biến tên job/PID mà `wait -n` đã hoàn tất. Ví dụ tối giản:

```bash
#!/usr/bin/env bash

sleep 2 &
first=$!

sleep 1 &
second=$!

finished_pid=

if wait -n -p finished_pid "$first" "$second"; then
    rc=0
else
    rc=$?
fi

printf 'Selected PID: <%s>, status=%s\n' \
    "${finished_pid-}" "$rc"

if [[ -n ${finished_pid-} ]]; then
    if [[ "$finished_pid" == "$first" ]]; then
        remaining=$second
    else
        remaining=$first
    fi

    if wait "$remaining"; then
        printf 'Remaining job succeeded\n'
    else
        printf 'Remaining job failed: %s\n' "$?" >&2
    fi
fi
```

Ví dụ dùng tính năng riêng Bash, **không chạy bằng POSIX `/bin/sh`**.

**Giới hạn:** Nếu `wait -n` không chọn được job hợp lệ, biến `finished_pid` có thể không được đặt. Không mặc định rằng mọi `rc=127` đều có cùng nguồn gốc: một child cũng có thể chủ động trả mã lỗi trùng giá trị đặc biệt. Trong scheduler thật, phải đối chiếu với **tập PID được theo dõi**, trạng thái của job và quy tắc Bash dùng trong môi trường triển khai.

### Kiểm tra phiên bản Bash

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
```

Chỉ dùng đoạn mã dựa vào `-p` khi runtime thực sự là Bash có tính năng đó. Không suy ra tính năng Bash chỉ từ việc đang sử dụng terminal trên Linux.

## 19. Khi nào nên chọn batch, PID FIFO hay `wait -n`?

| Kỹ thuật | Có giới hạn N? | Có thu status từng job? | Điểm đánh đổi |
| --- | --- | --- | --- |
| **Batches** với `wait PID` | Có. | Có, nếu lưu PID. | Đợi job chậm nhất của cả đợt. |
| **FIFO sliding window** với `wait PID` | Có. | Có. | Head-of-line blocking khi PID đầu chậm. |
| **Dynamic pool** với Bash `wait -n` | Có, nếu quản lý tập job đúng. | Có thể, nhưng cần thêm logic xác định job/status. | Phức tạp và phụ thuộc Bash/version. |
| **GNU `xargs -P N`** | Có cho số invocation do xargs tạo. | xargs tổng hợp thành status riêng. | Không luôn trả mã gốc từng item. |
| **GNU Parallel `-j N`** | Có cho số job của Parallel. | Có cơ chế kết quả/log riêng khi cấu hình. | Phụ thuộc tiện ích và cấu hình. |
| **PowerShell `ForEach-Object -Parallel`** | Có cho runspace scriptblock. | Dữ liệu/lỗi theo pipeline PowerShell. | Runspace không nhất thiết bằng số process native. |

**Gợi ý:** Với tối đa vài chục tác vụ nhỏ và cần portable POSIX, FIFO PID hoặc batches thường đủ. Với số lượng lớn và dữ liệu đầu vào theo dòng, một công cụ `xargs -P` hoặc worker pool rõ ràng có thể đơn giản hơn tự viết scheduler có hủy/retry phức tạp.

## 20. GNU `xargs -P`: giới hạn số command invocation

GNU `xargs` hỗ trợ `-P max-procs` để chạy nhiều lời gọi command đồng thời, tối đa mức được chỉ định:

```sh
printf '%s\0' alpha beta gamma delta epsilon |
    xargs -0 -r -n 1 -P 3 sh -c '
        item=$1
        printf "START %s\n" "$item"
        sleep 1
        printf "DONE %s\n" "$item"
    ' sh
```

Ý nghĩa:

- `printf '%s\0'` tạo các item phân cách bằng byte NUL.
- `-0` đọc item theo NUL, giúp giữ dấu cách và newline trong tên/giá trị.
- `-r` không chạy command khi đầu vào rỗng (**GNU extension**).
- `-n 1` truyền một item trong mỗi invocation.
- `-P 3` cho tối đa ba invocation cùng lúc.
- `sh -c '...' sh`: tham số `sh` sau script là `$0` của shell con; item được chuyển thành `$1`.
- `"$item"` giữ giá trị thành một đối số, không ghép thành chuỗi lệnh để đánh giá lại.

`-P`, `-0` và `-r` **không phải giao diện bắt buộc đồng nhất của mọi POSIX `xargs`**; trên BSD/macOS có thể khác tùy chọn hoặc hành vi. Gắn ví dụ này với **GNU xargs** và kiểm tra phiên bản đích.

### Không dùng `-P 0` nếu mục tiêu là giới hạn

Với GNU xargs, `-P 0` có ý nghĩa cho phép chạy **nhiều nhất có thể**, không phải “không chạy gì”. Nếu mục tiêu là bảo vệ tài nguyên, hãy chọn N dương hữu hạn và được xác thực.

## 21. `xargs -P` và trạng thái lỗi tổng hợp

`xargs` thường trả **mã thoát của chính nó**, không nhất thiết trùng với mã của từng invocation. Với GNU `xargs`, các nhóm trạng thái bao gồm:

| Mã của GNU xargs | Ý nghĩa điển hình |
| --- | --- |
| `0` | Các invocation được xử lý thành công. |
| `123` | Có invocation kết thúc trong dải `1`–`125`. |
| `124` | Có invocation trả `255`; GNU xargs có thể dừng nhận thêm công việc. |
| `125` | Có invocation bị kết thúc do tín hiệu. |
| `126` | Không thể thực thi command. |
| `127` | Không tìm thấy command. |
| `1` | Lỗi khác của xargs. |

Bảng là **quy ước GNU xargs**, không phải hợp đồng toàn cầu cho mọi shell hay xargs.

Nếu một worker trả `5`, đừng mong command `xargs -P` nhất định trả `5`; thường nó trả mã tổng hợp như `123`. Muốn biết item nào thất bại, worker phải **ghi log gắn task ID**, dùng kết quả tách biệt hoặc công cụ có cơ chế báo cáo riêng.

### Cẩn trọng với pipeline producer

Ví dụ:

```sh
find "$root" -type f -name '*.log' -print0 |
    xargs -0 -r -n 1 -P 3 ...
```

Dù xargs thành công, bước `find` có thể thất bại (ví dụ không đọc được một nhánh thư mục). Status mặc định của pipeline nhiều shell là status của lệnh **cuối**, khiến lỗi `find` bị che. Trong Bash có thể dùng `set -o pipefail` khi phù hợp, hoặc tách bước liệt kê đầu vào và kiểm tra status trước khi dispatch.

Không chỉ quan tâm tới số worker: **dữ liệu đầu vào có đầy đủ và hợp lệ không** cũng là phần của hợp đồng.

## 22. Tên file đặc biệt và xử lý dữ liệu không tin cậy

Khi song song hóa danh sách tên file, các tình huống sau cần được xét:

- File có khoảng trắng, tab hoặc newline.
- File có tên bắt đầu bằng dấu `-`.
- Input rỗng.
- Một file bị xóa trong khi đang chờ slot.
- Một file được sửa bởi tiến trình khác.
- Hai item thực chất trỏ tới cùng một file qua symlink.
- Các worker cùng ghi vào một đường dẫn output.
- Tên file được lấy từ nguồn không tin cậy.

Đối với tên file Unix, **NUL delimiter** (nếu pipeline và công cụ hỗ trợ) thường an toàn hơn việc tách theo newline. Ví dụ GNU:

```sh
find "$root" -type f -name '*.log' -print0 |
    xargs -0 -r -n 1 -P 3 sh -c '
        file=$1
        printf "Candidate file: %s\n" "$file"
    ' sh
```

Ví dụ chỉ **in tên** chứ không sửa file. Trong worker thật, truyền đường dẫn bằng đối số, quote `"$file"` và dùng `--` cho tiện ích hỗ trợ nếu một filename có thể bị hiểu là option. Không dùng `eval` để tạo command từ tên file.

## 23. GNU Parallel: khi cần công cụ điều phối phong phú hơn

**GNU Parallel** là tiện ích riêng, không mặc định có trên mọi bản cài Linux/macOS/Windows. Nó có thể khởi chạy lệnh theo input, giới hạn số job bằng `--jobs`/`-j` và cung cấp nhiều tính năng về output, retry, nguồn tài nguyên và ghi log.

Ví dụ minh họa khi **đã cài GNU Parallel**:

```sh
parallel --jobs 3 echo ::: alpha beta gamma delta
```

Cú pháp `:::` cung cấp danh sách item theo GNU Parallel. Đây không phải POSIX `sh` builtin. Trước khi dùng trên hệ thống thật:

1. Kiểm tra tiện ích đúng là **GNU Parallel**, không phải chương trình khác cùng tên.
2. Đọc quy tắc quoting và cách placeholder được diễn giải.
3. Chọn N dương hữu hạn; tránh tùy chọn cho phép dùng tài nguyên không giới hạn.
4. Xác định cơ chế output grouping/ordering và exit status phù hợp.
5. Nếu cần báo cáo từng item, sử dụng cơ chế log do Parallel cung cấp thay vì chỉ đọc một status tổng.

Một ưu điểm của công cụ chuyên dụng là không phải tự viết mọi chi tiết của scheduler. Một nhược điểm là **phụ thuộc công cụ và phiên bản** cần được quản lý trong CI.

## 24. Concurrency limit không phải rate limit

Hai khái niệm rất dễ nhầm:

| Mục tiêu | Ví dụ | Cơ chế thường dùng |
| --- | --- | --- |
| **Giới hạn đồng thời** | Tối đa 3 yêu cầu đang xử lý một lúc. | Worker pool, semaphore, `-P 3`, `-ThrottleLimit 3`. |
| **Giới hạn tốc độ** (*rate limit*) | Tối đa 10 yêu cầu **mỗi giây**. | Token bucket, leaky bucket hoặc bộ điều tiết thời gian. |
| **Giới hạn tổng số** | Chỉ xử lý 100 item trong một job. | Counter, cắt danh sách/giới hạn công việc. |
| **Timeout** | Một item không được chạy quá 30 giây. | Deadline và cơ chế chấm dứt/từ chối quá hạn. |

Với `N=3`, nếu mỗi job hoàn tất sau 10 ms, scheduler có thể tạo hàng trăm invocation trong một giây. Vì vậy, **giới hạn số job đồng thời không tự bảo đảm tuân thủ rate limit của API**.

Nếu dịch vụ áp quota theo thời gian, cần phối hợp cả **semaphore** và **rate limiter**. Nếu mỗi job tự gửi nhiều request song song, phải quản lý số request ở bên trong job hoặc dùng quota dùng chung.

## 25. Chọn N theo CPU, RAM và tài nguyên ngoài

Một cách lập kế hoạch gần đúng:

\[
N_{\text{memory}} \approx
\left\lfloor \frac{M_{\text{available for jobs}}}
{M_{\text{peak per job}}} \right\rfloor
\]

với điều kiện `M_peak per job` được đo đủ đại diện. Đồng thời xét:

- CPU có sẵn thực tế, gồm quota của container/VM.
- I/O storage và số kết nối tối đa của hệ thống.
- Giới hạn concurrency của ứng dụng hoặc dịch vụ bên ngoài.
- Số file descriptor/handle.
- Chi phí khởi tạo từng tiến trình.
- Số job khác đang dùng chung máy.
- Overhead của scheduler và log.

**Không lấy số lõi CPU làm N một cách máy móc.** Với tác vụ chờ I/O, N có thể lớn hơn số lõi; với công cụ tự dùng nhiều thread, N nên thấp hơn đáng kể.

### Lệnh quan sát tham khảo

Trên một số hệ Linux có GNU coreutils:

```sh
nproc
```

Trên macOS:

```sh
sysctl -n hw.ncpu
```

Trong PowerShell:

```powershell
[Environment]::ProcessorCount
```

Các lệnh cho thông tin liên quan tới CPU nhưng **không thay thế đo bộ nhớ, quota thực tế và throughput**. Trong container, số CPU được nhìn thấy hoặc khả năng dùng tài nguyên có thể khác máy host.

## 26. Giới hạn job trong script khác giới hạn PID của hệ điều hành

Các cơ chế như **RLIMIT_NPROC**, `ulimit -u`, cgroups `pids.max`, `systemd TasksMax` hoặc giới hạn PID của container giải quyết bài toán ở cấp hệ điều hành/hạ tầng.

Ví dụ, trên Bash/Linux có môi trường hỗ trợ:

```sh
ulimit -u
```

cho biết một giới hạn liên quan đến số process/thread thuộc user theo cơ chế hệ điều hành. Tùy kernel, quyền, cgroup và shell, ý nghĩa chi tiết có thể khác. Nó **không** có nghĩa “script này được chạy tối đa ba job” và không phải cách điều phối một hàng đợi công việc.

| Cơ chế | Giới hạn điều gì? |
| --- | --- |
| Limiter tự viết `limit=3` | Số job mà **chính script** cho phép chạy đồng thời. |
| `xargs -P 3` | Số invocation do **xargs** quản lý đồng thời. |
| PowerShell `-ThrottleLimit 3` | Số scriptblock/runspace song song do pipeline quản lý. |
| RLIMIT_NPROC / `ulimit -u` | Ràng buộc process/thread ở cấp user theo môi trường. |
| cgroup `pids.max` | Số task/PID thuộc cgroup, không tự là hàng đợi ứng dụng. |
| systemd `TasksMax` | Số task được cho phép trong phạm vi đơn vị hệ thống. |

**Điều nguy hiểm:** Nếu chạm giới hạn hạ tầng, các lời gọi fork/khởi chạy mới có thể thất bại. Nó không tự chuyển công việc dư vào một hàng đợi an toàn. Do đó nên kết hợp **limiter cấp ứng dụng** với **giới hạn bảo vệ cấp hệ điều hành** khi cần.

## 27. `ulimit` không giải quyết tranh chấp file đầu ra

Giả sử ba job cùng chạy:

```sh
# Đây là mẫu có nguy cơ đụng file, không nên dùng cho job thật.
# process_item "$item" > report.txt &
```

Dù N=3 hay N=1 ở một số cấu trúc, nếu có nhiều tiến trình hoặc lượt ghi tạo output cùng đường dẫn, nội dung có thể bị **ghi đè**, cắt ngắn hoặc không khớp thứ tự mong muốn.

Các chiến lược tốt hơn:

- Mỗi job ghi vào file riêng có tên tường minh từ ID đã được xác thực.
- Chỉ một bước tổng hợp được phép tạo file kết quả cuối.
- Dùng file tạm và cơ chế thay thế an toàn nếu ứng dụng yêu cầu atomicity.
- Nếu phải chia sẻ một tài nguyên, dùng **lock** hoặc transactional API thích hợp.
- Không dùng `>>` để ngầm giả định tất cả đoạn ghi nhiều dòng từ các process là một thao tác atomic.

**Semaphore giới hạn N không tự bảo đảm tính nhất quán của dữ liệu.** Với một tài nguyên chỉ có thể được truy cập độc quyền, cần cơ chế khóa riêng, thường tương đương N=1 ở critical section chứ không nhất thiết N=1 cho toàn tác vụ.

## 28. `flock`: khóa tài nguyên và limiter là hai chuyện khác

Trên một số Unix-like có tiện ích `flock`, bạn có thể dùng file lock để tránh hai process cùng sửa một tài nguyên. Tuy nhiên:

- `flock` **không phải tiện ích POSIX bắt buộc**.
- Lock chỉ giúp khi các tác vụ **cùng hợp tác tuân thủ lock**.
- Khóa một file không tự giới hạn số worker **ở các bước không dùng lock**.
- Một file khóa, quyền directory hoặc filesystem mạng có thể cần chính sách riêng.
- Không dùng tên lock file trong thư mục writable không tin cậy mà không đánh giá rủi ro symlink/quyền.

Ví dụ khái niệm:

```text
Limiter cho phép tối đa 4 job đang xử lý.
          |
          +-- Các job xử lý dữ liệu độc lập song song.
          |
          +-- Khi ghi vào một file tổng hợp:
                chỉ một job giữ lock tại một thời điểm.
```

Nếu toàn bộ việc xử lý bắt buộc tuần tự để giữ tính đúng, chạy N=1 thường đơn giản hơn cố duy trì nhiều worker rồi khóa toàn bộ công việc.

## 29. PowerShell 7: `ForEach-Object -Parallel`

PowerShell **7 trở lên** hỗ trợ tham số `-Parallel` của `ForEach-Object` để chạy scriptblock ở nhiều **runspace**. Có thể giới hạn số hoạt động đồng thời bằng `-ThrottleLimit`:

```powershell
1..8 | ForEach-Object -Parallel {
    $item = $_

    Write-Output "START $item"
    Start-Sleep -Seconds 1
    Write-Output "DONE $item"
} -ThrottleLimit 3
```

Ý nghĩa:

- `1..8` tạo tám item đầu vào.
- Mỗi item được xử lý bởi một scriptblock song song.
- `-ThrottleLimit 3` giới hạn số hoạt động song song thuộc pipeline đó.
- Output từ nhiều runspace có thể **xen kẽ, không bảo đảm thứ tự đầu vào**.
- Đây là **runspace concurrency**, không mặc định là tám tiến trình PowerShell con.

### Runspace khác process

`ForEach-Object -Parallel` thường sử dụng runspace trong tiến trình PowerShell hiện tại, với cơ chế pool theo phiên bản. `Start-Job` truyền thống lại thường dùng tiến trình PowerShell con. Nếu scriptblock tự gọi một công cụ native, mỗi lần gọi có thể tạo **process khác**, nên tổng số PID có thể nhiều hơn `ThrottleLimit`.

Không dùng số runspace làm thước đo trực tiếp của CPU, RAM, số process hoặc số request ra mạng.

## 30. PowerShell: truyền dữ liệu vào `-Parallel` an toàn

Khi một scriptblock chạy trong runspace khác, các biến local của caller **không tự được chia sẻ như cùng một function scope**. PowerShell hỗ trợ `$using:` để đưa giá trị cần thiết vào scriptblock song song:

```powershell
$prefix = 'LAB'

1..5 | ForEach-Object -Parallel {
    $item = $_
    $label = $using:prefix

    [pscustomobject]@{
        Item  = $item
        Label = "$label-$item"
    }
} -ThrottleLimit 2
```

Kết quả là các đối tượng có trường `Item` và `Label`. Thứ tự xuất ra có thể khác thứ tự item.

### Cẩn trọng với trạng thái dùng chung

Một object mutable được nhiều runspace truy cập có thể gặp race condition nếu các worker cùng sửa nó. `$using:` không tự biến mọi collection thành thread-safe.

Nếu mỗi worker chỉ cần input bất biến và tạo một object kết quả riêng, cách thiết kế thường dễ kiểm thử hơn. Nếu cần cập nhật một counter dùng chung, sử dụng data structure đồng bộ hoặc thiết kế bước tổng hợp **sau khi công việc song song kết thúc**.

### `-ThrottleLimit` không tự xử lý retry

Nếu một item lỗi, bộ điều phối chưa có quyền tự suy rằng nên chạy lại. Retry phải dựa vào chính sách lỗi của nghiệp vụ, điều kiện có thể retry và idempotency của tác vụ.

## 31. PowerShell: lỗi trong `ForEach-Object -Parallel`

Nếu worker ném exception hoặc ghi error record, cần xác định **cách pipeline đang gọi xử lý lỗi**. Không giả định chỉ vì có error text trên terminal thì script cha luôn kết thúc với một mã native khác `0`.

Mẫu minh họa công việc trả **kết quả có trạng thái tường minh**:

```powershell
$results = 1..6 | ForEach-Object -Parallel {
    $item = $_

    try {
        if ($item -eq 4) {
            throw 'Deliberate demo error'
        }

        [pscustomobject]@{
            Item    = $item
            Success = $true
            Message = 'Completed'
        }
    }
    catch {
        [pscustomobject]@{
            Item    = $item
            Success = $false
            Message = $_.Exception.Message
        }
    }
} -ThrottleLimit 3

$failed = @($results | Where-Object { -not $_.Success })

if ($failed.Count -gt 0) {
    $failed | Format-Table
    throw "Parallel processing failed for $($failed.Count) item(s)"
}
```

Đây là mẫu cho **các lỗi mà worker đã bắt và chuyển thành result object**. Nó không tự chứng minh mọi lỗi hạ tầng hoặc việc pipeline bị hủy đều được thu; lỗi ngoài `try` và lỗi của chính bộ điều phối vẫn cần được xử lý ở tầng gọi.

**Tách data và error:** Sử dụng `Write-Output`/object cho kết quả, `Write-Error` hoặc `throw` cho chẩn đoán/lỗi theo hợp đồng. Đừng phân loại thành công chỉ từ việc một item có in ra một dòng text hay không.

## 32. Windows PowerShell 5.1: `Start-Job` và chờ có giới hạn

Windows PowerShell 5.1 không hỗ trợ `ForEach-Object -Parallel` như PowerShell 7. Có thể dùng `Start-Job`, `Get-Job`, `Wait-Job`, `Receive-Job` và `Remove-Job` để quản lý **background job**.

Một ví dụ nhỏ giới hạn tối đa ba job trong một tập đã tạo:

```powershell
$maxJobs = 3
$jobs = @()

foreach ($item in 1..8) {
    # Chỉ xem các job vẫn ở trạng thái Running.
    while (@($jobs | Where-Object { $_.State -eq 'Running' }).Count -ge $maxJobs) {
        $running = @($jobs | Where-Object { $_.State -eq 'Running' })

        # Wait-Job -Any chỉ được gọi trên tập Running hiện tại;
        # tránh luôn nhận lại một job Completed cũ.
        $null = $running | Wait-Job -Any
    }

    $jobs += Start-Job -ScriptBlock {
        param($jobId)

        Start-Sleep -Seconds 1
        "Completed job $jobId"
    } -ArgumentList $item
}

$jobs | Wait-Job | Out-Null

$jobs | Receive-Job
$jobs | Select-Object Id, State

$jobs | Remove-Job
```

### Giải thích

- `Start-Job` trong môi trường PowerShell truyền thống thường tạo **process PowerShell riêng**, nặng hơn một runspace.
- `Where-Object State -eq Running` xác định các job chưa hoàn tất tại thời điểm quan sát.
- `Wait-Job -Any` đợi ít nhất một job trong tập job **đang chạy** được truyền vào.
- Sau khi khởi chạy đủ công việc, `Wait-Job` được dùng để đợi tất cả job còn lại.
- `Receive-Job` thu output; `State` giúp nhận biết `Failed`, `Stopped` hoặc kết quả khác.

### Không suy ra từ State rằng mọi mã lỗi đã được xử lý

Một job có thể **Completed** dù bên trong đã chạy một native command trả nonzero mà scriptblock không kiểm tra. Cần viết chính logic job để kiểm tra `$LASTEXITCODE` khi gọi native command, hoặc ném lỗi/đưa kết quả trạng thái ra ngoài theo hợp đồng.

Trong script thật, đặt `Remove-Job` trong đường cleanup phù hợp và cân nhắc `try/finally`, không để job rò trong session khi có lỗi giữa chừng. Nếu một `Start-Job` thất bại, phải xử lý chứ không cứ thêm giá trị rỗng vào danh sách.

## 33. PowerShell: `Start-Process` khi cần quản lý process native

Nếu cần chạy **chương trình native** với PID, process object và exit code rõ ràng, PowerShell có `Start-Process`:

```powershell
$process = Start-Process `
    -FilePath 'C:\Windows\System32\cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

Write-Output "Native exit code: $($process.ExitCode)"
```

Đoạn này dành cho Windows, giả định `cmd.exe` ở đường dẫn hệ thống nêu trên. Nó tạo **một process**, đợi hoàn tất rồi đọc `ExitCode`.

Một process pool dùng `Start-Process -PassThru` có thể giữ danh sách object, đợi một số process hoàn tất trước khi khởi chạy thêm. Nhưng cần xử lý:

- Những process đã thoát trước khi scheduler kiểm tra `HasExited`.
- Exit code của từng process (không chỉ job PowerShell).
- stdout/stderr vào file hoặc stream được tách riêng, tránh deadlock với pipe.
- Cách truyền command-line argument trên Windows, đặc biệt dấu quote và ký tự đặc biệt.
- Lifecycle khi người dùng hủy script hoặc parent kết thúc.

Không nên tự viết một process pool Windows phức tạp chỉ để thay `ForEach-Object -Parallel` khi nhiệm vụ thực chất chỉ là xử lý đối tượng PowerShell.

## 34. CMD/batch: giới hạn đồng thời có nhiều hạn chế

Trong CMD:

```cmd
start "" /b cmd /c "echo demo"
```

`start` có thể khởi chạy lệnh theo kiểu không chờ hoàn tất. Nhưng CMD/batch **không có sẵn cơ chế worker pool chuẩn, gọn** tương đương `ForEach-Object -Parallel -ThrottleLimit` hoặc `xargs -P`.

Đừng tạo hàng loạt lệnh `start /b` rồi:

- Đếm số dòng của `tasklist` như semaphore duy nhất.
- Tự đoán process nào là con của batch.
- Dùng `timeout`/`ping` để “hi vọng job đã xong”.
- Chỉ kiểm tra `%ERRORLEVEL%` của lệnh `start` và coi đó là exit code của công việc phía sau.

`start /wait` có thể đợi **một** chương trình hoàn tất, nhưng nếu dùng tuần tự thì không có song song. Khi cần điều phối chính xác trên Windows, **PowerShell** hoặc một công cụ job scheduler có API trạng thái rõ thường phù hợp hơn.

## 35. Đầu ra song song và thứ tự xử lý

Khi nhiều job in cùng stdout:

```sh
for item in A B C; do
    (
        printf 'BEGIN %s\n' "$item"
        sleep 1
        printf 'END %s\n' "$item"
    ) &
done

wait
```

thứ tự các dòng giữa những job **không được bảo đảm**. Không thể kết luận C đã xử lý sau B chỉ vì log C xuất hiện sau.

### Hai chiến lược output

**A. Streaming:** Cho log xuất hiện ngay khi job chạy. Hữu ích để theo dõi thời gian thực, nhưng các dòng có thể xen kẽ.

**B. Buffered/collected:** Mỗi job tạo dữ liệu kết quả riêng, scheduler tổng hợp sau khi hoàn tất. Hữu ích khi cần thứ tự đầu vào hoặc output máy đọc có cấu trúc.

Trong trường hợp B, cần quy định tên tệp output theo task ID đã được xác thực, quyền directory và xử lý cleanup. Không dùng một tên cố định chung cho mọi worker.

### Metadata hữu ích trong log

Nếu đang điều tra một hệ thống nhiều job, mỗi dòng log nên có tối thiểu **task ID**, **status**, và khi cần có **PID/thời gian**. PID chỉ có ý nghĩa trong môi trường đang chạy; nó có thể được tái sử dụng, nên không xem PID là khóa định danh duy nhất xuyên suốt lịch sử dài.

## 36. Hủy công việc: không chỉ `break` là xong

Giả sử scheduler thấy một job thất bại và muốn dừng sớm:

```sh
if wait "$pid"; then
    :
else
    rc=$?
    break
fi
```

`break` chỉ rời **vòng lặp của shell điều phối**. Nó **không tự hủy** những job đã khởi chạy nền nhưng còn chạy. Nếu script thoát ngay, một số job con có thể tiếp tục một thời gian hoặc trở thành process mồ côi tùy môi trường.

### Những lựa chọn cần công bố

| Chính sách | Ý nghĩa |
| --- | --- |
| **Continue on error** | Không khởi hủy; tiếp tục xử lý các job đã được lên lịch, thu lỗi rồi trả status tổng. |
| **Stop scheduling** | Ngừng cấp job mới khi nhận lỗi, nhưng đợi job đang chạy hoàn tất. |
| **Cancel running jobs** | Có cơ chế gửi tín hiệu/stop tới những job thuộc quản lý rồi đợi cleanup. |
| **Deadline exceeded** | Khi quá hạn, dừng cấp mới và thực hiện chính sách xử lý job còn lại. |

Hủy tiến trình là phần **nguy hiểm hơn** việc khởi chạy. Không nên dùng:

```sh
# Không dùng một câu lệnh kill bừa cho mọi PID hệ thống.
# kill -9 ...
```

với PID không được script sở hữu hoặc một process group không được xác định rõ. `SIGTERM` cho cơ hội cleanup; `SIGKILL` chấm dứt cưỡng bức nhưng không cho tiến trình xử lý cleanup. Một process có thể tạo con cháu mà `kill "$pid"` không tự chấm dứt tất cả.

Với production, cần thiết kế **cách lưu PID, quyền, process group, tín hiệu, timeout, wait và log** sao cho không tác động nhầm tiến trình khác.

## 37. Trap và cleanup: tránh để child bị bỏ rơi

Trong shell, `trap` có thể đăng ký xử lý tín hiệu hoặc dọn dẹp khi script thoát. Tuy nhiên, một trap viết quá đơn giản dễ gặp:

- PID đã hoàn tất, bị gán lại cho tiến trình khác.
- Job con sinh thêm các tiến trình con không được hủy theo.
- Handler bị gọi lại khi cleanup đang chạy.
- `wait` bị gián đoạn do tín hiệu.
- Lệnh log/cleanup làm mất status của công việc chính.
- Job nền còn dùng file tạm đã bị xóa quá sớm.

Một **nguyên tắc an toàn** là:

1. Scheduler chỉ lưu và thao tác với PID **do chính nó tạo**.
2. Khi hủy, **ngừng nhận job mới** trước.
3. Thông báo hủy theo chính sách đã công bố.
4. Đợi các job xử lý hủy hoặc áp deadline.
5. Thu status/chẩn đoán có thể thu được.
6. Dọn tài nguyên do **lần chạy hiện tại** tạo.
7. Trả mã lỗi phù hợp, không dùng status của lệnh `echo` cuối cùng.

Không có một mẫu `trap 'kill ...' EXIT` duy nhất phù hợp cho mọi shell, mọi pipeline và process tree. Bài thực hành chính cố ý **không tự gửi tín hiệu**; nó đợi tất cả job trước khi kết thúc để tránh tạo job mồ côi.

## 38. Zombie process và trách nhiệm của tiến trình cha

Trên hệ Unix-like, khi child kết thúc mà parent chưa **thu trạng thái** của nó, child có thể ở trạng thái *zombie* trong một thời gian, giữ bản ghi tiến trình cho tới khi được thu bởi `wait` hoặc cơ chế tương đương.

Một script khởi chạy nhiều background process nhưng không quản lý chúng rõ có thể tạo vấn đề về vòng đời tiến trình, dù số job đang chạy “trông như” không lớn.

### Thu status theo PID

```sh
sleep 1 &
pid=$!

if wait "$pid"; then
    printf 'Child reaped successfully\n'
else
    printf 'Child failed: %s\n' "$?" >&2
fi
```

Đối với các script đơn giản, `wait "$pid"` vừa đồng bộ kết thúc vừa thu status. Trong hệ thống có pipeline, sub-process manager hoặc signal handler, việc thu kết quả có thể phức tạp hơn.

**Chỉ đếm tiến trình đang `Running` không đủ:** một job hoàn tất vẫn có thể còn state cần được scheduler ghi nhận, và lỗi của nó phải được báo cáo.

## 39. Giới hạn đồng thời với batch jobs và CI/CD

Trong CI/CD, có ít nhất hai lớp song song:

1. **Song song giữa các job của hệ thống CI**: runner chạy nhiều job trên nhiều máy/container.
2. **Song song bên trong một job**: script `xargs -P`, PowerShell parallel hoặc background shell process.

Nếu runner đã chạy bốn job trên cùng máy, mỗi job tự khởi tạo tám worker, thì tổng công việc cạnh tranh tài nguyên có thể cao hơn dự kiến. **Giới hạn cục bộ N** không biết có bao nhiêu job khác đang hoạt động.

Ví dụ với GitHub Actions, `strategy.max-parallel` kiểm soát số **matrix job** chạy song song trong chiến lược đó; nó **không tự giới hạn số process** mà script bên trong mỗi job tạo. Các nền tảng CI khác có mô hình và cú pháp riêng.

### Nguyên tắc phối hợp

- Ghi rõ N ở từng lớp: CI job parallelism, worker per job, thread per worker.
- Tính ngân sách RAM/CPU theo trường hợp cùng chạy tối đa.
- Khi chạy trên máy chia sẻ, ưu tiên giới hạn có xét tài nguyên thực tế.
- Ghi log số job được lên lịch, số job hoàn tất và số job lỗi.
- Không coi “pipeline xanh” là bằng chứng mọi child thành công nếu script chưa kiểm tra status từng child.
- Bảo đảm artifact theo task ID hoặc quy trình tổng hợp có kiểm soát.

## 40. Khi nào cần hàng đợi chuyên dụng?

Shell worker pool phù hợp với các tác vụ độc lập, hữu hạn, chạy ngắn đến vừa. Khi nhu cầu trở nên phức tạp, cân nhắc một hàng đợi chuyên dụng hoặc scheduler của hệ thống.

Các dấu hiệu:

- Hàng trăm nghìn/hàng triệu nhiệm vụ cần lưu trữ bền vững.
- Job có thể mất hàng giờ hoặc phải tiếp tục sau khi server khởi động lại.
- Cần retry theo loại lỗi, delay, jitter và dead-letter queue.
- Cần phân tán công việc qua nhiều máy.
- Cần quota theo tenant hoặc người dùng.
- Cần hủy theo deadline và quan sát trạng thái gần thời gian thực.
- Cần đúng một lần xử lý hoặc cơ chế idempotency được thiết kế kỹ.
- Cần báo cáo, audit và quyền truy cập tách biệt.

**Một file shell dùng `&` và `wait` không tự trở thành distributed job queue.** Tốt hơn là dùng công cụ phù hợp khi vượt phạm vi của bộ điều phối trong một process shell.

## 41. Kiểm thử giới hạn N bằng trường hợp đơn giản

Không nhất thiết phải tạo tải nặng để kiểm thử limiter. Với `bounded-demo.sh`:

```sh
sh './bounded-demo.sh' 1
printf 'Status N=1: %s\n' "$?"

sh './bounded-demo.sh' 2
printf 'Status N=2: %s\n' "$?"

sh './bounded-demo.sh' 4
printf 'Status N=4: %s\n' "$?"
```

Kỳ vọng chung:

- Mỗi lần đều xử lý tám job đã được lên lịch.
- N không vượt `1`, `2` hoặc `4` theo thiết kế scheduler.
- Có job `5` cố ý thất bại, nên caller phải nhận status `5`.
- Thứ tự `START`/`DONE` khác nhau tùy hệ điều hành và thời điểm chạy.
- Thời gian tổng có thể thay đổi do tải máy, không nên kiểm thử bằng một mốc thời gian tuyệt đối quá chặt.

### Kiểm thử tham số không hợp lệ

```sh
sh './bounded-demo.sh' 0
printf 'Invalid limit status: %s\n' "$?"
```

Theo hợp đồng ví dụ, mã phải là `2` vì giới hạn `0` không hợp lệ.

### Có cần đo số process bằng `ps` không?

`ps` hữu ích để **quan sát** nhưng không đủ làm bằng chứng duy nhất về bất biến concurrency. Với test nâng cao, có thể instrument scheduler để log sự kiện `launch`/`reap` và kiểm tra số slot theo logic; muốn đo số process/threads của hệ điều hành cần công cụ phù hợp và hiểu mỗi job có thể tạo nhiều child.

## 42. Kiểm thử lỗi đồng thời và không bỏ rơi job

Khi kiểm thử bộ điều phối, cần đặc biệt xem:

| Tình huống | Điều phải xác minh |
| --- | --- |
| N = 1 | Hành vi trở thành gần như tuần tự, không deadlock. |
| Số task ít hơn N | Chỉ chạy đúng số task có thật, không tạo job giả. |
| Số task không chia hết cho N | Những PID còn lại được `wait` ở cuối. |
| Một job trả nonzero | Scheduler không kết thúc thành công giả. |
| Nhiều job trả nonzero | Mọi job được thu status; chính sách tổng hợp rõ ràng. |
| Job hoàn tất rất nhanh | Không mất kết quả trước khi đăng ký `wait`. |
| Job chậm hơn các job sau | Không vượt N; có thể có head-of-line blocking. |
| `wait` bị ngắt bởi tín hiệu | Chính sách hủy/cleanup được áp dụng. |
| Worker tự sinh nhiều subprocess | Phân biệt giới hạn job và tổng PID thực. |
| Output nhiều job cùng lúc | Không đọc sai dữ liệu do dòng xen kẽ. |
| N=0, số âm hoặc chuỗi | Từ chối thay vì chạy không giới hạn. |
| Script được chạy trong CI/container | Kiểm tra tài nguyên/chính sách thực tế. |

Đừng chỉ nhìn số dòng `DONE`. Một job có thể in `DONE` rồi trả status lỗi, và một job có thể trả `0` nhưng chưa đáp ứng đúng hợp đồng nghiệp vụ nếu test không kiểm tra dữ liệu.

## 43. Các lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `command &` trong vòng mà không giới hạn. | Có thể tạo quá nhiều job, cạn RAM/PID. | Dùng limiter N dương và hữu hạn. |
| Không lưu `$!` ngay. | Mất PID job cần theo dõi. | Lưu `pid=$!` sau mỗi lần launch. |
| Chỉ gọi `wait` không đối số. | Có thể không biết child nào thất bại. | Chờ từng PID và lưu status. |
| Gọi `wait PID` nhưng không kiểm tra status. | CI báo thành công giả. | `if wait "$pid"; then ... else rc=$?; fi`. |
| Chụp `$?` sau một `printf`. | Mất status của lệnh quan trọng. | Lưu ngay sau `wait`/native command. |
| `set -e` làm script dừng tại `wait` lỗi. | Các job còn lại không được thu. | Đặt `wait` trong điều kiện `if`. |
| Mỗi worker ghi cùng `report.txt`. | Ghi đè/lẫn dữ liệu. | Output riêng và bước tổng hợp. |
| Đếm `jobs -p` hoặc `ps` làm semaphore duy nhất. | Dễ sai do job table/snapshot và race. | Theo dõi PID do scheduler tạo. |
| Chờ đúng PID cũ nhất và nghĩ slot luôn được dùng tối đa. | Head-of-line blocking. | Chấp nhận tradeoff hoặc dùng worker pool động. |
| Dùng `wait -n` như thể nó thu mọi status. | Mất kết quả những job chưa được đợi. | Theo dõi tập PID, kiểm tra từng hoàn tất. |
| Dùng `wait -p` trong Bash cũ. | Shell báo không hỗ trợ option. | Kiểm tra phiên bản Bash; chọn POSIX FIFO/batch. |
| Dùng `xargs -P 0` để “không chạy”. | GNU xargs có thể chạy rất nhiều job. | Dùng N dương hữu hạn. |
| Tưởng `xargs` trả mã `5` của worker. | Thực tế có thể trả mã tổng hợp `123`. | Xem hợp đồng GNU xargs, log task ID. |
| Tưởng `-ThrottleLimit` giới hạn số PID toàn máy. | Worker có thể tạo nhiều process/thread. | Xác định đơn vị giới hạn là runspace/scriptblock. |
| Coi `Start-Job Completed` nghĩa mọi native command thành công. | Native failure có thể bị che. | Kiểm tra `$LASTEXITCODE` bên trong job. |
| Dùng concurrency limit để tuân thủ API 10 req/s. | Vẫn có thể vượt rate limit. | Dùng cả rate limiter và limiter. |
| Khi lỗi chỉ `break` vòng scheduler. | Job nền cũ có thể tiếp tục. | Quy định stop-scheduling, drain hoặc cancel. |
| Dùng `kill` lên PID không thuộc scheduler. | Có thể chấm dứt nhầm process. | Chỉ quản lý PID được tạo và có chính sách vòng đời rõ. |
| Tin rằng N=CPU cores luôn tối ưu. | Có thể thiếu hoặc thừa concurrency. | Đo CPU/RAM/I/O và quota dịch vụ. |

## 44. Bài tập tự kiểm tra

### Bài 1 — Vì sao cần N?

**Hỏi:** Một script xử lý 10.000 file bằng cách chạy mọi command với `&`. Nêu hai rủi ro lớn.

**Đáp án:** Có thể vượt RAM/PID/file descriptor hoặc quota dịch vụ, gây lỗi khởi chạy; ngoài ra các job có thể ghi đè lẫn nhau và không có trạng thái kết thúc được thu nếu script không quản lý PID.

### Bài 2 — `$!` và `$?`

**Hỏi:** `$!` ngay sau `sleep 1 &` có phải exit code của `sleep` không?

**Đáp án:** Không. `$!` là PID của job bất đồng bộ mới nhất theo ngữ cảnh. Exit status cần lấy khi chờ bằng `wait "$pid"` rồi đọc `$?`.

### Bài 3 — Thu status đúng

**Hỏi:** Viết đoạn shell nhận mã thoát của `sh -c 'exit 7'` khi chạy nền.

**Đáp án:**

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    code=0
else
    code=$?
fi

printf 'code=%s\n' "$code"
```

### Bài 4 — `wait` không tham số

**Hỏi:** Vì sao `wait` không tham số sau hai job không đảm bảo bạn biết job nào trả `7`?

**Đáp án:** Nó đợi các job theo cơ chế shell nhưng không cung cấp một danh sách mã thoát của từng child; trong POSIX shell status của `wait` không tham số thường là `0` khi hoàn tất bình thường. Cần lưu PID và chờ từng job.

### Bài 5 — Batching

**Hỏi:** Trong batch waves với N=3, job A mất 8 giây, B và C mất 1 giây. Khi nào job D được launch?

**Đáp án:** Sau khi cả A, B và C đã hoàn tất, nên phải chờ A. Đây là head-of-line blocking của batching.

### Bài 6 — FIFO sliding window

**Hỏi:** Tại sao danh sách PID có thể chứa cả job đã hoàn tất nhưng vẫn không vi phạm giới hạn N?

**Đáp án:** Bộ điều phối chỉ giải phóng slot khi thu status và loại PID. Một job đã xong nhưng chưa được thu vẫn chiếm slot logic, làm giảm throughput chứ không làm tăng số job được scheduler cho chạy quá N.

### Bài 7 — `wait -n`

**Hỏi:** Ưu điểm chính của Bash `wait -n` so với chờ PID cũ nhất là gì?

**Đáp án:** Có thể biết một job bất kỳ vừa hoàn tất và cấp slot sớm hơn, tránh phải chờ job lâu nhất ở đầu hàng. Nhưng vẫn cần quản lý tập PID và thu status chính xác.

### Bài 8 — Phiên bản Bash

**Hỏi:** `wait -p` có thể dùng trong script `/bin/sh` portable không?

**Đáp án:** Không. Nó là tính năng của Bash mới, cụ thể Bash 5.1 trở lên khi dùng với `wait -n`. POSIX `sh` không quy định `wait -n` hay `-p`.

### Bài 9 — `xargs -P`

**Hỏi:** `-P 3` và `-P 0` trong GNU xargs khác nhau thế nào?

**Đáp án:** `-P 3` giới hạn tối đa ba invocation đồng thời; `-P 0` cho phép mức song song không giới hạn theo cách GNU xargs quản lý, nên không phải giá trị an toàn để giới hạn tài nguyên.

### Bài 10 — Status của GNU xargs

**Hỏi:** Một worker được GNU xargs gọi trả `5`; có nên mặc định `xargs` cũng trả `5` không?

**Đáp án:** Không. GNU xargs có mã tổng hợp riêng (thường `123` nếu có invocation trả `1`–`125`). Cần đọc tài liệu và lưu status/task ID nếu cần nguyên nhân chi tiết.

### Bài 11 — Quota API

**Hỏi:** Có `N=2` job đồng thời thì đã bảo đảm không vượt 10 request/s chưa?

**Đáp án:** Chưa. Mỗi job có thể phát nhiều request nhanh hoặc song song. Concurrency limit khác rate limit; cần quota theo thời gian riêng.

### Bài 12 — PowerShell 7

**Hỏi:** `ForEach-Object -Parallel -ThrottleLimit 3` giới hạn số gì?

**Đáp án:** Số scriptblock/runspace được thực thi đồng thời trong pipeline theo cơ chế PowerShell. Nó không tự giới hạn tổng số PID hoặc thread mà các tác vụ bên trong tạo ra.

### Bài 13 — PowerShell 5.1

**Hỏi:** Nếu môi trường chỉ có Windows PowerShell 5.1, có thể dùng `ForEach-Object -Parallel` như PowerShell 7 không?

**Đáp án:** Không. Có thể sử dụng `Start-Job` và `Wait-Job` với bộ giới hạn, hoặc công cụ điều phối khác phù hợp; cần phân biệt chi phí process của `Start-Job`.

### Bài 14 — Fail-fast

**Hỏi:** Scheduler gặp một child lỗi, gọi `break` rồi `exit`. Các child đã launch có chắc chắn bị hủy không?

**Đáp án:** Không. `break` chỉ rời vòng, không tự kết thúc job đang chạy. Cần chọn chính sách drain/cancel, quản lý PID và cleanup rõ ràng.

### Bài 15 — Đồng bộ dữ liệu

**Hỏi:** Nếu ba worker ghi vào cùng một file, có phải `limit=3` bảo đảm file không hỏng không?

**Đáp án:** Không. Giới hạn đồng thời không phải lock. Dùng output riêng, bước tổng hợp hoặc cơ chế khóa/transaction khi cần.

### Bài 16 — PID hạ tầng

**Hỏi:** `ulimit -u` hoặc cgroup `pids.max` có tự đưa job vượt mức vào hàng chờ an toàn không?

**Đáp án:** Không. Chúng là giới hạn bảo vệ tài nguyên; lời gọi tạo tiến trình có thể thất bại khi chạm ngưỡng. Job scheduler vẫn cần tự điều phối N và xử lý lỗi.

### Bài 17 — Kiểm thử

**Hỏi:** Những giá trị nào cần kiểm thử đối với một limiter nhận N qua CLI?

**Đáp án:** Ít nhất N=1, N nhỏ hợp lệ, N lớn hơn số task (khi hợp đồng cho phép), N=0, giá trị âm, chuỗi sai, job thành công/thất bại, và việc thu status của đợt cuối.

### Bài 18 — Mã thoát của bộ điều phối

**Hỏi:** Một worker lỗi nhưng lệnh cuối cùng của script là `printf 'Done\n'` thành công. CI có thể xem job là thành công không?

**Đáp án:** Có, nếu script trả mã cuối là `0`. Phải lưu trạng thái lỗi và `exit "$overall"` hoặc trả mã tổng hợp khác `0` theo hợp đồng.

## 45. Checklist trước khi dùng trong CI hoặc sản xuất

- [ ] Đã định nghĩa **đơn vị giới hạn** là shell job, native process, thread hay runspace?
- [ ] N là số nguyên dương hữu hạn, có ràng buộc tối đa?
- [ ] Đã xem xét CPU, RAM, I/O, PID/descriptor và quota dịch vụ?
- [ ] Có tự lưu PID/job ID ngay khi launch?
- [ ] Mọi child được đợi/thu status hoặc hủy theo chính sách rõ ràng?
- [ ] `wait` có được xử lý lỗi tường minh thay vì chỉ dùng một `wait` cuối?
- [ ] Nếu dùng `set -e`, có nguy cơ bỏ dở cleanup khi `wait` trả nonzero?
- [ ] Đã xác định continue-on-error, stop-scheduling hay fail-fast/cancel?
- [ ] Có tách log/status của từng item và tổng hợp hợp đồng CI?
- [ ] Nếu dùng FIFO PID, đã chấp nhận hoặc đo head-of-line blocking?
- [ ] Nếu dùng Bash `wait -n`/`-p`, đã xác minh phiên bản và đường xử lý job đã hoàn tất?
- [ ] Nếu dùng GNU xargs, đã xử lý NUL input, `-P`, status tổng hợp và lỗi producer pipeline?
- [ ] Nếu dùng PowerShell, đã phân biệt `ForEach-Object -Parallel`, `Start-Job`, `Start-Process`?
- [ ] Output có nguy cơ bị xen kẽ hoặc ghi đè khi nhiều job chạy?
- [ ] Có cơ chế lock riêng nếu nhiều worker chia sẻ một tài nguyên?
- [ ] Đã phân biệt concurrency limit với rate limit và timeout?
- [ ] Có chính sách khi người dùng nhấn Ctrl+C, job quá hạn hoặc scheduler bị dừng?
- [ ] Có thử N=1, N=2, task lỗi, task quá chậm và số task không chia hết cho N?
- [ ] Có đo tải trong môi trường CI/container thay vì chỉ trên laptop cá nhân?
- [ ] Không có thao tác xóa/signal rộng gây ảnh hưởng tiến trình ngoài phạm vi sở hữu?

## 46. Tổng kết

**Giới hạn số tiến trình chạy đồng thời** là cách điều phối công việc để tận dụng năng lực hệ thống mà không khởi chạy quá nhiều tác vụ cùng lúc. Trong POSIX `sh` và Bash, nền tảng là **`&` để chạy nền, `$!` để nhận PID và `wait "$pid"` để thu kết quả**. Tạo nhiều job mà không lưu PID và không đợi riêng từng job sẽ khiến lỗi khó theo dõi và có thể làm CI báo thành công giả.

Khi cần một giải pháp đơn giản và portable, **chạy theo đợt hoặc sliding window chờ PID cũ nhất** là lựa chọn dễ kiểm tra, dù có thể giảm thông lượng vì head-of-line blocking. Với Bash mới, `wait -n` giúp theo dõi bất kỳ job nào hoàn tất; với GNU xargs, `-P N` giới hạn invocation; GNU Parallel cung cấp thêm khả năng điều phối. Trong PowerShell 7, **`ForEach-Object -Parallel -ThrottleLimit N`** giới hạn runspace hoạt động; Windows PowerShell 5.1 có thể dùng **`Start-Job`/`Wait-Job`**.

Dù chọn kỹ thuật nào, phải nói rõ **N giới hạn đơn vị nào**, quản lý **mã thoát và cleanup**, tránh **ghi đè dữ liệu**, đồng thời phân biệt concurrency với **rate limit, timeout và giới hạn PID của hệ điều hành**. Một bộ giới hạn tốt không chỉ “chạy nhiều việc nhanh hơn”, mà còn **giúp tự động hóa ổn định, có thể quan sát và an toàn khi xảy ra lỗi**.
