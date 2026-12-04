# Truyền mã thoát từ script ra chương trình gọi

## 1. Kết quả của script gồm dữ liệu **và** trạng thái

Trong tự động hóa, một script thường không chạy một mình: nó được terminal, script khác, bộ chạy CI, lịch tác vụ hoặc một chương trình quản lý tiến trình gọi đến. Bên gọi cần biết **script đã hoàn thành đúng hay chưa** để quyết định có tiếp tục bước kế tiếp, báo lỗi hay dừng quy trình.

Một script có thể xuất thông tin ra **stdout**, ghi lỗi ra **stderr** và đồng thời kết thúc với **mã thoát** (*exit code*, *exit status*). Ba thông tin này khác vai trò:

- **stdout** thường chứa dữ liệu kết quả, có thể truyền qua pipeline.
- **stderr** thường chứa thông báo lỗi, cảnh báo hoặc chẩn đoán.
- **Mã thoát** là tín hiệu trạng thái mà môi trường gọi nhận được khi tiến trình kết thúc; **nó không tự xuất hiện thành dòng văn bản trên stdout/stderr**.

Theo quy ước thông dụng trên Unix và Windows, mã **0** thể hiện hoàn thành thành công; mã **khác 0** thể hiện lỗi hoặc một trạng thái đặc biệt do chương trình định nghĩa. Ý nghĩa của từng mã cụ thể phải dựa trên **hợp đồng của script** chứ không chỉ vào giá trị số.

Bài thuộc chương **Mã thoát và lỗi**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung kết nối shell, quoting, biến môi trường, đường dẫn, pipeline, các luồng vào/ra và quản lý tiến trình; đồng thời so sánh Bash, PowerShell và `cmd.exe` để viết script dễ kiểm tra, có khả năng tự động hóa an toàn.

### 1.1. Đường đi của mã thoát

```mermaid
flowchart LR
    A["Chương trình gọi"] -->|"argv, stdin, môi trường"| B["Script"]
    B --> C["Các lệnh / tiến trình con"]
    C -->|"trạng thái cần kiểm tra"| B
    B -->|"stdout và stderr"| D["Dữ liệu, log"]
    B -->|"exit code khi kết thúc"| A
    A --> E{"Mã phù hợp hợp đồng?"}
    E -->|"Có"| F["Tiếp tục"]
    E -->|"Không"| G["Báo lỗi / dừng / retry có kiểm soát"]
```

Lưu ý: lỗi của một **lệnh con** không tự bảo đảm mã thoát cuối cùng của **script cha** cũng là lỗi. Script cha phải có logic truyền trạng thái nếu muốn bên ngoài nhận được thất bại đó.

## 2. Xác định hợp đồng mã thoát trước khi viết code

Một script có thể công bố bảng mã như sau:

| Mã | Nghĩa ví dụ của script |
| --- | --- |
| `0` | Xử lý hoàn tất theo yêu cầu. |
| `1` | Thất bại xử lý chung, chưa phân loại sâu hơn. |
| `2` | Số lượng hoặc kiểu đối số đầu vào không hợp lệ. |
| `3` | Không thể đọc tệp đầu vào cần thiết. |
| `7` | Tác vụ con không hoàn thành một bước bắt buộc. |

Bảng trên chỉ là **quy ước minh họa** của một script. Đừng giả định mọi chương trình đều dùng các mã như vậy. Ví dụ, một số tiện ích tìm kiếm trả `1` khi **không có kết quả phù hợp**, điều này có thể là trường hợp nghiệp vụ bình thường thay vì lỗi hạ tầng.

Một hợp đồng tốt cần trả lời:

1. Trường hợp nào được xem là thành công?
2. Mã nào biểu thị lỗi tham số, lỗi dữ liệu, lỗi hệ thống hoặc kết quả không khớp?
3. Có cần truyền **nguyên mã của chương trình con**, hay ánh xạ thành tập mã riêng của script?
4. Bên gọi được phép retry mã nào, dừng ở mã nào và ghi log gì?
5. Có yêu cầu đầu ra stdout chỉ chứa dữ liệu máy đọc và stderr chỉ chứa chẩn đoán không?

Trên Unix, giá trị trạng thái tiến trình mà shell quan sát thông thường nằm trong khoảng **0–255**. Nhiều shell như Bash áp dụng phép quy đổi về phạm vi này nếu dùng số ngoài phạm vi. Không thiết kế hợp đồng đòi hỏi một mã số rất lớn được giữ nguyên trên mọi hệ điều hành.

### 2.1. Phân biệt các mã quy ước của shell

Trong Bash, mã **126** thường chỉ lệnh được tìm thấy nhưng không thể thực thi, còn **127** thường chỉ không tìm thấy lệnh. Mã kiểu **128 + số tín hiệu** thường được shell dùng khi tiến trình bị kết thúc bởi tín hiệu (ví dụ SIGTERM), nhưng không phải giao thức chung cho mọi chương trình.

Nếu tự đặt mã riêng cho ứng dụng, cần tránh gây nhập nhằng với những tình huống lỗi khởi chạy hoặc kết thúc bởi tín hiệu mà bên gọi phải phân biệt.

## 3. Bash: `exit N` truyền trạng thái ra shell gọi

Ví dụ nội dung tệp `job.sh`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Cach dung: %s ok|fail\n' "${0##*/}" >&2
    exit 2
fi

case $1 in
    ok)
        printf 'Ket qua: OK\n'
        exit 0
        ;;
    fail)
        printf 'ERROR: vi du that bai\n' >&2
        exit 7
        ;;
    *)
        printf 'ERROR: che do khong ho tro: %s\n' "$1" >&2
        exit 2
        ;;
esac
```

Script chỉ in thông báo rồi thoát; không thay đổi tệp hoặc dịch vụ. Chạy từ một terminal Bash:

```bash
bash ./job.sh ok
status=$?
printf 'Caller nhan ma: %s\n' "$status"
```

Kết quả dự kiến của `status` là **0**. Nếu gọi `bash ./job.sh fail`, giá trị là **7**; nếu không truyền đối số, giá trị là **2**.

Ký hiệu `exit N` kết thúc **ngữ cảnh shell/script đang chạy** với mã `N`. Khi gọi bằng `bash ./job.sh ...`, một tiến trình Bash con thực thi script, còn terminal Bash cha tiếp tục chạy và có thể đọc trạng thái của tiến trình con.

**Không gõ `exit 7` trực tiếp trong terminal tương tác nếu bạn không định kết thúc shell hiện tại.** Các lệnh trong ví dụ nên được đặt trong tệp script, hoặc thử với `bash -c 'exit 7'` để chỉ kết thúc Bash con.

### 3.1. `exit` không có đối số

Trong Bash, `exit` không kèm số thường sử dụng trạng thái của **lệnh vừa thực thi**. Đây là một tiện ích nhưng cũng dễ thành lỗi:

```bash
# Minh họa logic có thể truyền sai mã:
bash -c 'exit 7'
printf 'Da xong buoc con\n'
exit
```

Nếu các dòng trên nằm trong **script riêng**, câu `printf` có thể thành công và làm trạng thái gần nhất thành 0; `exit` cuối vì thế không còn trả 7 của Bash con.

Để bảo đảm không mất trạng thái, **lưu mã ngay sau lệnh quan trọng** rồi dùng `exit "$status"` rõ ràng.

## 4. `$?` rất dễ bị thay đổi: lưu trước khi ghi log

Trong Bash, `$?` là tham số đặc biệt chứa trạng thái của lệnh/pipeline foreground vừa hoàn thành. Một lệnh `printf`, phép gán, điều kiện hoặc lời gọi khác có thể thay đổi trạng thái mà lần mở rộng `$?` kế tiếp nhìn thấy.

**Sai khi muốn truyền lỗi gốc:**

```bash
bash -c 'exit 7'
printf 'Loi da duoc ghi vao log\n' >&2
printf 'Status luc nay: %s\n' "$?"
```

Trạng thái được in ra thường là **0**, do `printf` chứ không phải Bash con.

**Đúng: lưu một lần, dùng lại cho log và mã thoát:**

```bash
bash -c 'exit 7'
child_status=$?

printf 'Child status: %s\n' "$child_status" >&2
# Trong mot script rieng:
# exit "$child_status"
```

Với ví dụ cuối, `child_status` vẫn bằng 7 dù các lệnh `printf` sau đó thành công. Nếu đóng gói vào script, `exit "$child_status"` truyền lỗi gốc ra cho chương trình gọi.

### 4.1. `if command` giúp xử lý trạng thái có chủ đích

Không cần đọc `$?` ở nhánh thành công nếu chỉ phân biệt thành công/thất bại:

```bash
if bash -c 'exit 7'; then
    printf 'Child thanh cong\n'
else
    child_status=$?
    printf 'Child that bai: %s\n' "$child_status" >&2
    # Trong script rieng: exit "$child_status"
fi
```

Trong nhánh `else`, khi `child_status=$?` nằm **ngay đầu nhánh**, nó lấy trạng thái của câu điều kiện vừa thực thi.

Đừng viết `if ! command; then code=$?` nếu muốn biết **mã lỗi gốc**: dấu `!` đảo trạng thái trước khi `$?` được đọc, khiến giá trị không còn là mã của `command`.

### 4.2. Tại sao không chỉ dùng `set -e`?

`set -e` (*errexit*) có thể khiến Bash tự kết thúc khi gặp một số lệnh thất bại, nhưng hành vi phụ thuộc việc lệnh xuất hiện trong `if`, `while`, danh sách `&&`/`||`, pipeline, subshell hay command substitution. Nó không thay thế **hợp đồng mã lỗi** và xử lý lỗi tường minh.

Trong script gọi nhiều công cụ, đặc biệt nếu cần ghi log, retry hoặc đổi mã lỗi, nên quản lý trạng thái bằng `if ...; then ... else ... fi`, hoặc chụp mã ngay sau lời gọi rồi quyết định `exit`. Nếu dự án dùng `set -e`/`set -u`, phải kiểm tra cụ thể cách chúng tương tác với các khối xử lý lỗi.

## 5. Truyền lỗi của lệnh con: giữ nguyên hay ánh xạ mã?

Giả sử script có một bước bắt buộc. Bước ấy có thể là một chương trình ngoài, script con hoặc hàm trong cùng script. Khi bước bắt buộc thất bại, script cha có hai cách thường gặp:

1. **Truyền nguyên mã con:** `exit "$child_status"` để caller biết chính xác mã do lệnh con trả về.
2. **Ánh xạ mã:** dùng một mã riêng, ví dụ `exit 7` với ý nghĩa “bước xử lý dữ liệu thất bại”; ghi mã gốc vào stderr để điều tra.

Hãy chọn một chính sách nhất quán và công bố rõ trong tài liệu giao diện của script. Không vừa ghi “trả nguyên mã con” vừa âm thầm thay mọi lỗi thành mã 1.

### 5.1. Mẫu Bash truyền nguyên mã, không mất log

Đoạn sau là **nội dung một script riêng**:

```bash
#!/usr/bin/env bash

run_step() {
    printf 'DATA: phan ket qua\n'
    printf 'ERROR: buoc xu ly chua hoan tat\n' >&2
    return 7
}

if run_step; then
    printf 'Buoc xu ly thanh cong\n' >&2
    exit 0
else
    child_status=$?
    printf 'Buoc xu ly loi, ma=%s\n' "$child_status" >&2
    exit "$child_status"
fi
```

Hàm `run_step` trả 7, script chụp giá trị đó, ghi thông báo rồi kết thúc bằng 7. **Có dữ liệu trên stdout không chứng minh công việc hoàn thành:** producer có thể xuất một phần dữ liệu trước khi lỗi. Bên gọi cần kiểm tra mã thoát trước khi công bố đầu ra.

### 5.2. Mẫu Bash ánh xạ trạng thái và giữ mã gốc trong log

```bash
#!/usr/bin/env bash

if bash -c 'exit 42'; then
    exit 0
else
    child_status=$?
    printf 'Child exit=%s; script maps to 7\n' "$child_status" >&2
    exit 7
fi
```

Trong ví dụ, Bash con thoát 42 nhưng caller của **script cha** nhận **7** vì script đã định nghĩa một mã riêng. Điều đó hợp lệ khi hợp đồng nói rõ mã 7 là lỗi của bước bắt buộc, nhưng người vận hành cần log để biết mã con thực tế.

### 5.3. Không dùng `|| true` để che lỗi khi chưa có chính sách

```bash
# Lua chon phai co chu dich:
bash -c 'exit 7' || true
printf 'Status duoc quan sat: %s\n' "$?"
```

Kết quả thường là 0, vì `true` đã thay trạng thái thất bại bằng thành công. Mẫu này chỉ hợp lý khi **thất bại của bước đó được chấp nhận rõ ràng**; không nên dùng để “sửa” pipeline hoặc tác vụ CI đang báo lỗi mà chưa tìm nguyên nhân.

## 6. `return`, `exit`, thực thi và `source` không giống nhau

| Cơ chế Bash | Tác động chính | Ai nhận trạng thái? |
| --- | --- | --- |
| `return N` trong hàm | Kết thúc hàm, trả `N` cho lệnh gọi hàm | Script/shell đang chạy hàm |
| `exit N` trong script độc lập | Kết thúc tiến trình shell chạy script | Tiến trình hoặc shell cha |
| Kết thúc script không có `exit` | Thường dùng trạng thái lệnh cuối đã chạy | Bên gọi script |
| `source file.sh` hoặc `. file.sh` | Chạy nội dung trong ngữ cảnh shell hiện tại | Lệnh `source` có trạng thái; **không có tiến trình script riêng** |
| `bash file.sh` | Chạy script bằng tiến trình Bash được khởi tạo | Shell cha quan sát mã Bash con |

### 6.1. Hàm dùng `return`, script quyết định `exit`

```bash
check_input() {
    if (( $# != 1 )); then
        printf 'Can dung mot tham so\n' >&2
        return 2
    fi
    return 0
}

if check_input; then
    printf 'OK\n'
else
    status=$?
    printf 'check_input failed: %s\n' "$status" >&2
    # Neu day la buoc bat buoc trong script: exit "$status"
fi
```

Hàm có thể báo lỗi cho **script chứa hàm** qua `return`. Bản thân `return 2` không kết thúc script cha; nếu script còn ghi log thành công rồi kết thúc 0, lỗi của hàm vẫn có thể bị che. Script cần chủ động quyết định trạng thái cuối.

### 6.2. Cẩn trọng khi script được source

Khác với `bash ./library.sh`, `source ./library.sh` chạy nội dung trong **chính shell đang gọi**. Nếu tệp được source chứa `exit 7`, nó có thể làm kết thúc cả shell của người gọi — thường không phải ý định của một file dùng để khai báo hàm.

Vì vậy:

- Tệp **thư viện shell** nên định nghĩa hàm và dùng `return` trong những ngữ cảnh hợp lệ, không tùy tiện `exit`.
- Tệp **entrypoint độc lập** mới chịu trách nhiệm quyết định `exit N`.
- Nếu cần chạy mã bất kỳ trong tiến trình riêng, hãy gọi `bash ./script.sh` thay vì source, sau đó kiểm tra `$?`.

Trong Bash, `return` ở cấp cao nhất chỉ hợp lệ khi đang ở ngữ cảnh được source hoặc ngữ cảnh cho phép; đặt `return` bừa trong script được chạy như chương trình riêng thường gây lỗi sử dụng.

### 6.3. Nhóm lệnh và subshell

Nhóm ngoặc đơn tạo ngữ cảnh subshell trong Bash:

```bash
(
    printf 'Subshell bat dau\n'
    exit 7
)
status=$?
printf 'Shell cha van chay, status=%s\n' "$status"
```

- `exit 7` ở bên trong ngoặc đơn chỉ kết thúc subshell, không đóng terminal Bash cha.

- Ngược lại, nhóm lệnh `{ ...; }` không tự tạo tiến trình shell mới và có thể làm `exit` tác động lên ngữ cảnh script/shell hiện tại.

Phân biệt **cơ chế chạy trong ngữ cảnh nào** trước khi kết luận ai sẽ nhận được mã thoát.

## 7. Mã lỗi của pipeline không luôn là mã lỗi của producer

Một pipeline Bash gồm nhiều công đoạn chạy đồng thời. Theo cấu hình mặc định thường gặp, trạng thái **toàn pipeline** bằng trạng thái của công đoạn cuối, kể cả khi công đoạn đầu thất bại.

```bash
false | true
pipeline_status=$?
printf 'Mac dinh Bash: %s\n' "$pipeline_status"
```

Trong Bash chưa bật `pipefail`, ví dụ thường in **0**. Nếu script sử dụng pipeline để biến đổi hoặc xuất dữ liệu, kết quả 0 này có thể che thất bại ở producer.

### 7.1. Chụp `PIPESTATUS` ngay sau pipeline

```bash
false | true
stages=( "${PIPESTATUS[@]}" )
printf 'Stage 1=%s; Stage 2=%s\n' "${stages[0]}" "${stages[1]}"
```

Mảng đặc biệt `PIPESTATUS` của Bash chứa trạng thái mỗi công đoạn. Sau pipeline trên, kết quả dự kiến là **1** và **0**. Phải sao chép mảng **trước khi chạy `printf` hoặc bất kỳ lệnh nào khác**, bởi việc chạy lệnh mới có thể thay `PIPESTATUS`.

Ví dụ script từ chối dùng dữ liệu nếu một công đoạn quan trọng thất bại:

```bash
#!/usr/bin/env bash

bash -c 'printf "partial\n"; exit 7' | grep 'partial'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 )); then
    printf 'Producer failed: %s\n' "${stages[0]}" >&2
    exit "${stages[0]}"
fi
if (( stages[1] != 0 )); then
    printf 'Filter failed: %s\n' "${stages[1]}" >&2
    exit "${stages[1]}"
fi
exit 0
```

Trong ví dụ, `grep` thấy dữ liệu và có thể trả 0, nhưng producer trả 7; caller của script nhận **7**.

### 7.2. `pipefail` giúp trạng thái chung phản ánh lỗi trong pipeline

```bash
(
    set -o pipefail
    false | true
    pipeline_status=$?
    printf 'Co pipefail: %s\n' "$pipeline_status"
)
```

Khi bật `pipefail`, Bash trả trạng thái của **công đoạn bên phải nhất có mã khác 0**, hoặc 0 nếu mọi công đoạn thành công. Cách này hữu ích khi chỉ cần biết pipeline có lỗi hay không; nếu cần biết *mọi công đoạn nào đã lỗi*, dùng `PIPESTATUS`.

**Không mặc định `pipefail` có ở mọi `/bin/sh`**, hoặc một pipeline có mã khác 0 luôn là dữ liệu nguồn sai: chẳng hạn consumer chủ động đóng pipe sớm có thể khiến producer gặp `SIGPIPE`. Cần hiểu hợp đồng của từng chương trình.

### 7.3. Ghi log và chuyển hướng không tự sửa mã pipeline

```bash
bash -c 'printf "partial\n"; printf "ERROR\n" >&2; exit 7' \
    2> 'producer-errors.log' | grep 'partial'
stages=( "${PIPESTATUS[@]}" )
```

Chuyển stderr của producer vào tệp giúp **giữ stdout sạch**, nhưng không tự làm trạng thái pipeline cuối bằng 7. Mã vẫn phải được kiểm tra và truyền ra script cha khi yêu cầu.

Ví dụ này tạo hoặc ghi đè `producer-errors.log`; chỉ dùng thư mục thử nghiệm và không ghi đè log quan trọng.

## 8. Dọn dẹp và ghi log cuối không được làm mất mã lỗi gốc

Một script thường phải xóa tài nguyên tạm, đóng kết nối hoặc ghi thông tin trước khi kết thúc. Nếu bước dọn dẹp/log xảy ra **sau lệnh thất bại**, trạng thái cuối của script có thể vô tình đổi thành 0 hoặc thành mã của việc dọn dẹp.

### 8.1. Mẫu `trap EXIT` trong Bash

Nội dung của một script độc lập:

```bash
#!/usr/bin/env bash

on_exit() {
    original_status=$?
    printf 'Ket thuc job, exit=%s\n' "$original_status" >&2
    # Co the them thao tac don dep phu hop tai day.
    exit "$original_status"
}

trap on_exit EXIT

bash -c 'exit 7'
child_status=$?
exit "$child_status"
```

Lệnh `trap on_exit EXIT` yêu cầu Bash chạy hàm khi shell chuẩn bị thoát. Bên trong hàm, **lưu `$?` ngay đầu** rồi `exit "$original_status"` để tránh các thao tác chẩn đoán ghi đè mã.

Một số lưu ý:

- Đây là **mẫu Bash**; nếu dùng shell khác phải kiểm tra cú pháp và ngữ nghĩa trap của shell đó.
- Các lệnh dọn dẹp cũng có thể thất bại. Phải quyết định liệu lỗi dọn dẹp có được phép thay thế mã lỗi chính hay chỉ được ghi log bổ sung.
- Tránh thao tác dọn dẹp phá hủy khi chưa xác minh chính xác đường dẫn, quyền sở hữu và phạm vi tài nguyên tạm.
- Trong môi trường có `set -e`, cần thiết kế thêm các trường hợp dọn dẹp lỗi thay vì giả định trap luôn chạy hoàn hảo.

### 8.2. Ưu tiên giữ mã gốc khi đó là hợp đồng

Giả sử producer trả **7** và ghi log sau đó trả **0**. Nếu hợp đồng script yêu cầu “truyền lỗi producer”, kết quả cuối phải là **7**. Nếu script lại trả 0 chỉ vì log thành công, chương trình gọi sẽ hiểu sai rằng tác vụ chính hoàn thành.

Ngược lại, nếu tác vụ chính thành công nhưng bước dọn dẹp **bắt buộc** thất bại, một số ứng dụng cần trả lỗi dọn dẹp. Đây là quyết định thiết kế phải được công bố, không thể suy ra tự động từ cú pháp shell.

## 9. Tiến trình chạy nền: khởi chạy thành công chưa phải hoàn thành thành công

Trong Bash, ký hiệu `&` có thể yêu cầu một lệnh chạy bất đồng bộ. Trạng thái của thao tác **khởi chạy nền** không đồng nghĩa mã thoát cuối cùng của tiến trình nền:

```bash
bash -c 'exit 7' &
child_pid=$!

if wait "$child_pid"; then
    printf 'Background child thanh cong\n'
else
    child_status=$?
    printf 'Background child loi: %s\n' "$child_status" >&2
    # Trong script rieng: exit "$child_status"
fi
```

Trong ví dụ:

- `$!` chứa PID của job/tiến trình chạy nền gần nhất theo ngữ cảnh shell.
- `wait "$child_pid"` chờ tiến trình được chỉ định kết thúc và báo trạng thái mà Bash quan sát.
- Phải lấy trạng thái của `wait` **ngay lúc lệnh hoàn thành**, trước khi chạy lời gọi khác.

Đừng viết `command &; exit 0` rồi coi mọi công việc nền đã hoàn tất: script cha có thể rời đi trước khi job con kết thúc. Nếu một workflow cần chờ **nhiều** job, phải lưu PID của từng job, chờ các job cần thiết và tổng hợp lỗi theo chính sách.

### 9.1. Một lần `wait` không tự chứng minh mọi job thành công

```bash
#!/usr/bin/env bash

bash -c 'exit 0' &
pid_a=$!
bash -c 'exit 7' &
pid_b=$!

if wait "$pid_a"; then
    status_a=0
else
    status_a=$?
fi

if wait "$pid_b"; then
    status_b=0
else
    status_b=$?
fi

printf 'A=%s; B=%s\n' "$status_a" "$status_b" >&2
if (( status_a != 0 )); then exit "$status_a"; fi
if (( status_b != 0 )); then exit "$status_b"; fi
exit 0
```

Script sẽ truyền mã **7** cho caller vì job B thất bại, dù job A thành công. Khi dùng `wait` không có đối số hoặc dùng các cơ chế chờ khác, phải đọc đúng hợp đồng của shell; **không giả định luôn nhận được danh sách mã của từng job**.

### 9.2. `exec` thay thế tiến trình hiện tại

Trong Bash, builtin `exec` có thể thay thế tiến trình shell bằng chương trình đích; sau khi thay thế thành công, mã thoát quan sát bởi caller sẽ đến từ tiến trình đã thay thế.

```bash
#!/usr/bin/env bash

# Trong entrypoint rieng, thay the shell bang chuong trinh con:
exec bash -c 'exit 7'
```

Nếu dùng `exec` để khởi chạy một daemon hoặc chương trình chính, thường **không còn lệnh Bash nào chạy sau `exec` thành công**. Đừng đặt logic bắt mã hoặc dọn dẹp sau `exec` rồi kỳ vọng nó chạy. Cần thiết kế riêng việc quản lý tiến trình, tín hiệu và log của chương trình được thay thế.

## 10. PowerShell: dùng `exit N` để trả mã cho tiến trình gọi

PowerShell có **mã thoát của tiến trình PowerShell** và **trạng thái thao tác trong phiên PowerShell**. Hai khái niệm này khác nhau, nhất là khi script được gọi bằng `pwsh -File` hay được thực thi bên trong phiên PowerShell có sẵn.

Tạo tệp `job.ps1`:

```powershell
param(
    [string]$Mode = 'ok'
)

switch ($Mode) {
    'ok' {
        Write-Output 'Ket qua: OK'
        exit 0
    }
    'fail' {
        [Console]::Error.WriteLine('ERROR: vi du that bai')
        exit 7
    }
    default {
        [Console]::Error.WriteLine("Che do khong ho tro: $Mode")
        exit 2
    }
}
```

Khi chạy thành một tiến trình PowerShell mới bằng **PowerShell 7+**:

```powershell
pwsh -NoProfile -File ./job.ps1 fail
$code = $LASTEXITCODE
Write-Output "Caller nhan ma: $code"
```

Giá trị `$code` dự kiến là **7**, vì tệp `job.ps1` đã gọi `exit 7`. Trên Windows có **Windows PowerShell 5.1**, chương trình khởi chạy thường là `powershell.exe` thay vì `pwsh`:

```powershell
# Chay khi Windows PowerShell co san:
# powershell.exe -NoProfile -File ./job.ps1 fail
# $code = $LASTEXITCODE
```

Đường dẫn `./job.ps1` chỉ hợp lệ nếu tệp đã được tạo và phiên chạy có quyền truy cập. Chính sách chạy script trên Windows có thể ảnh hưởng việc khởi chạy `.ps1`; không nên tùy tiện hạ chính sách bảo mật để bỏ qua lỗi không rõ nguyên nhân.

### 10.1. `-File` và `-Command` không có hợp đồng ngầm hoàn toàn giống nhau

Khi một tiến trình PowerShell được gọi bằng `-File`:

- Nếu script thực hiện `exit N` hợp lệ, tiến trình dùng **N** làm mã thoát theo cơ chế phiên bản/host tương ứng.
- Nếu script kết thúc bình thường mà không có `exit`, trạng thái tiến trình thường là **0**, ngay cả khi có những **non-terminating errors** không buộc script dừng.
- Nếu một lỗi kết thúc không được xử lý chấm dứt việc chạy script, tiến trình thường trả **1**.

Chế độ `-Command` có quy tắc riêng liên quan thành công của câu lệnh cuối hoặc `exit N`; không suy rằng một chuỗi lệnh gọi bằng `-Command` và một file script gọi bằng `-File` luôn trả cùng mã khi không có `exit` tường minh.

**Quy tắc cho tự động hóa:** với chương trình có hợp đồng mã thoát cụ thể, hãy dùng `exit <mã>` có chủ đích trong entrypoint thay vì dựa vào trạng thái ngầm của host.

### 10.2. Khi gọi PowerShell từ Bash

Trên máy có PowerShell 7 và chương trình `pwsh` trong PATH:

```bash
pwsh -NoProfile -File ./job.ps1 fail
status=$?
printf 'Bash nhan ma tu pwsh: %s\n' "$status"
```

Bash nhìn thấy **mã thoát của tiến trình `pwsh`**, không trực tiếp đọc biến `$?` hay `$LASTEXITCODE` **bên trong** PowerShell con. Nếu PowerShell script kết thúc bằng `exit 7`, `status` ở Bash thường là 7.

## 11. PowerShell: `$?` khác `$LASTEXITCODE`

| Biến trong PowerShell | Ý nghĩa |
| --- | --- |
| `$?` | Boolean cho biết thao tác PowerShell gần nhất thành công hay không theo ngữ nghĩa của PowerShell. |
| `$LASTEXITCODE` | Mã thoát của chương trình **native** gần nhất được gọi theo cơ chế hỗ trợ (và các trường hợp script dùng `exit`). |
| `$Error` | Tập hợp error records, **không phải** một mã thoát số nguyên của tiến trình. |

Một cmdlet thành công sau lời gọi native có thể làm `$?` trở thành `$true`, trong khi `$LASTEXITCODE` vẫn giữ mã lỗi của chương trình native trước. Vì vậy, hãy xác định **loại lệnh** đang chạy trước khi chọn biến trạng thái.

### 11.1. Truyền nguyên mã thoát của chương trình native

Trong một tệp PowerShell entrypoint, nếu đường dẫn `$ToolPath` đã được tổ chức xác minh:

```powershell
# Mẫu cấu trúc: chỉ chạy khi $ToolPath đã được gán
# tới executable thật và được tin cậy.
#
# & $ToolPath --version
# $childStatus = $LASTEXITCODE
# if ($childStatus -ne 0) {
#     [Console]::Error.WriteLine("Native tool failed: $childStatus")
#     exit $childStatus
# }
# exit 0
```

Dòng quan trọng là `$childStatus = $LASTEXITCODE` **ngay sau native command**, trước lời gọi native khác. `Write-Output` hoặc `Write-Error` sau đó có thể thay đổi `$?`, nhưng biến `$childStatus` vẫn giữ mã đã chụp.

Trong PowerShell 7 có những cấu hình điều khiển cách mã thoát native được phản ánh thành lỗi PowerShell, ví dụ `$PSNativeCommandUseErrorActionPreference` ở các bản hỗ trợ. Cần kiểm tra phiên bản và chính sách; **đừng giả định một chương trình native trả mã 7 sẽ luôn tự ném ngoại lệ cho `catch` ở mọi PowerShell**.

### 11.2. Cmdlet lỗi: `-ErrorAction Stop`, `try/catch` và `exit`

Ví dụ tệp `read-input.ps1`:

```powershell
param(
    [string]$InputPath = './input.txt'
)

try {
    $content = Get-Content -LiteralPath $InputPath -ErrorAction Stop
    $content | Write-Output
    exit 0
}
catch {
    [Console]::Error.WriteLine(
        "Khong doc duoc input: $($_.Exception.Message)"
    )
    exit 3
}
```

Với cmdlet có hỗ trợ `-ErrorAction`, tùy chọn `Stop` yêu cầu lỗi không kết thúc liên quan được xử lý như lỗi kết thúc để `catch` bắt. Như vậy script dùng mã 3 cho lỗi đọc tệp, thay vì chỉ có một error record trên màn hình rồi tiếp tục như thể tác vụ thành công.

**Giới hạn:** nếu dữ liệu nguồn có định dạng khác dự kiến, đọc được file chưa chứng minh đã xử lý đúng nghiệp vụ. Việc trả 0 chỉ nên xảy ra sau khi **mọi bước bắt buộc** đã hoàn thành và được kiểm tra.

### 11.3. Khi xử lý lỗi, `throw` và `exit N` không cùng mục đích

- `throw` báo lỗi kết thúc trong PowerShell, hữu ích cho luồng gọi hàm và `try/catch`. Khi không được xử lý và làm tiến trình `pwsh -File` kết thúc, mã tiến trình thường là 1.

- `exit N` trong script/entrypoint chỉ định **mã thoát mong muốn** cho bên gọi; nó đặc biệt hữu ích khi quy trình cần phân biệt lỗi 2, 3, 7.

- `Write-Error` theo mặc định thường là **non-terminating error**; chỉ ghi một error record không đảm bảo `pwsh -File` sẽ trả một mã khác 0 như hợp đồng mà CI đang mong đợi.

Phải quyết định xem lớp xử lý có **trả lỗi cho caller PowerShell** để caller quyết định, hay entrypoint có trách nhiệm **quy đổi lỗi thành exit code cho tiến trình ngoài**. Không tự `exit` ở mọi hàm thư viện: một `exit` có thể chấm dứt phạm vi chạy rộng hơn caller mong muốn.

## 12. Windows `cmd.exe` và batch: dùng `exit /b N`

Windows batch file `.bat`/`.cmd` có cú pháp và cơ chế điều khiển khác Bash/PowerShell. Khi muốn trả mã từ **tệp batch** về cho môi trường gọi, thường dùng:

```bat
@echo off
rem Noi dung tep job.cmd:
if "%~1"=="ok" (
    echo Ket qua: OK
    exit /b 0
)

echo ERROR: vi du that bai 1>&2
exit /b 7
```

- `exit /b 7` kết thúc ngữ cảnh batch và trả mã **7** cho caller (hoặc trở về theo cơ chế `CALL`).

- `exit 7` không có `/b` có thể **kết thúc cả tiến trình cmd.exe**, chứ không chỉ trở về từ tệp batch. Đây là khác biệt quan trọng nếu tệp được chạy trong một phiên cmd có sẵn.

- `%~1` là đối số vị trí thứ nhất của batch với quy tắc loại dấu nháy bao quanh theo cú pháp batch; nó không phải `$1` trong Bash hay `param(...)` của PowerShell.

### 12.1. Batch cha dùng `CALL` và chụp `ERRORLEVEL`

Giả sử tệp `caller.cmd` có nội dung:

```bat
@echo off
call job.cmd fail
set "JOB_STATUS=%ERRORLEVEL%"
echo Child returned %JOB_STATUS%
exit /b %JOB_STATUS%
```

Với ví dụ này, `CALL` cho phép batch cha tiếp tục sau khi `job.cmd` kết thúc; `%ERRORLEVEL%` đọc trạng thái của lệnh trước và được lưu vào `JOB_STATUS`. Câu `exit /b %JOB_STATUS%` truyền trạng thái đó ra caller của batch cha.

Trong batch, **mở rộng `%VARIABLE%` trong khối dấu ngoặc có thể xảy ra trước lúc từng lệnh được thực thi**. Vì vậy ví dụ trên cố ý viết các bước **ngoài một khối ngoặc chung**. Nếu cần xử lý trong khối, phải hiểu delayed expansion và cơ chế biến của `cmd.exe`, tránh đọc giá trị cũ.

### 12.2. `if errorlevel N` không có nghĩa “bằng N”

Trong batch thông dụng, `if errorlevel 1` thường kiểm tra **mã lỗi lớn hơn hoặc bằng 1**, không phải chỉ đúng 1:

```bat
rem Sau khi da co JOB_STATUS:
if errorlevel 1 echo Da gap mot ma loi >= 1
```

Để so sánh một mã cụ thể, dùng dữ liệu đã chụp và cú pháp so sánh phù hợp. Đặc biệt, đừng chuyển nguyên logic `if errorlevel` sang Bash hoặc PowerShell: cả tên biến lẫn quy tắc so sánh đều khác.

## 13. Chương trình gọi và CI: thất bại phải đi qua mọi lớp

Trong một pipeline tự động hóa, một chương trình có thể được bọc bởi nhiều lớp:

```mermaid
flowchart TD
    CI["Bộ chạy CI / lịch tác vụ"] --> W["Wrapper script"]
    W --> C["Chương trình con"]
    C -->|"mã lỗi 7"| W
    W -->|"phải chọn mã cuối"| CI
    CI --> R{"Đánh giá trạng thái bước"}
    R -->|"Khác 0"| E["Đánh dấu thất bại / chặn bước sau"]
    R -->|"0"| S["Tiếp tục theo cấu hình"]
```

Nếu chương trình con trả 7 nhưng wrapper ghi log rồi kết thúc 0, bộ chạy CI thường chỉ quan sát **0 của wrapper**, không còn biết lỗi gốc. Vì thế hợp đồng mã thoát phải được bảo toàn ở **từng lớp**.

### 13.1. Mẫu wrapper Bash trả lỗi gốc

Ví dụ là nội dung script `ci-wrapper.sh`, giả định `job.sh` ở phần 3 đã được tạo:

```bash
#!/usr/bin/env bash

if bash ./job.sh fail; then
    printf 'Job thanh cong\n' >&2
    exit 0
else
    job_status=$?
    printf 'Job that bai, ma=%s\n' "$job_status" >&2
    exit "$job_status"
fi
```

Khi chạy `bash ./ci-wrapper.sh`, caller nhận mã **7**, vì wrapper **không biến kết quả của lệnh ghi log thành kết quả của job**.

Nếu wrapper có nhiều bước bắt buộc, cần quyết định mã nào được ưu tiên: lỗi đầu tiên, lỗi cuối cùng, hay một mã tổng hợp riêng. Dù chọn cách nào, phải tránh kết thúc 0 khi quy trình thực tế thất bại, trừ khi chính sách đã cho phép bỏ qua lỗi đó.

### 13.2. `tee` và `|| true` có thể làm sai trạng thái báo cho CI

Một mẫu dễ mắc lỗi:

```bash
# Đoạn phản diện, không dùng để kết luận job thành công:
# bash ./job.sh fail 2>&1 | tee job.log
# printf 'Da luu log\n'
```

Khi Bash chưa bật `pipefail`, pipeline thường trả mã của `tee`; nếu `tee` thành công, mã 7 của job có thể bị che. Câu `printf` sau đó lại có thể đổi `$?` một lần nữa.

Mẫu kiểm soát từng công đoạn, đặt **trong một script riêng**:

```bash
#!/usr/bin/env bash

bash ./job.sh fail 2>&1 | tee 'job.log'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 )); then
    printf 'Job failed: %s\n' "${stages[0]}" >&2
    exit "${stages[0]}"
fi

if (( stages[1] != 0 )); then
    printf 'Log writer failed: %s\n' "${stages[1]}" >&2
    exit "${stages[1]}"
fi

exit 0
```

Đoạn này kiểm tra **cả job và `tee`**; nếu job lỗi, truyền mã job, nếu job thành công mà ghi log lỗi, truyền mã lỗi ghi log. Nó minh họa chính sách **ưu tiên lỗi job**. Một workflow khác có thể lựa chọn ưu tiên khác, nhưng cần nêu rõ.

Việc dùng `2>&1` làm log tổng hợp có thể khiến **dữ liệu kết quả và thông điệp lỗi trộn lẫn**; nếu downstream cần JSON/CSV sạch, phải thiết kế riêng đường truyền dữ liệu và log. `tee 'job.log'` cũng có thể **tạo hoặc ghi đè tệp**: không thử với log quan trọng chưa sao lưu.

### 13.3. Chú ý với chuỗi ghép điều kiện

```bash
# Ví dụ che lỗi vì lệnh thông báo thành công:
bash -c 'exit 7' && printf 'OK\n' || printf 'FAILED\n'
printf 'Trang thai sau cung: %s\n' "$?"
```

`printf 'FAILED\n'` thường thành công và trả 0. Vì vậy `$?` ở câu cuối không còn mô tả thất bại của Bash con. Mẫu này không tự động bảo đảm CI nhận mã 7. Khi cần bảo toàn lỗi, lưu nó vào biến và dùng `exit "$status"` trong entrypoint.

### 13.4. Không chỉ quan tâm mã thoát: kiểm tra tính đầy đủ kết quả

Một producer có thể ghi một phần CSV/JSON vào tệp trước khi thất bại. Nếu wrapper chỉ nhìn thấy tệp **không rỗng** rồi công bố nó, dữ liệu có thể không đầy đủ. Khi cần phát hành artifact:

1. Ghi vào **staging** trong phạm vi có quyền và tên được kiểm soát.
2. Kiểm tra mã thoát của mọi bước bắt buộc, kể cả pipeline producer/filter.
3. Kiểm tra nội dung, định dạng và tính toàn vẹn phù hợp với tác vụ.
4. Chỉ sau đó mới chuyển dữ liệu sang vị trí công bố theo cơ chế an toàn.

Mã thoát là điều kiện cần của một hợp đồng tự động hóa, nhưng không thay thế kiểm tra dữ liệu và quyền truy cập.

## 14. Kiểm thử caller: quan sát **mã**, không chỉ văn bản

Một bài kiểm tra tốt phải kiểm tra cả **đầu ra** lẫn **mã thoát thực tế mà chương trình gọi nhận**. Đối với `job.sh` ở phần 3, có thể kiểm tra độc lập các chế độ:

```bash
for mode in ok fail unknown; do
    if bash ./job.sh "$mode"; then
        status=0
    else
        status=$?
    fi
    printf 'Mode=%s; status=%s\n' "$mode" "$status"
done
```

Kết quả mã dự kiến:

| Lời gọi | Mã được Bash cha nhận |
| --- | --- |
| `bash ./job.sh ok` | `0` |
| `bash ./job.sh fail` | `7` |
| `bash ./job.sh unknown` | `2` |
| `bash ./job.sh` | `2` |

Lưu ý vòng lặp ví dụ chưa gọi trường hợp thiếu tham số; dòng cuối của bảng có thể kiểm tra riêng.

### 14.1. Kiểm thử đầu ra và lỗi độc lập

Trong thư mục bài tập:

```bash
bash ./job.sh fail > 'job-stdout.log' 2> 'job-stderr.log'
status=$?
printf 'Ma sau chuyen huong: %s\n' "$status"
```

Mã vẫn dự kiến là **7**: chuyển stdout/stderr sang tệp không tự đổi mã thoát. Tuy nhiên, nếu bước **thiết lập chuyển hướng** thất bại vì quyền hoặc đường dẫn không hợp lệ, script có thể **không được chạy**, và mã quan sát có thể đến từ lỗi chuyển hướng thay vì lỗi nghiệp vụ của `job.sh`.

Vì `>`/`2>` tạo hoặc cắt ngắn tệp, chỉ dùng file log bài tập, không ghi đè dữ liệu thật.

### 14.2. Kiểm thử PowerShell từ một tiến trình cha

Khi `pwsh` và tệp `job.ps1` đã có:

```powershell
pwsh -NoProfile -File ./job.ps1 ok
$okCode = $LASTEXITCODE

pwsh -NoProfile -File ./job.ps1 fail
$failCode = $LASTEXITCODE

Write-Output "OK=$okCode; FAIL=$failCode"
```

Kết quả dự kiến là **OK=0; FAIL=7**. Không kiểm tra bằng việc chỉ nhìn thấy chữ `ERROR`: câu log có thể được in ra nhưng entrypoint vẫn kết thúc thành công nếu nó không chủ động báo lỗi.

## 15. Bảng chẩn đoán lỗi truyền mã thoát

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Job con lỗi nhưng wrapper báo mã 0 | Wrapper ghi log hoặc chạy lệnh thành công sau job | Lưu mã ngay sau job; kết thúc bằng `exit "$status"`. |
| `$?` của Bash không còn là mã cần tìm | Đã chạy một lệnh khác sau công đoạn cần kiểm tra | Chụp trạng thái ngay, hoặc dùng `if command; then ... else ...`. |
| Dùng `if ! command` nhưng mất mã gốc | Toán tử `!` đã đảo trạng thái | Dùng `if command; then ... else status=$?; ... fi`. |
| Hàm trả mã khác 0 nhưng script vẫn báo 0 | `return` chỉ trả về caller trong script, không kết thúc script | Script phải kiểm tra kết quả hàm và quyết định `exit`. |
| Cả terminal bị đóng khi dùng script thư viện | Tệp được `source` có câu `exit` | Phân biệt script độc lập với file dùng để source; ưu tiên `return` trong hàm. |
| Pipeline báo 0 dù producer lỗi | Bash mặc định dựa vào công đoạn cuối | Dùng `pipefail` hoặc chụp `PIPESTATUS`. |
| Thêm `tee` khiến CI báo thành công | `tee` trả 0 và che lỗi job | Chụp trạng thái từng công đoạn và chọn mã cuối. |
| Script có `trap` nhưng mã thoát biến thành 0 | Mã lỗi gốc không được lưu hoặc lệnh dọn dẹp tự đổi trạng thái | Chụp `$?` đầu trap; dùng `exit "$original_status"` khi hợp đồng yêu cầu. |
| Lệnh chạy nền lỗi nhưng script báo 0 | Chỉ kiểm tra việc khởi chạy, không chờ tiến trình | Lưu PID và kiểm tra `wait "$pid"`. |
| `Write-Error` xuất hiện nhưng `pwsh -File` báo 0 | Lỗi PowerShell không kết thúc, entrypoint vẫn hoàn thành | Dùng `-ErrorAction Stop`/`try-catch` hoặc `exit N` tường minh. |
| `$LASTEXITCODE` có vẻ cũ | Vừa chạy cmdlet PowerShell chứ không phải native command mới | Chụp sau native command cần kiểm tra. |
| Batch cha không truyền đúng mã | Không `CALL` đúng ngữ cảnh, đọc `ERRORLEVEL` quá muộn hoặc trong khối bị mở rộng sớm | Dùng `CALL`, lưu trạng thái ngay và `exit /b N`. |
| Bên ngoài báo không chạy được script | Script lỗi đường dẫn, shebang, quyền thực thi hoặc thiết lập redirect | Phân biệt lỗi **khởi chạy** với mã ứng dụng trả khi đã chạy. |

### 15.1. Câu hỏi cần trả lời trước khi sửa lỗi

1. **Bên gọi là ai?** Bash, PowerShell, `cmd.exe`, service manager hay CI runner?
2. **Script chạy trong tiến trình riêng hay chung scope?** Dùng `bash script.sh`, `source`, `pwsh -File` hay một lời gọi khác?
3. **Lệnh con nào thực sự thất bại?** Mã của nó là bao nhiêu, có diễn giải riêng theo ứng dụng không?
4. **Giữa lệnh lỗi và chỗ đọc trạng thái có lệnh nào khác chạy chưa?**
5. **Có pipeline, logging bằng `tee`, tiến trình nền hoặc trap dọn dẹp không?**
6. **Script muốn giữ nguyên mã con hay ánh xạ thành mã riêng?** Bên gọi hiểu quy ước đó chưa?
7. **Đầu ra đã đầy đủ chưa?** Có thể tồn tại dữ liệu một phần dù script kết thúc lỗi không?

Phân tích **mã thoát và luồng stderr** song song: stderr có thể cung cấp nguyên nhân, còn mã thoát là tín hiệu điều khiển. Không dựa hoàn toàn vào một trong hai để suy ra tình trạng nghiệp vụ.

## 16. Bài tập tự kiểm tra và đáp án

### Bài tập A — Lỗi biến thành thành công

Giả sử mã sau nằm trong một script Bash:

```bash
bash -c 'exit 7'
printf 'Da ghi log\n'
exit
```

**Câu hỏi:** bên gọi có chắc nhận 7 không?

**Đáp án:** không. `printf` thường trả 0, vì vậy `exit` không tham số có thể truyền 0. Sửa bằng cách lưu `status=$?` ngay sau Bash con, rồi `exit "$status"` sau khi ghi log.

### Bài tập B — `return` và `exit` khác nhau

```bash
check() {
    return 3
}

check
printf 'Van chay tiep\n'
```

**Đáp án:** `return 3` kết thúc hàm, không tự làm toàn bộ script thoát mã 3. Nếu script kết thúc ngay sau `printf`, mã cuối có thể là 0. Caller của script chỉ nhận lỗi nếu script kiểm tra kết quả `check` và truyền ra bằng `exit` hoặc kết thúc với trạng thái lỗi theo thiết kế.

### Bài tập C — Điều kiện có dấu `!`

```bash
if ! bash -c 'exit 7'; then
    status=$?
    printf 'status=%s\n' "$status"
fi
```

**Đáp án:** trong nhánh này, `status` thường là **0** do `!` đã đảo trạng thái 7 thành thành công. Muốn lấy **7**, viết `if bash -c 'exit 7'; then ... else status=$?; ... fi`.

### Bài tập D — Pipeline che lỗi producer

```bash
false | true
status=$?
printf 'Pipeline=%s\n' "$status"
```

**Đáp án:** trong Bash mặc định chưa bật `pipefail`, thường là **0** vì `true` là công đoạn cuối. Nếu bật `pipefail`, pipeline trả **1**. Để quan sát cả hai mã, chụp `PIPESTATUS` ngay sau pipeline.

### Bài tập E — Mã của `tee` hay của job?

Một script chạy job lỗi mã 7 rồi nối stdout/stderr qua `tee` thành công. Nếu chỉ lấy `$?` của pipeline với Bash mặc định, có thể nhận mã nào?

**Đáp án:** có thể nhận **0** của `tee`. Phải chụp `PIPESTATUS`; lựa chọn mã cuối dựa trên chính sách, chẳng hạn ưu tiên mã job nếu khác 0, rồi xét mã `tee`.

### Bài tập F — Job chạy nền

```bash
bash -c 'exit 7' &
pid=$!
wait "$pid"
status=$?
printf 'Background status=%s\n' "$status"
```

**Đáp án:** dự kiến **7**. Điểm quan trọng là `wait "$pid"` quan sát trạng thái tiến trình nền; riêng dấu `&` không truyền mã hoàn thành của job cho script cha một cách tự động.

### Bài tập G — PowerShell non-terminating error

Một script `job.ps1` chạy `Write-Error 'bad input'` rồi tiếp tục hoàn thành mà không `exit` tường minh. Có thể dựa vào thông báo đỏ để bảo đảm `pwsh -File` trả mã khác 0 không?

**Đáp án:** không. Lỗi PowerShell không kết thúc có thể cho phép script chạy tiếp và kết thúc bình thường. Với hợp đồng lỗi rõ ràng, dùng `-ErrorAction Stop`/`try-catch` hoặc xác định `exit N` tại entrypoint.

### Bài tập H — Native command trong PowerShell

Một chương trình native trả mã 7, sau đó `Write-Output` thành công. Để truyền đúng mã 7 cho chương trình gọi PowerShell, nên làm gì?

**Đáp án:** chụp `$childStatus = $LASTEXITCODE` **ngay sau native command**, rồi trong script entrypoint dùng `exit $childStatus` khi cần giữ mã. Không dùng `$?` sau `Write-Output` thay cho mã native.

### Bài tập I — Batch trả về caller

Một tệp `job.cmd` được một batch cha gọi bằng `CALL`. Muốn kết thúc job với mã 7 nhưng không đóng cả phiên `cmd.exe` đang chạy, nên dùng gì?

**Đáp án:** dùng `exit /b 7`. Batch cha lưu `%ERRORLEVEL%` ngay sau `CALL` rồi truyền tiếp bằng `exit /b %JOB_STATUS%` khi đó là hợp đồng của nó.

### Bài tập J — Mã đúng nhưng dữ liệu chưa đầy đủ

Một bước xuất dữ liệu ghi ra 30% báo cáo rồi trả mã 7. Bộ lọc sau đó xử lý được 30% dữ liệu và trả 0. Có nên phát hành tệp kết quả vì nó không rỗng?

**Đáp án:** không. Cần kiểm tra trạng thái của producer và mọi bước bắt buộc trước khi công bố. Dùng staging và xác minh tính đầy đủ/định dạng; không suy thành công chỉ từ dữ liệu đã tồn tại hoặc trạng thái bộ lọc cuối.

## 17. Checklist thiết kế truyền mã thoát đáng tin cậy

- **Hợp đồng rõ ràng:** mã 0 nghĩa gì, mã khác 0 được phân loại thế nào, trường hợp không có kết quả có phải lỗi không?
- **Ranh giới tiến trình:** script được chạy độc lập, source, trong subshell, bằng `exec` hay chạy nền? Ai sẽ nhận mã cuối?
- **Bash:** có lưu `$?` ngay sau lệnh bắt buộc? Có dùng `exit "$status"` sau log/dọn dẹp khi cần?
- **Hàm:** `return N` có được script cha kiểm tra và chuyển thành mã thoát cuối nếu là bước bắt buộc?
- **Pipeline:** đã xử lý `PIPESTATUS` hoặc `pipefail` và không để `tee` che mã job?
- **Dọn dẹp:** `trap EXIT` có giữ mã chính theo đúng hợp đồng, đồng thời kiểm soát lỗi cleanup?
- **Tiến trình nền:** đã lưu PID và `wait` các job cần hoàn tất trước khi quyết định mã của script?
- **PowerShell:** có phân biệt `$?`, `$LASTEXITCODE`, non-terminating error và `exit N`?
- **Windows batch:** có dùng `exit /b` và chụp `ERRORLEVEL` ở đúng thời điểm, đúng ngữ cảnh `CALL`?
- **CI/ứng dụng gọi:** wrapper có trả đúng mã thay vì biến lỗi thành 0 sau khi ghi log hoặc chạy lệnh thành công?
- **Dữ liệu và bảo mật:** stdout có giữ đúng hợp đồng dữ liệu, stderr có bị bỏ qua hoặc lộ thông tin nhạy cảm, kết quả có được kiểm tra đầy đủ trước khi công bố?
- **Kiểm thử:** đã thử trường hợp thành công, thiếu đối số, lỗi lệnh con, pipeline lỗi, dọn dẹp, và caller thật trên hệ điều hành đích?

**Kết luận:** một script chỉ thực sự truyền lỗi ra ngoài khi **tiến trình hoặc môi trường gọi quan sát được mã thoát phù hợp với kết quả xử lý**. Trong Bash, cần phân biệt `return` với `exit`, lưu `$?` ngay lúc cần và kiểm tra pipeline/job nền. Trong PowerShell, phải phân biệt trạng thái Boolean `$?` với mã native `$LASTEXITCODE` và chủ động `exit N` ở entrypoint; trong batch, dùng `exit /b N`. Khi giữ đúng mã qua mọi lớp wrapper và không đánh đồng stdout/stderr với trạng thái, công việc tự động hóa có thể báo lỗi chính xác, ngăn bước sau chạy sai và dễ kiểm chứng hơn.
