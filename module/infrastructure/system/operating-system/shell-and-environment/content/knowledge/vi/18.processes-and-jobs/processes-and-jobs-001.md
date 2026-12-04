# Tiến trình cha, tiến trình con và cây tiến trình

## 1. Một lệnh có thể tạo cả một cây tiến trình như thế nào?

Trong Bash, bạn gọi:

~~~bash
bash -c 'printf "Child started\n"; sleep 2; printf "Child finished\n"'
~~~

Ở mức khái niệm, shell tương tác tạo một Bash con thực thi đoạn mã, và Bash con có thể khởi chạy chương trình <code>sleep</code>:

~~~text
terminal
└── bash (shell tương tác)
    └── bash -c '...' (shell con)
        └── sleep 2 (đang chạy)
~~~

Sơ đồ chỉ là **một ảnh chụp có thể xảy ra**, không phải cây cố định. Những tiến trình ngắn có thể kết thúc trước lúc được quan sát; một shell có thể tối ưu lệnh cuối bằng cách thay chính chương trình đang chạy; còn IDE, terminal multiplexer, container hoặc dịch vụ quản lý có thể tạo thêm các lớp cha bên ngoài.

Bài học thuộc chương **Tiến trình và tác vụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu của module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Quan hệ cha–con là nền tảng để hiểu ai khởi chạy tác vụ, ai phải đợi kết quả, vì sao tiến trình có thể còn sống sau khi shell thoát, và cách dừng đúng phạm vi.

**Mục tiêu học tập:** Sau bài này, bạn có thể:

- Phân biệt chương trình, tiến trình (*process*) và thread.
- Hiểu PID, PPID và cách một cây tiến trình được hình thành.
- Mô tả vai trò của <code>fork</code>, <code>exec</code>, <code>wait</code> ở mức thực hành Unix.
- Quan sát cây bằng <code>ps</code>, <code>pstree</code> hoặc <code>/proc</code> khi được hỗ trợ.
- Nhận diện quan hệ tiến trình trong shell script, subshell, pipeline và background job.
- Giải thích zombie, orphan, reparenting, process group, session và job control.
- Kiểm tra exit status, gửi signal và dọn tiến trình con theo phạm vi an toàn.
- So sánh Bash/Unix với Windows PowerShell, <code>Start-Process</code> và CIM.
- Tự thực hành các tình huống tiến trình cha/con mà không phải can thiệp process của người khác.

## 2. Chương trình, tiến trình, thread và tác vụ

Một **chương trình** là mã có thể thực thi; **tiến trình** là một lần thực thi được hệ điều hành quản lý với PID và tài nguyên. Một tiến trình có thể chứa nhiều **thread**; các thread cùng tiến trình thường chia sẻ bộ nhớ nhưng có ngữ cảnh thực thi riêng.

| Thuật ngữ | Bản chất | Ví dụ |
| --- | --- | --- |
| Chương trình | Mã hoặc file executable | <code>bash</code>, <code>sleep</code>, <code>pwsh</code> |
| Process | Một thực thể đang được OS quản lý, có PID | Một lần chạy <code>bash -c ...</code> |
| Thread | Đơn vị thực thi bên trong process | Thread xử lý request của server |
| Parent process | Process tạo/khởi chạy child theo cơ chế OS | Shell khởi chạy một lệnh ngoài |
| Child process | Process được tạo từ parent | Bash con hoặc tiện ích CLI |
| Process tree | Quan hệ cha–con tại một thời điểm | Shell → script → worker |

Một file executable có thể được chạy nhiều lần và tạo nhiều PID. Ngược lại, một tiến trình có thể thay chương trình đang chạy qua <code>exec</code> trên Unix mà **không thay PID**.

Không đồng nhất **một dòng lệnh** với **một process**: <code>cd</code>, <code>read</code>, gán biến, nhiều dạng <code>printf</code> và cấu trúc điều khiển có thể là shell builtin, không tạo process ngoài. Ngược lại, một lệnh gọi một chương trình ngoài có thể khiến chính chương trình ấy tạo nhiều process hoặc thread.

### 2.1. Cây tiến trình là cây về nguồn gốc, không phải sơ đồ truyền dữ liệu

Sơ đồ:

~~~mermaid
flowchart TD
    A["Shell cha"] -->|"tạo child"| B["Script/interpreter con"]
    B -->|"tạo child"| C["Worker A"]
    B -->|"tạo child"| D["Worker B"]
    C -.->|"trao đổi dữ liệu"| D
~~~

Mũi tên liền thể hiện **parent–child**, mũi tên chấm chỉ **luồng/giao tiếp dữ liệu**. Hai tiến trình đọc và ghi cùng một pipe chưa chắc là cha–con trực tiếp của nhau. Trong một pipeline shell thường gặp, các chặng là những process con **cùng cha** do shell tổ chức.

### 2.2. Job của shell không đồng nghĩa process

Trong shell hỗ trợ job control, một job có thể gồm **một hoặc nhiều process** (chẳng hạn cả pipeline), được shell theo dõi để đưa ra nền, gọi về foreground hoặc đợi. Job ID như <code>%1</code> là định danh do shell quản lý; không phải PID toàn cục và không đồng nghĩa với process group ID.

Trong hệ điều hành Windows, thuật ngữ **Job Object** lại chỉ một cơ chế kernel khác; không mặc định đồng nhất với Bash job hay PowerShell background job.

## 3. PID và PPID: định danh và quan hệ cha–con

- **PID** (*process identifier*) là số xác định tiến trình trong phạm vi OS/PID namespace đang quan sát.
- **PPID** (*parent process identifier*) là PID của parent **hiện tại**.
- Một cây tiến trình được dựng bằng cách nối các quan hệ PID–PPID.

Ví dụ giả định trên Linux:

| PID | PPID | Lệnh | Vai trò |
| ---: | ---: | --- | --- |
| 900 | 1 | <code>sshd</code> | Dịch vụ |
| 1010 | 900 | <code>sshd: user</code> | Phiên được phục vụ |
| 1020 | 1010 | <code>bash</code> | Shell tương tác |
| 1030 | 1020 | <code>bash ./job.sh</code> | Shell con chạy script |
| 1040 | 1030 | <code>sleep 5</code> | Child của script khi đang tồn tại |

**Các PID và quan hệ trên chỉ minh họa**. Service manager, môi trường SSH, container, GUI terminal và PID namespace có thể làm cây thực tế khác xa ví dụ.

### 3.1. PID và PPID không bất biến

PID được **tái sử dụng** sau khi tiến trình cũ kết thúc và hệ điều hành thu hồi nó. Vì vậy một file PID ghi hôm trước không đủ để chắc chắn lệnh <code>kill</code> hôm nay đang nhắm đúng tiến trình.

PPID có thể **thay đổi** khi parent chết và child được tiếp nhận bởi process khác theo cơ chế reparenting của OS. Bảng <code>ps</code> chỉ là **ảnh chụp hiện tại**, không phải lịch sử toàn bộ quá trình khởi chạy.

Trong container Linux, một tiến trình còn có thể mang số PID khác nhau khi quan sát trong các **PID namespace** khác nhau. Không trộn số PID nhìn từ host với số PID trong container khi viết kịch bản quản lý tiến trình.

### 3.2. BASHPID, $$ và PPID trong Bash

~~~bash
printf 'BASHPID=%s\n' "$BASHPID"
printf '$$=%s\n' "$$"
printf 'PPID=%s\n' "$PPID"
~~~

Trong một shell Bash tương tác thông thường, <code>$$</code> và <code>BASHPID</code> thường bằng nhau. Nhưng khi ở **Bash subshell**, <code>$$</code> có thể vẫn biểu diễn PID shell gốc, còn <code>BASHPID</code> biểu diễn PID Bash đang thực thi ngữ cảnh hiện tại:

~~~bash
printf 'Outer: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'Subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

<code>BASHPID</code> là biến riêng của Bash, không phải cú pháp POSIX <code>sh</code>. <code>PPID</code> trong Bash phản ánh parent theo ngữ nghĩa của Bash; khi cần chứng minh quan hệ hệ điều hành, hãy đối chiếu với <code>ps</code> hoặc hệ thống quan sát OS thay vì chỉ tin vào một biến trong mọi ngữ cảnh subshell.

## 4. Tạo, thay chương trình và thu hồi con trên Unix

Mô hình phổ biến của Unix:

1. **fork:** tạo child process có trạng thái khởi đầu theo quy tắc kế thừa của hệ điều hành.
2. **exec:** thay chương trình bên trong một process bằng chương trình khác; bản thân <code>exec</code> **không tạo PID mới**.
3. **wait / waitpid:** parent nhận trạng thái hoàn thành của child và thu hồi thông tin kết thúc để tránh zombie kéo dài.

~~~mermaid
flowchart TD
    A["Parent PID=P"] -->|"fork/spawn"| B["Child PID=C"]
    B -->|"exec program"| C["Chương trình mới vẫn PID=C"]
    C -->|"exit hoặc bị signal"| D["Child có trạng thái kết thúc"]
    A -->|"wait / thu hồi"| E["Parent nhận status"]
    D --> E
~~~

Shell/runtime hiện đại có thể dùng kỹ thuật spawn tối ưu khác, nhưng mô hình trên đủ để suy luận **quan hệ cha–con, vòng đời và mã thoát**.

### 4.1. Child có thể kế thừa những gì?

Khi khởi chạy child từ shell, các thông tin thường có liên quan:

- **Working directory** tại lúc spawn.
- **Biến môi trường đã export**, không tự bao gồm mọi biến riêng tư của shell.
- **stdin, stdout, stderr** và file descriptors/handles được kế thừa theo cấu hình.
- Một số thông tin liên quan tới **session, process group, quyền, resource limit** tùy OS và cơ chế spawn.
- Tham số lệnh đã được caller/launcher thiết lập.

Child **không có kênh tự động để đổi ngược** biến shell, cwd hoặc function của parent. Nếu child cần trả kết quả, hãy dùng stdout/file/socket/IPC hoặc exit status theo giao thức rõ ràng.

### 4.2. Thực hành một parent và một child

~~~bash
printf 'Parent BASHPID=%s\n' "$BASHPID"

bash -c '
    printf "Child: BASHPID=%s PPID=%s\n" "$BASHPID" "$PPID"
    sleep 1
    printf "Child finished\n"
' &

child_pid=$!
printf 'Parent recorded PID=%s\n' "$child_pid"

wait "$child_pid"
rc=$?
printf 'Child exit status=%s\n' "$rc"
~~~

Trong ví dụ Bash tự chứa này, <code>bash -c</code> tạo child; <code>&amp;</code> đưa job chạy nền, và <code>$!</code> lưu PID liên quan đến job nền vừa bắt đầu. Với lời gọi đơn giản tới Bash con, <code>$!</code> thường chính là PID Bash con. <code>wait</code> đợi job/child và nhận kết quả.

**Không có thứ tự log cha/con cố định**: chúng có thể chạy chồng lấp theo lịch của OS. Nếu Bash con kết thúc rất nhanh, việc <code>ps</code> quan sát child ở giữa có thể không còn thấy nó.

## 5. Một dòng trong script có phải một process không?

Không. Các lệnh có nguồn gốc khác nhau:

~~~bash
#!/usr/bin/env bash

name='Lan'
printf 'Hello, %s\n' "$name"
cd /tmp || exit 1
sleep 2
~~~

- <code>name='Lan'</code> là phép gán thực thi bởi Bash.
- <code>printf</code> thường là **Bash builtin**.
- <code>cd</code> là builtin để đổi working directory của Bash đang chạy script.
- <code>sleep</code> thường là **external executable**, có thể chạy trong child process; shell cũng có tối ưu hóa tùy vị trí lệnh.

Không thể đếm số process chỉ bằng cách đếm số dòng script.

### 5.1. Chạy script mới khác source file hiện tại

Giả sử file <code>settings.sh</code> chứa:

~~~bash
MY_FLAG='enabled'
~~~

Khi chạy bằng:

~~~bash
bash ./settings.sh
printf 'MY_FLAG=<%s>\n' "${MY_FLAG-}"
~~~

file chạy trong **Bash khác**, nên biến thay trong child không tự quay về shell gọi. Nếu muốn nạp cấu hình vào chính shell hiện tại:

~~~bash
source ./settings.sh
printf 'MY_FLAG=%s\n' "$MY_FLAG"
~~~

<code>source</code> không tạo một process chỉ vì đọc file; mã được thực thi trong shell hiện tại. Nhưng nếu file sourced tự gọi external executable hoặc mở process nền, những lệnh đó **vẫn tạo thêm process**.

**Cảnh báo:** source một file không tin cậy có thể sửa biến, cwd, PATH, trap và các thiết lập shell của caller; hãy kiểm soát nguồn file.

### 5.2. Function không mặc định là process mới

~~~bash
show_pid() {
    printf 'Function BASHPID=%s\n' "$BASHPID"
}
printf 'Shell BASHPID=%s\n' "$BASHPID"
show_pid
~~~

Một Bash function được gọi bình thường thường chạy trong shell hiện tại. Không cần fork chỉ để gọi function. Nếu function nằm trong một pipeline hoặc được đưa ra nền, ngữ cảnh có thể thay đổi:

~~~bash
show_pid | cat
~~~

Trong pipeline Bash thông thường, chặng function có thể chạy ở subshell environment; vì vậy PID và sự tồn tại của biến sau pipeline có thể khác với gọi trực tiếp.

### 5.3. Subshell và nhóm lệnh

~~~bash
printf 'Parent BASHPID=%s\n' "$BASHPID"

(
    printf 'Subshell BASHPID=%s\n' "$BASHPID"
    cd /tmp || exit 1
)

printf 'Parent PWD=%s\n' "$PWD"
~~~

Dấu ngoặc tròn <code>( ... )</code> tạo môi trường subshell Bash. Trên Unix trong trường hợp thông thường, shell thực hiện nhóm này trong một process riêng, nên thay đổi <code>cd</code> không quay về shell cha.

Đối chiếu với nhóm dấu ngoặc nhọn:

~~~bash
{
    printf 'Group in current shell: %s\n' "$BASHPID"
    local_value='set in current shell'
}
printf '%s\n' "$local_value"
~~~

Dấu <code>{ ...; }</code> chỉ nhóm lệnh, **không mặc định tạo một process riêng**. Tuy nhiên, nhóm có thể nằm trong một pipeline, subshell hoặc lời gọi background khiến hành vi khác.

### 5.4. Command substitution cũng là một dạng môi trường tách biệt

~~~bash
value=$(printf 'result\n')
printf 'Value=%s\n' "$value"
~~~

<code>$(...)</code> thu stdout để thay vào biểu thức. Với Bash, lệnh bên trong chạy trong một **subshell environment**; chi tiết tối ưu/tiến trình có thể khác theo trường hợp. Thay đổi biến ở trong không tự truyền ngược ra caller.

Command substitution còn **bỏ các newline cuối** của stdout và không phải công cụ giữ dữ liệu binary có NUL nhúng. Đừng dùng nó để chứng minh ranh giới process bằng cách chỉ nhìn nội dung text.

## 6. exec: cùng một PID có thể chạy chương trình mới

Câu lệnh Bash builtin <code>exec</code> yêu cầu **thay shell hiện tại** bằng một executable ngoài:

~~~bash
bash -c '
    printf "Before exec: BASHPID=%s\n" "$BASHPID"
    exec sleep 2
'
~~~

Trong lời gọi trên, có một tiến trình Bash con để tránh thay shell tương tác bạn đang dùng. Khi <code>exec sleep 2</code> thành công, PID của Bash con **trở thành PID của tiến trình chạy sleep**; shell con không tiếp tục câu lệnh nào phía sau.

Khái niệm:

~~~text
Trước exec:  parent shell → child bash (PID=C)
Sau exec:    parent shell → sleep      (PID=C)
~~~

Đây là lý do **PID không gắn vĩnh viễn với tên executable**. Một ảnh chụp lúc đầu cho thấy Bash, lúc sau cho thấy sleep nhưng vẫn có thể là cùng PID.

### 6.1. exec trong container entrypoint

Một entrypoint Bash thường chuẩn bị cấu hình rồi kết thúc bằng:

~~~bash
#!/usr/bin/env bash

# Thiet lap tham so va environment.
exec my_server --config './server.conf'
~~~

Cách này cho phép server **thay thế shell entrypoint**, thuận tiện hơn cho một số cơ chế theo dõi PID và chuyển tín hiệu. Nhưng server vẫn có thể tạo child; trong PID namespace, cần giải quyết việc dọn zombie và shutdown theo kiến trúc container.

<code>my_server</code> chỉ là executable minh họa, **không phải chương trình chắc chắn đã cài**.

### 6.2. Không suy luận quá mức từ bash -c

~~~bash
bash -c 'sleep 2'
~~~

Bash có thể tối ưu lời gọi external cuối bằng <code>exec</code>, nên **không thể khẳng định mọi lúc đều có hai process Bash và sleep cùng tồn tại**. Khi muốn tự chứng minh exec, dùng câu lệnh <code>exec</code> tường minh trong một Bash con như ví dụ ở trên.

## 7. Xem cây trên Unix: ps, pstree, /proc

### 7.1. ps và các cột quan trọng

Trên Linux với bộ công cụ procps-ng:

~~~bash
ps -o pid,ppid,pgid,sid,stat,comm -p "$BASHPID"
~~~

| Cột | Ý nghĩa | Điều không nên nhầm |
| --- | --- | --- |
| <code>PID</code> | ID tiến trình | Không vĩnh viễn; có thể tái sử dụng |
| <code>PPID</code> | ID parent hiện tại | Không phải lịch sử toàn bộ vòng đời |
| <code>PGID</code> | ID process group | Không phải cùng nghĩa với PPID |
| <code>SID</code> | ID session | Không đồng nhất với terminal hay shell |
| <code>STAT</code> | Trạng thái và cờ phụ | Tên/ký hiệu có thể khác theo nền tảng |
| <code>COMM</code> | Tên lệnh/tên task | Không phải toàn bộ chuỗi argv |

Các tùy chọn và cột <code>ps</code> **không hoàn toàn portable** giữa Linux, macOS và BSD. Ví dụ trên hướng tới Linux; hãy kiểm tra manual của máy đích nếu khác.

Xem toàn bộ cây theo phong cách procps-ng (có thể dài):

~~~bash
ps -ef --forest
~~~

Cây được in là **ảnh chụp**, không phản ánh chính xác toàn bộ lịch sử spawn. Trong thời gian <code>ps</code> đọc dữ liệu, process vẫn có thể được tạo hoặc chết.

### 7.2. pstree trên hệ có cài

~~~bash
pstree -ap "$BASHPID"
~~~

Công cụ <code>pstree</code> không được cài trên mọi hệ Unix. Trên Linux với phiên bản hỗ trợ, <code>-p</code> hiển thị PID và <code>-a</code> hiển thị argv; kết quả giúp quan sát những process con đang sống lúc lấy mẫu.

**Không coi dòng lệnh hiển thị là nguồn đáng tin tuyệt đối**: tên hoặc argv có thể bị rút ngắn, thay đổi, và một số tiến trình có thể đã thoát trước khi bạn nhìn thấy.

### 7.3. Thử xem child khi còn đang chạy

~~~bash
bash -c '
    printf "Child BASHPID=%s\n" "$BASHPID"
    sleep 8
    printf "Child done\n"
' &

child_pid=$!
ps -o pid,ppid,stat,comm -p "$child_pid"

wait "$child_pid"
printf 'Exit status=%s\n' "$?"
~~~

Thời gian <code>sleep 8</code> là để đủ cơ hội quan sát. Không bắt buộc kết quả <code>ps</code> luôn có đúng một dòng child nếu tiến trình bị dừng/hủy hoặc runtime khác thường.

### 7.4. /proc chỉ là một giao diện có điều kiện trên Linux

Trên Linux có <code>/proc</code> được mount và quyền đọc phù hợp:

~~~bash
grep -E '^(Name|State|Pid|PPid|NSpid):' "/proc/$BASHPID/status"
~~~

File <code>/proc/<PID>/status</code> có thể chứa thông tin tên, trạng thái, PID, PPID và PID theo namespace khi kernel hỗ trợ. **Không áp dụng nguyên xi đường dẫn này cho macOS hoặc Windows.**

Trong container, <code>NSpid</code> khi có có thể làm rõ vì sao số PID được nhìn từ các namespace khác nhau.

## 8. Pipeline thường có nhiều process anh em

Ví dụ:

~~~bash
printf 'alpha\nbeta\ngamma\n' | grep 'a' | wc -l
~~~

Bash nối stdout chặng trước vào stdin chặng sau. Với các external commands, shell thường khởi chạy mỗi chặng dưới dạng process, và các chặng có thể **chạy chồng lấp**.

~~~mermaid
flowchart TD
    S["Bash shell"] -->|"parent–child"| A["Chặng 1: producer"]
    S -->|"parent–child"| B["Chặng 2: grep"]
    S -->|"parent–child"| C["Chặng 3: wc"]
    A -.->|"pipe dữ liệu"| B
    B -.->|"pipe dữ liệu"| C
~~~

Trong một pipeline shell thông thường, <code>grep</code> và <code>wc</code> thường là những child **cùng cha** (shell), không phải process chặng sau là child của chặng trước. Đường truyền byte trong pipe và quan hệ PID–PPID là **hai lớp độc lập**.

Các chặng dùng Bash builtin cũng có thể chạy trong subshell environment, với ngoại lệ đặc biệt như <code>lastpipe</code> trong điều kiện phù hợp. Vì vậy sơ đồ chỉ mô tả trường hợp process phổ biến, không buộc mọi builtin luôn có PID riêng.

### 8.1. Biến shell trong chặng pipeline

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count in parent=%s\n' "$count"
~~~

Trong Bash điển hình, vòng <code>while</code> là một chặng pipeline ở subshell, nên biến <code>count</code> ngoài shell có thể vẫn bằng 0.

Nếu bạn đọc từ file và muốn giữ thay đổi biến:

~~~bash
count=0
while IFS= read -r line || [[ -n $line ]]; do
    count=$((count + 1))
done < './records.txt'
printf 'Count=%s\n' "$count"
~~~

Ví dụ giả định <code>records.txt</code> có tồn tại. Dùng redirect thay vì <code>cat file | while ...</code> giảm việc tạo pipeline chỉ để đọc file và tránh vấn đề scope thông thường.

### 8.2. Pipeline và mã thoát

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1=%s Stage 2=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Bash mặc định thường dùng exit status **chặng cuối** làm status chung của pipeline, nên một lỗi ở chặng trước có thể bị che. Mảng <code>PIPESTATUS</code> chứa mã từng chặng của pipeline vừa hoàn thành; phải **sao chép ngay sau pipeline** trước khi thực thi lệnh khác.

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'With pipefail=%s\n' "$rc"
)
~~~

<code>pipefail</code> giúp phản ánh mã khác 0 của chặng thất bại ngoài cùng bên phải; nếu mọi chặng trả 0, pipeline trả 0. Điều này quan trọng khi cây process tạo ra dữ liệu theo nhiều bước và producer có thể lỗi dù consumer cuối đã thành công.

## 9. Background job: & và $! không thay cho wait

~~~bash
sleep 2 &
job_pid=$!

printf 'Started background job PID=%s\n' "$job_pid"
wait "$job_pid"
rc=$?
printf 'Completed with status=%s\n' "$rc"
~~~

Dấu <code>&amp;</code> yêu cầu Bash không đợi job hoàn tất trước khi tiếp tục lệnh tiếp theo. <code>$!</code> cung cấp PID liên quan tới job nền gần nhất; với lời gọi một chương trình ngoài đơn giản, nó thường là PID chương trình đó.

**Tuy nhiên <code>&amp;</code> không có nghĩa là:**

- Child chắc chắn sống lâu hơn shell cha.
- Child không nhận tín hiệu từ terminal.
- Child được tách hẳn khỏi session hoặc process group hiện tại.
- Child tự ghi log, tự retry hoặc được dọn sau khi script kết thúc.
- Shell cha tự biết kết quả thành công nếu không gọi <code>wait</code> hoặc cơ chế đồng bộ khác.

### 9.1. Nhiều job nền: giữ đúng PID từng job

~~~bash
sleep 1 &
pid_a=$!

sleep 2 &
pid_b=$!

wait "$pid_a"
rc_a=$?

wait "$pid_b"
rc_b=$?

printf 'A=%s B=%s\n' "$rc_a" "$rc_b"
~~~

Đây là cách ghi lại và đợi hai child được script tạo, **không tự động gửi tín hiệu tới process ngoài phạm vi**. Kết quả có thể là 0/0 khi cả hai hoàn tất bình thường.

Trong Bash, <code>wait</code> không có PID có thể đợi các job con đã biết theo ngữ nghĩa của shell; nhưng để liên kết kết quả với từng tác vụ, hãy lưu PID hoặc dùng cơ chế giám sát job có nhãn rõ ràng.

### 9.2. Một background pipeline có thể gồm nhiều PID

~~~bash
printf 'hello\n' | cat &
job_pid=$!
wait "$job_pid"
~~~

Đây là **một job nền** nhưng có thể bao gồm nhiều process. Với một background pipeline, <code>$!</code> thường liên quan PID của **chặng cuối** hoặc job theo cơ chế Bash, **không phải danh sách mọi PID trong pipeline**. Đừng dùng một PID duy nhất như bằng chứng rằng bạn đã quản lý hết mọi child/grandchild.

Muốn kiểm soát trọn nhóm process, cần hiểu process group/session, hoặc thiết kế wrapper/process manager phù hợp thay vì suy luận một cây chỉ từ <code>$!</code>.

### 9.3. jobs, fg, bg áp dụng trong ngữ cảnh job control

Trong phiên Bash tương tác có job control:

~~~bash
sleep 30 &
jobs -l
~~~

Bash thường liệt kê job, trạng thái và PID liên quan. Bạn có thể dùng <code>fg %1</code> hoặc <code>bg %1</code> để chuyển job khi **job %1 thuộc shell hiện tại và tồn tại**. Đây là thao tác tương tác; không nên sao chép cứng <code>%1</code> vào script CI vì job ID phụ thuộc phiên và có thể trỏ đến job khác.

Trong shell không tương tác, job control thường tắt theo mặc định. Vì vậy <code>jobs</code>, <code>fg</code> và <code>bg</code> không có cùng ngữ nghĩa áp dụng như trong terminal tương tác.

## 10. Vòng đời tiến trình: chạy, chờ, dừng và kết thúc

Một tiến trình không chỉ có hai trạng thái “có/không”. Trên Linux, <code>ps</code> thường cho biết trạng thái bằng ký tự trong cột <code>STAT</code>.

| Trạng thái Linux thường gặp | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| <code>R</code> | Đang chạy hoặc sẵn sàng chạy (*runnable*) | Không có nghĩa đang chiếm CPU 100% |
| <code>S</code> | Ngủ/chờ có thể bị ngắt (*interruptible sleep*) | Thường đang chờ I/O, timer hoặc điều kiện |
| <code>D</code> | Chờ không ngắt theo cách thông thường (*uninterruptible sleep*) | Thường liên quan I/O kernel; không mặc định là lỗi |
| <code>T</code> | Đang dừng bởi signal/job control hoặc theo dõi | Cần xác định nguyên nhân |
| <code>Z</code> | Zombie: đã kết thúc nhưng thông tin status chưa được thu hồi | Không còn chạy mã nghiệp vụ |
| Ký hiệu bổ sung | Ví dụ <code>+</code>, <code>s</code>, <code>l</code> | Phụ thuộc nền tảng và công cụ <code>ps</code> |

Các ký hiệu này là quy ước thường gặp của **Linux procps**, không phải bảng chung cho mọi OS.

### 10.1. Chờ không đồng nghĩa bị treo

Một child gọi <code>sleep</code> sẽ phần lớn thời gian ở trạng thái chờ. Một server chờ socket hoặc một producer chờ pipe có thể cũng không tiêu thụ CPU trong lúc chờ. Cần kết hợp **thời gian, trạng thái, tài nguyên và mục tiêu công việc** trước khi kết luận tiến trình bị treo.

~~~bash
sleep 5 &
child=$!

ps -o pid,ppid,stat,comm -p "$child"
wait "$child"
~~~

Đây là bài kiểm tra nhỏ, an toàn, không cần quyền quản trị. Sau <code>wait</code>, thông thường <code>sleep</code> đã kết thúc nên một lời gọi <code>ps</code> muộn hơn có thể không còn thấy nó.

## 11. Zombie: child đã kết thúc nhưng parent chưa thu hồi

Trên Unix, khi child kết thúc, kernel cần giữ một lượng thông tin như **exit status** để parent có thể thu hồi bằng <code>wait</code>/<code>waitpid</code>. Nếu parent chưa thu hồi, child có thể xuất hiện ở trạng thái **zombie** (<code>Z</code>).

~~~mermaid
flowchart TD
    A["Parent khởi tạo child"] --> B["Child đang chạy"]
    B -->|"exit"| C["Child đã kết thúc, giữ status"]
    C -->|"Parent chưa wait"| D["Có thể quan sát zombie"]
    D -->|"Parent wait/reap"| E["Entry được thu hồi"]
    C -->|"Parent thu hồi kịp"| E
~~~

Các điểm cốt lõi:

- Zombie **không phải** một child vẫn đang chạy mã.
- Zombie thường **không còn giữ bộ nhớ thực thi như process đang hoạt động**, nhưng vẫn chiếm một entry/quyền quản lý cần được thu hồi.
- Gửi <code>SIGTERM</code> hoặc <code>SIGKILL</code> trực tiếp tới zombie **không làm nó chạy tiếp để tự dọn**.
- Giải pháp đúng là parent **thu hồi trạng thái**; nếu parent thoát, cơ chế reparenting/reaping của hệ thống có thể xử lý theo quy tắc OS.
- Hệ thống có thể có quy tắc auto-reap theo cấu hình signal/OS, nên không phải mọi child đã kết thúc đều quan sát được zombie.

### 11.1. Dùng wait để thu hồi child của chính mình

~~~bash
bash -c 'exit 12' &
pid=$!

wait "$pid"
rc=$?

printf 'Child finished with exit=%s\n' "$rc"
~~~

Trong Bash, <code>wait</code> không chỉ chặn cho tới khi child kết thúc mà còn giúp lấy **trạng thái kết thúc** của child/job được shell theo dõi.

Khi dùng <code>set -e</code>, một <code>wait</code> trả khác 0 có thể khiến script thoát trong những ngữ cảnh nhất định. Để xử lý lỗi tường minh:

~~~bash
if wait "$pid"; then
    printf 'Child succeeded\n'
else
    rc=$?
    printf 'Child returned %s\n' "$rc" >&2
fi
~~~

Đoạn này giả định <code>pid</code> vẫn trỏ tới job/child mà shell gọi biết và chưa bị xử lý theo cách khác. **Không nên gọi wait nhiều lần rồi mặc định kết quả lần sau vẫn là status gốc**, vì khả năng lưu status và kết quả khi PID không hợp lệ phụ thuộc shell/ngữ cảnh.

### 11.2. Trẻ mồ côi khác zombie

Một **orphan** là child vẫn còn sống sau khi parent ban đầu kết thúc. Nó có thể tiếp tục chạy, tùy signal, session, terminal, chính sách process manager hoặc cơ chế OS.

Một **zombie** là process đã kết thúc nhưng chưa được thu hồi trạng thái. Hai khái niệm nói về **hai trạng thái/vấn đề khác nhau**:

| Thuật ngữ | Child còn thực thi mã không? | Vấn đề quản lý |
| --- | --- | --- |
| Running/sleeping child | Có thể còn công việc | Cha cần theo dõi và chờ nếu phù hợp |
| Zombie | Không | Cha phải thu hồi exit status |
| Orphan còn sống | Có thể | Được reparent; cần quản lý lifecycle bằng cơ chế phù hợp |

Không viết script thử nghiệm tạo ra hàng loạt zombie thật chỉ để xem cột <code>Z</code> trong production; dùng mô hình và ví dụ <code>wait</code> là đủ cho kỹ năng cơ bản.

## 12. Khi parent thoát: orphan và reparenting

Trên Linux/Unix, nếu parent kết thúc khi child vẫn còn sống, kernel có cơ chế đổi parent cho child đang tồn tại (*reparenting*). Child thường được giao cho một **init/reaper** phù hợp hoặc tiến trình **subreaper** trong hệ thống/namespace.

~~~text
Trước:
init/reaper
  └── parent (PID=P)
      └── child (PID=C)

Sau khi parent thoát:
init/reaper hoặc subreaper
  └── child (PID=C, PPID mới)
~~~

**Không phải mọi child đều chuyển thẳng về PID 1 của host.** Trên Linux còn có subreaper và PID namespaces, đặc biệt trong container. PPID là quan hệ quan sát ở thời điểm sau reparent, không phải chứng cứ về ai **ban đầu** tạo child.

### 12.1. Parent chết có tự giết child không?

**Không có quy tắc Unix tổng quát rằng parent chết thì mọi child bị giết.** Tuy nhiên, child vẫn có thể nhận ảnh hưởng từ:

- <code>SIGHUP</code> khi session/terminal bị đóng trong một số tình huống.
- Signal do terminal gửi cho **foreground process group**.
- Cơ chế job control của shell.
- Service manager, container runtime, cgroup hoặc process supervisor chủ động dừng cả nhóm.
- Pipe/FD bị đóng khi parent chết, làm child đọc EOF hoặc ghi gặp <code>SIGPIPE</code>.
- Các quy định riêng của hệ điều hành hoặc launcher.

Do vậy câu “child luôn sống tiếp sau khi parent chết” cũng sai. Hành vi cần được xác định theo **session, process group, tài nguyên và process manager** đang dùng.

### 12.2. nohup và dấu & không giống nhau

~~~bash
my_long_task &
~~~

Cú pháp trên chạy một job nền theo shell, nhưng không tự bảo đảm sống sau khi logout.

~~~bash
nohup my_long_task > './task.log' 2>&1 &
~~~

<code>nohup</code> thường làm chương trình được gọi **bỏ qua SIGHUP**, còn stdout/stderr được chuyển hướng rõ. Nhưng lệnh này cũng không biến child thành dịch vụ được giám sát, không tự restart khi crash, và **không bảo đảm sống qua mọi chính sách đóng phiên hoặc shutdown**.

Nếu công việc dài, quan trọng và cần giám sát, hãy dùng job scheduler, service manager hoặc cơ chế process supervision phù hợp. <code>my_long_task</code> chỉ là chương trình minh họa; không chạy nếu chưa biết tác dụng và môi trường.

## 13. Process group, session và terminal điều khiển

Ngoài PID/PPID, hệ Unix có những quan hệ nhóm quan trọng:

- **Process group (PGID):** nhóm tiến trình để quản lý tín hiệu và job control; nhiều process trong cùng pipeline có thể thuộc một group.
- **Session (SID):** nhóm các process group liên quan đến một phiên.
- **Controlling terminal:** terminal gắn với một session theo các quy tắc nhất định.
- **Foreground process group:** group mà terminal hiện cho nhận các tín hiệu từ phím điều khiển như Ctrl+C.

~~~mermaid
flowchart TD
    T["Terminal điều khiển"] --> S["Session SID=S"]
    S --> FG["Foreground process group PGID=A"]
    S --> BG["Background process group PGID=B"]
    FG --> P1["Process 1"]
    FG --> P2["Process 2"]
    BG --> P3["Process 3"]
~~~

**Quan hệ process group không trùng quan hệ cha–con.** Một group có thể chứa nhiều process anh em; một process parent có thể không thuộc cùng group với mọi descendant của nó.

### 13.1. Ctrl+C thường gửi tín hiệu cho cả foreground process group

Trong terminal tương tác Unix, Ctrl+C thường khiến terminal driver gửi **SIGINT** tới **foreground process group**, chứ không phải chỉ PID của shell hoặc chỉ process đang in ra màn hình.

Khi chạy foreground pipeline như:

~~~bash
cat './large.log' | grep 'ERROR' | less
~~~

nhấn Ctrl+C có thể ảnh hưởng tới **nhiều chặng** thuộc process group đang ở foreground. Hành vi thực tế còn phụ thuộc shell, terminal settings và các process có xử lý/ignore SIGINT hay không.

Đừng gửi tín hiệu tới một PID bất kỳ rồi gọi đó là “hủy pipeline”: một PID có thể chỉ đại diện một chặng, trong khi các chặng khác vẫn sống.

### 13.2. Ctrl+Z, bg và fg có điều kiện sử dụng

Ở shell tương tác có job control, Ctrl+Z thường gửi **SIGTSTP** cho foreground group. Shell có thể giữ thông tin job ở trạng thái stopped để bạn dùng:

~~~bash
jobs -l
~~~

Các lệnh <code>fg %1</code> hoặc <code>bg %1</code> chỉ có ý nghĩa nếu **job %1 thuộc shell hiện tại** và tồn tại. Không chạy tùy tiện các lệnh này trong phiên có job quan trọng; chọn chính xác job được phép quản lý.

Trong CI hoặc script không tương tác, job control thường không bật, nên đừng thiết kế automation dựa vào việc một tác vụ tự trở về foreground bằng <code>fg</code>.

### 13.3. setsid và process tách session

Một chương trình hoặc công cụ như <code>setsid</code> trên những hệ hỗ trợ có thể tạo session mới. Nhưng tách session **không tự** cung cấp logging, monitoring, restart hoặc quyền thay đổi. Nếu yêu cầu chạy daemon/service đáng tin cậy, nên dùng service manager thay vì phối hợp thủ công nhiều lệnh detach mà không quản lý vòng đời.

## 14. Signal là thông điệp điều khiển, không phải lệnh xóa tiến trình

Trên Unix, signal có thể được dùng để yêu cầu hoặc buộc process thay đổi trạng thái:

| Signal thường gặp | Ý nghĩa thực tế | Điểm cần nhớ |
| --- | --- | --- |
| <code>SIGTERM</code> | Yêu cầu kết thúc theo cơ chế mặc định | Ứng dụng có thể bắt và dọn tài nguyên |
| <code>SIGINT</code> | Yêu cầu ngắt, thường từ Ctrl+C | Có thể gửi cho cả foreground group |
| <code>SIGHUP</code> | Tín hiệu liên quan terminal/session hoặc yêu cầu reload theo quy ước | Ý nghĩa cụ thể do ứng dụng xác định |
| <code>SIGCHLD</code> | Thông báo trạng thái child thay đổi | Parent vẫn cần thu hồi status thích hợp |
| <code>SIGSTOP</code> | Dừng tiến trình không thể bắt/ignore | Không tương đương kết thúc |
| <code>SIGCONT</code> | Tiếp tục tiến trình bị dừng | Không tự chứng minh công việc đã hoàn tất |
| <code>SIGKILL</code> | Buộc kernel kết thúc, không thể bắt hay xử lý cleanup trong process | Chỉ dùng sau khi đã cân nhắc hệ quả |

### 14.1. Gửi SIGTERM tới đúng child do mình tạo

~~~bash
sleep 30 &
child_pid=$!

kill -TERM "$child_pid"
wait "$child_pid"
rc=$?

printf 'Child wait status=%s\n' "$rc"
~~~

Ví dụ này **chỉ gửi signal tới process <code>sleep</code> vừa do script khởi chạy**, không dùng PID đoán từ hệ thống. Trạng thái có thể tương ứng kết thúc vì SIGTERM, thường là <code>143 = 128 + 15</code> trong Bash trên Linux, nhưng không dùng giá trị đó như một chuẩn portable tuyệt đối.

Một process có thể hoàn tất hoặc bị dừng bởi nguyên nhân khác giữa thời điểm lấy PID và gửi tín hiệu. Trong sản phẩm thật, cần có ownership/lifecycle rõ ràng, và không nên quản lý process lâu dài chỉ bằng một PID lưu trữ không xác minh.

### 14.2. kill -0 chỉ kiểm tra được một phần

~~~bash
kill -0 "$child_pid" 2>/dev/null
~~~

Trong Bash/Unix, signal số 0 không yêu cầu kết thúc process; thường dùng để kiểm tra **PID tồn tại và caller có quyền gửi signal theo quy tắc OS**.

Nhưng thành công **không chứng minh process đang thực hiện công việc**, **không phân biệt zombie hoàn chỉnh**, và **không bảo đảm PID vẫn chỉ cùng process ở thời điểm hành động sau**. Vì vậy <code>kill -0</code> không thay thế process handle, wait hay hệ thống supervision.

### 14.3. Vì sao không gửi kill tới PID âm khi chưa hiểu PGID?

Trên Unix, các API và công cụ signal có thể dùng **process-group targeting** với giá trị âm. Nếu nhầm một PGID hoặc dùng giá trị từ PID không xác minh, bạn có thể dừng **nhiều process không liên quan** trong cùng group.

Trong bài thực hành này, **chỉ sử dụng PID child vừa được tạo** và chờ nó. Việc dừng cả process group cần chính sách ownership, cách tạo group và kiểm tra PGID cụ thể; không mặc định <code>kill -TERM -$pid</code> là cách dọn toàn bộ cây.

## 15. Xử lý exit code của nhiều child

Khi parent tạo nhiều child, mỗi child có trạng thái độc lập. Chỉ nhìn status của lệnh shell cuối cùng thường **không đủ**:

~~~bash
bash -c 'sleep 1; exit 0' &
pid_ok=$!

bash -c 'sleep 1; exit 7' &
pid_bad=$!

wait "$pid_ok"
rc_ok=$?

wait "$pid_bad"
rc_bad=$?

printf 'Success task=%s; failing task=%s\n' "$rc_ok" "$rc_bad"
~~~

Ở đây cần **lưu hai PID** và **đọc hai kết quả**. Nếu bạn chỉ gọi <code>echo</code> sau khi backgrounding và kiểm tra <code>$?</code>, bạn có thể chỉ thấy status của <code>echo</code>, không phải trạng thái tác vụ nền.

### 15.1. wait -n là tính năng Bash, không phải POSIX sh chung

Bash hiện đại có thể dùng <code>wait -n</code> để đợi **một job/child tiếp theo hoàn thành** trong số những child được shell theo dõi. Nó hữu ích cho worker pool, nhưng chi tiết hỗ trợ và khả năng nhận biết **PID nào** vừa xong phụ thuộc phiên bản Bash và tùy chọn như <code>-p</code> khi có.

Nếu chỉ cần hai job như ví dụ trên, dùng <code>wait "$pid"</code> riêng cho từng process rõ ràng hơn, tương thích với nhiều môi trường hơn.

### 15.2. Một process báo 0 không có nghĩa mọi descendant đều thành công

Script có thể gọi con ở nền rồi trả 0 ngay mà chưa chờ child đó. Khi ấy **mã thoát của script cha** có thể là 0 dù một child khác kết thúc thất bại sau đó.

Với job CI, hãy định nghĩa rõ: khi nào được coi là hoàn thành, child nào phải được đợi, có chấp nhận kết quả một phần không, và trạng thái nào được trả về cho scheduler.

## 16. Dọn child của chính script khi kết thúc

Script tạo background job phải thiết kế ai chịu trách nhiệm **dừng và thu hồi** child nếu script lỗi hoặc bị hủy.

Ví dụ chỉ quản lý child do chính script khởi chạy:

~~~bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
    if [[ -n $child_pid ]]; then
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid" 2>/dev/null || true
    fi
}
trap cleanup EXIT

sleep 3 &
child_pid=$!

if wait "$child_pid"; then
    child_pid=''
    printf 'Worker completed\n'
else
    rc=$?
    child_pid=''
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Giải thích:

- <code>$!</code> lưu PID child vừa được khởi chạy; script không dùng PID không rõ nguồn gốc.
- <code>trap cleanup EXIT</code> gọi cleanup khi shell kết thúc qua những đường thích hợp. **Không** có cơ hội cleanup trong trường hợp <code>SIGKILL</code> hoặc một số kiểu crash.
- <code>kill -TERM</code> yêu cầu child dừng trước; <code>wait</code> cố thu hồi status.
- Nếu đã <code>wait</code> xử lý xong child, đặt <code>child_pid=''</code> để cleanup không gửi tín hiệu nhầm vào PID đã hoàn tất.
- Những lỗi cleanup được bỏ qua **có chủ đích**, không phải cách xử lý lỗi cho mọi lệnh.

**Giới hạn:** mẫu này chỉ quản lý một direct child. Nếu nó tự spawn thêm descendant, dừng direct child không tự động dừng cả cây. Cần process group/supervisor được thiết kế đúng hoặc cơ chế theo dõi của OS, không chỉ một PID.

### 16.1. Đừng đánh mất mã lỗi khi ghi log

~~~bash
# Mau de nham:
# some_tool
# printf 'Finished\n'
# exit $?
~~~

Lúc <code>exit $?</code> chạy, mã có thể đã bị thay bằng status của <code>printf</code>. Thay bằng:

~~~bash
if some_tool; then
    printf 'Completed\n'
else
    rc=$?
    printf 'Failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

<code>some_tool</code> là ví dụ minh họa. Khi kết hợp <code>wait</code>, <code>trap</code>, <code>set -e</code> và các signal, cần thử đủ nhánh thành công, thất bại và bị ngắt.

### 16.2. Mã lỗi liên quan signal cần được diễn giải đúng

Trên Unix, Bash thường biểu diễn process bị tín hiệu kết thúc bằng **128 + số hiệu signal**, ví dụ SIGINT hay có mã 130, SIGTERM hay có mã 143. Đây là quy ước quan sát của shell, không bảo đảm mọi chương trình luôn dùng cùng bảng mã. Một script cũng có thể chủ động trả một mã số như vậy. Hãy dùng **cả thông tin signal và hợp đồng ứng dụng** để kết luận.

## 17. Windows và PowerShell: có PID/parent nhưng cơ chế khác Unix

Windows cũng có process ID và thông tin process cha, nhưng cơ chế khởi chạy, object handle, console control events, Windows Job Objects và quản lý vòng đời **không phải bản sao của fork/exec/wait/signals POSIX**.

| Vấn đề | Bash/Unix thường gặp | Windows/PowerShell thường gặp |
| --- | --- | --- |
| Tạo process | Fork/exec hoặc các API spawn tương đương | API tạo tiến trình Windows, Start-Process |
| Định danh | PID và PPID trong PID namespace | Windows process ID và ParentProcessId |
| Thu kết quả | <code>wait</code>, waitpid, <code>$?</code> | Process handle/ExitCode, <code>$LASTEXITCODE</code> |
| Đợi | Bash <code>wait</code> | <code>Wait-Process</code>, Process.WaitForExit |
| Dừng | POSIX signals, process group | Stop-Process, console events, Job Objects |
| Job | Shell job control | PowerShell jobs/Windows Job Objects là cơ chế khác |
| Thay chương trình giữ PID | Unix exec | Không áp mô hình POSIX exec cơ học cho Windows |

Trên Windows, việc parent kết thúc **không có quy tắc tổng quát** rằng mọi child cũng tự kết thúc. Service manager hoặc Job Object có thể tạo chính sách riêng, nhưng chỉ khi process thực sự nằm trong cơ chế quản lý tương ứng.

### 17.1. Xem process PowerShell hiện tại

~~~powershell
Write-Output "Current PowerShell PID: $PID"

Get-Process -Id $PID |
    Select-Object ProcessName, Id, StartTime
~~~

<code>$PID</code> là biến tự động xác định process PowerShell hiện tại. <code>Get-Process</code> cung cấp thông tin process, nhưng không mặc định có một thuộc tính parent di động cho mọi nền tảng/phiên bản.

### 17.2. ParentProcessId qua CIM trên Windows

Trên Windows có CIM cmdlet và provider thích hợp:

~~~powershell
$info = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID"

$info | Select-Object ProcessId, ParentProcessId, Name, CreationDate
~~~

<code>Win32_Process.ParentProcessId</code> cho biết quan hệ parent theo cách Windows công bố. Đây là giao diện **Windows**, không dùng nguyên dạng trên Linux/macOS.

**Cẩn trọng:** ParentProcessId có thể tham chiếu process đã chết; PID có thể được tái sử dụng. Khi cần xác minh quan hệ chính xác của process lâu chạy, phải kết hợp thời gian tạo, handle hoặc cơ chế giám sát tin cậy thay vì chỉ so số ID.

### 17.3. Start-Process khởi chạy một process mới

Nếu máy có PowerShell 7 trên PATH:

~~~powershell
$child = Start-Process -FilePath 'pwsh' -ArgumentList '-NoProfile -Command "Start-Sleep -Seconds 3"' -PassThru

Write-Output "Child process ID: $($child.Id)"
$child.WaitForExit()
Write-Output "Child exit code: $($child.ExitCode)"
~~~

- <code>Start-Process</code> gọi chương trình <code>pwsh</code> thành **process khác**.
- <code>-PassThru</code> trả về đối tượng Process cho caller theo dõi.
- <code>WaitForExit()</code> đợi process tương ứng hoàn tất.
- <code>ExitCode</code> được đọc sau khi process đã thoát.
- Trên Windows, cách mở cửa sổ/console của Start-Process phụ thuộc cấu hình; trên các nền tảng khác có thể có giới hạn tham số.

Lệnh minh họa dùng đoạn <code>-Command</code> không có dữ liệu phức tạp. Với chuỗi đối số chứa khoảng trắng/dấu nháy từ người dùng, hãy hiểu <code>Start-Process -ArgumentList</code> và cách ứng dụng đích parse command line. **Không mặc định mảng chuỗi ArgumentList luôn giữ nguyên argv trên mọi phiên bản**.

Windows PowerShell 5.1 thường có executable <code>powershell.exe</code>; PowerShell 7 dùng <code>pwsh</code>. Không giả định hai chương trình là cùng runtime.

### 17.4. Wait-Process có thể đợi nhưng không phải API trả mã thoát

~~~powershell
Wait-Process -Id $child.Id
~~~

Lệnh giúp đợi process được chỉ định theo khả năng hỗ trợ, nhưng bản thân nó **không trả thẳng exit code** như một phép gán số. Khi cần status của process được khởi chạy với <code>Start-Process -PassThru</code>, nên giữ đối tượng Process và đọc <code>ExitCode</code> sau khi hoàn tất.

Không dùng PID cũ chưa xác minh để đợi hoặc dừng một process, vì PID có thể bị tái sử dụng.

## 18. PowerShell script, job và runspace không cùng nghĩa với process

### 18.1. Gọi .ps1 trong host hiện tại

~~~powershell
& './job.ps1'
~~~

PowerShell có thể chạy file <code>.ps1</code> trong **script scope** của PowerShell host hiện tại. Điều này không có nghĩa nó tự tạo **process PowerShell mới** chỉ để chạy file.

So sánh:

~~~powershell
pwsh -NoProfile -File './job.ps1'
$exitCode = $LASTEXITCODE
~~~

Dạng <code>pwsh -File</code> thực sự khởi chạy một PowerShell process khác, nếu <code>pwsh</code> được cài và tìm thấy. Caller có thể lấy exit code native của process đó qua <code>$LASTEXITCODE</code> ngay sau lời gọi.

Dòng trên giả định file script tồn tại. Kết quả từ script trong cùng PowerShell host có thể là **đối tượng .NET**, còn qua một process boundary thì dữ liệu cần đi qua các stream/định dạng truyền phù hợp.

### 18.2. Start-Job và các đối tượng Job

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job completed'
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

Đây là **PowerShell background job** do host theo dõi. Với <code>Start-Job</code> tiêu chuẩn trong nhiều phiên bản PowerShell, công việc thường chạy trong PowerShell process tách biệt. Nhưng <code>Job.Id</code> là ID của **đối tượng job PowerShell**, không phải PID hệ điều hành được đảm bảo.

<code>Wait-Job</code> chỉ đợi job đến trạng thái kết thúc; khi cần đảm bảo thành công, còn phải kiểm tra **job state, lỗi được ghi nhận và hợp đồng kết quả**. <code>Receive-Job</code> nhận lại output được job lưu giữ, không biến tất cả lỗi thành thành công.

### 18.3. Thread jobs và ForEach-Object -Parallel

Trong PowerShell 7 có:

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    "Done $_"
} -ThrottleLimit 2
~~~

<code>ForEach-Object -Parallel</code> xử lý các phần tử bằng **runspace**, không tự tạo một process OS riêng cho từng phần tử. Thread jobs (khi module/tính năng được cài) cũng thường dùng những thread/runspace trong cùng process host.

Vì vậy, **cây PID không phản ánh đầy đủ các thread** của một ứng dụng đa luồng. Một ứng dụng có thể tận dụng nhiều lõi CPU dù <code>ps</code> chỉ thấy một PID chính.

### 18.4. Stop-Process không tự dừng cả cây

~~~powershell
# Chi thuc hien sau khi xac nhan dung process minh so huu:
# Stop-Process -Id $child.Id
~~~

Dừng một PID trên Windows không bảo đảm tất cả descendants của nó đều bị dừng. Nếu cần quản lý cả nhóm, hãy dùng công cụ supervisor, launcher hoặc Windows Job Object được thiết kế để quản lý vòng đời. Đừng kết thúc hàng loạt mọi process cùng tên <code>pwsh</code> hay <code>powershell.exe</code>: có thể ảnh hưởng công việc khác.

## 19. Chẩn đoán cây tiến trình khi job có hành vi lạ

Quy trình đáng tin cậy:

1. **Xác định host:** Bash tương tác, shell CI, PowerShell, container, service manager hay IDE?
2. **Xác định cách gọi:** direct executable, <code>bash -c</code>, script qua interpreter, source, <code>pwsh -File</code> hay wrapper?
3. **Lưu danh tính child lúc tạo:** <code>$!</code> đối với job Bash đơn giản hoặc Process object của Start-Process.
4. **Quan sát cây:** PID, PPID, tên lệnh, thời điểm bắt đầu, trạng thái, PGID/SID nếu có.
5. **Phân biệt quan hệ:** stdin/stdout pipe không phải bằng chứng process cha–con.
6. **Kiểm tra vòng đời:** child đang chạy, chờ, stopped, zombie, reparented hay đã thoát?
7. **Kiểm tra tín hiệu:** Ctrl+C có gửi tới process group nào, có HUP hoặc service manager can thiệp?
8. **Kiểm tra wait/status:** parent đã đợi đúng từng child chưa? Lỗi một worker có bị che không?
9. **Xác thực trước khi dừng:** PID có thể được tái sử dụng, PPID có thể thay đổi.
10. **Kiểm tra cleanup:** có descendant nào còn chạy, giữ file descriptor/pipe hoặc ghi vào file sau khi job chính thoát?
11. **Thử ca tối thiểu:** tạo child <code>sleep</code> ngắn trong môi trường thử nghiệm thay vì tác động vào process thật.
12. **Chọn chiến lược quản lý:** dùng supervisor/process group/job object phù hợp nếu cần đảm bảo dừng cả cây.

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không còn nhìn thấy PID child | Process đã thoát trước khi lấy mẫu | Lưu và <code>wait</code> để lấy status; dùng bài thử sống lâu hơn |
| Dừng PID cha mà vẫn có process cháu | Descendant không tự bị giết theo quan hệ PPID | Quản lý nhóm bằng cơ chế đã xác minh ownership |
| Script trả mã 0 nhưng worker nền thất bại | Parent chưa đợi/đọc mã child | Lưu từng PID, đợi và tổng hợp status |
| Có trạng thái <code>Z</code> | Zombie chưa được parent thu hồi | Sửa cơ chế reap/parent hoặc supervisor |
| PPID đổi sau khi shell kết thúc | Reparenting tới reaper/subreaper | Quan sát lifecycle thay vì suy nguồn gốc từ PPID cuối |
| <code>jobs</code> trống khi mở terminal khác | Job table là trạng thái cục bộ của shell | Dùng công cụ OS để xem process cross-shell |
| Ctrl+C ảnh hưởng nhiều chặng | SIGINT gửi tới foreground group | Kiểm tra PGID và thiết kế signal handling |
| PowerShell -Parallel không tạo PID con | Runspace xử lý trong process host | Quan sát thread/runspace và đo CPU |
| ParentProcessId của Windows không còn process đó | Parent đã chết hoặc PID reuse | Đối chiếu CreationDate và handle nếu cần |
| Container còn zombie hoặc shutdown không sạch | PID 1/reaper/entrypoint xử lý child và signal chưa phù hợp | Thiết kế entrypoint/init/supervisor và wait đúng |

### 19.1. Không dùng tên process làm “quyền sở hữu”

Lệnh tra tên process như <code>pgrep</code> trên Unix hoặc <code>Get-Process</code> trên Windows có thể trả nhiều process thuộc **người dùng/job khác**. Tên giống nhau không phải lý do đủ để gửi signal.

Khi script cần dọn worker, hãy lưu handle/PID từ **lời gọi spawn của chính nó** và thiết kế group/lifecycle rõ ràng. Điều này an toàn hơn việc tìm tất cả process tên <code>python</code> hoặc <code>bash</code> rồi kết thúc.

### 19.2. Chỉ nhìn CPU thấp không kết luận zombie

Một process ngủ chờ I/O, timer hoặc mạng thường có CPU thấp dù vẫn đang làm đúng nhiệm vụ. Zombie không chạy mã, nhưng có trạng thái khác và không thể “đánh thức” chỉ bằng tăng CPU. Hãy đọc <code>STAT</code>, mã thoát, timeout và điều kiện chờ theo đúng ngữ nghĩa OS.

## 20. Bài tập thực hành có hướng dẫn kiểm tra

### Bài 1. Phân biệt PID shell và subshell

Trong Bash:

~~~bash
printf 'Outer: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'Inner: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

**Câu hỏi:** tại sao giá trị <code>$$</code> có thể giống nhau, còn <code>BASHPID</code> khác?

**Đáp án định hướng:** trong Bash, <code>$$</code> thường phản ánh shell gốc theo ngữ nghĩa của biến đặc biệt; <code>BASHPID</code> phản ánh PID Bash đang thực thi subshell. Muốn xác minh quan hệ OS, đối chiếu với công cụ <code>ps</code> trên nền tảng phù hợp.

### Bài 2. Xác định parent của một Bash con

~~~bash
printf 'Parent PID=%s\n' "$BASHPID"

bash -c '
    printf "Child PID=%s PPID=%s\n" "$BASHPID" "$PPID"
    sleep 2
    printf "Done\n"
' &

pid=$!
wait "$pid"
~~~

**Câu hỏi:** cha và con thường có quan hệ PID/PPID thế nào? Vì sao dòng output có thể xuất theo thứ tự khác nhau?

**Đáp án:** Bash con thường thấy PPID tương ứng với Bash cha đã khởi tạo nó trong trường hợp trực tiếp; thứ tự log phụ thuộc lịch chạy. Không suy ra quan hệ chỉ từ thứ tự các dòng output.

### Bài 3. Builtin có luôn tạo process mới?

~~~bash
printf 'Before=%s\n' "$BASHPID"

do_work() {
    printf 'Function=%s\n' "$BASHPID"
}
do_work
printf 'After=%s\n' "$BASHPID"
~~~

**Câu hỏi:** vì sao ba số thường bằng nhau?

**Đáp án:** <code>printf</code> builtin và lời gọi function thông thường được Bash thực thi trong shell hiện tại; không bắt buộc tạo process con cho từng lệnh.

### Bài 4. So sánh source với bash script.sh

Giả sử <code>config.sh</code> có nội dung:

~~~bash
PROJECT_MODE='test'
~~~

Thử trong Bash:

~~~bash
PROJECT_MODE='before'
bash ./config.sh
printf 'After bash=%s\n' "$PROJECT_MODE"

source ./config.sh
printf 'After source=%s\n' "$PROJECT_MODE"
~~~

**Kỳ vọng:** sau <code>bash ./config.sh</code>, biến shell cha vẫn là <code>before</code>; sau <code>source</code>, biến thường thành <code>test</code>. Giải thích vì sao điều này liên quan **môi trường thực thi** chứ không phải chỉ cú pháp tên lệnh.

### Bài 5. Thực hành wait và exit status

~~~bash
bash -c 'sleep 1; exit 5' &
pid=$!

if wait "$pid"; then
    printf 'Unexpected success\n'
else
    rc=$?
    printf 'Expected code=%s\n' "$rc"
fi
~~~

**Kỳ vọng:** mã 5 được caller nhận qua <code>wait</code> trong ví dụ này. Hãy giải thích vì sao chỉ lấy <code>$?</code> sau một câu <code>printf</code> sẽ không còn là mã của worker.

### Bài 6. Pipeline là quan hệ dữ liệu hay quan hệ cha–con?

~~~bash
printf 'A\nB\n' | grep 'A' | wc -l
~~~

**Câu hỏi:** <code>grep</code> có luôn là process con của <code>printf</code> không? Ba chặng có thể chạy chồng lấp không?

**Đáp án:** không. Trong Bash pipeline thông thường, shell tổ chức các chặng, thường như process con cùng cha; pipe chỉ nối stdout/stdin. Các chặng có thể tiến triển chồng lấp, nhưng <code>wc</code> có thể chờ EOF trước khi in số đếm cuối.

### Bài 7. Zombie và orphan có giống nhau?

Hai tình huống:

- A: child đã kết thúc, cha chưa thu hồi trạng thái.
- B: child vẫn chạy, cha ban đầu đã thoát.

**Câu hỏi:** tình huống nào là zombie, tình huống nào là orphan?

**Đáp án:** A là zombie khi hệ điều hành còn giữ trạng thái chờ thu hồi; B là orphan còn sống và có thể được reparent. Một zombie không còn chạy công việc nên gửi tín hiệu giết trực tiếp không phải cách thay <code>wait</code> của parent.

### Bài 8. Vì sao không kill tất cả process cùng tên?

Một máy có ba process <code>python</code> của ba ứng dụng. Script của bạn tạo một child Python rồi muốn hủy.

**Câu hỏi:** có nên tìm mọi PID có tên <code>python</code> và gửi SIGTERM không?

**Đáp án:** không. Hãy giữ danh tính process do **chính script tạo**, xác minh nó còn thuộc phạm vi quản lý và dừng có chủ đích. Nếu child có descendants, phải thiết kế group/launcher/supervisor phù hợp; **tên process không chứng minh ownership**.

### Bài 9. PowerShell: PID và ParentProcessId

Trên Windows có CIM:

~~~powershell
Write-Output "Current PID=$PID"

Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name, CreationDate
~~~

**Câu hỏi:** nếu PID parent đã không còn ở bảng process, có thể suy ra lệnh thất bại không?

**Đáp án:** không. Parent có thể đã kết thúc; giá trị ParentProcessId là thông tin quan hệ quan sát được, có nguy cơ không trỏ tới process đang tồn tại hoặc bị PID reuse. Cần đối chiếu lifecycle và status của job.

### Bài 10. Phân biệt PowerShell job với PID

~~~powershell
$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 1; 42 }

Write-Output "Job ID=$($job.Id)"
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

**Câu hỏi:** vì sao <code>$job.Id</code> không phải là một PID OS được đảm bảo?

**Đáp án:** nó là mã định danh object job của PowerShell. Cách job được triển khai và process liên quan tùy loại job/host, nên không thể dùng Job.Id thay PID để gọi <code>Stop-Process</code> hoặc dựng cây hệ điều hành.

## 21. Tình huống tổng hợp: script CI tạo worker rồi chờ báo cáo

Giả sử một job CI cần gọi child để tạo báo cáo. Script phải:

1. Khởi chạy worker với **đường dẫn và đối số rõ ràng**.
2. Ghi nhận PID/process handle **ngay lúc tạo**.
3. Chuyển hướng stdout/stderr khi cần để không làm lẫn log với dữ liệu báo cáo.
4. Đợi worker hoàn tất và nhận **mã thoát**.
5. Chỉ công bố output nếu worker trả trạng thái được chấp nhận và file hợp lệ.
6. Trên lỗi/ngắt, cố dọn các child thuộc quyền quản lý, không gửi tín hiệu tới PID tùy ý.

Một skeleton Bash đơn giản với child Bash trả kết quả qua stdout:

~~~bash
#!/usr/bin/env bash

report='./report.txt'
temp='./report.tmp'

# Vi du: worker ghi mot dong va tra 0.
bash -c 'printf "READY\n"; exit 0' > "$temp" &
worker_pid=$!

if wait "$worker_pid"; then
    if [[ -s $temp ]]; then
        if mv -- "$temp" "$report"; then
            printf 'Published %s\n' "$report"
            exit 0
        fi
        printf 'Failed to publish report\n' >&2
        exit 3
    fi

    printf 'Worker succeeded but output is empty\n' >&2
    exit 4
else
    rc=$?
    printf 'Worker failed with status %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**Đây là ví dụ minh họa có ghi file** <code>report.tmp</code> và có thể thay <code>report.txt</code> trong thư mục hiện tại. Chỉ chạy trong thư mục thử nghiệm mà bạn được phép chỉnh. Nó chưa bao gồm cleanup file tạm khi job thất bại, chống nhiều writer đồng thời, timeout, bảo toàn trạng thái khi bị SIGKILL hoặc xác minh nội dung báo cáo theo schema thật.

Nếu thực thi trong production, hãy dùng **file tạm duy nhất** được tạo an toàn (ví dụ <code>mktemp</code> trong cùng thư mục đích), cleanup trap phù hợp, timeout, kiểm tra schema và cơ chế giám sát child/descendants. Ví dụ trên cố ý đơn giản để tập trung vào **parent đợi child và quyết định dựa trên exit status**.

### 21.1. Vì sao không chỉ kiểm tra file tồn tại?

Worker có thể ghi **một phần** file rồi thất bại. Sự hiện diện của file chưa chứng minh job hoàn chỉnh. Cần cả trạng thái worker lẫn kiểm tra nội dung trước khi đưa output ra vị trí được hệ khác đọc.

### 21.2. Nếu worker spawn thêm worker con?

Khi child tạo ra nhiều descendants, parent CI không tự có handle/status của **mọi cháu**. Có thể thiết kế child chịu trách nhiệm <code>wait</code> tất cả descendants và chỉ trả 0 khi toàn bộ công việc đã hoàn thành; hoặc dùng process supervisor/job manager hỗ trợ quản lý trọn nhóm.

Không giải quyết bằng cách giết toàn bộ process có cùng tên, vì đó là thao tác không xác định phạm vi và có thể phá job khác.

### 21.3. Khi chuyển ví dụ sang PowerShell

Trong PowerShell, bạn có thể dùng <code>Start-Process -PassThru</code> rồi đợi process, hoặc gọi trực tiếp executable và đọc <code>$LASTEXITCODE</code>. Nếu dùng <code>Start-Job</code>, phải kiểm tra trạng thái job và output/error records theo cơ chế PowerShell.

Hãy phân biệt:

- Đối tượng <code>Job</code> PowerShell.
- Đối tượng <code>System.Diagnostics.Process</code>.
- Process ID Windows.
- Thread/runspace song song.
- Trạng thái thành công nghiệp vụ của báo cáo.

## 22. Checklist khi quản lý cây tiến trình

- **Xác định đối tượng:** chương trình, process, thread hay shell job?
- **Ghi đúng PID/handle ở lúc spawn:** đừng suy từ tên file hay tên process.
- **Phân biệt PID và PPID:** PPID hiện tại có thể thay đổi do reparenting; PID có thể bị tái sử dụng.
- **Hiểu cách shell khởi chạy:** builtin, function, source, subshell, exec hay executable ngoài?
- **Biết pipeline có nhiều chặng:** quan hệ pipe không phải quan hệ cha–con.
- **Giữ ranh giới input và output:** quote đúng argv/đường dẫn, chuyển hướng stdout/stderr có chủ đích.
- **Đợi child cần thiết:** dùng Bash <code>wait</code> hoặc Process.WaitForExit, không chỉ kiểm tra script cha đã trả về.
- **Thu trạng thái từng tác vụ:** đừng coi một mã 0 cuối cùng là chứng cứ mọi worker thành công.
- **Phân biệt zombie và orphan:** zombie đã exit nhưng chưa reap; orphan có thể còn chạy sau khi parent cũ thoát.
- **Nắm PGID và SID:** Ctrl+C thường ảnh hưởng cả foreground process group, không chỉ một PID.
- **Chỉ gửi signal tới process mình được phép quản lý:** không kill theo tên chung hoặc PID quá hạn.
- **Thiết kế cleanup:** trap, wait, supervisor, timeout và quản lý descendants khi có.
- **Lưu ý nền tảng:** Bash/Unix signals và Windows Process/Job Objects khác nhau.
- **Không nhầm PowerShell job ID với PID:** runspace/thread parallel cũng không nhất thiết tạo process mới.
- **Quan sát bằng công cụ phù hợp:** ps/pstree/proc trên Unix phù hợp; Get-Process/CIM trên Windows phù hợp.
- **Kiểm tra môi trường thực:** CI, scheduler, container và terminal tương tác có khác biệt về session và job control.
- **Đảm bảo output hoàn chỉnh:** phải xác nhận exit status và dữ liệu trước khi công bố kết quả.

---

**Ghi nhớ:** **Tiến trình cha–con** là quan hệ giữa những process do hệ điều hành quản lý, được quan sát qua PID và PPID ở thời điểm hiện tại; **cây tiến trình** chỉ là ảnh chụp của các quan hệ đó. Trên Unix, child thường được tạo qua mô hình fork/spawn, có thể thay chương trình bằng exec mà không đổi PID, rồi cần được parent thu hồi trạng thái bằng wait. Pipeline có thể tạo nhiều process anh em cùng trao đổi byte, còn shell job và process group không đồng nghĩa với một PID. Khi parent kết thúc, child không mặc nhiên chết; nó có thể được reparent, hoặc bị ảnh hưởng bởi signal/process manager theo ngữ cảnh. Trong PowerShell/Windows, các khái niệm PID/parent vẫn hữu ích nhưng API và cơ chế quản lý job/runspace khác Unix. Với automation đáng tin cậy, hãy **lưu đúng danh tính child, đợi đúng kết quả, kiểm soát tín hiệu và dọn đúng phạm vi**, không phỏng đoán từ tên process hay từ một ảnh chụp cây đã lỗi thời.
