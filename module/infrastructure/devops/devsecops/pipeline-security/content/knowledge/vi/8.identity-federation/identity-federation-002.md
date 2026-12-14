# Phân biệt token nhận dạng với quyền thao tác trên hệ thống đích

Trong pipeline CI/CD, một job có thể cần truy cập registry, kho artifact, secret manager hoặc cloud để xây dựng và triển khai phần mềm. Các nền tảng hiện đại thường dùng liên kết danh tính (identity federation) để job chứng minh nó đến từ một repository, workflow, nhánh hoặc môi trường cụ thể rồi nhận credential ngắn hạn. Cơ chế này giúp giảm việc lưu khóa truy cập dài hạn trong cấu hình pipeline, nhưng chỉ an toàn khi phân biệt rõ token dùng để nhận dạng với quyền thao tác mà hệ thống đích cấp.

Token có thể chứng minh một issuer đã xác nhận một danh tính và một số thuộc tính của phiên chạy. Điều đó chưa tự động cho phép job đọc registry, tạo release hay triển khai production. Hệ thống đích cần xác minh token theo chính sách tin cậy, ánh xạ danh tính đã xác thực sang principal hoặc role, rồi áp dụng chính sách quyền trên tài nguyên và hành động cụ thể. Nếu gộp các bước này thành một quyết định “token hợp lệ nên được phép làm mọi việc”, một job bị xâm nhập có thể sử dụng danh tính hợp lệ để vượt quá nhiệm vụ dự kiến.

## 1. Nhận dạng và phân quyền trả lời hai câu hỏi khác nhau

Nhận dạng (authentication) trả lời: **ai hoặc workload nào đang yêu cầu truy cập?** Phân quyền (authorization) trả lời: **danh tính đó được phép thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào?** Hai bước liên quan nhưng không thay thế cho nhau.

Trong một pipeline, token nhận dạng có thể mang các thuộc tính như issuer, subject, audience, repository, workflow, ref, environment và thời hạn. Những thuộc tính đó giúp hệ thống đích xác định nguồn của yêu cầu. Sau khi xác minh token, hệ thống đích vẫn phải quyết định danh tính tương ứng có được phép thực hiện thao tác hay không.

Ví dụ, một token hợp lệ có thể chứng minh yêu cầu đến từ workflow `release.yml` trong repository đã được phê duyệt. Hệ thống đích có thể ánh xạ workflow đó thành principal `release-builder`. Principal này được phép ghi package vào registry phát hành của một dự án, nhưng không được sửa IAM policy, đọc dữ liệu production hoặc triển khai sang mọi môi trường. Việc token xác thực thành công chỉ hoàn tất bước nhận dạng và ánh xạ danh tính; quyền cụ thể vẫn do policy của hệ thống đích quyết định.

| Khái niệm | Câu hỏi được trả lời | Ví dụ trong CI/CD |
|---|---|---|
| Authentication | Yêu cầu đến từ ai hoặc workload nào? | Token xác nhận job thuộc repository và workflow đã định |
| Federation trust | Issuer và loại danh tính nào được chấp nhận? | Cloud chấp nhận token từ issuer CI đã cấu hình với audience phù hợp |
| Principal mapping | Danh tính đã xác thực tương ứng với principal nào? | Claims được ánh xạ thành role `artifact-publisher` |
| Authorization | Principal được làm gì trên tài nguyên nào? | Role được ghi image vào một repository cụ thể |
| Resource policy | Tài nguyên đích chấp nhận principal nào và điều kiện nào? | Registry chỉ cho role phát hành ghi vào namespace được bảo vệ |
| Audit | Ai đã yêu cầu, dùng danh tính nào và thao tác gì đã diễn ra? | Log liên kết run ID, subject, role, artifact digest và hành động API |

Không nên coi việc một người dùng hoặc workflow có thể nhận token là bằng chứng rằng họ được phép thực hiện mọi thao tác bằng token đó. Cũng không nên coi một policy quyền hẹp là đủ nếu trust policy cho phép bất kỳ repository hoặc workflow nào nhận principal có quyền ấy.

## 2. Phân biệt các loại token thường gặp

Từ “token” thường được dùng chung cho nhiều loại credential. Cần xác định mục đích và bên nhận của từng loại trước khi cấp hoặc truyền token giữa các job.

| Loại token/credential | Mục đích chính | Điều cần xác minh |
|---|---|---|
| OIDC ID token | Assertion xác nhận danh tính và claims cho một relying party | Issuer, chữ ký, audience, subject, thời hạn và claims theo trust policy |
| OAuth access token | Cho phép client gọi một resource server/API trong phạm vi được cấp | Audience/resource, scope hoặc quyền được biểu diễn, thời hạn và policy phía API |
| Token liên kết danh tính từ CI | Chứng minh ngữ cảnh job để đổi lấy credential ở hệ thống đích | Nguồn phát hành, repository, workflow, ref, event, environment và điều kiện exchange |
| Credential tạm thời của cloud/STS | Truy cập tài nguyên bằng role hoặc principal đã được cấp | Principal, policy hiệu lực, session context, thời hạn và khả năng thu hồi |
| API key hoặc credential dài hạn | Xác thực một ứng dụng hoặc tài khoản kỹ thuật | Chủ sở hữu, quyền gắn với key, nơi lưu, vòng đời, xoay vòng và thu hồi |

OIDC ID token và OAuth access token không thể dùng thay thế cho nhau chỉ vì cả hai có thể được mã hóa dưới dạng JWT. ID token được phát hành để một bên nhận xác thực danh tính của chủ thể trong ngữ cảnh audience cụ thể. Access token được phát hành để resource server chấp nhận yêu cầu API. Một API không nên chấp nhận ID token chỉ vì token có chữ ký hợp lệ; nó phải kiểm tra đúng loại token và audience mà API yêu cầu.

Access token có thể là chuỗi opaque hoặc JWT. Với token opaque, resource server thường cần introspection hoặc cơ chế xác minh được nhà cung cấp quy định. Với JWT, resource server có thể kiểm tra chữ ký và claims cục bộ, nhưng vẫn cần xác minh issuer, audience, thời hạn và chính sách quyền. Định dạng JWT tự nó không chứng minh token đáng tin hoặc cho phép thao tác.

Một token có thể chứa claim `scope` hoặc `roles`, nhưng ý nghĩa của các claim phụ thuộc hợp đồng giữa issuer và resource server. Không được tự diễn giải một claim tùy ý thành quyền truy cập. Hệ thống đích phải có chính sách rõ ràng về cách claims được dùng để quyết định quyền.

## 3. Các thành phần trong một luồng liên kết danh tính

Identity federation cho phép một hệ thống tin cậy danh tính do hệ thống khác phát hành mà không cần lưu credential dài hạn của hệ thống đích trong pipeline. Trong CI/CD, issuer thường là nền tảng CI; relying party hoặc security token service (STS) thuộc cloud hay dịch vụ đích.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant Issuer as CI OIDC issuer
    participant STS as Federation / STS
    participant IAM as IAM và resource policy
    participant API as Registry hoặc cloud API
    Job->>Issuer: Yêu cầu ID token cho audience cụ thể
    Issuer-->>Job: Token có subject và claims của job
    Job->>STS: Gửi token để đổi credential
    STS->>STS: Xác minh issuer, chữ ký, audience, thời hạn và claims
    STS->>IAM: Ánh xạ subject thành principal/role theo trust policy
    IAM-->>STS: Xác định quyền phiên và điều kiện tài nguyên
    STS-->>Job: Credential tạm thời cho principal đã xác thực
    Job->>API: Gọi API bằng credential tạm thời
    API->>IAM: Kiểm tra quyền trên hành động và tài nguyên
    IAM-->>API: Cho phép hoặc từ chối
    API-->>Job: Kết quả thao tác
```

Luồng này có các quyết định độc lập:

1. **Issuer phát hành token:** issuer chỉ cấp token cho job đáp ứng điều kiện của nền tảng CI.
2. **Relying party xác minh token:** STS kiểm tra token được phát hành bởi issuer tin cậy và token dành cho đúng audience.
3. **Trust policy chấp nhận danh tính:** claims được đối chiếu với điều kiện như repository, workflow, ref hoặc environment.
4. **Principal được xác định:** danh tính đã xác thực được ánh xạ thành role hoặc service principal.
5. **Permission policy quyết định quyền:** policy xác định hành động, tài nguyên và điều kiện được phép.
6. **Resource server thực thi kiểm tra:** API hoặc dịch vụ đích áp dụng quyền hiệu lực trước khi thực hiện thao tác.

Một số nền tảng gộp nhiều bước vào cùng một dịch vụ hoặc gọi chúng bằng tên khác. Tuy vậy, về mặt thiết kế cần giữ ranh giới giữa việc chấp nhận danh tính và việc cấp quyền thao tác.

## 4. Claims nhận dạng không phải danh sách quyền mặc định

Claims là các thuộc tính được issuer đưa vào token. Chúng mô tả chủ thể hoặc ngữ cảnh phát hành token; không phải mọi claim đều là quyền. Một số claim thường gặp:

| Claim | Ý nghĩa khái quát | Cách dùng trong federation |
|---|---|---|
| `iss` | Issuer phát hành token | Chỉ chấp nhận issuer đã cấu hình và xác minh metadata/khóa đúng nguồn |
| `sub` | Subject, tức chủ thể mà token nói đến | Ánh xạ danh tính job hoặc workload theo định dạng subject của nền tảng |
| `aud` | Audience, bên nhận dự kiến của token | Chặn việc dùng token được cấp cho một dịch vụ ở dịch vụ khác |
| `exp` | Thời điểm hết hạn | Từ chối token đã hết hạn |
| `iat` | Thời điểm token được phát hành | Kiểm tra token mới và áp dụng giới hạn thời gian hợp lý |
| `nbf` | Thời điểm token bắt đầu có hiệu lực nếu có | Không chấp nhận token trước thời điểm hiệu lực |
| `repository` | Repository nguồn nếu issuer cung cấp | Giới hạn workload được phép liên kết danh tính |
| `ref` | Nhánh, tag hoặc ref nguồn | Ràng buộc quyền với ref được bảo vệ hoặc release ref |
| `workflow` hoặc workflow reference | Workflow thực thi nếu issuer cung cấp | Chỉ cho phép workflow đã được phê duyệt nhận principal nhạy cảm |
| `environment` | Môi trường job gắn với token nếu issuer cung cấp | Ràng buộc danh tính triển khai vào môi trường đã bảo vệ |
| `event_name` | Loại sự kiện kích hoạt nếu issuer cung cấp | Phân biệt pull request, push, release hoặc trigger khác |

Tên claim, kiểu dữ liệu và ngữ nghĩa có thể khác theo issuer. Một hệ thống không được giả định rằng claim có tên giống nhau giữa các nhà cung cấp mang cùng ý nghĩa. Cần xem tài liệu của issuer, token mẫu trong môi trường an toàn và chính sách xác minh ở relying party.

Các claim như `repository` hay `ref` giúp nhận dạng ngữ cảnh. Chúng không tự cấp quyền ghi registry. Quyền ghi chỉ xuất hiện khi trust policy chấp nhận danh tính, principal được ánh xạ và permission policy cho phép hành động đó trên tài nguyên cụ thể.

## 5. Audience ràng buộc token với đúng bên nhận

Audience xác định bên nhận dự kiến của token. Đây là một kiểm tra quan trọng để tránh token phát hành cho một dịch vụ bị sử dụng ở dịch vụ khác. Ví dụ, token dành cho cloud STS không nên được chấp nhận như token gọi API quản lý source code, trừ khi issuer và hai bên đã định nghĩa rõ mục đích đó.

Relying party cần kiểm tra `aud` đúng với giá trị đã cấu hình, không chỉ kiểm tra claim có tồn tại. Nếu chấp nhận nhiều audience, danh sách phải được giới hạn và mỗi audience cần có mục đích rõ. Không dùng audience chung chung như `api` cho nhiều hệ thống có quyền khác nhau nếu điều đó khiến token có thể bị chuyển sang dịch vụ khác.

Audience không phải scope. Audience trả lời token dành cho bên nào; scope hoặc quyền trả lời token/client được phép làm gì trong hợp đồng API. Một token có audience đúng vẫn có thể không có quyền cần thiết, và một token có scope rộng vẫn phải bị từ chối nếu audience không phù hợp.

## 6. Trust policy và permission policy phải được thiết kế riêng

Trust policy quyết định **ai được phép nhận hoặc sử dụng một danh tính/role**. Permission policy quyết định **principal đã nhận danh tính đó được phép thao tác gì**. Hai chính sách phải phối hợp, nhưng giải quyết hai lớp rủi ro khác nhau.

Ví dụ, trust policy có thể chỉ cho phép token từ một issuer CI, repository `team/service-api`, workflow phát hành đã phê duyệt và ref release được bảo vệ nhận role `release-publisher`. Permission policy của role đó chỉ cho phép ghi image vào registry `prod/service-api` và đọc metadata của artifact. Role không có quyền xóa repository, thay đổi policy IAM hoặc truy cập cluster production.

| Chính sách | Kiểm soát | Câu hỏi khi review |
|---|---|---|
| Trust policy | Issuer, audience, subject, claims, điều kiện exchange | Workflow/repository nào có thể nhận principal này? |
| Principal mapping | Claims nào ánh xạ sang role/service identity | Hai workload khác nhau có vô tình dùng chung principal không? |
| Permission policy | Hành động, tài nguyên, điều kiện và phạm vi phiên | Principal có thể làm gì sau khi nhận credential? |
| Resource policy | Quyền được cấp hoặc từ chối tại chính tài nguyên | Tài nguyên có chấp nhận principal ngoài dự kiến không? |
| Boundary/organization policy | Giới hạn tối đa hoặc quy tắc áp dụng trên nhiều tài khoản | Có lớp chính sách nào giới hạn quyền hiệu lực không? |

Không nên sửa trust policy để giải quyết một yêu cầu về quyền thao tác, hoặc mở rộng permission policy để cho một workflow mới được phép liên kết danh tính. Nếu một workflow mới cần nhận role, cập nhật trust policy theo điều kiện cụ thể. Nếu workflow đã được phép nhận role nhưng cần thêm một thao tác, thay đổi permission policy theo tài nguyên và hành động cần thiết.

## 7. Xây dựng trust policy đủ hẹp cho workload CI

Trust policy quá rộng có thể cho phép nhiều repository hoặc workflow nhận cùng role. Một điều kiện như “issuer thuộc tổ chức của tôi” thường chưa đủ nếu nhiều project có mức tin cậy khác nhau. Tương tự, subject có wildcard rộng có thể vô tình chấp nhận pull request hoặc nhánh thử nghiệm.

Khi thiết kế trust policy, cân nhắc các thuộc tính mà issuer thực sự bảo đảm:

- Issuer chính xác và khóa ký được quản lý qua metadata/JWKS tin cậy.
- Audience dành riêng cho dịch vụ nhận token.
- Subject hoặc repository ID để xác định đúng workload/repository.
- Workflow reference hoặc workflow identity nếu nền tảng cung cấp.
- Ref được bảo vệ hoặc tag release theo quy tắc đã kiểm soát.
- Environment đã được bảo vệ nếu token gắn với môi trường.
- Event type khi cần phân biệt mã từ pull request với mã đã hợp nhất.
- Thời hạn token và điều kiện phiên phù hợp với nhiệm vụ.

Không dựa vào tên repository hoặc tên nhánh nếu có định danh ổn định hơn. Tên có thể đổi, tái sử dụng hoặc có ký tự gây nhầm lẫn; repository ID hoặc subject được issuer đảm bảo có thể phù hợp hơn. Tuy nhiên, không phải mọi issuer cung cấp ID hoặc workflow claim giống nhau, nên phải dựa vào hợp đồng thực tế.

Ví dụ logic trust policy:

```text
ACCEPT_FEDERATED_IDENTITY when:
  issuer       == approved_ci_issuer
  audience     == cloud_sts_audience
  repository   == team/service-api
  workflow     == .ci/workflows/release.yml
  ref          == refs/tags/release-approved-pattern
  environment  == production
```

Đây là pseudocode mô tả điều kiện, không phải cú pháp policy của một nhà cung cấp. Điều kiện `ref` cần được triển khai bằng mẫu chính xác và cơ chế bảo vệ tag tương ứng; chỉ khớp tiền tố tên tag mà không bảo vệ quyền tạo tag là chưa đủ. Nếu nền tảng không phát hành claim workflow hoặc environment, cần dùng cơ chế thay thế đã được nhà cung cấp hỗ trợ, không tự tạo claim từ dữ liệu người dùng.

## 8. Quyền hiệu lực trên hệ thống đích

Sau khi federation chấp nhận token, hệ thống đích thường tạo một principal hoặc session. Quyền hiệu lực có thể là kết quả kết hợp nhiều lớp policy: quyền gắn với role, policy của tài nguyên, điều kiện session, boundary, organization policy và các quy tắc từ chối. Vì vậy, việc nhìn thấy một role trong cấu hình chưa đủ để biết chính xác quyền thực tế.

Khi đánh giá quyền, hãy xác định:

1. Principal hoặc role nào được tạo từ token?
2. Session có gắn thời hạn, session tag hoặc điều kiện nào không?
3. Permission policy cho phép hành động API nào?
4. Tài nguyên nào nằm trong phạm vi, theo ARN/ID/namespace cụ thể nào?
5. Resource policy có cấp thêm hoặc từ chối quyền không?
6. Organization policy, permission boundary hoặc quy tắc deny nào giới hạn quyền?
7. API đích còn kiểm tra trạng thái tài nguyên, môi trường hoặc phê duyệt nào khác không?

Nên tránh quyền wildcard trên hành động và tài nguyên cho role dùng trong pipeline. Ví dụ, job xuất bản image thường chỉ cần quyền ghi vào một repository hoặc namespace cụ thể. Nó không cần quyền quản trị toàn registry. Job triển khai một dịch vụ chỉ nên có quyền cập nhật tài nguyên của dịch vụ đó trong môi trường được chỉ định.

## 9. Access token có scope vẫn cần kiểm tra quyền phía resource server

Trong OAuth, scope thường mô tả phạm vi truy cập mà client được cấp trong một API hoặc nhóm API. Ví dụ, scope `packages:write` có thể cho phép client yêu cầu thao tác ghi package. Tuy nhiên, scope không nhất thiết xác định package nào, project nào hoặc môi trường nào được ghi. Resource server có thể cần kiểm tra thêm principal, tenant, repository, ownership, resource policy và trạng thái nghiệp vụ.

Một số hệ thống dùng role hoặc permission claim thay cho scope; một số hệ thống kết hợp cả hai. Dù cách biểu diễn nào, resource server phải thực thi chính sách có ý nghĩa đối với tài nguyên cụ thể. Không nên cho rằng token có scope `deploy` nghĩa là có thể triển khai mọi ứng dụng và mọi môi trường.

Ví dụ, một access token có scope `artifact:write` có thể cho phép gọi endpoint upload. API vẫn cần xác định token thuộc project nào, package namespace nào và người gọi có quyền ghi package đó hay không. Nếu token chỉ được cấp để ghi artifact staging, API không được suy rộng quyền sang registry production.

## 10. Đổi token liên kết thành credential ngắn hạn

Một mô hình thường gặp là job nhận OIDC token từ CI rồi trao token đó cho STS hoặc dịch vụ federation để đổi lấy credential ngắn hạn. Credential trả về đại diện cho role hoặc principal mà trust policy đã chấp nhận. Job sử dụng credential này để gọi API đích.

Credential ngắn hạn giảm thời gian một token bị đánh cắp có thể bị sử dụng, nhưng không làm cho credential trở nên vô hại. Nếu role có quyền quản trị rộng, kẻ tấn công có thể gây tác động lớn trong thời hạn credential còn hiệu lực. Do đó cần kết hợp thời hạn ngắn, quyền hẹp, runner cô lập, bảo vệ token và giám sát hành động.

Một số nguyên tắc vận hành:

- Yêu cầu token ngay trước thao tác cần thiết, không lấy sớm rồi lưu trong workspace.
- Chỉ yêu cầu audience mà dịch vụ đích cần.
- Không ghi token hoặc credential tạm thời vào log, artifact, cache hay file cấu hình có thể được chia sẻ.
- Giữ credential trong bộ nhớ hoặc cơ chế secret tạm thời của runner nếu có thể.
- Chọn thời hạn session ngắn nhất mà tác vụ cần và phù hợp giới hạn của nhà cung cấp.
- Không chuyển credential từ producer sang consumer; mỗi job tự nhận danh tính riêng.
- Thu hồi hoặc vô hiệu hóa phiên khi có cơ chế hỗ trợ và khi phát hiện sự cố.
- Không coi hết hạn là biện pháp thay thế cho quyền tối thiểu và phát hiện lạm dụng.

## 11. Không nhầm token hợp lệ với hành động được phê duyệt

Token thường chứng minh một workload hoặc phiên đăng nhập. Nó không thay thế phê duyệt của con người hoặc điều kiện phát hành. Một workflow có thể nhận token hợp lệ nhưng vẫn không được phép triển khai production nếu security gate chưa đạt hoặc môi trường chưa được phê duyệt.

Ví dụ, token OIDC có thể chứng minh job đang chạy trong workflow release trên ref được bảo vệ. Tuy nhiên, chính sách triển khai vẫn cần kiểm tra artifact digest đã được quét, chữ ký và provenance hợp lệ, thay đổi đã được phê duyệt, và approver có thẩm quyền đã chấp thuận môi trường production. Phê duyệt cần gắn với artifact hoặc release cụ thể để tránh việc job đổi artifact sau khi được duyệt.

Tách các khái niệm sau trong thiết kế:

- **Danh tính:** workload nào đang yêu cầu thao tác?
- **Quyền:** workload đó có thể gọi API nào trên tài nguyên nào?
- **Điều kiện:** trạng thái nhánh, artifact, gate và môi trường có đáp ứng policy không?
- **Phê duyệt:** ai đã chấp thuận hành động nhạy cảm và chấp thuận đối tượng nào?

Không dùng một claim như `environment=production` làm bằng chứng duy nhất rằng con người đã phê duyệt triển khai. Claim đó có thể cho biết job gắn với environment theo issuer, còn việc phê duyệt cần được thực thi bởi cơ chế bảo vệ môi trường hoặc hệ thống phê duyệt độc lập.

## 12. Các lỗi cấu hình phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chấp nhận mọi subject từ issuer CI | Nhiều repository hoặc workflow có thể nhận role | Giới hạn subject/repository/workflow/ref theo workload được phép |
| Bỏ qua audience | Token phát hành cho dịch vụ khác có thể bị dùng nhầm | Kiểm tra audience chính xác ở relying party |
| Dùng wildcard quá rộng trong trust policy | Nhánh thử nghiệm hoặc pull request có thể nhận principal nhạy cảm | Dùng điều kiện cụ thể và kiểm thử các trường hợp không được phép |
| Dùng actor làm điều kiện duy nhất | Người tạo sự kiện có thể khác mã và workflow đang thực thi | Ràng buộc source, workflow, ref và environment; actor chỉ là tín hiệu bổ sung |
| Trust policy và permission policy bị gộp | Khó xác định ai được nhận role và role làm được gì | Tách quyền nhận dạng khỏi quyền thao tác |
| Role có quyền `*` trên tài nguyên rộng | Token hợp lệ bị lạm dụng gây tác động lớn | Giới hạn action và resource, dùng boundary/deny khi phù hợp |
| Dùng ID token gọi API trực tiếp | API nhận sai loại token hoặc audience | Dùng access token/credential đúng mục đích và resource server đã định |
| Chia sẻ token giữa job | Job có mức tin cậy thấp có thể lấy credential của job đặc quyền | Mỗi job tự nhận credential riêng theo trust policy |
| Credential dài hạn nằm trong secret CI | Rò rỉ có thể tồn tại lâu và khó truy nguyên | Dùng federation và credential ngắn hạn khi khả thi |
| Cho rằng token hết hạn là đủ an toàn | Quyền quá rộng vẫn gây thiệt hại trong thời gian hiệu lực | Kết hợp quyền hẹp, thời hạn ngắn, giám sát và thu hồi |

## 13. Ví dụ thiết kế: job build và job deploy dùng hai principal khác nhau

Một pipeline có thể tách danh tính build và danh tính deploy. Job build chạy trên commit đã được chấp nhận, đọc mã và dependency, tạo artifact, SBOM và provenance rồi ghi vào registry build. Job deploy chỉ đọc artifact đã xác minh và nhận principal có quyền triển khai một ứng dụng vào một môi trường cụ thể.

```yaml
jobs:
  build:
    identity: ci-build-federation
    token_audience: build-registry
    trust_conditions:
      repository: team/service-api
      workflow: .ci/workflows/build.yml
      ref: protected-branch
    permissions:
      source: read
      registry: write:team/service-api-build
    steps:
      - checkout_verified_commit
      - build_artifact
      - generate_sbom_and_provenance
      - publish_immutable_digest

  deploy:
    identity: ci-production-deploy-federation
    token_audience: production-deployer
    trust_conditions:
      repository: team/service-api
      workflow: .ci/workflows/release.yml
      ref: protected-release-tag
      environment: production
    permissions:
      registry: read:team/service-api-release
      deploy: update:production/service-api
    approval: required
    steps:
      - verify_artifact_signature_and_provenance
      - evaluate_security_gate
      - obtain_short_lived_deploy_credential
      - deploy_exact_approved_digest
      - record_deployment_evidence
```

Đây là pseudocode độc lập nền tảng, không phải cấu hình có thể chạy nguyên trạng. Trust condition phải được triển khai bằng claims thực tế mà issuer phát hành và cơ chế của cloud/provider. Các quyền trong ví dụ cũng cần được ánh xạ thành action và resource cụ thể của hệ thống đích.

Hai principal giúp giảm tác động nếu job build bị xâm nhập: danh tính build không có quyền triển khai production. Danh tính deploy có quyền riêng và chỉ được cấp khi workflow, ref và environment phù hợp. Việc phê duyệt cùng xác minh artifact vẫn được thực hiện trước thao tác triển khai.

## 14. Kiểm tra token và chẩn đoán lỗi truy cập

Khi một yêu cầu federation hoặc API bị từ chối, cần phân biệt lỗi nhận dạng với lỗi phân quyền. Điều này giúp xử lý đúng lớp cấu hình và tránh mở rộng quyền một cách không cần thiết.

| Kết quả thường gặp | Lớp cần kiểm tra | Ví dụ nguyên nhân |
|---|---|---|
| Token không được phát hành | CI issuer hoặc quyền yêu cầu token | Job chưa được phép yêu cầu OIDC token hoặc cấu hình workflow không đúng |
| STS từ chối token | Xác minh token và trust policy | Issuer/audience/subject không khớp, chữ ký hoặc thời hạn không hợp lệ |
| Exchange thành công nhưng API trả 403 | Permission/resource policy | Role không có action cần thiết hoặc resource policy từ chối |
| API trả 401 | Xác thực tại resource server | Access token sai audience, hết hạn, sai issuer hoặc credential không hợp lệ |
| Chỉ một tài nguyên bị từ chối | Phạm vi resource và điều kiện policy | Role được phép ghi namespace build nhưng không được ghi namespace release |
| Chạy ở nhánh khác thì thành công | Claims và trust condition theo ref/event | Policy chỉ chấp nhận nhánh được bảo vệ hoặc workflow release |

Không nên khắc phục lỗi 403 bằng cách cấp `Administrator` hoặc wildcard toàn tài khoản. Trước hết xác định API, action và resource cụ thể bị từ chối; sau đó xem policy đánh giá và điều kiện nào không khớp. Với lỗi STS, kiểm tra token claims trong môi trường an toàn, audience và subject format; không in token đầy đủ hoặc gửi token lên dịch vụ giải mã công khai.

Token JWT chỉ được giải mã payload không có nghĩa chữ ký đã được xác minh. Công cụ hiển thị claims có thể giúp điều tra, nhưng quyết định tin cậy phải được thực hiện bằng thư viện hoặc dịch vụ xác minh chữ ký, issuer, audience và thời hạn. Không dùng nội dung payload đã giải mã làm căn cứ cấp quyền.

## 15. Bảo vệ token trong runner và vòng đời credential

Token liên kết danh tính thường là bearer credential: bất kỳ ai lấy được token và sử dụng trong thời hạn hiệu lực có thể thử dùng nó theo quyền được cấp. Vì vậy, job phải bảo vệ token tương tự secret, dù token được cấp tự động và có thời hạn ngắn.

Các biện pháp cần có:

- Chỉ yêu cầu token trong job cần federation; không bật quyền OIDC cho mọi job theo mặc định.
- Không đưa token vào command-line argument, log, artifact hoặc output chia sẻ.
- Tránh lưu token trong workspace hoặc cache; nếu buộc phải ghi tạm, đặt quyền file chặt và xóa an toàn sau khi dùng.
- Giới hạn network của runner và tránh thực thi mã không tin cậy trong cùng job đã nhận token.
- Không dùng chung runner giữa job có mức tin cậy khác nhau nếu có thể truy cập tiến trình hoặc filesystem của nhau.
- Giữ thời hạn token và credential ngắn, nhưng đủ cho thao tác cần thiết.
- Rà soát log phát hành/exchange và thu hồi credential hoặc vô hiệu hóa trust mapping khi nghi ngờ bị lộ.
- Kiểm tra các thư viện và action yêu cầu token; chỉ cấp quyền cho thành phần đã được review.

Không nên giả định token ngắn hạn tự động được thu hồi khi job kết thúc. Một số token hoặc credential vẫn có hiệu lực đến khi hết hạn, trừ khi nhà cung cấp hỗ trợ cơ chế thu hồi hoặc vô hiệu hóa session. Thiết kế phải dựa vào hành vi thực tế của issuer và STS.

## 16. Kiểm toán danh tính và quyền hiệu lực

Audit trail cần cho biết token được phát hành cho workload nào, được đổi thành principal nào và principal đã thực hiện hành động gì. Chỉ lưu log “OIDC login thành công” là chưa đủ để truy nguyên một lần triển khai.

Các trường nên liên kết:

- Repository ID/name, workflow identity/revision, run ID và attempt.
- Event type, ref, commit SHA và environment.
- Issuer, audience, subject hoặc định danh phiên đã xác minh; không lưu token nguyên vẹn.
- Principal/role được cấp và thời hạn session.
- Policy hoặc phiên bản cấu hình trust/permission đã áp dụng nếu hệ thống cung cấp.
- API action, resource ID, kết quả cho phép/từ chối và thời điểm.
- Artifact digest, provenance, security gate và phê duyệt liên quan.
- Actor khởi tạo và approver của thao tác nhạy cảm.

Log cần được bảo vệ khỏi sửa đổi bởi job đang được kiểm toán và được lưu ở nơi có quyền truy cập giới hạn. Không ghi bearer token, private key hoặc secret vào audit log. Khi có sự cố, dùng subject, session ID, role và run ID để nối sự kiện giữa CI, STS, IAM và dịch vụ đích.

Định kỳ rà soát cả hai phía: trust policy có còn giới hạn đúng repository/workflow không; permission policy có còn đúng hành động và tài nguyên không. Workflow cũ, repository đã lưu trữ hoặc branch không còn dùng có thể vẫn nằm trong trust condition và trở thành đường nhận danh tính không cần thiết.

## 17. Danh sách rà soát khi cấu hình identity federation

Trước khi cho một job nhận credential từ hệ thống đích, hãy xác nhận:

- [ ] Đã xác định loại token và mục đích của nó: ID token, access token hay credential tạm thời.
- [ ] Issuer được tin cậy và chữ ký được xác minh bằng khóa/metadata đúng nguồn.
- [ ] Audience khớp chính xác với relying party hoặc resource server.
- [ ] Subject và claims được kiểm tra theo hợp đồng thực tế của issuer.
- [ ] Trust policy giới hạn repository, workflow, ref, event hoặc environment theo mức rủi ro.
- [ ] Không dùng actor hoặc tên nhánh đơn lẻ làm căn cứ duy nhất để cấp principal.
- [ ] Trust policy được tách khỏi permission policy.
- [ ] Principal được ánh xạ rõ ràng và có chủ sở hữu.
- [ ] Quyền hiệu lực giới hạn theo action, resource và điều kiện; tránh wildcard không cần thiết.
- [ ] Job build, ký và deploy dùng danh tính riêng nếu mức quyền khác nhau.
- [ ] Credential có thời hạn ngắn, không được truyền qua artifact/cache/output và không xuất hiện trong log.
- [ ] Phê duyệt production và security gate được kiểm tra riêng với token nhận dạng.
- [ ] Audit liên kết run, subject, principal, API action, artifact digest và môi trường.
- [ ] Có quy trình rà soát, thu hồi và xử lý khi trust policy hoặc credential bị lộ.

## 18. Nguyên tắc áp dụng

Hãy dùng token liên kết danh tính để chứng minh nguồn và ngữ cảnh của workload, sau đó để hệ thống đích quyết định quyền thao tác theo policy riêng. Xác minh issuer, audience, subject, thời hạn và các claims mà nền tảng thực sự bảo đảm. Ánh xạ danh tính sang principal rõ ràng, rồi giới hạn principal theo hành động, tài nguyên và điều kiện cụ thể.

Token hợp lệ không đồng nghĩa mọi thao tác đều được phép; token có scope cũng không thay thế kiểm tra quyền trên tài nguyên. Tách trust policy khỏi permission policy, tách danh tính build khỏi danh tính deploy, cấp credential ngắn hạn và ghi lại chuỗi sự kiện từ job đến API đích. Cách thiết kế này giúp pipeline dùng federation mà vẫn giữ được đặc quyền tối thiểu, khả năng kiểm toán và giới hạn tác động khi một job bị xâm nhập.
