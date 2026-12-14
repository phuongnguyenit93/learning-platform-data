# Lưu bí mật trong hệ thống được phân quyền và có nhật ký truy cập

Trong `DEVSECOPS_PIPELINE_SECURITY`, secret như token truy cập, khóa ký, mật khẩu database và credential registry có thể trao cho pipeline quyền đọc dữ liệu hoặc thay đổi hệ thống quan trọng. Nếu lưu secret trong mã nguồn, file cấu hình, image runner, cache hoặc log, bất kỳ ai hay job nào đọc được những nơi đó đều có thể lấy credential. Secret cần được lưu trong hệ thống quản lý bí mật có kiểm soát truy cập, mã hóa và ghi nhật ký; pipeline chỉ lấy đúng secret cần thiết khi job được phép thực hiện hành động tương ứng.

Một secret store tập trung không tự động làm cho pipeline an toàn. Hiệu quả bảo vệ phụ thuộc vào danh tính được phép đọc, phạm vi secret, thời điểm cấp, cách truyền secret vào tiến trình và khả năng kiểm toán. Thiết kế tốt giới hạn cả **ai có thể yêu cầu secret**, **job nào được nhận**, **secret nào được truy cập**, **thời gian credential còn hiệu lực** và **bằng chứng nào được lưu lại**.

## 1. Secret là gì và cần bảo vệ những gì?

Secret là dữ liệu nhạy cảm mà người hoặc workload có thể dùng để xác thực, ký, giải mã hoặc truy cập tài nguyên. Trong CI/CD, secret thường xuất hiện ở nhiều giai đoạn: checkout private dependency, truy cập package registry, ký artifact, publish release, triển khai cloud hoặc kết nối tới hệ thống kiểm thử.

| Nhóm secret | Ví dụ | Tác động nếu bị lộ |
|---|---|---|
| Source control | Token truy cập repository, deploy key, bot credential | Đọc mã riêng tư, ghi nhánh hoặc thay đổi workflow nếu quyền quá rộng. |
| Dependency và package | Token registry, credential repository package | Tải dependency riêng tư hoặc đẩy package giả mạo. |
| Build và ký | Khóa ký artifact, chứng thư, passphrase | Tạo chữ ký giả hoặc làm mất khả năng tin cậy của release. |
| Cloud và hạ tầng | Access key, service account key, API token | Truy cập tài nguyên cloud, thay đổi cấu hình hoặc tạo tài nguyên ngoài dự kiến. |
| Triển khai và vận hành | Kubernetes token, SSH key, mật khẩu dịch vụ | Thay đổi workload, truy cập máy chủ hoặc môi trường production. |
| Dữ liệu và dịch vụ | Database password, API key, webhook signing secret | Đọc/sửa dữ liệu hoặc giả mạo yêu cầu tới dịch vụ. |

Không phải mọi cấu hình đều là secret. Tên môi trường, URL công khai hoặc cờ tính năng thường có thể được quản lý như cấu hình thông thường. Tuy nhiên, cần đánh giá theo khả năng lạm dụng: một URL nội bộ có thể tiết lộ cấu trúc mạng; một ID tài khoản không phải credential nhưng vẫn có thể là dữ liệu nhạy cảm. Chính sách phân loại cần chỉ rõ dữ liệu nào phải lưu trong secret manager và dữ liệu nào chỉ cần kiểm soát cấu hình.

## 2. Vì sao cần secret store có phân quyền và audit

Secret store cung cấp một nơi lưu trữ và phân phối bí mật với cơ chế xác thực, phân quyền, mã hóa, phiên bản và nhật ký truy cập. So với việc đặt credential trực tiếp trong repository hoặc file pipeline, mô hình này giúp tách nội dung secret khỏi mã và cho phép thay đổi quyền truy cập mà không phải sửa code.

Các lợi ích chỉ đạt được khi cấu hình đúng:

- **Giới hạn người đọc:** chỉ danh tính cụ thể của job hoặc nhóm vận hành được phép truy cập từng secret.
- **Tách môi trường:** credential staging không thể được dùng thay cho production; secret theo ứng dụng không bị chia sẻ rộng.
- **Giảm thời gian phơi lộ:** job lấy secret ngay trước khi sử dụng và kết thúc quyền truy cập sau khi hoàn thành.
- **Theo dõi sử dụng:** audit ghi nhận danh tính, secret identifier, hành động và thời điểm để điều tra truy cập bất thường.
- **Xoay vòng và thu hồi:** secret có thể được thay đổi, vô hiệu hóa hoặc chuyển phiên bản mà không cần tìm mọi bản sao trong repository.
- **Quản lý tập trung:** chủ sở hữu, phân loại, thời hạn và quy trình ứng phó có thể được áp dụng nhất quán.

Secret store vẫn có thể bị lạm dụng nếu role đọc quá rộng, token quản trị bị lộ, audit bị tắt hoặc pipeline ghi secret vào log. Cần bảo vệ cả hệ thống lưu trữ, danh tính gọi API, đường truyền và tiến trình nhận secret.

## 3. Kiến trúc lưu trữ và truy cập

Một mô hình thường gặp gồm pipeline identity provider, secret manager và job chạy trên runner. Job xác thực bằng workload identity hoặc credential ngắn hạn, secret manager đánh giá policy rồi trả secret hoặc credential động cho job được phép.

```mermaid
flowchart TD
    Job[CI job với workload identity] --> Auth[Identity provider / federation]
    Auth -->|Token đã xác minh| Vault[Secret manager]
    Policy[Access policy theo job, repo, env] --> Vault
    Vault -->|Secret đúng phạm vi| Job
    Job --> Use[Sử dụng trong bước cần thiết]
    Job -.-> Audit[Audit log không chứa giá trị secret]
    Vault -.-> Audit
    Admin[Secret owner / security admin] -->|Tạo, xoay vòng, thu hồi| Vault
    Audit --> Monitor[Giám sát và cảnh báo]
```

Luồng này cần được bảo vệ tại từng điểm:

1. Nền tảng CI phát hành danh tính cho đúng job và ngữ cảnh; job không thể tự khai báo một repository hoặc environment khác để lấy quyền.
2. Secret manager xác minh danh tính, audience và policy trước khi trả secret.
3. Secret chỉ được đọc từ namespace/path phù hợp với ứng dụng, repository và môi trường.
4. Đường truyền dùng TLS; secret được bảo vệ trong bộ nhớ và chỉ xuất hiện ở tiến trình cần dùng.
5. Audit ghi sự kiện truy cập nhưng không ghi nội dung secret, token hoặc request body chứa bí mật.
6. Quyền của job hết hiệu lực khi token/lease hết hạn hoặc bị thu hồi.

Hệ thống có thể là secret manager chuyên dụng, dịch vụ quản lý khóa/secret của cloud hoặc secret store tích hợp của nền tảng CI. Với secret store tích hợp trong CI, cần kiểm tra chính xác quyền đọc theo repository/environment, hành vi của fork pull request, quyền quản trị và audit log mà nền tảng cung cấp. Không giả định mọi sản phẩm có cùng mức kiểm soát.

## 4. Thiết kế phân quyền cho secret

### Phân quyền theo danh tính workload

Ưu tiên danh tính workload riêng cho từng job hoặc nhóm job có cùng mục đích. Tránh một token chung được dùng bởi toàn bộ workflow hoặc mọi repository. Quyền đọc secret nên được cấp ở phía secret manager và gắn với các thuộc tính đã xác minh như issuer, subject, repository, workflow, ref và environment.

### Phạm vi nhỏ nhất

Chỉ cấp quyền đọc đúng secret hoặc nhóm secret cần thiết. Một job publish package không cần đọc mật khẩu database production; một job test pull request không cần đọc khóa ký release. Tránh quyền `list all`, `read all` hoặc quyền quản trị nếu job chỉ cần một giá trị.

| Chiều phân quyền | Cách giới hạn |
|---|---|
| Danh tính | Gắn quyền với service account/workload identity cụ thể; tránh dùng tài khoản cá nhân làm danh tính chạy job. |
| Repository và workflow | Chỉ chấp nhận repository, workflow hoặc reusable workflow được phê duyệt. |
| Môi trường | Tách secret dev, staging và production; production có policy và approval riêng. |
| Secret/path | Chỉ đọc tên/path cần thiết; tránh quyền đọc toàn bộ namespace. |
| Hành động | Phân biệt read, create, update, rotate, delete và administer. Job thường chỉ cần read. |
| Thời gian | Dùng token/lease ngắn hạn; thu hồi quyền hoặc session khi không còn cần. |
| Mạng và thiết bị | Nếu phù hợp, giới hạn endpoint, private network hoặc điều kiện truy cập của secret manager. |

### Tách quyền đọc khỏi quyền quản trị

Người hoặc hệ thống có quyền tạo và xoay vòng secret không nhất thiết cần quyền đọc giá trị secret. Nơi hỗ trợ, dùng quyền quản lý metadata/version riêng với quyền lấy secret value. Điều này giảm số chủ thể có thể xem nội dung bí mật. Quyền quản trị policy, audit và cấu hình secret manager cũng nên được tách khỏi quyền của pipeline.

### Tách secret theo môi trường và ứng dụng

Không dùng một credential cho nhiều ứng dụng hoặc nhiều môi trường nếu có thể tạo credential riêng. Nếu một secret bị lộ, phạm vi ảnh hưởng sẽ giới hạn ở tài nguyên tương ứng. Đặt tên/path theo cấu trúc dễ quản lý, nhưng không dựa vào tên để bảo mật; ACL/policy thực tế mới quyết định ai được đọc.

## 5. Cấp secret đúng thời điểm và đúng bước

Không tải toàn bộ secret vào đầu workflow rồi để mọi step có thể truy cập. Hãy lấy secret ngay trước bước cần sử dụng và giới hạn scope theo khả năng của nền tảng. Job xử lý mã không tin cậy không được nhận secret phát hành. Nếu một job có nhiều bước, cân nhắc tách bước có quyền thành job riêng để giảm số tiến trình và thành phần nhìn thấy secret.

Các nguyên tắc thực hành:

- Không khai báo secret ở cấp workflow nếu chỉ một job/step cần.
- Không truyền secret qua output giữa các job, artifact, cache hoặc file dùng chung.
- Không để secret tồn tại trong workspace sau khi công việc kết thúc.
- Ưu tiên truyền qua cơ chế credential provider, file descriptor, stdin hoặc file tạm với quyền truy cập hạn chế nếu ứng dụng hỗ trợ.
- Tránh đưa secret vào command-line argument vì danh sách process hoặc log chẩn đoán có thể làm lộ giá trị.
- Hạn chế biến môi trường chứa secret ở mức tối thiểu; process con có thể kế thừa môi trường và đọc được biến đó.
- Không dùng secret để tạo script hoặc ghép vào lệnh shell; dữ liệu bí mật cũng phải được truyền qua kênh dữ liệu an toàn.
- Xóa file tạm và thu hồi credential/lease khi hoàn tất; với runner dùng một lần, hủy môi trường sau job.

Secret masking của CI chỉ là biện pháp giảm rò rỉ log. Masking có thể không nhận ra giá trị đã biến đổi, mã hóa, cắt nhỏ hoặc ghi theo định dạng khác. Không chủ động in secret để kiểm tra masking và không xem masking là lý do để cho phép log dữ liệu nhạy cảm.

## 6. Lưu trữ và mã hóa

Secret manager cần bảo vệ dữ liệu cả khi lưu và khi truyền. Dịch vụ thường mã hóa dữ liệu khi lưu bằng khóa quản lý (KMS/HSM hoặc cơ chế tương đương) và sử dụng TLS khi truyền. Với hệ thống tự vận hành, cần có quy trình bảo vệ khóa mã hóa, sao lưu, phục hồi và kiểm tra quyền truy cập tới backend lưu trữ.

Các điểm cần xác minh:

- Secret được mã hóa khi lưu; khóa mã hóa có quyền truy cập và vòng đời riêng.
- API truy cập secret dùng TLS và xác minh chứng thư máy chủ.
- Backup, snapshot, replication và export cũng được mã hóa và giới hạn quyền.
- Secret không xuất hiện trong log, trace, crash dump, metrics label hoặc thông báo lỗi.
- Quyền truy cập backend database/object storage không rộng hơn quyền của secret manager.
- Có cơ chế phát hiện sửa đổi policy, thay đổi khóa và truy cập quản trị bất thường.

Mã hóa khi lưu không bảo vệ secret khỏi một job đã được phép đọc nhưng bị xâm nhập. Khi secret được giải mã và chuyển vào tiến trình, quyền của runner, cách truyền dữ liệu và vòng đời tiến trình trở thành các kiểm soát quan trọng.

## 7. Ưu tiên credential động và ngắn hạn

Khi dịch vụ hỗ trợ, nên tạo credential động hoặc token ngắn hạn thay vì lưu một mật khẩu cố định trong nhiều tháng. Ví dụ, secret manager có thể cấp database credential có thời hạn hoặc CI có thể dùng OIDC để đổi token lấy role tạm thời. Credential động giảm nhu cầu lưu trữ lâu dài và hỗ trợ thu hồi tự động.

| Phương án | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Workload identity/OIDC federation | Cloud API, registry hoặc dịch vụ hỗ trợ federation | Issuer, audience, subject, workflow/ref/environment và quyền role. |
| Dynamic secret/lease | Database hoặc dịch vụ có thể tạo credential theo yêu cầu | TTL, quyền của lease, thu hồi và xử lý khi job kết thúc bất thường. |
| Token ngắn hạn | API hoặc registry hỗ trợ token có thời hạn | Scope, audience, thời gian hết hạn và khả năng thu hồi. |
| Secret tĩnh được quản lý | Hệ thống cũ chưa hỗ trợ credential động | Chủ sở hữu, lưu trữ, lịch xoay vòng, giới hạn quyền và giám sát truy cập. |

Không phải hệ thống nào cũng hỗ trợ credential động. Với secret tĩnh, cần ghi nhận chủ sở hữu, mục đích, tài nguyên, ngày tạo, phiên bản, lịch xoay vòng và quy trình thu hồi. Secret tĩnh có quyền cao hoặc ảnh hưởng production cần được ưu tiên thay thế bằng cơ chế ngắn hạn.

## 8. Audit log: ghi nhận truy cập mà không làm lộ secret

Audit log giúp trả lời ai hoặc workload nào đã truy cập secret, vào thời điểm nào, với hành động gì và kết quả ra sao. Log phải đủ để điều tra nhưng tuyệt đối không ghi giá trị secret hoặc token bearer.

Các trường hữu ích gồm:

| Trường audit | Ý nghĩa |
|---|---|
| Timestamp | Thời điểm yêu cầu, theo chuẩn thời gian thống nhất. |
| Principal/workload identity | Danh tính đã xác thực, subject hoặc service account. |
| Repository/workflow/run/job | Ngữ cảnh CI đã yêu cầu secret nếu có thể liên kết an toàn. |
| Secret identifier/path | Định danh secret được truy cập; không ghi giá trị. |
| Version/lease ID | Phiên bản hoặc lease được đọc/cấp, không chứa nội dung bí mật. |
| Action | Read, create, update, rotate, revoke, delete hoặc policy change. |
| Decision/result | Allowed, denied, error hoặc expired; kèm mã lỗi không nhạy cảm. |
| Source context | IP/network, runner identity hoặc environment khi phù hợp và được phép thu thập. |
| Correlation ID | Liên kết sự kiện với workflow run và các hệ thống liên quan. |

Audit log nên được gửi tới hệ thống tập trung, quyền ghi hạn chế và có khả năng chống sửa/xóa bởi job sử dụng secret. Quản trị viên secret store không nên dễ dàng xóa dấu vết truy cập của chính mình. Cần đồng bộ thời gian và giữ log theo thời hạn đáp ứng yêu cầu điều tra.

Không ghi request body, header `Authorization`, JWT, secret value hoặc output của lệnh có thể chứa credential. Nếu cần debug, log identifier, trạng thái và correlation ID. Khi một secret được đưa vào biến môi trường, ứng dụng hoặc thư viện logging có thể vô tình ghi toàn bộ môi trường; cần kiểm tra và tắt việc dump environment trong log lỗi.

## 9. Giám sát và cảnh báo truy cập bất thường

Audit chỉ hữu ích khi được xem xét và liên kết với hành vi pipeline. Một số tín hiệu cần giám sát:

- Job verify hoặc pull request từ fork cố truy cập secret production.
- Một danh tính đọc nhiều secret không liên quan hoặc đọc namespace ngoài ứng dụng.
- Secret được truy cập từ runner, repository, workflow, ref hoặc environment chưa được phép.
- Lượt đọc tăng đột biến, truy cập ngoài thời gian triển khai hoặc lặp lại sau khi job đã kết thúc.
- Nhiều lần truy cập bị từ chối, thay đổi policy hoặc tạo credential mới ngoài quy trình.
- Secret được đọc bởi danh tính cá nhân thay vì workload identity dự kiến.
- Secret version thay đổi hoặc bị thu hồi mà không có ticket/approval tương ứng.
- Một credential tĩnh tiếp tục được sử dụng sau thời hạn xoay vòng đã quy định.

Cảnh báo cần cung cấp principal, secret identifier, run ID, thời gian và kết quả để điều tra. Tránh đính kèm giá trị secret hoặc token vào alert. Định nghĩa baseline theo loại job và môi trường để giảm cảnh báo không cần thiết.

## 10. Xoay vòng, thu hồi và xử lý rò rỉ

Xoay vòng secret là thay credential cũ bằng credential mới, cập nhật consumer và vô hiệu hóa credential cũ. Quy trình cần được thiết kế trước để tránh downtime và tránh để hai phiên bản cùng có quyền lâu hơn cần thiết.

Một quy trình xoay vòng thường gồm:

1. Xác định secret, chủ sở hữu, consumer, quyền, tài nguyên và thời hạn hiện tại.
2. Tạo phiên bản mới trong secret manager hoặc yêu cầu provider cấp credential mới.
3. Cập nhật job/ứng dụng để lấy phiên bản mới; kiểm tra trong môi trường thử nghiệm.
4. Chuyển consumer sang phiên bản mới và xác minh hoạt động bằng log/audit.
5. Thu hồi hoặc vô hiệu hóa credential cũ sau khi xác nhận không còn consumer hợp lệ.
6. Cập nhật metadata, thời điểm xoay vòng và bằng chứng kiểm tra.

Nếu nghi secret đã bị lộ, không chờ tới lịch xoay vòng. Cần thu hồi hoặc vô hiệu hóa ngay theo mức độ ảnh hưởng, dừng job liên quan, xác định nơi secret có thể xuất hiện, kiểm tra audit và đánh giá hành động được thực hiện bằng credential đó. Xóa secret khỏi commit mới không xóa được bản sao trong Git history, log, artifact hoặc cache; phải xử lý từng nơi và coi credential đã lộ là không còn đáng tin.

## 11. Ví dụ truy cập secret an toàn trong pipeline

Ví dụ dưới đây mô tả luồng khái niệm. Tên trường và lệnh cần điều chỉnh theo secret manager, nền tảng CI và ứng dụng thực tế.

```yaml
jobs:
  verify:
    permissions:
      repository: read
    secrets: none
    steps:
      - run: build-and-test

  publish:
    needs: [verify]
    environment: release
    identity: federated-publish-workload
    steps:
      - name: Fetch publish credential
        run: secret-client read --path apps/service/release/registry-token
      - name: Publish verified artifact
        run: publish-client --artifact-digest "$VERIFIED_DIGEST"
```

Đây chỉ là sơ đồ minh họa; không nên dùng lệnh `secret-client read` theo cách tự động in giá trị ra console. Trong triển khai thật, client cần lấy secret vào kênh an toàn mà bước publish sử dụng, không ghi stdout/log, và secret manager phải xác minh workload identity trước khi trả dữ liệu. Job verify không có quyền đọc path release; job publish chỉ được đọc đúng secret cần thiết sau khi environment và gate được chấp nhận.

Một luồng tốt hơn nữa có thể không cần secret tĩnh: job publish dùng OIDC federation để nhận credential ngắn hạn từ registry hoặc cloud. Khi đó secret store vẫn quản lý các bí mật khác nhưng pipeline không phải lưu khóa truy cập lâu dài.

## 12. Những lỗi triển khai thường gặp

### Đặt secret trong repository hoặc file cấu hình

Secret trong YAML, `.env`, Dockerfile, script hoặc file cấu hình có thể bị lưu vào Git history, image, artifact hoặc log. Di chuyển secret sang secret manager, thu hồi credential cũ và quét lịch sử cùng các bản build có liên quan. Thêm secret scanning và policy ngăn commit mới.

### Dùng một secret chung cho nhiều job và môi trường

Credential dùng chung khiến mọi job có quyền đọc đều có thể truy cập tài nguyên của nhau. Tách secret theo ứng dụng, môi trường và nhiệm vụ; tạo credential riêng với quyền nhỏ nhất.

### Cấp secret ở cấp workflow

Khi secret được khai báo rộng, nhiều step có thể truy cập hơn nhu cầu. Chuyển sang job/step cần thiết, tách job đặc quyền và không cấp secret cho pull request/fork không tin cậy.

### Chỉ dựa vào masking

Masking không bảo vệ secret khỏi process khác trên runner và có thể không nhận ra dạng đã biến đổi. Không in secret, không dump environment, giới hạn tiến trình nhận và dùng runner cách ly.

### Audit log chứa secret value

Log request/response hoặc lệnh debug có thể ghi header và body chứa credential. Thiết kế log chỉ lưu metadata, loại bỏ trường nhạy cảm và kiểm tra log pipeline, secret manager, proxy cùng ứng dụng.

### Quyền secret store quá rộng

Một role có quyền đọc toàn bộ namespace làm tăng tác động khi token job bị lộ. Chia path/role theo ứng dụng và môi trường, kiểm tra quyền hiệu lực, thử trường hợp truy cập bị từ chối và rà soát định kỳ.

### Xoay vòng nhưng không thu hồi phiên bản cũ

Credential cũ tiếp tục có hiệu lực và có thể bị dùng song song. Lập danh sách consumer, theo dõi phiên bản được sử dụng và thu hồi credential cũ sau khi chuyển đổi thành công.

## 13. Quy trình rà soát secret store

Khi đánh giá một hệ thống quản lý bí mật, thực hiện theo trình tự:

1. **Kiểm kê:** lập danh mục secret, loại, chủ sở hữu, ứng dụng, môi trường, provider, phiên bản và thời hạn.
2. **Phân loại:** xác định mức độ nhạy cảm, quyền mà secret đại diện và hậu quả nếu bị lộ.
3. **Kiểm tra policy:** xác minh principal, path, action, environment, network và thời hạn; loại bỏ quyền wildcard không cần thiết.
4. **Kiểm tra mã hóa:** xác minh TLS, mã hóa khi lưu, quản lý khóa và bảo vệ backup.
5. **Kiểm tra tích hợp CI:** xác minh job nào có thể yêu cầu secret, token được cấp thế nào và secret đi vào tiến trình qua kênh nào.
6. **Kiểm tra audit:** xác nhận log có danh tính, secret identifier, action, thời điểm, kết quả và correlation ID nhưng không có giá trị bí mật.
7. **Thử truy cập âm tính:** job sai repository, sai environment, sai workflow hoặc sai role phải bị từ chối.
8. **Kiểm tra vòng đời:** xác minh xoay vòng, thu hồi, lease expiration, break-glass và xử lý sự cố.
9. **Rà soát định kỳ:** loại secret không còn dùng, tài khoản không còn chủ sở hữu, role dư quyền và policy cũ.

## 14. Checklist triển khai

- [ ] Secret được lưu trong secret manager hoặc secret store của CI có phân quyền và audit phù hợp.
- [ ] Không lưu secret trong source code, file cấu hình version control, image, cache hoặc artifact.
- [ ] Quyền đọc được giới hạn theo workload identity, repository, workflow, môi trường, path và hành động.
- [ ] Quyền đọc secret tách khỏi quyền tạo, sửa, xoay vòng, xóa và quản trị policy.
- [ ] Job chỉ lấy secret ngay trước bước cần sử dụng; job không tin cậy không nhận secret đặc quyền.
- [ ] Credential ngắn hạn/dynamic được ưu tiên; secret tĩnh có chủ sở hữu, thời hạn và lịch xoay vòng.
- [ ] Secret được mã hóa khi lưu, truyền qua TLS và backup được bảo vệ.
- [ ] Secret không xuất hiện trong command-line argument, log, trace, output, cache hoặc artifact.
- [ ] Masking chỉ là lớp phụ; process và runner nhận secret được giới hạn/cách ly.
- [ ] Audit ghi principal, secret identifier/version, action, thời gian, kết quả và run ID mà không ghi secret value.
- [ ] Audit log tập trung, có quyền ghi hạn chế và được giám sát truy cập bất thường.
- [ ] Có quy trình xoay vòng, thu hồi, ứng phó lộ secret và kiểm tra consumer còn dùng credential cũ.
- [ ] Đã thử truy cập sai repository/workflow/environment và xác nhận secret store từ chối.

Lưu secret trong hệ thống được phân quyền và có nhật ký truy cập giúp kiểm soát ai có thể sử dụng credential và hỗ trợ điều tra khi có bất thường. Kết hợp quyền tối thiểu, cấp secret đúng thời điểm, credential ngắn hạn, audit không chứa giá trị bí mật và quy trình xoay vòng sẽ giảm nguy cơ một job CI/CD làm lộ quyền truy cập cho toàn bộ pipeline.
