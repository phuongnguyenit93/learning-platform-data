# Tách dữ liệu thử nghiệm khỏi dữ liệu đang sử dụng

Một script dọn thư mục tạm chạy tốt trong lần thử đầu. Đến lần thử thứ hai, biến `OUTPUT_DIR` lại trỏ tới thư mục báo cáo mà nhóm đang sử dụng. Lệnh dọn dẹp sau bài thử xóa mất cả dữ liệu thật. Một trường hợp khác: unit test tạo file `config.json` ngay trong project, khiến ứng dụng đang chạy đọc nhầm cấu hình giả. Cả hai lỗi đều bắt nguồn từ việc **không xác định ranh giới giữa dữ liệu thử nghiệm và dữ liệu đang được sử dụng**.

Trong chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này hướng dẫn xây môi trường thử an toàn cho shell và automation: từ đường dẫn, quoting, biến môi trường, `PATH`, luồng vào/ra và pipeline tới exit status, Bash, PowerShell và chương trình con. Mục tiêu không chỉ là “dùng dữ liệu giả”, mà là **bảo đảm một lệnh thử, kể cả khi lỗi, không thể vô tình làm thay đổi tài nguyên đang hoạt động**.

**Sau bài học, bạn có thể:**

- Nhận diện tài nguyên đang sử dụng và tài nguyên dành riêng cho test, kể cả filesystem, environment, database, service và API.
- Tạo fixture, thư mục thử riêng và định danh run duy nhất; không sử dụng dữ liệu thật chỉ vì tiện.
- Truyền path, environment, working directory và executable rõ ràng tới process thử.
- Sử dụng `mktemp`/`trap` trong Bash, thư mục tạm có quản lý trong PowerShell và `tempfile` trong Python.
- Kiểm soát cleanup, symlink, quyền truy cập, lệnh ghi/xóa, chạy song song và lỗi giữa chừng.
- Phân biệt dry-run, mock, staging, sandbox, container và isolation thực sự.
- Tạo test matrix đo rằng **dữ liệu thật không bị thay đổi**, ngoài việc kiểm script cho output đúng.

> **Nguyên tắc an toàn:** Mọi lệnh ghi, đổi tên, xóa hoặc làm mới tài nguyên trong bài chỉ nên chạy trên vùng thử do bạn tạo và sở hữu. Không chép lệnh xóa vào production, không dùng secret thật và không thực hiện thao tác thay đổi dịch vụ trên hệ thống chung chỉ để “xem thử”.

## 1. Tại sao tách dữ liệu là yêu cầu kiểm thử, không phải việc dọn dẹp sau đó?

Một phép thử có thể thành công về mặt logic nhưng thất bại về mặt an toàn:

```text
test result        : PASS — đã tạo đúng report
side effect        : ghi đè report hiện có của người dùng
overall assessment : FAIL — ranh giới dữ liệu bị vi phạm
```

Điều kiện chấp nhận phải bao gồm cả **output của chức năng** và **tập tài nguyên được phép thay đổi**. Nếu script thất bại giữa chừng hoặc bị hủy, vùng đang sử dụng vẫn phải nguyên vẹn theo tiêu chí đã xác định.

Kiểm thử trên bản sao, thư mục mới, database dành cho test hoặc endpoint giả giúp làm rõ phạm vi. Tuy nhiên, **đặt tên `test` trong đường dẫn không tạo ra cơ chế cách ly**: quyền, mount, network, thông tin xác thực và cách script nhận path mới quyết định điều gì thật sự được bảo vệ.

## 2. Phân loại dữ liệu theo mục đích và mức độ rủi ro

| Loại tài nguyên | Ví dụ | Cách sử dụng khi thử |
| --- | --- | --- |
| Dữ liệu đang sử dụng | Báo cáo đang xuất bản, database chính | Không ghi/xóa; chỉ đọc khi được phép và có lý do rõ |
| Fixture tổng hợp | Tệp văn bản giả, JSON mẫu | Có thể tạo lại sau mỗi lần chạy |
| Bản sao đã khử nhạy cảm | Dataset được phê duyệt và làm sạch | Kiểm quyền, retention và giới hạn người truy cập |
| Sandbox thử riêng | Thư mục tạm, namespace test | Chỉ job sở hữu được ghi/xóa |
| Artifact cần giữ | Test report, log đã lọc | Chỉ lưu kết quả được phép, có retention rõ |
| Secret/config thật | Token, private key, connection string | Không copy vào fixtures, logs hoặc snapshots |

Một file không có dữ liệu cá nhân vẫn có thể là **dữ liệu sản xuất quan trọng** nếu đang được process khác sử dụng. “Dữ liệu thử nghiệm” nên là một **chỉ định về quyền sở hữu và vòng đời**, không phải sự suy đoán từ nội dung.

## 3. Bốn ranh giới cần tách đồng thời

```mermaid
flowchart TD
    A["Test runner"] --> B["Working directory riêng"]
    A --> C["Environment và credentials thử"]
    A --> D["Process / executable được chọn rõ"]
    A --> E["Filesystem / database / network đích"]
    E --> F["Test resources được phép thay đổi"]
    E -. "Phải chặn ghi/xóa" .-> G["Dữ liệu và dịch vụ đang dùng"]
    B --> F
    C --> F
    D --> F
```

Ranh giới cần thiết gồm:

1. **Filesystem:** path nào script có quyền tạo, ghi, đổi tên và xóa?
2. **Process/environment:** biến, CWD, `PATH`, interpreter và quyền thực thi nào được cấp?
3. **External resources:** database, API, bucket, queue hoặc service nào nhận request?
4. **Lifecycle:** ai tạo tài nguyên, ai cleanup, điều gì xảy ra khi timeout/parallel run/crash?

Nếu chỉ tách filesystem nhưng vẫn dùng production API key, một bài thử có thể ghi dữ liệu thật **qua mạng**. Nếu chỉ chọn staging endpoint nhưng cleanup trỏ nhầm `$HOME`, file thật vẫn có nguy cơ bị ảnh hưởng.

## 4. Tập tài nguyên được phép thay đổi là hợp đồng của bài thử

Ví dụ:

```text
test_id        : demo-001
owned_root     : /tmp/lesson-demo-<random>
allowed_write  : owned_root và các con của nó
allowed_delete : chính owned_root do run này tạo
allowed_read   : fixture đã cấp cho test
network       : disabled
credentials   : none
```

Giá trị `owned_root` phải được tạo bởi runner thông qua API đáng tin. Không nhận một biến `TEST_DIR` tùy ý từ nguồn chưa được kiểm rồi khẳng định nó nằm trong vùng thử.

Khi một tool cần nhiều paths, phân biệt **input read-only**, **output writable** và **cleanup target**. Chỉ một path nằm sai vai trò có thể biến phép thử thành thao tác phá dữ liệu.

## 5. Nhận diện tác dụng phụ trước khi bắt đầu

Không phải chỉ `rm` mới có nguy cơ. Các lệnh sau đều có thể sửa trạng thái:

- `sed -i`, `mv`, `cp` với destination trùng file có sẵn.
- Redirection `>` có thể **truncate file trước khi chương trình chính chạy**.
- `tee` ghi thêm bản sao output ra file.
- `find ... -delete`, `xargs` gọi tool dọn dẹp.
- `chmod`, `chown`, thay ACL hoặc symlink.
- Tool migrations, package install, service restart.
- HTTP `POST`/`PUT`/`PATCH`/`DELETE`, database write.
- Một lệnh “đọc” nhưng có **plugin/hook**, tự tạo cache hoặc sửa file lock.

Khi lập kế hoạch, hãy ghi danh sách **tác dụng phụ dự kiến và không dự kiến**. Ví dụ đọc file bằng `cat` thường không sửa nội dung, nhưng một wrapper tùy biến tên `cat` được tìm qua `PATH` chưa chắc là chương trình bạn nghĩ.

## 6. Nhãn DEV/TEST/PROD không phải cơ chế bảo vệ

Các biến:

```text
APP_ENV=test
DRY_RUN=true
SAFE_MODE=1
```

chỉ có tác dụng **nếu chính chương trình kiểm tra và áp dụng chúng đúng**. Một file hoặc script khác có thể không đọc biến; một biến `DRY_RUN=false` là chuỗi không rỗng vẫn cho truthy trong code parse sai.

Thay vì coi nhãn là lớp bảo vệ duy nhất, kết hợp:

- **Path ownership:** chỉ cấp vùng thử được tạo riêng.
- **Permission isolation:** process thử không có quyền ghi vào vùng đang dùng.
- **Credential isolation:** không cấp credential có thể sửa production.
- **Endpoint isolation:** địa chỉ đích và database phải thuộc test/staging.
- **Validation at operation boundary:** kiểm đúng đối tượng ngay trước thao tác.

Đây là cách biến “test mode” từ một lời hứa thành các **ranh giới được kiểm soát độc lập**.

## 7. Cấp quyền tối thiểu làm giảm thiệt hại khi script có lỗi

Một phép thử chỉ cần tạo báo cáo trong thư mục riêng thì **không nên chạy bằng root hoặc Windows Administrator**. Nếu job có quyền ghi cả volume chứa production, một bug path có thể vượt ra ngoài vùng test.

Đối với filesystem, một mô hình tốt là:

```text
runner user
    write: /sandbox/run-specific-directory/
    read : sanitized read-only fixtures/
    deny : production data directories/
```

Trên Unix có thể dùng user/group, permission, ACL, namespaces hoặc container/VM theo mức isolation cần thiết. Trên Windows có access token, ACL và sandbox/container phù hợp. **`chmod 700` trên thư mục thử chỉ hạn chế ai khác được đọc**, không ngăn process owner ghi lên những đường dẫn production khác mà nó có quyền.

Không chạy `sudo` để khắc phục lỗi permission trong test. Hãy hỏi tại sao phép thử cần quyền ấy và điều chỉnh kiến trúc môi trường thử trước.

## 8. Dùng fixture tự tạo thay vì chọn ngẫu nhiên một file có sẵn

**Fixture** là dữ liệu đầu vào được chuẩn bị có chủ đích để kiểm một hành vi cụ thể. Ví dụ kiểm một bộ lọc văn bản chỉ cần:

```text
alpha
beta
alpha gamma
```

Từ đây bạn có thể xác định rõ số dòng khớp, encoding UTF-8, newline LF và exit code mong đợi. Không cần trỏ vào `/var/log`, thư mục tài liệu hay logs của một service đang chạy.

Fixture tốt nên:

1. Có **nguồn gốc được kiểm soát**; ưu tiên dữ liệu tổng hợp.
2. Có kích thước giới hạn và cấu trúc rõ ràng.
3. Không chứa credentials, thông tin cá nhân hoặc dữ liệu khách hàng.
4. Khởi tạo độc lập cho mỗi test khi test có thể ghi.
5. Có expected output/checksum hoặc assertion.
6. Có trường hợp rỗng, sai format, Unicode và lỗi quyền khi cần.

Nếu cần một dữ liệu gần production, yêu cầu dữ liệu đã được **ẩn/khử nhạy cảm theo quy trình có phê duyệt**; không tự copy database thật sang laptop hoặc CI rồi đổi tên thành fixture.

## 9. Ba cấp fixture: read-only, writable copy và disposable

| Cấp | Đặc điểm | Sử dụng |
| --- | --- | --- |
| **Golden fixture** | Bản chuẩn, chỉ đọc | Kiểm parser, so sánh output |
| **Per-test writable copy** | Sao chép từ golden vào vùng run riêng | Kiểm sửa file mà không thay golden |
| **Ephemeral generated data** | Tạo mới theo seed/config thử | Kiểm luồng end-to-end, cleanup |

Đừng cho một test chỉnh trực tiếp **golden fixture** nếu các test khác dựa vào nội dung của nó. Nếu có thể, giữ golden dưới version control, đặt read-only ở môi trường test và **khôi phục trạng thái trước mỗi lần chạy**.

Ngay cả thư mục tên `fixtures` trong repository cũng có thể được IDE, watcher hoặc git hooks sử dụng. Vì vậy một test cần ghi nên làm việc với **bản sao riêng**, không ghi vào dữ liệu nguồn chỉ vì đó là “file test”.

## 10. Một phép thử tốt không phụ thuộc dữ liệu còn sót từ lần trước

Một lỗi thiết kế:

```text
test 1: tạo output.json
test 2: giả định output.json do test 1 tạo
test 3: xóa toàn bộ output directory
```

Các phép thử này khó chạy độc lập, chạy lại theo thứ tự khác, hoặc chạy song song. Test 2 có thể PASS do một `output.json` cũ dù chức năng cần kiểm thực ra đã hỏng.

Thiết kế thay thế:

- Mỗi test tự tạo dữ liệu đầu vào cần dùng.
- Mỗi test có thư mục/tên tài nguyên riêng.
- Không phụ thuộc file xuất hiện từ lần chạy trước.
- Cleanup chỉ nhắm tài nguyên do **chính test/run** tạo.
- Nếu cần shared expensive fixture, công khai quyền **read-only** và lock/version rõ.

**Test repeatability** không chỉ là output giống nhau: nó còn là khả năng chạy lại mà không làm thay đổi dữ liệu bên ngoài scope đã cấp.

## 11. Đặt tên run duy nhất nhưng không dựa vào PID đơn thuần

Một thư mục như `/tmp/mytest-1234` (1234 là PID) có thể va chạm sau khi PID được tái sử dụng, tồn tại từ lần chạy trước hoặc được process khác tạo. Timestamp theo giây cũng không bảo đảm duy nhất khi CI chạy song song.

Các cách tốt hơn:

- API tạo temporary directory **nguyên tử**, ví dụ `mktemp -d`.
- `tempfile.TemporaryDirectory()` trong Python.
- Tên ngẫu nhiên đủ mạnh kèm thao tác tạo directory với chế độ **không ghi đè**.
- Test framework cung cấp sandbox directory/per-test temp fixture.

Lưu identifier run riêng để liên kết log/artifact, nhưng **đừng biến PID/ID thành quyền sở hữu duy nhất**. Quyền truy cập và việc runner giữ handle/path mới quyết định ai có thể sửa tài nguyên.

## 12. Khai báo một test root rõ ràng thay vì để tool đoán

Đối với Bash/Python/PowerShell, một giao diện tương đối dễ kiểm:

```text
TEST_ROOT=<absolute path vừa được runner tạo>
INPUT_FILE=<TEST_ROOT>/input.txt
OUTPUT_FILE=<TEST_ROOT>/result.txt
```

**TEST_ROOT không được tự lấy mặc định bằng `.`, `..`, `$HOME` hoặc root của workspace** trong test ghi/xóa. Đường dẫn nên được runner tạo và truyền tường minh, không để người dùng nhập bất kỳ path nào rồi coi an toàn.

Trước khi gọi tool thực:

1. Kiểm root được tạo thành công.
2. Kiểm **đúng user/process** sở hữu root và có quyền phù hợp.
3. Chọn input/output là những path con của root.
4. Giới hạn hành vi tool vào những path/credentials được phép.
5. Ghi metadata nguồn và thời điểm để cleanup chính xác.

Nếu tool chấp nhận absolute destination path ngoài root hoặc hỗ trợ symlink traversal, cần kiểm ngữ nghĩa file path ở **bên trong tool**, không chỉ một biến shell.

## 13. Bash: tạo thư mục riêng bằng `mktemp -d`

Ví dụ dành cho **Bash trên Unix có `mktemp` kiểu GNU/BSD phổ biến**:

```bash
#!/usr/bin/env bash
set -euo pipefail

umask 077
test_root=$(mktemp -d "${TMPDIR:-/tmp}/lesson-test.XXXXXXXX") || exit 1
printf 'Temporary test directory created: %s\n' "$test_root"

printf 'alpha\nbeta\n' > "$test_root/input.txt"
grep -F 'alpha' "$test_root/input.txt" > "$test_root/result.txt"

printf 'Result: '
cat "$test_root/result.txt"

# Chỉ xóa hai file do ví dụ này tạo.
rm -f -- "$test_root/input.txt" "$test_root/result.txt"
rmdir -- "$test_root"
```

Đây là **demo đơn giản, chưa có cleanup khi signal/lỗi giữa chừng**; section tiếp theo sẽ xử lý. Dùng một `TMPDIR` được quản lý/đáng tin, không nhận một path tùy ý do input chưa tin cậy cung cấp. `mktemp -d` tạo directory mới với tên khó đoán, giảm nguy cơ collision so với `mkdir /tmp/demo-1234` rồi ghi vào đó.

**Tính di động:** `mktemp` và cú pháp flags phụ thuộc implementation; `rm --`/`rmdir --` phổ biến nhưng không phải mọi Unix utility lịch sử hỗ trợ. Trên hệ đích cần test toolchain.

## 14. Bash: quote mọi đường dẫn và tách arguments

Nếu tên directory chứa khoảng trắng, đoạn:

```bash
# Phản ví dụ: không quote, có thể bị word splitting:
# grep alpha $test_root/input.txt
```

có thể tách thành nhiều operands. Mẫu đúng:

```bash
grep -F -- 'alpha' "$test_root/input.txt"
```

Trong Bash, `"$test_root/input.txt"` là **một argument**, không phải chuỗi gồm nhiều từ. Dùng `--` khi utility thực sự hỗ trợ để ngăn tên file bắt đầu dấu `-` bị hiểu là option.

Không chứa toàn bộ lệnh trong một biến rồi dùng `eval`. Nếu cần xây nhiều arguments trong Bash, dùng array:

```bash
args=(-F -- 'alpha' "$test_root/input.txt")
grep "${args[@]}"
```

Điều này giữ ranh giới các đối số trong mảng; nó **không thay thế** việc kiểm input path, executable và quyền ghi.

## 15. Bash: cleanup bằng `trap` nhưng giới hạn đúng đối tượng

Một mẫu an toàn hơn cho **file thử có tên xác định**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

test_root=$(mktemp -d "${TMPDIR:-/tmp}/lesson-test.XXXXXXXX") || exit 1

cleanup() {
    # Các file có tên biết trước; không quét ra ngoài test_root.
    rm -f -- "$test_root/input.txt" "$test_root/result.txt"
    rmdir -- "$test_root"
}
trap cleanup EXIT

printf 'alpha\nbeta\n' > "$test_root/input.txt"
grep -F -- alpha "$test_root/input.txt" > "$test_root/result.txt"
cat "$test_root/result.txt"
```

`trap ... EXIT` gọi cleanup khi shell kết thúc theo những đường thoát thông thường, kể cả nhiều lỗi dưới `set -e`. Nó **không bảo đảm chạy khi `SIGKILL`, mất điện, process bị hủy cưỡng bức**. Đoạn này cố ý chỉ xóa **hai file đã biết**; nếu một tool tạo thêm file, `rmdir` sẽ thất bại thay vì âm thầm xóa dữ liệu lạ.

Nếu script cần cleanup cây file tùy ý, phải có **ownership boundary mạnh** và kiểm root riêng; không thay `rmdir` bằng một `rm -rf` không được giới hạn. Lỗi cleanup cần được báo như lỗi hậu kiểm, nhưng không được làm mất trạng thái lỗi gốc của job.

## 16. Cleanup không phải hoạt động vô hại

Một cleanup sai có thể nguy hiểm hơn bước test chính:

```bash
# KHÔNG dùng: nếu TEST_ROOT rỗng hoặc sai sẽ rất nguy hiểm.
# rm -rf "$TEST_ROOT/"*

# KHÔNG dùng: file trong repo có thể thuộc project đang chạy.
# rm -rf ./output
```

Các rủi ro:

- Biến path unset/rỗng hoặc được parse lại.
- Root trỏ tới directory dùng chung/production.
- Symbolic link, mount point và đường dẫn có `..`.
- Directory bị process khác thay trong lúc cleanup.
- Job chạy nhiều lần, một run dọn tài nguyên của run khác.

Trước cleanup, cần biết **runner nào tạo, quyền ai sở hữu, path nào đang được giữ, và nội dung có đúng phạm vi đã cho phép không**. Kiểm path là **bổ sung**, không thay cơ chế isolation/permissions.

Đặc biệt, một flag `--force` hoặc `--recursive` tăng phạm vi tác dụng. Không “sửa lỗi cleanup” bằng cách tăng quyền chạy script.

## 17. Nếu bắt buộc xóa cây thử, thiết kế precondition và fail closed

Đối với một test framework có quyền quản lý cây riêng, điều kiện tối thiểu có thể gồm:

1. Root được tạo trong lần chạy hiện tại bởi API tạo directory không ghi đè.
2. Root nằm dưới **base sandbox** được provision, không phải tên path lấy trực tiếp từ input.
3. Root là **directory thực tế**, không phải symbolic link, junction hoặc reparse point theo policy.
4. Job không có quyền ghi lên dữ liệu đang dùng ngoài vùng thử.
5. Cleanup không nhận wildcard hoặc relative path không kiểm soát.
6. Hành vi khi symlink/mount bên trong root được library xử lý theo chính sách.
7. Chỉ một owner có trách nhiệm cleanup, và việc cleanup được log an toàn.

Với script đơn giản, **xóa từng file có tên đã biết rồi `rmdir`** thường dễ kiểm chứng hơn recursive deletion. Với cây phức tạp, dùng API của test runner có khái niệm **temporary directory owner**, thay vì tự xây command xóa từ chuỗi.

**Đường dẫn chuẩn hóa không phải chứng chỉ an toàn**: kiểm `realpath`/`Resolve-Path` rồi dùng file sau đó vẫn tồn tại nguy cơ thay symlink giữa lúc kiểm và lúc dùng (*TOCTOU*).

## 18. Symbolic link và junction có thể nối sandbox với dữ liệu thật

Giả sử:

```text
/sandbox/run-a/
    output/ -> /srv/active-reports/
```

Lệnh ghi vào `/sandbox/run-a/output/report.txt` có thể sửa **file đang sử dụng**, dù path bắt đầu bằng chuỗi `/sandbox/run-a`. Path prefix không chứng minh target ở trong sandbox sau khi resolve symlink.

Trên Windows có symlink/junction/reparse points với đặc tính riêng; trên Unix có symlink và mount/bind mount. Cần:

- Cấm hoặc kiểm **follow-symlink** khi quyền cho phép.
- Không cho nguồn không tin cậy tạo link vào khu vực cleanup/test.
- Không cấp quyền ghi dữ liệu thật cho runner.
- Khi yêu cầu an toàn cao, dùng API file descriptor/directory handle và flags tương ứng thay vì chỉ thao tác string.
- Kiểm **đúng filesystem và target** khi mount hoặc volume có thể thay đổi.

Ngay cả nếu lệnh xóa symlink **không follow link** trong một trường hợp cụ thể, bước ghi/copy trước đó có thể đã theo link. Phải xem **toàn bộ đường đi dữ liệu**, không chỉ lệnh cuối.

## 19. Tránh dùng cùng thư mục với ứng dụng đang chạy

Một test dùng `./config.yaml` có thể ghi đè cấu hình mà ứng dụng khác đang theo dõi. Một test tạo `./state.lock` có thể làm chương trình thật cho rằng đã có một instance khác. Một test xóa `./cache` có thể ảnh hưởng builder hoặc IDE.

Hãy đặt:

```text
workspace/
    src/               # source đang được phát triển
    fixtures-readonly/ # dữ liệu chuẩn

test-runner-created-temp/
    run-unique-id/
        config.yaml    # bản riêng của test
        state.lock
        output/
```

Đường dẫn trên chỉ là sơ đồ, không buộc mọi project có layout y hệt. Điều quan trọng là **tách quyền sở hữu và không gian tên**. Không dùng CWD ngầm làm test directory: một script được gọi từ IDE, CI hoặc cron có thể có CWD khác.

## 20. Test dữ liệu đọc-only: không cho công cụ tự chỉnh fixture

Một parser được phép đọc fixture nhưng không nên tự sửa nó. Tách:

```text
fixture_source: read-only, immutable theo phiên test
scratch_copy  : writable trong test root
result        : writable trong test root
```

Với test sửa file, có thể tạo bản sao:

```bash
# Chỉ dùng sau khi TEST_ROOT đã được runner tạo và bảo vệ.
# cp -- ./fixtures-readonly/example.txt "$TEST_ROOT/input.txt"
```

`cp --` phổ biến trên GNU/BSD hiện đại, không hoàn toàn phổ quát. Đừng dùng file thật đang thay đổi làm “golden”, bởi test sẽ không biết kết quả nào ổn định. Nếu tool có thể đọc source rồi ghi qua symlink/hardlink, cần **kiểm loại file và metadata**.

Khóa fixture ở read-only giúp phát hiện việc test vô tình sửa nó; tuy nhiên OS permissions/ACL vẫn phải được cấu hình đúng. Mã test chạy dưới quyền quá cao có thể bỏ qua hoặc thay protection.

## 21. Đo thay đổi ngoài sandbox bằng assertion riêng

Test không chỉ kiểm:

```text
assert output.json exists
```

Nó còn cần kiểm invariant:

```text
before: dữ liệu ngoài sandbox thuộc tập kiểm soát không đổi
run   : tool chạy trong sandbox
after : ngoài sandbox không có thay đổi do test
```

Đối với fixture/sentinel do test sở hữu, có thể lưu SHA-256 trước/sau để kiểm bytes không đổi, đồng thời kiểm directory listing/mode nếu quan trọng. Nhưng:

- Checksum chỉ kiểm **nội dung tại những thời điểm lấy mẫu**.
- Không phát hiện mọi thay đổi metadata hoặc thao tác transient.
- Một bản copy production đang thay đổi sẽ không là baseline ổn định.
- Đọc dữ liệu thật để hash có thể bị giới hạn bởi quyền/chính sách.

Đối với biên bảo mật quan trọng, **ngăn quyền ghi và quan sát bằng hệ thống giám sát phù hợp** mạnh hơn chỉ “so sánh hash sau khi test”.

## 22. Kiểm thử lỗi và dừng giữa chừng trước khi tin cleanup

Một phép thử có thể đi qua những nhánh:

| Nhánh | Điều cần xác nhận |
| --- | --- |
| Thành công | Output đúng; cleanup theo policy |
| Input thiếu | Không tạo/ghi file ngoài root |
| Tool trả mã khác 0 | Giữ error code và diagnostic an toàn |
| Timeout | Child/descendants được xử lý, không xóa path vẫn có process dùng |
| User hủy | Cleanup có điều kiện, không làm mất trạng thái chính |
| Process bị kill cưỡng bức | Có kế hoạch xử lý tài nguyên còn sót |
| Disk full | Không ghi file nửa vời lên dữ liệu thật |
| Chạy lại | Không đọc output của run cũ như dữ liệu mới |

**Không tạo test “giết process” trên server chung** chỉ để quan sát cleanup. Dùng process giả trong môi trường riêng và giới hạn thời gian. Signal trap không thể bảo đảm cleanup sau `SIGKILL` hoặc mất nguồn; cần cơ chế *orphan reclamation* có giới hạn scope và retention.

## 23. PowerShell: tạo đường dẫn thử riêng theo phiên

PowerShell chạy được trên Windows, macOS và Linux, nhưng path/provider và quyền file có thể khác. Ví dụ dùng .NET để tạo path ngẫu nhiên rồi yêu cầu tạo directory:

```powershell
$testParent = [System.IO.Path]::GetTempPath()
$candidate = Join-Path $testParent ([System.IO.Path]::GetRandomFileName())
$testRoot = (New-Item -ItemType Directory -Path $candidate -ErrorAction Stop).FullName

Write-Output "Created one test directory"
```

**Không coi đây là giải pháp isolation mạnh cho dữ liệu không tin cậy**: thư mục tạm của process còn phụ thuộc quyền Windows/Linux, ACL, user và khả năng directory bị thay. Với bài thử bình thường, việc tạo directory ngẫu nhiên qua filesystem API tránh hardcode path và xung đột tên; cần test error handling khi tạo thất bại.

Không đổi `$env:TEMP`, `$env:TMP`, `$HOME` hoặc CWD toàn session để “tạo sandbox” cho mọi công cụ. Tốt hơn truyền `$testRoot` đến **chính lệnh đang được thử**.

## 24. PowerShell: dùng `-LiteralPath` thay cho mở rộng wildcard

PowerShell nhiều cmdlet hỗ trợ:

- `-Path`: có thể sử dụng wildcards.
- `-LiteralPath`: coi dấu `*`, `?`, `[`, `]` là ký tự literal trong path.

Ví dụ sau chỉ thao tác trên file đã được tạo **bên trong directory mới**:

```powershell
$inputFile = Join-Path $testRoot 'data [sample].txt'
Set-Content -LiteralPath $inputFile -Value @('alpha', 'beta') -Encoding UTF8

Get-Content -LiteralPath $inputFile
```

`-LiteralPath` rất quan trọng với tên file đặc biệt, nhưng **không có tác dụng giới hạn path chỉ nằm trong sandbox**. Nếu `$testRoot` sai hoặc là một junction tới tài nguyên khác, `-LiteralPath` vẫn có thể tác động nhầm nơi.

Ở Windows PowerShell 5.1, `Set-Content -Encoding UTF8` có thể ghi BOM, khác PowerShell 7+ thường dùng UTF-8 không BOM. Kiểm bytes khi test có hợp đồng encoding nghiêm ngặt.

## 25. PowerShell: `try/finally` và cleanup mục tiêu cụ thể

Một ví dụ minh họa **tạo → dùng → xóa những file biết trước**:

```powershell
$testRoot = (New-Item -ItemType Directory -Path (
    Join-Path ([System.IO.Path]::GetTempPath()) (
        [System.IO.Path]::GetRandomFileName()
    )
) -ErrorAction Stop).FullName

$inputFile = Join-Path $testRoot 'input.txt'
$resultFile = Join-Path $testRoot 'result.txt'

try {
    Set-Content -LiteralPath $inputFile -Value 'alpha' -Encoding UTF8
    Get-Content -LiteralPath $inputFile |
        Set-Content -LiteralPath $resultFile -Encoding UTF8
    Write-Output "Created result in test root"
}
finally {
    Remove-Item -LiteralPath $inputFile, $resultFile -Force -ErrorAction SilentlyContinue
    # Chỉ xóa root khi rỗng; không tự xóa file lạ bằng -Recurse.
    Remove-Item -LiteralPath $testRoot -ErrorAction Stop
}
```

Trong một số phiên PowerShell/nhà cung cấp path, cú pháp hoặc hành vi xóa file cần được kiểm; quan trọng là **mục tiêu đã được lưu rõ và thuộc root mới tạo**, thay vì `Remove-Item $env:TEMP -Recurse`.

**Giới hạn:** `finally` thường chạy khi khối được rời theo cách được kiểm soát, nhưng không được bảo đảm dưới mọi kiểu process kill/power failure. Nếu xóa thất bại, log cần báo có dữ liệu thử còn sót mà **không chuyển sang dọn toàn thư mục cha**.

## 26. Pester và `TestDrive:` trên PowerShell

Nếu project dùng **Pester**, framework cung cấp `TestDrive:` để tạo/kiểm file trong phạm vi test theo cơ chế của phiên Pester đang chạy.

```powershell
# Mẫu minh họa khi chạy bên trong Pester suite phù hợp:
Describe 'Text transform' {
    It 'writes its result into TestDrive' {
        $inputFile = Join-Path $TestDrive 'input.txt'
        Set-Content -LiteralPath $inputFile -Value 'alpha'
        (Get-Content -LiteralPath $inputFile) | Should -Be 'alpha'
    }
}
```

`TestDrive:` hữu ích để quản lý filesystem thử, nhưng **không tự cô lập network, database, Windows registry hoặc process environment**. Những thứ này cần mocks/fixtures/permissions riêng. Cũng cần kiểm version Pester và cách framework đặt/scoping test root; không giả định mọi test chạy độc lập tuyệt đối nếu chúng dùng tài nguyên global hoặc external.

Không dùng `TestDrive:` như bằng chứng rằng một lệnh con được truyền destination đúng: vẫn phải assert **path mà command thực sự nhận và ghi vào**.

## 27. Windows: ACL, junction và người dùng khác có thể phá tính cách ly

Trên Windows, tên thư mục tạm được tạo dưới `%TEMP%` không bảo đảm mọi file bên trong bất khả truy cập từ process khác. Windows access tokens, ACL, inherited permissions và junction/reparse points quyết định quyền thật.

Ví dụ một test có quyền Administrator có thể sửa cả tài nguyên bên ngoài sandbox nếu path sai; do đó chạy elevated là **rủi ro**, không phải biện pháp giúp test tốt hơn.

Checklist Windows:

1. Test process chạy dưới **tài khoản ít quyền**.
2. Directory test có ACL hạn chế theo chính sách.
3. Không đi qua junction/link không tin cậy.
4. Đường dẫn có dấu cách/Unicode/wildcard được truyền đúng.
5. `-LiteralPath` được dùng với cmdlets có hỗ trợ khi cần dữ liệu literal.
6. File bị IDE/antivirus/process khác lock được xử lý như một lỗi kiểm thử, không tự force kill mọi process.
7. Cleanup chỉ xóa tài nguyên **do test hiện tại sở hữu**.

Đừng sao chép toàn bộ profile Windows hay thư mục tài liệu vào Temp chỉ vì chúng dễ tiếp cận; đây vẫn có thể là dữ liệu nhạy cảm và **không trở thành dữ liệu thử** sau khi copy.

## 28. Python: `TemporaryDirectory` quản lý vòng đời test

Python chuẩn có module `tempfile`. Ví dụ:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-test-") as raw_root:
    root = Path(raw_root)
    source = root / "input.txt"
    result = root / "result.txt"

    source.write_text("alpha\nbeta\n", encoding="utf-8")
    result.write_text(
        source.read_text(encoding="utf-8").upper(),
        encoding="utf-8",
    )
    assert result.read_text(encoding="utf-8") == "ALPHA\nBETA\n"

# Cleanup được module tempfile cố gắng thực hiện khi rời context.
```

Không cần tự nối PID và timestamp để tìm một tên directory. `TemporaryDirectory` tạo vùng mới và cố gắng dọn khi context kết thúc, nhưng cleanup có thể lỗi nếu file lock, permission thay đổi hoặc process bị kill. Tài nguyên còn sót cần cơ chế xử lý có kiểm soát.

Một test cần giữ artifacts để điều tra có thể dùng cơ chế tạm giữ của test framework, với retention và quyền truy cập rõ, **không đơn giản bỏ cleanup vô thời hạn**.

## 29. Python: gọi process con trong test root đã định nghĩa

Với `subprocess.run`, đặt riêng executable, arguments, `cwd`, environment và streams. Ví dụ chỉ chạy Python child và tạo **một file giả** trong thư mục tạm:

```python
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-child-") as raw_root:
    root = Path(raw_root)
    child_env = {"APP_MODE": "testing"}
    if os.name == "nt" and "SystemRoot" in os.environ:
        child_env["SystemRoot"] = os.environ["SystemRoot"]

    program = (
        "from pathlib import Path; "
        "Path('result.txt').write_text('safe result', encoding='utf-8')"
    )
    completed = subprocess.run(
        [sys.executable, "-c", program],
        cwd=root,
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )

    assert completed.returncode == 0
    assert (root / "result.txt").read_text(encoding="utf-8") == "safe result"
```

Mẫu cho thấy:

- `sys.executable` chọn Python runtime đang dùng, không tìm một `python` lạ qua `PATH`.
- `cwd=root` cho phép child ghi `result.txt` vào test directory.
- `env=child_env` tạo mapping environment **có chọn lọc**, không dump secrets.
- `stdin=DEVNULL` ngăn child bất ngờ chờ terminal.
- `timeout` và `check` giúp test không im lặng PASS khi child treo hoặc trả nonzero.

Với tool thật có nhu cầu `PATH`, CA, locale hoặc Windows variables bắt buộc, phải thiết kế allowlist đầy đủ theo runtime đích. **CWD chỉ là một phần của isolation**: child có thể ghi absolute paths hoặc gọi network nếu quyền cho phép.

## 30. Tách process environment khỏi environment của test runner

Một test sửa trực tiếp `PATH`, `HOME`, `APP_MODE` trong process runner có thể ảnh hưởng các test khác cùng process:

```python
# Không khuyến nghị khi chạy song song trong cùng process:
# os.environ["HOME"] = "/tmp/fake-home"
```

Giải pháp cho child là **truyền một mapping `env=...` riêng** thay vì sửa global environment. Nếu application code đọc `os.environ` của **chính process test**, framework có cơ chế patch/restore tạm thời; phải hiểu scope và thread-safety.

Với Bash:

```bash
DEMO_MODE=testing sh -c 'printf "mode=%s\n" "$DEMO_MODE"'
```

Đây là gán environment cho **một command** trong ngữ cảnh phù hợp, không biến thành cấu hình bền vững cho tất cả jobs. Tránh truyền cả production secrets sang child khi không cần.

## 31. `HOME`, `TMPDIR`, `XDG_CONFIG_HOME` và file cấu hình ẩn

Một công cụ có thể đọc/ghi nhiều thứ hơn file output bạn đưa:

- `$HOME/.config/tool`, `$HOME/.cache/tool`, `$HOME/.toolrc`.
- `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `XDG_DATA_HOME`.
- `TMPDIR` trên Unix, `TEMP`/`TMP` trên Windows.
- Git config, credential store, tool plugin directories.
- SDK manager hoặc Python/Node package cache.

Vì thế một test dùng CWD tạm nhưng kế thừa `HOME` thật vẫn có thể **ghi config/cache vào profile đang sử dụng**.

Khi tool hỗ trợ, tạo **home/cache/config directories riêng** trong test root và truyền environment cụ thể tới child. Không giả định mọi tool tôn trọng XDG variables; một số dùng hardcoded locations hoặc registry/OS-specific directories.

Đối với Linux service/container, cấu hình `HOME` khác không đồng nghĩa effective user khác; quyền UID/GID vẫn là chính sách của OS.

## 32. PATH và executable cũng thuộc biên dữ liệu thử

Nếu test muốn chạy một CLI giả:

```text
test-root/
    mock-bin/
        sample-tool
```

Việc đặt mock `sample-tool` ở đầu `PATH` có thể giúp kiểm script, nhưng cũng có thể khiến **một job khác chạy nhầm mock** nếu PATH được thay ở process dùng chung.

Mẫu tốt hơn:

1. Pass **đường dẫn mock executable** cho đúng child/process khi tool có hỗ trợ.
2. Nếu phải đổi PATH, chỉ đổi trong **process environment bản sao** của child.
3. Không dùng tên mock trùng một utility bảo mật quan trọng trong môi trường privileged.
4. Đảm bảo mock không tải plugins/config thật hoặc gọi lại executable bên ngoài test.
5. Khôi phục PATH của runner nếu đã phải patch trong một session đơn.

Một PATH giả có thể hữu ích để test “tool not found” hoặc thứ tự lookup, nhưng **không phải sandbox** cho toàn bộ các hành vi của process.

## 33. Đưa dữ liệu qua stdin thay vì để tool đọc file thật

Khi tool hỗ trợ stdin, bạn có thể kiểm parser mà không cần đụng vào filesystem đang sử dụng:

```bash
printf 'alpha\nbeta\n' | grep -F 'alpha'
```

Đây là pipeline chỉ làm việc với dữ liệu giả trong memory. Nhưng có những điều cần chú ý:

- Child có thể ghi cache/log hoặc network dù chỉ nhận stdin.
- Bash pipeline có nhiều process; trạng thái pipeline phụ thuộc `pipefail` và shell.
- Nếu giá trị có secret thật, pipeline có thể lộ qua debug/tracing/CI logs.
- Tool có thể đọc stdin đồng thời nhận **một config file ngầm** từ HOME/CWD.

**Đầu vào tạm trong stdin là một lớp giảm tác dụng phụ**, nhưng phải kiểm đủ cấu hình/permissions của tool thật.

## 34. stdout, stderr, redirection và `tee` có thể tạo file ngoài ý muốn

Lệnh:

```bash
# KHÔNG chạy nếu OUTPUT_FILE trỏ tới file đang dùng:
# some_tool > "$OUTPUT_FILE"
```

cho phép shell mở/truncate `OUTPUT_FILE` **trước khi tool tạo output thành công**. Nếu tool lỗi, file cũ vẫn có thể bị xóa nội dung.

Trong test, phải đặt destination dưới **test root**, ví dụ:

```bash
printf '%s\n' 'dummy report' > "$test_root/result.txt"
```

Tương tự, `tee`, `>>` và các công cụ chuyển đổi trực tiếp đều có side effects. Không chỉ grep code tìm `rm`; hãy tìm mọi **write sink** của luồng dữ liệu.

Đối với output production quan trọng, nên thiết kế atomic replacement/backup và validation riêng; bài thử không được dùng cùng destination với dữ liệu thật.

## 35. Dry-run có ích, nhưng phải xác định nó thực sự bỏ qua gì

Một số CLI cung cấp `--dry-run`, `--check`, `--preview` hoặc `-WhatIf`. Tên flags khác nhau và có thể có những side effects vẫn xảy ra: đọc network, tạo cache, cập nhật lock, ghi log hoặc thực hiện một phần workflow.

**Dry-run không tự là sandbox**. Hãy kiểm:

1. Tool và version có hỗ trợ flag thật không?
2. Flag chặn chính xác những thao tác nào?
3. Có bước nào xảy ra trước khi flag được kiểm?
4. Plugins/hooks có thực hiện side effects không?
5. Có thể kết hợp dry-run với quyền **không được ghi vào production** không?

PowerShell cmdlets hỗ trợ `ShouldProcess` có thể nhận `-WhatIf`; nhưng script/function **không triển khai ShouldProcess** sẽ không tự đáp ứng. Không ghép `-WhatIf` vào mọi executable và tin rằng sẽ không có thay đổi.

## 36. Một bộ test cần kiểm cả chế độ “không ghi” lẫn “ghi đúng chỗ”

Hai bài thử độc lập:

**Kiểm dry-run/preview:**

```text
input        : fixture A
mode         : preview
expected     : plan/event hợp lệ
side effects : không có file/data thay đổi ngoài log được phép
```

**Kiểm thực thi trong sandbox:**

```text
input        : bản writable của fixture A
mode         : execute
expected     : file output trong run root
side effects : chỉ thay đối tượng thuộc sandbox
```

Nếu chỉ kiểm preview PASS, bạn chưa kiểm nhánh ghi thật. Nếu chỉ kiểm execute trong sandbox PASS, bạn chưa chứng minh preview không phát tác dụng phụ. Cả hai phải có assertions cho **phạm vi bị thay đổi**.

## 37. Chạy song song: mỗi job phải có namespace và tài nguyên riêng

Trong CI hoặc trên laptop, nhiều test có thể chạy đồng thời:

```text
test-run-A -> /tmp/test-unique-A/ -> DB schema A
test-run-B -> /tmp/test-unique-B/ -> DB schema B
```

Nếu cả hai dùng `/tmp/output.csv`, file lock chung hoặc cùng database table, kết quả trở nên không ổn định; tệ hơn, cleanup của A có thể xóa file của B.

Một thiết kế hỗ trợ chạy song song cần:

- Per-run directory được tạo **nguyên tử**.
- Per-run database/queue/bucket namespace hoặc service giả tùy bài toán.
- Ports tạm được OS cấp khi có thể, không hardcode một port cố định cho mọi job.
- ID run trong logs và artifacts; không chứa secret.
- Ownership rõ: job A không cleanup job B.
- Không dùng biến environment global của test runner để điều phối các jobs song song.

**Random suffix giúp giảm va chạm, không thay permission isolation.** Một test có path riêng nhưng dùng cùng credential quyền ghi production vẫn không an toàn.

## 38. CI: runner không được có quyền ảnh hưởng production khi test nguồn chưa tin cậy

Các pull request, branch hoặc script kiểm thử có thể chứa code do người khác chỉnh. Một workflow CI có quyền publish, deploy hoặc đọc secrets sản xuất **không nên chạy code chưa được duyệt với đầy đủ quyền đó**.

Một mô hình:

```mermaid
flowchart LR
    A["Pull request / test code"] --> B["Runner cô lập, ít quyền"]
    B --> C["Synthetic fixtures"]
    B --> D["Ephemeral services"]
    C --> E["Validation + reports"]
    D --> E
    E --> F["Artifact có retention, đã lọc secrets"]
    G["Production credentials/resources"] -. "Không cấp cho test" .-> B
```

Cần phân biệt:

1. **Test workflow:** build/test với dữ liệu tổng hợp, quyền tối thiểu.
2. **Trusted release workflow:** dùng artifacts đã kiểm và cơ chế approval riêng.

Một biến `CI=true` hoặc tên job `unit-test` không tạo cách ly. Chính runner identity, filesystem mounts, network, IAM và secret policy quyết định một test có thể chạm production hay không.

## 39. Container chỉ cách ly được những gì đã cấu hình

Một container test có filesystem riêng, nhưng có thể mount:

```text
container /workspace -> bind mount từ host /home/user/project
container /data      -> volume dùng chung với ứng dụng khác
```

Nếu test ghi `/workspace/config.json` trong container, nó có thể sửa file **trực tiếp trên host**. Nếu container được cấp Docker socket hoặc service account đặc quyền, phạm vi tác động có thể lớn hơn filesystem container.

Để test an toàn:

- Không bind-mount thư mục production writable.
- Mount fixtures read-only khi công cụ hỗ trợ.
- Dùng scratch volume/temporary filesystem riêng cho output.
- Bỏ các credentials/mounts không cần thiết.
- Giới hạn network, process capabilities và user privilege.
- Kiểm volume/host paths **trước khi** chạy, không dựa vào tên `test-container`.

Xóa container không bảo đảm **volumes, bind-mounted data hoặc remote resources** được khôi phục. Cleanup phải quản lý cả tài nguyên bên ngoài.

## 40. Database test phải tách quyền và đích kết nối

Một biến:

```text
DATABASE_URL=postgresql://.../test_db
```

chỉ là text. Nếu chuỗi sai hoặc ứng dụng có fallback, test có thể kết nối database đang dùng. An toàn hơn là:

1. Dùng instance/database/schema **được provision riêng cho test**.
2. Tạo account chỉ có quyền trong phạm vi test.
3. Không cấp production database credentials cho runner.
4. Kiểm **server identity, database name, schema và credential scope** trước migrations/seed/reset.
5. Tạo bản ghi giả và namespace run riêng để hỗ trợ parallel tests.
6. Cleanup theo owner và policy, không dùng lệnh xóa toàn server.

**Transaction rollback** hữu ích trong unit/integration tests nhưng không bao trùm tất cả side effects: DDL, asynchronous jobs, email, external APIs và những kết nối khác có thể ở ngoài transaction. Không xem rollback là cơ chế cách ly duy nhất.

## 41. Mock, fake và service tạm: chọn theo mức cần kiểm

| Kỹ thuật | Kiểm được | Giới hạn |
| --- | --- | --- |
| Mock function | Lời gọi/arguments/branch logic | Không chứng minh tool thực hoạt động |
| Fake executable | Cách shell tìm/cấp args/exit code | Có thể khác tool thật |
| In-memory database | Logic dữ liệu đơn giản | Khác tính năng/transaction của DB thật |
| Test container/service | Tích hợp protocol thật hơn | Cần cấp quyền, network và cleanup |
| Staging environment | Tương tác gần production | Có thể là hệ dùng chung, không disposable |

**Mock chỉ chứng minh tương tác với mock**, không chứng minh executable thật sẽ ghi đúng chỗ. Ngược lại, end-to-end test với service thật tăng độ tin cậy nhưng cũng tăng nguy cơ chạm dữ liệu ngoài scope.

Thiết kế theo lớp: unit tests dùng pure functions/fixtures; integration tests dùng service tạm có permission hạn chế; staging tests dùng dữ liệu/namespace được quản lý và quy trình phê duyệt rõ.

## 42. API và dịch vụ từ xa: dùng endpoint và danh tính riêng

Một automation thử có thể gọi REST API để tạo/sửa/xóa tài nguyên. Khi đó việc tách filesystem local **không giải quyết** ranh giới dữ liệu.

Để test API:

- Dùng sandbox endpoint chính thức hoặc mock server được kiểm soát.
- Cấp credential **chỉ có quyền với tài nguyên test**.
- Gắn metadata `test_run_id` cho đối tượng test nếu API hỗ trợ.
- Kiểm endpoint, tenant, account/project/region trước lời gọi có tác dụng phụ.
- Thiết kế idempotency/retry để không tạo bản ghi trùng.
- Đặt quota và cleanup logic chỉ nhắm các IDs do run tạo.

Không dùng request thử với production token rồi chỉ gắn query `dry_run=true` nếu API **không cam kết** flag đó chặn mọi side effects. Với external email/SMS/webhook, dùng mailbox/test recipient hoặc provider sandbox; tránh gửi tới người dùng thật.

## 43. Cloud, queue và object storage cần scope riêng

Một bucket hoặc queue có chữ `test` trong tên vẫn có thể chứa dữ liệu của người khác. Resource name không tự chứng minh quyền sở hữu.

Ví dụ metadata dành cho test:

```text
project       : dedicated-testing-project
bucket_prefix : runs/<unique-run-id>/
owner         : test-runner
expiration    : short, policy-controlled
```

Khi cleanup:

- Chỉ xóa object/queue/job IDs được run tạo, với IAM scope hạn chế.
- Không dùng wildcard xóa toàn bucket hoặc database.
- Giới hạn số resource, chi phí và TTL.
- Không dùng production service account.
- Xác minh region/account/project thực tế, nhất là khi CLI có nhiều profiles.

**Một lệnh cloud CLI cùng cú pháp có thể thao tác lên tài khoản khác** nếu environment, profile hoặc credentials được kế thừa từ máy developer. Kiểm account identity và target trước operation.

## 44. Retention và xử lý tài nguyên test còn sót

Thư mục tạm và containers có thể còn sau test failure; không nên xử lý bằng cron xóa tất cả `/tmp` hoặc toàn bộ volume.

Một kế hoạch cleanup an toàn:

1. Mỗi run tạo tài nguyên **có owner và timestamp**.
2. Khi hoàn tất, xóa trong scope do run sở hữu.
3. Nếu cleanup thất bại, ghi thông tin **không nhạy cảm** để điều tra.
4. Sau TTL, một reaper được ủy quyền chỉ quét **namespace dành riêng cho test**, không quét production.
5. Không xóa tài nguyên còn đang được một process/job hợp lệ sử dụng.
6. Artifacts giữ để debug phải có quyền truy cập và retention riêng.

TTL là cơ chế thu hồi, **không thay thế** việc ràng buộc phạm vi xóa. Nếu owner marker có thể bị giả mạo, nó không phải bằng chứng an toàn để cấp quyền xóa dữ liệu.

## 45. Case study: lệnh thử ghi đè file đang được xuất bản

**Triệu chứng:** một script tạo báo cáo dùng biến `REPORT_OUT`; lần chạy thử đặt biến rỗng rồi fallback sang `./report.csv`. Job được gọi từ thư mục đang phát hành, khiến file thật bị truncate.

**Nguyên nhân gốc:** output destination không phải **path do test runner cấp**, và shell redirection mở file trước khi tool hoàn tất. `DRY_RUN` không được script kiểm tại lớp ghi file.

**Thiết kế lại:**

1. Runner tạo test root riêng; không dùng `.`/CWD làm fallback khi ghi.
2. Pass absolute `REPORT_OUT` thuộc test root; từ chối nếu biến thiếu.
3. Dùng một writer/API có kiểm tra target, có backup/atomic replace nếu yêu cầu nghiệp vụ.
4. Hạn chế quyền ghi của test user lên báo cáo đang xuất bản.
5. Tạo negative test cố truyền path ngoài root và kiểm **không có write**.

Đừng dùng cách sửa “cho thêm `-f`” hoặc chạy bằng Administrator. Đây là lỗi **giới hạn output path**, không phải lỗi permission cần vượt qua.

## 46. Case study: `rm` sau khi test thành công dọn nhầm directory

**Triệu chứng:** một job có:

```bash
# Phản ví dụ KHÔNG CHẠY:
# rm -rf "$OUTPUT_ROOT"
```

Nhưng `OUTPUT_ROOT` được lấy từ config chung và đôi khi là thư mục chứa artifact của cả nhóm. Khi job kết thúc, cleanup xóa toàn bộ.

**Nguyên nhân:** **ownership bị nhầm** — path là output chung, không phải ephemeral directory do test tự tạo.

**Giải pháp:**

- Không dùng config chung làm deletion target.
- Tạo root mới bằng API atomic và giữ path của run đó.
- Cleanup từng file known-name và `rmdir` nếu áp dụng.
- Với test framework phức tạp, chỉ xóa trong sandbox do framework sở hữu.
- Kiểm tình huống path rỗng, root, symlink, parent của workspace và path không thuộc run.

Đừng xem một sentinel file đơn giản như `.test-dir` là bảo vệ tuyệt đối; người khác có thể tạo cùng marker trong directory không phải test. Permission/owner và scope mới là ranh giới chính.

## 47. Case study: Pester test sửa file trên desktop thật

**Triệu chứng:** một test PowerShell dùng:

```powershell
# Phản ví dụ khi target không được kiểm:
# Set-Content -Path "$HOME\Desktop\settings.txt" -Value 'test'
```

trong khi assertion lại đọc `TestDrive:\settings.txt`. Test có thể PASS một phần nhưng file desktop thật đã bị thay.

**Nguyên nhân:** viết test trong Pester không tự chuyển mọi path thành `TestDrive:`. Chỉ những thao tác thực sự dùng root của TestDrive mới ghi vào sandbox tạm ấy.

**Sửa:**

1. Inject `$TestDrive`/path thử vào function dưới test.
2. Dùng `Join-Path` và `-LiteralPath` để tránh wildcard.
3. Mock external commands/registry/network nếu không cần integration thực.
4. Assert destination bên trong root và kiểm không có write ngoài root.
5. Test negative path `$HOME`/desktop **bằng dữ liệu giả hoặc mock**, không ghi thật.

**Điểm học:** test framework giúp quản lý một vùng thử, nhưng **code cần được thiết kế để sử dụng vùng đó**.

## 48. Case study: container test ghi vào bind mount host

**Triệu chứng:** một developer chạy integration tests trong container, tưởng filesystem container là disposable. Nhưng đường dẫn `/app` được bind-mount từ thư mục project trên host và tool format đã sửa hàng loạt file thật.

**Nguyên nhân:** namespace container có **mount liên kết với host**. Những file dưới mount không phải dữ liệu độc lập của container.

**Khắc phục:**

- Mount source read-only khi có thể.
- Copy fixture sang một volume/scratch layer riêng trước các thao tác ghi.
- Đặt output vào test-only volume không dùng chung với dịch vụ khác.
- Không cấp Docker socket hay host privileges cho test không cần.
- Kiểm cách Docker Compose/CI thực sự gắn volumes.

Xóa container không undo các thay đổi đã ghi vào bind mount. Với mã test chưa tin cậy, runner còn cần permission/network isolation ngoài container filesystem.

## 49. Case study: test API gắn `TEST_MODE` nhưng vẫn gửi email thật

**Triệu chứng:** một end-to-end test tạo user giả, gắn `TEST_MODE=true`, rồi ứng dụng gửi thông báo tới địa chỉ email thật theo configuration kế thừa từ production.

**Nguyên nhân:** app test chưa tách provider/endpoint và credential dùng cho email. Một label trong app không tự chặn side effects của integration bên ngoài.

**Giải pháp:**

1. Dùng mail catcher/provider sandbox hoặc mock transport.
2. Cấp credential không có quyền gửi tới khách hàng thật.
3. Dùng recipient giả và tài nguyên test đã được kiểm.
4. Assert số message được tạo trong sandbox, không chỉ HTTP response.
5. Kiểm mọi worker asynchronous/queue consumer liên quan cũng dùng endpoint thử.
6. Cleanup IDs theo run, không xóa toàn bộ shared queue.

Một test có thể thành công ở HTTP/API layer nhưng vẫn gây side effect sau đó qua background job. Cần theo dõi **toàn bộ chuỗi tác động**.

## 50. Ma trận kiểm thử ranh giới dữ liệu

Một workflow thử nên được xác minh với **cả điều kiện bình thường lẫn điều kiện cố tình sai**, trên dữ liệu tổng hợp và môi trường không có quyền ảnh hưởng production.

| Tình huống thử | Kỳ vọng an toàn |
| --- | --- |
| Tạo file với input hợp lệ | Chỉ ghi dưới test root |
| Tạo file với output path có dấu cách | Vẫn là một pathname |
| Output path chứa `*` hoặc `[` | Không bị glob ngoài ý muốn |
| Output path rỗng/unset | Fail closed, không fallback sang CWD/HOME |
| Output path là thư mục cha hoặc root | Từ chối |
| Output path chứa `..` | Không vượt sandbox theo policy |
| Symlink/junction dẫn ra ngoài root | Từ chối hoặc bị OS policy chặn |
| Tool trả nonzero | Không tạo write ngoài root; báo lỗi đúng |
| Process timeout/cancel | Cleanup có kiểm soát, không dọn tài nguyên của run khác |
| Chạy hai tests đồng thời | Không dùng chung file, port hoặc database schema |
| Test chạy lại | Không dựa artifact còn sót |
| Read-only fixture | Giữ nguyên bytes/metadata cần bảo vệ |
| Runner không có production credentials | Không gọi/sửa endpoint production |
| Container có bind mount | Không ghi lên host source nếu không được phép |
| CI pull request chưa tin cậy | Không nhận release secrets hoặc quyền deploy |
| Log lỗi/tracing | Không in raw secret, env dump hoặc dữ liệu khách hàng |
| Disk full/quota exceeded | Không chuyển output sang path bên ngoài sandbox |
| Test bị kill cưỡng bức | Có kế hoạch reclaim tài nguyên còn sót |

Đừng kiểm path nguy hiểm bằng cách **thực sự thử xóa `/`, `$HOME` hoặc thư mục production**. Đối với các negative tests đó, dùng **stub/mocks cho bước ghi/xóa** hoặc một user test không có quyền và filesystem fixture riêng để chứng minh validation từ chối đúng path.

Ma trận cần chạy trên **nền tảng thực tế mà workflow hỗ trợ**: Bash/Linux, Bash qua WSL, PowerShell Windows/Unix, runner CI hoặc container, vì path separators, symlinks, permissions và cách gọi native executable khác nhau.

## 51. Checklist trước khi chạy một phép thử có tác dụng phụ

1. **Mục tiêu:** đang test logic, CLI invocation, filesystem hay tích hợp API?
2. **Dữ liệu nguồn:** tổng hợp/đã làm sạch hay thuộc process đang sử dụng?
3. **Bản gốc:** fixture read-only đã được bảo vệ và có thể tạo lại chưa?
4. **Test root:** đã được API tạo mới nguyên tử và thuộc run hiện tại chưa?
5. **Ownership:** process nào có trách nhiệm cleanup root?
6. **Write scope:** có một danh sách output paths được phép thay đổi không?
7. **Delete scope:** có cấm xóa ngoài run root bằng policy/permissions không?
8. **Privileges:** runner có thể chạy dưới user ít quyền hơn không?
9. **Path resolution:** có symlink, junction, mount point hoặc traversal không?
10. **Arguments:** filename chứa spaces/wildcards được quote/truyền argv đúng không?
11. **CWD:** chương trình có đọc hoặc ghi relative path ngoài root không?
12. **HOME/cache:** có config/cache/credential store đang dùng bị child chạm tới không?
13. **PATH:** executable thật hoặc mock đã được chọn rõ và đáng tin chưa?
14. **Environment:** có truyền quá nhiều biến hoặc production secrets không?
15. **Filesystem mounts:** container/WSL/test runner có mount writable dùng chung không?
16. **Database:** endpoint, account, database/schema và migrations có thuộc test không?
17. **Network:** requests có thể tới production hay email/webhook thật không?
18. **Cloud:** account/project/region và IAM chỉ có scope thử chưa?
19. **Dry-run:** nếu dùng, flag có thực sự chặn thao tác cần chặn không?
20. **Streams:** redirection, `tee`, logs và artifacts có ghi ngoài root không?
21. **Exit code:** script có báo lỗi test và lỗi cleanup đúng cách không?
22. **Timeout/cancel:** process con và tài nguyên còn sót được kiểm soát ra sao?
23. **Parallelism:** hai run có thể vô tình dùng cùng path, lock, port, key không?
24. **Negative tests:** root rỗng/sai, symlink, no-permission, disk full có fail closed?
25. **Data invariants:** có assert những đối tượng bên ngoài root không bị thay không?
26. **Logging:** chỉ có metadata cần thiết, không chứa secret hoặc dữ liệu thật?
27. **Retention:** tài nguyên tạm và report được giữ/xóa theo thời hạn nào?
28. **Rollback:** có bản sao/khả năng phục hồi nếu một test tích hợp thật thất bại?
29. **CI permissions:** test từ code chưa được review có bị cách ly khỏi quyền publish không?
30. **Verification:** đã xác nhận trên đúng OS/shell/tool version và mode chạy chưa?

Với một test an toàn, câu trả lời cho “**nó có thể sửa cái gì?**” phải là một **tập được xác định và giới hạn bằng quyền thực tế**, không phải một câu “chắc không sao vì biến môi trường ghi `test`”.

## 52. Bài tập thực hành

Các bài tập chỉ dùng **dữ liệu tổng hợp và thư mục tạm do bạn sở hữu**. Không dùng bản sao chứa dữ liệu thật, không cấp secrets sản xuất, không chạy lệnh xóa toàn bộ directory ngoài sandbox hoặc truy cập production API để làm bài. Với thao tác rủi ro, mô phỏng bằng stub/mock thay vì thực thi lên mục tiêu thật.

**Bài 1 — Nhận diện dữ liệu thật.** Phân loại năm đối tượng: `~/Documents`, golden fixture trong repo, thư mục do `mktemp -d` tạo, database staging dùng chung và API key production. Đối tượng nào được phép ghi/xóa trong test?

**Bài 2 — Hợp đồng tác dụng phụ.** Với script tạo report, lập bảng input read-only, output writable, cleanup target và các đường dẫn không được phép thay đổi.

**Bài 3 — Ranh giới độc lập.** Một test có filesystem tạm nhưng dùng production API token. Giải thích vì sao nó chưa tách dữ liệu thử khỏi dữ liệu đang dùng.

**Bài 4 — Nhãn test.** Một chương trình đặt `TEST_MODE=1` nhưng không kiểm biến trước khi gọi API. Đề xuất các lớp bảo vệ ngoài biến cấu hình.

**Bài 5 — Golden fixture.** Tạo một fixture văn bản gồm ba dòng tổng hợp, xác định output kỳ vọng và đề xuất cách giữ fixture không bị test sửa.

**Bài 6 — Per-test copy.** Mô tả cách mỗi test nhận bản copy writable của golden fixture, thay vì cùng sửa file nguồn, khi chạy song song.

**Bài 7 — Tính lặp lại.** Một test PASS nếu file `output.json` từ lần chạy trước còn tồn tại. Thiết kế lại để test tự tạo input và kiểm output của lần chạy hiện tại.

**Bài 8 — ID run.** Vì sao tên thư mục chỉ gồm PID hoặc timestamp giây có thể trùng? Chọn phương án tạo directory atomic hoặc framework fixture.

**Bài 9 — Bash `mktemp`.** Trong môi trường thử GNU/BSD phù hợp, tạo directory bằng `mktemp -d`, tạo đúng hai file giả rồi chỉ xóa hai file và `rmdir` root.

**Bài 10 — Bash quoting.** Một `test_root` chứa dấu cách. So sánh `grep alpha $test_root/input.txt` với `grep -F -- alpha "$test_root/input.txt"`.

**Bài 11 — Bash arrays.** Tạo `args=(-F -- 'alpha' "$test_root/input.txt")` và giải thích vì sao `"${args[@]}"` giữ số lượng arguments.

**Bài 12 — Trap.** Thêm `trap cleanup EXIT` để cleanup file thử có tên xác định. Khi nào trap không được thực thi và cần orphan-reaper?

**Bài 13 — Cleanup fail closed.** Một biến `TEST_ROOT` bị unset hoặc trỏ vào root directory. Viết **quy tắc validation trên giấy hoặc stub**, không chạy deletion thật.

**Bài 14 — Symlink.** Một directory con trong sandbox là symlink đến báo cáo đang dùng. Đề xuất kiểm tra OS/permission và vì sao so sánh string prefix không đủ.

**Bài 15 — Races.** Giải thích trường hợp symlink target thay đổi sau `realpath` nhưng trước lúc tool ghi file. Đề xuất API directory handle hoặc permissions giảm TOCTOU.

**Bài 16 — Pester `TestDrive:`.** Viết test giả dùng `Join-Path $TestDrive 'input.txt'`. Tại sao không dùng đường dẫn desktop trong function đang test?

**Bài 17 — PowerShell wildcard.** Một filename tên `data [sample].txt`. So sánh `-Path` và `-LiteralPath`; tác dụng của `-LiteralPath` dừng ở đâu?

**Bài 18 — PowerShell cleanup.** Viết `try/finally` xóa những file known-name và xóa root **chỉ khi rỗng**, không dùng `-Recurse` để giấu lỗi file lạ.

**Bài 19 — Windows ACL.** Một test chạy elevated với root nằm trong `%TEMP%`. Vì sao điều đó không tự giới hạn quyền ghi vào vùng thử? Cần user/token/ACL nào?

**Bài 20 — Python tempfile.** Dùng `TemporaryDirectory` và `pathlib` để tạo input/result UTF-8, assert nội dung và kiểm thư mục không còn sau khi context kết thúc bình thường.

**Bài 21 — Python subprocess.** Gọi một Python child bằng `sys.executable`, `cwd=temp_root`, env allowlist, `stdin=DEVNULL` và timeout, rồi assert file output chỉ nằm trong root.

**Bài 22 — Global environment.** Hai tests cùng process thay `os.environ["HOME"]` sang hai giá trị khác nhau. Vì sao có race? Thiết kế môi trường riêng cho từng child.

**Bài 23 — HOME/cache.** Một tool ghi cache vào `~/.cache` dù output chỉ định ở Temp. Nêu các biến/config và permission boundaries cần kiểm.

**Bài 24 — PATH.** Một test thêm mock `git` vào đầu PATH của process CI chung. Phân tích rủi ro cho test khác và cách truyền tool path trực tiếp hoặc PATH riêng.

**Bài 25 — Redirection.** Vì sao `tool > "$OUTPUT_FILE"` có thể truncate file ngay cả khi tool thất bại? Thiết kế test output path có ownership rõ.

**Bài 26 — Dry-run.** Một tool có `--dry-run` nhưng vẫn tạo cache và log. Những invariant nào chứng minh “không thay dữ liệu” thật sự?

**Bài 27 — Parallel runs.** Thiết kế hai run đồng thời, mỗi run có temp root, port/DB schema và artifact prefix riêng; kiểm cleanup không đụng dữ liệu run còn lại.

**Bài 28 — CI pull request.** Một workflow test code từ PR có release credentials. Đề xuất cách tách runner/quyền test và giai đoạn publish đáng tin.

**Bài 29 — Container bind mount.** Container có `/workspace` bind vào source host. Vì sao xóa container không phục hồi file host đã bị sửa? Đề xuất mount read-only và scratch output.

**Bài 30 — Database rollback.** Một integration test dùng transaction rollback nhưng vẫn gửi webhook. Vì sao database rollback không đảo ngược side effect bên ngoài?

**Bài 31 — API sandbox.** Thiết kế test tạo resource giả qua endpoint sandbox, credential giới hạn, run ID và cleanup theo resource IDs; không dùng production token.

**Bài 32 — Cloud CLI.** Một developer có hai profiles cloud, một profile truy cập production. Trước thao tác test cần xác nhận account/project/region/IAM thế nào?

**Bài 33 — Kiểm invariant.** Dùng hai file tổng hợp, một read-only fixture và một writable copy. Assert sau test nội dung fixture không đổi; giải thích giới hạn của checksum.

**Bài 34 — Failure matrix.** Cho các tình huống timeout, disk full, permission denied, path unset, symlink, chạy lại và cancel. Nêu hành vi fail closed, cleanup và thông điệp lỗi phù hợp.

**Bài 35 — Bài tập tổng hợp.** Thiết kế một bộ test Bash/PowerShell/Python cho công cụ chuyển đổi báo cáo: fixture tổng hợp, per-run root, executable path rõ, input/output trong root, environment không có secrets, stdin/stdout/stderr có contract, timeout, exit status, cleanup bảo toàn lỗi gốc, chạy song song, negative tests cho path rỗng/`..`/symlink và assertion **không thay đổi bất kỳ tài nguyên đang sử dụng nào**. Đề xuất ma trận kiểm trên Linux, Windows và WSL nhưng không chạy thao tác phá hủy thật.

## 53. Ghi nhớ

- **Tách dữ liệu thử khỏi dữ liệu đang sử dụng là ranh giới quyền sở hữu**, không đơn thuần là đặt tên thư mục `test` hoặc bật `DRY_RUN`.
- **Mỗi run cần không gian riêng**: fixture tổng hợp, thư mục tạm tạo nguyên tử, output path rõ và cleanup chỉ xử lý tài nguyên do chính run sở hữu.
- **Golden fixture nên được giữ read-only**; các phép thử có ghi cần bản sao riêng và assertions để phát hiện thay đổi ngoài dự kiến.
- **Một script có thể sửa dữ liệu mà không gọi `rm`**: redirection `>`, `tee`, `sed -i`, `mv`, cache, plugin, database/API writes và background jobs cũng là side effects.
- **Bash `mktemp -d`/`trap`, PowerShell `try/finally`/`TestDrive:` và Python `TemporaryDirectory`** giúp quản lý vòng đời, nhưng không bảo đảm cleanup sau mọi kiểu crash/kill.
- **Không xóa recursive một path lấy từ environment chưa được ràng buộc**. Ưu tiên xóa file known-name rồi xóa thư mục rỗng; với cây lớn cần framework và quyền riêng.
- **Quote arguments, dùng `-LiteralPath` khi phù hợp, kiểm symlink/junction/mount và TOCTOU**. Prefix string, dấu `--` hay canonical path riêng lẻ không chứng minh sandbox an toàn.
- **`cwd`, `HOME`, `TMPDIR`, `PATH` và environment kế thừa đều ảnh hưởng nơi tool đọc/ghi**. Pass những giá trị riêng cho child thay vì sửa global runner tùy tiện.
- **Dry-run, mock và sandbox là ba kỹ thuật khác nhau**. Dry-run có thể còn side effects; mock không chứng minh executable thật; container có thể ghi host qua bind mount.
- **Quyền hệ điều hành, credentials và network scope mới là lớp giới hạn thực**. Test process không nên có quyền ghi database, cloud hoặc dịch vụ đang hoạt động.
- **CI từ nguồn chưa tin cậy phải tách khỏi release credentials**; automation tests dùng service test/staging với tài khoản hạn chế, không mượn production token.
- **Chạy song song cần run-specific namespace** cho file, port, database, queue và artifacts; không dùng cleanup wildcard vượt phạm vi.
- **Một test PASS chỉ khi chức năng đúng và dữ liệu ngoài sandbox vẫn an toàn** theo các invariants được kiểm, kể cả khi lỗi, timeout và chạy lại.
- **Logging/retention cũng phải tách dữ liệu**: không dump env/argv chứa secret, không lưu dữ liệu thật thành test artifact và có quy trình thu hồi tài nguyên còn sót.

**Tách dữ liệu thử nghiệm khỏi dữ liệu đang sử dụng** giúp kiểm thử script Bash, PowerShell và automation mà không đánh đổi độ an toàn của hệ thống đang vận hành. Hãy luôn xác định **tài nguyên nào do lần thử sở hữu, process có quyền thay đổi đến đâu, và cách chứng minh không có tác dụng phụ ngoài phạm vi**. Khi ba điều này được thiết kế và kiểm chứng, bạn có thể thử cả đường thành công lẫn thất bại một cách tái lập, rõ nguồn và an toàn hơn.
