# Bảo vệ môi trường quan trọng khỏi mã hoặc đề xuất không tin cậy

Pipeline CI/CD thường chạy mã do nhiều người và nhiều nguồn đóng góp. Một pull request có thể đến từ contributor bên ngoài, một nhánh thử nghiệm, bot tự động hoặc một tài khoản đã bị chiếm quyền. Mã nguồn, cấu hình pipeline, script build, dependency và artifact đều có thể chứa hành vi không mong muốn. Nếu pipeline chạy những nội dung này với quyền truy cập production, secret hoặc hạ tầng nội bộ, một thay đổi chưa được tin cậy có thể trở thành đường xâm nhập vào môi trường quan trọng.

Bảo vệ môi trường quan trọng đòi hỏi phân biệt rõ nguồn mã, quyền thực thi, danh tính pipeline, artifact được phép phát hành và người có quyền phê duyệt. Một đề xuất chưa được tin cậy có thể cần được build và kiểm thử, nhưng phải chạy trong môi trường cô lập với quyền tối thiểu. Việc triển khai lên staging hoặc production cần một chuỗi tin cậy riêng, dựa trên thay đổi đã được review, artifact có nguồn gốc xác minh được và quyền triển khai được cấp đúng lúc.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối CI/CD với quản lý môi trường đích, artifact, cấu hình và phát hành an toàn. Mục tiêu là để nhóm vẫn có thể nhận đóng góp và kiểm tra tự động, đồng thời ngăn mã hoặc đề xuất không tin cậy sử dụng quyền của môi trường quan trọng.

## 1. Xác định môi trường quan trọng và ranh giới tin cậy

Không phải mọi môi trường đều có cùng mức độ rủi ro. Trước khi thiết kế pipeline, cần phân loại môi trường theo dữ liệu, quyền truy cập và tác động nếu bị thay đổi.

| Loại môi trường | Mục đích | Mức kiểm soát thường cần |
|---|---|---|
| Local / sandbox | Phát triển và thử nghiệm cá nhân | Dữ liệu giả, quyền cục bộ, không có credential quan trọng |
| Preview / ephemeral | Review thay đổi hoặc kiểm thử PR | Cô lập theo PR, quota, dữ liệu tổng hợp, quyền hạn chế |
| Development / integration | Tích hợp các thay đổi đã qua kiểm soát cơ bản | Secret riêng, dịch vụ thử nghiệm, truy cập giới hạn |
| Staging / pre-production | Xác minh bản phát hành ứng viên | Artifact đã được xác định, cấu hình gần production, phê duyệt phù hợp |
| Production | Phục vụ người dùng và dữ liệu thật | Quyền triển khai chặt, audit, approval, giám sát và rollback |

Ranh giới tin cậy là điểm mà dữ liệu hoặc hành động từ một vùng có mức tin cậy thấp có thể tác động đến vùng có mức tin cậy cao hơn. Ví dụ:

- Pull request từ fork gửi mã vào repository chính.
- Workflow của pull request yêu cầu quyền ghi vào repository.
- Script build chạy trên runner có credential cloud.
- Artifact do job không tin cậy tạo ra được job deploy có quyền cao sử dụng.
- Cache từ nhánh bên ngoài được khôi phục trong pipeline release.
- Người dùng nhập comment hoặc label để kích hoạt thao tác triển khai.

Mỗi ranh giới cần có điều kiện kiểm tra và giới hạn quyền. Không nên dựa vào tên branch, tên người gửi hoặc việc pipeline chạy thành công để mặc định một thay đổi đã đáng tin cậy.

## 2. Xem mọi nội dung có thể thực thi là một phần của bề mặt tấn công

Mã ứng dụng không phải nguồn rủi ro duy nhất. Pipeline có thể thực thi nhiều thành phần:

- File định nghĩa workflow và pipeline.
- Script build, test, migration và deploy.
- Dockerfile, buildpack hoặc cấu hình image.
- Package manager hook và dependency install script.
- Action, plugin hoặc task từ bên thứ ba.
- Test fixture, generator và công cụ được tải khi chạy.
- Makefile, shell script và lệnh được gọi gián tiếp.
- Artifact, cache và file đầu ra từ job khác.

Một pull request sửa chỉ một file test vẫn có thể thêm lệnh chạy khi cài dependency hoặc sửa pipeline để lấy secret. Một thay đổi Dockerfile có thể thêm bước gửi dữ liệu ra ngoài. Một test có thể đọc biến môi trường và gửi giá trị đó qua mạng.

Vì vậy, khi pipeline chạy code chưa được review, cần giả định code đó có thể thực thi lệnh tùy ý trong phạm vi quyền của runner. Giới hạn quyền của runner và job quan trọng hơn việc chỉ cố gắng nhận diện một số mẫu mã độc.

## 3. Tách kiểm thử mã chưa tin cậy khỏi quyền triển khai

Một mô hình an toàn thường chia pipeline thành các vùng quyền:

1. **Validation cho thay đổi chưa tin cậy:** lint, unit test và kiểm tra tĩnh chạy với quyền đọc tối thiểu, không có secret production.
2. **Build ứng viên:** tạo artifact trong runner cô lập, không được truy cập môi trường quan trọng.
3. **Review và merge:** thay đổi được kiểm tra theo branch protection và quy tắc review.
4. **Build/release đáng tin cậy:** pipeline từ revision đã được chấp nhận tạo hoặc xác minh artifact có provenance.
5. **Deploy:** job riêng lấy artifact theo digest, xác minh nguồn gốc và nhận quyền môi trường trong thời gian cần thiết.
6. **Post-deploy verification:** smoke test và kiểm tra sức khỏe với quyền chỉ đọc hoặc quyền nghiệp vụ được giới hạn.

Việc tách job chỉ có ý nghĩa khi ranh giới quyền thật sự được tách. Nếu job test không tin cậy có thể ghi vào workspace mà job deploy đặc quyền sử dụng, hoặc có thể sửa script được gọi ở bước sau, hai job vẫn có thể bị nối thành một đường thực thi có quyền cao.

Job deploy nên dùng logic triển khai đã được bảo vệ trong nhánh hoặc repository tin cậy. Artifact được lấy từ registry bằng định danh bất biến; không thực thi script deploy tùy ý được đóng gói từ pull request với credential production.

## 4. Quyền tối thiểu cho token và danh tính pipeline

Mỗi job chỉ nên có những quyền cần thiết để hoàn thành nhiệm vụ. Token repository, token cloud và service account có thể tạo ra tác động lớn nếu bị lộ.

Các nguyên tắc:

- Mặc định quyền token ở mức read-only hoặc không cấp quyền nếu không cần.
- Cấp quyền ghi chỉ cho job và bước thực sự cần ghi.
- Không dùng một token quản trị chung cho mọi workflow.
- Giới hạn quyền theo repository, branch, environment, resource và thời gian.
- Tách quyền đọc source, ghi package, tạo release và triển khai.
- Thu hồi hoặc hết hạn credential ngắn hạn sau khi job kết thúc.
- Ghi audit log cho việc cấp và sử dụng quyền.
- Kiểm tra quyền kế thừa từ organization, project hoặc runner.

Một job chỉ chạy unit test thường không cần quyền tạo release, cập nhật branch, ghi package hoặc truy cập cluster. Một job deploy có thể cần quyền cập nhật một service trong một namespace cụ thể, nhưng không cần quyền quản trị toàn bộ cloud account.

Không nên xem token tự động do nền tảng cấp là vô hại. Token đó có thể cho phép đọc repository riêng, ghi comment, tạo tag, sửa artifact hoặc gọi API khác tùy cấu hình.

## 5. Quản lý secret theo môi trường và thời điểm sử dụng

Secret gồm API key, mật khẩu database, signing key, token registry, credential cloud và chứng thư. Một khi mã không tin cậy có thể đọc secret, nó có thể gửi secret ra ngoài qua log, network request hoặc artifact.

Các biện pháp:

- Không cung cấp secret production cho workflow chạy mã từ fork hoặc nhánh chưa tin cậy.
- Dùng secret riêng cho preview, development, staging và production.
- Chỉ đưa secret vào job cần sử dụng, ở bước cần sử dụng.
- Ưu tiên secret manager và credential ngắn hạn thay vì lưu lâu dài trong biến môi trường.
- Không in secret hoặc payload chứa secret vào log.
- Không đưa secret vào artifact, cache, image layer hoặc file test.
- Xoay vòng credential khi nghi ngờ bị lộ.
- Giới hạn network egress để giảm khả năng gửi secret ra ngoài.
- Kiểm tra quyền truy cập secret ở cả workflow, runner và cloud identity.

Secret masking trong log chỉ là lớp bảo vệ phụ. Nó không ngăn script gửi secret qua HTTP, mã hóa secret trước khi ghi, chia nhỏ giá trị hoặc lưu vào artifact. Cách bảo vệ chính là không cấp secret cho code không tin cậy.

## 6. Dùng OIDC và credential ngắn hạn cho cloud

Nhiều nền tảng CI/CD hỗ trợ OpenID Connect (OIDC) để workflow nhận token định danh và trao đổi lấy credential cloud ngắn hạn. Cơ chế này có thể loại bỏ nhu cầu lưu access key dài hạn trong repository.

Để dùng an toàn, cloud trust policy cần kiểm tra các claim quan trọng:

- Issuer đúng là hệ thống CI/CD được tin cậy.
- Audience đúng với dịch vụ nhận token.
- Repository hoặc project đúng.
- Branch, tag hoặc ref đúng với nguồn được phép.
- Environment đúng với môi trường đích.
- Workflow identity hoặc reusable workflow đúng nếu nền tảng cung cấp claim đó.
- Credential có thời hạn ngắn và scope quyền tối thiểu.

Chỉ bật OIDC trong workflow không đủ. Nếu trust policy chấp nhận mọi repository, mọi branch hoặc mọi environment trong organization, mã không tin cậy vẫn có thể yêu cầu credential.

Nên tạo role riêng cho từng môi trường hoặc nhóm tài nguyên. Role production chỉ tin cậy pipeline từ nguồn đã bảo vệ và environment production đã được phê duyệt. Role preview chỉ có quyền tạo tài nguyên tạm trong vùng cô lập, có quota và TTL.

## 7. Bảo vệ workflow trigger và sự kiện từ bên ngoài

Trigger xác định khi nào pipeline chạy và với dữ liệu nào. Các sự kiện như pull request, issue comment, tag, release, workflow completion và manual dispatch có mức tin cậy khác nhau.

Cần kiểm tra:

- Sự kiện đến từ repository nội bộ hay fork.
- Workflow definition được lấy từ revision nào.
- Mã nào được checkout và thực thi.
- Token và secret nào có sẵn trong ngữ cảnh đó.
- Input từ người dùng có thể ảnh hưởng câu lệnh hoặc đường dẫn không.
- Job downstream có tin tưởng artifact và output của job upstream không.

Một số nền tảng cung cấp trigger chạy workflow trong ngữ cảnh repository đích để cho phép phản hồi hoặc gắn nhãn pull request. Nếu workflow đặc quyền này checkout rồi thực thi mã của pull request, nó có thể chạy mã không tin cậy với quyền của repository đích. Đây là ranh giới cần đặc biệt kiểm soát.

Không dùng comment, label hoặc tên branch đơn lẻ làm bằng chứng đủ để cấp quyền production. Các input này có thể do người không có quyền triển khai tạo ra, hoặc có thể bị giả mạo qua quy tắc workflow lỏng lẻo.

## 8. Tránh command injection từ dữ liệu pull request

Tên branch, tiêu đề pull request, comment, tên tag, tên file và giá trị input đều là dữ liệu bên ngoài. Nếu nối trực tiếp chúng vào shell command, ký tự đặc biệt có thể làm thay đổi câu lệnh được thực thi.

Ví dụ nguy hiểm về mặt thiết kế là đặt tiêu đề pull request trực tiếp vào chuỗi shell rồi chạy chuỗi đó. Cách an toàn hơn là:

- Truyền dữ liệu qua input hoặc biến môi trường đã được xử lý theo quy tắc của shell.
- Không ghép dữ liệu chưa tin cậy vào script động.
- Dùng allowlist cho giá trị cần có định dạng cụ thể.
- Kiểm tra độ dài, ký tự và phạm vi của input.
- Tránh hàm eval hoặc cơ chế diễn giải chuỗi thành lệnh.
- Dùng thư viện xử lý dữ liệu thay vì shell khi có thể.
- Tách giá trị hiển thị khỏi tham số điều khiển.

Escape đúng theo một shell không bảo vệ dữ liệu khi nó được chuyển tiếp sang SQL, template engine, YAML, PowerShell hoặc một lệnh khác. Cần xác định ngữ cảnh cuối cùng mà dữ liệu được đưa vào và mã hóa/validate theo ngữ cảnh đó.

## 9. Runner phải được cô lập và có vòng đời ngắn

Runner thực thi pipeline có thể đọc source, truy cập mạng, dùng filesystem và chạy tiến trình con. Nếu runner được tái sử dụng giữa các job có mức tin cậy khác nhau, một job không tin cậy có thể để lại tiến trình, file, credential hoặc cấu hình ảnh hưởng job tiếp theo.

Nên ưu tiên:

- Runner ephemeral hoặc VM/container dùng một lần cho job không tin cậy.
- Mỗi job có workspace và filesystem riêng.
- Không chạy PR không tin cậy trên runner persistent có quyền nội bộ.
- Không chia sẻ Docker socket hoặc host filesystem với job không tin cậy.
- Không gắn cloud credential, SSH agent hoặc kubeconfig vào runner validation.
- Giới hạn CPU, memory, thời gian và dung lượng disk.
- Hạn chế network egress và chỉ cho phép endpoint cần thiết.
- Dọn runner sau job và xác minh credential tạm đã bị thu hồi.
- Cập nhật runner image và công cụ theo quy trình có kiểm soát.

Nếu phải dùng self-hosted runner, cần tạo pool riêng theo mức tin cậy. Runner cho pull request bên ngoài nên ở vùng mạng không thể truy cập production, secret manager hoặc metadata service nhạy cảm. Không dựa vào việc xóa workspace sau job để thay thế cô lập hệ điều hành và danh tính.

## 10. Không để cache và artifact trở thành đường vượt quyền

Cache giúp tăng tốc build nhưng có thể mang nội dung do job trước tạo ra. Nếu job không tin cậy ghi cache rồi job release đặc quyền khôi phục cache đó, nội dung độc hại có thể được thực thi trong ngữ cảnh tin cậy.

Cần:

- Phân vùng cache theo repository, branch và mức tin cậy.
- Không khôi phục cache do fork hoặc PR chưa tin cậy tạo trong job đặc quyền.
- Tránh key fallback quá rộng khiến release job nhận nhầm cache.
- Không lưu secret, token hoặc file credential vào cache.
- Dùng artifact riêng cho từng run và định danh bất biến.
- Kiểm tra tên, đường dẫn, kích thước và loại file khi tải artifact.
- Không chạy script từ artifact chưa xác minh.
- Tách artifact ứng viên từ PR khỏi artifact đủ điều kiện release.

Artifact nên được nhận diện bằng digest, không chỉ bằng tên như latest hoặc build-123. Job deploy phải xác minh digest trước khi sử dụng. Nếu artifact được tạo bởi workflow không tin cậy, việc đổi tên hoặc sao chép artifact vào một release job không làm nó trở nên đáng tin cậy.

## 11. Xác minh nguồn gốc artifact và chuỗi cung ứng phần mềm

Artifact production nên có bằng chứng về cách nó được tạo ra. Provenance có thể ghi nhận:

- Source repository và commit SHA.
- Builder hoặc workflow identity.
- Thời điểm build.
- Dependency và base image.
- Các bước build chính.
- Artifact digest.
- Kết quả kiểm tra và chữ ký/attestation.
- Quan hệ giữa artifact và release.

Pipeline release có thể xác minh chữ ký, attestation và policy trước khi cho phép deploy. Cần tin cậy cả danh tính ký và cách tạo attestation; một artifact được ký bởi workflow có quyền quá rộng hoặc chạy mã không tin cậy vẫn có thể có chữ ký hợp lệ về mặt kỹ thuật nhưng không đạt policy phát hành.

Nên build một artifact bất biến rồi promote cùng digest qua các môi trường. Không build lại riêng cho staging và production nếu muốn bảo đảm nội dung đã kiểm thử chính là nội dung được phát hành. Cấu hình môi trường được truyền riêng và được quản lý như một phần của release record.

## 12. Bảo vệ môi trường bằng approval và policy

Môi trường quan trọng cần có policy xác định ai hoặc workflow nào được phép deploy. Approval có thể gồm:

- Người review được chỉ định.
- Nhóm vận hành hoặc chủ sở hữu service.
- CODEOWNERS hoặc approval cho workflow/configuration nhạy cảm.
- Required checks phải đạt.
- Branch/tag được bảo vệ.
- Cửa sổ triển khai hoặc change freeze.
- Kiểm tra artifact provenance và security scan.
- Environment protection rule trước khi cấp secret và quyền deploy.

Approval nên gắn với một release cụ thể: commit, artifact digest, môi trường đích và thay đổi cấu hình. Nếu artifact hoặc commit thay đổi sau khi phê duyệt, cần đánh giá lại approval theo policy.

Phê duyệt thủ công không thay thế cô lập kỹ thuật. Nếu một workflow chạy mã PR với secret production trước khi chờ approval, việc có bước approval ở cuối không bảo vệ được secret đã bị truy cập. Quyền cần được cấp sau gate và chỉ cho job triển khai tin cậy.

## 13. Protected environment và tách quyền theo giai đoạn

Một environment protection rule có thể yêu cầu approval, giới hạn branch được phép deploy và chỉ cung cấp secret khi job được phép vào environment. Cần cấu hình đúng phạm vi:

- Production chỉ chấp nhận branch hoặc tag đã bảo vệ.
- Người phê duyệt không tự phê duyệt nếu policy yêu cầu separation of duties.
- Job deploy chỉ nhận credential production sau khi approval hoàn tất.
- Job chạy test từ PR không được tham chiếu environment production.
- Environment secret không được truyền sang job con không cần quyền.
- Deployment concurrency được giới hạn để tránh hai release ghi đè nhau.
- Audit log ghi lại ai phê duyệt, artifact nào được deploy và kết quả.

Nếu nền tảng không hỗ trợ environment gate phù hợp, có thể dùng pipeline/repository triển khai riêng hoặc deployment controller có policy độc lập. Mục tiêu là tạo một ranh giới có thể kiểm chứng giữa job kiểm thử và job thay đổi môi trường.

## 14. Kiểm soát thay đổi trong file workflow và cấu hình pipeline

Workflow definition có thể cấp quyền, đọc secret, tải dependency và triển khai ứng dụng. Vì vậy, thay đổi workflow cần được review như thay đổi hạ tầng quan trọng.

Một số biện pháp:

- Yêu cầu review từ owner của pipeline hoặc platform team.
- Bảo vệ file workflow, script deploy và policy bằng CODEOWNERS hoặc quy tắc tương đương.
- Chạy lint và kiểm tra policy cho quyền token, trigger, runner và secret access.
- Chỉ dùng action/plugin đã được duyệt và pin version hoặc immutable commit khi phù hợp.
- Kiểm tra script được gọi gián tiếp từ Makefile, package scripts và Dockerfile.
- Theo dõi thay đổi role, environment, secret mapping và network access.
- Không cho phép workflow PR tự sửa policy bảo vệ chính nó rồi dùng quyền mới ngay trong cùng ngữ cảnh.

Một pull request có thể chứa thay đổi code ứng dụng và thay đổi workflow. Hai loại thay đổi cần được review theo rủi ro riêng; việc code review thông thường không tự động bao phủ tác động của một dòng cấu hình cấp quyền cloud.

## 15. Phân biệt kiểm thử preview với triển khai vào môi trường quan trọng

Preview environment hữu ích để xem ứng dụng chạy thế nào, nhưng cần thiết kế để mã chưa tin cậy không có đường đến production.

Preview nên có:

- Namespace, account hoặc project riêng.
- Dữ liệu tổng hợp hoặc đã được phê duyệt.
- Secret riêng, không tái sử dụng production.
- Service account có quyền tối thiểu.
- Network egress và ingress giới hạn.
- Không kết nối trực tiếp database hoặc message broker production.
- Quota, TTL và cleanup tự động.
- URL được bảo vệ nếu có dữ liệu hoặc chức năng nhạy cảm.
- Giám sát chi phí và tài nguyên.

Nếu PR đến từ fork, không cấp secret chỉ để làm preview hoạt động. Có thể chạy kiểm thử không cần secret trước, hoặc yêu cầu quy trình riêng có phê duyệt để tạo preview với dữ liệu và quyền thử nghiệm giới hạn.

Preview thành công không đồng nghĩa artifact đủ điều kiện production. Nó chỉ là một tín hiệu kiểm tra trong chuỗi phát hành.

## 16. Mẫu pipeline phân tách trust boundary

Ví dụ dưới đây là cấu trúc logic trung lập với nhà cung cấp. Tên job và điều kiện cần ánh xạ theo nền tảng CI/CD thực tế.

~~~yaml
stages:
  - validate_untrusted
  - build_candidate
  - review_and_merge
  - build_release
  - verify_provenance
  - approve_environment
  - deploy
  - post_deploy_verify

validate_untrusted:
  source: pull_request_revision
  runner: ephemeral_isolated
  token_permissions: read_only
  secrets: none
  network: restricted
  actions:
    - lint
    - unit_tests
    - static_analysis

build_candidate:
  source: pull_request_revision
  runner: ephemeral_isolated
  credentials: none
  output: candidate_artifact
  trust_level: untrusted

build_release:
  source: protected_commit
  runner: trusted_ephemeral
  credentials: short_lived
  output: immutable_artifact_with_provenance

verify_provenance:
  input: immutable_artifact_digest
  checks:
    - trusted_builder
    - approved_source_revision
    - signature_and_attestation
    - security_policy

deploy:
  depends_on:
    - verify_provenance
    - approve_environment
  source: immutable_artifact_digest
  credentials: environment_scoped
  target: protected_environment
~~~

Điểm quan trọng là artifact ứng viên từ pull request không tự động được đưa vào job deploy. Sau khi thay đổi được merge vào nguồn đã bảo vệ, pipeline release tạo hoặc xác minh artifact theo policy. Job deploy chỉ nhận digest đã xác minh và quyền môi trường sau khi gate hoàn tất.

## 17. Phê duyệt phải gắn với nội dung cụ thể

Một nút Approve chung chung có thể gây nhầm lẫn nếu không chỉ rõ nội dung được phê duyệt. Người duyệt cần thấy:

- Repository và commit.
- Artifact digest và provenance.
- Môi trường đích.
- Thay đổi cấu hình hoặc migration.
- Kết quả test và scan.
- Phạm vi traffic hoặc tenant bị ảnh hưởng.
- Kế hoạch rollback/forward-fix.
- Người hoặc workflow yêu cầu triển khai.

Nếu sau approval pipeline tải một artifact khác, dùng tag mutable hoặc checkout branch đã thay đổi, approval ban đầu có thể không còn đại diện cho nội dung thực sự được deploy. Hãy ràng buộc release record với digest bất biến và kiểm tra lại trước khi thay đổi môi trường.

## 18. Bảo vệ dữ liệu và dịch vụ phụ trợ

Ngay cả khi runner không có secret production, một workload được triển khai vào preview vẫn có thể cố truy cập tài nguyên nội bộ nếu network cho phép.

Cần thiết kế network policy:

- Chỉ cho phép kết nối đến dependency thử nghiệm cần thiết.
- Chặn đường đến production database, metadata endpoint và control plane nhạy cảm.
- Giới hạn outbound traffic đến domain hoặc dịch vụ cần thiết.
- Dùng DNS và endpoint riêng cho preview.
- Giới hạn quyền truy cập object storage và queue theo namespace.
- Tách tenant và credential giữa môi trường.
- Theo dõi kết nối bất thường từ workload preview.

Không dùng dữ liệu production chưa được xử lý trong preview. Nếu cần dữ liệu đại diện, tạo dữ liệu tổng hợp hoặc quy trình ẩn danh có kiểm tra. Dữ liệu đã ẩn danh vẫn cần được đánh giá khả năng tái nhận diện và tuân thủ policy.

## 19. Kiểm tra trước khi cấp quyền triển khai

Trước khi job deploy được phép chạy, pipeline nên xác minh các điều kiện:

1. Source revision thuộc branch hoặc tag được bảo vệ.
2. Required review và required checks đã đạt.
3. Workflow definition và script deploy đã được review theo policy.
4. Artifact digest khớp release record.
5. Provenance đến từ builder và workflow identity được tin cậy.
6. Artifact scan và policy check đạt.
7. Migration và schema tương thích với phiên bản đang chạy hoặc có kế hoạch được phê duyệt.
8. Environment approval còn hiệu lực cho đúng release.
9. Credential được cấp đúng environment và scope.
10. Deployment concurrency và maintenance policy cho phép thực hiện.

Các điều kiện nên được đánh giá lại ngay trước hành động thay đổi môi trường, đặc biệt khi pipeline có thể chờ approval trong thời gian dài. Không dựa vào trạng thái đã kiểm tra từ một job cũ nếu source, artifact hoặc policy đã thay đổi.

## 20. Xử lý sự cố khi nghi ngờ pipeline hoặc artifact bị xâm phạm

Nếu phát hiện workflow không tin cậy đã truy cập secret hoặc quyền môi trường, cần xử lý như một sự cố bảo mật:

- Dừng pipeline hoặc deployment đang chạy nếu có thể thực hiện an toàn.
- Thu hồi token, credential và session có khả năng bị lộ.
- Vô hiệu hóa role hoặc trust policy bị ảnh hưởng.
- Xác định workflow run, commit, runner và artifact liên quan.
- Kiểm tra audit log, cloud activity, registry, secret manager và network egress.
- Cô lập runner hoặc workload đáng ngờ.
- Xác minh artifact đã phát hành và cân nhắc rebuild từ nguồn sạch.
- Xoay vòng signing key nếu có căn cứ nghi ngờ.
- Kiểm tra thay đổi dữ liệu và tài nguyên đã được tạo.
- Ghi nhận timeline, phạm vi và biện pháp khắc phục.

Không chỉ xóa log hoặc runner rồi coi sự cố đã kết thúc. Cần giữ bằng chứng theo chính sách điều tra, xác định phạm vi quyền bị sử dụng và kiểm tra xem có persistence hoặc thay đổi ngoài pipeline hay không.

## 21. Checklist bảo vệ môi trường quan trọng

Về nguồn thay đổi:

- [ ] Phân loại nguồn PR, branch, tag và workflow trigger.
- [ ] Review riêng thay đổi workflow, script deploy và policy.
- [ ] Bảo vệ branch/tag và yêu cầu các check bắt buộc.
- [ ] Không coi comment, label hoặc tên branch là bằng chứng tin cậy.

Về thực thi:

- [ ] Mã chưa tin cậy chạy trên runner cô lập, ưu tiên ephemeral.
- [ ] Job validation không có secret production.
- [ ] Token có quyền tối thiểu và thời hạn phù hợp.
- [ ] Không chia sẻ runner, Docker socket hoặc workspace giữa trust level khác nhau.
- [ ] Input bên ngoài được xử lý như dữ liệu, không ghép trực tiếp vào shell.
- [ ] Cache và artifact được phân vùng theo trust level.

Về phát hành:

- [ ] Build release từ source revision được bảo vệ.
- [ ] Artifact có digest bất biến và provenance.
- [ ] Deploy xác minh chữ ký/attestation và policy.
- [ ] Environment approval gắn với đúng commit, artifact và target.
- [ ] Credential production chỉ được cấp sau gate.
- [ ] Deploy job dùng logic tin cậy, không thực thi script tùy ý từ PR.

Về môi trường:

- [ ] Preview được cô lập khỏi production network và dữ liệu.
- [ ] Secret, service account và endpoint được tách theo môi trường.
- [ ] Có quota, TTL, cleanup và audit.
- [ ] Có kiểm tra sau deploy và phương án phục hồi.
- [ ] Có quy trình thu hồi credential và điều tra khi pipeline bị xâm phạm.

## Kết luận

Bảo vệ môi trường quan trọng trong CI/CD bắt đầu từ việc phân biệt mã chưa tin cậy với nguồn đã được chấp nhận và giữ ranh giới quyền xuyên suốt pipeline. Pull request có thể được kiểm thử trong runner cô lập với quyền đọc tối thiểu, nhưng không nên nhận secret hoặc credential production. Artifact cần có digest và provenance, job deploy cần chạy logic tin cậy, và quyền môi trường chỉ được cấp sau khi các kiểm tra cùng approval phù hợp đã đạt.

Khi kết hợp branch protection, review workflow, token tối thiểu, OIDC có điều kiện, runner ephemeral, cache/artifact tách biệt, environment gate và audit, nhóm có thể tiếp nhận đóng góp thường xuyên mà vẫn kiểm soát được đường đi đến staging và production.
