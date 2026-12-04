# Giữ hành vi ổn định khi chạy lại

> **Chương:** Tự động hóa
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một job tải dữ liệu và tạo báo cáo chạy thành công vào buổi sáng. Buổi chiều, người vận hành chạy lại vì không thấy log xác nhận; lần chạy thứ hai lại tạo thêm một báo cáo trùng, nhân đôi dòng trong file tổng hợp hoặc ghi đè kết quả đã được cập nhật thủ công. Một tình huống khác: lần chạy đầu dừng giữa lúc ghi file, lần chạy sau nhìn thấy file tồn tại và tuyên bố “đã xong” dù nội dung chỉ mới ghi một nửa. Khi scheduler tự retry hoặc hai pipeline cùng xử lý một đối tượng, lỗi khó phát hiện hơn.

**Một workflow tự động hóa tốt phải có hợp đồng rõ ràng cho việc chạy lại.** Trong nhiều bài toán, yêu cầu phù hợp là *idempotence*: thực hiện cùng thao tác nhiều lần không làm trạng thái đích thay đổi thêm ngoài kết quả của một lần thành công. Bên cạnh đó là *repeatability* và *determinism*: sử dụng cùng các đầu vào, phiên bản công cụ, working directory, environment và trạng thái tiền đề để cho kết quả nhất quán. Những tính chất này không đồng nghĩa với “mọi lần chạy đều in cùng số dòng log” hay “không bao giờ ghi file lần nữa”.

Bài học này phân tích cách tổ chức script Bash/POSIX shell, CMD và PowerShell để **chạy lại có chủ đích, an toàn, dễ kiểm chứng**, kể cả khi lần trước thất bại. Trọng tâm là ranh giới trạng thái, thao tác kiểm tra trước khi thay đổi, ghi file tạm rồi công bố kết quả, xử lý mã thoát, giới hạn việc chạy đồng thời, tránh retry mù quáng và lập các bài kiểm thử chứng minh tính ổn định. Các ví dụ thực hành chỉ làm việc với **thư mục thử nghiệm do người học sở hữu**; không yêu cầu `sudo`, không thay file hệ thống và không khuyên xóa dữ liệu production để kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chạy lại được, idempotent, deterministic, reentrant và atomic.
2. Mô tả trạng thái đầu vào, trạng thái mong muốn và những side effects của script.
3. Viết một *contract chạy lại*: khi nào skip, update, retry, fail hoặc yêu cầu can thiệp.
4. Nhận diện thao tác thường idempotent như `mkdir -p` trong giới hạn ngữ cảnh.
5. Giải thích vì sao `>>`/append hoặc `echo >> ~/.profile` có thể sinh dữ liệu trùng.
6. Không dùng “file tồn tại” làm bằng chứng duy nhất rằng tác vụ hoàn thành.
7. Biết kiểm tra nội dung, checksum, metadata hoặc manifest trước khi skip.
8. Thiết kế file output bằng temp file và rename/replace có kiểm soát.
9. Hiểu giới hạn tính atomic của rename, filesystem và crash durability.
10. Phân biệt khóa bảo vệ concurrency với kiểm tra trạng thái chạy lại.
11. Sử dụng `flock` trên Linux khi hỗ trợ; hiểu giới hạn tính portable.
12. Xử lý lock bằng `mkdir` có chủ đích, không xóa lock “stale” mù quáng.
13. Tránh lỗi time-of-check-to-time-of-use (TOCTOU).
14. Thu mã thoát chính xác khi có logging, cleanup, pipeline hoặc retry.
15. Dùng trap cleanup mà không che lỗi gốc trong shell.
16. Hiểu `set -e`, `pipefail` và `ERR` trap không phải mô hình transaction hoàn chỉnh.
17. Dùng PowerShell `try`/`catch`/`finally`, `-ErrorAction Stop` theo đúng ngữ nghĩa.
18. Viết điều kiện tạo/cập nhật có kiểm tra trạng thái trong CMD/batch.
19. Phân biệt ExitCode của `robocopy` với quy ước zero-only.
20. Quản lý `PATH`, `HOME`, `LANG`, `TZ`, `umask`, `cwd` và các công cụ ngoài.
21. Chọn retry/backoff theo loại lỗi, không lặp vô hạn tác vụ có side effect.
22. Hiểu idempotency key trong gọi API và giới hạn của “exactly once”.
23. Kiểm tra lần chạy 1, lần chạy 2, lỗi giữa chừng và hai lần chạy song song.
24. Thiết kế observability và audit không làm thay đổi kết quả nghiệp vụ.
25. Viết checklist trước khi đưa một script chạy định kỳ lên cron, Task Scheduler hoặc CI.

## 2. Tình huống mở đầu: file báo cáo bị nhân đôi

Giả sử một script cần ghi một dòng tổng kết vào file:

```sh
printf '%s\n' 'daily-total=42' >> summary.txt
```

Nếu chạy hai lần, file có thể thành:

```text
daily-total=42
daily-total=42
```

Nếu yêu cầu nghiệp vụ là **một snapshot duy nhất**, câu lệnh append đã không phù hợp. Nhưng nếu yêu cầu là **nhật ký sự kiện** và mỗi lần chạy thực sự tạo một sự kiện mới, append có thể là đúng. Vì vậy, “chạy lại an toàn” **không thể suy chỉ từ cú pháp shell**.

### Câu hỏi phải đặt trước

- Đối tượng đích là *snapshot*, *tập hợp*, *hàng đợi* hay *event log*?
- Một job cùng ID có được tạo nhiều bản ghi không?
- Nếu lần trước thực hiện một phần, lần sau phải tiếp tục, ghi đè hay báo lỗi?
- Tác vụ có thay dữ liệu ở nơi khác ngoài filesystem không?
- Ai hoặc hệ thống nào có thể chạy cùng job đồng thời?

Thiết kế idempotent bắt đầu từ **hợp đồng nghiệp vụ**, không phải một mẹo thêm `if` quanh lệnh.

## 3. Idempotence là gì?

Gọi `F` là một thao tác trên trạng thái hệ thống `S`. Ở mức khái niệm, idempotence đòi hỏi:

\[
F(F(S)) = F(S)
\]

nghĩa là thực hiện thao tác lần thứ hai trên kết quả lần đầu không làm thay đổi **trạng thái quan sát có ý nghĩa**.

Ví dụ:

```text
Yêu cầu: bảo đảm directory /srv/app/cache tồn tại.
Sau lần 1: directory tồn tại.
Sau lần 2: directory vẫn tồn tại, không thêm directory trùng.
```

Tuy nhiên, thực tế còn các thuộc tính như permissions, ownership, content và hành vi khi path đã là file hoặc symlink. `mkdir -p` có tính idempotent **đối với sự tồn tại của directory** trong những điều kiện phù hợp, chứ không là bằng chứng toàn bộ quy trình luôn idempotent.

### Phân biệt “trạng thái nghiệp vụ” và log

Một script có thể in một dòng `already up to date` mỗi lần chạy mà vẫn idempotent đối với dữ liệu đích. Nhưng nếu yêu cầu tính cả audit event hoặc billing, mỗi lần phát sinh event là **side effect** cần quản lý riêng.

## 4. Repeatable, deterministic, idempotent và atomic khác nhau

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Repeatable** | Có thể chạy lại một cách có chủ đích và kiểm tra được không? | Rerun cùng job ID sau lỗi. |
| **Deterministic** | Cùng input và môi trường đã chốt có dẫn đến kết quả dự đoán được không? | Sort input với locale cố định. |
| **Idempotent** | Thực hiện lại có giữ nguyên trạng thái đích sau lần thành công không? | Upsert theo khóa ổn định. |
| **Atomic** | Người khác có thấy trạng thái nửa chừng không? | Công bố file bằng rename trong cùng filesystem. |
| **Reentrant** | Có thể gọi lại/đồng thời mà không phá trạng thái chung không? | Mỗi job có workspace và lock riêng. |
| **Crash-safe** | Sau mất điện/process bị kill, trạng thái có thể phục hồi theo contract không? | File temp và bước recovery được thiết kế. |

**Không thay thế nhau:** Một thao tác có thể idempotent khi chạy tuần tự nhưng vẫn race khi hai process chạy đồng thời. Một rename có thể atomic về đổi tên nhưng không khiến toàn workflow nhiều file trở thành transaction.

## 5. Sơ đồ điều khiển một tác vụ chạy lại

```mermaid
flowchart TD
    A["Nhận job ID và input"] --> B["Kiểm tra input, cwd, env, tool versions"]
    B --> C["Xác định key và trạng thái mong muốn"]
    C --> D{"Trạng thái đích đạt hợp đồng?"}
    D -->|Đã đạt| E["Skip có kiểm chứng\nstatus rõ ràng"]
    D -->|Chưa đạt| F["Đồng bộ quyền truy cập / lock khi cần"]
    F --> G["Tạo kết quả tạm ở vùng được kiểm soát"]
    G --> H{"Validate thành công?"}
    H -->|Không| I["Giữ đích cũ\ncleanup có kiểm soát\ntrả lỗi"]
    H -->|Có| J["Commit / publish có kiểm soát"]
    J --> K["Kiểm tra hậu điều kiện\nđánh dấu hoàn thành"]
    K --> L["Thu status, log, release lock"]
    E --> L
    I --> L
```

Trong quy trình thật, trạng thái có thể đổi giữa bước kiểm tra và commit; vì thế **lock, transaction, compare-and-swap hoặc cơ chế phía server** phải được chọn theo loại tài nguyên. Sơ đồ minh họa luồng suy nghĩ, không tự bảo đảm an toàn concurrency.

## 6. Bắt đầu từ hợp đồng “trước” và “sau”

Trước khi viết shell script, ghi một bảng:

| Thành phần | Trước khi chạy | Sau khi chạy thành công |
| --- | --- | --- |
| Input | File JSON được cung cấp và có định dạng hợp lệ. | Không đổi. |
| Output | Có thể chưa tồn tại hoặc là bản cũ. | Chứa bản báo cáo tương ứng input version. |
| Metadata | Job ID, input checksum. | Có manifest trùng version đã công bố. |
| Log | Có thể chứa lần thử trước. | Có thông tin của lần thử hiện tại, không ghi secret. |
| Temp | Có thể còn file tạm cũ từ job khác. | Không làm lộ file tạm như output hoàn chỉnh. |
| Exit code | Chưa xác định. | `0` nếu hậu điều kiện đạt; nonzero khi chưa đạt. |

Nếu không có **hậu điều kiện kiểm chứng**, script thường chỉ đoán thành công dựa trên “command đã chạy”.

### Thêm contract khi thất bại

Quy định rõ: trạng thái cũ được giữ, file tạm có thể dọn; lỗi được trả ra; lần chạy sau có thể tái tạo output dựa trên input ban đầu. Nếu có external side effect không đảo ngược, cần idempotency key hoặc cơ chế bù trừ.

## 7. Phân loại side effects

Một job có thể tạo side effect ở nhiều nơi:

1. **Filesystem:** tạo/xóa/ghi/đổi tên file, đổi quyền.
2. **Process state:** thay `PATH`, `cwd`, `umask`, shell variables.
3. **Network:** gọi API, gửi email, đẩy artifact.
4. **Database:** insert, update, increment.
5. **Infrastructure:** khởi động dịch vụ, triển khai phiên bản, thay firewall.
6. **Observability:** ghi log, phát metric, tạo audit event.
7. **External tools:** một CLI có thể tự sinh cache, lock hoặc daemon.

Một bước ghi file snapshot có thể idempotent nhưng bước **gửi email** ngay sau đó thì không. Khi retry toàn job, email có thể được gửi lại dù báo cáo không đổi.

**Xem toàn bộ side effects**, không chỉ file chính.

## 8. Thiết kế desired state thay vì chuỗi lệnh không điều kiện

Hai tư duy khác nhau:

```text
Imperative: mỗi lần chạy, thêm một dòng mới vào config.
Desired state: bảo đảm config có đúng một cấu hình được yêu cầu.
```

Mẫu dễ tạo trùng:

```sh
printf '%s\n' 'APP_MODE=production' >> app.env
```

Một mẫu tốt hơn ở cấp ý tưởng:

```text
1. Đọc config hiện hành.
2. Parse đúng định dạng và kiểm tra quyền.
3. Tạo cấu hình mới từ nguồn tin cậy.
4. So sánh với trạng thái mong muốn.
5. Nếu khác, ghi bản mới an toàn; nếu giống, giữ nguyên.
```

Với dữ liệu có cấu trúc, ưu tiên **parser/serializer chính thức** thay vì `grep` rồi nối dòng. Kiểm tra substring có thể nhầm comment, định dạng hoặc nhiều key trùng.

## 9. `mkdir -p`: một thao tác hữu ích nhưng có giới hạn

Trên POSIX shell:

```sh
mkdir -p "$workdir"
```

Thường có thể chạy lại nếu `$workdir` đã tồn tại dưới dạng directory mà caller có quyền phù hợp.

### Những điểm không được bỏ qua

- Nếu path đã là **regular file**, lệnh có thể thất bại.
- Một directory hiện có chưa chắc có **owner/mode/ACL** bạn kỳ vọng.
- Path có thể chứa symlink.
- Tạo giữa chừng có thể gặp permissions hoặc filesystem read-only.
- Nếu `$workdir` rỗng hoặc không thuộc root được phép, script có thể thao tác sai chỗ.
- Trong môi trường nhiều người dùng, cần xem ai có quyền sửa directory cha.

**Idempotent không đồng nghĩa âm thầm bỏ qua mọi lỗi.** Sau `mkdir -p`, có thể kiểm tra hậu điều kiện như `[ -d "$workdir" ]` và kiểm tra ownership/mode khi chúng là phần contract.

## 10. Kiểm tra tồn tại không đủ xác nhận hoàn thành

Một mẫu thiếu tin cậy:

```sh
if [ -e "$output" ]; then
    printf 'Already done\n'
    exit 0
fi
```

Giả sử lần trước ghi file đến 30% rồi process bị kill: file vẫn tồn tại nhưng **không hợp lệ**.

### Cần kiểm tra điều gì?

Tùy bài toán:

- File có đúng loại và dung lượng hợp lý?
- JSON/CSV có parse được không?
- Schema/version có tương thích không?
- Checksum hoặc content hash có khớp expected input không?
- Manifest có ghi đúng job ID, input version và output generation không?
- Có dấu hiệu output đã được **commit**, không phải file đang ghi tạm?
- Các bước external side effect đã được xác nhận hay chưa?

Không dùng một file marker tự tạo không có atomicity làm “bằng chứng” nếu marker có thể được ghi **trước** khi data thật hoàn tất.

## 11. Skip, update, retry, fail và manual recovery

Một workflow nên phân biệt năm quyết định:

| Quyết định | Khi nào phù hợp | Trạng thái trả về |
| --- | --- | --- |
| **Skip** | Hậu điều kiện đã đạt và input version trùng. | Thành công, có lý do “unchanged”. |
| **Update** | Input mới hoặc output chưa đạt contract. | Chạy quy trình commit kiểm soát. |
| **Retry** | Lỗi tạm thời và thao tác cho phép thử lại. | Có giới hạn số lần/thời gian. |
| **Fail** | Input hỏng, quyền thiếu, policy sai hoặc lỗi không phục hồi tự động. | Nonzero + chẩn đoán. |
| **Manual recovery** | Không thể xác định external side effect đã xảy ra hay chưa. | Dừng, yêu cầu đối soát thay vì đoán. |

Một script “ổn định” không nhất thiết trả `0` ở mọi lần chạy. **Trả nonzero rõ ràng khi contract chưa đạt** giúp scheduler/CI đưa ra quyết định đúng.

## 12. Tránh phụ thuộc current working directory

Script được gọi từ:

```text
Terminal: /home/dev/project
Cron:     /home/dev
CI:       /workspace/job-42
Service:  /
```

có thể giải quyết `./config.json` thành bốn file khác nhau.

### Biện pháp

- Xác định rõ đường dẫn input/output bằng tham số hoặc cấu hình.
- Khi dữ liệu thuộc thư mục script, tìm **script directory** theo kỹ thuật của shell/OS đang dùng.
- Khi dữ liệu thuộc workspace, yêu cầu caller cấp `cwd`/workspace.
- Quote path chứa dấu cách.
- Tránh dùng `cd` vô điều kiện rồi quên khôi phục nếu script được source.
- Log workspace theo quy định redaction để phân tích lỗi.

**Đừng mặc định môi trường chạy lại giống phiên terminal phát triển.**

## 13. PATH và executable version là một phần của input

Hai lần gọi:

```sh
python --version
java -version
git --version
```

có thể được phân giải qua PATH tới **executable khác nhau** nếu profile, shim hoặc container image thay đổi.

### Hợp đồng cần ghi

- Công cụ nào được dùng, version nào được phép?
- Tên command hay đường dẫn executable tuyệt đối?
- Có version manager shim không?
- `PATH` được cấp từ đâu?
- Có alias/function trong interactive shell nhưng không trong non-interactive shell không?
- Có shell cache (`hash`) hoặc symlink alternatives không?
- Tool có đọc config từ HOME hoặc cwd không?

Khi kết quả phụ thuộc version, việc pin executable/container image và kiểm tra `--version` thường có giá trị hơn chỉ kiểm tra PATH chứa một directory.

## 14. Environment và locale làm kết quả khác nhau

Các biến:

```text
LANG
LC_ALL
LC_COLLATE
TZ
HOME
PATH
TMPDIR
JAVA_HOME
PYTHONPATH
NODE_OPTIONS
```

có thể làm thay đổi cách tool sort text, parse số/ngày, đọc config, chọn runtime hoặc lưu file tạm.

Ví dụ:

```sh
LC_ALL=C sort input.txt > output.txt
```

có thể cho thứ tự so sánh theo locale `C`, nhưng chỉ nên đặt khi **định nghĩa sản phẩm** muốn thứ tự đó. Nếu báo cáo cần sắp xếp theo ngôn ngữ người dùng, ép `C` có thể sai nghiệp vụ.

### Chốt input là gì?

Để deterministic, không chỉ lưu nội dung file; cần nêu rõ **locale, timezone, encoding và version tool** khi chúng ảnh hưởng đầu ra.

## 15. Không dựa vào thứ tự ngẫu nhiên của filesystem

Việc liệt kê file qua glob, `find`, `Get-ChildItem`, API directory iterator hoặc object enumeration **không phải lúc nào cũng cho thứ tự được bảo đảm giống nhau** trên mọi filesystem/runtime.

Nếu job tạo output bằng cách nối danh sách file, hãy quy định thứ tự:

```sh
find "$input_dir" -type f -print
```

chưa tự bảo đảm sort theo cách mong muốn.

### Khi dữ liệu chỉ chứa tên file thông thường

```sh
find "$input_dir" -type f -print | LC_ALL=C sort
```

có thể sắp theo text, nhưng tên file có newline sẽ làm giao thức **theo dòng** không an toàn. Với tên file tùy ý trên Unix, cần giải pháp **NUL-delimited** hoặc API filesystem phù hợp, tùy tool. Không suy một ví dụ `sort` đơn giản xử lý được mọi tên file.

## 16. Thời gian và randomness là input ẩn

Hai lần chạy:

```sh
date
```

sẽ cho kết quả khác vì đồng hồ thay đổi. Tạo UUID ngẫu nhiên hoặc temp filename mới cũng làm output khác.

**Điều đó không tự chứng minh job sai.** Hãy phân biệt:

- **Output nghiệp vụ:** có cần ổn định theo input?
- **Run metadata:** run ID, thời gian, temp name có thể khác.
- **Idempotency key:** phải ổn định đối với **cùng một yêu cầu nghiệp vụ**.
- **Generated timestamp:** nếu là dữ liệu nghiệp vụ, cần biết thời điểm chuẩn; nếu chỉ metadata, không dùng timestamp làm quyết định trùng lặp.

Đừng tạo idempotency key mới ngẫu nhiên **mỗi lần retry cùng thao tác**, vì server sẽ nghĩ đây là các yêu cầu khác nhau.

## 17. Umask và file permission trên lần chạy lại

Một lần chạy với `umask 022` có thể tạo file `0644`; lần khác với `umask 077` có thể tạo `0600`. Nếu file cũ đã tồn tại, thao tác ghi lại có thể **không đổi mode**, còn tạo file mới có thể cho mode khác.

### Contract cần xét

- File output có cần chỉ owner đọc?
- Group nào được phép truy cập?
- Directory cha có setgid/default ACL không?
- Job chạy dưới UID/GID nào?
- Temp file có tạo với quyền quá rộng không?
- Thao tác rename/replace có thay owner/mode/ACL của output không?

**Nội dung file giống nhau không có nghĩa trạng thái bảo mật giống nhau.** Không dùng `chmod 777` để xử lý lỗi rerun; chốt identity và permissions theo yêu cầu.

## 18. Tránh append không có khóa nhận dạng

Ví dụ không idempotent khi chạy lặp:

```sh
printf '%s\n' 'export TOOL_HOME=/opt/tool' >> "$HOME/.profile"
```

Mỗi lần chạy thêm một dòng. Một cách “sửa” là grep substring trước khi append, nhưng:

- Dòng có thể đã tồn tại trong comment.
- Có thể có biến tương tự trong dòng khác.
- Quote/escaping khác nhau.
- Có race giữa check và append.
- File profile có thể do tool khác quản lý.

### Lựa chọn bền vững

- Tách config do automation sở hữu thành **file riêng**.
- Dùng cú pháp include/source được quản trị rõ khi phù hợp.
- Quản lý một **block đánh dấu bằng định danh**, có parser hoặc tool config thích hợp.
- Thực hiện thay thế nội dung có kiểm soát, không cộng dồn.
- Không tự sửa profile user nếu automation chỉ cần biến môi trường trong một process.

## 19. Không dùng `grep -q` rồi append như transaction

Mẫu dễ race:

```sh
if ! grep -q '^APP_MODE=production$' "$config"; then
    printf '%s\n' 'APP_MODE=production' >> "$config"
fi
```

Hai process có thể cùng thấy “chưa có”, rồi cùng append. Ngoài ra, `! grep` có thể nhầm **status 1: không thấy** với **status 2: lỗi đọc/regex**. Và một dòng đúng không bảo đảm config không có dòng mâu thuẫn khác.

### Kết luận

- Kiểm tra trước không phải khóa.
- Exit code của lệnh kiểm tra phải được phân loại.
- Không chỉnh config có cấu trúc bằng append thuần nếu cần trạng thái duy nhất.
- Khi concurrent writers tồn tại, cần lock/transaction/atomic compare-and-swap theo backing store.

## 20. “Overwrite” cũng chưa chắc idempotent theo mọi nghĩa

Một script ghi:

```sh
printf '%s\n' 'result=42' > report.txt
```

Hai lần chạy cho cùng **nội dung** trong điều kiện ổn định, nhưng:

- `mtime` thay đổi mỗi lần.
- Có thể đổi owner/mode nếu file bị xóa rồi tạo mới.
- Consumer có thể thấy file tạm bị rỗng trong lúc truncation.
- Nếu process chết giữa chừng, file có thể chỉ còn một phần.
- Backup/sync watcher có thể phản ứng mỗi lần file được viết.
- File tồn tại trước đó có thể chứa dữ liệu thủ công cần bảo vệ.

Vì vậy phải định nghĩa rõ **trạng thái nào cần ổn định** và **cách công bố output**. Nếu mtime, nội dung và atomic visibility quan trọng, dùng compare-then-publish có điều kiện thay vì ghi đè vô điều kiện.

## 21. Ghi file tạm trước khi công bố

Một mô hình thường hữu ích:

```text
1. Xác định output cuối từ job ID, không dùng path động tùy ý.
2. Tạo temp trong directory do job sở hữu.
3. Ghi toàn bộ nội dung vào temp.
4. Validate nội dung, trạng thái và checksums.
5. Nếu output hiện tại đã đúng, giữ nguyên output.
6. Nếu cần thay, publish theo cơ chế rename/replace phù hợp.
7. Sau commit, xác minh hậu điều kiện.
8. Cleanup temp và trả exit status.
```

### Vì sao temp cùng filesystem?

Một thao tác **rename** file trong cùng filesystem thường có thể cung cấp atomicity ở cấp **đổi tên entry**; chuyển qua filesystem khác có thể biến thành copy + delete và không còn tính chất đó.

**Không suy atomic rename đồng nghĩa crash durability**. Nếu cần chịu mất điện, chương trình có thể phải `fsync` nội dung file, directory và dùng storage protocol phù hợp. Shell `mv` không tự bảo đảm toàn bộ điều này trên mọi OS/filesystem.

## 22. Cần phân biệt create-only và replace-existing

Hai bài toán:

- **Create-only:** nếu output cuối chưa tồn tại, công bố một kết quả mới; nếu có thì không được ghi đè.
- **Replace:** nếu output đã tồn tại, thay bằng thế hệ mới đã validate.

Một `mv` mặc định có thể ghi đè output tùy OS/options. Kiểm tra `if [ ! -e "$output" ]` trước `mv` **không loại race** với process khác tạo file trong khoảng giữa.

### Giải pháp theo yêu cầu

- Create-only với cạnh tranh: cần API có **create-exclusive** hoặc transaction, không chỉ test-then-write.
- Replace: cần cơ chế atomic replace phù hợp platform, backup/rollback khi cần.
- Many-file transaction: một rename không gộp tất cả thay đổi thành đơn vị atomic.
- Storage remote: phải xem contract của server/object store/DB; không giả định giống local POSIX rename.

## 23. POSIX shell: ví dụ tạo output idempotent trong lab riêng

Đây là ví dụ **chỉ làm việc với một directory tạm do người học tạo**, không thay file production. Sử dụng `mktemp` và `cmp` nếu có trên hệ Unix-like:

```sh
#!/bin/sh
set -eu
umask 077

lab=$(mktemp -d "${TMPDIR:-/tmp}/stable-run.XXXXXXXX") || exit 1
printf 'LAB_DIR=%s\n' "$lab"

output="$lab/report.txt"
candidate="$lab/candidate.txt"

make_report() {
    printf '%s\n' 'report-version=1' 'count=42'
}

make_report > "$candidate"

if [ -f "$output" ] && cmp -s "$candidate" "$output"; then
    printf 'UNCHANGED\n'
else
    mv -- "$candidate" "$output"
    printf 'PUBLISHED\n'
fi

if [ -f "$candidate" ]; then
    printf 'Candidate remained; inspect before cleanup\n' >&2
fi

printf 'Output:\n'
cat -- "$output"
```

### Giới hạn và ý nghĩa

- Ví dụ tạo **directory mới** mỗi lần để minh họa `mktemp`; để thử rerun **cùng trạng thái**, phải giữ và truyền lại **cùng lab directory** hoặc dùng phiên bản có path lab cố định do người học chọn. Nếu mỗi lần tạo lab mới thì không chứng minh rerun trên cùng đối tượng.
- `mv --`, `cat --` không phải option được bảo đảm trên mọi Unix; GNU/BSD thường hỗ trợ. Điều chỉnh theo platform.
- Đây là minh họa tuần tự, **không an toàn concurrency** nếu nhiều process cùng ghi output.
- Candidate path cố định trong directory riêng; với concurrent jobs cần tên temp riêng và cơ chế đồng bộ.
- `cmp -s` trả nonzero cho cả nội dung khác và lỗi đọc; script nghiêm ngặt phải phân loại nếu cần.
- Không có `trap` dọn tự động để người học có thể kiểm tra lab; chỉ xóa đúng path bạn tạo theo quy trình an toàn.
- File ghi xong nhưng chưa bảo đảm durability khi mất điện.

**Mục tiêu của ví dụ là nhận diện các bước commit**, không phải mẫu production drop-in.

## 24. Bản lab chạy lại cùng directory

Để quan sát lần 1/lần 2, tạo **một** directory lab do bạn sở hữu và dùng cùng đường dẫn:

```sh
lab=$(mktemp -d "${TMPDIR:-/tmp}/rerun-check.XXXXXXXX") || exit 1
printf 'Use this LAB for both runs: %s\n' "$lab"
```

Sau đó thực hiện hai lần **cùng logic** trên `$lab`:

```sh
output="$lab/status.txt"
temp="$lab/status.new"

printf '%s\n' 'version=1' 'ready=true' > "$temp"

if [ -f "$output" ]; then
    if cmp -s "$output" "$temp"; then
        printf 'UNCHANGED\n'
    else
        mv "$temp" "$output"
        printf 'UPDATED\n'
    fi
else
    mv "$temp" "$output"
    printf 'CREATED\n'
fi
```

### Đọc kết quả đúng

- Lần 1: dự kiến `CREATED`.
- Lần 2: dự kiến `UNCHANGED` khi output không bị sửa và không có lỗi I/O.
- File `$temp` ở lần 2 vẫn tồn tại, vì vậy ví dụ cần **cleanup có chủ đích** hoặc đổi cách sinh temp; không coi việc không cập nhật output là hoàn thành tất cả housekeeping.
- Không chạy đồng thời hai bản để kết luận an toàn concurrency.
- Việc tạo tên temp cố định trong lab riêng chỉ phù hợp môi trường học có **một writer**.

Để làm workflow production, phải thiết kế temp naming, error branch, lock và cleanup đầy đủ.

## 25. Tiện ích `cmp`: phân biệt khác nhau với lỗi

Trên nhiều hệ POSIX/GNU, `cmp` trả:

- `0`: hai file giống nhau.
- `1`: hai file khác nhau.
- `2` (hoặc mã lỗi khác theo implementation): có lỗi.

Mẫu:

```sh
if cmp -s "$candidate" "$output"; then
    printf 'Same content\n'
else
    rc=$?
    case "$rc" in
        1) printf 'Different content\n' ;;
        *) printf 'Cannot compare files (rc=%s)\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

Giả sử **cả hai file đã tồn tại**, đây là một cách phân biệt kết quả. Không dùng `if ! cmp ...; then rc=$?` rồi mong `rc` giữ lỗi của `cmp`, vì trong nhánh `then`, `$?` phản ánh trạng thái đảo của `!`.

**Quan trọng:** Một compare thành công không phải lock. Input có thể đổi trước bước publish.

## 26. Giữ nguyên kết quả đã đúng

Giả sử `report.txt` đã có nội dung đúng. Không thay file trong lần chạy lại đem lại lợi ích:

- Không đổi `mtime` không cần thiết.
- Không kích hoạt watcher/backup vô ích.
- Không tạo bản lịch sử giả.
- Không thay inode/mode/owner ngoài ý định.
- Giảm I/O và xung đột với consumer.

Nhưng nếu **quyền file sai** theo contract, “nội dung giống nhau” chưa đủ để skip. Trạng thái mong muốn có thể bao gồm cả `mode`, `owner`, `group`, ACL và checksum.

**Quy tắc:** So sánh chính xác các phần của state mà hợp đồng yêu cầu, không chỉ một dấu hiệu thuận tiện.

## 27. Atomicity không giải quyết concurrency hoàn toàn

Hai process A và B:

```text
A: đọc output phiên bản cũ
B: đọc output phiên bản cũ
A: chuẩn bị output A
B: chuẩn bị output B
A: rename output A thành final
B: rename output B thành final
```

Mỗi rename có thể atomic về **visibility**, nhưng kết quả cuối là B, và A có thể báo success dù output vừa bị B thay. Nếu hai input khác nhau, đây là lỗi *lost update*.

### Tùy bài toán

- Nếu mọi process tạo cùng content cho **cùng version**, kết quả có thể vô hại nhưng lãng phí.
- Nếu cần serialize writers, dùng lock.
- Nếu cần phát hiện update cạnh tranh, dùng version/checksum + conditional write hoặc transaction.
- Nếu dùng DB/object store, tận dụng CAS/ETag/unique constraint thay vì file lock cục bộ.
- Không tạo lock toàn hệ thống nếu có thể khóa **theo job key**.

## 28. Lock khác marker hoàn thành

Hai loại state:

| Loại | Nghĩa | Thời gian sống |
| --- | --- | --- |
| **Lock** | Có process đang giữ quyền sửa tài nguyên. | Chỉ trong critical section; phải release. |
| **Completion marker** | Một version của công việc đã đạt hậu điều kiện. | Có thể tồn tại qua nhiều lần chạy. |

Một file có tên `.lock` **không tự là lock an toàn** nếu chỉ:

```sh
[ ! -e .lock ] && touch .lock
```

giữa hai lệnh có race. Tương tự, việc thấy `.done` không tự chứng minh kết quả vẫn còn đúng khi input hoặc output đã thay đổi.

**Đừng dùng marker hoàn thành làm khóa và đừng dùng lock còn sót làm bằng chứng hoàn thành.**

## 29. `flock` trên Linux: khóa bằng file descriptor

Trên các hệ có tiện ích `flock` của util-linux, một mẫu lệnh có thể là:

```sh
flock -n /path/to/job.lock command args
```

hoặc trong Bash/Linux:

```bash
exec 9>"$lock_file"
if ! flock -n 9; then
    printf 'Another instance is running\n' >&2
    exit 75
fi

# Critical section: đọc trạng thái rồi cập nhật.
```

**Đường dẫn lock phải thuộc directory được kiểm soát**; không dùng path từ input không tin cậy. `exec 9>` có thể tạo file lock và thay metadata; đây là phần thiết kế cần được duyệt.

### Giới hạn

- `flock` không phải công cụ POSIX bắt buộc có ở mọi Unix-like.
- Semantics của lock trên network filesystem phụ thuộc protocol/mount.
- Tất cả writers phải **tuân cùng một cơ chế lock**.
- Khóa có thể gắn với open file description/file descriptor, không phải “file tồn tại”.
- Trạng thái sau crash, process fork/exec và inheritance của FD cần xét theo runtime.
- Lock không tự đảm bảo commit file atomic hoặc API transaction.

**Không dùng `flock` để bảo vệ tác vụ bên ngoài nếu những writers khác không cùng khóa.**

## 30. Khóa bằng `mkdir`: tạo directory có tính cạnh tranh

Trong một số filesystem, thao tác tạo directory chỉ thành công cho **một** process tại một thời điểm nếu cùng path. Một mẫu conceptual:

```sh
if mkdir "$lock_dir" 2>/dev/null; then
    printf 'Lock acquired\n'
else
    printf 'Lock not acquired or filesystem error\n' >&2
    exit 75
fi
```

Khác với test-then-touch, **chính thao tác tạo directory** quyết định ai thắng.

### Nhưng phải thiết kế release và stale state

- Directory lock phải nằm trong vùng sở hữu/kiểm soát.
- Sau crash, directory có thể còn tồn tại.
- Không tự xóa lock sau timeout nếu không chắc owner đã dừng; job khác có thể vẫn chạy.
- Phải tránh xóa lock của process khác khi recovery.
- Với NFS/object storage, kiểm tra semantics thực tế.
- Không dùng path chứa input động chưa validate.

Một bài lab đơn giản chỉ minh họa tính phân biệt **acquire success/fail**; production cần protocol ownership/token và recovery rõ.

## 31. Lock “stale” không được xóa chỉ vì nhìn thấy PID cũ

Một số script ghi PID vào lock file rồi thấy PID không tồn tại thì xóa. Các vấn đề:

- PID có thể được hệ thống tái sử dụng.
- Process khác cùng PID có thể không phải owner.
- Kiểm tra PID và xóa lock có race.
- Lock có thể thuộc một host khác trên shared storage.
- Clock skew làm logic timeout sai.
- File lock có thể là artifact cũ nhưng được dùng bởi cơ chế khác.

### Tư duy tốt hơn

- Dùng primitive lock được OS/runtime hỗ trợ khi có thể.
- Nếu cần lease phân tán, dùng storage có **lease/conditional update**.
- Ghi token/owner metadata để chẩn đoán, nhưng đừng coi PID text là khóa tuyệt đối.
- Tài liệu hóa quy trình recovery thủ công cho các trạng thái không chắc chắn.

**Không thực hiện `rm -rf "$lock_dir"` dựa chỉ trên suy đoán từ timestamp**.

## 32. Không dùng `sleep 1` để “chờ ổn định” dữ liệu

Một job có thể viết:

```sh
some-producer &
sleep 1
read-the-result
```

Cách này phụ thuộc tốc độ máy, tải hệ thống và scheduling. Máy nhanh có thể đủ, CI chậm có thể không.

### Thay bằng điều kiện cụ thể

- Chờ process producer kết thúc bằng `wait`.
- Chờ một **readiness condition** có protocol.
- Dùng timeout có giới hạn và phân biệt lỗi.
- Kiểm tra file đã **được commit**, không phải chỉ tồn tại.
- Nếu có API/event, dùng nó thay polling tùy ý.

**Thời gian chờ không phải bằng chứng trạng thái hoàn thành.**

## 33. Child process và `wait` trong Bash

Ví dụ:

```bash
#!/usr/bin/env bash
set -u

some_tool --check &
child_pid=$!

if wait "$child_pid"; then
    printf 'Child completed successfully\n'
else
    child_rc=$?
    printf 'Child failed with rc=%s\n' "$child_rc" >&2
    exit "$child_rc"
fi
```

Đây là mẫu trạng thái; `some_tool` chỉ là placeholder.

### Điểm quan trọng

- `$!` cho biết PID/job theo quy tắc shell sau khởi chạy background.
- `wait` cho phép nhận status của child theo context.
- Chờ một file xuất hiện **không thay** việc thu exit code.
- Nếu producer tạo process cháu rồi thoát, `wait` của wrapper không tự bảo đảm cháu đã xong.
- Khi có nhiều child, cần quản lý từng status hoặc một cơ chế tập hợp phù hợp.

Lần chạy lại chỉ nên bắt đầu khi trạng thái producer được xác định theo hợp đồng.

## 34. Cleanup phải bảo toàn exit status

Một script tạo temp rồi dọn dẹp có thể gặp:

```sh
work_command
cleanup_command
```

Nếu `cleanup_command` thành công, status cuối có thể bị hiểu là `0` dù `work_command` lỗi; nếu cleanup lỗi, nó cũng có thể che lỗi gốc.

### Mẫu POSIX shell kiểm soát rõ

```sh
#!/bin/sh
set -u

work_rc=0

if do_work; then
    work_rc=0
else
    work_rc=$?
fi

if do_cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

if [ "$work_rc" -ne 0 ]; then
    exit "$work_rc"
fi

exit "$cleanup_rc"
```

`do_work`/`do_cleanup` là **functions giả định** cần được định nghĩa trong script thật. Quy tắc trả status là lựa chọn nghiệp vụ: ở đây lỗi công việc có ưu tiên, còn lỗi cleanup được trả nếu công việc thành công.

**Không dùng `! do_work` rồi lấy `$?` như status gốc**. Luôn chụp status ngay tại điểm cần đo.

## 35. `trap` giúp dọn temp nhưng không làm workflow thành transaction

Trên POSIX shell:

```sh
#!/bin/sh
set -u
temp_file=''

cleanup() {
    rc=$?

    trap - 0

    if [ -n "$temp_file" ] && [ -f "$temp_file" ]; then
        rm -f -- "$temp_file"
    fi

    exit "$rc"
}

trap 'cleanup' 0

# Những bước ghi temp và publish được đặt ở đây.
```

### Giới hạn của mẫu

- `rm --` phổ biến trên GNU/BSD nhưng không phải universal POSIX syntax; chọn đúng target.
- `temp_file` phải được tạo và ràng buộc trong directory đáng tin; đừng để user chọn tùy ý.
- Trap `EXIT`/`0` không chạy khi process bị `SIGKILL`, mất điện hoặc hệ thống crash.
- Không được xóa path đã được publish chỉ vì variable temp chưa được reset.
- Nếu cleanup cần ghi log, phải đảm bảo `exit "$rc"` còn giữ lỗi nghiệp vụ.
- Trap signal INT/TERM cần thiết kế riêng nếu muốn phản ánh signal exit convention.

**Trap hỗ trợ housekeeping, không thay atomic commit, recovery hoặc durability.**

## 36. Thận trọng với `set -e`

Nhiều script bắt đầu:

```sh
set -e
```

rồi nghĩ mọi lỗi đều được xử lý. Nhưng `errexit` có ngoại lệ trong `if`, `while`, `&&`, `||`, pipelines, subshells, functions và nhiều ngữ cảnh; chi tiết khác nhau theo shell.

Ví dụ không phù hợp:

```sh
set -e
do_work
rc=$?
```

Nếu `do_work` lỗi ở ngữ cảnh làm `set -e` có hiệu lực, shell có thể **thoát trước khi gán `rc`**.

### Khi phải xử lý chính xác

```sh
if do_work; then
    rc=0
else
    rc=$?
fi
```

Mẫu `if` thu status rõ ràng, kể cả khi có `set -e`, nhưng hàm `do_work` vẫn cần tự xử lý lỗi bên trong theo context. Không dùng `set -e` làm thay thế thiết kế từng trạng thái thất bại.

## 37. `pipefail` và lỗi của bước ở giữa pipeline

Trong POSIX shell mặc định:

```sh
producer | transform | consumer
```

exit status của pipeline thường phản ánh **command cuối** theo quy tắc shell, không tự nói rõ producer hoặc transform có lỗi hay không.

Bash và một số shell khác có:

```bash
set -o pipefail
```

để thay quy tắc status của pipeline. Nhưng **`pipefail` không phải tùy chọn POSIX phổ quát** trên mọi `/bin/sh`.

### Khi cần quyết định chính xác

- Chạy bước thành từng stage và lưu temp có kiểm soát.
- Thu status của từng process theo cơ chế shell/runtime.
- Nếu là Bash, hiểu `PIPESTATUS` hoặc `pipefail` đúng ngữ cảnh.
- Không để `tee`, `echo`, `cat` hoặc logger che status công việc.
- Kiểm tra cả output đã validate, không chỉ `0`.

Một workflow có thể trả `0` ở stage cuối nhưng output thiếu dữ liệu vì stage đầu thất bại.

## 38. Không dựa vào `tee` như bảo đảm thành công

Một ví dụ:

```sh
important_command | tee run.log
```

Trong môi trường không có `pipefail`, pipeline có thể báo status của `tee` thay vì `important_command`.

### Phương án tùy hệ

Trong Bash:

```bash
set -o pipefail
important_command | tee run.log
rc=$?
```

Ở đây `$?` là status của **pipeline theo pipefail**, không tự mang danh sách status của từng command; nếu cần phân biệt, phải thu từng status ngay bằng cơ chế phù hợp.

**Không thêm redirect/logging rồi mặc định CI vẫn thấy lỗi đúng.** Sau bất kỳ thay đổi I/O nào, kiểm tra lại error propagation.

## 39. Retry phải dựa trên loại lỗi

Không phải lỗi nào cũng nên retry:

| Lỗi | Thường nên làm |
| --- | --- |
| Timeout mạng tạm thời | Có thể retry, với backoff và idempotency. |
| HTTP 429/rate limit | Tuân Retry-After hoặc policy được phép. |
| HTTP 400/input sai | Fail rõ, không retry cùng input vô hạn. |
| File bị thiếu vì path sai | Sửa contract/path, không ngủ rồi retry mù quáng. |
| Permission denied | Kiểm tra identity/ACL, không tự sudo. |
| Output đã tồn tại đúng version | Skip có xác nhận, không retry write. |
| External side effect không rõ đã commit chưa | Đối soát theo key/server state trước retry. |
| Lỗi disk full/read-only | Fail/alert, không ghi lặp vô hạn. |

Lặp lại không giới hạn có thể làm tắc dịch vụ, gây duplicate request hoặc tăng chi phí.

## 40. Backoff có giới hạn, không dùng busy loop

Một retry loop nên có:

- Số lần tối đa.
- Thời gian chờ tăng dần/hợp lý.
- Có thể có jitter để tránh nhiều job cùng retry đồng thời.
- Deadline tổng.
- Phân loại lỗi có thể thử lại.
- Giữ **cùng idempotency key** khi retry cùng request.
- Ghi attempt number và trạng thái cuối.

### Ví dụ khái niệm

```text
Attempt 1 → lỗi kết nối tạm thời
Wait theo policy
Attempt 2 → lỗi kết nối tạm thời
Wait theo policy
Attempt 3 → thành công
→ verify hậu điều kiện, kết thúc
```

Không dùng `while true; do ...; done` không giới hạn cho thao tác có side effect. **Backoff là chính sách sức tải, không phải cơ chế chống duplicate**.

## 41. At-least-once và exactly-once

Nhiều scheduler, queue consumer và webhook có mô hình **at-least-once delivery**: một job hoặc event có thể được giao nhiều lần, nhất là khi acknowledgment bị mất.

Ví dụ:

```text
Client gửi request cập nhật.
Server xử lý thành công.
Response bị mất trên đường mạng.
Client retry cùng request.
```

Client **không thể suy từ timeout rằng server chưa thực thi**.

### Hệ quả

- Nếu request có side effect, cần key nhận dạng ổn định hoặc transaction.
- “Exactly once” end-to-end rất khó; thường đạt bằng **at-least-once + idempotent effect / deduplication** trong một phạm vi dữ liệu.
- Không tạo id mới cho mỗi lần retry cùng logical operation.
- Không nhầm **message delivery** với **business effect**.
- Cần chiến lược khi key đã tồn tại nhưng payload khác.

Đối với API thanh toán, gửi thông báo hoặc tạo tài nguyên, dùng cơ chế idempotency chính thức của dịch vụ khi được hỗ trợ.

## 42. Idempotency key và fingerprint input

Một key có thể gắn với:

```text
job-type + tenant-id + business-period + input-version
```

Ví dụ conceptual:

```text
monthly-report:tenant-42:2026-11:dataset-v3
```

Nếu retry cùng job, **giữ key**. Nếu input thực sự đổi sang version v4, có thể cần một logical operation mới.

### Đừng dùng key tùy tiện

- Không chỉ dựa vào timestamp hiện tại.
- Không ghép input từ user mà không canonicalize/validate.
- Key phải không va chạm trong phạm vi tác vụ được định nghĩa.
- Quy định retention và lifecycle của deduplication record.
- Khi server nhận cùng key nhưng payload khác, nên reject hoặc tuân contract rõ.
- Nếu có nhiều tenant, cần namespace key theo quyền truy cập.

**Hash nội dung** có thể hữu ích, nhưng không tự thay business identity khi hai operation cùng payload vẫn phải thực hiện riêng.

## 43. Database: upsert và unique constraint

Một tác vụ ghi database có thể dùng:

```text
INSERT event WHERE key unique
```

hoặc một lệnh upsert có điều kiện theo API của database.

### Vì sao tốt hơn check-then-insert?

Hai process đều có thể kiểm tra “không tồn tại” rồi cố insert. **Unique constraint hoặc transaction tại database** mới giúp giải quyết cạnh tranh theo rule server.

Ví dụ conceptual:

```text
Unique key: (tenant_id, report_period, input_version)
Repeated insert: database từ chối trùng hoặc trả bản đã có
```

Nhưng upsert **không tự idempotent** nếu logic mỗi lần vẫn:

```text
counter = counter + 1
```

hoặc luôn cập nhật `updated_at=now()` và làm thay đổi state theo nghĩa nghiệp vụ.

Cần xem toàn bộ phép cập nhật, không chỉ tên API “upsert”.

## 44. Side effect gửi email hoặc webhook

Một workflow:

```text
1. Tạo báo cáo.
2. Gửi email báo cáo.
3. Ghi marker "done".
```

Nếu email đã gửi nhưng process crash trước bước 3, lần rerun có thể **gửi lại email**.

### Cách nghĩ phù hợp

- Lưu trạng thái theo job ID và phiên bản.
- Dùng outbox pattern hoặc queue transaction phù hợp kiến trúc.
- Nếu external provider có idempotency key, sử dụng đúng contract.
- Nếu không có, có thể cần chấp nhận at-least-once delivery và deduplication ở consumer.
- Phân biệt **trạng thái đã yêu cầu gửi** với **đã được provider chấp nhận** và **đã được người nhận thực sự nhận**.
- Không ghi marker “sent” trước khi biết hậu điều kiện theo policy.

Không tự khẳng định “exactly once” chỉ từ một file `.sent` nằm cạnh script.

## 45. Artifact và checksum: đừng tin tên file

Một build tạo:

```text
dist/app.tar.gz
```

và skip nếu file đã tồn tại. Khi source đổi, output có cùng filename nhưng nội dung đã cũ.

### Cần liên hệ output với input

- Source revision/tag.
- Config version.
- Toolchain/container image digest.
- Dependency lockfile.
- Build options.
- Input content hash.
- Output artifact hash.

Một manifest có thể lưu **fingerprint** để xác nhận output thuộc input version mong muốn. Nhưng manifest phải được cập nhật **cùng logic commit**; nếu ghi trước artifact, việc crash có thể để lại marker sai.

**Cache key không phải “latest”** nếu môi trường không cho biết latest nào.

## 46. Reproducible build và byte-for-byte repeatability

Hai build cùng source có thể tạo archive khác byte vì:

- Timestamp của entry.
- Thứ tự file.
- Metadata owner/group.
- Random build IDs.
- Absolute source paths.
- Toolchain/dependency version.
- Locale/timezone.
- Nondeterministic parallel execution.

### Thiết kế

- Pin toolchain và dependencies.
- Ổn định sort order.
- Chuẩn hóa timestamp/metadata khi định dạng hỗ trợ.
- Không nhúng path cá nhân vào artifact nếu không cần.
- Dùng build flag hỗ trợ reproducible output.
- Kiểm tra hash giữa hai build độc lập.
- Ghi lại môi trường để giải thích khác biệt.

**Idempotent deploy** không nhất thiết tạo archive byte-identical; nhưng nếu yêu cầu tính tái lập của artifact, phải thiết kế riêng cho điều đó.

## 47. PowerShell: Test-Path chỉ là bước kiểm tra

Trong PowerShell:

```powershell
if (Test-Path -LiteralPath $target) {
    Write-Output 'Target exists'
}
```

Lệnh không chứng minh target có **nội dung, schema hoặc version đúng**.

### Cần phân biệt

- `Test-Path -PathType Leaf` với directory path.
- File có thể là symlink/reparse point tùy filesystem.
- Có race giữa kiểm tra và ghi.
- `Get-Content` có encoding/line ending khác theo PowerShell version.
- `Set-Content`/`Out-File` thường thay nội dung và mtime; không tự atomic.
- `-Force` là tùy chọn thao tác, **không phải bảo đảm an toàn concurrency**.

Nếu dữ liệu là JSON, dùng `ConvertFrom-Json`/parser phù hợp và kiểm tra schema; không grep substring làm bằng chứng state.

## 48. PowerShell: tạo nội dung mong muốn trong thư mục lab

Ví dụ PowerShell (chỉ trên **thư mục thử nghiệm mới**, không dùng với production):

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) (
    'stable-run-' + [guid]::NewGuid().ToString('N')
)

[IO.Directory]::CreateDirectory($lab) | Out-Null

$target = Join-Path $lab 'status.txt'
$desired = "version=1`nready=true`n"

[IO.File]::WriteAllText(
    $target,
    $desired,
    [Text.UTF8Encoding]::new($false)
)

$actual = [IO.File]::ReadAllText(
    $target,
    [Text.Encoding]::UTF8
)

Write-Output "Lab=$lab"
Write-Output "ContentMatches=$($actual -ceq $desired)"
```

### Lưu ý

- Đoạn này tạo **directory riêng** và file lab, không thay cấu hình hệ thống.
- **Không phải mẫu atomic write**: `WriteAllText` trực tiếp có thể truncate nếu bị gián đoạn.
- Trên Windows PowerShell 5.1, cú pháp khởi tạo `.new()` và behavior của một số .NET types cần kiểm tra; trong ví dụ này nên chạy trên PowerShell 7+. Có thể dùng `New-Object Text.UTF8Encoding $false` trên môi trường cũ.
- Nếu chạy lại toàn bộ đoạn, nó tạo **lab mới**, không chứng minh idempotence trên cùng target.
- Muốn kiểm tra rerun, giữ `$lab` và thực hiện phần compare/update trên **cùng đường dẫn**.

## 49. PowerShell: chỉ ghi khi nội dung khác

Với `$target` và `$desired` từ lab trước:

```powershell
if (Test-Path -LiteralPath $target -PathType Leaf) {
    $existing = [IO.File]::ReadAllText(
        $target,
        [Text.Encoding]::UTF8
    )
}
else {
    $existing = $null
}

if ($existing -cne $desired) {
    [IO.File]::WriteAllText(
        $target,
        $desired,
        [Text.UTF8Encoding]::new($false)
    )
    Write-Output 'UPDATED'
}
else {
    Write-Output 'UNCHANGED'
}
```

**Đây vẫn chỉ là ví dụ single-writer.** Cách kiểm tra trước rồi ghi trực tiếp có race và không atomic khi process bị kill. Trong workflow production, cần temp + commit phù hợp và concurrency control nếu nhiều writers.

### Kết luận

- Một lần chạy thay nội dung theo desired value.
- Lần sau giữ nguyên file nếu text khớp.
- Mtime của file không cần đổi khi kết quả đã đúng.
- Nhưng mode/ACL, concurrent update và crash durability vẫn chưa được giải quyết.

## 50. PowerShell: không nhầm `try/finally` với commit

Một khung PowerShell:

```powershell
$completed = $false

try {
    # Thực hiện thao tác có kiểm soát.
    $completed = $true
}
catch {
    Write-Error -ErrorRecord $_
    throw
}
finally {
    # Cleanup tài nguyên do invocation sở hữu.
    # Không tự xóa output đã commit.
}

if (-not $completed) {
    throw 'Operation did not complete'
}
```

`finally` chạy trong các trường hợp rời block thông thường, nhưng không bảo đảm chạy khi process bị `Stop-Process -Force`, hệ điều hành mất điện hay runtime crash.

### `-ErrorAction Stop` quan trọng với cmdlet

Một số lỗi PowerShell cmdlet mặc định là **non-terminating errors**: chúng không nhất thiết đi qua `catch`. Khi cần fail-fast theo contract, sử dụng:

```powershell
Get-Content -LiteralPath $path -ErrorAction Stop
```

để chuyển loại lỗi tương ứng thành terminating error. Với **native executable**, cần thu `$LASTEXITCODE` và so theo contract; `try/catch` không tự đảm bảo mọi nonzero native status đều trở thành exception trên mọi PowerShell version/settings.

## 51. PowerShell: trả mã thoát của native command chính xác

Ví dụ với native executable đã được tin cậy:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE

Write-Output "Tool exit code: $rc"

if ($rc -ne 0) {
    exit $rc
}
```

`$LASTEXITCODE` cần được lấy ngay sau command cần đo. Đừng chạy một native tool khác rồi mới lấy status, vì giá trị có thể bị thay đổi.

### Nếu dùng `Start-Process`

```powershell
$p = Start-Process -FilePath $exe -ArgumentList '--check' `
    -Wait -PassThru
$rc = $p.ExitCode
```

Khác biệt: `.ExitCode` của process object, không phải mặc định `$LASTEXITCODE` của direct native invocation.

Khi tool có exit codes đặc biệt, ví dụ success-with-warnings, **đừng ép mọi nonzero thành thất bại** nếu contract không nói vậy.

## 52. CMD/batch: kiểm tra có chủ đích trước khi tạo

Trong batch, một đoạn:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LAB_DIR=C:\Work\LabOnly"

if not exist "%LAB_DIR%\." (
    mkdir "%LAB_DIR%"
    if errorlevel 1 (
        echo Cannot create lab directory. 1>&2
        exit /b 2
    )
)

if not exist "%LAB_DIR%\." (
    echo Lab directory is missing. 1>&2
    exit /b 3
)

echo Directory is available.
endlocal & exit /b 0
```

**Chỉ là ví dụ minh họa**; thay path bằng directory bạn sở hữu nếu thử. Không tạo/đổi path production bằng bài lab.

### Giới hạn

- Hai process có thể cạnh tranh giữa `if not exist` và `mkdir`.
- `%LAB_DIR%` được CMD mở rộng khi parse; với path không tin cậy có `%`, `!`, `"`, `&`, `(`, `)`, lệnh có thể hỏng hoặc đổi nghĩa.
- `if errorlevel N` nghĩa là **status >= N** đối với các mã thích hợp, không phải kiểm tra bằng đúng `N`.
- `setlocal` giới hạn biến local trong batch, nhưng không phục hồi filesystem đã thay.
- Không dùng check-then-create làm khóa concurrency.

Nếu cần xử lý dữ liệu/path tùy ý, PowerShell hoặc API process/filesystem có ranh giới dữ liệu tốt hơn CMD command string.

## 53. CMD: tránh `echo` append trong file cấu hình lặp lại

Một câu lệnh thường thấy:

```bat
echo APP_MODE=production>>C:\Work\app.env
```

Mỗi lần chạy sẽ append, tạo trùng nếu file là **cấu hình dạng snapshot**.

### Hướng xử lý

- Sở hữu file config riêng và sinh nội dung đầy đủ từ nguồn đáng tin.
- Dùng tool config chính thức thay cho `echo >>`.
- Kiểm tra version/content trước khi thay.
- Dùng cơ chế ghi temp/replace có kiểm soát, không trực tiếp truncate production file.
- Kiểm soát code page/Unicode/newline.
- Đừng ghép dữ liệu chưa tin cậy vào CMD source.

Thêm `if not exist` có thể tránh duplicate ở trường hợp đơn giản, nhưng không xác nhận file **đã hoàn chỉnh hoặc đúng version**.

## 54. Windows `robocopy`: status cần đọc theo contract

Một job đồng bộ file trên Windows có thể dùng `robocopy`, nhưng các exit codes của công cụ này không giống quy ước “chỉ `0` là thành công”.

Theo contract thường gặp của Robocopy, các mã **dưới 8** có thể chỉ là trạng thái đã copy, có khác biệt hoặc cảnh báo không nghiêm trọng; mã **8 trở lên** thường chỉ lỗi copy. Luôn đối chiếu tài liệu và options của version sử dụng.

### Tránh cấu hình phá dữ liệu

- Không dùng `/MIR` trong lab hoặc với đích chưa rà soát: mirror có thể **xóa nội dung đích** không có ở nguồn.
- Không kết luận một rerun là an toàn chỉ vì Robocopy trả `0`.
- Tùy options, tool có thể copy lại file, đổi timestamps, ACL hoặc overwrite.
- Cần kiểm tra source/target path, exclusions và policy khi có symlinks.
- Trong batch, chụp `%ERRORLEVEL%` ngay sau `robocopy` trước command log khác.

**Đừng tự copy dữ liệu production bằng một ví dụ ngắn** khi chưa có chính sách restore và dry run được tool hỗ trợ.

## 55. Scheduler có thể kích hoạt trùng nhau

Các cơ chế như cron, systemd timers, Windows Task Scheduler, CI schedules hoặc Kubernetes CronJobs có thể gặp:

- Job trước chưa kết thúc thì lần mới bắt đầu.
- Retry do runner bị gián đoạn.
- Hai node cùng nhận công việc.
- Manual rerun chồng lên lịch định kỳ.
- Thời gian chạy thay đổi do tải hệ thống.
- Trễ lịch vì DST/timezone hoặc host sleep/resume.

### Không mặc định “lịch mỗi giờ” nghĩa là một instance

- Cấu hình policy tránh overlap nếu scheduler hỗ trợ.
- Dùng lock/idempotency trong **tài nguyên chung** nếu nhiều node.
- Định nghĩa behavior khi job chưa xong: skip, queue hay fail.
- Ghi job identity và attempt number.
- Giới hạn timeout và cancellation.
- Đối soát trạng thái external side effects sau lỗi không chắc chắn.

Scheduler chỉ là cơ chế kích hoạt; **khả năng chạy lại an toàn thuộc trách nhiệm workflow**.

## 56. Đặt tên output theo logical job key

Nếu mỗi lần chạy đặt tên output theo thời gian hiện tại:

```text
report-2026-12-04T09-01-00.csv
report-2026-12-04T09-02-00.csv
```

thì hai lần xử lý cùng dữ liệu có thể tạo hai output khác nhau.

### Tùy yêu cầu

- Nếu cần snapshot duy nhất theo ngày: dùng `report-2026-12-04.csv` và update/replace theo contract.
- Nếu cần lịch sử các lần thử: lưu `attempt-001`, `attempt-002` dưới một job ID ổn định, nhưng chỉ **một** bản được đánh dấu current/success.
- Nếu job theo input version: dùng khóa của input version, không chỉ `date`.
- Nếu cần output immutable: tạo artifact theo content hash và dùng pointer/manifest trỏ phiên bản được publish.

Đừng dùng một tên ngày nếu nghiệp vụ cần phân biệt hai bản dữ liệu hợp lệ trong cùng ngày.

## 57. Logging không được quyết định trạng thái nghiệp vụ

Logging nên cho biết:

```text
job_id
attempt
input_version
action=SKIP|UPDATE|RETRY|FAIL
output_version
duration
exit_code
```

Không cần in secret, token hoặc toàn bộ environment.

### Nguy cơ khi log là một side effect

Nếu file log được append mỗi lần chạy, log sẽ khác sau rerun. Điều đó **không nhất thiết phá idempotence nghiệp vụ**, miễn contract không yêu cầu log byte-identical.

Tuy nhiên, nếu hệ thống tính phí hoặc gửi cảnh báo dựa trên từng dòng log `SUCCESS`, một rerun có thể tạo hành động khác. Hãy phân biệt **event về một attempt** với **event về operation hoàn thành** và thêm key chống trùng ở consumer.

## 58. Kiểm thử “hai lần liên tiếp” chưa đủ

Một test đơn giản:

```text
Run 1: pass
Run 2: pass
```

không chứng minh chạy lại an toàn nếu không so sánh trạng thái.

### Kiểm tra sau mỗi lần

- Output content/hash.
- Owner/mode/ACL khi quan trọng.
- Count records trong DB.
- Số message/email/webhook đã tạo.
- Mtime của các file cần giữ.
- Các temp/lock còn sót.
- Exit code và thông báo skip/update.
- Artifact version/manifest.
- Không bị thay config hoặc PATH không mong muốn.

Nếu test chỉ nhìn process exit `0`, rất nhiều duplicate side effects có thể bị bỏ qua.

## 59. Test lỗi đúng điểm gián đoạn

Một workflow có thể dừng ở những chỗ:

1. Trước khi đọc input.
2. Sau khi tạo temp nhưng trước khi ghi đủ.
3. Sau khi validate temp nhưng trước publish.
4. Sau publish nhưng trước marker.
5. Sau API external side effect nhưng trước nhận response.
6. Khi cleanup.
7. Khi lock chưa được release.

### Mỗi điểm cần quyết định recovery

- Temp không hợp lệ có được bỏ qua/dọn không?
- Output cũ còn nguyên không?
- Marker và output có cùng version không?
- Nếu API side effect đã xảy ra, lần sau đối soát bằng key nào?
- Nếu lock còn, cách xác minh owner/recovery ra sao?

**Không cần kill process production để test.** Trong lab, có thể mô phỏng bằng branch trả lỗi ở những checkpoint an toàn và kiểm tra state sau khi chạy lại.

## 60. Test concurrency cần đo lost update

Một test rerun tuần tự có thể pass nhưng hai job chạy đồng thời lại race.

### Ma trận test

| Trường hợp | Cần quan sát |
| --- | --- |
| Một job chạy lần đầu | Tạo đúng output một lần. |
| Cùng job chạy lại | Không tạo tác dụng nghiệp vụ trùng. |
| Cùng job được gọi đồng thời | Lock/transaction/conditional commit có hoạt động? |
| Hai job khác key đồng thời | Không khóa thừa toàn bộ hệ thống nếu không cần. |
| Hai job cùng output nhưng input khác | Có phát hiện conflict/version mismatch không? |
| Process crash giữa chừng | Có trạng thái phục hồi rõ không? |
| Permission hoặc disk full | Có fail rõ, không báo success giả? |

**Không kiểm thử concurrency bằng cách chạy các lệnh xóa/copy dữ liệu thật**. Dùng workspace/temp riêng hoặc hệ thống staging có dữ liệu giả.

## 61. Timeouts và cancellation không được bỏ dở side effect

Một API gọi process có thể timeout và gửi termination signal. Nhưng:

- Child có thể đã ghi output trước timeout.
- Process cháu có thể tiếp tục chạy.
- Một request mạng có thể đã được server commit.
- Trap/finally có thể không chạy khi kill mạnh.
- Lock có thể cần recovery.
- Một retry tức thì có thể trùng với child cũ chưa dừng.

### Thiết kế phù hợp

- Có deadline cho operation.
- Có cancellation mechanism được tool hỗ trợ.
- Chờ/đối soát child hoặc resource ownership trước khi retry.
- Không kill tùy tiện process bằng tên chung.
- Sau timeout, **kiểm tra trạng thái đích** trước khi thực hiện lại.
- Dùng idempotency key trong external APIs khi có.

Timeout là **trạng thái chưa biết chắc đã hoàn thành**, không mặc định là “chưa làm gì”.

## 62. Shell script nên kiểm tra điều kiện đầu vào một lần rõ ràng

Ở đầu script:

```sh
#!/bin/sh
set -u

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s INPUT_FILE OUTPUT_DIR\n' "$0" >&2
    exit 2
fi

input=$1
output_dir=$2

if [ ! -f "$input" ]; then
    printf 'Input file missing or not regular\n' >&2
    exit 3
fi

if [ ! -d "$output_dir" ]; then
    printf 'Output directory missing\n' >&2
    exit 4
fi
```

Đây chỉ là **bước validate** cho một contract mẫu; nó không ngăn input path bị symlink đổi target, không bảo đảm permissions và không chứng minh file content hợp lệ.

### Tại sao không tự tạo mọi thứ?

Nếu output directory sai vì typo, việc `mkdir -p` ở một path tùy ý có thể tạo cây sai. Một job production nên quyết định rõ **được phép tạo root nào**, còn path ngoài phạm vi phải fail.

## 63. Trạng thái ổn định khi cập nhật nhiều file

Một job cần tạo:

```text
report.csv
summary.json
manifest.json
```

Thay từng file có thể tạo khoảng thời gian consumer thấy `report.csv` version 2 nhưng `summary.json` vẫn version 1.

### Cách tổ chức theo “generation”

Một kiến trúc thường dùng:

```text
runs/
  generation-001/
      report.csv
      summary.json
      manifest.json
  generation-002/
      report.csv
      summary.json
      manifest.json

current -> generation-002
```

Tạo **một directory generation mới** chứa đầy đủ dữ liệu, validate nó, sau đó cập nhật một pointer/manifest `current` theo cơ chế commit của storage.

### Những điều phải kiểm tra

- Pointer update có atomic trên OS/filesystem không?
- Consumer có đọc generation nhất quán không?
- Nếu pointer là symlink, behavior khác trên Windows?
- Có GC thế hệ cũ theo retention policy không?
- Ghi được pointer nhưng mất dữ liệu sau crash có thể xảy ra không?
- Không xóa generation đang được consumer sử dụng.

**Không mặc định một rename directory là transaction đa file trên mọi filesystem/network store.**

## 64. Mẫu decision table cho rerun

| Input version | Output version | Output hợp lệ? | Job đang chạy? | Quyết định |
| --- | --- | --- | --- | --- |
| v1 | Chưa có | — | Không | Tạo và validate v1. |
| v1 | v1 | Có | Không | Skip, status `0`. |
| v2 | v1 | Có | Không | Tạo và publish v2 theo policy. |
| v1 | v1 | Không | Không | Tạo lại hoặc fail tùy khả năng recovery. |
| v1 | v1 | Có | Có | Join/skip/fail theo policy, không ghi song song mù quáng. |
| v2 | v3 | Có | Không | Không tự downgrade, cần contract version. |
| v2 | Không rõ | Không rõ | Không rõ | Dừng và đối soát state trước retry. |

Bảng trên giả định một artifact versioned. Với log append-only hay database, state machine khác. Viết bảng trước giúp nhóm thống nhất việc “chạy lại” nên làm gì trong từng trường hợp, thay vì phụ thuộc thứ tự các câu lệnh ngẫu nhiên.

## 65. Tình huống thực tế: job build/deploy bị retry

Một pipeline:

```text
Checkout source
  → Build binary
  → Upload artifact
  → Deploy
  → Send notification
```

Nếu toàn pipeline được retry sau timeout:

- Checkout/build có thể lặp lại an toàn nếu input và toolchain đã pin.
- Upload artifact cùng name có thể overwrite hoặc tạo version mới tùy provider.
- Deploy có thể đã hoàn tất dù response timeout.
- Notification có thể bị gửi lần nữa.

### Phân tách thành operation theo key

1. Build artifact theo source revision + toolchain version.
2. Upload bằng artifact digest/immutable version.
3. Deploy **desired version** thay vì “deploy lần nữa” theo mệnh lệnh không có identity.
4. Xác minh trạng thái thực của service trước khi retry.
5. Gửi notification gắn với deployment operation ID đã deduplicate.
6. Log attempt riêng khỏi business completion.

Không gộp toàn bộ pipeline vào một retry loop không phân biệt từng loại side effect.

## 66. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Profile có nhiều dòng PATH giống nhau. | Dùng `>>` mỗi lần chạy. | Quản lý config idempotent/không sửa profile nếu không cần. |
| File output rỗng sau crash. | Ghi trực tiếp/truncate trước khi hoàn thành. | Temp + validate + publish phù hợp. |
| Output tồn tại nhưng sai. | Dùng `-e`/`Test-Path` làm điều kiện skip duy nhất. | Kiểm tra content/schema/version. |
| Job báo success dù producer lỗi. | Pipeline/tee/cleanup che status. | Thu status tại chỗ, pipefail khi phù hợp. |
| Hai job cùng tạo duplicate record. | Check-then-insert có race. | Unique constraint/transaction/idempotency key. |
| Job kẹt bởi lock cũ. | Marker lock tồn tại sau crash, recovery không thiết kế. | Primitive lock phù hợp + protocol stale recovery. |
| Xóa lock của job khác. | Dựa vào PID/timestamp không có ownership guarantee. | Không tự xóa; dùng lease/token/OS lock. |
| CI chạy đúng máy dev nhưng sai runner. | PATH, locale, cwd, env, tool version khác. | Pin và kiểm tra môi trường. |
| `mkdir -p` thành công nhưng app không ghi được. | Mode/ACL/owner không đúng. | Kiểm tra hậu điều kiện quyền. |
| `grep -q` báo khác và script append khi file lỗi. | Đảo status làm mất phân biệt 1 và 2. | Lấy rc gốc và phân loại. |
| Rerun gửi email hai lần. | External side effect không có key/dedup. | Outbox/provider idempotency và đối soát. |
| Retry mãi khi permission denied. | Lỗi vĩnh viễn bị coi tạm thời. | Fail và sửa nguyên nhân, không tự sudo. |
| Output hash mỗi build khác. | Timestamp/order/toolchain khác. | Reproducible build policy. |
| File `mtime` đổi dù content giống. | Ghi đè vô điều kiện. | Compare và skip khi state đúng. |
| PowerShell `catch` không thấy lỗi cmdlet. | Non-terminating error. | `-ErrorAction Stop` đúng chỗ. |
| Native PowerShell command lỗi mà script vẫn `0`. | Không kiểm tra `$LASTEXITCODE`. | Thu exit code ngay. |
| Robocopy trả `3` nhưng CI báo fail. | Dùng zero-only rule sai contract. | Xem mã theo tài liệu Robocopy. |
| Hai writer ghi đè lẫn nhau. | Rename atomic nhưng không có concurrency control. | Lock/conditional commit/version check. |
| Cron tạo file ở path khác. | Cwd/HOME khác interactive shell. | Chỉ rõ path và job environment. |
| Kill process xong retry trùng side effect. | Timeout bị hiểu là chưa commit. | Đối soát trạng thái thật trước retry. |
| Marker `done` nhưng artifact thiếu. | Ghi marker trước khi hoàn tất. | Commit artifact và marker theo protocol rõ. |
| Thử lab làm mất dữ liệu. | Dùng path không kiểm chứng hoặc lệnh đệ quy. | Temp directory riêng, tránh destructive commands. |

## 67. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa

**Hỏi:** Idempotence diễn đạt quan hệ nào với thao tác `F` và trạng thái `S`?

**Đáp án:** Về khái niệm, `F(F(S)) = F(S)` đối với **trạng thái quan sát có ý nghĩa**.

### Bài 2 — Determinism

**Hỏi:** Một script chạy hai lần và in timestamp khác nhau có tự chứng minh không idempotent không?

**Đáp án:** Không. Phải xem timestamp có là một phần **trạng thái nghiệp vụ** cần giữ hay chỉ là metadata/log mỗi attempt.

### Bài 3 — Append

**Hỏi:** Vì sao `echo KEY=value >> file` thường không phù hợp để bảo đảm một dòng cấu hình duy nhất?

**Đáp án:** Mỗi lần chạy append thêm; không có cơ chế nhận dạng/chỉnh sửa state đã tồn tại.

### Bài 4 — `mkdir -p`

**Hỏi:** Lệnh này đủ bảo đảm directory có đúng owner/mode/ACL mong muốn?

**Đáp án:** Không. Nó chủ yếu xử lý sự tồn tại của directory; phải kiểm tra các thuộc tính khác theo contract.

### Bài 5 — Skip

**Hỏi:** Thấy output file tồn tại có đủ kết luận task đã hoàn thành?

**Đáp án:** Không. File có thể bị ghi dở hoặc thuộc input version khác.

### Bài 6 — Atomicity

**Hỏi:** Ghi temp rồi rename có tự bảo đảm workflow nhiều file atomic không?

**Đáp án:** Không. Rename có phạm vi atomicity nhất định, thường ở một directory entry trong cùng filesystem; nhiều file cần protocol generation/manifest khác.

### Bài 7 — Durability

**Hỏi:** Atomic rename luôn đồng nghĩa đã ghi bền vững sau mất điện?

**Đáp án:** Không. Crash durability còn phụ thuộc fsync/storage behavior và filesystem.

### Bài 8 — Race

**Hỏi:** `if ! exists; then create; fi` có loại được hai process tạo cùng resource không?

**Đáp án:** Không. Kiểm tra và tạo là hai bước có khoảng race; cần primitive atomic/lock/transaction.

### Bài 9 — `cmp`

**Hỏi:** Nonzero từ `cmp` luôn nghĩa hai file khác nhau?

**Đáp án:** Không. Có thể là lỗi đọc/metadata/IO; phải phân biệt mã theo tool contract.

### Bài 10 — `!` trong shell

**Hỏi:** Sau `if ! some_command; then`, `$?` trong nhánh có phải status gốc của command thất bại?

**Đáp án:** Không. Nó có thể phản ánh trạng thái đã bị đảo của `!`; thu status trong nhánh `else` của `if command`.

### Bài 11 — Lock

**Hỏi:** File `.lock` tồn tại có chứng minh đang có process giữ khóa?

**Đáp án:** Không. Nó có thể là marker cũ; lock đúng cần primitive/protocol ownership.

### Bài 12 — PID

**Hỏi:** Thấy PID trong lock file không tồn tại thì được xóa lock ngay?

**Đáp án:** Không. PID có thể được tái sử dụng hoặc state phân tán/race; cần recovery protocol.

### Bài 13 — `set -e`

**Hỏi:** Vì sao `do_work; rc=$?` có thể không chạy tới gán rc nếu bật `set -e`?

**Đáp án:** Shell có thể thoát sớm ở ngữ cảnh `errexit` có hiệu lực.

### Bài 14 — `pipefail`

**Hỏi:** Trong Bash, `set -o pipefail` dùng để làm gì?

**Đáp án:** Thay cách tính status pipeline để lỗi từ command trước command cuối có thể phản ánh vào status tổng; không tự trả status của từng stage.

### Bài 15 — Timeout

**Hỏi:** API call timeout có chứng minh server chưa thực hiện thao tác?

**Đáp án:** Không. Server có thể đã commit nhưng response bị mất; phải đối soát bằng key/state.

### Bài 16 — Idempotency key

**Hỏi:** Có nên tạo key mới mỗi lần retry cùng logical request không?

**Đáp án:** Không. Retry của cùng operation cần giữ key ổn định theo contract.

### Bài 17 — DB

**Hỏi:** Tại sao unique constraint tốt hơn chỉ `SELECT` trước `INSERT` để tránh duplicate khi concurrency?

**Đáp án:** Database kiểm tra tính duy nhất trong cơ chế transaction/constraint của nó, giảm race check-then-insert của các client.

### Bài 18 — PowerShell

**Hỏi:** `Test-Path` pass có chứng minh file chứa JSON hợp lệ của input version hiện tại không?

**Đáp án:** Không. Cần parse/validate schema và version/content.

### Bài 19 — PowerShell `catch`

**Hỏi:** Vì sao một số lỗi cmdlet không vào `catch`?

**Đáp án:** Chúng có thể là non-terminating errors; dùng `-ErrorAction Stop` khi cần bắt như terminating error.

### Bài 20 — `$LASTEXITCODE`

**Hỏi:** Khi gọi native executable trực tiếp, nên lấy `$LASTEXITCODE` lúc nào?

**Đáp án:** Ngay sau command cần kiểm tra, trước lời gọi native command khác.

### Bài 21 — Robocopy

**Hỏi:** `robocopy` exit code `3` luôn là thất bại?

**Đáp án:** Không theo quy ước mã phổ biến của Robocopy; nhiều mã dưới 8 biểu thị trạng thái không nghiêm trọng. Phải xem contract thực tế.

### Bài 22 — Cron

**Hỏi:** Vì sao chạy script trong cron có thể tạo output ở nơi khác so với terminal?

**Đáp án:** `cwd`, `HOME`, `PATH`, locale và environment của cron có thể khác shell tương tác.

### Bài 23 — Crash

**Hỏi:** Nếu process crash sau publish artifact nhưng trước khi ghi marker, lần sau nên làm gì?

**Đáp án:** Kiểm tra hậu điều kiện/version/artifact đã publish trước; không mù quáng tạo lại external side effects.

### Bài 24 — Output generation

**Hỏi:** Làm thế nào để consumer không nhìn thấy báo cáo gồm nhiều file bị lệch version?

**Đáp án:** Cân nhắc tạo generation đầy đủ rồi cập nhật một pointer/manifest có giao thức commit, đồng thời kiểm soát atomicity/consumer lifecycle.

### Bài 25 — Rerun test

**Hỏi:** Hai lần chạy đều exit `0` có chứng minh idempotence?

**Đáp án:** Không. Cần so trạng thái nghiệp vụ, duplicate records, output, permissions và external side effects.

### Bài 26 — Concurrency

**Hỏi:** Vì sao một script idempotent khi chạy tuần tự vẫn có thể lỗi khi hai job chạy song song?

**Đáp án:** Race giữa kiểm tra và ghi, lost update hoặc commit cạnh tranh; cần đồng bộ/transaction phù hợp.

### Bài 27 — Secret

**Hỏi:** Có nên log toàn bộ biến môi trường để kiểm tra repeatability trên CI?

**Đáp án:** Không. Có thể lộ secret; chỉ log metadata cần thiết, đã được làm sạch.

### Bài 28 — Phân loại lỗi

**Hỏi:** Tại sao không retry vô hạn với `Permission denied`?

**Đáp án:** Đây thường là lỗi cấu hình/quyền cần xử lý, không phải lỗi tạm thời; retry vô hạn gây tải và che nguyên nhân.

## 68. Checklist trước khi lên lịch tự động hóa

- [ ] Đã định nghĩa **logical job ID** và input version chưa?
- [ ] Đã xác định trạng thái mong muốn sau một lần thành công?
- [ ] Đã phân biệt idempotence với deterministic/repeatable/atomic?
- [ ] Đã liệt kê mọi side effects, không chỉ file output?
- [ ] Đã có quy tắc skip/update/retry/fail/manual recovery?
- [ ] Có cơ chế kiểm tra **nội dung/schema/version**, không chỉ file existence?
- [ ] Không append cấu hình mỗi lần chạy mà thiếu deduplication?
- [ ] Không dùng grep substring như một transaction?
- [ ] Đã xem owner/mode/ACL nếu chúng thuộc contract?
- [ ] Có ghi temp rồi validate trước publish khi cần?
- [ ] Có kiểm tra temp/output trên cùng filesystem trước khi dựa vào rename?
- [ ] Có phân biệt atomic visibility với crash durability?
- [ ] Nếu có nhiều output files, đã có generation/manifest protocol?
- [ ] Có concurrency lock/transaction/conditional update nếu nhiều writers?
- [ ] Không dùng file tồn tại như primitive lock duy nhất?
- [ ] Không xóa lock stale theo PID/timestamp mà thiếu protocol?
- [ ] Mọi writer/consumer liên quan đều tuân cơ chế đồng bộ?
- [ ] Đã chốt cwd, executable path, PATH và tool versions?
- [ ] Đã chốt locale, timezone, encoding và sort order khi cần?
- [ ] Có tránh `.` hoặc directory không tin cậy đứng đầu PATH?
- [ ] Đã xác định umask/identity/permissions của file mới?
- [ ] Có tránh phụ thuộc trạng thái shell tương tác trong cron/CI?
- [ ] Có timeout và cancellation policy?
- [ ] Có nhận diện side effect “đã commit nhưng mất response”?
- [ ] Retry có giới hạn và phân loại lỗi?
- [ ] Retry cùng operation giữ nguyên idempotency key?
- [ ] Nếu có DB, đã dùng unique constraint/transaction phù hợp?
- [ ] Nếu có API side effect, đã dùng idempotency của provider nếu có?
- [ ] Không lặp gửi email/notification nếu operation đã hoàn thành?
- [ ] Đã thu status gốc trước logging/cleanup?
- [ ] Có hiểu hành vi `set -e`, `pipefail` hoặc PowerShell `catch`?
- [ ] Có kiểm tra exit codes theo **hợp đồng riêng của tool**?
- [ ] Không để `tee`, echo, cleanup hoặc wrapper che lỗi?
- [ ] Có cleanup temp mà không xóa output đã commit?
- [ ] Đã phân biệt lock với marker hoàn thành?
- [ ] Log có job ID, input version, attempt, action và status?
- [ ] Có tránh log secret/credential hoặc đường dẫn nhạy cảm?
- [ ] Đã test lần đầu và lần chạy lại trên **cùng trạng thái**?
- [ ] Đã test gián đoạn sau bước chuẩn bị và sau bước publish?
- [ ] Đã test hai writer cạnh tranh bằng môi trường riêng?
- [ ] Có đường rollback/manual recovery cho trạng thái không chắc chắn?
- [ ] Đã kiểm tra không có tác dụng phụ ngoài phạm vi được cấp quyền?

## 69. Tài liệu tham khảo

Đọc tài liệu của **đúng hệ điều hành, shell và công cụ** khi triển khai:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): expansion, redirection, exit status, `trap` và các ngữ cảnh điều khiển luồng.
2. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): `set -e`, `pipefail`, `trap`, `wait`, command execution.
3. [GNU Coreutils — `mkdir`](https://www.gnu.org/software/coreutils/manual/html_node/mkdir-invocation.html): cách tạo directory và `-p`.
4. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): move/rename và tình huống giữa các filesystem.
5. [GNU Coreutils — `cmp`](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): so sánh file và status.
6. [Linux man-pages — `rename(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): atomicity của rename và những giới hạn.
7. [Linux man-pages — `fsync(2)`](https://man7.org/linux/man-pages/man2/fsync.2.html): đồng bộ dữ liệu và metadata xuống storage.
8. [Linux man-pages — `flock(2)`](https://man7.org/linux/man-pages/man2/flock.2.html): advisory file locks và process semantics.
9. [util-linux — `flock(1)`](https://man7.org/linux/man-pages/man1/flock.1.html): command-line locking.
10. [Microsoft Learn — `about_Trap`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_trap): cơ chế trap trong PowerShell.
11. [Microsoft Learn — `about_Try_Catch_Finally`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): exception handling.
12. [Microsoft Learn — `Test-Path`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/test-path): kiểm tra path.
13. [Microsoft Learn — `robocopy`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): exit codes và options có tác dụng mạnh.
14. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): CMD parser và exit handling.
15. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): status, timeouts và process lifecycle.
16. [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): scheduling, concurrency policy và điều kiện có thể có job trùng.
17. [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): retries, request IDs và side-effect deduplication.

**Giới hạn:** POSIX, Bash, CMD, PowerShell, local filesystem, NFS, object stores, DB và job schedulers có **semantics khác nhau**. Một câu lệnh atomic trên một filesystem không tự atomic trên storage khác. Các lệnh trong bài hướng dẫn ý tưởng và lab an toàn; trước triển khai production cần review quyền, concurrency, error handling, durability và khả năng rollback.

## 70. Tổng kết

**Giữ hành vi ổn định khi chạy lại là một yêu cầu thiết kế trạng thái, không phải chỉ thêm `if` quanh lệnh.** Một script tốt biết input version, trạng thái mong muốn, những side effects và điều kiện xác nhận hoàn thành. Nếu kết quả đã đúng, nó có thể skip mà không ghi lại file hoặc nhân đôi record; nếu chưa đúng, nó tạo kết quả có kiểm soát, validate, publish và trả mã thoát chính xác.

Để đạt điều đó, hãy phân biệt **idempotence, determinism, atomicity và concurrency**. `mkdir -p` hoặc so sánh nội dung hữu ích trong phạm vi nhỏ, nhưng không thay lock/transaction; temp + rename giúp giảm file ghi dở nhưng không tự bảo đảm durability hay transaction nhiều file. Với API, database, email hoặc job queue, dùng idempotency key/unique constraint và quy trình đối soát để tránh xử lý trùng khi retry sau timeout.

Cuối cùng, cần kiểm soát **cwd, PATH, environment, locale, timezone, tool versions, identity và file permissions**, thu exit status trước logging/cleanup, thiết kế retry/backoff có giới hạn và thử cả **lần 1, lần 2, lỗi giữa chừng, crash và chạy đồng thời** trong workspace riêng. Một workflow thực sự dễ vận hành là workflow có thể giải thích rõ: *lần này nó sẽ thay đổi gì, vì sao, có thể dừng ở đâu, và lần sau làm sao biết điều gì đã hoàn thành*.
