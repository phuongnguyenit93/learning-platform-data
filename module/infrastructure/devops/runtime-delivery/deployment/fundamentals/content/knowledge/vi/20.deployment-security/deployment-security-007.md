# Ngăn bí mật xuất hiện trong lệnh, nhật ký và kết quả kiểm tra

Một lần triển khai có thể hoàn tất nhưng vẫn làm lộ credential nếu script in biến môi trường, shell bật debug trace, công cụ ghi toàn bộ request vào log hoặc bài kiểm thử đưa token vào thông báo assertion. Secret thường xuất hiện ở những nơi tưởng như chỉ phục vụ chẩn đoán: command line, lịch sử terminal, log CI/CD, file tạm, ảnh chụp màn hình, test report và artifact được lưu sau pipeline.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bảo vệ secret là một phần của quy trình triển khai. Credential cần được cấp đúng lúc, cho đúng workload, với quyền tối thiểu và thời hạn phù hợp. Script, công cụ và bài kiểm thử phải sử dụng secret mà không đưa giá trị bí mật vào output. Nếu có dấu hiệu rò rỉ, cần coi secret đã bị lộ, thu hồi hoặc xoay vòng và kiểm tra nơi dữ liệu đã được lưu.

Bài này tập trung vào việc ngăn bí mật xuất hiện trong lệnh, nhật ký và kết quả kiểm tra, đồng thời trình bày cách truyền secret an toàn hơn, kiểm soát output, bảo vệ artifact và xử lý sự cố.

## 1. Secret là gì và vì sao phải bảo vệ?

Secret là thông tin mà người hoặc workload không được phép biết rộng rãi nhưng có thể dùng để xác thực, cấp quyền hoặc giải mã dữ liệu. Ví dụ:

- Password và database connection credential.
- API key, access token, refresh token và OAuth client secret.
- Private key, signing key và certificate key material.
- Registry credential và package repository token.
- Cloud access key, service account key và credential của CI runner.
- Encryption key, webhook signing secret và recovery code.
- Credential của tài khoản quản trị hoặc hệ thống bên thứ ba.

Một secret bị lộ có thể cho phép truy cập trái phép, đọc hoặc sửa dữ liệu, phát hành artifact giả, thay đổi cấu hình production hoặc di chuyển ngang sang hệ thống khác.

### Secret khác với cấu hình thông thường

Một số giá trị cấu hình không bí mật, chẳng hạn tên service, region hoặc timeout. Những giá trị như password, token và private key cần được xử lý theo chính sách secret.

Không nên đánh dấu mọi cấu hình là secret nếu không cần thiết, vì điều đó làm tăng độ phức tạp vận hành. Nhưng cũng không nên coi một giá trị là an toàn chỉ vì nó có tên là config. Connection string có thể chứa username/password; URL có thể chứa token; header hoặc query parameter có thể mang credential.

### Phân loại theo mức độ ảnh hưởng

Có thể phân loại secret theo phạm vi quyền:

- **Low-scope credential:** chỉ truy cập một dịch vụ hoặc một môi trường thử nghiệm.
- **Production workload credential:** cho phép ứng dụng truy cập dữ liệu production.
- **Deployment credential:** cho phép thay đổi hạ tầng, image hoặc cấu hình.
- **Privileged credential:** có quyền quản trị rộng hoặc ký/phát hành artifact.

Secret có quyền càng rộng, thời hạn càng dài hoặc khả năng thu hồi càng khó thì mức độ bảo vệ cần càng cao. Tránh dùng một credential dùng chung cho nhiều service và nhiều môi trường.

## 2. Các đường secret có thể rò rỉ

Secret không chỉ bị lộ khi ai đó cố tình in ra màn hình. Nó có thể bị sao chép tự động bởi shell, process manager, logger, test framework hoặc hệ thống lưu artifact.

| Bề mặt | Cách rò rỉ thường gặp | Biện pháp kiểm soát |
|---|---|---|
| Command line | Truyền password/token dưới dạng argument | Dùng workload identity, stdin hoặc file credential được bảo vệ |
| Shell history | Gõ secret trực tiếp vào lệnh | Không nhập secret literal vào command |
| Debug trace | set -x, verbose hoặc transcript in biến | Tắt trace ở vùng nhạy cảm và giới hạn debug output |
| Environment | In toàn bộ environment hoặc dump process | Chỉ cấp biến cần thiết, không dump env |
| CI logs | Echo secret hoặc công cụ in request/header | Masking kết hợp redaction tại nguồn |
| Test output | Assertion, snapshot hoặc fixture chứa token | Dùng fake credential và sanitizer |
| Temporary files | Ghi secret vào file có quyền rộng | Dùng secret mount/file permission hạn chế và cleanup |
| Crash dump | Memory/process dump chứa credential | Kiểm soát dump, quyền truy cập và retention |
| Artifact | Đóng gói .env, config hoặc test report có secret | Exclude file nhạy cảm và scan artifact |
| Screenshot/recording | Chụp terminal hoặc dashboard có secret | Mask UI và kiểm tra trước khi chia sẻ |

### Secret có thể tồn tại lâu hơn thời gian command chạy

CI logs, build artifacts, test reports, cache, shell history và backup có thể được giữ nhiều ngày hoặc nhiều tháng. Xóa dòng log trên giao diện không nhất thiết xóa bản sao trong archive, export hoặc hệ thống downstream.

Vì vậy, cần ngăn secret xuất hiện ngay từ đầu và có quy trình xử lý khi nghi ngờ dữ liệu đã được ghi ra ngoài.

## 3. Không truyền secret trong command-line argument

Nhiều hệ điều hành cho phép người có đủ quyền đọc command line của process. Công cụ giám sát, process listing, crash report hoặc log thực thi cũng có thể ghi lại argument.

Ví dụ cần tránh:

~~~bash
deploy-tool --password "$DEPLOY_PASSWORD"
curl --header "Authorization: Bearer $API_TOKEN" https://api.example.test
~~~

Ngay cả khi biến được lấy từ secret manager, khi shell mở rộng biến thành argument, giá trị có thể xuất hiện trong command line của process. Không nên giả định rằng dùng biến thay cho literal sẽ làm argument trở nên bí mật.

### Ưu tiên cơ chế nhận secret không qua argument

Theo thứ tự ưu tiên tùy công cụ:

1. Workload identity hoặc credential provider tích hợp, không cần truyền secret.
2. SDK lấy credential ngắn hạn trực tiếp từ identity provider.
3. Cơ chế đọc từ standard input nếu công cụ hỗ trợ.
4. File credential được mount hoặc tạo với quyền truy cập giới hạn.
5. Environment variable trong trường hợp công cụ chỉ hỗ trợ cách này và môi trường thực thi đã được bảo vệ.

Ví dụ Docker hỗ trợ đọc password từ stdin:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" |
  docker login registry.example.com --username "$REGISTRY_USERNAME" --password-stdin
~~~

Trong ví dụ, password đi qua stdin thay vì argument. Cần bảo đảm shell không bật trace ở vùng này, không ghi nội dung pipe ra log và biến chỉ được cấp cho job cần đăng nhập.

Không phải mọi CLI đều hỗ trợ stdin. Hãy dùng cơ chế xác thực chính thức của công cụ thay vì tự tạo một command wrapper có thể vô tình ghi secret.

## 4. Không nhập secret literal vào shell history

Shell thường lưu command đã nhập vào history file hoặc hệ thống ghi nhận phiên terminal. Nếu người dùng gõ token trực tiếp trong command, token có thể tồn tại sau khi terminal đóng.

Tránh:

~~~bash
deploy-tool --token "secret-value"
export API_TOKEN="secret-value"
~~~

Cả command history, terminal recording và copy/paste history đều có thể lưu lại nội dung.

Nên:

- Lấy secret từ secret manager hoặc workload identity.
- Dùng prompt bảo mật chỉ khi công cụ thực sự cần tương tác.
- Không đặt secret literal trong script, Makefile, task definition hoặc pipeline YAML.
- Không truyền secret qua URL query string.
- Không ghi secret vào ticket, chat hoặc commit.
- Dùng credential ngắn hạn và thu hồi được.

Nếu buộc phải nhập thủ công, dùng cơ chế prompt không echo hoặc công cụ credential helper đã được phê duyệt. Không giả định rằng xóa history sau đó sẽ xóa mọi bản sao.

## 5. Debug trace và verbose output

Debug trace giúp tìm lỗi nhưng có thể in từng lệnh sau khi shell mở rộng biến.

Trong Bash, **set -x** thường hiển thị command và argument trước khi thực thi. Nếu một biến chứa token được mở rộng thành argument, trace có thể ghi token vào log.

Ví dụ cần tránh:

~~~bash
set -x
deploy-tool --token "$DEPLOY_TOKEN"
set +x
~~~

### Tắt trace ở vùng nhạy cảm

Nếu script cần trace cho phần không nhạy cảm, hãy tắt trước khi truy cập secret và chỉ bật lại sau khi đã xóa dữ liệu nhạy cảm khỏi context:

~~~bash
set +x
# Read credential and perform authenticated operation here.
# Do not print the credential or the expanded command.
set -x
~~~

Đây chỉ là minh họa. Nếu shell đang chạy với xtrace được bật từ bên ngoài hoặc runner ghi lại mọi input/output, cần kiểm soát cả lớp thực thi đó. Tốt hơn là thiết kế command không đưa secret vào argument và không phụ thuộc vào việc nhớ bật/tắt trace.

### Verbose mode của công cụ

Các cờ như **--verbose**, **--debug**, **--trace**, **--dump-headers** hoặc **--show-config** có thể in request header, body, connection string và response chứa dữ liệu nhạy cảm.

Trước khi bật debug:

- Đọc tài liệu về dữ liệu công cụ sẽ ghi.
- Dùng môi trường thử nghiệm và credential giả nếu có thể.
- Che header và field nhạy cảm tại logger.
- Giới hạn thời gian và phạm vi debug.
- Không bật verbose toàn cục trong production.
- Kiểm tra log trước khi chia sẻ.

Không bật debug chỉ vì command thất bại. Trước tiên hãy dùng error code, correlation ID và log đã được redaction.

## 6. Environment variable: hữu ích nhưng không phải kho bí mật

Một số công cụ chỉ nhận credential qua environment variable. Cách này thường tránh việc secret xuất hiện trong command-line argument, nhưng environment vẫn có rủi ro:

- Child process có thể kế thừa biến.
- Script có thể dump toàn bộ environment.
- Crash dump hoặc diagnostic bundle có thể chứa process environment.
- Runner hoặc plugin có thể ghi environment trong debug mode.
- Process khác có quyền phù hợp có thể đọc thông tin của process.
- Giá trị có thể bị lưu trong shell session hoặc file cấu hình.

Nếu phải dùng environment variable:

- Chỉ cấp cho step cần sử dụng.
- Dùng scope job/step hẹp nhất mà CI hỗ trợ.
- Không export toàn cục cho toàn pipeline.
- Không chạy env, printenv, Get-ChildItem Env: hoặc dump tương đương trong vùng nhạy cảm.
- Không truyền biến sang child process không cần credential.
- Xóa hoặc unset biến sau khi hoàn tất nếu phù hợp.
- Dùng runner cô lập và giới hạn quyền đọc process.

Environment variable là một phương thức truyền dữ liệu, không phải secret manager.

## 7. Dùng secret manager và workload identity

Secret manager giúp lưu, phân phối, kiểm soát truy cập và xoay vòng secret. Workload identity cho phép workload chứng minh danh tính để nhận credential mà không cần lưu một key dài hạn trong repository hoặc pipeline.

### Secret manager

Một hệ thống quản lý secret nên hỗ trợ:

- Mã hóa khi lưu trữ và truyền tải.
- Access control theo workload, service và environment.
- Audit ai hoặc workload nào đã đọc secret.
- Versioning và rotation.
- Thu hồi hoặc vô hiệu hóa credential.
- Chính sách TTL và secret lease nếu nền tảng hỗ trợ.
- Phân tách quyền quản trị secret và quyền sử dụng secret.

Ứng dụng chỉ nên đọc secret mà nó cần. Một worker xử lý invoice không cần quyền đọc credential của deployment pipeline hoặc database admin.

### Workload identity

Thay vì lưu cloud access key trong CI, runner có thể dùng identity do nền tảng cấp, sau đó nhận token ngắn hạn cho một hành động cụ thể.

Lợi ích:

- Giảm số secret dài hạn cần lưu.
- Credential gắn với identity và policy.
- Token có thời hạn ngắn.
- Dễ audit và thu hồi quyền.
- Có thể giới hạn theo repository, branch, environment hoặc workload.

Cần cấu hình trust policy chính xác. Nếu identity của mọi branch đều được phép nhận quyền production, việc chuyển sang workload identity chưa giảm được rủi ro.

### Secret reference trong cấu hình

Cấu hình triển khai nên tham chiếu đến secret name/version hoặc external secret resource, thay vì chứa giá trị:

~~~yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-api-db
        key: password
~~~

Ví dụ này tham chiếu Kubernetes Secret. Giá trị không xuất hiện trong manifest, nhưng vẫn phải bảo vệ Kubernetes Secret, RBAC, encryption at rest và quyền đọc trong cluster. Base64 encoding không phải mã hóa.

Với GitOps, có thể dùng external secret controller để đồng bộ từ secret manager. Nếu lưu secret đã mã hóa trong Git bằng công cụ như SOPS, cần bảo vệ key giải mã và giới hạn ai có quyền giải mã trong CI/cluster.

## 8. Bảo vệ file secret và file tạm

Một số công cụ chỉ nhận credential qua file. File secret cần được tạo với quyền hạn chế, không nằm trong thư mục artifact hoặc workspace được upload tự động.

Các nguyên tắc:

- Tạo file trong thư mục tạm được bảo vệ.
- Đặt quyền chỉ owner đọc/ghi, ví dụ umask 077 trên Unix.
- Không dùng tên file dễ đoán trong thư mục dùng chung.
- Không commit hoặc cache file credential.
- Không để file nằm trong Docker build context.
- Xóa file khi hoàn tất bằng cleanup trap/finally.
- Kiểm soát backup, snapshot và forensic collection.

Ví dụ Bash minh họa tạo file tạm:

~~~bash
umask 077
credential_file="$(mktemp)"
cleanup() {
  rm -f -- "$credential_file"
}
trap cleanup EXIT

# Write credential only if the consuming tool requires a file.
# Keep the value out of command arguments and logs.
secret-provider read --output-file "$credential_file"
secure-tool --credential-file "$credential_file"
~~~

Cần kiểm tra secret-provider có thực sự ghi trực tiếp vào file mà không in giá trị ra stdout/stderr. Không dùng cat file secret để xác nhận nội dung. Xóa file là bước vệ sinh cần thiết, nhưng trên SSD, filesystem snapshot hoặc volume journal, xóa file không bảo đảm dữ liệu vật lý biến mất ngay; mã hóa storage và giới hạn quyền truy cập vẫn quan trọng.

### Không đóng gói secret vào image

Dockerfile hoặc build script không nên COPY file .env, private key hay credential vào image. Xóa file ở layer sau không loại bỏ dữ liệu ở layer trước.

Dùng build secret mechanism của builder khi cần credential trong lúc build, và bảo đảm secret không được ghi vào layer, cache, build log hoặc package output. Runtime secret nên được cấp khi container chạy qua secret manager, volume hoặc identity provider.

## 9. Ngăn secret xuất hiện trong CI/CD logs

CI/CD thường lưu log của từng step và cho phép nhiều người xem hoặc tải về. Một dòng log chứa token có thể mở rộng phạm vi truy cập vượt ra ngoài nhóm vận hành.

### Không in giá trị nhạy cảm

Tránh các lệnh:

~~~bash
echo "$API_TOKEN"
printf '%s\n' "$DATABASE_URL"
env
printenv
set
~~~

Trên PowerShell, tránh dump toàn bộ environment hoặc object chứa secret:

~~~powershell
Get-ChildItem Env:
$PSBoundParameters
$credential
~~~

Không log object đầy đủ nếu object có property chứa token, password hoặc connection string. Hãy chọn field an toàn để log.

### Masking không phải biện pháp duy nhất

CI platform có thể mask giá trị secret đã đăng ký, nhưng masking có giới hạn:

- Giá trị đã encode hoặc biến đổi có thể không được nhận diện.
- Secret bị chia nhỏ qua nhiều dòng có thể không được mask.
- Một phần secret hoặc chuỗi kết hợp có thể lọt qua.
- Output từ công cụ con có thể được ghi trước khi masking.
- Secret không được đăng ký đúng cách có thể hiển thị nguyên văn.

Vì vậy, không chủ động in secret với kỳ vọng CI sẽ che nó. Masking là lớp phòng vệ bổ sung; redaction phải được thực hiện tại nguồn và log phải được thiết kế không chứa secret.

### Giới hạn quyền đọc log

- Chỉ cấp quyền xem log cho nhóm cần thiết.
- Giới hạn quyền tải artifact và test report.
- Đặt retention phù hợp.
- Bảo vệ export và tích hợp log downstream.
- Audit việc truy cập log nhạy cảm.
- Tách log production khỏi log thử nghiệm nếu chính sách yêu cầu.

## 10. Redaction tại nguồn và cấu trúc log an toàn

Logger nên loại bỏ hoặc che dữ liệu nhạy cảm trước khi ghi ra output. Không chờ đến hệ thống tập trung mới tìm và xóa token.

### Những trường cần redaction

Tùy ứng dụng, các trường thường nhạy cảm gồm:

- Authorization, Cookie và Set-Cookie header.
- Password, secret, token, api_key và private_key.
- Database connection string.
- Query parameter mang credential.
- Request/response body có dữ liệu cá nhân hoặc payment.
- Cloud metadata token.
- Client secret và signed URL.
- Session ID hoặc refresh token.

Không nên dựa hoàn toàn vào tên field. Một chuỗi có thể chứa secret trong trường url, message, error hoặc details.

### Allowlist log an toàn

Tốt hơn là chọn các field được phép ghi thay vì log toàn bộ object rồi cố xóa field nhạy cảm.

Ví dụ:

~~~json
{
  "event": "deployment_step_failed",
  "service": "orders-api",
  "environment": "staging",
  "release_id": "rel-2026-12-02-014",
  "step": "smoke_test",
  "error_code": "HTTP_503",
  "correlation_id": "c-7f21",
  "duration_ms": 1840
}
~~~

Log này có đủ thông tin để truy vết bước thất bại nhưng không chứa token, header hoặc request body. Correlation ID nên là định danh ngẫu nhiên hoặc không nhạy cảm, không mã hóa trực tiếp thông tin cá nhân.

### Redaction cần có kiểm thử

Tạo test cho logger để xác minh các dạng secret không xuất hiện trong output:

- Secret ở header.
- Secret trong URL query.
- Secret nằm trong nested object.
- Secret xuất hiện trong exception message.
- Secret ở nhiều định dạng hoặc encoding.
- Secret bị chia qua nhiều dòng nếu logger hỗ trợ multiline.

Kiểm tra cả log application, proxy, test runner và CI wrapper. Một lớp redaction không bảo vệ được log được ghi bởi một công cụ khác.

## 11. Secret trong test, assertion và snapshot

Test có thể vô tình biến secret thành một phần của output lâu dài. Một assertion so sánh toàn bộ response có thể in token trong cả expected và actual value. Snapshot test có thể lưu credential vào repository.

### Dùng credential giả

Unit và integration test nên dùng token giả, key thử nghiệm hoặc credential sandbox. Secret giả không được có quyền truy cập production và không được dùng lại giữa nhiều môi trường.

Không dùng production token để test một request chỉ nhằm xác minh code tạo header. Có thể kiểm tra tên header và cấu trúc request bằng mock transport mà không cần credential thật.

### Tránh assertion in toàn bộ object

Thay vì so sánh toàn bộ response chứa token, chỉ assert các field cần thiết hoặc dùng custom assertion đã redaction.

Ví dụ pseudocode:

~~~text
assert response.status == 200
assert response.headers contains "authorization"
assert redact(response.headers["authorization"]) == "[REDACTED]"
~~~

Không đưa giá trị token vào assertion message. Nếu test thất bại, report chỉ nên hiển thị field name, loại lỗi và correlation ID.

### Snapshot và golden file

Trước khi lưu snapshot:

- Loại bỏ token, cookie và session identifier.
- Thay ID cá nhân bằng dữ liệu giả ổn định.
- Kiểm tra file snapshot bằng secret scanner.
- Không snapshot toàn bộ environment hoặc request headers.
- Review thay đổi snapshot như một thay đổi mã nguồn.

### Test report và coverage artifact

JUnit XML, HTML report, trace, video và coverage report có thể lưu stdout/stderr hoặc request payload. Cần kiểm tra nội dung trước khi upload và áp dụng retention/access control phù hợp.

## 12. Exception, stack trace và crash dump

Exception message thường ghép thông tin từ request hoặc dependency. Ví dụ, HTTP client có thể đưa URL đầy đủ vào lỗi; database driver có thể ghi connection string; SDK có thể serialize request metadata.

Cần:

- Bắt lỗi ở ranh giới phù hợp và chuyển thành error category an toàn.
- Giữ exception gốc trong vùng log có kiểm soát nếu thật sự cần điều tra.
- Không trả stack trace đầy đủ cho người dùng hoặc endpoint công khai.
- Cấu hình SDK không log Authorization header hoặc body nhạy cảm.
- Kiểm tra crash dump và diagnostic bundle trước khi chia sẻ.
- Giới hạn quyền đọc và retention của dump.
- Có quy trình xóa hoặc cô lập artifact chẩn đoán có secret.

Không nên xóa mọi chi tiết lỗi. Hãy giữ error code, service, dependency, operation, correlation ID và timestamp để chẩn đoán mà không cần lộ credential.

## 13. Secret trong GitOps và Kubernetes

GitOps lưu desired state trong Git, vì vậy secret plaintext trong manifest có thể được sao chép vào commit history, fork, clone, cache và backup.

### Không commit secret plaintext

Tránh:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db
stringData:
  password: "real-password-value"
~~~

Dù file bị xóa ở commit sau, giá trị vẫn có thể nằm trong Git history và clone đã tạo. Nếu secret đã commit, cần coi là bị lộ, rotate/revoke và xử lý repository history theo quy trình incident; xóa file ở commit mới là chưa đủ.

### Kubernetes Secret không tự mã hóa bằng base64

Kubernetes Secret thường được biểu diễn bằng base64 trong manifest/API. Base64 là encoding, không phải encryption. Cần:

- Bật encryption at rest cho dữ liệu Secret trong etcd theo cấu hình cluster.
- Hạn chế RBAC quyền get/list/watch Secret.
- Giới hạn service account chỉ đọc Secret cần thiết.
- Bảo vệ etcd backup và snapshot.
- Kiểm soát quyền exec/debug vào Pod.
- Dùng external secret manager hoặc cơ chế mã hóa Git phù hợp.
- Không mount toàn bộ secret namespace vào mọi workload.

### External secret reference

Một cấu hình có thể tham chiếu đến secret bên ngoài:

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-api-db
spec:
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: orders-api-db
  data:
    - secretKey: password
      remoteRef:
        key: production/orders-api/database
        property: password
~~~

Đây là ví dụ khái niệm; API version và schema phụ thuộc phiên bản External Secrets Operator. Cần xác minh CRD, identity và quyền của controller trong cluster. Git chứa tên tham chiếu; secret manager giữ giá trị.

## 14. Bảo vệ secret trong Docker và build pipeline

Secret có thể rò rỉ trong image layer, build cache, build log hoặc artifact do CI tạo.

Các nguyên tắc:

- Không truyền secret qua Dockerfile ARG nếu build system có thể lưu metadata hoặc history.
- Không dùng ENV trong Dockerfile để lưu credential.
- Không COPY .env, SSH key hoặc cloud credential vào build context.
- Dùng secret mount của build engine khi cần truy cập package repository riêng.
- Không in command hoặc URL chứa token trong build log.
- Kiểm tra image layer và filesystem của artifact.
- Giới hạn quyền truy cập build cache và runner workspace.
- Dọn workspace sau job nếu runner được tái sử dụng.
- Dùng credential ngắn hạn cho registry/package repository.

Build secret mechanism giúp cung cấp dữ liệu cho một bước build mà không đóng gói secret vào image layer theo cách thông thường. Tuy nhiên, script trong bước đó vẫn có thể in secret hoặc copy nó vào output; phải kiểm soát command và log ở bên trong build.

## 15. PowerShell và Windows-specific exposure

Trên Windows, secret có thể xuất hiện trong command history, process arguments, transcript, diagnostic output và environment.

Các điểm cần chú ý:

- Không đặt password/token literal trong command line.
- Không bật transcript hoặc verbose logging trong vùng nhạy cảm nếu không có redaction.
- Không dump toàn bộ $env: hoặc object credential.
- Tránh Write-Host, Write-Output hoặc Format-List * với object chứa secret.
- Kiểm tra native command arguments vì process listing có thể hiển thị chúng.
- Dùng Windows Credential Manager, workload identity hoặc secret manager theo policy.
- Giới hạn ACL của file credential và thư mục tạm.
- Không lưu secret trong profile script hoặc file cấu hình người dùng.
- Không ghi secret vào crash dump hoặc transcript chia sẻ.

PowerShell SecureString không tự động giải quyết mọi vấn đề. Khi chuyển nó thành plaintext để truyền cho một native tool, giá trị vẫn có thể bị lộ theo cách công cụ nhận dữ liệu. Chọn cơ chế nhận credential của tool và kiểm soát vòng đời plaintext trong thời gian ngắn nhất.

## 16. Secret trong URL, HTTP header và kết quả test mạng

Không truyền token trong query string như:

~~~text
https://api.example.test/deploy?access_token=...
~~~

URL thường được ghi trong access log, proxy log, browser history, tracing span và error report. Dùng Authorization header hoặc cơ chế xác thực chính thức của client, sau đó cấu hình logger redaction để không ghi header đó.

### HTTP tracing

HTTP client hoặc proxy có thể log:

- Request URL và query.
- Authorization/Cookie header.
- Request body.
- Response body.
- TLS/session metadata.
- Redirect location.

Cần cấu hình tracing theo allowlist và che header/body. Nếu test cần xác minh request được ký đúng, kiểm tra sự hiện diện hoặc kết quả xác minh chữ ký thay vì in secret hoặc chữ ký đầy đủ.

### Signed URL

Signed URL có thể chứa token hoặc chữ ký trong query string. Xem URL đó như secret có thời hạn. Không ghi toàn bộ URL vào log, ticket hoặc test report; có thể log host, path đã loại định danh nhạy cảm, expiration bucket và correlation ID.

## 17. Redaction, masking và secret scanning

Ba cơ chế này bổ trợ nhau:

- **Redaction:** loại hoặc thay thế giá trị nhạy cảm trước khi ghi output.
- **Masking:** hiển thị một phần hoặc thay giá trị bằng ký hiệu trong giao diện/log.
- **Secret scanning:** tìm mẫu credential trong source, commit, artifact hoặc log đã lưu.

Không cơ chế nào thay thế được hai cơ chế còn lại. Secret scanning thường phát hiện sau khi dữ liệu đã được ghi; redaction ngăn ghi; masking giảm khả năng hiển thị trong một số giao diện.

### Secret scanning trong pipeline

Có thể scan:

- Git diff trước merge.
- Toàn repository và Git history theo policy.
- Container image và filesystem layer.
- Build artifact và package.
- Test report, log export và file diagnostic.
- Infrastructure/configuration output.

Scanner có thể có false positive và false negative. Cần quy trình triage, allowlist có lý do và owner. Không nên cho phép bỏ qua finding chỉ bằng một annotation không có review.

### Khi scanner tìm thấy secret

Nếu secret thật đã được commit hoặc upload:

1. Xác định loại secret và quyền của nó.
2. Thu hồi hoặc rotate credential.
3. Kiểm tra audit log để xác định việc sử dụng bất thường.
4. Xác định repository, log, artifact, cache và bản sao bị ảnh hưởng.
5. Cô lập hoặc hạn chế quyền truy cập dữ liệu đã lộ.
6. Xóa/expire bản sao theo chính sách, nhưng không xem việc xóa là thay thế rotation.
7. Thêm kiểm soát để ngăn tái diễn.

Không gửi giá trị secret vào ticket hoặc thông báo sự cố. Dùng secret fingerprint, tên credential và hệ thống lưu trữ được bảo vệ để nhận diện.

## 18. Rotation và xử lý sự cố rò rỉ

Một secret có thể đã bị lộ dù log đã được xóa. Khi có bằng chứng hoặc nghi ngờ hợp lý, nên coi credential có thể bị người khác sử dụng.

### Quy trình xử lý

1. Xác định credential, owner, scope và môi trường.
2. Thu hồi hoặc rotate theo mức độ khẩn cấp.
3. Cấp credential mới cho workload cần thiết.
4. Xác minh ứng dụng đã dùng credential mới.
5. Kiểm tra audit log, login history và hành động được thực hiện bằng credential cũ.
6. Thu hồi session/token phụ thuộc nếu cần.
7. Cô lập log/artifact chứa secret và giới hạn quyền truy cập.
8. Xử lý bản sao, cache, export và backup theo policy.
9. Ghi nhận nguyên nhân gốc và cải thiện redaction/CI policy.

### Rotation không gây downtime

Với credential database hoặc API, có thể cần giai đoạn hai credential cùng hợp lệ:

1. Tạo credential mới với quyền tương đương hoặc hẹp hơn.
2. Cập nhật secret manager.
3. Rollout workload để dùng credential mới.
4. Xác minh mọi instance đã chuyển.
5. Thu hồi credential cũ.
6. Kiểm tra không còn client dùng credential cũ.

Nếu credential bị lộ đang bị khai thác, không nên giữ nó hoạt động chỉ để tránh downtime. Ưu tiên containment theo incident policy và chấp nhận phương án chuyển đổi khẩn cấp phù hợp.

## 19. Quyền truy cập, retention và phân tách môi trường

Secret cần được bảo vệ trong toàn bộ vòng đời: tạo, lưu, đọc, sử dụng, rotation và hủy.

### Least privilege

- Mỗi service có identity riêng.
- Credential chỉ cấp quyền cần thiết.
- Tách quyền đọc secret và quyền quản trị secret.
- Tách dev, staging và production.
- Giới hạn ai có thể tải log, test report và artifact.
- Dùng approval hoặc break-glass policy cho thao tác đặc quyền.
- Audit truy cập và thay đổi secret.

### Retention

Log và artifact nên giữ đủ lâu cho vận hành, audit và điều tra, nhưng không giữ vô hạn. Xác định retention cho:

- CI job logs.
- Test reports và screenshots.
- Build artifacts và cache.
- Crash dumps và diagnostic bundles.
- Shell/terminal recording.
- Log aggregation và backup.

Khi có secret leak, cần xác định cả bản sao downstream và bản backup có thể chứa giá trị đó. Quy trình xóa phải theo khả năng của hệ thống lưu trữ và policy tổ chức.

### Phân tách môi trường

Không dùng production credential trong dev/test nếu không có lý do được phê duyệt. Mỗi môi trường nên có secret riêng, dữ liệu thử nghiệm giả lập và identity riêng. Việc copy database production sang test cần quy trình masking hoặc tokenization dữ liệu phù hợp.

## 20. Ví dụ: pipeline deploy không in registry credential

Một pipeline cần đăng nhập registry, cập nhật manifest và xác minh workload. Registry credential được cấp từ secret manager trong một bước hẹp.

Luồng khái niệm:

~~~text
1. Runner obtains a short-lived workload identity.
2. Identity exchanges for a scoped registry token.
3. Token is passed to the registry client through stdin or supported credential helper.
4. Client pulls/pushes the image without printing the token.
5. Token is revoked or expires after the job.
6. Pipeline logs only registry host, image digest, release ID and result.
7. Secret scanning checks repository changes and produced artifacts.
~~~

Ví dụ Bash với stdin:

~~~bash
set +x
set -o pipefail

if printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com --username "$REGISTRY_USERNAME" --password-stdin; then
  login_rc=0
else
  login_rc=$?
fi
unset REGISTRY_TOKEN

if (( login_rc != 0 )); then
  printf 'registry authentication failed (exit=%s)\n' "$login_rc" >&2
  exit "$login_rc"
fi

printf 'registry authentication completed\n'
~~~

Ví dụ giả định token đã được cấp trong scope của job. Cần kiểm tra docker login không ghi credential vào workspace hoặc artifact; Docker credential store/helper và cấu hình runner phải phù hợp với môi trường. unset giảm thời gian biến còn trong shell nhưng không xóa mọi bản sao khỏi process memory hoặc diagnostic dump. Trong Bash strict mode, xử lý exit code cần phù hợp với cách script đang bật errexit.

## 21. Những lỗi thường gặp

- **Truyền password/token qua argument:** secret có thể xuất hiện trong process listing hoặc command log.
- **Gõ secret literal vào terminal:** shell history và recording có thể lưu lại.
- **Bật set -x quanh lệnh nhạy cảm:** expanded command có thể in credential.
- **Dùng verbose/trace không kiểm tra:** công cụ có thể dump header, body hoặc config.
- **In toàn bộ environment:** biến credential bị ghi vào log.
- **Tin CI masking tuyệt đối:** giá trị đã encode, chia nhỏ hoặc chưa đăng ký có thể lọt qua.
- **Log toàn bộ request/exception:** token hoặc connection string có thể nằm trong URL/body/message.
- **Dùng production secret trong test:** report và snapshot có thể lưu credential thật.
- **Commit secret rồi chỉ xóa file:** Git history và clone vẫn chứa giá trị cũ.
- **Dùng base64 như mã hóa:** ai đọc được manifest cũng có thể giải mã.
- **COPY secret vào image:** layer hoặc build cache vẫn giữ dữ liệu.
- **Lưu file credential trong workspace:** artifact upload có thể đóng gói file.
- **Chỉ xóa secret mà không rotate:** credential cũ vẫn có thể được sử dụng.
- **Dùng một credential cho nhiều service:** khó xác định phạm vi ảnh hưởng và thu hồi.
- **Không kiểm tra log downstream:** secret tiếp tục tồn tại trong export, archive hoặc SIEM.
- **Xóa log mà không audit:** mất bằng chứng điều tra nhưng credential vẫn còn hiệu lực.

## 22. Checklist trước khi chạy deployment pipeline

### Cấp và truyền secret

- [ ] Ưu tiên workload identity hoặc credential ngắn hạn.
- [ ] Secret chỉ được cấp cho step cần sử dụng.
- [ ] Không truyền secret trong command-line argument.
- [ ] Không nhập secret literal vào command hoặc script.
- [ ] Dùng stdin, credential helper hoặc file được bảo vệ khi phù hợp.
- [ ] Không dùng production credential trong test nếu không được phê duyệt.

### Lệnh và công cụ

- [ ] Debug trace tắt ở vùng nhạy cảm.
- [ ] Verbose/trace không ghi header, body hoặc secret.
- [ ] Environment không bị dump.
- [ ] Command wrapper không in argument nhạy cảm.
- [ ] File tạm có quyền hạn chế và cleanup.
- [ ] Secret không bị đưa vào Docker build context hoặc image layer.

### Logs và kết quả kiểm tra

- [ ] Logger dùng allowlist field và redaction.
- [ ] Authorization, Cookie, token và connection string được che.
- [ ] Assertion và test report không chứa secret.
- [ ] Snapshot/fixture dùng credential giả.
- [ ] CI masking được bật như lớp bổ sung.
- [ ] Log, artifact, dump và export có access control/retention phù hợp.
- [ ] Secret scanning chạy trên source và artifact.

### GitOps và Kubernetes

- [ ] Không commit secret plaintext.
- [ ] External secret reference hoặc cơ chế mã hóa được cấu hình đúng.
- [ ] Kubernetes Secret được bảo vệ bằng RBAC và encryption at rest.
- [ ] Service account chỉ đọc secret cần thiết.
- [ ] Secret riêng cho từng môi trường.
- [ ] Không mount secret vào workload không cần.

### Rotation và incident response

- [ ] Có owner và quy trình rotation.
- [ ] Có thể thu hồi credential đã lộ.
- [ ] Audit log cho phép kiểm tra việc sử dụng.
- [ ] Biết nơi log/artifact/cache/backup được lưu.
- [ ] Có quy trình cô lập và xử lý bản sao đã lộ.
- [ ] Có người chịu trách nhiệm xác nhận workload đã chuyển sang credential mới.

## Kết luận

Ngăn secret rò rỉ trong triển khai bắt đầu từ việc không đưa giá trị bí mật vào command, history, debug trace hoặc output. Ưu tiên workload identity và credential ngắn hạn; nếu phải truyền secret, dùng stdin, credential helper hoặc file được bảo vệ theo khả năng của công cụ. Environment variable và CI masking có ích trong một số trường hợp nhưng không thay thế secret manager, least privilege và redaction tại nguồn.

Logs, test reports, snapshots, crash dumps và build artifacts đều có thể lưu secret lâu dài. Cần chọn field log an toàn, dùng credential giả trong test, scan source/artifact, bảo vệ GitOps/Kubernetes secret và giới hạn quyền truy cập dữ liệu chẩn đoán. Khi secret bị lộ, rotate hoặc revoke trước, sau đó mới xử lý bản sao và điều tra. Một pipeline an toàn phải giúp đội vận hành chẩn đoán được lỗi mà không cần nhìn thấy credential.

