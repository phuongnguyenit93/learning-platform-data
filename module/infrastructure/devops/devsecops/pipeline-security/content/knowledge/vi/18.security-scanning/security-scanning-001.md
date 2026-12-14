# Phân bố kiểm tra theo giai đoạn và mức quyền của job

Trong module **DEVSECOPS_PIPELINE_SECURITY**, security scanning cần được đặt đúng vị trí trong vòng đời CI/CD và chạy với quyền phù hợp với loại mã mà job xử lý. Một pipeline có thể kiểm tra source, dependency, secret, cấu hình hạ tầng, container image, artifact và môi trường triển khai. Nếu dồn mọi kiểm tra vào một job có quyền ghi repository, đọc secret và truy cập production, một scanner hoặc dependency bị khai thác có thể biến chính bước bảo vệ thành đường xâm nhập.

Thiết kế hiệu quả phân bố kiểm tra theo các giai đoạn: trước khi merge, trong build, trước khi publish, trước deploy và sau deploy. Mỗi job chỉ nhận dữ liệu và quyền cần thiết. Job xử lý pull request hoặc mã từ fork được xem là có thể thực thi nội dung không tin cậy; job ký, publish hoặc deploy chỉ chạy sau khi các điều kiện tin cậy và phê duyệt đã đạt. Kết quả scan phải gắn với commit hoặc artifact digest cụ thể để không bị dùng nhầm cho một phiên bản khác.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân bố SAST, secret scanning, SCA, IaC scanning, container scanning, DAST và runtime checks vào các giai đoạn phù hợp.
- Phân biệt kiểm tra nhanh cho pull request với kiểm tra sâu cho release và production.
- Phân vùng job theo trust tier và cấp quyền tối thiểu cho từng job.
- Tách job phân tích mã chưa tin cậy khỏi job có secret, quyền ghi, quyền ký hoặc quyền deploy.
- Thiết kế security gate dựa trên severity, exploitability, phạm vi và policy.
- Liên kết scan result với commit SHA, artifact digest, SBOM, provenance và deployment.
- Xử lý finding, false positive, exception và kết quả scanner không khả dụng theo quy trình có kiểm toán.

## 1. Nguyên tắc phân bố kiểm tra

Không có một bước scan duy nhất có thể phát hiện mọi rủi ro. Mỗi kỹ thuật quan sát một lớp khác nhau và có thời điểm hiệu quả riêng.

| Nguyên tắc | Cách áp dụng |
|---|---|
| Kiểm tra sớm | Phát hiện lỗi dễ sửa khi lập trình hoặc tạo pull request, trước khi thay đổi được merge. |
| Kiểm tra đúng đối tượng | SAST kiểm tra source; SCA kiểm tra dependency; container scan kiểm tra image; DAST kiểm tra ứng dụng đang chạy; runtime monitoring kiểm tra trạng thái thực tế. |
| Quyền tối thiểu | Scanner chỉ đọc source hoặc artifact; chỉ cấp quyền upload report khi thật sự cần và giới hạn vào đúng project. |
| Tách trust tier | Mã PR/fork chạy ở vùng untrusted; job release, signing và deploy dùng runner/identity riêng. |
| Gate theo bằng chứng | Kết quả phải gắn commit, digest, tool version, rule set và thời điểm; không dùng report cũ cho artifact mới. |
| Fail closed có chủ đích | Kiểm tra bắt buộc không chạy hoặc không thể xác minh thì không được giả định là PASS. |
| Có đường xử lý finding | Mỗi finding có severity, owner, SLA, trạng thái và exception có thời hạn nếu được chấp nhận. |

Đặt scan sớm giúp phản hồi nhanh, nhưng kiểm tra ở giai đoạn sau vẫn cần thiết vì artifact thực tế có thể chứa dependency, generated code hoặc cấu hình không thể xác định đầy đủ từ source diff. Các lớp kiểm tra phải bổ sung cho nhau.

## 2. Bản đồ kiểm tra theo vòng đời CI/CD

Một cách tổ chức tham khảo:

| Giai đoạn | Kiểm tra chính | Đối tượng | Quyền job nên có |
|---|---|---|---|
| Developer/local | IDE lint, secret pre-commit, SAST nhẹ, dependency advisory | File đang sửa và dependency khai báo | Chạy cục bộ; không cần credential CI hoặc production. |
| Pull request | SAST, secret scan, SCA, IaC scan, workflow/config lint, license policy | Diff và source revision chưa merge | Read-only source; không secret production, không deploy, không quyền ghi repository. |
| Merge/trusted build | SAST đầy đủ, SCA resolution, build validation, SBOM, provenance, build-time checks | Commit đã qua review và dependency đã khóa | Read source/dependency; ghi artifact vào vùng build riêng; không có quyền production. |
| Pre-publish/release | Container/image scan, binary scan, license, signature/provenance verify, artifact policy | Artifact digest cụ thể | Đọc artifact và report; quyền publish/sign tách riêng theo job/service. |
| Pre-deploy | DAST, API/integration test, config validation, admission policy, approval | Artifact đã xác minh và môi trường test/staging | Quyền môi trường thử nghiệm có giới hạn; production credential chỉ ở deploy job riêng. |
| Deploy | Verify digest/signature/provenance, policy và approval | Artifact digest và deployment request | Quyền deploy đúng service/environment; không build source hoặc chạy PR script. |
| Post-deploy/runtime | Runtime vulnerability/config checks, drift, image inventory, telemetry | Workload đang chạy và trạng thái thực tế | Read-only observability; remediation qua workflow đặc quyền riêng. |

Không phải dự án nào cũng cần mọi scanner ở mọi stage. Chọn theo kiến trúc, ngôn ngữ, mức độ nhạy cảm và threat model. Tuy nhiên, việc bỏ một kiểm tra bắt buộc phải là quyết định có owner và lý do, không phải hệ quả ngẫu nhiên của pipeline thiếu job.

## 3. Phân loại scanner và thời điểm sử dụng

| Loại kiểm tra | Tìm kiếm điều gì? | Thời điểm phù hợp | Lưu ý về quyền và giới hạn |
|---|---|---|---|
| SAST | Lỗi trong source như injection, unsafe deserialization, path traversal và kiểm soát truy cập sai | PR và trusted build | Parser/analyzer xử lý source không tin cậy; chạy sandbox, không cấp secret. |
| Secret scanning | Credential, private key, token hoặc secret vô tình commit | Pre-commit, PR, repository history và định kỳ | Không cần secret production để phát hiện secret; report cần che giá trị nhạy cảm. |
| SCA | Dependency dễ bị tổn thương, license, package không được phép và dependency bắc cầu | PR, dependency update và release | Resolve dependency có thể chạy script; giới hạn network và credential registry. |
| IaC scanning | Cấu hình cloud, Kubernetes, Terraform, Dockerfile và policy sai | PR và trước apply/deploy | Không cấp quyền cloud apply cho job chỉ phân tích file. |
| Container/image scanning | OS package, library, malware, cấu hình image và base image | Sau build, trước publish/deploy | Scanner chỉ cần đọc image; không dùng Docker socket đặc quyền nếu có thể tránh. |
| Binary/artifact scanning | File thực thi, malware, metadata, signature và component inventory | Pre-publish và release | Gắn report với digest; xử lý artifact trong sandbox. |
| DAST | Hành vi ứng dụng đang chạy, endpoint, auth flow và lỗi runtime | Staging/pre-deploy hoặc kiểm tra định kỳ | Dùng target được phép, test identity riêng và dữ liệu giả lập; tránh scan tùy tiện production. |
| API/security testing | Authorization, schema, input validation, rate limit và business logic | PR có môi trường ephemeral, staging và release | Credential test scope hẹp; không dùng token production rộng. |
| Runtime/config monitoring | Drift, package thực tế, image digest, cấu hình và hành vi đáng ngờ | Sau deploy, liên tục hoặc theo lịch | Chủ yếu read-only; remediation cần workflow riêng có phê duyệt. |
| Supply-chain/provenance verification | Nguồn source, builder, dependency materials, chữ ký và attestation | Build, publish và deploy | Verifier dùng trust policy được quản lý; không tin metadata tự khai báo từ job không tin cậy. |

SAST, SCA và secret scanning thường phù hợp với PR vì có thể phản hồi sớm. Image scanning chỉ có đầy đủ đối tượng sau khi image được tạo. DAST cần ứng dụng đang chạy. Provenance và digest verification có ý nghĩa ở build/publish/deploy khi artifact identity đã tồn tại.

## 4. Phân vùng job theo mức độ tin cậy

Mức quyền của job phải dựa trên mã và dữ liệu mà job xử lý, không chỉ dựa trên tên stage. Một job PR có thể chạy test script, package lifecycle hook, build plugin hoặc action từ revision chưa được chấp nhận. Vì vậy, coi nội dung PR/fork là có thể thực thi mã tùy ý.

| Trust tier | Ví dụ job | Quyền nên cấp | Không cấp theo mặc định |
|---|---|---|---|
| Untrusted validation | PR từ fork, SAST, secret scan, lint và test không cần credential | Read-only source, quyền tải rule/data công khai hoặc qua proxy giới hạn | Secret production, write token, signing key, publish permission, deploy permission, cloud admin. |
| Trusted validation | PR nội bộ đã đáp ứng điều kiện review hoặc branch được bảo vệ | Read source, dependency proxy read, ghi report vào project scope | Quyền production và quyền sửa policy. |
| Trusted build | Build từ commit đã merge/được chấp nhận | Đọc source/materials, ghi artifact vào staging namespace riêng | Deploy production, registry admin, signing key thô. |
| Release verification | Scan artifact, verify SBOM/provenance/signature và gate | Đọc artifact theo digest, đọc report và policy | Sửa artifact, bypass gate hoặc quyền deploy. |
| Signing/publishing | Ký hoặc publish artifact đã đạt gate | Identity ký/publish ngắn hạn, chỉ cho artifact/repository được giao | Checkout và thực thi source PR, quyền quản trị toàn registry. |
| Deployment | Đưa digest đã xác minh vào environment | Deploy đúng service/environment; approval context | Build, dependency install, token ghi source và quyền trên môi trường khác. |
| Runtime observation | Thu thập inventory, drift và telemetry | Read-only API/agent permission | Thay đổi workload trực tiếp hoặc xóa audit log. |

Không dùng chung runner, workspace, Docker daemon, writable cache hoặc home directory giữa untrusted validation và job có đặc quyền. Nếu nền tảng không thể cách ly đủ, dùng runner ephemeral hoặc dịch vụ scan tách biệt; không đặt job PR lên host có credential production.

## 5. Quyền tối thiểu cho scanner và bước thu thập kết quả

Một scanner thường cần đọc source, dependency metadata hoặc artifact. Nó không cần quyền deploy chỉ vì pipeline sau đó có bước deploy. Tách quyền phân tích khỏi quyền gửi report, ký và triển khai.

Thiết kế quyền:

- Source checkout dùng token read-only và tắt persist credential sau checkout nếu không cần.
- Scanner đọc workspace hoặc artifact được cấp; không có quyền ghi repository.
- Dependency scanner dùng registry read token giới hạn namespace, chỉ trong bước fetch cần thiết.
- Secret scanner không nhận secret thật để tìm secret đã commit; report phải che giá trị.
- IaC scanner chỉ phân tích file; không cần cloud credential để apply.
- Container scanner đọc image từ registry; dùng credential pull-only.
- Report uploader dùng token ngắn hạn chỉ ghi finding vào project tương ứng.
- Signing service chỉ ký digest sau khi policy đạt; private key không xuất hiện trong runner.
- Deployment job nhận identity riêng theo environment và service.

### Tách scan khỏi upload report khi cần

Một scanner có thể chạy trên source chưa tin cậy và tạo report. Nếu việc upload report cần token có quyền ghi, tách bước upload thành một job nhỏ chỉ nhận report đã được kiểm tra định dạng, không chạy lại script từ source. Job upload dùng token ngắn hạn, scope hẹp và không checkout mã PR nếu không cần.

Điều này giảm khả năng mã độc trong source đọc token report uploader. Nếu report có thể chứa source snippet, path nội bộ hoặc secret, lọc và giới hạn quyền truy cập trước khi gửi tới dịch vụ bên ngoài.

## 6. Kiểm tra ở developer và pre-commit

Kiểm tra tại máy phát triển giúp phát hiện vấn đề trước khi mở pull request. Có thể dùng IDE plugin, formatter/linter, secret detection và dependency advisory.

Các kiểm tra phù hợp:

- Pre-commit secret scanning để ngăn token hoặc private key được thêm vào commit.
- Linter và SAST nhẹ để phát hiện pattern nguy hiểm.
- Dependency update/advisory check khi thay manifest hoặc lockfile.
- IaC lint cho Terraform, Kubernetes manifest và Dockerfile.
- Kiểm tra chữ ký commit/tag nếu quy trình yêu cầu.

Local checks tăng tốc phản hồi nhưng có thể bị bỏ qua hoặc cấu hình khác nhau giữa máy. Chúng không thay thế CI gate. CI phải chạy lại kiểm tra bắt buộc trên revision được đánh giá và ghi nhận phiên bản tool/rule set.

Không yêu cầu developer đưa production secret vào máy chỉ để chạy scanner. Dữ liệu cần thiết nên là rule database, dependency metadata hoặc test fixture không nhạy cảm.

## 7. Pull request: ưu tiên phản hồi nhanh và cách ly

PR là điểm thích hợp để kiểm tra source diff và ngăn lỗi trước merge. Với PR từ fork, job có thể thực thi mã do người ngoài kiểm soát. Vì vậy, workflow cần tránh event/permission combination có thể cấp secret hoặc write token cho mã fork.

Bộ kiểm tra PR thường gồm:

- SAST trên diff hoặc toàn source theo ngưỡng thời gian.
- Secret scanning trên diff và kiểm tra lịch sử phù hợp.
- SCA và license policy trên manifest/lockfile.
- IaC, Dockerfile, Kubernetes YAML và workflow lint.
- Kiểm tra dependency source mapping và action pinning.
- Test/lint trong runner cách ly, không có secret production.
- Kiểm tra thay đổi permission, CODEOWNERS và branch protection.

### PR gate không nên tạo quyền phát hành

Job PR chỉ tạo kết quả validation. Nó không được cấp quyền publish package, ký artifact release, sửa branch protection hoặc deploy production. Nếu cần test tích hợp có credential, sử dụng credential thử nghiệm scope hẹp và môi trường ephemeral; với fork không tin cậy, tránh cấp credential có thể truy cập tài nguyên nội bộ.

Một PR gate có thể fail khi phát hiện secret mới, dependency bị cấm hoặc lỗi nghiêm trọng theo policy. False positive phải được xử lý qua finding/exception có owner, không bằng cách tắt scanner cho toàn repository.

## 8. Merge và trusted build

Sau khi thay đổi được review và merge vào branch được bảo vệ, pipeline có thể chạy build đầy đủ và tạo artifact. Đây là thời điểm phù hợp để mở rộng kiểm tra dependency, build configuration, toolchain và source-to-artifact traceability.

Kiểm tra nên gồm:

- Chạy lại SAST và policy checks trên commit chính xác sẽ build.
- Resolve dependency từ lockfile, registry nội bộ và digest đã xác minh.
- Quét dependency trực tiếp/bắc cầu và kiểm tra license.
- Quét IaC, Dockerfile, build script và workflow.
- Ghi nhận toolchain/base image và materials thực tế.
- Build trong runner sạch, không có quyền production.
- Tạo SBOM và provenance gắn với artifact digest.
- Kiểm tra artifact output và generated files nếu chúng được đóng gói.

Không coi trạng thái PR PASS là đủ cho release nếu artifact được build từ commit khác, dependency đã thay đổi hoặc toolchain image đã được cập nhật. Kết quả phải liên kết với đúng commit và materials thực tế.

## 9. Trước publish: kiểm tra artifact cuối cùng

Sau build, scanner cần kiểm tra artifact được publish chứ không chỉ source. Artifact có thể chứa binary, dependency vendored, OS package, generated code hoặc file tải trong build.

Các bước phù hợp:

1. Tính digest và lưu artifact trong staging registry/repository.
2. Quét container/image và OS package nếu là OCI image.
3. Quét binary/archive và tạo hoặc kiểm tra SBOM.
4. Xác minh chữ ký/provenance của builder và materials.
5. Đánh giá CVE, license, malware và policy về package nguồn.
6. Kiểm tra artifact không chứa secret, debug file hoặc file ngoài phạm vi.
7. Gắn kết quả với digest, tool version, rule set và thời điểm.
8. Chỉ publish/promote khi security gate đạt và approval cần thiết đã có.

Scanner cần quyền đọc artifact. Quyền publish hoặc ký nên thuộc job/service riêng, nhận digest và bằng chứng đã kiểm tra. Không cho scanner có quyền rộng tự sửa artifact rồi tiếp tục báo PASS trên nội dung đã thay đổi.

## 10. Trước deploy: kiểm tra ứng dụng đang chạy và cấu hình đích

Một số rủi ro chỉ xuất hiện khi ứng dụng chạy hoặc khi cấu hình môi trường được áp dụng. Trước deploy, pipeline có thể chạy DAST, API security tests, integration tests, configuration validation và policy verification trên artifact đã xác minh.

Kiểm tra có thể gồm:

- DAST trên staging hoặc ephemeral environment với target được cho phép.
- API test cho authentication, authorization, input validation và rate limiting.
- Kiểm tra cấu hình TLS, header, CORS, endpoint và exposure.
- IaC/manifest scan trên rendered deployment configuration.
- Xác minh image/package digest, chữ ký, provenance và approval.
- Kiểm tra secret reference, network policy, service account và security context.
- Xác nhận rollback artifact có digest đã biết và còn được phép sử dụng.

DAST nên dùng test data và test identity; tránh ghi/xóa dữ liệu người dùng thật. Không chạy scan chủ động lên production hoặc hệ thống bên thứ ba nếu chưa có phạm vi và phê duyệt rõ ràng.

### Tách quyền test và quyền deploy

Job DAST cần quyền truy cập target test và có thể cần credential thử nghiệm. Nó không cần quyền deploy production. Job deploy nhận digest và approval sau khi test đạt; không chạy lại DAST script hoặc test harness từ PR trong môi trường có production credential.

## 11. Sau deploy: xác minh trạng thái thực tế

Security gate không kết thúc ở trạng thái deployment thành công. Runtime có thể khác desired state do drift, sidecar injection, node image khác hoặc thay đổi thủ công.

Kiểm tra sau deploy:

- Thu thập image/package digest thực tế đang chạy.
- Đối chiếu với digest được phê duyệt và deployment record.
- Kiểm tra runtime configuration, service account, capability, mount và network exposure.
- Theo dõi vulnerability/advisory mới ảnh hưởng tới package đang chạy.
- Phát hiện drift trong manifest, image reference, binary và configuration.
- Quan sát log/telemetry cho hành vi bất thường và endpoint mới.
- Kiểm tra rollout/canary coverage và các replica còn chạy phiên bản cũ.

Job quan sát nên dùng read-only permission. Nếu phát hiện cần remediation, tạo ticket hoặc yêu cầu một workflow có quyền riêng thực hiện thay đổi; không cấp quyền ghi production rộng cho scanner liên tục.

## 12. Ma trận job và quyền tham khảo

Ma trận sau minh họa cách giới hạn quyền theo công việc. Tên permission cụ thể phụ thuộc CI platform và cloud provider.

| Job | Input | Credential | Quyền ghi | Network |
|---|---|---|---|---|
| PR source scan | Source PR và rule set | Không có secret hoặc chỉ token đọc rule công khai | Không ghi source/artifact; report tạm | Chỉ tới rule service/proxy cần thiết. |
| PR dependency scan | Manifest/lockfile và metadata registry | Token đọc package scope hẹp nếu bắt buộc | Không publish | Qua proxy/mirror đã duyệt. |
| PR IaC scan | Terraform/manifest/Dockerfile | Không cần cloud credential | Không apply resource | Thường không cần network. |
| Trusted build | Commit đã merge và materials đã xác minh | Identity đọc dependency | Ghi artifact vào staging | SCM, proxy, registry và service cần thiết. |
| Artifact scan | Artifact theo digest | Credential pull-only | Report vào store riêng nếu cần | Registry và dịch vụ scanner. |
| Attestation/signing | Digest, provenance input và policy result | Workload identity tới signing service | Tạo attestation/signature | KMS/attestation service theo allowlist. |
| Publish | Artifact đã qua gate | Token publish scope hẹp | Ghi repository release cụ thể | Registry đích. |
| DAST staging | App staging và test account | Credential thử nghiệm | Có thể tạo dữ liệu test trong target được phép | Chỉ staging endpoints. |
| Deploy production | Digest, approval và manifest đã kiểm tra | OIDC/credential ngắn hạn theo environment | Thay đổi đúng service/environment | Control plane/deployment endpoint cần thiết. |
| Runtime audit | Inventory/telemetry | Read-only identity | Không sửa workload | API/observability endpoint cần thiết. |

Không để một job sở hữu đồng thời quyền đọc secret, ghi source, publish artifact và deploy production. Nếu có một bước tích hợp buộc phải dùng nhiều quyền, chia thành job nhỏ hoặc service boundary và ghi rõ lý do, owner cùng biện pháp giảm thiểu.

## 13. Thiết kế security gate và ngưỡng chặn

Scanner thường tạo nhiều finding với mức độ khác nhau. Gate cần dựa trên policy được quản lý tập trung, có severity, exploitability, exposure, asset criticality và khả năng khắc phục.

Một policy tham khảo:

| Finding | Xử lý gợi ý |
|---|---|
| Secret hợp lệ bị phát hiện trong source | Chặn merge/release; thu hồi và rotate secret, sau đó xử lý lịch sử theo policy. |
| Critical exploitable vulnerability trong artifact production | Chặn publish/deploy trừ khi có exception khẩn cấp được phê duyệt theo quy trình. |
| High vulnerability có exploitability hoặc exposure đáng kể | Chặn theo SLA/policy hoặc yêu cầu security approval có thời hạn. |
| IaC mở quyền công khai hoặc cấp admin không cần thiết | Chặn apply/deploy cho resource liên quan. |
| License không được phép | Chặn phân phối theo policy pháp lý; chuyển owner xử lý. |
| Medium/Low finding | Tạo ticket, theo dõi SLA và cân nhắc gate theo loại hệ thống. |
| Scanner lỗi hoặc report thiếu | Đánh dấu unverifiable; xử lý theo yêu cầu bắt buộc, không tự coi là PASS. |

Không nên dùng severity đơn lẻ làm quyết định tự động cho mọi dự án. Một lỗi medium trong thành phần internet-facing có thể có tác động lớn; một CVE critical trong package không được sử dụng hoặc không thể khai thác có thể cần đánh giá ngữ cảnh. Mọi ngoại lệ cần ghi lý do, owner, thời hạn, phạm vi artifact và người phê duyệt.

### Fail closed và fail open

- **Fail closed:** gate từ chối khi kiểm tra bắt buộc thất bại, report không có hoặc verifier không thể xác minh. Phù hợp với signing, release và production policy nhạy cảm.
- **Fail open có kiểm soát:** chỉ dùng khi policy xác định rõ một kiểm tra không bắt buộc hoặc có cơ chế dự phòng được phê duyệt; phải ghi finding và thời hạn khắc phục.

Không để lỗi timeout, scanner crash hoặc API không phản hồi được diễn giải thành PASS. Trạng thái `skipped`, `error`, `unavailable` và `not applicable` phải khác `passed`.

## 14. Chất lượng kết quả scan và liên kết bằng chứng

Một kết quả scan chỉ hữu ích nếu biết nó kiểm tra đối tượng nào, bằng công cụ/rule nào và vào thời điểm nào.

Mỗi report nên ghi:

- Repository, commit SHA và branch/ref nếu scan source.
- Artifact name/version và digest nếu scan artifact.
- Environment/target ID nếu scan ứng dụng đang chạy.
- Scanner name, version, configuration và rule set/database version.
- Thời điểm scan và thời điểm dữ liệu vulnerability được cập nhật.
- Finding ID, severity, confidence, location/component và evidence cần thiết.
- Trạng thái gate, policy version và lý do allow/deny.
- Exception ID, owner, expiry và approval nếu có.

Không tái sử dụng kết quả scan cũ cho digest mới chỉ vì package version hoặc tag giống nhau. Khi source commit, dependency, image hoặc cấu hình scan thay đổi, xác định phần kiểm tra cần chạy lại. Với vulnerability database cập nhật, có thể cần re-evaluate artifact đã publish theo policy.

### Chuẩn hóa report

Nếu nhiều scanner dùng định dạng khác nhau, có thể chuyển findings sang định dạng chung như SARIF hoặc schema nội bộ. Khi chuyển đổi, giữ scanner source, rule ID, severity gốc và location để không làm mất ngữ cảnh. Không gộp findings trùng nhau bằng cách xóa bằng chứng; hãy liên kết chúng với một issue tổng hợp.

## 15. False positive, suppression và exception

False positive có thể xảy ra do scanner hiểu sai luồng dữ liệu, dependency không được sử dụng hoặc rule không phù hợp với framework. Tuy nhiên, tắt rule hoặc thêm suppression rộng có thể che giấu lỗi thật.

Quy trình xử lý:

1. Xác định finding, scanner/rule ID và revision/digest bị ảnh hưởng.
2. Xem xét source context, data flow, reachability và cấu hình runtime.
3. Ghi lý do kỹ thuật, bằng chứng và reviewer.
4. Nếu là false positive, suppression phải giới hạn đúng rule/path/component và có ngày xem xét lại.
5. Nếu là accepted risk, ghi owner, business justification, compensating control và expiry.
6. Theo dõi finding khi source/dependency thay đổi; không mặc định suppression vẫn hợp lệ.

Không dùng `ignore all`, tắt scanner cho toàn repository hoặc loại trừ toàn thư mục nhạy cảm để làm pipeline xanh. Exception phải hẹp, có thể truy vấn và hết hạn.

## 16. Bảo vệ scanner và dữ liệu mà scanner xử lý

Scanner cũng là phần mềm chạy trong pipeline. Nó có parser, plugin, rule engine, database và đôi khi tải dữ liệu từ mạng. Một file source hoặc archive độc hại có thể khai thác lỗi trong scanner.

Biện pháp:

- Pin scanner image/binary và phiên bản rule set; cập nhật qua review.
- Chạy trong container/VM sandbox, user không đặc quyền và resource limit.
- Không mount Docker socket, host filesystem hoặc credential directory vào scanner job.
- Không cấp secret production cho scanner.
- Hạn chế network egress tới update service, registry và report endpoint cần thiết.
- Kiểm soát plugin/custom rule và nguồn rule database.
- Giới hạn kích thước archive, số file, recursion và thời gian phân tích.
- Tách report uploader có token khỏi job phân tích mã không tin cậy khi cần.
- Bảo vệ report khỏi chứa secret hoặc source snippet nhạy cảm không cần thiết.

Không chạy scanner với quyền root hoặc privileged chỉ vì nó cần đọc image. Ưu tiên lấy image qua registry credential read-only và phân tích trong môi trường cách ly. Nếu công cụ yêu cầu quyền cao, ghi rõ lý do, phạm vi, biện pháp sandbox và người sở hữu.

## 17. Ví dụ pipeline phân tách theo giai đoạn và quyền

Ví dụ GitHub Actions dưới đây minh họa các job riêng cho PR validation, trusted build, artifact scan và deploy. Các action được biểu diễn bằng placeholder commit SHA; trong triển khai thực tế phải pin bằng SHA đầy đủ đã review. Tên runner label cũng là ví dụ và chỉ có ý nghĩa nếu runner group thực sự được cách ly.

```yaml
name: secure-pipeline

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  pr_checks:
    if: github.event_name == 'pull_request'
    runs-on: [self-hosted, ephemeral-untrusted]
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run source and configuration scans
        run: ./trusted-tools/run-pr-scans --sast --secrets --sca --iac

  trusted_build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: [self-hosted, ephemeral-trusted-build]
    permissions:
      contents: read
    steps:
      - name: Checkout merged revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build and generate metadata
        run: ./trusted-tools/build-and-create-sbom
      - name: Upload staging artifact
        run: ./trusted-tools/publish-to-staging --immutable-digest

  artifact_gate:
    needs: [trusted_build]
    runs-on: [self-hosted, ephemeral-scan]
    permissions: {}
    steps:
      - name: Scan artifact by digest
        run: ./trusted-tools/scan-verify-provenance-and-policy

  deploy_production:
    needs: [artifact_gate]
    environment: production
    runs-on: [self-hosted, dedicated-deploy]
    permissions:
      id-token: write
    steps:
      - name: Verify approval and deploy digest
        run: ./trusted-tools/verify-approval-and-deploy-by-digest
```

Đây là ví dụ cấu trúc, không phải workflow hoàn chỉnh có thể chạy nguyên trạng. Cần truyền artifact/digest giữa job bằng cơ chế được bảo vệ; định nghĩa rõ `artifact_gate` và điều kiện fail; cấu hình branch protection, environment approval, runner group và OIDC trust policy. Job PR không có secret production hoặc write permission. Job deploy không checkout và thực thi source PR; nó nhận digest đã xác minh từ release record. Các script `trusted-tools` phải đến từ image/tool repository được quản lý, không lấy từ nội dung PR không tin cậy.

Điều kiện `github.ref` không thay thế branch protection hoặc xác minh nguồn workflow. Một workflow được sửa trong PR có thể thay đổi các bước của chính nó; bảo vệ workflow template và reusable workflow bằng review, pin revision và policy riêng.

## 18. Tránh cấp quyền qua event và workflow context

Một số CI platform có event context khác nhau về token, secret và quyền. Cấu hình sai có thể làm job xử lý fork nhận quyền của repository hoặc chạy workflow từ revision không được tin cậy.

Kiểm soát cần có:

- Kiểm tra quyền mặc định của token và đặt permission tối thiểu ở workflow/job.
- Không bật quyền ghi cho toàn workflow nếu chỉ một job cần upload report.
- Không cấp OIDC role nhạy cảm cho job PR/fork.
- Không dùng event có quyền cao để chạy lại code từ pull request chưa tin cậy mà không kiểm soát revision.
- Bảo vệ environment secrets bằng approval và branch/ref restriction.
- Tách reusable workflow có quyền cao khỏi workflow caller không tin cậy.
- Pin action và reusable workflow theo commit SHA.
- Kiểm tra ai có thể sửa workflow, runner label, environment protection và secret mapping.

Đọc kỹ mô hình permission của nền tảng CI đang dùng; tên event tương tự không có nghĩa quyền giống nhau. Test bằng một repository thử nghiệm để xác minh token scope và claims thực tế.

## 19. Tích hợp security gate mà không tạo điểm mù

Gate cần biết kiểm tra nào bắt buộc ở giai đoạn nào. Một ma trận policy giúp tránh tình trạng job có thể bị bỏ qua mà không ai nhận ra.

Ví dụ:

| Điều kiện | PR | Trusted build | Pre-publish | Pre-deploy | Runtime |
|---|---|---|---|---|---|
| Secret finding mới | Chặn | Chặn | Kiểm tra lại artifact | Không áp dụng trực tiếp | Phát hiện credential đã lộ nếu có nguồn telemetry |
| SAST critical/high theo policy | Chặn merge | Chặn build/release | Báo cáo theo commit | Không thay thế kiểm tra artifact | Không áp dụng trực tiếp |
| Dependency policy/CVE | Chặn dependency mới không được phép | Gate theo resolved materials | Gate theo SBOM/artifact digest | Recheck advisory/revoke | Theo dõi advisory mới |
| IaC misconfiguration | Chặn merge với cấu hình nguy hiểm | Kiểm tra config build | Không áp dụng nếu không có IaC | Gate rendered manifest/plan | Drift detection |
| Container vulnerabilities | Có thể kiểm tra Dockerfile/base image | Scan image sau build | Gate digest trước publish | Verify report còn áp dụng | Runtime inventory/advisory |
| DAST/API security | Chỉ khi có môi trường PR an toàn | Có thể chạy trên ephemeral app | Không thay thế DAST | Gate staging target | Monitoring/periodic test theo policy |
| Provenance/signature | Không yêu cầu cho report PR thông thường | Tạo provenance | Verify trước publish | Verify lại digest/signer | Kiểm tra inventory và drift |
| Approval/deploy policy | Không | Không | Release approval nếu cần | Bắt buộc theo environment | Audit deployment state |

Không đánh dấu một giai đoạn hoàn tất nếu job bắt buộc bị skipped do điều kiện sai, thiếu permission hoặc lỗi runner. Gate cần phân biệt `passed`, `failed`, `skipped`, `unavailable` và `exception`.

## 20. Quản lý finding và SLA khắc phục

Một pipeline có thể tạo hàng trăm finding. Nếu không có quy trình sở hữu và ưu tiên, kết quả sẽ bị bỏ qua hoặc suppression lan rộng.

Mỗi finding nên có:

- Finding ID, scanner/rule ID và component/location.
- Severity, confidence, exploitability và exposure.
- Commit SHA hoặc artifact digest bị ảnh hưởng.
- Owner/team và hệ thống chịu tác động.
- Ngày phát hiện, SLA và trạng thái remediation.
- Exception/suppression reference, lý do, approver và expiry.
- Bằng chứng retest sau sửa lỗi.

SLA nên dựa trên severity, exploitability, internet exposure, quyền của thành phần và độ nhạy dữ liệu. Secret bị lộ cần xử lý bằng thu hồi/rotate ngay cả khi commit bị xóa. Lỗ hổng trong build plugin hoặc action có quyền cao có thể ưu tiên hơn một finding tương tự trong thành phần không được thực thi trong pipeline.

## 21. Kiểm tra lại khi scanner hoặc dữ liệu vulnerability thay đổi

Kết quả scan có thời điểm và phiên bản rule/database. Một artifact đã PASS tuần trước có thể bị ảnh hưởng khi CVE mới được công bố hoặc rule mới phát hiện lỗi.

Quy trình re-evaluation:

- Lưu artifact digest, SBOM và tool/rule database version.
- Khi có advisory mới, truy vấn artifact inventory theo package/version/digest.
- Re-scan artifact còn được triển khai hoặc còn trong thời hạn hỗ trợ.
- Cập nhật trạng thái release/approval nếu policy yêu cầu.
- Chặn deploy mới cho artifact bị revoke hoặc vượt ngưỡng.
- Tạo remediation ticket cho workload đang chạy và theo dõi rollout bản sửa.
- Lưu quyết định chấp nhận rủi ro nếu chưa thể nâng cấp ngay.

Không cần build lại chỉ để chạy scanner mới nếu artifact bytes không đổi và scanner có thể phân tích trực tiếp. Nhưng kết quả mới phải gắn với đúng digest và được lưu riêng theo thời điểm/tool version.

## 22. Xử lý khi scanner thất bại hoặc không khả dụng

Scanner có thể timeout, hết license, mất kết nối database, lỗi parser hoặc không hỗ trợ định dạng artifact. Đây là trạng thái kiểm tra không hoàn tất, không phải kết quả an toàn.

Các bước xử lý:

1. Ghi scanner, version, stage, input digest/commit và lỗi cụ thể.
2. Phân biệt lỗi hạ tầng, lỗi cấu hình, lỗi dữ liệu và lỗi scanner.
3. Retry trong giới hạn, dùng scanner replica hoặc database mirror đã được phê duyệt nếu có.
4. Nếu kiểm tra là bắt buộc, dừng gate và không publish/deploy.
5. Nếu có fallback, bảo đảm công cụ thay thế tương đương và kết quả được liên kết với cùng input.
6. Mọi exception phải có owner, lý do, thời hạn và phê duyệt theo policy.
7. Sau khi dịch vụ phục hồi, chạy bù scan và cập nhật release record.

Không biến lỗi scanner thành cảnh báo không chặn bằng cách sửa pipeline để luôn trả exit code 0. Nếu công cụ trả mã lỗi, pipeline cần lưu report và phân loại rõ trước khi quyết định.

## 23. Đo lường độ bao phủ và chất lượng pipeline

Chỉ đếm số scanner hoặc số job không cho biết pipeline có kiểm soát rủi ro tốt hay không. Cần đo cả coverage, chất lượng bằng chứng và thời gian xử lý.

Chỉ số gợi ý:

- Tỷ lệ repository có SAST, secret scan, SCA và IaC scan bắt buộc.
- Tỷ lệ release artifact có container/binary scan, SBOM và provenance.
- Tỷ lệ deploy được xác minh digest và approval tại thời điểm sử dụng.
- Tỷ lệ job chạy trên runner/identity đúng trust tier.
- Số job PR có secret hoặc quyền ghi ngoài policy.
- Tỷ lệ scanner pass/fail/error/skipped và nguyên nhân.
- Thời gian từ phát hiện tới remediation theo severity.
- Số exception còn hiệu lực và exception quá hạn.
- Tỷ lệ finding có owner và bằng chứng retest.
- Số lần scanner unavailable làm dừng release và thời gian khôi phục.
- Tỷ lệ artifact được re-evaluate khi vulnerability database thay đổi.

Theo dõi coverage theo loại workload và ngôn ngữ. Một repository không có container không cần container scan; nhưng phải có trạng thái `not applicable` được giải thích, không để thiếu job bị hiểu nhầm là đã kiểm tra.

## 24. Checklist phân bố kiểm tra theo giai đoạn và mức quyền

- [ ] Có ma trận security checks theo PR, trusted build, pre-publish, pre-deploy và runtime.
- [ ] Mỗi loại scanner được đặt đúng đối tượng và giai đoạn; report gắn commit/digest/target cụ thể.
- [ ] PR/fork chạy trên runner cách ly, không có secret production, write token, signing key hoặc deploy permission.
- [ ] Source scanner, IaC scanner và dependency scanner chạy với quyền read-only phù hợp.
- [ ] Credential registry chỉ đọc được cấp cho bước fetch cần thiết và có scope hẹp.
- [ ] Job report uploader tách khỏi job phân tích mã không tin cậy khi cần token ghi.
- [ ] Trusted build dùng commit đã được chấp nhận, runner sạch và materials được xác minh.
- [ ] Artifact được quét sau build theo digest; SBOM/provenance/chữ ký được tạo hoặc xác minh.
- [ ] Signing, publishing và deployment có identity/job riêng, không dùng quyền chung của scanner.
- [ ] DAST/API test chạy trên target được phép với test identity và dữ liệu phù hợp.
- [ ] Deploy xác minh digest, signature, provenance, approval và policy; không build lại từ source PR.
- [ ] Runtime checks thu thập digest, configuration drift và trạng thái thực tế bằng quyền read-only.
- [ ] Gate phân biệt pass/fail/skipped/unavailable/exception và xử lý scanner failure theo policy.
- [ ] Finding có severity, owner, SLA, evidence và quy trình suppression/exception có expiry.
- [ ] Scanner image, rule set, plugin và network access được bảo vệ; scanner chạy sandbox và không có quyền thừa.
- [ ] Có re-scan/re-evaluation khi CVE hoặc rule database thay đổi.
- [ ] Coverage, chất lượng report, exception và remediation được đo lường định kỳ.

Nếu một mục chưa đạt, ghi rõ stage/job, input, permission, scanner và release/environment bị ảnh hưởng, owner cùng thời hạn khắc phục. Ưu tiên loại bỏ quyền production khỏi job xử lý mã chưa tin cậy và bảo đảm mọi artifact phát hành có kết quả kiểm tra gắn digest.

## Kết luận

Security checks cần được phân bố xuyên suốt CI/CD theo đúng đối tượng và mức độ tin cậy: kiểm tra source/dependency/config sớm ở PR, kiểm tra materials và build trong trusted build, quét artifact theo digest trước publish, kiểm tra ứng dụng/cấu hình trước deploy và xác minh trạng thái thực tế sau deploy. Mỗi job chỉ nhận quyền tối thiểu; job xử lý mã chưa tin cậy không được giữ secret production hoặc quyền ký/publish/deploy. Kết quả scan phải gắn commit, digest, tool/rule version và policy; gate cần phân biệt rõ pass với lỗi hoặc chưa kiểm tra. Khi tách trust tier, lưu bằng chứng và quản lý finding/exception có trách nhiệm, pipeline có thể phát hiện rủi ro sớm mà vẫn bảo vệ được runner, secret, artifact và môi trường triển khai.
