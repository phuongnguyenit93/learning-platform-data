# Quét bí mật trong thay đổi mã và dữ liệu đưa vào bản dựng

Pipeline CI/CD xử lý nhiều loại dữ liệu có thể chứa thông tin xác thực: mã nguồn, lịch sử Git, file cấu hình, biến môi trường, dependency, build script, container build context, cache, artifact, log và báo cáo kiểm thử. Một token hoặc private key xuất hiện trong một trong các vùng này có thể bị commit, đóng gói, lưu cache, đưa vào image hoặc chuyển sang job khác. Vì vậy, quét secret cần bao phủ cả thay đổi mã lẫn các đầu vào và đầu ra thực tế của quá trình build.

Secret scanning là quá trình phát hiện các giá trị có khả năng cấp quyền truy cập hoặc xác thực, sau đó xác minh phát hiện, chặn luồng rò rỉ và xử lý credential nếu đã bị phơi nhiễm. Công cụ có thể dùng mẫu đã biết, entropy, ngữ cảnh cú pháp, checksum nội bộ hoặc xác minh trực tiếp với nhà cung cấp. Không phương pháp nào phát hiện được mọi secret; hiệu quả phụ thuộc phạm vi quét, cách dữ liệu được biến đổi và việc kiểm soát các đường đi của dữ liệu.

Trong module DEVSECOPS_PIPELINE_SECURITY, secret scanning là một security gate bảo vệ source, workflow, runner, dependency, artifact và bước phát hành. Mục tiêu là phát hiện secret trước khi nó rời khỏi vùng kiểm soát, hạn chế quyền truy cập trong lúc build và có quy trình revoke/rotate khi credential đã bị lộ.

## 1. Xác định secret và dữ liệu nhạy cảm cần phát hiện

Secret là dữ liệu có thể được dùng để xác thực, cấp quyền hoặc giải mã. Không chỉ mật khẩu mới cần quét.

| Nhóm | Ví dụ | Tác động nếu lộ |
|---|---|---|
| Token truy cập | Personal access token, API token, access token | Truy cập API, repository, cloud hoặc dịch vụ |
| Khóa bí mật | Private key SSH, signing key, client key | Mạo danh, truy cập hệ thống hoặc ký artifact |
| Credential người dùng/dịch vụ | Username/password, service account credential | Đăng nhập hoặc thực thi hành động dưới danh tính khác |
| Cloud credential | Access key, service account key, workload credential tĩnh | Truy cập tài nguyên cloud |
| Certificate và key material | Private key, PFX/P12 có mật khẩu, key store | Mạo danh dịch vụ hoặc giải mã dữ liệu |
| Connection string | Database URI, message broker credential | Truy cập dữ liệu và hệ thống nội bộ |
| Webhook/signing secret | HMAC secret, webhook token | Giả mạo sự kiện hoặc request |
| Recovery material | Backup code, recovery token, seed phrase kỹ thuật | Khôi phục quyền truy cập ngoài quy trình |
| Secret của hệ thống build | Registry token, deploy token, package publish token | Thay đổi dependency, package hoặc release |

Cần phân biệt secret với dữ liệu nhạy cảm không trực tiếp cấp quyền như thông tin cá nhân, dữ liệu khách hàng hoặc cấu hình nội bộ. Chúng có thể cần DLP hoặc data classification scanner riêng. Secret scanning không thay thế kiểm soát dữ liệu và quyền riêng tư.

Không lưu danh sách giá trị secret thật trong policy hoặc tài liệu hướng dẫn. Dùng loại credential, secret ID, fingerprint hoặc pattern được bảo vệ. Khi báo cáo phát hiện, chỉ hiển thị phần đã che và vị trí cần xử lý.

## 2. Bề mặt quét: thay đổi mã và toàn bộ lịch sử

Quét diff của pull request giúp phát hiện secret mới trước khi merge, nhưng chỉ quét diff là chưa đủ. Secret có thể đã nằm trong lịch sử commit, branch khác, tag, file bị xóa khỏi working tree hoặc commit được cherry-pick.

Phạm vi tối thiểu nên gồm:

- File được thêm, sửa, đổi tên hoặc xóa trong pull request.
- Nội dung commit mới và commit range được đưa vào branch đích.
- File cấu hình, workflow, script, manifest và lockfile.
- Git history khi phát hiện credential đã từng được commit.
- Tag và release source archive.
- Submodule, vendored code và generated source được đưa vào repository.
- File nhị phân hoặc archive mà scanner hỗ trợ phân tích.
- Các nhánh và repository mirror có thể chứa bản sao.

Khi một secret bị xóa trong commit mới, giá trị vẫn có thể còn trong commit cũ. Xóa file khỏi working tree không xóa Git object hoặc clone đã được tạo. Nếu credential thật từng bị commit, phải coi nó có khả năng đã bị lộ và thực hiện revoke/rotate; rewrite history chỉ là bước giảm bản sao, không thay thế thu hồi credential.

Quét toàn bộ lịch sử có thể tạo nhiều phát hiện cũ. Cần phân loại theo trạng thái credential, thời điểm, khả năng truy cập và bằng chứng đã xử lý. Không bỏ qua lịch sử chỉ vì phát hiện không nằm trong diff hiện tại.

## 3. Quét dữ liệu đưa vào bản dựng

Source code chỉ là một trong nhiều đầu vào của build. Secret có thể được đưa vào pipeline qua file tải xuống, dependency, cache, build argument, environment, mounted volume hoặc công cụ sinh mã.

| Vùng dữ liệu | Ví dụ | Rủi ro |
|---|---|---|
| Build context | File được gửi cho Docker/BuildKit hoặc builder | Secret bị COPY vào layer hoặc gửi tới remote builder |
| Workspace | File checkout, generated config, test fixture | Secret được đóng gói hoặc upload |
| Dependency | Package archive, source bundle, plugin | Package chứa credential hoặc dữ liệu cấu hình bị nhúng |
| Build scripts | Shell, Makefile, Gradle, npm scripts | Script in hoặc sao chép environment |
| Environment | Biến của job và tiến trình con | Secret bị kế thừa, dump hoặc log |
| Cache | Package cache, compiler cache, workspace cache | Secret tồn tại lâu hoặc được job khác khôi phục |
| Artifact | Binary, archive, image, package | Secret bị phát hành cho người dùng hoặc registry |
| Test output | Report, snapshot, fixture, stack trace | Request header hoặc config nhạy cảm bị ghi lại |
| Logs/diagnostics | Debug output, shell trace, crash dump | Credential bị lưu ở hệ thống log |
| Deployment bundle | Manifest, Helm values, Terraform plan | Secret bị nhúng vào gói triển khai |

Cần xác định đường đi của secret từ lúc cấp đến khi kết thúc job. Nếu một công cụ nhận secret qua environment rồi ghi vào file, quét source trước build sẽ không phát hiện được. Nếu secret được thêm vào container image ở runtime, cần kiểm tra image config và layer. Nếu secret chỉ xuất hiện trong log, cần kiểm soát log pipeline và hệ thống lưu log.

## 4. Quét trước commit, trong pull request và tại server

Nhiều lớp quét bổ trợ nhau:

- **Pre-commit hook:** phản hồi nhanh trên máy developer, ngăn vô tình thêm secret trước khi tạo commit.
- **Quét commit/push:** kiểm tra nội dung được gửi lên server.
- **Pull request gate:** quét diff và phạm vi commit trước khi merge.
- **Quét định kỳ:** tìm secret tồn tại trong lịch sử, branch cũ và repository lâu năm.
- **Quét sau build:** kiểm tra workspace, artifact, image và report được tạo ra.
- **Quét registry:** kiểm tra package, image hoặc artifact đã lưu.
- **Quét runtime/configuration:** kiểm tra secret bị ghi vào hệ thống triển khai hoặc cấu hình vận hành khi phù hợp.

Pre-commit hook có thể bị bỏ qua hoặc không được cài trên mọi máy. Vì vậy, kiểm soát phía server và CI phải là lớp thực thi bắt buộc. Pull request gate không nên chỉ dựa vào kết quả do contributor tự gửi; pipeline tin cậy cần tự chạy scanner với phiên bản và cấu hình đã được phê duyệt.

Quét định kỳ giúp phát hiện secret cũ hoặc lịch sử không được kiểm tra trong thời gian dài. Cần có cơ chế phân công owner và xử lý phát hiện, tránh tạo backlog cảnh báo không có người chịu trách nhiệm.

## 5. Kỹ thuật phát hiện: pattern, entropy và ngữ cảnh

Secret scanner thường kết hợp nhiều kỹ thuật:

**Pattern matching:** nhận diện cấu trúc token, key header, chuỗi kết nối hoặc định dạng credential đã biết. Ưu điểm là kết quả dễ giải thích; giới hạn là secret tùy chỉnh hoặc định dạng mới có thể không khớp.

**Entropy analysis:** phát hiện chuỗi có độ ngẫu nhiên cao. Phương pháp này có thể tìm secret không có pattern, nhưng dễ báo nhầm với hash, UUID, binary encoding và dữ liệu ngẫu nhiên hợp lệ.

**Context-aware detection:** sử dụng tên biến, tên file, cú pháp, từ khóa như token/password/private key và vị trí sử dụng để tăng độ chính xác.

**Provider verification:** khi được hỗ trợ, scanner kiểm tra credential với nhà cung cấp để xác định còn hiệu lực hay không. Việc xác minh phải được thực hiện an toàn, tránh gửi giá trị nhạy cảm tới dịch vụ không được phê duyệt hoặc tạo thêm log chứa secret.

**Custom rules:** tổ chức có thể định nghĩa pattern cho token nội bộ, hostname, key format hoặc naming convention riêng. Rule cần được review để tránh quá rộng hoặc làm lộ cấu trúc bảo mật nội bộ.

Không dựa vào một kỹ thuật duy nhất. Pattern không nhận ra secret tùy chỉnh; entropy tạo false positive; provider verification không có cho mọi loại credential và có thể bị rate limit. Kết hợp nhiều tín hiệu cùng quy trình xác minh của owner.

## 6. Chọn scanner và quản lý cấu hình

Công cụ quét cần được chọn theo phạm vi dữ liệu, hệ sinh thái, khả năng tích hợp CI và yêu cầu bảo vệ dữ liệu.

Tiêu chí đánh giá:

- Hỗ trợ Git diff, history, branch và repository.
- Hỗ trợ file text, binary, archive và container image khi cần.
- Có rule cho nhà cung cấp phổ biến và custom pattern.
- Có cơ chế redact secret trong output.
- Hỗ trợ baseline và phân biệt phát hiện mới với phát hiện cũ.
- Có kết quả máy đọc được để tạo security gate.
- Có thể chạy offline hoặc trong network được kiểm soát nếu dữ liệu nhạy cảm.
- Có phiên bản, checksum/signature và nguồn phát hành được xác minh.
- Có cách cập nhật rule và theo dõi thay đổi.
- Có API hoặc integration quản lý finding và trạng thái remediation.

Cấu hình scanner là một phần của security control. Bảo vệ file rule, allowlist, baseline và workflow gọi scanner bằng code review và quyền ghi hạn chế. Không cho pull request không tin cậy tự sửa rule để bỏ qua phát hiện trong cùng lần chạy.

Pin phiên bản scanner hoặc image theo định danh đã xác minh. Ghi lại tool version, ruleset version, scan scope và policy version để có thể tái tạo kết quả.

## 7. Thiết kế security gate theo mức độ tin cậy

Một secret scanner chỉ có giá trị bảo vệ nếu phát hiện được chuyển thành hành động. Gate cần xác định loại finding nào chặn merge, publish hoặc deploy.

| Mức phát hiện | Hành động gợi ý |
|---|---|
| Credential thật, còn hiệu lực hoặc chưa rõ trạng thái | Chặn merge/publish; yêu cầu owner xác minh và xử lý |
| Private key hoặc signing material | Chặn ngay; kích hoạt quy trình incident và revoke/rotate |
| Credential đã xác nhận thu hồi | Ghi nhận remediation; kiểm tra bản sao và lịch sử |
| Pattern nghi ngờ nhưng chưa xác minh | Yêu cầu review có thời hạn; không in giá trị |
| Test fixture hoặc secret giả có bằng chứng | Có thể allowlist hẹp, gắn owner và kiểm tra lại |
| Secret trong artifact phát hành | Chặn publish/deploy và xử lý artifact đã tạo |
| Finding từ lịch sử cũ | Tạo finding có owner, ưu tiên theo trạng thái và phạm vi |

Gate cho pull request có thể chặn secret mới trong diff. Gate cho release cần kiểm tra thêm artifact và build outputs. Không cho phép một finding được miễn trừ toàn cục chỉ vì một repository đã xác nhận false positive.

Với hệ thống quan trọng, policy nên fail closed khi scanner không chạy, không tải được rule cần thiết hoặc kết quả không đầy đủ. Nếu có quy trình khẩn cấp, ngoại lệ phải được phê duyệt, có thời hạn và ghi audit.

## 8. Phân biệt secret thật với false positive

Scanner có thể phát hiện hash, UUID, test fixture, public key, sample token hoặc chuỗi ngẫu nhiên không phải credential. False positive cần được xác minh có bằng chứng, không chỉ đánh dấu ignore để pipeline chạy tiếp.

Quy trình xác minh:

1. Xác định loại rule và vị trí finding.
2. Kiểm tra ngữ cảnh sử dụng mà không hiển thị toàn bộ giá trị.
3. Xác định issuer/provider và loại credential.
4. Nếu an toàn và được phép, dùng cơ chế provider verification.
5. Kiểm tra secret có tồn tại trong secret manager hoặc inventory hay không.
6. Xác định giá trị là test fixture, placeholder, public identifier hay credential thật.
7. Ghi quyết định và bằng chứng, không sao chép giá trị vào ticket.
8. Nếu là false positive, tạo suppression hẹp theo fingerprint, path và rule.
9. Đặt owner, lý do và ngày xem xét lại cho suppression.
10. Kiểm tra suppression không che các finding khác hoặc secret mới cùng file.

Không dùng allowlist rộng theo thư mục như bỏ qua toàn bộ config hoặc test folder nếu những vùng đó có thể chứa credential thật. Không cho phép suppression theo chuỗi giá trị secret rõ ràng vì nó có thể bị lộ trong cấu hình. Ưu tiên fingerprint không thể đảo ngược hoặc finding ID của scanner.

## 9. Quét file cấu hình, workflow và script

Các file cấu hình thường chứa endpoint, token, credential hoặc đường dẫn tới secret. Cần quét các định dạng và vị trí phù hợp:

- YAML/JSON/TOML và file cấu hình ứng dụng.
- File environment như .env và bản sao theo môi trường.
- Workflow CI, reusable workflow và pipeline template.
- Dockerfile, Compose file và build definition.
- Terraform, Helm chart, Kubernetes manifest.
- Shell, PowerShell, Makefile và script build.
- Package manifest, lockfile và file cấu hình registry.
- Test fixture, mock response và snapshot.
- File cấu hình IDE hoặc local developer tooling nếu được commit.

Không phải mọi chuỗi có tên password đều là secret; một số chỉ là tên biến hoặc placeholder. Scanner cần phân tích ngữ cảnh và trả về vị trí, rule và fingerprint đã che. Người review không nên yêu cầu contributor dán secret vào pull request để chứng minh finding là false positive.

Kiểm tra cả cách workflow truyền secret. Một file YAML có thể không chứa giá trị secret nhưng ánh xạ secret vào job không tin cậy hoặc in environment ra log. Secret scanning cần phối hợp với workflow security review và policy kiểm tra quyền.

## 10. Quét container build context, image và layer

Container build có nhiều nơi secret có thể xuất hiện:

- File trong build context.
- Lệnh COPY hoặc ADD.
- ARG/ENV trong Dockerfile.
- Build logs và cache.
- Image config hoặc layer.
- File được tạo trong build stage.
- File được sao chép từ builder sang runtime stage.
- Container metadata và label.

Không chỉ quét image cuối. Secret có thể tồn tại trong layer trước dù file đã bị xóa ở layer sau. Một lệnh xóa file trong stage sau không xóa byte khỏi layer cũ.

Biện pháp:

- Dùng .dockerignore để loại file secret và dữ liệu không cần thiết khỏi build context.
- Dùng secret mount của builder thay vì ARG/ENV cho credential.
- Không COPY file environment, key hoặc credential vào image.
- Quét build context trước khi gửi tới remote builder.
- Quét image config và các layer theo khả năng scanner.
- Kiểm tra build cache và artifact tạm.
- Dùng multi-stage build để giới hạn nội dung runtime image.
- Kiểm tra image sau build và trước publish.

Secret mount giảm nguy cơ secret được lưu trong layer nhưng không ngăn build script đọc rồi in hoặc sao chép nó. Cần giới hạn tiến trình được cấp secret và kiểm tra output của bước build.

## 11. Quét dependency và đầu vào tải về

Dependency có thể chứa credential bị nhúng do lỗi đóng gói, file cấu hình thử nghiệm hoặc mã độc tìm cách thu thập secret từ runner. Scanner cần kiểm tra các đầu vào được tải về trong phạm vi phù hợp.

Các nguồn:

- Package archive và source distribution.
- Git submodule và vendored dependency.
- Build plugin, action và reusable workflow.
- Container base image và tool image.
- Binary/toolchain tải trong build.
- Script bootstrap và installer.
- File từ artifact repository hoặc external URL.

Kiểm soát:

- Chỉ tải từ registry và nguồn đã phê duyệt.
- Pin version/digest và xác minh integrity.
- Quét package/image theo policy.
- Xem xét lifecycle script và plugin có thể thực thi.
- Không cấp secret production cho bước cài dependency.
- Giới hạn network egress và quyền filesystem.
- Ghi dependency graph, source và digest vào bằng chứng build.

Không nên giả định package manager cache đã được quét vì package được tải trước đó. Cache có thể thay đổi hoặc chứa file không thuộc package ban đầu. Quét và xác minh nội dung được restore trước khi thực thi.

## 12. Kiểm tra environment, process và cách truyền secret

Secret có thể được cấp từ secret manager mà không xuất hiện trong repository. Tuy vậy, cách truyền vào tiến trình có thể làm lộ giá trị.

Rà soát:

- Secret được khai báo ở cấp workflow hay chỉ ở job/step cần thiết.
- Tiến trình con có kế thừa environment không.
- Shell tracing hoặc debug có in lệnh sau khi mở rộng biến không.
- CLI có nhận secret qua argv và làm lộ process listing không.
- Script có ghi environment hoặc config ra log không.
- Crash dump, telemetry hoặc test report có chứa memory/config không.
- File tạm có được tạo trong workspace hoặc thư mục upload không.
- Job không tin cậy có thể đọc environment của job khác trên runner dùng chung không.

Ưu tiên workload identity hoặc credential ngắn hạn. Khi phải truyền secret, dùng cơ chế được công cụ hỗ trợ và giới hạn phạm vi. Secret scanning trên file không thay thế kiểm soát environment và process; cần kết hợp policy runner và review script.

Không bật debug toàn cục trong job có secret. Nếu cần chẩn đoán, dùng dữ liệu giả và log có kiểm soát. Không in giá trị thật để kiểm tra masking.

## 13. Quét artifact, package, report và dữ liệu đầu ra

Một build có thể tạo ra artifact chứa secret dù source sạch. Ví dụ, test ghi request header vào report, build script đóng gói file cấu hình, hoặc binary nhúng credential từ biến môi trường.

Các đầu ra cần kiểm tra:

- Binary, archive và package.
- Container image và layer.
- Frontend bundle, source map và static asset.
- Test report, coverage, snapshot và debug bundle.
- SBOM, provenance metadata và deployment manifest.
- Log build, log test và diagnostic file.
- Artifact trung gian được chuyển giữa job.
- Release notes hoặc generated documentation nếu có dữ liệu cấu hình.

Đặt secret scanning sau build và trước publish. Nếu artifact được tạo ở một job rồi chuyển sang job khác, kiểm tra digest và quét nội dung trước khi cấp quyền publish. Artifact không được đưa vào registry chính thức nếu scanner không hoàn tất theo policy.

Một số định dạng binary hoặc archive cần unpack trong sandbox. Giới hạn kích thước, độ sâu giải nén, số lượng file và thời gian scan để tránh archive bomb hoặc tiêu thụ tài nguyên không kiểm soát. Không thực thi file đáng ngờ trong lúc quét.

## 14. Quản lý finding và remediation

Mỗi finding cần có định danh, mức độ, vị trí, owner và trạng thái. Không nên quản lý bằng cách copy secret vào ticket.

| Trường | Nội dung |
|---|---|
| Finding ID | Mã định danh scanner |
| Repository/commit | Nguồn phát hiện |
| File/path/line | Vị trí, không chứa giá trị thô |
| Rule/type | Loại secret hoặc pattern |
| Fingerprint | Dấu vân tay an toàn để deduplicate |
| Confidence/severity | Độ tin cậy và mức tác động |
| Credential owner | Nhóm hoặc dịch vụ chịu trách nhiệm |
| Status | New, triage, confirmed, revoked, remediated, false positive |
| Due date | Thời hạn xử lý theo policy |
| Evidence | Run ID, scan version, kết quả xác minh đã che |

Remediation cần xóa secret khỏi source hoặc dữ liệu không cần thiết, thay cách cấp credential và ngăn tái diễn. Nếu credential thật đã bị commit, thứ tự ưu tiên là revoke/rotate và đánh giá sử dụng bất thường. Sau đó mới xử lý bản sao trong Git history, artifact, cache và log theo retention policy.

Không chỉ sửa file để finding biến mất. Credential có thể còn hợp lệ và bản sao đã được clone hoặc tải xuống. Cần xác nhận credential cũ bị từ chối và consumer đã chuyển sang credential mới.

## 15. Ứng phó khi secret bị phát hiện trong thay đổi mã

Khi scanner phát hiện secret mới trong pull request hoặc commit:

1. Chặn merge hoặc publish theo policy.
2. Không hiển thị raw secret trong log, comment hoặc giao diện finding.
3. Xác định loại credential, owner và issuer.
4. Xác minh có phải secret thật hay fixture giả.
5. Nếu là credential thật hoặc chưa thể loại trừ, revoke/rotate ngay theo quy trình.
6. Kiểm tra audit của dịch vụ đích để tìm hoạt động bất thường.
7. Xóa giá trị khỏi source và thay bằng secret reference hoặc workload identity.
8. Đánh giá Git history, fork, mirror, cache, artifact và log đã chứa bản sao.
9. Cập nhật finding và bằng chứng credential cũ không còn hiệu lực.
10. Chạy lại scanner trên diff và phạm vi cần thiết.
11. Chỉ cho merge khi gate đạt hoặc ngoại lệ được phê duyệt hợp lệ.

Không yêu cầu contributor gửi credential thật cho reviewer hoặc incident channel. Nếu cần xác minh, dùng secret manager inventory, provider status API hoặc fingerprint được bảo vệ.

## 16. Xử lý secret trong artifact đã publish

Nếu secret xuất hiện trong package, image hoặc artifact đã phát hành, sự cố đã vượt khỏi phạm vi source repository.

Các bước:

- Chặn promote/deploy artifact bị ảnh hưởng.
- Xác định digest, version, registry và mọi release liên quan.
- Thu hồi/rotate credential có thể đã bị nhúng.
- Kiểm tra registry download/access logs nếu có.
- Đánh giá môi trường đã triển khai và người dùng có thể đã tải artifact.
- Publish artifact thay thế sau khi loại bỏ secret và xác minh build sạch.
- Thu hồi hoặc đánh dấu artifact cũ không còn được chấp nhận.
- Xử lý các bản sao theo retention, backup và incident response.
- Kiểm tra SBOM/provenance và scan result của artifact thay thế.
- Ghi rõ quyết định về version cũ và thời điểm thu hồi.

Xóa tag hoặc release entry không đảm bảo mọi bản sao biến mất. Package có thể đã được mirror, cache hoặc tải về. Credential phải được coi là đã phơi nhiễm nếu artifact có thể truy cập bởi principal ngoài phạm vi.

## 17. Suppression và ngoại lệ có kiểm soát

Một số finding có thể là false positive hoặc dữ liệu thử nghiệm có chủ đích. Suppression phải đủ hẹp để không che secret mới.

Mỗi suppression nên có:

- Finding fingerprint hoặc rule ID cụ thể.
- Repository và path chính xác.
- Lý do kỹ thuật và bằng chứng.
- Owner chịu trách nhiệm.
- Ngày hết hạn hoặc ngày review.
- Phạm vi môi trường và workflow.
- Điều kiện thu hồi nếu dữ liệu thay đổi.

Tránh các cách sau:

- Tắt rule toàn cục vì một finding.
- Bỏ qua toàn bộ thư mục config hoặc test.
- Cho phép mọi chuỗi có prefix giống token.
- Lưu giá trị secret rõ ràng trong suppression file.
- Cho contributor tự thêm suppression mà không review.
- Dùng baseline cũ để che finding mới.

Suppression không được dùng cho credential thật còn hiệu lực. Nếu cần giữ test fixture có hình dạng giống secret, dùng giá trị giả không có quyền và có tài liệu xác nhận. Có thể dùng scanner test mode hoặc synthetic canary theo hướng dẫn nhà cung cấp.

## 18. Bảo vệ scanner và tính toàn vẹn kết quả

Secret scanner cũng là thành phần của pipeline và cần được bảo vệ. Nếu attacker thay scanner, rule hoặc kết quả, security gate có thể báo sạch giả.

Kiểm soát:

- Pin scanner version hoặc image digest.
- Xác minh chữ ký/checksum của binary.
- Quản lý ruleset trong repository được bảo vệ.
- Giới hạn quyền sửa workflow và cấu hình scanner.
- Chạy scanner trong job có quyền đọc tối thiểu.
- Không cho mã pull request sửa policy để vô hiệu hóa scan.
- Lưu kết quả máy đọc được cùng run ID, commit SHA và tool version.
- Bảo vệ log/finding khỏi bị job contributor sửa.
- Kiểm tra scanner không upload source hoặc secret tới dịch vụ ngoài phạm vi.
- Theo dõi cập nhật rule và thay đổi hành vi.

Nếu scanner không chạy hoặc kết quả bị thiếu, trạng thái phải là inconclusive/fail theo policy, không được hiểu là không có secret. Gate cần phân biệt no findings với scan failed, partial scan và unsupported file.

## 19. Ví dụ workflow quét pull request và artifact

Ví dụ khái niệm:

~~~yaml
name: Secret checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  scan-changes:
    runs-on: isolated-runner
    steps:
      - name: Checkout reviewed range
        uses: vendor/checkout@FULL_REVIEWED_COMMIT_SHA
      - name: Scan source and history range
        run: secret-scanner scan --diff-base BASE_COMMIT --redact --format sarif
      - name: Build without release credentials
        run: ./scripts/build.sh
      - name: Scan build outputs
        run: secret-scanner scan-artifacts ./dist --redact
~~~

Ví dụ chỉ mô tả cấu trúc, không phải cấu hình copy trực tiếp. Cần thay action placeholder bằng commit SHA đã xác minh, cấu hình base commit đáng tin cậy và xác nhận scanner thực sự quét đúng diff/history. Với pull request từ fork, không cấp secret phát hành. Artifact đầu ra chỉ nên được upload sau khi scan đạt policy.

Trong pipeline release, thêm scan cho image/package và deployment bundle trước publish. Kết quả scan cần gắn với artifact digest để không thể dùng kết quả của một artifact khác.

## 20. Kiểm thử hiệu quả của secret scanning

Cần kiểm thử khả năng phát hiện và khả năng không làm lộ secret trong chính quá trình scan.

| Trường hợp | Kết quả mong muốn |
|---|---|
| Secret giả theo pattern đã biết trong diff | Scanner phát hiện và gate chặn |
| Secret giả chỉ nằm trong commit cũ | History scan phát hiện |
| Secret giả trong file cấu hình mới | Scanner chỉ rõ path và rule, che giá trị |
| Secret giả trong build output | Artifact scan phát hiện trước publish |
| Secret giả trong container layer cũ | Image/layer scan phát hiện nếu scanner hỗ trợ |
| Credential thật đã revoke | Finding được xử lý theo trạng thái, không xóa bằng chứng |
| UUID/hash không phải credential | Có quy trình false-positive hẹp |
| Scanner không chạy | Gate báo failed/inconclusive, không pass |
| Một định dạng file không hỗ trợ | Báo rõ phạm vi chưa quét |
| Suppression hết hạn | Finding được đánh giá lại |
| Pull request từ fork | Không nhận secret phát hành |
| Scanner output chứa raw value | Kiểm thử thất bại; sửa redaction trước khi triển khai |
| Artifact được thay sau scan | Digest mismatch, yêu cầu scan lại |

Dùng synthetic token hoặc canary không có quyền thật và theo đúng tài liệu scanner. Không tạo hoặc commit credential production để thử. Ghi kết quả expected/actual, tool version, ruleset version và commit SHA.

## 21. Chỉ số vận hành và SLA

Một số chỉ số giúp đánh giá chất lượng kiểm soát:

- Tỷ lệ repository được quét khi pull request và push.
- Tỷ lệ branch/repository đã được quét lịch sử.
- Tỷ lệ build artifact và container image được quét trước publish.
- Tỷ lệ scan hoàn tất đầy đủ so với scan failed/partial.
- Số secret mới bị chặn trước merge.
- Thời gian từ phát hiện đến revoke/rotate.
- Tỷ lệ finding có owner và thời hạn.
- Số suppression còn hiệu lực, sắp hết hạn và quá hạn.
- Tỷ lệ finding đã xác minh false positive có bằng chứng.
- Số artifact đã publish cần thu hồi do secret exposure.
- Tỷ lệ scanner/ruleset được cập nhật theo policy.
- Tỷ lệ kiểm thử synthetic secret đạt.

Không tối ưu bằng cách giảm số finding bằng cách nới rule hoặc tăng suppression. Theo dõi cả chất lượng phát hiện, phạm vi quét, thời gian xử lý và số lần credential bị lộ thực tế.

## 22. Những sai lầm thường gặp

- **Chỉ quét diff hiện tại:** bỏ sót secret trong lịch sử hoặc branch khác.
- **Chỉ quét source:** không thấy secret phát sinh trong build, report hoặc artifact.
- **Tin pre-commit hook:** hook có thể bị bỏ qua hoặc không được cài.
- **Chỉ dùng entropy:** tạo nhiều false positive và bỏ sót secret có cấu trúc thấp.
- **In raw finding để debug:** scanner tự tạo thêm bản sao secret trong log.
- **Xóa secret nhưng không revoke:** credential cũ vẫn có thể được sử dụng.
- **Tắt rule quá rộng:** che cả finding mới và secret thật.
- **Không quét container layer:** secret còn trong layer dù file đã xóa ở layer sau.
- **Cấp secret cho job chạy mã không tin cậy:** mã có thể đọc và exfiltrate credential trước khi scanner hoàn tất.
- **Coi scan không có finding là pass dù scan lỗi:** tạo false assurance.
- **Không kiểm tra cache và artifact trung gian:** secret tiếp tục tồn tại sau khi source đã sạch.
- **Không liên kết scan result với digest:** kết quả có thể bị dùng cho artifact khác.

## 23. Tiêu chí hoàn thành một vòng secret scanning

Một pipeline có thể được xem là quét secret có kiểm soát khi:

1. Secret types và dữ liệu cần bảo vệ được định nghĩa.
2. Pull request, commit, history và branch liên quan được quét theo policy.
3. File cấu hình, workflow, script và manifest nằm trong phạm vi.
4. Build context, dependency, cache và workspace được đánh giá.
5. Artifact, image, report và deployment bundle được quét trước publish/deploy.
6. Scanner và ruleset được pin, xác minh và bảo vệ khỏi thay đổi trái phép.
7. Kết quả được redact và không tạo thêm bản sao secret.
8. Gate phân biệt no finding, finding, scan failure và partial coverage.
9. Finding có owner, severity, trạng thái và SLA.
10. False positive/suppression có fingerprint, lý do, owner và ngày review.
11. Credential thật bị lộ được revoke/rotate và kiểm tra sử dụng bất thường.
12. Artifact đã publish có secret được chặn, đánh giá và thay thế.
13. Có kiểm thử synthetic secret cho source, history, build output và image.
14. Scan result liên kết với commit, run, tool version và artifact digest.
15. Có audit và báo cáo coverage để xác định vùng chưa được quét.

Nếu một loại dữ liệu không được scanner hỗ trợ, hãy ghi nhận khoảng trống và dùng biện pháp bổ sung như giải nén trong sandbox, pattern custom, DLP hoặc review chuyên biệt. Không đánh dấu toàn pipeline an toàn khi chỉ một phần source đã được quét.

## 24. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ triển khai secret scanning trong CI/CD:

- **OWASP Secrets Management Cheat Sheet:** vòng đời, cấp phát, lưu trữ và thu hồi secret.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro pipeline, runner, workflow và credential.
- **GitHub secret scanning documentation:** phát hiện secret trong repository, push protection và custom patterns.
- **GitLab Secret Detection documentation:** quét secret trong repository và pipeline.
- **Gitleaks documentation:** phát hiện secret trong Git repository và cấu hình rule.
- **TruffleHog documentation:** phát hiện và xác minh credential theo nguồn được hỗ trợ.
- **NIST SP 800-61:** quy trình xử lý sự cố an ninh.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ quy trình phát triển và build.

Tính năng, loại credential được nhận diện và cách xác minh khác nhau giữa công cụ và phiên bản. Hãy kiểm tra tài liệu hiện hành, bảo vệ dữ liệu scan và thử bằng synthetic credential. Mục tiêu là phát hiện secret trong thay đổi mã cũng như mọi đầu vào/đầu ra quan trọng của build, ngăn credential bị phát hành và chứng minh bằng audit rằng finding đã được xử lý.
