# Truyền bí mật qua kênh phù hợp mà không lưu vào đầu ra job

Trong module **DEVSECOPS_PIPELINE_SECURITY**, secret thường phải đi qua nhiều bước để pipeline có thể truy cập repository, tải dependency riêng tư, gửi báo cáo, ký artifact hoặc triển khai phần mềm. Rủi ro xuất hiện khi giá trị bí mật bị truyền qua kênh không phù hợp hoặc bị ghi vào đầu ra của job như log, output, artifact, cache, file báo cáo hay image build.

Mục tiêu không chỉ là che secret trên giao diện. Pipeline cần kiểm soát nơi secret được lấy, danh tính nào được phép nhận, thời gian secret tồn tại trong tiến trình, cách truyền tới công cụ đích và những nơi dữ liệu có thể bị lưu lại. Khi có thể, hãy dùng workload identity và credential ngắn hạn để không phải truyền secret tĩnh. Khi vẫn cần secret, chỉ đưa nó vào đúng job và đúng bước, qua kênh phù hợp với công cụ, rồi ngăn nó đi vào bất kỳ đầu ra hoặc dữ liệu trung gian nào.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt secret value, secret reference và metadata không nhạy cảm.
- Chọn kênh truyền phù hợp như secret manager, secret store của CI, biến môi trường có phạm vi hẹp, file tạm được bảo vệ hoặc standard input.
- Nhận diện các đường rò rỉ qua log, command line, job output, artifact, cache, file môi trường, báo cáo và container layer.
- Cấu hình pipeline để secret chỉ xuất hiện trong job/bước cần thiết và không được chuyển tiếp dưới dạng giá trị thô.
- Xác minh secret không xuất hiện trong đầu ra, đồng thời kiểm soát masking, debug và quyền truy cập runner.
- Xử lý, thu hồi và xoay vòng credential khi nghi ngờ secret đã bị ghi ra ngoài.

## 1. Secret value, reference và metadata

Secret là dữ liệu xác thực hoặc dữ liệu mật có thể cấp quyền truy cập hay cho phép thực hiện hành động được bảo vệ. Ví dụ gồm API token, mật khẩu, SSH private key, deploy key, certificate private key, webhook signing secret, cloud credential và khóa mã hóa.

Khi thiết kế luồng dữ liệu, cần phân biệt ba loại thông tin:

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Secret value | Token thực tế, mật khẩu, private key hoặc nội dung certificate kèm private key | Chỉ lấy khi cần, giới hạn người nhận và không ghi vào output/log/artifact/cache. |
| Secret reference | Tên secret trong vault, ID của credential hoặc tên biến được quản lý | Có thể truyền giữa job nếu không tự nó tiết lộ bí mật; job nhận dùng identity riêng để lấy giá trị. |
| Metadata | Owner, mục đích, ngày hết hạn, scope, phiên bản, trạng thái xoay vòng | Có thể ghi vào inventory/audit theo chính sách, không kèm giá trị secret. |

Ví dụ, job build có thể xuất ra `credential_ref=registry-read-service-api` để job tiếp theo biết cần lấy credential nào. Job tiếp theo dùng workload identity của chính nó để truy vấn secret manager. Cách này tránh truyền raw token qua job output. Cần bảo đảm reference không phải là bearer credential và người nhận vẫn phải được xác thực, phân quyền tại secret manager.

Một secret đã được mã hóa hoặc mã hóa Base64 vẫn là secret nếu có thể giải mã để lấy giá trị gốc. Đổi định dạng, chia nhỏ hoặc mã hóa không làm dữ liệu trở thành an toàn để ghi vào log hay artifact.

## 2. Xác định kênh truyền theo nhu cầu

Kênh truyền cần phù hợp với cách công cụ nhận credential và vòng đời của job. Không có một cơ chế duy nhất phù hợp cho mọi secret.

| Kênh | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Workload identity/OIDC | Job cần truy cập cloud, registry hoặc dịch vụ hỗ trợ federation | Ràng buộc issuer, audience, repository, workflow, ref và environment; credential ngắn hạn và scope hẹp. |
| Secret manager/CI secret store | Secret tĩnh vẫn cần được lưu và cấp cho job | Quyền đọc theo job/environment, owner, rotation, audit và thời hạn. |
| Biến môi trường theo step/job | Công cụ hỗ trợ đọc credential từ environment | Giới hạn phạm vi; tiến trình con có thể kế thừa; tránh dump environment hoặc bật shell trace. |
| File tạm hoặc file mount | Công cụ cần certificate, key, config hoặc dữ liệu nhiều dòng | Quyền file chặt, thư mục tạm riêng, không upload/cache; xóa sau khi dùng và ưu tiên bộ nhớ tạm khi có thể. |
| Standard input (stdin) | Công cụ hỗ trợ nhận secret qua stdin | Không đưa secret vào argument; tắt trace; bảo đảm công cụ không echo hoặc lưu stdin. |
| Agent/sidecar hoặc secret CSI mount | Workload chạy trong môi trường có agent hoặc orchestration hỗ trợ | Phân quyền identity, mount chỉ đọc, giới hạn process/container và audit truy cập. |

Ưu tiên cơ chế không cần secret tĩnh. Nếu job cần gọi cloud API, OIDC federation thường phù hợp hơn lưu access key dài hạn. Nếu công cụ cần private key để ký, ưu tiên dịch vụ ký từ xa nhận digest và trả chữ ký; không tải khóa riêng xuống runner nếu không cần.

### Câu hỏi chọn kênh

Trước khi cấu hình, hãy trả lời:

1. Công cụ cần secret dưới dạng nào: environment, file, stdin hay API call?
2. Job có thể nhận credential ngắn hạn thay cho secret tĩnh không?
3. Những tiến trình nào trong job có thể đọc secret sau khi được cấp?
4. Runner có phải máy dùng một lần hay có workspace/cache tồn tại lâu dài?
5. Secret có thể xuất hiện trong command line, log, exception, core dump hoặc báo cáo không?
6. Job có thực sự cần giá trị secret hay chỉ cần một reference để lấy quyền tại thời điểm sử dụng?

Nếu không xác định được nơi secret có thể đi qua, chưa nên cấp secret cho job đó.

## 3. Lấy secret từ nguồn quản lý tập trung

Secret nên được quản lý trong secret manager hoặc kho secret được nền tảng CI tích hợp. Không commit secret vào Git, không đặt trực tiếp trong YAML workflow, Dockerfile, script, file cấu hình mẫu hoặc biến pipeline dạng văn bản thông thường.

Một secret manager phù hợp cần hỗ trợ:

- Xác thực danh tính người dùng/workload và phân quyền đọc theo secret hoặc nhóm secret.
- Phân tách môi trường development, test, staging và production.
- Versioning, rotation, revoke và lịch sử truy cập.
- Audit ai hoặc workload nào đã đọc secret, thời điểm và mục đích.
- Credential ngắn hạn hoặc dynamic secret khi hệ thống đích hỗ trợ.
- Chính sách owner, ngày hết hạn và cảnh báo secret không được xoay vòng.

Không dùng một secret chung cho mọi job chỉ vì nó đã có sẵn trong CI settings. Job đọc dependency riêng tư có thể cần token chỉ đọc registry; job publish cần token ghi package; job deploy cần danh tính riêng cho environment. Tách secret theo nhiệm vụ giúp giới hạn ảnh hưởng nếu một job bị xâm nhập.

### Lấy secret đúng thời điểm

Không nạp toàn bộ secret vào đầu workflow. Hãy lấy secret ngay trước thao tác cần dùng và giữ trong phạm vi nhỏ nhất có thể. Nếu job có nhiều step, chỉ step cần credential mới nhận biến hoặc file tương ứng. Sau thao tác, bỏ tham chiếu, xóa file tạm và kết thúc tiến trình sử dụng secret.

Với job chạy nhiều tác vụ độc lập, cân nhắc tách thành job riêng để credential không còn hiện diện trong môi trường của các bước khác. Đặc biệt, không để một job vừa parse dữ liệu không tin cậy, vừa nhận khóa ký hoặc credential production.

## 4. Giới hạn phạm vi secret theo job và step

Secret chỉ nên được cấp cho danh tính và công việc cần nó. Hạn chế khai báo ở cấp workflow hoặc environment rộng nếu nhiều job không cần truy cập.

Các nguyên tắc:

- Không truyền secret cho job xử lý pull request từ fork hoặc mã chưa được tin cậy.
- Chỉ cấp secret production cho job đã qua điều kiện review, security gate và environment approval.
- Dùng token có scope đọc/ghi đúng tài nguyên; không dùng PAT cá nhân hoặc token quản trị cho toàn pipeline.
- Dùng secret riêng theo môi trường và service; không tái sử dụng mật khẩu giữa staging và production.
- Tránh truyền toàn bộ secret của caller sang reusable workflow; truyền từng secret cần thiết.
- Giới hạn secret theo step nếu nền tảng hỗ trợ; không đặt biến ở phạm vi rộng hơn nhu cầu.
- Không đưa secret vào job output, workflow output, environment file hoặc artifact để job khác dùng.
- Nếu job sau cần cùng quyền, hãy để job đó xác thực độc lập và lấy secret/reference từ secret manager.

### Ví dụ GitHub Actions: cấp secret ở đúng step

Ví dụ sau minh họa một bước gửi báo cáo bằng token chỉ có quyền gửi báo cáo. Công cụ `report-client` giả định hỗ trợ đọc token từ environment hoặc stdin; cần dùng cơ chế được công cụ thực tế hỗ trợ:

```yaml
permissions: {}

jobs:
  publish_report:
    runs-on: ubuntu-latest
    steps:
      - name: Upload report
        env:
          REPORT_TOKEN: ${{ secrets.REPORTING_API_TOKEN }}
        run: |
          set +x
          test -n "$REPORT_TOKEN"
          printf '%s' "$REPORT_TOKEN" | ./trusted-tools/report-client --token-stdin
```

Trong ví dụ, token chỉ được đưa vào step cần dùng và được chuyển qua stdin thay vì argument dòng lệnh. Không bật `set -x`, `ACTIONS_STEP_DEBUG` hoặc chế độ verbose có thể in environment. Công cụ phải được pin hoặc cung cấp từ image đã quản lý, không lấy từ mã pull request chưa tin cậy. `test -n` chỉ kiểm tra biến có giá trị; không in giá trị ra log.

Nếu công cụ chỉ nhận environment variable, có thể dùng biến ở phạm vi step như trên, nhưng cần hiểu rằng tiến trình con của step có thể kế thừa biến đó. Hãy giữ step ngắn, không chạy script hoặc action bên thứ ba không cần thiết trong cùng step và dùng runner cách ly.

## 5. Vì sao không được lưu secret vào đầu ra job

Đầu ra của job thường được lưu lâu hơn tiến trình đã tạo ra nó. Log có thể được giữ nhiều tháng; artifact có thể tải xuống; cache có thể được dùng lại trong lần chạy sau; job output có thể được truyền sang workflow khác; image có thể được đẩy lên registry. Nếu secret xuất hiện ở bất kỳ nơi nào, việc kết thúc job không làm nó biến mất.

Các kênh không được chứa secret value:

| Kênh đầu ra | Ví dụ rò rỉ | Biện pháp phòng ngừa |
|---|---|---|
| Console log | `echo $TOKEN`, lỗi HTTP in header, debug trace | Không in secret; tắt trace/verbose; lọc dữ liệu lỗi trước khi log. |
| Command line/process arguments | `curl --token "$TOKEN"` hoặc `tool --password=...` | Dùng stdin, file mount hoặc API hỗ trợ secret channel; tránh đưa giá trị vào argv. |
| Job/workflow output | Ghi token vào `GITHUB_OUTPUT`, dotenv report hoặc output variable | Chỉ truyền reference/ID không nhạy cảm; job sau tự lấy secret. |
| Environment file | Ghi token vào `GITHUB_ENV`, `.env` hoặc file export chung | Không dùng file môi trường để vận chuyển secret giữa step/job. |
| Artifact/report | Upload `.env`, config, crash dump, test report có token | Allowlist đường dẫn; lọc và kiểm tra nội dung trước upload. |
| Cache | Cache thư mục chứa credential, config registry hoặc home directory | Không cache secret; tách cache theo trust boundary; kiểm tra path. |
| Container image/layer | Đưa secret vào Docker `ARG`, `ENV` hoặc copy file key vào image | Dùng BuildKit secret mount hoặc lấy credential runtime; không bake secret vào image. |
| Workspace/temp file | Ghi token ra file trong thư mục được upload hoặc giữ lại trên runner | Dùng file tạm riêng, quyền chặt, không upload/cache và dọn dẹp. |
| Job summary/notification | Chèn token vào Markdown, link query hoặc nội dung thông báo | Chỉ gửi trạng thái và reference đã lọc; không đưa raw response nhạy cảm. |
| Test/exception output | Framework in toàn bộ request, config hoặc environment khi lỗi | Tắt dump nhạy cảm; dùng reporter đã cấu hình redaction. |

Một secret được ghi ra đầu ra có thể bị đọc bởi người có quyền xem log/artifact nhưng không được phép truy cập secret manager. Vì vậy, quyền xem log và artifact cũng cần được xem như một phần của kiểm soát secret.

## 6. Masking không thay thế kiểm soát luồng dữ liệu

Nền tảng CI thường hỗ trợ masking hoặc redaction giá trị secret trong log. Đây là lớp giảm rủi ro hữu ích, nhưng không phải bảo đảm rằng secret sẽ không bị lộ.

Masking có thể thất bại khi:

- Secret được biến đổi, encode, decode, nén, chia nhỏ hoặc nối với chuỗi khác.
- Công cụ ghi secret theo từng phần hoặc theo định dạng khác với giá trị đã đăng ký.
- Secret xuất hiện trong URL, stack trace, file artifact, cache hoặc metadata không đi qua bộ lọc log.
- Một action ghi dữ liệu vào nơi khác thay vì console log.
- Debug trace hiển thị lệnh đã mở rộng biến trước khi masking áp dụng.

Vì vậy:

- Không chủ động in secret với giả định nền tảng sẽ che nó.
- Không dùng masking làm lý do để đưa secret vào job output hoặc artifact.
- Nếu tạo token dẫn xuất hoặc secret mới trong runtime, đăng ký masking khi nền tảng yêu cầu nhưng vẫn giữ nguyên nguyên tắc không ghi giá trị ra output.
- Tắt shell trace, debug logging và request/response dump trong bước có secret.
- Kiểm tra log, artifact và cache trong thử nghiệm để xác nhận không có dữ liệu bí mật.

Khi phát hiện secret đã xuất hiện trong log hoặc artifact, hãy coi credential đó là bị lộ. Masking sau khi sự kiện xảy ra không thu hồi bản sao đã được tải xuống hoặc lưu ở hệ thống khác.

## 7. Tránh lộ secret qua shell và command line

Shell có thể vô tình ghi giá trị secret ra log hoặc làm nó xuất hiện trong process arguments. Các lỗi thường gặp gồm:

- Bật `set -x` trong Bash hoặc PowerShell transcription/debug trace khi có secret.
- Dùng `echo`, `Write-Host`, `printenv`, `env` hoặc dump toàn bộ cấu hình.
- Nội suy secret vào lệnh CLI như `tool --password="$PASSWORD"`.
- Đưa secret vào URL query string, nơi có thể bị lưu trong proxy log, shell history hoặc error report.
- Ghi secret vào file cấu hình rồi upload thư mục làm artifact.
- Dùng lệnh `set` hoặc debug command hiển thị biến môi trường.

Ưu tiên API/SDK có cơ chế nhận credential qua environment, stdin hoặc file descriptor. Nếu bắt buộc phải dùng CLI, kiểm tra tài liệu của công cụ để chọn kênh truyền an toàn; không giả định mọi tùy chọn `--password-stdin` hoặc tương tự đều có sẵn.

### Mẫu shell tối thiểu

```bash
set +x
umask 077

if [ -z "${SERVICE_TOKEN:-}" ]; then
  echo "Required credential is unavailable" >&2
  exit 1
fi

printf '%s' "$SERVICE_TOKEN" | ./trusted-tools/service-client --credential-stdin
unset SERVICE_TOKEN
```

Mẫu này không in giá trị token; nó chỉ ghi thông báo chung nếu biến thiếu. Công cụ giả định hỗ trợ stdin. `unset` giảm thời gian biến còn trong shell hiện tại nhưng không xóa bản sao đã được tiến trình con đọc hoặc bản sao trong bộ nhớ. Runner cần được cách ly và kết thúc sau job nhạy cảm.

Tránh ghép secret vào chuỗi lệnh ngay cả khi log masking đang bật. Trên một số hệ điều hành, người có quyền phù hợp hoặc tiến trình cùng tài khoản có thể quan sát command line hay environment của tiến trình đang chạy.

## 8. Dùng file tạm cho certificate và secret nhiều dòng

Một số công cụ cần file certificate, private key hoặc cấu hình nhiều dòng. Khi không thể dùng secret manager agent hoặc file mount trực tiếp, có thể tạo file tạm trong thư mục được bảo vệ.

Các nguyên tắc:

- Dùng thư mục tạm riêng cho job, không dùng workspace source hoặc thư mục artifact.
- Đặt quyền file tối thiểu ngay khi tạo; trên Unix có thể dùng `umask 077` và mode `0600`.
- Không đặt file trong thư mục được cache, upload artifact hoặc đưa vào Docker build context.
- Chỉ tiến trình cần thiết được đọc file; tránh chia sẻ runner giữa job có mức độ tin cậy khác nhau.
- Xóa file trong cleanup ngay sau khi dùng; dùng runner dùng một lần để loại bỏ trạng thái còn sót.
- Với private key có giá trị cao, ưu tiên dịch vụ ký từ xa hoặc hardware-backed key thay vì ghi key thô xuống runner.

Ví dụ Bash minh họa file tạm cho một công cụ cần certificate:

```bash
set +x
umask 077
CERT_FILE="$(mktemp "${RUNNER_TEMP:-/tmp}/client-cert.XXXXXX")"
trap 'rm -f "$CERT_FILE"' EXIT

printf '%s' "$CLIENT_CERTIFICATE" > "$CERT_FILE"
./trusted-tools/client --certificate-file "$CERT_FILE"
unset CLIENT_CERTIFICATE
```

Ví dụ chỉ phù hợp khi `RUNNER_TEMP` nằm trên vùng lưu trữ tạm được bảo vệ và không bị upload hoặc cache. Xóa file không bảo đảm xóa vật lý trên mọi loại filesystem hoặc ổ đĩa; runner dùng một lần và mã hóa storage là biện pháp bổ sung. Không dùng mẫu này để ghi private key production nếu dịch vụ ký từ xa có thể đáp ứng nhu cầu.

## 9. Không truyền secret giữa job bằng output hoặc artifact

Job output và artifact được thiết kế để trao đổi dữ liệu giữa các bước, không phải làm kênh vận chuyển credential. Không ghi raw secret vào:

- `GITHUB_OUTPUT`, `GITHUB_ENV` hoặc job outputs.
- GitLab dotenv report hoặc artifact dạng `.env`.
- Jenkins stash/archive hoặc build parameters.
- Azure DevOps logging command để tạo output variable.
- Pipeline artifact, cache, release asset hoặc file cấu hình build.

Nền tảng có thể chặn hoặc redaction một số secret output, nhưng hành vi này không phải kênh truyền được bảo đảm và có thể thay đổi theo nền tảng. Đừng dựa vào việc output “đã bị che” để truyền secret.

### Cách truyền đúng giữa các job

Nếu job B cần cùng một credential mà job A đã dùng, hãy để job B xác thực riêng:

1. Job A chỉ xuất một reference không nhạy cảm hoặc metadata cần thiết.
2. Job B nhận danh tính riêng qua OIDC/service identity.
3. Job B yêu cầu secret manager cấp credential với scope và thời hạn phù hợp.
4. Secret chỉ tồn tại trong step cần dùng của job B.
5. Audit ghi nhận lần truy cập mới, không ghi giá trị secret.

Nếu nền tảng không hỗ trợ cấp credential trực tiếp, hãy dùng secret store tích hợp và quyền truy cập riêng cho từng job. Không chuyển raw token qua artifact chỉ vì hai job chạy trên runner khác nhau.

## 10. GitHub Actions: các điểm cần tránh

Trong GitHub Actions, một số cơ chế thường bị dùng nhầm làm kênh truyền secret:

| Cơ chế | Công dụng | Cách dùng an toàn với secret |
|---|---|---|
| `secrets` context | Đọc secret đã cấu hình trong repository, organization hoặc environment | Tham chiếu ở đúng job/step cần dùng; không ghi giá trị vào output. |
| `env` | Truyền biến môi trường cho workflow/job/step | Ưu tiên phạm vi step; nhớ rằng tiến trình con có thể kế thừa biến. |
| `GITHUB_ENV` | Đặt biến môi trường cho các step tiếp theo trong cùng job | Không dùng để chuyển secret giữa step hoặc job; tránh ghi secret vào file này. |
| `GITHUB_OUTPUT` | Tạo step/job output | Chỉ xuất metadata/reference không nhạy cảm. |
| Artifact | Lưu và chuyển file giữa job | Không upload file chứa secret, `.env`, private key hoặc config credential. |
| Cache | Tái sử dụng dữ liệu giữa các lần chạy | Không cache secret, thư mục home có credential hoặc file cấu hình registry riêng tư. |
| Mask command | Thêm giá trị cần che trong log | Chỉ là lớp giảm rủi ro cho log, không làm secret an toàn để lưu ở nơi khác. |

### Ví dụ không an toàn

```yaml
- name: Expose token to later job
  run: echo "token=${{ secrets.DEPLOY_TOKEN }}" >> "$GITHUB_OUTPUT"
```

Đoạn này đưa giá trị bí mật vào cơ chế output của step. Không sử dụng output để truyền credential.

### Ví dụ an toàn hơn

```yaml
jobs:
  request_deploy:
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request short-lived deployment credential
        run: ./trusted-tools/request-deploy-identity
```

Ví dụ này chỉ minh họa ý tưởng federation: job nhận credential ngắn hạn từ dịch vụ đích thông qua OIDC, không ghi credential vào output. Trust policy phía dịch vụ đích phải ràng buộc đúng repository, workflow, ref và environment. Nếu hệ thống đích không hỗ trợ federation, dùng secret manager với quyền đọc riêng cho job.

## 11. GitLab CI, Jenkins và nền tảng khác

Tên tính năng khác nhau giữa các nền tảng, nhưng nguyên tắc không đổi: secret phải đi qua cơ chế secret được bảo vệ, có scope hẹp và không được ghi vào output.

### GitLab CI/CD

- Dùng CI/CD variables được đánh dấu masked/protected khi phù hợp và giới hạn theo environment.
- Ưu tiên external secrets integration để job lấy secret từ vault bằng identity được cấp.
- File-type variable có thể phù hợp với certificate/config cần file; kiểm soát quyền file và không upload vào artifact.
- Không đưa secret vào `artifacts:reports:dotenv`, job artifacts, cache hoặc `CI_DEBUG_TRACE` output.
- Không cấp protected variable cho pipeline từ fork hoặc ref không được bảo vệ.
- Dùng token/job identity có scope tối thiểu và kiểm soát quyền đọc secret theo project/environment.

Masking không thay thế kiểm soát dữ liệu. Nếu job bật debug trace hoặc script in biến, secret có thể xuất hiện dưới dạng đã biến đổi hoặc lọt qua nơi không được mask.

### Jenkins

- Dùng Credentials Store và `withCredentials` để giới hạn thời gian credential được bind vào block cần thiết.
- Tránh Groovy interpolation trực tiếp secret vào command string; dùng shell script với quoting phù hợp và biến môi trường do binding cung cấp.
- Tắt `set -x` và không bật shell tracing trong block có credential.
- Không lưu secret trong build parameter, stash, archived artifact, workspace dùng chung hoặc console log.
- Dùng agent riêng hoặc workspace cách ly cho job nhạy cảm; dọn credential file sau khi dùng.
- Kiểm soát quyền truy cập Jenkins controller, credential domain và plugin có thể đọc credential.

### Azure DevOps và dịch vụ CI khác

- Dùng secret variable/variable group, secure file hoặc service connection được quản lý; giới hạn quyền pipeline được phép sử dụng.
- Map secret vào environment của đúng task thay vì ghi ra logging command hoặc output variable.
- Không dùng `##vso[task.setvariable ...]` để xuất giá trị secret sang bước khác như một kênh vận chuyển.
- Ưu tiên workload federation/service connection không dùng secret dài hạn khi dịch vụ đích hỗ trợ.
- Bảo vệ pipeline YAML, environment approval, variable group và quyền sửa service connection.

Trước khi áp dụng ví dụ theo nền tảng, hãy kiểm tra tài liệu hiện hành vì tên thuộc tính, masking và phạm vi quyền có thể thay đổi theo phiên bản và cấu hình tổ chức.

## 12. Secret trong Docker và quá trình build image

Một lỗi phổ biến là đưa secret vào Docker build argument hoặc environment variable trong Dockerfile. Các giá trị `ARG`/`ENV` có thể xuất hiện trong metadata, lịch sử layer hoặc cấu hình image tùy cách build. Xóa secret ở layer sau không xóa nó khỏi layer trước.

Không dùng mẫu như:

```dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm install
```

Không truyền credential bằng `docker build --build-arg TOKEN=...` nếu có cơ chế secret mount phù hợp.

Với BuildKit, có thể dùng secret mount để cung cấp file cấu hình chỉ trong bước build cần nó:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true npm ci
COPY . .
RUN npm run build
```

Ví dụ build:

```bash
docker build --secret id=npmrc,src="$NPMRC_FILE" -t service-api:build .
```

Secret mount không tự bảo vệ nếu lệnh build sao chép nội dung file ra layer, in token vào log hoặc ghi vào cache ngoài kiểm soát. Build process và dependency cài đặt vẫn có thể đọc secret trong thời gian mount. Vì vậy, chỉ cấp credential đọc package cần thiết, không dùng token publish/production, kiểm soát script cài đặt và kiểm tra image/layer sau build.

### Build context và cache

- Thêm `.env`, private key, credential file và thư mục tạm vào `.dockerignore`.
- Không `COPY` secret vào image rồi xóa ở lệnh sau.
- Không đưa secret vào label, image metadata hoặc build log.
- Giới hạn quyền đọc build cache; cache có thể chứa dữ liệu trung gian nhạy cảm.
- Dùng token chỉ đọc dependency, scope đúng registry/namespace và hết hạn ngắn.
- Kiểm tra image history, layer và file system sau build bằng công cụ phù hợp.

## 13. Truyền private key, certificate và dữ liệu nhạy cảm

Private key có giá trị cao vì người sở hữu có thể ký, giải mã hoặc xác thực thay mặt hệ thống. Nếu có thể, không đưa private key thô vào runner.

Các lựa chọn ưu tiên:

1. Dùng dịch vụ ký từ xa hoặc HSM/KMS để runner gửi digest và nhận chữ ký.
2. Dùng workload identity để yêu cầu dịch vụ thực hiện thao tác với policy giới hạn.
3. Nếu bắt buộc phải tải key, chỉ cấp cho job ký đã được xác minh, dùng file mount/secret file được bảo vệ và hủy môi trường sau khi dùng.
4. Không đưa private key vào artifact, cache, image, workspace dùng chung hoặc output.
5. Theo dõi key version, owner, quyền sử dụng, rotation và audit request ký.

Certificate công khai có thể không phải secret, nhưng private key đi kèm vẫn là bí mật. Cũng cần phân biệt file cấu hình chứa endpoint/username với file chứa token/password; không gắn nhãn “config” rồi bỏ qua phân loại dữ liệu.

## 14. Kiểm soát log, artifact và dữ liệu chẩn đoán

Rò rỉ thường xảy ra không phải ở bước cấp secret mà ở bước xử lý lỗi. Một HTTP client có thể ghi request header; test framework có thể dump biến môi trường; công cụ build có thể in cấu hình registry; crash dump có thể chứa bộ nhớ tiến trình.

Trước khi upload log hoặc artifact:

- Xác định file nào được phép upload bằng allowlist đường dẫn.
- Loại trừ `.env`, `.npmrc`, `.pypirc`, `.netrc`, SSH directory, cloud config, credential helper và file key.
- Tắt debug/verbose và request/response body khi có secret.
- Dùng reporter đã cấu hình redaction; không tin rằng mọi thư viện đều tự che header.
- Giới hạn người đọc artifact chẩn đoán; áp dụng retention ngắn và audit download.
- Không upload toàn bộ workspace hoặc thư mục home để thuận tiện điều tra.
- Kiểm tra artifact thực tế trong môi trường thử nghiệm trước khi bật upload tự động.

Không gửi secret trong query string. URL thường được ghi lại ở reverse proxy, browser history, access log và telemetry. Dùng header hoặc cơ chế xác thực được công cụ hỗ trợ; vẫn phải tránh log header.

## 15. Xác minh secret không đi vào đầu ra job

Kiểm soát cần được kiểm thử, không chỉ dựa vào review YAML. Một workflow có thể không gọi `echo $TOKEN` nhưng action hoặc công cụ con vẫn có thể ghi token ra log hoặc file.

Các bước xác minh:

1. Dùng secret thử nghiệm không có quyền thật, có marker dễ nhận diện và có thể thu hồi.
2. Chạy job với debug/verbose ở trạng thái cấu hình giống production; xác nhận các chế độ debug không được bật trong job nhạy cảm.
3. Kiểm tra console log, step output, job output, workflow output và job summary.
4. Kiểm tra artifact, report, cache, Docker image/layer, workspace và file tạm.
5. Tìm cả giá trị gốc và các dạng biến đổi phổ biến trong dữ liệu thử nghiệm; không in giá trị thật để debug.
6. Xác minh job khác không thể đọc secret qua output hoặc artifact.
7. Kiểm tra quyền của người dùng có thể tải log/artifact và thời hạn lưu.
8. Lưu kết quả kiểm thử, run ID, commit SHA và cấu hình liên quan mà không lưu secret value.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Secret được bind ở một step | Chỉ step đó và tiến trình con cần thiết nhận giá trị. |
| Job cố ghi secret vào `GITHUB_OUTPUT`/dotenv | Policy hoặc kiểm thử phát hiện; thiết kế không sử dụng output làm kênh truyền. |
| Shell trace được bật trong bước nhạy cảm | Kiểm tra cấu hình thất bại hoặc job từ chối chạy; trace không được phép hoạt động. |
| Tool lỗi và tạo request dump | Secret không xuất hiện trong log/exception/artifact. |
| Artifact chứa file `.env` hoặc key | Upload bị loại trừ hoặc bước kiểm tra từ chối. |
| Cache được khôi phục ở job khác | Không có credential trong cache; namespace được phân vùng theo trust boundary. |
| Docker build dùng secret mount | Secret không xuất hiện trong image layer/history hoặc build output. |
| Job kế tiếp cần credential | Job tự xác thực và lấy secret; không nhận raw value qua output. |
| Secret thử nghiệm bị cố tình đưa vào output trong sandbox | Kiểm thử xác định nơi rò rỉ và xác nhận quy trình revoke/rotation hoạt động. |

Kiểm thử phải dùng secret giả hoặc credential thử nghiệm. Không cố tình ghi secret production vào log để xem masking có hoạt động hay không.

## 16. Phản ứng khi secret bị ghi vào output

Khi secret xuất hiện trong log, artifact, cache, image hoặc output, hãy coi giá trị đó đã bị lộ. Xóa dòng log hoặc artifact không bảo đảm mọi bản sao đã biến mất; người dùng, hệ thống lưu trữ hoặc cache có thể đã tải dữ liệu.

Quy trình xử lý:

1. **Containment:** thu hồi hoặc vô hiệu hóa credential ở nguồn cấp; nếu cần, tạm dừng job hoặc pipeline có thể tiếp tục sử dụng nó.
2. **Xác định phạm vi:** tìm run ID, commit SHA, job, secret reference, log/artifact/cache/image và người có quyền truy cập.
3. **Xoay vòng:** tạo credential mới với scope hẹp hơn; cập nhật secret manager và pipeline sau khi xác minh cấu hình.
4. **Điều tra sử dụng:** kiểm tra audit log của dịch vụ đích để phát hiện hành động bất thường kể từ thời điểm rò rỉ.
5. **Xử lý bản sao:** giới hạn quyền truy cập, xóa artifact/cache theo chính sách và yêu cầu nhà cung cấp hỗ trợ nếu log bất biến chứa secret.
6. **Khôi phục:** chạy lại job bằng credential mới, xác minh secret không còn xuất hiện trong đầu ra.
7. **Ngăn tái diễn:** sửa kênh truyền, tắt debug, bổ sung kiểm tra artifact/log và cập nhật quy trình review.

Không chỉ xóa secret khỏi YAML hoặc Git history. Nếu credential đã được sử dụng hoặc có thể bị đọc, cần thu hồi giá trị cũ. Với private key ký, đánh giá các artifact đã ký trong khoảng thời gian nghi ngờ và xử lý theo quy trình quản lý khóa.

## 17. Checklist truyền secret an toàn

- [ ] Đã xác định secret value, reference, owner, mục đích, scope và thời hạn.
- [ ] Ưu tiên OIDC/workload identity hoặc credential ngắn hạn thay cho secret tĩnh.
- [ ] Secret lấy từ secret manager/CI secret store; không commit vào source, YAML, script hoặc Dockerfile.
- [ ] Chỉ job/step cần thiết nhận secret; job từ fork hoặc mã chưa tin cậy không nhận secret nhạy cảm.
- [ ] Token có quyền đúng mục đích: đọc dependency, gửi báo cáo, publish, ký hoặc deploy được tách riêng.
- [ ] Secret không xuất hiện trong command-line arguments, URL query, shell trace hoặc debug log.
- [ ] Không ghi secret vào job/workflow output, `GITHUB_ENV`, dotenv report, artifact, cache hoặc job summary.
- [ ] File secret có quyền truy cập tối thiểu, nằm ngoài workspace/artifact/cache và được dọn sau khi dùng.
- [ ] Docker build dùng secret mount phù hợp; không lưu secret trong `ARG`, `ENV`, layer hoặc image metadata.
- [ ] Masking chỉ là lớp phụ; log, report, exception và artifact được kiểm soát theo luồng dữ liệu.
- [ ] Job tiếp theo tự xác thực và lấy secret bằng identity riêng, không nhận raw value qua output.
- [ ] Có kiểm thử bằng secret giả trên log, output, artifact, cache, image và workspace.
- [ ] Có quy trình revoke/rotation, điều tra audit và xử lý bản sao khi phát hiện rò rỉ.

Nếu một mục chưa đạt, ghi rõ secret reference, job/step, kênh truyền, nơi có thể lưu lại, owner và biện pháp khắc phục. Ưu tiên xử lý secret có quyền ghi source, publish package, ký artifact hoặc deploy production.

## Kết luận

Secret cần được lấy từ nguồn quản lý tập trung hoặc cấp qua workload identity, truyền bằng kênh phù hợp với công cụ và chỉ tồn tại trong phạm vi job/step cần thiết. Không dùng log, command line, job output, environment file, artifact, cache hay container layer làm nơi lưu hoặc chuyển tiếp secret value. Khi job tiếp theo cần credential, hãy để nó xác thực độc lập và lấy secret theo quyền riêng. Kết hợp kiểm thử đầu ra, audit, credential ngắn hạn và quy trình thu hồi sẽ giúp pipeline sử dụng bí mật mà không biến dữ liệu đầu ra của job thành nơi rò rỉ credential.
