# Nạp cấu hình hoặc script từ nguồn có quyền ghi không phù hợp

## 1. Một dòng nạp cấu hình có thể làm thay đổi ranh giới tin cậy như thế nào?

Giả sử có một tác vụ sao lưu được quản trị bởi hệ thống. Tác vụ được chạy với tài khoản dịch vụ có quyền đọc dữ liệu quan trọng. Bên trong script có một dòng:

~~~bash
# Ví dụ chỉ để đọc/phân tích; không chạy với quyền cao.
. /opt/example/config/backup.env
~~~

Người viết chỉ định dùng file này để lấy các biến như tên môi trường và thư mục đầu ra. Tuy nhiên, dấu chấm ở Bash/POSIX shell là lệnh **nạp và thực thi shell source ngay trong shell hiện tại**. Nếu file <code>/opt/example/config/backup.env</code> hoặc một thành phần đường dẫn của nó có thể bị thay đổi bởi người không đáng tin, người đó có thể đưa lệnh shell vào file mà tài khoản dịch vụ sẽ thực thi khi job tiếp theo chạy.

Điểm yếu ở đây **không phải** dấu chấm mang nghĩa bí mật hay một lỗi riêng của Bash. Điểm yếu là **code có quyền của một process đáng tin đã được lấy từ nguồn mà chủ thể có độ tin cậy thấp hơn có thể sửa**.

Một ví dụ tương tự trong PowerShell:

~~~powershell
# Ví dụ để phân tích, không dot-source file chưa tin cậy.
. 'C:\ProgramData\ExampleApp\config\startup.ps1'
~~~

Nếu file có đuôi <code>.ps1</code> nằm trong thư mục mà một user không đáng tin có quyền Modify, dot-sourcing có thể đưa code người đó sửa vào process PowerShell chạy với quyền lớn hơn.

Bài **“Nạp cấu hình hoặc script từ nguồn có quyền ghi không phù hợp”** thuộc chương **Bảo mật** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Theo mục tiêu module, người học cần làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script, PATH và sự khác nhau giữa Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Những kỹ năng này chỉ đáng tin khi **nguồn lệnh và cấu hình không bị thay thế ngoài ý muốn**.

**Mục tiêu học tập:**

1. Phân biệt **đọc dữ liệu cấu hình** với **thực thi mã từ một file**.
2. Xác định ranh giới tin cậy giữa người có quyền sửa nguồn và tài khoản thực thi.
3. Đọc quyền owner/group/other, ACL, quyền directory và toàn bộ thành phần path.
4. Nhận diện nguy cơ khi sử dụng <code>source</code>, <code>.</code>, <code>eval</code>, <code>Import-Module</code>, profile, <code>PATH</code> và môi trường khởi chạy.
5. Hiểu symlink, path substitution, race/TOCTOU và giới hạn của một phép kiểm tra quyền tại một thời điểm.
6. Chọn phương thức phân phối cấu hình, script và artifact phù hợp với CI, scheduler, service và Windows Task Scheduler.
7. Viết loader đọc **dữ liệu có schema**, không biến những giá trị đó thành code.
8. Chẩn đoán nguồn ghi không phù hợp mà không tự sửa quyền nguy hiểm hoặc chạy code lạ.
9. Phân biệt phát hiện, containment, khắc phục và kiểm chứng sau sự cố.
10. Áp dụng quy trình review và checklist trước khi đưa một task tự động vào môi trường có quyền quan trọng.

**Phạm vi an toàn:** các ví dụ thao tác với file đều sử dụng path giả định hoặc khu vực thử nghiệm do người học sở hữu. Không chạy file không tin cậy với root/administrator, không mở rộng ACL để “thử khả năng khai thác”, không chỉnh cron/systemd/Task Scheduler production và không thực hiện kỹ thuật chiếm quyền. Một file không an toàn có thể tồn tại trong thực tế; nhiệm vụ đầu tiên là **quan sát không thực thi** rồi báo chủ sở hữu hệ thống.

## 2. Mô hình mối đe dọa: ai được sửa, ai sẽ thực thi?

Hãy định nghĩa:

- **Nguồn (source):** file script, file cấu hình, module, executable hoặc path được process nạp.
- **Người có thể thay đổi nguồn (writer):** user, group, process, CI job, service account hoặc đối tượng có thể thay thế file/path.
- **Chủ thể sử dụng nguồn (consumer):** shell hoặc ứng dụng đọc/nạp file đó.
- **Quyền của consumer:** quyền filesystem, network, credentials, environment và những quyền hệ điều hành mà consumer đang có.
- **Thời điểm nạp:** startup, schedule, mỗi request, trước khi chạy command hoặc khi module autoload.
- **Ranh giới tin cậy (trust boundary):** mức quyền hoặc độ tin cậy giữa writer và consumer.

Một nguồn đáng lo không nhất thiết phải là <code>world-writable</code>. Chỉ cần một user, nhóm, pipeline hoặc account có thể sửa nội dung **mà không được phép điều khiển hành vi của consumer** là đã có vấn đề về thiết kế quyền.

### 2.1. Sơ đồ quá trình biến dữ liệu ít tin cậy thành code có quyền cao

~~~mermaid
flowchart TD
    A["Người hoặc job không đáng tin có quyền ghi"] --> B["File config/script hoặc đường dẫn chứa file"]
    B --> C["Task scheduler / service chọn file"]
    C --> D{"Nạp bằng phương pháp nào?"}
    D -->|"source, dot-source, eval, module import"| E["Thực thi code trong context của consumer"]
    D -->|"Parser dữ liệu có schema"| F["Chỉ lấy giá trị; validate và dùng như dữ liệu"]
    E --> G["Lệnh chạy với quyền/secret/network của consumer"]
    F --> H["Thao tác được giới hạn bởi schema và policy"]
    G --> I["Rủi ro: thay logic, rò thông tin, sửa dữ liệu"]
    H --> J["Còn phải kiểm soát quyền cấu hình và side effects"]
~~~

Sơ đồ mô tả **rủi ro tiềm ẩn**. Không phải bất kỳ file cấu hình chỉnh được nào cũng cho phép tùy ý thực thi lệnh: điều đó còn phụ thuộc **cách parser tiêu thụ file**, cách dùng các trường và quyền của process.

### 2.2. Bảng phân loại mức độ ảnh hưởng

| Nguồn | Ai có thể sửa | Ai sử dụng | Rủi ro chính |
| --- | --- | --- | --- |
| Script khởi chạy root | Người dùng thường | Root-owned scheduled task | Vượt ranh giới đặc quyền |
| PowerShell profile của administrator | Tài khoản khác có quyền Modify | Administrator mở shell | Code ở startup với admin token |
| Script CI sau checkout pull request | Người đóng góp PR chưa tin cậy | Job có deploy secret | Lộ secret hoặc thay deployment |
| File .env được source | Nhóm không được quản lý | Service account | Shell commands thực thi ngoài ý muốn |
| Module trong PSModulePath | Folder do user khác ghi được | Privileged PowerShell process | Module shadowing/hijack |
| Executable trên PATH | Directory do user khác ghi được | Scheduled script dùng tên command | Chạy executable bị thay |
| JSON configuration | Writer không đáng tin | Service parse JSON | Thay endpoint/đường dẫn/quyền, dù không chạy shell code |
| File tạm có tên dễ đoán | Nhiều users/processes | Task dùng file ở lần chạy sau | File replacement/symlink/race |

**Mục tiêu quản trị:** chỉ cho phép các identities đáng tin có quyền chỉnh sửa **nguồn có khả năng điều khiển consumer**. Đây là bài toán về quyền và chuỗi tin cậy, không chỉ về extension của file.

## 3. “Nạp” không có nghĩa giống nhau trong mọi chương trình

Cần phân biệt bốn cách sử dụng file:

| Cách dùng | Ví dụ | File được hiểu là | Hệ quả |
| --- | --- | --- | --- |
| Chạy trực tiếp | <code>bash task.sh</code> | Shell code | Commands trong file được thực thi |
| Nạp vào shell hiện tại | <code>source settings.sh</code> | Shell code | Code chạy trong chính session caller |
| Parse dữ liệu | <code>ConvertFrom-Json</code>, parser INI an toàn | Các trường dữ liệu | Không tự thành shell code, nhưng values vẫn nguy hiểm nếu dùng sai |
| Import extension | <code>Import-Module</code> | Module có thể chứa code/initialization | Code có thể chạy khi import hoặc command invocation |

### 3.1. Đuôi .env không làm nội dung trở thành dữ liệu thuần

~~~bash
# Nội dung ví dụ vô hại:
APP_MODE=demo
OUTPUT_DIR=/var/tmp/example
~~~

Nếu <code>.env</code> được dùng bằng Bash <code>source</code> hoặc <code>.</code>, shell coi đó là **source code**. Các phép command substitution, expansion, function definitions, redirection và nhiều lệnh khác có thể xuất hiện trong file.

Không có “parser bảo mật tự động” chỉ vì người dùng đặt tên file là <code>config.env</code>.

### 3.2. JSON không được thực thi bởi parser nhưng vẫn có quyền điều khiển

Một JSON file được parse như dữ liệu không tự chạy shell:

~~~json
{
  "mode": "check",
  "timeoutSeconds": 15,
  "outputDirectory": "/var/tmp/example"
}
~~~

Tuy nhiên, nếu application cho phép writer tùy ý đặt <code>outputDirectory</code> thành một path quan trọng rồi script chạy lệnh xóa/ghi mà không kiểm tra, nguy cơ vẫn tồn tại dù file không chứa source code. **Data-only là một lớp phòng vệ**, không thay thế validation, authorization, path ownership và giới hạn side effects.

### 3.3. File YAML và trình tải “unsafe”

Một số thư viện YAML có các chế độ deserialize objects/tags mang ngữ nghĩa thực thi hoặc tạo class instances. Không dùng deserializer không giới hạn với YAML chưa tin cậy. Tại tầng shell, cũng không đánh đồng cú pháp YAML với shell assignments hoặc PowerShell data file.

**Nguyên tắc:** biết chính xác **parser nào**, schema nào và nơi nào biến dữ liệu thành lệnh hoặc tên chương trình trước khi tin tưởng nguồn.

## 4. Kiểm soát quyền là kiểm soát quyền *thay đổi hành vi*

Một script có quyền đọc (r) thường cần **được đọc** bởi consumer. Nhưng một writer có quyền ghi (w) lên file hoặc có quyền thay thế file qua directory có thể sửa nội dung được nạp. Sự khác biệt cơ bản:

- **Read permission:** cho phép xem nội dung nếu các thành phần path cũng cho phép truy cập.
- **Write permission tới file:** có thể thay đổi bytes của file nếu OS/ACL không hạn chế.
- **Write + search/execute permission tới directory:** có thể tạo, xóa hoặc đổi tên entries trong directory, tùy sticky bit/ACL và chính sách.
- **Owner/ACL control:** có thể cấp thêm quyền hoặc thay owner/permissions nếu policy cho phép; không chỉ xét mode bits hiển thị.
- **Process privileges:** quyết định hậu quả khi một file bị nạp.

### 4.1. “File chỉ root được ghi” chưa đủ nếu directory bị thay thế

Ví dụ minh họa:

~~~text
/opt/example/                    owned by root, mode 0755
/opt/example/bin/                owned by root, mode 0777   <-- rủi ro
/opt/example/bin/verify.sh       owned by root, mode 0644
~~~

Dù <code>verify.sh</code> không có write bit cho others, nếu user không đáng tin có thể thay directory entry của nó theo quyền directory, người đó có thể **thay file đang được scheduler gọi** trong những điều kiện filesystem cho phép.

Cần kiểm tra **toàn bộ chuỗi directory components** và symlinks/reparse points, không chỉ mode của file cuối.

### 4.2. Quyền ghi của cùng user vẫn có thể không phù hợp

Một user chạy cả browser/untrusted downloads và privileged automation dưới **cùng identity** có thể vô tình tạo ranh giới tin cậy kém. User-level write permission không nhất thiết là lỗi POSIX permission, nhưng **quy trình chạy code không tin cậy với cùng user rồi nạp vào job có secrets** có thể vẫn gây rủi ro.

Không chỉ hỏi “file có bị world-writable không?”. Cần hỏi **người/ứng dụng nào được phép thay logic của consumer**.

### 4.3. Quyền thực thi không quyết định file source được hay không

Trên Unix, một file <code>0644</code> có thể được đọc và source bởi shell nếu consumer có quyền đọc và path traversal; nó không cần execute bit khi được gọi theo cách <code>. file</code> hoặc <code>bash file</code>.

Do đó bỏ <code>chmod +x</code> không vô hiệu hóa khả năng script bị thực thi nếu một launcher khác đọc nó qua interpreter.

## 5. Nguyên tắc thiết kế an toàn trước khi đi vào từng hệ điều hành

1. **Tách code và data:** script được đóng gói từ nguồn tin cậy; cấu hình chỉ là data có schema.
2. **Least privilege cho writer:** chỉ identities có trách nhiệm duy trì code mới được quyền sửa file hoặc directory chứa code.
3. **Least privilege cho reader/consumer:** process chỉ có quyền đọc bí mật và ghi output cần cho task; không chạy root nếu không cần.
4. **Tin cậy cả đường dẫn:** các parent directories, symlinks, mounts, CI workspaces và artifact supply chain đều quan trọng.
5. **Version + integrity:** source của script/artefact được review và pin bằng version/digest/signature phù hợp.
6. **Giảm cửa sổ race:** kiểm tra rồi dùng file không phải atomic; dùng deployment và file-handling patterns giảm khả năng replacement.
7. **Không chỉ dựa vào extension hoặc execution policy:** <code>.sh</code>, <code>.ps1</code>, <code>.env</code>, <code>.json</code> không tự mang tính an toàn.
8. **Fail closed khi provenance mơ hồ:** không nạp file đã bị thay, có owner không đúng hoặc đến từ workspace không được tin.
9. **Ghi nhận identity và audit:** biết ai có thể sửa, ai đã phê duyệt, process nào nạp và khi nào.
10. **Kiểm chứng hậu triển khai:** kiểm tra đúng code/version được chạy, không chỉ có file hiện diện.

**Một công thức tư duy:** nguy cơ tăng khi *writer có độ tin cậy thấp hơn consumer* và *source ảnh hưởng trực tiếp đến code, command selection hoặc resource permissions*.

## 6. Unix/Linux: đọc owner, group và permission bits chính xác

Trên hệ POSIX-like, một listing thường chứa những cột như:

~~~text
-rw-r--r-- 1 root root 640 ... /opt/example/config/backup.env
drwxr-xr-x 2 root root 4096 ... /opt/example/config
~~~

Dấu đầu tiên cho biết loại đối tượng, tiếp theo là ba nhóm quyền **owner**, **group**, **others**. Với file thường, ba chữ <code>rwx</code> có thể xuất hiện trong mỗi nhóm.

| Ký hiệu | File thường | Directory |
| --- | --- | --- |
| <code>r</code> | Đọc nội dung | Liệt kê entries (còn phụ thuộc traverse) |
| <code>w</code> | Sửa nội dung | Thêm/xóa/đổi tên entries theo điều kiện |
| <code>x</code> | Trực tiếp thực thi khi thích hợp | Traverse/search một thành phần path |
| <code>-</code> | Không có quyền tương ứng | Không có quyền tương ứng |

### 6.1. Hiểu mode octal

| Mode | Ý nghĩa với file có owner/group/other thông thường | Gợi ý theo ngữ cảnh |
| --- | --- | --- |
| <code>0644</code> | Owner rw, group r, others r | Config công khai nếu contents không nhạy cảm và path tin cậy |
| <code>0640</code> | Owner rw, group r, others - | Config chỉ nhóm dịch vụ được đọc |
| <code>0600</code> | Owner rw, group -, others - | Secret file do owner phù hợp quản lý |
| <code>0755</code> | Owner rwx, group r-x, others r-x | Script/executable được tin cậy và cho phép người khác chạy |
| <code>0750</code> | Owner rwx, group r-x, others --- | Script hạn chế thực thi/đọc theo group |
| <code>0666</code> | Mọi principal trong mode bits có quyền rw | Nguy cơ khi là code/config có tác động lớn |
| <code>0777</code> | Mọi principal có quyền rwx | Đặc biệt rủi ro nếu là directory chứa file được privileged job nạp |

**Không có một mode “an toàn cho mọi file”.** Sự phù hợp còn phụ thuộc **owner UID/GID, thành viên group, ACL, directory chain, mount và consumer**.

### 6.2. Kiểm tra read-only trên Linux

~~~bash
# Đọc metadata của path được chỉ định; không sửa file.
ls -ld -- /opt/example /opt/example/config
ls -l -- /opt/example/config/backup.env
stat -c '%A %a %U %G %n' -- /opt/example/config/backup.env
~~~

<code>stat -c</code> theo cú pháp GNU/Linux; trên macOS/BSD, <code>stat</code> dùng option khác, chẳng hạn <code>stat -f</code>. Không đưa cú pháp này vào script cross-platform mà không kiểm tra OS/tool version.

### 6.3. “Group writable” phải đánh giá ai thuộc group

Một file group-writable như <code>0664</code> có thể phù hợp nếu group gồm **đúng các maintainers có quyền thay code** và process cũng ở cùng trust tier. Ngược lại, nếu group chứa nhiều build users hoặc accounts có thể nhận dữ liệu chưa tin cậy, file này có thể không thích hợp cho script của service root.

Quan sát tên group chưa đủ: phải xác minh **membership thực và các cơ chế cấp quyền bổ sung**; tùy tổ chức còn có LDAP/NSS, ACL và quản trị tập trung.

### 6.4. Không hiểu chmod là “chứng minh đã sửa rủi ro”

Nếu phát hiện file script <code>0666</code>, một thay đổi kiểu <code>chmod 0644</code> có thể giảm quyền sửa trực tiếp, nhưng **không bảo đảm an toàn** nếu parent directory vẫn bị thay thế hoặc file đã bị chèn code trước đó.

Bắt buộc kiểm tra **provenance/integrity nội dung**, ownership directory và những identities có khả năng đổi file. Việc sửa permissions production cần đúng chủ sở hữu, có kế hoạch rollback và không tự chạy theo ví dụ của bài.

## 7. Quyền directory và chuỗi path: điểm yếu thường bị bỏ sót

Một script có thể được đặt ở:

~~~text
/opt/example/bin/verify.sh
~~~

Để tin rằng bytes sẽ đến từ file dự kiến, cần phân tích:

~~~text
/
└── opt/
    └── example/
        └── bin/
            └── verify.sh
~~~

Người không được phép có quyền sửa **một thành phần path** thì trong một số điều kiện họ có thể thay entry, đưa path qua symlink hoặc thay file trước khi consumer mở nó.

### 7.1. Vì sao directory write quan trọng?

Trong Unix permissions thông thường, xóa/rename một filename phụ thuộc nhiều vào quyền của **directory cha**, không nhất thiết phụ thuộc write bit của file. Nếu một directory mà attacker có <code>w+x</code> và không có bảo vệ khác, file root-owned 0644 bên trong vẫn có thể bị thay thế bằng một file khác thông qua entry operations trong những điều kiện tương ứng.

Đây là nguyên nhân khiến kết luận “file được root sở hữu, nên root-run task an toàn” có thể sai.

### 7.2. Quan sát chuỗi path trên Linux bằng namei

~~~bash
# Chỉ đọc metadata; không thực thi verify.sh.
namei -l -- /opt/example/bin/verify.sh
~~~

Lệnh <code>namei -l</code> trên Linux thông dụng cho thấy những thành phần path và symlink resolution. Cần kết hợp kiểm tra ACL và mount points. Nếu tool không cài, không tự cài package bằng quyền cao chỉ để làm lab; có thể kiểm tra từng thư mục bằng <code>ls -ld</code> theo quyền.

### 7.3. Directory path có symbolic link

~~~text
/opt/example/current -> /srv/releases/release-2026-12
/opt/example/current/bin/run.sh
~~~

Nếu <code>current</code> là symlink do một deployment user tin cậy quản lý, mô hình release có thể hợp lệ. Nếu một tài khoản ít tin cậy có quyền thay symlink đó, privileged loader có thể đọc **bản release khác**.

Không chỉ kiểm tra quyền file cuối được resolve. Hãy hỏi ai có quyền sửa symlink/entry, directory chứa symlink, target directories và cơ chế deployment đang đổi nó.

### 7.4. Relative path còn thêm một biến không chắc chắn

~~~bash
. ./config/app.env
~~~

Lệnh này phụ thuộc **current working directory** của process. Một cron job, systemd service hoặc CI step có cwd khác terminal cá nhân; path có thể trỏ đến một file cùng tên ở nơi ít tin cậy hơn.

Dùng path tuyệt đối/tính từ source đã tin cậy, đồng thời kiểm tra ownership và nội dung. **Absolute path không tự tạo trust**: thư mục tuyệt đối vẫn có thể writable bởi sai người.

## 8. ACL, sticky bit, umask và mounts: khi mode bits chưa đủ

### 8.1. POSIX ACL có thể cấp quyền ngoài ba bộ rwx

Một file có mode trông tương đối chặt nhưng ACL có thể thêm quyền cho một user/group cụ thể. Trên Linux có <code>getfacl</code> trong những môi trường đã cài:

~~~bash
# Chỉ đọc ACL của path được cấp quyền xem.
getfacl -- /opt/example/config/backup.env
getfacl -- /opt/example/config
~~~

Với ACL, cần xem effective mask, các entries bổ sung và inherited/default ACL trên directory đối với file được tạo sau. Dấu <code>+</code> trong output <code>ls -l</code> trên một số hệ chỉ dấu ACL có thêm entries; không thay cho kiểm tra đầy đủ.

### 8.2. Sticky bit không biến directory shared thành kho chứa script tin cậy

<code>/tmp</code> trên nhiều hệ Linux có mode <code>1777</code>: mọi user có thể tạo file, nhưng sticky bit giới hạn thao tác xóa/rename entries của người khác theo quy tắc OS.

Điều đó **không có nghĩa** một privileged job có thể tin bất kỳ file cố định như <code>/tmp/job-config.sh</code>. Attacker có thể tạo entry trước job, ứng dụng có thể dùng sai quyền file, hoặc lộ race khi xử lý symlink/path.

Sử dụng temporary directory/file API an toàn, tên không thể đoán dễ dàng, ownership đúng và policy <code>O_EXCL</code>/<code>O_NOFOLLOW</code> hoặc primitive tương đương khi threat model đòi hỏi. Không lấy sticky bit làm ranh giới tin cậy duy nhất.

### 8.3. umask kiểm soát quyền *mặc định* khi tạo file

~~~bash
# Chỉ xem current mask:
umask
~~~

<code>umask 077</code> trong một subshell/process riêng thường làm file mới không cấp read/write cho group/others theo mode request. Nhưng:

- Không sửa permissions của file **đã tồn tại**.
- Không ngăn application chọn một directory không đáng tin.
- Không xác minh nội dung file script.
- Không thay ACL, ownership hoặc mount policy theo cách tuyệt đối.

Trong automation, đặt umask phù hợp **trong process của job** trước khi tạo secret/temp file, không thay global interactive shell của user vô điều kiện.

### 8.4. noexec, nosuid và read-only mounts giải quyết bài toán khác

Một mount <code>noexec</code> có thể ngăn thực thi trực tiếp theo cơ chế OS, nhưng không nên xem nó là cách ngăn interpreter đọc source script dưới dạng dữ liệu rồi chạy logic trong shell. <code>nosuid</code> xử lý SUID/SGID semantics; read-only mount giúp chống sửa **qua mount đó**, nhưng các nguồn khác hay quyền deploy có thể vẫn thay nội dung phía dưới.

Chọn controls theo threat model; không nhầm một mount flag với kiểm tra chain of trust.

## 9. Symlink, hard link và TOCTOU: kiểm tra đúng nhưng dùng nhầm file

**TOCTOU** (Time Of Check To Time Of Use) xảy ra khi process kiểm tra một đối tượng ở thời điểm A, nhưng đến lúc mở/nạp ở thời điểm B, đối tượng path có thể đã thay đổi.

~~~mermaid
sequenceDiagram
    participant S as Script/Service
    participant F as File system
    participant W as Writer không đáng tin
    S->>F: Kiểm tra owner, mode, hash của path
    F-->>S: Trạng thái tại thời điểm A
    W->>F: Đổi nội dung hoặc entry/symlink nếu có quyền
    S->>F: Nạp path tại thời điểm B
    F-->>S: Có thể là đối tượng khác
~~~

### 9.1. Sai lầm phổ biến: kiểm tra rồi source

~~~bash
# ĐÂY LÀ MẪU TƯ DUY KHÔNG ĐỦ AN TOÀN:
# if test -f "$path"; then
#     . "$path"
# fi
~~~

<code>test -f</code> chỉ nói path khi đó trỏ tới regular file, không chứng minh người ghi được là đáng tin và không ngăn file bị thay trước khi source.

### 9.2. Hash không giải quyết race nếu dùng lại path

~~~bash
# Không coi đoạn pseudocode này là phương án TOCTOU-safe:
# sha256sum -- "$path"  # kiểm tra ở A
# . "$path"              # mở lại ở B
~~~

Nếu path có thể thay đổi giữa hai thời điểm, phép kiểm tra hash có thể áp lên bytes khác với bytes thực thi. Integrity verification phải được thiết kế gắn với **artifact được pin/khóa quyền, handle/open file hoặc release immutable** theo khả năng platform.

### 9.3. Hard link và inode có thể làm ảnh hưởng ownership logic

Hard links là nhiều directory entries cùng trỏ tới một inode trên filesystem hỗ trợ. Một người có quyền sửa bytes của inode qua một path hợp lệ có thể làm thay đổi nội dung thấy ở path khác. Các hạn chế hardlink/symlink bảo vệ của Linux có thể giảm rủi ro trong một số tình huống, nhưng không nên giả định chúng luôn bật/giống nhau.

Vì vậy, dùng <code>stat</code> hoặc <code>ls -l</code> chỉ là **quan sát trạng thái**, không phải bằng chứng toàn chuỗi code đã được xác minh.

### 9.4. Cấp quyền theo release immutable

Một thiết kế đáng tin hơn cho privileged script là:

- Code được build/review từ source đáng tin.
- Release artifact được xác minh trước khi publish.
- Files/directories thuộc owner và deployment principals được giới hạn.
- Job nạp bản release đã pin; writer ngoài trust boundary không thể thay đổi nó.
- Deploy dùng atomic replacement/rename trong **directory đã tin cậy** khi cần.
- Rollback chỉ về artifact đã được xác minh, không về bản không rõ nguồn.

Ngay cả atomic rename cũng không tự bảo vệ nếu user không đáng tin còn quyền replace entry. **Quyền đối với deployment directory** là một phần không thể thiếu.

## 10. Khi nào group-writable, user-writable hoặc world-writable là vấn đề?

Không phải mọi quyền ghi đều nguy hiểm như nhau. Hỏi ba câu:

1. **Writer nào được quyền sửa nguồn?** Có trust tương đương người có quyền phát hành code không?
2. **Consumer có thể làm gì?** Root, deployment credential, secret access, network/write access, service account?
3. **Nạp bằng cách nào?** Shell execution, module loading, data parser, command selection, template evaluation?

### 10.1. Ví dụ chấp nhận được trong môi trường phát triển

Một developer tự chạy script dưới tài khoản của chính họ trong workspace mà chỉ họ có quyền sửa. Đây là mô hình làm việc bình thường; file user-writable không tự chứng minh privilege escalation.

Tuy nhiên, nếu workspace nhận pull requests từ người chưa tin cậy và cùng user có deploy token/SSH agent, mức rủi ro cần đánh giá lại. Cùng UID không có nghĩa mọi nguồn code có cùng mức tin cậy về mặt quy trình.

### 10.2. Ví dụ nguy hiểm trong môi trường privileged

Một root-owned cron script tự động source file từ shared directory mà nhiều user ít quyền có thể sửa. Khi một người đó đổi source, job root có thể thực thi code ngoài ý muốn. Việc file source tên <code>settings</code> hay có mode 0644 ở path cuối không bù được directory writer nguy hiểm.

### 10.3. Không phân loại chỉ bằng một ký hiệu permission

**Group-writable** có thể phù hợp nếu group chỉ gồm release maintainers đáng tin và tài khoản consumer không ở trust tier cao hơn. **World-writable** ở script/config dùng cho quyền cao là dấu hiệu nghiêm trọng, nhưng sticky bit/ACL/namespace và ownership có thể làm tình huống kỹ thuật phức tạp hơn.

Mục tiêu là **đánh giá quyền hiệu lực và đường thay đổi nội dung**, không chạy một công thức <code>mode & 022 == 0</code> rồi tuyên bố hệ thống an toàn.
## 11. Bash và POSIX shell: source, dấu chấm và eval là các điểm nạp code

Trong Bash:

~~~bash
# Trong môi trường thử nghiệm, chỉ với file đã xác minh:
source ./trusted-settings.sh
. ./trusted-settings.sh
~~~

Hai cách viết nạp shell code vào **shell hiện tại**. POSIX sh hỗ trợ dấu <code>.</code>; từ <code>source</code> chủ yếu là Bash và một số shell khác. File không được chạy như một child process độc lập khi dot-source.

### 11.1. Source có thể đổi toàn bộ hành vi của shell caller

Ngoài biến cấu hình, file được source có thể:

- Đặt lại <code>PATH</code>, <code>IFS</code>, <code>CDPATH</code>, options và environment.
- Định nghĩa hoặc ghi đè functions, aliases và traps.
- Đổi cwd bằng <code>cd</code>.
- Gọi chương trình khác hoặc mở network connection.
- Đọc file/credentials mà shell caller có quyền.
- Ghi stdout, stderr và thay exit status của luồng thực thi.
- Gọi <code>return</code>, <code>exit</code> hoặc thay control flow trong những ngữ cảnh phù hợp.

Ví dụ vô hại để hiểu tác động:

~~~bash
# Đây chỉ là mô hình biến đổi state trong bài lab của người học.
# Nội dung file đã được tin cậy:
APP_MODE=check
PATH=/usr/bin:/bin
~~~

Nếu root shell source file đó, trạng thái môi trường root shell có thể đổi. Nếu file do người ít quyền sửa, hậu quả lớn hơn nhiều so với việc app chỉ đọc một chuỗi <code>APP_MODE</code>.

### 11.2. eval là phép biến dữ liệu thành code trực tiếp

~~~bash
# KHÔNG DÙNG với dữ liệu chưa tin cậy:
# eval "$config_line"
~~~

<code>eval</code> parse và thực thi nội dung của string như shell commands. Ngay cả khi string được double-quote ở lần mở rộng đầu, nó vẫn bị **parse lại** bởi <code>eval</code>. Điều này biến input thành cú pháp shell.

Tương tự với <code>bash -c "$user_input"</code> hay <code>sh -c "$config"</code>: chúng chỉ phù hợp với **code đã được kiểm soát**, không phải dữ liệu tùy ý từ file upload hoặc environment ngoài trust boundary.

### 11.3. Command substitution có thể chạy ngay khi source

Một line trông như shell assignment có thể chứa các expansions có ngữ nghĩa thực thi:

~~~bash
# Đây là ví dụ vô hại để đọc, KHÔNG lấy từ nguồn chưa tin:
# APP_MODE=$(printf 'check')
~~~

Trong Bash/POSIX shell, dấu <code>$(...)</code> biểu thị command substitution. Khi source file, phần bên trong được thực thi trước khi assignment hoàn tất. Do đó một “file chỉ có KEY=value” không an toàn nếu được hiểu bằng shell parser mà không kiểm soát nguồn.

### 11.4. Shell option không tự khóa source file

<code>set -euo pipefail</code> hỗ trợ error handling trong Bash, nhưng **không tạo sandbox** cho code được source. Quoting biến trong câu lệnh <code>source "$config_path"</code> giúp giữ path là một argument, **không xác minh nội dung hay owner**.

### 11.5. Không source “mọi file trong thư mục config”

Một vòng lặp tự source tất cả file theo glob trong directory writable bởi nhiều users khiến một file mới có thể được nạp mà không có review. Nguy hiểm không chỉ nằm ở bytes của file cũ mà cả **quyền tạo entry mới** trong directory.

Nếu thiết kế cần plugin loading, phải có whitelist, provenance, signature/version và ownership được kiểm soát, thay vì nạp dựa trên extension hoặc directory enumeration mù quáng.

## 12. Bash startup: BASH_ENV, ENV, .bashrc và profile cũng là nguồn code

Không phải chỉ những dòng <code>source</code> xuất hiện trong script mới có thể nạp code. Shell có **startup behavior** và đường dẫn file tự đọc theo chế độ khởi chạy.

### 12.1. BASH_ENV đối với Bash không tương tác

Theo hành vi Bash phổ biến, khi bắt đầu noninteractive shell, Bash có thể đọc file được chỉ định qua biến <code>BASH_ENV</code>. Ví dụ tư duy:

~~~text
Runner đặt environment
    |
    +-- BASH_ENV trỏ tới một script
    |
    +-- Bash noninteractive startup
            |
            +-- Có thể đọc script BASH_ENV trước logic chính
~~~

Nếu một attacker kiểm soát environment của privileged launcher hoặc file được <code>BASH_ENV</code> trỏ tới, shell startup có thể nạp code sớm hơn cả dòng đầu tiên trong script nghiệp vụ.

**Không có nghĩa mọi cách gọi Bash đều đọc BASH_ENV:** privileged invocation, flags, mode, shell versions và startup semantics có các ngoại lệ. Với job đặc quyền, kiểm tra chính launcher và không chấp nhận environment chưa được quản trị từ nguồn ít tin cậy.

### 12.2. ENV và login/interactive shells

Nhiều shells như POSIX sh interactive/ksh có cơ chế liên quan <code>ENV</code>; Bash login/interactive shells có quy tắc riêng về <code>/etc/profile</code>, <code>~/.bash_profile</code>, <code>~/.profile</code> và <code>~/.bashrc</code> theo mode.

Không tự cho rằng <code>~/.bashrc</code> luôn được đọc trong CI, hoặc <code>bash -lc</code> luôn bỏ qua tất cả interactive code. Shell startup files là **code sources**; quyền sửa chúng phải phù hợp với process nạp.

### 12.3. Một profile writable sai có thể trở thành điểm nối leo quyền

Nếu một privileged process sử dụng profile của một account khác, hoặc file profile/root startup có ACL/writable parent không phù hợp, code trong profile có thể chạy với quyền consumer khi phiên mới được tạo.

Giải pháp lâu dài là **tách quyền và startup contract**, không thêm thủ thuật skip profile mù quáng. <code>--noprofile</code>, <code>--norc</code> hoặc <code>-NoProfile</code> có thể giảm một số nguồn startup, nhưng không xác minh mọi dependency còn lại.

### 12.4. CDPATH, PATH, IFS và các biến ảnh hưởng diễn giải

Một environment variable có thể không chứa code nhưng thay behavior của shell: <code>PATH</code> quyết định executable nào được chọn; <code>CDPATH</code> ảnh hưởng cách <code>cd</code> tìm directory trong những trường hợp; <code>IFS</code> ảnh hưởng word splitting; locale có thể thay parsing/collation.

Không tiếp nhận toàn bộ environment từ một source có quyền ghi không phù hợp chỉ vì nó không có file <code>.sh</code>.

## 13. Bash: đọc cấu hình như dữ liệu có schema

Với các key đơn giản như <code>APP_MODE</code> và <code>RETRIES</code>, không nhất thiết phải source file. Một loader chỉ đọc text và validate giá trị có thể giảm ranh giới code execution đáng kể.

### 13.1. Hợp đồng file

~~~text
APP_MODE=check
RETRIES=3
~~~

Quy định:

- UTF-8/ASCII text không có BOM nếu parser yêu cầu.
- Một cặp <code>KEY=value</code> trên mỗi dòng; không có shell quoting/expansion.
- Chỉ cho phép hai keys.
- <code>APP_MODE</code> thuộc <code>check</code>, <code>report</code>.
- <code>RETRIES</code> là số nguyên từ 1 đến 5.
- Duplicate keys bị từ chối.
- Unknown keys hoặc ký tự không phù hợp bị từ chối.
- Path/provenance của file còn được kiểm tra riêng trước deploy.

### 13.2. Parser Bash minh họa (không dùng eval/source)

~~~bash
#!/usr/bin/env bash

load_config() {
    local config_file=$1
    local line key value
    local seen_mode=0
    local seen_retries=0

    APP_MODE=''
    RETRIES=''

    [[ -f $config_file && -r $config_file ]] || return 2

    while IFS= read -r line || [[ -n $line ]]; do
        [[ -z $line || $line == \#* ]] && continue

        # Chỉ chấp nhận đúng một key hợp lệ trước dấu =.
        [[ $line == *=* ]] || return 2
        key=${line%%=*}
        value=${line#*=}

        case $key in
            APP_MODE)
                (( seen_mode == 0 )) || return 2
                [[ $value == check || $value == report ]] || return 2
                APP_MODE=$value
                seen_mode=1
                ;;
            RETRIES)
                (( seen_retries == 0 )) || return 2
                [[ $value =~ ^[1-5]$ ]] || return 2
                RETRIES=$value
                seen_retries=1
                ;;
            *)
                return 2
                ;;
        esac
    done < "$config_file"

    (( seen_mode == 1 && seen_retries == 1 ))
}

if (( $# != 1 )); then
    printf 'Usage: %s CONFIG_FILE\n' "$0" >&2
    exit 2
fi

if ! load_config "$1"; then
    printf 'Invalid or unreadable configuration\n' >&2
    exit 2
fi

printf 'Validated mode=%s, retries=%s\n' "$APP_MODE" "$RETRIES"
~~~

**Điểm khác biệt:** parser lấy text bằng <code>read -r</code>, tách tại dấu bằng đầu tiên, chọn keys bằng <code>case</code>, validate values và **không yêu cầu shell parse nội dung file thành code**. Dấu <code>$(...)</code> nằm trong một value sẽ chỉ là text và không được thực thi; nhưng vì value không nằm trong allowlist hợp lệ, ví dụ sẽ trả lỗi.

**Cần cải tiến trong ứng dụng thật:** đoạn minh họa mới kiểm tra số arguments, chưa áp strict source size/line limits, BOM/CRLF, Unicode normalization, symlink races, safe path resolution hay rollback state nếu parser fail giữa chừng. Với các hệ thống quan trọng, parser chuẩn của runtime + schema validation + file provenance là lựa chọn dễ bảo trì hơn.

### 13.3. Data-only không sửa được quyền sai

Parser có schema giúp không thực thi shell code từ file. Nhưng nếu user không tin có thể đổi <code>APP_MODE=report</code> thành <code>APP_MODE=check</code>, họ vẫn có thể thay **hành vi nghiệp vụ**. Tùy mức độ tác động, file cần được bảo vệ khỏi unauthorized modification, version control và audit.

### 13.4. Không cấp quyền chỉ dựa trên giá trị config

Một config file có key <code>RUN_AS=root</code> không phải lệnh cấp quyền. Process không nên tự nâng privilege chỉ vì một giá trị text; quyền cần do OS/policy và launcher quản lý.

## 14. PATH: nạp executable bằng tên cũng là một dạng trust boundary

Dù script không <code>source</code> file nào, nó có thể gọi:

~~~bash
# Dùng để phân tích, không chạy khi tool path chưa rõ:
# backup-tool --verify
~~~

Shell phải tìm <code>backup-tool</code> theo PATH và command resolution. Nếu một thư mục được tìm **trước** đường dẫn chứa executable tin cậy là writable bởi user ít tin, tên command có thể resolve sang một executable khác.

### 14.1. Ví dụ path order

~~~text
PATH=/home/build/tmp-tools:/usr/local/sbin:/usr/bin:/bin
      ^^^^^^^^^^^^^^^^^^^^^
      thư mục cần xem ai được ghi
~~~

Nếu một privileged job sử dụng PATH như vậy, người được ghi <code>/home/build/tmp-tools</code> có thể có khả năng ảnh hưởng executable selection của job.

Không chạy <code>which</code> hoặc <code>command -v</code> rồi coi path là đáng tin: hai lệnh chỉ quan sát command resolution tại thời điểm đó. Kiểm tra owner/ACL/parent directories và artifact provenance mới đầy đủ.

### 14.2. Thư mục rỗng trong PATH

Tùy shell/OS, empty PATH entry có thể có ý nghĩa **current working directory**; nếu job chạy ở directory ít tin cậy, đó là một điểm yếu. Tránh <code>PATH=:/usr/bin</code> hoặc <code>PATH=/usr/bin:</code> trong privileged automation khi không có mục đích rõ.

### 14.3. Sudo và environment filtering

Sudoers có thể có <code>secure_path</code>/<code>env_reset</code>, làm PATH trong privileged command khác shell caller. Không coi đó là bằng chứng scripts an toàn toàn diện: service có thể vẫn source file xấu, launcher khác bỏ qua sudo policy hoặc executable có absolute path nằm ở directory không đáng tin.

Với job quyền cao, pin absolute executable paths đáng tin và tránh PATH được đưa vào từ nguồn ít tin cậy. Dù vậy, **absolute path không tự giải quyết file replacement trong writable directory**.

### 14.4. Shell functions, aliases và command hashing

Bash có functions, aliases trong những mode nhất định và command hash table; PowerShell có alias/function/module resolution riêng. Một command name có thể không trỏ tới external program mà người viết tưởng.

Kiểm tra <code>type -a</code> trong Bash hoặc <code>Get-Command -All</code> trong PowerShell để hiểu shell sẽ gọi gì. Khi giảm rủi ro, có thể dùng program absolute path được pin và tránh nhận functions/aliases từ startup code chưa tin.

## 15. Environment files: hệ thống nào cũng hiểu giống shell sao?

Tên file <code>.env</code> hoặc <code>EnvironmentFile</code> dễ gây nhầm lẫn. Một số frameworks có **dotenv parsers** đọc các cặp key-value theo grammar riêng; systemd <code>EnvironmentFile=</code> có cú pháp assignment riêng; shell <code>source</code> thì thực thi code Bash/sh.

| Cơ chế | Nội dung file được hiểu như | Hệ quả |
| --- | --- | --- |
| Bash <code>. file</code> | Shell code | Có thể thực thi lệnh/expansion |
| PowerShell dot-source .ps1 | PowerShell code | Có thể thực thi lệnh trong caller scope |
| systemd <code>EnvironmentFile=</code> | Environment assignments theo grammar systemd | Không phải POSIX shell script parser |
| dotenv parser của app | Key/value theo grammar thư viện | Không mặc định chạy shell code |
| JSON parser thông thường | Typed data | Không tự chạy shell code |
| PowerShell data file restricted import | Dữ liệu PowerShell ở subset được hỗ trợ | Cần xem grammar và cách sử dụng fields |

### 15.1. Không dùng source thay cho parser chính thức

Một environment file có dấu nháy, khoảng trắng hoặc ký tự dollar có thể được systemd/dotenv parser hiểu khác shell. Nếu script chạy bằng <code>source</code>, nó có thể **thực thi expansions** hoặc đọc sai dữ liệu.

Chọn một grammar rõ, validate schema và giữ cùng parser cho test/deploy. Không viết cấu hình “đọc được bằng mọi công cụ” chỉ dựa vào một vài ví dụ đơn giản.

### 15.2. EnvironmentFile vẫn có thể điều khiển app nguy hiểm

Dù systemd không chạy shell code khi parse <code>EnvironmentFile</code>, giá trị có thể thay endpoint, PATH, HOME, library search path hoặc arguments nếu app/service dùng chúng. Nếu file được writable bởi user ít tin nhưng service chạy quyền lớn, đó vẫn có thể là cấu hình rủi ro.

### 15.3. Secrets ở environment files cần chính sách riêng

Một secret file có thể cần mode 0600 và owner theo service identity, hoặc tốt hơn dùng credential provider/secret store của nền tảng. Không đưa secrets vào log, shell tracing hoặc environment dump để “debug”.

Một file có quyền đọc hạn chế nhưng **quyền sửa quá rộng** vẫn có thể bị dùng để thay credential/endpoint/đích truyền dữ liệu.
## 16. PowerShell: dot-sourcing, Invoke-Expression và Import-Module cũng là code loading

Trong PowerShell, dấu chấm trước path có thể dot-source một script:

~~~powershell
# Chỉ minh họa với file script đã được review và tin cậy:
. 'C:\ProgramData\ExampleApp\scripts\settings.ps1'
~~~

Khác với việc đọc JSON, hành động dot-source thực thi PowerShell statements trong scope của caller. Nếu source file có quyền sửa không phù hợp, consumer có thể bị thay behavior.

### 16.1. Điểm khác nhau giữa dot-source và gọi script

~~~powershell
# Hai lời gọi có scope khác nhau:
# .  '.\trusted.ps1'  # dot-source vào scope hiện tại
# &  '.\trusted.ps1'  # gọi script theo scope thực thi phù hợp
~~~

Ký hiệu <code>&</code> (call operator) thường chạy script trong script scope thay vì dot-source. Điều này có thể hạn chế rò biến/functions ra caller, nhưng **không tạo sandbox bảo mật**: script vẫn có quyền filesystem/network/process của account đang chạy.

Nếu file được thay bởi writer ít tin, cả hai đều có rủi ro. Không coi “dùng & thay .” là biện pháp đầy đủ cho trust boundary.

### 16.2. Invoke-Expression cũng biến text thành mã

~~~powershell
# KHÔNG DÙNG với dữ liệu chưa tin cậy:
# Invoke-Expression $configContent
~~~

<code>Invoke-Expression</code> parse text như PowerShell commands. Nếu text được đọc từ file upload, output command hay config của bên không đáng tin, đây là dạng **code injection**.

Cách giảm rủi ro là **gọi executable/cmdlet cụ thể với parameters** hoặc parse dữ liệu bằng parser có schema. Quote string trước khi đưa vào <code>Invoke-Expression</code> không bảo đảm mọi parser/expansion layer được bảo vệ.

### 16.3. Import-Module có thể chạy initialization code

~~~powershell
# Đây là phép kiểm tra command tồn tại, không import code:
Get-Command Import-Module
~~~

PowerShell module có thể là script module <code>.psm1</code>, binary module DLL hoặc module manifest điều phối thêm modules/scripts. <code>Import-Module</code> có thể thực hiện initialization, chạy code module và nạp dependencies.

Nếu thư mục module searchable bằng <code>PSModulePath</code> writable bởi chủ thể ít tin, một privileged process gọi <code>Import-Module SomeName</code> có thể bị ảnh hưởng bởi **module shadowing/replacement**.

### 16.4. Đừng tự thực thi config dưới dạng .ps1 vì “dễ viết”

Nếu mục tiêu chỉ là cấu hình:

~~~powershell
# Chỉ minh họa các giá trị cố định:
$Mode = 'check'
$Retries = 3
~~~

thì không cần thiết phải cho configuration file khả năng gọi PowerShell commands. Chọn JSON hoặc PowerShell data file theo schema và policy phù hợp, với quyền write rõ ràng.

## 17. PowerShell profiles, PSModulePath và module auto-loading

Một PowerShell process có thể đọc profile scripts ở startup theo user/host/scope và có thể tự load module khi một command được gọi. Những cơ chế này là **đường nạp code gián tiếp**, đôi khi không xuất hiện trong script nghiệp vụ.

### 17.1. Kiểm tra profile paths trong process thực

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

Các paths có thể khác giữa Windows PowerShell 5.1 và PowerShell 7.x. Một profile có thể chưa tồn tại; đường dẫn xuất hiện không có nghĩa file đã được nạp.

Để đánh giá bảo mật, hỏi **ai được sửa profile files và từng parent directory**, process chạy dưới identity nào và profile có được phép đưa lệnh vào automation không.

### 17.2. -NoProfile giảm nguồn nạp nhưng không phải sandbox

~~~powershell
# Minh họa launcher noninteractive, chỉ chạy script đã được phê duyệt.
# pwsh -NoProfile -NonInteractive -File ./approved-job.ps1
~~~

<code>-NoProfile</code> bỏ profile startup theo cơ chế PowerShell. Nhưng process vẫn có inherited environment, PATH, module paths, autoloading behavior và các APIs có thể đọc những file khác. Nó không tự đảm bảo script đích hoặc modules đáng tin.

### 17.3. Quan sát module paths

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

Đây là metadata inspection, không phải module import. Nếu privileged process có PSModulePath trỏ tới user-writable folders khác trust tier, cần phân tích module resolution và code provenance. Trong Windows PowerShell/PowerShell 7, những default module paths khác nhau; không suy từ một máy sang mọi job.

### 17.4. Auto-loading và tên command

PowerShell có thể tự import module khi một command name được resolve. Nếu module đến từ path có quyền ghi không phù hợp, lệnh như <code>Some-ApprovedCommand</code> có thể dẫn tới nạp code ngoài dự kiến.

Không chỉ kiểm tra script file mà bỏ qua **module name lookup, profiles, formatting/type configuration và các dependencies**. Các tài nguyên liên quan cũng cần được coi như phần của code deployment.

### 17.5. Những điều nên ưu tiên

- Pin versions và paths của modules được quản trị.
- Tách job có quyền cao khỏi user-writable PSModulePath.
- Không dùng folders tải xuống hoặc workspace PR chưa tin làm nguồn module của privileged jobs.
- Đánh giá quyền inherited ACL và reparse points trong chain.
- Không tự import các modules đáng ngờ chỉ để kiểm thử xem có độc hại không; quan sát metadata, review artifacts và điều tra ở môi trường cô lập.

## 18. PowerShell data files và JSON: dữ liệu có cấu trúc vẫn cần bảo vệ

PowerShell hỗ trợ <code>.psd1</code> data file với cú pháp dạng hashtable, và <code>Import-PowerShellDataFile</code> có những hạn chế nhằm chỉ đọc subset data-language được hỗ trợ, thay vì chạy tùy ý toàn bộ PowerShell statements như dot-source script.

### 18.1. Không đồng nhất ba cách đọc .psd1

~~~powershell
# Các cách có semantics khác nhau:
# . '.\settings.psd1'                        # Dot-source: code loading
# Import-PowerShellDataFile -LiteralPath ... # Data-file import có ràng buộc
# Import-Module '.\SomeModule.psd1'          # Module manifest import có thể nạp code
~~~

Một module manifest <code>.psd1</code> có thể chỉ định <code>RootModule</code>, <code>NestedModules</code>, <code>ScriptsToProcess</code> hoặc những dependencies khác theo cấu trúc hợp lệ. **Import-Module không phải data parser vô hại.**

### 18.2. JSON với schema chặt là lựa chọn dễ trao đổi đa nền tảng

Một file dữ liệu:

~~~json
{
  "Mode": "check",
  "Retries": 3
}
~~~

Có thể được đọc bằng parser JSON. File này không tự thực thi PowerShell code vì có đuôi <code>.json</code>; tuy nhiên **application phải không dùng giá trị làm command text** qua <code>Invoke-Expression</code>, <code>Start-Process</code> với path tùy ý hoặc gọi scripts dựa trên path chưa tin.

### 18.3. Parser mẫu trên PowerShell

~~~powershell
param(
    [string] $ConfigPath
)

if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
    [Console]::Error.WriteLine('Missing -ConfigPath')
    exit 2
}

try {
    # Dùng parser và decoder rõ; ví dụ nhỏ, không nạp file lớn.
    $fullPath = (Resolve-Path -LiteralPath $ConfigPath -ErrorAction Stop).ProviderPath
    $utf8 = New-Object System.Text.UTF8Encoding($false, $true)
    $json = [IO.File]::ReadAllText($fullPath, $utf8)
    $cfg = ConvertFrom-Json -InputObject $json -ErrorAction Stop

    $names = @($cfg.PSObject.Properties.Name)
    foreach ($name in $names) {
        if ($name -notin @('Mode', 'Retries')) {
            throw 'Unknown configuration field'
        }
    }

    if ($names.Count -ne 2) {
        throw 'Missing required configuration field'
    }

    if ($cfg.Mode -notin @('check', 'report')) {
        throw 'Invalid Mode'
    }

    # Minimal demo; production phải xác minh kiểu JSON trước khi cast.
    $retryCount = [int]$cfg.Retries
    if ($retryCount -lt 1 -or $retryCount -gt 5) {
        throw 'Retries must be in range 1..5'
    }

    [pscustomobject]@{
        Mode = $cfg.Mode
        Retries = $retryCount
    } | ConvertTo-Json -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Invalid or unreadable configuration')
    exit 2
}
~~~

**Điểm tốt:** chỉ parse JSON, kiểm tra allowlist fields và values, không chạy text config qua PowerShell parser. Nhưng đây là demo, không phải security-complete loader:

- Một JSON input có duplicate property names hoặc case variants có thể bị parser normalize theo phiên bản/cách tạo object; schema strict cần parser xử lý duplicates và định dạng theo contract.
- Cast <code>[int]</code> có thể chấp nhận giá trị dạng chuỗi; production nên đòi kiểu số JSON cụ thể trước conversion.
- File lớn có thể tiêu thụ quá nhiều bộ nhớ; áp size/depth limits.
- Symbolic links/reparse points và TOCTOU cần xử lý ở file-opening/deployment boundary.
- Một JSON hợp lệ về cú pháp vẫn có thể điều khiển nghiệp vụ nếu writer không đáng tin.

### 18.4. Data files cần protection theo mức độ ảnh hưởng

Một config chỉ quyết định màu terminal không đòi quyền giống config thay database endpoint hoặc credentials. Nếu file có thể thay đường dẫn xóa, module source hoặc URL nhận dữ liệu, write permissions của nó phải phù hợp với **quyền quyết định hành vi đó**.

## 19. Windows ACL: kiểm tra quyền hiệu lực, không chỉ thuộc tính ReadOnly

Trên NTFS, rights thường được biểu diễn qua **security descriptors, owners, DACL entries, inheritance** và group memberships; trên network share còn có **share permissions** phối hợp với filesystem ACL.

### 19.1. ReadOnly file attribute không phải security boundary

Một file có Windows ReadOnly attribute vẫn có thể bị thay bởi account có quyền phù hợp để thay đổi attribute, ghi file hoặc thay directory entry. NTFS DACL mới là một phần quan trọng để kiểm soát effective access.

Đừng thấy checkbox “Read-only” trong file properties rồi kết luận không ai sửa được script.

### 19.2. Những rights cần xem

- Read/ReadAndExecute đối với principal nạp file.
- Write/Modify/FullControl của những principals không đáng tin.
- Delete/DeleteSubdirectoriesAndFiles khi đánh giá khả năng thay directory entries.
- WriteDac/ChangePermissions, TakeOwnership và owner control theo policy.
- Inherited ACEs từ parent directory.
- Quyền trên share nếu dùng UNC/network path.
- Reparse points/junctions/symlinks dẫn tới target khác.

Một NTFS ACL có **Allow/Deny ACEs, group membership và inheritance**. Đọc một dòng “Users: Read” chưa đủ xác định effective access khi nhiều rules chồng lấn.

### 19.3. Kiểm tra read-only trong PowerShell

~~~powershell
# Chỉ đọc ACL, thay path bằng file thuộc phạm vi được cấp.
$path = 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
Get-Item -LiteralPath $path -Force
Get-Acl -LiteralPath $path |
    Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

Cần kiểm tra parent directory ACLs tương tự. <code>Get-Acl</code> cung cấp các rules, không tự tính **mọi effective permissions** của một user cụ thể khi có deny/allow, nested groups, token privileges hoặc share rights.

### 19.4. icacls để quan sát ACL

~~~powershell
# Chỉ đọc ACL; không dùng /grant hoặc /reset trong bài lab:
icacls 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
icacls 'C:\ProgramData\ExampleApp\scripts'
~~~

<code>icacls</code> có thể hiện inherited entries, Modify/Full control và danh tính group. Nhưng interpretation còn phụ thuộc SID/group membership và token của process thực. Không tự chạy <code>icacls /grant Everyone:(F)</code> để kiểm tra; điều đó làm hệ thống yếu đi.

### 19.5. C:\ProgramData không tự an toàn cho mọi file

<code>C:\ProgramData</code> thường dùng làm nơi ứng dụng lưu data, nhưng subdirectory ACLs do installer, tổ chức hoặc người vận hành quyết định. Một service chạy administrator hoặc SYSTEM mà load .ps1 từ subfolder writable bởi Standard Users có thể gặp rủi ro nghiêm trọng.

Điểm cần kiểm tra là **quyền sửa thực sự của folder và file được nạp**, không phải tên thư mục nghe có vẻ hệ thống.

## 20. CMD/batch và Windows executable search order

Trong CMD, batch files có thể nạp/run command khác qua <code>call</code>, gọi <code>.cmd</code>/<code>.bat</code> hoặc executables có tên không có path. Một job scheduled được khởi chạy với quyền cao nhưng dùng tên command từ location writable sai có thể bị thay behavior.

### 20.1. CMD parser không tạo trust

~~~bat
@echo off
rem Minh họa ý tưởng, KHÔNG chạy file chưa được tin cậy:
rem call C:\ProgramData\ExampleApp\config\prepare.cmd
~~~

Dù đường dẫn được quote đúng theo CMD, file <code>prepare.cmd</code> vẫn là **batch source code**. Quote giúp giữ path với spaces, không xác minh owner, ACL, source integrity hoặc sự cho phép của writer.

### 20.2. PATH/PATHEXT và current directory

Trên Windows, command resolution có thể xét PATH, extensions trong PATHEXT và các quy tắc lookup của caller/Win32 API. Một tên như <code>tool</code> có thể trỏ tới <code>tool.exe</code>, <code>tool.cmd</code> hoặc file khác tùy search rules.

Khi thao tác với privileged jobs, ưu tiên **đúng executable path đã được xác minh**, không đặt script directory writable bởi untrusted user vào PATH hoặc sử dụng cwd không được kiểm soát làm nguồn tìm commands.

### 20.3. CMD AutoRun và startup behaviors

CMD có những cơ chế startup, bao gồm các thiết lập AutoRun trong một số môi trường Windows. Một process mới có thể nhận behavior ngoài script nếu launcher/context cho phép.

Với automation, một số cách gọi dùng <code>cmd.exe /d</code> để bỏ AutoRun commands theo behavior của CMD. Tuy nhiên điều đó **không kiểm chứng code chính hoặc tất cả dependencies** và không nên thay đánh giá ACL/provenance.

### 20.4. Không sửa ACL để giải quyết command not found

Nếu một scheduled job không tìm thấy tool, hãy xác định executable path, user token, cwd và PATH thật. Cấp FullControl cho Everyone vào thư mục chứa tool chỉ để job chạy là biến lỗi cấu hình thành nguy cơ security.

## 21. Windows PowerShell execution policy, MOTW và chữ ký

### 21.1. ExecutionPolicy không phải sandbox

Windows PowerShell và PowerShell 7 trên Windows có những cơ chế liên quan execution policy. Nó ảnh hưởng cách scripts được cho phép chạy theo scope, signature/source policy, nhưng **không phải một security boundary tuyệt đối thay OS authorization**.

Đừng dùng <code>-ExecutionPolicy Bypass</code> hay chỉnh toàn máy sang Unrestricted như phương án mặc định khi loader gặp file bị chặn. Nếu một file được tạo từ nguồn không tin, bypass policy có thể làm mất một lớp kiểm soát mà không giải quyết ACL/provenance.

### 21.2. MOTW và chữ ký cần được hiểu đúng

Một file được tải từ Internet có thể mang Mark-of-the-Web/Zone.Identifier trên Windows, ảnh hưởng execution policy và những cảnh báo. Xóa dấu này không biến file thành code an toàn.

Authenticode/signature verification có thể giúp xác thực publisher và integrity khi được kiểm tra theo policy tin cậy, nhưng một signature hợp lệ **không bảo đảm logic không nguy hiểm**; trusted signer cũng có thể bị lộ khóa hoặc phát hành bản lỗi.

### 21.3. Kết hợp trust và access control

Một quy trình quản trị tốt có thể yêu cầu:

1. Code được review, build từ nguồn tin cậy.
2. Artifact có provenance/version và checksum/signature khi phù hợp.
3. Chính sách chạy kiểm tra signer/trust tại boundary.
4. File/deployment directories không writable bởi writer thấp quyền.
5. Mọi dependencies được pin/kiểm soát.
6. Có audit, rollback và incident response.

Không coi **chữ ký** là lý do cho phép tài khoản ít tin sửa file active giữa lúc kiểm tra và thực thi.

### 21.4. Không dùng thuộc tính file để thay owner/ACL review

File extension, ReadOnly attribute, MOTW, signature và access rights là những khái niệm khác nhau. Trong một vụ việc, cần ghi nhận chúng riêng thay vì chỉ đánh dấu file là “có vẻ an toàn” vì một cờ UI.

## 22. Cron, systemd và service root: đừng biến writable config thành root code

Một root-owned cron job hoặc service có thể cần chạy định kỳ với những quyền mà người dùng bình thường không có. Nếu job đọc shell source file từ nơi người dùng bình thường có quyền Modify, ranh giới đặc quyền bị phá vỡ về mặt thiết kế.

### 22.1. Ví dụ cron đọc cấu hình sai ranh giới

~~~text
Root cron/service:
  /usr/local/libexec/backup-runner
      |
      +-- source /srv/shared/backup-job.env

Shared directory:
  /srv/shared/  writable bởi nhóm không duy trì job
~~~

Dù <code>backup-job.env</code> có vẻ chỉ chứa các biến, source là code execution. Nếu file hoặc parent directory thay được, root job có thể chạy code không được root maintainer duyệt.

**Không dùng lệnh mô phỏng khai thác trên máy thật.** Khi rà soát, cần chứng minh ai có quyền ghi và nguồn file có bị thay đổi ngoài pipeline deploy được duyệt.

### 22.2. Chỉ định nguồn code và nguồn data riêng

Một cấu trúc dễ kiểm soát hơn:

~~~text
/usr/local/libexec/backup-runner    trusted code, restricted write
/etc/example/backup.json           validated data, restricted write
/var/lib/example/                   job-owned mutable state
/var/log/example/                   job logs, controlled permissions
~~~

Không phải mọi thư mục ở ví dụ đều phù hợp mọi distribution hoặc service; cấu trúc minh họa **phân tách code/config/state/log**. Quyền của từng directory cần dựa trên account, scope và OS policy.

### 22.3. systemd EnvironmentFile không phải shell source

Ví dụ unit concept:

~~~ini
# PSEUDOCODE CHO ĐÁNH GIÁ; không triển khai unit production ở bài này.
[Service]
User=example-worker
ExecStart=/usr/local/libexec/example-worker
EnvironmentFile=/etc/example/worker.env
~~~

<code>EnvironmentFile</code> được systemd parse theo grammar riêng, không phải Bash tự source file. Điều này giảm một dạng source-code injection trực tiếp, nhưng file vẫn có thể điều khiển endpoints, flags, PATH hoặc giá trị khác mà service tiêu thụ.

Nếu environment file có thể bị chỉnh bởi user không được phép điều khiển worker, đây vẫn là **integrity problem**. File không nên được chỉnh từ bất kỳ bước user-facing nào mà không có validation và authorization.

### 22.4. Privilege separation làm giảm hậu quả khi sơ suất

Không chạy root chỉ vì scheduler hỗ trợ. Dùng service account chuyên biệt, hạn chế read/write paths, giới hạn credentials, filesystem sandboxing và capability scope theo nền tảng. Cần tránh nhầm rằng **ít quyền hơn là lý do cho phép nạp code chưa tin**; nó chỉ hạn chế blast radius, không biến code lạ thành an toàn.

### 22.5. Sudoers, shell startup và command path là cùng một bài toán trust

Nếu sudo policy cấp quyền chạy một script cụ thể, mọi config/source/module mà script nạp cũng là phần **effective privileged program**. Một sudoers rule giới hạn đường dẫn executable không đủ khi executable đó source file untrusted hoặc gọi command từ PATH writable.

Khi đánh giá sudo/privileged command, review **dependency chain**: scripts, configs, modules, helper executables, environment, working directory và dữ liệu mà command dùng.

## 23. CI/CD: code từ pull request có thể không cùng mức tin cậy với deployment secrets

Một CI pipeline thường làm:

~~~text
Checkout repository
  -> Install dependencies
  -> Run build scripts/tests
  -> Package artifact
  -> Deploy
~~~

Repository code, dependencies và build artifacts có thể do **người đóng góp với quyền khác nhau** thay đổi. Nếu một job có deploy secrets hoặc quyền publish nạp script từ pull request chưa được tin, nguy cơ không chỉ là build thất bại mà còn là **chạy code với credential/permissions của CI runner**.

### 23.1. Không cho cùng job vừa chạy untrusted code vừa có privileged credentials

Một mô hình giảm rủi ro:

~~~mermaid
flowchart TD
    A["Untrusted pull request changes"] --> B["CI validation/build với quyền tối thiểu"]
    B --> C["Artifacts được kiểm tra provenance và policy"]
    C --> D{"Review/approval + release trust?"}
    D -->|Không| E["Không cung cấp deployment secrets"]
    D -->|Có| F["Trusted release/deploy job cô lập"]
    F --> G["Deploy artifact đã pin + audit"]
~~~

Điểm cốt lõi: **giới hạn quyền trước khi chạy code chưa tin**, không trông đợi sanitization của logs để bảo vệ secrets sau khi code đã được thực thi.

### 23.2. Scripts nằm trong repo có thể thay trực tiếp bởi PR

Nếu CI chạy <code>./scripts/deploy.sh</code> từ nhánh PR có quyền ghi vào file đó, mà step này lại có token production, đó là một trust-boundary problem. Tên file <code>deploy.sh</code> và việc nó tồn tại trong Git không tự chứng minh source đã được duyệt.

Thiết kế đúng phải xác định **commit/ref được trust**, chỗ code được checkout, workflow permissions và cách deploy job lấy script/artefact. Không tự đặt secrets vào step chỉ vì job YAML có nhãn “secure”.

### 23.3. Artifact từ job ít quyền cũng là nguồn ít tin

Ngay cả khi deploy script đến từ nhánh protected, nó có thể tải một build artifact do untrusted job tạo. Nếu artifact được dùng như **script/module/executable** mà không có verification và policy phân tách, privileged deploy stage vẫn có thể bị ảnh hưởng.

Kiểm tra artifact provenance, hash/signature được gắn với build đáng tin, version và đường vận chuyển; không nhầm “artifact file có checksum” với “artifact đến từ nguồn được tin cậy”. Checksum tính bởi chính job không tin không thể tự tạo ra trust độc lập.

### 23.4. CI caches và shared workspace

Caches, temp directories và self-hosted runner workspace có thể chứa files từ những lần chạy trước. Cần biết:

- Ai có thể ghi/khôi phục cache?
- Cùng runner có nhận jobs từ nhánh/tenant khác không?
- PATH/PSModulePath có tìm trong cache/workspace không?
- Cleanup/reset giữa jobs có thực sự cô lập không?
- Module/npm/python/plugin load có làm phát sinh code execution không?

Một privileged deploy job không nên nạp scripts/modules trực tiếp từ shared cache writable bởi jobs ít quyền.

### 23.5. Workflow code cũng là source

Bản thân CI workflow config có thể chỉ ra command cần chạy, container image, action/plugin và secret usage. Quyền sửa nó phải được review ngang mức ảnh hưởng của pipeline. **Config text không phải shell script** vẫn có thể điều khiển việc chọn lệnh/runner và cấp quyền.

## 24. Remote servers, SSH và network shares: nguồn không nằm trên máy chạy vẫn cần trust

Nhiều hệ thống triển khai script từ remote checkout, shared NFS/SMB folder hoặc SSH file transfer.

### 24.1. Không source file lấy từ network mà chưa xác minh

~~~bash
# KHÔNG DÙNG làm mẫu triển khai:
# curl https://unverified.example/script.sh | bash
~~~

Mô hình “tải text rồi gửi trực tiếp vào interpreter” đưa code từ nguồn network vào process ngay lập tức, thường không có bước review/verification. TLS giúp bảo vệ kênh tới server theo trust của certificate, **không chứng minh nội dung server cung cấp đã được phê duyệt**.

Ưu tiên lấy artifact qua hệ phân phối được quản lý, xác minh provenance/version/integrity, review script, chạy dưới quyền tối thiểu và có rollback.

### 24.2. SFTP/SSH chỉ bảo vệ một phần chuỗi cung ứng

SSH/SFTP có thể xác minh host identity và truyền dữ liệu trong kênh được bảo vệ, nhưng file ở server **vẫn có thể writable bởi sai chủ thể**. Một khóa SSH hợp lệ cũng không đảm bảo file cuối thuộc đúng release.

Đừng coi “file được copy từ server đã được xác thực” là bằng chứng content integrity nếu quá trình tạo/ghi artifact ở server chưa được kiểm soát.

### 24.3. SMB/UNC share và NTFS ACL

Một script được chạy bởi Windows Task Scheduler từ:

~~~text
\\fileserver\SharedTools\Scripts\Nightly.ps1
~~~

cần kiểm tra **share permissions, NTFS ACL ở server, folder chain, account token và quyền của người dùng khác trên share**. Nếu nhiều người có quyền Modify nhưng task chạy bằng tài khoản có credentials quan trọng, ranh giới tin cậy có thể không phù hợp.

### 24.4. Network filesystem có semantics khác local disk

NFS/SMB có ACL, caching, symlink/reparse, permission mapping và replacement behavior khác tùy cấu hình. Một phép kiểm tra path hoặc hash trên client có thể không phản ánh mọi race/consistency issue trong phân phối.

Với privileged jobs, prefer artifact local immutable/pinned được xác minh và không cho untrusted writers sửa release sau validation, theo kiến trúc được phép.

### 24.5. Remote PATH và user identity khác local

Khi SSH chạy một remote command, remote shell có PATH/cwd/permissions riêng, không tự dùng cấu hình local. Cả remote shell startup files và remote target scripts đều cần được kiểm soát quyền. Một máy chủ hợp lệ không có nghĩa mọi user-writable startup/profile trên đó là nguồn code đáng tin.

## 25. Secret files, credentials và data exfiltration qua config sai quyền

Một file cấu hình có thể không chứa script nhưng chứa **credentials, URLs, destinations và file paths** quyết định process đọc/ghi dữ liệu. Nếu writer không tin cậy sửa được nó, họ có thể:

- Đổi endpoint mà app gửi dữ liệu.
- Chọn đường dẫn output khác thuộc vùng có thể đọc được.
- Chọn module/executable path không được phép.
- Thay flags để bỏ logging hoặc audit.
- Làm application đọc file không thuộc workspace.
- Gây mất availability bằng giá trị timeout/retry/quota không phù hợp.

Các ảnh hưởng này phụ thuộc design/validation và quyền app; không phải mọi cấu hình đều gây rò dữ liệu. Nhưng **integrity của config** vẫn cần bảo vệ theo quyền của consumer.

### 25.1. Phân biệt confidentiality và integrity

| Thuộc tính | Câu hỏi | Một lỗi thường gặp |
| --- | --- | --- |
| Confidentiality | Ai được **đọc** secret? | Mode 0644/ACL Everyone Read chứa credential |
| Integrity | Ai được **sửa** config/code? | Group/Everyone Modify trên file service nạp |
| Availability | Ai có thể **xóa/khóa** nguồn? | Writable directory giúp xóa artifact |
| Authenticity | Nội dung có từ **nguồn được duyệt** không? | Copy script từ share không có provenance |
| Freshness | Có phải **phiên bản được phép** không? | Rollback về artifact cũ có lỗ hổng |

Một secret file <code>0600</code> có thể có confidentiality tương đối tốt với OS owner, nhưng nếu file được quản trị bởi owner không phù hợp hoặc directory entry có thể bị thay, integrity vẫn có vấn đề.

### 25.2. Không hiển thị toàn bộ config để debug

Lệnh <code>cat</code>/<code>Get-Content</code> toàn file có thể in secrets vào terminal, CI logs hoặc ticket. Khi đánh giá permission, ưu tiên đọc metadata và audit records, chỉ xem nội dung qua quy trình có quyền.

Đừng bật <code>set -x</code> hoặc <code>Start-Transcript</code> mặc định khi script có secrets; những cơ chế này có thể vô tình ghi đường dẫn, values hoặc command arguments.

### 25.3. Nếu nghi nguồn đã bị thay

Không chỉ chỉnh chmod hoặc ACL rồi tiếp tục tin file. Cần xác minh content against trusted release, xem audit logs, kiểm tra credentials có thể đã bị truy cập, và thực hiện rotate/revoke theo incident process nếu có bằng chứng rủi ro.

## 26. Quy trình triển khai script/config an toàn hơn

Một workflow phổ biến là:

~~~mermaid
flowchart LR
    A["Versioned trusted source"] --> B["Review và approval"]
    B --> C["Build artifact + provenance"]
    C --> D["Integrity verification"]
    D --> E["Staging trong directory tin cậy"]
    E --> F["Atomic/controlled publish"]
    F --> G["Service dùng version pin"]
    G --> H["Audit + rollback"]
~~~

### 26.1. Phân biệt writable staging với active release

Một folder staging do deployment service account kiểm soát có thể writable bởi deployment identity trong quá trình phát hành. Nhưng privileged service không nên tự nạp trực tiếp các files còn ở staging **trước khi** review/provenance/permission checks và publish.

### 26.2. Quyền trên cả content lẫn deployment directory

Để ngăn file replacement, owner và write permissions của **active release directory** phải phù hợp với release trust. Chỉ set file mode 0444/ReadOnly trong một directory mà untrusted user có quyền rename không đủ.

### 26.3. Atomic rename có phạm vi

Trên một filesystem hỗ trợ, atomic rename/replace có thể giúp consumer không thấy file half-written trong quá trình publish. Tuy nhiên:

- Không tự tạo quyền access control.
- Không bảo đảm correctness của content.
- Không ngăn untrusted writer đổi file lần nữa nếu vẫn có quyền.
- Có thể có behavior khác trên network filesystems/Windows locks.
- Consumer có thể đang giữ file handle cũ hoặc cached data.

Atomicity là một tính chất của **update process**, không phải bằng chứng trust.

### 26.4. Content hashes và signatures phải gắn với trust anchor

Tính SHA-256 của file giúp biết bytes có khớp **một giá trị kỳ vọng tin cậy** hay không. Nếu hash expected được lưu trong một config mà cùng attacker có thể sửa, đối chiếu hash không giúp nhiều.

Dùng signed releases hoặc manifests được kiểm tra bằng trust anchor độc lập khi thích hợp, đồng thời bảo vệ thư mục đích. Với code chạy quyền quan trọng, policy cần có explicit version/provenance.

### 26.5. Rollback cũng phải kiểm soát provenance

Một bản cũ có thể đã bị thay, bị thu hồi hoặc chứa lỗ hổng. Không rollback chỉ vì một file backup có sẵn ở shared directory. Cần kiểm tra bản rollback là artifact được duyệt, có quyền và integrity phù hợp.

## 27. Vì sao một lần kiểm tra quyền và hash vẫn chưa chứng minh an toàn?

Một quy trình đơn giản:

~~~text
stat/Get-Acl file
  -> hash file
  -> source/dot-source file
~~~

có ba phép đọc **khác thời điểm**. Nếu path được điều khiển bởi writer ít tin, file có thể đổi trong khoảng giữa chúng.

### 27.1. Giới hạn của phương pháp kiểm tra trước thực thi

- File bytes có thể đổi sau hash.
- Path target có thể đổi qua symlink/reparse point.
- Parent directory entry có thể bị rename/replace.
- ACL có thể đổi bởi owner/admin với quyền khác.
- Process có thể tải module khác qua PATH/PSModulePath.
- Script có thể tự tải dependency mới từ network khi chạy.

### 27.2. Hướng giảm rủi ro theo lớp

**Ưu tiên nhất:** thiết kế để untrusted writer **không thể thay active code/artifact**, thay vì chỉ kiểm tra file có an toàn tại một thời điểm.

Bổ sung:

- Artifact immutable/pinned version.
- Release directory write access chặt.
- File-handle-safe APIs / no-follow semantics nếu threat model đòi chống path substitution.
- Signature/hash verification với trusted expected value.
- Sandboxed build/staging và privileged execution separation.
- Audit về file changes và process identity.
- Monitoring khi provenance/integrity bất thường.

### 27.3. Tại sao không dùng một shell one-liner làm “khóa file”?

Một shell script có thể kiểm tra mode với <code>stat</code> và ký hiệu symlink với <code>test -L</code>, nhưng những kiểm tra qua path **không đủ để loại bỏ TOCTOU** nếu nhiều processes có quyền thay directory. Trong những tình huống có attacker hoạt động, giải pháp file access cần system-level primitives và thiết kế permissions/deployment phù hợp.

**Không tự viết một “security checker” tuyên bố an toàn tuyệt đối** chỉ dựa trên regular file + root owner + mode 0644.
## 28. Chẩn đoán trên Linux: quan sát metadata trước khi nạp bất cứ thứ gì

Một quy trình rà soát bảo mật không nên bắt đầu bằng cách **source file nghi vấn để xem nó làm gì**. Hãy chỉ đọc metadata và so sánh với nguồn release đáng tin.

### 28.1. Xác định đường dẫn và quyền từng thành phần

~~~bash
# Mẫu chỉ đọc, thay bằng path thuộc phạm vi được cấp quyền:
ls -ld -- /opt /opt/example /opt/example/config
ls -l -- /opt/example/config/backup.env

# Trên Linux có GNU stat:
stat -c '%F | %U:%G | %A | %a | %n' \
    -- /opt/example/config/backup.env

# Nếu có namei trên host:
namei -l -- /opt/example/config/backup.env
~~~

Đọc output theo chuỗi:

1. File hiện là regular file, symlink hay object khác?
2. File owner/group có đúng theo deploy policy không?
3. Ai được quyền ghi trực tiếp vào file?
4. Ai được quyền ghi/thay entry tại parent directory?
5. Có symlink trong chuỗi path không?
6. ACL/default ACL có cấp quyền ngoài mode bits không?
7. Cùng path có thể chỉ tới target khác qua mount/release switch không?

### 28.2. Quan sát symlink resolution

~~~bash
# Chỉ đọc đường dẫn thực nếu tool có; không chứng minh TOCTOU-safe.
readlink -f -- /opt/example/config/backup.env
~~~

<code>readlink -f</code> của GNU coreutils resolve symlinks/path theo thời điểm đọc. Không áp option này mặc định cho BSD/macOS, và không coi kết quả là một **pinning guarantee** khi path có thể thay đổi sau đó.

### 28.3. ACL bổ sung

~~~bash
# Khi getfacl được cài và bạn có quyền xem:
getfacl -- /opt/example/config/backup.env
getfacl -- /opt/example/config
~~~

Cần xem users/groups được cấp write, ACL mask và default ACL. Không bỏ qua nhóm được cấp quyền qua danh tính directory/group service khi review.

### 28.4. Kiểm tra các file được phép xem, không quét toàn máy vô hạn

~~~bash
# Chỉ để minh họa cách tìm file có others-write trong phạm vi riêng:
# find /opt/example -maxdepth 3 -type f -perm -002 -print
~~~

Kết quả này chỉ tìm **một lớp dấu hiệu theo mode bits**, không tự xét ACL, directory replaceability, symlinks và trust tiers. Trên máy production, scan nên theo phạm vi và lịch được cấp để tránh tác động tài nguyên hoặc thu thập metadata quá mức.

### 28.5. Kiểm tra nhóm của process consumer

~~~bash
# Chỉ đọc thông tin của user hiện tại:
id
id -nG
~~~

Nếu consumer là service account khác, cần xác định identity/group thực tại **service runtime** theo policy, không đoán từ môi trường interactive của người đang review.

## 29. Chẩn đoán trên Windows: ACL, owner, profiles, modules và signature

### 29.1. Quan sát file và thư mục mà task thực sự đọc

~~~powershell
# Path chỉ là ví dụ. Không chạy lệnh trên hệ thống ngoài quyền xem.
$scriptPath = 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
$folderPath = 'C:\ProgramData\ExampleApp\scripts'

Get-Item -LiteralPath $scriptPath -Force |
    Select-Object FullName, Attributes, LinkType, Target

Get-Acl -LiteralPath $scriptPath |
    Select-Object Owner, AreAccessRulesProtected, AccessToString

Get-Acl -LiteralPath $folderPath |
    Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

Không chỉ xem ACL của file. Parent directory, junction/reparse point, share ACL và account group memberships có thể thay khả năng thay thế entry.

### 29.2. Xem quyền bằng icacls

~~~powershell
# Chỉ đọc ACL:
icacls 'C:\ProgramData\ExampleApp\scripts'
icacls 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
~~~

Những quyền như Modify, FullControl, Write, Delete hoặc quyền đổi ACL/ownership của principal không đáng tin cần được review. Một dòng <code>(I)</code> thường biểu thị quyền inherited trong output icacls, nhưng hiệu lực thực còn phụ thuộc nhiều ACEs và account token.

### 29.3. Xác định module/script được chọn

~~~powershell
# Metadata trong process đang điều tra:
$PSVersionTable.PSVersion.ToString()
$PSHOME
$PROFILE.CurrentUserCurrentHost

Get-Command Some-ApprovedCommand -All -ErrorAction SilentlyContinue
Get-Module -ListAvailable |
    Select-Object -First 20 Name, Version, Path
~~~

Module nào được chọn có thể khác giữa Windows PowerShell 5.1, PowerShell 7 hoặc service account. Không tự import một module nghi vấn trong privileged shell để xác định nó có behavior gì.

### 29.4. Hash và signature chỉ là bằng chứng theo thời điểm

~~~powershell
# Chỉ chạy với file nằm trong phạm vi được cấp quyền:
Get-FileHash -LiteralPath 'C:\ProgramData\ExampleApp\scripts\startup.ps1' -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath 'C:\ProgramData\ExampleApp\scripts\startup.ps1'
~~~

Hash là fingerprint của **file được đọc khi đó**; phải so với expected digest tin cậy. Signature status còn phải được đánh giá theo certificate chain, trust policy và signed-content semantics. Các lệnh này không chứng minh parent directory an toàn hoặc file sẽ không đổi trước lúc nạp.

### 29.5. Đừng “sửa bằng cách cấp FullControl”

Nếu file nằm trong ACL không đúng, cần xác định **intended writers**, chính sách owner và trusted release source. Không cấp <code>Everyone:FullControl</code>, không tắt UAC, không bypass execution policy hoặc bỏ signature checks để job chạy. Những thay đổi đó có thể tạo rủi ro lớn hơn lỗi ban đầu.

## 30. Khi phát hiện file có quyền ghi bất thường: quy trình xử lý an toàn

Một file nghi vấn có thể chỉ là lỗi permissions hoặc đã bị thay nội dung. Không nên tự kết luận file chắc chắn bị tấn công; cũng không coi chỉnh permissions là khắc phục đầy đủ.

### 30.1. Giai đoạn A — ghi nhận và giới hạn nguy cơ

- Ghi nhận path, inode/file ID nếu phù hợp, owner, ACL/mode, timestamps và launcher đang nạp file.
- Xác định process/service/CI jobs có khả năng nạp file và privilege của chúng.
- Nếu có dấu hiệu active abuse, kích hoạt quy trình incident của tổ chức để **containment** theo quyền.
- Tránh chạy file nghi vấn, tải về môi trường privileged hoặc in secrets trong logs.

Nếu không có quyền dừng service hoặc thu thập chứng cứ, báo đội quản trị thay vì tự can thiệp.

### 30.2. Giai đoạn B — xác minh phạm vi thay đổi

- Có writer nào ngoài nhóm maintainers được cấp quyền không?
- Directory cha/symlink/mount có điểm cho phép file replacement không?
- Artifact này đến từ commit/build/signature nào?
- Có drift giữa active file và trusted release không?
- Có dependencies hoặc startup files khác cũng writable sai?
- Process nào đã nạp file từ thời điểm bắt đầu có nghi vấn?
- Có secrets/credentials/đường dẫn output bị process đó truy cập không?

Timestamps chỉ là metadata và có thể không phản ánh mọi thay đổi. Khi cần điều tra sự cố, dùng audit, backup/version history và telemetry theo quy trình forensic phù hợp.

### 30.3. Giai đoạn C — khắc phục đúng nguồn

- **Không sửa một file đang bị nghi chèn code rồi tuyên bố sạch.** Khôi phục từ release được xác minh.
- Sửa permissions/ACL của **file và directory chain** theo policy, bao gồm nhóm và inherited rights.
- Tách untrusted staging khỏi active trusted code.
- Kiểm tra cấu hình gọi đúng script/module/executable đã pin.
- Nếu có nguy cơ credential compromise, xử lý rotate/revoke theo incident policy.
- Có bước kiểm tra integrity sau deploy và các điều kiện để cho phép service trở lại.

### 30.4. Giai đoạn D — kiểm chứng và phòng tái diễn

- Re-run quyền read/write effective access assessment.
- So artifact với trust anchor/digest đã được phê duyệt.
- Test success/failure paths của loader mà không cấp quyền quá rộng.
- Verify CI jobs không tải untrusted code với secrets.
- Thiết lập monitoring phù hợp cho changes ở protected code paths.
- Ghi lại chủ sở hữu, trách nhiệm review, release rotation và rollback.

### 30.5. Đừng tự hủy chứng cứ

Nếu nghi intrusion, tự chạy chmod/chown/xóa file hàng loạt có thể làm mất timestamps, evidence hoặc ảnh hưởng service. Hãy phối hợp với incident response. Sau khi evidence được bảo toàn theo quy định, mới thực hiện remediation có kiểm soát.

## 31. Tình huống 1: root job nạp cấu hình shell từ shared directory

### 31.1. Kiến trúc ban đầu

~~~text
Root scheduled job
    |
    +-- /usr/local/libexec/backup.sh
            |
            +-- . /srv/ops-shared/config.env

/srv/ops-shared/
  được nhiều tài khoản không có trách nhiệm phát hành job ghi
~~~

Tác giả nghĩ <code>config.env</code> chỉ chứa <code>DESTINATION</code> và <code>RETENTION_DAYS</code>. Nhưng <code>.</code> trong shell là code loading, và writer ở shared directory có thể có quyền thay nội dung/entry.

### 31.2. Những lỗi tư duy

- “File đích là 0644 nên không ai thay được.” Có thể có directory replacement risk.
- “Đuôi .env là dữ liệu nên source an toàn.” Shell vẫn thực thi code.
- “Chỉ cần chmod 600 file là xong.” Nếu file đã bị thay hoặc parent directory vẫn writable sai, chưa đủ.
- “Job có set -euo pipefail nên bảo mật.” Đây không phải sandbox hay trust verification.
- “Path là absolute nên chắc đáng tin.” Absolute path không khóa owner/ACL.

### 31.3. Cách thiết kế lại

1. Chỉ cho deploy identity đáng tin publish script và cấu hình đang active.
2. Không dùng <code>source</code> cho data file nếu không cần shell code; thay bằng parser có schema.
3. Lưu code ở trusted release directory và config đã được cấp quyền đúng.
4. Nếu output directories phải writable bởi job, để riêng khỏi code directory.
5. Dùng service account quyền tối thiểu khi quyền root không cần thiết.
6. Check provenance/artifact hash và quan sát directory chain.
7. Kiểm thử job với config giả trong môi trường không đặc quyền.
8. Nếu nghi source đã bị dùng trái phép, báo sự cố và đánh giá credentials đã bị ảnh hưởng.

### 31.4. Tiêu chí nghiệm thu

- Untrusted writers không còn đường thay active code/config quyết định command.
- Job không source file data từ shared directory.
- Config schema/allowed values rõ ràng.
- Binary/script paths được pin và có write access control phù hợp.
- Có audit các thay đổi release và khả năng rollback từ trusted artifact.
- Process chạy quyền tối thiểu và có kết quả/exit status kiểm chứng.

## 32. Tình huống 2: Task Scheduler gọi PowerShell script trong ProgramData

### 32.1. Mô hình ban đầu

~~~text
Windows Task Scheduler
  Account: privileged service identity
  Program: pwsh.exe
  Arguments: -NoProfile -NonInteractive -File "C:\ProgramData\App\job.ps1"

C:\ProgramData\App\
  ACL cho một nhóm Standard Users có Modify
~~~

Script <code>job.ps1</code> chỉ chạy một lệnh đọc report, nhưng **directory chứa script có thể bị sửa bởi principal khác trust tier**.

### 32.2. Vì sao -NoProfile không giải quyết?

<code>-NoProfile</code> tránh nạp profile, nhưng scheduler vẫn chạy chính file <code>job.ps1</code>. Nếu người không đáng tin có thể thay file hoặc directory entry, nguy cơ vẫn tồn tại. <code>-NonInteractive</code> chỉ xử lý host prompts, không xác minh source provenance.

### 32.3. Hướng sửa

- Xác định account được phép maintain job và identity thực của scheduler.
- Kiểm tra ACL trên <code>job.ps1</code>, thư mục cha và những module/config helper.
- Chỉ cấp Modify/FullControl cho deployment maintainers đáng tin.
- Lưu data writable/log ở folder riêng; không để standard users sửa script đang active.
- Pin script hash/version từ release được review.
- Đảm bảo chương trình và arguments của Task Scheduler chỉ rõ executable/runtime.
- Test với service identity có quyền tối thiểu và không interactive desktop.
- Không cấp administrator privilege chỉ vì script cần ghi log.

### 32.4. Tiêu chí nghiệm thu

Một user ngoài nhóm maintainers không thể thay bytes/entry của active script hoặc dependencies qua ACL/share/reparse path đã được phân tích; script vẫn chạy đúng với account thực và log không lộ secrets.

## 33. Tình huống 3: CI nhận pull request nhưng stage publish có secrets

### 33.1. Vấn đề

Một pipeline checkout code từ pull request và chạy một script trong repo để build. Sau đó cùng job dùng release credentials để publish. Nếu PR có thể sửa script được chạy, bước publish có thể bị ảnh hưởng bởi code chưa được review.

### 33.2. Hướng thiết kế

- Untrusted PR job có **permissions tối thiểu**, không có deployment secrets.
- Chỉ tạo artifacts trong sandbox riêng; không dùng shared state từ jobs khác.
- Trusted release job lấy artifacts từ nguồn đã qua gate, kiểm tra provenance/version và policy.
- Scripts dùng ở publish stage đến từ ref/bản build tin cậy, không phải file PR thay thế tùy ý.
- Credentials được cấp đúng scope/thời gian, không ở inherited environment của untrusted steps.
- Nếu build artifact được dùng như executable, đánh giá nó là code source, không chỉ data file.

### 33.3. Tiêu chí nghiệm thu

Một PR chưa được duyệt không có khả năng thay lệnh của privileged publish job hoặc có credentials release. Workflow có audit, trust boundary rõ và không phụ thuộc lời hứa rằng “script chỉ chạy kiểm tra”.

## 34. Bảng quyết định: từ nguồn file đến cơ chế xử lý

| Bài toán | Hướng phù hợp | Không nên làm |
| --- | --- | --- |
| File chứa 2–3 key-value đơn giản | Parse text/JSON theo allowlist schema | Source file vì tiện |
| Shell function library có code hợp lệ | Release code đã review, owner/path tin cậy | Đặt trong shared writable folder |
| PowerShell module | Signed/pinned module trusted path và compatibility tests | Autoload tên module từ untrusted PSModulePath |
| Code cần chạy quyền cao | Trusted release, restricted writers, least privilege | Cho user thường Modify script directory |
| Bash noninteractive startup | Kiểm soát BASH_ENV/startup files | Nhận BASH_ENV tùy ý từ nguồn thấp quyền |
| CI deploy | Trusted release stage tách khỏi untrusted PR | Cấp deploy secret cho PR script |
| systemd EnvironmentFile | Parser đúng grammar, bảo vệ config values | Coi data parser là permission sanitizer |
| PowerShell JSON config | Parse/validate fields và value restrictions | Invoke-Expression text cấu hình |
| Windows ProgramData script | ACL trên file + directories + dependencies | Chỉ bật ReadOnly attribute |
| Shared network scripts | Local trusted artifact/pinned provenance | Chạy trực tiếp script từ share ai cũng Modify |
| Temporary file | Tạo file riêng qua safe temp API, ownership rõ | Dùng tên cố định trong /tmp shared |
| Release update | Atomic publish trong trusted directory | Write trực tiếp vào active file từ untrusted path |
| Permission audit | Read-only metadata + effective rights review | Chạy source file lạ để quan sát |
| Phát hiện file thay đổi | Incident response, restore trusted artifact | Chmod rồi chạy tiếp không xác minh |
| File có signature | Verify signer/trust + access controls | Coi chữ ký là bằng chứng code vô hại |
| Code loading có symlink | Resolve provenance và kiểm soát directory chain | Chỉ stat file sau khi follow symlink |
| Executable name trên PATH | Pin path/version và trusted directory | PATH prepend untrusted workspace |
| App cần ghi runtime state | Directory riêng, không chứa code active | Cho app ghi thẳng vào script folder |
| Cross-platform script | OS-aware paths/ACL + data config | Áp chmod Linux cho Windows NTFS |
## 35. Thí nghiệm an toàn: quan sát trust boundary mà không chạy file lạ

Các thí nghiệm dưới đây tách **quan sát metadata** khỏi **thực thi mã**. Không dùng root/Administrator, không nạp script/config không rõ nguồn, không đổi ACL production, không chỉnh scheduler, không xóa file của người khác.

### 35.1. Thí nghiệm A — file data và file code khác nhau thế nào?

Xét hai file giả định có cùng text:

~~~text
APP_MODE=check
RETRIES=2
~~~

- Với Bash <code>source</code>, shell sẽ diễn giải chúng như assignments trong source code.
- Với parser chỉ cho hai keys có validation, text được lấy như **dữ liệu**, không được thực thi qua shell parser.

**Câu hỏi:** nếu một field không thuộc allowlist, cách nào phát hiện lỗi trước khi thay behavior?  
**Đáp án:** parser dữ liệu có schema/validation có thể reject; source có thể thực thi command code và side effects trước khi script kiểm tra giá trị cuối.

### 35.2. Thí nghiệm B — đọc permission của file riêng trên Unix

~~~bash
# Chỉ đọc file do bạn sở hữu trong workspace:
ls -l -- ./lesson-config.txt
stat -c '%A %a %U:%G %n' -- ./lesson-config.txt
~~~

**Kỳ vọng trên GNU/Linux:** hiển thị owner/group/mode. Trên macOS/BSD có thể cần cú pháp <code>stat</code> khác. Không sửa mode chỉ để làm nó “có vẻ nguy hiểm”.

### 35.3. Thí nghiệm C — permission của directory chứa file

~~~bash
ls -ld -- .
ls -l -- ./lesson-config.txt
~~~

**Câu hỏi:** vì sao mode file không đủ?  
**Đáp án:** directory write/search và ACL có thể cho phép người khác thay tên entry/file trong những điều kiện tương ứng. Cần đánh giá path chain chứ không chỉ file leaf.

### 35.4. Thí nghiệm D — xem path components với namei

~~~bash
# Chỉ khi hệ có namei, với path đã được cấp quyền xem:
namei -l -- ./lesson-config.txt
~~~

**Kỳ vọng:** thấy các thành phần đường dẫn và symlinks theo tool behavior. Một directory writable với sai trust tier cần đánh giá dù file cuối thuộc owner đúng.

### 35.5. Thí nghiệm E — mode bits và ACL là hai lớp

~~~bash
# Linux có getfacl; chỉ đọc trong workspace:
getfacl -- ./lesson-config.txt
~~~

**Câu hỏi:** mode 0644 đã chứng minh không user nào khác có quyền ghi hiệu lực chưa?  
**Đáp án:** chưa. ACLs, group memberships, ownership và khả năng thay entry trong directory vẫn cần xem.

### 35.6. Thí nghiệm F — đọc umask

~~~bash
umask
~~~

**Kỳ vọng:** nhận một mask (ví dụ 0022 hoặc 0077). Mask chỉ ảnh hưởng quyền đề xuất cho file mới theo cơ chế tạo file; không sửa file hiện có, không bảo vệ source đã bị chèn code.

### 35.7. Thí nghiệm G — nhận biết source có ảnh hưởng caller bằng nội dung vô hại

Nếu người học tự tạo một **script tin cậy** chỉ chứa assignment <code>LESSON_MARKER=check</code>, có thể xem trong Bash subshell:

~~~bash
# Minh họa cấu trúc, chỉ với file tự tạo, không từ nguồn lạ:
# (
#     unset LESSON_MARKER
#     . ./my-own-marker.sh
#     printf 'Inside: %s\n' "$LESSON_MARKER"
# )
# printf 'Outside: %s\n' "$LESSON_MARKER"
~~~

**Kỳ vọng:** assignment được source tồn tại trong subshell, không tự xuất hiện ở parent. Thí nghiệm này không cần quyền cao và không source bất kỳ file không tin cậy nào.

### 35.8. Thí nghiệm H — kiểm tra BASH_ENV có được đặt, không in giá trị nhạy cảm

~~~bash
if [[ -v BASH_ENV ]]; then
    printf 'BASH_ENV is set in this Bash process\n'
else
    printf 'BASH_ENV is not set\n'
fi
~~~

**Kỳ vọng:** biết một yếu tố startup cần điều tra. Đây không phải bằng chứng file BASH_ENV có được đọc trong mọi invocation. Không in toàn bộ environment vì có thể lộ secrets.

### 35.9. Thí nghiệm I — xem PATH command resolution

~~~bash
type -a -- bash
type -a -- sh
command -v -- bash
~~~

**Kỳ vọng:** thấy các paths/functions liên quan trong shell hiện tại. Output không chứng minh tất cả directories tương ứng đều tin cậy; cần xem owner/ACL/parent chain và process privilege.

### 35.10. Thí nghiệm J — kiểm tra quyền file mà không nạp nó

Giả sử bạn gặp file <code>unknown-script.sh</code> trong một khu vực được cấp quyền review. Bước đúng là chỉ đọc metadata, so provenance với trusted release và báo chủ sở hữu. **Không chạy** <code>bash unknown-script.sh</code>, <code>. unknown-script.sh</code> hay <code>source unknown-script.sh</code> để “quan sát có gì”.

**Đáp án:** chạy code nghi vấn có thể gây side effects ngay trong phiên người điều tra, bất kể script có vẻ vô hại trong vài dòng đầu.

### 35.11. Thí nghiệm K — PowerShell profile paths

~~~powershell
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

**Kỳ vọng:** thấy paths được PowerShell engine cung cấp. Windows PowerShell 5.1 và PowerShell 7 có thể dùng vị trí khác nhau. Quan sát paths, không dot-source/import profile nghi vấn.

### 35.12. Thí nghiệm L — PowerShell xem một ACL trong thư mục mình sở hữu

~~~powershell
# Tạo path tạm từ nguồn tin cậy, chỉ xem khi file thực sự tồn tại:
$example = Join-Path ([IO.Path]::GetTempPath()) 'my-owned-lab-file.txt'

# Không cần tạo/ghi đè file; chỉ chạy lệnh khi có fixture do mình sở hữu.
# Get-Acl -LiteralPath $example |
#     Select-Object Owner, AreAccessRulesProtected, AccessToString
~~~

**Câu hỏi:** tại sao phải xem cả folder?  
**Đáp án:** các directory permissions có thể cho phép thay entry, và inherited ACL trên file mới còn phụ thuộc folder.

### 35.13. Thí nghiệm M — xem PSModulePath mà không import modules

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object -First 8 Name, Version, Path
~~~

**Kỳ vọng:** các modules có thể được tìm trong những directories của engine. Không import module chưa được tin chỉ để xem behavior, và không in ra log công khai thông tin cấu trúc hệ thống không cần thiết.

### 35.14. Thí nghiệm N — đường dẫn chương trình có thể bị che bởi alias/function

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
~~~

**Câu hỏi:** cùng tên command có đủ chứng minh đúng executable chạy không?  
**Đáp án:** không. Command name resolution có thể trả alias/function/cmdlet/native binary, khác theo profile, PATH và engine.

### 35.15. Thí nghiệm O — JSON parse không phải PowerShell execution

~~~powershell
$json = '{"Mode":"check","Retries":2}'
$config = ConvertFrom-Json -InputObject $json
$config.Mode
$config.Retries
~~~

**Kỳ vọng:** các values được parse như data. Nhưng một consumer sau đó dùng Mode làm command path chưa validate có thể vẫn rủi ro. Data parser không thay input authorization.

### 35.16. Thí nghiệm P — hash có nghĩa khi nào?

~~~powershell
# Chỉ với file test do mình sở hữu:
# Get-FileHash -LiteralPath './lesson-config.txt' -Algorithm SHA256
~~~

**Câu hỏi:** hash một file tại thời điểm A rồi source path ở B có chặn race không?  
**Đáp án:** không. Nếu writer vẫn có quyền thay file/path giữa hai thời điểm, bytes được thực thi có thể khác bytes đã hash. Cần trusted deployment/immutable artifact và file-access policy phù hợp.

### 35.17. Thí nghiệm Q — cấu hình CI có phải code source?

**Tình huống:** pull request chưa review sửa file workflow để chuyển một command từ <code>test</code> thành <code>publish</code> trong job có release credential.

**Đáp án:** workflow text không nhất thiết là shell code, nhưng nó **điều khiển command selection và permission flow**. Quyền sửa workflow phải phù hợp mức quyền mà workflow có thể cấp; tách untrusted PR build khỏi trusted release job.

### 35.18. Thí nghiệm R — phân biệt confidentiality với integrity

**Tình huống:** file chứa password chỉ đọc được bởi service, nhưng service code nạp config từ directory mà nhiều người có quyền Modify.

**Đáp án:** password có thể được bảo vệ về read permissions nhưng process behavior/config vẫn có thể bị thay. Cần kiểm soát cả confidentiality, integrity và path replaceability.

### 35.19. Thí nghiệm S — xếp hạng mức rủi ro dựa trên trust boundary

Đánh giá ba trường hợp:

1. Developer chạy script do chính developer viết trong workspace riêng.
2. Root cron source file từ shared directory ghi được bởi nhóm nhân viên không duy trì cron.
3. CI PR build không có secrets chạy tests từ PR code trong sandbox.

**Đáp án định hướng:** (2) thường có rủi ro trust-boundary nghiêm trọng; (1) là hoạt động phát triển thông thường nhưng vẫn phải xét code ngoài; (3) là mô hình hạn chế quyền hợp lý khi được sandbox và không cấp secrets, dù code untrusted vẫn có thể tấn công runner nếu isolation yếu.

### 35.20. Thí nghiệm T — plan xử lý phát hiện ACL lỏng

Một đồng nghiệp phát hiện Standard Users có Modify vào folder chứa scheduled script chạy bằng privileged account. Bạn nên:

1. Ghi lại path, file/directory ACL, owner và identity của task.
2. Dừng việc tự chạy script đó để điều tra.
3. Báo chủ sở hữu service/security theo quy trình.
4. Xác minh nội dung script từ trusted release.
5. Điều chỉnh ACL đúng policy sau khi có thẩm quyền và bằng chứng cần giữ.
6. Kiểm thử lại launcher, dependencies và process permissions.

**Đáp án:** không tự grant Everyone FullControl, không bypass execution policy và không chỉ chmod/đổi attribute rồi tuyên bố hết rủi ro.
## 36. Hai mươi câu hỏi tự kiểm tra có đáp án

### Câu 1. Tại sao source một file .env khác với parse JSON?

**Đáp án:** <code>source</code>/<code>.</code> đưa nội dung file vào **shell interpreter** để thực thi như code, kể cả expansions và commands. JSON parser chuẩn đọc data có cấu trúc và không tự chạy shell code, dù giá trị JSON vẫn phải được validate trước khi điều khiển hành vi ứng dụng.

### Câu 2. File root-owned 0644 có chắc an toàn nếu parent directory world-writable?

**Đáp án:** không. Trên Unix, quyền directory có thể cho phép thay thế entry hoặc đổi tên file theo điều kiện filesystem/sticky/ACL. Cần kiểm tra toàn bộ path chain, symlinks và quyền writer thực.

### Câu 3. chmod -x có ngăn shell source file đó không?

**Đáp án:** không. Shell có thể đọc file dưới dạng source/script qua <code>.</code> hoặc <code>bash file</code> nếu có quyền đọc; execute bit không phải ranh giới code-trust trong trường hợp này.

### Câu 4. Nếu user khác không có write bit trên file, họ vẫn có cách sửa kết quả được nạp không?

**Đáp án:** có thể, nếu họ có khả năng thay directory entry, symlink, mount target, file dependency hoặc điều khiển một phiên bản artifact khác được path resolve đến. Cần xem cả inode, path và deployment chain.

### Câu 5. Có nên dùng eval để parse các dòng KEY=value nhận từ người dùng?

**Đáp án:** không. <code>eval</code> biến text thành shell code và parser có thể thực thi những expansions/commands mà writer đưa vào. Dùng parser data-only với allowlist keys/values, không chỉ quote string rồi eval.

### Câu 6. set -euo pipefail có làm source file chưa tin trở nên an toàn?

**Đáp án:** không. Đây là các shell error-handling options, không giới hạn quyền của code trong file và không kiểm chứng provenance/ACL. Code được source vẫn có quyền của process caller.

### Câu 7. Tại sao BASH_ENV cần được xem trong một job Bash noninteractive?

**Đáp án:** một số Bash noninteractive invocations đọc startup file được chỉ định qua <code>BASH_ENV</code>. Nếu đường dẫn hoặc environment bị điều khiển bởi nguồn ít tin cậy, code có thể chạy trước logic task. Behavior phụ thuộc shell invocation và privileged-mode rules.

### Câu 8. Group-writable có luôn đồng nghĩa vulnerability không?

**Đáp án:** không. Cần xem group membership, liệu writers có cùng trust tier với người được quyền phát hành code hay không, consumer có quyền gì và nguồn được nạp bằng cách nào. Group-writable cho đúng maintainers có thể hợp lý, nhưng group chung chứa users ít tin có thể nguy hiểm.

### Câu 9. Vì sao world-writable /tmp có sticky bit vẫn không phải nơi lý tưởng để lưu script root?

**Đáp án:** sticky bit giới hạn một số thao tác xóa/rename entries, nhưng không tạo provenance/trust cho file mới, không ngăn mọi dạng path substitution hoặc race. Script root cần trusted code deployment và path ownership đúng.

### Câu 10. Vì sao kiểm tra SHA-256 rồi source cùng path không loại bỏ TOCTOU?

**Đáp án:** hash kiểm tra bytes ở thời điểm A; source có thể mở lại path ở thời điểm B. Nếu attacker còn quyền thay file hoặc directory entry, file thực thi có thể khác file đã kiểm tra. Cần hạn chế writer, pin/verify trusted artifact và thiết kế file-access/deployment thích hợp.

### Câu 11. PowerShell gọi script bằng & thay dot-source có tạo sandbox?

**Đáp án:** không. Nó thay scope/cách gọi, nhưng script vẫn chạy với process permissions tương ứng. Source không tin trong một script scope riêng vẫn có thể truy cập file, network hoặc credentials mà process được phép.

### Câu 12. Import-Module khác ConvertFrom-Json thế nào?

**Đáp án:** Import-Module có thể nạp/chạy module code và initialization, có dependencies; ConvertFrom-Json phân tích dữ liệu JSON thành object theo parser. Nếu ứng dụng dùng data values để chọn lệnh, vẫn cần validation dù không nạp script.

### Câu 13. PSModulePath writable bởi user khác nguy hiểm ở điểm nào?

**Đáp án:** privileged PowerShell có thể autoload/import một module theo tên từ directory có writer không phù hợp. Điều này là code loading qua command name resolution, không nhất thiết nằm ở đường dẫn script chính.

### Câu 14. -NoProfile có giải quyết module path không tin hay script file bị thay không?

**Đáp án:** không. Nó chỉ ngăn PowerShell profile loading theo startup behavior. Script chính, modules, PATH, inherited environment và các dependencies vẫn cần provenance/permission controls.

### Câu 15. ReadOnly attribute trên Windows có thay NTFS ACL được không?

**Đáp án:** không. File attributes khác DACL, owner và effective permissions. User có quyền thích hợp vẫn có thể thay attribute, file nội dung hoặc directory entry. Phải review ACL của file, directory và share nếu có.

### Câu 16. Tại sao chmod 0600 file secret chưa đủ nếu config có thể đổi endpoint gửi dữ liệu?

**Đáp án:** confidentiality của secret và integrity của config là hai mục tiêu riêng. Một writer không tin có thể thay config để application sử dụng endpoint/path nguy hiểm mà không cần trực tiếp đọc secret file, nếu app logic cho phép.

### Câu 17. Script trong CI repository có mặc nhiên là code đáng tin với deploy secrets?

**Đáp án:** không. Nếu PR chưa review có thể sửa script/workflow được chạy, việc cấp deployment credentials cùng stage có thể vi phạm trust boundary. Cần tách untrusted validation/build khỏi trusted release.

### Câu 18. systemd EnvironmentFile có tự thực thi shell code như source không?

**Đáp án:** không. Nó dùng cú pháp environment assignments của systemd, không phải shell interpreter, nhưng file vẫn có thể thay những values ảnh hưởng PATH, endpoints, feature flags và logic application. Quyền sửa config vẫn quan trọng.

### Câu 19. Có nên tự chỉnh chmod/ACL ngay khi thấy file đáng nghi?

**Đáp án:** không mặc định. Cần xác minh ownership, release content, điều kiện service và yêu cầu forensic/incident response. Tự chỉnh có thể mất evidence hoặc không ngăn path replacement; chỉ thay permissions trong quy trình được cấp quyền và có kiểm chứng hậu thay đổi.

### Câu 20. Mô hình triển khai nào giảm rủi ro hơn cho privileged automation?

**Đáp án:** code và dependencies từ trusted reviewed release, artifact pin/provenance, active code directories không writable bởi lower-trust principals, config data có schema, resource state/logs ở folders riêng, process quyền tối thiểu, integrity/audit và rollback đã kiểm tra. Không phụ thuộc vào một flag như ReadOnly/noexec hay một phép hash đơn lẻ.

## 37. Checklist kiểm tra nguồn nạp trước khi chạy script hoặc service

### 37.1. Xác định nguồn và trust boundary

- **Biết file/script/module nào đang được nạp**, không chỉ script entrypoint.
- **Biết nguồn đến từ đâu**: repo/ref, artifact store, network share, temp folder hay user profile.
- **Biết consumer chạy với identity/quyền nào**: user, service account, root, admin, CI credential.
- **Liệt kê mọi writer hợp lệ** của active code/config và directory chain.
- **So trust của writer với consumer**; lower-trust writer không được tùy ý điều khiển privileged execution.
- **Không coi tên file, extension, absolute path hoặc ReadOnly attribute là bảo chứng.**
- **Không coi có hash là đủ nếu expected hash cũng do cùng writer kiểm soát.**

### 37.2. Unix/Linux permissions và filesystems

- **Kiểm tra owner/group/mode của file cuối** theo intended policy.
- **Kiểm tra parent directories** tới trusted root và quyền write/search.
- **Kiểm tra symlinks, hardlinks, mount points** nếu path có thể bị thay đổi.
- **Đọc ACL/default ACL**, không chỉ mode bits.
- **Đánh giá group membership** và delegated writer permissions.
- **Không tin shared /tmp chỉ vì có sticky bit.**
- **Dùng umask hợp lý khi tạo temp/secret files**, không coi umask sửa file cũ.
- **Không dùng noexec/nosuid thay đánh giá source trust.**
- **Không coi stat-then-source là chống TOCTOU.**
- **Không dọn hoặc chmod/chown production artifacts khi chưa có quyền/quy trình.**

### 37.3. Bash, POSIX shell và PATH

- **Chỉ source shell code đã được review và có provenance tin cậy.**
- **Không source .env/config do untrusted users ghi được** nếu chỉ cần data.
- **Không eval hoặc sh -c input chưa được tin**, dù có quote ở một tầng.
- **Kiểm soát BASH_ENV/ENV/startup files** theo đúng shell/mode.
- **Xác định PATH resolution và quyền directories** trước khi chạy privileged command.
- **Tránh PATH có empty entry/cwd không được kiểm soát** khi quyền cao.
- **Không nạp mọi file từ writable directory theo glob.**
- **Không cho input chưa tin quyết định command/path trực tiếp.**
- **Tách log/temp/data directories khỏi active code directories.**
- **Có validation, allowlist fields và giới hạn side effects trong config parser.**

### 37.4. PowerShell và Windows

- **Kiểm tra file và parent folder NTFS DACLs**, kể cả inherited ACEs.
- **Xem share ACL, reparse points/junctions**, không chỉ local file attributes.
- **Không dot-source .ps1 chưa được kiểm chứng** từ ProgramData/Downloads/shared drives.
- **Không dùng Invoke-Expression để parse configuration text.**
- **Hiểu Import-Module và autoloading là code loading.**
- **Kiểm soát PSModulePath, profile paths và command resolution** của process thực.
- **Không coi -NoProfile/-NonInteractive là sandbox hoặc signature verification.**
- **Không bypass execution policy/signature/MOTW để chữa source trust sai.**
- **Khi có signed artifacts, kiểm tra signer/trust chain và artifact version**, không chỉ một status string.
- **Task Scheduler phải trỏ đúng binary/script đã pin** và chạy dưới account được phép.
- **Không cấp Everyone/Users FullControl/Modify cho thư mục code active** nếu những principals đó không phải maintainers đáng tin.

### 37.5. CI, remote và supply chain

- **Không cấp deployment secrets cho code chưa tin cậy từ PR hoặc shared build.**
- **Tách build/untrusted stages khỏi release stages** theo quyền và môi trường.
- **Không nạp scripts/modules từ shared CI cache có writer thấp quyền.**
- **Xác minh artifact provenance trước privileged execution**, không chỉ filename/checksum tự khai.
- **Nếu tải code từ network, không pipe thẳng tới interpreter** khi chưa review/verify.
- **SSH host-key validation và authenticated transport không tự chứng minh nội dung file tin cậy.**
- **Network share chứa code cần ACL/share permission đúng trust tier.**
- **Cấp credentials với least privilege và lifetime thích hợp**, không dump chúng vào logs.
- **Theo dõi dependencies cùng path/owner**, không chỉ script chính.

### 37.6. Deployment, detection và response

- **Release code từ trusted source có review và version pinning.**
- **Active directories restricted write; staging tách riêng.**
- **Atomic publish nếu phù hợp**, nhưng không coi nó là permission control.
- **Rollback về bản được xác minh**, không dùng backup/old release chưa rõ nguồn.
- **Audit các thay đổi code/config và build provenance.**
- **Nếu file có quyền bất thường, không lập tức chạy để thử behavior.**
- **Nếu nghi file đã bị sửa trái phép, xử lý theo incident response trước khi tự sửa.**
- **Đánh giá credential exposure** nếu process đã nạp code có thể bị điều khiển.
- **Kiểm tra effective write rights lại sau remediation.**
- **Test script với account, startup context và filesystem policy thực tế.**

### 37.7. Bảy câu hỏi cuối cùng

1. **Nạp cái gì?** Executable, shell script, PowerShell module hay configuration data?
2. **Ai được sửa?** File và mọi thư mục trong path có writer nào khác người phê duyệt release không?
3. **Ai chạy?** Consumer có quyền gì mà writer không nên có?
4. **File được diễn giải ra sao?** Source/eval/module execution hay parser dữ liệu có schema?
5. **Có thể thay file giữa lúc kiểm tra và dùng không?** Symlink, directory rename, CI artifact replacement?
6. **Nguồn có được chứng minh không?** Trusted version, integrity, signer, controlled deployment và audit?
7. **Nếu phát hiện bất thường?** Có owner, cách containment, trusted rollback và quy trình xử lý credentials không?

**Chỉ khi trả lời được các câu hỏi này theo phạm vi quyền và business contract, việc nạp script/config mới có cơ sở kỹ thuật để được coi là được kiểm soát.**
## 38. Thuật ngữ, nguồn tham khảo và giới hạn áp dụng

### 38.1. Những thuật ngữ cần dùng chính xác

| Thuật ngữ | Ý nghĩa trong bài | Điều không nên suy ra |
| --- | --- | --- |
| **Writer** | Identity có khả năng sửa nội dung hoặc thay nguồn | Không nhất thiết là owner của file leaf |
| **Consumer** | Process đọc/nạp source hay config | Không nhất thiết chạy cùng quyền với writer |
| **Code loading** | Interpreter/module loader sử dụng nguồn như code | Không phải mọi cấu hình đều có code execution |
| **Data parsing** | Chuyển bytes/text thành giá trị theo schema | Không tự đảm bảo mọi giá trị an toàn |
| **Privilege boundary** | Chênh lệch quyền/trust giữa writer và consumer | Không đồng nghĩa chỉ root vs non-root |
| **Path chain** | File, directories, symlinks, mounts liên quan | Absolute path không tự trusted |
| **Effective permissions** | Quyền thật xét identity, groups, ACL/policy | Không xác định chỉ từ một mode string |
| **TOCTOU** | File có thể đổi giữa kiểm tra và sử dụng | Hash/stat rồi source không tự atomic |
| **Provenance** | Nguồn gốc và đường tạo/phê duyệt artifact | Checksum do same writer tạo không đủ trust |
| **Immutable release** | Bản đang active không thể bị untrusted writer đổi | Không có nghĩa hoàn toàn bất biến với admins |
| **Least privilege** | Chỉ cấp quyền cần cho process/writer | Không biến code không tin cậy thành code an toàn |
| **Fail closed** | Khi trust/input không đạt, không tiếp tục hành động nhạy cảm | Không đồng nghĩa xóa file nghi vấn |
| **Containment** | Cô lập rủi ro theo quy trình sự cố | Không đồng nghĩa tự phá hiện trạng/evidence |
| **Rollback** | Quay về artifact/trạng thái đã xác minh | Không được lấy bất kỳ backup cũ làm trusted |

### 38.2. Tài liệu nền nên đối chiếu khi triển khai thực

- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): startup behaviors, các file Bash có thể đọc theo invocation mode.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): dấu chấm <code>.</code> và những lệnh built-in liên quan.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): cách resolve directory components và permission search.
- [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): POSIX ACL và effective rights.
- [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): PowerShell profile paths và startup behavior.
- [Microsoft Learn — about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): các policy scopes, giới hạn của execution policy.
- [Microsoft Learn — Import-PowerShellDataFile](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-powershelldatafile): cách đọc PowerShell data files với ràng buộc.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl): đọc security descriptors/ACL metadata.
- [Microsoft Learn — Get-AuthenticodeSignature](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-authenticodesignature): thông tin chữ ký script/file.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): tách dữ liệu khỏi shell command và validation.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): quản trị source, release và supply-chain safeguards.

**Khi dùng tài liệu:** các manuals, API options và policy có thể khác theo Linux distribution, kernel, filesystem, Windows version, PowerShell edition, account token và hệ thống CI. Hãy kiểm chứng behavior trên đúng môi trường được cấp quyền; bài học không thay security review hoặc incident response chính thức.

### 38.3. Giới hạn của việc học qua ví dụ

- Các paths Linux/Windows trong bài chỉ là giả định, không khẳng định hệ thống nào thực sự có cấu hình đó.
- Các commands đọc metadata chỉ phản ánh trạng thái tại thời điểm kiểm tra và có thể không hiển thị toàn bộ quyền hiệu lực.
- Những snippets cho parser dữ liệu là **ví dụ giáo dục**, không phải thư viện security-audited cho mọi input format, symlink race và file size.
- Không có một <code>chmod</code>, <code>icacls</code>, hash, signature hoặc flag execution-policy nào tự bảo vệ đầy đủ mọi nguồn code.
- Khi quyền ghi sai đã tồn tại trong production, cần tính tới khả năng **nội dung đã bị thay trước khi quyền được sửa**.
- Điều kiện chấp nhận cuối cùng do threat model, authorization và release/operation policy quyết định.

---

**Ghi nhớ:** Rủi ro của việc **“nạp cấu hình hoặc script từ nguồn có quyền ghi không phù hợp”** xuất hiện khi một chủ thể có độ tin cậy thấp hơn có thể **sửa code, thay đường dẫn hoặc điều khiển dữ liệu** mà một process nhiều quyền hơn sẽ tiêu thụ. Bash <code>source</code>/<code>.</code>, PowerShell dot-sourcing, <code>Invoke-Expression</code>, <code>Import-Module</code>, startup profiles và executable lookup qua <code>PATH</code> là những điểm cần nhận diện. File đích không writable vẫn có thể bị **thay entry qua parent directory, symlink hoặc race**, nên chỉ xem mode/ACL của file cuối là chưa đủ. **Cấu hình nên được parse như dữ liệu có schema; code nên đến từ release có provenance được duyệt, được bảo vệ cả file lẫn directory chain, chạy với quyền tối thiểu và được kiểm tra integrity/audit.** Nếu phát hiện quyền bất thường, đừng thực thi file đáng nghi hay chỉ chmod rồi tin tưởng; hãy đánh giá nguồn, consumer, writer, khả năng đã bị thay và thực hiện khắc phục theo quy trình có thẩm quyền.
