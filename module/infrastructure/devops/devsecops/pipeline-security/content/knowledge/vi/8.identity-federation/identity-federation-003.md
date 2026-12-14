# Vai trò của issuer, audience, subject và các claim liên quan

Trong `DEVSECOPS_PIPELINE_SECURITY`, workload identity federation cho phép job CI/CD chứng minh danh tính với cloud, registry hoặc dịch vụ bên ngoài mà không cần lưu khóa truy cập dài hạn. Nền tảng CI phát hành một token OIDC cho workload; hệ thống đích xác minh token và áp dụng trust policy để quyết định có cấp credential hay không. Quyết định này phụ thuộc vào nhiều trường trong token, đặc biệt là **issuer (`iss`)**, **audience (`aud`)**, **subject (`sub`)** và các claim mô tả repository, workflow, ref, event hoặc environment.

Các trường này trả lời những câu hỏi khác nhau. Issuer cho biết ai phát hành token. Audience cho biết token được dành cho dịch vụ nào. Subject định danh workload hoặc ngữ cảnh thực thi. Các claim bổ sung mô tả những thuộc tính mà policy có thể dùng để giới hạn quyền. Nếu kiểm tra thiếu hoặc ghép sai các trường, một job không thuộc phạm vi dự kiến có thể nhận được danh tính có quyền publish hoặc deploy.

## 1. OIDC federation trong pipeline hoạt động như thế nào?

Một luồng phổ biến gồm các bước sau:

1. Job chạy trong nền tảng CI và yêu cầu một token OIDC thông qua cơ chế được nền tảng cấp.
2. Nền tảng phát hành token đã ký, chứa issuer, audience, subject, thời hạn và các claim về workload.
3. Job gửi token tới security token service, cloud IAM hoặc dịch vụ hỗ trợ federation.
4. Hệ thống đích xác minh chữ ký, thời hạn, issuer, audience và các điều kiện trust policy.
5. Nếu token đáp ứng policy, hệ thống cấp credential hoặc session ngắn hạn gắn với một role/service account.
6. Job dùng credential đó cho đúng hành động được cấp, ví dụ ghi một package hoặc triển khai một dịch vụ.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant CI as CI identity provider
    participant STS as Cloud / registry STS
    participant API as Tài nguyên đích
    Job->>CI: Yêu cầu OIDC token cho audience cụ thể
    CI-->>Job: JWT có chữ ký và claims
    Job->>STS: Gửi JWT để đổi credential
    STS->>STS: Kiểm tra chữ ký, iss, aud, sub, exp và trust policy
    alt Claims hợp lệ và policy cho phép
        STS-->>Job: Credential ngắn hạn với role giới hạn
        Job->>API: Thực hiện hành động được phép
        API-->>Job: Kết quả và audit event
    else Token hoặc policy không hợp lệ
        STS-->>Job: Từ chối cấp credential
    end
```

OIDC token thường là JWT có chữ ký. Việc đọc được payload hoặc giải mã Base64 không chứng minh token hợp lệ. Hệ thống đích phải xác minh chữ ký bằng khóa công khai phù hợp và kiểm tra các claim bắt buộc trước khi tin nội dung. Trong triển khai thực tế, nên dùng cơ chế federation/SDK chính thức của nhà cung cấp thay vì tự viết bộ xác minh JWT nếu không có nhu cầu đặc biệt và năng lực duy trì.

## 2. Bốn nhóm thông tin cần hiểu

| Trường | Câu hỏi được trả lời | Cách dùng trong trust policy |
|---|---|---|
| `iss` – issuer | Ai phát hành token? | Chỉ chấp nhận issuer OIDC đã đăng ký và đúng URL/định danh được tin cậy. |
| `aud` – audience | Token được phát hành cho dịch vụ nào? | Yêu cầu audience đúng với STS, cloud provider hoặc dịch vụ đích dự kiến. |
| `sub` – subject | Workload hoặc ngữ cảnh nào đang yêu cầu quyền? | Ràng buộc với repository, workflow, ref hoặc environment theo cấu trúc subject của provider. |
| Các claim khác | Token cung cấp thêm thuộc tính nào về workload? | Giới hạn tổ chức/repository, workflow, branch/tag, event, environment, run hoặc các thuộc tính được hỗ trợ. |

Các claim không tự tạo ra quyền. Chúng là dữ liệu đã được issuer ký; trust policy hoặc quy tắc ánh xạ identity phải quyết định claim nào được yêu cầu và role nào được cấp. Việc token có claim `repository=...` không có nghĩa job tự động chỉ được đọc repository đó. Hệ thống đích phải dùng claim trong điều kiện xác thực và phân quyền.

## 3. Issuer (`iss`): xác định nguồn phát hành token

Issuer định danh nhà cung cấp OIDC đã phát hành token. Trust configuration ở hệ thống đích cần đăng ký issuer chính xác và xác minh token được ký bởi khóa công khai mà issuer đó công bố. Một issuer đáng tin phải có endpoint discovery/JWKS phù hợp, được truy cập qua TLS và được quản lý theo quy trình cập nhật khóa.

Các điểm cần kiểm tra:

- **So khớp chính xác:** so sánh issuer theo giá trị được đăng ký, bao gồm scheme, hostname và path nếu có. Không dùng so khớp chuỗi lỏng hoặc cho phép issuer bất kỳ từ claim do caller tự cung cấp.
- **Nguồn metadata:** lấy OIDC discovery document và JWKS từ endpoint chính thức của issuer. Không tin URL khóa công khai tùy ý lấy từ header token.
- **Chữ ký:** xác minh chữ ký bằng khóa tương ứng với `kid` và thuật toán được policy cho phép. Từ chối token không có chữ ký hợp lệ hoặc dùng thuật toán không được chấp nhận.
- **Xoay vòng khóa:** hỗ trợ cập nhật JWKS theo cơ chế của issuer, xử lý cache hợp lý và không chấp nhận khóa cũ vô thời hạn.
- **Thời gian:** kiểm tra `exp`, `nbf` và `iat` với sai lệch đồng hồ được giới hạn theo policy.
- **TLS và DNS:** bảo đảm metadata/key endpoint được lấy từ nguồn xác thực, tránh cấu hình trỏ tới endpoint giả hoặc không còn thuộc issuer.

Không được chỉ giải mã token rồi tin claim `iss`. Claim chỉ đáng tin sau khi chữ ký được xác minh bằng khóa thuộc issuer đã cấu hình. Cũng không nên chấp nhận một issuer chung cho nhiều hệ thống nếu không có điều kiện bổ sung để phân biệt workload của từng tổ chức hoặc repository.

## 4. Audience (`aud`): ràng buộc token với đúng dịch vụ

Audience xác định đối tượng nhận token. Nếu token được phát hành cho một dịch vụ STS hoặc registry cụ thể, hệ thống đích cần yêu cầu đúng giá trị audience đó. Điều này giúp ngăn token được cấp cho một dịch vụ bị sử dụng ở một dịch vụ khác không có cùng ngữ cảnh tin cậy.

Nguyên tắc cấu hình:

- Dùng audience cụ thể cho từng dịch vụ hoặc trust relationship khi nền tảng hỗ trợ.
- So khớp chính xác giá trị audience theo hợp đồng của issuer và dịch vụ nhận; không chấp nhận wildcard rộng nếu không có lý do được đánh giá.
- Nếu token có nhiều audience, xác minh quy tắc xử lý danh sách và các claim liên quan như `azp` theo chuẩn/thỏa thuận của provider.
- Không dùng audience làm bằng chứng duy nhất về quyền. Một token đúng audience vẫn cần issuer, subject, thời hạn và claim khác đáp ứng policy.
- Tránh tái sử dụng một audience tổng quát cho nhiều role có mức đặc quyền khác nhau nếu điều đó làm tăng nguy cơ nhầm lẫn giữa các dịch vụ.

Ví dụ, job verify có thể yêu cầu token cho dịch vụ đọc artifact, còn job publish yêu cầu token dành cho registry phát hành. Audience riêng giúp giảm khả năng dùng token từ một luồng cho một dịch vụ khác, nhưng cần kết hợp subject và role policy để phân biệt quyền của hai job.

## 5. Subject (`sub`): định danh workload cụ thể

Subject là claim quan trọng để xác định workload nào đang yêu cầu credential. Cấu trúc của `sub` phụ thuộc nền tảng CI. Nó có thể biểu diễn repository, branch/ref, environment, workflow hoặc một tổ hợp các thuộc tính. Không có một định dạng `sub` chung áp dụng cho mọi nhà cung cấp.

Khi thiết kế trust policy, cần xác định chính xác subject được phát hành cho từng loại sự kiện và job. Một số tình huống cần phân biệt:

- Job từ nhánh protected so với job từ nhánh thử nghiệm.
- Pull request nội bộ so với pull request từ fork.
- Workflow kiểm tra so với workflow publish.
- Job chạy trong environment release so với job deploy production.
- Repository chính thức so với repository thử nghiệm hoặc mirror.
- Workflow được review trong nhánh tin cậy so với workflow có thể bị người đóng góp sửa.

### Tránh subject quá rộng

Các pattern như `repo:*`, wildcard cho toàn tổ chức hoặc điều kiện chỉ kiểm tra tên branch có thể cho phép nhiều workload ngoài dự kiến nhận role. Subject nên giới hạn theo repository và ngữ cảnh workflow/ref/environment cần thiết. Nếu provider hỗ trợ định danh bất biến như repository ID hoặc organization ID, cân nhắc sử dụng để giảm rủi ro khi tên repository hoặc owner có thể thay đổi.

### Subject theo environment

Một số nền tảng thay đổi cấu trúc subject khi job sử dụng environment. Nếu trust policy mong đợi subject có branch nhưng token thực tế biểu diễn environment, điều kiện có thể không hoạt động như dự kiến hoặc bị cấu hình quá rộng để khắc phục. Cần lấy token mẫu từ từng loại job trong môi trường thử nghiệm, kiểm tra claims thực tế đã xác minh và cấu hình policy theo định dạng chính thức của provider.

### Không chỉ dựa vào actor

Claim về người kích hoạt workflow có thể hữu ích cho audit, nhưng không nhất thiết định danh mã nguồn hoặc workflow đang thực thi. Một người được phép mở pull request không nên tự động có quyền publish chỉ vì actor claim là một tài khoản hợp lệ. Cần ràng buộc thêm repository, workflow, ref, event và environment.

## 6. Các claim bổ sung thường gặp

Tên claim và tính sẵn có khác nhau theo nền tảng. Các ví dụ dưới đây là nhóm thuộc tính có thể xuất hiện, không phải danh sách chuẩn bắt buộc.

| Nhóm claim | Ví dụ thuộc tính | Cách áp dụng |
|---|---|---|
| Repository | Repository name/ID, owner/organization, visibility | Giới hạn token cho repository chính thức và tổ chức sở hữu. |
| Source revision | Ref, branch, tag, commit SHA | Chỉ cho phép ref phát hành hoặc commit đã được chấp nhận. |
| Event | Push, pull request, release, workflow dispatch | Phân biệt nguồn sự kiện; loại bỏ ngữ cảnh PR không được phép nhận quyền publish. |
| Workflow | Workflow name/path, reusable workflow identity, workflow ref | Giới hạn token cho workflow phát hành đã review và được quản lý. |
| Environment | Environment name hoặc deployment target | Gắn role staging/production với environment protection tương ứng. |
| Run/job | Run ID, job ID, attempt hoặc execution context | Phục vụ truy vết và liên kết token với lần chạy cụ thể nếu provider hỗ trợ. |
| Actor | Người hoặc bot khởi tạo sự kiện | Bổ sung cho audit; không dùng một mình để quyết định quyền phát hành. |
| Thời gian/token | `iat`, `nbf`, `exp`, `jti` | Giới hạn thời hạn, thời điểm hiệu lực và hỗ trợ kiểm soát replay khi có cơ chế theo dõi. |

Các claim tùy chỉnh chỉ nên được dùng nếu issuer bảo đảm chúng được phát hành từ ngữ cảnh đáng tin cậy và hệ thống đích xác minh chữ ký. Không tự thêm claim do workflow cung cấp rồi coi đó là bằng chứng độc lập. Nếu job có thể tự đặt biến `environment=production`, giá trị đó không chứng minh job thực sự đã vượt qua cơ chế bảo vệ production.

## 7. Các claim thời gian và định danh token

Ngoài `iss`, `aud` và `sub`, một số claim chuẩn giúp kiểm tra tính hợp lệ của token:

- `exp`: thời điểm token hết hạn. Hệ thống đích phải từ chối token đã hết hạn.
- `nbf`: thời điểm token bắt đầu có hiệu lực. Token chưa tới thời điểm này không được chấp nhận.
- `iat`: thời điểm token được phát hành. Có thể dùng để phát hiện token quá cũ hoặc sai lệch thời gian.
- `jti`: định danh token nếu issuer cung cấp. Có thể hỗ trợ phát hiện sử dụng lặp lại khi hệ thống có cơ chế lưu/đối chiếu ID đã dùng.
- `azp`: authorized party trong một số ngữ cảnh OIDC, đặc biệt khi có nhiều audience; cần áp dụng theo chuẩn và tài liệu của provider.

Không phải mọi issuer đều cung cấp mọi claim và cách sử dụng có thể khác theo flow. Không tự giả định rằng có `jti` thì token tự chống replay; muốn phát hiện replay cần có cơ chế kiểm tra trạng thái hoặc giới hạn token/credential phù hợp. Với token bearer, bất kỳ ai lấy được token còn hiệu lực đều có thể thử sử dụng nó trong phạm vi mà hệ thống nhận chấp nhận.

## 8. Ánh xạ claim thành role và quyền

Xác thực token chỉ trả lời token có đến từ issuer hợp lệ và đại diện cho workload nào. Bước phân quyền tiếp theo ánh xạ các thuộc tính đã xác minh thành role/service account với quyền cụ thể.

Một trust policy có thể biểu diễn bằng logic khái niệm:

```text
allow role_publish only when:
    token.signature_is_valid
    AND token.iss == approved_ci_issuer
    AND token.aud == registry_sts_audience
    AND token.sub == approved_release_workload_subject
    AND token.repository_id == approved_repository_id
    AND token.ref is an approved protected release ref
    AND token.workflow_identity == approved_publish_workflow
    AND token.environment == "release"
    AND token.exp is in the future

role_publish permissions:
    write only to the designated package repository
    no production deployment permissions
```

Đây là logic minh họa, không phải cú pháp IAM của nhà cung cấp. Cần triển khai điều kiện tương đương theo đúng cách provider ánh xạ claim và xử lý wildcard, kiểu dữ liệu, chuỗi hoặc danh sách. Các điều kiện quan trọng nên được thực thi tại hệ thống đích/STS, nơi job không thể tự bỏ qua bằng cách sửa script.

Tạo role riêng cho các nhiệm vụ khác nhau:

| Role | Điều kiện claim gợi ý | Quyền |
|---|---|---|
| Verify/read | Repository được phép, workflow kiểm tra, event hợp lệ | Đọc nguồn hoặc artifact; không ghi release. |
| Publish | Repository chính thức, workflow publish, protected ref, environment release và audience registry | Ghi đúng package/repository; không deploy. |
| Deploy staging | Workflow triển khai staging, environment staging và artifact đã phát hành | Deploy vào tài nguyên staging cụ thể. |
| Deploy production | Workflow production, environment được bảo vệ, ref/release hợp lệ và phê duyệt bắt buộc | Deploy đúng dịch vụ production; không quản trị toàn bộ tài khoản. |

Không dùng một role chung rồi dựa vào script để tự giới hạn hành động. Nếu credential có quyền rộng, mã trong job có thể bỏ qua kiểm tra nội bộ và gọi API trực tiếp. Quyền phải được giới hạn ở provider.

## 9. Ví dụ trust policy giả lập

Ví dụ sau minh họa các điều kiện cần có khi một job phát hành yêu cầu role ghi registry. Tên trường chỉ mang tính mô tả; cần thay bằng claim và cú pháp thực tế của nền tảng CI cùng nhà cung cấp cloud.

```yaml
federation:
  issuer: "https://ci.example.invalid/oidc"
  audience: "registry-publish-service"
  subject: "repository:team/service:workflow:release:environment:release"
  conditions:
    repository_id: "repo-id-approved"
    ref_type: "tag"
    ref_pattern: "v*"
    workflow_identity: "release-workflow"
    event_type: "release"
    environment: "release"

role:
  name: service-package-publisher
  permissions:
    - action: package:write
      resource: registry/team/service
```

Trong ví dụ, token cần đến từ issuer và audience đã đăng ký, có subject đúng, đồng thời đáp ứng các điều kiện bổ sung về repository, ref, workflow, event và environment. Role chỉ có quyền ghi package đã chỉ định. Trong thực tế, không phải issuer nào cũng cung cấp các claim với tên hoặc cấu trúc như ví dụ; phải kiểm tra token mẫu và tài liệu chính thức. Pattern `v*` cũng cần được giới hạn theo quy tắc tag thực tế, tránh chấp nhận tag thử nghiệm hoặc tên giả mạo.

## 10. Các lỗi cấu hình thường gặp

### Chấp nhận issuer quá rộng hoặc không xác minh chữ ký

Nếu hệ thống chỉ đọc payload và tin `iss`, một token giả có thể tự khai báo issuer mong muốn. Cần xác minh chữ ký bằng JWKS của issuer đã đăng ký và kiểm tra claim sau khi xác minh. Không lấy khóa từ nguồn do token không đáng tin chỉ định.

### Dùng audience chung cho nhiều dịch vụ

Audience quá tổng quát làm giảm khả năng phân biệt token dành cho registry, cloud API hoặc môi trường khác. Dùng audience cụ thể và kiểm tra chính xác ở phía nhận; kết hợp với subject và role policy.

### Subject wildcard quá rộng

Trust policy cho phép toàn bộ repository hoặc mọi workflow trong tổ chức có thể cấp role cho job kiểm tra hoặc nhánh chưa được review. Thu hẹp subject, thêm repository/workflow/ref/environment conditions và dùng ID bất biến khi có thể.

### Chỉ kiểm tra branch mà không kiểm tra workflow

Một workflow khác trong cùng branch có thể yêu cầu token nếu policy chỉ giới hạn ref. Với quyền publish, cần ràng buộc workflow identity hoặc môi trường và bảo vệ file workflow khỏi thay đổi trái phép.

### Tin claim do job tự cung cấp

Giá trị từ input, output hoặc biến môi trường không phải claim đã được issuer ký. Không cho job tự khai báo repository, environment hoặc release status để thỏa mãn trust policy. Chỉ dùng claim do issuer phát hành và xác minh.

### Dùng token cho sai mục đích hoặc lưu token lâu dài

Token OIDC là bearer credential. Không ghi token vào log, artifact, cache hoặc workspace dùng chung. Yêu cầu audience cần thiết, đổi token ngay trước hành động, giữ thời hạn ngắn và không chuyển token giữa job.

### Không cập nhật policy khi workflow thay đổi

Khi đổi tên workflow, chuyển repository, thay ref hoặc chuyển sang environment mới, trust policy cũ có thể không còn đúng. Tránh khắc phục bằng cách mở wildcard toàn tổ chức; cập nhật điều kiện có review, thử nghiệm và audit.

## 11. Quy trình kiểm chứng trust policy

Thực hiện kiểm tra ở môi trường thử nghiệm trước khi cấp quyền phát hành:

1. **Lấy token mẫu cho từng ngữ cảnh.** Tạo token từ job verify, publish, staging, production và pull request/fork nếu nền tảng hỗ trợ. Không đưa token thô vào log hoặc tài liệu; chỉ trích xuất claims đã được xác minh trong môi trường an toàn.
2. **Xác minh issuer và metadata.** Kiểm tra issuer, discovery document, JWKS, chữ ký, `kid`, thuật toán và cơ chế xoay khóa.
3. **Kiểm tra audience.** Xác nhận token có đúng audience cho dịch vụ nhận; thử token có audience khác và nhiều audience nếu có.
4. **Đối chiếu subject.** Ghi lại cấu trúc `sub` cho từng event/ref/environment; xác định trường nào thay đổi khi chuyển từ pull request sang release.
5. **Xác minh claim bổ sung.** Kiểm tra repository ID, workflow identity, ref, event, environment và các claim được policy sử dụng có thực sự do issuer phát hành.
6. **Kiểm tra role mapping.** Xác nhận từng tổ hợp claim chỉ nhận role cần thiết; job verify không thể đổi sang role publish hoặc production.
7. **Thử trường hợp bị từ chối.** Dùng issuer sai, audience sai, subject khác, ref không được phép, workflow khác, token hết hạn và claim thiếu để xác minh STS từ chối.
8. **Kiểm tra audit.** Xác nhận log ghi được subject/role đã ánh xạ, thời gian, resource và quyết định mà không lưu token bí mật.
9. **Rà soát định kỳ.** Kiểm tra wildcard, repository không còn tồn tại, workflow đổi tên, role dư quyền và trust relationship không còn chủ sở hữu.

Không chỉ kiểm tra đường thành công. Một trust policy chỉ có giá trị khi các workload ngoài phạm vi bị từ chối một cách nhất quán.

## 12. Kiểm thử âm tính và tình huống biên

| Tình huống | Kết quả mong đợi |
|---|---|
| Token có `iss` khác issuer đã đăng ký | Từ chối trước khi cấp credential. |
| Chữ ký không hợp lệ hoặc `kid` không có trong JWKS | Từ chối; không tin payload đã giải mã. |
| `aud` không khớp dịch vụ đích | Từ chối token. |
| `sub` thuộc repository/workflow khác | Từ chối role publish/deploy. |
| Token đến từ pull request/fork không được phép | Không cấp role đặc quyền. |
| Ref không phải protected branch/tag được chấp nhận | Từ chối role publish. |
| Environment không đúng hoặc chưa qua approval | Không cấp role production. |
| Token hết hạn hoặc chưa tới `nbf` | Từ chối token. |
| Claim bắt buộc bị thiếu hoặc sai kiểu | Từ chối theo nguyên tắc fail-closed. |
| Token có nhiều audience ngoài dự kiến | Từ chối hoặc xử lý theo quy tắc rõ ràng của provider; không tự chọn audience thuận tiện. |
| Workflow khác trong cùng repository yêu cầu role publish | Từ chối nếu workflow identity không nằm trong allowlist. |
| Repository đổi tên/chuyển owner | Xác minh lại ID và trust policy trước khi cho phép. |
| Token bị dùng lại ngoài ngữ cảnh hoặc thời gian | Từ chối khi hết hạn/không đúng audience; giám sát replay theo khả năng của hệ thống. |

## 13. Audit và vận hành an toàn

Để điều tra một lần cấp credential, cần liên kết sự kiện CI với identity provider và tài nguyên đích. Các trường nên lưu gồm:

- Repository/organization ID, workflow identity, event, ref và commit SHA.
- Issuer, subject, audience và các claim chính sách đã sử dụng; chỉ lưu phần cần thiết, không lưu JWT thô.
- Token issue time, expiry, `jti` nếu có và kết quả xác thực.
- Trust policy/role version, điều kiện khớp và quyền được cấp.
- Job/run ID, runner identity, actor và environment.
- API/resource được truy cập, thao tác, digest artifact và kết quả.
- Sự kiện từ chối, thu hồi, thay đổi trust policy và ngoại lệ được phê duyệt.

Không ghi raw OIDC token vào console log, artifact hoặc ticket vì token có thể còn hiệu lực và là bearer credential. Khi cần điều tra, dùng audit log của issuer/STS và ghi lại claim đã xác minh theo chính sách bảo vệ dữ liệu. Cần cảnh báo khi subject bất thường yêu cầu role publish, audience sai lặp lại, một workflow mới xuất hiện trong trust relationship hoặc production role được dùng ngoài cửa sổ triển khai dự kiến.

## 14. Checklist triển khai

- [ ] Issuer được đăng ký chính xác; chữ ký token được xác minh bằng khóa của issuer tin cậy.
- [ ] Discovery/JWKS được lấy từ endpoint chính thức qua TLS và có quy trình xoay khóa.
- [ ] Audience cụ thể cho dịch vụ đích và được so khớp đúng quy tắc.
- [ ] Subject giới hạn đúng repository, workflow, ref hoặc environment cần thiết.
- [ ] Claim bổ sung chỉ được tin khi do issuer phát hành và đã xác minh chữ ký.
- [ ] Trust policy không dùng wildcard rộng hoặc chỉ dựa vào actor/branch name.
- [ ] Các claim thời gian `exp`, `nbf`, `iat` được kiểm tra; `jti` được dùng đúng khả năng của hệ thống.
- [ ] Role mapping thực thi tại STS/provider và chỉ cấp quyền tối thiểu cho tài nguyên cụ thể.
- [ ] Verify, publish, staging và production có trust relationship/role phù hợp, tách biệt.
- [ ] Token ngắn hạn, đúng audience và không được ghi vào log, cache, workspace hoặc artifact.
- [ ] Đã thử token sai issuer, audience, subject, ref, workflow, environment, chữ ký và thời hạn; hệ thống từ chối.
- [ ] Audit ghi được quyết định xác thực, role, resource và hành động mà không lưu token thô.
- [ ] Có chủ sở hữu và quy trình review khi repository, workflow, ref, environment hoặc trust policy thay đổi.

Issuer xác định nguồn phát hành, audience ràng buộc token với dịch vụ nhận, subject xác định workload và các claim bổ sung mô tả ngữ cảnh để policy giới hạn quyền. Khi các trường này được xác minh bằng chữ ký hợp lệ và ánh xạ thành role tối thiểu tại hệ thống đích, pipeline có thể sử dụng danh tính ngắn hạn mà không phải lưu khóa dài hạn hoặc trao quyền phát hành cho mọi job.
