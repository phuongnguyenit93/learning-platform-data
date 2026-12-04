# Biến môi trường ảnh hưởng tới trình nạp hoặc runtime

Một chương trình thực thi đúng tệp binary nhưng lại nạp thư viện ở vị trí khác; một Python job import module ngoài dự kiến dù source code không đổi; một Node.js service tự động có thêm startup options; một script Bash chạy từ CI thực thi nội dung của file cấu hình shell mà người vận hành chưa xem. Trong các trường hợp này, nguyên nhân có thể là **biến môi trường điều khiển trình nạp (loader), đường dẫn tìm mã hoặc hành vi khởi tạo runtime**.

Bài thuộc chương **Bảo mật** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng I/O, pipeline, mã thoát và sự khác biệt Bash–PowerShell để tự động hóa có thể kiểm tra. Trọng tâm ở đây: hiểu **khi nào một biến chỉ chứa cấu hình, khi nào nó thay đổi nguồn mã được nạp**, và cách giới hạn phạm vi môi trường của shell, interpreter, service, container, SSH hoặc CI.

> **Nguyên tắc an toàn:** Environment được truyền vào process là **đầu vào phải xét độ tin cậy**, không phải mặc nhiên đáng tin chỉ vì nó không xuất hiện trong arguments. Một số tên như `LD_PRELOAD`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `BASH_ENV` hoặc `PSModulePath` có thể làm process tìm, nạp hoặc thực thi mã khác với ý định. Hãy quản lý **ai được đặt biến, biến được truyền qua ranh giới nào, path nào được tin cậy và cách kiểm chứng executable/module thực**.

## 1. Kết quả học tập và giới hạn phạm vi

Sau bài này, người học có thể:

1. Phân biệt **shell variable**, **exported environment**, **command argument** và **runtime configuration**.
2. Mô tả cách môi trường đi từ process cha tới process con, không tự động đi ngược lại.
3. Nhận diện nhóm biến tác động **executable lookup**, **dynamic library loading**, **module import** và **runtime startup**.
4. Giải thích vì sao việc đặt `PATH`/`LD_*`/`PYTHONPATH` từ một nguồn không tin cậy có rủi ro.
5. Phân biệt Linux ELF loader, macOS dynamic loader, Windows DLL lookup và các runtimes Python, Node, Java, .NET, PowerShell.
6. Hiểu các giới hạn của những bảo vệ như Linux secure-execution, macOS SIP hoặc policy của `sudo`.
7. Chẩn đoán đúng process mà không in toàn bộ environment hoặc chạy probe nguy hiểm.
8. Thiết kế environment tối thiểu cho service, CI, container, SSH, cron và job được cấp quyền.

Bài sử dụng **ví dụ phòng vệ và đọc-only**. Không yêu cầu tạo thư viện can thiệp process, chèn hook vào binary của người khác, vô hiệu security policy, chạy payload hay sửa cấu hình máy chủ production. Những cấu hình nguy hiểm được nhắc tới để nhận diện và kiểm soát, không phải hướng dẫn khai thác.

## 2. Sơ đồ đường đi của biến môi trường

```text
     User / CI / service manager / scheduler
                    |
             tạo environment
                    |
                    v
    +---------------------------------+
    | Shell / launcher process         |
    | PATH, HOME, runtime variables... |
    +----------------+----------------+
                     |
             exec / CreateProcess
                     |
                     v
    +---------------------------------+
    | Executable + OS loader           |
    | image path, shared libraries     |
    | environment-dependent lookup     |
    +----------------+----------------+
                     |
                     v
    +---------------------------------+
    | Language runtime                 |
    | import paths, startup hooks      |
    | command options, package search  |
    +----------------+----------------+
                     |
                     v
    +---------------------------------+
    | Application                      |
    | config precedence, subprocesses  |
    | output, exit status, side effects|
    +---------------------------------+
```

Các tầng có điểm kiểm soát khác nhau. `PATH` giúp **launcher/shell** chọn executable khi gọi tên không có đường dẫn tường minh. Dynamic linker có thể xét `LD_LIBRARY_PATH` trên Linux thông thường, nhưng không phải vì thế launcher tự đổi đường dẫn binary. Interpreter như Python lại có **import search path** riêng.

### 2.1. Cùng một biến có thể tác động nhiều child processes

Khi một process export `PATH` hoặc `PYTHONPATH`, các child processes mới tạo có thể nhận nó trừ khi launcher lọc/thay thế. Nếu child gọi subprocess khác và tiếp tục truyền environment, ảnh hưởng có thể lan sâu hơn.

### 2.2. Environment không phải bộ nhớ chung của toàn hệ điều hành

Thay `PATH` trong một tab Bash không sửa environment của `sshd`, một service systemd đang chạy hoặc terminal khác. Ngược lại, biến được cấp cho CI job không tự truyền vào container/service riêng khi launcher không cấu hình đường đi ấy.

### 2.3. Khả năng thực thi mã phụ thuộc chương trình tiêu thụ biến

Một tên environment vô hại với một chương trình có thể có ý nghĩa đặc biệt với chương trình khác. `APP_MODE=readonly` chỉ là chuỗi nếu ứng dụng không đọc nó; `PYTHONPATH` có ý nghĩa với Python; `LD_PRELOAD` được dynamic loader tương thích xử lý trong các trường hợp áp dụng. Cần xác định **consumer**, không chỉ nhìn tên.

## 3. Shell variable, exported variable và environment của child

Trong Bash:

```bash
DEMO_MODE=local-only
printf 'parent shell: %s\n' "$DEMO_MODE"

# Child /bin/sh không nhận biến chưa export theo mặc định:
sh -c 'printf "child: %s\n" "${DEMO_MODE-<unset>}"'

export DEMO_MODE
sh -c 'printf "exported child: %s\n" "${DEMO_MODE-<unset>}"'
```

**Lưu ý:** Nếu biến `DEMO_MODE` đã được export từ trước, gán lại giá trị không nhất thiết xóa thuộc tính export. Với thử nghiệm chính xác, dùng shell test sạch được phép và xác minh environment, đừng suy từ prompt.

### 3.1. Gán biến cho riêng một command

```sh
DEMO_MODE=readonly sh -c 'printf "%s\n" "$DEMO_MODE"'
```

Trên POSIX-like shell, assignment trước command có thể cung cấp biến cho **lời gọi đó**. Nó không bảo đảm value được app tin cậy hoặc các lớp launcher khác không thay thế.

### 3.2. `env` không đối số có thể tiết lộ bí mật

```sh
# Chỉ đọc một biến KHÔNG nhạy cảm:
printf 'HOME=%s\n' "${HOME-<unset>}"
```

Không mặc định chạy `env`/`printenv` hoặc `set` để in hết environment vào CI logs. Process có thể chứa token, credentials, proxy password, đường dẫn nhạy cảm hoặc key material được cấp từ secret manager.

### 3.3. Biến unset khác biến có giá trị rỗng

```bash
unset DEMO_MODE
printf 'unset? %s\n' "${DEMO_MODE+x}"

DEMO_MODE=''
export DEMO_MODE
printf 'present? %s\n' "${DEMO_MODE+x}"
```

Một số loaders/runtimes phân biệt “không có biến” và “biến rỗng”; số khác áp default. Chính sách sạch environment cần nêu rõ **cho phép tên nào, giá trị hợp lệ ra sao và hành vi khi thiếu**.

## 4. Bốn lớp “đường dẫn tìm mã” khác nhau

| Cơ chế | Ai sử dụng | Ví dụ | Điều có thể bị ảnh hưởng |
| --- | --- | --- | --- |
| Executable lookup | Shell/launcher/OS API | `PATH`, Windows `PATHEXT` | `python` hoặc `git` nào được chạy |
| Dynamic library lookup | OS loader/runtime native | `LD_LIBRARY_PATH`, platform loader configuration | Shared object/DLL/dylib nào được nạp |
| Module/package lookup | Language runtime | `PYTHONPATH`, `NODE_PATH`, `PSModulePath`, `CLASSPATH` | Module, assembly, class nào được tìm |
| Startup options/hooks | Shell hoặc runtime | `BASH_ENV`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` | Tùy chọn khởi tạo và mã được nạp khi chạy |

### 4.1. `PATH` không phải `PYTHONPATH`

Đưa `/opt/app/bin` vào `PATH` có thể giúp shell tìm `python` hoặc CLI. Nó không có nghĩa Python thêm `/opt/app/bin` vào `sys.path` theo mọi điều kiện. Ngược lại, `PYTHONPATH` có thể ảnh hưởng module import nhưng không làm shell tìm thấy executable `python`.

### 4.2. `LD_LIBRARY_PATH` không phải `PATH`

Trong các trường hợp Linux dynamic linking hỗ trợ, `LD_LIBRARY_PATH` tác động tìm thư viện chia sẻ, không trực tiếp quyết định tên executable nào được shell chọn. Quy tắc tìm thư viện còn phụ thuộc ELF metadata, `RPATH`/`RUNPATH`, linker cache, kiến trúc, security mode và implementation.

### 4.3. Một path tồn tại chưa chắc đáng tin

Một directory có thể tồn tại và chứa file đúng tên nhưng writable bởi user không đáng tin, là symlink tới nơi khác hoặc chứa artifact từ build chưa xác thực. Kiểm soát path search cần đi kèm **ownership, permissions, integrity và supply-chain provenance**.

## 5. `PATH`: ranh giới chọn chương trình

`PATH` là danh sách thư mục giúp shell và một số process APIs tìm executable khi command không chỉ rõ đường dẫn.

```sh
# Quan sát, không sửa PATH:
printf 'PATH=%s\n' "$PATH"
command -v python3
command -v git
```

Không in toàn `PATH` khi đường dẫn nội bộ bị xem là nhạy cảm; trong automation có thể ghi những thành phần đã mask hoặc chỉ đường dẫn binary được kiểm duyệt.

### 5.1. PATH hijacking là gì?

Nếu một process gọi `tool` bằng tên, và thư mục được ưu tiên trong `PATH` có thể ghi bởi tác nhân không đáng tin, process có thể chạy **một executable khác** với ý định. Rủi ro cao hơn khi automation dùng quyền service account, chạy từ thư mục project chưa được review hoặc có credentials.

### 5.2. Thư mục rỗng trong PATH

Trên một số POSIX shell/API conventions, một thành phần PATH rỗng có thể được hiểu là current directory. Cú pháp `PATH=:/usr/bin` hoặc `PATH=/usr/bin:` có thể làm current directory tham gia lookup. Tránh các entries rỗng và `.` trong PATH của job nhạy cảm; kiểm tra implementation thật.

### 5.3. Dùng đường dẫn executable rõ cho thao tác nhạy cảm

```sh
# Mẫu an toàn về mặt chọn chương trình, chỉ quan sát:
 /usr/bin/id
 /usr/bin/printf '%s\n' 'diagnostic'
```

Đường dẫn tuyệt đối giảm phụ thuộc lookup `PATH` nhưng không chứng minh binary **đáng tin**. Path có thể bị thay trên filesystem không kiểm soát; phải xét integrity/permissions và mô hình triển khai.

### 5.4. `PATH` của subprocess có thể cần khác PATH của parent

Một application Python có thể được chạy bằng `/opt/app/.venv/bin/python` và import đúng package, nhưng khi nó gọi subprocess bằng tên `git`, `PATH` của process vẫn quyết định executable con. Một lựa chọn interpreter tường minh không tự làm sạch toàn bộ environment.

### 5.5. Command cache và alias/function

Bash có thể hash đường dẫn executable; shell functions/aliases có thể che external command. `command -v` giúp quan sát shell lookup; với Bash có thể dùng `type -a`. Trong PowerShell, `Get-Command -All` phân biệt alias, function, cmdlet và executable. Không dùng một lệnh `which` đơn lẻ như bằng chứng tuyệt đối trên mọi shell.

## 6. Trust boundary quan trọng hơn cách viết biến

Một environment value đi từ nguồn đáng tin vào process ít đặc quyền có rủi ro khác hẳn một environment value do pull request chưa review đưa vào job có token triển khai.

### 6.1. Những câu hỏi cần hỏi trước khi cho phép biến

1. **Ai kiểm soát tên và giá trị?** User, repository, CI input, system config, remote SSH client hay attacker?
2. **Process tiêu thụ biến chạy bằng quyền nào?** User thường, service account, root, Administrator?
3. **Biến ảnh hưởng dữ liệu hay quyết định mã được nạp?** `APP_MODE` khác loader path.
4. **Path trỏ tới đâu và ai có quyền ghi?** Directory của package manager, workspace build hay shared temp?
5. **Có qua ranh giới đặc quyền không?** `sudo`, service manager, privileged container, restricted account?
6. **Có được log/inherited tiếp không?** Child process có nhận token hoặc startup hook không?
7. **Policy nào chặn và kiểm tra?** Allowlist, permission, signature, sandbox hoặc runtime flags?

### 6.2. Những ranh giới không nên coi là tự bảo vệ

- SSH mã hóa transport nhưng không biến environment thành nội dung trusted cho server.
- Python venv cách ly packages nhưng không sandbox quyền OS của Python code.
- Container quản lý process/filesystem riêng nhưng không mặc nhiên ngăn mọi loader/runtime manipulation bên trong.
- `sudo` có thể lọc environment nhưng không thay việc kiểm soát executable/file permissions.
- Chạy một command “vào ban đêm” trong cron không làm PATH/secret tự an toàn.

### 6.3. Quy tắc thực hành

**Môi trường tối thiểu, quyền tối thiểu, nguồn mã tối thiểu, quan sát đúng process.** Nếu một biến có thể điều khiển nơi nạp mã, hãy đặt/kiểm tra nó như một cấu hình bảo mật, không như một preference chỉ để tiện vận hành.

## 7. Linux ELF dynamic loader và các biến `LD_*`

Trên nhiều hệ Linux dùng ELF và dynamic linker như glibc `ld.so`, một executable động có thể khai báo các **shared objects** cần nạp. Trình nạp quyết định nơi tìm thư viện theo nhiều nguồn:

- Metadata trong executable/shared object, ví dụ `DT_RPATH` hoặc `DT_RUNPATH`.
- Các directory library được cấu hình cho hệ thống và cache.
- Một số biến môi trường có ý nghĩa với loader.
- CPU architecture/ABI, namespace và các policy bảo mật.
- Chế độ **secure execution** hoặc những hạn chế đặc biệt.

Không suy một **search order duy nhất** từ tên `LD_LIBRARY_PATH`. Thứ tự và phạm vi tìm kiếm phụ thuộc implementation, ELF tags, đối tượng được nạp, môi trường và secure mode.

### 7.1. `LD_LIBRARY_PATH` có tác dụng gì?

Trong những process ELF động mà loader cho phép, `LD_LIBRARY_PATH` có thể bổ sung những directory để tìm shared libraries lúc runtime. Nó khác `PATH` của shell: một file `libexample.so` thường không phải executable được gọi bằng tên command.

**Rủi ro:** Nếu directory được ưu tiên có thể ghi bởi untrusted user, một application có thể nạp thư viện không được nhà phát hành dự định, với quyền của process. Đây là lý do job đặc quyền không nên nhận library search path tùy ý từ client hoặc project chưa tin cậy.

### 7.2. Đừng dùng `LD_LIBRARY_PATH` để sửa mọi lỗi liên quan thư viện

Lỗi “cannot open shared object file” có thể do package chưa cài, architecture/ABI không tương thích, đường dẫn đã đổi, executable sử dụng `RUNPATH` không phù hợp hoặc file không đọc được. Đưa thư mục lạ lên library path có thể làm lỗi khó phát hiện hơn hoặc tạo rủi ro supply chain.

Quy trình phù hợp: xác định **executable thật, dependencies, policy deploy và package nguồn đáng tin**; dùng rpath/runpath/package manager/container image theo quy trình quản trị, rồi kiểm thử trong môi trường đích.

### 7.3. `LD_PRELOAD` là gì?

Ở một số dynamic loaders (đặc biệt GNU/Linux glibc) và trong các điều kiện cho phép, `LD_PRELOAD` yêu cầu nạp một hoặc nhiều shared objects trước các dependency bình thường. Đây có thể là cơ chế hợp pháp cho profiling, tracing hoặc tương thích, nhưng cũng có thể làm **thay đổi hành vi của process ngoài ý định**.

Vì khả năng can thiệp vào mã chạy, job production không nên thừa kế `LD_PRELOAD` tùy ý từ shell, SSH client, CI input hoặc user có quyền ghi directory chứa library.

### 7.4. `LD_AUDIT` không phải biến log bình thường

Trong các loader hỗ trợ, `LD_AUDIT` có thể chỉ định audit libraries được loader nạp để quan sát một số hoạt động dynamic linking. Nó là **code-loading surface**, không nên coi là một switch chỉ bật văn bản chẩn đoán.

### 7.5. `LD_DEBUG` và verbose loader diagnostics

`LD_DEBUG` có thể làm một số loader in chẩn đoán về cách tìm và nạp libraries. Dù không đồng nghĩa yêu cầu nạp code tùy ý, output có thể tiết lộ layout thư viện, đường dẫn hoặc metadata, dễ gây nhiễu stdout/stderr và ảnh hưởng khả năng đọc log.

Không bật loader debug vô điều kiện trên service đang mang secret. Khi cần, dùng môi trường test đã được phê duyệt và loại bỏ thông tin nhạy cảm trước khi chia sẻ.

### 7.6. Các tên `LD_*` khác không có cùng nghĩa

`LD_BIND_NOW`, `LD_TRACE_LOADED_OBJECTS`, `LD_DYNAMIC_WEAK`, `LD_ORIGIN_PATH` và những tên khác có thể được một số loader/versions hỗ trợ với semantics riêng. Không thiết kế policy kiểu “chỉ xóa `LD_PRELOAD` là đã sạch mọi biến loader”; nên sử dụng **allowlist các tên được phép** phù hợp với process, không chỉ blacklist vài mẫu.

### 7.7. Một đường dẫn loader sai có thể chỉ gây lỗi, không nhất thiết thành khai thác

Việc đặt `LD_LIBRARY_PATH` không phù hợp có thể làm program khởi động lỗi hoặc nạp ABI không tương thích. Để kết luận có rủi ro thực thi mã trái phép, cần chứng minh loader có dùng biến, directory có thể bị tác nhân ảnh hưởng, binary nào được chọn và privilege context. Đừng suy quá mức từ sự xuất hiện của một tên biến.

## 8. Linux secure-execution mode và giới hạn của nó

Trên những nền tảng có cơ chế dynamic loading kiểu glibc, loader có thể chuyển sang **secure-execution mode** khi kernel cung cấp những dấu hiệu bảo mật (ví dụ một số trường hợp `AT_SECURE` liên quan thực thi đặc quyền hoặc chính sách LSM).

Trong chế độ đó, nhiều biến môi trường có thể bị **bỏ qua, thay đổi hoặc loại khỏi environment mà chương trình nhìn thấy**. Một số tên điển hình gồm các biến loader nhạy cảm như `LD_PRELOAD`, `LD_LIBRARY_PATH` hoặc `LD_AUDIT`, tùy implementation/rules.

### 8.1. Không thể kết luận chỉ bằng `id -u`

Một process chạy với effective UID khác real UID có thể là trường hợp đáng chú ý, nhưng các trigger của secure mode không chỉ có “đang root” hoặc “setuid bit có bật”. Ngược lại, một process root bình thường cũng không mặc nhiên được mọi loader biến bảo vệ theo cùng cách.

### 8.2. Secure mode không là lý do bỏ input validation

Ngay cả nếu loader bỏ qua `LD_PRELOAD`, chương trình vẫn có thể đọc `PATH`, `PYTHONPATH` của subprocess, config files hoặc app-defined variables. Không xem một biện pháp ở **dynamic linker** là sandbox tổng quát chống mọi loại environment injection.

### 8.3. Không dùng chế độ setuid làm cách “khử biến”

Đặt setuid trên một script hoặc executable không phải một chiến lược kiểm soát environment phù hợp; nhiều OS còn có policy đặc biệt cho scripts và privileged binaries. Cách phòng vệ là quản lý identity, môi trường và code path theo thiết kế được hỗ trợ, không thử nâng quyền để mong loader tự lọc hộ.

### 8.4. Không cần thử bằng một binary đặc quyền

Bài này không yêu cầu tạo/chạy setuid binary hay đổi ownership để xem loader chấp nhận biến nào. Trong vận hành, sử dụng tài liệu của hệ/loader đang chạy và công cụ quan sát có ủy quyền thay vì tác động lên executable đặc quyền.

## 9. So sánh `RPATH`, `RUNPATH` và environment library search

Một executable ELF có thể chứa metadata về vị trí tìm shared libraries.

| Nguồn | Được quyết định khi nào? | Vấn đề an toàn cần xét |
| --- | --- | --- |
| `DT_RPATH` / `DT_RUNPATH` | Thường trong quá trình build/link | Đường dẫn trỏ tới directory đáng tin? |
| System library directories/cache | Khi cấu hình OS/image | Package nguồn có quản trị, integrity? |
| `LD_LIBRARY_PATH` | Environment tại runtime khi loader sử dụng | Ai kiểm soát, có qua privilege boundary? |
| `LD_PRELOAD` | Runtime loader preload request khi hỗ trợ | Chỉ định mã được nạp sớm |
| `LD_AUDIT` | Runtime audit loading khi hỗ trợ | Audit module cũng là executable code |

### 9.1. `RPATH` và `RUNPATH` khác phạm vi kế thừa

Trên những ELF loaders phổ biến, `RUNPATH` có thể áp cho việc tìm **direct dependencies**, trong khi `RPATH` có những quy tắc khác đối với dependency graph; thậm chí thứ tự áp dụng relative to `LD_LIBRARY_PATH` khác khi có hoặc thiếu `RUNPATH`. Vì vậy, không viết một luật “loader luôn ưu tiên X trước Y” áp cho mọi binary.

### 9.2. Path tương đối hoặc token động cần kiểm tra trong package

Một số ELF metadata hỗ trợ token như `$ORIGIN` theo loader rules; nó có thể hữu ích để deploy ứng dụng cùng libraries trong một directory structure riêng. Nhưng directory của ứng dụng vẫn phải có quyền/ownership phù hợp: nếu attacker ghi được shared object vào đó, packaging “gói chung” không còn đủ để tin cậy.

### 9.3. Kiểm tra metadata không thực thi binary nếu chưa cần

Trong môi trường Linux có công cụ đọc ELF phù hợp, có thể **chỉ quan sát metadata**:

```sh
# Chỉ minh họa với executable do bạn được phép kiểm tra:
# readelf -d /path/to/trusted-program
```

`readelf` có thể vắng mặt trong image tối giản. Output cũng cần được diễn giải theo loader/runtime thực, không kết luận một rủi ro chỉ từ việc nhìn thấy một `RUNPATH`.

### 9.4. Cẩn thận với `ldd` trên executable không tin cậy

`ldd` thường được dùng để xem dependencies, nhưng việc chạy trên executable không đáng tin hoặc ELF interpreter bất thường có thể có **rủi ro thực thi** trên một số triển khai/tình huống. Không đưa binary từ nguồn chưa biết vào quy trình tự động `ldd` với quyền cao. Ưu tiên công cụ phân tích metadata không thực thi và môi trường cách ly.

## 10. macOS dynamic loader: `DYLD_*` và policy của hệ thống

Trên macOS, dynamic loader `dyld` có những biến có thể tác động đường dẫn libraries hoặc việc chèn image ở các ngữ cảnh được hỗ trợ, ví dụ các tên thuộc nhóm `DYLD_LIBRARY_PATH`, `DYLD_FALLBACK_LIBRARY_PATH` và `DYLD_INSERT_LIBRARIES`.

### 10.1. Không chuyển nguyên mô hình Linux sang macOS

`LD_LIBRARY_PATH` là khái niệm quen thuộc ở GNU/Linux, trong khi macOS có loader/metadata và policy riêng. Rủi ro library search vẫn tồn tại theo những điều kiện nhất định, nhưng tên biến, cách resolve `@rpath`/`@loader_path`/`@executable_path` và thứ tự lookup khác ELF glibc.

### 10.2. System Integrity Protection (SIP) có thể hạn chế `DYLD_*`

macOS có các cơ chế như System Integrity Protection và hardened runtime có thể **lọc hoặc bỏ qua một số biến loader** trong những launch contexts/processes được bảo vệ. Không nói `DYLD_INSERT_LIBRARIES` luôn hoạt động, cũng không nói mọi application đều được SIP bảo vệ như nhau.

### 10.3. Không coi behavior của system command là behavior của app tự build

Thử một biến với executable hệ thống được macOS bảo vệ rồi thấy nó bị bỏ qua **không chứng minh** cùng biến vô hiệu với app third-party hoặc process trong development environment. Phải đọc policy của app/runtime đang xét.

### 10.4. Code signing và library validation có vai trò riêng

Trên macOS, code signing, hardened runtime, library validation và entitlement settings có thể tác động việc load dynamic code. Chúng không chỉ là câu chuyện environment. Cấu hình security cần dựa trên cách ứng dụng được build/sign/deploy chứ không dựa vào một biến môi trường đơn lẻ.

### 10.5. Không tìm cách tắt SIP để sửa lỗi thư viện

Nếu một macOS app không nạp được library do security policy, hãy chẩn đoán package, signing và supported runtime configuration theo quy trình của nhà phát hành; không tắt bảo vệ hệ thống để thử một biến loader trong production.

## 11. Windows DLL loading: `PATH` có liên quan nhưng không phải quy tắc duy nhất

Windows có các cơ chế tìm và nạp DLL theo API, package model, module identity và search flags. Khác Linux `ld.so`, không có một biến `LD_LIBRARY_PATH` tương đương mang tính mặc định cho mọi process Windows.

### 11.1. DLL search order có nhiều nguồn

Tùy loại ứng dụng/API và mode, Windows có thể xét:

- DLL đã được load hoặc các module có định danh được hệ thống quản lý.
- **Known DLLs** và package dependency graph khi áp dụng.
- Directory của executable/application.
- System directories và Windows directory.
- Current directory, theo safe DLL search mode/các điều kiện khác.
- Các thư mục được app thêm bằng APIs chuyên dụng.
- `PATH` trong những trường hợp có tham gia search.

**Không viết một thứ tự cố định duy nhất cho mọi Windows application.** Search order có thể thay theo packaged/unpackaged app, safe search mode, flags và system policy.

### 11.2. `PATH` có thể mở rộng bề mặt tìm DLL

Một directory không tin cậy trong PATH của service có thể tạo rủi ro khi ứng dụng hoặc thư viện phụ thuộc vào các quy tắc search có xét PATH. Nhưng cách tấn công/phòng vệ không thể được xác định chỉ bằng “PATH đứng đầu” vì Windows loader có search order và mitigation khác.

### 11.3. Dùng APIs load library an toàn hơn dựa vào current directory

Ứng dụng Windows có thể sử dụng đường dẫn tuyệt đối/đã xác minh hoặc APIs như `LoadLibraryEx` cùng search flags phù hợp, và `SetDefaultDllDirectories`/`AddDllDirectory` khi được thiết kế đúng. Những APIs này cần code review/QA, không phải lời khuyên sửa registry hay tắt global safe search mode.

### 11.4. Signing/ACL và package integrity

DLL đúng filename chưa chắc là DLL đúng nhà phát hành. Kiểm tra code-signing policy, ACL/ownership, integrity, package source và update mechanism. Một thư mục writable bởi untrusted user có thể làm hỏng trust boundary dù đường dẫn nằm dưới folder ứng dụng trông có vẻ hợp lý.

### 11.5. Không dùng đường dẫn hệ Linux khi debug Windows

`/usr/lib`, `LD_PRELOAD` và `readelf` không phải công cụ mặc định của Windows loader. Với DLL problems, phải xác định host OS, app architecture (x64/x86/ARM), runtime dependencies, loader API và log có quyền phù hợp.

## 12. Vì sao chỉ nhìn `PATH` không đủ chẩn đoán code loading?

Một tình huống:

```text
Process bắt đầu
   |
   +-- launcher chọn đúng absolute executable
   |
   +-- dynamic loader có thể tìm native libraries
   |
   +-- interpreter khởi tạo import/module search paths
   |
   +-- application import plugins hoặc nạp dynamic code
   |
   +-- application gọi subprocess qua PATH
```

Có tới **bốn lần chọn nguồn mã** sau khi command đã được gõ. Vì thế:

- `command -v python` đúng không chứng minh `import mymodule` đúng.
- `sys.executable` đúng không chứng minh shared library của extension module đúng.
- `which git` đúng không chứng minh Git helper/hook hay SSH command được chọn theo intent.
- `java -version` đúng không chứng minh `CLASSPATH` và application classes đúng.
- DLL load thành công không chứng minh library có integrity đúng.

Cần một chuỗi kiểm chứng: executable path → loader/library dependencies → runtime/module search → application config → child processes.

## 13. Python: `PYTHONPATH` quyết định nơi tìm module

Python có hệ thống import dựa trên danh sách đường dẫn như `sys.path`, package metadata và import hooks. `PYTHONPATH` có thể thêm các đường dẫn vào quá trình tìm module của interpreter, nhưng thứ tự chính xác còn phụ thuộc cách chạy Python, script directory/current directory, site packages và interpreter options.

### 13.1. Vì sao `PYTHONPATH` là một ranh giới bảo mật?

Khi một ứng dụng chạy `import package_name`, nó yêu cầu Python tìm mã tương ứng. Nếu search path chứa directory writable bởi người không tin cậy, application có thể import module khác với dự định. Điều này có thể xảy ra **ngay cả khi interpreter executable được chọn đúng**.

### 13.2. Không tự thêm workspace root vào Python import path của job đặc quyền

Cấu hình:

```text
PYTHONPATH=/workspace/unreviewed:/opt/company/app
```

có thể hợp lý trong sandbox phát triển, nhưng nguy hiểm nếu job production/CI chứa deploy credentials và workspace có code của pull request chưa được review. Không coi `.venv` là sandbox security; package/module Python vẫn chạy với quyền process.

### 13.3. Kiểm tra Python interpreter và import search path

Trong interpreter/venv **đã được xác minh nguồn**, ví dụ:

```sh
python3 -c 'import sys; print("executable:", sys.executable); print("prefix:", sys.prefix); print("path count:", len(sys.path))'
```

Lệnh chạy Python, không chỉ đọc text, nên chỉ làm khi executable và runtime search paths đã thuộc môi trường đáng tin. Tránh in toàn bộ `sys.path` lên log công khai nếu chứa internal directory names.

### 13.4. `PYTHONHOME` có vai trò khác `PYTHONPATH`

`PYTHONHOME` có thể thay các directory mà Python xem như installation prefix/exec_prefix; một giá trị sai có thể làm interpreter không tìm được standard library hoặc startup modules. Nó không chỉ “thêm một folder để import”, và không nên xuất ngẫu nhiên trong shell dùng nhiều Python versions.

### 13.5. `PYTHONSTARTUP` không phải startup hook cho mọi chương trình Python

`PYTHONSTARTUP` có thể chỉ định file được chạy khi vào **interactive Python** theo điều kiện được runtime hỗ trợ. Nó không mặc nhiên chạy trước mọi `python script.py` hoặc `python -m app`. Không dùng nó làm cơ chế cấu hình service an toàn hay dựa vào việc nó luôn thực thi.

### 13.6. `PYTHONINSPECT` và các biến runtime khác

Một số biến Python có thể thay chế độ interactive hoặc debugging; ví dụ `PYTHONINSPECT` có thể ảnh hưởng việc vào interactive mode. Các tên như `PYTHONWARNINGS`, `PYTHONIOENCODING` hoặc `PYTHONDONTWRITEBYTECODE` không trực tiếp chỉ định mã cần nạp, nhưng có thể tác động output, lỗi và tính ổn định của automation.

### 13.7. File `sitecustomize` và `.pth` là nguồn startup code khác

Trong những cấu hình Python thông dụng có module `site`, việc khởi tạo site packages có thể tìm `sitecustomize`/`usercustomize` và xử lý một số dòng trong `.pth` files, trong đó có cơ chế thực thi code theo Python semantics. Vì vậy ngay cả khi `PYTHONPATH` được lọc, **site packages bị cài từ nguồn không tin cậy** vẫn có thể đưa code vào lúc startup.

**Kết luận:** Python dependency isolation và import path control đều quan trọng; chúng không thay việc review package source/build hooks và kiểm soát quyền ghi thư mục packages.

## 14. Python: `-E`, `-I`, `-s`, `-S` và `-P` không đồng nghĩa

Python có các command-line flags giúp kiểm soát mức độ ảnh hưởng của môi trường và đường dẫn import. Chúng không phải một công tắc “an toàn tuyệt đối”.

| Option | Mục tiêu khái quát | Giới hạn cần hiểu |
| --- | --- | --- |
| `-E` | Bỏ qua các biến môi trường `PYTHON*` mà interpreter sử dụng | Không vô hiệu toàn bộ OS environment hoặc app config |
| `-I` | Isolated mode: áp một số hạn chế như `-E`, không thêm user site và unsafe path theo semantics Python | Không sandbox Python code hoặc loại mọi package site |
| `-s` | Không thêm user site-packages vào `sys.path` | Không đồng nghĩa bỏ qua mọi `PYTHONPATH` |
| `-S` | Không tự import module `site` theo startup mặc định | Có thể thay package availability; không xóa mọi import paths |
| `-P` | Không prepend một đường dẫn có thể không an toàn vào `sys.path` theo chế độ chạy | Không kiểm soát toàn bộ code loading |
| `-B` | Tránh ghi bytecode `.pyc` theo semantics Python | Không phải cơ chế kiểm soát code trust |

### 14.1. `-I` là defense-in-depth, không phải sandbox

Một lệnh minh họa trong môi trường Python đáng tin:

```sh
python3 -I -c 'import sys; print(sys.flags.isolated)'
```

Option này hướng tới việc giảm một số ảnh hưởng import environment/user site, nhưng process vẫn có thể đọc/ghi các file mà OS cho phép và chạy code của application. Không dùng `-I` thay service account isolation hoặc dependency review.

### 14.2. `-E` không xóa biến khỏi environment mà app đọc

Python `-E` có thể bỏ qua `PYTHON*` trong các quyết định khởi tạo mà Python định nghĩa. Tuy nhiên, một script vẫn có thể đọc `os.environ` theo quyền process, và những thư viện tự viết vẫn có thể dùng app-specific variables. “Bỏ qua khi bootstrap interpreter” khác “environment bị xóa khỏi toàn process”.

### 14.3. `-S` có thể làm ứng dụng hỏng import

Nếu ứng dụng phụ thuộc site packages và site initialization, `-S` có thể làm import thất bại. Không thêm nó một cách máy móc vào lệnh production chỉ vì có chữ “security” mà chưa đánh giá compatibility.

### 14.4. Option phụ thuộc Python version

`-P` và một số semantics của isolated mode thay đổi theo phiên bản. Đối với pipeline pinned Python 3.x, kiểm tra flags của đúng phiên bản được hỗ trợ; không sao chép options từ tutorial mới vào Python cũ rồi giả định tool sẽ hiểu.

### 14.5. Ưu tiên gọi interpreter được quản lý

```sh
# Mẫu chọn interpreter rõ, không tự chạy:
# /opt/app/.venv/bin/python -I -m app.worker
```

Path và flags chỉ là minh họa: Python venv có packages phù hợp? `-I` có còn cho phép app import từ vị trí đó không? Cần test thực, không chuyển mọi Python service sang `-I` mà bỏ qua điều kiện import của project.

## 15. Node.js: `NODE_OPTIONS` có thể thay startup behavior

`NODE_OPTIONS` được Node.js hỗ trợ để cung cấp một số CLI options từ environment. Runtime áp quy tắc allowlist/hạn chế các option được phép và thứ tự ưu tiên so với command line tùy loại option/phiên bản.

### 15.1. Vì sao đây là biến nhạy cảm?

Một số runtime options có thể ảnh hưởng việc nạp modules/hook/loader hoặc chế độ thực thi. Một job Node.js nhận `NODE_OPTIONS` từ untrusted CI input có thể chạy trong cấu hình khác bản đã test, ngay cả khi executable `node` là đúng phiên bản.

### 15.2. Không coi `NODE_OPTIONS` là nơi đặt tùy ý mọi flag

Không phải mọi Node CLI option được phép qua `NODE_OPTIONS`; Node có thể từ chối startup khi có option không hợp lệ hoặc bị cấm, và behavior thay theo version. Cần xem đúng Node runtime documentation/version, không chỉ lắp các chuỗi flag từ máy phát triển.

### 15.3. Kiểm tra có đặt biến hay không mà không in giá trị

Trong Bash:

```bash
if [ "${NODE_OPTIONS+x}" = x ]; then
  printf 'NODE_OPTIONS is set\n'
else
  printf 'NODE_OPTIONS is unset\n'
fi
```

Trong PowerShell:

```powershell
$present = Test-Path Env:NODE_OPTIONS
Write-Output "NODE_OPTIONS present: $present"
```

Đây là các phép thử existence, không yêu cầu tiết lộ nguyên nội dung biến trong CI log. Khi cần kiểm tra giá trị thật, thực hiện trong môi trường bảo mật với giới hạn truy cập.

### 15.4. `NODE_PATH` không giống `PATH`

`NODE_PATH` là một cơ chế legacy ảnh hưởng tìm module trong Node.js theo điều kiện hỗ trợ, khác hệ thống resolve hiện đại dựa trên package/module rules. Nó không làm shell tìm `node` binary. Tránh dựa vào `NODE_PATH` của workstation khi build chạy ở container sạch.

### 15.5. `npm` lifecycle scripts là một nguồn code execution khác

`npm install`, một số package managers và build tools có thể chạy lifecycle scripts theo metadata packages. Việc `NODE_OPTIONS` được làm sạch không biến install từ package chưa tin cậy thành an toàn. Không cho install hooks chạy với production tokens hoặc quyền admin khi không có yêu cầu đã review.

### 15.6. Có nhiều nguồn runtime behavior

Node có thể đọc package metadata, module specifiers, loader hooks, CLI flags và app config. `NODE_OPTIONS` chỉ là một **đầu vào**. Khi tìm nguồn code không mong muốn, kiểm tra project dependencies/build process và command line cùng environment.

## 16. Java/JVM: `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` và `CLASSPATH`

Java có nhiều con đường đưa arguments hoặc class search path tới runtime; một số cũng có thể được truyền qua environment.

### 16.1. `JAVA_TOOL_OPTIONS`

Ở một số JVM/JDKs, `JAVA_TOOL_OPTIONS` cho phép bổ sung options được xử lý khi tạo VM. Nó được dùng cho monitoring/diagnostics trong những cấu hình hợp lệ, nhưng có thể thay Java runtime behavior, bao gồm một số agent-related options nếu JVM cho phép.

### 16.2. `JDK_JAVA_OPTIONS`

Với JDKs hỗ trợ, `JDK_JAVA_OPTIONS` có thể cung cấp options cho Java launcher theo những quy tắc riêng và có restrictions đối với flags thay đổi main class/entry point. Nó **không đồng nhất hoàn toàn** với `JAVA_TOOL_OPTIONS`.

### 16.3. `CLASSPATH` và `-cp`

`CLASSPATH` là một nguồn có thể được Java launcher sử dụng để xác định nơi tìm classes/JARs theo launcher rules. `-classpath`/`-cp` trên command line có thể thay thế hoặc ưu tiên theo trường hợp, còn Java module path, class loaders tùy biến và application servers có cơ chế khác.

### 16.4. Classpath có thể chứa thư viện cùng tên nhưng khác nguồn

Nếu untrusted directory được thêm vào classpath, JVM/application có thể tìm class không đúng phiên bản hoặc không đúng publisher. Không coi một JAR có tên `api.jar` là đáng tin vì nằm trên `CLASSPATH`. Kiểm tra nguồn artifact, checksums/signatures theo policy, owner của directory và dependency resolution.

### 16.5. Không tự chuyển mọi JVM options vào environment

`JAVA_TOOL_OPTIONS` đôi khi được dùng khi không điều khiển được command launcher, nhưng trong automation quản trị nên ưu tiên command/config source được kiểm soát và document. Environment có thể bị truyền sang **mọi Java child process** phát sinh từ launcher, làm thay đổi behavior ngoài dự kiến.

### 16.6. Không mặc định một biến hoạt động trên mọi JVM

OpenJDK/HotSpot, vendor builds, các phiên bản và embedded JVMs có thể có option support khác nhau. Kiểm tra đúng runtime và documentation; không suy một biến từ JDK mới hoạt động trên JDK cũ.

## 17. .NET: startup hooks, dependency resolution và `DOTNET_*`

Trên các phiên bản .NET hỗ trợ, một số biến môi trường và runtime configuration files có thể ảnh hưởng startup, probing paths, host behavior hoặc dynamic assembly loading.

### 17.1. `DOTNET_STARTUP_HOOKS` là ví dụ cần kiểm soát

Ở .NET runtime versions hỗ trợ, `DOTNET_STARTUP_HOOKS` có thể chỉ định startup hook assemblies được host nạp để thực hiện mã khởi tạo trước entry point application theo những quy tắc tương ứng.

Đây không phải chỉ là biến logging. Nếu process có quyền đọc thư viện từ directory không tin cậy và runtime chấp nhận hook, environment có thể ảnh hưởng **mã thực thi sớm**.

### 17.2. Những biến `DOTNET_*` khác không có cùng chức năng

`DOTNET_ROOT` thường liên quan xác định nơi cài runtime theo host/architecture; những biến như `DOTNET_ADDITIONAL_DEPS`, `DOTNET_SHARED_STORE` hoặc `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT` có thể điều chỉnh host, dependencies hoặc globalization theo version. Không xếp mọi tên `DOTNET_*` thành “nguy hiểm ngang nhau”, cũng không allowlist toàn bộ prefix chỉ vì app dùng một biến hợp lệ.

### 17.3. .NET assembly loading còn phụ thuộc app files

`.deps.json`, runtime configuration, NuGet dependencies, plugin assemblies và AssemblyLoadContext có thể ảnh hưởng resolution. Xóa `DOTNET_STARTUP_HOOKS` không thay việc xác minh dependency packages và directory ownership.

### 17.4. Quyền process vẫn quyết định rủi ro

Một .NET process chạy bằng low-privilege service user với package paths do admin quản lý có risk profile khác một worker chạy với high privileges và nạp assemblies từ writable workspace. Runtime flags là defense-in-depth, không thay quản trị quyền OS.

## 18. Ruby, Perl và các runtimes khác: học nguyên tắc thay vì thuộc mọi tên

Một vài ví dụ để nhận diện **nhóm ảnh hưởng**, không phải danh mục đầy đủ:

| Runtime/hệ thống | Biến thường gặp | Mục đích có thể có |
| --- | --- | --- |
| Ruby | `RUBYOPT` | Tùy chọn bổ sung cho Ruby interpreter trong điều kiện hỗ trợ |
| Ruby | `RUBYLIB` | Bổ sung đường dẫn tìm Ruby libraries |
| Bundler | `BUNDLE_GEMFILE` | Chọn Gemfile dùng để resolve dependencies |
| Perl | `PERL5LIB` | Bổ sung module include directories |
| Perl | `PERL5OPT` | Một số interpreter options |
| Go | `GOTOOLCHAIN`, `GOPROXY` | Chọn toolchain/module source behavior trong Go tooling |
| PHP | `PHPRC` | Đường dẫn/nguồn cấu hình PHP theo SAPI/platform |
| Git | `GIT_SSH_COMMAND` | Chọn command SSH khi Git vận hành phù hợp |
| Shell | `BASH_ENV` | Startup file cho non-interactive Bash theo rules |
| PowerShell | `PSModulePath` | Module discovery paths |

### 18.1. “Ảnh hưởng” không đồng nghĩa “luôn cho phép chạy hook”

Mỗi biến có parser, policy, version support và điều kiện kích hoạt riêng. `GOPROXY` chỉ định nguồn tìm modules khi Go tooling sử dụng; nó không tự tương đương với `LD_PRELOAD`. Security review phải dựa vào **consumer của từng biến**, không đánh đồng mọi tên trong bảng.

### 18.2. Các toolchain managers cũng thay search paths

Python venv, Node version managers, Java tooling, Ruby bundler hoặc build systems có thể thay `PATH` và module search paths. Một environment đã activate không tạo security boundary nếu untrusted package có thể chạy mã với quyền user.

### 18.3. Dependency provenance là một lớp riêng

Ngay cả khi mọi biến runtime đều do admin kiểm soát, package download/install từ registry không tin cậy hoặc bị thay artifact vẫn có thể gây rủi ro. Kiểm soát biến phải đi kèm lockfile/checksum/signature/registry policy và sandbox thích hợp.

## 19. Bash `BASH_ENV`: code có thể chạy trước script không tương tác

Bash hỗ trợ biến `BASH_ENV` để xác định một file được đọc trong một số chế độ **non-interactive Bash startup**. Khi được áp dụng, shell có thể thực thi nội dung file theo grammar Bash trước khi chạy script/chương trình được yêu cầu.

### 19.1. Vì sao `BASH_ENV` thuộc nhóm cần bảo vệ?

Một job CI nghĩ nó chỉ chạy `bash build.sh`, nhưng nếu `BASH_ENV` được cấu hình trỏ tới một startup file mà untrusted user có thể sửa, shell có thể chạy các commands **trước nội dung build.sh**. Rủi ro không phụ thuộc việc `build.sh` tự có một dòng `source` hay không.

### 19.2. `BASH_ENV` khác `.bashrc`

`~/.bashrc` thường được nạp cho interactive Bash non-login theo conventions. `BASH_ENV` có vai trò riêng trong non-interactive Bash. Đừng suy rằng dùng `bash --noprofile --norc` luôn vô hiệu mọi cơ chế startup environmental; flags đó xử lý profile/rc theo các chế độ riêng và cần kiểm tra `BASH_ENV` theo Bash version.

### 19.3. `ENV` của POSIX sh có điều kiện khác

POSIX `ENV` thường liên quan **interactive shell** theo rules của shell tương ứng, không phải “mọi shell non-interactive đều tự source `ENV`”. Bash, dash, ksh, zsh hoặc vendor sh có những khác biệt. Không viết một biện pháp portable đơn lẻ `unset BASH_ENV ENV` rồi tuyên bố đã loại mọi startup hook.

### 19.4. Startup file có thể thay cả môi trường và luồng I/O

Script trong startup có thể set PATH, aliases/functions, shell options, traps, redirection và cwd. Một banner in stdout từ startup file có thể phá output JSON của automation ngay cả khi không thay mã được nạp.

### 19.5. Khi thiết kế script được gọi từ untrusted environment

Chọn interpreter bằng absolute path khi phù hợp, cung cấp **explicit environment allowlist** từ launcher được tin cậy, đặt file startup ở directory bảo vệ, không kế thừa `BASH_ENV` tùy ý và kiểm tra trên **đúng process thực**. Không “sửa” bằng cách source một file khác chưa review.

## 20. `CDPATH`, `IFS` và các biến shell khác ảnh hưởng hành vi

Một biến không trực tiếp chỉ định thư viện cũng có thể đổi cách script hoạt động:

| Tên | Shell/ngữ cảnh | Ảnh hưởng khái quát |
| --- | --- | --- |
| `CDPATH` | POSIX-like shells | Tìm directory cho `cd` tương đối |
| `IFS` | POSIX-like shells | Word splitting trong các ngữ cảnh shell |
| `BASH_ENV` | Bash non-interactive theo điều kiện | Startup code |
| `ENV` | Một số POSIX shell interactive modes | Startup config |
| `GLOBIGNORE` | Bash | Globbing behavior |
| `SHELLOPTS` / `BASHOPTS` | Bash | Một số shell options có thể liên quan inherited state |
| `HISTFILE` | Interactive shells thường gặp | History storage path |
| `PAGER` / `EDITOR` | Các chương trình gọi pager/editor | Chọn executable hỗ trợ workflow |

### 20.1. `CDPATH` làm `cd` khác dự định

Một script dùng `cd reports` có thể được shell hỗ trợ `CDPATH` giải quyết tới directory khác với cwd/repo, tùy value. Trong automation nhạy cảm, dùng absolute directory hoặc `cd ./reports` khi đúng contract, và kiểm tra status.

### 20.2. `IFS` ảnh hưởng parsing của shell

Một script viết:

```sh
# Anti-pattern minh họa:
# for item in $INPUT; do ...
```

phụ thuộc word splitting và `IFS`. Với dữ liệu có spaces/newlines, nên giữ argument boundaries bằng quotes và dùng định dạng records/arrays thích hợp. Không trông chờ việc cố định `IFS` một lần sẽ làm mọi input untrusted an toàn.

### 20.3. `PAGER`/`EDITOR` cũng có thể dẫn tới command execution

Một program như Git hoặc công cụ quản trị có thể khởi chạy pager/editor dựa trên environment/configuration theo rules riêng. Nếu job có quyền cao và cho client tùy ý chọn executable qua những biến này, rủi ro có thể là **chạy một chương trình ngoài dự kiến**, không chỉ hiển thị text khác.

### 20.4. History, prompt và shell options không phải toàn bộ bảo mật

Bỏ history hoặc chạy shell không tương tác không loại bỏ PATH injection, loader options hoặc module imports. Cần bảo vệ ở đúng điểm tiêu thụ biến.

## 21. PowerShell `PSModulePath` và cơ chế module discovery

PowerShell có hệ thống module và module auto-loading theo các rules/version. Biến môi trường `PSModulePath` có thể liệt kê directory dùng để tìm modules.

### 21.1. Vì sao `PSModulePath` quan trọng?

Một script PowerShell gọi command từ module bằng tên có thể khiến PowerShell tìm/nạp module tương ứng. Nếu một đường dẫn được ưu tiên trong `PSModulePath` writable bởi untrusted user, job có thể tìm module không đúng nguồn.

### 21.2. Quan sát command resolution trước khi suy module

```powershell
Get-Command Get-ChildItem -All
Get-Command Import-Module -All
```

`Get-Command` giúp phân biệt function/cmdlet/executable/alias; module load còn phụ thuộc autoload policy và session state. Dùng module identity/version/publisher mà deployment đã xác minh, không chỉ tên command xuất hiện trong output.

### 21.3. `PSModulePath` không giống `PATH`

`PATH` dùng trong nhiều cơ chế chọn external executable; `PSModulePath` tập trung module discovery. Một module có thể chứa script code/compiled cmdlets; vì vậy việc cho phép untrusted directory trong module path có thể là code-loading risk dù PATH được cố định.

### 21.4. Kiểm tra presence mà không tiết lộ toàn đường dẫn nội bộ

```powershell
$present = Test-Path Env:PSModulePath
Write-Output "PSModulePath present: $present"
```

Nếu cần đọc path entries để chẩn đoán, thực hiện trong phiên được phép và mask những directory nhạy cảm. Không post nguyên environment của service với credential.

### 21.5. Profile scripts và module imports là hai nguồn khác nhau

PowerShell profiles có thể thực thi code khi shell khởi tạo theo cấu hình. `-NoProfile` giảm một nhóm ảnh hưởng profile, nhưng không xóa module paths hoặc bảo vệ khỏi code được script gọi. Không dùng `-NoProfile` thay permissions và module integrity.

### 21.6. Execution Policy không phải sandbox

PowerShell Execution Policy là một cơ chế hướng tới giảm việc vô tình chạy scripts trong các ngữ cảnh nhất định, **không phải boundary chống attacker đã có quyền chạy code**. Không coi một task đã cấu hình Execution Policy là đủ để cho phép untrusted `PSModulePath`.

## 22. Git: biến môi trường có thể chọn helper, config và hooks

Git không phải language runtime thuần túy, nhưng là công cụ được gọi thường xuyên bởi CI/deployment. Một số biến môi trường có thể ảnh hưởng **chương trình phụ, đường dẫn cấu hình và nơi Git lấy behavior**.

### 22.1. Những tên nên nhận diện

| Nhóm | Tên minh họa | Điều có thể ảnh hưởng |
| --- | --- | --- |
| Chọn SSH program | `GIT_SSH_COMMAND`, `GIT_SSH` | Command hoặc executable dùng để SSH theo Git rules |
| Credentials prompts | `GIT_ASKPASS`, `SSH_ASKPASS` | Helper dùng để hỏi credential |
| Config source | `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` | Đường dẫn file config |
| Config injection | `GIT_CONFIG_COUNT` và cặp `GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` | Config entries được cung cấp qua environment theo Git semantics |
| Templates | `GIT_TEMPLATE_DIR` | Template directory dùng khi tạo repo trong những workflow thích hợp |
| Repository context | `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE` | Git repository/index được thao tác |
| Tracing/output | `GIT_TRACE` và biến liên quan | Thông tin debug, có thể nhạy cảm |

### 22.2. Không xem việc `git` binary đúng là đã đủ

Ngay cả khi `/usr/bin/git` là binary được tin cậy, `GIT_SSH_COMMAND` hoặc configuration có thể khiến Git khởi chạy helper khác khi thực hiện network operation. Hooks cũng có thể chạy theo repo/config/lifecycle, nên cần review source và quyền của repository.

### 22.3. Git configuration có nhiều cấp và nguồn

System/global/local/worktree config, command-line `-c` và environment-based config injection có precedence theo Git rules. Đừng chỉ kiểm tra một file `.gitconfig` rồi kết luận Git behavior hoàn toàn xác định. Trong CI, nên đặt/khóa những nguồn config được phép rõ ràng và ghi contract.

### 22.4. Không dump tất cả Git variables

Các biến Git có thể chứa command lines, internal paths, proxy settings hoặc thông tin nhạy cảm khi debug. Hãy chỉ đọc những tên liên quan và kiểm tra **khả năng command execution của helper** dưới quyền job.

### 22.5. Git hooks và repository từ PR chưa review

Một repository có thể chứa automation/build scripts hoặc hooks được thiết lập qua công cụ khác. Đừng chạy Git operations có khả năng thực thi helpers/hooks với deploy token trong workspace chưa review. Environment allowlist là một lớp kiểm soát, không thay trust policy của repository.

## 23. Biến debug, config và proxy: rủi ro gián tiếp

Không phải mọi biến nhạy cảm trực tiếp chỉ định mã được load. Một số ảnh hưởng đến endpoint, config file, credential hoặc mức độ ghi log:

- `HOME`, `XDG_CONFIG_HOME`, `APPDATA`: thay nguồn config/user storage mà tool tìm.
- `TMPDIR`, `TMP`, `TEMP`: thay nơi tạo temporary files.
- `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`: thay network path của những ứng dụng hỗ trợ.
- `SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`: có thể thay nguồn trust certificates theo library/runtime.
- `GIT_TRACE`, `LD_DEBUG` và các debug flags: có thể tạo log chứa đường dẫn hoặc dữ liệu nhạy cảm.
- `LANG`, `LC_ALL`, `TZ`: đổi locale/time formatting của logs/data processing.

### 23.1. Tấn công không nhất thiết phải đổi executable

Nếu một job chấp nhận biến chọn config file và config chứa đường dẫn plugin hoặc credential source, môi trường vẫn có thể ảnh hưởng hành vi code loading **gián tiếp**. Cần đánh giá từng chuỗi tiêu thụ.

### 23.2. Proxy và certificate variables cần policy riêng

Một ứng dụng chấp nhận proxy hoặc CA bundle từ untrusted source có thể gửi traffic qua endpoint không dự định hoặc tin một certificate authority không hợp lệ theo policy. Không allowlist rộng các biến network chỉ vì chúng không có chữ `PRELOAD`.

### 23.3. Temp directory và symlink/file races

Khi `TMPDIR` trỏ vào directory dùng chung không được kiểm soát, một script tạo file tạm bằng tên dự đoán được có thể gặp collision/race hoặc bị dẫn sang nơi khác. Dùng API tạo file tạm nguyên tử với permissions hạn chế, không chỉ `printf` một path dưới `/tmp`.

### 23.4. Biến debug có thể lộ secret dù không đổi code

`set -x`/PowerShell verbose logs/loader traces đôi khi in arguments, paths và environment-adjacent data. Bảo mật bao gồm giảm **data exfiltration qua logs**, không chỉ ngăn nạp thư viện lạ.

## 24. Lập danh mục biến theo tác động thay vì chặn mọi prefix

| Lớp tác động | Ví dụ tên | Mức độ ưu tiên kiểm soát |
| --- | --- | --- |
| Chọn executable | `PATH`, `PATHEXT` | Rất cao với job đặc quyền |
| Chọn native library | `LD_LIBRARY_PATH`, `DYLD_*`, DLL path settings | Rất cao khi runtime có dùng |
| Preload/startup code | `LD_PRELOAD`, `BASH_ENV`, `DOTNET_STARTUP_HOOKS` | Rất cao khi applicable |
| Import/module search | `PYTHONPATH`, `PSModulePath`, `RUBYLIB`, `CLASSPATH` | Cao; xét quyền ghi paths |
| Runtime options | `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `RUBYOPT` | Cao nếu ảnh hưởng startup/code |
| Helper selection | `GIT_SSH_COMMAND`, `GIT_ASKPASS`, `PAGER`, `EDITOR` | Cao trong automation |
| Config source/network | `HOME`, `APPDATA`, proxies, CA path | Cao tùy app/secret/threat model |
| Output/locale | `LANG`, `TZ`, `PYTHONIOENCODING` | Kiểm tra correctness/logging |
| App-defined switches | `APP_MODE`, `APP_CONFIG` | Cần validation của app |

Bảng này là **khung phân tích**, không phải rule engine. Không có prefix nào luôn được hỗ trợ ở mọi OS/runtime. Một chính sách “xóa mọi `LD_*`” có thể không đủ, trong khi một chính sách “xóa tất cả `PYTHON*`” có thể làm ứng dụng hỏng hợp lệ.

**Chiến lược ưu tiên:** Xác định process và dữ liệu cần thiết → allowlist names/values → pin code paths → kiểm tra quyền ghi → test trên runtime thật.

## 25. `sudo`, `su` và ranh giới đặc quyền

Trên các hệ Unix-like, việc đổi user/privilege qua `sudo` hoặc `su` thường tạo môi trường process mới theo chính sách của công cụ, PAM và hệ điều hành.

### 25.1. `sudo env_reset` là một cơ chế quan trọng

Nhiều cấu hình `sudoers` dùng `env_reset` hoặc các danh sách `env_keep`/`env_delete`/`env_check` để kiểm soát biến truyền sang command được nâng quyền. Các thiết lập như `secure_path` có thể áp PATH khác PATH của shell trước đó.

Điều này **giảm nguy cơ** một số biến loader/runtime bị đưa qua privilege boundary, nhưng không nên suy mọi distro/config có cùng policy.

### 25.2. `sudo -E` không phải cách mặc định để “giữ mọi thứ”

`sudo -E` yêu cầu giữ environment của user khi policy cho phép. Với job có quyền cao, giữ `PYTHONPATH`, `PATH`, `BASH_ENV` hoặc loader variables từ môi trường chưa kiểm soát có thể tăng bề mặt tấn công.

Nếu một command chỉ cần vài biến cấu hình không nhạy cảm, hãy xây một môi trường **tường minh tại process đích** theo policy thay vì cố truyền toàn bộ environment. Không dùng `-E` để lách policy của tổ chức.

### 25.3. Không suy rằng `sudo` đã xóa hết mọi đường nạp mã

Ngay cả khi `sudo` lọc `LD_PRELOAD`, executable có thể tự đọc config/plugin paths, user có thể chọn script qua arguments hoặc package manager đã được cấu hình. Environment filtering là một lớp phòng vệ, không thay code trust và filesystem permissions.

### 25.4. Xác minh identity và PATH đúng điểm

```sh
# Chỉ đọc environment của process hiện tại:
id -u
command -v python3
```

Hai lệnh trên không nói chắc process sau `sudo` dùng PATH nào. Chỉ dùng những phép kiểm tra với `sudo` được ủy quyền và tránh chạy untrusted executables dưới quyền cao chỉ để quan sát.

### 25.5. Vì sao “chạy root thì hết lỗi” thường là chẩn đoán sai?

Nếu app không đọc được package hoặc config, nâng quyền có thể che lỗi ACL/path nhưng đồng thời cấp quyền cho code chưa tin cậy. Hãy xác định thiếu quyền nào và cấp đúng access cho service account, không biến mọi job Python/Node thành root process.

## 26. SSH: `SendEnv`, `AcceptEnv` và biên giới client/server

SSH có cơ chế gửi một số environment values từ client vào remote session trong triển khai hỗ trợ, nhưng **không tự copy toàn bộ environment**.

### 26.1. Chính sách hai phía

Với OpenSSH:

- Client `SendEnv`: đề nghị gửi tên biến lấy từ environment của client.
- Client `SetEnv`: đề nghị gửi giá trị được khai báo trực tiếp.
- Server `AcceptEnv`: whitelist các tên được phép nhận theo policy.
- Session shell/PAM/wrappers: có thể tiếp tục sửa giá trị trước khi app chạy.

```text
local shell/CI -> ssh client SendEnv/SetEnv -> sshd AcceptEnv
                                            |
                                            v
                                       remote shell
                                            |
                                        sudo/service
                                            |
                                            v
                                       application
```

### 26.2. Vì sao `AcceptEnv *` là rủi ro?

Server có thể nhận quá nhiều tên ảnh hưởng loader/runtime/helper lookup như `PYTHONPATH` hoặc những tên startup được consumer hỗ trợ. Điều đó đặc biệt đáng xét với forced-command/restricted workflows và accounts có quyền nhạy cảm.

Không mở `AcceptEnv *` để “sửa PATH”; dùng whitelist theo nhu cầu và config toolchain trên host đích.

### 26.3. `TERM` khi yêu cầu PTY có đường riêng

Ở OpenSSH, `TERM` thường được xử lý gắn với pseudo-terminal request, khác nhiều biến arbitrary được chuyển bằng env requests. Thấy `TERM` ở remote không chứng minh server chấp nhận `LD_*` hay `PYTHONPATH`.

### 26.4. Remote shell có thể tự thiết lập biến

`ssh host 'APP_MODE=readonly command'` (nếu remote POSIX shell) là **remote command assignment**, không phải `SendEnv`. Người dùng có thể có quyền đặt environment cho own shell dù server không `AcceptEnv APP_MODE`; cơ chế AcceptEnv không phải toàn bộ authorization của remote account.

### 26.5. Đừng gửi secret bằng command-line `SetEnv`

SSH transport mã hóa nhưng command line/config/log/process inspection có thể lộ giá trị ở các điểm khác. Secret nên được cấp qua cơ chế đã được phê duyệt trên phía runtime đích, không dùng biến export rộng chỉ để tiện kết nối.

## 27. systemd: tạo môi trường riêng cho service

Systemd thường tạo process service theo **unit configuration và manager environment**, không tự nạp toàn bộ profile Bash của người đã gõ `systemctl`.

### 27.1. Mẫu unit tối thiểu chỉ để học cấu trúc

```ini
# Ví dụ minh họa; không áp dụng lên system production:
[Service]
Type=oneshot
User=appworker
Group=appworker
WorkingDirectory=/opt/example-app
Environment="APP_MODE=readonly"
Environment="PATH=/opt/example-app/.venv/bin:/usr/local/bin:/usr/bin"
UMask=0077
ExecStart=/opt/example-app/.venv/bin/python -I -m app.worker
StandardOutput=journal
StandardError=journal
```

Các path/account trong ví dụ **không mặc định tồn tại**. `-I` có thể ảnh hưởng khả năng import package của ứng dụng; phải test theo runtime. Không tự thêm `-I` vào production nếu application không tương thích.

### 27.2. `Environment=` và `EnvironmentFile=` không phải Bash script

`EnvironmentFile` có cú pháp parsing riêng, không tương đương `source` một file shell. Những giá trị dạng `$HOME/bin` có thể không được expand giống Bash trong config. Không copy nguyên `.bashrc` vào unit rồi kỳ vọng đúng semantics.

### 27.3. Giữ thư mục package và code chỉ writable bởi nguồn được phép

Chạy bằng `appworker` không đủ nếu `/opt/example-app` writable bởi group không đáng tin hoặc CI workspace nhận code PR chưa review. Kiểm tra ownership/ACL, deployment artifact integrity và quyền ghi của user service.

### 27.4. Dùng hạn chế filesystem và identity theo nhu cầu

Các options như `NoNewPrivileges`, `ProtectSystem`, `ReadWritePaths`, `PrivateTmp`, `StateDirectory`/`RuntimeDirectory` có thể hữu ích cho sandboxing service tùy systemd version. Chúng có thể ảnh hưởng path discovery, quyền ghi và temp files; cần kiểm thử trong unit thật, không chỉ test bằng terminal.

### 27.5. Đổi environment trong shell SSH không đổi service đã chạy

`ssh host 'APP_MODE=x systemctl start app.service'` không bảo đảm service nhận `APP_MODE=x`. Service được manager tạo environment theo unit/manager rules. Để thay app settings, dùng cơ chế deployment/service config được ủy quyền, không dựa vào shell tạm.

### 27.6. Quản trị configuration có thể cần restart/reload được phê duyệt

Cập nhật unit file không tự biến process hiện có nhận environment mới. Việc reload manager hoặc restart service có thể gây downtime và cần quy trình thay đổi; bài này không yêu cầu thực thi hành động đó.

## 28. Cron và scheduler: không tự nạp shell profile

Cron, Windows Task Scheduler, CI runner và service managers thường cho process một environment riêng; shell profile tương tác không phải contract.

### 28.1. Cron PATH có thể rất ngắn

Một Python script chạy tay bằng venv nhưng cron chọn interpreter hệ thống có thể cho import result khác. Ưu tiên **interpreter path tường minh** hoặc toolchain setup được kiểm soát ngay trong job.

### 28.2. Cron `SHELL` khác shebang của script

Cron có thể dùng một shell để phân tích command field, trong khi script trực tiếp có shebang Bash/Python riêng. Nếu người viết gọi `sh script.sh`, shebang Bash có thể bị bỏ qua. Startup variables như `BASH_ENV` chỉ có ý nghĩa nếu Bash thực sự được khởi chạy ở mode phù hợp.

### 28.3. `HOME`/cwd/locale của cron có thể khác developer

Một app có thể đọc config hoặc modules từ HOME/cwd theo implicit defaults, làm script chạy bằng cùng source nhưng khác behavior. Đừng chữa bằng export toàn `HOME` của desktop sang job; xác định config path chính xác và quyền của service account.

### 28.4. Windows Task Scheduler: PATH và PowerShell khác shell local

Scheduled task có thể chạy `powershell.exe` (Windows PowerShell) hoặc `pwsh.exe` (PowerShell 7+) trong non-interactive session. `PSModulePath`, profile loading, user environment và NTFS ACL có thể khác tab Terminal của developer. Dùng đúng executable, `-NoProfile` khi phù hợp, module paths được quản lý và tham số/working directory rõ ràng.

### 28.5. “Không thấy output” không đồng nghĩa không chạy

Cron có thể gửi output tới mail, systemd tới journal, Task Scheduler tới logs/exit status theo action; stdout/stderr có thể bị redirect hoặc discarded. Đừng bật `set -x` trên process có secret chỉ để xem nó chạy hay chưa.

## 29. CI/CD: code từ pull request và credential là ranh giới quan trọng

Một pipeline có thể vừa checkout code chưa review vừa nhận token có quyền publish/deploy. Nếu environment cho phép code chưa review đặt `PATH`, interpreter search path hoặc startup hooks, một job có thể thực thi mã không thuộc artifact đã được phê duyệt.

### 29.1. Xác định provenance của từng environment value

| Nguồn | Độ tin cậy cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Runner image/managed tooling | Image source, digest, admin control | PATH, runtime executable |
| Repository được review | Commit/branch protection | Build script, dependencies |
| Pull request chưa review | Untrusted input/code | Config file, scripts, package files |
| CI variables/project settings | Permissions/change audit | APP_MODE, registry endpoints |
| Secret manager | Scope, rotation, access | Tokens, short-lived credentials |
| Third-party action/extension | Publisher, version pinning | Setup action/tool wrapper |

### 29.2. Không trộn build code chưa tin cậy và quyền publish cao

Một workflow có thể tách *untrusted test/build* trong runner không có secret khỏi *trusted publish/deploy* sau review/approval với artifact đã xác minh. Cách tách này có thể hiệu quả hơn việc chỉ cố xóa một số environment variables.

### 29.3. `pip install`, `npm install` và build hooks là code execution

Với một số package formats/build systems, install có thể chạy lifecycle/build hooks hoặc import code. Environment clean không tự làm package chưa tin cậy an toàn. Dùng network/secret restrictions, artifact integrity và isolation policy của CI.

### 29.4. Không dùng `env` dump như phương pháp debug mặc định

Rất nhiều CI systems che một số secret theo pattern, nhưng masking không bao phủ mọi biến thể encoding/transformations. Log raw environment vẫn có thể lộ token. Dùng các chẩn đoán **Boolean presence**, đường dẫn đã redact hoặc test sentinel không bí mật.

### 29.5. Pin image và toolchain để giảm drift

Một image tag như `latest` có thể trỏ đến môi trường thay đổi; pin image digest, runtime version và dependency locks khi cần reproducibility. Tuy nhiên, security updates vẫn cần quy trình nâng cấp có kiểm thử; “pin mãi mãi” không thay vulnerability management.

## 30. Container và orchestrator: environment chỉ là một lớp

Một container có environment do image, runtime, Compose/Kubernetes definitions và entrypoint tạo, không tự nhận mọi biến của host shell.

### 30.1. `ENV` trong image khác secret manager

Dockerfile `ENV` có thể đặt defaults được image consumers nhìn thấy. Đừng embed password/token vào image metadata hoặc build args rồi hy vọng layers bảo vệ chúng. Secret nên được cấp qua cơ chế runtime phù hợp và chính sách truy cập rõ.

### 30.2. Kubernetes env từ ConfigMap/Secret không biến giá trị thành an toàn tự động

Kubernetes `Secret` là một resource có cơ chế quản trị truy cập riêng; khi được đưa vào environment của container, giá trị trở thành process environment và có thể bị các chương trình trong container đọc hoặc log. RBAC/encryption-at-rest/secret mounting/runtime policies vẫn cần được thiết kế theo threat model.

### 30.3. Root trong container không tương đương sandbox bảo đảm

Container namespaces/cgroups và security profiles cung cấp isolation ở mức nhất định, nhưng không làm untrusted code được phép đọc mọi mount/secret mà không có hậu quả. Chạy low-privilege user, hạn chế writable mounts và cấp capabilities/network permissions tối thiểu.

### 30.4. Entry point có thể làm environment khác image config

Image `ENV PATH=...` và entrypoint script có thể sửa PATH, runtime flags hoặc cwd trước app. Khi điều tra loader behavior, đo trong **application process**, không chỉ đọc Dockerfile.

### 30.5. Host filesystem mounts có thể che thư viện đã đóng gói

Bind mount một workspace lên directory chứa package hoặc executable trong image có thể thay files mà container nhìn thấy, dù image digest không đổi. Kiểm soát mounts và quyền ghi; pin image một mình không đủ bảo đảm library/module provenance.

## 31. Mẫu “môi trường tối thiểu” cho một process

Chiến lược hiệu quả là **chủ động cung cấp những biến cần thiết**, thay vì kế thừa mọi biến rồi cố nhớ tên cần xóa.

### 31.1. Bash/POSIX-like: giới hạn environment trong một lời gọi

Trên nhiều Unix-like systems, utility `env` hỗ trợ `-i` để bắt đầu với environment rỗng. Cú pháp và availability cần kiểm tra đúng implementation (đây không phải option POSIX bắt buộc trong mọi môi trường):

```sh
# Ví dụ chỉ gọi utility đọc-only của hệ đáng tin:
# /usr/bin/env -i PATH=/usr/bin:/bin LANG=C /usr/bin/id
```

Ý nghĩa: `env` tạo environment tường minh cho child command. Đây **không phải sandbox**: executable vẫn có quyền của user, có thể mở files hoặc network, và platform có thể bổ sung vài thông tin runtime theo cơ chế riêng.

### 31.2. `env -i` có thể làm application thất bại

Nếu process yêu cầu `HOME`, `TMPDIR`, `USER`, `SYSTEMROOT`, library/runtime env hoặc credential delivery hợp lệ, bỏ hết có thể phá hành vi. Vì thế quy trình tốt là **document allowlist**, test đầy đủ, và cấp các giá trị bắt buộc theo hệ đích — không áp `env -i` cho mọi production service theo phản xạ.

### 31.3. Cấp đúng executable và không phụ thuộc PATH

```sh
# Mẫu giả định, chưa phải command triển khai:
# /usr/bin/env -i \
#   PATH=/usr/bin:/bin \
#   HOME=/var/lib/example-worker \
#   LANG=C \
#   APP_MODE=readonly \
#   /opt/example-app/.venv/bin/python -m app.worker
```

Với một Python application thực, cần xem `PYTHONPATH` có thực sự cần không, cấu hình venv có đúng không, app có dùng HOME/cache không, và đường dẫn source/config có permissions hợp lý. Biến `APP_MODE` phải được app validate theo danh sách giá trị được phép.

### 31.4. Bash function hỗ trợ kiểm tra presence

```bash
is_env_set() {
  local key=$1
  case "$key" in
    PATH|PYTHONPATH|PYTHONHOME|BASH_ENV|LD_PRELOAD|LD_LIBRARY_PATH|NODE_OPTIONS)
      if [[ -v "$key" ]]; then
        printf '%s: present\n' "$key"
      else
        printf '%s: absent\n' "$key"
      fi
      ;;
    *)
      printf 'name not allowed for this diagnostic\n' >&2
      return 2
      ;;
  esac
}

is_env_set LD_PRELOAD
is_env_set PYTHONPATH
```

**Giới hạn:** `[[ -v ... ]]` là feature Bash; trong Bash versions cũ semantics tên biến cần kiểm chứng và phải tránh input tạo variable-reference injection. Ví dụ cố định whitelist, không nhận arbitrary user input; nó chỉ kiểm tra **shell variable presence**, không chứng minh ELF loader/Python sẽ sử dụng biến hay provenance của giá trị.

### 31.5. Không biến environment validation thành parser thực thi code

Các anti-pattern như `eval "echo \$$name"` hoặc ghép biến với `sh -c` để đọc dynamic environment names biến dữ liệu thành code. Trong ứng dụng có logic phức tạp, dùng API map/dictionary của runtime và validate **tên biến** theo allowlist.

## 32. PowerShell: tạo process với environment có kiểm soát

PowerShell có thể truy cập environment qua `Env:` provider và API của .NET/OS, nhưng **child process environment** cần được điều khiển bằng cơ chế phù hợp với phiên bản.

### 32.1. Kiểm tra tên cụ thể, không dump toàn bộ

```powershell
$names = @('PATH', 'PSModulePath', 'PYTHONPATH', 'NODE_OPTIONS', 'DOTNET_STARTUP_HOOKS')
foreach ($name in $names) {
    $present = Test-Path -LiteralPath ("Env:" + $name)
    Write-Output ("{0}: {1}" -f $name, $(if ($present) { 'present' } else { 'absent' }))
}
```

Trong PowerShell trên các versions/provider semantics, cần kiểm tra `Test-Path -LiteralPath` với `Env:` theo target. Kịch bản này không in giá trị; nếu giá trị path phải được kiểm tra, mask thông tin nhạy cảm và giới hạn quyền xem.

### 32.2. `$env:NAME = ...` sửa environment của phiên hiện tại

```powershell
$env:APP_MODE = 'readonly'
Write-Output 'configured APP_MODE in this PowerShell process'
```

Child process mới có thể kế thừa biến, nhưng service/CI agent **đã chạy** không tự cập nhật. Việc gán `$env:NAME` trong một PowerShell tab không thay User/Machine environment lưu lâu dài.

### 32.3. ProcessStartInfo để xây explicit environment

Trên .NET và PowerShell versions phù hợp, có thể dùng `System.Diagnostics.ProcessStartInfo` cùng `UseShellExecute = $false` và environment dictionary để kiểm soát child; song argument passing/quoting và environment requirements khác Windows/POSIX. Một wrapper production phải được test về **argument boundaries, working directory, stdin/out/err, timeouts và mã thoát**.

Không cung cấp một ví dụ “clear tất cả environment rồi chạy chương trình bất kỳ” như hướng dẫn universal: Windows programs có thể cần biến hệ thống cụ thể (chẳng hạn đường dẫn runtime/system directories); xóa bừa có thể gây lỗi khó chẩn đoán.

### 32.4. `Start-Process -Environment` có giới hạn phiên bản

Những phiên PowerShell mới hơn có thêm khả năng cấp environment qua `Start-Process`, nhưng Windows PowerShell 5.1 không hỗ trợ cùng bộ parameters. Khi viết reusable scripts, chọn API tương thích hoặc pin PowerShell edition/version; không copy parameter từ PowerShell 7.x vào 5.1.

### 32.5. PSModulePath phải có ownership rõ

Nếu một module directory là per-user writable nhưng task chạy elevated, module loading có thể vượt trust boundary. Chọn modules từ trusted locations, verify publisher/version theo policy và hạn chế workspace/third-party directories trong module discovery paths.

## 33. Quan sát loader/runtime theo hướng không phá hoại

Một quy trình chẩn đoán nên bắt đầu với **dấu hiệu không nhạy cảm**, không chạy thử thư viện lạ hoặc sửa path của production.

### 33.1. Tầng A — Đang chạy process nào?

- OS, architecture, container/VM namespace.
- Shell hoặc launcher nào tạo process?
- UID/GID/Windows access token và privilege level?
- Executable có absolute path/phiên bản nào?
- Working directory và filesystem permissions ở code/package paths?

### 33.2. Tầng B — Những nhóm biến nhạy cảm có tồn tại không?

Trong Bash, chỉ kiểm tra một danh sách tên đã review:

```bash
for name in LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH PYTHONHOME BASH_ENV NODE_OPTIONS JAVA_TOOL_OPTIONS; do
  case "$name" in
    LD_PRELOAD|LD_LIBRARY_PATH|PYTHONPATH|PYTHONHOME|BASH_ENV|NODE_OPTIONS|JAVA_TOOL_OPTIONS)
      if declare -p "$name" >/dev/null 2>&1; then
        printf '%s: set in current shell\n' "$name"
      else
        printf '%s: not set in current shell\n' "$name"
      fi
      ;;
  esac
done
```

Đây là phép xem **shell variables**, có thể bao gồm biến chưa export, nên không suy đồng nghĩa child environment. Nó không in giá trị nhưng cũng không chứng minh biến nào được runtime tiêu thụ. Trong job thực, có thể dùng một diagnostic child được tin cậy kiểm tra presence sau khi launcher lọc environment, không chạy code chưa review.

### 33.3. Tầng C — Loader/module search lấy mã từ đâu?

- Linux: ELF metadata và loader behavior theo system toolchain.
- macOS: dylib lookup, signing/SIP/hardened runtime.
- Windows: DLL search APIs, package locations, code signing/ACL.
- Python: interpreter version, venv, import spec/path theo package.
- Node: runtime version, module resolution, startup flags.
- Java: JDK version, classpath/modules/agent configuration.
- .NET: host/runtime config, deps, startup hooks.
- PowerShell: module paths, command resolution, profiles.

Không chạy `ldd` trên binary không tin cậy với quyền cao; không import module nghi vấn chỉ để hỏi nơi nó được nạp, vì **import có thể thực thi code**. Ưu tiên read-only metadata analysis ở môi trường đã được kiểm soát.

### 33.4. Tầng D — Có bên nào sửa environment tiếp không?

Một wrapper, `sudo`, `systemd`, SSH, Conda/venv activation, container entrypoint hoặc app code có thể sửa biến. Hãy đo ở **process cuối** thay vì chỉ terminal ban đầu.

### 33.5. Tầng E — Kết quả và bằng chứng

Đối chiếu status, error logs được redact, library/module identity, checksum/signature khi phù hợp, output schema và hậu điều kiện nghiệp vụ. Không dựa riêng vào thông báo “đã cài xong”, “command found” hoặc một path hiện diện.

## 34. Playbook sự cố: ứng dụng nạp mã ngoài dự kiến

**Tình huống giả định:** Một worker đã pin interpreter nhưng sau khi chuyển sang CI runner mới lại nạp package khác hoặc xuất hiện hành vi khởi tạo không mong đợi.

### 34.1. Bước 1 — Giới hạn tác động

Nếu nghi có code không đáng tin đã chạy với secret/privileges, áp dụng incident-response policy của tổ chức: dừng/quarantine runner khi được ủy quyền, hạn chế credentials và không tiếp tục tái thực thi để “xem còn lỗi không”. Không tự xóa evidence hoặc phát tán logs có secret.

### 34.2. Bước 2 — Xác định executable và binary provenance

Chứng minh absolute executable path, version, image digest/package source và user privilege. Nếu executable được chọn từ untrusted `PATH`, xác định phạm vi bị ảnh hưởng trước khi thay đổi hệ thống.

### 34.3. Bước 3 — Xem biến ở đúng scope với exposure tối thiểu

Chỉ xem tên cần thiết; nếu cần xem giá trị thực, dùng môi trường và quyền điều tra được phê duyệt. Không công bố mọi environment variables, vì chúng có thể chứa tokens hoặc internal paths.

### 34.4. Bước 4 — Chọn nguyên nhân theo tầng

| Quan sát | Lớp nên điều tra |
| --- | --- |
| Gọi tên lệnh ra executable lạ | `PATH`/alias/shim/PATHEXT |
| Interpreter đúng nhưng Python import module lạ | `PYTHONPATH`, site packages, cwd, venv |
| Node startup behavior khác | `NODE_OPTIONS`, package scripts/runtime version |
| JVM load class/agent ngoài ý định | Classpath/JVM options/artifact source |
| Native Linux library không đúng | ELF dependency/loader path/build artifact |
| macOS app chỉ lỗi khi chạy service | dyld policy/SIP/signing/service env |
| Windows DLL không tìm thấy | DLL search/API/architecture/ACL |
| Bash noninteractive chạy code trước script | `BASH_ENV`/startup mode/wrapper |
| PowerShell command đến module không đúng | `PSModulePath`, alias/function/module import |
| Git gọi helper ngoài dự tính | `GIT_SSH_COMMAND`/config/hooks |
| Job đúng local, sai sau `sudo` | env filtering, secure_path, identity |
| Job đúng shell, sai trong container | Entrypoint, mounts, image/env definitions |

### 34.5. Bước 5 — Sửa ở điểm sở hữu cấu hình

Thay đổi environment allowlist tại launcher, module path tại runtime config, library package trong build artifact hoặc credentials tại secret manager theo governance. Đừng cứ xóa `LD_PRELOAD` trong app nếu nó đến từ một runner setup script chưa kiểm soát — sửa **nguồn gây ra** và ngăn tái diễn.

### 34.6. Bước 6 — Thử trên môi trường sạch

Dựng runner/container/venv sạch đã pin theo dependency contract; xác minh không cần user profile/alias và không có untrusted paths. Test output, status, code provenance và behavior dưới identity tối thiểu.

### 34.7. Bước 7 — Xem xét credential rotation và audit

Nếu có khả năng untrusted code đã đọc credentials, thực hiện rotation/revocation theo quy trình incident response, dù bạn đã “sửa PATH”. Xóa biến loader không thu hồi dữ liệu đã bị process đọc trước đó.

## 35. Thiết kế một hợp đồng bảo mật environment

Một contract phục vụ review nên xác định:

| Hạng mục | Ví dụ quyết định | Cách xác minh |
| --- | --- | --- |
| Runtime executable | Absolute interpreter path dưới directory quản trị | Path/version/integrity |
| Code/package paths | Chỉ directories thuộc deployment artifact | Owner/ACL, checksum, version |
| Environment allowlist | `PATH`, `HOME`, `APP_MODE` cùng giá trị hợp lệ | Test launcher config |
| Disallowed startup vars | Không nhận `LD_PRELOAD`/`BASH_ENV`/`NODE_OPTIONS` từ client chưa tin | Presence test, policy review |
| Library loading | Build metadata và system libraries được pin | ELF/app metadata, package inventory |
| Identity | Dedicated low-privilege service account | UID/token + filesystem access |
| Secrets | Secret manager, scopes tối thiểu | Access audit, no raw env logging |
| CI trust | Untrusted PR khác trusted deploy | Runner separation/permissions |
| Debug | Chỉ ghi names/Boolean/sentinel | Sanitized logs |
| Failure handling | Fail closed khi path/option bất hợp lệ | Negative tests, explicit status |

### 35.1. Một phép kiểm tra code path không chạy code nghi vấn

Không dùng lệnh “import mọi module để xem path” trên repository chưa review. Có thể kiểm tra deployment manifests, package lockfiles, metadata và file permissions bằng công cụ đáng tin, trước khi cho phép runtime khởi động.

### 35.2. Không đặt mọi cấu hình vào environment

Config file được quản lý, explicit CLI arguments, OS credential store và service manager settings đôi khi phù hợp hơn environment. Nhưng chúng vẫn cần quyền, integrity, validation và secure logging. Chuyển secret từ environment sang file plaintext writable bởi everyone không phải cải tiến bảo mật.

### 35.3. Phân biệt denylist và allowlist

Denylist `LD_PRELOAD`, `PYTHONPATH` có thể bỏ sót runtime mới như `DOTNET_STARTUP_HOOKS` hoặc tool-specific helper variables. Với job nhạy cảm, **allowlist những tên cần dùng** thường dễ review hơn, nhưng phải đảm bảo OS/runtime yêu cầu đủ biến để không gây failure hoặc fallback không an toàn.

### 35.4. Có thể cần biến để hoạt động đúng — kiểm soát giá trị thay vì cấm

Một application hợp pháp có thể cần `NODE_OPTIONS` cho memory limits hoặc `JAVA_TOOL_OPTIONS` cho telemetry. Không nhất thiết xóa vĩnh viễn; hãy chỉ cho trusted deployment config đặt tên/giá trị đã review, tránh chấp nhận raw untrusted inputs.

### 35.5. Kiểm thử cả môi trường rỗng, tối thiểu và production-like

Một job có thể chạy với môi trường tối thiểu nhưng thất bại khi thiếu locale/temporary directory; hoặc chạy trong dev nhưng bị env contamination ở production. Test explicit allowlist, essential defaults, negative cases và code provenance trên runtime đích.

## 36. Bài thực hành tình huống có đáp án

**Lưu ý an toàn:** Các bài dưới đây dành cho **phân tích và trả lời**, không yêu cầu chạy code không tin cậy, tạo thư viện can thiệp, bật biến preload, thay file system libraries, sửa `sudoers`/`sshd_config`, hoặc chạy job với quyền Administrator/root. Khi thực hành, chỉ dùng các phép xem read-only trong môi trường thử đáng tin.

### Bài A — `export` có sửa environment của process khác?

Một người chạy `export PYTHONPATH=/tmp/example` trong terminal A rồi kỳ vọng service B đang chạy có cùng biến.

**Đáp án:** Không. Export tác động môi trường của child processes được tạo từ shell theo cơ chế kế thừa; không đồng bộ tới process service đã chạy. Phải xem launcher của service và environment trong process B.

### Bài B — `PATH` và `PYTHONPATH` có cùng nhiệm vụ?

**Đáp án:** Không. `PATH` chủ yếu giúp tìm executable; `PYTHONPATH` là một trong các đầu vào Python dùng khi tìm module. Interpreter có thể đúng nhưng module import bị lệch.

### Bài C — Dùng absolute Python path có hết rủi ro import không?

```sh
# Minh họa:
# /opt/app/.venv/bin/python -m app.worker
```

**Đáp án:** Chưa. Đường dẫn interpreter chỉ chọn executable. `sys.path`, installed packages, hooks và ownership của code directory vẫn quyết định mã được import.

### Bài D — Directory đầu PATH writable bởi untrusted account

Một CI job deploy chạy `git` tên trần; PATH ưu tiên workspace của pull request.

**Đáp án:** Có rủi ro chọn executable khác với định nghĩa. Dùng command path rõ, quản lý ownership/permissions của PATH directories và tách untrusted PR khỏi deploy credentials.

### Bài E — PATH có entry rỗng

```text
PATH=:/usr/bin:/bin
```

**Đáp án:** Trên một số POSIX shells/search conventions, entry rỗng có thể ám chỉ current directory. Đây là điều nguy hiểm khi cwd do untrusted input kiểm soát. Dùng PATH tường minh không chứa entry rỗng cho job nhạy cảm.

### Bài F — `LD_LIBRARY_PATH` có làm shell tìm `python`?

**Đáp án:** Không trực tiếp. Shell/executable lookup chủ yếu liên quan PATH; LD_LIBRARY_PATH ở Linux loader có thể ảnh hưởng shared libraries của process khi điều kiện cho phép.

### Bài G — `LD_PRELOAD` có phải chỉ là “bật debug”?

**Đáp án:** Không. Trên loaders hỗ trợ, nó có thể yêu cầu nạp shared code sớm, ảnh hưởng hành vi process. Phải được kiểm soát như code-loading input.

### Bài H — `LD_AUDIT` có vô hại vì có chữ audit?

**Đáp án:** Không. Một số loaders hỗ trợ audit libraries là executable code được nạp, khác việc chỉ ghi một dòng văn bản log.

### Bài I — `LD_DEBUG` có thể gây vấn đề gì nếu bật trong CI?

**Đáp án:** Có thể tạo logs lớn, lộ internal paths/metadata và làm nhiễu output; không mặc nhiên nguy hiểm ngang preload nhưng vẫn cần kiểm soát scope và retention.

### Bài J — Linux setuid binary có chắc nhận mọi `LD_*` không?

**Đáp án:** Không. Trong secure-execution mode, loader có thể bỏ qua/lọc những biến nhạy cảm. Điều kiện chính xác phụ thuộc OS/loader/security context.

### Bài K — Secure-execution mode có bảo vệ mọi Python import không?

**Đáp án:** Không. Nó là lớp loader policy, không thay app import path, package trust, executable selection hoặc filesystem permissions.

### Bài L — `RUNPATH` và `RPATH` có cùng thứ tự/phạm vi không?

**Đáp án:** Không nhất thiết. ELF loader rules khác cho direct/transitive dependencies và các trường hợp tags cùng hiện diện; phải xem binary và loader thực.

### Bài M — Dùng `ldd` trên binary không tin cậy để “đọc-only” có hoàn toàn an toàn?

**Đáp án:** Không thể đảm bảo. Một số triển khai/tình huống có nguy cơ thực thi. Dùng metadata tools không thực thi và sandbox/privileges phù hợp khi điều tra binary đáng ngờ.

### Bài N — macOS biến `DYLD_*` có luôn hoạt động?

**Đáp án:** Không. SIP, signing, hardened runtime và launch context có thể lọc/bỏ qua một số biến. Không tắt SIP để “sửa” dự án khi chưa có quy trình bảo mật chính thức.

### Bài O — `LD_PRELOAD` có phải tên biến loader mặc định trên Windows?

**Đáp án:** Không. Windows có DLL loading search rules/APIs khác; PATH có thể tham gia một số lookup nhưng không có mô hình glibc `LD_PRELOAD` chung cho mọi app Windows.

### Bài P — Một DLL có đúng tên và tồn tại thì đã trusted chưa?

**Đáp án:** Chưa. Cần xem DLL search path theo API, code-signing/integrity, permissions và package provenance. “Tên file đúng” không chứng minh nguồn mã đúng.

### Bài Q — `PYTHONHOME` và `PYTHONPATH` có cùng nghĩa?

**Đáp án:** Không. PYTHONHOME có thể đổi Python installation prefixes; PYTHONPATH bổ sung import search path theo runtime rules. Một PYTHONHOME sai có thể làm Python không tìm thấy standard library.

### Bài R — `PYTHONSTARTUP` có luôn chạy trước script `python app.py`?

**Đáp án:** Không. Nó chủ yếu liên quan Python interactive startup theo điều kiện được hỗ trợ, không là hook universal cho mọi Python invocation.

### Bài S — `python -E` có loại mọi biến khỏi `os.environ` không?

**Đáp án:** Không. Nó hướng tới việc bỏ qua những biến `PYTHON*` được interpreter sử dụng khi khởi tạo, không tự xóa toàn environment của process hay ngăn app đọc biến.

### Bài T — `python -I` có là sandbox chống code độc không?

**Đáp án:** Không. Isolated mode giảm một số ảnh hưởng import environment/user paths, nhưng process vẫn có quyền đọc/ghi/network của OS account và chạy code được app import.

### Bài U — `-S` có phải cách “chống import code lạ” phù hợp mọi Python app?

**Đáp án:** Không. Nó có thể bỏ qua automatic site initialization và làm thiếu site packages; không xóa mọi nguồn import. Chỉ áp khi app compatibility và threat model cho phép.

### Bài V — `sitecustomize`/`.pth` có ảnh hưởng startup Python không?

**Đáp án:** Trong những cấu hình Python có xử lý site packages, các cơ chế này có thể được nạp/thực thi theo rules của Python. Chỉ kiểm soát PYTHONPATH không thay xác thực dependencies trong site packages.

### Bài W — `NODE_OPTIONS` có tự là nơi cho phép mọi Node flag không?

**Đáp án:** Không. Node giới hạn các options được hỗ trợ qua environment và có khác biệt theo phiên bản. Một giá trị sai có thể làm process không khởi động; một giá trị hợp lệ vẫn có thể đổi startup behavior.

### Bài X — `NODE_PATH` và `PATH` khác nhau thế nào?

**Đáp án:** NODE_PATH liên quan một số module lookup mechanisms; PATH liên quan executable lookup. Cả hai có thể làm quá trình chọn code khác, nhưng không cùng lớp.

### Bài Y — `npm install` đã được chạy với môi trường sạch thì package chắc an toàn?

**Đáp án:** Không. Package scripts/build hooks và dependency artifacts có thể thực thi code; cần source review/integrity, quyền tối thiểu và CI isolation.

### Bài Z — `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS` có đồng nghĩa?

**Đáp án:** Không. Chúng được xử lý ở các phần JVM/launcher khác nhau với restrictions và version support riêng. Cần xem runtime thực.

### Bài AA — `CLASSPATH` có thể thay mã được nạp không?

**Đáp án:** Có thể ảnh hưởng nơi Java tìm classes/JARs theo launcher/classloader rules. Directory writable bởi untrusted user tạo rủi ro dù Java binary được tin cậy.

### Bài AB — `DOTNET_STARTUP_HOOKS` có phải biến cấu hình thông thường?

**Đáp án:** Nó có thể yêu cầu runtime tương ứng nạp startup hook assemblies. Phải bảo vệ nguồn giá trị và integrity của assemblies, không coi như chỉ một log setting.

### Bài AC — `PSModulePath` của task PowerShell có chứa thư mục project chưa review

**Đáp án:** Có nguy cơ module discovery/import tìm code từ nguồn không tin cậy. Kiểm soát module paths, quyền ghi và publisher/version; không chỉ bật `-NoProfile` rồi cho là đủ.

### Bài AD — PowerShell Execution Policy có thay sandbox không?

**Đáp án:** Không. Nó là cơ chế hướng tới giảm accidental execution ở những ngữ cảnh nhất định, không ngăn attacker đã có khả năng chạy code. Cần permissions, application control và module integrity.

### Bài AE — `BASH_ENV` có ý nghĩa với Bash non-interactive?

**Đáp án:** Có, trong các invocation modes được hỗ trợ nó có thể khiến Bash đọc startup file. Một CI script có thể bị ảnh hưởng **trước** khi chạy các dòng chính.

### Bài AF — `bash --noprofile --norc` chắc chắn bỏ qua `BASH_ENV`?

**Đáp án:** Không kết luận như vậy. Các flags xử lý profile/interactive rc theo mục tiêu riêng; cần hiểu startup rules của non-interactive Bash và kiểm soát BASH_ENV tại launcher.

### Bài AG — `CDPATH` và `IFS` có thể đổi behavior dù không nạp library không?

**Đáp án:** Có. CDPATH có thể đổi directory resolution, IFS có thể ảnh hưởng word splitting; chúng tạo sai đường dẫn/argument hoặc bước script ngoài ý định.

### Bài AH — Git binary đúng nhưng helper SSH lạ

**Đáp án:** Xem Git config, `GIT_SSH_COMMAND`/`GIT_SSH`, helpers và hooks theo workflow. PATH và binary integrity chỉ là một trong nhiều lớp chọn mã phụ.

### Bài AI — `sudo -E` là giải pháp an toàn để giữ đủ biến Python?

**Đáp án:** Không mặc định. Nó có thể chuyển nhiều biến nhạy cảm qua privilege boundary khi policy cho phép; nên cấu hình môi trường cần thiết bằng allowlist theo policy của identity đích.

### Bài AJ — `ssh` đã được mã hóa nên `AcceptEnv *` luôn an toàn?

**Đáp án:** Không. Transport encryption không validate runtime variables; server vẫn cần kiểm soát những tên có thể thay loader/module search và application behavior.

### Bài AK — `systemctl start service` từ SSH shell có làm service kế thừa mọi biến shell?

**Đáp án:** Không. Service manager tạo environment theo unit/manager settings; SSH session env thường không phải environment mặc định của process service.

### Bài AL — Container đã pin image digest thì untrusted bind mount còn tác động không?

**Đáp án:** Có. Mount có thể che/thay directories chứa mã, package và config mà container runtime thấy. Image pinning cần đi cùng quản lý volumes, quyền ghi và artifact integrity.

### Bài AM — Có nên log raw `env` sau khi phát hiện process lỗi?

**Đáp án:** Không mặc định. Log có thể lộ tokens/secret paths và debug flags tạo output nhạy cảm. Chọn phép thử presence/sentinel và kênh bảo mật khi điều tra giá trị thật.

### Bài AN — Một biện pháp duy nhất bảo đảm không có environment injection?

**Đáp án:** Không có công tắc universal. Cần kết hợp **allowlist environment theo process**, binary/module provenance, quyền OS tối thiểu, package integrity, launcher/CI trust boundaries, validation và runtime-specific controls.

## 37. Câu hỏi tự kiểm tra

1. **Environment của process có tự đồng bộ từ terminal khác không?** Không; nó thường được cấp khi process được tạo.
2. **`export` trong Bash ảnh hưởng ai?** Environment của child processes được tạo sau, theo cơ chế shell/OS.
3. **Environment có được xem là trusted chỉ vì không nằm trong argv không?** Không.
4. **`PATH` được dùng chủ yếu ở tầng nào?** Lookup executables bởi shell/launcher và một số process APIs.
5. **`PYTHONPATH` có đồng nghĩa `PATH` không?** Không; một bên liên quan Python import search.
6. **`LD_LIBRARY_PATH` có chọn executable trần tên không?** Không trực tiếp; nó có thể ảnh hưởng library lookup ở loader hỗ trợ.
7. **`LD_PRELOAD` có thể làm gì ở Linux khi được loader chấp nhận?** Yêu cầu nạp shared code sớm.
8. **`LD_AUDIT` có chỉ là logging text không?** Không, audit libraries cũng là code được load.
9. **`LD_DEBUG` cần chú ý gì?** Verbose diagnostics có thể lộ paths hoặc gây nhiễu logs.
10. **Mọi `LD_*` có được hỗ trợ như nhau ở mọi Unix không?** Không.
11. **`DT_RPATH` và `DT_RUNPATH` có hoàn toàn giống nhau không?** Không, có khác biệt về rules/scope.
12. **`AT_SECURE` và secure-execution mode có ý nghĩa gì?** Loader có thể bỏ qua/lọc biến nhạy cảm trong một số execution contexts.
13. **Đang chạy với UID root có chứng minh secure-exec mode bật không?** Không.
14. **Có nên dùng setuid để hy vọng loader tự lọc environment?** Không.
15. **`ldd` trên binary chưa tin cậy luôn read-only an toàn không?** Không bảo đảm.
16. **macOS `DYLD_*` có luôn được áp dụng không?** Không, còn SIP/hardened runtime/signing/launch context.
17. **Windows có một `LD_LIBRARY_PATH` chuẩn giống glibc không?** Không.
18. **Windows DLL search chỉ dựa vào PATH không?** Không.
19. **DLL đúng tên có chứng minh đúng nguồn không?** Không; cần integrity/ACL/provenance.
20. **`PYTHONHOME` và `PYTHONPATH` khác gì?** Installation prefixes so với bổ sung import search path.
21. **`PYTHONSTARTUP` có tự chạy trước mọi Python script không?** Không.
22. **Python `-E` có xóa toàn bộ `os.environ` không?** Không.
23. **Python `-I` có biến Python thành sandbox không?** Không.
24. **`-s`, `-S`, `-P` của Python có cùng chức năng không?** Không.
25. **`sitecustomize` và `.pth` có thể ảnh hưởng Python startup không?** Có, tùy site initialization.
26. **`NODE_OPTIONS` có thể ảnh hưởng startup Node không?** Có, theo allowlist/options/version.
27. **Node có chấp nhận mọi CLI flag trong `NODE_OPTIONS` không?** Không.
28. **`NODE_PATH` có tác động shell tìm `node` binary không?** Không trực tiếp.
29. **`npm install` có thể chạy lifecycle scripts không?** Có, tùy packages/manager.
30. **`JAVA_TOOL_OPTIONS` là gì?** Một nguồn options cho VM trong những JDK/JVM hỗ trợ.
31. **`JDK_JAVA_OPTIONS` có đồng nhất với `JAVA_TOOL_OPTIONS` không?** Không.
32. **`CLASSPATH` có thể đổi classes/JARs được tìm không?** Có.
33. **`DOTNET_STARTUP_HOOKS` thuộc nhóm rủi ro gì?** Startup code loading khi .NET runtime hỗ trợ.
34. **`PSModulePath` khác `PATH` như thế nào?** Module discovery so với executable lookup.
35. **PowerShell `-NoProfile` có loại mọi rủi ro module load không?** Không.
36. **PowerShell Execution Policy có phải security boundary toàn diện không?** Không.
37. **`BASH_ENV` có thể áp cho Bash non-interactive không?** Có, theo startup rules.
38. **`ENV` của POSIX sh có luôn áp cho non-interactive mode không?** Không được giả định.
39. **`CDPATH` có thể đổi `cd` resolution không?** Có.
40. **`IFS` có thể làm thay đổi word splitting không?** Có, theo ngữ cảnh shell.
41. **`GIT_SSH_COMMAND` có thể ảnh hưởng helper được gọi không?** Có, theo Git behavior.
42. **`GIT_CONFIG_*` có thể ảnh hưởng nguồn cấu hình Git không?** Có.
43. **`HOME` có thể ảnh hưởng code/config source gián tiếp không?** Có, tùy tool.
44. **`TMPDIR` có liên quan tới an toàn file tạm không?** Có; directory/creation policy quan trọng.
45. **`sudo -E` có phải khuyến nghị mặc định để giữ loader vars không?** Không.
46. **SSH `SendEnv` có tự vượt server `AcceptEnv` không?** Không.
47. **Systemd service có tự nhận environment của SSH shell gọi `systemctl` không?** Không.
48. **CI image pinning có loại mọi untrusted mount/dependency risk không?** Không.
49. **`env -i` có đồng nghĩa sandbox OS không?** Không.
50. **Vì sao không dump toàn environment khi debug?** Có thể lộ secret, paths và cấu hình nhạy cảm.
51. **Có thể xem biến loader “set” và kết luận loader sẽ dùng nó không?** Không; còn implementation, mode, policy.
52. **Một process đã nạp code sai thì xóa biến có thu hồi secret đã đọc không?** Không.
53. **Allowlist tốt hơn denylist khi nào?** Khi biết rõ những biến job thật sự cần và có thể kiểm soát launcher.
54. **Vì sao phải kiểm tra quyền ghi của code directories?** Directory writable bởi untrusted user có thể ảnh hưởng mã được nạp.
55. **Khi nào coi environment đã được kiểm chứng?** Khi executable, loader, runtime/module sources, identity và output nghiệp vụ đúng trong process thật.

## 38. Checklist kiểm soát biến ảnh hưởng trình nạp và runtime

### 38.1. Xác định ngữ cảnh và nguồn biến

- [ ] Đã xác định OS, shell, interpreter, loader và runtime version?
- [ ] Đã xác định process nào được tạo bởi CI, cron, SSH, systemd hoặc Task Scheduler?
- [ ] Đã phân biệt environment của shell cha với child/application process?
- [ ] Đã xác định UID/GID hoặc Windows access token thực của job?
- [ ] Đã biết biến đến từ image, account, CI settings, SSH client, profile hay project?
- [ ] Đã phân biệt source được review với code từ pull request chưa review?
- [ ] Đã xác định có privilege boundary giữa launcher và runtime không?
- [ ] Đã định nghĩa process có thể đọc secret, ghi dữ liệu hoặc truy cập mạng nào?
- [ ] Đã biết executable path, working directory và dependency source của job?
- [ ] Đã có phạm vi hỗ trợ OS/runtime rõ, không gọi “works everywhere”?
- [ ] Đã định nghĩa biến nào cần có, được unset hoặc được để rỗng?
- [ ] Đã bảo đảm environment của job không tự phụ thuộc terminal developer?

### 38.2. Executable và native library loading

- [ ] Đã kiểm tra `PATH` của process thực, không chỉ terminal khác?
- [ ] Không để directory untrusted/writable rộng đứng đầu PATH?
- [ ] Không có entry PATH rỗng/current directory khi công việc nhạy cảm?
- [ ] Với bước quan trọng, đã chọn executable path/source rõ?
- [ ] Đã xác minh binary ownership, integrity/signature hoặc package source?
- [ ] Đã phân biệt PATH lookup với LD/dyld/DLL library lookup?
- [ ] Nếu Linux ELF, đã kiểm tra shared dependency metadata khi có lý do?
- [ ] Đã kiểm soát `LD_LIBRARY_PATH` với source đáng tin nếu runtime sử dụng?
- [ ] Đã kiểm soát `LD_PRELOAD`, `LD_AUDIT` và loader hooks tương tự?
- [ ] Đã cân nhắc ảnh hưởng của `RPATH`/`RUNPATH`/library cache?
- [ ] Không sử dụng `ldd` không được kiểm chứng trên binary không tin cậy với quyền cao?
- [ ] Không dựa vào secure-execution mode như sandbox tổng thể?
- [ ] Với macOS, đã xét SIP/signing/hardened runtime đúng process?
- [ ] Không tắt SIP hoặc security policy chỉ để dùng một biến loader?
- [ ] Với Windows, đã xét DLL search APIs, safe search và architecture?
- [ ] Đã xác minh DLL publisher/integrity, ownership và dependency versions?
- [ ] Đã kiểm tra các shared code directories không writable bởi untrusted accounts?

### 38.3. Python, Node, Java, .NET và các runtimes

- [ ] Đã xác minh Python executable, venv và import/module sources thực?
- [ ] Đã biết `PYTHONPATH` và `PYTHONHOME` có chức năng khác?
- [ ] Đã kiểm tra user site packages, `sitecustomize`/`.pth` nếu có nguy cơ?
- [ ] Không coi Python `-E`/`-I`/`-S` là sandbox OS?
- [ ] Đã test flags Python trên đúng phiên bản và app dependencies?
- [ ] Đã kiểm soát `NODE_OPTIONS` theo runtime/version/flag allowlist?
- [ ] Đã kiểm tra `NODE_PATH` và package lifecycle scripts nếu liên quan?
- [ ] Đã kiểm soát `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` trong JVM?
- [ ] Đã xác minh `CLASSPATH`/module path và source JARs?
- [ ] Đã kiểm tra .NET startup hooks và `DOTNET_*` app/runtime config?
- [ ] Đã biết `PSModulePath` có thể tác động module discovery?
- [ ] Đã xác minh PowerShell module publisher/version/path khi phù hợp?
- [ ] Không coi PowerShell Execution Policy là ranh giới chống code độc?
- [ ] Đã xem Ruby/Perl/toolchain-specific environment nếu dự án sử dụng?
- [ ] Đã kiểm soát plugin managers/dependency packages theo supply-chain policy?

### 38.4. Shell, Git và cấu hình gián tiếp

- [ ] Đã kiểm tra `BASH_ENV` cho non-interactive Bash được launcher dùng?
- [ ] Đã phân biệt `ENV` của shell đích với `BASH_ENV`?
- [ ] Không dot-source/`eval` file cấu hình chưa tin cậy?
- [ ] Đã dùng quotes và explicit arguments để giảm word splitting?
- [ ] Đã kiểm tra `CDPATH`/`IFS` nếu script phụ thuộc cwd hoặc parsing?
- [ ] Đã tránh truyền `PAGER`/`EDITOR` tùy ý cho privileged helpers?
- [ ] Nếu dùng Git, đã xác minh `GIT_SSH_COMMAND`/`GIT_ASKPASS` và config sources?
- [ ] Đã kiểm tra Git hooks, templates và repository provenance khi liên quan?
- [ ] Đã phân biệt file `.env` với một shell script có thể thực thi?
- [ ] Đã kiểm tra `HOME`/`XDG_CONFIG_HOME`/`APPDATA` và config precedence?
- [ ] Đã xác minh `TMPDIR`/`TEMP`/`TMP` dẫn tới directory được quản lý?
- [ ] Đã xem proxy và CA override variables trong những jobs dùng network?
- [ ] Không bật verbose/debug flags gây in credential vào log?

### 38.5. Ranh giới triển khai

- [ ] `sudo`/`su` được dùng theo policy, không dựa vào `sudo -E` tùy tiện?
- [ ] Đã biết secure_path/env_reset policy nếu job đi qua `sudo`?
- [ ] Server SSH dùng `AcceptEnv` whitelist tên cần thiết, không dùng `*` vô cớ?
- [ ] Không gửi secret bằng `SetEnv` command line cho tiện?
- [ ] Đã xác minh environment trong remote app, không chỉ SSH shell?
- [ ] Systemd service có `User`/`WorkingDirectory`/environment rõ?
- [ ] Đã kiểm tra paths writable và sandbox options của service?
- [ ] Không cho code từ untrusted PR chạy cùng deploy credentials?
- [ ] CI dùng pinned toolchain/image và artifact integrity theo policy?
- [ ] Container/Kubernetes mounts/env/entrypoint được kiểm soát?
- [ ] Secrets không được hardcode trong Dockerfile, task/unit hay log?
- [ ] Đã giới hạn network/capabilities/filesystem access theo job?
- [ ] Đã kiểm tra behavior khi job chạy non-interactive trong scheduler?
- [ ] Đã có quy trình rollback/restart khi thay launcher config?

### 38.6. Quan sát, kiểm thử và ứng phó

- [ ] Diagnostic chỉ xem những tên biến đã phê duyệt?
- [ ] Đã phân biệt variable present với runtime thực sự dùng biến?
- [ ] Không in raw environment ra CI output, ticket hoặc screenshot công khai?
- [ ] Nếu phải xem giá trị nhạy cảm, đã dùng kênh và quyền điều tra phù hợp?
- [ ] Đã xác minh binary/module identities bằng cách tránh thực thi code nghi vấn?
- [ ] Đã so launcher environment với application environment thật?
- [ ] Đã kiểm tra stdout/stderr/exit status và dữ liệu nghiệp vụ cuối?
- [ ] Đã test trường hợp biến thiếu, rỗng, không hợp lệ và directory không trusted?
- [ ] Đã test environment allowlist trên đúng OS/runtime/interpreter versions?
- [ ] Đã xác định startup options được phép của Java/Node/Python/.NET?
- [ ] Đã có thông báo lỗi rõ nếu code path hoặc config không đạt policy?
- [ ] Đã biết không thay biến loader bằng một giá trị tùy ý để “thử” trên production?
- [ ] Đã có kế hoạch incident response nếu code không tin cậy có thể đã chạy?
- [ ] Đã cân nhắc thu hồi/đổi credentials nếu có khả năng lộ secret?
- [ ] Đã ghi lại owner của environment config và kế hoạch cập nhật định kỳ?

**Ghi nhớ:** Environment vừa là **dữ liệu cấu hình**, vừa có thể trở thành **đầu vào quyết định mã nào được nạp/chạy**. `PATH` chọn executable, nhóm `LD_*`/`DYLD_*` hoặc Windows DLL search ảnh hưởng thư viện native, `PYTHONPATH`/`PSModulePath`/`CLASSPATH` ảnh hưởng module/class lookup, còn `BASH_ENV`/`NODE_OPTIONS`/`JAVA_TOOL_OPTIONS`/`DOTNET_STARTUP_HOOKS` có thể ảnh hưởng startup tùy runtime và version. Không có một bộ lọc biến phổ quát hoặc một cờ bảo mật duy nhất. Với automation đáng tin, hãy quản lý **nguồn cấp environment, whitelist tên/giá trị, quyền ghi trên directories chứa mã, identity và sandbox, package provenance, quan sát đúng process và bí mật trong logs**; kiểm chứng cả nguồn mã được nạp lẫn hậu điều kiện nghiệp vụ.
