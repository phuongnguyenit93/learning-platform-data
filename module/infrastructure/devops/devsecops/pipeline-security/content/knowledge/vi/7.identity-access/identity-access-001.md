# Phân biệt danh tính người dùng, danh tính job và tài khoản dịch vụ

Pipeline CI/CD thực hiện công việc dưới nhiều loại danh tính. Kỹ sư có thể phê duyệt pull request hoặc khởi chạy triển khai; một job có thể lấy source, tạo artifact hoặc yêu cầu token; tài khoản dịch vụ có thể ghi package vào registry hoặc truy cập cloud. Nếu các danh tính này bị dùng lẫn lộn, một job kiểm thử có thể nhận quyền của người dùng, một token dùng chung có thể tồn tại lâu hơn nhu cầu, hoặc một tài khoản dịch vụ có thể được cấp quyền vượt quá phạm vi của một pipeline.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần phân biệt rõ danh tính con người, danh tính workload/job và tài khoản dịch vụ; xác thực danh tính trước khi cấp quyền; giới hạn quyền theo tác vụ; quản lý vòng đời credential; và ghi nhận được ai hoặc thành phần nào đã thực hiện hành động. Mục tiêu là mỗi thao tác trong pipeline có danh tính xác định, quyền tối thiểu và bằng chứng kiểm toán.

## 1. Ba loại danh tính trong pipeline

| Loại danh tính | Ai hoặc thành phần nào sử dụng? | Ví dụ | Mục đích chính |
|---|---|---|---|
| Danh tính người dùng (human identity) | Kỹ sư, reviewer, release manager, quản trị viên | Tài khoản doanh nghiệp, tài khoản Git provider có MFA | Đăng nhập, review, phê duyệt, quản trị và khởi chạy tác vụ |
| Danh tính job/workload (workload identity) | Một workflow, job, runner hoặc workload cụ thể | OIDC token của CI job, cloud workload identity | Chứng minh job nào đang yêu cầu quyền để thực hiện một tác vụ tự động |
| Tài khoản dịch vụ (service account/service principal) | Ứng dụng hoặc thành phần tự động cần truy cập hệ thống khác | Service account của Kubernetes, service principal của cloud, bot publish | Đại diện cho một ứng dụng hoặc chức năng tự động khi truy cập API, registry hoặc tài nguyên |

Ba loại danh tính có thể liên kết với nhau nhưng không nên thay thế tùy tiện. Người dùng có thể phê duyệt release; job release sau đó dùng workload identity để yêu cầu quyền publish; dịch vụ đích có thể ánh xạ workload identity đó thành một service principal hoặc quyền trên tài nguyên. Nhật ký cần giữ được cả người phê duyệt lẫn danh tính workload thực hiện thao tác.

### 1.1. Danh tính người dùng

Danh tính người dùng đại diện cho một cá nhân. Hệ thống quản lý danh tính doanh nghiệp hoặc nhà cung cấp Git xác thực người dùng, thường bằng mật khẩu, khóa bảo mật, passkey hoặc MFA. Quyền người dùng nên phản ánh trách nhiệm công việc và được cấp qua nhóm hoặc role có chủ sở hữu.

Các kiểm soát quan trọng:

- Bật MFA, ưu tiên phương thức chống phishing cho tài khoản có quyền quản trị hoặc phát hành.
- Dùng SSO và quy trình quản lý vòng đời tài khoản tập trung khi có thể.
- Không chia sẻ tài khoản giữa nhiều người; mỗi hành động phải gắn với một người cụ thể.
- Tách quyền quản trị, review, phê duyệt release và vận hành production.
- Rà soát thành viên nhóm, quyền bypass và tài khoản không còn nhu cầu truy cập.
- Dùng phê duyệt độc lập cho thao tác rủi ro cao; người tạo thay đổi không nên tự phê duyệt ngoại lệ của chính mình nếu policy yêu cầu separation of duties.

MFA xác minh người dùng khi đăng nhập, nhưng không tự động giới hạn quyền của token hoặc job được người dùng khởi chạy. Workflow vẫn cần policy riêng để xác định branch, environment, artifact và quyền được phép sử dụng.

### 1.2. Danh tính job/workload

Danh tính job đại diện cho một lần thực thi cụ thể hoặc một workload tự động. Nó có thể được tạo động khi job bắt đầu và bị giới hạn bởi các thuộc tính như tổ chức, repository, workflow, branch, environment, runner hoặc audience của token.

Một workload identity tốt có các đặc điểm:

- Được ràng buộc với workload cụ thể, không phải một bí mật dùng chung cho mọi pipeline.
- Có thời hạn ngắn và chỉ dùng cho khoảng thời gian cần thiết.
- Chỉ được cấp quyền cho tài nguyên và hành động cần thiết.
- Có thể xác minh issuer, audience, subject và các claim liên quan.
- Có thể thu hồi hoặc chặn bằng cách thay đổi trust policy khi phát hiện lạm dụng.

Danh tính job cần được xem là một principal riêng trong hệ thống phân quyền. Không giả định job đáng tin chỉ vì nó chạy trên runner do tổ chức quản lý; phải kiểm tra nguồn mã mà job thực thi và điều kiện đã tạo ra danh tính đó.

### 1.3. Tài khoản dịch vụ

Tài khoản dịch vụ là danh tính không đại diện cho một người cụ thể, thường được cấp cho một ứng dụng hoặc chức năng tự động. Ví dụ gồm service account ghi package vào registry, bot tạo release hoặc service principal truy cập storage.

Tài khoản dịch vụ thường tồn tại lâu hơn một job. Nếu dùng khóa hoặc mật khẩu tĩnh, credential có thể bị sao chép và tiếp tục được sử dụng sau khi job kết thúc. Vì vậy:

- Tạo tài khoản riêng theo ứng dụng, môi trường hoặc chức năng; tránh một tài khoản toàn quyền dùng chung.
- Ưu tiên liên kết tài khoản dịch vụ với workload identity hoặc cơ chế federation thay cho khóa dài hạn.
- Nếu bắt buộc dùng secret tĩnh, lưu trong secret manager, giới hạn người/job có thể lấy, đặt thời hạn, xoay vòng và có quy trình thu hồi.
- Đặt owner, mục đích, phạm vi quyền và ngày rà soát cho từng tài khoản.
- Không dùng tài khoản dịch vụ như tài khoản người dùng tương tác hoặc để đăng nhập thủ công ngoài quy trình được phép.

Một service account có thể là đích ánh xạ của workload identity. Trong trường hợp đó, workload identity chứng minh job đang chạy; trust policy quyết định job nào được phép nhận quyền tương ứng với service account.

## 2. Phân biệt xác thực và phân quyền

**Xác thực (authentication)** trả lời “đối tượng nào đang yêu cầu truy cập?”. Nó xác minh người dùng, job hoặc tài khoản dịch vụ thông qua thông tin xác thực và bằng chứng danh tính.

**Phân quyền (authorization)** trả lời “đối tượng đó được phép làm gì?”. Sau khi xác thực, hệ thống kiểm tra role, policy, resource, action và điều kiện ngữ cảnh trước khi cho phép thao tác.

Ví dụ: một job có thể xác thực thành công bằng OIDC token, nhưng vẫn không được phép ghi vào production registry nếu policy chỉ cấp quyền đọc. Ngược lại, một service principal có role ghi storage nhưng token không hợp lệ hoặc đã hết hạn thì yêu cầu vẫn phải bị từ chối.

Nên đánh giá cả hai lớp:

1. Danh tính có được xác minh bởi issuer hoặc hệ thống đáng tin không?
2. Token được cấp cho đúng audience và workload không?
3. Repository, branch, workflow và environment có nằm trong phạm vi được phép không?
4. Role có chỉ chứa hành động và tài nguyên cần thiết không?
5. Token còn hiệu lực, chưa bị thu hồi và được sử dụng trong đúng ngữ cảnh không?

## 3. Tách quyền theo chức năng pipeline

Một pipeline thường có nhiều thao tác với mức rủi ro khác nhau. Không nên dùng cùng một token hoặc service account cho tất cả.

| Chức năng | Quyền thường cần | Quyền nên tránh |
|---|---|---|
| Kiểm thử pull request | Đọc source và dependency cần thiết | Ghi repository, publish package, ký artifact, deploy |
| Build candidate | Đọc source, dependency; ghi artifact tạm vào vùng riêng | Ghi release chính thức hoặc truy cập production |
| Publish package | Ghi đúng package/namespace và đọc metadata cần thiết | Quản trị toàn registry hoặc sửa repository |
| Ký artifact | Gọi dịch vụ ký hoặc tạo attestation theo policy | Truy cập khóa ký thô hoặc dùng danh tính ký cho job kiểm thử |
| Deploy staging | Thay đổi tài nguyên staging được chỉ định | Quyền quản trị toàn bộ cloud hoặc production |
| Deploy production | Thực hiện thao tác deploy đã được phê duyệt trên tài nguyên đích | Quyền sửa trust policy, quản trị identity hoặc thay đổi audit log |

Tách role theo công việc giúp giới hạn phạm vi ảnh hưởng. Nếu job test bị xâm nhập, token chỉ đọc source không nên cho phép publish package. Nếu job publish bị xâm nhập, danh tính đó không nên có quyền sửa cấu hình cloud hoặc deploy trực tiếp lên mọi môi trường.

## 4. Cấp quyền tối thiểu cho GitHub Actions

Trong GitHub Actions, GITHUB_TOKEN được tạo cho một lần workflow run và quyền có thể cấu hình ở cấp workflow hoặc job. Nên đặt quyền mặc định ở mức tối thiểu rồi cấp bổ sung tại đúng job cần thiết.

Ví dụ job kiểm thử chỉ cần đọc repository:

~~~yaml
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh
~~~

Job test không cần quyền ghi repository hoặc quyền triển khai. Nếu job checkout mã từ pull request, vẫn phải coi script và dependency là mã chưa thẩm định; quyền đọc không làm runner trở nên an toàn tuyệt đối.

Với job cần yêu cầu workload identity qua OIDC, cấp id-token: write chỉ ở job đó. Quyền này cho phép job yêu cầu token OIDC; nó không tự cấp quyền cloud. Cloud provider hoặc dịch vụ đích phải xác minh token và áp dụng trust policy trước khi cấp quyền tài nguyên.

~~~yaml
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived workload identity
        run: ./ci/request-cloud-identity.sh
      - name: Deploy approved artifact
        run: ./ci/deploy-by-digest.sh
~~~

Đây là cấu trúc minh họa. Script và cấu hình federation cần được triển khai theo tài liệu của cloud provider. Job production phải có điều kiện kích hoạt, environment protection và kiểm tra artifact digest/provenance. Không dùng id-token: write ở cấp workflow nếu chỉ một job deploy cần quyền này.

## 5. Dùng OIDC federation thay credential dài hạn

OIDC federation cho phép CI/CD phát hành token định danh ngắn hạn cho workload. Cloud provider hoặc dịch vụ đích xác minh token từ issuer được tin cậy, kiểm tra claim và ánh xạ workload hợp lệ sang role hoặc service account.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant J as CI job
    participant I as OIDC issuer
    participant C as Cloud identity provider
    participant R as Cloud resource
    J->>I: Yêu cầu token cho audience
    I-->>J: OIDC token có claim workload
    J->>C: Gửi token để federation
    C->>C: Xác minh chữ ký, issuer, audience, subject và policy
    C-->>J: Credential ngắn hạn theo role được phép
    J->>R: Thực hiện hành động trong scope
~~~

Trust policy cần giới hạn cụ thể:

- **Issuer:** chỉ chấp nhận issuer của nền tảng CI đã được cấu hình.
- **Audience:** chỉ chấp nhận token được phát hành cho dịch vụ đích dự kiến.
- **Subject:** giới hạn repository/project, branch, tag hoặc environment theo claim mà provider hỗ trợ.
- **Workflow identity:** nếu có claim định danh workflow hoặc reusable workflow, dùng nó để giới hạn nguồn workflow.
- **Role/resource scope:** chỉ cấp hành động và tài nguyên cần thiết cho job.
- **Thời hạn:** dùng credential ngắn hạn và không lưu token vào artifact, cache hoặc log.

Không nên tạo trust policy chỉ kiểm tra tổ chức hoặc issuer mà bỏ qua repository, branch và workflow. Nếu mọi repository trong tổ chức đều có thể nhận cùng một role production, một pull request ở repository ít quan trọng có thể trở thành đường lấy quyền rộng.

OIDC giảm nhu cầu lưu khóa tĩnh nhưng không loại bỏ rủi ro mã độc chạy trong job. Nếu job có quyền yêu cầu token và mã chưa tin cậy được thực thi trong job đó, mã có thể cố lấy hoặc sử dụng token. Vì vậy, chỉ cấp OIDC permission sau khi đã kiểm soát nguồn mã và điều kiện job.

## 6. Quản lý secret và credential của tài khoản dịch vụ

Không phải hệ thống nào cũng hỗ trợ OIDC hoặc federation. Khi phải dùng credential tĩnh:

- Lưu secret trong secret manager hoặc kho bí mật của nền tảng CI; không commit vào repository, Docker image hoặc file cấu hình.
- Scope secret theo repository, environment và job; không dùng một secret chung cho nhiều dự án.
- Không cấp secret cho workflow xử lý pull request từ fork hoặc nguồn chưa thẩm định.
- Truyền secret qua cơ chế được nền tảng hỗ trợ, tránh tham số dòng lệnh hoặc output có thể bị ghi lại.
- Xoay vòng định kỳ và ngay khi có nghi ngờ lộ; thu hồi bản cũ sau khi xác minh chuyển đổi.
- Ghi nhận owner, mục đích, quyền, ngày hết hạn và quy trình khẩn cấp để revoke.

Che giá trị secret trong log chỉ là biện pháp giảm rò rỉ vô tình. Mã độc trong job vẫn có thể đọc secret và truyền qua network, file, cache hoặc artifact. Vì vậy, kiểm soát quan trọng nhất là giới hạn job nào có thể nhận secret và không chạy mã chưa tin cậy trong cùng ngữ cảnh.

## 7. Phê duyệt của con người và danh tính tự động

Một release có thể cần phê duyệt bởi con người nhưng được thực hiện bởi job. Hai vai trò này cần được lưu riêng:

- Người phê duyệt xác nhận thay đổi, artifact, môi trường và thời điểm triển khai.
- Workflow/job identity chứng minh thành phần tự động đang thực hiện thao tác.
- Service account hoặc role ở hệ thống đích cung cấp quyền thực hiện hành động cụ thể.

Không chia sẻ token cá nhân của reviewer với job deploy. Không dùng tài khoản người dùng có MFA làm credential tự động lưu trong pipeline. Thay vào đó, workflow sử dụng workload identity riêng sau khi điều kiện phê duyệt đạt.

Với thao tác production, cân nhắc:

- Environment protection yêu cầu reviewer phù hợp.
- Tách người tạo release khỏi người phê duyệt nếu mức rủi ro yêu cầu.
- Giới hạn branch/tag được phép triển khai.
- Gắn phê duyệt với artifact digest cụ thể, tránh phê duyệt tên phiên bản có thể thay đổi.
- Ghi lại người phê duyệt, thời điểm, lý do và danh tính workload thực hiện.

## 8. Tách danh tính theo môi trường

Staging và production thường có tài sản và mức độ rủi ro khác nhau. Không nên dùng chung một service account có quyền trên cả hai môi trường nếu có thể tách.

| Môi trường | Danh tính đề xuất | Ví dụ quyền |
|---|---|---|
| Development | Workload identity hoặc service account riêng | Tạo/xóa tài nguyên thử nghiệm trong project development |
| Test/Staging | Danh tính deploy staging | Cập nhật workload, đọc cấu hình và secret staging |
| Production | Danh tính deploy production riêng, được cấp qua environment policy | Triển khai artifact đã xác minh vào namespace hoặc resource cụ thể |
| Signing | Danh tính ký riêng, tách khỏi deploy | Yêu cầu dịch vụ ký hoặc tạo attestation theo policy |

Tách danh tính làm giảm phạm vi ảnh hưởng khi một credential bị lộ. Không chỉ tách tên tài khoản; cần tách role, secret scope, trust policy, network access và quyền quản trị.

## 9. Vòng đời danh tính và credential

Mỗi danh tính cần được quản lý từ lúc tạo đến khi thu hồi:

1. **Yêu cầu:** nêu mục đích, owner, workload hoặc người dùng, tài nguyên và hành động cần thiết.
2. **Phê duyệt:** chủ sở hữu tài nguyên hoặc nhóm identity xác nhận phạm vi quyền.
3. **Cấp phát:** tạo principal/role, cấu hình trust policy và credential phù hợp; ưu tiên credential ngắn hạn.
4. **Sử dụng:** chỉ cho phép đúng workload hoặc người dùng trong đúng ngữ cảnh; ghi audit event.
5. **Rà soát:** kiểm tra quyền thực tế, hoạt động sử dụng, owner và nhu cầu còn tồn tại.
6. **Thu hồi:** vô hiệu hóa role binding, token, khóa hoặc tài khoản khi không còn cần hoặc có dấu hiệu bị lạm dụng.

Danh tính không có owner, credential không có thời hạn hoặc service account không có hoạt động rõ ràng là dấu hiệu cần rà soát. Việc xóa một tài khoản trước khi xác định dependency có thể làm gián đoạn pipeline; cần chuyển workload sang danh tính mới và xác minh trước khi thu hồi tài khoản cũ.

## 10. Kiểm toán hành động theo danh tính

Audit log nên cho biết cả người khởi tạo/phê duyệt lẫn workload thực thi. Tối thiểu cần ghi:

- User ID hoặc actor khởi chạy và phê duyệt.
- Repository/project, event, branch/tag và commit SHA.
- Workflow revision, job ID, runner identity và environment.
- Workload identity issuer, subject, audience và role được ánh xạ khi nền tảng cung cấp.
- Service account/service principal và tài nguyên được truy cập.
- Hành động được thực hiện, thời điểm, kết quả và correlation ID.
- Artifact digest, provenance và lần triển khai liên quan.

Không ghi token hoặc secret thô vào log. Bảo vệ log khỏi sửa đổi bởi pipeline và gửi đến hệ thống tập trung có quyền truy cập riêng. Theo dõi các tín hiệu như service account đăng nhập tương tác, token dùng từ repository hoặc branch không dự kiến, quyền được mở rộng đột ngột, credential tiếp tục được sử dụng sau khi job kết thúc hoặc một danh tính staging truy cập production.

## 11. Ứng phó khi danh tính hoặc credential bị lạm dụng

Khi phát hiện danh tính bất thường:

1. Xác định principal, token, issuer, subject, role và tài nguyên đã được truy cập.
2. Dừng job hoặc workflow liên quan; hạn chế trust policy nếu workload identity có thể tiếp tục nhận credential.
3. Revoke token, session, khóa hoặc service account có nguy cơ; xoay vòng secret tĩnh.
4. Kiểm tra audit log của CI/CD, identity provider, cloud, registry và môi trường đích.
5. Xác định phạm vi quyền mà danh tính có thể sử dụng và tìm thay đổi trái phép.
6. Tạo lại danh tính với owner, scope và trust policy đã được rà soát; không tái sử dụng credential nghi bị lộ.
7. Xác minh artifact và trạng thái triển khai trước khi mở lại luồng phát hành.

Nếu credential bị lộ có quyền rộng, cần xem xét mọi tài nguyên trong phạm vi quyền đó, kể cả khi log chưa cho thấy đã truy cập. Thu hồi credential không thay thế việc điều tra các hành động đã thực hiện trước thời điểm revoke.

## 12. Checklist rà soát danh tính và quyền

- [ ] Danh tính người dùng là riêng biệt, có MFA/SSO phù hợp và được rà soát quyền.
- [ ] Danh tính job/workload được xác định theo repository, workflow, branch hoặc environment.
- [ ] Service account có owner, mục đích và phạm vi quyền rõ ràng.
- [ ] Không dùng token cá nhân làm credential tự động trong pipeline.
- [ ] Job kiểm thử mã chưa thẩm định không có secret hoặc quyền publish/deploy.
- [ ] Quyền token được khai báo tối thiểu theo job.
- [ ] OIDC trust policy kiểm tra issuer, audience, subject và workload claim cần thiết.
- [ ] Credential ngắn hạn được ưu tiên; secret tĩnh có scope, hạn dùng, xoay vòng và revoke.
- [ ] Danh tính publish, signing, staging và production được tách theo chức năng.
- [ ] Phê duyệt của con người và danh tính workload thực thi được ghi riêng.
- [ ] Audit log liên kết actor, job, principal, tài nguyên, artifact digest và hành động.
- [ ] Có quy trình thu hồi và điều tra khi token hoặc tài khoản bị lạm dụng.

## Kết luận

Danh tính người dùng, danh tính job và tài khoản dịch vụ đại diện cho những chủ thể khác nhau trong pipeline và cần được xác thực, phân quyền, kiểm toán riêng. Người dùng review hoặc phê duyệt; job identity chứng minh workload đang chạy; service account hoặc role cung cấp quyền trên hệ thống đích. Khi tách các vai trò này, cấp quyền tối thiểu, ưu tiên credential ngắn hạn và liên kết audit log với commit, workflow, artifact cùng môi trường, nhóm có thể giới hạn phạm vi ảnh hưởng và truy vết rõ ai đã phê duyệt cũng như thành phần nào đã thực hiện từng thao tác.
