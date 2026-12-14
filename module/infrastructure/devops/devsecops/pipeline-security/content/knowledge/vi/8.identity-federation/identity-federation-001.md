# OIDC và ý tưởng đổi danh tính job lấy thông tin xác thực ngắn hạn

Pipeline CI/CD thường cần truy cập cloud, registry, cluster hoặc dịch vụ ký để build và phát hành phần mềm. Cách làm truyền thống là lưu access key hoặc service account key dài hạn trong secret của hệ thống CI rồi đưa khóa vào job. Cách này tạo thêm một bí mật phải lưu, phân phối, xoay vòng và thu hồi. Nếu mã không đáng tin chạy trong job có thể đọc khóa, kẻ tấn công có thể tiếp tục sử dụng credential sau khi job kết thúc.

**OpenID Connect (OIDC)** cho phép job chứng minh danh tính của workload với một hệ thống tin cậy và đổi token định danh ngắn hạn lấy credential tạm thời ở hệ thống đích. Thay vì lưu một khóa cloud dài hạn trong CI, tổ chức cấu hình quan hệ tin cậy giữa nhà cung cấp danh tính của CI và cloud hoặc dịch vụ cần truy cập. Hệ thống đích chỉ cấp quyền khi token đáp ứng đúng điều kiện về issuer, audience, subject và các claim khác.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, OIDC là một cách triển khai nguyên tắc đặc quyền tối thiểu cho pipeline. Một job build, publish hoặc deploy có thể nhận danh tính và quyền khác nhau, giới hạn theo repository, workflow, nhánh, môi trường và thời gian sống. OIDC giảm nhu cầu lưu credential dài hạn, nhưng không tự động làm workflow an toàn: trust policy quá rộng, job không đáng tin được cấp quyền lấy token hoặc token bị ghi vào log vẫn có thể dẫn đến truy cập trái phép.

## 1. Các khái niệm cần phân biệt

### Danh tính workload

Danh tính workload xác định một tiến trình tự động đang chạy. Trong CI/CD, danh tính có thể gắn với repository, workflow, job, nhánh, tag, môi trường triển khai hoặc một reusable workflow. Danh tính này khác với danh tính người dùng đã bấm nút chạy pipeline. Một lần chạy có thể được khởi tạo bởi con người nhưng credential được cấp cho workload thực thi.

### OpenID Connect và token định danh

OIDC là lớp định danh xây dựng trên OAuth 2.0. Nhà cung cấp danh tính phát hành ID token dạng JWT để bên nhận kiểm tra các khẳng định về chủ thể. Token thường có các claim như:

- `iss` (issuer): nhà cung cấp đã phát hành token.
- `sub` (subject): chủ thể mà token đại diện, thường mã hóa thông tin về repository, workflow, nhánh hoặc môi trường theo quy tắc của nền tảng.
- `aud` (audience): dịch vụ hoặc bên nhận mà token được phát hành cho.
- `iat`, `nbf`, `exp`: thời điểm phát hành, thời điểm bắt đầu có hiệu lực và thời điểm hết hạn.
- Các claim bổ sung: tổ chức, repository, revision, ref, workflow, job, môi trường hoặc người khởi chạy, tùy nhà cung cấp CI.

ID token là bằng chứng danh tính có thời hạn. Nó thường được ký để bên nhận xác minh nguồn phát hành và tính toàn vẹn; không nên giả định payload JWT được mã hóa hoặc bí mật. Người có token có thể sử dụng nó trong thời gian token còn hiệu lực nếu token chưa bị ràng buộc bởi điều kiện khác. Vì vậy, không đưa secret hoặc dữ liệu nhạy cảm vào claim và không ghi token vào log.

### Credential truy cập ngắn hạn

Credential truy cập là thông tin xác thực mà hệ thống đích cấp sau khi xác minh token định danh. Ví dụ gồm access key tạm thời, session token hoặc token truy cập có quyền cụ thể. Credential này cho phép job thực hiện thao tác được policy cho phép và tự hết hạn sau khoảng thời gian do hệ thống đích quy định.

ID token và credential truy cập là hai thứ khác nhau: ID token chứng minh danh tính với bên tin cậy; credential truy cập được cấp để sử dụng API hoặc tài nguyên đích. Không sử dụng ID token như access token cho dịch vụ khác nếu dịch vụ đó không được chỉ định trong `aud` và không có cơ chế xác minh phù hợp.

## 2. Luồng OIDC từ CI đến hệ thống đích

Một luồng phổ biến gồm các bước sau:

1. **Workflow được kích hoạt.** Nền tảng CI xác định repository, revision, workflow, job, nhánh và môi trường thực thi.
2. **Job yêu cầu ID token.** Job được cấp quyền lấy token qua cơ chế OIDC của nền tảng. Quyền này cần được bật ở phạm vi nhỏ nhất, thường là job thực sự cần truy cập hệ thống đích.
3. **CI phát hành token.** Nhà cung cấp CI tạo JWT có chữ ký, thời hạn ngắn và các claim mô tả danh tính workload cùng ngữ cảnh chạy.
4. **Job gửi token đến dịch vụ tin cậy.** Job gửi ID token đến endpoint trao đổi token hoặc dịch vụ bảo mật được cấu hình.
5. **Hệ thống đích xác minh.** Bên nhận kiểm tra chữ ký, issuer, audience, thời hạn và các claim theo trust policy. Thông tin khóa công khai thường được lấy từ JWKS endpoint của issuer theo metadata OIDC.
6. **Hệ thống đích cấp credential.** Nếu policy khớp, dịch vụ STS hoặc cơ chế tương đương phát hành credential tạm thời gắn với role/service account được chọn.
7. **Job sử dụng credential.** Job truy cập đúng registry, bucket, cloud API hoặc cluster trong phạm vi quyền được cấp.
8. **Credential hết hạn và được kiểm toán.** Sau thời hạn, credential không còn được chấp nhận. Hệ thống lưu lại danh tính, role, tài nguyên và hành động để phục vụ kiểm tra.

```mermaid
sequenceDiagram
    participant CI as CI platform
    participant Job as Pipeline job
    participant IdP as OIDC issuer
    participant STS as Token exchange / STS
    participant Target as Cloud or registry
    Job->>CI: Request workload identity token
    CI->>IdP: Issue signed ID token with claims
    IdP-->>Job: Short-lived OIDC ID token
    Job->>STS: Exchange ID token for access credential
    STS->>IdP: Validate issuer, signature and keys
    STS->>STS: Check audience, subject and trust policy
    STS-->>Job: Short-lived scoped credential
    Job->>Target: Call API with temporary credential
    Target-->>Job: Authorized response
```

Việc phát hành token và việc đổi token có thể được tích hợp trực tiếp trong SDK hoặc CLI của cloud. Dù cách triển khai nào, cần xác định rõ bên nào phát hành ID token, bên nào xác minh và credential nào được trả về.

## 3. Trust policy quyết định job nào được tin cậy

Trust policy là quy tắc ở hệ thống đích xác định issuer nào được tin, token phải có audience nào và subject/claim nào được phép nhận credential. Đây là ranh giới bảo mật quan trọng nhất của liên kết danh tính.

Một policy nên kiểm tra tối thiểu:

- **Issuer chính xác:** chỉ chấp nhận URL issuer của nền tảng CI đã được tổ chức cấu hình. Không chấp nhận issuer tùy ý hoặc chỉ dựa trên tên hiển thị.
- **Chữ ký hợp lệ:** xác minh chữ ký theo khóa công khai do issuer công bố qua metadata/JWKS và xử lý việc xoay vòng khóa theo chuẩn.
- **Audience cụ thể:** token phải được phát hành cho đúng dịch vụ trao đổi hoặc tài nguyên đích. Không dùng audience chung nếu có thể giới hạn theo từng hệ thống.
- **Subject chính xác:** ràng buộc repository hoặc dự án, workflow, nhánh/tag hoặc môi trường được phép. Tránh wildcard rộng bao trùm mọi repository hay nhánh.
- **Thời hạn hợp lệ:** từ chối token chưa có hiệu lực, đã hết hạn hoặc có thời gian phát hành không phù hợp; hệ thống cần đồng bộ đồng hồ.
- **Claim bổ sung:** khi nền tảng hỗ trợ, kiểm tra tổ chức, repository ID, workflow reference, reusable workflow, protected environment hoặc revision.

Không nên chỉ kiểm tra rằng token đến từ một tổ chức CI lớn. Một tổ chức có thể chứa nhiều repository, contributor, workflow và runner với mức tin cậy khác nhau. Policy cần xác định chính xác workload nào được phép nhận quyền ở hệ thống đích.

### Ví dụ trust condition ở mức khái niệm

Đoạn dưới đây minh họa điều kiện cần kiểm tra; đây không phải policy có thể áp dụng trực tiếp cho một nhà cung cấp cloud cụ thể:

```json
{
  "issuer": "https://issuer.ci.example.invalid",
  "audience": "artifact-publisher",
  "subject": "org:platform:repo:service-api:ref:refs/heads/main",
  "conditions": {
    "repository": "platform/service-api",
    "workflow": "release.yml",
    "ref": "refs/heads/main",
    "environment": "staging"
  },
  "role": "artifact-publisher-staging"
}
```

Trong triển khai thật, tên claim, cấu trúc `sub`, cú pháp điều kiện và khả năng kiểm tra nhiều claim phụ thuộc nền tảng. Hãy dùng giá trị thực tế được issuer phát hành, kiểm tra tài liệu của nhà cung cấp và thử policy với token từ các ngữ cảnh được phép lẫn không được phép.

## 4. Ràng buộc danh tính theo repository, workflow và môi trường

Không nên cấp cùng một role cho mọi job trong tổ chức. Hãy tách danh tính theo mục đích:

| Job | Ngữ cảnh được phép | Quyền đích điển hình |
|---|---|---|
| Kiểm tra pull request | Repository và workflow kiểm tra đã xác định; không nhận mã từ fork với quyền phát hành. | Không cần credential production; thường chỉ đọc mã và truy cập tài nguyên test riêng. |
| Build trên nhánh được bảo vệ | Repository, workflow build và nhánh đã review. | Đọc dependency, ghi artifact candidate vào registry giới hạn. |
| Ký artifact | Workflow phát hành được bảo vệ và bước ký được kiểm soát. | Chỉ sử dụng dịch vụ ký hoặc khóa ký qua API được cấp quyền hẹp. |
| Triển khai staging | Workflow deploy, môi trường staging và phê duyệt theo policy. | Cập nhật đúng cluster/project staging. |
| Triển khai production | Workflow release được bảo vệ, revision/tag hợp lệ và môi trường production được phê duyệt. | Chỉ thay đổi tài nguyên production cần thiết. |

Các điều kiện nên được ràng buộc độc lập. Repository đúng nhưng workflow sai vẫn không nên nhận role phát hành. Workflow đúng nhưng chạy từ nhánh không được bảo vệ cũng không nên nhận quyền production. Nếu một reusable workflow được dùng lại, cần xác minh danh tính của workflow gọi và workflow được tham chiếu theo khả năng của nền tảng.

Với môi trường production, kết hợp trust policy với bảo vệ môi trường: yêu cầu phê duyệt, giới hạn nhánh/tag được phép, kiểm tra artifact và phân tách người yêu cầu với người phê duyệt khi cần. Phê duyệt CI không thay thế xác minh token ở cloud; cả hai lớp phải được duy trì.

## 5. Cấp quyền OIDC ở mức job tối thiểu

Quyền yêu cầu ID token cần được giới hạn. Nếu nền tảng CI cho phép cấp permission theo workflow và job, đặt mặc định không có quyền lấy token, sau đó chỉ bật cho job cần trao đổi danh tính. Ví dụ khái niệm:

```yaml
permissions:
  repository: read
  id-token: none

jobs:
  validate:
    permissions:
      repository: read
      id-token: none
    steps:
      - run: run-tests

  publish:
    needs: validate
    permissions:
      repository: read
      id-token: request
    steps:
      - run: exchange-oidc-token-and-publish
```

Tên permission và cú pháp trong ví dụ là mô tả khái niệm; nhiều nền tảng dùng giá trị hoặc tên trường khác. Ví dụ không phải cấu hình có thể chạy trực tiếp. Hãy áp dụng cách giới hạn permission theo job được nền tảng hỗ trợ, và kiểm tra job không cần OIDC thực sự không thể yêu cầu token.

Chỉ bật quyền OIDC không có nghĩa job tự động được quyền cloud. Hệ thống đích vẫn phải xác minh token và policy. Ngược lại, trust policy rộng có thể khiến bất kỳ job nào lấy được token hợp lệ đều nhận credential. Cả quyền phát hành token và quyền chấp nhận token đều phải được kiểm soát.

## 6. Credential ngắn hạn và đặc quyền tối thiểu

Sau khi token được chấp nhận, hệ thống đích thường ánh xạ danh tính vào một role hoặc service account. Role này cần có quyền vừa đủ cho nhiệm vụ và thời gian sống ngắn nhất đáp ứng công việc.

- Tách role đọc dependency, ghi artifact, ký artifact và triển khai.
- Tách quyền theo môi trường development, staging và production.
- Chỉ cấp quyền trên đúng repository, bucket, registry, project, cluster hoặc namespace cần dùng.
- Giới hạn thao tác API, resource ARN/ID, path và điều kiện bổ sung khi nền tảng hỗ trợ.
- Đặt thời hạn credential phù hợp với job; tránh thời hạn dài chỉ để giảm lỗi hết hạn.
- Không cấp quyền quản trị toàn cloud cho job build hoặc deploy thông thường.
- Kiểm tra quyền kế thừa từ group, organization, project và service account.

Credential ngắn hạn giảm cửa sổ sử dụng khi bị lộ nhưng không ngăn kẻ tấn công dùng credential trong lúc nó còn hiệu lực. Vì vậy cần bảo vệ runner, hạn chế tiến trình không đáng tin, tránh ghi token ra log và theo dõi hành vi truy cập bất thường.

## 7. Các dịch vụ hỗ trợ liên kết danh tính

Nhiều hệ thống cloud và registry hỗ trợ mô hình OIDC hoặc liên kết workload identity. Tên gọi và cấu hình khác nhau, nhưng mục tiêu chung là xác minh token của issuer tin cậy rồi cấp credential tạm thời.

- **AWS:** IAM role có trust relationship với OIDC provider; STS có thể dùng `AssumeRoleWithWebIdentity` để cấp session credential theo policy của role.
- **Microsoft Entra ID / Azure:** federated identity credential gắn issuer, subject và audience với ứng dụng hoặc managed identity; workload dùng token để nhận access token cho tài nguyên được phép.
- **Google Cloud:** Workload Identity Federation ánh xạ claim từ external identity provider vào principal/attribute; workload có thể impersonate service account khi policy cho phép.
- **Registry và dịch vụ khác:** một số registry hoặc nền tảng ký hỗ trợ OIDC trực tiếp để xác minh workflow và cấp quyền publish/sign theo policy riêng.

Không dùng một cấu hình trust policy chung cho mọi cloud. Mỗi dịch vụ có cách biểu diễn principal, claim mapping, role binding, audience và thời hạn khác nhau. Dùng tài liệu chính thức của hệ thống đích để cấu hình và xác minh điều kiện thực tế.

## 8. Những rủi ro thường gặp khi triển khai OIDC

### Trust policy quá rộng

Điều kiện chỉ kiểm tra issuer hoặc tổ chức có thể cho phép repository không đáng tin nhận role. Thu hẹp theo repository ID, workflow, nhánh, môi trường và audience; tránh wildcard ở các claim quyết định quyền.

### Job từ pull request hoặc fork nhận token

Mã đóng góp có thể sửa script chạy trong job. Nếu job có quyền yêu cầu ID token và trust policy chấp nhận ngữ cảnh đó, mã có thể lấy token rồi đổi thành credential. Không cấp quyền OIDC cho job xử lý mã không đáng tin nếu không có nhu cầu đã đánh giá; tách workflow kiểm tra và workflow phát hành.

### Subject hoặc claim thay đổi ngoài dự kiến

Nền tảng CI có thể thay đổi cấu trúc subject khi bật môi trường, reusable workflow hoặc tính năng mới. Trust policy dựa trên chuỗi cũ có thể từ chối job hợp lệ hoặc vô tình mở rộng nếu dùng wildcard để sửa nhanh. Lưu token mẫu đã che dữ liệu nhạy cảm, kiểm tra claim sau mỗi thay đổi nền tảng và cập nhật policy qua review.

### Audience dùng chung

Audience quá chung có thể làm token được chấp nhận ở nhiều bên nhận không mong muốn. Đặt audience cụ thể cho dịch vụ trao đổi và xác minh chính xác ở hệ thống đích.

### Token bị lộ trong log hoặc process

ID token là bearer token. Không in JWT, payload đầy đủ, biến môi trường hoặc header xác thực. Hạn chế debug, tránh truyền token qua đối số dòng lệnh có thể hiển thị và chỉ giữ token trong bộ nhớ hoặc cơ chế credential helper an toàn trong thời gian ngắn.

### Tin vào claim do bên không đáng tin kiểm soát

Một claim chỉ đáng tin khi issuer được xác minh và claim được nền tảng tạo theo ngữ cảnh thực thi thật. Không tự tạo claim trong file workflow rồi coi nó là bằng chứng danh tính. Không dùng input do người dùng nhập làm căn cứ duy nhất để cấp role.

### Đồng hồ và xoay vòng khóa

Token có `iat`, `nbf` và `exp`; sai lệch thời gian có thể làm token bị từ chối. Bên xác minh cần cập nhật JWKS theo metadata OIDC và hỗ trợ xoay vòng khóa đúng cách, tránh pin một khóa công khai cũ không có cơ chế cập nhật.

## 9. Cấu hình mẫu theo nguyên tắc

Một thiết kế tham khảo cho job publish artifact:

```yaml
identity_federation:
  provider: ci-platform-oidc
  issuer: exact-configured-issuer
  audience: artifact-registry-publisher
  subject_constraints:
    repository: platform/service-api
    workflow: release.yml
    ref: protected-main
    environment: staging
  credential:
    type: short-lived
    role: artifact-publisher-staging
    permissions:
      - artifact:write
      - artifact:read
    lifetime: job-scoped
  audit:
    record_subject: true
    record_role: true
    record_artifact_digest: true
```

Đây là mô hình mô tả, không phải schema của một dịch vụ cụ thể. Trong cấu hình thực tế, không ghi ID token hoặc credential vào file. Lưu policy, issuer, audience và các điều kiện không bí mật trong hệ thống quản lý cấu hình được review; lưu khóa hoặc secret cần thiết trong kho bảo mật tương ứng.

## 10. Kiểm thử trust policy trước khi cấp quyền thật

Trước khi bật OIDC cho production, kiểm thử cả trường hợp được phép và bị từ chối:

1. Token từ đúng issuer, đúng audience, đúng repository, workflow và nhánh được phép phải nhận role dự kiến.
2. Token từ issuer khác phải bị từ chối.
3. Token có audience khác phải bị từ chối.
4. Token từ repository khác hoặc fork phải bị từ chối.
5. Token từ workflow khác, nhánh không được bảo vệ hoặc môi trường khác phải bị từ chối.
6. Token hết hạn, chưa có hiệu lực hoặc chữ ký không hợp lệ phải bị từ chối.
7. Job không có permission OIDC không thể yêu cầu ID token.
8. Role được cấp không thể đọc/ghi tài nguyên ngoài phạm vi nhiệm vụ.

Thử nghiệm nên dùng tài khoản, project hoặc registry sandbox với dữ liệu không nhạy cảm. Kiểm tra log phía issuer, STS/identity provider và tài nguyên đích để xác nhận danh tính được ánh xạ đúng. Không dùng token production thật để thử payload hoặc policy chưa được review.

## 11. Kiểm toán và giám sát

Mỗi lần trao đổi token cần để lại bằng chứng đủ để trả lời: job nào yêu cầu danh tính, token đại diện cho subject nào, role nào được cấp, credential có thời hạn bao lâu, tài nguyên nào được truy cập và thao tác nào đã thực hiện.

Ghi nhận và đối chiếu:

- Workflow run ID, repository, revision, workflow reference, nhánh/tag và môi trường.
- Issuer, subject, audience và claim cần thiết; tránh lưu toàn bộ JWT nếu không cần.
- Role/service account được ánh xạ, thời điểm cấp và thời điểm hết hạn credential.
- Tài nguyên, API action, kết quả và địa chỉ nguồn theo chính sách log.
- Digest artifact, release ID, phê duyệt và lần triển khai liên quan.

Theo dõi các dấu hiệu bất thường như role được dùng từ repository không mong đợi, audience lạ, tần suất trao đổi tăng đột biến, truy cập ngoài giờ hoặc thao tác vượt nhiệm vụ. Log ở cloud cần liên kết được với log CI bằng run ID, subject hoặc correlation ID. Bảo vệ audit log khỏi sửa/xóa bởi chính workload đang được giám sát.

## 12. Xử lý sự cố liên quan đến OIDC

Khi nghi ngờ trust policy bị lạm dụng hoặc token bị lộ:

1. Xác định issuer, subject, audience, workflow run và role liên quan.
2. Tạm dừng job hoặc workflow bị ảnh hưởng; thu hẹp trust policy hoặc vô hiệu hóa federation mapping nếu cần để chặn cấp credential mới.
3. Thu hồi session/credential tạm thời nếu hệ thống đích hỗ trợ; chờ hết hạn không thay thế việc chặn nguồn cấp mới.
4. Kiểm tra log STS/identity provider và audit log tài nguyên để xác định API, dữ liệu và thay đổi đã xảy ra.
5. Kiểm tra thay đổi workflow, branch rules, environment protection, reusable workflow và quyền lấy ID token.
6. Xoay vòng secret bổ sung nếu job có thể đã đọc chúng; OIDC không bảo vệ các secret khác trong cùng job.
7. Khôi phục policy sau khi đã giới hạn đúng subject/audience/issuer, kiểm thử trường hợp từ chối và ghi lại nguyên nhân.

Nếu phát hiện ID token trong log, xem token là đã lộ trong khoảng hiệu lực của nó. Xóa hoặc hạn chế log theo quy trình, kiểm tra việc sử dụng token và credential được đổi ra, đồng thời sửa đường ghi log để tránh lặp lại.

## 13. Checklist triển khai OIDC

- [ ] Đã xác định workload, repository, workflow, job và tài nguyên đích cần liên kết.
- [ ] Issuer được cấu hình chính xác và chữ ký được xác minh theo metadata/JWKS.
- [ ] Audience được đặt riêng cho dịch vụ nhận token.
- [ ] Subject được ràng buộc vào repository/workflow/nhánh hoặc môi trường được phép.
- [ ] Trust policy từ chối repository khác, fork, workflow không được duyệt và nhánh không được bảo vệ.
- [ ] Claim được tạo bởi issuer; không dựa vào dữ liệu người dùng tự khai báo làm bằng chứng danh tính.
- [ ] Permission yêu cầu ID token chỉ được bật ở job thực sự cần.
- [ ] Role được cấp có quyền tối thiểu và thời hạn credential ngắn phù hợp.
- [ ] Quyền được tách theo build, publish, sign, staging và production.
- [ ] Secret bổ sung trong job vẫn được quản lý riêng và không bị lộ qua log/process.
- [ ] Có test positive/negative cho trust policy và kiểm tra quyền thực tế ở hệ thống đích.
- [ ] Audit log liên kết được CI run, subject, role, tài nguyên, artifact digest và triển khai.
- [ ] Có quy trình thu hẹp trust policy, dừng workflow và điều tra khi phát hiện lạm dụng.

## 14. Hồ sơ cần lưu để kiểm toán

Với mỗi liên kết OIDC, duy trì hồ sơ gồm:

1. **Issuer và bên nhận:** metadata OIDC, audience, hệ thống STS/identity provider và tài nguyên đích.
2. **Trust policy:** subject/claim được chấp nhận, repository, workflow, nhánh, môi trường, ngoại lệ và chủ sở hữu phê duyệt.
3. **Role mapping:** role/service account, permission, phạm vi tài nguyên, thời hạn credential và người chịu trách nhiệm.
4. **Bằng chứng kiểm thử:** token claim mẫu đã loại bỏ thông tin nhạy cảm, kết quả positive/negative và xác minh quyền thực tế.
5. **Bằng chứng vận hành:** CI run ID, subject, role, log trao đổi, hành động trên tài nguyên, digest artifact và phê duyệt triển khai.
6. **Quy trình sự cố:** cách chặn federation, thu hồi credential, bảo toàn log và khôi phục policy.

Rà soát lại khi đổi nền tảng CI, issuer, reusable workflow, cấu trúc claim, repository, nhánh phát hành, môi trường hoặc role đích. OIDC đem lại lợi ích khi danh tính job được xác minh theo điều kiện hẹp, credential có thời hạn ngắn và mọi lần truy cập tài nguyên đều có thể truy vết từ workflow đến hệ thống đích.
