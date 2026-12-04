# Kiểm thử lỗi ở chặng giữa của pipeline

Một pipeline có thể in ra kết quả nhìn hoàn toàn hợp lệ, thậm chí trả mã thoát `0`, dù công đoạn ở **giữa** đã thất bại. Ví dụ, bước đọc dữ liệu thành công, bước lọc báo lỗi sau khi đã chuyển một phần dữ liệu, còn bước đếm cuối cùng nhận được những dòng còn lại và kết thúc bình thường. Nếu chỉ kiểm tra số dòng hoặc `$?` của cả pipeline, script có thể báo **PASS sai** và tiếp tục triển khai trên dữ liệu không đầy đủ.

Trong chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này hướng dẫn thiết kế phép thử có chủ đích để phát hiện lỗi ở công đoạn giữa pipeline, đọc đúng stdout/stderr và mã thoát, kiểm tra dữ liệu bị cắt, rồi tổ chức xử lý lỗi có thể lặp lại. Nội dung kết nối kiến thức về shell, quoting, luồng vào ra, pipeline, mã thoát và tự động hóa an toàn, đồng thời phân biệt rõ Bash, POSIX `sh`, PowerShell và các shell khác.

> **Phạm vi và an toàn:** Những tên `produce_demo`, `middle_demo`, `consume_demo` đều là hàm thử với **dữ liệu giả**, không đọc secrets hay ghi file. Không chạy thử lỗi trong job sản xuất để cố ý làm rơi dữ liệu. Các lệnh có thể dùng trong một Bash terminal được cấp phép; khi dùng trên Git Bash/Windows/WSL, hành vi signal, buffering và công cụ bên ngoài có thể khác Linux. Không kết luận từ một lần chạy có tính timing.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nêu lý do **chặng giữa thất bại nhưng chặng cuối thành công**, khiến trạng thái tổng thể của pipeline dễ gây hiểu lầm.
- Phân biệt **dữ liệu stdout**, **diagnostics stderr**, **exit status từng chặng** và **exit status pipeline**.
- Tạo lỗi có kiểm soát ở chặng giữa: thất bại trước khi xuất dữ liệu, xuất một phần rồi thất bại, và lỗi xảy ra sau khi đã chuyển toàn bộ dữ liệu.
- Sử dụng đúng `PIPESTATUS`, `set -o pipefail`, `$?` và thứ tự capture trong **Bash**, kể cả khi một lệnh kiểm tra khác có thể ghi đè trạng thái.
- Giải thích `pipefail` báo thất bại nhưng **không thay thế** việc chụp trạng thái từng chặng hoặc xác minh dữ liệu.
- Thử pipeline dưới `set -e` mà không để shell thoát trước khi lưu bằng chứng; hiểu hạn chế của `errexit`.
- Phân biệt `grep` không có match (`1`) với lỗi thực thi khác, và cách `head`/consumer đóng pipe sớm có thể tạo `SIGPIPE` ở producer.
- Kiểm tra đường đi của errors qua stderr mà không nhầm stderr vào stream dữ liệu.
- Viết assertions để tránh **false pass** khi đầu ra bị cắt hoặc bị biến đổi sai.
- Biết phương án thay thế khi **POSIX `sh` không có `PIPESTATUS`** và `pipefail` không được đảm bảo.
- So sánh cách quan sát lỗi pipeline trong PowerShell, CMD, Zsh và Fish theo runtime thực tế.
- Thiết kế bộ test tái lập cho CI, kể cả tín hiệu, process cleanup, encoding, input rỗng và lệnh có mã thoát không-zero mang ý nghĩa nghiệp vụ.

## 2. Một pipeline có nhiều kết quả, không chỉ một

Giả sử ba giai đoạn được nối:

```text
     Stage 0                     Stage 1                     Stage 2
   PRODUCER                    TRANSFORMER                  CONSUMER
  đọc/tạo dữ liệu ──stdout──►  lọc/biến đổi ──stdout──►     đếm/lưu
       │                           │                           │
       │ exit 0                    │ exit 37                   │ exit 0
       ▼                           ▼                           ▼
   status[0]                   status[1]                   status[2]

                         stderr của từng stage
                                   │
                                   ▼
                          diagnostics / logs
```

**Chặng giữa** là công đoạn không phải producer đầu và cũng không phải consumer cuối. Nếu chỉ có hai stages, không tồn tại chặng giữa theo nghĩa này; trong bài, ta dùng ba hoặc nhiều stages.

Một pipeline có ít nhất ba lớp bằng chứng cần kiểm tra:

1. **Status:** mỗi lệnh báo thành công/thất bại ra sao?
2. **Data:** đầu ra cuối đầy đủ và hợp lệ theo contract không?
3. **Diagnostics:** lỗi xuất hiện trên stderr hoặc log đúng nơi không, và có bị bỏ qua không?

Trong Bash khi chưa bật `pipefail`, **exit status chung** của pipeline thông thường là exit status **của stage cuối**. Vì vậy một consumer thành công không chứng minh transformer đã thành công.

### 2.1. Vì sao output đúng không chứng minh tất cả stages đúng?

Một transformer có thể:

- Phát output hợp lệ rồi trả mã `37` do kiểm tra cuối thất bại.
- Đọc nửa đầu input, phát một phần output, rồi kết thúc vì lỗi parser.
- Không phát output và trả mã lỗi; consumer vẫn xử lý luồng rỗng thành công.
- Ghi chẩn đoán lên stderr nhưng trả `0` (một số công cụ cảnh báo không thất bại).
- Trả nonzero có ý nghĩa nghiệp vụ, chẳng hạn công cụ lọc không tìm thấy kết quả.

Do đó **kết quả đúng về hình thức** không thay thế **hợp đồng dữ liệu và status**.

### 2.2. `|` nối stdout, không tự gộp stderr

Trong shell kiểu Unix:

```bash
producer | transformer | consumer
```

Mỗi pipe thường chuyển **stdout** của lệnh bên trái tới **stdin** lệnh bên phải. Stderr mặc định là một luồng khác (ví dụ terminal/log capture của caller). Nếu transformer in `ERROR` trên stderr, consumer **không nhất thiết đọc** chuỗi đó.

Việc sử dụng `2>&1`, `|&` hoặc redirection khác có thể gộp stderr vào stdout; khi đó error message có thể bị xử lý nhầm thành dữ liệu. Không dùng việc gộp luồng làm cách “sửa” status.

## 3. Tạo một lỗi ở giữa có thể tái hiện an toàn

Để kiểm thử xác định, tránh mạng, thời gian, filesystem và service production. Dùng hàm Bash với dữ liệu giả:

```bash
produce_demo() {
    printf 'alpha\nbeta\n'
}

middle_demo() {
    cat
    printf 'SIMULATED: transformer failed after forwarding input\n' >&2
    return 37
}

consume_demo() {
    wc -l
}
```

`produce_demo` tạo **hai dòng**; `middle_demo` dùng `cat` đọc hết input và chuyển tiếp toàn bộ, sau đó in thông báo lỗi giả lên **stderr** và trả exit status **37**; `consume_demo` đếm dòng từ stdin rồi trả status `0` nếu `wc` chạy thành công.

Thử:

```bash
produce_demo | middle_demo | consume_demo
```

Kết quả stdout mong đợi thường tương đương:

```text
2
```

Và stderr:

```text
SIMULATED: transformer failed after forwarding input
```

Dòng `2` vẫn có thể xuất hiện dù **chặng giữa thất bại**. Đây chính là phản ví dụ trung tâm của bài. Không coi producer/consumer success là bằng chứng pipeline đầy đủ thành công.

### 3.1. Vì sao chọn lỗi *sau* khi đọc hết input?

Nếu transformer thoát ngay mà không đọc input, producer có thể gặp **pipe đóng sớm** và báo `SIGPIPE`, khiến status còn phụ thuộc lượng dữ liệu và scheduling. Ở thử nghiệm cơ bản này, `cat` đọc đến EOF trước khi transformer trả `37`, giúp **giảm nhiễu do SIGPIPE**. Ta sẽ cố ý thử trường hợp pipe đóng sớm ở phần riêng.

### 3.2. Lỗi được cố ý tạo ra, không phải lệnh `cat` hỏng

Thông báo bắt đầu `SIMULATED:` để phân biệt lỗi giả với lỗi môi trường. Exit code `37` là **quy ước do test chọn**, không phải mã lỗi chuẩn của Bash hoặc `cat`. Trong hệ thống thật, ứng dụng có thể chọn mã khác: cần xem documentation của stage.

### 3.3. `return` chỉ có ý nghĩa trong function

Ở đây `middle_demo` là Bash function nên dùng `return 37`. Trong script/process độc lập có thể dùng `exit 37` theo hợp đồng của script; không thay `return` bằng `exit` trong shell tương tác khi không chắc scope, vì bạn có thể kết thúc chính phiên đang làm việc.

## 4. Lỗi bị che khi không bật `pipefail`

Trong một Bash shell **chưa bật** `pipefail`, thử với ba hàm ở phần 3:

```bash
(
    set +o pipefail
    produce_demo | middle_demo | consume_demo
    snapshot=( "$?" "${PIPESTATUS[@]}" )
    printf 'pipeline=%s stages=(%s %s %s)\n' \
        "${snapshot[0]}" "${snapshot[1]}" \
        "${snapshot[2]}" "${snapshot[3]}"
)
```

Nếu `cat` và `wc` hoạt động bình thường, kết quả kỳ vọng:

```text
2
pipeline=0 stages=(0 37 0)
```

Thông báo lỗi giả vẫn xuất hiện trên stderr, không được tính trong stdout phía `wc`.

**Giải thích:** status stage cuối là `0`, nên `$?` của pipeline bằng `0` khi `pipefail` tắt. Tuy nhiên `PIPESTATUS` cho thấy stage giữa trả `37`. Cả hai phép mở rộng được thực hiện **trước khi phép gán `snapshot=(...)` hoàn tất**, nên chúng chụp trạng thái của pipeline vừa chạy.

### 4.1. Vì sao phải chụp đồng thời `$?` và `PIPESTATUS`?

Bash cập nhật status sau nhiều simple commands, kể cả lệnh in thông tin hoặc phép gán. Ví dụ cách **sai**:

```bash
produce_demo | middle_demo | consume_demo
overall=$?
stages=( "${PIPESTATUS[@]}" )
```

Sau `overall=$?`, `PIPESTATUS` có thể chỉ phản ánh **phép gán vừa chạy**, không còn ba stages ban đầu. Vì thế `stages` không phải bằng chứng mong muốn. Hãy chụp mảng trước, hoặc chụp cả `$?` và `PIPESTATUS` trong **cùng một phép gán** như ví dụ trên.

### 4.2. Không `echo` trước khi chụp

```bash
# PHẢN DIỆN:
produce_demo | middle_demo | consume_demo
echo 'pipeline finished'
printf '%s\n' "${PIPESTATUS[@]}"
```

Ở lời gọi cuối, Bash có thể chỉ còn status của `echo`, nên phép đo sai. Ngay cả command có vẻ chỉ để debug như `printf`, `true`, `:` hay `local` cũng có thể làm thay đổi giá trị status mà bạn dự định kiểm tra.

### 4.3. `PIPESTATUS` là tính năng Bash, không thuộc POSIX `sh`

`"${PIPESTATUS[@]}"` là cú pháp array của Bash. Đừng đặt snippet này trong script có `#!/bin/sh` rồi nghĩ rằng mọi `sh` trên Linux đều là Bash. Những shell khác có biến tương ứng nhưng tên và index khác.

## 5. Bật `pipefail` giúp pipeline báo lỗi, nhưng chưa đủ để test

Trong Bash:

```bash
(
    set -o pipefail
    produce_demo | middle_demo | consume_demo
    snapshot=( "$?" "${PIPESTATUS[@]}" )
    printf 'pipeline=%s stages=(%s %s %s)\n' \
        "${snapshot[0]}" "${snapshot[1]}" \
        "${snapshot[2]}" "${snapshot[3]}"
)
```

Kết quả mong đợi khi mọi stage còn lại thành công:

```text
2
pipeline=37 stages=(0 37 0)
```

Trong Bash, `pipefail` khiến status tổng thể bằng **exit status của lệnh thất bại ngoài cùng bên phải**, hoặc `0` nếu tất cả stages thành công. Nó không có nghĩa là mã lỗi tổng hợp của mọi stage, cũng không tự sửa/hoàn tác dữ liệu đã được phát đi.

### 5.1. `pipefail` không biến lỗi thành exception

`pipefail` thay cách tính **status chung**. Nếu caller không kiểm tra status, hoặc cố tình bỏ qua bằng `|| true`, script vẫn có thể tiếp tục như không có lỗi. Nếu consumer đã ghi file một phần trước khi transformer thất bại, `pipefail` không tự xóa file hay rollback giao dịch.

### 5.2. Nhiều lỗi cùng lúc: chỉ một status tổng thể

Giả sử producer trả `12`, transformer trả `37`, consumer trả `0`. Với Bash `pipefail`, status tổng thể là **37**, vì đây là stage lỗi ngoài cùng bên phải. Nếu consumer cũng lỗi `9`, status chung có thể là **9**. Không mất thông tin của stages khác nếu bạn chụp `PIPESTATUS` ngay lập tức.

### 5.3. `pipefail` nên có scope rõ ràng

Một thay đổi `set -o pipefail` trong shell tương tác hoặc script dài có thể ảnh hưởng các pipelines **khác**, đặc biệt những lệnh dùng `head` để lấy vài dòng rồi đóng pipe sớm. Bài sử dụng **subshell `(...)`** để cô lập shell options trong ví dụ; khi đưa vào script thực, hãy định nghĩa chính sách lỗi có chủ đích và test từng pipeline.

## 6. Kiểm thử ba dạng lỗi ở giữa, không phụ thuộc vào mạng

Ta mở rộng phép thử để mô phỏng **không có output**, **chỉ có output một phần**, hoặc **đã chuyển hết output rồi mới báo lỗi**. Những kịch bản này giúp phát hiện ba dạng false pass khác nhau.

```bash
middle_case() {
    local mode=$1
    local line
    local seen=0

    case "$mode" in
        success)
            cat
            ;;
        no_output)
            cat >/dev/null
            printf 'SIMULATED: discarded data then failed\n' >&2
            return 41
            ;;
        partial)
            while IFS= read -r line; do
                ((seen += 1))
                if ((seen == 1)); then
                    printf '%s\n' "$line"
                fi
            done
            printf 'SIMULATED: partial output then failure\n' >&2
            return 42
            ;;
        late_failure)
            cat
            printf 'SIMULATED: final check failed\n' >&2
            return 43
            ;;
        *)
            printf 'Unknown test mode: %s\n' "$mode" >&2
            return 64
            ;;
    esac
}
```

**Thiết kế chủ ý:** cả `no_output` và `partial` đều cố gắng **đọc đến EOF trước khi trả lỗi**. Cách này giảm nguy cơ producer bị `SIGPIPE` làm nhiễu ca thử. Mẫu giả định dữ liệu test có newline kết thúc như `produce_demo`; để xử lý dòng cuối không kết thúc bằng newline trong production, cần contract đọc/ghi riêng.

### 6.1. Case thành công làm đường chuẩn

```bash
produce_demo | middle_case success | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Nếu công cụ chạy bình thường, kỳ vọng `wc -l` in `2`, statuses là `0 0 0`. Đây là **baseline**: trước khi ép transformer thất bại, phải chứng minh đường thành công cũng xử lý đúng dữ liệu và hoàn tất.

### 6.2. Case không phát output nhưng consumer vẫn thành công

```bash
produce_demo | middle_case no_output | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Kỳ vọng consumer in `0`, statuses là `0 41 0`. Nếu một CI job chỉ kiểm tra exit status cuối `wc -l`, nó có thể báo thành công **dù bước giữa không cung cấp dữ liệu hợp lệ**.

### 6.3. Case phát một phần rồi thất bại

```bash
produce_demo | middle_case partial | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Kỳ vọng consumer in `1`, statuses là `0 42 0`. Bài test không được kết luận PASS chỉ vì output không rỗng, hoặc chỉ vì `wc` không báo lỗi. Nó phải xác minh **độ đầy đủ** của dữ liệu theo contract và status của transformer.

### 6.4. Case phát đủ dữ liệu nhưng hậu kiểm lỗi

```bash
produce_demo | middle_case late_failure | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Kỳ vọng consumer in `2`, statuses là `0 43 0`. Đây là minh chứng rằng **output có vẻ đúng 100%** vẫn không thay thế được kiểm tra status: transformer có thể thất bại khi đóng tài nguyên, xác minh checksum, commit hoặc flush ở cuối.

### 6.5. Test cả stderr và status, nhưng không chỉ khớp chuỗi lỗi

Trong mô hình trên, stderr chứa thông báo `SIMULATED:` và status chứa mã lỗi định trước. Một phép thử có thể xác minh cả hai, nhưng không nên phụ thuộc vào **nguyên văn message có thể thay đổi theo locale/version** ở ứng dụng thật. Ưu tiên exit code, error category/mã máy đọc được và contract output.

## 7. Chụp `PIPESTATUS` đúng thời điểm

`PIPESTATUS` trong Bash là **mảng status của các foreground pipeline stages vừa hoàn tất**, kể cả một pipeline chỉ có một simple command. Nó **không** tự giữ lịch sử nhiều lần chạy.

### 7.1. Mẫu capture chuẩn cho pipeline trực tiếp

```bash
produce_demo | middle_case partial | consume_demo
result=( "$?" "${PIPESTATUS[@]}" )

printf 'pipeline=%s\n' "${result[0]}"
printf 'producer=%s transformer=%s consumer=%s\n' \
    "${result[1]}" "${result[2]}" "${result[3]}"
```

Khi không bật `pipefail`, kỳ vọng `pipeline=0`, `producer=0`, `transformer=42`, `consumer=0`. Với `pipefail`, pipeline exit status sẽ theo stage lỗi ngoài cùng bên phải, nhưng **mảng stage statuses không thay đổi chỉ vì bật `pipefail`**.

### 7.2. Vì sao `result=( "$?" "${PIPESTATUS[@]}" )` hợp lý?

Expansion của các vế phải diễn ra trước khi phép gán kết thúc và ghi đè status; do đó hai nguồn được lấy từ **cùng pipeline vừa chạy**. Trong script production, nên ghi rõ định dạng mảng: `result[0]` là tổng thể, `result[1]` trở đi là từng stage theo thứ tự.

### 7.3. Không chụp trong một biến rồi hy vọng giữ cả mảng

```bash
# PHẢN DIỆN:
produce_demo | middle_case partial | consume_demo
code=$?
printf 'code=%s\n' "$code"
printf 'stages=%s\n' "${PIPESTATUS[*]}"
```

Tới cuối, `PIPESTATUS` đã bị lệnh gán/`printf` ghi đè; nó không còn mô tả ba stages ban đầu.

### 7.4. Cẩn thận với command substitution

```bash
# PHẢN DIỆN cho việc đo từng stage ở shell bên ngoài:
output=$(produce_demo | middle_case partial | consume_demo)
stages=( "${PIPESTATUS[@]}" )
```

Shell bên ngoài nhìn thấy **một assignment command có command substitution**; `PIPESTATUS` ở bên ngoài không tự là status của ba commands nằm trong subshell command substitution. Muốn giữ từng stage status, chụp **bên trong bối cảnh thực thi pipeline** rồi truyền kết quả ra bằng một giao thức rõ (FD/log kiểm soát), hoặc dùng process orchestrator có thể theo dõi từng child.

### 7.5. Một cách capture output tổng thể *và* status của pipeline

Khi chỉ cần **output cuối cùng** và **status tổng thể đã bật `pipefail`**, có thể dùng:

```bash
if output=$(
    set -o pipefail
    produce_demo | middle_case partial | consume_demo
); then
    overall=0
else
    overall=$?
fi

printf 'overall=%s output=<%s>\n' "$overall" "$output"
```

Kỳ vọng `overall=42`, output là chuỗi chứa số dòng `1` (có thể kèm whitespace do `wc`, command substitution bỏ newline cuối). **Đừng suy từ `overall=42` rằng chỉ stage giữa đã lỗi** nếu các stages khác cũng có thể lỗi; muốn phân biệt cần snapshot từng stage tại bối cảnh bên trong.

### 7.6. Nếu cần audit từng stage và output trong CI

Có hai cách kiến trúc:

- Giữ pipeline trong một runner/harness có hỗ trợ **thu thập status từng process**, data contract và logs theo cấu trúc.
- Tách một số stages thành bước xử lý độc lập, lưu output qua artifact/file tạm được tạo an toàn, xác minh status/checksum/schema trước khi chuyển bước; chỉ làm vậy khi chấp nhận I/O, storage và cleanup.

Không trộn status text vào stdout dữ liệu để “đưa ra ngoài” nếu consumer cần raw bytes; dùng channel riêng hoặc process API. Tránh lạm dụng `eval` kết quả từ command output.

## 8. `set -e` và `pipefail`: tránh mất bằng chứng khi shell thoát sớm

Nhiều script Bash bắt đầu:

```bash
set -e
set -o pipefail
```

Nhưng nếu pipeline lỗi ở vị trí `errexit` áp dụng, script có thể **thoát trước khi chạy dòng `PIPESTATUS` capture**. `set -e` có nhiều ngoại lệ (ví dụ trong điều kiện `if`, `&&`/`||`, `!`, các phần của pipeline, functions), nên nó **không phải exception handler tổng quát**.

### 8.1. Dùng `if` để kiểm soát expected failure

```bash
(
    set -e
    set -o pipefail

    if produce_demo | middle_case partial | consume_demo; then
        stages=( "${PIPESTATUS[@]}" )
    else
        stages=( "${PIPESTATUS[@]}" )
    fi

    printf 'stages=(%s)\n' "${stages[*]}"
)
```

Trong `if`, pipeline được dùng làm điều kiện, nên `errexit` không tự kết thúc shell vì expected failure đó. **Phép gán `stages=(...)` phải là lệnh đầu tiên** ở nhánh được chọn, vì lệnh nào khác cũng có thể ghi đè `PIPESTATUS`.

### 8.2. Đừng dùng `|| true` để che mọi lỗi

```bash
# PHẢN DIỆN:
produce_demo | middle_case partial | consume_demo || true
```

`|| true` có thể hữu ích khi bạn cố ý cho phép nonzero, nhưng nếu dùng mà không lưu đúng status và không kiểm tra nghiệp vụ, nó **làm pipeline báo thành công** dù công đoạn giữa thất bại. Đừng dùng làm “fix” để CI xanh khi chưa xác định stage lỗi.

### 8.3. `! pipeline` và status tổng thể

Trong Bash/POSIX shell, `!` có thể đảo status của pipeline. Điều đó hữu ích để biểu diễn điều kiện phủ định, nhưng làm **mã lỗi ban đầu của pipeline bị che** nếu chỉ đọc `$?` tổng thể. Khi cần điều tra stage nào hỏng, ưu tiên lưu trạng thái riêng và không bọc bằng nhiều tầng boolean inversion không cần thiết.

### 8.4. Một lệnh `local result=$(...)` còn có thể che lỗi

Trong Bash function, phép khai báo:

```bash
# PHẢN DIỆN cho việc bắt lỗi command:
local result=$(some-command)
```

có thể cho status của builtin `local` thay vì status của command substitution. Khi cần kiểm tra, **khai báo và gán tách biệt**:

```bash
local result
result=$(some-command)
rc=$?
```

Mẫu này cần được đặt trong một Bash function, và nếu `set -e` đang hoạt động hãy đặt expected failure vào `if` để giữ control flow. Đừng đọc `$?` sau một command khác.

## 9. Lỗi giữa pipeline không chỉ là exit code: dữ liệu đầu ra có thể không đủ

Một consumer chỉ cần “đếm được một dòng” có thể báo thành công trong khi transformer **đánh rơi 50% input**. Việc test chỉ kiểm tra nonempty stdout dễ tạo false pass.

### 9.1. Data contract và process contract là hai phép kiểm tra

| Đối tượng kiểm tra | Ví dụ bằng chứng | Điều cần tránh |
| --- | --- | --- |
| Producer | Đã tạo đúng tập records đầu vào | Mặc định mọi input đều tồn tại |
| Middle stage | Status `0`, xử lý đủ records, không cắt/mất trường | Chỉ kiểm tra có một dòng output |
| Consumer | Đọc/ghi xong, status đúng | Coi consumer success = toàn pipeline success |
| End-to-end data | Count, checksum, schema, ordering, IDs | Chỉ đo độ dài mà bỏ qua nội dung |
| Diagnostics | Stderr/error code của đúng stage | Trộn stderr vào dữ liệu rồi parse |

Với dữ liệu chỉ có hai record `alpha`, `beta`, một phép thử có thể yêu cầu **đúng hai** output records. Nhưng trong thực tế, một filter hợp lệ có thể giảm số lượng; phải xác định contract được phép làm vậy.

### 9.2. Thử nghiệm kiểm tra cả status lẫn dữ liệu

```bash
(
    set -o pipefail
    if output=$(produce_demo | middle_case partial | consume_demo); then
        rc=0
    else
        rc=$?
    fi

    printf 'captured_count=<%s> pipeline_status=%s\n' \
        "$output" "$rc"

    if [[ $rc -eq 0 && $output =~ ^[[:space:]]*2[[:space:]]*$ ]]; then
        printf 'PASS\n'
    else
        printf 'FAIL: status or completeness mismatch\n'
    fi
)
```

Với `partial`, kết quả phải **FAIL** vì status `42` và count `1` không đạt. Ví dụ regex trên chấp nhận khoảng trắng do `wc -l` có thể căn lề; đối với giao thức production nên chọn parser/schema máy đọc được thay vì so chuỗi định dạng tùy môi trường.

### 9.3. Bảo vệ tính nguyên tử khi consumer có side effects

Nếu consumer ghi file/DB, nó có thể đã commit **output một phần** trước khi middle stage trả lỗi. `pipefail` không tự đảo ngược thay đổi đó. Quy trình an toàn hơn có thể là **staging output vào vị trí tạm được bảo vệ**, kiểm tra status/schema/hash, rồi chỉ publish/rename atomically khi hệ thống lưu trữ thật hỗ trợ. Không khẳng định mọi filesystem, network share hay database đều có cùng atomic commit guarantees.

## 10. `SIGPIPE`: lỗi ở giữa hay consumer cố ý đóng đường ống?

Một pipe có **reader** và **writer**. Nếu tất cả read ends đã đóng mà một process còn ghi, hệ điều hành Unix-like thường gửi `SIGPIPE` hoặc thao tác ghi có thể nhận `EPIPE` khi signal bị bỏ qua/xử lý. Producer có thể kết thúc **trước khi phát hết dữ liệu**.

```text
producer ---> transformer ---> consumer
   |                |              |
   |                |              +-- Đọc một dòng rồi thoát
   |                +-- Ghi tiếp, gặp pipe đóng
   +-- Có thể gặp lỗi ghi dây chuyền nếu transformer thoát
```

### 10.1. Ví dụ quen thuộc với `head`

```bash
# Chỉ minh họa: không cần chạy trên dữ liệu lớn để kiểm tra cơ bản.
printf 'alpha\nbeta\n' | head -n 1
```

Consumer `head` chỉ cần một dòng, rồi có thể đóng pipe. Với lượng dữ liệu nhỏ, producer có thể đã ghi xong trước khi read end đóng nên **không có `SIGPIPE`**. Với producer ghi lớn/chậm hơn, nó có thể gặp closed pipe; kết quả còn phụ thuộc buffering và scheduling.

### 10.2. Không hardcode “lúc nào cũng 141”

Trong nhiều Bash/Unix environments, tiến trình bị `SIGPIPE` (signal số 13) được báo thành status **141 = 128 + 13** theo quy ước shell. Nhưng số signal, signal handling, Windows emulation và hoàn cảnh ghi có thể khác. Việc không thấy `141` trong lần thử nhỏ **không chứng minh** không thể xảy ra SIGPIPE.

### 10.3. `pipefail` có thể coi việc cắt ngắn có chủ đích là thất bại

Một đường ống cố ý lấy vài records đầu có thể tạo nonzero status ở producer khi downstream ngừng sớm. Với `pipefail`, status tổng thể có thể chuyển sang nonzero dù business requirement “lấy một dòng đầu tiên” đã đạt. Đây là lúc cần **định nghĩa expected behavior của producer/consumer** thay vì tắt `pipefail` cho cả script.

### 10.4. Kiểm thử thất bại ở giữa nên tránh phụ thuộc timing trước

Để test chính sách status, dùng `middle_case` đọc input tới EOF rồi `return 41/42/43`. Sau khi các phép đo xác định đạt, mới thêm nhóm test **downstream cancellation, SIGPIPE, timeout** khi workload thực có rủi ro đó. Không trộn tất cả vào một bài thử duy nhất vì rất khó suy nguyên nhân.

### 10.5. Đừng retry ngay nếu consumer có side effects

Nếu consumer đã ghi một phần output trước khi middle stage bị cắt, retry toàn pipeline có thể **nhân đôi dữ liệu**. Cần contract idempotency, transaction boundary hoặc output staging, và kiểm thử rollback/cleanup đúng môi trường. `SIGPIPE` không tự đảm bảo transaction đã bị hủy.

## 11. Phân biệt “không tìm thấy kết quả” với “lỗi xử lý”

Một số công cụ trả nonzero để diễn tả kết quả hợp lệ của nghiệp vụ. Điển hình, `grep` thường có:

| Mã thoát của `grep` | Ý nghĩa thường gặp |
| --- | --- |
| `0` | Có ít nhất một dòng khớp |
| `1` | Không có dòng khớp |
| Lớn hơn `1` | Lỗi thực thi/đọc/tùy chọn theo implementation |

Đây là contract của công cụ trong điều kiện sử dụng thông thường, không phải quy tắc mọi filter đều tuân theo. Một số chế độ như `grep -q` có điểm đặc biệt liên quan match/error; hãy đọc tài liệu phiên bản thực tế.

### 11.1. `grep` ở giữa pipeline có thể làm downstream báo thành công

```bash
printf 'alpha\nbeta\n' | grep 'not-present' | wc -l
stages=( "${PIPESTATUS[@]}" )
printf 'statuses=(%s)\n' "${stages[*]}"
```

Với dữ liệu trên, `grep` không có match nên thường trả `1`, còn `wc -l` đếm `0` dòng và trả `0`. Nếu hợp đồng yêu cầu **ít nhất một kết quả**, đây là test thất bại. Nếu hợp đồng **cho phép kết quả rỗng**, có thể coi status `1` của `grep` là một nhánh hợp lệ, nhưng vẫn phải phân biệt với error code lớn hơn `1`.

### 11.2. Tránh `grep ... || true` một cách máy móc

```bash
# PHẢN DIỆN nếu cần phân biệt no-match và I/O error:
grep pattern || true
```

Cách này biến **mọi** failure thành success, kể cả lỗi đọc file hoặc regex không hợp lệ. Khi tool có nhiều nonzero statuses với ý nghĩa khác nhau, code kiểm tra cụ thể status và rẽ nhánh:

```bash
if printf 'alpha\nbeta\n' | grep -q 'not-present'; then
    printf 'match exists\n'
else
    rc=$?
    if ((rc == 1)); then
        printf 'no match (accepted in this test)\n'
    else
        printf 'grep failed with status %s\n' "$rc" >&2
    fi
fi
```

Ví dụ này đặt `grep` ở **cuối** pipeline để minh họa status dễ đọc; khi cần quản lý lỗi producer **lẫn** grep, phải dùng stage status tracking/pipefail theo shell. `grep -q` có thể đóng input sớm và tạo SIGPIPE upstream ở tình huống khác.

### 11.3. Exit status là giao thức, không phải phán xét đạo đức

Test cần định nghĩa rõ những mã được coi là **expected outcome**, **transient failure**, **permanent failure**. Một stage trả `1` có thể bình thường cho filter, nhưng bất thường cho bước kiểm tra schema. Không dùng một assert `status==0` cho mọi loại công cụ nếu spec của chúng khác nhau.

## 12. stderr, stdout và log của chặng giữa

Stderr giúp stage thông báo lỗi mà không làm hỏng dữ liệu trên stdout. Trong phép thử, `middle_demo` và `middle_case` cố ý gửi `SIMULATED:` sang stderr.

### 12.1. Không trộn stderr thành dữ liệu rồi đếm

```bash
# Phản ví dụ về thiết kế stream khi consumer chỉ cần dữ liệu:
produce_demo | middle_demo 2>&1 | consume_demo
```

Vì `2>&1` gộp stderr của middle stage vào stdout đang nối tới consumer, `wc -l` có thể đếm **3 dòng**: `alpha`, `beta`, và dòng chẩn đoán `SIMULATED:...`. Đây không phải dấu hiệu dữ liệu được “sửa đủ”; nó là lỗi **data-channel contamination**.

### 12.2. Vì sao `|&` cần thận trọng?

Trong Bash, `|&` có nghĩa gần với việc pipe cả stdout lẫn stderr của lệnh bên trái (với quy tắc redirection tương ứng). Nó hữu ích cho một số log-processing tasks nhưng không thích hợp nếu consumer mong **chỉ nhận records dữ liệu**. POSIX `sh` không bắt buộc hỗ trợ `|&`.

### 12.3. Quan sát stderr đúng cách

Khi thực hiện test, hãy nhìn output/stderr của **chính stage** hoặc log system có process/stage identifiers, đồng thời assert exit code. Nếu cần lưu stderr trong file, dùng **đường dẫn riêng được phép**, bảo vệ secrets và cleanup; không tự ghi vào `/tmp` bằng tên file dự đoán rồi chạy test trên production.

Một thông báo lỗi có thể thay đổi theo locale và phiên bản; đối với automation, ưu tiên **machine-readable error codes**, request IDs, category và stage identity hơn substring của text stderr.

### 12.4. Một stage có thể ghi stderr rồi vẫn thành công

Không mặc định “stderr có dòng” = thất bại. Nhiều công cụ ghi warnings/progress/status vào stderr rồi trả `0`; một số công cụ còn ghi lỗi nhưng trả `0` do bug. Thiết kế test theo hợp đồng cụ thể: status, output invariants và mức độ diagnostics.

### 12.5. Chẩn đoán đồng thời nhiều streams không có thứ tự toàn cục đơn giản

Stdout và stderr thường dùng buffering/FD khác nhau. Khi terminal hoặc CI aggregator gộp hai luồng, thứ tự các dòng được hiển thị không nhất thiết bằng **thứ tự logic tuyệt đối** mà code phát sinh trên các processes. Đừng kết luận stage nào chạy trước/chậm chỉ từ vị trí hai dòng trong log trộn.

## 13. Vì sao pipeline functions có thể không sửa biến ở shell cha?

Trong Bash, mỗi thành phần của pipeline thường chạy trong môi trường process/subshell riêng. Vì vậy một function ở giữa:

```bash
middle_with_state() {
    saw_record=yes
    cat
}

saw_record=no
printf 'alpha\n' | middle_with_state | wc -l
printf 'parent saw_record=%s\n' "$saw_record"
```

thường để lại `saw_record=no` ở shell cha, dù middle stage đã thực thi phép gán `saw_record=yes`. Nếu test trông đợi một biến từ middle function tự xuất hiện ở caller, test có thể thất bại do **process scope**, không phải pipeline dữ liệu.

### 13.1. Một số shell có ngoại lệ ở stage cuối

Bash có cơ chế `lastpipe` trong những điều kiện nhất định; Zsh và các shell khác cũng có khác biệt khi chạy builtins/functions trong pipeline. Vì vậy không dựa vào việc “stage cuối chắc chắn là subshell” hoặc “luôn chạy ở caller” trên mọi runtime. **Middle stage trong một pipeline nhiều stages vẫn nên được coi là process boundary** để thiết kế giao thức rõ.

### 13.2. Khi cần truyền trạng thái, dùng dữ liệu hoặc status channel

Không dùng một biến global được thay trong middle stage làm chứng cứ rằng function đã xử lý đủ dòng. Dùng stdout record contract, stderr diagnostics, exit status, file descriptor được hỗ trợ hoặc orchestrator quản lý processes.

### 13.3. Background pipeline cần cách đợi khác

```bash
# Chỉ minh họa cấu trúc:
# produce_demo | middle_demo | consume_demo &
# wait ...
```

Với pipeline background, việc `&` trả quyền điều khiển ngay không có nghĩa các stages đã kết thúc; `PIPESTATUS` của foreground pipeline không phải cách theo dõi toàn bộ child background. `wait`/job-control/process APIs có semantics khác nhau và có thể chỉ trả status của job/PID được chờ; cần test theo launcher thực tế, tránh suy từ `$!` rằng bạn đã lấy đầy đủ status của mọi stage.

## 14. POSIX `sh`: không giả định có `pipefail` hoặc `PIPESTATUS`

Một script dùng `#!/bin/sh` có thể chạy bằng dash, ash, Bash trong mode tương thích hoặc implementation khác. **Không thể mặc định** những Bash-specific extensions như `"${PIPESTATUS[@]}"` tồn tại trong mọi shell ấy.

### 14.1. Kết quả stage cuối thường che lỗi stage giữa

```sh
#!/bin/sh

produce() {
    printf 'alpha\nbeta\n'
}

middle_fail() {
    cat
    return 37
}

consume() {
    wc -l
}

produce | middle_fail | consume
printf 'visible pipeline status=%s\n' "$?"
```

Trên một POSIX-style shell với behavior pipeline mặc định, status tổng thể thường theo **lệnh cuối** (`consume`), nên có thể là `0` dù middle trả `37`. Đây không phải do `return` không chạy; mà do **mô hình status pipeline**.

### 14.2. Thiết kế portable hơn: tách stages hoặc dùng orchestrator

Khi môi trường không có cơ chế trả tất cả stage statuses, phương án đáng tin có thể là:

- Chạy từng stage như một **bước độc lập**, kiểm tra `$?` sau mỗi bước; dùng file tạm được tạo an toàn và cleanup nếu workload yêu cầu persistence.
- Dùng **ngôn ngữ lập trình có process APIs** cho phép tạo pipes, theo dõi return codes của từng process và kiểm tra stream output.
- Dùng wrapper/protocol của tool báo failure có cấu trúc, nếu có.
- Chấp nhận dependency rõ **Bash** thay vì tuyên bố script là POSIX `sh` khi thực sự cần `PIPESTATUS`.

Không giả định `set -o pipefail` luôn được hỗ trợ hoặc có behavior tương đương ở mọi `/bin/sh` cần chạy. Nếu platform mục tiêu có extension phù hợp, **kiểm tra tính năng và version thực tế**.

### 14.3. Cẩn thận với “chạy lại từng stage để đo”

Chạy producer/transformer/consumer một lần để tạo output, rồi chạy lại riêng từng stage để lấy status có thể cho kết quả **khác** nếu đầu vào phụ thuộc thời gian, mạng, state, random, FIFO hoặc một tác động ghi. Với pipeline có side effects, **đừng replay production commands** chỉ để thu được exit status; dùng test fixture và instrumentation được thiết kế trước.

## 15. PowerShell: pipeline objects và error behavior khác Bash

PowerShell pipeline thường đưa **objects** từ stage trước sang stage sau, chứ không mặc định nối byte streams như một pipeline giữa các Unix native commands. Lệnh PowerShell có thể tạo **non-terminating errors** mà pipeline vẫn tiếp tục xử lý các objects khác.

### 15.1. Một lỗi *terminating* ở middle stage

```powershell
& {
    function Invoke-SimulatedMiddle {
        process {
            if ($_ -eq 'beta') {
                throw 'SIMULATED: middle stage failed on beta'
            }
            $_
        }
    }

    try {
        $result = @('alpha', 'beta', 'gamma') |
            Invoke-SimulatedMiddle |
            Measure-Object

        Write-Output 'FAIL: pipeline unexpectedly completed'
    }
    catch {
        Write-Output 'PASS: caught the intended middle-stage error'
    }
}
```

`throw` tạo một **terminating error**; `catch` của `try` xử lý lỗi tại nơi kiểm soát. Ví dụ không cần ghi file hay kết nối mạng. Đây là cách test **PowerShell functions/cmdlets pipeline**, không tự bao phủ cùng semantics của một pipeline gồm native `.exe` executables.

### 15.2. `Write-Error` không luôn chấm dứt pipeline

Trong nhiều PowerShell contexts, `Write-Error` tạo **non-terminating error**: caller có thể tiếp tục và stage cuối vẫn tạo output. Để test một lỗi phải chặn workflow, cân nhắc `throw`, `-ErrorAction Stop` cho cmdlet phù hợp, hoặc `$ErrorActionPreference` trong **scope kiểm soát**.

Đừng thay đổi `$ErrorActionPreference` trong toàn bộ profile chỉ để sửa một test. `-ErrorAction Stop` không phải tùy chọn áp dụng trực tiếp và đồng nhất cho mọi native executable.

### 15.3. `$?` và `$LASTEXITCODE` có vai trò khác nhau

| PowerShell observable | Ý nghĩa cần lưu ý |
| --- | --- |
| `$?` | Trạng thái thành công của thao tác/pipeline gần nhất theo PowerShell |
| `$LASTEXITCODE` | Mã thoát của **native executable/script exit** cuối phù hợp; có thể là giá trị cũ nếu chưa có native process mới |
| `$Error` | Error records đã được PowerShell giữ, không tự là status từng native pipeline stage |
| `try`/`catch` | Bắt **terminating errors** và non-terminating errors được nâng cấp phù hợp |

Khi một native command có nonzero exit code ở giữa và pipeline có cmdlets sau đó, **không suy `$LASTEXITCODE` là danh sách mã thoát của mọi native processes**. PowerShell 7 có những thay đổi liên quan `$PSNativeCommandUseErrorActionPreference` theo version; hãy kiểm thử đúng runtime thay vì sao chép Bash `PIPESTATUS`.

### 15.4. Kiểm thử PowerShell pipeline có native commands

Nếu mục tiêu là quá trình gồm nhiều native processes, có thể cần `.NET Process`/`System.Diagnostics.Process` hoặc orchestrator hỗ trợ quản lý **mỗi child process**, nối streams, timeout và capture từng exit status. Giao diện này phức tạp hơn pipeline object của cmdlets và phải xử lý stdout/stderr buffers để tránh deadlock.

### 15.5. `-ErrorVariable` không thay thế status của mọi stage

PowerShell cho phép ghi error records vào biến theo cơ chế `-ErrorVariable` với những cmdlets hỗ trợ. Tuy nhiên một biến error được thu thập không nhất thiết có đầy đủ mã exit của từng native executable, và số lượng error records không luôn ánh xạ một-một tới số process hỏng.

## 16. Zsh, Fish và CMD: phải dùng cách đo đúng shell

### 16.1. Zsh có `pipestatus` riêng

Trong **Zsh**:

```zsh
middle_zsh() {
    cat
    return 37
}

print -r -- 'alpha' | middle_zsh | wc -l
statuses=("${pipestatus[@]}")
print -r -- "producer=$statuses[1] middle=$statuses[2] consumer=$statuses[3]"
```

Zsh mặc định đánh index arrays từ **1**. `pipestatus` có tên **lowercase**, không phải Bash `PIPESTATUS`. Zsh hỗ trợ option `PIPE_FAIL`/`pipefail` trong các phiên bản liên quan nhưng cách tính aggregate và những options/emulation modes phải được kiểm chứng trên Zsh mục tiêu.

Không dán nguyên ví dụ này vào Bash: `print -r` và indexing là Zsh-specific.

### 16.2. Fish có `$pipestatus` dạng list

Trong **Fish**:

```fish
function middle_fish
    cat
    return 37
end

printf 'alpha\n' | middle_fish | wc -l
set -l statuses $pipestatus
printf 'producer=%s middle=%s consumer=%s\n' \
    $statuses[1] $statuses[2] $statuses[3]
```

Fish dùng list variables với chỉ số từ **1**. Biến `$pipestatus` khác **`$status`**, vốn mô tả status của command/pipeline gần nhất. Fish cũng không dùng cú pháp khai báo Bash function hoặc `set -o pipefail` như Bash; không tự port shell options hoặc functions.

### 16.3. CMD không có Bash `PIPESTATUS`

Trong **CMD/batch**, một pipeline có thể khởi chạy các command interpreters/processes với expansion và errorlevel semantics riêng. Việc kiểm tra `%ERRORLEVEL%` sau cả pipeline **không cung cấp một mảng statuses của mọi stages** như Bash `PIPESTATUS`.

Nếu cần test tất cả steps đáng tin cậy trên Windows:

- Xây steps riêng, kiểm tra exit code ngay sau mỗi step và truyền dữ liệu qua kênh được quản lý.
- Hoặc dùng một process orchestrator có thể thu thập exit codes của từng child.
- Ghi rõ khi gọi PowerShell/native CLI/`cmd /c` thêm một parser nữa.

Không giả định viết một script `.cmd` với `set -o pipefail` sẽ biến CMD thành Bash. Nếu workflow native Windows phức tạp, lựa chọn PowerShell hoặc một ngôn ngữ lập trình có process API có thể làm lỗi dễ quan sát hơn.

### 16.4. Git Bash, WSL và Linux có cùng cú pháp nhưng không luôn cùng signal behavior

Git Bash/MSYS có mô phỏng môi trường Unix trên Windows; WSL chạy môi trường Linux với ranh giới tích hợp Windows khác. `SIGPIPE`, exit status chuyển qua native executable, path conversion và console encoding có thể khác. Với kiểm thử chỉ tập trung vào **status 37 do một Bash function trả về**, có thể chạy cùng ý tưởng trên nhiều nền; với signal/TTY/concurrency, phải chạy trên nền thực tế.

## 17. Xây một harness kiểm thử thất bại ở chặng giữa

Một bài test tốt phải **chủ động đưa middle stage vào failure state**, kiểm tra status ngay và có điều kiện đánh giá rõ. Không chỉ kiểm tra `wc -l` có in một số hay không.

### 17.1. Assertion ba stages bằng Bash

```bash
assert_stage_statuses() {
    local mode=$1
    local expected_middle=$2
    local -a stages

    produce_demo | middle_case "$mode" | consume_demo
    stages=( "${PIPESTATUS[@]}" )

    if (( ${#stages[@]} != 3 )); then
        printf 'FAIL: expected 3 status values\n' >&2
        return 1
    fi

    if (( stages[0] != 0 || stages[1] != expected_middle || stages[2] != 0 )); then
        printf 'FAIL: statuses=(%s)\n' "${stages[*]}" >&2
        return 1
    fi

    printf 'PASS: %s middle=%s\n' "$mode" "$expected_middle"
}

assert_stage_statuses success 0
assert_stage_statuses no_output 41
assert_stage_statuses partial 42
assert_stage_statuses late_failure 43
```

Hàm dùng **Bash arrays**, `local`, arithmetic expressions và các helpers ở phần 3/6; không dùng nguyên trong `#!/bin/sh`. Trong hàm, mảng `stages` phải được chụp **trước** mọi câu lệnh debug hoặc `if`.

Vì `middle_case` trong fixture đọc input đến EOF, tests tương đối xác định. Mẫu này xác minh **status**; để xác minh **output** cần thêm phép đo dữ liệu.

### 17.2. Assertion dữ liệu ở mức đầu-cuối

Với fixture thuần deterministic và không có side effects, có thể chạy lại một lần để đo **stdout + aggregate status**:

```bash
assert_output_and_failure() {
    local mode=$1
    local expected_rc=$2
    local expected_count=$3
    local output rc

    if output=$(set -o pipefail; produce_demo | middle_case "$mode" | consume_demo); then
        rc=0
    else
        rc=$?
    fi

    if (( rc != expected_rc )); then
        printf 'FAIL: expected rc=%s, got=%s\n' "$expected_rc" "$rc" >&2
        return 1
    fi

    if [[ ! $output =~ ^[[:space:]]*[0-9]+[[:space:]]*$ ]]; then
        printf 'FAIL: output is not a count\n' >&2
        return 1
    fi

    if (( output != expected_count )); then
        printf 'FAIL: expected count=%s, got=%s\n' "$expected_count" "$output" >&2
        return 1
    fi

    printf 'PASS: %s rc=%s count=%s\n' "$mode" "$rc" "$expected_count"
}

assert_output_and_failure success 0 2
assert_output_and_failure no_output 41 0
assert_output_and_failure partial 42 1
assert_output_and_failure late_failure 43 2
```

**Giới hạn quan trọng:** ví dụ chạy fixture thuần **lặp lại** vì biết trước dữ liệu và các hàm không ghi trạng thái ngoài. Với pipeline production có side effects, không chạy lại pipeline để lấy dữ liệu cho assertion. Dùng một orchestrator/runner có thể capture **output và status** ngay trong một lần chạy.

### 17.3. Vì sao cần cả hai assertions?

`assert_stage_statuses` cho biết **chặng nào báo lỗi**, `assert_output_and_failure` cho biết **đầu ra có theo contract không**. Nếu chỉ dùng phép thử thứ hai, bạn có thể thấy `rc=42` nhưng chưa biết một stage khác cũng thất bại. Nếu chỉ dùng phép thử thứ nhất, code có thể trả statuses đúng mà output bị cắt/sai thứ tự.

### 17.4. Test phản ví dụ mà không cần sửa fixture

Bạn có thể thêm consumer cố ý trả lỗi sau khi đọc hết input:

```bash
consume_fail_demo() {
    wc -l
    printf 'SIMULATED: consumer post-check failed\n' >&2
    return 55
}

(
    set -o pipefail
    produce_demo | middle_case partial | consume_fail_demo
    statuses=( "$?" "${PIPESTATUS[@]}" )
    printf 'overall=%s stages=(%s %s %s)\n' \
        "${statuses[0]}" "${statuses[1]}" "${statuses[2]}" "${statuses[3]}"
)
```

Kỳ vọng khi hai function trả lỗi dự kiến: `stages=(0 42 55)`, aggregate status `55` vì consumer là **lệnh lỗi bên phải nhất**. Đây là lý do `pipefail` **không thể thay thế** `PIPESTATUS` khi cần phân tích nguyên nhân.

### 17.5. Đừng bỏ qua lỗi của lệnh `cat`, `wc` trong các hàm thử

Để fixture thật chặt chẽ, các hàm có thể kiểm tra `cat`/`wc` exit status trước khi trả simulated code. Nếu `cat` lỗi vì môi trường, việc `return 37` ngay sau đó có thể **che lỗi thật của `cat`**. Trong bài, fixture giả định các utility cơ bản hoạt động bình thường và test chạy ở môi trường kiểm soát; production harness nên **fail fast khi dependency/tool lỗi**.

## 18. Kế hoạch kiểm thử, troubleshooting và CI

### 18.1. Chọn mức kiểm thử theo rủi ro

| Mức | Phép thử cần làm | Bằng chứng |
| --- | --- | --- |
| Unit test transformer | Dữ liệu đầu vào nhỏ, expected output/status | Logic giữa đúng khi chạy độc lập |
| Contract test | Input không hợp lệ, rỗng, encoding, status code | Thống nhất ý nghĩa success/error/no-match |
| Integration 3 stages | Middle lỗi có kiểm soát trước/sau output | Không false pass dù consumer `0` |
| End-to-end | Input/output schema, completeness, ordering | Không publish dữ liệu thiếu |
| Cancellation test | Consumer dừng sớm, middle timeout/pipe đóng | Xử lý `SIGPIPE`, cleanup, retry |
| CI regression | Chạy lại cases trên đúng shell/OS/version | Không đổi behavior sau cập nhật |
| Security test | Không có secrets trong stdout/stderr/artifact | Logging đã được sanitize |

Không phải script đơn giản nào cũng cần một hệ orchestration phức tạp. Nhưng pipeline làm cập nhật dữ liệu, deploy, backup hoặc thanh toán cần chú trọng **tính nguyên tử và idempotency** hơn một pipeline chỉ in báo cáo.

### 18.2. Test matrix cụ thể cho lỗi chặng giữa

| Case | Producer | Middle | Consumer | Kỳ vọng quan trọng |
| --- | --- | --- | --- | --- |
| Thành công | `0` | `0` | `0` | Đủ và đúng output |
| Middle không có output | `0` | `41` | `0` | Không coi count `0` là success |
| Middle phát một phần | `0` | `42` | `0` | Bắt được dữ liệu thiếu |
| Middle lỗi hậu kiểm | `0` | `43` | `0` | Output đủ nhưng pipeline vẫn fail |
| Middle + consumer cùng lỗi | `0` | `42` | `55` | Lưu đủ stage statuses; pipefail có thể báo `55` |
| Producer + middle cùng lỗi | `12` | `37` | `0` | `pipefail` báo `37`, không che status `12` |
| Consumer dừng sớm | Có thể `SIGPIPE` | Tùy behavior | `0` | Không assert mã signal cố định thiếu ngữ cảnh |
| Filter không match | `0` | `1` | `0` | Phân biệt no-match và runtime error |
| Middle input lỗi | `0` hoặc nonzero | Nonzero khác `1` | Có thể `0` | Có error category, không false pass |
| Middle chỉ warning | `0` | `0` | `0` | Không suy stderr có dòng = thất bại |
| Empty input hợp lệ | `0` | `0` | `0` | Count `0` có thể đúng theo contract |
| Empty input không hợp lệ | `0` | Nonzero đã định | `0` | Không publish dữ liệu rỗng |
| Unicode/CRLF | `0` | `0`/lỗi parse | `0` | Kiểm tra encoding và boundaries |
| Timeout giữa | Không cố định | Timeout/cancel status | Không cố định | Không bỏ process mồ côi |
| Ghi output một phần | `0` | Nonzero | Consumer có thể đã commit | Staging/rollback/idempotency |

Các giá trị `12`, `37`, `41`, `42`, `43`, `55` trong bảng là **mã giả định của test fixture**, không phải chuẩn chung cho mọi CLI.

### 18.3. Lỗi nhìn thấy và hướng điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Pipeline có status `0` dù middle lỗi | Bash mặc định theo stage cuối | Chụp `PIPESTATUS` trước bất kỳ lệnh khác |
| Bật pipefail nhưng không biết stage nào lỗi | Aggregate chỉ giữ một mã | Lưu toàn bộ stage status array |
| `PIPESTATUS` chỉ còn một giá trị | Lệnh `echo`/gán/`local` đã chạy | Chụp ngay sau pipeline |
| Bắt output bằng `$()` mất stage statuses | Pipeline nằm trong subshell command substitution | Chụp bên trong hoặc dùng orchestrator |
| `set -e` làm test thoát ngay | Nonzero trong context errexit | Dùng `if pipeline; then ... else ... fi` |
| `wc -l` in số dương nhưng dữ liệu sai | Một phần records vẫn đi qua | Assert completeness/schema/checksum |
| `wc -l` in `0` và status `0` | Không có input hoặc middle drop | Test đúng empty-input contract + stage statuses |
| `grep` trả `1` | Không tìm thấy match | Phân biệt no-match với error lớn hơn 1 |
| Kết quả đôi lúc báo `141` | SIGPIPE do downstream đóng sớm | Kiểm tra reader lifecycle, không dựa một lần chạy |
| stderr tăng số dòng output | Đã gộp `2>&1` vào stream dữ liệu | Tách stderr khỏi data pipe |
| Variable trong middle không cập nhật caller | Bash pipeline process boundary | Không dùng shared shell variable làm giao thức |
| CI khác terminal cá nhân | Shell/PATH/locale/utility versions khác | Chạy cùng fixture trong CI context |
| PowerShell catch không chạy | `Write-Error` không terminating | Dùng `throw`/`-ErrorAction Stop` khi phù hợp |
| `$LASTEXITCODE` không thể hiện cả pipeline | Chỉ giữ native exit phù hợp gần nhất | Theo dõi từng native child bằng process API |
| CMD `%ERRORLEVEL%` bỏ sót lỗi giữa | Không có Bash-style stage array | Tách steps hoặc dùng orchestrator |
| Test bị treo | Stage không tiêu thụ stdin / pipe bị nghẽn | Kiểm soát timeout, close handles, lifecycle |
| Logs lộ dữ liệu | Xtrace/env dumps/raw stderr | Dummy data, redaction, quyền log |

### 18.4. Một quy trình chẩn đoán ngắn

```text
Pipeline cho output đáng ngờ
          |
          v
Xác minh shell, version, stage count
          |
          v
Tạo fixture đầu vào DỮ LIỆU GIẢ
          |
          v
Chạy baseline: mọi stage phải thành công
          |
          v
Ép middle thất bại ở 3 thời điểm khác nhau
          |
          v
Chụp status từng stage + stdout/stderr riêng
          |
          v
Assert data contract và error contract
          |
          v
Thử signal, timeout, cleanup nếu có rủi ro
          |
          v
Đưa vào CI theo đúng runtime mục tiêu
```

### 18.5. Các phương pháp dễ làm test sai

- **Chỉ nhìn `$?`** khi Bash chưa bật `pipefail`.
- **Chỉ bật `pipefail`** mà không xử lý aggregate status hoặc partial output.
- **Chạy `echo` rồi mới đọc `PIPESTATUS`**.
- **Chạy pipeline bên trong `$()` rồi đọc `PIPESTATUS` ở ngoài**.
- **Dùng `|| true`** để ẩn tất cả lỗi.
- **Chỉ grep chữ `ERROR`** từ stderr thay vì xét status/error category.
- **Gộp stderr vào stdout** khiến consumer nhận cả message.
- **Hardcode `141`** cho mọi trường hợp downstream đóng sớm.
- **Chạy lại production pipeline** để lấy thêm status dù có side effects.
- **Giả định PowerShell/CMD có cùng `PIPESTATUS`** với Bash.
- **Dùng ngẫu nhiên PID/process production** để mô phỏng kill/timeout.

### 18.6. Lựa chọn công cụ kiểm thử

Kiểm tra cú pháp (`bash -n`, `sh -n`) và lint như ShellCheck có thể phát hiện một số vấn đề về cấu trúc/expansion nhưng **không thực thi** việc transformer rơi lỗi. Framework như Bats cho Bash hoặc Pester cho PowerShell có thể hỗ trợ test cases/assertions theo runtime đã cài; không cần thiết cho ví dụ nhỏ nếu một harness rõ ràng làm được nhiệm vụ.

Trong CI, ghi **minimum runtime version**, locale và binary dependencies (`cat`, `wc`, `grep`) cần có. Trên Windows, phân biệt Git Bash/MSYS, WSL, native PowerShell và CMD; không dùng một cú pháp pipeline để suy behavior của tất cả môi trường.

### 18.7. An toàn cho test failure injection

Chỉ giả lập lỗi bằng **hàm/process do test sở hữu** và dữ liệu vô hại. Nếu thử cancellation/timeout thật, quản lý đúng child PID, process group và thời gian cleanup; không dùng `killall`, `pkill` rộng, `kill 0` hay dừng service không liên quan. Không chạy `set -x`, `env`, `printenv` hoặc dump argv trên test có credentials thật.

## 19. Bài tập có lời giải

Các bài dùng fixtures `produce_demo`, `middle_demo`, `middle_case`, `consume_demo` được định nghĩa trong các phần trước và dữ liệu giả. Không sử dụng các đoạn test để tác động vào file, database hoặc service production. Nếu chưa có đúng interpreter, hãy **giải thích bằng ngữ nghĩa** thay vì chạy dưới shell khác.

### Bài 1 — Mã pipeline mặc định là gì?

**Đề:** Trong Bash chưa bật `pipefail`, `produce_demo | middle_demo | consume_demo` có stage statuses `(0 37 0)`. `$?` ngay sau pipeline là bao nhiêu?

**Lời giải:** Thường là **`0`** vì exit status chung mặc định theo **lệnh cuối** (`consume_demo`). Đây là false pass nếu chỉ nhìn `$?`.

### Bài 2 — Bật `pipefail` thay đổi gì?

**Đề:** Cùng stages `(0 37 0)`, bật `set -o pipefail` trong Bash.

**Lời giải:** Exit status chung thành **`37`** (rightmost nonzero). Stage statuses vẫn là `(0 37 0)`. `pipefail` không làm dữ liệu tự đủ hoặc rollback output đã phát.

### Bài 3 — Tại sao `PIPESTATUS` có thể chỉ còn một số?

```bash
produce_demo | middle_demo | consume_demo
printf 'finished\n'
printf '%s\n' "${PIPESTATUS[@]}"
```

**Lời giải:** `printf 'finished\n'` là một command sau pipeline và có thể ghi đè `PIPESTATUS`. Lưu `stages=( "${PIPESTATUS[@]}" )` **ngay sau pipeline**, trước lệnh log.

### Bài 4 — Chụp đồng thời aggregate và stage statuses

**Đề:** Viết Bash code lấy cả `$?` và 3 phần tử `PIPESTATUS` từ một pipeline.

**Lời giải:**

```bash
produce_demo | middle_demo | consume_demo
result=( "$?" "${PIPESTATUS[@]}" )
printf 'overall=%s middle=%s\n' "${result[0]}" "${result[2]}"
```

Mở rộng đồng thời trong cùng phép gán giúp tránh phép gán trước đó ghi đè `PIPESTATUS`.

### Bài 5 — Không output nhưng consumer vẫn thành công

**Đề:** Dùng `middle_case no_output`: expected statuses và stdout consumer?

**Lời giải:** Thường `(0 41 0)`, consumer `wc -l` in `0`. Nếu nghiệp vụ yêu cầu có dữ liệu, đây là lỗi; nếu input rỗng được phép, vẫn phải xét **stage status** chứ không kết luận từ số `0` của `wc`.

### Bài 6 — Output một phần

**Đề:** `produce_demo` có 2 records, `middle_case partial` chỉ chuyển một record và trả `42`.

**Lời giải:** Consumer có thể in `1` và trả `0`; stage statuses `(0 42 0)`. Một assert “đếm được ít nhất một dòng” sẽ **PASS sai**. Cần kiểm tra completeness/schema và error code.

### Bài 7 — Đủ output nhưng thất bại hậu kiểm

**Đề:** `middle_case late_failure` truyền cả `alpha`/`beta` rồi trả `43`.

**Lời giải:** Consumer thường in `2`, nhưng status transformer là `43`. Dù output nhìn đầy đủ, pipeline **phải bị coi là thất bại** nếu contract yêu cầu transformer trả `0`.

### Bài 8 — Hai stages cùng lỗi thì `pipefail` trả gì?

**Đề:** Stage statuses `(0 42 55)`.

**Lời giải:** Bash `pipefail` thường trả **`55`** vì đó là **rightmost nonzero**. Muốn biết middle cũng lỗi `42`, phải chụp `PIPESTATUS`; aggregate không chứa đủ thông tin.

### Bài 9 — Vì sao output capture bằng `$()` gây khó?

```bash
output=$(produce_demo | middle_case partial | consume_demo)
stages=( "${PIPESTATUS[@]}" )
```

**Lời giải:** Pipeline chạy trong command substitution subshell; shell ngoài thấy status của assignment command chứ không tự nhận được **mảng status của ba stage bên trong**. Dùng `pipefail` trong subshell để lấy aggregate nếu đủ, hoặc capture statuses bên trong qua channel/orchestrator riêng.

### Bài 10 — Test với `set -e` mà không thoát sớm

**Đề:** Script dùng `set -e; set -o pipefail`, cần cố ý test pipeline có middle `return 42` rồi vẫn in kết quả.

**Lời giải:** Dùng pipeline trong điều kiện `if`, lưu status ngay ở nhánh đầu tiên:

```bash
(
    set -e
    set -o pipefail
    if produce_demo | middle_case partial | consume_demo; then
        statuses=( "${PIPESTATUS[@]}" )
    else
        statuses=( "${PIPESTATUS[@]}" )
    fi
    printf 'middle status=%s\n' "${statuses[1]}"
)
```

Mảng chỉ chứa **stage statuses** nên middle ở index `1`, khác ví dụ `result=( "$?" ... )` có middle ở index `2`.

### Bài 11 — `grep` không match có phải lỗi hệ thống?

**Đề:** `printf 'alpha\n' | grep beta | wc -l` trong Bash. Vì sao middle status thường bằng `1`?

**Lời giải:** `grep` không tìm thấy dòng khớp, nên theo contract thông thường trả `1`. Tùy nghiệp vụ, đây có thể là kết quả rỗng hợp lệ hoặc điều kiện FAIL. Lỗi I/O/option thường có mã khác lớn hơn `1`; phải phân biệt.

### Bài 12 — Khi nào có thể thấy `SIGPIPE`?

**Đề:** Producer đang ghi nhiều dữ liệu, consumer `head -n 1` thoát sau dòng đầu. Liệu producer luôn trả `141`?

**Lời giải:** Không. Producer có thể ghi xong trước khi pipe đóng; signal delivery, OS/shell và buffering khác nhau. Trên nhiều Unix/Bash khi bị `SIGPIPE`, status có thể là `141`, nhưng không hardcode giá trị cho mọi nền. Phải kiểm tra data/cancellation contract.

### Bài 13 — Gộp stderr sẽ thay dữ liệu thế nào?

```bash
produce_demo | middle_demo 2>&1 | consume_demo
```

**Lời giải:** Dòng `SIMULATED` do middle in lên stderr nay có thể đi vào stdout pipe và bị `wc` đếm như dữ liệu. Consumer có thể in `3` thay vì `2`. Giữ stderr ở channel riêng khi consumer chỉ xử lý records.

### Bài 14 — Một hàm middle sửa biến local được không?

**Đề:** `middle_with_state` đặt `saw_record=yes`, nhưng sau pipeline caller vẫn thấy `no`.

**Lời giải:** Bash pipeline thường chạy các stages trong subshell/process environment khác, nên thay đổi biến ở middle **không tự lan về shell cha**. Chuyển thông tin qua stdout/status/IPC thay vì biến global giả định.

### Bài 15 — POSIX `sh` có Bash `PIPESTATUS` không?

**Lời giải:** Không thể dựa vào. `PIPESTATUS` là Bash-specific, `pipefail` cũng không được đảm bảo trên mọi `/bin/sh` mục tiêu. Nếu cần status mọi child, tách stages/đưa vào orchestrator hoặc dùng Bash với dependency rõ ràng.

### Bài 16 — PowerShell có thể bỏ sót lỗi middle thế nào?

**Đề:** Một PowerShell function ở giữa pipeline phát `Write-Error` nhưng stage sau vẫn chạy.

**Lời giải:** `Write-Error` thường tạo **non-terminating error**; pipeline có thể tiếp tục nếu preference/contract cho phép. Nếu lỗi phải dừng, dùng `throw` hoặc chính sách `-ErrorAction Stop` cho cmdlet phù hợp, rồi `try/catch` kiểm tra. Đừng coi `$LASTEXITCODE` là danh sách error statuses của mọi PowerShell/native stage.

### Bài 17 — Zsh và Fish lưu status các stage bằng gì?

**Lời giải:** Zsh có mảng **`pipestatus`** (index thường từ `1`); Fish có list **`$pipestatus`** (index từ `1`). Bash dùng **`PIPESTATUS`** (index từ `0`). Không copy snippets giữa shell mà không đổi cú pháp và kiểm thử trên runtime thật.

### Bài 18 — Consumer đã ghi một phần output

**Đề:** Middle ghi một nửa records rồi lỗi; consumer ghi output vào database và trả `0`. Bật pipefail đã đủ đảm bảo dữ liệu không bị ghi sai chưa?

**Lời giải:** Chưa. Pipefail chỉ đổi **aggregate exit status**, không đảo tác động đã commit. Cần staging/transaction boundary/idempotency và kiểm thử partial-write/rollback theo công nghệ lưu trữ thực.

### Bài 19 — Thử nghiệm chỉ dùng grep stderr có đủ không?

**Đề:** Test được coi PASS nếu stderr có chữ `ERROR`.

**Lời giải:** Không. Tool có thể viết warning vào stderr nhưng vẫn thành công, hoặc trả nonzero mà không in đúng từ `ERROR`; message còn tùy locale. Kiểm tra **exit status, machine-readable error category, data contract và stage identity**, không chỉ một substring.

### Bài 20 — Thiết kế regression test cho CI

**Tình huống:** CI cần xử lý nguồn record thành báo cáo; bước transformer có thể lỗi ở giữa, consumer luôn tạo được một file báo cáo (kể cả rỗng). Mục tiêu: không công bố báo cáo khi transformer lỗi.

**Lời giải đề xuất:**

1. Dùng fixture **dữ liệu giả** có expected count/schema/hash; không dùng secrets hoặc database production để cố ý tạo lỗi.
2. Chạy baseline success, assert tất cả stages `0` và output hợp lệ.
3. Inject middle failure **trước output**, **sau một phần output** và **sau toàn bộ output** bằng error codes riêng.
4. Trong Bash, dùng `pipefail`, chụp `PIPESTATUS` ngay hoặc orchestrator tương đương; không chỉ kiểm tra status consumer.
5. Kiểm tra **dữ liệu** và **status** riêng, không coi count dương là success.
6. Giữ stderr/diagnostics ở kênh riêng và không in secrets.
7. Dùng output staging; chỉ publish khi status/data validation đạt.
8. Thêm ca **producer + transformer cùng lỗi**, consumer lỗi, và `grep` no-match nếu có.
9. Thử intentional cancellation/SIGPIPE/timeout khi workload có tính năng ấy, trên đúng OS/shell/runner và với process do test sở hữu.
10. Không replay pipeline có side effects để đo bổ sung; thu thập bằng chứng trong **một lần chạy** nếu dữ liệu không tái hiện được.
11. Test cleanup và retry idempotency; xác minh không có báo cáo nửa chừng được công bố.
12. Ghi rõ minimum Bash/PowerShell/runtime versions, tool dependencies và kết quả test vào CI report.

**Tiêu chí đạt:** mọi ca middle failure đều **không công bố báo cáo**, logs không chứa secrets, stage statuses được xử lý đúng và đường success vẫn chạy đầy đủ.

## 20. Ghi nhớ

- **Lỗi ở chặng giữa có thể bị che bởi stage cuối.** Trong Bash không có `pipefail`, status pipeline mặc định thường là status của lệnh cuối; consumer trả `0` không chứng minh transformer thành công.
- **Một pipeline có nhiều trạng thái và nhiều dòng dữ liệu.** Kiểm tra status từng stage, aggregate status, stdout đúng contract và stderr/error category của stage tương ứng.
- **`PIPESTATUS` phải được chụp ngay.** Dùng `stages=( "${PIPESTATUS[@]}" )`, hoặc `result=( "$?" "${PIPESTATUS[@]}" )` để lấy aggregate và stage statuses cùng lúc. Một lệnh `echo`/gán trước đó có thể ghi đè bằng chứng.
- **Bash `pipefail` trả mã lỗi ngoài cùng bên phải.** Nó làm pipeline báo lỗi khi một stage lỗi, nhưng không cho biết tất cả stages lỗi gì và không rollback output đã được ghi.
- **Cố ý inject lỗi tại nhiều thời điểm.** Kiểm thử middle thất bại trước output, sau partial output và sau khi đã chuyển đủ output; cả ba có khả năng đánh lừa consumer chỉ xem stream.
- **Bắt đầu bằng fixture xác định.** Hàm middle đọc input tới EOF rồi trả mã giả giúp giảm nhiễu SIGPIPE; chỉ thêm cancellation/timeout tests khi đã xác minh baseline.
- **`set -e` không phải exception handler.** Dùng `if pipeline` khi muốn quan sát expected failures mà không bị errexit chặn mất phép đo; chụp statuses làm lệnh đầu trong nhánh.
- **Command substitution tạo bối cảnh status khác.** Nếu pipeline nằm trong `$()`, `PIPESTATUS` ở shell ngoài không tự là danh sách từng stage bên trong; cần chụp tại đúng nơi hoặc orchestration phù hợp.
- **`grep` trả `1` khi không match không nhất thiết là hỏng hệ thống.** Contract ứng dụng quyết định no-match hợp lệ hay không; không che mọi lỗi bằng `|| true`.
- **`SIGPIPE` phụ thuộc lifecycle và thời gian.** Reader đóng sớm có thể làm producer lỗi; không hardcode `141` cho mọi OS/runtime/schedule. `pipefail` có thể làm intentional early-stop pipeline báo nonzero.
- **Stderr không phải dữ liệu.** `2>&1`/`|&` có thể trộn diagnostics vào input của consumer; output trông “đủ dòng” nhưng sai schema.
- **Pipeline stages có thể chạy trong subshell/process riêng.** Không dựa vào một biến shell được function ở giữa sửa để báo kết quả cho caller.
- **POSIX `sh`, Zsh, Fish, PowerShell và CMD không có cùng API status.** Bash `PIPESTATUS`, Zsh `pipestatus`, Fish `$pipestatus`, PowerShell terminating/non-terminating errors và native exit codes cần xử lý riêng.
- **Báo cáo thành công cần chứng minh data contract.** Kiểm tra số records, schema, hash/IDs hoặc ordering theo nghiệp vụ; count dương hay stdout hợp lệ về cú pháp chưa đủ.
- **Không publish partial output khi pipeline thất bại.** Dùng staging/transaction/idempotency, kiểm tra rollback và retry trên đúng storage/runtime.
- **CI test phải reproducible và an toàn.** Dùng dummy data, bounded input và child processes do test sở hữu; ghi rõ shell/OS/dependencies, không log secrets hoặc thao tác trên production.

## Tài liệu tham khảo

Những tài liệu sau mô tả ngữ nghĩa phổ biến; hãy đối chiếu **version và platform thực** của interpreter/công cụ trước khi áp dụng vào production:

- [GNU Bash Reference Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline status, `pipefail`, `!` và hành vi pipeline.
- [GNU Bash Reference Manual — Bash Variables](https://www.gnu.org/software/bash/manual/html_node/Bash-Variables.html): biến `PIPESTATUS`.
- [GNU Bash Reference Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `-e`, `-o pipefail`, options và ngoại lệ.
- [GNU Bash Reference Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html): bối cảnh subshell/output capture.
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell pipeline, exit status và command grammar.
- [GNU Grep Manual — Exit Status](https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html): phân biệt match, no-match và error.
- [GNU Coreutils Manual — head](https://www.gnu.org/software/coreutils/manual/html_node/head-invocation.html): hành vi lấy một phần đầu của input.
- [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html): tín hiệu `SIGPIPE`, signal handling trên Linux.
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines): PowerShell pipeline và object passing.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$ErrorActionPreference`, native command error policy theo version.
- [Microsoft Learn — Write-Error](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/write-error): non-terminating error records và tham số liên quan.
- [Zsh Manual — Parameters](https://zsh.sourceforge.io/Doc/Release/Parameters.html): `pipestatus` và shell parameters.
- [Fish Documentation — The Fish Language](https://fishshell.com/docs/current/language.html): pipelines, `$status`, `$pipestatus`, functions và lists.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging dữ liệu nhạy cảm và thiết kế audit.

**Kết luận:** Kiểm thử lỗi ở chặng giữa không phải là chờ một pipeline in chữ `ERROR`. Hãy **ép middle stage thất bại một cách có kiểm soát**, chụp statuses ngay, kiểm tra output/data contract và xác minh rằng caller **không công bố kết quả** khi workflow chưa hoàn tất. Với Bash, `pipefail` là lớp báo lỗi hữu ích, còn `PIPESTATUS` cho bằng chứng từng chặng; trong các shell khác, chọn cơ chế giám sát child/errors theo đúng runtime thay vì suy từ cú pháp giống nhau.
