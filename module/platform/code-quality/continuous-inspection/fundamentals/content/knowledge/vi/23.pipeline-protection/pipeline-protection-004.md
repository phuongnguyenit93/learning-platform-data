# Cấp quyền đọc mã, ghi trạng thái và quản lý cấu hình đúng nhu cầu

## 1. Vì sao quyền của pipeline cần được phân tách?

Continuous inspection kết nối nhiều thành phần: repository, CI runner, scanner, máy chủ phân tích, hệ thống pull request (PR), artifact store và cấu hình quality profile/quality gate. Mỗi thành phần cần một số quyền để thực hiện công việc, nhưng không phải thành phần nào cũng cần toàn quyền trên toàn bộ hệ thống.

Một pipeline có thể cần đọc source để build và scan, gửi report lên máy chủ phân tích, cập nhật trạng thái check của PR, tải artifact hoặc đọc cấu hình. Nếu dùng một token quản trị cho tất cả các bước, một script lỗi hoặc một job bị chiếm quyền có thể sửa cấu hình, đọc dữ liệu ngoài phạm vi hoặc thay đổi trạng thái merge.

Thiết kế quyền đúng cần trả lời:

- Job nào được đọc repository và những repository nào?
- Scanner được gửi report tới project nào?
- Thành phần nào được cập nhật check/status của PR?
- Ai được thay đổi quality profile, rule, gate và exclusions?
- Credential có thời hạn bao lâu và được cấp ở đâu?
- Quyền nào được dùng trong PR từ fork hoặc mã chưa tin cậy?
- Làm sao truy lại ai hoặc pipeline nào đã dùng quyền?

Nguyên tắc cốt lõi là **least privilege (quyền tối thiểu)**: mỗi identity chỉ có quyền cần thiết cho nhiệm vụ, trong phạm vi nhỏ nhất và trong thời gian ngắn nhất có thể. Cần phân tách quyền đọc mã, quyền gửi kết quả phân tích, quyền ghi trạng thái PR và quyền quản trị cấu hình để sự cố ở một bước không tự động mở rộng thành quyền kiểm soát toàn bộ quy trình.

## 2. Phân biệt các loại quyền trong luồng continuous inspection

Các quyền thường gặp không nên bị gộp vào một khái niệm chung như “quyền scanner”.

| Năng lực | Mục đích | Ví dụ hành động |
|---|---|---|
| Read repository | Lấy source và metadata cần build/scan | Checkout code, đọc commit, đọc file |
| Read pull request | Lấy diff, branch, commit và metadata review | Đọc PR number, target branch, changed files |
| Execute build/test | Chạy build tool và test trong runner | Compile, chạy unit test, tạo coverage |
| Submit analysis | Gửi report hoặc yêu cầu phân tích | Upload analysis payload |
| Read analysis result | Lấy task status, findings và measures | Poll task, đọc report |
| Write PR check/status | Công bố kết quả CI/quality gate | Tạo hoặc cập nhật check run |
| Write PR comment/annotation | Gắn phản hồi vào PR | Inline annotation, summary comment |
| Read artifact | Lấy report hoặc build artifact | Download XML, HTML, SBOM |
| Write artifact | Lưu report hoặc evidence bundle | Upload build artifact |
| Manage configuration | Thay đổi profile, rule, gate và exclusions | Sửa threshold, bật/tắt rule |
| Manage credentials | Tạo, rotate hoặc thu hồi token | Quản lý secret/service identity |
| Administer project | Thay đổi quyền, ownership hoặc thiết lập project | Thêm thành viên, đổi project settings |

Một job có thể cần nhiều năng lực, nhưng cần cấp riêng từng năng lực theo đúng công việc. Ví dụ, job scan cần read repository và submit analysis; nó thường không cần quyền sửa quality profile hoặc thêm người dùng vào project.

## 3. Phân biệt quyền đọc mã với quyền đọc kết quả phân tích

Hai loại quyền này thường thuộc hai hệ thống khác nhau:

- **Quyền đọc repository:** cho phép runner lấy source, commit, branch và đôi khi PR diff.
- **Quyền đọc analysis:** cho phép client truy cập finding, measure, task status hoặc report đã lưu trên máy chủ phân tích.

Một scanner có thể đọc source trực tiếp từ workspace của runner, nhưng vẫn cần credential riêng để gửi report lên server. Một dashboard viewer có thể đọc kết quả phân tích mà không có quyền checkout source. Ngược lại, developer có quyền đọc repository chưa chắc có quyền xem finding bảo mật nhạy cảm.

Hãy xác định luồng dữ liệu thực tế:

1. CI identity checkout source từ repository.
2. Runner build/test và tạo report trong workspace.
3. Scanner upload dữ liệu bằng identity được phép submit analysis.
4. Máy chủ xử lý và lưu kết quả.
5. PR integration đọc gate hoặc ghi check bằng identity có scope tương ứng.
6. Developer truy cập dashboard theo quyền project.

Không cấp quyền đọc mọi repository chỉ vì scanner cần phân tích một repository. Không cấp quyền admin trên máy chủ phân tích chỉ để lấy task status.

## 4. Nguyên tắc least privilege theo từng lớp

Least privilege cần được áp dụng ở nhiều lớp, không chỉ ở token.

### 4.1. Phạm vi tài nguyên

Giới hạn quyền theo:

- Repository cụ thể hoặc nhóm repository cần thiết.
- Project key hoặc analysis project cụ thể.
- Branch hoặc PR nếu hệ thống hỗ trợ.
- Artifact path hoặc bucket tương ứng.
- Environment và release target.
- Configuration namespace hoặc project ownership.

Một token có quyền submit analysis cho một project không nên tự động có quyền submit vào mọi project trong tổ chức.

### 4.2. Loại hành động

Cấp đúng hành động:

- Read thay vì **write** nếu chỉ cần xem.
- Submit analysis thay vì administer project.
- Write check status thay vì write source.
- Read profile thay vì update profile.
- Download artifact thay vì xóa artifact.
- Update PR annotation thay vì merge PR.

Không nên cấp write tổng quát khi nền tảng có scope hẹp hơn như checks:write hoặc statuses:write.

### 4.3. Thời gian hiệu lực

Credential dùng trong một job nên tồn tại đủ lâu để hoàn thành nhiệm vụ và hết hiệu lực sau đó nếu nền tảng hỗ trợ. Ưu tiên token ngắn hạn, job-scoped hoặc workload identity thay cho personal access token dài hạn.

### 4.4. Người và máy

Developer, CI service account, scanner identity, bot cập nhật PR và configuration administrator có trách nhiệm khác nhau. Không nên dùng token cá nhân của developer làm credential chung cho pipeline.

Mỗi identity cần owner, mục đích, scope và quy trình thu hồi rõ ràng.

## 5. Ma trận quyền tham khảo theo job

Có thể lập ma trận để review quyền trước khi cấu hình CI:

| Job/identity | Read repository | Submit analysis | Read result | Write PR check | Manage profile/gate |
|---|---:|---:|---:|---:|---:|
| Build/test job | Có | Không | Không | Không | Không |
| Scanner upload job | Có | Có | Có thể cần | Không | Không |
| Gate evaluation job | Không nhất thiết | Không | Có | Có | Không |
| PR feedback bot | Không nhất thiết | Không | Có | Có | Không |
| Dashboard viewer | Không | Không | Có | Không | Không |
| Quality admin | Theo nhu cầu | Không nhất thiết | Có | Không | Có |
| Release evidence job | Có thể cần metadata | Có thể cần | Có | Theo chính sách | Không |

Đây là ma trận logic minh họa. Một sản phẩm có thể gộp scanner upload và gate evaluation vào cùng plugin hoặc một token, nhưng vẫn nên chọn scope nhỏ nhất mà nền tảng cho phép.

### 5.1. Không cấp quyền theo chức danh chung chung

Một developer có thể cần đọc report và cập nhật PR của mình nhưng không cần sửa quality gate toàn tổ chức. Một security owner có thể cần xem findings nhạy cảm nhưng không cần quyền push source. Hãy cấp theo nhiệm vụ cụ thể thay vì dùng nhóm “developer” hoặc “CI” với quyền quá rộng.

## 6. Quyền của repository checkout

Runner cần lấy đúng source snapshot. Phạm vi quyền phụ thuộc cách CI checkout:

- Checkout repository hiện tại có thể dùng token tích hợp do CI cấp.
- Checkout private dependency repository cần quyền đọc riêng cho repository đó.
- Submodule hoặc package registry có thể cần credential riêng.
- PR từ fork có thể không được phép nhận secret của repository gốc.
- Checkout commit theo SHA giúp giảm rủi ro phân tích nhầm branch tip.

Không nên dùng một token tổ chức có quyền đọc tất cả repository chỉ để checkout một dependency. Nếu build thật sự cần nhiều private repository, liệt kê rõ từng repository và cấp read-only scope cho đúng phạm vi.

### 6.1. Read source không đồng nghĩa tin cậy code

Quyền đọc repository cho phép runner lấy source, nhưng source có thể chứa script build, plugin hoặc test do contributor thay đổi. Khi chạy build, runner thực thi code trong repository.

Vì vậy, một job có read-only token vẫn có thể bị mã độc trong build script tìm cách lấy credential khác đang hiện diện trong environment. Bảo vệ secret cần xem xét cả quyền truy cập file/process và những đoạn code được thực thi.

## 7. Quyền submit analysis và đọc kết quả

Scanner thường cần credential để xác thực với máy chủ phân tích. Credential này nên:

- Chỉ có quyền submit hoặc execute analysis cho project được giao.
- Chỉ có quyền đọc task/result nếu bước wait cần tra cứu.
- Không có quyền thay đổi quality profile hoặc quality gate.
- Không có quyền quản lý user/group.
- Được lưu trong secret store của CI.
- Có thể rotate/revoke mà không ảnh hưởng các identity khác.

Nếu scanner CLI và server API dùng hai loại token khác nhau, hãy tách chúng. Nếu nền tảng chỉ hỗ trợ một token, giới hạn token vào project cụ thể và thời gian hiệu lực ở mức tối đa có thể.

### 7.1. Không đưa token vào source hoặc command log

Tránh:

- Commit token vào repository.
- Đặt token trong file cấu hình được publish làm artifact.
- In toàn bộ environment variables ra log.
- Truyền token qua tham số dòng lệnh nếu process list có thể hiển thị.
- Đưa token vào URL hoặc query string.
- Ghi token vào exception hoặc debug dump.

Dùng secret masking của CI, environment injection an toàn hoặc credential helper được hỗ trợ. Cần nhớ masking không bảo vệ được mọi cách biến đổi hoặc encode secret; script không nên chủ động in giá trị bí mật.

## 8. Quyền ghi trạng thái PR và comment

Ghi trạng thái PR là một năng lực riêng với quyền đọc source hoặc submit analysis.

PR feedback có thể bao gồm:

- Check run hoặc commit status.
- Kết quả quality gate.
- Inline annotation theo finding.
- Summary comment.
- Link tới dashboard/report.

Nếu bot chỉ cần cập nhật check, không cấp quyền write repository contents hoặc merge. Nếu bot cần tạo comment, hãy cấp đúng permission cho issue/PR comment theo nền tảng. Tránh dùng token có quyền push source chỉ để ghi một trạng thái.

### 8.1. Phân biệt check status với merge permission

Một bot có thể báo gate failed hoặc passed mà không có quyền merge. Việc bảo vệ branch nên được cấu hình riêng để yêu cầu check bắt buộc trước khi merge.

Không nên để bot có quyền tự merge chỉ vì nó là thành phần công bố kết quả. Nếu có automation merge, đó là một chức năng riêng với điều kiện, owner và audit rõ ràng.

### 8.2. Gắn status với đúng commit

Bot cần cập nhật check cho commit đã được phân tích. Nếu PR có commit mới, check cũ không được xem như kết quả của commit mới.

Metadata nên bao gồm commit SHA, PR number, analysis ID và pipeline run ID. Trước khi ghi kết quả, kiểm tra trạng thái publish có còn phù hợp với head SHA hiện tại.

### 8.3. Idempotent khi cập nhật feedback

Nếu job rerun, bot nên cập nhật check/comment hiện có theo định danh ổn định thay vì tạo nhiều comment trùng. Quyền ghi nên đủ cho upsert feedback nhưng không mở rộng thành quyền sửa code hoặc quản lý PR.

## 9. Quản lý quality profile và gate là quyền quản trị riêng

Quality profile, rule parameters, quality gate, baseline và exclusions có thể ảnh hưởng tới kết quả của nhiều repository. Người hoặc job có thể thay đổi chúng cần được xem là có quyền quản trị policy.

Tách các vai trò:

- **Viewer:** xem profile, gate và kết quả.
- **Project analyst:** chạy analysis và đọc kết quả trong project.
- **Project quality owner:** đề xuất hoặc quản lý cấu hình trong phạm vi project nếu được ủy quyền.
- **Organization quality admin:** quản lý profile/gate dùng chung và policy toàn tổ chức.
- **Platform administrator:** quản trị user, integration, instance và quyền hệ thống.

Không phải nền tảng nào cũng có đúng các role này. Hãy ánh xạ sang permission model thực tế và tránh cấp quyền rộng hơn trách nhiệm.

### 9.1. Thay đổi cấu hình cần review

Thay đổi rule, threshold, exclusions hoặc baseline có thể làm gate pass/fail khác dù source không đổi. Vì vậy:

- Có yêu cầu thay đổi và lý do.
- Review bởi owner phù hợp.
- Ghi người thay đổi và thời điểm.
- Kiểm tra tác động trên project đại diện.
- Có version hoặc snapshot cấu hình nếu hỗ trợ.
- Có phương án rollback.
- Thông báo cho các team chịu ảnh hưởng.

Không để pipeline PR thông thường tự sửa gate để làm cho chính PR đó pass.

## 10. Phân tách trách nhiệm (separation of duties)

Separation of duties giảm nguy cơ một identity tự tạo, tự phê duyệt và tự che giấu thay đổi quan trọng.

Ví dụ:

- Người viết code không tự cấp quyền admin cho token của pipeline.
- Scanner upload job không được sửa profile/gate.
- PR bot chỉ ghi status/comment, không được merge.
- Quality admin thay đổi gate nhưng không cần quyền push source.
- Release approver xem evidence và phê duyệt theo chính sách, không sửa report gốc.

Với thay đổi có ảnh hưởng lớn, nên yêu cầu một người khác review hoặc approve. Quy trình không nhất thiết phải phức tạp cho mọi thay đổi; mức kiểm soát nên tương xứng với phạm vi tác động.

## 11. Quản lý secret trong CI

Secret có thể là scanner token, repository token, webhook signing secret hoặc credential truy cập artifact store.

Thực hành cần có:

1. Lưu secret trong secret manager hoặc CI secret store.
2. Chỉ expose secret ở job/step thực sự cần.
3. Không dùng secret ở job chạy mã không tin cậy.
4. Mask log và tránh dump environment.
5. Rotate theo lịch hoặc khi có dấu hiệu lộ.
6. Thu hồi token không còn owner hoặc mục đích.
7. Kiểm tra quyền và last-used metadata định kỳ.
8. Tách secret theo project/environment khi phù hợp.

Không nên dùng một secret chung cho mọi repository và mọi môi trường. Nếu một token bị lộ, phạm vi ảnh hưởng sẽ lớn hơn nhiều.

### 11.1. Credential ngắn hạn và workload identity

Nếu nền tảng hỗ trợ OIDC hoặc workload identity, CI có thể đổi identity của job lấy credential ngắn hạn. Điều này giúp tránh lưu một token dài hạn trong repository hoặc CI secret store.

Cần giới hạn trust policy theo:

- Repository.
- Branch hoặc tag.
- Workflow/job identity.
- Environment.
- Audience của token.
- Provider/issuer.
- Thời gian hiệu lực.

Không chấp nhận mọi workflow trong tổ chức chỉ vì token đến từ cùng CI provider. Trust policy phải xác định đúng workload được phép.

### 11.2. Rotation và revocation

Mỗi credential cần owner, ngày tạo, phạm vi và quy trình rotate/revoke. Khi developer rời nhóm, pipeline được thay thế hoặc project ngừng hoạt động, credential liên quan cần được rà soát.

Nếu nghi ngờ token bị lộ:

- Thu hồi hoặc vô hiệu hóa token.
- Tạo credential mới với scope phù hợp.
- Kiểm tra audit log và lần sử dụng bất thường.
- Xác định job, artifact và log có thể chứa secret.
- Xử lý các bản sao theo quy trình incident.
- Xác nhận pipeline dùng credential mới.

## 12. PR từ fork và mã chưa tin cậy

PR từ fork có thể được tạo bởi contributor bên ngoài hoặc workflow chưa được tin cậy. Build/test có thể chạy script tùy ý từ repository PR. Nếu job đồng thời nhận secret có quyền ghi, script có thể tìm cách gửi secret ra ngoài hoặc sử dụng token để thay đổi tài nguyên.

Cách tổ chức an toàn:

- Dùng job không có secret cho bước build/test mã chưa tin cậy nếu có thể.
- Chỉ cấp read-only token checkout cần thiết.
- Tách bước publish feedback có quyền ghi khỏi bước chạy mã PR.
- Không truyền secret qua artifact mà job khác có thể đọc tùy tiện.
- Yêu cầu approval trước khi chạy job có quyền cao trên PR từ fork.
- Hạn chế quyền mặc định của workflow.
- Dùng runner cô lập và workspace riêng cho mã chưa tin cậy.
- Không chạy privileged workflow trên source chưa review.

### 12.1. Tách build/scan và publish

Một mô hình có thể là:

1. Job A checkout source, build, test và tạo report; không có token ghi PR.
2. Job B nhận artifact đã xác thực từ job A, đọc kết quả analysis bằng quyền cần thiết và ghi check/status.
3. Job C với approval riêng thực hiện release/deploy nếu gate đạt.

Job B không nên thực thi script tùy ý được lấy từ artifact. Nó chỉ nên parse dữ liệu theo schema đã kiểm tra và dùng API được giới hạn quyền.

Nếu scanner cần secret để upload, có thể tách bước upload khỏi phần build chạy mã chưa tin cậy, hoặc dùng token ngắn hạn được cấp sau approval theo khả năng CI. Cần đánh giá kỹ vì ngay cả scanner step cũng có thể bị ảnh hưởng bởi plugin/script của repository.

## 13. Bảo vệ runner và môi trường thực thi

Token scope hẹp vẫn có thể bị lạm dụng nếu runner bị chiếm quyền. Bảo vệ runner là một phần của mô hình permission.

Nên:

- Dùng runner ephemeral hoặc workspace sạch cho job nhạy cảm.
- Không chia sẻ process/workspace giữa repository không tin cậy.
- Giới hạn network egress nếu phù hợp.
- Cập nhật runner image và build tools.
- Tách runner cho PR không tin cậy và release.
- Xóa credential khỏi workspace sau khi sử dụng.
- Không chạy job đặc quyền trên máy có dữ liệu hoặc token dùng chung.
- Ghi nhận job identity và runner identity trong audit.

Nếu dùng self-hosted runner, cần quản lý host patching, quyền OS, container isolation và khả năng truy cập secret. Một runner lâu dài có thể giữ lại file credential hoặc artifact từ job trước nếu không dọn dẹp đúng.

## 14. Quyền artifact và report store

Report và artifact có thể chứa source path, issue details, dependency versions hoặc đoạn mã. Cần tách quyền đọc và ghi artifact khỏi quyền quản lý repository.

Ví dụ:

- Build job được upload report vào vùng staging riêng cho run.
- Analysis job được đọc report của run đó.
- Developer được download report trong project mà họ có quyền.
- Release evidence service được lưu bundle vào archive.
- Chỉ retention service hoặc administrator được xóa artifact theo policy.

Tránh bucket hoặc artifact store có quyền public read. Dùng path gắn với project/run và kiểm tra metadata trước khi cho phép truy cập.

Nếu job A upload artifact rồi job B đọc, cần xác minh artifact đến từ workflow run đáng tin cậy và commit SHA mong đợi. Không chỉ dựa vào tên file do PR contributor cung cấp.

## 15. Bảo vệ thay đổi cấu hình bằng version control và approval

Nếu quality profile hoặc pipeline configuration có thể quản lý dưới dạng file trong repository, có thể dùng pull request để review thay đổi. Nếu cấu hình chỉ nằm trên server, cần cơ chế audit và approval tương đương.

Một quy trình thay đổi có thể gồm:

1. Đề xuất thay đổi và phạm vi project ảnh hưởng.
2. Mô tả lý do và kết quả mong đợi.
3. Review bởi quality/security owner.
4. Kiểm tra trên project thử nghiệm hoặc analysis mẫu.
5. Phê duyệt và áp dụng.
6. Ghi revision, người thực hiện và thời điểm.
7. Theo dõi ảnh hưởng tới findings và gate.
8. Rollback nếu thay đổi tạo kết quả không mong muốn.

Không để credential của pipeline PR có quyền sửa file policy được bảo vệ hoặc cập nhật server configuration ngoài quy trình review.

## 16. Bảo vệ branch và điều kiện merge

Quality gate chỉ có tác dụng nếu hệ thống repository thực thi check bắt buộc theo đúng commit.

Cần cấu hình:

- Check của continuous inspection là required check nếu policy yêu cầu.
- Check phải gắn với đúng head SHA.
- Chỉ identity được phép mới có thể ghi check tương ứng nếu nền tảng hỗ trợ.
- Branch protection không cho bỏ qua check ngoài quy trình được phê duyệt.
- Admin bypass có audit và phạm vi giới hạn.
- Merge queue hoặc auto-merge phải kiểm tra lại trạng thái của commit sẽ được merge.
- Khi commit mới được push, check cũ không được coi là check mới.

Không cấp quyền merge cho scanner chỉ để scanner có thể báo gate. Repository platform chịu trách nhiệm bảo vệ merge; scanner/CI cung cấp kết quả kiểm tra.

## 17. Kiểm soát API permission và rate limit

Một integration bot có thể gọi nhiều API để đọc task, ghi check, tạo annotation hoặc lấy artifact. Cần xác định API nào thực sự cần thiết.

Thực hành:

- Chọn permission hẹp theo endpoint/action.
- Không dùng admin API cho thao tác read thông thường.
- Tôn trọng rate limit và retry policy.
- Không retry vô hạn với 401/403.
- Log request ID và correlation ID, không log token.
- Phân biệt lỗi quyền với lỗi dịch vụ.
- Thu hồi scope không còn dùng.

Khi API trả 403, không nên giải quyết bằng cách cấp toàn quyền ngay. Hãy xác định endpoint, principal và action bị từ chối; sau đó bổ sung đúng scope tối thiểu nếu hành động đó thực sự cần.

## 18. Audit và giám sát quyền

Cần có khả năng trả lời ai đã làm gì, với identity nào và trên tài nguyên nào.

Audit event có thể ghi:

- Actor/user/service account.
- Repository/project/resource.
- Action và permission được sử dụng.
- Pipeline run, job và commit SHA.
- Token identity hoặc credential reference (không ghi secret).
- Thời điểm và kết quả.
- Request/correlation ID.
- Thay đổi trước/sau đối với cấu hình nếu phù hợp.

Các hoạt động cần giám sát:

- Token được tạo, rotate hoặc revoke.
- Permission scope được mở rộng.
- Pipeline ghi trạng thái cho PR ngoài phạm vi.
- Profile/gate/exclusion bị thay đổi.
- Suppression hoặc baseline được cập nhật.
- Nhiều lần truy cập bị từ chối.
- Một token được dùng từ repository hoặc runner bất thường.
- Một bot cố gắng merge hoặc thay đổi source ngoài chức năng.

Audit log cần được bảo vệ khỏi sửa/xóa bởi chính identity đang bị giám sát. Thời hạn lưu audit theo policy governance và incident response.

## 19. Ví dụ: chia quyền cho pipeline PR Java

Giả sử repository Java có pipeline gồm build/test, scanner upload, gate wait và PR feedback.

Một cách chia trách nhiệm:

| Bước | Identity | Quyền cần có | Quyền không cần có |
|---|---|---|---|
| Checkout/build/test | CI checkout identity | Read repository, đọc dependency registry cần thiết | Write source, admin profile |
| Upload analysis | Scanner identity | Submit analysis cho project tương ứng | Merge PR, quản lý user |
| Wait/read gate | Analysis reader | Read task/result/gate | Thay đổi profile/gate |
| Publish PR check | PR status bot | Write check/status và annotation cần thiết | Push source, merge PR |
| Change quality policy | Quality admin qua quy trình approval | Update profile/gate trong phạm vi được giao | Token runtime của build job |

Nếu nền tảng gộp upload và read-result thành một token, giới hạn token vào project cụ thể. Nếu PR từ fork, build/test chạy với quyền read-only hoặc không có secret; bước có quyền ghi chỉ chạy sau khi xác minh artifact và điều kiện tin cậy.

## 20. Ví dụ cấu hình quyền workflow theo nguyên tắc tối thiểu

Ví dụ dưới đây là YAML giả lập để minh họa ý tưởng, không phải schema dùng trực tiếp cho một CI provider cụ thể:

~~~yaml
permissions:
  repository:
    contents: read
    pull_requests: read

jobs:
  build_and_test:
    permissions:
      repository_contents: read
    secrets:
      scanner_token: unavailable

  submit_analysis:
    permissions:
      repository_contents: read
      analysis_project: submit
    secrets:
      scanner_token: scoped_project_token

  publish_feedback:
    permissions:
      analysis_result: read
      pull_request_checks: write
    secrets:
      pr_status_token: short_lived_token

  manage_quality_policy:
    trigger: approved_configuration_change
    permissions:
      quality_profile: write
      quality_gate: write
    approval: quality_owner
~~~

Tên trường chỉ mang tính mô hình. Trong CI thực tế, dùng permission syntax và token scopes do provider hỗ trợ. Không sao chép cấu hình minh họa này vào pipeline mà chưa đối chiếu tài liệu nền tảng.

Điểm cần giữ là build/test không cần token ghi PR; scanner không cần quyền admin policy; bot feedback không cần quyền push source; thay đổi policy đi qua approval riêng.

## 21. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Dùng personal access token của developer cho CI | Token gắn với cá nhân, scope có thể quá rộng và khó rotate | Dùng service/workload identity |
| Một token admin dùng cho mọi job | Sự cố ở một job ảnh hưởng toàn hệ thống | Tách identity và scope |
| Scanner token có quyền sửa gate | Mã chạy trong pipeline có thể thay đổi policy | Chỉ cấp submit/read result |
| PR bot có quyền push và merge | Feedback bot có thể sửa hoặc merge source | Chỉ cấp write check/comment |
| Secret có trong PR từ fork | Code không tin cậy có thể lấy secret | Không expose secret trước approval |
| Dùng token đọc mọi repository | Mở rộng phạm vi truy cập source | Scope đúng repository/dependency |
| Ghi token vào log hoặc artifact | Credential có thể bị lộ qua bản lưu | Secret store, masking và kiểm tra output |
| Không rotate token cũ | Credential bị quên vẫn có hiệu lực | Inventory, expiry và revocation |
| Cấp quyền admin để xử lý 403 | Tạo quyền dư thừa và khó audit | Xác định endpoint/action thiếu |
| Job build có quyền sửa quality config | PR có thể hạ threshold để tự pass | Tách policy admin và approval |
| Dùng cùng runner cho PR không tin cậy và release | Có nguy cơ rò credential hoặc workspace | Runner/workspace cô lập |
| Check không gắn đúng commit | Gate cũ có thể được dùng cho mã mới | Correlate SHA, task ID và run ID |

## 22. Checklist cấp quyền và bảo vệ pipeline

### Identity và scope

- [ ] Mỗi job có identity theo đúng nhiệm vụ.
- [ ] Không dùng token cá nhân làm credential pipeline chung.
- [ ] Repository scope và project scope được giới hạn.
- [ ] Read, submit, write status và admin được tách.
- [ ] Token có owner, purpose và expiry/rotation policy.
- [ ] Ưu tiên credential ngắn hạn/workload identity khi hỗ trợ.

### Secret và runner

- [ ] Secret nằm trong secret manager/CI secret store.
- [ ] Chỉ expose secret ở job/step cần dùng.
- [ ] Không log, commit hoặc upload secret.
- [ ] PR từ fork không nhận secret ghi hoặc admin.
- [ ] Runner cho mã chưa tin cậy được cô lập.
- [ ] Workspace và credential được dọn sau job.

### PR feedback và branch protection

- [ ] Bot chỉ có quyền check/status/comment cần thiết.
- [ ] Bot không có quyền merge nếu không có yêu cầu riêng.
- [ ] Check gắn với đúng commit SHA.
- [ ] Required check được cấu hình tại repository platform.
- [ ] Rerun cập nhật feedback hiện có theo identity ổn định.
- [ ] Check cũ không thay thế kết quả của commit mới.

### Quality policy và audit

- [ ] Profile, rule, gate và baseline có owner.
- [ ] Thay đổi policy cần review/approval.
- [ ] Scanner runtime token không có quyền admin policy.
- [ ] Có lịch sử ai thay đổi cấu hình và khi nào.
- [ ] Có audit cho token creation, scope changes và revocation.
- [ ] Quyền được rà soát định kỳ và thu hồi khi không còn cần.

## 23. Nguyên tắc vận hành lâu dài

Quyền pipeline cần được xem như một phần của kiến trúc continuous inspection. Khi thêm repository, module, scanner hoặc PR integration, hãy cập nhật permission matrix và xác minh identity mới chỉ có quyền cần thiết.

Rà soát định kỳ token còn hoạt động, quyền của bot, runner, webhook receiver và quality administrator. Khi thay đổi CI provider hoặc chuyển từ token dài hạn sang workload identity, kiểm tra cả trust policy, audience, repository/branch condition và thời gian hiệu lực.

Đặc biệt, tách code execution khỏi hành động có quyền ghi. Mã trong PR có thể thay đổi build script; vì vậy không để job chạy mã chưa tin cậy đồng thời giữ secret có thể ghi trạng thái, sửa cấu hình hoặc triển khai. Tạo ranh giới rõ giữa build/test, submit analysis, publish feedback và quản trị policy.

## 24. Kết luận

Cấp quyền đúng nhu cầu giúp continuous inspection hoạt động mà không mở rộng phạm vi ảnh hưởng khi một job, token hoặc integration gặp sự cố. Hãy tách quyền đọc source, submit analysis, đọc kết quả, ghi PR status, quản lý artifact và quản trị profile/gate; gắn từng quyền với identity, tài nguyên và thời hạn cụ thể.

Dùng secret store, credential ngắn hạn, runner cô lập, branch protection, approval cho thay đổi policy và audit log để bảo vệ toàn bộ luồng. Khi scanner chỉ được phân tích, PR bot chỉ được công bố feedback và quality admin mới được thay đổi policy, pipeline dễ kiểm soát hơn và kết quả quality gate có độ tin cậy cao hơn.
