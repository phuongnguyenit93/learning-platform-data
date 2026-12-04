# Đối chiếu đầu ra, mã thoát và tác động phụ

## 1. Một script in đúng kết quả chưa chắc đã chạy đúng

Giả sử một script tạo báo cáo CSV, ghi thông báo <code>Done</code> ra terminal và được CI đánh dấu thành công. Người quản trị phát hiện ba vấn đề: báo cáo chứa dữ liệu sai, một lệnh kiểm tra phía trước đã trả mã lỗi, và thư mục tạm còn nhiều file chưa được dọn. Nếu kiểm thử chỉ so dòng <code>Done</code> với một chuỗi kỳ vọng, cả ba vấn đề đều bị bỏ qua.

Với shell automation, một lần chạy có **ít nhất ba nhóm kết quả cần đối chiếu**:

1. **Đầu ra:** dữ liệu trên stdout, thông tin trên stderr và những artifact được tạo ra.
2. **Mã thoát:** numeric exit status mà process trả cho launcher; với shell pipelines còn có status từng chặng và errors của cmdlet.
3. **Tác động phụ:** những thay đổi ngoài giá trị trả về như tạo/sửa/xóa file, đổi quyền, sinh tiến trình, ghi database, gọi network, cập nhật environment hoặc giữ tài nguyên chưa dọn.

Ba nhóm này không thay thế nhau. Một chương trình có thể trả <code>0</code> nhưng ghi sai file, trả <code>1</code> nhưng vẫn tạo artifact hợp lệ, hoặc in thông báo lỗi trên stderr nhưng hoàn tất thành công theo hợp đồng riêng của tool.

Bài **“Đối chiếu đầu ra, mã thoát và tác động phụ”** nằm trong chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát; thực hành viết script, quản lý tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Vì vậy bài tập trung vào cách biến hành vi thực tế của script thành **những điều kiện kiểm thử rõ ràng, tự động và có thể tái hiện**.

**Sau bài học, bạn có thể:**

- Định nghĩa một **hợp đồng kiểm thử** cho stdout, stderr, exit status và side effects.
- Chọn cách so sánh **bytes, text, dữ liệu có cấu trúc và semantic values** đúng mục đích.
- Kiểm thử Bash commands, pipelines, command substitutions và <code>pipefail</code> mà không đánh mất lỗi upstream.
- Phân biệt PowerShell ErrorRecord, <code>$?</code>, <code>$LASTEXITCODE</code>, exception và process exit code.
- So trạng thái file/directory, quyền, processes và calls to external services trước/sau.
- Dùng fixtures, workspace cô lập, cleanup và assertions an toàn; không chạm production.
- Viết golden tests và regression tests có kiểm soát sự khác biệt encoding, locale, path và thời gian.
- Đánh giá những test bị che lỗi vì redirect streams, cleanup hoặc logging.
- Dựng ma trận kiểm thử cho Linux, Windows, CI và shell không tương tác.
- Thiết kế báo cáo thất bại có thể chẩn đoán mà không làm lộ secrets.

**Ranh giới an toàn:** ví dụ sử dụng dữ liệu giả, thư mục thử nghiệm riêng và quyền người dùng thông thường. Không kiểm thử side effects bằng cách xóa file production, thay service/registry/ACL thật, gọi endpoint mang tác động hoặc in credentials vào logs. Khi cần quan sát network, privileged operations hay destructive behavior, dùng mock/staging được cấp quyền cùng rollback rõ.

## 2. Hợp đồng kết quả: không phải một biến, mà là một bộ quan sát

Đặt một mô hình khái quát cho một lần thực thi:

\[
\mathrm{Run}(C, I, E, S_0) \rightarrow (O_{\mathrm{out}}, O_{\mathrm{err}}, R, S_1)
\]

Trong đó:

- <code>C</code> là script/command cùng phiên bản interpreter.
- <code>I</code> là input qua arguments, stdin, files hoặc API.
- <code>E</code> là environment: shell, cwd, PATH, OS, locale, permissions, TTY, limits và dependencies.
- <code>S_0</code> là trạng thái bên ngoài trước khi chạy.
- <code>O_out</code> là những bytes/dữ liệu trên stdout.
- <code>O_err</code> là những bytes/thông tin trên stderr.
- <code>R</code> là numeric exit status của process hoặc một error contract được xác định rõ.
- <code>S_1</code> là trạng thái bên ngoài sau chạy.

**Hợp đồng kiểm thử** là tập những kỳ vọng đối với tuple trên. Ví dụ:

~~~text
Input:
  --input fixture.csv --output report.json
Expected stdout:
  exactly one JSON object with {"status":"ok","rows":2}
Expected stderr:
  empty for successful run
Expected process exit:
  0
Expected side effects:
  report.json exists and validates against schema v1
  content contains exactly two records
  no unexpected files, network calls or leftover child processes
Preconditions:
  project-scoped temp dir, no network, noninteractive shell
~~~

Một test chỉ so stdout mới kiểm được **một phần** của hợp đồng. Một test chỉ so exit code là phép kiểm tra yếu hơn nữa, nếu nghiệp vụ thực nằm trong artifact.

### 2.1. Exit 0 nghĩa gì và không nghĩa gì?

Với nhiều chương trình, zero biểu thị hoàn tất theo convention, nonzero biểu thị một trạng thái khác. Tuy nhiên mỗi native tool có thể định nghĩa code riêng: command tìm kiếm có thể trả 1 khi không thấy match mà đây là kết quả nghiệp vụ bình thường; công cụ sao chép có thể dùng bitmask mã thoát.

Không viết quy tắc cứng “mọi nonzero đều cùng một lỗi” cho mọi program. **Đọc hợp đồng của chính executable** và ánh xạ code vào pass/fail/expected-special-case.

### 2.2. Stderr có nội dung không nhất thiết là failure

Một số công cụ ghi progress, warnings hoặc thông tin phiên bản lên stderr nhưng vẫn trả 0. Khi consumer cần JSON sạch, stdout phải là kênh dữ liệu có schema, còn stderr có thể chứa diagnostics. Một test có thể yêu cầu stderr rỗng theo **hợp đồng riêng**, nhưng không nên áp giả định đó cho mọi native program.

### 2.3. Tác động phụ có thể quan trọng hơn mọi thông báo

Nếu script quản lý backup trả 0 nhưng không tạo backup được kiểm tra, test chưa pass. Nếu script thử ghi một file tạm rồi để lại credentials trong đó, side-effect contract bị vi phạm dù stdout chính xác. Tác động phụ có thể là **thứ cần xảy ra, thứ không được xảy ra hoặc thứ phải được dọn**.

## 3. Phân loại điều kiện kiểm thử theo hợp đồng

| Lớp | Câu hỏi | Ví dụ assertion |
| --- | --- | --- |
| Stdout exact | Bytes/text phải giống hệt? | Một dòng <code>OK</code> kết thúc LF |
| Stdout structured | Dữ liệu đúng schema/giá trị? | JSON key <code>count</code> là số 2 |
| Stderr | Có lỗi/warning đúng loại? | Regex chỉ khớp error code, không phụ thuộc locale |
| Process status | Launcher nhận status gì? | Exit 2 cho input sai |
| Per-stage status | Một pipeline có che upstream failure? | Stage 1 nonzero được phát hiện |
| Files created | Có artifact đúng chỗ? | Path tồn tại, regular file |
| File content | Artifact có dữ liệu đúng? | CSV headers, record count, UTF-8 no BOM |
| Mutations forbidden | Có thay thứ không được thay? | Input file hash giữ nguyên |
| Processes | Có tài nguyên chưa dọn? | Không còn child process thuộc job sau deadline |
| Network | Có call được phép/chưa được phép? | Fake endpoint nhận đúng một request |
| Environment | Có rò thay đổi ra caller? | PATH của shell cha không đổi |
| Security | Có bí mật lộ/log hoặc permission mở rộng? | Secret không xuất hiện trong logs |
| Timing | Job nằm trong deadline hợp lệ? | Timeout được báo và cleanup an toàn |
| Idempotency | Chạy lại có duplicate effect? | Second run không tạo thêm bản ghi |

**Không nhất thiết test mọi hàng cho mọi command.** Nếu command thuần chỉ trả một string, test stdout/status có thể đủ. Nếu command tạo artifact và gọi API, cần thêm quan sát độc lập về trạng thái.

## 4. Sơ đồ đường đi dữ liệu trong test harness

~~~mermaid
flowchart TD
    A["Test fixture + sandbox state S0"] --> B["Launcher pin shell/version/cwd/env"]
    B --> C["Command hoặc shell script được kiểm"]
    C --> D["stdout"]
    C --> E["stderr"]
    C --> F["Process exit code"]
    C --> G["Side effects: files/process/network"]
    D --> H["Oracle: compare bytes/text/schema"]
    E --> I["Oracle: diagnostics contract"]
    F --> J["Oracle: status contract"]
    G --> K["Oracle: state diff S1-S0"]
    H --> L{"Tất cả assertions hợp lệ?"}
    I --> L
    J --> L
    K --> L
    L -->|Có| M["PASS + cleanup"]
    L -->|Không| N["FAIL + redacted evidence + cleanup"]
~~~

### 4.1. Test harness cần thu dữ liệu trước cleanup

Nếu chạy cleanup trước khi lưu artifact metadata và status, có thể làm mất chứng cứ. Trình tự nên là:

1. Thiết lập fixture và baseline.
2. Gọi command bằng launcher có kiểm soát.
3. **Ngay lập tức capture exit status** nếu API dễ bị thay thế giá trị sau lệnh khác.
4. Lưu stdout, stderr, artifacts và trạng thái cần thiết.
5. Đánh giá tất cả assertions.
6. Dọn những tài nguyên test sở hữu.
7. Trả **status cuối của test harness**, không che lỗi bởi lệnh ghi log/cleanup.

### 4.2. Không để test harness tự tạo false positive

Một harness kém có thể parse sai stdout, bỏ qua nonzero hoặc coi artifact cũ còn sót là output của lần chạy mới. Cần test chính harness với trường hợp cố tình trả code 7, tạo file sai, stderr bất thường và fixture thiếu.

## 5. Chọn oracle: exact, structured, property hay differential?

**Oracle** là cách quyết định kết quả đúng/sai. Có nhiều mức:

| Kiểu oracle | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| So exact bytes | Protocol, binary, BOM/EOL, checksum | Quá nhạy với những byte được phép khác |
| So exact text | CLI output có contract ổn định | Locale/spacing/newline gây false failure |
| So parsed JSON/CSV | Dữ liệu structured | Parser bỏ duplicate keys, đổi type/order |
| So invariant/property | Output có thời gian/ID khác mỗi run | Assertion yếu có thể bỏ sót lỗi |
| Golden/snapshot | Output lớn, ít thay đổi, review được | Snapshot update dễ hợp thức hóa bug |
| Differential | So hai implementations/versions | Cả hai có thể sai giống nhau |
| Metamorphic | Biến đổi input có relation đầu ra dự kiến | Quan hệ được chọn phải hợp nghiệp vụ |
| State transition | Có side effects | Quan sát thiếu nguồn trạng thái/race |

### 5.1. Exact comparison khi byte-level là hợp đồng

Nếu file truyền sang Unix parser yêu cầu UTF-8 no BOM và LF, text “trông đúng” trong editor là chưa đủ. Cần so bytes, BOM, line endings, final newline và có thể file permissions.

### 5.2. Structured comparison khi trình bày không quan trọng

Nếu JSON cho phép key order khác, test không nên so nguyên hai chuỗi JSON. Hãy parse JSON, xác minh types, keys và values; nếu mảng là ordered, vẫn phải giữ thứ tự mảng. JSON numbers, dates, duplicate keys và objects với key casing khác nhau cần test theo **schema tiêu thụ thật**.

### 5.3. Không normalize vô tội vạ

Xóa hết whitespace, sort mọi dòng hay ép lower-case để test pass có thể làm mất bug. Chỉ normalize những khác biệt **được contract cho phép**. Ví dụ với JSON objects có key order không quan trọng thì normalize key order có thể hợp lý; với một danh sách ưu tiên, sort output là sai vì thứ tự có ý nghĩa.


## 6. Đối chiếu stdout theo byte và theo dòng

Stdout là byte stream của process. Việc terminal hiển thị một chuỗi dễ đọc **không chứng minh** nội dung byte thực sự trùng kỳ vọng. Những khác biệt dễ bị bỏ qua:

- CRLF thay cho LF.
- Có hoặc không có newline cuối.
- UTF-8 BOM hoặc UTF-16LE BOM.
- NUL bytes, non-ASCII và Unicode normalization.
- Dấu cách cuối dòng, tab và escape codes ANSI.
- Progress hoặc diagnostics vô tình xen vào dữ liệu.
- Output bị buffer, ghi từng phần hoặc đổi thứ tự.

### 6.1. So exact bytes bằng cmp

~~~bash
# Chỉ thực hiện trong thư mục lab riêng và với file không tồn tại sẵn.
printf 'OK\n' > expected.out
printf 'OK\n' > actual.out

if cmp -s -- expected.out actual.out; then
    printf 'byte-identical\n'
else
    printf 'bytes differ\n' >&2
fi
~~~

<code>cmp</code> so byte equality; flag <code>-s</code> có thể khác trên vài implementations nên kiểm tra tool version khi đòi portability nghiêm ngặt. **Không chỉ dùng diff cho binary output** vì một số công cụ so text có thể biểu diễn khác hoặc bỏ qua thông tin quan trọng.

### 6.2. So text bằng diff theo contract

~~~bash
# Files test đã được tạo trong workspace an toàn:
diff -u -- expected.txt actual.txt
rc=$?

case $rc in
    0) printf 'same content\n' ;;
    1) printf 'text differs\n' >&2 ;;
    *) printf 'diff could not compare files: %s\n' "$rc" >&2 ;;
esac
~~~

GNU <code>diff</code> thường trả 0 nếu giống, 1 nếu khác, lớn hơn 1 nếu không thể so. Phân biệt **nội dung khác** với **lỗi công cụ kiểm thử**.

### 6.3. Command substitution làm mất trailing newlines

~~~bash
a=$(printf 'hello')
b=$(printf 'hello\n')
if [ "$a" = "$b" ]; then
    printf 'The shell strings appear equal\n'
fi
~~~

Bash command substitution bỏ các newline cuối, do vậy hai output khác bytes có thể trở thành **một giá trị string giống nhau**. Shell variables cũng không phải binary buffers để giữ NUL. Khi cần so bytes, redirect stdout vào file kiểm thử và dùng byte comparison.

### 6.4. Kích thước và checksum chỉ là bằng chứng phụ

~~~bash
# Chỉ với artifact test:
wc -c < actual.out
# sha256sum actual.out        # Nếu công cụ có sẵn và được tin
~~~

Kích thước khác chắc chắn không byte-identical; cùng kích thước không chứng minh giống bytes. Hash mạnh hữu ích để fingerprint khi có expected digest độc lập, nhưng không giải thích schema correctness và không tự tạo provenance/trust.

## 7. Dữ liệu có cấu trúc: so JSON/CSV bằng ngữ nghĩa

Một JSON document có thể đổi thứ tự object keys hoặc indentation nhưng vẫn có cùng ý nghĩa theo schema. Trường hợp này so nguyên hai chuỗi text sẽ tạo false failures.

### 7.1. JSON: kiểm tra kiểu và giá trị

~~~json
{"status":"ok","count":2,"items":["alpha","beta"]}
~~~

Oracle nên kiểm tra:

- <code>status</code> là string đúng <code>ok</code>.
- <code>count</code> là giá trị số 2, không phải string <code>"2"</code> khi schema yêu cầu số.
- <code>items</code> là array hai phần tử; thứ tự còn quan trọng nếu contract nói vậy.
- Những field bắt buộc đều hiện diện; extra fields chỉ được phép khi schema chấp nhận.
- Không có text debug trước/sau JSON trên stdout.
- Cách xử lý keys trùng nhau, case variants và number precision được xác định theo parser.

~~~powershell
$json = '{"status":"ok","count":2,"items":["alpha","beta"]}'
$obj = ConvertFrom-Json -InputObject $json -ErrorAction Stop

if ($obj.status -cne 'ok') { throw 'Unexpected status' }
if ($obj.count -ne 2) { throw 'Unexpected count' }
if (@($obj.items).Count -ne 2) { throw 'Wrong number of items' }
~~~

PowerShell <code>ConvertFrom-Json</code> có khác biệt giữa Windows PowerShell 5.1 và các nhánh 7.x. Khi schema cần kiểm tra duplicate keys, key casing hoặc exact number types, dùng parser/schema validator đáp ứng yêu cầu cụ thể thay vì suy từ property có vẻ đúng.

### 7.2. CSV: header, delimiter, quotes, types và encoding

~~~powershell
# Mẫu string không phụ thuộc vào PowerShell here-string syntax.
$csv = @(
    'Name,Count',
    'alpha,2',
    'beta,3'
) -join [Environment]::NewLine

$rows = @($csv | ConvertFrom-Csv)
if ($rows.Count -ne 2) { throw 'Wrong number of rows' }
if ($rows[0].Name -cne 'alpha') { throw 'Wrong first record' }
if ($rows[0].Count -cne '2') { throw 'Wrong CSV string value' }
~~~

Properties từ <code>ConvertFrom-Csv</code> thường là strings; đừng coi <code>'2'</code> và integer 2 là tương đương nếu downstream yêu cầu typed data. Khi xuất CSV, Windows PowerShell 5.1 và PowerShell 7.x có default metadata và encoding khác nhau; test BOM, delimiter, quoting và file bytes nếu consumer phụ thuộc chúng.

### 7.3. Chỉ chuẩn hóa phần contract cho phép

Nếu JSON object keys không có thứ tự, normalize key order trước so có thể hợp lý. Nhưng **không sort mảng JSON hoặc CSV records** nếu thứ tự là một phần nghiệp vụ. Không xóa tất cả whitespace trong log để test pass nếu whitespace/field separators có nghĩa.

## 8. Stderr và diagnostic messages: kiểm tra đúng mức ổn định

Stderr được dùng cho errors và diagnostics, nhưng không có định dạng chung. Những thứ dễ thay đổi gồm path, PID, timestamp, locale, stack traces và color/progress codes.

| Hợp đồng | Assertion gợi ý | Tránh |
| --- | --- | --- |
| Success không có warning | Stderr rỗng nếu được quy định | Coi mọi stderr là lỗi cho mọi tool |
| Missing input | Exit 2 + error code/category ổn định | So nguyên câu tiếng Anh |
| Timeout | Timeout category + status rõ | So mili-giây tuyệt đối |
| Warning được phép | Đúng warning code, không chứa secret | Bỏ qua toàn bộ warnings |
| Auth failure | Đúng status/transport category | Log token/password thật |

### 8.1. Bắt riêng streams

~~~bash
# Chỉ dùng một command test đã được cho phép.
# some_approved_tool > stdout.txt 2> stderr.txt
# rc=$?
~~~

Nếu test cần stdout chứa JSON sạch, không nối <code>2>&1</code> trước khi parser nhận stream, vì stderr có thể phá schema. Giữ stderr riêng cũng cho phép xác định **stream nào** sinh message.

### 8.2. Stderr rỗng không bảo đảm thành công

Program có thể fail mà không ghi stderr, hoặc diagnostics được ghi vào hệ thống logging khác. Đồng thời stdout có thể tồn tại dù process trả code 7. Bắt buộc so **status và artifact** khi chúng có trong contract.

## 9. Mã thoát trong Bash/POSIX shell: capture ngay lập tức

Với đa số lệnh, zero nghĩa success theo convention, nonzero thể hiện một trạng thái khác theo contract của tool. Cần phân biệt **exit status của command**, status của pipeline, status của shell script và status mà launcher cuối cùng nhận.

### 9.1. Giữ numeric code gốc

~~~bash
/bin/sh -c 'exit 7'
rc=$?
printf 'Child status=%s\n' "$rc"
~~~

**Kỳ vọng:** in <code>7</code>. Một <code>printf</code> chạy trước dòng <code>rc=$?</code> sẽ thay status cuối, khiến test lấy nhầm 0.

### 9.2. Expected failure không nên làm harness thoát trước assertion

~~~bash
(
    set -e

    if /bin/sh -c 'exit 7'; then
        printf 'Expected nonzero, got success\n' >&2
        exit 1
    else
        rc=$?
        if [ "$rc" -ne 7 ]; then
            printf 'Expected 7, got %s\n' "$rc" >&2
            exit 1
        fi
        printf 'Observed expected error 7\n'
    fi
)
~~~

Vì command nằm trong điều kiện <code>if</code>, harness kiểm tra được expected failure. Tuy nhiên nếu mục tiêu là test chính <code>errexit</code>, phải giữ đúng vị trí command trong control flow thay vì vô tình thay semantics.

### 9.3. Toán tử ! phù hợp Boolean, không phù hợp capture original status

~~~bash
if ! /bin/sh -c 'exit 7'; then
    printf 'child failed\n'
fi
~~~

Sau phép phủ định <code>!</code>, status quan sát trong nhánh có thể là status của phép phủ định (0), không phải 7. Muốn numeric code thật, dùng <code>if command; then ... else rc=$?; fi</code> hoặc tạm tắt errexit trong subshell rồi capture.

### 9.4. Những mã 126, 127 và tín hiệu

Bash thường dùng 127 cho command not found và 126 cho command không thể chạy. Signal termination thường biểu diễn bằng convention <code>128 + signal number</code>, nhưng không dùng những mã này làm chuẩn tuyệt đối cho mọi tool/OS. Test nên dựa trên **contract của đúng executable, shell và platform**.

## 10. Pipeline có thể che upstream failure

Trong Bash, exit code pipeline mặc định thường là status của stage cuối. Với <code>pipefail</code>, status có thể phản ánh stage thất bại bên phải nhất. POSIX sh không bắt buộc hỗ trợ <code>pipefail</code>.

### 10.1. Thử bằng hai subshell

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'default=%s\n' "$?"
)

(
    set +e
    set -o pipefail
    false | cat
    printf 'pipefail=%s\n' "$?"
)
~~~

Kỳ vọng với Bash: lần đầu 0 nếu <code>cat</code> thành công; lần sau nonzero.

### 10.2. PIPESTATUS để biết stage nào lỗi

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    codes=( "${PIPESTATUS[@]}" )
    printf 'stage1=%s, stage2=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

Cụm <code>PIPESTATUS</code> là array của Bash. Phải copy array **ngay sau pipeline**: nếu chạy logging trước, <code>PIPESTATUS</code> đã có thể thay. Khi test nhiều stages, lưu kết quả riêng trước khi gọi một command khác.

### 10.3. Pipeline test không được chỉ kiểm tra stdout

~~~bash
# Stage đầu thất bại; stage sau vẫn có thể chạy hết:
false | cat
~~~

Nếu test chỉ thấy stdout rỗng và status 0, nó có thể tưởng pipeline pass. Với <code>grep</code> hoặc <code>head</code>, nonzero hoặc SIGPIPE có thể là kết quả được dự kiến tùy pipeline contract; không áp <code>pipefail</code> rồi coi mọi chương trình dừng sớm là lỗi nghiệp vụ.

### 10.4. Process substitution và command substitution có status riêng

Một command xuất dữ liệu nhưng thoát nonzero có thể được bọc trong command substitution:

~~~bash
output=$(/bin/sh -c 'printf "partial"; exit 7')
rc=$?
printf 'stdout=%s status=%s\n' "$output" "$rc"
~~~

Output <code>partial</code> tồn tại dù status 7. Trong script thực, context của assignment, command substitution và shell options có thể ảnh hưởng cách lỗi được lan truyền; test phải giữ cấu trúc tương ứng.

## 11. PowerShell: ErrorRecord, $?, $LASTEXITCODE và exit không đồng nhất

PowerShell là object pipeline shell. Cmdlets có thể phát **non-terminating errors**, terminating exceptions hoặc warning/error records; native applications trả **numeric process exit code**.

| Cơ chế | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| <code>$LASTEXITCODE</code> | Exit code của native program gần nhất liên quan | Có thể giữ giá trị cũ nếu không có native call mới |
| <code>$?</code> | Boolean success của statement/pipeline | Không thay numeric exit code |
| <code>$ErrorActionPreference</code> | Policy xử lý non-terminating errors của PowerShell commands | Không áp đồng nhất cho mọi native exit ở mọi version |
| <code>-ErrorAction Stop</code> | Biến lỗi cmdlet phù hợp thành terminating | Không thay shell-wide permission |
| <code>throw</code> | Gây terminating error trong PowerShell | Launcher phải xử lý lỗi/status |
| <code>exit N</code> | Đặt process/script exit code theo context | Chỉ dùng khi muốn chấm dứt process/script hợp lệ |

### 11.1. Native exit 7 phải được capture ngay

~~~powershell
# Windows-only minh họa bằng cmd.exe có sẵn:
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 7) {
    throw "Expected native exit 7, got $nativeCode"
}
~~~

Trong PowerShell 7.3+, native argument passing có behavior mới; từ các bản PowerShell 7 hiện đại còn có các preference về native error handling. **Đừng dựa vào một cài đặt không được pin** để giả định native nonzero luôn là terminating exception trong mọi phiên bản.

### 11.2. Cmdlet non-terminating error cần test riêng

~~~powershell
try {
    Get-Item -LiteralPath './fixture-that-does-not-exist.txt' -ErrorAction Stop |
        Out-Null
    throw 'Expected Get-Item to fail'
}
catch {
    if ($_.Exception.Message -eq 'Expected Get-Item to fail') {
        throw
    }
    Write-Output 'Observed missing file'
}
~~~

Mẫu dùng fixture path thiếu trong workspace lab và chỉ minh họa bắt lỗi. Trong test production, nên kiểm tra **error category/identifier** khi ổn định, tránh so exact English error text do locale/version khác.

### 11.3. Đừng để Write-Output che lỗi native

~~~powershell
# Cấu trúc test wrapper cần tránh:
# & some-native-tool.exe --check
# Write-Output 'Completed'
~~~

Nếu script chỉ in <code>Completed</code> sau native failure nhưng không truyền mã lỗi ra launcher, CI có thể báo success sai. Capture <code>$LASTEXITCODE</code> sau native call, so theo contract, rồi <code>exit N</code> hoặc throw có chủ đích ở entrypoint thích hợp.

### 11.4. PowerShell scripts và child pwsh processes

<code>pwsh -File</code> và <code>pwsh -Command</code> có những rules CLI và exit propagation; đừng suy một Boolean <code>$?</code> ở caller đủ để biết toàn bộ behavior của child. Trong kiểm thử end-to-end, chạy **đúng lệnh launcher** và thu numeric <code>$LASTEXITCODE</code> sau khi child kết thúc, sau đó xác minh stdout/stderr/artifacts.

## 12. CMD/batch: ERRORLEVEL và expansion timing

Trong CMD, <code>ERRORLEVEL</code> là process/command status theo command interpreter; cách dùng <code>%ERRORLEVEL%</code>, <code>IF ERRORLEVEL N</code> và delayed expansion có thể gây nhầm khi đặt trong parenthesized blocks.

### 12.1. Test một child trả code 7

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Child status=%RC%
endlocal & exit /b %RC%
~~~

Đây là ví dụ cho **một file .cmd được chạy riêng**. Lệnh được capture ngay, không chạy command khác có thể đổi status ở giữa. Trong parenthesized blocks, percent expansion có thể được thực hiện trước các lệnh bên trong; nếu dùng delayed expansion thì <code>!</code> trong data cần được xem xét.

### 12.2. IF ERRORLEVEL là so ngưỡng

~~~bat
rem IF ERRORLEVEL 7 means ERRORLEVEL >= 7 in CMD conventions.
rem It does not mean "equal to 7".
~~~

Nếu test cần đúng numeric 7, hãy capture và so theo đúng syntax/context hoặc dùng calling harness bên ngoài. Đừng thay exact-code assertion bằng threshold assertion rồi tuyên bố giống nhau.

### 12.3. Không dùng cùng một mẫu quote cho Bash, CMD và PowerShell

PowerShell command invocation, CMD parser và Bash word splitting là các cơ chế khác nhau. MRE của một lỗi argv cần giữ đúng caller shell, native executable, argument array/text và platform. Chuyển lệnh qua shell khác có thể làm mất chính lỗi cần test.

## 13. Đồng thời kiểm tra stdout, stderr và status trong Bash

Một harness nhỏ có thể thu cả ba kênh mà không gộp chúng:

~~~bash
# Chỉ trong lab directory riêng, hai file chưa tồn tại.
(
    printf 'DATA\n'
    printf 'DIAG\n' >&2
    exit 7
) > out.txt 2> err.txt

rc=$?

printf 'rc=%s\n' "$rc"
printf 'stdout bytes=%s\n' "$(wc -c < out.txt)"
printf 'stderr bytes=%s\n' "$(wc -c < err.txt)"
~~~

**Kỳ vọng:** status 7, stdout có một dòng <code>DATA</code>, stderr có một dòng <code>DIAG</code>. Nếu user expectation là stdout <code>DATA\n</code> và stderr rỗng, run phải fail vì **hai lý do**: status và stderr. Test nào chỉ kiểm tra một trong hai là chưa đầy đủ.

### 13.1. Lệnh cleanup không được làm test thành pass

~~~bash
# Hình dung lỗi:
# failing-command > out.txt
# rm -f tmp-file
# echo "Done"
# exit $?
~~~

Sau <code>echo</code>, <code>$?</code> thường là 0, không còn status của <code>failing-command</code>. Capture status và kiểm tra trước mọi lệnh khác; cleanup nên nằm trong flow có ghi nhận lỗi riêng.

### 13.2. Tránh đổi contract chỉ để đo

Nếu test chuyển stdout từ terminal sang file, một số programs sẽ tắt progress/color, đổi buffering hoặc thậm chí không chạy interactive prompts. Đó là một biến môi trường. Hãy ghi việc test dùng PTY hay pipe và tạo test riêng cho UI nếu cần; **không coi behavior có PTY và không PTY mặc nhiên phải byte-identical**.

## 14. Mã thoát tổng hợp: hợp đồng có thể có nhiều loại expected failure

Một tool có thể định nghĩa:

| Loại đầu vào/kết quả | Exit code minh họa | Oracle bổ sung |
| --- | --- | --- |
| Hợp lệ, xử lý xong | 0 | JSON schema và artifact đúng |
| Tham số sai | 2 | Không có artifact, stderr chứa error category |
| File input không tồn tại | 3 | Không sửa các files khác |
| Validation của business rule không đạt | 10 | File diagnostic có schema riêng nếu contract yêu cầu |
| Interrupted/timeout | Code/phương thức theo launcher | Không duplicate side effects, cleanup |
| Native dependency lỗi | Code mapped theo tool | Thông báo lỗi ổn định, transaction không commit |

Các codes trong bảng là **ví dụ hợp đồng giả định**, không là chuẩn số cho tất cả CLI. Trong code review, quan trọng là mỗi kết quả được ánh xạ rõ ràng, có test và không bị một wrapper/scheduler đổi nhầm.

### 14.1. Không chỉ kiểm thử trường hợp “đường hạnh phúc”

Nếu chỉ test input hợp lệ, script có thể không xử lý đúng file thiếu, JSON hỏng, permission denied hoặc native tool nonzero. Một suite có ích cần ít nhất:

- Một input hợp lệ.
- Input thiếu hoặc không đọc được.
- Dữ liệu rỗng/không hợp lệ.
- Output path bị từ chối hoặc tồn tại từ trước.
- Dependency command trả lỗi.
- Cleanup khi failure.
- Re-run khi artifact đã tồn tại.
- Interruption/timeout nếu nghiệp vụ yêu cầu.

### 14.2. Phân loại expected nonzero khác unexpected exception

Trong một lệnh tìm kiếm, “không có match” có thể là expected domain result; còn “không đọc được file” là system failure. Nếu cả hai đều trả nonzero, harness phải dựa tool contract và diagnostics ổn định để phân loại, không gộp tất cả thành “lỗi giống nhau”.

## 15. Tác động phụ: mô hình trạng thái trước và sau chạy

Một command thường được xem như một phép biến đổi:

\[
S_0 \xrightarrow{\text{command}} S_1
\]

<code>S_0</code> là trạng thái trước khi chạy; <code>S_1</code> là trạng thái sau chạy. Oracle về side effects kiểm tra **sự khác biệt được phép** giữa hai trạng thái, không chỉ xác nhận có một file đầu ra.

### 15.1. Những nhóm trạng thái cần xem

| Loại | Side effect mong muốn | Side effect không được xảy ra |
| --- | --- | --- |
| Filesystem | Tạo đúng <code>report.json</code> | Sửa input, xóa file khác |
| Directory | Tạo workspace riêng theo run | Tạo files ngoài root được cấp |
| Permissions | File secret có quyền giới hạn | Bật world-writable hoặc FullControl |
| Processes | Launch helper rồi chờ kết thúc | Để orphan process, listener lạ |
| Environment | Thay biến trong child theo nhu cầu | Làm thay PATH của caller lâu dài |
| Network | Gửi một request tới fake endpoint | Gọi production API, gửi secrets |
| Database | Tạo đúng một test record trong sandbox | Commit duplicate hoặc production record |
| Scheduler/service | Cập nhật một test job được cấp phép | Dừng/restart service thật |
| Logs | Viết diagnostic phù hợp | In token/password hoặc dữ liệu khách hàng |
| Cache | Tạo cache test có namespacing | Làm nhiễm shared cache của job khác |

### 15.2. Contract có thể yêu cầu cả tồn tại và vắng mặt

Nếu script tạo đúng một artifact, test không nên chỉ kiểm tra <code>-f report.json</code>. Cần kiểm tra:

1. Artifact chưa tồn tại trước run.
2. Sau run artifact nằm ở đúng path/loại.
3. Nội dung có schema/bytes đúng.
4. Input files và những thư mục ngoài allowlist không thay đổi.
5. Không còn temp files/processes ngoài policy.
6. Lần chạy lại không gây duplicate ngoài contract.

**Một file từ lần chạy trước** có thể làm test pass giả. Mỗi run nên dùng workspace mới hoặc reset state theo cơ chế kiểm soát.

## 16. Quan sát filesystem side effects bằng fixture và manifest

Trong một thư mục lab do người học sở hữu, có thể so danh sách files, sizes, hashes hoặc contents trước/sau. Những phép đo đó là **snapshot theo thời điểm**, không phải hệ thống chống race tuyệt đối.

### 16.1. Tạo directory riêng và không ghi vào nơi dùng chung

~~~bash
# Ví dụ Unix-like, chỉ chạy với công cụ được cài.
lab=$(mktemp -d) || exit 2

# Các file được tạo đều nằm trong lab.
printf 'alpha\n' > "$lab/input.txt"
printf 'expected\n' > "$lab/expected.txt"

# Ví dụ phải biết chính xác những file được tạo trước khi cleanup.
printf 'Lab created: %s\n' "$lab"
~~~

Khi thực hành, kiểm tra path <code>lab</code> đến từ <code>mktemp -d</code> thành công trước khi thực hiện mọi bước. Không thay <code>lab</code> bằng biến tự do lấy từ input chưa xác minh rồi gọi <code>rm -rf</code> trong cleanup.

### 16.2. Ghi nhận trạng thái input trước chạy

~~~bash
# Có thể dùng cmp hoặc checksum với fixture test:
cp -- "$lab/input.txt" "$lab/input.before"
~~~

Sau khi chạy command được test, một assertion:

~~~bash
if ! cmp -s -- "$lab/input.before" "$lab/input.txt"; then
    printf 'Input was unexpectedly modified\n' >&2
    exit 1
fi
~~~

So bản copy với file hiện tại cho biết input bytes có đổi hay không. Nhưng nếu file bị đổi rồi đổi lại về bytes ban đầu, so cuối cùng có thể không phát hiện. Nếu hợp đồng là **tuyệt đối không có attempt ghi**, cần filesystem policy/audit hoặc mock layer mạnh hơn.

### 16.3. Danh sách directory cũng cần tính hidden files và symlinks

Dùng <code>ls</code> thông thường có thể bỏ file bắt đầu bằng dấu chấm. Một tool có thể tạo <code>.cache</code>, lock file hoặc symlink. Khi có nhu cầu xác minh **không phát sinh file lạ**, dùng API enumeration trong workspace và định nghĩa rõ quy tắc xử lý hidden entries, symlinks và subdirectories.

Không quét toàn home directory để làm side-effect test khi chỉ một lab directory thuộc phạm vi bài học.

### 16.4. Mtime không phải bằng chứng duy nhất

File size và modification time có thể giống nhau dù bytes đã đổi. Timestamps có độ phân giải khác theo filesystem và có thể bị ảnh hưởng bởi tool/clock. Nếu contract nói file không được sửa, ưu tiên so content/metadata phù hợp; nếu contract nói không được ghi dù nội dung giống cũ, cần audit/permission-based observation.

## 17. Đối chiếu file bytes, encoding và newline sau khi sinh artifact

Một script tạo đúng text <code>Tiếng Việt</code> trong editor chưa chắc tạo đúng **bytes** cho consumer. Cần xác định:

- UTF-8 có hay không có BOM.
- UTF-16/legacy code pages.
- CRLF hay LF.
- Cuối file có newline không.
- Có NUL/control bytes không.
- Có ANSI escapes hay terminal output trong artifact không.

### 17.1. Quan sát bytes bằng công cụ đã có

~~~bash
# Chỉ với file lab không chứa secret.
od -An -tx1 "$lab/report.txt"
wc -c < "$lab/report.txt"
~~~

<code>od</code> hiển thị giá trị hex để thấy <code>0d 0a</code> (CRLF) hoặc <code>0a</code> (LF). Với PowerShell, có thể dùng <code>[IO.File]::ReadAllBytes</code> trên path lab; đừng đọc toàn bộ file nhạy cảm vào logs.

### 17.2. PowerShell encoding khác theo phiên bản

Windows PowerShell 5.1 và PowerShell 7.x có default encoding khác với các cmdlets như <code>Out-File</code> và <code>Export-Csv</code>. Trong kiểm thử file artifact, nên dùng writer/API với encoding được chỉ định và byte-level assertion:

~~~powershell
# Chỉ với path nằm trong thư mục tạm tự tạo, không ghi đè data.
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($artifactPath, 'demo', $utf8NoBom)
~~~

Nếu <code>artifactPath</code> chưa được khởi tạo, đoạn này chỉ là mẫu ý tưởng, không chạy. Lưu ý source <code>.ps1</code> chứa Unicode dưới Windows PowerShell 5.1 có thể cần UTF-8 BOM để interpreter đọc đúng literal; encoding **source** và encoding **artifact data** là hai vấn đề khác.

### 17.3. Artifact khác bytes có phải luôn fail?

Chỉ khi byte contract yêu cầu vậy. Nếu consumer đọc CSV bằng parser hỗ trợ cả LF/CRLF, test có thể so parsed records để tránh false failures. Nhưng nếu artifact được ký số hoặc hash, dù newline khác một byte cũng có thể là lỗi thực. **Chọn oracle theo consumer**, không normalize vô điều kiện.

## 18. Tác động phụ đối với environment và working directory

Environment variables thuộc process; child processes kế thừa một environment theo launcher. Script được source/dot-source trong shell hiện tại có thể thay state của caller, còn script chạy trong child process thường không thể trực tiếp sửa environment của parent theo cơ chế OS thông thường.

### 18.1. Bash: source thay parent shell state

~~~bash
# Minh họa trong subshell để không sửa terminal thực.
(
    OLD_VALUE=$PATH

    # Giả lập logic script được source thay PATH ở caller context.
    PATH=/usr/bin:/bin

    if [ "$PATH" = "$OLD_VALUE" ]; then
        printf 'PATH unchanged\n'
    else
        printf 'PATH changed inside test subshell\n'
    fi
)
~~~

Khi test một library được source, có thể cần assert **những biến được phép thay** và assert các shell options, traps, functions hoặc cwd quan trọng không thay. Nếu chỉ chạy library trong child shell, test có thể bỏ sót lỗi state leakage vốn xảy ra khi source trong caller.

### 18.2. PowerShell: dot-source khác gọi child process

~~~powershell
# Trong PowerShell script, dot-sourcing file khác có thể thay caller scope.
# . './trusted-library.ps1'
# & './trusted-library.ps1'
~~~

Hai cách gọi có scope khác. Chạy một <code>.ps1</code> trong subprocess <code>pwsh</code> cô lập phần process environment khỏi parent, nhưng không cô lập filesystem/network permissions. Khi test side effects tới **session state**, cần chọn đúng invocation model.

### 18.3. Có nên test bằng cách in toàn environment?

Không. Environment có thể chứa secrets, proxy credentials, token và internal paths. Oracle tốt hơn là **allowlist những variables cần quan sát**, kiểm tra một số keys cụ thể, loại/sanitize values khi viết log. Với giá trị nhạy cảm, dùng mock placeholder và chỉ kiểm tra presence/type.

## 19. Kiểm thử side effects đối với tiến trình, signals và tài nguyên mở

Một CLI có thể chạy xong nhưng vẫn để lại child process, lock file, open descriptor hoặc socket. Nếu test chỉ nhìn stdout và status của process cha, các rò rỉ này có thể không được phát hiện.

### 19.1. Những câu hỏi cần trả lời

- Child process nào được tạo ra và **ai sở hữu** nó?
- Parent có chờ đúng child completion không?
- Khi job timeout, có process con nào tiếp tục xử lý ngoài dự kiến?
- stdout/stderr pipe có bị một descendant giữ mở?
- Temp files, locks, sockets và file handles đã được đóng/dọn?
- Nếu gặp interrupt, có rollback hoặc trạng thái có thể recover?
- Có race giữa thao tác cleanup và một worker vẫn đang dùng artifact?

### 19.2. Quan sát process theo ownership, không theo tên chung

~~~bash
# Trong shell đang chạy, chỉ in metadata của chính process.
printf 'shell pid=%s parent=%s\n' "$$" "$PPID"
# Khi ps hỗ trợ, chỉ xem PID đã biết của job test:
# ps -o pid,ppid,stat,command -p "$$"
~~~

Không dùng <code>pkill tool-name</code> hoặc <code>killall</code> trong cleanup bài test: chúng có thể chạm tới process khác không thuộc test. Lưu PID/handle của các child **do chính harness tạo**, xác định process vẫn là đối tượng cần quản lý và dùng cancellation/timeout policy đúng.

### 19.3. Một parent exit 0 không bảo đảm background work đã xong

~~~bash
# MẪU CẦN PHÂN TÍCH, không dùng làm completion test:
# long_job &
# echo "started"
# exit 0
~~~

Status 0 có thể chỉ xác nhận **khởi động** một job, không xác nhận hoàn thành. Nếu nghiệp vụ cần background jobs, contract phải có job ID, status endpoint, completion event hoặc cách wait/collect status rõ. Với SSH jobs, mất kết nối không đồng nghĩa remote operation bị dừng.

### 19.4. Cleanup phải có behavior khi thất bại

Một test script dùng <code>trap EXIT</code> của Bash hoặc <code>try/finally</code> của PowerShell có thể dọn tài nguyên ở nhiều đường lỗi. Nhưng SIGKILL, machine crash hoặc forced termination không bảo đảm cleanup. Vì vậy sandbox workspace phải có **lifecycle policy và cleanup ngoài băng** khi cần, không phụ thuộc duy nhất vào trap.

## 20. Network và external side effects: test doubles, calls và credentials

Một job có thể gọi API, gửi email, tạo ticket, ghi database, publish package hoặc restart service. Những side effects này thường **không nên test trên production**.

### 20.1. Ba cấp độ quan sát

| Cấp độ | Cách triển khai | Kiểm tra |
| --- | --- | --- |
| Pure unit test | Inject fake function/client | Inputs, expected calls, no unexpected calls |
| Component/integration | Mock local service/sandbox DB | Request schema, count, state transitions |
| End-to-end staging | Endpoint được cấp với test credentials | Auth, transport, permissions, side effects thực |

Không có một lựa chọn luôn tốt hơn. Mock giúp test nhanh/deterministic nhưng có thể **không phát hiện lỗi TLS, DNS, host keys hoặc schema khác server thật**. Integration tests cần đủ gần target contract nhưng phải giữ credentials và side effects trong phạm vi thử nghiệm.

### 20.2. Call-count oracle

Giả sử nghiệp vụ yêu cầu gửi **đúng một** request tới fake notifier khi xử lý thành công:

~~~text
Given:
  data fixture has two valid rows

When:
  report job completes

Then:
  exit = 0
  stdout is valid JSON
  fake notifier receives exactly one request
  request body matches schema
  no requests go to external endpoints
  input files unchanged
~~~

Test phải kiểm tra **không gọi lần thứ hai** và không gửi secret vào request body. Đừng chỉ kiểm tra fake endpoint nhận ít nhất một request.

### 20.3. Lỗi timeout có thể để side effect không chắc chắn

Nếu client timeout sau khi gửi request, remote service **có thể đã xử lý** thành công dù client không nhận response. Retry mù quáng có thể tạo duplicate record/payment/deployment. Trong test, mô phỏng “request committed but response lost”, rồi kiểm tra idempotency key, reconciliation hoặc state query theo hợp đồng.

### 20.4. Không bật network “cho tiện” nếu test không cần

Một test cho parser JSON không cần DNS, API token hay quyền internet. Loại bỏ các dependencies này làm test an toàn và nhanh hơn. Nhưng test của SSH/TLS lại phải có trust anchor hợp lệ trong môi trường thử, không tắt certificate validation để làm test pass.

## 21. Idempotency: chạy lại và so trạng thái, không chỉ so output

Một operation **idempotent** nếu áp dụng lặp lại, với những điều kiện được định nghĩa, không tạo thêm tác động nghiệp vụ ngoài kết quả mong đợi. Đây là thuộc tính của state transition, không chỉ stdout.

### 21.1. Ví dụ hai lần chạy

~~~text
S0: no report exists
Run 1: report created, one metadata record registered
S1: report valid, one metadata record
Run 2: same input / same operation key
S2: report valid, still one metadata record
~~~

Nếu Run 2 in <code>Already processed</code> và trả 0, output khác Run 1 nhưng **state contract vẫn có thể đúng**. Ngược lại hai lần in <code>OK</code> nhưng tạo hai metadata records có thể là lỗi.

### 21.2. Assertions cần kiểm tra gì?

- Record count hoặc object set **không tăng vô ý**.
- Output artifact giữ nội dung/identity phù hợp contract.
- Không gửi thêm duplicate notification nếu policy cấm.
- Không thay unrelated files.
- Status của lần chạy thứ hai được định nghĩa.
- Nếu trạng thái đầu vào đã bị hỏng, job fail rõ hay sửa theo policy.

### 21.3. “At least once” và “exactly once” không tự do native retry đem lại

Các distributed workflows có thể chỉ cung cấp at-least-once delivery. Nếu cần logical exactly-once effect, phải dùng idempotency keys, transactions hoặc deduplication logic ở nơi nhận. Test nên mô phỏng retry/lost response theo design; không dùng sleep hay giả định transport delivery tự giải quyết.

## 22. Tách setup, action, observe, assert và teardown

Một test side-effect tốt có lifecycle rõ:

~~~mermaid
flowchart TD
    A["SETUP: new private workspace, fixture state S0"] --> B["ACT: run exact shell/tool"]
    B --> C["OBSERVE: status/stdout/stderr/S1"]
    C --> D["ASSERT: output, exit, allowed state diff"]
    D --> E["TEARDOWN: owned resources only"]
    E --> F{"Assertions/cleanup succeeded?"}
    F -->|Yes| G["PASS"]
    F -->|No| H["FAIL + sanitized evidence"]
~~~

### 22.1. Setup không được phụ thuộc artifact còn sót

Nếu lần chạy trước tạo <code>output.json</code>, một test chỉ dùng <code>test -f output.json</code> có thể pass dù current run không tạo gì. Tạo workspace **mới cho mỗi test** hoặc đảm bảo reset state theo quy trình xác nhận ownership, và validate timestamp/content nếu nghiệp vụ cần.

### 22.2. Observe trước khi teardown

Nếu bạn xóa temp directory trước khi đo những side effects, không còn bằng chứng để so. Ghi những giá trị cần thiết (số files, hash, file permissions, request records) vào memory hoặc một artifact diagnostic riêng thuộc test trước cleanup.

### 22.3. Teardown phải không che lỗi ban đầu

Giả sử test failure code 7, nhưng cleanup thành công code 0. Nếu launcher trả status của cleanup thay vì test, CI báo success sai. Ngược lại nếu business test pass nhưng cleanup không dọn được lock/temp file quan trọng, cần có cách báo lỗi cleanup theo policy.

### 22.4. Temporary resources cần có owner và phạm vi

Một harness có thể tạo thư mục qua <code>mktemp -d</code> trong khu vực được phép rồi xóa đúng những file nó tạo. Không dùng <code>rm -rf "$USER_INPUT"</code> hoặc <code>Remove-Item -Recurse</code> trên path chưa được xác minh. Trên Windows, dùng <code>New-Item</code> trong temp test root riêng, kiểm tra path và dùng <code>Remove-Item -LiteralPath</code> khi ownership đã được xác nhận.

## 23. Determinism, clock, locale, random values và parallel tests

Golden outputs thường “nhảy” vì dữ liệu không ổn định chứ không hẳn do business logic:

- Timestamps và timezone/DST.
- Random IDs/UUIDs.
- PIDs, hostnames, temp paths.
- Directory enumeration order.
- Locale/collation.
- Network timing và retry.
- Scheduling/concurrency.
- Tool version/OS/architecture.

### 23.1. Cố định đầu vào thay vì lọc bừa output

Nếu code nhận clock hoặc RNG qua dependency injection, test dùng **fixed clock/fixed seed**. Nếu không kiểm soát được, assert relation/type/range thay vì một timestamp tuyệt đối.

### 23.2. Locale và encoding là hai biến độc lập

Giữ <code>LC_ALL=C</code> cho một child command có thể giúp so sorting theo byte conventions, nhưng không sửa toàn máy và không cho rằng text UTF-8 luôn có cùng collation trên mọi platform. Trong PowerShell, <code>Get-Culture</code> và OS globalization engine cũng có thể làm format số/ngày khác.

### 23.3. Thứ tự không ổn định có thể là lỗi hoặc điều được phép

Nếu output là set of results, thứ tự không quan trọng thì normalize **theo tập hợp** trước so. Nếu output là priority queue hoặc sorted report, thứ tự là yêu cầu nghiệp vụ và **không được sort lại trong test** để che sai thứ tự.

### 23.4. Parallel execution làm shared state trở thành nguồn nhiễu

Hai tests có thể dùng chung file <code>/tmp/report.txt</code>, cùng port local, environment variable hoặc fake DB. Khi chạy suite song song chúng làm hỏng nhau. Giải pháp thường là test-scoped names/ports/databases, fixtures được cô lập, locks khi contract yêu cầu và cleanup ownership rõ.

## 24. Golden files và snapshot tests: sử dụng có kỷ luật

Một **golden file** là output đã được review và chấp nhận làm expected result. Test chạy chương trình với fixture cố định, so actual output với golden. Cách này phù hợp cho CLI xuất text/JSON/CSV tương đối ổn định.

### 24.1. Luồng golden test

~~~text
Fixture input --run pinned CLI--> actual.txt
Golden expected.txt ----compare----> PASS/FAIL
~~~

Khi output thay đổi, reviewer xem diff và xác định:

- Regression thật.
- Thay đổi contract đã được phê duyệt.
- Chỉ là nondeterministic formatting cần oracle khác.
- Test fixture hoặc baseline sai.

**Không tự động “update snapshot” sau mọi failure** để làm CI xanh. Điều đó có thể biến một bug mới thành expected result.

### 24.2. Golden phải được tin cậy

Golden do một phiên bản code chứa bug sinh ra có thể sai. Expected values nên được xác định từ **spec, schema, phép tính độc lập hoặc reference implementation đã được review**. Với output lớn, review những business invariants và các phần diff có nghĩa; không nhắm mắt chấp nhận cả file.

### 24.3. Byte-level hay semantic-level?

Nếu Git/editor normalize CRLF thành LF, một golden text có thể thay bytes. Test exact bytes sẽ fail, có thể đúng nếu consumer yêu cầu LF/BOM chính xác; có thể sai nếu contract chỉ đòi parsed records. Ghi rõ **mức so sánh** và cách tạo golden thay vì normalize tùy tiện.

### 24.4. Quản lý version golden

Nếu CLI thay schema từ v1 sang v2, cần xem golden của cả hai versions hoặc migration test. Không xóa golden v1 trước khi consumers cũ đã hết trong scope hỗ trợ. Reviewer nên thấy lý do thay đổi snapshots, không chỉ một commit có hàng nghìn dòng khác mà không giải thích.

## 25. Property-based và metamorphic tests cho shell scripts

Có những trường hợp không thể biết exact expected output vì dữ liệu đầu vào rất đa dạng, có timestamps hoặc generated IDs. Khi đó, test **các bất biến** và quan hệ giữa nhiều runs.

### 25.1. Những bất biến hữu ích

Ví dụ một CLI sắp xếp danh sách:

- Output có cùng **multiset** phần tử như input (không mất/duplicate).
- Thứ tự tăng theo comparator được định nghĩa.
- Cùng input + pinned environment tạo cùng kết quả nếu contract yêu cầu determinism.
- Không ghi ngoài output path được phép.
- Exit status rõ khi input không hợp lệ.

Chỉ test “có N dòng” là yếu, vì có thể mất một record và duplicate record khác nhưng vẫn giữ N.

### 25.2. Metamorphic relation

Nếu một script đếm số record hợp lệ và không phụ thuộc thứ tự, đảo thứ tự input phải **giữ total count**. Thêm đúng một record hợp lệ phải làm count tăng 1. Những quan hệ này giúp tìm lỗi kể cả khi không có golden cho mọi input.

### 25.3. Kết hợp nhiều lớp oracle

~~~text
For every fixture with N valid input rows:
  exit_code == 0
  parsed_json.rows == N
  stdout contains exactly one JSON document
  input bytes remain unchanged
  exactly one report artifact is created
  no forbidden external calls occur
  repeated invocation follows idempotency contract
~~~

Cách kết hợp này mạnh hơn chỉ so một snapshot và bền vững hơn khi output có phần formatting không được bảo đảm.

### 25.4. Side-effect tests cần reset state

Một script cập nhật database hoặc cache không phải pure function, nên hai lần chạy cùng input nhưng trên trạng thái khác nhau có thể cho output khác. Property tests phải chỉ rõ **initial state/preconditions**, cleanup và isolation; nếu không, chúng sẽ lẫn business state với nondeterminism.

## 26. Bash test harness tự chứa: kiểm stdout, stderr, status và filesystem

Ví dụ dưới đây tạo đúng một **temporary directory mới** bằng <code>mktemp -d</code>, ghi fixture và một chương trình shell mẫu, rồi kiểm tra **cả đường thành công lẫn đường lỗi**. Không có network, không cần root và không đụng vào file ngoài directory được tạo cho bài lab.

### 26.1. Hợp đồng của chương trình được test

Input:

- Argument 1: path tới file text có các dòng record.
- Argument 2: path output report.

Expected success:

- Stdout đúng <code>ok</code> và LF.
- Stderr rỗng.
- Exit code 0.
- File output đúng <code>records=N</code> và LF.
- File input không đổi.

Expected invalid input:

- Stdout rỗng.
- Stderr đúng <code>Invalid input</code> và LF.
- Exit code 2.
- Không có output report mới.

### 26.2. Harness và chương trình mẫu

~~~bash
(
    set -eu
    lab=$(mktemp -d) || exit 2

    cleanup() {
        # Dọn đúng các paths đã biết trong directory mới.
        rm -f -- "$lab/input.txt" "$lab/input.before" \
            "$lab/make-report.sh" "$lab/expected.out" \
            "$lab/expected.err" "$lab/expected.report" \
            "$lab/actual.out" "$lab/actual.err" \
            "$lab/report.txt" "$lab/negative.out" \
            "$lab/negative.err" "$lab/no-report.txt"
        rmdir -- "$lab" 2>/dev/null || :
    }
    trap cleanup EXIT

    printf 'alpha\nbeta\n' > "$lab/input.txt"
    cp -- "$lab/input.txt" "$lab/input.before"
    printf 'ok\n' > "$lab/expected.out"
    printf 'Invalid input\n' > "$lab/expected.err"
    printf 'records=2\n' > "$lab/expected.report"

    cat > "$lab/make-report.sh" <<'APP'
#!/bin/sh
set -eu
if [ "$#" -ne 2 ] || [ ! -f "$1" ]; then
    printf 'Invalid input\n' >&2
    exit 2
fi
count=$(awk 'END { print NR }' "$1")
printf 'records=%s\n' "$count" > "$2"
printf 'ok\n'
APP

    failed=0

    # PASS case: tách streams và bắt status lập tức.
    if /bin/sh "$lab/make-report.sh" \
         "$lab/input.txt" "$lab/report.txt" \
         > "$lab/actual.out" 2> "$lab/actual.err"; then
        code=0
    else
        code=$?
    fi

    if [ "$code" -ne 0 ]; then
        printf 'FAIL: success-case exit=%s\n' "$code" >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/expected.out" "$lab/actual.out"; then
        printf 'FAIL: stdout bytes\n' >&2
        failed=1
    fi

    if [ -s "$lab/actual.err" ]; then
        printf 'FAIL: stderr not empty\n' >&2
        failed=1
    fi

    if [ ! -f "$lab/report.txt" ] ||
       ! cmp -s -- "$lab/expected.report" "$lab/report.txt"; then
        printf 'FAIL: report content\n' >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/input.before" "$lab/input.txt"; then
        printf 'FAIL: input unexpectedly modified\n' >&2
        failed=1
    fi

    # Negative case: missing input path trong cùng lab.
    if /bin/sh "$lab/make-report.sh" \
         "$lab/missing.txt" "$lab/no-report.txt" \
         > "$lab/negative.out" 2> "$lab/negative.err"; then
        bad_code=0
    else
        bad_code=$?
    fi

    if [ "$bad_code" -ne 2 ]; then
        printf 'FAIL: negative exit=%s\n' "$bad_code" >&2
        failed=1
    fi

    if [ -s "$lab/negative.out" ]; then
        printf 'FAIL: negative stdout not empty\n' >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/expected.err" "$lab/negative.err"; then
        printf 'FAIL: negative stderr\n' >&2
        failed=1
    fi

    if [ -e "$lab/no-report.txt" ]; then
        printf 'FAIL: negative case created an artifact\n' >&2
        failed=1
    fi

    if [ "$failed" -ne 0 ]; then
        printf 'TEST FAIL\n' >&2
        exit 1
    fi

    printf 'TEST PASS\n'
)
~~~

### 26.3. Vì sao ví dụ mạnh hơn kiểm tra exit code?

Test phát hiện riêng:

1. Script trả status sai.
2. Stdout khác bytes kỳ vọng hoặc thiếu LF.
3. Một warning không mong muốn xuất hiện trên stderr.
4. File report không được tạo, stale hoặc chứa sai content.
5. Input file bị thay đổi.
6. Input thiếu không được phân loại là lỗi.
7. Negative test sinh artifact ngoài ý muốn.

Tất cả đều quan sát được **trong workspace lab riêng**, không gọi hệ thống khác.

### 26.4. Giới hạn và cải tiến thực tế

Đây là ví dụ đào tạo, không phải framework test được audit. Khi phát triển test suite thật cần:

- Kiểm tra <code>mktemp</code>, <code>awk</code>, <code>cmp</code> và shell options trên platform.
- Xác minh tool/fixture là những file do test tạo, không dùng symlink không tin.
- Giới hạn kích thước output và thời gian chạy.
- Assert cả unexpected files/subdirectories nếu contract yêu cầu.
- Kiểm tra permission/owner của artifact khi quan trọng.
- Báo cleanup failure riêng nếu việc để lại state là lỗi.
- Với CI song song, tạo directory riêng theo run.
- Với data ngoài ASCII, test encoding/BOM/line endings.
- Không dùng <code>rm -rf</code> với path có thể xuất phát từ external input.

**Quan trọng:** Trong ví dụ trên, cleanup chỉ xóa các filenames đã biết trong <code>lab</code>; nếu chương trình được test tự tạo file bất ngờ, <code>rmdir</code> sẽ thất bại và directory có thể được giữ lại. Harness production cần xử lý chuyện đó theo policy mà không xóa bừa file không thuộc test.

## 27. PowerShell test harness: tách exit code khỏi output và kiểm artifact

PowerShell hỗ trợ pipeline objects và ErrorRecords, nên test script PowerShell cần phân biệt **object output**, **numeric native child status**, **diagnostics** và **file side effects**.

Đoạn dưới tạo một <code>.ps1</code> ASCII trong temp directory riêng, gọi chính executable PowerShell đang chạy ở một **child process**, rồi so output và artifact. Không dùng quyền cao hoặc network.

### 27.1. Ví dụ PowerShell có cleanup theo quyền sở hữu

~~~powershell
$ErrorActionPreference = 'Stop'

$lab = Join-Path ([IO.Path]::GetTempPath()) (
    'shell-contract-' + [Guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null

$scriptPath = Join-Path $lab 'tool.ps1'
$outPath = Join-Path $lab 'stdout.txt'
$errPath = Join-Path $lab 'stderr.txt'
$artifact = Join-Path $lab 'artifact.txt'

try {
    # Toàn bộ source ASCII để dùng ở Windows PS5.1 và PS7.
    $lines = @(
        'param([string] $OutputPath)',
        '$utf8 = New-Object System.Text.UTF8Encoding($false)',
        '[IO.File]::WriteAllText($OutputPath, "ok", $utf8)',
        'Write-Output "SUCCESS"',
        'exit 0'
    )

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllLines($scriptPath, $lines, $utf8NoBom)

    $enginePath = (Get-Process -Id $PID).Path
    if ([string]::IsNullOrWhiteSpace($enginePath)) {
        throw 'Cannot resolve PowerShell executable'
    }

    & $enginePath -NoProfile -NonInteractive -File $scriptPath -OutputPath $artifact 1> $outPath 2> $errPath
    $rc = $LASTEXITCODE

    if ($rc -ne 0) {
        throw "Child returned status $rc"
    }

    # So semantic text, không giả định byte format của >.
    $stdoutText = Get-Content -LiteralPath $outPath -Raw
    if ($stdoutText.Trim() -cne 'SUCCESS') {
        throw 'Unexpected stdout'
    }

    $stderrText = if (Test-Path -LiteralPath $errPath) {
        Get-Content -LiteralPath $errPath -Raw
    }
    else {
        ''
    }

    if (-not [string]::IsNullOrWhiteSpace($stderrText)) {
        throw 'Unexpected stderr'
    }

    if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) {
        throw 'Missing output artifact'
    }

    $actual = [IO.File]::ReadAllText($artifact, $utf8NoBom)
    if ($actual -cne 'ok') {
        throw 'Wrong artifact contents'
    }

    Write-Output 'TEST PASS'
}
finally {
    foreach ($p in @($scriptPath, $outPath, $errPath, $artifact)) {
        if (Test-Path -LiteralPath $p -PathType Leaf) {
            Remove-Item -LiteralPath $p -Force -ErrorAction Stop
        }
    }
    Remove-Item -LiteralPath $lab -ErrorAction Stop
}
~~~

### 27.2. Vì sao cần child process?

- Test code được chạy trong **đúng executable/engine** thay vì nhầm Windows Terminal host với engine.
- <code>-NoProfile -NonInteractive</code> giúp giảm phụ thuộc startup profile và prompt.
- Caller thu **numeric status** của child; việc child in chữ <code>SUCCESS</code> không được dùng thay status.
- Streams redirect vào files riêng.
- Artifact được kiểm tra độc lập với process output.
- Temp directory có tên riêng giúp giảm stale outputs và collision.

### 27.3. Giới hạn cần kiểm soát

- <code>(Get-Process -Id $PID).Path</code> có thể không có giá trị phù hợp trong một host/process đặc biệt; trong CI có thể pin executable path do test configuration cấp.
- Redirection <code>1></code>/<code>2></code> của PowerShell có behavior encoding thay đổi theo edition/version. Test trên dùng <code>Get-Content</code> để so **semantic text**; test strict stdout bytes phải dùng API capture byte-safe phù hợp.
- <code>Trim()</code> chỉ hợp lệ vì contract minh họa **không đòi newline/spacing chính xác**; với protocol bytes, không trim.
- Cleanup không chạy dưới forced process termination; nếu file còn bị khóa, cleanup có thể thất bại và cần báo riêng.
- Đây là positive case. Negative cases cần test <code>exit 7</code>, stderr/error category, và xác nhận **không có artifact**.
- Nếu tool nạp modules, DLLs hoặc native executables, cần pin chúng cùng PATH/PSModulePath và verify permissions theo môi trường thật.

## 28. Ma trận kiểm thử theo shell, OS và launcher

Không có một environment “chuẩn duy nhất”. Chọn ma trận theo **môi trường mà script cam kết hỗ trợ**, không thử mọi tổ hợp tưởng tượng.

| Dimension | Một số giá trị | Điều phải so |
| --- | --- | --- |
| Shell | POSIX sh, Bash, Windows PowerShell 5.1, PS7, CMD | Parser, error handling, status |
| OS | Linux, Windows, macOS | Paths, permissions, tool availability |
| Launcher | Terminal, CI, cron, service, SSH | cwd, env, stdin/TTY, exit propagation |
| Input | Valid, empty, malformed, missing | stdout/stderr/status/state |
| Encoding | UTF-8 BOM/no BOM, CRLF/LF | Bytes, parser, artifact |
| Permissions | Read-only input, unwritable output | Forbidden paths không bị sửa |
| PATH | Tool present/missing/other version | Command resolution có chủ đích |
| TTY | stdin/out/err TTY hay pipe | Interactive vs noninteractive behavior |
| Process | Single, concurrent, interrupted | Cleanup và no duplicate effects |
| Network | Mock success/error/timeout | Call count, no secret leakage |
| Existing state | Artifact absent/present/stale | No false pass, overwrite/idempotency |
| Locale/time | Supported cultures/timezones | Formatting và ordering |

### 28.1. Thu hẹp ma trận theo phạm vi hỗ trợ và rủi ro

Nếu một script chỉ chạy Bash noninteractive trên Linux CI, không nhất thiết phải mô phỏng Windows PowerShell. Nhưng phải test đúng **Bash version/runner image, cwd/PATH, permission và I/O contract**.

Với CLI được quảng bá đa nền tảng, cần xác minh **native argv, encoding, path và error handling** trên từng shell/OS có trong supported matrix. Không suy rằng Bash đã pass thì PowerShell 7 hay CMD tương đương.

### 28.2. CI phải trả status của test suite

Một workflow chạy test thất bại rồi in <code>Upload complete</code> không được làm CI pass. Pipeline phải thu process exit code của test harness, không chỉ tìm dòng <code>PASS</code> trong log.

### 28.3. Upload artifact thành công không đồng nghĩa artifact hợp lệ

CI có thể upload một report rỗng/sai schema sau khi script failed. Cần validate **test status, artifact existence, parsed schema và quyền truy cập** trước khi publish, đồng thời giữ sanitized diagnostics có thể điều tra.

### 28.4. Parallel tests cần namespace tài nguyên riêng

Nếu nhiều tests cùng dùng <code>/tmp/output.txt</code>, một fake API port hoặc database table, chúng có thể xung đột. Dùng per-run workspace/namespace, isolated DB/service hoặc giới hạn concurrency theo hợp đồng. Không chạy destructive tests trên shared production resources.

## 29. Failure reporting: đủ bằng chứng nhưng không lộ secrets

Ví dụ một báo cáo có thể đọc và tái hiện:

~~~text
Test: report-cli-invalid-input
Runtime: Bash 5.x, pinned Linux runner
Fixture: missing input, unique output workspace
Expected exit: 2
Actual exit: 0
Expected stdout: empty
Actual stdout: "OK" + LF
Expected stderr: InvalidInput category
Actual stderr: empty
Expected side effects: no report.json, no external calls
Actual side effects: report.json created
Evidence: sanitized stream diff and artifact metadata
~~~

Đây là **dữ liệu minh họa**, không phải kết quả đo trên máy thật.

### 29.1. Phân loại failure

- **Assertion failed:** command đã chạy, output/state sai.
- **Setup failed:** không tạo được fixture/workspace.
- **Tool unavailable:** thiếu interpreter/executable; không tự gọi là business failure.
- **Timeout:** command chưa trả final status; remote effect có thể tiếp tục.
- **Cleanup failed:** business assertions pass nhưng còn tài nguyên.
- **Test harness bug:** expected fixture/oracle/parser sai.
- **Infrastructure failure:** runner, disk, network giả lập hoặc permission của test environment hỏng.

### 29.2. Evidence trước khi cleanup

Nên ghi status, sanitized stdout/stderr, artifact type/size/hash/schema, số lần gọi mock và những differences quan trọng. Với dữ liệu khách hàng, chỉ lưu evidence được policy cho phép; không dump tokens, private keys, full environment hoặc core dumps chưa được kiểm soát quyền.

### 29.3. Khi stdout là binary

Không giải mã toàn bộ ZIP/image/binary bytes thành text trong public CI log. Ghi length/hash, một đoạn hex giới hạn khi cần và giữ artifact ở vị trí có phân quyền. Mismatch bytes cần được điều tra theo file format, không đo bằng ảnh chụp terminal.

### 29.4. Khi test flaky

Ghi số lần chạy, tỷ lệ failure, concurrency, seed, platform, versions và failure signature. Một test pass một lần không đủ phủ định race. Đừng tăng timeout vô hạn rồi coi lỗi hết; phải hiểu timing contract và các side effects đã xảy ra.

## 30. Bảng chẩn đoán: kết quả sai thuộc kênh nào?

| Hiện tượng | Nguyên nhân có thể | Phép đo đầu tiên |
| --- | --- | --- |
| Stdout đúng nhưng status nonzero | App đã ghi partial rồi fail | Capture code ngay và artifact |
| Status 0 nhưng report không có | Stale cwd, output path sai | Absolute path, file existence/schema |
| Stderr có warning nhưng status 0 | Tool dùng stderr cho progress/warnings | Đọc tool contract |
| CI pass dù native tool lỗi | LASTEXITCODE/$? bị che bởi command sau | Capture native status tại điểm gọi |
| Bash pipeline pass dù stage đầu lỗi | Không bật pipefail/không đọc PIPESTATUS | Test mỗi stage status |
| JSON invalid khi log bật | Diagnostics trộn stdout | Thu streams tách biệt |
| Exact text mismatch sau OS migration | CRLF/UTF-8 BOM/locale | Byte-level comparison và schema |
| Output order lúc khác | Parallel/sort nondeterminism | Kiểm tra order có là contract không |
| Snapshot thay đổi mỗi run | PID/time/random/temp paths | Fixed seed/clock hoặc property oracle |
| File đúng content nhưng sai quyền | Writer/umask/ACL khác | Kiểm tra permission metadata |
| Artifact có sẵn trước run | Không isolate workspace | Dùng fresh workspace |
| Negative test “pass” vì có report | Report từ lần chạy cũ | Xác minh ban đầu artifact absent |
| Input bị sửa âm thầm | Script dùng inplace tool | So trước/sau bytes và metadata |
| Race chỉ xuất hiện ở CI | Tests dùng shared temp namespace | Per-run directories, bounded concurrency |
| Cleanup làm test status 0 | Shell lấy status lệnh cuối | Capture code trước cleanup |
| Background process còn sống | Parent chỉ đợi launcher | Check job ID/PID/handles trong scope |
| Network retries tạo duplicate | Remote commit nhưng response mất | Fake endpoint + idempotency test |
| Test treo khi stdin pipe | Writer chưa đóng hoặc tool prompt | Phân biệt EOF/TTY/deadline |
| Permission denied chỉ ở scheduler | Service account khác | Đọc account/ACL/cwd đúng job |
| Tool version khác output | PATH/module resolution | Pin version và executable |
| CMD bắt errorlevel sai trong block | Percent expansion sớm | Kiểm tra block/delayed expansion |
| PowerShell object output khác text | Formatting/serialization | Test object fields/schema |
| Test đổi output bằng Normalize-All | Oracle quá dễ dãi | Chỉ normalize differences được phép |
| Test cleanup xóa nhầm dữ liệu | Path lấy từ external input | Workspace owner + explicit paths |

### 30.1. Thứ tự chẩn đoán gợi ý

1. **Lệnh nào thực thi?** Shell, process path, version và cwd.
2. **Input nào?** Args, stdin, files, encoding, environment.
3. **Status nào?** Numeric exit/terminating error và wrapper behavior.
4. **Streams nào?** Stdout/stderr có bị gộp, buffer hoặc decode không?
5. **Artifact nào?** File tồn tại từ run này, content/schema/permission?
6. **State nào đổi?** Input files, temp files, network calls, children?
7. **Test oracle có đúng không?** Dữ liệu expected có độc lập và đáng tin không?
8. **Cleanup và retry?** Có che lỗi hoặc tạo duplicate không?
9. **Reproduce?** Fresh workspace và cùng runner contract có lặp lại không?
10. **Regression?** Fix có test tự động phòng tái diễn không?

## 31. Tình huống A — pipeline in báo cáo đúng nhưng đã mất lỗi upstream

### 31.1. Hiện tượng

Một job Bash có pipeline:

~~~bash
# Minh họa trong lab: stage đầu xuất một phần dữ liệu rồi lỗi.
(
    printf 'partial\n'
    exit 8
) | cat
~~~

Nếu Bash không bật <code>pipefail</code>, stage cuối <code>cat</code> có thể thành công và pipeline trả 0. Một test chỉ thấy stdout <code>partial</code> hoặc pipeline status 0 sẽ báo pass sai.

### 31.2. Oracle nào bị thiếu?

- **Stdout:** có một dòng, nhưng contract có thể đòi báo cáo hoàn chỉnh.
- **Exit code:** stage đầu trả 8, nhưng pipeline aggregate code có thể bị che.
- **Side effect:** nếu pipeline đổ vào file report, file partial vẫn được tạo.

### 31.3. Tạo MRE của lỗi

~~~bash
(
    set +e
    set +o pipefail

    ( printf 'partial\n'; exit 8 ) | cat
    codes=( "${PIPESTATUS[@]}" )

    printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

**Kỳ vọng:** producer 8, consumer 0. Dùng <code>PIPESTATUS</code> chụp ngay giúp tách hai chặng.

### 31.4. Hướng sửa và test regression

Nếu nghiệp vụ coi bất kỳ upstream failure nào cũng làm report fail, dùng cơ chế status propagation phù hợp (<code>pipefail</code> trên Bash hoặc xử lý từng process riêng) và **chỉ publish artifact sau validation**.

Trong test, yêu cầu pipeline failure **không** làm xuất hiện report ở final publish location. Dùng staging temp file và chỉ promote khi upstream status, schema và content đều pass; đây là thiết kế side-effect atomicity, không chỉ lệnh kiểm tra thêm một dòng.

### 31.5. Điều không nên làm

Không thêm <code>|| true</code> cho pipeline chỉ để CI xanh. Không gộp stderr vào stdout JSON để “giữ tất cả logs”. Không dùng exact snapshot của một partial report làm expected.

## 32. Tình huống B — PowerShell báo Completed dù native executable trả lỗi

### 32.1. Hiện tượng

Một PowerShell wrapper:

~~~powershell
# Mẫu cần cải thiện; giả sử validator trả nonzero:
# & validator.exe --check './fixture.json'
# Write-Output 'Completed'
~~~

Trong terminal xuất hiện error của tool, nhưng scheduler nhìn thấy <code>Completed</code> và coi job thành công.

### 32.2. Rút gọn đến numeric exit code

~~~powershell
# Windows-only, test an toàn với cmd.exe:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE

if ($rc -ne 7) {
    throw "Unexpected native status: $rc"
}
Write-Output 'Observed native failure 7'
~~~

**Kỳ vọng:** text diagnostic của test xuất hiện nhưng không biến mã lỗi 7 thành thành công nghiệp vụ. Wrapper thật phải quyết định <code>exit</code>/<code>throw</code> theo process contract, không chỉ in thông báo.

### 32.3. Đừng lẫn cmdlet error với native process exit

Nếu validator thực là cmdlet, <code>-ErrorAction Stop</code> và ErrorRecord cần được xử lý. Nếu là native program, capture <code>$LASTEXITCODE</code> ngay. Trên các bản PowerShell 7 hiện đại có preference về native error action, nhưng behavior có thể khác theo version/setting; pin runtime và test với đúng tool.

### 32.4. Test sau sửa

- Native code 0 → wrapper code 0 và output/schema hợp lệ.
- Native code 7 → wrapper nonzero đúng mapping, không sinh success artifact.
- Native code khác → policy rõ, không nuốt lỗi.
- Stderr không chứa token/path nhạy cảm.
- Task Scheduler/CI thấy chính process status, không chỉ dòng chữ.
- File output được tạo đúng một lần nếu success.

## 33. Tình huống C — artifact hợp lệ nhưng script sửa input ngoài ý muốn

### 33.1. Hiện tượng

Một script chuyển CSV thành JSON và tạo <code>report.json</code> đúng số records, nhưng sử dụng một bước in-place normalization trực tiếp lên <code>source.csv</code>. Khi người vận hành chạy lại, file input không còn nguyên bytes ban đầu.

### 33.2. Vì sao stdout/status test không bắt được?

Hai assertions:

~~~text
exit_code == 0
parsed_report.records == 2
~~~

có thể vẫn pass. Nhưng business contract nói input là read-only, nên **state transition vi phạm**.

### 33.3. Fixture và assertion đúng

~~~bash
# Chỉ với input file do lab tạo.
cp -- source.csv source.before

# Chạy command đã được review, ghi ra output path riêng.

if ! cmp -s -- source.before source.csv; then
    printf 'FAIL: source file mutated\n' >&2
fi
~~~

Ngoài bytes, kiểm tra permission/owner khi contract yêu cầu. Nếu input file được ghi rồi khôi phục bytes, test cuối có thể không phát hiện attempt; cần filesystem read-only mount/ACL trong sandbox hoặc audit nếu điều kiện là **không được ghi bất kỳ lúc nào**.

### 33.4. Thiết kế sửa

- Tách input directory read-only với output directory writable.
- Thao tác normalization trên copy trong job workspace.
- Chỉ ghi báo cáo/temporary files ở paths được phép.
- Publish output sau khi kiểm tra schema và status.
- Test cả input có BOM, CRLF và không có newline cuối để biết normalization có bị thay đổi vô tình.

### 33.5. Bài học

Tác động phụ không được phép có thể xảy ra ngay cả khi **kết quả cuối đúng**. Kiểm thử cần bảo vệ những dữ liệu đầu vào hoặc tài nguyên mà script không có nhiệm vụ thay.

## 34. Tình huống D — retry sau timeout tạo hai tác động dù caller thấy lỗi

### 34.1. Hiện tượng

Một job gửi request tạo một bản ghi trên remote service. Service đã commit bản ghi, nhưng response bị mất. Client timeout và retry. Lần hai cũng commit, nên có hai records dù local chỉ muốn một.

### 34.2. Cách tạo tình huống test không đụng production

Fake service có contract:

~~~text
Request 1:
  receive operation_id=A
  commit record A
  intentionally drop response

Client:
  observes timeout
  retries operation_id=A

Request 2:
  receive operation_id=A
  return committed result

Expected:
  one logical record for operation A
  no duplicate
~~~

Đây là **mô tả test double**, không cần gửi request thật. Với hệ thống không hỗ trợ idempotency, test có thể chỉ ra rằng retry hiện tại không an toàn; không có một cờ Bash/PowerShell nào tự bảo đảm exactly-once remote effects.

### 34.3. Những chiều phải so

| Chiều | Kỳ vọng |
| --- | --- |
| Stdout | Một kết quả cuối theo schema, không log credentials |
| Stderr | Thông tin timeout/retry nếu contract cho phép |
| Process exit | 0 nếu operation đã được xác minh thành công; nonzero/unknown khi chưa chắc |
| Remote state | Chỉ một logical record |
| Request count | Có thể 2 transport requests nhưng không 2 business commits |
| Cleanup | Không còn job/lock chờ vô hạn |
| Audit | Có operation ID để reconciliation |

### 34.4. Khi nào test không thể kết luận thành công?

Nếu client mất kết nối và không thể query trạng thái remote, việc script trả 0 chỉ vì “retry đã gửi” là sai khi success contract yêu cầu commit xác nhận. Có thể cần trạng thái <code>unknown</code> và quy trình reconciliation. Test phải chấp nhận **sự bất định của distributed systems** thay vì giả định mọi timeout đều nghĩa chưa thực hiện side effect.

### 34.5. Bài học

Một hệ có thể có stdout đẹp và exit 0 mà vẫn tạo duplicate side effects; hoặc trả timeout nonzero khi remote đã commit. Vì vậy với tác vụ có state ở ngoài process, **side-effect assertions và idempotency tests** là phần thiết yếu của hợp đồng.

## 35. Hai mươi hai thí nghiệm thực hành có đáp án định hướng

Mỗi thí nghiệm chỉ dùng dữ liệu giả. Với lệnh ghi file, tạo **thư mục lab riêng** và bảo đảm filename chưa tồn tại; không sử dụng thư mục production, network, root hoặc Administrator. Nếu môi trường không có một shell/tool, ghi nhận giới hạn thay vì cài đặt bằng quyền cao.

### 35.1. Thí nghiệm A — một command, ba kênh quan sát

~~~bash
(
    printf 'DATA\n'
    printf 'WARNING\n' >&2
    exit 7
) > ./lab-a.out 2> ./lab-a.err
rc=$?
printf 'code=%s\n' "$rc"
~~~

**Hỏi:** stdout và stderr có thể đều có nội dung nhưng exit code khác 0 không? **Đáp án:** có. Mẫu trả 7, stdout chứa <code>DATA</code>, stderr chứa <code>WARNING</code>. Cần so riêng cả ba.

### 35.2. Thí nghiệm B — text hiển thị giống nhưng bytes khác

~~~bash
printf 'OK'   > ./lab-b1.out
printf 'OK\n' > ./lab-b2.out
cmp -s -- ./lab-b1.out ./lab-b2.out
rc=$?
printf 'byte comparison code=%s\n' "$rc"
~~~

**Kỳ vọng:** files khác nhau vì newline cuối, dù terminal có thể làm người xem tưởng giống. Kết quả <code>cmp</code> khác 0 không phải exit code của script nghiệp vụ; nó là **oracle result**.

### 35.3. Thí nghiệm C — command substitution bỏ newline

~~~bash
a=$(printf 'hello')
b=$(printf 'hello\n')
if [ "$a" = "$b" ]; then
    echo 'same shell string'
fi
~~~

**Đáp án:** equal trong shell strings vì command substitution bỏ trailing newlines; dùng file/byte oracle khi hợp đồng cần EOL chính xác.

### 35.4. Thí nghiệm D — CRLF và LF

~~~bash
printf 'a\r\n' > ./lab-d-crlf.txt
printf 'a\n'   > ./lab-d-lf.txt
od -An -tx1 ./lab-d-crlf.txt
od -An -tx1 ./lab-d-lf.txt
~~~

**Kỳ vọng:** CRLF kết thúc <code>0d 0a</code>, LF kết thúc <code>0a</code>. Nếu test parser, giữ nguyên bytes fixture gây lỗi.

### 35.5. Thí nghiệm E — capture status trước logging

~~~bash
/bin/sh -c 'exit 9'
rc=$?
printf 'log line\n'
printf 'captured child code=%s\n' "$rc"
~~~

**Đáp án:** mã đã capture là 9. Nếu lấy <code>$?</code> sau <code>printf</code>, test có thể lấy 0 thay vì 9.

### 35.6. Thí nghiệm F — expected nonzero trong shell có errexit

~~~bash
(
    set -e
    if /bin/sh -c 'exit 4'; then
        echo 'unexpected pass'
        exit 1
    else
        code=$?
        [ "$code" -eq 4 ]
    fi
)
~~~

**Kỳ vọng:** test pass nếu code đúng 4. <code>if</code> giúp harness có cơ hội kiểm tra expected failure mà không thoát ngay do <code>set -e</code>.

### 35.7. Thí nghiệm G — stage đầu lỗi nhưng pipeline có thể trả 0

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'default=%s\n' "$?"

    set -o pipefail
    false | cat
    printf 'pipefail=%s\n' "$?"
)
~~~

**Đáp án:** với Bash, default thường 0, pipefail nonzero. Không đem <code>set -o pipefail</code> vào POSIX sh mà không biết shell hỗ trợ.

### 35.8. Thí nghiệm H — PIPESTATUS phải được lưu ngay

~~~bash
false | cat
codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Kỳ vọng:** producer nonzero, consumer 0. Nếu in log trước khi lưu <code>PIPESTATUS</code>, test có thể mất kết quả từng chặng.

### 35.9. Thí nghiệm I — stderr rỗng nhưng process thất bại

~~~bash
/bin/sh -c 'exit 5' > ./lab-i.out 2> ./lab-i.err
rc=$?
printf 'code=%s\n' "$rc"
~~~

**Đáp án:** status 5, nhưng stderr file có thể rỗng. Kiểm tra chỉ sự hiện diện text error là không đủ.

### 35.10. Thí nghiệm J — stdout có dữ liệu dù process thất bại

~~~bash
/bin/sh -c 'printf "partial\n"; exit 8' > ./lab-j.out
rc=$?
printf 'status=%s\n' "$rc"
~~~

**Kỳ vọng:** có file output chứa một dòng, nhưng code 8. Nếu report là partial, không được publish chỉ vì artifact tồn tại.

### 35.11. Thí nghiệm K — artifact cũ làm test pass giả

**Tình huống:** <code>report.json</code> đã có từ lần chạy trước, current command lỗi và không ghi gì; test chỉ kiểm tra <code>test -f report.json</code>.

**Đáp án:** test có thể pass giả. Tạo fresh workspace mỗi case hoặc xác định rõ S0 không có output, rồi so content/schema sau run.

### 35.12. Thí nghiệm L — input phải không đổi

~~~bash
# Với file fixture vừa tạo trong lab:
cp -- ./lab-input.txt ./lab-input.before
# Chạy script under test bằng read-only input.
cmp -s -- ./lab-input.before ./lab-input.txt
~~~

**Đáp án:** nếu bytes khác, script đã làm sai read-only input contract. Nhưng equality ở cuối không chứng minh file chưa từng bị ghi rồi restore; khi cần no-write tuyệt đối, dùng isolation/audit.

### 35.13. Thí nghiệm M — xuất JSON rồi kiểm fields

~~~powershell
$data = [pscustomobject]@{ Status = 'ok'; Rows = 2 }
$json = $data | ConvertTo-Json -Compress
$parsed = ConvertFrom-Json -InputObject $json

if ($parsed.Status -cne 'ok') { throw 'Wrong status' }
if ($parsed.Rows -ne 2) { throw 'Wrong count' }
~~~

**Kỳ vọng:** pass. Đây là semantic check, không chứng minh đúng UTF-8/BOM nếu file data chưa được ghi.

### 35.14. Thí nghiệm N — CSV type sau parser

~~~powershell
$rows = @('Name,Count','a,2') | ConvertFrom-Csv
$rows[0].Count.GetType().Name
~~~

**Đáp án:** CSV values được đọc như strings trong ví dụ. Một test chỉ so hiển thị <code>2</code> có thể bỏ sót khác biệt type nếu consumer yêu cầu integer.

### 35.15. Thí nghiệm O — PowerShell numeric native status

~~~powershell
# Windows-only:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
if ($rc -ne 7) { throw 'Unexpected code' }
~~~

**Kỳ vọng:** code 7. Cần phân biệt <code>$LASTEXITCODE</code> với <code>$?</code> và PowerShell ErrorRecords.

### 35.16. Thí nghiệm P — CMD ERRORLEVEL không phải toán tử equals

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 9
if errorlevel 7 echo Code is at least 7
endlocal
~~~

**Đáp án:** điều kiện true vì 9 ≥ 7; không có nghĩa code chính xác 7. Muốn assert exact code, capture và so đúng syntax/expansion context.

### 35.17. Thí nghiệm Q — thử không cho script sửa environment của caller

Một Bash function trong subshell thay PATH, sau đó bên ngoài in PATH trước/sau.

**Đáp án định hướng:** child/subshell không làm thay PATH của parent theo process inheritance thông thường. Nhưng nếu source script **trực tiếp trong caller**, test phải kiểm trạng thái caller, không thay bằng child invocation rồi kết luận an toàn.

### 35.18. Thí nghiệm R — test negative case với file input thiếu

**Nhiệm vụ:** chạy chương trình minh họa ở mục 26 với <code>missing.txt</code> và output path mới. Assert exit 2, stdout rỗng, stderr <code>Invalid input</code>, không có report mới.

**Đáp án:** một negative test đúng phải so cả **trạng thái không xảy ra**. Chỉ thấy code 2 nhưng report đã được ghi vẫn là failure.

### 35.19. Thí nghiệm S — đánh giá một snapshot mới

Một diff golden thay 500 timestamps và một dòng <code>count</code> từ 2 thành 3. Team đề xuất update toàn snapshot.

**Đáp án:** không update mù quáng. Cố định clock/normalize timestamp nếu contract cho phép, nhưng kiểm tra <code>count</code> bằng oracle nghiệp vụ vì có thể là regression thật.

### 35.20. Thí nghiệm T — mô phỏng retry idempotency

Một fake service nhận hai requests có cùng operation ID vì response lần đầu bị mất.

**Đáp án:** transport request count có thể là 2 nhưng logical commit count phải là 1 nếu idempotency được yêu cầu. Assert remote state và error-handling contract, không chỉ stdout của client.

### 35.21. Thí nghiệm U — hai tests song song ghi chung temporary path

**Tình huống:** test 1 và 2 đều tạo <code>/tmp/output.txt</code>; mỗi test chạy riêng đúng, suite song song thỉnh thoảng lỗi.

**Đáp án:** dùng fresh per-run directories/IDs và có cleanup ownership. Nếu việc dùng shared state là business requirement, test concurrency với locks/atomic operations thay vì ngẫu nhiên thêm <code>sleep</code>.

### 35.22. Thí nghiệm V — thiết kế test plan ba chiều

**Nhiệm vụ:** CLI <code>report-tool --input fixture.csv --output report.json</code> phải xử lý hai records, không sửa input và không gọi network.

**Đáp án định hướng:**

- Stdout: đúng một JSON message/schema hoặc rỗng, theo contract đã chọn.
- Stderr: rỗng trên success, error category rõ trên failure.
- Exit: 0 success, code lỗi tường minh cho missing/invalid input.
- Artifact: output có 2 records và bytes/encoding đúng.
- Forbidden side effects: input bytes giữ nguyên, không có extra files/calls.
- Repeat: artifact có idempotency/overwrite policy.
- Runtime: shell/tool version, cwd, PATH và fixture được pin.

Nếu một trong các assertions quan trọng fail, test **không được pass chỉ vì stdout có chữ OK**.
## 36. Hai mươi câu hỏi tự kiểm tra có đáp án

### Câu 1. Vì sao một command trả 0 chưa đủ chứng minh test pass?

**Đáp án:** exit 0 chỉ là status theo contract của command/process. Script có thể trả 0 nhưng in sai JSON, dùng artifact stale, ghi nhầm path, sửa input hoặc để child process chạy nền. Test phải so những outputs và side effects được nghiệp vụ yêu cầu, không chỉ numeric code.

### Câu 2. Stdout và stderr có phải hai biến string không?

**Đáp án:** ở cấp process chúng là **streams** thường mang bytes. Shell, terminal và PowerShell có thể decode/encode thành text theo behavior riêng. Khi contract yêu cầu exact bytes, đừng dùng command substitution hoặc rendering trên terminal làm oracle; capture byte-safe rồi so.

### Câu 3. Stderr có message có luôn nghĩa failure không?

**Đáp án:** không. Nhiều native tools dùng stderr cho progress/warnings nhưng trả 0. Một số tools fail im lặng mà không ghi stderr. Cần tool contract, numeric status và dữ liệu/artifact cuối; stderr policy là **một assertion riêng**.

### Câu 4. Vì sao command substitution không phù hợp để so newline cuối?

**Đáp án:** Bash command substitution loại trailing newline characters. Hai byte streams <code>hello</code> và <code>hello</code> + LF có thể trở thành một string giống nhau. Để so byte equality, redirect ra files trong workspace riêng và dùng <code>cmp</code> hoặc API byte arrays.

### Câu 5. Khi nào nên so exact bytes thay vì parsed JSON?

**Đáp án:** khi encoding/BOM/EOL, signature/hash, binary protocol hoặc exact output là hợp đồng. Nếu consumer chỉ quan tâm JSON object values và key order không có nghĩa, parsed schema comparison giảm false failure. Không áp một cách cho mọi tình huống.

### Câu 6. Vì sao không nên sort tất cả outputs trước khi test?

**Đáp án:** có những outputs mà thứ tự mang nghĩa: ranked list, priority, time series hoặc mảng JSON. Sort trước so có thể che bug ordering. Chỉ normalize thứ tự khi contract xác nhận output là unordered set/multiset.

### Câu 7. Diff nonzero có luôn nghĩa files khác nhau?

**Đáp án:** không. GNU diff thường dùng 0 khi giống, 1 khi khác, >1 khi có lỗi trong quá trình so. Nếu expected file bị thiếu, oracle không thể làm việc và test harness cần báo lỗi setup/infrastructure, không đánh đồng với business mismatch.

### Câu 8. Một Bash pipeline trả 0 có chứng minh mọi stage đều thành công?

**Đáp án:** không. Mặc định thường là status stage cuối. Với <code>pipefail</code>, pipeline có thể phản ánh upstream failure; với Bash <code>PIPESTATUS</code> đọc từng stage. Khi dùng POSIX sh, cần nhớ nó không bắt buộc hỗ trợ <code>pipefail</code>.

### Câu 9. Vì sao cần capture PIPESTATUS ngay?

**Đáp án:** Bash cập nhật thông tin stage status sau các commands/pipelines tiếp theo. Nếu chạy <code>echo</code> để log trước khi capture, thông tin các stages của pipeline cần kiểm tra có thể bị thay. Lưu array ngay rồi mới in.

### Câu 10. $LASTEXITCODE và $? trong PowerShell có tương đương?

**Đáp án:** không. <code>$LASTEXITCODE</code> thường là numeric exit code của native executable gần nhất liên quan; <code>$?</code> là Boolean success theo statement/pipeline PowerShell. Cmdlet ErrorRecords và <code>-ErrorAction</code> lại là lớp khác. Trong wrapper native tool, phải capture numeric code trước khi command khác chạy.

### Câu 11. Vì sao Write-Output Completed có thể làm CI pass sai?

**Đáp án:** nếu wrapper không chuyển nonzero exit của native tool thành process failure, launcher có thể thấy completion bình thường dù validator đã thất bại. Một dòng log chỉ là text. Test phải assert **process exit code của wrapper** và artifact/status, không tìm substring <code>Completed</code> làm bằng chứng.

### Câu 12. IF ERRORLEVEL 7 trên CMD có nghĩa code đúng 7?

**Đáp án:** không; trong CMD, <code>IF ERRORLEVEL 7</code> kiểm tra ngưỡng (thường ≥ 7). Khi cần exact 7, capture status và so theo đúng CMD parser và expansion context. Trong block có dấu ngoặc, percent expansion có thể xảy ra sớm.

### Câu 13. Nếu artifact tồn tại sau run, đã chứng minh script tạo nó chưa?

**Đáp án:** chưa. Artifact có thể thuộc run trước. Nên dùng fresh workspace, xác nhận trạng thái S0, rồi kiểm content/bytes/schema sau current run. Khi cần, thêm metadata, version marker hoặc output ID ràng buộc run.

### Câu 14. Vì sao test chỉ so output file mà không so input có thể bỏ sót lỗi?

**Đáp án:** script có thể tạo output đúng nhưng thay/ghi đè file input ngoài ý muốn. Side-effect contract có thể yêu cầu input byte-identical. Test nên so baseline input và kiểm metadata/ACL theo yêu cầu; nếu cần bảo đảm không có attempt ghi, dùng permission isolation hoặc audit mạnh hơn.

### Câu 15. Golden file do code vừa sửa sinh ra có phải luôn là expected chuẩn?

**Đáp án:** không. Nếu code chứa bug, snapshot có thể ghi nhận bug làm chuẩn. Reviewer cần đối chiếu spec và input fixtures, chỉ update golden khi khác biệt được phê duyệt. Không dùng auto-update snapshots để che regression.

### Câu 16. Vì sao cùng input lặp lại có thể cho output khác mà không phải bug?

**Đáp án:** timestamps, random IDs, PIDs, locale, directory order, process scheduling hoặc remote state có thể thay. Tùy contract, có thể cố định clock/seed hoặc assert properties thay vì exact snapshot. Nhưng nếu thứ tự/time là yêu cầu, khác biệt có thể chính là bug.

### Câu 17. Test idempotency nên so điều gì?

**Đáp án:** so **state transitions qua nhiều runs**: record count, artifact identity/content, notification count, duplicate side effects và status của lần chạy lại. Hai stdout giống nhau không chứng minh idempotency nếu database đã có hai records.

### Câu 18. Timeout có luôn nghĩa remote request chưa thực thi không?

**Đáp án:** không. Server có thể đã commit nhưng response mất. Retry mù quáng có thể duplicate effects. Test nên mô phỏng commit-then-response-loss, dùng operation ID/idempotency key và kiểm remote state; nếu trạng thái không chắc chắn, contract phải thể hiện uncertainty/reconciliation.

### Câu 19. Test harness cần cleanup như thế nào?

**Đáp án:** dọn đúng resources do nó tạo, trong workspace đã được xác minh, bằng <code>trap</code>/<code>finally</code> và có chính sách khi forced termination. Capture business status trước cleanup; cleanup failure có thể cần làm suite fail. Không dùng recursive delete trên untrusted path hoặc kill process bằng tên chung.

### Câu 20. Làm sao biết đã kiểm thử đủ ba chiều?

**Đáp án:** tài liệu test nêu rõ (1) stdout/stderr cùng byte/text/schema oracle; (2) numeric process exit/status/error handling theo từng outcome; (3) **allowed/forbidden side effects** gồm artifact, input, process/network state và cleanup. Ngoài happy path, có negative cases, retries, stale-state và môi trường CI được cam kết hỗ trợ. Một assertion quan trọng fail thì test không thể pass chỉ vì những assertion khác đúng.

## 37. Checklist để review một shell test trước khi đưa vào CI

### 37.1. Hợp đồng và kết quả kỳ vọng

- **Định nghĩa rõ command under test**, interpreter/executable, arguments và supported versions.
- **Có ít nhất một positive case** với expected result độc lập, được review.
- **Có negative cases** cho input missing, invalid, permission hoặc dependency failure khi liên quan.
- **Phân biệt process status với text output**; không coi chữ <code>OK</code>/<code>Done</code> là signal thành công.
- **Biết native tool có những special exit codes** nào và ánh xạ chúng đúng.
- **Không để cleanup/logging che exit status**, đặc biệt trong shell scripts.
- **Khi wrapper chạy child process, thu status của child và status cuối của wrapper**.
- **Không dựa vào một lệnh test runner bất kỳ để đại diện toàn bộ business result**.

### 37.2. Stdout, stderr và binary/text oracle

- **Capture stdout và stderr riêng** trừ khi hợp đồng chủ ý gộp.
- **Biết output là byte stream hay structured text** trước khi chọn oracle.
- **Nếu là exact bytes, kiểm tra BOM/EOL/final newline/control bytes**.
- **Nếu là JSON, kiểm tra schema, type, arrays và key requirements**.
- **Nếu là CSV, kiểm tra headers, delimiter, quoted fields và encoding**.
- **Không dùng command substitution để so trailing newlines hoặc NUL bytes**.
- **Không dùng output đã qua Format-Table/color/progress làm machine protocol**.
- **Chỉ normalize differences được contract cho phép**; đừng tự sort mọi dòng.
- **Không áp “stderr nonempty = failure” cho mọi native tool**.
- **Không tự động bỏ qua mọi lines có chữ warning/error**.
- **Không đưa raw binary hay secrets lên log công khai**.

### 37.3. Bash/POSIX sh và pipeline

- **Capture <code>$?</code> ngay** sau command cần đo.
- **Với expected failure và set -e, dùng cấu trúc kiểm soát** để harness không thoát sớm.
- **Không capture code sau toán tử phủ định <code>!</code> rồi coi là original status**.
- **Xác định pipeline có dùng pipefail không**, trên đúng interpreter.
- **Nếu cần stage-specific status, chụp Bash PIPESTATUS ngay sau pipeline**.
- **Không coi POSIX sh tự có Bash arrays hoặc pipefail**.
- **Không chỉ test stdout của một pipeline nhiều chặng**.
- **Biết command substitution và subshell ảnh hưởng output/status/state**.
- **Không bỏ qua SIGPIPE/timeouts khi downstream dừng sớm**.

### 37.4. PowerShell và CMD

- **Phân biệt PowerShell cmdlet errors, terminating exception và native exit**.
- **Capture LASTEXITCODE đúng thời điểm** sau native program.
- **Không thay LASTEXITCODE bằng $? khi cần numeric code**.
- **Ghi PowerShell 5.1 hay 7.x đang thực thi**, không chỉ nhãn terminal.
- **Kiểm tra preference native argument/error handling theo phiên bản** khi liên quan.
- **Dùng -ErrorAction Stop đúng ngữ cảnh cho cmdlet failures**.
- **Không gộp ErrorRecord vào stdout JSON của consumer**.
- **Không giả định redirection mặc định dùng cùng encoding trên PS5.1 và PS7**.
- **Với CMD, hiểu IF ERRORLEVEL là so ngưỡng**, không phải equals.
- **Trong batch blocks, kiểm tra percent/delayed expansion khi capture code**.
- **Pin native executables/modules và PATH/PSModulePath** theo runner đã quản trị.

### 37.5. Filesystem, artifacts và tác động phụ

- **Tạo fresh workspace theo test/run** để tránh stale artifact.
- **Ghi S0 và S1** cho những resources có contract.
- **Kiểm tra file tồn tại đúng vị trí, đúng loại**, không chỉ bare filename.
- **Kiểm tra artifact content/schema/encoding/permission** theo consumer.
- **Đảm bảo input read-only không bị thay bytes hoặc metadata trái phép**.
- **Không sinh unexpected files/subdirectories hoặc leak secrets**.
- **Không dùng timestamps đơn lẻ để chứng minh file chưa đổi**.
- **Nếu có symlinks/reparse points, xác định trust/path semantics**.
- **Không cho test write ngoài workspace đã được cấp**.
- **Không coi hash là bảo chứng provenance nếu nguồn expected hash không đáng tin**.

### 37.6. Network, process và idempotency

- **Ưu tiên fake endpoints/test credentials cho call có side effects**.
- **Test exact call count và payload schema**, không chỉ “đã có ít nhất một call”.
- **Không đưa credentials thật vào fixture hoặc log**.
- **Không vô hiệu hóa TLS/SSH identity verification để làm test pass**.
- **Test remote commit rồi mất response** nếu code có retry.
- **Đặt idempotency key/operation ID theo contract** để tránh duplicate.
- **Có timeout/deadline rõ**, không treo runner vô hạn.
- **Quản lý child processes theo ownership/PID handles**, không kill theo tên chung.
- **Có cleanup khi failure và timeout**, đồng thời báo nếu cleanup không đạt.
- **Test concurrency với namespaced state**; không tự thêm sleep như lock.
- **Không dùng test production resource để đo destructive operations**.

### 37.7. Golden, property tests và regression

- **Golden được review độc lập**, không tự sinh từ code có thể đang lỗi.
- **Không update snapshot chỉ để CI xanh**.
- **Khi schema đổi, version contract và expected fixtures**.
- **Nếu output nondeterministic, chọn property oracle hoặc fixed seed/clock**.
- **Nếu order có nghĩa, không sort output trước comparison**.
- **Có kiểm tra invariant no-duplicate/no-data-loss** khi phù hợp.
- **Giữ fixture của bug cũ** làm regression test.
- **Test harness cũng có negative controls**, để biết nó sẽ fail khi status/artifact sai.
- **Tái hiện đúng supported OS/engine/CI runner**, không chỉ máy developer.
- **Ghi giới hạn chưa test**, không suy quá khả năng bằng chứng.

### 37.8. Báo cáo và quản lý tài nguyên

- **Failure report chứa expected/actual của ba chiều**.
- **Phân biệt assertion failure, setup/infrastructure failure, timeout và cleanup failure**.
- **Có sanitized stdout/stderr và artifact metadata** đủ tái hiện.
- **Không ghi toàn bộ environment, private key, token hoặc khách hàng data vào CI logs**.
- **Thu evidence trước cleanup rồi chỉ dọn tài nguyên mình sở hữu**.
- **Mỗi test có owner hoặc mục tiêu rõ**, không duy trì flaky tests vô thời hạn.
- **Mỗi fix có regression test chứng minh failure mode cũ không quay lại**.
- **Có rollback/canary nếu fix ảnh hưởng scheduler, deployment hoặc services**.

### 37.9. Cây quyết định chọn oracle

~~~mermaid
flowchart TD
    A["Script có trả output/data không?"] --> B{"Consumer cần exact bytes?"}
    B -->|Có| C["So bytes/BOM/EOL và exit code"]
    B -->|Không| D{"Output có schema?"}
    D -->|Có| E["Parse + validate schema/types/ordering"]
    D -->|Không| F["So text hoặc properties được phép"]
    C --> G{"Có tác động phụ?"}
    E --> G
    F --> G
    G -->|Không| H["Kết hợp status/stdout/stderr assertions"]
    G -->|Có| I["Snapshot S0/S1 + allow/deny state diff"]
    I --> J{"Có retry/concurrency/timeout?"}
    J -->|Có| K["Idempotency, process lifecycle và cleanup"]
    J -->|Không| L["Artifact content/permission/no mutation"]
    H --> M["Chạy positive + negative cases"]
    K --> M
    L --> M
    M --> N["CI version matrix + redacted reporting"]
~~~

Cây quyết định chỉ là khung chọn phép kiểm tra. **Kênh stdout có thể không tồn tại**, nhưng một batch job vẫn cần kiểm trạng thái external resources. Ngược lại, một pure CLI chỉ đọc stdin rồi ghi stdout có thể không cần filesystem-state assertions quá rộng.

### 37.10. Tám câu hỏi cuối trước khi approve

1. **Đúng command và interpreter nào?** Runner/launcher có thực thi đúng file/version không?
2. **Stdout đúng kiểu nào?** Bytes, text hay structured schema, có strict BOM/EOL không?
3. **Stderr được dùng ra sao?** Warning/progress được phép, error categories có kiểm tra không?
4. **Status đã được capture đúng lúc chưa?** Pipeline, native program, wrapper, CMD và cleanup có che code không?
5. **Có file hoặc tài nguyên bị thay không?** S0→S1 có đúng allowed side effects và no forbidden mutations?
6. **Lần chạy lại/timeout thì sao?** Có duplicate, stale outputs, orphan processes hoặc state không chắc chắn?
7. **Có an toàn để lặp lại không?** Workspace riêng, dữ liệu giả, ít quyền, không gọi production side effects?
8. **Test có khả năng phát hiện regression không?** Nếu cố tình trả code 7 hoặc tạo file sai, suite có fail rõ không?

**Nếu không trả lời được các câu hỏi này, một dòng “All tests passed” chưa đủ bảo đảm script đúng theo hợp đồng vận hành.**

## 38. Thuật ngữ, tài liệu nền và kết luận

### 38.1. Những thuật ngữ cần phân biệt chính xác

| Thuật ngữ | Nghĩa trong bài | Điều không nên suy ra |
| --- | --- | --- |
| **Stdout** | Output stream dành cho dữ liệu bình thường theo command contract | Có text trên stdout không chứng minh success |
| **Stderr** | Stream dành cho diagnostics/error theo tool | Có stderr không luôn là failure |
| **Exit status** | Numeric status của process/command | 0 không tự chứng minh artifact hợp lệ |
| **ErrorRecord** | Dữ liệu lỗi của PowerShell cmdlet/runtime | Không phải native process exit code |
| **Oracle** | Tiêu chí quyết định pass/fail của test | Một oracle không cần kiểm hết mọi đặc tính |
| **Golden file** | Expected output được review | Snapshot tự cập nhật không tự đúng |
| **Property test** | Assertion một bất biến của nhiều inputs | Không thay thế mọi concrete example test |
| **Metamorphic test** | Relation dự kiến giữa kết quả của nhiều input variants | Relation sai có thể tạo false confidence |
| **Side effect** | State ngoài output được thay hoặc quan sát | Side effect không nhất thiết xấu |
| **S0/S1** | Trạng thái trước và sau một lần chạy | Snapshot không thể phát hiện mọi event giữa run |
| **Idempotency** | Lặp operation không gây thêm effect ngoài contract | Hai stdout giống nhau không chứng minh idempotent |
| **Fixture** | Test data/state được chuẩn bị có kiểm soát | Không nên dùng raw production data mặc định |
| **Test harness** | Chương trình thiết lập, gọi, thu và so kết quả | Harness cũng có thể mắc lỗi |
| **Stale artifact** | File còn từ lần trước | File tồn tại không chứng minh run hiện tại tạo ra |
| **Flaky test** | Test kết quả không ổn định với cùng contract | Không thể bỏ qua chỉ vì thỉnh thoảng pass |
| **Byte equality** | Mọi bytes trùng nhau | Không tự chứng minh semantic correctness |
| **Cleanup** | Dọn tài nguyên do test sở hữu | Không được xóa data không thuộc test |

### 38.2. Tài liệu chính thức để đối chiếu behavior theo version

1. [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline semantics, exit status và <code>pipefail</code>.
2. [GNU Bash Manual — Bash Variables](https://www.gnu.org/software/bash/manual/html_node/Bash-Variables.html): <code>PIPESTATUS</code> và những biến liên quan.
3. [GNU Bash Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html): trailing newline removal và parser boundaries.
4. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell commands, redirection và exit semantics.
5. [GNU Coreutils — cmp](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): so byte-level output.
6. [GNU Diffutils — diff](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-diff.html): text diff, exit status và options.
7. [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): streams và redirection behavior.
8. [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): <code>$?</code>, <code>$LASTEXITCODE</code> và những variables của PowerShell.
9. [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): <code>$ErrorActionPreference</code> và native error behavior.
10. [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): encoding defaults và BOM trên PowerShell.
11. [Microsoft Learn — ConvertFrom-Json](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertfrom-json): parsing JSON và các điểm khác theo version.
12. [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): cách gọi PowerShell process, script file và CLI options.

**Khi tra cứu:** tài liệu PowerShell có nhiều nhánh 5.1/7.x, đặc biệt về native arguments, redirection và character encoding. Hãy đối chiếu đúng version thực chạy trong CI. GNU utilities và BSD/macOS utilities cũng có khác biệt options; không gán những flags của GNU thành chuẩn POSIX cho mọi môi trường.

### 38.3. Giới hạn của những ví dụ trong bài

- Các script mẫu là **hướng dẫn kiểm thử**, không phải thư viện test production đã qua audit.
- Một test đọc trạng thái trước/sau không tự bắt được mọi transient writes hoặc race.
- File comparison không thay thế data schema validation.
- Same byte output không chứng minh system đã không gọi network hoặc sửa external state.
- Một fake API không chứng minh production TLS, permissions, latency và request behavior giống hệt.
- Một timeout không tự xác định remote request đã commit hay chưa.
- Một PASS của Bash test không chứng minh PowerShell/CMD có cùng quoting/encoding/status semantics.
- Mọi test có khả năng xóa/ghi phải giới hạn phạm vi rõ, chạy dưới quyền tối thiểu và có rollback theo policy.

---

**Ghi nhớ:** Kiểm thử shell automation phải đối chiếu **ba chiều độc lập nhưng có liên hệ**: **(1) stdout/stderr theo đúng byte, text hoặc schema contract; (2) exit status/error handling của đúng command, từng pipeline stage, wrapper và launcher; (3) tác động phụ lên files, permissions, processes, environment và external systems**. Một dòng <code>OK</code>, một code 0 hoặc một file tồn tại đều **không đủ** để khẳng định thành công. Hãy tạo fixture an toàn và workspace riêng, capture status ngay, giữ streams tách biệt, kiểm tra artifact từ **run hiện tại**, so trạng thái trước/sau, thử negative cases và retries, rồi cleanup đúng tài nguyên test sở hữu. Trong Bash cần hiểu <code>pipefail</code>/<code>PIPESTATUS</code>; trong PowerShell cần phân biệt <code>$LASTEXITCODE</code>, <code>$?</code> và ErrorRecords; trong CMD cần hiểu <code>ERRORLEVEL</code> và expansion timing. Khi kết hợp các assertions với versioned CI và regression tests, script mới có cơ sở để được xem là **chạy đúng, thất bại đúng, và không gây tác động ngoài ý muốn**.