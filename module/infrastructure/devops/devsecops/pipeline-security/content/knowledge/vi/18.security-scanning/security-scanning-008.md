# Bảo vệ thông tin xác thực dùng cho công cụ quét

Công cụ quét bảo mật trong pipeline có thể cần truy cập repository riêng tư, registry dependency, nền tảng quản lý lỗ hổng hoặc dịch vụ phân tích SaaS. Để thực hiện việc đó, job có thể sử dụng token đọc mã, credential tải package, API key gửi kết quả, license key hoặc danh tính workload. Những thông tin này có thể bị lộ qua log, tham số dòng lệnh, file cấu hình, báo cáo scan hoặc mã không đáng tin chạy cùng job.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần bảo vệ **thông tin xác thực dùng cho công cụ quét** theo nguyên tắc đặc quyền tối thiểu và phạm vi sử dụng hẹp. Credential của scanner chỉ được cấp cho đúng job/step, đúng dịch vụ và đúng hành động cần thiết; không dùng chung với secret triển khai ứng dụng. Cần kiểm soát nguồn kích hoạt workflow, cách inject secret, quyền mạng, dữ liệu đầu ra, rotation và audit. Kết quả scan cũng có thể chứa mã nguồn, đường dẫn nội bộ và phát hiện nhạy cảm, nên phải được bảo vệ như dữ liệu bảo mật.

## 1. Xác định credential nào được công cụ quét sử dụng

Không phải mọi scanner đều cần credential. Trước khi cấp, xác định chính xác dịch vụ mà công cụ phải truy cập và thao tác cần thực hiện.

| Mục đích | Credential có thể cần | Quyền nên cấp |
|---|---|---|
| Checkout repository riêng tư | Token hoặc deploy key đọc source | Chỉ đọc repository và revision cần quét |
| Tải dependency riêng tư để phân tích | Token registry/package feed | Chỉ đọc package/namespace được phép |
| Gửi kết quả đến nền tảng quản lý finding | API token của scanner SaaS | Chỉ upload kết quả cho project/repository được chỉ định |
| Lấy cấu hình/rule pack riêng tư | Token đọc rule repository hoặc dịch vụ policy | Chỉ đọc bộ rule đã phê duyệt |
| Xác thực license scanner | License key hoặc service identity | Chỉ quyền xác thực/kiểm tra license cần thiết |
| Đọc image cần quét | Registry pull credential | Chỉ pull repository/image cụ thể |
| Lấy metadata cloud cho kiểm tra cấu hình | Workload identity hoặc role đọc | Chỉ đọc tài nguyên và metadata trong phạm vi cần quét |
| Đăng kết quả lên pull request | Token cập nhật trạng thái/check | Chỉ ghi check/status; không có quyền merge hoặc quản trị repository |

Lập danh mục credential gồm tên tham chiếu, owner, mục đích, dịch vụ đích, phạm vi quyền, job/step được sử dụng, thời hạn và quy trình thu hồi. Nếu không thể giải thích vì sao scanner cần một credential hoặc quyền cụ thể, không cấp quyền đó cho đến khi nhu cầu được làm rõ.

## 2. Tách credential của scanner khỏi secret của ứng dụng

Credential dùng để phân tích mã có mục đích riêng với credential mà ứng dụng sử dụng khi chạy. Scanner thường cần đọc source, tải dependency hoặc gửi kết quả. Nó không cần database production, token deploy, private key ký artifact hay quyền quản trị cloud.

- Dùng tài khoản/service identity riêng cho scanner, không dùng tài khoản developer hoặc tài khoản triển khai.
- Tách token đọc repository, token đọc package và token upload finding; không gộp thành một token đa quyền.
- Không truyền secret runtime của ứng dụng vào scanner chỉ để chạy test hoặc phân tích source.
- Nếu cần phân tích cấu hình cloud, dùng role đọc riêng và giới hạn project/account/region/resource.
- Tách quyền đọc dữ liệu scan khỏi quyền sửa trạng thái finding, đóng issue hoặc bypass gate.
- Không dùng một credential tổ chức cho mọi repository nếu nền tảng hỗ trợ credential theo project hoặc repository.

Ví dụ: job SAST cần đọc source và upload SARIF. Nó có thể cần quyền đọc repository cùng quyền upload kết quả scan. Job này không cần token registry ghi, role cloud triển khai hoặc secret của ứng dụng. Nếu một scanner bị xâm nhập, việc tách quyền giúp giới hạn tác động vào dữ liệu và dịch vụ mà nó được phép truy cập.

## 3. Cấp quyền tối thiểu và giới hạn phạm vi

Đặt quyền theo thao tác cụ thể, không theo vai trò rộng của người dùng. Kiểm tra cả quyền API và quyền thực tế trong dịch vụ đích.

- Token checkout chỉ có quyền đọc nội dung repository cần thiết.
- Token registry chỉ đọc package/image cần phân tích; không có quyền publish, xóa hoặc quản trị.
- API token upload chỉ được gửi kết quả vào project scanner tương ứng; không được sửa policy hoặc quản lý người dùng.
- Token cập nhật pull request chỉ được tạo check/status hoặc comment cần thiết; tránh quyền ghi source và merge.
- Cloud role của scanner chỉ đọc cấu hình cần kiểm tra; không được thay đổi tài nguyên.
- License credential không được dùng như API token nếu nhà cung cấp tách hai mục đích.
- Giới hạn thời gian hiệu lực, audience, repository, workflow và môi trường khi cơ chế xác thực hỗ trợ.

Định kỳ kiểm tra permission đã cấp và audit log sử dụng. Quyền không được dùng trong một thời gian dài cần được đánh giá và thu hồi nếu không còn nhu cầu.

## 4. Ưu tiên workload identity và credential ngắn hạn

Nếu CI platform và dịch vụ scanner hỗ trợ OIDC hoặc workload federation, ưu tiên trao đổi danh tính ngắn hạn thay cho API key dài hạn lưu cố định trong repository settings.

Trust policy ở dịch vụ đích nên ràng buộc:

- Issuer chính xác của nền tảng CI.
- Audience dành riêng cho scanner service hoặc API đích.
- Repository/project cụ thể.
- Workflow file hoặc workflow identity được phép.
- Nhánh, tag hoặc môi trường hợp lệ.
- Subject claim và các claim bổ sung theo khả năng nền tảng.
- Thời hạn token ngắn và quyền chỉ đọc/upload đúng mục đích.

Không cấp quyền yêu cầu ID token cho mọi job. Chỉ job cần kết nối dịch vụ mới nhận permission đó. Một token OIDC vẫn là bearer token trong thời gian hiệu lực; tiến trình nào đọc được token có thể thử trao đổi nó. Vì vậy, không chạy mã pull request không đáng tin trong cùng job có quyền lấy token scanner.

Nếu dịch vụ chưa hỗ trợ federation, dùng secret manager để cấp token có thời hạn ngắn hoặc token riêng có scope hẹp. Đặt lịch rotation, owner và quy trình thu hồi rõ ràng.

## 5. Lưu trữ credential trong secret manager

Lưu credential trong secret manager hoặc kho bí mật được nền tảng CI bảo vệ. Không commit giá trị thật vào repository, file workflow, Dockerfile, script, manifest hoặc tài liệu.

Các thực hành cần có:

- Tạo secret theo project/repository/environment với quyền truy cập được giới hạn.
- Bật audit cho thao tác tạo, đọc, thay đổi và thu hồi secret.
- Hạn chế người có thể xem giá trị thô; ưu tiên cấp quyền sử dụng thay vì quyền đọc trực tiếp.
- Tách secret staging và production; scanner thông thường không cần secret production.
- Không dùng cùng giá trị token cho môi trường phát triển, kiểm thử và phát hành.
- Đặt owner, mục đích, ngày tạo, thời hạn, rotation schedule và contact xử lý sự cố.
- Không đưa secret vào artifact, cache, image layer hoặc báo cáo scan.

Secret manager chỉ bảo vệ khâu lưu trữ. Sau khi inject vào process, credential có thể bị đọc bởi script hoặc action chạy cùng quyền. Cần giới hạn job/step và runner để giảm số tiến trình có thể truy cập.

## 6. Inject secret đúng phạm vi step

Nếu nền tảng hỗ trợ mapping secret vào một step, chỉ inject ở step thực sự cần. Tránh export token ở cấp workflow hoặc job nếu chỉ một lệnh upload kết quả sử dụng nó.

Ví dụ cấu hình khái niệm:

```yaml
steps:
  - name: Checkout and scan source
    run: run-sast --source .

  - name: Upload scan report
    env:
      SCANNER_UPLOAD_TOKEN: secret-reference-for-this-project
    run: upload-scan-result --input report.sarif

  - name: Publish sanitized summary
    run: publish-summary
```

Tên trường và cú pháp secret phụ thuộc nền tảng CI. Ví dụ thể hiện ý định giới hạn credential ở bước upload. Cần xác minh process, shell và các step sau không thể đọc lại token từ môi trường, file tạm, shell history hoặc workspace. Nếu các step chia sẻ cùng process context hoặc runner, cân nhắc tách upload thành job riêng.

Không truyền token qua tham số dòng lệnh nếu có thể tránh. Một số hệ điều hành, runner hoặc công cụ giám sát có thể hiển thị command-line arguments trong process listing hoặc log chẩn đoán. Ưu tiên cơ chế secret injection, file descriptor hoặc phương thức được nhà cung cấp khuyến nghị; nếu dùng file tạm, giới hạn quyền đọc và xóa an toàn sau khi hoàn tất.

## 7. Bảo vệ workflow chạy từ pull request và mã không đáng tin

Pull request từ fork hoặc contributor chưa được tin cậy có thể sửa workflow, script build, file cấu hình scanner hoặc mã được scanner/plugin thực thi. Không cấp credential cho job chỉ vì mục tiêu của job là quét bảo mật.

- Không cấp API token scanner có quyền ghi rộng cho workflow xử lý pull request từ fork.
- Không dùng token đọc private package hoặc cloud role trong job chạy mã chưa review nếu không có biện pháp cách ly và lý do rõ ràng.
- Tách scan mã không đáng tin khỏi bước upload kết quả có credential; có thể lưu báo cáo tạm và upload qua job tin cậy sau khi kiểm tra nguồn.
- Kiểm soát workflow definition và action/plugin được phép chạy trong job có secret.
- Dùng protected branch/environment và approval khi cần cấp credential nhạy cảm.
- Không dùng trigger có ngữ cảnh tin cậy để checkout rồi thực thi tùy tiện mã từ pull request.
- Không để job fork chạy trên self-hosted runner có network nội bộ hoặc secret dùng chung.

Nếu cần upload kết quả của pull request từ fork, thiết kế một bước tin cậy nhận artifact báo cáo đã được kiểm tra, chỉ upload dữ liệu cần thiết và không thực thi script từ pull request trong job có token. Đánh giá định dạng báo cáo vì file có thể chứa nội dung do mã không đáng tin tạo ra.

## 8. Kiểm soát dữ liệu gửi đến scanner SaaS

Scanner SaaS có thể nhận source code, dependency metadata, đường dẫn nội bộ, code snippet, kết quả finding hoặc binary. Trước khi kết nối, xác định chính xác dữ liệu nào được gửi, nơi lưu, ai có quyền đọc và thời gian retention.

- Xác minh nhà cung cấp, endpoint API và cơ chế xác thực.
- Chỉ gửi repository/project cần phân tích; tránh upload toàn bộ workspace hoặc file không liên quan.
- Kiểm tra chính sách dữ liệu, vị trí lưu trữ, retention, xóa và khả năng export audit.
- Dùng API token riêng theo project; không dùng token quản trị tenant cho pipeline.
- Giới hạn outbound network đến endpoint cần thiết.
- Không gửi secret, file môi trường, credential cache hoặc dữ liệu production trong báo cáo.
- Đánh giá code snippet, stack trace, đường dẫn và thông tin nội bộ có trong finding.
- Ghi nhận request ID, project ID, scan ID và kết quả upload mà không ghi token.

Nếu scanner có telemetry hoặc gửi dữ liệu chẩn đoán, xác minh cấu hình và giới hạn dữ liệu theo chính sách tổ chức. Không giả định mọi dữ liệu được quét chỉ tồn tại trong runner.

## 9. Bảo vệ credential của scanner khi chạy trên runner

Runner là môi trường thực thi credential. Nếu runner dùng chung hoặc tồn tại lâu, process khác, workspace cũ, cache hay user khác có thể truy cập dữ liệu còn sót.

- Ưu tiên runner tạm thời cho job có credential.
- Dùng user không phải root và giới hạn filesystem/network.
- Không mount Docker socket, host root hoặc thư mục home chứa credential vào container scanner.
- Tách runner pool cho pull request không đáng tin và job có token upload.
- Dọn process, file tạm, credential helper, workspace và home directory sau job.
- Không chia sẻ cache ghi được giữa job không đáng tin và job tin cậy.
- Giới hạn network egress để scanner không thể gửi token hoặc source đến host tùy ý.
- Kiểm soát debug/trace có thể in biến môi trường hoặc request header.

Nếu dùng self-hosted runner, xác minh cleanup khi job thất bại, bị hủy hoặc runner mất kết nối. Nếu không chứng minh được môi trường đã được làm sạch, không tái sử dụng runner đó cho job có credential nhạy cảm.

## 10. Ngăn credential rò rỉ qua log và command output

Masking của CI giúp che một số chuỗi secret đã khai báo, nhưng không phải cơ chế bảo vệ duy nhất. Secret có thể bị biến đổi, encode, cắt thành đoạn hoặc in trong định dạng mà masking không nhận diện.

Tránh các thao tác sau:

- `echo`, `print` hoặc dump toàn bộ environment trong job có credential.
- Bật shell trace hoặc debug mode làm lộ command đã mở rộng biến.
- In request header, HTTP client debug, authorization response hoặc cấu hình scanner đầy đủ.
- Đưa token vào URL query, commit message, annotation, pull request comment hoặc tên artifact.
- Ghi token vào file cấu hình được upload làm artifact hoặc cache.
- Hiển thị command line chứa token trong log/process monitor.
- Đính kèm secret vào exception, stack trace hoặc telemetry.

Khi cần chẩn đoán, chỉ ghi tên biến hoặc trạng thái đã cấu hình, không ghi giá trị. Dùng dummy token trong test log masking và xác minh không có giá trị thật trong log/artifact. Nếu token đã xuất hiện trong log có quyền đọc rộng, xem như đã lộ và thực hiện rotation/revocation.

## 11. Bảo vệ báo cáo scan và dữ liệu finding

Kết quả scanner có thể tiết lộ cấu trúc source, tên repository, đường dẫn file, code snippet, endpoint nội bộ, vị trí secret hoặc lỗ hổng chưa được vá. API token upload chỉ là một phần của bề mặt bảo mật; dữ liệu đích cũng cần được kiểm soát.

- Giới hạn quyền đọc report theo project/team có trách nhiệm.
- Không công khai SARIF hoặc finding chưa xử lý nếu có thể lộ lỗ hổng cho người không cần biết.
- Kiểm tra code snippet và metadata trước khi upload; loại bỏ secret hoặc dữ liệu nhạy cảm.
- Đặt retention và quy trình xóa cho báo cáo, log và bản sao.
- Mã hóa dữ liệu khi truyền và khi lưu theo khả năng dịch vụ.
- Dùng project ID/repository mapping rõ ràng để tránh gửi kết quả sang nhầm tenant/project.
- Bảo vệ webhook, notification và tích hợp ticket khỏi chứa token hoặc nội dung nhạy cảm.
- Audit thao tác tải xuống, export, chia sẻ và xóa report.

Nếu kết quả scan được upload từ một job xử lý mã không đáng tin, kiểm tra file báo cáo như một input không đáng tin trước khi xử lý hoặc hiển thị trong hệ thống khác.

## 12. Credential cho scanner đọc dependency và image riêng tư

Một số scanner cần kéo package hoặc image để kiểm tra lỗ hổng. Quyền đọc nên được tách khỏi quyền publish:

- Tạo token read-only theo registry repository hoặc namespace.
- Không dùng token Docker/registry có quyền push hoặc delete.
- Chỉ cấp token trong step tải dependency/image; không giữ trong toàn bộ job nếu scanner không cần.
- Hạn chế quyền đọc image nhạy cảm theo project và môi trường.
- Nếu dùng credential helper, đặt cấu hình trong thư mục tạm riêng và xóa sau scan.
- Không upload file cấu hình registry chứa token vào artifact hoặc cache.
- Theo dõi audit log pull để nhận biết việc tải image/package bất thường.

Nếu scanner chạy trong môi trường không cần mạng, có thể tải image/package ở job chuẩn bị riêng, xác minh digest rồi chuyển input đã xác minh qua artifact nội bộ. Không để scanner có quyền mạng rộng chỉ vì một dependency cần xác thực.

## 13. Rotation, thu hồi và xử lý credential bị lộ

Mỗi credential cần owner và vòng đời rõ ràng. Token dài hạn dùng chung giữa nhiều repository làm tăng phạm vi ảnh hưởng khi bị lộ và gây khó khăn khi thu hồi.

Quy trình rotation:

1. Xác định token, owner, dịch vụ đích, quyền, job và repository đang sử dụng.
2. Tạo credential mới với scope tối thiểu và thời hạn phù hợp.
3. Cập nhật secret manager hoặc trust policy và xác minh job sử dụng credential mới.
4. Thu hồi credential cũ sau khi chuyển đổi; không giữ song song vô thời hạn.
5. Kiểm tra audit log và xác nhận credential cũ không còn được dùng.
6. Cập nhật inventory, ngày rotation và lịch tiếp theo.

Khi nghi ngờ rò rỉ:

1. Thu hồi token hoặc vô hiệu hóa session ngay; không chờ xác định chính xác ai đã đọc.
2. Tạm dừng job hoặc workflow có thể tiếp tục sử dụng credential bị lộ.
3. Kiểm tra log secret manager, CI, scanner SaaS, registry và API đích để xác định hành động bất thường.
4. Tìm bản sao trong log, artifact, cache, workspace, image layer, report và ticket/comment.
5. Đánh giá dữ liệu/secret khác mà token có thể truy cập; rotate credential liên quan nếu cần.
6. Tạo token mới trong scope nhỏ hơn, cập nhật workflow và xác minh hoạt động.
7. Ghi nguyên nhân gốc, phạm vi ảnh hưởng, thời gian và biện pháp ngăn tái diễn.

Xóa token khỏi file hiện tại không xóa nó khỏi lịch sử Git, log hoặc artifact. Nếu token đã được ghi ở nơi người khác có thể đọc, xem như đã lộ cho đến khi được thu hồi hoặc thay thế.

## 14. Kiểm tra scanner và plugin trước khi cấp credential

Scanner là phần mềm bên thứ ba và có thể thực thi mã trong runner. Trước khi cấp credential, cần xác minh chính công cụ:

- Nguồn phát hành, publisher và repository chính thức.
- Phiên bản/digest được pin; checksum, chữ ký hoặc provenance nếu có.
- Quyền filesystem, network và process mà scanner yêu cầu.
- Plugin, rule pack và extension nào được tải thêm.
- Scanner có gửi telemetry hoặc upload source ngoài endpoint đã khai báo không.
- Có thể chạy trong sandbox với token chỉ đọc và dữ liệu thử nghiệm không.
- Cách scanner xử lý secret trong code snippet, debug log và report.
- Quy trình cập nhật, thu hồi và ứng phó khi scanner bị compromise.

Không cấp token upload hoặc quyền đọc source rộng cho một binary vừa tải từ URL không xác minh. Pinning giúp cố định nội dung, nhưng vẫn cần xác minh nguồn và kiểm tra hành vi. Khi nâng cấp scanner/plugin, review thay đổi quyền và endpoint trước khi rollout.

## 15. Ví dụ tách job scan và upload

```mermaid
flowchart TD
    A[Untrusted pull request] --> B[Isolated scan job]
    B --> C[Read source only; no scanner API token]
    C --> D[Generate scan report]
    D --> E[Validate and sanitize report]
    E --> F[Trusted upload job]
    F --> G[Inject project-scoped upload credential]
    G --> H[Upload report to approved scanner project]
    H --> I[Record scan ID and gate result]
```

Sơ đồ là một phương án khi cần xử lý mã không đáng tin mà vẫn muốn lưu kết quả vào dịch vụ tập trung. Job upload chỉ nên xử lý report như dữ liệu, không checkout hoặc thực thi script từ pull request. Cần xác minh report không thể khiến uploader chạy lệnh, truy cập file tùy ý hoặc gửi request ngoài endpoint được phép.

Ví dụ cấu hình khái niệm:

```yaml
jobs:
  scan_untrusted_source:
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-requested-revision
      - run-pinned-scanner
      - generate-report

  upload_report:
    needs: scan_untrusted_source
    permissions:
      report: read
    steps:
      - download-and-validate-report
      - name: Upload result
        env:
          SCANNER_UPLOAD_TOKEN: project-scoped-secret
        run: upload-report-to-approved-project
```

Đây là YAML mô tả ý tưởng, không phải schema chạy trực tiếp. Trong triển khai thật, cấu hình quyền artifact giữa job, trust boundary, cách validate report và secret injection theo nền tảng CI. Nếu không thể tách job, cần dùng runner tạm thời, giới hạn quyền và chỉ inject token ở step upload sau khi mã không đáng tin đã kết thúc.

## 16. Checklist bảo vệ credential scanner

- [ ] Đã lập danh mục token/API key/license/identity mà scanner sử dụng, có owner và mục đích.
- [ ] Credential scanner tách khỏi secret runtime, deploy và signing của ứng dụng.
- [ ] Mỗi token có scope tối thiểu, project/repository đích và thời hạn rõ ràng.
- [ ] Ưu tiên OIDC/workload identity hoặc token ngắn hạn khi hỗ trợ.
- [ ] Trust policy ràng buộc issuer, audience, repository, workflow, branch và environment.
- [ ] Secret được lưu trong secret manager/CI secret store; không commit vào mã hoặc file cấu hình.
- [ ] Credential chỉ được inject vào job/step thực sự cần.
- [ ] Workflow xử lý fork/untrusted PR không nhận token upload, registry hoặc cloud không cần thiết.
- [ ] Scanner SaaS endpoint, telemetry, dữ liệu gửi đi và retention đã được đánh giá.
- [ ] Token registry chỉ đọc; token upload chỉ ghi kết quả vào project được phép.
- [ ] Runner được cô lập, cleanup và giới hạn outbound network.
- [ ] Log, process arguments, artifact, cache và report không chứa giá trị secret.
- [ ] Report/SARIF có quyền đọc, retention và audit phù hợp.
- [ ] Scanner, plugin và rule pack được pin và xác minh nguồn trước khi nhận credential.
- [ ] Có rotation, revocation, audit và playbook khi token bị lộ.
- [ ] Có kiểm thử bằng dummy credential để xác minh masking và không rò rỉ.

## 17. Hồ sơ cần lưu để kiểm toán

Với mỗi credential dùng cho scanner, lưu hồ sơ không chứa giá trị bí mật:

1. **Danh tính:** secret reference, loại credential, owner, dịch vụ/tenant/project đích và mục đích.
2. **Phạm vi:** repository, workflow/job/step, API scope, registry namespace, audience và environment.
3. **Vòng đời:** ngày tạo, hạn dùng, rotation, thu hồi, ngoại lệ và người phê duyệt.
4. **Cách cấp:** secret manager reference, OIDC trust policy, runner identity và phương thức injection.
5. **Công cụ:** scanner/version/digest, plugin/rule pack, nguồn phát hành và quyền được yêu cầu.
6. **Sử dụng:** workflow run ID, job/step, request/scan ID, project đích và audit event.
7. **Dữ liệu:** report/SARIF, retention, quyền đọc/export và kiểm tra loại bỏ secret.
8. **Sự cố:** token bị ảnh hưởng, thời điểm thu hồi, log điều tra, phạm vi và hành động khắc phục.

Rà soát lại khi đổi scanner, thêm plugin, thay project SaaS, đổi trigger, mở rộng quyền repository hoặc chuyển runner. Credential chỉ nên tồn tại trong phạm vi cần thiết để scanner hoàn thành một nhiệm vụ cụ thể; kết quả và bằng chứng cần được bảo vệ tương đương với dữ liệu mà công cụ đã đọc.
