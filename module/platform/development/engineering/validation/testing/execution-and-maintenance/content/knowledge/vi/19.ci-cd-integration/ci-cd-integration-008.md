# Quản lý secret và quyền truy cập theo từng loại sự kiện

Pipeline CI/CD thường được kích hoạt bởi nhiều loại sự kiện: pull request, push lên nhánh chính, tạo tag, phát hành phiên bản, lịch chạy định kỳ, thao tác thủ công hoặc một workflow khác hoàn tất. Mỗi sự kiện có mức độ tin cậy và mục đích khác nhau. Một pull request có thể chứa mã do người ngoài đóng góp; một tag phát hành có thể được tạo từ commit đã review; một deployment production cần quyền cao hơn test thông thường. Nếu mọi sự kiện đều nhận cùng secret và quyền ghi, một thay đổi mã chưa tin cậy có thể lấy credential hoặc thực hiện hành động vượt quá phạm vi cần thiết.

**Quản lý secret và quyền theo sự kiện** là thiết kế pipeline sao cho mỗi job chỉ nhận credential, token và quyền tối thiểu cần thiết sau khi kiểm tra nguồn kích hoạt, ref, actor, môi trường và mức độ tin cậy của mã được thực thi. Secret cần được lưu trong kho bí mật, cấp trong phạm vi hẹp, có thời hạn phù hợp, được che khỏi log và thu hồi khi không còn cần.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, điều này ảnh hưởng trực tiếp đến cách tổ chức test và release: test từ pull request cần chạy với quyền hạn chế; job publish hoặc deploy chỉ chạy từ nguồn đã được bảo vệ; credential cho môi trường test phải tách khỏi production; bằng chứng cần ghi được job nào đã dùng quyền nào mà không tiết lộ giá trị secret.

## 1. Vì sao quyền phải phụ thuộc vào loại sự kiện?

Một pipeline có thể chạy cùng một repository nhưng thực hiện các công việc rất khác:

- Pull request cần checkout mã, build và chạy test để phản hồi nhanh cho người đóng góp.
- Push lên nhánh chính cần chạy regression và có thể tạo artifact nội bộ.
- Tag phát hành cần ký, publish package hoặc tạo release.
- Deployment cần quyền truy cập cloud hoặc cluster.
- Lịch chạy ban đêm có thể cần truy cập dữ liệu test, sandbox hoặc dịch vụ báo cáo.
- Workflow thủ công có thể được dùng để replay test, phát hành hoặc chạy migration.
- Workflow được kích hoạt bởi workflow khác có thể nhận artifact được tạo từ mã chưa tin cậy.

Nếu cấp một token có quyền ghi source, publish và credential production cho tất cả job, bất kỳ code hoặc action nào chạy trong pipeline đều có cơ hội sử dụng quyền đó. Khi job chạy mã từ pull request, script build hoặc test có thể đọc biến môi trường, gọi API hoặc gửi dữ liệu ra ngoài.

Hãy xem quyền là một phần của thiết kế test run:

1. Xác định sự kiện nào kích hoạt job.
2. Xác định ai có thể tạo sự kiện và thay đổi mã/ref liên quan.
3. Xác định job checkout hoặc thực thi mã từ nguồn nào.
4. Xác định tài nguyên mà job thực sự cần truy cập.
5. Cấp quyền trong phạm vi nhỏ nhất và thời gian ngắn nhất.
6. Chỉ chuyển sang job đặc quyền sau một ranh giới tin cậy có thể kiểm chứng.

Tên sự kiện tự nó không làm mã trở nên đáng tin. Ví dụ, một push lên nhánh có thể do tài khoản bị chiếm quyền thực hiện; một workflow thủ công vẫn có thể chạy trên ref không được phép. Cần xét cả event, ref, actor, protection rule và nguồn mã được thực thi.

## 2. Phân biệt secret, token và quyền truy cập

Các thông tin xác thực trong pipeline có đặc tính và vòng đời khác nhau:

| Loại | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Repository token | Token đọc source hoặc tải dependency riêng | Scope read-only, thời hạn ngắn, chỉ cấp cho job cần |
| Publish credential | Token đẩy package lên registry | Chỉ cấp cho job publish sau khi kiểm tra nguồn phát hành |
| Deployment credential | Credential truy cập cloud hoặc cluster | Ưu tiên OIDC/federation và role theo môi trường |
| Signing key | Khóa ký artifact, image hoặc release | Dùng signing service/HSM hoặc secret scope riêng, giới hạn người gọi |
| Test credential | Account/password/API key cho sandbox | Tách khỏi production, quyền tối thiểu, dữ liệu giả |
| Database credential | User/password hoặc connection secret | Tài khoản riêng cho test, giới hạn schema/database |
| Platform token | Token do CI cấp cho workflow | Khai báo quyền cụ thể theo job |
| Short-lived credential | Token được đổi từ OIDC hoặc secret broker | TTL ngắn, audience và subject được ràng buộc |

**Secret** là giá trị bí mật như password, API key, private key hoặc token. **Permission** mô tả hành động mà identity được phép thực hiện. Một token có thể là secret nhưng scope của nó mới quyết định token có thể đọc, ghi hoặc deploy tới đâu. Che giá trị token khỏi log không làm token trở nên ít quyền hơn.

Không dùng một credential tổng hợp cho mọi mục đích. Tách token đọc source, token publish, credential test và quyền deploy để một job bị xâm phạm không tự động có toàn bộ quyền của pipeline.

## 3. Các nguyên tắc nền tảng

**Least privilege:** mỗi job chỉ nhận quyền cần để hoàn thành nhiệm vụ. Job lint/test thường chỉ cần đọc source và tải dependency; job publish mới cần quyền ghi registry; job deploy mới cần quyền tới môi trường đích.

**Default deny:** không cấp secret hoặc quyền ghi mặc định cho mọi event. Nếu event/ref/actor không khớp chính sách, job đặc quyền không chạy.

**Short-lived access:** ưu tiên token ngắn hạn được cấp lúc chạy thay cho key tĩnh sống lâu. Nếu phải dùng secret tĩnh, giới hạn scope, thời hạn và nơi sử dụng.

**Separation of duties:** build/test, approval và deployment có thể thuộc các job hoặc environment khác nhau. Người tạo thay đổi không nhất thiết được tự phê duyệt production.

**Explicit trust boundary:** artifact, cache, output và mã từ workflow chưa tin cậy phải được coi là dữ liệu không tin cậy khi chuyển sang workflow có quyền cao hơn.

**Auditability:** lưu event name, ref, actor, run ID, job, environment, permission set và identity được dùng. Không ghi secret value.

**No secret in source:** không commit credential vào code, fixture, Dockerfile, workflow YAML, command line hoặc artifact.

## 4. Ma trận tin cậy theo loại sự kiện

Bảng dưới đây là điểm khởi đầu. Chính sách cuối cùng phải xét quyền của người tạo event, branch/tag protection và mã mà job sẽ thực thi.

| Sự kiện | Mức tin cậy mặc định | Secret nên cấp | Quyền thường phù hợp |
|---|---|---|---|
| Pull request từ fork | Không tin cậy | Không cấp repository/environment secret | Đọc source, build/test sandbox, token nền tảng read-only |
| Pull request từ nhánh cùng repository | Cần đánh giá theo quyền contributor và protection | Chỉ cấp secret test không nhạy cảm nếu thật sự cần; tránh secret publish/deploy | Read-only, không có quyền production |
| Push lên nhánh feature | Cần đánh giá nguồn push | Thường không cần secret ngoài dependency read-only | Read-only |
| Push lên nhánh chính được bảo vệ | Tin cậy cao hơn sau review và protection | Secret nội bộ cần cho artifact/test; không mặc định cấp production | Read-only hoặc quyền ghi artifact cần thiết |
| Tag/release được bảo vệ | Sự kiện phát hành có điều kiện | Signing/publish credential trong job release | Quyền ghi package/release có giới hạn |
| Schedule | Chạy theo lịch trên ref đã cấu hình | Secret test/sandbox cần cho tác vụ định kỳ | Read-only hoặc scope tác vụ cụ thể |
| Manual dispatch | Phụ thuộc người chạy, ref và input | Chỉ cấp sau authorization và environment approval nếu cần | Theo nhiệm vụ được cho phép |
| Workflow hoàn tất (workflow_run) | Có thể mang artifact từ workflow ít tin cậy | Không tin artifact hoặc mã upstream; chỉ cấp quyền tối thiểu sau kiểm tra | Quyền đặc biệt phải được cô lập và kiểm tra chặt |
| Deployment environment | Theo protection rule và approval | Secret chỉ thuộc môi trường đích | Quyền deploy đúng môi trường |
| Reusable workflow | Phụ thuộc caller và secrets được truyền | Truyền rõ từng secret cần thiết | Giới hạn quyền caller/callee theo job |
| Dependabot/security bot PR | Xử lý như nguồn không tin cậy | Không cấp secret thường dùng cho release | Read-only, test cô lập |

“Tin cậy cao hơn” không có nghĩa an toàn tuyệt đối. Branch protection, required review, status check, CODEOWNERS, tag protection và quyền quản trị repository đều là một phần của trust decision.

## 5. Pull request từ fork

Pull request từ fork là ranh giới quan trọng vì người gửi có thể sửa workflow, build script, test, dependency manifest hoặc mã được pipeline thực thi. Trong GitHub Actions, với sự kiện pull_request từ fork, repository secrets không được cung cấp cho workflow theo mặc định và GITHUB_TOKEN bị giới hạn quyền đọc. Đây là cơ chế bảo vệ cần được giữ nguyên.

Chiến lược phù hợp:

- Chạy lint, unit test và build không cần secret.
- Dùng fixture giả, mock server hoặc dịch vụ test không chứa dữ liệu nhạy cảm.
- Chỉ tải dependency công khai hoặc dùng credential read-only có scope phù hợp nếu nền tảng cho phép và thật sự cần.
- Không publish package, ký artifact hoặc deploy từ job kiểm tra pull request.
- Không tải và thực thi script/artifact do pull request tạo trong job có quyền cao.
- Giữ quyền GITHUB_TOKEN tối thiểu, thường chỉ cần contents: read.
- Dùng runner ephemeral hoặc môi trường cách ly nếu test thực thi mã không tin cậy.

Không nên tìm cách chuyển secret vào workflow fork PR bằng cách copy token vào input, artifact, cache, comment hoặc variable. Nếu một test cần credential, cân nhắc tạo sandbox credential dùng một lần, không có quyền truy cập dữ liệu hoặc tài nguyên quan trọng; chỉ dùng khi quy trình cấp phát và thu hồi đã được thiết kế an toàn.

## 6. Pull request từ nhánh cùng repository

PR từ nhánh cùng repository thường có thể nhận secret tùy cấu hình nền tảng và quyền actor. Tuy nhiên, việc mã nằm trong cùng repository không tự động làm nó đáng tin. Một contributor có thể sửa pom.xml, Gradle task, npm script, test fixture, Dockerfile hoặc workflow để đọc biến môi trường và gửi secret ra ngoài.

Nếu repository có nhiều contributor với mức quyền khác nhau:

- Coi mã PR là không tin cậy cho tới khi được review và merge vào nhánh được bảo vệ.
- Không đưa publish/deploy/signing secret vào job chạy code PR.
- Tách kiểm tra PR khỏi job phát hành hoặc deployment.
- Dùng CODEOWNERS/review bắt buộc cho workflow, script build và vùng cấu hình bảo mật.
- Hạn chế ai có quyền sửa repository secrets, environments và runner configuration.
- Tránh dùng self-hosted runner lâu dài có quyền truy cập mạng nội bộ cho PR không tin cậy.

Nếu cần chạy integration test với sandbox secret trên PR nội bộ, cấp một credential riêng có quyền rất hạn chế, dữ liệu giả, quota thấp và có thể thu hồi nhanh. Job phải chạy trên runner cách ly, không dùng lại máy có credential production.

## 7. Rủi ro của pull_request_target

Trong GitHub Actions, pull_request_target chạy workflow theo ngữ cảnh của nhánh base và có thể nhận quyền/secret của repository. Điều này hữu ích cho một số thao tác quản lý PR như gắn label hoặc bình luận, nhưng nguy hiểm nếu workflow checkout hoặc thực thi mã từ head của PR.

Không làm các việc sau trong job pull_request_target có quyền:

- Checkout commit của pull request rồi chạy test/build/script của commit đó.
- Thực thi artifact hoặc script do PR tạo.
- Cài dependency từ manifest chưa được tin cậy rồi chạy lifecycle script với secret.
- Đưa secret vào môi trường có thể bị mã PR đọc.
- Dùng output do PR kiểm soát làm shell command, path hoặc tên action mà không xác thực.

Nếu cần thao tác metadata PR, giữ job nhỏ, không checkout mã PR và chỉ gọi API cần thiết với quyền tối thiểu. Nếu cần kiểm tra code PR, dùng pull_request với quyền hạn chế và không có secret nhạy cảm.

## 8. Push lên nhánh chính và nhánh được bảo vệ

Push lên nhánh chính thường là điểm bắt đầu của regression, build artifact hoặc chuẩn bị phát hành. Có thể cấp một số quyền nội bộ sau khi protection rule bảo đảm thay đổi đã qua review và required checks.

Kiểm soát nên có:

- Chặn push trực tiếp nếu quy trình yêu cầu pull request review.
- Required status checks và review từ owner phù hợp.
- CODEOWNERS cho workflow, script deploy, Dockerfile và cấu hình credential.
- Giới hạn ai có thể bypass branch protection.
- Dùng token read-only cho regression nếu test chỉ đọc source/dependency.
- Chỉ cấp quyền ghi artifact/package ở job cần publish nội bộ.
- Không tự động cấp production secret cho toàn bộ workflow chỉ vì event là push vào main.

Một nhánh được bảo vệ giảm rủi ro nhưng không thay thế phân quyền job. Ví dụ, job kiểm tra coverage không cần credential deploy; job tạo release artifact có thể cần signing identity nhưng không cần quyền sửa repository.

## 9. Tag và release

Tag phát hành thường kích hoạt publish package, ký artifact, tạo release notes hoặc deploy. Vì đây là hành động có side effect, cần kiểm tra tag pattern và nguồn commit.

Biện pháp:

- Chỉ cho phép tag theo quy ước, ví dụ vMAJOR.MINOR.PATCH.
- Bảo vệ tag pattern để chỉ release manager hoặc quy trình được phép tạo/xóa tag.
- Xác minh tag trỏ tới commit thuộc nhánh đã được review/merge.
- Kiểm tra artifact được build từ commit/tag dự kiến.
- Dùng quyền package write chỉ trong job publish.
- Dùng signing service hoặc identity riêng cho ký artifact.
- Yêu cầu environment approval cho production release/deploy.
- Ghi digest, provenance, commit SHA và tag vào release metadata.

Không dựa vào tên tag đơn thuần để quyết định tin cậy. Người có quyền tạo tag có thể trỏ tag tới commit khác nếu repository không bảo vệ tag. Job release nên xác minh cả ref, commit và chính sách bảo vệ.

## 10. Schedule và workflow thủ công

### Schedule

Scheduled workflow thường chạy trên default branch hoặc ref theo semantics của nền tảng. Nó có thể dùng secret để kiểm tra sandbox, chạy regression ban đêm hoặc thu thập báo cáo. Hãy:

- Cấp secret chỉ cho job thực sự gọi dịch vụ cần thiết.
- Dùng account test và dữ liệu giả.
- Đặt quota/rate limit và timeout.
- Xác minh branch/ref của workflow và trạng thái run.
- Không để schedule job dùng credential production chỉ vì chạy ngoài giờ.
- Thu hồi credential tạm và cleanup resource sau run.

### Manual dispatch

Workflow thủ công cần kiểm tra người khởi chạy, ref, input và environment. Không cho input tự do quyết định endpoint, shell command, role hoặc secret name.

- Giới hạn ai có thể dispatch workflow đặc quyền.
- Validate input theo allowlist.
- Giới hạn ref được phép, chẳng hạn nhánh chính hoặc tag được bảo vệ.
- Dùng environment approval cho staging/production.
- Tách thao tác read-only, replay test và deploy thành job/permission riêng.
- Ghi actor, ref, input đã chuẩn hóa và approval metadata vào audit log.

Input từ người dùng vẫn là dữ liệu không tin cậy. Không nội suy trực tiếp input vào shell command; truyền qua biến môi trường hoặc file có kiểm tra và dùng API an toàn.

## 11. workflow_run và ranh giới artifact

workflow_run có thể kích hoạt một workflow sau khi workflow khác hoàn tất. Workflow sau có thể có quyền cao hơn hoặc truy cập secret mà workflow trước không có. Đây là điểm cần thận trọng: artifact do workflow PR tạo có thể chứa file thực thi, symlink, script, tên path bất thường hoặc dữ liệu được thiết kế để khai thác bước xử lý artifact.

Nguyên tắc:

- Không checkout hoặc thực thi mã từ PR trong workflow đặc quyền.
- Không chạy script được lấy trực tiếp từ artifact upstream.
- Xác minh workflow nguồn, event nguồn, repository, ref, commit SHA và run ID.
- Xử lý artifact như dữ liệu không tin cậy: giới hạn kích thước, kiểm tra file path, loại file và nội dung.
- Không giải nén artifact vào thư mục có file thực thi hoặc cấu hình đặc quyền sẽ được job sau sử dụng.
- Chỉ chuyển dữ liệu cần thiết qua một schema đã xác định; tạo artifact mới từ dữ liệu đã xác thực nếu cần.
- Giữ quyền và secret của workflow sau ở mức tối thiểu.

Nếu mục đích chỉ là đăng kết quả test, workflow sau nên đọc report dạng dữ liệu và gọi API với quyền nhỏ. Không biến artifact thành mã có thể chạy trong job publish/deploy.

## 12. Dependabot và bot tự động

PR do bot tạo vẫn có thể thay đổi dependency, lockfile và script được thực thi trong build. Không nên mặc định bot đáng tin hơn contributor.

- Dùng chính sách secret hạn chế tương tự fork PR.
- Không cấp publish/deploy credential cho job test PR của bot.
- Review thay đổi dependency lớn hoặc thay đổi build plugin/lifecycle script.
- Dùng dependency review, lockfile validation và vulnerability scan.
- Chỉ cho bot quyền tạo PR hoặc cập nhật dependency trong phạm vi cần thiết.
- Tách quy trình merge tự động khỏi quy trình release.

Nếu cần credential để tải package private, dùng proxy/cache hoặc credential read-only chỉ truy cập đúng package scope; không dùng token có quyền publish hoặc quản trị registry.

## 13. Reusable workflow và truyền secret

Reusable workflow giúp chuẩn hóa build, test, publish và deploy giữa repository. Tuy nhiên, truyền toàn bộ secret từ caller sang callee làm ranh giới quyền khó kiểm soát.

Ưu tiên:

- Khai báo rõ secret nào workflow con cần.
- Truyền từng secret có tên cụ thể thay vì secrets: inherit nếu không thật sự cần.
- Giới hạn permissions ở caller và job trong reusable workflow.
- Xác minh repository/ref của caller nếu workflow chỉ được phép dùng từ nguồn nhất định.
- Pin reusable workflow bên ngoài bằng commit SHA đã review.
- Không để workflow con tự chọn môi trường production từ input không tin cậy.
- Không trả secret qua output; output của job có thể được lưu trong log hoặc truyền tiếp.

secrets: inherit tiện lợi nhưng có thể mở rộng quyền vượt mức cần thiết. Trước khi dùng, liệt kê secret có thể được kế thừa và đánh giá toàn bộ code/action trong workflow con.

## 14. Cấp secret theo scope nhỏ nhất

Kho secret của CI/CD thường hỗ trợ các scope như organization, repository, environment, project hoặc pipeline. Scope càng rộng thì số job có thể truy cập càng lớn.

| Scope | Phạm vi | Khi phù hợp |
|---|---|---|
| Organization/group | Nhiều repository hoặc project | Secret dùng chung thật sự, có policy và quyền quản trị chặt |
| Repository/project | Một repository/project | Credential riêng cho dự án |
| Environment | Một môi trường như staging/production | Credential deploy hoặc thao tác thuộc môi trường |
| Job | Một job cụ thể nếu nền tảng hỗ trợ | Credential chỉ cần cho một giai đoạn |
| Step/task | Một bước cụ thể | Giảm thời gian và số tiến trình có thể đọc secret |

Ưu tiên scope hẹp nhất có thể. Không đặt token production ở organization scope nếu chỉ một repository deploy. Không đặt publish token ở workflow-level environment nếu chỉ một step publish cần.

Với GitHub Actions, environment secrets chỉ khả dụng cho job tham chiếu environment tương ứng sau khi các protection rule được thỏa mãn. Điều này giúp tách credential staging và production, đồng thời gắn approval vào đúng job.

## 15. Truyền secret vào process mà không làm lộ

Khi cần dùng secret trong script, chỉ đưa nó vào step hoặc task cần thiết:

~~~yaml
- name: Publish package
  env:
    REGISTRY_TOKEN: ${{ secrets.REGISTRY_PUBLISH_TOKEN }}
  run: ./ci/publish-package.sh
~~~

Ví dụ này minh họa scope theo step. Script đọc biến môi trường REGISTRY_TOKEN để xác thực. Không in biến, không bật shell tracing như set -x trong bước có secret và không dump toàn bộ environment khi lỗi.

Tránh nội suy secret trực tiếp vào chuỗi lệnh:

~~~yaml
# Không nên: secret bị ghép trực tiếp vào command text.
run: publish-tool --token "${{ secrets.REGISTRY_PUBLISH_TOKEN }}"
~~~

Truyền qua environment thường giảm nguy cơ shell expression bị diễn giải sai, nhưng environment vẫn có thể được đọc bởi process con của step. Vì vậy, chỉ chạy script/action đã review trong step có secret; không gọi code từ pull request hoặc dependency script chưa tin cậy trong cùng process scope.

Không đặt secret trong:

- echo, debug output, stack trace hoặc test report.
- Command-line argument nếu có thể xuất hiện trong process listing.
- Docker build argument hoặc image layer.
- Artifact, cache, test fixture hoặc generated config được lưu lâu.
- URL query string, commit message, issue/PR comment.
- File được upload cho job khác nếu không có cơ chế bảo vệ rõ.

Nếu cần file credential, tạo file tạm với permission hạn chế, không upload artifact, rồi xóa trong teardown. Dùng secret mount hoặc credential provider của nền tảng nếu có.

## 16. Masking log không thay thế kiểm soát truy cập

Nền tảng CI thường tự che secret đã đăng ký trong log. Một số nền tảng cho phép đăng ký giá trị động để masking. Đây chỉ là biện pháp giảm rò rỉ vô ý, không phải ranh giới bảo mật.

Masking có thể thất bại khi:

- Secret được encode, cắt nhỏ, biến đổi hoặc ghép chuỗi.
- Giá trị xuất hiện trong file artifact, cache, screenshot hoặc output của công cụ khác.
- Script gửi dữ liệu ra network.
- Secret được truyền qua output hoặc process khác không thuộc cơ chế masking.
- Log được lưu ở hệ thống bên ngoài CI.

Không dùng masking như lý do để cho phép in credential. Không đưa secret vào test assertion message hoặc exception text. Khi phát hiện secret đã bị lộ, cần revoke/rotate ngay theo incident process; xóa log không thay thế việc thu hồi credential.

## 17. Ưu tiên OIDC và credential ngắn hạn

OpenID Connect (OIDC) cho phép workflow lấy identity token từ CI provider rồi đổi token đó lấy credential ngắn hạn ở cloud hoặc dịch vụ hỗ trợ federation. Cách này giảm nhu cầu lưu cloud access key dài hạn trong secret store.

Luồng khái quát:

1. Job được cấp quyền yêu cầu OIDC token.
2. CI phát token có claims mô tả repository, ref, workflow, environment, actor và audience theo provider.
3. Job gửi token tới identity provider của cloud/service.
4. Trust policy kiểm tra claims và quyết định có cấp credential tạm hay không.
5. Credential có TTL ngắn và role giới hạn.
6. Credential hết hạn sau thời gian cấu hình hoặc bị revoke theo khả năng provider.

OIDC không tự động làm workflow an toàn. Nếu job không tin cậy có quyền yêu cầu token và trust policy chấp nhận identity quá rộng, job đó cũng có thể xin credential. Chỉ cấp quyền OIDC cho job cần và ràng buộc trust policy theo repository, branch/tag, workflow, environment và audience.

Trong GitHub Actions, id-token: write cho phép job yêu cầu OIDC token; nó không tự cấp quyền ghi vào cloud. Quyền thực tế phụ thuộc trust relationship và role mà cloud cấp. Không dùng wildcard subject quá rộng nếu có thể ràng buộc cụ thể hơn.

## 18. Ràng buộc trust policy của OIDC

Trust policy nên xác minh ít nhất các thuộc tính phù hợp với use case:

- Repository/organization chính xác.
- Ref được phép, ví dụ nhánh release hoặc tag được bảo vệ.
- Environment được yêu cầu nếu dùng deployment environment.
- Workflow hoặc reusable workflow identity nếu provider hỗ trợ claim tương ứng.
- Audience đúng với dịch vụ nhận token.
- Actor hoặc repository owner nếu chính sách yêu cầu.
- Token chưa hết hạn và issuer/signature hợp lệ.

Ví dụ về nguyên tắc:

~~~text
Allow deploy role only when:
  repository == "org/product"
  ref == "refs/heads/main"
  environment == "production"
  audience == "cloud-deploy"
~~~

Đây là pseudocode mô tả điều kiện, không phải cú pháp trust policy của một cloud provider cụ thể. Hãy dùng cú pháp và claim được provider hỗ trợ; một số provider ánh xạ subject/audience khác nhau.

Không cấp role production chỉ dựa trên repository name nếu mọi branch, tag và workflow trong repository đều có thể xin token. Cần xác minh ref và workflow/environment được bảo vệ.

## 19. GITHUB_TOKEN và permission theo job

GitHub Actions cấp GITHUB_TOKEN cho workflow để tương tác với repository. Token này có permission theo cấu hình workflow/job. Nên khai báo rõ quyền thay vì dựa vào default của repository hoặc organization.

Ví dụ job chỉ cần checkout source:

~~~yaml
permissions:
  contents: read
~~~

Job publish package có thể cần thêm quyền ghi package:

~~~yaml
permissions:
  contents: read
  packages: write
~~~

Job lấy OIDC token có thể cần:

~~~yaml
permissions:
  contents: read
  id-token: write
~~~

Khi khai báo permissions, các permission không được liệt kê sẽ không được cấp theo quy tắc của GitHub Actions. Vì vậy, mỗi job cần liệt kê đầy đủ quyền thực sự cần, không sao chép một bộ quyền rộng sang mọi job.

Ví dụ quyền thường gặp:

| Permission | Khi cần |
|---|---|
| contents: read | Checkout hoặc đọc repository |
| contents: write | Tạo/update release hoặc ghi nội dung repository nếu workflow thật sự cần |
| packages: write | Publish package lên GitHub Packages |
| pull-requests: write | Comment, label hoặc cập nhật PR |
| checks: write | Tạo/cập nhật check run khi cần |
| deployments: write | Tạo deployment record theo quy trình |
| id-token: write | Yêu cầu OIDC token |

Không cấp write-all hoặc quyền quản trị repository cho job test thông thường. Nếu một action cần quyền bổ sung, kiểm tra tài liệu và source của action rồi cấp đúng permission ở job sử dụng nó.

## 20. Environment protection và secret theo môi trường

Deployment environment giúp gắn quyền truy cập, secret và điều kiện approval vào môi trường đích. Ví dụ có thể có test, staging và production, mỗi môi trường dùng credential và policy riêng.

| Environment | Secret/identity | Protection phù hợp |
|---|---|---|
| Test | Account/API key sandbox, database test | Không truy cập production; dữ liệu giả; cleanup tự động |
| Staging | Credential deploy staging, test integration | Chỉ branch được phép; approval nếu cần |
| Production | Role deploy production, signing identity | Required reviewers, branch/tag restriction, audit và rollback plan |

Với GitHub Actions, một job khai báo environment production có thể bị chặn cho tới khi protection rule được thỏa mãn; environment secrets chỉ được cấp cho job theo cơ chế environment. Hãy cấu hình allowed branches/tags và required reviewers theo chính sách release.

Không dùng một secret DEPLOY_TOKEN cho mọi môi trường nếu có thể cấp role riêng. Credential staging không nên truy cập production; credential production không nên được dùng trong regression hoặc pull request test.

## 21. Tách workflow kiểm tra mã không tin cậy và workflow đặc quyền

Một thiết kế phổ biến là chia pipeline thành các giai đoạn có trust boundary rõ:

1. **PR validation:** chạy lint/build/unit test, quyền read-only, không có secret nhạy cảm.
2. **Protected-branch CI:** chạy regression và tạo artifact nội bộ, quyền theo nhiệm vụ.
3. **Release preparation:** xác minh tag/commit, tạo provenance và ký artifact bằng identity riêng.
4. **Deployment:** dùng environment protection và credential ngắn hạn cho đúng môi trường.

Artifact chuyển giữa các giai đoạn cần có nguồn gốc và integrity. Job đặc quyền không nên thực thi script được đóng gói từ job PR. Nếu dùng artifact để deploy, build artifact từ commit đã được xác minh, ghi digest và kiểm tra digest trước khi publish/deploy.

Không cho job PR ghi cache mà job release tin cậy sử dụng như nguồn executable. Cache có thể bị poisoning nếu key/scope cho phép mã không tin cậy ghi dữ liệu rồi job đặc quyền khôi phục và thực thi. Dùng cache key theo trust level, tránh restore cache từ PR không tin cậy trong job đặc quyền và không lưu secret trong cache.

## 22. Ví dụ GitHub Actions: tách PR validation và publish theo tag

Ví dụ dưới đây minh họa hai job có quyền khác nhau. Job validation chỉ đọc source; job publish chỉ chạy khi push một tag phiên bản và sử dụng environment cùng permission riêng.

~~~yaml
name: Validate and publish

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ['v*']

permissions: {}

jobs:
  validate:
    if: >-
      github.event_name == 'pull_request' ||
      (github.event_name == 'push' && github.ref == 'refs/heads/main')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh

  publish:
    if: >-
      github.event_name == 'push' &&
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
      - name: Authenticate to registry
        uses: <REVIEWED_REGISTRY_OIDC_ACTION>@<REVIEWED_FULL_COMMIT_SHA>
      - name: Publish package
        run: ./ci/publish-package.sh
~~~

Các placeholder SHA và action cần được thay bằng commit SHA đã review của action thật. Đây là mẫu cấu trúc, cần bổ sung xác minh tag trỏ tới commit đã được chấp nhận và cấu hình environment protection. Nếu registry hỗ trợ OIDC, job publish nên đổi OIDC identity lấy token ngắn hạn; nếu không, chỉ đưa publish secret vào step publish qua environment secret.

Job validate không nhận packages: write hoặc id-token: write. Job publish không chạy trên pull request. Việc đặt permissions rỗng ở cấp workflow khiến quyền phải được cấp rõ ở từng job. Cần kiểm tra cú pháp và policy của repository trước khi dùng mẫu này.

## 23. Ví dụ dùng secret trong một step release

Nếu registry chưa hỗ trợ OIDC và yêu cầu token tĩnh, đặt secret trong environment production rồi chỉ ánh xạ vào bước publish:

~~~yaml
publish:
  if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
  environment: production
  permissions:
    contents: read
  steps:
    - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
    - name: Publish package
      env:
        REGISTRY_TOKEN: ${{ secrets.REGISTRY_PUBLISH_TOKEN }}
      run: ./ci/publish-package.sh
~~~

Không đặt REGISTRY_TOKEN ở cấp workflow. Script publish phải được review, không tải và thực thi script từ PR, không in environment và không lưu token vào file artifact. Sau khi dùng, token cần được rotate theo policy hoặc thay bằng credential ngắn hạn khi registry hỗ trợ.

## 24. Không để input và expression tạo command injection

Event payload và workflow input có thể chứa dữ liệu do người dùng kiểm soát: title, branch name, PR body, label, comment hoặc dispatch input. Nội suy trực tiếp dữ liệu này vào script shell có thể tạo command injection.

Tránh:

~~~yaml
# Không an toàn nếu title chứa shell syntax.
run: echo "PR title: ${{ github.event.pull_request.title }}"
~~~

Ưu tiên truyền qua environment và xử lý như dữ liệu:

~~~yaml
- name: Print PR title safely
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
~~~

Ngay cả khi truyền qua environment, không dùng giá trị đó làm command, path hoặc expression mà không validate. Tránh eval, shell interpolation động và thực thi script từ input. Với path, chuẩn hóa và kiểm tra nó nằm trong workspace dự kiến.

## 25. Pin action và kiểm soát code chạy cùng secret

Action bên thứ ba có thể đọc environment và token được cấp cho job. Nếu action bị thay đổi hoặc tag bị di chuyển, job có thể thực thi code khác với code đã review.

Thực hành:

- Pin action bên ngoài bằng full commit SHA đã review thay vì tag thay đổi được.
- Theo dõi cập nhật bảo mật và nâng SHA có kiểm soát.
- Ưu tiên action tối thiểu, nguồn rõ và được duy trì.
- Đọc permission/secret mà action yêu cầu.
- Không truyền secret cho action chỉ để thuận tiện nếu action không cần.
- Tách action có quyền ghi hoặc OIDC sang job riêng.
- Review thay đổi workflow/action cùng mức nghiêm ngặt với code ứng dụng.

Một action chạy trong job có secret thường có thể đọc secret thông qua process environment hoặc API mà job được cấp. Vì vậy, pin SHA giảm rủi ro thay đổi nguồn nhưng không thay thế review và least privilege.

## 26. Runner cũng là một ranh giới bảo mật

Self-hosted runner có thể có quyền truy cập mạng nội bộ, filesystem dùng chung, credential cache hoặc máy chủ khác. Nếu chạy mã PR không tin cậy trên runner lâu dài, mã đó có thể tìm cách đọc tài nguyên còn sót từ job trước hoặc truy cập hệ thống nội bộ.

Kiểm soát:

- Dùng ephemeral runner cho job không tin cậy hoặc đảm bảo workspace được reset hoàn toàn.
- Tách runner pool cho PR, build nội bộ và production deployment.
- Không chạy PR code trên runner có credential production hoặc quyền quản trị mạng.
- Dọn workspace, process, container, browser profile và credential cache giữa các job.
- Giới hạn egress/network theo nhu cầu test.
- Chạy job bằng user không có quyền admin.
- Không mount Docker socket hoặc host filesystem vào job không tin cậy nếu không cần.
- Theo dõi runner image, patch level và version của toolchain.

Container không tự tạo ranh giới an toàn tuyệt đối nếu được cấp quyền privileged, host mount hoặc socket điều khiển runtime. Cần xem cả quyền của runner host và các mount/network được cấp.

## 27. Tách secret test khỏi secret production

Test nên dùng credential và dữ liệu phù hợp với môi trường test:

- Account test riêng, không gắn quyền vào dữ liệu khách hàng thật.
- Payment/email/SMS sandbox hoặc sink giả lập.
- Database riêng với dữ liệu tổng hợp hoặc đã được làm sạch.
- Token read-only cho package/dependency registry nếu chỉ cần tải.
- Secret test có quota và TTL thấp.
- Không tái sử dụng production signing key hoặc deploy token trong test suite.

Nếu test cần kiểm tra quyền production, hãy kiểm tra policy/configuration bằng unit/contract test hoặc một cơ chế xác minh không thực hiện side effect thật. Các test production smoke nếu có phải được thiết kế riêng, read-only hoặc thao tác an toàn đã được phê duyệt, có credential scope hẹp và audit đầy đủ.

## 28. Rotation, revocation và incident response

Secret cần vòng đời được quản lý, không chỉ tạo một lần rồi để vô hạn:

1. Tạo secret trong secret manager/CI store với owner và mục đích rõ.
2. Gán scope repository/environment/job tối thiểu.
3. Đặt expiry hoặc lịch rotation nếu provider hỗ trợ.
4. Theo dõi lần sử dụng, actor, workflow và resource đích.
5. Rotate theo lịch hoặc khi có thay đổi nhân sự/quyền.
6. Revoke ngay khi nghi ngờ bị lộ hoặc job không còn cần.
7. Xác minh credential cũ không còn hoạt động.
8. Cập nhật consumer và ghi audit metadata, không ghi giá trị secret.

Khi phát hiện secret xuất hiện trong log/artifact:

- Revoke/rotate credential trước.
- Xác định workflow, run, job và phạm vi resource có thể đã bị truy cập.
- Kiểm tra audit log của registry/cloud/repository.
- Thu hồi session/token liên quan nếu có.
- Xóa hoặc hạn chế truy cập artifact/log theo incident policy.
- Sửa nguyên nhân gốc và bổ sung secret scanning.
- Chạy lại pipeline sau khi xác minh credential mới và scope.

Xóa log không làm token cũ mất hiệu lực. Ưu tiên thu hồi credential và đánh giá hoạt động đã xảy ra.

## 29. Secret scanning và bảo vệ artifact/cache

Secret scanning nên chạy trên repository, commit, PR và artifact phù hợp. Nó có thể phát hiện chuỗi giống credential nhưng không thay thế thiết kế quyền.

Các kiểm tra hữu ích:

- Secret scanning trước merge và trên lịch.
- Push protection nếu nền tảng hỗ trợ.
- Quét image/container layer và generated config.
- Kiểm tra artifact/report không chứa environment dump hoặc credential.
- Không cache thư mục chứa .env, credential file hoặc cloud config.
- Phân vùng cache theo trust level và ref.
- Không cho workflow đặc quyền thực thi file lấy từ cache do PR không tin cậy ghi.
- Giới hạn retention và quyền tải artifact có secret-adjacent metadata.

Artifact test có thể chứa URL nội bộ, account alias, dữ liệu test hoặc stack trace nhạy cảm. Redact và kiểm soát quyền truy cập artifact ngay cả khi không chứa secret value trực tiếp.

## 30. Kiểm tra quyền theo event trong review

Khi review workflow, không chỉ xem permissions ở đầu file. Cần rà soát từng job và từng step:

1. Event nào có thể kích hoạt job?
2. Ref/branch/tag nào được phép?
3. Actor nào có thể tạo event hoặc dispatch?
4. Job checkout commit nào và có chạy mã từ PR/artifact không?
5. Token có permission nào? Có quyền write không cần thiết không?
6. Secret nào có thể truy cập ở workflow/job/environment/step?
7. Action bên ngoài có được pin SHA và review không?
8. Runner có mạng nội bộ, persistent workspace hoặc credential cache không?
9. Artifact/cache từ job khác có được tin và thực thi không?
10. Có approval, audit, TTL, rotation và cleanup không?

Một workflow có thể khai báo quyền hẹp ở cấp file nhưng một reusable workflow/action vẫn mở rộng quyền hoặc nhận secret được truyền từ caller. Review cần theo chuỗi gọi thực tế.

## 31. Ma trận ví dụ cho một pipeline nhiều event

| Job | Event/ref được phép | Secret | Permission | Điều kiện bảo vệ |
|---|---|---|---|---|
| Lint và unit test | Pull request, push branch | Không cần secret | contents: read | Runner cách ly, không thực thi với production credential |
| Integration test sandbox | Nhánh chính hoặc PR nội bộ đã được cho phép | Sandbox credential riêng | Read-only token và quyền API tối thiểu | Account test, quota, environment test, không truy cập production |
| Regression nightly | Schedule trên default branch | Secret test/report nếu cần | Read-only và scope báo cáo | Xác minh ref, timeout, cleanup |
| Build artifact | Push nhánh chính được bảo vệ | Thường không cần secret hoặc chỉ dependency read token | contents: read | Build từ commit đã review |
| Publish package | Tag/release được bảo vệ | Publish token hoặc OIDC role | packages: write, có thể id-token: write | Tag protection, digest/provenance, environment approval |
| Deploy staging | Main/release branch theo policy | Staging role | OIDC và quyền deploy staging | Environment rule và audit |
| Deploy production | Release được phê duyệt | Production role ngắn hạn | OIDC và scope deploy cần thiết | Required reviewers, allowed ref, change approval |
| Comment PR result | PR từ nguồn được hỗ trợ | Không cần secret tùy nền tảng | pull-requests: write | Job chỉ xử lý metadata, không thực thi mã PR với quyền ghi |

Ma trận này cần được điều chỉnh theo nền tảng CI, repository visibility, loại runner và chính sách tổ chức. Nếu một job không có lý do rõ ràng để truy cập secret hoặc quyền ghi, hãy bỏ quyền đó.

## 32. Những anti-pattern cần tránh

- **Một bộ secret dùng cho mọi event:** PR code có thể tiếp cận credential publish/deploy.
- **Cấp write-all cho toàn workflow:** mở rộng tác động khi action hoặc script bị xâm phạm.
- **Đưa production secret vào integration test:** test có thể tạo side effect trên hệ thống thật.
- **Dùng pull_request_target rồi checkout/execute PR head:** thực thi mã không tin cậy trong ngữ cảnh đặc quyền.
- **Dùng workflow_run và chạy script từ artifact upstream:** artifact có thể do workflow ít tin cậy tạo.
- **Dùng secrets: inherit theo mặc định:** truyền nhiều secret hơn callee cần.
- **Dùng tag action thay đổi được:** workflow có thể chạy code khác với code đã review.
- **Dùng self-hosted runner lâu dài cho PR không tin cậy:** state hoặc quyền host có thể bị khai thác.
- **In secret để debug:** masking có thể không bao phủ mọi dạng biến đổi và artifact.
- **Đưa secret vào command line, Docker build arg hoặc cache:** tăng bề mặt rò rỉ.
- **Tin branch/tag name mà không kiểm tra protection:** ref có thể do actor không phù hợp tạo hoặc thay đổi.
- **Cho manual input quyết định shell command/secret name:** mở đường injection hoặc chọn nhầm môi trường.
- **Không rotate sau incident:** credential đã lộ vẫn có thể dùng được.
- **Chỉ xóa log mà không revoke token:** không ngăn truy cập tiếp theo.

## 33. Checklist quản lý secret và quyền theo event

**Event và trust boundary**

- [ ] Liệt kê event, ref, actor và nguồn mã mà từng job thực thi.
- [ ] Pull request/fork/Dependabot được xử lý như mã không tin cậy.
- [ ] pull_request_target không checkout hoặc thực thi mã PR.
- [ ] workflow_run không thực thi artifact/script từ workflow ít tin cậy.
- [ ] Tag/release/manual dispatch có kiểm tra ref, actor và protection.

**Secret và permission**

- [ ] Mỗi job khai báo permission tối thiểu; job test thường read-only.
- [ ] Secret được scope theo repository/environment/job/step.
- [ ] Publish, signing, test và production credential được tách riêng.
- [ ] Ưu tiên OIDC/short-lived credential với trust policy chặt.
- [ ] Không truyền toàn bộ secret qua reusable workflow nếu không cần.
- [ ] Không in secret, đưa vào command line, cache, artifact hoặc image layer.

**Runner, artifact và vận hành**

- [ ] Runner cho mã không tin cậy được cách ly và reset giữa job.
- [ ] Action/reusable workflow bên ngoài được pin bằng SHA đã review.
- [ ] Artifact/cache được phân loại theo trust level và kiểm tra trước khi dùng.
- [ ] Environment production có approval và allowed ref phù hợp.
- [ ] Secret có owner, TTL/rotation và quy trình revoke.
- [ ] Secret scanning và audit log được bật phù hợp.
- [ ] Khi cleanup/incident, thu bằng chứng an toàn rồi revoke/rotate nếu cần.

Quản lý secret và quyền theo từng loại sự kiện giúp pipeline thực hiện đúng nhiệm vụ mà không trao quyền cao cho mọi job. Hãy coi mã PR, artifact và input từ event là không tin cậy cho tới khi được xác minh; cấp permission và secret theo job, ưu tiên credential ngắn hạn, bảo vệ environment và runner, đồng thời ghi audit mà không lưu secret value. Khi ranh giới giữa validate, publish và deploy được tách rõ, test suite vẫn có thể chạy rộng trong CI/CD mà không mở đường từ một job kiểm tra thông thường tới tài nguyên phát hành hoặc production.
