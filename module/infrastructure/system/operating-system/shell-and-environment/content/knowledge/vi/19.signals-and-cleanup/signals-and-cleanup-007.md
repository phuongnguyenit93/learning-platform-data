# Hủy cả nhóm công việc thay vì chỉ một tiến trình

Một script Bash chạy chương trình `build`, và `build` lại khởi động bộ biên dịch, trình kiểm thử, bộ ghi log hoặc những tiến trình con khác. Khi muốn hủy công việc, bạn gửi `SIGTERM` tới PID của `build`. Tiến trình `build` có thể kết thúc nhưng các tiến trình khác vẫn chạy, tiếp tục ghi file, giữ pipe mở hoặc chiếm CPU. Ngược lại, nếu gửi tín hiệu tới **một process group không được xác minh**, bạn có thể vô tình kết thúc cả shell điều khiển hoặc những công việc không liên quan.

Bài thuộc chương **Tín hiệu và dọn dẹp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta sẽ phân biệt **PID, cây tiến trình, process group (PGID), session (SID)**, hiểu cách Bash/Unix gửi tín hiệu đến **cả nhóm** thay vì chỉ **một PID**, thiết kế cleanup có chủ sở hữu và thời hạn, thu mã thoát với `wait`, rồi đối chiếu với PowerShell, Windows CMD và cơ chế quản lý công việc của CI/container. Mục tiêu là tự động hóa an toàn và dễ kiểm tra, không biến thao tác hủy job thành một lệnh `kill` thiếu kiểm soát.

> **Quy tắc an toàn đầu tiên:** không gửi tín hiệu đến PGID tùy ý, PGID của shell hiện tại hoặc PID/PGID lấy từ file cũ chưa xác minh. Những ví dụ gửi tín hiệu tới **nhóm** bên dưới là cú pháp có điều kiện, **không phải lệnh để sao chép chạy trực tiếp trên hệ thống đang có tác vụ quan trọng**.

## 1. Vì sao `kill PID` đôi khi không hủy hết một công việc?

Một tác vụ “logic” có thể được thực hiện bởi **nhiều tiến trình**:

```mermaid
flowchart TD
    S["Bash điều phối"] --> B["build.sh (PID A)"]
    B --> C["compiler (PID B)"]
    B --> T["test runner (PID C)"]
    T --> W["worker (PID D)"]
    B --> L["logger (PID E)"]
```

Nếu chỉ gửi tín hiệu tới `PID A`, điều gì xảy ra với `B`, `C`, `D`, `E`?

- Một số chương trình **chủ động chuyển tiếp tín hiệu** và chờ con kết thúc.
- Một số chương trình không chuyển tiếp; các child có thể **tiếp tục chạy** sau khi parent chết.
- Một số child có handler riêng, bỏ qua `SIGTERM`, hoặc đã tách sang session/process group khác.
- Một pipeline có thể có **nhiều tiến trình ngang hàng** do shell tạo; kill một thành phần không đồng nghĩa kill toàn pipeline.
- Khi đầu đọc pipe kết thúc, đầu ghi có thể nhận `SIGPIPE`/`EPIPE`, nhưng không phải chương trình nào cũng sẽ dừng ngay.

Vì vậy, cần xác định **ranh giới của cả công việc** trước khi quyết định cách hủy. Trong Unix-like, process group thường là một cơ chế phù hợp; nhưng nó **không hoàn toàn trùng với cây tiến trình**.

### 1.1. `kill` gửi tín hiệu, không nhất thiết “giết ngay”

Trong Bash/Linux, `kill` là lệnh gửi **signal**. Ví dụ:

```bash
# Chỉ minh họa cú pháp; pid phải là tiến trình bạn sở hữu và đã xác minh
kill -TERM "$pid"
```

`SIGTERM` là yêu cầu kết thúc có thể được tiến trình xử lý, chặn tạm thời hoặc bỏ qua tùy cơ chế ứng dụng. Lệnh gửi tín hiệu thành công **không chứng minh** tiến trình đã đóng file, flush dữ liệu, dừng child hoặc thoát.

Một tác vụ đã được dừng bằng `SIGSTOP`/`SIGTSTP` có thể cần `SIGCONT` để tiếp tục xử lý tín hiệu/cleanup. Khi buộc kết thúc bằng `SIGKILL`, ứng dụng không thể chạy trap hoặc handler để dọn tài nguyên; dữ liệu dở dang vẫn có thể tồn tại.

### 1.2. Khi nào không cần gửi tín hiệu tới nhóm?

Nếu chương trình **một tiến trình**, không tạo worker khác, và bạn đã có quyền sở hữu trực tiếp, `kill -TERM "$pid"` kết hợp chờ kết quả có thể đủ. Nếu chương trình cung cấp API dừng rõ ràng hoặc chạy trong service manager, nên dùng **API stop** của manager thay vì tự gửi tín hiệu cho nhóm hệ điều hành.

**Không chọn “kill cả nhóm” chỉ vì đó có vẻ là thao tác mạnh hơn.** Nhóm sai có phạm vi ảnh hưởng lớn hơn một PID sai.

## 2. Phân biệt PID, PPID, PGID, SID và công việc của shell

| Định danh | Mô tả | Vai trò trong hủy công việc |
| --- | --- | --- |
| **PID** | ID một process tại một thời điểm. | Tín hiệu gửi tới PID ảnh hưởng process tương ứng. |
| **PPID** | PID của process cha tại thời điểm quan sát. | Giúp nhìn quan hệ parent/child, **không tự cung cấp phạm vi tín hiệu cho cả cây**. |
| **PGID** | ID process group, gồm một hoặc nhiều process. | Trên POSIX, có thể gửi signal tới **mọi thành viên process group** bằng ID âm. |
| **SID** | ID của một session, có thể chứa nhiều process group. | Giúp hiểu controlling terminal/session, **không có nghĩa `kill -TERM SID` là hủy toàn session**. |
| **Job ID** | Ví dụ `%1`, do Bash tương tác cấp cho một job. | Dùng với `jobs`, `fg`, `bg` và một số dạng `kill` của shell; không phải PGID toàn hệ thống. |
| **Cgroup** (Linux) | Nhóm tài nguyên/process do kernel và manager quản lý. | Có thể phù hợp hơn khi muốn quản lý cả cây/job kể cả process đổi PGID, theo chính sách nền tảng. |

**Cây tiến trình** và **process group** không đồng nghĩa:

- Một process group có thể chứa nhiều process do shell tạo thành một pipeline.
- Child thông thường kế thừa PGID của parent khi được tạo, trừ khi chương trình/shell chuyển group.
- Một child hoặc grandchild có thể gọi `setsid()`/`setpgid()` theo điều kiện cho phép để **rời process group gốc**.
- Parent chết, child có thể được **reparent**; PPID thay đổi, còn PGID có thể giữ nguyên.
- Một session có thể chứa **nhiều process group**, nên PGID và SID không thay thế nhau.

```mermaid
flowchart LR
    S["Session SID=500"] --> G1["PGID=500<br/>shell / điều phối"]
    S --> G2["PGID=620<br/>pipeline A"]
    S --> G3["PGID=710<br/>job B"]
    G2 --> P1["PID 620"]
    G2 --> P2["PID 621"]
    G3 --> P3["PID 710"]
    G3 --> P4["PID 711"]
```

Các số ở sơ đồ chỉ minh họa. Process group không phải cơ chế chống tác động ra filesystem/network và không tạo một sandbox bảo mật.

### 2.1. Job Bash thường là một pipeline, không phải một PID

Trong Bash tương tác **có job control**, một pipeline như:

```bash
sleep 5 | cat > /dev/null &
```

có thể được shell quản lý như **một job** gồm hai process, thường được đưa vào **một process group**. `$!` với pipeline nền thường trỏ tới PID của **phần cuối** theo quy tắc Bash; không phải danh sách mọi thành viên và không chắc bằng PGID.

**Không dùng `$!` như thể nó luôn chính là PGID của mọi loại pipeline.** Hãy tra PGID nếu cần, và chỉ sử dụng khi việc nhóm đã được thiết kế rõ ràng.

## 3. Đích tín hiệu: PID dương và PGID âm

Trên Unix-like/POSIX, đối số ID của cơ chế `kill` có ý nghĩa quan trọng:

| Cách định địa chỉ | Phạm vi thông thường | Rủi ro cần tránh |
| --- | --- | --- |
| PID dương, ví dụ `1234` | Một process có PID tương ứng. | Child khác vẫn có thể chạy; PID có thể tái sử dụng. |
| Giá trị âm `-PGID`, ví dụ `-620` | **Mọi process trong group có PGID 620** khi kernel xử lý tín hiệu. | Có thể gửi tín hiệu cho **chính shell** hoặc process không liên quan nếu group sai. |
| `0` (đặc biệt) | Nhóm process hiện tại theo ngữ nghĩa hệ điều hành. | Dễ tác động chính caller và các process cùng group; **không dùng như lệnh hủy job tổng quát**. |
| `-1` (đặc biệt) | Phạm vi process rất rộng theo quy tắc và quyền hệ thống. | **Rất nguy hiểm; tuyệt đối không dùng để thử nghiệm**. |

Với Bash builtin `kill`, cú pháp gửi `SIGTERM` tới một PGID **đã xác minh**:

```bash
# CÚ PHÁP THAM KHẢO, KHÔNG CHẠY VỚI PGID CHƯA KIỂM TRA
kill -TERM -- "-$pgid"
```

Ở đây:

- `-TERM` chọn tín hiệu `SIGTERM`.
- `--` kết thúc phân tích option (đối với Bash và các tiện ích hỗ trợ), để ID âm không bị hiểu nhầm là option.
- `-"$pgid"` tạo một **đối số âm**; biến `pgid` phải là số nguyên dương hợp lệ **lớn hơn `1`**. Nếu `pgid=1` thì đối số thành `-1`, có ý nghĩa đặc biệt nguy hiểm trong cơ chế `kill`, không phải một nhóm công việc thông thường.
- Kernel gửi tín hiệu đến **các thành viên hiện có của process group**; không gửi tới các process đã chuyển sang group khác.
- Gửi tín hiệu thành công không đồng nghĩa mọi thành viên đã dừng; vẫn cần quan sát và chính sách chờ.

**Đặc biệt không thay bằng** `kill -TERM -- 0` hoặc một PGID trùng group của shell điều phối. Nếu shell nằm trong group đích, nó cũng có thể tự nhận tín hiệu, làm gián đoạn trap và việc thu mã thoát.

### 3.1. PGID âm khác việc viết nhiều PID

Khi truyền:

```bash
kill -TERM "$pid_a" "$pid_b"
```

bạn nhắm vào **hai process cụ thể**. Với:

```bash
kill -TERM -- "-$pgid"
```

bạn nhắm vào **mọi process hiện có** trong group; số lượng có thể lớn hơn hoặc nhỏ hơn hai, và không phụ thuộc riêng vào quan hệ cha–con. `kill` không tự đợi kết quả và không tự đảm bảo một process bị kill sẽ dừng những child đã rời group.

### 3.2. Chú ý các biến thể của tiện ích `kill`

Bash có builtin `kill`, nhưng cũng có chương trình ngoài `/bin/kill` trên một số hệ. Chi tiết cú pháp hiển thị và tính năng mở rộng có thể khác giữa Bash, GNU, BSD và môi trường POSIX. Dấu `--` là cách rõ ràng trong **Bash** cho trường hợp ID âm; với hệ khác, xem tài liệu/`help kill` trước khi thao tác.

Ví dụ chỉ tra cứu:

```bash
type -a kill
help kill
```

Không dùng việc công cụ chấp nhận cú pháp làm bằng chứng rằng PGID đầu vào là mục tiêu hợp lệ.

## 4. Quan sát đúng group trước khi hủy

Ở nhiều hệ Unix-like có `ps`, các cột sau giúp phân biệt process và group:

```bash
# Ví dụ quan sát, chỉ sử dụng với pid đang thuộc job bạn theo dõi
ps -o pid,ppid,pgid,sid,stat,command -p "$pid"
```

Các cột:

- `PID`: process đang quan sát.
- `PPID`: cha trực tiếp ở thời điểm lấy mẫu.
- `PGID`: group mà process hiện đang thuộc.
- `SID`: session liên quan.
- `STAT`: trạng thái thực thi (có thể gồm running, sleeping, stopped, zombie).
- `COMMAND`: thông tin lệnh/tiến trình phục vụ chẩn đoán, **không phải danh tính chống giả mạo**.

`ps` có những khác biệt giữa Linux, BSD/macOS và bản tối giản. Nếu field không được hỗ trợ, phải kiểm tra tài liệu trên host. **Không tự đoán PGID từ PID, PPID hoặc tên lệnh.**

### 4.1. Lấy PGID và kiểm tra cú pháp an toàn trong Bash

Đoạn sau **chỉ in** thông tin chẩn đoán; không gửi tín hiệu:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s <owned-child-pid>\n' "$0" >&2
  exit 2
fi

target_pid=$1

if [[ ! $target_pid =~ ^[1-9][0-9]*$ ]]; then
  printf 'Invalid PID\n' >&2
  exit 2
fi

owner_pid=$BASHPID

if ! target_pgid=$(ps -o pgid= -p "$target_pid"); then
  printf 'Cannot inspect target process\n' >&2
  exit 2
fi

if ! owner_pgid=$(ps -o pgid= -p "$owner_pid"); then
  printf 'Cannot inspect caller process\n' >&2
  exit 2
fi

# ps thuong can chinh canh bang khoang trang.
target_pgid=${target_pgid//[[:space:]]/}
owner_pgid=${owner_pgid//[[:space:]]/}

if [[ ! $target_pgid =~ ^[1-9][0-9]*$ ||
      ! $owner_pgid =~ ^[1-9][0-9]*$ ]]; then
  printf 'Invalid PGID from ps\n' >&2
  exit 2
fi

printf 'Target PID=%s PGID=%s\n' "$target_pid" "$target_pgid"
printf 'Caller PID=%s PGID=%s\n' "$owner_pid" "$owner_pgid"

if [[ $target_pgid == "$owner_pgid" ]]; then
  printf 'UNSAFE: target shares the caller process group\n' >&2
  exit 2
fi

printf 'PGIDs differ; this is NOT yet authorization to kill.\n'
```

Điều kiện `PGIDs differ` là **cần nhưng chưa đủ**. Script này chưa xác minh:

- PID hiện là đúng job bạn tạo, không phải PID đã bị hệ điều hành tái sử dụng.
- Group chỉ chứa process của job được quyền quản lý.
- Group vẫn giữ thành viên như tại thời điểm kiểm tra.
- Child không có process riêng ở group khác.
- Bạn có chính sách đủ quyền để tác động mọi thành viên.

**Không thêm câu lệnh group-kill vào cuối ví dụ quan sát một cách máy móc.** Đối với ứng dụng sản xuất, nên để API process/supervisor quản lý group ngay từ lúc tạo, tránh kiểm tra–rồi–gửi tín hiệu theo PID đã biến đổi (TOCTOU).

### 4.2. Vì sao `pgrep -P` không tương đương hủy toàn group?

Trên những hệ có `pgrep -P`, lệnh có thể tìm **child trực tiếp** của một PPID, nhưng không tự bảo đảm có tất cả grandchildren, process đã reparent hoặc process song song trong cùng process group. Các phép tìm dựa trên **tên process** như `pkill -f pattern` còn nguy hiểm hơn nếu pattern quá rộng hoặc trùng process không liên quan.

**Không hủy dựa trên tên lệnh đơn thuần** khi có thể hủy bằng handle/group thuộc job bạn quản lý.

## 5. Phải tạo ranh giới công việc trước khi muốn hủy cả nhóm

Điều kiện tiên quyết để gửi tín hiệu cho group một cách có thể kiểm soát:

1. **Group được tạo và sở hữu có chủ đích** cho một job cụ thể.
2. **Shell/manager điều phối nằm ngoài group** sắp bị hủy.
3. Mọi process cần hủy **thực sự còn trong group**, hoặc có cơ chế khác để quản lý nhóm đã tách.
4. Có cách **theo dõi khi group hoàn tất**, lấy status, ghi log và dọn tài nguyên.
5. Có policy cho process không chịu kết thúc mềm và cho rủi ro PID/PGID tái sử dụng.

### 5.1. Job control của Bash tạo group cho pipeline

Trong Bash **tương tác có job control**, shell thường đặt mỗi foreground/background pipeline thành một **process group riêng** để terminal có thể gửi tín hiệu và điều khiển `fg`/`bg`.

Ví dụ minh họa không gây tác động dữ liệu:

```bash
sleep 15 | cat > /dev/null &
jobs -l
```

Bash có thể hiển thị job và PID các thành phần. Dòng `jobs -l` giúp quan sát job table của **shell hiện tại**; không hiển thị toàn bộ group ID trên mọi phiên bản. Dùng `ps -o pgid= -p PID` để tra PGID thực.

Trong Bash **không tương tác**, job control thường **tắt**. Một job nền có thể **chia sẻ PGID với shell gọi**, nên đặc biệt nguy hiểm nếu lấy PGID của child rồi gửi signal cả group. Không giả định dấu `&` luôn tạo group riêng.

### 5.2. `set -m` không phải một giải pháp portable cho mọi script

Bash có tùy chọn monitor mode:

```bash
set -m
```

Khi bật job control trong những ngữ cảnh Bash hỗ trợ, shell có thể tổ chức process groups cho các job. Tuy nhiên:

- Nó đổi hành vi job control của shell đang chạy.
- Terminal/TTY, cách Bash chạy non-interactive và biến thể nền tảng có thể ảnh hưởng.
- Nó không bảo đảm grandchildren không tự rời group.
- POSIX `sh` và các shell khác có chi tiết riêng.

Không bật `set -m` trong thư viện được source chỉ để có PGID riêng; nó có thể thay cấu hình shell của caller. Với workflow cần kiểm soát nghiêm ngặt, **tạo một group/session riêng bằng API quản lý process hoặc một manager hỗ trợ** đáng tin hơn.

### 5.3. `setsid` có thể tạo session mới trên hệ phù hợp

Trên nhiều hệ Linux có tiện ích `setsid` (ví dụ util-linux), có thể khởi chạy một lệnh trong **session mới**, tách khỏi controlling terminal theo ngữ nghĩa Unix:

```bash
# Minh hoa khai niem, khong tu dong gui kill cho group.
setsid bash -c 'sleep 5 & wait' < /dev/null > /dev/null 2>&1 &
launcher_pid=$!
printf 'Launcher PID: %s\n' "$launcher_pid"
```

Đây là ví dụ hữu hạn. **Không khẳng định `launcher_pid` luôn bằng PGID cuối**: một số triển khai `setsid` có thể **fork thêm** tùy cách gọi và process group hiện tại. `wait "$launcher_pid"` khi đó cũng có thể chỉ thu status của launcher/wrapper, không phản ánh mọi child trong session mới.

Muốn quản lý group thực sự, dùng API/manager trả về **định danh group/process handle** đáng tin và có cơ chế chờ/stop tương ứng. `setsid` **không** tự giám sát, restart hoặc dọn grandchildren đã tách group.

### 5.4. Không dùng SID như thể đó là một cây tiến trình

Một session có thể gồm nhiều process group. Việc tạo session mới **không đồng nghĩa** với việc `kill -TERM -- "-$sid"` sẽ gửi tín hiệu tới **mọi process thuộc session**: ID âm của `kill` được hiểu là **PGID**, không phải SID.

Để quản lý toàn bộ session/cgroup/job, cần API phù hợp hoặc supervisor; không tự đổi SID thành PGID chỉ vì chúng có thể bằng nhau ở lúc mới khởi chạy.

## 6. Quy trình hủy đúng: dừng mềm, chờ, rồi mới leo thang

Một chính sách dừng đáng tin cậy thường có ba giai đoạn:

```mermaid
flowchart TD
    A["Có yêu cầu hủy job"] --> B["Xác minh ownership và phạm vi"]
    B --> C["Gửi SIGTERM tới đúng process/group"]
    C --> D["Đợi trong thời hạn cho phép"]
    D --> E{"Còn process đang hoạt động?"}
    E -->|"Không"| F["Thu status, log, dọn tài nguyên"]
    E -->|"Có"| G["Xem lý do; nếu được phép, gửi SIGKILL"]
    G --> H["Thu trạng thái còn lại, báo hủy cưỡng bức"]
```

### 6.1. `SIGTERM` cho phép cleanup có chủ đích

Ứng dụng nhận TERM có thể ngừng nhận việc mới, hoàn tất bản ghi đang xử lý, flush log, đóng FD và dừng worker. Handler phải phù hợp với ngôn ngữ/runtime và **không được giả định TERM sẽ luôn được nhận**, nhất là khi process bị kẹt hoặc bị hệ quản lý hủy theo đường khác.

Một tiến trình có thể bỏ qua TERM hoặc thoát nhưng để lại grandchildren. Vì vậy, sau khi gửi TERM cần **quan sát cả job**, không chỉ PID leader.

### 6.2. Process đang dừng có thể cần `SIGCONT`

Nếu process bị stop bởi `SIGSTOP`/`SIGTSTP`, nó có thể chưa thực thi handler để xử lý yêu cầu TERM. Trong một quy trình đã xác minh group, có thể cần gửi `SIGCONT` theo chính sách để các thành viên bị dừng có cơ hội hoàn tất việc kết thúc.

Cú pháp minh họa ở phạm vi group đã được kiểm soát:

```bash
# KHONG CHAY neu pgid chua duoc xac minh va group khong thuoc job rieng.
kill -TERM -- "-$pgid"
kill -CONT -- "-$pgid"
```

Không phải mọi runtime ứng xử giống nhau. Một chương trình bị stop do debugger hoặc chính sách khác cần được xử lý theo owner của nó; không tự ý `CONT` cả group người khác.

### 6.3. `SIGKILL` là phương án cuối

```bash
# CHI MINH HOA SAU khi timeout va authorization duoc xac nhan.
kill -KILL -- "-$pgid"
```

Kernel buộc chấm dứt những process mà tín hiệu có thể tác động; process không có cơ hội chạy `trap`, handler hoặc `finally` của ngôn ngữ. Không có tự động rollback file, cơ sở dữ liệu, network request hay log.

**Không gửi `SIGKILL` ngay chỉ vì cần dừng nhanh** nếu hệ thống còn có dữ liệu quan trọng hoặc transaction cần hoàn tất. Với CI/service, thường để manager áp dụng thời hạn mềm rồi cưỡng bức theo cấu hình có thể audit.

### 6.4. Chờ bằng cách nào?

Bash `wait "$pid"` chờ **child mà shell biết**; nó không chờ mọi process chỉ vì chúng cùng PGID. Sau khi leader đã chết, grandchildren vẫn có thể sống mà `wait "$leader"` đã trả về.

Vì vậy, sau khi hủy group, cần cơ chế **theo dõi phạm vi** phù hợp: manager/cgroup, process handles, giao thức worker hoặc kiểm tra thành viên hiện tại với nhận thức về race. `kill -0` hoặc một lần `ps` chỉ là **ảnh chụp tức thời**, không chứng minh mọi member đã hoàn thành hay dữ liệu đúng.

## 7. Thiết kế cleanup của Bash khi chỉ sở hữu vài child trực tiếp

Với một script nhỏ tạo **hai child trực tiếp** và không yêu cầu cả process tree phức tạp, cách minh bạch là lưu **từng PID** và thu status từng child. Điều này **không thay thế group cancellation**, nhưng tránh gửi tín hiệu tới group chưa xác định.

Ví dụ chỉ dùng `sleep`, không thao tác file:

```bash
#!/usr/bin/env bash

set -u

remaining_pids=()

cleanup() {
  local original_status=$?
  local child

  trap - EXIT INT TERM HUP

  for child in "${remaining_pids[@]}"; do
    kill -TERM "$child" 2>/dev/null || :
  done

  for child in "${remaining_pids[@]}"; do
    wait "$child" 2>/dev/null || :
  done

  return "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

sleep 2 < /dev/null &
pid_a=$!
remaining_pids+=("$pid_a")

sleep 3 < /dev/null &
pid_b=$!
remaining_pids+=("$pid_b")

if wait "$pid_a"; then
  status_a=0
else
  status_a=$?
fi

remaining_pids=("$pid_b")

if wait "$pid_b"; then
  status_b=0
else
  status_b=$?
fi

remaining_pids=()

printf 'Results: A=%s B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  exit 1
fi
```

Đây là ví dụ **học về ownership và cleanup**, không phải trình quản lý process toàn diện:

1. Mỗi child được tạo bởi script và PID được lưu ngay sau `&`.
2. `remaining_pids` chỉ giữ những child mà owner **chưa thu trạng thái**, giảm nguy cơ cleanup gửi tín hiệu tới một PID đã được reaped/tái sử dụng.
3. `wait` từng PID để lấy mã của từng child; `wait` không đối số không phù hợp để báo mã chi tiết.
4. `trap EXIT` gọi cleanup khi Bash thoát theo những đường thông thường. Handler `INT`/`TERM`/`HUP` chọn mã kết thúc rồi đi qua `EXIT`.
5. Trap được gỡ trong cleanup để tránh vòng xử lý tín hiệu tái nhập từ cùng shell.
6. `kill -TERM` không phải là lệnh chờ. Với `sleep`, child thường kết thúc được; nhưng trong ứng dụng thật, child **có thể bỏ qua TERM và khiến `wait` treo**.
7. Ví dụ chỉ quản lý **PID trực tiếp**. Nếu mỗi child tạo thêm worker rồi tách group, các worker ấy có thể tiếp tục sau khi PID trực tiếp đã chết.

**Khi cần thực sự dừng cả cây hoặc group, hãy dùng cơ chế khởi chạy tạo group riêng và API hủy nhóm được kiểm soát**, thay vì thêm `kill -- -PGID` vào cleanup trên mà không kiểm tra.

### 7.1. Vì sao trap chỉ là một phần của chiến lược?

- `SIGKILL` không thể bắt, chặn hoặc xử lý bằng trap.
- Mất điện, host crash hoặc container bị chấm dứt cưỡng bức có thể khiến cleanup không chạy.
- `EXIT` trap không tự đảm bảo con đã chết; nó chỉ chạy các lệnh bạn định nghĩa.
- Một trap cố `wait` vô hạn có thể khiến job không bao giờ kết thúc khi child bỏ qua TERM.
- Trap có thể thay đổi status nếu không lưu `$?` sớm hoặc không thiết kế chính sách báo lỗi rõ ràng.
- Trong thư viện Bash được `source`, cài `trap EXIT` ở mức toàn cục có thể **ghi đè trap của caller**; không làm điều đó ngoài hợp đồng.

Bảo đảm cuối cùng về lifecycle thường phải đến từ **owner có thể tồn tại độc lập với shell gọi**.

## 8. Kiểm soát hủy cả process group: mẫu thiết kế, không phải lệnh “mù”

Một manager cần hủy process group có thể tổ chức theo hợp đồng:

```text
1. Tạo job trong một process group riêng, ghi nhận identity của job/group.
2. Xác nhận group KHÔNG chứa process manager/caller.
3. Xác nhận danh sách member thuộc công việc được phép hủy.
4. Nếu có lệnh cancel:
   - Gửi SIGTERM đến group được sở hữu.
   - Có thể gửi SIGCONT cho những member đang dừng, theo chính sách.
   - Theo dõi các member còn hoạt động trong một khoảng thời gian giới hạn.
   - Nếu còn member và được cho phép, leo thang SIGKILL đúng group.
5. Thu status những child mà manager có quan hệ wait.
6. Ghi nhận kết quả cancel, dọn FD/temp/log theo ownership.
```

Ở bước gửi tín hiệu, cú pháp Bash tham khảo vẫn là:

```bash
# Chi khi pgid la identity cua GROUP RIENG do manager tao va da xac minh.
kill -TERM -- "-$pgid"
```

Nhưng việc **xác minh bằng `ps` rồi gửi tín hiệu là hai thời điểm khác nhau**: group hoặc leader có thể kết thúc và ID có thể được tái sử dụng. Với yêu cầu không được hủy nhầm, cần API/process handles hoặc quản lý cgroup/job có tính sở hữu tốt hơn là script tự ghép `ps` + `kill`.

### 8.1. Bốn điều kiện tối thiểu trước khi group-kill

Không chạy thao tác group-kill nếu chưa chứng minh được:

- `pgid` là một **số nguyên dương lớn hơn `1`**, không rỗng hoặc chuỗi option. Nếu `pgid=1`, đối số âm sẽ thành **`-1`**, một giá trị đặc biệt có phạm vi tín hiệu rất rộng; phải từ chối ngay.
- `pgid` **khác** PGID của shell/process manager điều phối.
- Group thực sự được **tạo riêng** cho job và không chứa process ngoài phạm vi được quyền dừng.
- Có **cơ chế kiểm tra/thu trạng thái** và chính sách xử lý child rời group/timeout.

**Chỉ có kiểm tra PGID khác caller là chưa đủ**. Nếu bạn nhận PGID từ người dùng hoặc log cũ, group đó có thể thuộc một dịch vụ hoàn toàn không liên quan.

### 8.2. Vì sao cần tách “điều khiển” và “tác vụ”?

Nếu tiến trình quản lý cũng nằm trong group mà nó gửi TERM, nó có thể tự nhận TERM, không còn cơ hội gửi KILL sau timeout hoặc thu log. Thiết kế thường đặt **manager ở group/session khác** với worker được quản lý, hoặc để nền tảng/hệ điều hành nắm quyền dừng cả nhóm theo handle.

Đừng đặt một Bash script tự động `kill -TERM -- 0` vào trap để “quét sạch con”: `0` thường chỉ **nhóm hiện tại**, có thể chứa chính script, shell gọi và những job không liên quan.

## 9. Hủy group vẫn có thể bỏ sót grandchildren

Xét:

```mermaid
flowchart TD
    M["Manager ở PGID 300"] --> P["Job leader ở PGID 500"]
    P --> C["Worker A ở PGID 500"]
    P --> D["Worker B gọi setsid/setpgid"]
    D --> E["Worker B chuyển sang PGID 700"]
    P --> F["Logger ở PGID 500"]
```

Gửi TERM tới PGID 500 có thể tác động leader, A và logger. **Worker B ở PGID 700 không còn là thành viên group 500**; signal group ban đầu không tự chạm tới nó.

Các trường hợp khác:

- Worker tạo một child khác **sau khi bạn đã chụp danh sách PID**.
- Parent chết và child được reparent; thao tác chỉ dựa PPID cũ bỏ sót child.
- Tiến trình chủ động đổi group/session theo quyền cho phép.
- Process trong namespace/container có cách nhìn PID khác host.
- Trên Windows, quan hệ process tree và Job Object không tuân theo phép gửi signal với PGID âm kiểu POSIX.

Để đảm bảo dừng toàn bộ workload, cân nhắc cơ chế quản lý **toàn nhóm tài nguyên** có ranh giới tốt hơn process group đơn lẻ, chẳng hạn cgroup do manager sở hữu.

## 10. Process group khác Linux cgroup và container

Trên Linux, **cgroup** cung cấp cơ chế nhóm process để quản lý tài nguyên và lifecycle theo chính sách hệ điều hành. Process có thể đổi PGID mà vẫn ở trong cgroup do manager quản lý, tùy chính sách và quyền.

| Cơ chế | Ranh giới chính | Có thể phù hợp khi |
| --- | --- | --- |
| POSIX process group | Tín hiệu và job control theo PGID. | Pipeline/job trong shell, những child không tách group. |
| POSIX session | Nhóm process groups và controlling terminal. | Tách quan hệ terminal, quản lý session. |
| Linux cgroup | Phân nhóm process/tài nguyên do kernel quản lý. | Manager cần quản lý workload/cây process dù PGID thay đổi. |
| `systemd` unit/scope | Cơ chế vận hành trên hệ dùng systemd, thường dựa cgroup. | Cần start/stop, timeouts, logs, restart hoặc kill policy. |
| Container runtime/orchestrator | Lifecycle workload/container/pod theo chính sách nền tảng. | CI, dịch vụ container hoặc nhiều worker được triển khai. |

**Không dùng `kill -TERM -- -PGID` để thay lệnh stop của một service đang được systemd hoặc orchestrator quản lý.** Bạn có thể chỉ hủy một phần của service, làm manager tự restart nó, hoặc bỏ qua cleanup policy. Nên dùng API của owner, ví dụ lệnh quản lý unit/job đã được phép, để mọi process và tài nguyên được xử lý theo chính sách.

### 10.1. Cgroup không có nghĩa mọi hệ có cùng tính năng

Linux, BSD/macOS, Windows, container runtime và các bản distro khác có API khác nhau. Cgroup v2 có những khả năng như hủy process trong cgroup theo cơ chế kernel, nhưng **không mặc định** bạn có quyền điều khiển hoặc filesystem mount tương ứng. Ví dụ học thuật không nên yêu cầu người đọc chỉnh cgroup của hệ thống đang chạy.

### 10.2. PID 1 trong container cần quản lý tín hiệu và reaping

Một container có thể chạy shell hoặc ứng dụng làm PID 1 trong namespace. Nếu PID 1 không forward tín hiệu đúng hoặc không reap child, việc dừng container có thể để lại **zombie** tạm thời hoặc cleanup ứng dụng không chạy như ý.

Một số runtime gửi TERM đến PID 1 rồi chờ grace period trước khi gửi KILL. Cần bảo đảm process chính chuyển tiếp yêu cầu dừng đến worker, chờ process con và trả exit code phù hợp. Một *init nhỏ* hoặc supervisor phù hợp có thể giúp xử lý reaping/tín hiệu, tùy kiến trúc.

Không coi việc `docker stop`/`kubectl delete` hay cơ chế tương tự là chỉ gửi tín hiệu đến một PID tùy ý: nền tảng có chính sách hủy/thu hồi tài nguyên riêng.

## 11. Pipeline, file descriptor và việc dừng không sạch

Trong shell, pipeline thường gồm nhiều process nối bởi pipe:

```bash
producer | transform | consumer
```

Các tên lệnh là placeholder. Nếu bạn chỉ dừng `consumer`, `transform` hoặc `producer` có thể tiếp tục, bị chặn khi ghi hoặc nhận `SIGPIPE` khi đầu đọc đóng.

### 11.1. Giữ đầu ghi pipe mở khiến reader chờ EOF

Một tiến trình con hoặc grandchild có thể kế thừa **đầu ghi** của pipe. Khi parent đã thoát, reader vẫn không thấy EOF nếu còn process giữ đầu ghi mở. Hủy một PID không đảm bảo mọi bản sao file descriptor được đóng.

Cần xác định **ai mở/đóng descriptor**, ai sở hữu pipeline, và liệu process nền có kế thừa stdin/stdout/stderr từ terminal hay không.

### 11.2. Dừng giữa chừng có thể để file ở trạng thái không hoàn chỉnh

Giả sử `producer` ghi trực tiếp vào file output, rồi bị TERM/KILL. File có thể chỉ chứa một phần dữ liệu dù đã tồn tại. Một thiết kế an toàn hơn thường:

1. Ghi vào file tạm **trong cùng filesystem** khi cần rename nguyên tử theo cơ chế phù hợp.
2. Xác nhận producer và consumer hoàn thành thành công.
3. Kiểm tra định dạng, kích thước hoặc checksum theo hợp đồng.
4. Chỉ chuyển file tạm thành sản phẩm chính thức sau khi xác thực.
5. Nếu bị hủy, đánh dấu sản phẩm chưa hoàn chỉnh và cleanup theo owner.

**`rename` nguyên tử không đảm bảo tự động độ bền dữ liệu sau mất điện**; nếu yêu cầu lưu bền, cần các bước flush/sync phù hợp hệ điều hành và định dạng dữ liệu.

### 11.3. `pipefail` giúp nhìn lỗi, nhưng không dừng group

Bash:

```bash
(
  set -o pipefail

  if false | cat; then
    printf 'Pipeline succeeded\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
  fi
)
```

`pipefail` thay đổi cách tính status pipeline: status khác 0 của producer không bị status `0` ở lệnh cuối che. Nó **không** tự gửi TERM tới toàn bộ pipeline khi một bước lỗi. Muốn dừng các thành phần còn lại, cần cơ chế điều phối signal/lifecycle riêng.

## 12. `wait`, reaping và status sau tín hiệu

Với child trực tiếp:

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  status=0
else
  status=$?
fi

printf 'Child status=%s\n' "$status"
```

Bash thu status kết thúc của child bằng `wait`. Một mã khác `0` có thể là lỗi nghiệp vụ hoặc kết thúc do tín hiệu.

### 12.1. Tín hiệu và mã thoát

Bash thường báo status **lớn hơn 128** khi một process kết thúc do tín hiệu; quy tắc `128 + signal number` thường được dùng để suy đoán, nhưng **không đủ chứng minh** nguyên nhân: chương trình có thể tự thoát với một mã tương tự.

Không suy ra “status 143 chắc chắn là SIGTERM” mà bỏ qua log, event process và thông tin manager nếu việc chẩn đoán cần chính xác.

### 12.2. `wait` trên PID bất kỳ không hoạt động như trình giám sát hệ thống

Một shell mới mở không thể gọi `wait "$pid"` để lấy exit status của một process **không phải child thuộc phạm vi chờ** của nó chỉ vì biết PID. Status của các process không được quản lý có thể đã mất hoặc chỉ có trong hệ thống manager.

Job bị `disown`, launcher đã thoát hoặc process đã được reparent càng cần kênh kết quả khác. Với công việc quan trọng, hãy để owner tồn tại đủ lâu để thu status hoặc bàn giao việc theo API manager.

### 12.3. Zombie không phải worker còn chạy

- **Zombie:** process đã kết thúc, nhưng status chưa được reaped; không còn thực thi công việc.
- **Stopped:** process còn tồn tại nhưng bị dừng, có thể cần CONT.
- **Orphan:** parent kết thúc trước child; child có thể tiếp tục và được reparent.
- **Running/sleeping:** process còn hoạt động hoặc chờ, nhưng không chứng minh tiến độ nghiệp vụ.

Một lệnh `ps` thấy PID tồn tại là thông tin rất hạn chế; muốn xác nhận job dừng sạch phải kết hợp process state, status và kết quả đầu ra.

## 13. PowerShell trên Windows: không có PGID âm kiểu POSIX

PowerShell trên Windows có **process**, **background job** và **process tree**, nhưng không có phép đồng nhất trực tiếp với câu lệnh Bash `kill -TERM -- -PGID`.

### 13.1. `Stop-Process` chủ yếu nhắm vào process cụ thể

Ví dụ cú pháp:

```powershell
# Vi du, chi dung voi PID cua process duoc phep quan ly.
Stop-Process -Id $pidToStop
```

`Stop-Process` nhắm vào process được chỉ định. **Không mặc định** nó sẽ dừng toàn bộ descendants. Muốn tắt một ứng dụng và các child, phải hiểu cách ứng dụng tạo process, quyền đang dùng và cơ chế quản lý process tree/job.

Không dùng `Get-Process | Stop-Process` để “dọn” khi không có phạm vi rõ: dễ ảnh hưởng nhiều process không liên quan.

### 13.2. PowerShell Jobs

Với một PowerShell job hữu hạn:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 10
}

Stop-Job -Job $job
$job | Wait-Job | Out-Null

"Job state: $($job.State)"
Remove-Job -Job $job
```

- `Start-Job` tạo một job được PowerShell session theo dõi; thường chạy trong process PowerShell khác.
- `Stop-Job` yêu cầu dừng **job object** theo cơ chế PowerShell.
- `Wait-Job` đợi trạng thái theo API của job.
- `Remove-Job` dọn bản ghi job.

**Đừng mặc định `Stop-Job` luôn dừng toàn bộ executable native mà job đã khởi chạy rồi tách khỏi nó.** Nếu job tạo process tree hoặc gọi một manager bên ngoài, cần cơ chế cancel phù hợp với thực thể thực sự sở hữu process đó.

### 13.3. `.Kill(entireProcessTree)` có phiên bản .NET cụ thể

Trên PowerShell 7+ và nền tảng .NET hỗ trợ, một `System.Diagnostics.Process` có phương thức `Kill(bool entireProcessTree)` để yêu cầu kết thúc process và descendants theo cơ chế .NET. Tuy vậy:

- Windows PowerShell 5.1 chạy .NET Framework cũ thường **không có overload** `Kill(true)` tương tự.
- Descendant có thể đã rời quan hệ parent/child hoặc kết thúc vào giữa lúc thu danh sách; cần hiểu giới hạn API.
- Thao tác cưỡng bức kill tree **không chạy cleanup** của process đích giống shutdown mềm.
- Một API dừng process tree không tự tương đương **Windows Job Object** hay manager sở hữu toàn workload.

Vì vậy, không gọi API kill-tree trên process không thuộc quyền quản lý hoặc trên PID lấy từ trạng thái đã cũ.

### 13.4. Windows Job Objects phù hợp hơn cho ownership

Windows có **Job Objects** để nhóm process và áp chính sách tài nguyên/lifecycle theo API hệ điều hành. Một manager có thể cấu hình việc chấm dứt các process trong job theo chính sách, ví dụ giới hạn kill-on-job-close trong những tình huống phù hợp.

Đây là **một đối tượng kernel có quyền sở hữu**, không phải job ID `%1` của Bash, cũng không phải PowerShell `Start-Job` theo nghĩa session job. Nếu hệ thống thật cần bảo đảm không còn child sau khi launcher chết, một supervisor dùng Job Objects hoặc Windows Service/Task Scheduler có thể phù hợp hơn việc lần theo PID thủ công.

## 14. Windows CMD: `taskkill /T` không hoàn toàn tương đương group signal

Trong CMD trên Windows:

```bat
rem MINH HOA, KHONG CHAY neu PID chua duoc xac minh
taskkill /PID 12345 /T
```

Tùy chọn `/T` yêu cầu công cụ kết thúc process được chỉ định **và các child process mà nó nhận diện theo cơ chế công cụ**. Tùy chọn `/F` thường yêu cầu **buộc kết thúc** thay vì chỉ gửi yêu cầu đóng phù hợp.

```bat
rem CANH BAO: /F la buoc cuong buc, co the mat cleanup/du lieu
taskkill /F /T /PID 12345
```

**Khác biệt so với Unix process group:**

- `/T` dựa trên **quan hệ cây tiến trình** mà công cụ xác định, không phải PGID âm.
- Một process con đã tách khỏi cây hoặc reparent có thể không được tìm ra như kỳ vọng.
- Không đảm bảo mọi thành viên của một “công việc logic” đều nằm trong cây của một PID.
- Khi dùng `/F`, ứng dụng có thể mất khả năng tự đóng tài nguyên/ghi hoàn tất.
- PID có thể tái sử dụng; phải xác minh job/process trước khi dùng.

Một số môi trường Windows có thể quản lý process tree tốt hơn qua **Task Scheduler, Service Control Manager, Windows Job Objects** hoặc API ứng dụng. Tránh chạy `taskkill /T` với một PID lấy từ đầu ra thiếu tin cậy.

## 15. Khi nào cần công cụ quản lý process thay vì shell trap?

| Bài toán | Cách tiếp cận ưu tiên | Vì sao |
| --- | --- | --- |
| Một hoặc vài child trực tiếp trong Bash script hữu hạn. | Lưu `$!`, `wait` và cleanup PID đã tạo. | Đơn giản, có ownership rõ và status từng child. |
| Một pipeline Bash tương tác có job control. | Dùng cơ chế job/process group phù hợp, xác minh nhóm. | Pipeline thường cùng PGID; không giết nhầm shell. |
| Worker có thể spawn grandchildren tách group. | Supervisor/cgroup/process-handle có ranh giới rõ. | PGID một mình có thể bỏ sót process. |
| Một service dài hạn trên Linux có systemd. | Stop/restart unit theo chính sách được phép. | Manager quản lý group/cgroup và thời gian dừng. |
| Container có nhiều process. | Dùng lifecycle stop của container/orchestrator, PID 1 forward tín hiệu. | Tránh hủy một PID nhưng bỏ sót worker. |
| Windows native process tree. | Manager/Job Object hoặc API kill-tree có kiểm soát. | Không có Unix PGID âm, cần cơ chế Windows. |
| CI cần hủy khi người dùng cancel. | API của runner/job manager, subprocess group có owner. | Runner có thể hủy step, giới hạn thời gian và dọn tài nguyên. |
| Job cần hoàn thành sau khi terminal logout. | Scheduler/queue/service manager thay vì shell background vô chủ. | Có logging, status, quyền và retry rõ ràng. |

Một lệnh `nohup command &` có thể làm ứng dụng bỏ qua `SIGHUP` của phiên terminal, nhưng nó **không** bảo đảm xử lý được tín hiệu khác, process con rời group, hoặc chính sách dừng của runner/container. Bài toán **hủy cả nhóm công việc** và bài toán **giữ job sống sau phiên** là hai mục tiêu khác nhau, cần thiết kế lifecycle riêng.

## 16. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `kill "$pid"` rồi tuyên bố “job đã dừng hết”. | Grandchildren hoặc phần khác của pipeline còn chạy. | Xác định ranh giới job/group, thu trạng thái từng phần quan trọng. |
| Xem PID đầu pipeline là toàn bộ job. | Một PID không đại diện mọi member. | Quan sát PGID/process group và hợp đồng manager. |
| Lấy PGID từ `ps` mà không kiểm tra group của caller. | Có thể kill chính shell điều phối. | Phải tạo group riêng và kiểm tra ownership. |
| `kill -TERM -- 0` để “kill children”. | Có thể gửi tín hiệu tới cả group hiện tại, gồm caller. | Không dùng ID đặc biệt làm lối tắt. |
| `kill -KILL` ngay lập tức. | Không có cleanup, dữ liệu có thể dở dang. | TERM, grace period, xác nhận, rồi mới leo thang theo chính sách. |
| Chờ leader rồi cho rằng grandchildren đã dừng. | Worker tách group có thể còn sống. | Manager theo dõi toàn workload. |
| Dùng `pgrep`/`pkill` theo tên quá rộng. | Tác động process không liên quan. | Quản lý bằng handle/group thuộc job được tạo. |
| `trap EXIT` nhưng không hủy/chờ child. | Child tiếp tục chạy hoặc file tạm bị xóa quá sớm. | Cleanup có owner và thứ tự stop–wait–remove. |
| `wait` không đối số rồi báo “mọi child đều thành công”. | Mất chi tiết trạng thái từng child. | Lưu PID và `wait` riêng. |
| Dùng `kill -0` như xác nhận job khỏe. | Process tồn tại nhưng treo/zombie/stopped. | Kết hợp trạng thái thực và health check nghiệp vụ. |
| Chỉ xóa file tạm khi process còn ghi. | Mất output hoặc làm worker lỗi. | Đợi/hủy xong rồi mới dọn file theo hợp đồng. |
| Tạo log chung cho nhiều job mà không đồng bộ. | Log xen kẽ, khó truy nguồn, lộ dữ liệu. | Log riêng, hạn chế quyền và retention. |
| Xem PowerShell `Stop-Process` là group kill. | Native descendants còn chạy. | Dùng API tree/job hoặc supervisor Windows. |
| Xem CMD `taskkill /T` là Unix PGID. | Cây và group không trùng nhau. | Hiểu ranh giới từng nền tảng. |

## 17. Quy trình chẩn đoán khi hủy job mà vẫn còn process

1. **Hỏi ai sở hữu job?** Bash script, service manager, container runtime, Task Scheduler hay runner?
2. **Xác định mục tiêu logic:** cần dừng một process, một pipeline, toàn cây hay toàn workload?
3. **Liệt kê process còn sống:** PID, PPID, PGID, SID, trạng thái và các process liên quan; đừng chỉ tìm theo tên.
4. **Kiểm tra group của caller:** PGID của manager có trùng mục tiêu không?
5. **Kiểm tra khả năng tách group:** worker có tự gọi `setsid()`/`setpgid()`, daemonize hoặc spawn detached process không?
6. **Theo dõi signal:** đã gửi TERM cho ai, nhận được không, có handler và log cleanup không?
7. **Kiểm tra trạng thái stopped:** có member cần CONT theo chính sách không?
8. **Kiểm tra FD và pipe:** có child nào giữ đầu ghi hoặc log file khiến pipeline không EOF?
9. **Kiểm tra status của child:** có `wait` đúng PID, lưu `$?` ngay khi cần không?
10. **Kiểm tra timeout:** có thời gian chờ và chính sách escalations được phê duyệt không?
11. **Kiểm tra process đã thay danh tính:** PID reuse, group reuse hoặc reparent giữa hai lần quan sát.
12. **Đánh giá output chưa hoàn chỉnh:** job đã bị hủy giữa chừng khi đang ghi tệp/giao dịch không?
13. **Nếu manager đã sở hữu lifecycle:** dùng API stop/log/status của manager thay vì gửi `kill` ngoài luồng.

## 18. Bài thực hành

### Bài A — PID và PGID khác nhau

Giả sử một job có process `A` (PID 620), `B` (PID 621) và `C` (PID 622), cả ba thuộc PGID 620. Hãy trả lời:

- `kill -TERM 620` về ngữ nghĩa nhắm tới ai?
- `kill -TERM -- -620` về ngữ nghĩa nhắm tới phạm vi nào?
- Nếu `C` đã chuyển sang PGID 700, lệnh thứ hai còn tác động tới C không?
- Vì sao không thể dựa vào các số minh họa này để chạy lệnh thật?

### Bài B — Process tree và process group

Một parent có hai child; một child tạo grandchild rồi `setsid()` theo quy tắc nền tảng. Vẽ sơ đồ **PPID tree** và **PGID membership**, sau đó giải thích vì sao hủy một PGID có thể bỏ sót grandchild này.

### Bài C — Kiểm tra group mà không gửi tín hiệu

Dùng một tiến trình thử do bạn tự tạo, chạy script **chỉ in PID/PGID** ở phần 4.1. Hãy giải thích vì sao `target_pgid != owner_pgid` vẫn chưa đủ để cho phép gửi TERM tới toàn group. Nếu cả hai PGID bằng nhau, hành động an toàn là gì?

### Bài D — Trình tự TERM, CONT và KILL

Một process group có vài member đang chạy và một member đang `Stopped`. Mô tả chính sách dừng mềm, thời gian chờ, quyết định có gửi `SIGCONT`, và điều kiện cuối cùng mới được phép dùng `SIGKILL`. Vì sao `SIGKILL` không thể được handler trong ứng dụng xử lý để cleanup?

### Bài E — `wait` không chờ mọi thành viên group

Trong Bash, một script tạo process leader, rồi leader tự tạo các grandchildren. Script `wait "$leader"` trả status `0` nhưng một grandchild còn chạy. Đây có nhất thiết là lỗi của `wait` không? Hãy giải thích phạm vi `wait` và cách một manager có thể theo dõi toàn bộ workload.

### Bài F — Trap cleanup và quyền sở hữu

Đọc ví dụ `remaining_pids` ở phần 7. Xác định vị trí lưu `$!`, vị trí thu trạng thái và vị trí gỡ PID đã chờ khỏi danh sách. Nếu child bỏ qua TERM, vì sao `wait` trong cleanup có thể treo và script sản xuất cần thêm cơ chế timeout?

### Bài G — Pipeline và file descriptor

Giả sử `producer | transform | consumer`, trong đó `transform` sinh thêm child giữ đầu ghi pipe. Nếu chỉ kill PID của `consumer`, điều gì có thể xảy ra với hai process còn lại và EOF? Vì sao group cancellation cần phối hợp với quản lý FD và mã thoát pipeline?

### Bài H — Không dùng `kill -TERM -- 0`

Một người đề xuất đặt `kill -TERM -- 0` trong trap Bash để “dọn hết process con”. Hãy giải thích ID `0` có ý nghĩa gì theo ngữ nghĩa gửi tín hiệu và vì sao nó có thể kết thúc chính script hoặc process không liên quan. Đề xuất cơ chế thay thế theo ownership.

### Bài I — Linux manager và container

Một service có worker tự tách PGID. Vì sao gửi tín hiệu tới PGID của leader không đủ? Khi service được quản lý bằng systemd/container runtime, nên dừng qua API của ai? Vai trò của PID 1 và cgroup đối với signal forwarding/reaping là gì?

### Bài J — PowerShell và Windows

So sánh ba cách:

- `Stop-Process -Id ...`
- `.Kill($true)` trên phiên bản .NET hỗ trợ và một process object được sở hữu
- `taskkill /T /PID ...`

Cách nào nhắm một process, cách nào cố hủy tree, và cơ chế **Windows Job Object** khác những cách đó ở đâu? Vì sao không thể dịch `kill -- -PGID` sang CMD bằng cách thêm dấu `-` vào PID?

### Bài K — Thiết kế CI được phép cancel

Một CI job chạy hai nhóm test, mỗi nhóm có nhiều worker, log riêng và output tạm. Người dùng bấm “Cancel” khi một worker đang ghi file. Thiết kế:

1. Ai là owner tạo và quản lý từng group?
2. Tín hiệu/stop API nào được gửi trước, thời gian chờ là bao lâu theo chính sách?
3. Làm sao biết process đã dừng **thật**, không chỉ leader biến mất?
4. Mã lỗi/hủy và log được lưu ở đâu?
5. Ai dọn output tạm mà không xóa file vẫn đang được ghi?
6. Khi worker tự rời group, dùng manager/cgroup/process handle nào thay thế?

Yêu cầu ưu tiên **an toàn dữ liệu và hủy đúng phạm vi**, không phải hủy nhanh bằng mọi giá.

**Kết quả cần đạt:** người học phân biệt được **hủy một PID** với **hủy process group/cả workload**, không nhầm PGID với PID/SID/cây tiến trình, biết cú pháp Bash gửi tín hiệu cho group **sau khi xác minh quyền sở hữu**, tổ chức stop–wait–cleanup có thời hạn và tránh tự hủy shell, đồng thời nhận diện giới hạn của POSIX process group so với Linux cgroup, PowerShell process tree, Windows Job Objects và CMD `taskkill /T`.
