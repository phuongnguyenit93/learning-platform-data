# Truyền cấu hình mà không in lộ thông tin bí mật

> **Chương:** Biến môi trường  
> **Trọng tâm:** Truyền cấu hình từ shell, script hoặc hệ thống chạy tác vụ sang chương trình một cách có kiểm soát, đồng thời hạn chế việc thông tin bí mật xuất hiện trên terminal, lịch sử lệnh, đối số tiến trình, log, trace hay báo lỗi. Bài dùng POSIX `sh`, Bash và PowerShell, với ví dụ chỉ sử dụng dữ liệu giả lập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cấu hình thông thường**, **thông tin nhạy cảm** và **bí mật xác thực**; xác định dữ liệu nào không nên được ghi log.
2. Giải thích cách biến môi trường đi từ shell cha đến tiến trình con, hiểu các giới hạn bảo mật của environment.
3. Chọn phương thức truyền cấu hình phù hợp: đối số lệnh, environment, file có kiểm soát quyền, stdin hoặc hệ thống quản lý bí mật.
4. Viết ví dụ Bash/POSIX sh và PowerShell kiểm tra **có/không có cấu hình**, xác thực giá trị không bí mật và báo lỗi mà không in giá trị bí mật.
5. Nhận diện nguy cơ từ `set -x`, `env`, `printenv`, `export -p`, `Get-ChildItem Env:`, transcript, CI log và exception.
6. Thiết kế quy trình cấu hình cho script hoặc job tự động có giới hạn truy cập, vòng đời rõ ràng, khả năng thay khóa và tiêu chí kiểm tra không rò rỉ.

**Quy ước:** Những giá trị như `TRAINING_ONLY_NOT_A_CREDENTIAL` trong ví dụ là dữ liệu **giả**, không dùng để xác thực thật. Mọi ví dụ được thiết kế để có thể tự thử mà không cần tài khoản dịch vụ, mạng hay quyền quản trị.

## 2. Câu hỏi đầu tiên: giá trị này có được phép xuất hiện trong log không?

Không phải cấu hình nào cũng cần giữ bí mật ở cùng mức độ.

| Loại dữ liệu | Ví dụ | Cách xử lý khi ghi log |
|---|---|---|
| **Cấu hình thông thường** | Môi trường `development`, tên tác vụ, tên tính năng công khai. | Có thể ghi nếu đã kiểm tra giá trị và log thực sự cần nó. |
| **Thông tin nội bộ nhạy cảm** | Tên host nội bộ, ID dự án, đường dẫn người dùng, chuỗi kết nối chứa hostname. | Hạn chế ghi; đánh giá người có quyền đọc log và mức tiết lộ hạ tầng. |
| **Bí mật xác thực** | API token, mật khẩu, client secret, private key, chuỗi kết nối có password. | Không ghi nguyên giá trị, kể cả khi đang gỡ lỗi. |
| **Dữ liệu nhạy cảm khác** | Thông tin cá nhân, khóa định danh, nội dung nghiệp vụ mật. | Áp dụng chính sách riêng; không coi là an toàn chỉ vì không phải mật khẩu. |

Ví dụ một ứng dụng nhận ba cấu hình:

~~~text
APP_MODE          = development                 # thông thường
APP_ENDPOINT      = https://service.example     # xem xét mức nhạy cảm
APP_API_TOKEN     = [được hệ thống cấp bí mật]   # không đưa vào log
~~~

Mục tiêu quan sát **đủ để chẩn đoán**, không phải in toàn bộ trạng thái. Một log an toàn hơn có thể là:

~~~text
Configuration check: mode=development, endpoint=configured, credential=present
~~~

Tuy nhiên ngay cả trạng thái `credential=present`, độ dài, vài ký tự cuối hay dấu vân tay của token vẫn là **metadata**. Chỉ ghi khi có mục đích và người được quyền xem log; mặc định không in giá trị, độ dài, tiền tố, hậu tố hoặc hash của bí mật.

## 3. Những nơi một bí mật có thể bị lộ

Sơ đồ dưới đây minh họa đường đi của một giá trị:

~~~text
Nguồn cấp cấu hình (người dùng, CI, secret manager)
                         |
                         v
                  Shell / launcher
                  |       |
                  |       +--> history / transcript / command trace
                  |       +--> stdout / stderr / log
                  |       +--> danh sách đối số tiến trình
                  |
                  v
                  Chương trình con
                  |       |
                  |       +--> environment / bộ nhớ process
                  |       +--> crash dump / profiler / telemetry
                  |       +--> thông báo lỗi / request log
                  |
                  v
                  Dịch vụ đích
~~~

Những đường rò rỉ phổ biến:

| Kênh | Điều gì có thể xảy ra? | Phòng ngừa căn bản |
|---|---|---|
| **Dòng lệnh và lịch sử shell** | Lệnh gõ kèm bí mật có thể nằm trong history hoặc lịch sử của công cụ quản trị. | Không nhập token thật thành chuỗi literal trong lệnh. Dùng cơ chế cấp secret có kiểm soát. |
| **Danh sách đối số tiến trình** | Đối số command-line có thể được quan sát bởi công cụ quản lý tiến trình hoặc cơ chế giám sát. | Tránh đặt mật khẩu ở `--password VALUE`, URL có token hay header nhạy cảm trong argv. |
| **Environment** | Giá trị có thể được tiến trình con, một số công cụ quan sát, dump hoặc API hệ thống đọc tùy quyền. | Chỉ cấp cho tiến trình cần dùng, hạn chế kế thừa lan rộng và vòng đời. |
| **stdout/stderr** | `echo`, `printf`, exception và chương trình ngoài có thể in bí mật. | In trạng thái đã kiểm tra; xử lý lỗi thành thông báo đã loại bỏ dữ liệu nhạy cảm. |
| **Debug/trace** | Shell có thể ghi dòng lệnh **sau expansion**, làm lộ giá trị vừa truyền cho lệnh. | Không bật trace ở đoạn xử lý secret; kiểm soát debug của chương trình con. |
| **CI/CD và hệ thống tập trung log** | Log bị lưu lâu, nhiều người có quyền đọc, bản sao có thể tồn tại ngoài hệ thống chính. | Masking chỉ là lớp dự phòng; ngăn tạo log chứa secret ngay từ đầu. |
| **File tạm / cấu hình** | File plaintext bị commit, backup, upload hoặc cho người khác đọc. | Dùng quyền truy cập thích hợp, vị trí được quản lý, vòng đời xóa an toàn theo nền tảng. |
| **Crash dump / metrics / traces** | Bộ nhớ, tên biến, URL hoặc header được đưa vào công cụ chẩn đoán. | Cấu hình redaction và hạn chế truy cập vào hệ thống quan sát. |

Không thể bảo đảm một bí mật **không bao giờ có thể bị đọc** chỉ bằng `export` hoặc bằng cách ẩn màn hình terminal. Bảo vệ thực tế phải có nhiều lớp: giảm nơi chứa, giảm người được cấp quyền, ngăn xuất vào log, cô lập tiến trình và có quy trình thu hồi hoặc thay bí mật.

## 4. Environment giúp truyền cấu hình, nhưng không phải kho bí mật

### 4.1. Cách kế thừa biến trong POSIX shell

~~~sh
(
    LAB_MODE='development'
    LAB_API_TOKEN='TRAINING_ONLY_NOT_A_CREDENTIAL'
    export LAB_MODE LAB_API_TOKEN

    sh -c '
        printf "mode=%s\n" "$LAB_MODE"
        if [ -n "${LAB_API_TOKEN-}" ]; then
            printf "%s\n" "credential=present"
        else
            printf "%s\n" "credential=missing"
        fi
    '
)
~~~

Kết quả:

~~~text
mode=development
credential=present
~~~

Hai biến được đánh dấu exported trong shell của bài lab; `sh -c` tạo tiến trình shell mới và nhận environment. Đoạn lệnh con **chỉ kiểm tra sự hiện diện** của token giả, không in giá trị. Dấu nháy đơn bao đoạn mã của `sh -c` giúp shell cha không mở rộng `$LAB_API_TOKEN` trước khi tạo process con.

Trong môi trường thật, **không ghi token thật vào source code hoặc dòng lệnh** như phép gán mẫu. Token cần được launcher, CI, hệ thống quản lý secret hoặc cơ chế đã được phê duyệt cấp tại runtime. Ví dụ dùng token giả chỉ để chứng minh hành vi của `export`.

### 4.2. Export không gửi đến mọi tiến trình đã chạy

~~~sh
(
    export LAB_MODE='first'
    sh -c 'printf "child A: %s\n" "$LAB_MODE"'

    LAB_MODE='second'
    sh -c 'printf "child B: %s\n" "$LAB_MODE"'
)
~~~

Kết quả:

~~~text
child A: first
child B: second
~~~

Tiến trình con nhận environment khi khởi tạo. Thay đổi trong shell cha sau đó không tự cập nhật tiến trình con đã chạy, và sửa trong con không tự thay đổi môi trường cha. Nếu một token bị thu hồi hoặc thay thế, chương trình đang giữ token cũ có thể phải nạp lại từ nơi cấp secret hoặc được khởi động lại theo thiết kế ứng dụng.

### 4.3. Không truyền mọi biến chỉ vì tiện

Nếu cả tiến trình cha và tiến trình con đều có cùng environment, con có thể được cấp **nhiều thông tin hơn nhu cầu thực tế**. Ví dụ lệnh công cụ phụ trợ không cần `APP_API_TOKEN` thì không nên thừa hưởng nó nếu cơ chế chạy cho phép giới hạn environment.

Thiết kế cấu hình tốt cần trả lời:

1. Tiến trình nào thật sự cần giá trị?
2. Giá trị đến từ đâu và ai được phép cấp?
3. Giá trị tồn tại trong process bao lâu?
4. Tiến trình con nào được phép kế thừa?
5. Nếu lộ, cách thu hồi và thay bí mật là gì?

Environment có thể là **kênh chuyển giao** phù hợp trong một hệ thống đã kiểm soát quyền, nhưng không phải cơ chế mã hóa hay khu vực lưu trữ an toàn tuyệt đối.

## 5. Chọn kênh truyền cấu hình phù hợp

| Phương thức | Phù hợp với | Rủi ro và giới hạn cần nhớ |
|---|---|---|
| **Tham số command-line** | Cờ tính năng, lựa chọn chế độ, đường dẫn đầu vào không nhạy cảm. | Có thể nằm trong history, argv, log của launcher hoặc command audit. |
| **Biến môi trường** | Cấu hình tiến trình; bí mật được nền tảng inject vào đúng process khi chấp nhận mô hình rủi ro này. | Có thể bị quan sát qua môi trường/process/dump; con có thể kế thừa. |
| **File cấu hình với quyền truy cập hạn chế** | Cấu hình phức tạp hoặc tài nguyên mà ứng dụng đọc trực tiếp. | File lưu trên đĩa, có thể xuất hiện ở backup, file chia sẻ, commit và artifact. |
| **stdin/pipe/file descriptor** | Công cụ hỗ trợ nhận secret qua input riêng mà không phải argv. | Vẫn cần bảo vệ nguồn gửi, log, lifetime, đầu ra và các process trung gian. |
| **Secret manager / credential store** | Bí mật thật có vòng đời, quyền truy cập, rotation và audit. | Cần tích hợp, xác thực workload và thiết kế cách sử dụng trả về; không tự động loại bỏ rủi ro khi ứng dụng log. |
| **Identity / token ngắn hạn của workload** | Hệ thống có cơ chế danh tính máy/dịch vụ, hạn chế bí mật tĩnh. | Phải cấu hình quyền và vòng đời token; cần kiểm tra khả năng thu hồi. |

**Khuyến nghị thiết kế:** tách cấu hình không nhạy cảm khỏi bí mật, dùng **đường dẫn nhận dữ liệu đã được kiểm soát** cho mỗi loại, và để ứng dụng dùng secret trực tiếp mà không in lại nó. Nếu dịch vụ hỗ trợ xác thực bằng danh tính workload hoặc credential ngắn hạn, cân nhắc cơ chế đó để giảm nhu cầu duy trì token tĩnh.

### 5.1. Mô hình phổ biến trong CI hoặc dịch vụ

~~~text
Secret manager / hệ thống quản lý CI
       |
       | chỉ cấp secret cho đúng job/workload
       v
Launcher khởi chạy ứng dụng
       |
       +--> APP_MODE = staging         (cấu hình thường)
       +--> APP_API_TOKEN = [giá trị bí mật cấp runtime]
       |
       v
Ứng dụng đọc cấu hình
       |
       +--> validation: hợp lệ?  --> log trạng thái
       +--> sử dụng token khi xác thực
       +--> không in token vào stdout/stderr
~~~

Tùy nền tảng, secret có thể được cấp bằng biến môi trường, file mount hạn chế quyền hoặc API của secret manager. Bước quan trọng là cấu hình **phạm vi được cấp**, không để mọi công việc trên runner hoặc máy đều truy cập cùng một secret.

## 6. Nguyên tắc ghi log: kiểm tra cấu hình mà không xuất giá trị

### 6.1. Chỉ báo cần thiết

Với token, thường chỉ cần biết:

- Trường cấu hình có được cung cấp và **khác rỗng** hay không.
- Ứng dụng có vượt qua kiểm tra định dạng hợp lệ mà không phơi giá trị hay không.
- Việc xác thực hoặc kết nối có thành công hay không, dựa trên mã trạng thái đã chuẩn hóa.

Không tự động ghi giá trị token, vài ký tự đầu/cuối, độ dài, fingerprint hay nội dung header. Các metadata này đôi khi cũng tiết lộ thông tin và có thể hỗ trợ việc liên kết hoặc đoán bí mật.

### 6.2. POSIX sh: xác minh cấu hình theo nhánh

Giả sử `APP_MODE` là cấu hình **không bí mật** và `APP_API_TOKEN` là bí mật được cấp khi chạy:

~~~sh
#!/bin/sh
# check-config.sh: đọc cấu hình đã được launcher inject.
# Không chứa token thật. Không bật set -x.

mode=${APP_MODE-}

case "$mode" in
    development|staging|production)
        ;;
    *)
        printf '%s\n' 'CONFIG_ERROR: APP_MODE is invalid' >&2
        exit 2
        ;;
esac

if [ -z "${APP_API_TOKEN-}" ]; then
    printf '%s\n' 'CONFIG_ERROR: APP_API_TOKEN is missing or empty' >&2
    exit 2
fi

printf 'CONFIG_OK: mode=%s, credential=present\n' "$mode"
exit 0
~~~

**Giải thích:** `${APP_API_TOKEN-}` mở rộng thành chuỗi rỗng khi biến chưa được đặt; `-z` kiểm tra chuỗi rỗng. Script trả `2` cho lỗi cấu hình và `0` khi hợp lệ. Nó không đưa token vào thông báo, giá trị trả về hoặc file.

Giá trị `APP_MODE` được kiểm tra bằng whitelist trước khi ghi log. Nếu một trường chưa được kiểm soát có thể chứa xuống dòng hoặc ký tự điều khiển, ngay cả việc log trường **không bí mật** cũng có thể làm log khó đọc hoặc tạo log injection. Hãy validate trước khi hiển thị.

### 6.3. PowerShell: cùng ý tưởng

~~~powershell
# Test-Config.ps1: nhận biến môi trường do launcher cấp.
# Chỉ ghi trạng thái, không ghi secret.

$allowedModes = @('development', 'staging', 'production')
$mode = $env:APP_MODE

if ($mode -notin $allowedModes) {
    [Console]::Error.WriteLine('CONFIG_ERROR: APP_MODE is invalid')
    exit 2
}

if ([string]::IsNullOrEmpty($env:APP_API_TOKEN)) {
    [Console]::Error.WriteLine('CONFIG_ERROR: APP_API_TOKEN is missing or empty')
    exit 2
}

Write-Output "CONFIG_OK: mode=$mode, credential=present"
exit 0
~~~

Trong PowerShell, `$env:APP_API_TOKEN` là biến environment của tiến trình; `$APP_API_TOKEN` là biến PowerShell thường và không tự mang cùng ý nghĩa. Tùy cách gọi script trong PowerShell, `& './Test-Config.ps1'` chạy trong cùng process (scope script riêng), còn `pwsh -File './Test-Config.ps1'` khi có `pwsh` tạo process mới; hai cách có khác biệt về ranh giới environment.

**Điểm cần kiểm tra trên cả hai shell:** chương trình thực tế có thể tự in lỗi thư viện, URL, request header hoặc ngoại lệ chứa bí mật. Đoạn validation chỉ kiểm soát **thông điệp do mình viết**; còn log của thư viện và ứng dụng cần được đánh giá riêng.

## 7. Những lệnh kiểm tra dễ vô tình làm lộ secret

### 7.1. POSIX sh/Bash: tránh dump hàng loạt

Các lệnh `env`, `printenv`, `export -p`, `set`, `declare -p` (Bash) có thể hiển thị toàn bộ hoặc một phần trạng thái biến. Khi environment chứa bí mật, đưa đầu ra này vào terminal được ghi lại, ticket, pipeline hoặc log là một rủi ro.

Thay vì in trực tiếp `$APP_API_TOKEN`, dùng câu hỏi có/không:

~~~sh
if [ -n "${APP_API_TOKEN-}" ]; then
    printf '%s\n' 'API credential configured'
else
    printf '%s\n' 'API credential not configured'
fi
~~~

Chỉ sử dụng trong log nếu cả việc tiết lộ trạng thái có/không cũng phù hợp với mức phân quyền. Đừng mặc định lệnh được che qua pipe `| grep` là an toàn: dữ liệu bí mật vẫn có thể đi qua stdout, tiến trình trung gian và hệ thống thu thập log.

### 7.2. Shell trace có thể ghi lệnh sau expansion

Trong Bash hoặc shell hỗ trợ xtrace, `set -x` giúp gỡ lỗi bằng cách in câu lệnh trước khi chạy, thường sau khi giá trị biến đã được mở rộng. Nếu lệnh dùng secret, xtrace có thể làm lộ secret dù script chính không có lệnh `echo`.

Tránh bật trace quanh các bước nhận, xử lý và truyền bí mật. Trước vùng nhạy cảm, bảo đảm trace đã tắt ở đúng ngữ cảnh; sau khi cần gỡ lỗi, in **trạng thái không nhạy cảm** thay vì in dòng lệnh đầy đủ. Việc tắt trace trong một script không giải quyết được mọi lớp trace do launcher, CI hoặc chương trình bên ngoài bật.

### 7.3. PowerShell transcript, debug và pipeline

Trong PowerShell, chú ý:

- `Get-ChildItem Env:` hoặc `dir Env:` có thể liệt kê các giá trị môi trường; không đưa nguyên kết quả vào log/ticket.
- `Start-Transcript` ghi nhận hoạt động phiên và đầu ra; phần nhập và cách host thu thập có thể khiến dữ liệu nhạy cảm bị lưu.
- `Write-Host`, `Write-Output`, `Write-Verbose`, `Write-Debug`, `Write-Information` và error stream đều là kênh có thể bị thu thập.
- `$PSBoundParameters`, biến splat, một số object/exception và `Format-List *` có thể chứa thông tin nhạy cảm. Không dump toàn bộ để gỡ lỗi.

Việc đưa thông tin vào stream “không hiện mặc định” vẫn có thể để lại trong log, transcript hoặc hệ thống giám sát. Mỗi stream cần tuân quy tắc bảo vệ giống nhau.

## 8. Lịch sử lệnh, argv và các giá trị nhạy cảm trong URL

### 8.1. Lịch sử shell

Một lệnh có dạng `APP_API_TOKEN='gia-tri-that' ./app` có thể bị ghi vào shell history hoặc công cụ quản trị, dù biến chỉ tồn tại trong environment của một lần gọi. **Tính tạm thời của phép gán không đồng nghĩa với không để lại dấu vết.**

Không gõ mật khẩu thật trực tiếp vào script, dòng lệnh hoặc ví dụ gửi trong chat/ticket. Nếu một công cụ yêu cầu mật khẩu tương tác, ưu tiên cơ chế nhận kín do công cụ cung cấp và kiểm tra nó không in hoặc lưu lại giá trị. Khi thao tác với CI, để nền tảng quản lý secret inject cho job theo quyền đã cấp.

### 8.2. Đối số command-line và process listing

Đặt token vào cờ như `--token VALUE` hoặc URL có tham số nhạy cảm có thể khiến nó xuất hiện trong đối số process, log khởi chạy và báo lỗi. Việc escape/quote đối số **không** xóa rủi ro này; quoting chỉ giữ đúng ranh giới ký tự.

Ngay cả khi dùng biến môi trường, nếu script **mở rộng biến vào đối số của công cụ ngoài**, secret lại có thể xuất hiện trong argv của công cụ đó. Khi cần truyền thông tin xác thực, hãy chọn phương thức được công cụ hỗ trợ mà hạn chế lộ: API thư viện, stdin/file descriptor, cấu hình quyền hạn chế hoặc credential helper. Không có một cú pháp chung bảo đảm an toàn cho mọi chương trình.

### 8.3. Chú ý header và URL trong log HTTP

Các thư viện HTTP, proxy, công cụ debug và ứng dụng web có thể log request URL, query, Authorization header hoặc body. Tránh đưa secret vào URL, tắt debug chi tiết khi xử lý credential và cấu hình redaction ở nơi xử lý request. Lỗi `401` hay `403` thường có thể được ghi dưới dạng mã trạng thái và operation ID mà không cần log token đã gửi.

## 9. Vòng đời bí mật: cấp, dùng, thu hồi

~~~text
Tạo/cấp credential
       |
       v
Lưu trong hệ thống quản lý bí mật
       |
       v
Cấp quyền cho đúng workload tại runtime
       |
       v
Ứng dụng dùng trong khoảng thời gian cần thiết
       |
       +--> Không in nội dung trong log/trace
       +--> Không chuyển cho tiến trình không cần dùng
       v
Hết hạn / thu hồi / rotation
       |
       v
Ứng dụng lấy credential mới hoặc được khởi động lại
~~~

### 9.1. Giới hạn quyền truy cập

- Phân tách secret giữa môi trường phát triển, kiểm thử và production.
- Cấp quyền theo **từng job hoặc dịch vụ**, tránh một token dùng chung không cần thiết.
- Dùng token có phạm vi quyền hẹp nhất và thời hạn phù hợp.
- Giới hạn quyền đọc secret và quyền xem log/diagnostic độc lập.
- Có cơ chế thu hồi và rotation, đặc biệt khi log hoặc artifact nghi có chứa bí mật.

### 9.2. Xóa biến không đồng nghĩa xóa sạch dấu vết

Trong POSIX sh, `unset APP_API_TOKEN` bỏ tên biến trong shell hiện tại; trong PowerShell có thể xóa mục environment tương ứng khỏi process. Hai thao tác giúp giảm các lần truyền tiếp theo nhưng **không bảo đảm xóa sạch** bản sao trong bộ nhớ, history, process đã khởi chạy, log hoặc bản backup.

Nếu nghi secret đã bị tiết lộ, **thu hồi/thay giá trị ở nguồn phát hành** là hành động quyết định. Đừng coi việc xóa biến ở terminal là biện pháp khắc phục hoàn chỉnh.

## 10. File cấu hình, .env và quyền truy cập

File cấu hình giúp tách mã nguồn và giá trị vận hành, nhưng file chứa credential ở dạng plaintext vẫn là một **bề mặt rủi ro**.

### 10.1. Các câu hỏi trước khi dùng file

| Câu hỏi | Lý do |
|---|---|
| File nằm ở đâu? | Tránh đặt trong thư mục phục vụ web hoặc artifact công khai. |
| Ai được đọc hoặc sửa file? | Quyền file/ACL có thể cho người hoặc process khác truy cập. |
| File có vào repository/backup/cache không? | Một bản sao vẫn tồn tại dù đã xóa file làm việc. |
| Ai tải file trong CI? | Artifact/log có thể được chia sẻ rộng hơn runtime ban đầu. |
| Ứng dụng đọc theo cơ chế nào? | Parser cấu hình khác việc **thực thi** script shell. |
| Khi credential đổi, làm sao cập nhật? | Cần vòng đời và cách thu hồi rõ ràng. |

`.env` không phải một chuẩn POSIX được mọi công cụ hiểu giống nhau. **Không mặc định nạp `.env` bằng `. ./.env`**: dot-sourcing trong shell *thực thi nội dung file như mã*, trong khi một file dotenv có thể dùng quy tắc parser riêng. Chỉ nạp script đáng tin và có cú pháp phù hợp, hiểu rằng nó có thể sửa environment, CWD, function hoặc chạy lệnh khác.

Quyền kiểu `chmod 600` trên hệ thống Unix có thể là một lớp bảo vệ file phù hợp khi chủ sở hữu và môi trường được kiểm soát; Windows dùng ACL. Nhưng quyền file không tự bảo vệ khỏi việc người có quyền copy nội dung, commit nhầm hoặc log bí mật.

### 10.2. Git ignore không phải cơ chế thu hồi

Đưa file credential ra khỏi vùng theo dõi Git là cần thiết, nhưng `.gitignore` chỉ ngăn Git tự thêm các file chưa được theo dõi theo quy tắc cụ thể. Nếu một bí mật đã được commit, nó có thể còn trong lịch sử, nhánh, clone hoặc bản sao khác. Khi lộ, phải thu hồi credential và xử lý các bản sao theo quy trình.

## 11. Lab POSIX sh: kiểm tra cấu hình chỉ bằng giá trị giả

**Mục tiêu:** chứng minh truyền environment cho process con, kiểm tra cấu hình và tránh đưa nội dung token vào output. **Chuẩn bị:** đứng trong một thư mục có quyền ghi và chắc chắn chưa có thư mục `config-safe-lab`. Lab tạo một script mới và chạy toàn bộ trong subshell để bảo vệ biến và CWD của terminal cha.

### 11.1. Tạo script kiểm tra

~~~sh
(
    mkdir config-safe-lab || exit 1
    cd config-safe-lab || exit 1

    cat > ./check.sh <<'SH'
#!/bin/sh
mode=${LAB_APP_MODE-}
case "$mode" in
    development|staging|production) ;;
    *)
        printf '%s\n' 'CONFIG_ERROR: unsupported mode' >&2
        exit 2
        ;;
esac

if [ -z "${LAB_API_TOKEN-}" ]; then
    printf '%s\n' 'CONFIG_ERROR: missing credential' >&2
    exit 2
fi

printf 'CONFIG_OK: mode=%s, credential=present\n' "$mode"
SH

    LAB_APP_MODE='staging'
    LAB_API_TOKEN='TRAINING_ONLY_NOT_A_CREDENTIAL'
    export LAB_APP_MODE LAB_API_TOKEN
    sh ./check.sh

    unset LAB_API_TOKEN
    sh ./check.sh
    printf 'status after failure: %s\n' "$?"
)
~~~

**Kết quả dự kiến:**

~~~text
CONFIG_OK: mode=staging, credential=present
CONFIG_ERROR: missing credential
status after failure: 2
~~~

Thông báo lỗi có thể đi vào stderr và được terminal hiển thị cạnh stdout. Kết quả không chứa `TRAINING_ONLY_NOT_A_CREDENTIAL`, vì script chỉ dùng token giả trong phép kiểm tra `-z`; nó không in chuỗi. Gọi `unset` trong subshell lab không xóa các biến của terminal cha.

**Cách tự kiểm tra:** đọc lại script và tìm tất cả lệnh có thể tạo output. Trong cả nhánh thành công và thất bại, chỉ có các chuỗi cố định và `mode` đã được whitelist được in. Nếu bạn thêm một lệnh debug in token thì kết quả an toàn không còn đúng nữa.

### 11.2. Thử thay một giá trị không bí mật

Chạy từ thư mục chứa file `check.sh` đã tạo:

~~~sh
(
    LAB_APP_MODE='unexpected-value'
    LAB_API_TOKEN='TRAINING_ONLY_NOT_A_CREDENTIAL'
    export LAB_APP_MODE LAB_API_TOKEN
    sh ./check.sh
    printf 'status=%s\n' "$?"
)
~~~

Bạn sẽ nhận `CONFIG_ERROR: unsupported mode` và mã `2` mà không cần ghi lại token. Hãy tự giải thích vì sao whitelist `mode` giúp việc log trường này an toàn hơn so với in nguyên chuỗi do người dùng cung cấp.

## 12. Lab PowerShell: cấp cấu hình tạm thời và khôi phục

**Mục tiêu:** nhận biết rằng environment thuộc process, lưu và phục hồi trạng thái tạm thời mà không hiển thị giá trị token. **Chuẩn bị:** file `Check-Config.ps1` chứa code bên dưới trong một thư mục lab riêng. Nếu execution policy của môi trường không cho chạy script, chỉ phân tích code; không tự thay đổi policy để chạy lab.

### 12.1. Nội dung file Check-Config.ps1

~~~powershell
$mode = $env:LAB_APP_MODE

if ($mode -notin @('development', 'staging', 'production')) {
    [Console]::Error.WriteLine('CONFIG_ERROR: unsupported mode')
    exit 2
}

if ([string]::IsNullOrEmpty($env:LAB_API_TOKEN)) {
    [Console]::Error.WriteLine('CONFIG_ERROR: missing credential')
    exit 2
}

Write-Output "CONFIG_OK: mode=$mode, credential=present"
exit 0
~~~

### 12.2. Gọi qua một PowerShell process riêng

Với hệ thống có `pwsh` (PowerShell 7+), ví dụ sau mô phỏng launcher của CI hoặc dịch vụ:

~~~powershell
# Chạy tại thư mục chứa Check-Config.ps1.
# Ví dụ dùng token giả để học; tuyệt đối không nhập token thật vào lịch sử lệnh.
& {
    $oldMode = [Environment]::GetEnvironmentVariable('LAB_APP_MODE', 'Process')
    $oldToken = [Environment]::GetEnvironmentVariable('LAB_API_TOKEN', 'Process')

    try {
        [Environment]::SetEnvironmentVariable('LAB_APP_MODE', 'staging', 'Process')
        [Environment]::SetEnvironmentVariable('LAB_API_TOKEN', 'TRAINING_ONLY_NOT_A_CREDENTIAL', 'Process')

        pwsh -NoProfile -File './Check-Config.ps1'
        Write-Output "Child exit code: $LASTEXITCODE"
    }
    finally {
        [Environment]::SetEnvironmentVariable('LAB_APP_MODE', $oldMode, 'Process')
        [Environment]::SetEnvironmentVariable('LAB_API_TOKEN', $oldToken, 'Process')
    }
}
~~~

Kết quả dự kiến:

~~~text
CONFIG_OK: mode=staging, credential=present
Child exit code: 0
~~~

Trong bài lab, PowerShell con nhận bản environment của process cha tại lúc tạo. Khi process con kết thúc, các biến của cha không bị sửa bởi con. Khối `finally` đặt environment của process cha về giá trị trước lab (kể cả trường hợp biến chưa tồn tại); thao tác khôi phục không có nghĩa xóa sạch mọi bản sao trong bộ nhớ.

Trên Windows PowerShell 5.1 không có `pwsh` sẵn, có thể dùng executable `powershell.exe` nếu nó có trên máy; không giả định mọi hệ điều hành có cùng tên chương trình. Nếu muốn quan sát riêng PowerShell script scope và environment trong **cùng process**, cần lab khác vì hành vi khác ranh giới process của ví dụ trên.

## 13. Truyền secret qua công cụ khác: cảnh giác với bước trung gian

Ngay cả khi bí mật ban đầu được cấp an toàn, các bước trung gian có thể làm lộ nó. Ví dụ:

1. **Shell mở rộng biến vào argv:** nếu ứng dụng chỉ chấp nhận mật khẩu dưới dạng tùy chọn lệnh, việc dùng ` "$APP_API_TOKEN" ` vẫn đưa giá trị đã mở rộng vào đối số tiến trình. Quote đúng cú pháp nhưng không thay đổi khả năng bị quan sát.
2. **Chuyển vào pipe:** tránh in token bằng `printf` khi trace đang bật; pipe có thể an toàn hơn argv trong một số công cụ nhưng còn phụ thuộc cách cung cấp dữ liệu, chương trình nhận và các lớp giám sát.
3. **Lệnh trợ giúp/chẩn đoán:** chương trình con có thể in toàn bộ cấu hình khi được yêu cầu `--verbose` hoặc khi thất bại. Chỉ bật debug sau khi đã hiểu dữ liệu mà nó ghi.
4. **Thông báo lỗi:** một số thư viện kèm request URL, header hoặc connection string vào exception. Không log nguyên exception khi chưa kiểm tra dữ liệu của nó.
5. **Chuyển tiếp vào nhiều process:** tiến trình không cần bí mật nhưng vẫn nhận environment sẽ mở rộng bề mặt rò rỉ.

**Nguyên tắc xuyên suốt:** bảo vệ ở **toàn bộ đường đi**, từ hệ thống cấp secret, launcher, shell, chương trình chính đến công cụ phụ trợ và log. Một bước đầu vào an toàn không bảo đảm các bước sau cũng an toàn.

## 14. Cách xử lý khi nghi bí mật đã lọt vào log

Nếu log, artifact hoặc bản ghi chẩn đoán đã chứa credential thật:

1. **Thu hồi hoặc rotation** credential tại hệ thống phát hành; đừng chờ việc dọn log hoàn tất mới thu hồi.
2. Xác định phạm vi tiếp xúc: log nào, artifact nào, bản sao nào, ai có quyền truy cập và thời gian giữ lại.
3. Hạn chế truy cập và xử lý bản sao theo quy trình của hệ thống quản lý log; nhớ rằng có thể có log được sao chép hoặc backup.
4. Tìm nguyên nhân: dòng debug, cấu hình trace, đối số command-line, exception, header hoặc bước trung gian.
5. Sửa nơi tạo dữ liệu, thêm kiểm tra hồi quy để bảo đảm nhánh lỗi và nhánh debug không in credential.
6. Xác nhận secret mới được cấp theo quyền tối thiểu và ứng dụng đã nạp giá trị mới.

**Không** đưa lại giá trị đã lộ vào ticket, chat, bình luận mã nguồn hoặc đoạn tái hiện lỗi để giải thích sự cố. Có thể mô tả bằng tên biến, hệ thống bị ảnh hưởng, thời điểm, mã lỗi và trạng thái thu hồi, không cần tiết lộ giá trị.

## 15. Những lỗi thường gặp và cách sửa

### 15.1. “Không gọi echo thì secret không thể lộ”

Sai. Trace, argv, lỗi thư viện, URL, dump environment và hệ thống quan sát cũng có thể ghi giá trị. Kiểm tra toàn bộ luồng thực thi và cách công cụ con ghi log.

### 15.2. “Dùng environment chắc chắn an toàn hơn mọi cách khác”

Environment có thể tiện để truyền cấu hình, nhưng không được mã hóa mặc định và có thể được con kế thừa. Chọn phương thức theo mối đe dọa, chức năng công cụ và môi trường triển khai.

### 15.3. “CI đã mask secret, có thể in cho dễ debug”

Masking của CI có giới hạn, đặc biệt khi secret bị biến đổi, cắt chuỗi, encode hoặc xuất qua công cụ khác. Không phụ thuộc masking làm cơ chế bảo vệ chính. Tạo log từ giá trị đã được phép hiển thị.

### 15.4. “Ghi 4 ký tự cuối của token luôn vô hại”

Không luôn đúng. Một phần giá trị có thể nhạy cảm, dễ liên kết với tài khoản hoặc hỗ trợ đoán chuỗi. Chỉ dùng metadata đã được xem xét theo chính sách bảo mật và thật sự cần vận hành.

### 15.5. “Xóa biến môi trường là đã thu hồi token”

`unset` hoặc xóa environment chỉ ảnh hưởng process/phiên tương ứng. Nó không thu hồi token tại dịch vụ, không xóa giá trị đã lưu trong process khác hay log cũ. Thu hồi tại nguồn cấp mới là bước xử lý khi lộ.

### 15.6. “File .env có trong .gitignore nghĩa là bí mật không thể xuất hiện trong Git”

File có thể đã được commit trước khi ignore, xuất hiện trong artifact, backup hoặc bị chép riêng. Kiểm soát quyền, cách triển khai và kiểm tra lịch sử nếu phát hiện credential lộ.

### 15.7. “Nếu biến trống, nên in biến đó để kiểm tra”

Hãy in **tên trường và kết quả validation**, ví dụ `APP_API_TOKEN is missing or empty`, thay vì in giá trị. Với trường không bí mật, kiểm tra whitelist/định dạng trước khi ghi.

### 15.8. “PowerShell gọi script bằng & là đã cô lập environment”

Không. Call operator `&` có thể chạy script trong child scope của **cùng process PowerShell**; `$env:NAME` vẫn thuộc environment chung của process. Muốn cách ly ở ranh giới process, phải khởi chạy process riêng hoặc có cơ chế cô lập tương đương.

## 16. Checklist trước khi vận hành

| Điều cần kiểm tra | Câu hỏi tự rà soát |
|---|---|
| **Phân loại dữ liệu** | Biến nào là cấu hình thường, biến nào chứa credential hoặc dữ liệu nhạy cảm? |
| **Nguồn cấp** | Bí mật có đến từ nơi quản lý được phân quyền và có vòng đời không? |
| **Kênh truyền** | Ứng dụng nhận qua environment, API, file, stdin hay argv? Có kênh an toàn hơn mà nó hỗ trợ không? |
| **Ranh giới process** | Có tiến trình phụ nào vô tình kế thừa bí mật không? |
| **Command history** | Có credential thật được gõ vào lệnh hoặc được lưu trong script không? |
| **Log/trace** | Mọi stdout, stderr, verbose, debug, transcript và error path đã được xem xét? |
| **Giá trị xuất ra** | Có thể thay giá trị bằng thông báo “present/missing/invalid” đã kiểm soát không? |
| **File/artifact** | Có config chứa secret trong repository, build artifact, backup, log hay thư mục công khai không? |
| **Vòng đời** | Biết cách thu hồi, thay secret và nạp lại vào workload khi cần không? |
| **Kiểm chứng** | Đã thử cả cấu hình hợp lệ, thiếu token và sai mode bằng **giá trị giả** chưa? |

## 17. Câu hỏi tự kiểm tra và đáp án

**Câu hỏi:**

1. Vì sao `export APP_API_TOKEN` không tự bảo vệ bí mật khỏi mọi công cụ quan sát process?
2. Một tiến trình con đang chạy có tự nhận giá trị environment mới sau khi shell cha sửa biến không?
3. Vì sao dùng `printf '%s\n' "$APP_API_TOKEN"` trong debug có rủi ro?
4. Quoting một token đặt trong tham số chương trình có xóa rủi ro lộ qua argv không?
5. Khi cần kiểm tra biến bí mật đã được cấp, log thông tin gì là tối thiểu hơn so với in giá trị?
6. Vì sao `set -x` có thể làm lộ bí mật ngay cả khi script không có lệnh in trực tiếp token?
7. `Get-ChildItem Env:` và `Start-Transcript` có thể gây rủi ro gì khi chạy PowerShell?
8. Khi nào dùng secret manager hoặc danh tính workload tốt hơn duy trì token tĩnh trong file cấu hình?
9. Dot-source file `.env` có tương đương “đọc dữ liệu cấu hình” một cách thụ động không?
10. Nếu token đã xuất hiện trong log, việc xóa biến từ terminal có đủ để xử lý không?
11. Vì sao phải kiểm tra cả nhánh lỗi và nhánh debug, không chỉ đường đi thành công?
12. Bash và PowerShell khác nhau thế nào trong cú pháp đọc biến môi trường?

**Đáp án ngắn:**

1. Export đánh dấu truyền environment cho process con; giá trị vẫn nằm trong trạng thái process và có thể được quan sát tùy quyền, công cụ và nền tảng.
2. Không tự động; tiến trình con thường nhận environment lúc khởi chạy.
3. Nó tạo output chứa bí mật, có thể bị thu thập vào terminal log, CI log hoặc bản ghi hỗ trợ.
4. Không; quoting chỉ giữ một đối số đúng nguyên vẹn, không biến đối số thành bí mật được bảo vệ.
5. Trạng thái `present`, `missing` hoặc mã lỗi đã chuẩn hóa, nếu mức tiết lộ này được cho phép.
6. Trace có thể in lệnh sau khi mở rộng giá trị biến.
7. Có thể hiển thị/lưu giá trị environment và nội dung phiên vào bản ghi kéo dài vòng đời rủi ro.
8. Khi cần quản lý quyền, rotation, audit, hết hạn hoặc hạn chế token dài hạn được chia sẻ.
9. Không. Dot-sourcing thực thi nội dung file như lệnh shell; dotenv có thể có cú pháp parser riêng và chứa mã không đáng tin.
10. Không. Cần thu hồi/thay token ở nguồn và xử lý phạm vi log/bản sao đã lộ.
11. Secret có thể bị in do lỗi, exception hoặc verbose/trace chỉ kích hoạt trong nhánh bất thường.
12. Bash/POSIX thường dùng `"$NAME"` cho biến shell đã nhận từ environment; PowerShell dùng `$env:NAME`.

**Tiêu chí đạt:** bạn có thể thiết kế một script nhận `APP_MODE` và `APP_API_TOKEN`, log được trạng thái hợp lệ/không hợp lệ mà không hiển thị token ở cả nhánh thành công, thất bại và debug; giải thích được rủi ro của argv/environment/log; và mô tả được nơi cấp, phạm vi quyền, vòng đời và cách thu hồi bí mật. Đây là nền tảng để tự động hóa bằng Bash/PowerShell mà vẫn có khả năng chẩn đoán lỗi và kiểm soát dữ liệu nhạy cảm.
