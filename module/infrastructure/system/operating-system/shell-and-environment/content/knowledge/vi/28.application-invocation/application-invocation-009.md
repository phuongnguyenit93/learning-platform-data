# Phân biệt điều khiển tiến trình con và điều khiển toàn cây tiến trình

Một ứng dụng web dùng API tạo tiến trình để gọi trình biên dịch. Trình biên dịch lại mở linker và một công cụ xử lý tài nguyên. Khi request hết thời gian, ứng dụng gọi `terminate()` trên process mà nó khởi chạy. Trình biên dịch biến mất, nhưng linker vẫn chạy, giữ file đang ghi và tiếp tục tiêu thụ CPU. Ở một tình huống khác, chương trình mẹ gọi `wait()` rồi ghi log “đã dọn sạch”, trong khi một tiến trình cháu vẫn còn sống.

Những hiện tượng này xuất phát từ việc **điều khiển một tiến trình con trực tiếp** không đồng nghĩa **điều khiển toàn bộ tập tiến trình do công việc tạo ra**. Việc khởi chạy, chờ kết thúc, gửi tín hiệu, thu mã thoát, thu hồi tài nguyên và dọn một nhóm tiến trình là các trách nhiệm có phạm vi khác nhau.

Bài thuộc chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Ta kết nối kiến thức shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và tiến trình với các API gọi chương trình từ Python, Node.js, Java, Go, .NET; đồng thời phân biệt mô hình Unix/Linux (PID, PPID, process group, session, cgroup) với Windows (process handles, Job Object, console control events). Trọng tâm là **đúng phạm vi tác động**, **đúng vòng đời**, **không để sót tiến trình** và **không vô tình dừng tiến trình của người khác**.

> **Giới hạn thực hành:** chỉ thử với những process ngắn hạn do **chính ví dụ** khởi tạo. Không dùng `kill -9`, `pkill`, `taskkill /F`, `Stop-Process` hay đóng Job Object lên PID thật của hệ thống, CI runner, terminal, service hoặc ứng dụng chưa xác minh chủ sở hữu. Các lệnh có khả năng dừng nhóm được ghi rõ điều kiện và không chạy mặc định.

## 1. Bốn khái niệm cần tách từ đầu

Giả sử ứng dụng A khởi chạy B; B khởi chạy C và D; D khởi chạy E:

```mermaid
flowchart TD
    A["A — ứng dụng điều phối"] --> B["B — tiến trình con trực tiếp"]
    B --> C["C — tiến trình cháu"]
    B --> D["D — tiến trình cháu"]
    D --> E["E — thế hệ tiếp theo"]
```

Đối với A:

- **B là child trực tiếp**: A có thể giữ handle/PID được trả về khi tạo B, đợi B thoát và nhận status B theo API tương ứng.
- **C, D là descendants**: chúng là con của B nhưng **không trực tiếp là con của A**.
- **E vẫn thuộc cây hậu duệ** của A ở thời điểm cấu trúc trên còn đúng.
- **Process tree** biểu diễn quan hệ cha–con **tại một thời điểm**, không phải một container bất biến.
- **Process group/session** trên Unix và **Job Object** trên Windows là cơ chế nhóm khác với quan hệ tổ tiên; chúng có thể phù hợp hơn để quản lý một công việc.

### 1.1. Từ vựng chuẩn

| Khái niệm | Vai trò | Điều không nên suy ra |
| --- | --- | --- |
| PID | Định danh một process trong namespace/phạm vi OS tương ứng. | PID còn mãi, toàn cục trên mọi namespace, hoặc không bị tái sử dụng. |
| PPID | PID của process cha theo thông tin hệ thống tại thời điểm quan sát. | PPID lúc này chắc chắn là process đã khởi chạy ban đầu. |
| Child trực tiếp | Process được tạo trực tiếp từ process cha theo mô hình OS/API. | Child không thể tạo thêm process khác. |
| Descendant | Process ở nhiều thế hệ bên dưới một ancestor theo quan hệ đang quan sát. | Danh sách descendants ổn định cho tới khi cleanup xong. |
| Process group (Unix) | Tập process có cùng PGID để hỗ trợ job control và gửi tín hiệu nhóm. | Tập này nhất thiết là toàn bộ descendants, hay chỉ descendants. |
| Session (Unix) | Nhóm các process groups, liên quan job control/controlling terminal. | Một session luôn chỉ chứa một process hoặc cùng một cây nhỏ. |
| Cgroup (Linux) | Cơ chế kernel nhóm process và theo dõi/quản lý tài nguyên theo hierarchy. | Tự động bao mọi process nếu chưa cấu hình và bảo đảm không thoát nhóm. |
| Job Object (Windows) | Đối tượng kernel có thể theo dõi, giới hạn và quản lý tập process được gán vào job. | Mọi process có chung PPID đều tự được gán Job Object phù hợp. |

**Định nghĩa quan trọng:** “Dừng cây” trong yêu cầu nghiệp vụ thường có nghĩa **dừng tất cả process thuộc một công việc**. Muốn làm điều đó đáng tin, bạn phải có **ranh giới sở hữu công việc** được thiết lập từ khi tạo process, thay vì đợi tới cuối rồi đoán tất cả hậu duệ bằng PID.

## 2. Vòng đời child và vòng đời công việc không giống nhau

Một workflow có thể diễn ra như sau:

```text
T0  A tạo B
T1  B tạo C, D
T2  D tạo E
T3  B kết thúc và trả code 0
T4  C/E vẫn xử lý
T5  C/E kết thúc sau
```

Ở T3, việc `wait(B)` thành công **không chứng minh** công việc gồm B, C, D, E đã hoàn tất. B có thể chủ động không chờ children hoặc có thể bị terminate trước khi children kết thúc.

### 2.1. Ba câu hỏi cho mỗi tác vụ

1. **Ai sở hữu process?** Ứng dụng, worker, service, container, shell, hay hệ điều phối?
2. **Kết quả của công việc được xác định thế nào?** Chỉ code B, hay kết quả của tất cả subprocess và artifact?
3. **Khi hủy hoặc timeout, cần dừng phạm vi nào?** B, các descendants còn sống, một process group, Job Object hay một cgroup/service?

Câu trả lời phải được quyết định **lúc thiết kế API khởi chạy**, không chờ khi mọi thứ đã treo.

### 2.2. `start`, `wait`, `terminate` và `cleanup` là các động tác khác nhau

| Thao tác | Đối tượng thường được API đơn giản quản lý | Điều chưa được bảo đảm |
| --- | --- | --- |
| Start child | Một executable/process trực tiếp. | Không có hậu duệ được spawn. |
| Wait/Join | Exit của direct child hoặc một handle cụ thể. | Mọi descendant đã kết thúc. |
| Terminate/Kill | Direct process hoặc target mà API chỉ ra. | Tự động lan tới descendants. |
| Read stdout/stderr | Pipe handles do parent quản lý. | Không có descendant nào đang giữ pipe. |
| Reap/Close handle | Tài nguyên trạng thái của process đã kết thúc. | Toàn bộ cây đã dọn sạch. |
| Cleanup job/cgroup | Tập process thuộc nhóm theo chính sách OS. | Mọi process đã được đưa vào đúng nhóm và không trốn nhóm. |

## 3. `wait()` chỉ chờ đối tượng được yêu cầu

Trên POSIX, `wait`/`waitpid` của process cha thường thu trạng thái child trực tiếp theo hợp đồng API. Với Python `Popen.wait()`, Java `Process.waitFor()`, Go `Cmd.Wait()`, Node `close` event và .NET `WaitForExit()`, đối tượng đại diện chủ yếu là **process được khởi chạy trực tiếp**.

**Không có lời hứa chung rằng các API này tự tìm và chờ mọi process cháu.**

### 3.1. Child thoát không có nghĩa descendants đã thoát

Ví dụ một build wrapper có thể tạo lệnh background rồi thoát:

```text
wrapper (B)
  └─ background-tool (C)
```

Ứng dụng A chờ B và nhận exit code B. Nếu C tiếp tục chạy, `wait(B)` vẫn có thể trả kết quả, vì **C không phải child trực tiếp của A**.

Nếu C dùng stdout/stderr đã thừa hưởng từ B và các stream ấy được nối vào pipes mà A đang đọc, A còn có thể **chưa nhận EOF** dù `wait(B)` đã hoàn tất.

### 3.2. Exit status của B không tổng hợp mọi trạng thái

B có thể `exit 0` dù C thất bại. B cũng có thể trả nonzero dù C vẫn tiếp tục sửa dữ liệu. Muốn một job có ý nghĩa “tất cả bước bắt buộc thành công”:

- Child B phải **chờ và kiểm tra** các children do chính B quản lý.
- Hoặc supervisor bên ngoài phải theo dõi **cả nhóm công việc**, dùng giao thức trạng thái riêng.
- Nếu cần thu kết quả nghiệp vụ, phải có **protocol/manifest/artifact** nói rõ khi nào job đã hoàn tất.

Một code `0` của process không phải cam kết tài nguyên/process hậu duệ đã đóng.

## 4. Orphan và zombie là hai trạng thái khác nhau

Hai thuật ngữ này dễ bị dùng lẫn khi thấy process tồn tại sau khi parent biến mất.

### 4.1. Orphan: parent ban đầu đã thoát

Trên Unix-like, khi một process còn sống nhưng parent của nó kết thúc, process có thể được **reparent** tới một process phù hợp như PID 1 trong PID namespace hoặc một **subreaper**. Đây là cơ chế duy trì khả năng thu trạng thái, không nhất thiết là lỗi.

Một orphan có thể còn đang làm việc bình thường. Giết parent không có quy tắc POSIX tổng quát rằng kernel sẽ giết luôn child của parent đó.

### 4.2. Zombie: đã chết nhưng còn thông tin chờ được thu

Một process POSIX đã **kết thúc** nhưng parent chưa thu trạng thái bằng cơ chế wait phù hợp có thể trở thành **zombie**. Zombie không còn chạy công việc hay chiếm CPU theo nghĩa process hoạt động, nhưng vẫn giữ một lượng metadata cho tới khi được reaped.

- **Orphan**: nhấn mạnh parent ban đầu đã biến mất; child có thể vẫn sống.
- **Zombie**: nhấn mạnh process đã chết nhưng trạng thái chưa được thu.
- Một process đã chết có thể còn zombie trước khi được một parent/subreaper thu.
- Không “kill zombie” bằng SIGKILL để giải quyết: nó đã chết; vấn đề là **reaping**.

### 4.3. Vì sao PID 1 trong container quan trọng?

Một container có nhiều subprocess cần một entrypoint/supervisor có trách nhiệm:

- Nhận và chuyển tiếp shutdown signal khi phù hợp.
- Chờ/reap các children được giao quản lý.
- Không để zombie tích tụ.
- Kết thúc sạch khi container bị stop.

Một shell script thiếu logic `wait` hoặc không dùng init/supervisor phù hợp có thể dẫn tới hành vi khó kiểm soát. Tuy nhiên **PID 1, subreaper, process group và cgroup không phải cùng khái niệm**.

## 5. Gửi tín hiệu cho một PID trên POSIX

Trên Unix-like, một process có thể gửi signal tới process khác theo quyền và API OS. Hai signal hay dùng:

- **`SIGTERM`**: yêu cầu kết thúc; process có thể bắt tín hiệu, dọn dẹp rồi thoát, hoặc bỏ qua theo chính sách.
- **`SIGKILL`**: kernel buộc dừng target; process **không có cơ hội chạy handler/trap cleanup** cho tín hiệu này.

`SIGINT`, `SIGHUP`, `SIGQUIT` và những tín hiệu khác có vai trò riêng theo terminal, job control và ứng dụng.

### 5.1. `kill(pid, SIGTERM)` nhắm vào process đó

Trong Python trên POSIX:

```python
# Chỉ minh họa trên process do ứng dụng bạn quản lý.
# os.kill(child_pid, signal.SIGTERM)
```

Không suy rằng kernel sẽ tự tìm descendants và gửi cùng signal tới C, D, E. Nếu B đang quản lý descendants, B **có thể tự bắt tín hiệu và truyền tiếp**, nhưng đó là **thiết kế của B**, không phải tính chất tất yếu của signal gửi tới PID.

### 5.2. SIGTERM không phải “đã dừng”

Gửi signal chỉ là một **yêu cầu/biến cố**, không phải xác nhận process đã kết thúc. Quy trình nên:

1. Gửi tín hiệu yêu cầu dừng.
2. Cho thời gian grace period hợp lý.
3. Chờ hoặc quan sát kết thúc theo API.
4. Nếu policy cho phép, escalate bằng phương thức cưỡng bức.
5. Thu trạng thái, đóng pipes/handles và kiểm tra tài nguyên còn lại.

Quy trình phải biết **đối tượng cần chờ**. `wait(B)` sau khi gửi signal tới B chưa xác nhận C/E đã dừng.

### 5.3. Vì sao không khởi đầu bằng SIGKILL?

SIGKILL có thể làm:

- Không chạy `finally`, `trap`, `atexit` hoặc handler của process bị dừng.
- File đang ghi ở trạng thái dở dang.
- Transaction/lock/temporary artifacts không được cleanup ở application level.
- Descendants tiếp tục khi parent bị giết trước khi kịp truyền yêu cầu dừng.

Dùng cưỡng bức **chỉ theo policy** sau khi đã xét tính nhất quán của dữ liệu, và trong phạm vi sở hữu chính xác.

## 6. Process group trên Unix: nhóm nhận tín hiệu, không phải cây phả hệ

Mỗi process thuộc một **process group** có PGID. Group phục vụ các tác vụ như job control và terminal signaling. Một nhóm có thể chứa nhiều process trong một pipeline; một process có thể thay group/session theo quyền và quy tắc OS.

```text
Process tree:           Process groups (ví dụ):
A                       PGID=100: A
└─ B                    PGID=200: B, C
   ├─ C                 PGID=300: D
   └─ D
```

C và D cùng là children của B, nhưng **không bắt buộc cùng PGID**. Ngược lại, các process không còn quan hệ cha–con trực tiếp có thể vẫn thuộc cùng process group.

### 6.1. Foreground process group và Ctrl+C

Trong terminal Unix hỗ trợ job control, khi người dùng nhấn **Ctrl+C**, terminal driver thường gửi `SIGINT` tới **foreground process group**, không chỉ PID của một command.

Ví dụ:

```bash
producer | consumer
```

Với interactive job control thông dụng, các process của pipeline có thể thuộc một foreground process group. Ctrl+C có thể tác động cả hai dù một lệnh `kill <pid>` riêng lẻ thì không.

**Nhưng** shell chạy non-interactive, job control tắt, script trong container hoặc không có controlling terminal có thể có cấu hình process groups khác. Không dùng “Ctrl+C giết cây” như một quy tắc OS chung.

### 6.2. PGID và PID là hai định danh khác

Một process group có **ID bằng PID của group leader khi tạo group theo quy tắc thường gặp**, nhưng không phải mọi member đều có PID bằng PGID. Leader có thể kết thúc mà group còn tồn tại nếu members vẫn sống.

Không tự suy ra group từ một PID bất kỳ; nếu quản lý group, cần biết **chính xác PGID của group do bạn sở hữu**.

### 6.3. `kill` với PID âm: cực kỳ phải cẩn trọng

Trên POSIX, `kill` API có ngữ nghĩa cho target PID âm để tác động process group. Một số shell/utilities hỗ trợ cú pháp như:

```bash
# CHI MINH HOA. KHONG CHAY VOI PGID KHONG XAC MINH.
# kill -TERM -- "-$pgid"
```

Lệnh này có thể ảnh hưởng **mọi process trong group** đó, không riêng descendants của một PID. Nếu vô tình dùng PGID của **shell tương tác hiện tại**, bạn có thể dừng terminal và những job khác.

Vì vậy:

- Không gọi `kill -- -$(ps ...)` dựa trên parsing không chắc chắn.
- Không tự lấy một PID bất kỳ rồi đổi dấu để “giết cây”.
- Không chạy trên production nếu chưa xác định group được tạo và sở hữu bởi chính job.
- Ưu tiên supervisor/cgroup có ranh giới sở hữu rõ cho job phức tạp.

## 7. Session và `setsid`: cách cô lập nhóm từ lúc tạo

Trên POSIX, session là một tầng nhóm liên quan process groups và controlling terminal. Một process có thể tạo session mới theo quy tắc `setsid` để tách khỏi session/terminal trước đó.

Trong Python trên POSIX:

```python
# Khi thực sự cần tạo session riêng cho một công việc tin cậy:
# proc = subprocess.Popen(
#     [executable, *args],
#     start_new_session=True,
# )
```

Khi tạo session mới theo cách này, child thông thường là session leader và process group leader mới; ứng dụng cha có thể **ghi nhớ PGID được tạo riêng** để điều khiển các thành viên còn trong group đó.

### 7.1. Vì sao tạo session từ đầu tốt hơn quét process tree về sau?

Nếu nhóm được thiết lập ngay khi spawn:

- Supervisor có một **định danh nhóm** được chọn có chủ đích.
- Các children thường kế thừa PGID cho tới khi chủ động đổi group/session.
- Có thể gửi signal nhóm khi công việc bị hủy.
- Giảm phụ thuộc vào việc `ps`/PPID traversal kịp quan sát các process chỉ tồn tại rất ngắn.

Nhưng **không tuyệt đối**: một descendant có thể tạo group/session mới hoặc daemonize, và một process không mong muốn có thể bị đưa vào cùng group nếu kiến trúc thiết kế sai.

### 7.2. Process group không phải cơ chế sandbox

Tạo group/session mới **không** giới hạn filesystem, network, credentials, memory hay quyền sinh subprocess. Nó là cấu trúc điều phối tín hiệu/job control.

Một ứng dụng không tin cậy có thể chạy tiến trình ngoài group ban đầu theo các quyền OS cho phép. Muốn kiểm soát tài nguyên/phạm vi mạnh hơn, cần cgroup, container, Job Object, sandbox và quyền thích hợp.

## 8. Đừng nhầm cây process với process group hoặc cgroup

| Tiêu chí | Process tree | Process group POSIX | Cgroup Linux | Job Object Windows |
| --- | --- | --- | --- | --- |
| Cách xác định | Quan hệ parent–child theo thời điểm. | PGID chung. | Membership do kernel và quản lý cgroup. | Membership được gán vào job. |
| Dùng để quan sát | Ai sinh ai. | Job control/tín hiệu nhóm. | Theo dõi/giới hạn/quản lý resource và tập process. | Theo dõi/giới hạn/quản lý tập process. |
| Parent thoát | Child có thể reparent. | Group có thể vẫn tồn tại. | Membership không tự mất chỉ vì parent thoát. | Job có thể vẫn quản lý process còn sống. |
| Descendant có thể rời? | Quan hệ đổi khi parent thoát. | Có thể đổi group/session nếu được phép. | Phụ thuộc policy/quyền/mount/delegation. | Phụ thuộc cách tạo/gán job và breakaway policy. |
| “Dừng cả tập” | Duyệt theo PPID có race. | Signal nhóm cho members hiện tại. | Cơ chế cgroup/supervisor tùy version, policy. | Terminate job/kill-on-close khi cấu hình đúng. |

**Không có thao tác “kill all descendants forever” bằng một PID đơn thuần áp dụng đồng nhất cho mọi OS và mọi chương trình.** Cần quyết định giữa **quan sát cây** và **sở hữu nhóm công việc**.

## 9. Process tree snapshot luôn có race

Các công cụ hoặc thư viện thường lấy snapshot như:

```text
B -> C -> D
```

rồi lặp qua danh sách để terminate. Trong khoảng giữa **liệt kê** và **dừng**:

- B có thể sinh thêm E.
- C có thể tạo D2 rồi thoát.
- Một descendant có thể reparent.
- PID của process đã kết thúc có thể được **tái sử dụng**.
- Một process có thể đã chuyển session/group.
- Có thể không đủ quyền đọc thông tin hoặc terminate một member.

### 9.1. PID reuse là rủi ro nghiêm trọng

Nếu ứng dụng lưu PID rồi chờ rất lâu, PID cũ có thể được kernel dùng cho process mới. Gửi tín hiệu chỉ dựa vào số PID đã cũ có nguy cơ tác động **sai process**.

Biện pháp tuỳ nền tảng:

- Giữ và dùng **process handle** của child khi API hỗ trợ.
- Trên Linux hiện đại, dùng cơ chế như **pidfd** nếu ứng dụng/runtime cung cấp, thay vì PID rời không có kiểm soát.
- Dùng Job Object/cgroup với lifecycle sở hữu rõ thay vì quét theo PID.
- Không đọc PID từ file cũ rồi `kill` mà không kiểm chứng nguồn và danh tính.
- Đối với nhóm POSIX, vẫn phải xét thời điểm PGID không còn tồn tại và khả năng ID được tái sử dụng.

### 9.2. “Giết từ lá lên” không loại bỏ mọi race

Một chiến lược quét descendant và dừng từ process cháu về root có thể giảm vài trường hợp, nhưng **không làm snapshot thành bất biến**. Trong lúc dừng C, B vẫn có thể spawn E.

Nếu cần một deadline/cleanup mạnh, hãy thiết kế **chặn tạo mới, theo dõi membership, group containment hoặc supervisor** từ trước, rồi dừng theo policy.

## 10. Linux cgroups: nhóm process theo ranh giới tài nguyên

**Control groups (cgroups)** là cơ chế Linux dùng để phân nhóm process nhằm theo dõi/điều khiển tài nguyên; cgroup v2 cung cấp một cây thống nhất trên hệ hỗ trợ.

Trong hệ thống được điều phối đúng cách:

- Process thường kế thừa membership cgroup của parent khi được tạo.
- Supervisor/container runtime có thể chuyển process vào cgroup phù hợp với quyền và policy.
- Cgroup gắn với **phạm vi job/service**, không bị định nghĩa bởi một PPID ban đầu.
- Một process được reparent không có nghĩa tự thoát cgroup.

### 10.1. `cgroup.kill` là thao tác quản trị nhóm, không phải một lệnh kill PID

Cgroup v2 có cơ chế kernel như **`cgroup.kill`** cho phép yêu cầu dừng các process thuộc phạm vi cgroup/subtree phù hợp theo quy tắc kernel. **Không dùng ví dụ trực tiếp ghi vào `cgroup.kill`**, vì có thể dừng cả service/container và các process không thuộc bài thử.

Việc truy cập cgroup chịu phân quyền, delegation, cấu hình kernel/filesystem và policy của hệ điều phối. Không tự tạo hoặc sửa cgroup production khi chưa được owner cho phép.

### 10.2. systemd và phạm vi service

Trên các Linux dùng systemd, một **service unit** thường được quản lý trong cgroup riêng; systemd có thể dừng các process thuộc unit theo chính sách như `KillMode=control-group` trong những cấu hình thông dụng.

Đó là điểm khác với:

```text
kill <main-pid>
```

vốn chỉ nhắm một process theo semantics thông thường. Tuy nhiên, cấu hình unit, `KillMode`, delegation, các process được đưa ra scope khác và quyền có thể thay hành vi thực tế.

**Không tùy tiện chạy `systemctl kill`, `systemctl stop` hoặc đổi `KillMode` của service đang sử dụng** để kiểm tra lý thuyết. Xác định unit sở hữu, SLA và cửa sổ thay đổi trước.

### 10.3. Container không phải “chỉ có PID 1”

Một container có thể có nhiều process. Runtime có thể dùng cgroups, namespaces và policy để quản lý tập process, nhưng **việc parent ứng dụng gọi `kill(child_pid)` bên trong container vẫn chỉ nhắm child đó**.

Khi stop container, runtime thường có cơ chế shutdown container-level riêng, không phải API `subprocess.terminate` tự nhiên bỗng điều khiển toàn container.

## 11. Subreaper và trách nhiệm thu trạng thái

Trên Linux có cơ chế **child subreaper** (ví dụ qua `prctl` với lựa chọn tương ứng) cho phép một process nhận trách nhiệm làm parent thay thế cho descendants bị orphan trong một số trường hợp.

### 11.1. Subreaper làm gì?

Subreaper có thể giúp một supervisor:

- Nhận những children được reparent tới nó.
- Gọi wait để **thu trạng thái** các process đó khi chúng kết thúc.
- Tránh để zombie tồn tại do thiếu cơ chế reap phù hợp.

### 11.2. Subreaper không tự giết descendants

Thiết lập subreaper **không phải** lệnh kill-tree. Nó không tự gửi SIGTERM, không tự tạo cgroup và không ngăn descendants chạy. Một supervisor thường cần **cả** cơ chế quản lý vòng đời, phát tín hiệu và reaping.

Không tự cài đặt subreaper bằng vài dòng code nếu chưa hiểu PID namespaces, signal handling, wait semantics và tương tác với process manager của host.

## 12. Windows: process handles và parent PID

Windows cung cấp các process handles và API để:

- Tạo process và giữ handle.
- Chờ process handle trở thành signaled khi process kết thúc.
- Lấy exit code.
- Yêu cầu terminate một process.
- Điều phối startup flags, environment, handles và console association.

**Quan hệ parent–child được báo qua công cụ hệ thống không phải cơ chế lifetime ownership mặc định**. Khi parent thoát, một child Windows có thể tiếp tục chạy.

### 12.1. TerminateProcess không phải terminate tree

API kiểu `TerminateProcess` nhắm **process handle được chỉ định**. Các wrappers như Python `Popen.terminate()` trên Windows và nhiều lời gọi force kill tương tự thường không tự tìm rồi dừng mọi descendant.

Một process con có thể:

- Đã sinh process khác.
- Đã để descendant giữ file/pipe handle.
- Đã ủy thác một phần công việc cho service hoặc process độc lập.

Parent gọi terminate direct child không bảo đảm toàn bộ công việc đã dừng.

### 12.2. Chờ handle trên Windows

Chờ một process handle xác nhận **process tương ứng** đã kết thúc. Nó không mặc định xác nhận mọi child/cháu được tạo từ process đó đều đã thoát.

Đừng log “all workers stopped” chỉ vì `WaitForSingleObject(child_handle, ...)` hoặc wrapper đã chờ xong một handle.

## 13. Windows Job Object: quản lý nhóm process theo ownership

**Job Object** là cơ chế Windows kernel có thể nhóm process, giới hạn tài nguyên và quản lý vòng đời của chúng theo cấu hình.

Một thiết kế supervisor thường gồm:

1. Tạo Job Object do supervisor sở hữu.
2. Cấu hình các giới hạn và chính sách cần thiết.
3. Tạo/gán process đích vào job theo trình tự an toàn.
4. Đảm bảo descendants **kế thừa membership** theo rules và breakaway policy phù hợp.
5. Khi công việc hoàn tất/hủy, terminate job hoặc sử dụng chính sách dọn khi đóng job handle.
6. Chờ và thu trạng thái theo API, đóng mọi handles đúng vòng đời.

### 13.1. `KILL_ON_JOB_CLOSE` cần hiểu đúng

Windows có giới hạn **`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`**: khi được cấu hình đúng, **đóng handle cuối cùng tới Job Object** theo điều kiện hệ thống có thể làm terminate các process thuộc job.

Điều kiện không thể bỏ qua:

- Process phải **thực sự thuộc job**.
- Job được cấu hình limit phù hợp.
- Không còn handle nào giữ job sống; đóng một handle trong khi nơi khác vẫn giữ handle không phải “đóng handle cuối”.
- Chính sách breakaway/nested jobs và quyền process có thể ảnh hưởng membership.
- Force termination **không chạy cleanup handler của process bị dừng** theo nghĩa graceful shutdown.

### 13.2. Race khi create trước, assign sau

Nếu tạo process đang chạy bình thường rồi **mới** `AssignProcessToJobObject`, process có thể kịp spawn descendant **trước khi được gán**. Descendant ấy có thể không thuộc job như bạn kỳ vọng.

Thiết kế nghiêm ngặt có thể cần tạo process theo trạng thái **suspended**, gán vào job rồi cho tiếp tục, theo khả năng API/phiên bản Windows và quy tắc quản lý job cụ thể. Đó là lý do “chỉ gọi AssignProcessToJobObject sau Popen” không tự đảm bảo tránh mọi race.

### 13.3. Nested jobs và breakaway

Windows hiện đại có hỗ trợ nested jobs theo quy tắc hệ thống, nhưng:

- Process đã thuộc một job có thể gặp giới hạn khi gán vào job khác.
- Một số giới hạn từ job cha được áp dụng.
- Breakaway flags/policy có thể cho phép process con không ở lại job theo điều kiện.
- Cấu hình CI runner/container có thể đã dùng jobs từ trước.

**Không khẳng định mọi process Windows đều có thể nhét vào một Job Object bất kỳ.** Thư viện/supervisor phải xử lý lỗi gán, policy và test đúng Windows version/host.

## 14. `taskkill /T`: cây được tìm từ PID, không phải Job Object

Trên Windows có tiện ích `taskkill` với tùy chọn `/T` yêu cầu terminate process được chỉ định và **child processes** theo cách tiện ích thực hiện trên hệ thống.

Cú pháp **chỉ để đọc hiểu**, không chạy trên PID thật:

```bat
rem CHI MINH HOA. KHONG CHAY.
rem taskkill /PID 12345 /T
rem taskkill /PID 12345 /T /F
```

- `/PID` chọn PID.
- `/T` yêu cầu tính đến children của target theo cơ chế tool.
- `/F` yêu cầu cưỡng bức hơn, có thể làm mất cleanup và dữ liệu chưa lưu.

### 14.1. Vì sao `/T` chưa đủ làm bảo đảm tuyệt đối?

- Cây process có thể thay đổi trong khi `taskkill` làm việc.
- Một process được tạo ở nhánh khác, không còn hiện diện trong snapshot quan hệ cha–con mà công cụ sử dụng, hoặc đã thoát khỏi phạm vi quan sát có thể không được chọn.
- Quyền/process protection có thể chặn terminate.
- PID có thể thay đổi hoặc bị tái sử dụng.
- Tool có thể chỉ quan sát những process mà nó có quyền liệt kê/quản lý.
- `taskkill` không tạo ra một **nhóm membership bền vững** cho công việc ngay khi launch.

`taskkill /T` hữu ích cho chẩn đoán/quản trị khi hiểu giới hạn; nó **không thay thế Job Object** nếu yêu cầu là bảo đảm lifetime của worker do ứng dụng tạo trong nhiều tình huống.

### 14.2. Chẩn đoán trước khi tác động

CMD chỉ đọc thông tin process:

```bat
tasklist
```

Hoặc lọc một PID **giả định đang tồn tại**, chỉ để quan sát:

```bat
tasklist /FI "PID eq 12345"
```

Không suy chỉ từ tên image/process rằng đây là đúng tiến trình của job. Nhiều ứng dụng có cùng executable name; cần xác minh path, session, account, thời điểm tạo và handle đã giữ.

## 15. Windows console control events không phải POSIX signals

Windows có cơ chế **console control events** như CTRL_C_EVENT, CTRL_BREAK_EVENT và process groups của console theo quy tắc Windows API.

Không gọi chúng bằng một khái niệm “SIGTERM cho cả cây” vì:

- Console control group trên Windows khác POSIX process group.
- Process cần là **console process** với console/attachment/handler phù hợp.
- Việc gửi CTRL_BREAK_EVENT có giới hạn và cách route phụ thuộc console/process-group setup.
- GUI apps, services và detached processes có thể không nhận sự kiện theo cách bạn nghĩ.
- Một số runtime ánh xạ tín hiệu/API thành thao tác khác nhau.

### 15.1. Python và Windows signal semantics

Trên Windows, Python `Popen.terminate()` thường dùng cơ chế terminate trực tiếp process; `Popen.kill()` thường không khác biệt tương tự POSIX `SIGKILL` so với `SIGTERM`.

`Popen.send_signal(signal.CTRL_BREAK_EVENT)` là lựa chọn trong **một số** trường hợp console process trên Windows khi được tạo với flags/console group phù hợp. Không coi nó là biện pháp phổ quát cho `.exe`, `.cmd`, service hoặc mọi descendant.

### 15.2. Graceful shutdown cần protocol của ứng dụng

Nếu muốn dừng một Windows worker **êm**, có thể dùng:

- IPC/control channel do ứng dụng thiết kế.
- Service Control Manager khi target là Windows Service.
- Console control event trong điều kiện được hỗ trợ.
- Protocol hủy của worker/queue.
- Sau grace period, supervisor/Job Object mới cưỡng bức theo policy.

Đối với GUI app, “đóng cửa sổ” cũng khác force kill; công cụ cần biết process nào đang xử lý dữ liệu và ứng dụng có thể từ chối/hoãn shutdown.

## 16. Bash: `$!`, `wait`, `jobs`, `fg`, `bg` và giới hạn

Trong Bash:

```bash
sleep 0.2 &
child_pid=$!

wait "$child_pid"
status=$?

printf 'Direct child status: %s\n' "$status"
```

Đây là ví dụ ngắn hạn; `sleep` thường có ở Unix-like. `$!` thường cho PID của job/background command mới nhất theo cú pháp tương ứng, còn `wait "$child_pid"` chờ child/job được shell hiện tại quản lý trong phạm vi hỗ trợ.

### 16.1. `wait` không duyệt đệ quy descendants

Nếu background shell script tạo process cháu rồi exit:

```text
Bash parent
  └─ script child
      └─ helper grandchild
```

Bash parent `wait` child script **không tự chuyển thành** `wait` helper grandchild. Trong nhiều tình huống Bash parent **không phải parent trực tiếp** của grandchild và không thể gọi `waitpid` cho grandchild một cách thông thường.

### 16.2. `jobs` chỉ theo dõi jobs của shell

`jobs`, `fg`, `bg`, job IDs `%1`... dùng cho **job control của shell**, không phải process tree inspector chung. Chúng thường có ý nghĩa mạnh trong interactive shell; trong script không bật job control, hành vi nhóm tín hiệu có thể khác.

Một chương trình con sinh grandchild không nhất thiết làm xuất hiện **một job entry riêng** trong Bash parent.

### 16.3. Pipeline và process group

Với:

```bash
producer | consumer
```

pipeline có nhiều process và một logical command/job. Với interactive job control, shell có thể tạo process group cho pipeline; trong non-interactive script có thể khác.

- `$!` sau một background pipeline không phải danh sách toàn bộ các PID trong pipeline.
- `wait` và `$?`/`PIPESTATUS` có quy tắc shell/pipeline riêng.
- `set -o pipefail` ảnh hưởng **status** pipeline trong Bash; nó **không tự cleanup descendants**.

### 16.4. `exec` thay process shell, không giết cây

Trong wrapper shell:

```bash
#!/usr/bin/env bash
exec /trusted/bin/worker "$@"
```

Đây là mẫu **minh họa** khi executable thực sự đáng tin và tồn tại. `exec` thay thế shell wrapper bằng worker trong cùng process theo cơ chế shell, giúp giảm một tầng parent và đôi khi làm tín hiệu/exit status đơn giản hơn.

Nhưng worker có thể tiếp tục spawn children; `exec` **không bảo đảm toàn bộ công việc là một PID** và không tạo cgroup/Job Object. Phải phân biệt “bỏ wrapper trung gian” với “quản lý toàn cây”.

## 17. Bash `trap`: cleanup tốt nhưng không phải kill-tree tự động

Một script Bash có thể dùng `trap` để xử lý tín hiệu và dọn tài nguyên **nó sở hữu**:

```bash
#!/usr/bin/env bash
set -u

child_pid=''

cleanup() {
  if [[ -n "$child_pid" ]]; then
    # Chỉ signal PID do chính script launch.
    kill -TERM -- "$child_pid" 2>/dev/null || :
    wait "$child_pid" 2>/dev/null || :
  fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 0.5 &
child_pid=$!

wait "$child_pid"
status=$?
child_pid=''

exit "$status"
```

### 17.1. Ví dụ này làm được gì?

- Chỉ tạo một `sleep` ngắn hạn.
- Lưu PID direct child do script chạy.
- Cố dọn child khi script rời theo đường `EXIT`.
- Thu status ngay sau `wait` khi chạy bình thường.

### 17.2. Giới hạn của `trap`

- `SIGKILL` và nhiều trường hợp hard crash **không chạy trap**.
- Nếu child tự spawn grandchild, `kill "$child_pid"` không tự lan tới grandchild.
- Sau khi process đã chết/được reap, một PID lưu cũ có thể bị tái sử dụng; các script phức tạp phải quản lý lifecycle cẩn thận.
- Bash có thể trì hoãn xử lý trap trong khi chờ foreground command theo các quy tắc job control.
- `wait` có thể trả status bị ngắt do signal; script cần phân biệt interrupted wait với completion của job.
- Không dùng một hàm cleanup vô điều kiện gửi signal tới PID lấy từ input/file/biến không tin cậy.

Ví dụ nhằm minh họa **trách nhiệm direct child**, không phải implementation supervisor toàn cây cho production.

## 18. Python: `Popen.terminate()` và `wait()` chỉ ở child trực tiếp

Python `subprocess.Popen` đại diện cho một process được tạo:

```python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "print('child finished')"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

stdout, stderr = proc.communicate(timeout=5)
print("Direct child code:", proc.returncode)
```

`communicate` thu stdout/stderr và chờ **proc** hoàn tất trong mô hình API. Nó không tự xác nhận descendants đã hết. Nếu grandchild kế thừa đầu ghi stdout/stderr của child, parent có thể phải đợi **EOF** lâu hơn exit của process trực tiếp.

### 18.1. Demo an toàn: parent của một process có thể đã thoát

Đoạn thử sau dùng **chính interpreter Python 3**, không gọi shell, không ghi file và không terminate PID của người khác. Grandchild chỉ ngủ trong **1 giây**, tự kết thúc.

```python
import subprocess
import sys

child_code = (
    "import subprocess,sys;"
    "p=subprocess.Popen("
    "[sys.executable,'-c','import time;time.sleep(1)'],"
    "stdin=subprocess.DEVNULL,"
    "stdout=subprocess.DEVNULL,"
    "stderr=subprocess.DEVNULL"
    ");"
    "print('grandchild pid:',p.pid,flush=True)"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    check=True,
    timeout=5,
)

print("Direct child exited:", result.returncode)
print(result.stdout.strip())
```

Khi B hoàn tất, `subprocess.run` trả status của **B**, trong khi process do B mở có thể còn sống trong một khoảng ngắn. `stdout/stderr` của grandchild được đưa tới `DEVNULL` để **không giữ pipe của parent mở** và làm nhầm thời điểm kết thúc.

**Đây không phải phép kiểm tra chứng minh grandchild còn sống tại đúng thời điểm in:** nó chỉ mô phỏng một cấu trúc mà B không chờ C. Không dùng PID được in để kill bừa, vì process ngắn hạn có thể đã kết thúc.

### 18.2. Vì sao không tạo grandchild chạy vô hạn trong bài thử?

Một ví dụ gây ra orphan chạy vô hạn đòi cleanup phức tạp, có thể để sót process trên máy học. Dùng công việc hữu hạn giúp quan sát **nguyên tắc** mà không biến bài học thành tác vụ vận hành phá hoại.

## 19. Python trên POSIX: tạo group riêng rồi yêu cầu dừng nhóm

Trong các ứng dụng cần hủy nhiều process thuộc **cùng process group**, có thể chủ động tạo một session riêng khi spawn.

Mẫu thử **chỉ cho POSIX, chỉ dùng những process tự tạo, thời lượng hữu hạn**:

```python
import os
import signal
import subprocess
import sys

child_code = (
    "import subprocess,sys,time;"
    "subprocess.Popen("
    "[sys.executable,'-c','import time;time.sleep(4)'],"
    "stdin=subprocess.DEVNULL,"
    "stdout=subprocess.DEVNULL,"
    "stderr=subprocess.DEVNULL"
    ");"
    "time.sleep(4)"
)

proc = subprocess.Popen(
    [sys.executable, "-c", child_code],
    start_new_session=True,  # POSIX: phiên/nhóm riêng từ đầu
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

try:
    proc.wait(timeout=0.2)
except subprocess.TimeoutExpired:
    # Chỉ vì chính ta đã tạo session riêng và biết leader PID.
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass  # Nhóm đã không còn tồn tại ở thời điểm gửi.

    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        # Trên hệ thật: cần policy escalation và kiểm tra sở hữu chặt.
        # Demo hữu hạn này tự kết thúc sau khoảng 4 giây.
        proc.wait(timeout=5)

print("Direct child reaped:", proc.returncode is not None)
```

### 19.1. Đoạn code minh họa điều gì?

- `start_new_session=True` chủ động tạo **session/process group riêng** cho child trong điều kiện POSIX phù hợp.
- Các descendants **thường kế thừa** group này nếu không tự đổi.
- `os.killpg(proc.pid, SIGTERM)` gửi tín hiệu cho **members hiện có của group** tương ứng, không gửi tín hiệu vào group của terminal cha.
- `proc.wait()` vẫn chỉ chờ **direct child**.

### 19.2. Không được suy ra bảo đảm toàn cây

Ví dụ trên **không** hứa mọi descendants đều đã thoát khi in kết quả:

- Một descendant có thể rời group bằng cơ chế OS phù hợp.
- Một descendant có thể bỏ qua `SIGTERM`, còn child chính đã kết thúc.
- Nếu nhóm hết members, PGID có thể không còn hợp lệ; các vòng retry bất cẩn gây rủi ro PID/PGID reuse.
- `wait(proc)` chỉ xác nhận proc, không xác nhận từng member.
- Trong hệ nhiều quyền/process không tin cậy, phải dùng supervisor/cgroup phù hợp hoặc protocol shutdown mạnh hơn.

Mẫu này **có chủ đích không gửi SIGKILL** trong bài học. Trong production, escalation phải được thiết kế dựa trên ownership thực và thời hạn, không sao chép một lệnh giết nhóm không kiểm soát.

## 20. Python trên Windows: process group và Job Object là chuyện khác

Đối với Python `subprocess` trên Windows:

```python
import subprocess

# Chỉ minh họa tạo process khi executable đã xác minh:
# proc = subprocess.Popen(
#     [trusted_executable, *args],
#     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
# )
```

Flag `CREATE_NEW_PROCESS_GROUP` liên quan **console process group**, có thể phục vụ một số console control events theo quy tắc Windows. **Nó không tạo Windows Job Object, không bảo đảm `terminate()` sẽ tự động terminate các descendants**.

### 20.1. `Popen.kill()` trên Windows

Trên Windows, `Popen.kill()` thường là alias/hành vi tương đương yêu cầu terminate process trực tiếp theo API Python, khác POSIX `SIGKILL`. Nó không tự làm `taskkill /T` hay `TerminateJobObject`.

### 20.2. Phương án cho ứng dụng Windows quản lý cả công việc

Khi yêu cầu là tất cả worker thuộc một job đều phải dừng sau deadline:

- Xây dựng/đặt một **Windows Job Object** qua API hoặc thư viện đáng tin, có chính sách gán process rõ.
- Kiểm soát breakaway và nested jobs theo platform.
- Theo dõi và chờ kết thúc bằng handle/notification phù hợp.
- Có graceful shutdown protocol, rồi mới terminate job khi cần.
- Test trên chính Windows version và môi trường chạy (service/CI/desktop).

Không dùng `CREATE_NEW_PROCESS_GROUP` như một thay thế 1:1 cho POSIX `setsid`.

## 21. Node.js: `child.kill()` không đồng nghĩa kill descendants

Trong Node.js:

```javascript
const { spawn } = require("node:child_process");

// Ví dụ hữu hạn, sử dụng chính Node executable đáng tin.
const child = spawn(process.execPath, ["-e", "setTimeout(() => {}, 150)"], {
  shell: false,
  stdio: "ignore",
});

child.on("error", err => {
  console.error("Unable to start child:", err.message);
});

child.on("close", (code, signal) => {
  console.log({ directChildCode: code, signal });
});
```

`child.kill()` gửi signal/yêu cầu terminate tới **direct child** theo API Node và OS. Điều đó **không mặc định** dừng grandchildren do child tạo.

### 21.1. `detached` có semantics khác theo OS

Trên nhiều Unix-like, `detached: true` có thể tạo session/process group mới cho child, giúp phân nhóm khi chủ động quản lý. Trên Windows, `detached` có hành vi liên quan console/windows process flags khác; **không phải tạo Job Object**.

Nếu bạn dùng PID âm và phương thức kill group trên Unix, cần **xác minh group riêng do mình sở hữu**. Không copy cú pháp đó sang Windows.

### 21.2. `unref()` không phải hủy child

Node `child.unref()` ảnh hưởng việc **parent event loop có chờ child hay không** trong những điều kiện phù hợp. Nó không gửi SIGTERM và không terminate process.

Một child có thể tiếp tục sau khi parent Node thoát. Tương tự, stdio vẫn có thể giữ event loop hoạt động nếu handles còn được tham chiếu; phải cấu hình lifecycle và stdio rõ.

### 21.3. `close` event và pipes

`exit` event cho biết process đã kết thúc theo ngữ nghĩa API, còn `close` xảy ra sau khi stdio streams của child đã đóng theo cơ chế Node. Điều này khác biệt vì descendants có thể **giữ inherited pipe handles**, làm stdout/stderr chưa EOF ngay khi process trực tiếp thoát.

Không coi `close` là bằng chứng mọi descendant đã dừng; nó chỉ liên quan handles/streams mà Node đang theo dõi.

## 22. Java: `ProcessHandle.descendants()` là một snapshot

Java hiện đại có `ProcessHandle` để quan sát process và descendants:

```java
// Pseudo-code minh họa: chỉ áp dụng cho process do ứng dụng sở hữu.
// ProcessHandle handle = process.toHandle();
// handle.descendants().forEach(ProcessHandle::destroy);
// handle.destroy();
// process.waitFor();
```

### 22.1. Vì sao chưa phải toàn cây được bảo đảm?

- `descendants()` cung cấp thông tin hiện có; process tree có thể đổi ngay sau đó.
- Một process đã thoát hoặc không còn thuộc cây có thể không được trả về.
- `destroy()` có thể thất bại hoặc không được hỗ trợ theo quyền/OS.
- New descendants có thể xuất hiện giữa snapshot và terminate.
- `waitFor()` của `process` chỉ đợi direct process ấy.

Java `ProcessHandle.onExit()` cũng gắn với **handle** tương ứng, không tự tổng hợp mọi descendant.

### 22.2. ProcessBuilder và stdio

`ProcessBuilder` có `redirectInput`, `redirectOutput`, `redirectError`, `inheritIO`, nhưng việc chọn redirect không tự quản lý descendants.

Nếu child spawn grandchildren kế thừa stdout, Java parent có thể đợi EOF dù direct child đã exit. Nếu không đọc các stream, còn có nguy cơ đầy pipe.

Muốn vòng đời mạnh, ứng dụng nên hợp tác với supervisor/cgroup/Job Object hoặc đưa một protocol dừng toàn job vào thiết kế worker.

## 23. Go: `exec.Cmd.Wait` và `CommandContext` quản lý direct child

Trong Go:

```go
// Ví dụ cú pháp; không chạy nếu chưa có executable tin cậy.
// cmd := exec.CommandContext(ctx, tool, args...)
// err := cmd.Run()
```

`exec.CommandContext` cung cấp hỗ trợ cancellation từ context. Theo cách dùng mặc định thông thường, khi context bị hủy, cơ chế cancel nhắm **process trực tiếp** được quản lý; không nên giả định `CommandContext` tự quét và dừng process descendants.

### 23.1. `Wait` và pipe lifecycle

`Cmd.Wait()` chờ process và xử lý I/O theo semantics của `os/exec`. Nó không làm child của child trở thành trực tiếp của Go parent.

Nếu descendants giữ pipe handles:

- `Wait` hoặc các goroutines xử lý copy pipe có thể kéo dài do EOF chưa tới.
- Một số phiên bản Go hỗ trợ `WaitDelay` để giới hạn chờ trong một số tình huống liên quan context/pipes.
- Giới hạn chờ pipe **không có nghĩa** descendants đã bị terminate.

### 23.2. POSIX group cần cấu hình OS-specific

Trên Linux/Unix, `syscall.SysProcAttr` hoặc các API tương đương có thể hỗ trợ thiết lập process group/session cho child. Đây là cấu hình nền tảng, không tự portable sang Windows.

Nếu cần terminate một group, phải bảo đảm group **được tạo riêng, thuộc job và không chứa process khác**. Với hệ thống có yêu cầu bảo đảm cứng, cân nhắc supervisor/cgroup.

## 24. .NET: `Kill(entireProcessTree: true)` có phạm vi rộng hơn

Trong .NET hiện đại có các API như:

```csharp
// Chỉ minh họa cấu trúc; KHÔNG chạy trên process chưa xác minh.
// using var process = Process.Start(startInfo);
// process.Kill(entireProcessTree: true);
// process.WaitForExit();
```

Điểm khác: overload `Kill(entireProcessTree: true)` **yêu cầu** dừng process và descendants theo khả năng triển khai của .NET và OS, thay vì chỉ direct child.

### 24.1. Không đồng nhất với Job Object

Tuy có tham số “entireProcessTree”:

- Thuật toán có thể phải tìm descendants trong lúc chúng thay đổi.
- Quyền truy cập có thể chặn việc dừng một member.
- Có thể có sự khác biệt platform/runtime version.
- Theo tài liệu .NET, chờ `WaitForExit` của `Process` **không nhất thiết chờ mọi descendants hoàn tất** sau khi kill entire tree.
- Các processes đã ra khỏi quan hệ cây/không thấy trong quá trình liệt kê có thể tạo giới hạn.

Vì thế API này thuận tiện hơn direct kill, nhưng **không là lời hứa tương đương Job Object/cgroup membership được duy trì từ lúc spawn**.

### 24.2. Windows PowerShell 5.1 và PowerShell 7+ khác runtime

Windows PowerShell 5.1 chạy trên .NET Framework, còn PowerShell 7+ sử dụng .NET hiện đại. Không mặc định mọi overload `Process.Kill(...)` có mặt trong cả hai.

Nếu ứng dụng cần kill-tree thông qua .NET API, hãy **pin target framework**, kiểm tra overload thật và test với cả children/grandchildren dưới OS đích.

## 25. PowerShell: `Stop-Process` thường chỉ nhắm process được chọn

Trong PowerShell:

```powershell
# Chỉ để quan sát, không thay đổi process:
Get-Process | Select-Object -First 5 Name, Id
```

`Stop-Process -Id ...` được dùng để dừng process phù hợp, **không phải một lời hứa tự động dừng toàn bộ descendants**. Với Windows, còn phải xét UAC, process protection, ACL/token.

### 25.1. Không dùng tên process như một định danh job

Ví dụ chọn mọi process có tên `node` hoặc `python` rồi stop có thể dừng **công việc không liên quan**, bao gồm editor, server phát triển và CI jobs khác.

Muốn dừng một công việc:

- Lưu handle và định danh từ lúc spawn.
- Tạo group/Job Object/cgroup riêng.
- Duy trì ownership/supervisor.
- Không dựa chỉ vào process image name hoặc PID đã ghi ở log cũ.

### 25.2. `Start-Process -PassThru` trả direct process object

Một mẫu trong PowerShell:

```powershell
# Chỉ minh họa; không chạy executable chưa xác minh.
# $proc = Start-Process -FilePath $exe -PassThru
# $proc.WaitForExit()
```

Đối tượng `$proc` đại diện cho **process được `Start-Process` tạo**, không phải cây hậu duệ. Tham số `-Wait` của `Start-Process` có chi tiết khác nhau theo nền tảng/cách triển khai và có thể chờ một cây trong một số tình huống; **không được gộp mọi API PowerShell/.NET vào cùng một ngữ nghĩa**.

Điểm cần test là phiên bản PowerShell, OS và lệnh cụ thể (`Start-Process -Wait` so với `$proc.WaitForExit()`).

## 26. Tại sao stdout/stderr có thể làm job treo khi parent đã thoát?

Một tiến trình con tạo cháu rồi để cháu thừa hưởng stdout pipe:

```mermaid
flowchart LR
    A["A — parent, đọc pipe"] -->|"spawn"| B["B — child"]
    B -->|"spawn"| C["C — grandchild"]
    B -->|"stdout write handle"| P["Pipe"]
    C -->|"kế thừa write handle"| P
    P -->|"read"| A
```

Ngay cả khi B thoát:

- C vẫn giữ **đầu ghi** của pipe.
- A chưa nhất thiết nhận EOF vì còn một writer.
- Nếu A chờ EOF trước khi hoàn thành request, request có thể treo cho tới khi C đóng/thoát.
- A `wait(B)` có thể đã thành công, nhưng việc **đọc hết stream** chưa kết thúc.

### 26.1. Giảm rủi ro kế thừa handles ngoài ý muốn

- Tránh `inherit all handles` hoặc `close_fds=False` tùy tiện.
- Chỉ pass FD/handles cần thiết.
- Child launcher cần đóng/redirect stdout/stderr của descendants nếu không thuộc protocol với parent.
- Định nghĩa rõ stdout dữ liệu và stderr diagnostic.
- Dùng timeout/bounded buffers thay vì đọc vô hạn.
- Theo dõi cả **process lifecycle** và **stream lifecycle**.

**Không sửa lỗi kẹt pipe bằng cách chỉ chờ child lâu hơn.** Phải xét còn writer nào và ai chịu trách nhiệm đóng.

## 27. Tác vụ graceful shutdown có nhiều giai đoạn

Một supervisor quản lý cả job nên phân biệt:

```mermaid
flowchart TD
    A["Deadline hoặc cancel"] --> B["Không nhận thêm công việc mới"]
    B --> C["Gửi yêu cầu dừng nhẹ nhàng"]
    C --> D["Cho thời gian grace + thu trạng thái"]
    D --> E{"Nhóm công việc đã quiescent?"}
    E -->|"Có"| F["Thu exit/status, đóng handles, log"]
    E -->|"Không"| G["Escalate theo policy và ownership"]
    G --> H["Xác minh remaining members/artifacts"]
    H --> F
```

### 27.1. “Dừng mềm” và “dừng cứng” phải có hợp đồng

- **Graceful:** app nhận yêu cầu, ngừng nhận việc mới, checkpoint/flush/rollback, yêu cầu children dừng, chờ và trả trạng thái.
- **Forced:** OS buộc dừng process/group/job sau deadline, có thể bỏ qua cleanup ứng dụng.

**Không thể yêu cầu mọi tiến trình hỗ trợ graceful signal giống nhau**: trên POSIX có signals, trên Windows có IPC, SCM, console events hoặc app-specific protocol.

### 27.2. Thứ tự dừng theo phụ thuộc

Nếu tiến trình cháu đang ghi dữ liệu cho process mẹ, dừng mẹ trước có thể làm cháu mất chỗ báo lỗi. Nếu mẹ còn phải gửi signal cho cháu, buộc dừng mẹ quá sớm làm cleanup fail.

Supervisor cần quyết định:

1. Ngừng tạo grandchildren mới.
2. Yêu cầu worker và helper kết thúc theo protocol.
3. Chờ kết quả hoặc deadline.
4. Escalate trên phạm vi được quản lý.
5. Xác nhận không còn thành phần tác động ngoài ý muốn.
6. Ghi lại failures/partial results cho retry an toàn.

Không có một thứ tự “kill parent trước” hay “kill leaf trước” luôn đúng cho mọi app.

## 28. Một cây process có thể cố ý chứa các job độc lập

Không phải mọi descendant đều phải chết theo parent.

Ví dụ:

- Một launcher mở editor **độc lập** rồi thoát.
- Service nhờ system daemon thực hiện một công việc nền được thiết kế để sống lâu.
- Một build agent mở telemetry collector do hệ thống quản lý.
- Một web server giao nhiệm vụ cho hàng đợi công việc được supervise riêng.

Khi đó, yêu cầu có thể là:

```text
Stop direct worker B,
but DO NOT stop independent service C.
```

**Vấn đề trước tiên là ownership nghiệp vụ**, không phải quan hệ cha–con xuất hiện lúc khởi chạy. Nếu một descendant đã chính thức được bàn giao cho service manager/job khác, việc quét cả process tree rồi kill có thể phá một workflow hợp lệ.

### 28.1. Thiết kế “detach” có chủ đích

Khi một process cần sống độc lập:

- Chuyển **ownership** sang supervisor/service thích hợp.
- Quy định ai giám sát, dừng và nhận lỗi.
- Đóng hoặc chuyển các inherited handles/pipe không còn cần.
- Không dựa vào orphan vô chủ như cơ chế chạy daemon dài hạn.
- Ghi trạng thái/ID job theo cơ chế bền vững phù hợp.

Một lệnh `nohup`, `disown`, `detached` hay `unref` riêng lẻ thường **không hoàn thành tất cả** các yêu cầu này.

## 29. Giám sát và đo lường “job đã dừng”

Những điều kiện quan sát thường có thể chia thành nhiều mức:

| Mức | Câu hỏi | Tín hiệu có thể có |
| --- | --- | --- |
| 1 | Direct child đã exit? | Wait on process handle/PID, exit code. |
| 2 | Chương trình con đã hoàn tất protocol shutdown? | Application ack, health state, IPC. |
| 3 | Những process được theo dõi đã ngừng? | Job/cgroup membership hoặc supervisor report. |
| 4 | Không còn pipes/handles được giữ? | EOF/close + handle tracking. |
| 5 | Artifact có trạng thái nhất quán? | Commit/checksum/manifest/recovery logic. |
| 6 | Tài nguyên của job đã được thu hồi? | Cgroup/Job Object resource usage, file cleanup theo policy. |

Ngay cả khi hệ điều hành báo group trống, một số tác vụ đã được **bàn giao** cho service khác hoặc file vẫn đang bị process ngoài group mở. Ngược lại, một process có thể thoát nhưng để lại kết quả hợp lệ.

Vì vậy định nghĩa “dừng thành công” phải kết hợp **hệ thống** và **nghiệp vụ**, không chỉ dùng exit code một PID.

## 30. Timeout trong request, worker và CI

Có thể có nhiều cấp timeout:

```text
HTTP request deadline
    └─ worker job deadline
         └─ per-command timeout
              └─ per-I/O idle timeout
```

Nếu chỉ có timeout ở per-command, request có thể vẫn treo do pipe/grandchild. Nếu chỉ timeout request rồi bỏ reference tới child, child có thể trở thành **công việc nền vô chủ**.

### 30.1. Các bước thiết kế

- Đặt một **cancellation token/deadline** có thể truyền cho các thành phần hợp tác.
- Biết ai chịu trách nhiệm termination và reap ở từng cấp.
- Tạo group/job/cgroup khi mở tác vụ cần ownership nhiều process.
- Quy định grace period và escalation.
- Có giới hạn output/pipes và đóng stdin nếu không còn dữ liệu.
- Không bắt exception timeout rồi trả success giả.
- Không retry trước khi xét side effects/partial writes của lần trước.
- Đảm bảo cleanup chạy trong shutdown bình thường và có supervisor cho crash/kill.

### 30.2. Crash của parent là một trường hợp riêng

`finally`, `defer`, `try/finally`, `trap EXIT` giúp khi luồng control tới cleanup. Nhưng nếu process bị kill cứng, crash hoặc máy mất nguồn, cleanup trong **ứng dụng cha** có thể không chạy.

Vì vậy:

- Trên Linux, service manager/cgroup có thể nắm ownership vượt quá parent.
- Trên Windows, Job Object với `KILL_ON_JOB_CLOSE` có thể cung cấp hành vi khi handle cuối được đóng theo cấu hình và điều kiện.
- Container runtime có thể quản lý lifecycle trên mức process ứng dụng.
- Những hệ khác cần supervisor thích hợp.

Không tuyên bố `finally` là bảo đảm tuyệt đối khi hệ thống thất bại.

## 31. Bảo mật khi điều khiển nhóm tiến trình

Việc chấm dứt nhiều process là một thao tác nhạy cảm vì có thể gây mất dữ liệu hoặc gián đoạn dịch vụ.

### 31.1. Nguyên tắc “sở hữu trước, tác động sau”

Chỉ cho phép dừng process/group/job khi:

- Ứng dụng **đã khởi tạo hoặc được trao ownership rõ ràng**.
- Có handle/ID được quản lý trong vòng đời hiện tại.
- Đã kiểm tra đúng account/namespace/host.
- Có quyền dừng theo chính sách OS.
- Phạm vi được xác định rõ, không chứa tiến trình của người khác.
- Có deadline, log, trạng thái và rollback/recovery nghiệp vụ.

### 31.2. Không tin PID do người dùng gửi lên API

Một API như:

```text
POST /stop?pid=1234
```

nếu gửi trực tiếp PID vào `kill`/`taskkill` mà không xác thực ownership có thể khiến người dùng dừng process khác.

Giải pháp đúng thường là **ID công việc nội bộ** được server cấp, ánh xạ tới handle/group/job do server sở hữu, cùng authorization. Không cho client tự chỉ định arbitrary PID hoặc PGID của host.

### 31.3. Không dùng tên process làm công cụ “cleanup”

Một lệnh như:

```text
stop all python/node/java processes
```

có thể dừng nhiều dịch vụ khác nhau. Không dùng pattern `pkill -f` từ một fragment không đáng tin, nhất là trên máy dùng chung.

### 31.4. Nguy cơ khi group chứa process ngoài ý định

Nếu bạn gọi lệnh kill process group nhưng group thực ra là foreground group của shell đang dùng, bạn có thể dừng terminal, những lệnh khác và chính tiến trình quản lý cleanup.

Tạo **session/group riêng từ khi spawn**, giữ metadata ownership và test trong môi trường cách ly trước khi tự động hóa tác động nhóm.

## 32. Chẩn đoán Linux: kiểm tra cây, group và cgroup mà không dừng gì

Trên Linux có thể dùng các lệnh **chỉ đọc** tùy hệ thống và quyền:

```bash
ps -o pid,ppid,pgid,sid,stat,cmd -p "$pid"
```

Ở đây `$pid` phải là PID **đã xác minh của một process thuộc công việc bạn được phép quan sát**. Nếu unset hoặc không hợp lệ, cần dừng/validate trước khi gọi.

Có thể xem dạng cây trên những hệ có công cụ:

```bash
pstree -p
```

Nhưng đừng suy `pstree` là toàn bộ quyền truy cập/quan hệ chuẩn xác tại mọi thời điểm; process list có race.

### 32.1. `ps` có thể thiếu các thành phần

Container PID namespace, quyền truy cập `/proc`, process restrictions hoặc tùy chọn của lệnh `ps` có thể khiến output khác giữa host và container.

### 32.2. Kiểm tra cgroup membership trong môi trường được phép

Trên Linux có hệ `/proc`, tệp như:

```text
/proc/<pid>/cgroup
```

có thể cho biết membership tương ứng. **Không chỉnh file trong `/sys/fs/cgroup` chỉ để debug**. Đọc kết quả còn phải xét PID namespace/cgroup namespace, cgroup version và policy của host.

### 32.3. Quan sát khác quản lý

`ps`, `pstree`, `tasklist` và các tiện ích tương tự cho **snapshot**. Chúng không tự tạo quyền sở hữu job, không cam kết tree ổn định và không nên là nguồn ID duy nhất để kill sau thời gian dài.

## 33. Chẩn đoán Windows: process tree, token và Job Object

Trên Windows, các nguồn quan sát có thể gồm:

- Task Manager hoặc Process Explorer theo quyền được phép.
- `Get-Process` để xem process đang tồn tại.
- `tasklist` và các bộ lọc.
- API process handles, parent identifiers và Job Object queries trong ứng dụng/supervisor.
- Event logs hoặc telemetry của service.

### 33.1. Process Explorer là công cụ quan sát, không thay quyền

Một giao diện cây giúp thấy ai được tạo bởi ai, nhưng không chứng minh process nào **thuộc cùng Job Object** hoặc ứng dụng nào có trách nhiệm cleanup. Một parent đã thoát có thể làm hiển thị quan hệ thay đổi theo tool.

### 33.2. Khi service dừng nhưng helper còn lại

Hỏi lần lượt:

1. Helper có được tạo bởi service hay một component khác?
2. Service có dùng Job Object và gán helper từ khi spawn không?
3. Helper có bị breakaway hoặc chưa bao giờ thuộc job?
4. Service có từng yêu cầu graceful shutdown cho helper không?
5. Helper có còn giữ pipe/file handle quan trọng không?
6. Có policy bảo vệ process hoặc lỗi quyền terminate không?
7. Có bản log/exit status đủ chứng minh helper được yêu cầu dừng?

Không lập tức chạy `taskkill /T /F` vào toàn bộ service process khi chưa xác định phạm vi.

## 34. So sánh các API theo đúng phạm vi

| Nền tảng / API | Thường tác động trực tiếp tới | Muốn quản lý nhiều descendants |
| --- | --- | --- |
| POSIX `waitpid(child)` | Trạng thái của child thuộc phạm vi được wait. | Protocol parent supervision, subreaper, group/cgroup tùy mục tiêu. |
| POSIX `kill(pid, SIGTERM)` | Một process PID. | Process group signal hoặc supervisor/cgroup, có giới hạn. |
| POSIX `killpg(pgid, signal)` | Các process hiện thuộc PGID. | Cần group riêng và quản lý escape/race. |
| Bash `wait "$pid"` | Child/job của shell. | Không tự đệ quy grandchildren. |
| Python `Popen.wait/terminate/kill` | Direct child object. | POSIX session/group hoặc Windows Job Object/supervisor. |
| Node `child.kill()` | Direct child theo semantics nền tảng. | Group OS-specific/Job Object/supervisor. |
| Java `Process.waitFor` | Direct child. | Descendant snapshot có giới hạn; supervisor OS. |
| Go `Cmd.Wait` / `CommandContext` | Direct child và I/O lifecycle tương ứng. | Process group/cgroup/Job Object hoặc supervisor. |
| .NET `Process.WaitForExit` | Process handle. | `Kill(entireProcessTree:true)` có giới hạn; Job Object/cgroup. |
| PowerShell `Stop-Process` | Process được chọn. | Cơ chế nền tảng phù hợp, không chỉ tên/PID. |
| Windows `TerminateProcess` | Một process handle. | `TerminateJobObject`/Job Object lifecycle. |
| Windows `taskkill /T` | Cây theo quan sát của tool. | Không thay membership/job containment. |
| Linux service manager + cgroup | Nhóm process của service theo config. | Cần ownership/delegation/unit policy đúng. |
| Windows Job Object | Tập members được gán vào job. | Cần assignment/breakaway/nesting/handle policy đúng. |

Không so sánh chỉ bằng tên hàm `kill`/`terminate`: **ngữ nghĩa phạm vi** mới là điều quyết định.

## 35. Checklist thiết kế trước khi gọi một công cụ có thể spawn descendants

- [ ] Có biết **direct child** là ai và giữ handle/PID trong lifecycle hiện tại?
- [ ] Child có thể gọi shell, compiler, browser, service, helper hoặc subprocess khác?
- [ ] Yêu cầu là chờ child hay **chờ toàn job hoàn tất**?
- [ ] Result code nào là authoritative cho nghiệp vụ?
- [ ] Child tự chờ tất cả children hay giao trách nhiệm cho supervisor?
- [ ] Deadline/cancellation có được truyền hợp tác không?
- [ ] Khi cancel, cần graceful shutdown ở những process nào?
- [ ] Có chính sách escalation sau grace period không?
- [ ] Có group/session/cgroup/Job Object **riêng từ lúc spawn** không?
- [ ] Có descendants có thể rời group hoặc được bàn giao độc lập?
- [ ] Có rủi ro PID reuse hoặc cây thay đổi trong lúc enumerate?
- [ ] Có file descriptors/handles bị descendant giữ làm pipe chưa EOF?
- [ ] Có process nào chạy quyền khác hoặc không thể terminate?
- [ ] Có xử lý spawn failure khác child exit failure?
- [ ] Có wait/reap đúng đối tượng để tránh zombie/leak?
- [ ] Có hạn chế output size và tránh deadlock hai pipes?
- [ ] Có log đúng thời điểm start/cancel/exit và lý do dừng?
- [ ] Có đang dùng process **name** hoặc PID do client cung cấp để kill?
- [ ] Có test cả khi parent crash/timeout trong môi trường cách ly?
- [ ] Có xác minh mọi artifact/side effect an toàn để retry?
- [ ] Có chủ sở hữu rõ cho những descendants **cố ý sống lâu hơn parent**?

## 36. Bài thực hành

### Bài A — Vẽ process tree

Cho A tạo B; B tạo C và D; D tạo E. Hãy xác định:

1. Child trực tiếp của A.
2. Descendants của A.
3. Child trực tiếp của B.
4. Những tiến trình A **không tự có handle** khi chỉ giữ object trả về cho B.

Vì sao `wait(B)` chưa đủ để xác nhận C, D, E đã dừng?

### Bài B — Direct kill và process tree

B tạo C rồi đang xử lý. A gửi SIGTERM cho B; B không có handler truyền tín hiệu. C có bắt buộc nhận SIGTERM không? Nếu B thoát trước C, trên Unix C có thể được xử lý quan hệ parent ra sao?

### Bài C — Orphan với zombie

Phân biệt một child còn sống khi parent chết với một process đã chết nhưng chưa được wait. Tại sao gửi SIGKILL cho zombie không phải cách xử lý nó? Vai trò của parent/subreaper là gì?

### Bài D — PID/PPID/PGID/SID

Cho một bảng process giả định:

| PID | PPID | PGID | SID |
| --- | --- | --- | --- |
| 100 | 1 | 100 | 100 |
| 110 | 100 | 110 | 100 |
| 111 | 110 | 110 | 100 |
| 112 | 110 | 112 | 112 |

Vẽ process tree theo PPID. Nhóm 110 có những members nào? Tại sao 112 có thể là descendant của 100 nhưng không ở cùng process group với 111?

### Bài E — Ctrl+C

Giải thích tại sao Ctrl+C trên foreground pipeline trong terminal Unix thường tác động nhiều process, trong khi `kill -TERM <pid>` chỉ nhắm một PID. Điều gì thay đổi nếu chạy non-interactive không bật job control?

### Bài F — `wait` trong Bash

Viết script chạy `sleep 0.2 &`, lưu `$!`, `wait` rồi lấy `$?` ngay sau wait. Vì sao thao tác này không tự chờ cháu do child tạo ra? `jobs` có nhìn thấy mọi descendant không?

### Bài G — `exec` trong wrapper

Một shell wrapper gọi `exec /trusted/bin/tool "$@"`. So sánh với cách wrapper khởi chạy `/trusted/bin/tool "$@"` rồi `wait`. Khi nào `exec` có ích cho signal/exit-status forwarding, và vì sao nó không tạo cơ chế kill-tree?

### Bài H — `trap` và SIGKILL

Nêu ba tình huống cleanup trong Bash có `trap EXIT` không được bảo đảm. Tại sao không đặt mọi bí quyết quản lý job vào một `trap` mà không có supervisor?

### Bài I — Python child/grandchild demo

Phân tích ví dụ phần 18.1. Vì sao child có thể kết thúc khi grandchild còn sống? Tại sao grandchild redirect stdout/stderr tới `DEVNULL`? Vì sao không dùng PID được in để kill một thời gian sau?

### Bài J — Process group riêng từ lúc spawn

Trên POSIX, giải thích `start_new_session=True` giúp gì và `os.killpg` nhắm tới ai. Nêu ba trường hợp thao tác kill group **không đồng nghĩa** dừng tất cả descendants.

### Bài K — PID reuse và snapshot

Một chương trình liệt kê descendants rồi chờ 10 phút trước khi kill các PID đó. Liệt kê rủi ro process mới xuất hiện, reparenting và PID reuse. Vì sao một snapshot không đủ cho chính sách “dừng mọi worker của job”?

### Bài L — Cgroup và subreaper

Phân biệt cgroup với subreaper: cơ chế nào quản lý membership/tài nguyên, cơ chế nào giúp nhận và reap orphan descendants? Nếu đã có subreaper, mọi process thuộc job có tự dừng khi cancel không?

### Bài M — systemd và container

Một service Linux dùng nhiều helper. So sánh việc gửi SIGTERM vào main PID với việc service manager dừng unit theo policy cgroup. Vì sao không đổi `KillMode` hoặc ghi `cgroup.kill` lên service dùng chung để thử?

### Bài N — Windows TerminateProcess với Job Object

Giải thích vì sao terminate handle của process B không giống terminate Job Object chứa B, C, D. `KILL_ON_JOB_CLOSE` có điều kiện gì về handles và membership? Vì sao việc assign process vào job sau khi cho nó chạy tạo race?

### Bài O — `taskkill /T`

Vì sao `taskkill /PID ... /T` có thể dừng descendants được tìm thấy nhưng chưa bảo đảm quản lý mọi process được spawn trong tương lai hoặc không còn hiện diện trong nhánh cây mà tiện ích quan sát? Phân tích rủi ro thêm `/F`.

### Bài P — Windows console groups

So sánh POSIX PGID và Windows console process group. Vì sao `CREATE_NEW_PROCESS_GROUP` trong Python trên Windows không tương đương tạo Job Object? `CTRL_BREAK_EVENT` có điều kiện sử dụng nào?

### Bài Q — Node `kill`, `detached` và `unref`

Một Node application gọi `spawn`, sau đó `child.unref()`. Điều gì khác với `child.kill()`? Trên POSIX, `detached: true` có thể giúp tổ chức group như thế nào? Vì sao không suy tương tự trên Windows?

### Bài R — Java, Go và .NET

So sánh:

- Java `ProcessHandle.descendants()` rồi `destroy()`.
- Go `exec.CommandContext` bị cancel.
- .NET `Process.Kill(entireProcessTree:true)`.

Phương án nào dùng snapshot, phương án nào thường chỉ tác động direct child, và vì sao cả ba cần được test cùng supervisor/OS policy khi đòi bảo đảm toàn job?

### Bài S — Pipe bị giữ bởi grandchild

B tạo C, C kế thừa write end stdout pipe. B exit, A đã wait B nhưng vẫn không thấy EOF. Giải thích. Đề xuất xử lý bằng cách đóng/redirect inherited handles và dùng timeout/stream lifecycle phù hợp.

### Bài T — Thiết kế API hủy công việc an toàn

Một service có endpoint dừng job. Khách gửi `job_id`, không phải PID. Thiết kế bảng ánh xạ `job_id -> owner/handle/group/job` và các bước authorization, graceful shutdown, grace period, escalation, verification. Vì sao API không được nhận một PID tùy ý từ client rồi `kill`?

### Bài U — CI biên dịch có nhiều helpers

Một job CI chạy build process B; B sinh compiler C, linker D, test worker E. Khi job timeout, pipeline chỉ dừng B nhưng CPU vẫn cao. Đề xuất phương án theo OS:

- Linux: supervisor/cgroup hoặc group/session riêng với giới hạn.
- Windows: Job Object với chính sách membership rõ.
- Logging: trạng thái direct child, worker members, stdout/stderr, artifact.
- Policy: graceful shutdown rồi forced cleanup có kiểm soát.

Vì sao quét tên `gcc`, `clang`, `node` rồi stop tất cả không an toàn trên shared runner?

### Bài V — Khi descendant được bàn giao độc lập

Một launcher tạo một editor do user chủ động mở và một worker CI tạm thời. Khi launcher thoát, editor được phép sống tiếp, còn worker phải được dọn. Thiết kế **hai nhóm ownership khác nhau**. Vì sao kill toàn bộ process tree theo PPID có thể gây mất dữ liệu người dùng?

**Kết quả cần đạt:** người học phân biệt được **child trực tiếp**, **descendants**, **process tree**, **process group/session**, **cgroup** và **Windows Job Object**; hiểu `wait()`/`terminate()` thường chỉ theo dõi direct child, nhận biết orphan/zombie, signal propagation và inherited pipe handles; biết khi nào dùng POSIX process group/cgroup, Windows Job Object hoặc supervisor; hiểu giới hạn của `taskkill /T`, Java descendant snapshot và .NET `Kill(entireProcessTree:true)`; đồng thời thiết kế hủy tác vụ/timeout/cleanup có ownership rõ, quyền tối thiểu, kiểm chứng trạng thái và không dừng nhầm tiến trình ngoài phạm vi công việc.
