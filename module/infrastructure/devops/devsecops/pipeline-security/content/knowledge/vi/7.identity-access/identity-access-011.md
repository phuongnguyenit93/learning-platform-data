# Rà soát quyền dư thừa và quyền còn sót sau khi thay đổi nhiệm vụ

Trong module **DEVSECOPS_PIPELINE_SECURITY**, quyền truy cập thường được cấp khi một người hoặc một workload cần thực hiện công việc cụ thể. Theo thời gian, nhiệm vụ thay đổi, dự án kết thúc, nhóm được tổ chức lại, pipeline được thay thế và credential mới được tạo. Nếu quyền cũ không được thu hồi, danh tính có thể giữ nhiều quyền hơn mức cần thiết hoặc tiếp tục truy cập tài nguyên mà nó không còn chịu trách nhiệm.

Quyền dư thừa và quyền còn sót là rủi ro trực tiếp đối với chuỗi CI/CD. Một maintainer chuyển sang nhóm khác vẫn có thể giữ quyền bypass nhánh cũ; một service account tiếp tục publish package sau khi pipeline được thay thế; một deploy key cũ vẫn truy cập repository; hoặc một workload identity có trust policy quá rộng vẫn nhận credential production từ workflow không còn được phê duyệt. Rà soát quyền phải bao phủ cả con người, service account, ứng dụng tích hợp và danh tính workload, đồng thời kiểm tra quyền hiệu lực qua nhóm, policy kế thừa và credential đang hoạt động.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt quyền dư thừa, quyền lỗi thời, danh tính mồ côi và quyền kế thừa ngoài dự kiến.
- Lập danh mục danh tính, quyền, credential, tài nguyên và chủ sở hữu trên SCM, CI/CD, registry và môi trường triển khai.
- Thiết kế quy trình rà soát quyền định kỳ và rà soát theo sự kiện khi người dùng đổi nhiệm vụ hoặc rời tổ chức.
- Xác định quyền hiệu lực thay vì chỉ xem quyền được gán trực tiếp.
- Thu hẹp hoặc thu hồi quyền an toàn, kiểm tra ảnh hưởng đến pipeline và lưu bằng chứng kiểm toán.
- Theo dõi chỉ số để phát hiện quyền không còn được sử dụng, danh tính không có chủ sở hữu và credential không còn phù hợp.

## 1. Vì sao quyền cũ vẫn tồn tại

Quyền truy cập thường được cấp để giải quyết một nhu cầu trước mắt. Nếu quy trình cấp quyền hoạt động tốt nhưng quy trình rà soát và thu hồi không theo kịp, số quyền tích lũy sẽ tăng theo thời gian. Đây là hiện tượng *privilege accumulation*.

Các nguyên nhân thường gặp:

- Nhân viên chuyển nhóm hoặc đổi vai trò nhưng vẫn thuộc nhóm cũ trong SCM, cloud IAM hoặc hệ thống CI.
- Cộng tác viên kết thúc hợp đồng nhưng tài khoản, SSH key, PAT hoặc app grant vẫn hoạt động.
- Service account được tạo cho một pipeline thử nghiệm rồi bị bỏ quên sau khi pipeline mới thay thế.
- Quyền được cấp trực tiếp và qua nhiều nhóm lồng nhau, khiến người quản trị không nhìn thấy toàn bộ quyền hiệu lực.
- Một token có quyền đọc, ghi, publish và deploy được tái sử dụng cho nhiều workflow để tiện vận hành.
- Một ứng dụng tích hợp được cấp quyền cho toàn bộ tổ chức dù chỉ phục vụ một repository.
- Quyền bypass, quyền quản trị runner hoặc quyền phê duyệt production không được xem xét khi nhiệm vụ thay đổi.
- Credential dài hạn không có ngày hết hạn hoặc không có chủ sở hữu chịu trách nhiệm xoay vòng.
- Tài nguyên được di chuyển sang repository, project hoặc cloud account mới nhưng quyền ở nơi cũ chưa bị xóa.

Không phải mọi quyền chưa được sử dụng gần đây đều là quyền thừa. Một khóa ký dự phòng hoặc tài khoản break-glass có thể cần được giữ trong trạng thái được kiểm soát. Ngược lại, quyền vẫn được sử dụng không có nghĩa là quyền đó còn phù hợp. Rà soát phải xem xét mục đích, chủ sở hữu, phạm vi và mức độ cần thiết, thay vì chỉ dựa trên thời điểm sử dụng gần nhất.

## 2. Phân biệt các loại vấn đề về quyền

Việc phân loại đúng giúp chọn hành động phù hợp và tránh thu hồi nhầm quyền vận hành hợp lệ.

| Loại vấn đề | Mô tả | Ví dụ trong CI/CD |
|---|---|---|
| Quyền dư thừa (excessive privilege) | Danh tính có quyền rộng hơn công việc hiện tại yêu cầu | Job test có `contents: write`, `packages: write` hoặc quyền deploy dù chỉ cần checkout và chạy test. |
| Quyền lỗi thời (stale access) | Quyền từng hợp lệ nhưng nhiệm vụ hoặc phạm vi công việc đã thay đổi | Maintainer chuyển sang dự án khác nhưng vẫn có quyền ghi repository cũ. |
| Danh tính mồ côi (orphaned identity) | Tài khoản hoặc workload không còn chủ sở hữu hoạt động rõ ràng | Service account vẫn publish image nhưng nhóm tạo ra nó đã giải thể. |
| Credential tồn dư (orphaned credential) | Token, key, certificate hoặc grant vẫn có hiệu lực sau khi nhu cầu kết thúc | Deploy key cũ còn quyền đọc/ghi repository sau khi chuyển sang GitHub App. |
| Quyền kế thừa ngoài dự kiến | Quyền đến từ nhóm, vai trò tổ chức, policy hoặc quan hệ tin cậy khác | Người dùng không có quyền admin trực tiếp nhưng thuộc nhóm được phép bypass branch protection. |
| Quyền chồng lấn (duplicate entitlement) | Nhiều cơ chế cấp cùng một năng lực, gây khó quản lý và thu hồi | Một bot có PAT, deploy key và app installation cùng quyền ghi repository. |
| Quyền không còn phù hợp với môi trường | Quyền ở môi trường nhạy cảm vượt nhu cầu hoặc bị dùng sai mục đích | Danh tính deploy staging có thể thay đổi workload production. |

Một quyền có thể thuộc nhiều loại cùng lúc. Ví dụ, PAT của một nhân viên đã chuyển nhóm vừa là credential tồn dư vừa là quyền lỗi thời; nếu token có quyền admin thì đồng thời là quyền dư thừa có mức độ ảnh hưởng cao.

## 3. Phạm vi cần đưa vào rà soát

Rà soát chỉ danh sách thành viên repository sẽ bỏ sót nhiều đường truy cập. Cần kiểm kê quyền ở tất cả hệ thống tham gia vào quá trình lấy mã, build, lưu artifact, publish và deploy.

| Hệ thống/phạm vi | Danh tính và quyền cần kiểm tra |
|---|---|
| Nhà cung cấp danh tính (IdP) | Người dùng, nhóm, nhóm lồng nhau, trạng thái nhân sự, MFA/SSO, tài khoản dịch vụ và phiên đăng nhập. |
| SCM và repository | Owner, maintainer, collaborator, team, quyền đọc/ghi/admin, branch/tag protection, bypass actor, CODEOWNERS và deploy key. |
| CI/CD | Runner group, quyền workflow token, reusable workflow, secret access, environment reviewer, approval bypass và quyền quản trị pipeline. |
| Ứng dụng tích hợp | GitHub App, GitLab integration, OAuth grant, webhook, bot và phạm vi repository mà ứng dụng có thể truy cập. |
| Registry và kho artifact | Package reader/publisher/admin, quyền xóa hoặc ghi đè version, namespace, retention và service credential. |
| Cloud và hạ tầng | IAM role, service principal, OIDC trust policy, project/subscription, cluster, namespace, secret manager và quyền thay đổi tài nguyên. |
| Hệ thống ký và phát hành | Quyền yêu cầu ký, sử dụng khóa, tạo attestation, tạo release và phê duyệt promotion. |
| Hệ thống quan sát/audit | Quyền đọc log, sửa/xóa log, quản lý retention, chỉnh cảnh báo và quản trị hệ thống giám sát. |

Đưa cả quyền trực tiếp và quyền gián tiếp vào danh mục. Ví dụ, một người có thể không được thêm trực tiếp vào repository nhưng có quyền thông qua team; một workflow có thể không lưu cloud key nhưng vẫn nhận quyền qua OIDC federation; một ứng dụng có thể được cài ở cấp tổ chức và tự động truy cập repository mới.

## 4. Xây dựng danh mục danh tính và quyền hiệu lực

Một bản kiểm kê hữu ích cần liên kết danh tính với chủ sở hữu, mục đích, tài nguyên, hành động, nguồn cấp quyền và credential. Không chỉ lưu tên role; hãy ghi lại năng lực thực tế mà role cho phép.

Các trường nên có:

| Trường | Ý nghĩa |
|---|---|
| Identity ID | ID ổn định của người dùng, service account, ứng dụng hoặc workload. |
| Identity type | Human, service account, app integration hoặc workload identity. |
| Owner | Người hoặc nhóm chịu trách nhiệm về danh tính. |
| Business/technical purpose | Pipeline hoặc nhiệm vụ mà danh tính phục vụ. |
| Resource scope | Repository, package, project, environment, cluster hoặc service được truy cập. |
| Effective permissions | Hành động thực tế được phép sau khi tính quyền trực tiếp, nhóm và policy kế thừa. |
| Grant source | Vai trò, nhóm, policy, token scope, app permission hoặc trust relationship cấp quyền. |
| Credential reference | ID hoặc vị trí quản lý token/key/certificate; tuyệt đối không lưu giá trị bí mật vào inventory. |
| Created / expires | Ngày tạo, ngày hết hạn hoặc chu kỳ rà soát. |
| Last used | Lần sử dụng gần nhất và nguồn log xác nhận, nếu có. |
| Approval reference | Ticket, người phê duyệt, lý do và thời hạn ngoại lệ. |
| Review decision | Giữ, giảm, thu hồi, chuyển chủ sở hữu hoặc cần điều tra. |

Ví dụ cấu trúc dữ liệu minh họa:

```yaml
identity:
  id: workload:release-publisher
  type: workload
  owner: team-release-engineering
  purpose: Publish verified packages for service-api
  resource_scope:
    - registry: packages/service-api
  effective_permissions:
    - package:write
  grant_source:
    - oidc_trust_policy: release-workflow-main
  credential:
    type: short-lived-federated-token
    secret_value_stored: false
  review:
    last_reviewed: 2026-10-01
    next_review_due: 2027-01-01
    decision: retain
```

Đây là ví dụ mô hình, không phải schema chuẩn của một nền tảng. Dữ liệu thực tế nên lấy từ API, IdP, audit log và hệ thống quản lý quyền. Không đưa token, private key hoặc giá trị secret vào file kiểm kê hay ticket.

### Tính quyền hiệu lực

Quyền hiệu lực là hợp của các quyền được cấp trực tiếp, quyền từ nhóm, quyền tổ chức, role cloud, policy kế thừa và đường truy cập thông qua ứng dụng hoặc workload federation. Một phép rà soát chỉ đọc assignment trực tiếp có thể kết luận sai rằng danh tính không có quyền nhạy cảm.

Khi tính quyền hiệu lực, kiểm tra:

- Thành viên của nhóm trực tiếp và nhóm lồng nhau.
- Role mặc định ở cấp tổ chức, enterprise, project hoặc cloud account.
- Quyền admin có khả năng vượt branch protection hoặc environment policy.
- Danh sách actor/app được bypass ruleset.
- Token scope, repository selection và quyền của ứng dụng tích hợp.
- OIDC trust policy và các claim mà workload có thể thỏa mãn.
- Quyền thông qua runner group, secret environment và service connection.
- Quyền đọc/ghi/xóa trong registry, cloud resource và hệ thống audit.

Không cộng đơn giản tên role để suy ra mức độ rủi ro. Cần ánh xạ role thành các hành động cụ thể và xác định tài nguyên mà hành động đó áp dụng.

## 5. Xác định quyền cần thiết theo nhiệm vụ

Trước khi quyết định giữ hay thu hồi, hãy xác định công việc hiện tại của danh tính. Một quyền chỉ nên tồn tại nếu có nhu cầu rõ ràng, chủ sở hữu và điều kiện sử dụng.

| Nhiệm vụ | Quyền thường cần | Quyền thường không cần |
|---|---|---|
| Build/test pull request | Đọc source của repository liên quan; tải dependency; ghi báo cáo tạm nếu cần | Ghi source, publish package, deploy production, bypass review. |
| Review mã | Đọc source, xem diff, gửi approval/comment theo vai trò | Ghi package, ký artifact, deploy production nếu vai trò không bao gồm phát hành. |
| Bot tạo pull request | Đọc source và tạo nhánh/PR trong repository được giao | Bypass branch protection, publish package, deploy. |
| Publish package | Đọc artifact/metadata và ghi package vào namespace được phép | Ghi source, quản trị registry, deploy production. |
| Deploy staging | Đọc artifact digest và triển khai vào staging | Thay đổi source, ghi package, truy cập production. |
| Deploy production | Đọc artifact đã xác minh và thay đổi tài nguyên production theo phạm vi | Ghi source, quản trị toàn cloud account hoặc ghi đè package đã phát hành. |
| Quản trị repository | Quản lý cài đặt repository theo nhiệm vụ | Quyền sở hữu mọi cloud account hoặc khóa ký nếu không có trách nhiệm đó. |
| Quản trị audit | Đọc và quản lý log theo phạm vi | Xóa log hoặc thay đổi source/pipeline mà không có kiểm soát độc lập. |

Ma trận là hướng dẫn tham khảo. Một số vai trò có thể cần thêm quyền phụ trợ, nhưng mọi quyền bổ sung phải được giải thích bằng thao tác cụ thể và phạm vi tài nguyên. Tránh giữ quyền chỉ vì “có thể sẽ cần” nếu có thể cấp tạm thời theo yêu cầu.

## 6. Rà soát quyền khi người dùng thay đổi nhiệm vụ

Thay đổi nhiệm vụ là thời điểm bắt buộc phải đánh giá lại quyền. Quy trình nhân sự thường được mô tả bằng ba giai đoạn: Joiner, Mover và Leaver.

### Joiner: người mới bắt đầu

- Nhận thông tin vai trò, nhóm, dự án và ngày bắt đầu từ nguồn nhân sự đáng tin cậy.
- Cấp quyền theo role template đã được phê duyệt, ưu tiên quyền đọc trước.
- Yêu cầu phê duyệt riêng cho quyền ghi, publish, deploy, admin và bypass.
- Gắn chủ sở hữu và thời hạn cho quyền tạm thời hoặc quyền của cộng tác viên.
- Xác minh người dùng đã bật MFA/SSO và các điều kiện truy cập phù hợp.

### Mover: chuyển nhóm hoặc thay đổi trách nhiệm

Đây là điểm thường gây tích lũy quyền nhất. Nếu chỉ thêm quyền mới mà không đánh giá quyền cũ, người dùng có thể giữ quyền của cả hai vai trò.

Quy trình chuyển nhiệm vụ cần:

1. Nhận sự kiện thay đổi vai trò từ IdP/HR hoặc hệ thống quản lý nhân sự có thẩm quyền.
2. Tính lại quyền cần thiết theo vai trò mới và dự án mới.
3. Liệt kê quyền cũ, quyền mới và quyền trùng lặp hoặc xung đột.
4. Thu hồi quyền cũ không còn cần thiết, bao gồm membership nhóm, quyền repository, bypass, environment approval và cloud role.
5. Kiểm tra token, SSH/deploy key, OAuth grant, app installation và credential cá nhân đã được tạo trong vai trò cũ.
6. Cấp quyền mới sau khi có phê duyệt; tránh khoảng thời gian một người có đồng thời quyền cũ và mới nếu không cần thiết.
7. Ghi nhận quyết định và xác minh quyền hiệu lực sau thay đổi.

Không giả định đổi team trong IdP tự động xóa mọi quyền ở SCM, registry và cloud. Cần xác minh đồng bộ SCIM hoặc automation đã cập nhật từng hệ thống, đồng thời kiểm tra quyền được gán trực tiếp ngoài nhóm.

### Leaver: người rời tổ chức hoặc kết thúc hợp đồng

- Vô hiệu hóa danh tính theo quy trình IdP và thu hồi phiên đăng nhập/token có khả năng duy trì quyền.
- Xóa membership và quyền trực tiếp trên SCM, CI/CD, registry, cloud và hệ thống triển khai.
- Thu hồi PAT, SSH key, deploy key, OAuth grant, app token và credential cá nhân còn hoạt động.
- Chuyển quyền sở hữu repository, workflow, secret, package và resource cho chủ sở hữu mới.
- Rà soát các lần sử dụng credential gần thời điểm kết thúc và điều tra nếu có hoạt động bất thường.
- Xoay vòng secret dùng chung nếu người rời tổ chức từng có khả năng đọc chúng.
- Xác minh không còn quyền truy cập hiệu lực qua nhóm lồng nhau, ứng dụng hoặc workload khác.

Việc vô hiệu hóa tài khoản người dùng không tự động thu hồi mọi token đã phát hành hoặc credential được sao chép sang hệ thống khác. Cần dùng API và quy trình thu hồi tương ứng của từng nhà cung cấp, sau đó xác minh bằng lần thử truy cập hoặc audit log phù hợp.

## 7. Rà soát danh tính không phải con người

Service account, app integration và workload identity thường tồn tại lâu hơn một cá nhân và có thể không được đưa vào quy trình nhân sự. Chúng cần được rà soát theo vòng đời pipeline, owner và hoạt động thực tế.

Với mỗi danh tính không phải con người, xác minh:

- Nhóm hoặc người chịu trách nhiệm hiện tại còn tồn tại và xác nhận mục đích sử dụng.
- Pipeline, repository hoặc dịch vụ nào vẫn gọi danh tính đó.
- Quyền hiệu lực trên SCM, package registry, cloud, runner, secret manager và environment.
- Token/key/certificate nào còn hiệu lực, thời hạn và nơi lưu trữ.
- Lần sử dụng gần nhất, nguồn IP/workload và hành động thực tế.
- Workflow, ref, repository, audience và environment có bị giới hạn trong trust policy không.
- Có danh tính mới thay thế hoặc có credential trùng chức năng không.

### Service account và token dài hạn

Nếu một service account không còn chủ sở hữu hoặc pipeline đã ngừng, không nên để credential tồn tại vô thời hạn. Trước khi thu hồi, xác định dependency còn sử dụng; chuyển sang danh tính mới nếu cần; cập nhật secret reference; kiểm tra pipeline; rồi thu hồi credential cũ và xác minh nó không còn được chấp nhận.

Token không có log sử dụng không đồng nghĩa token chắc chắn vô dụng. Có thể nguồn audit chưa đầy đủ hoặc token được dùng hiếm khi. Hãy kết hợp dữ liệu last-used, chủ sở hữu, cấu hình workflow và xác nhận từ hệ thống phụ thuộc trước khi thu hồi.

### Ứng dụng tích hợp và workload identity

Rà soát repository selection, permission của app, OAuth grant, webhook và danh tính cài đặt. Gỡ quyền truy cập repository không còn thuộc phạm vi; giảm permission từ write/admin xuống read nếu đủ; thu hồi ứng dụng không có owner.

Với OIDC, kiểm tra trust policy và role được nhận. Một workflow đã bị xóa khỏi repository vẫn có thể để lại trust rule quá rộng; một reusable workflow được thay thế có thể khiến claim cũ không còn phản ánh đúng quy trình. Xóa hoặc thu hẹp trust relationship không còn hợp lệ và xác minh không còn workload ngoài dự kiến có thể nhận role.

## 8. Quy trình rà soát quyền định kỳ

Rà soát định kỳ là hoạt động xác nhận quyền hiện tại còn cần thiết. Chu kỳ nên dựa trên độ nhạy cảm và mức độ ảnh hưởng của tài nguyên, đồng thời được bổ sung bằng rà soát theo sự kiện.

Một quy trình có thể triển khai theo các bước:

1. **Chốt phạm vi:** chọn tổ chức, repository, registry, cloud account, environment và loại danh tính cần rà soát.
2. **Thu thập:** lấy membership, role, permission, token metadata, app grants, trust policy và audit usage từ nguồn có thẩm quyền.
3. **Tính quyền hiệu lực:** mở rộng nhóm lồng nhau, policy kế thừa và các đường truy cập gián tiếp.
4. **Đối chiếu nhiệm vụ:** so quyền với role hiện tại, pipeline đang chạy và tài nguyên mà danh tính sở hữu.
5. **Đánh giá rủi ro:** ưu tiên quyền admin, bypass, ghi source, publish, deploy production, quản lý secret và sửa audit log.
6. **Yêu cầu xác nhận:** gửi danh sách quyền tới owner và reviewer có trách nhiệm; yêu cầu quyết định rõ cho từng entitlement.
7. **Thực hiện:** giảm, thu hồi, chuyển owner hoặc tạo ngoại lệ có thời hạn.
8. **Xác minh:** truy vấn lại quyền hiệu lực, kiểm tra credential cũ và lưu bằng chứng.
9. **Đóng kỳ rà soát:** ghi tỷ lệ hoàn thành, quyền chưa xác định owner, ngoại lệ quá hạn và rủi ro còn tồn tại.

### Chu kỳ theo mức độ rủi ro

| Phạm vi | Chu kỳ tham khảo | Lý do |
|---|---|---|
| Admin, owner, branch/ruleset bypass | Hàng tháng hoặc sau mọi thay đổi lớn | Có thể vô hiệu hóa nhiều lớp bảo vệ. |
| Publish, signing, production deploy và cloud privilege | Hàng tháng hoặc hàng quý tùy mức độ quan trọng | Có thể thay thế artifact hoặc tác động hệ thống đang chạy. |
| Quyền ghi repository và quyền quản trị CI | Hàng quý | Có thể thay đổi workflow, source và security gate. |
| Quyền đọc repository thông thường | Nửa năm hoặc theo chính sách tổ chức | Tác động thấp hơn nhưng vẫn có thể làm lộ source riêng tư. |
| Service account, app integration và workload identity | Hàng quý và khi pipeline thay đổi | Có thể bị bỏ quên hoặc duy trì quyền ngoài nhu cầu. |
| Cộng tác viên và quyền tạm thời | Theo ngày hết hạn; rà soát ít nhất mỗi chu kỳ ngắn đã định | Nhiệm vụ và hợp đồng thường có thời hạn. |

Đây là chu kỳ tham khảo, không phải yêu cầu chung cho mọi tổ chức. Repository có khả năng phát hành production, hệ thống nhạy cảm hoặc môi trường có yêu cầu tuân thủ có thể cần chu kỳ ngắn hơn. Các sự kiện chuyển nhiệm vụ, kết thúc hợp đồng, đổi owner, thay pipeline, thay cloud account hoặc phát hiện sự cố cần kích hoạt rà soát ngay, không chờ kỳ định kỳ.

## 9. Đánh giá quyền không sử dụng và quyền bất thường

Last-used là một tín hiệu hữu ích nhưng cần được hiểu đúng. Một quyền có thể không được sử dụng vì pipeline chạy theo lịch thưa, cơ chế dự phòng chỉ dùng khi sự cố hoặc audit source không ghi nhận đủ dữ liệu. Ngược lại, quyền có thể được sử dụng thường xuyên nhưng vẫn quá rộng.

Kết hợp các tín hiệu:

- Thời điểm sử dụng gần nhất và tần suất sử dụng.
- Loại hành động thực tế: đọc, ghi, xóa, publish, deploy, bypass hay quản trị.
- Tài nguyên đã truy cập so với phạm vi được phê duyệt.
- Pipeline, runner, repository và ref phát sinh hành động.
- Thời hạn token, ngày hết hạn và lần xoay vòng gần nhất.
- Owner hiện tại, trạng thái nhóm và trạng thái dự án.
- Thay đổi quyền trước/sau, nguồn cấp quyền và ticket liên quan.
- Hành vi bất thường như token publish được dùng từ workflow test hoặc deploy role được yêu cầu từ repository không nằm trong allowlist.

Không tự động thu hồi chỉ vì một credential ít được dùng. Với quyền có tác động cao, hãy xác nhận owner và dependency; có thể giảm scope hoặc đặt ngày hết hạn trước, sau đó thu hồi khi đã chuyển đổi. Tuy nhiên, credential bị nghi ngờ lộ hoặc danh tính không còn được phép hoạt động cần được xử lý theo quy trình incident response mà không trì hoãn chỉ để chờ kỳ rà soát.

## 10. Phê duyệt và bằng chứng cho từng quyết định

Một kỳ rà soát có giá trị khi có người chịu trách nhiệm xác nhận. Không nên coi việc gửi email hoặc tạo ticket là hoàn thành nếu owner chưa đưa ra quyết định.

Các quyết định tiêu chuẩn:

| Quyết định | Khi nào dùng | Bằng chứng cần lưu |
|---|---|---|
| Giữ (retain) | Quyền vẫn cần thiết và đúng scope | Owner, nhiệm vụ, tài nguyên, lý do và ngày rà soát tiếp theo. |
| Giảm (reduce) | Có quyền rộng hơn nhu cầu | Quyền trước/sau, lý do thu hẹp và kết quả kiểm tra. |
| Thu hồi (revoke) | Nhiệm vụ kết thúc, quyền không còn cần hoặc danh tính không hợp lệ | Credential/entitlement bị thu hồi, thời điểm và xác minh không còn truy cập. |
| Chuyển owner (reassign) | Danh tính cũ không còn chịu trách nhiệm nhưng tài nguyên vẫn cần quản lý | Owner cũ/mới, phê duyệt và kiểm tra quyền sau chuyển. |
| Ngoại lệ (exception) | Có nhu cầu hợp lệ tạm thời vượt baseline | Lý do, phạm vi, kiểm soát bù trừ, người phê duyệt và ngày hết hạn. |
| Điều tra (investigate) | Không xác định được owner, mục đích hoặc hành vi | Finding, nguồn dữ liệu, người xử lý và trạng thái điều tra. |

Người đề xuất quyền không nên là người duy nhất phê duyệt quyền của chính mình. Với quyền admin, bypass, publish, ký và deploy production, nên có review độc lập từ owner hệ thống hoặc nhóm bảo mật. Nếu không có phản hồi trong thời hạn, đánh dấu quyền là chưa được xác nhận và chuyển tới người chịu trách nhiệm; không tự coi im lặng là phê duyệt.

### Ngoại lệ phải có thời hạn

Ngoại lệ cần có ngày bắt đầu, ngày hết hạn, phạm vi chính xác, lý do, owner, người phê duyệt và kiểm soát bù trừ. Hệ thống cần cảnh báo trước khi hết hạn và xác minh quyền đã được thu hẹp hoặc thu hồi. Không sửa baseline để hợp thức hóa quyền dư thừa kéo dài.

## 11. Thu hẹp và thu hồi quyền an toàn

Thu hồi quyền có thể làm gián đoạn release nếu pipeline đang phụ thuộc vào credential cũ. Cần xử lý có trình tự, nhưng không được để credential nghi bị xâm phạm tiếp tục hoạt động chỉ vì chưa hoàn tất di chuyển.

Với thay đổi thông thường, quy trình an toàn gồm:

1. Xác định tất cả workflow, repository, runner và dịch vụ đang dùng quyền/credential.
2. Tạo danh tính hoặc credential thay thế với scope đúng, nếu nhiệm vụ vẫn còn.
3. Cập nhật pipeline và secret reference; kiểm thử trong môi trường không production.
4. Xác minh hành động cần thiết vẫn thành công và hành động ngoài scope bị từ chối.
5. Thu hồi quyền, key hoặc token cũ ở nguồn cấp, không chỉ xóa bản sao khỏi file cấu hình.
6. Kiểm tra lần sử dụng sau thu hồi và xác nhận credential cũ không còn hợp lệ.
7. Cập nhật inventory, owner và lịch rà soát.

Với credential bị lộ hoặc danh tính bị chiếm quyền, ưu tiên containment: vô hiệu hóa token/session, thu hồi grant, chặn trust relationship hoặc quyền truy cập và xoay vòng secret liên quan theo incident response. Sau đó mới khôi phục pipeline bằng credential sạch, phạm vi hẹp và có audit.

### Không quên quyền phụ thuộc

Khi thu hồi một service account, hãy kiểm tra job schedule, reusable workflow, webhook, package publish, deployment automation, secret manager và hệ thống giám sát đang gọi nó. Chuyển owner của repository, package và resource trước khi xóa tài khoản nếu các tài sản đó vẫn cần duy trì. Với quyền xóa hoặc admin, cần xác minh người nhận thay thế đã có đủ trách nhiệm và quyền phù hợp.

## 12. Phát hiện và tự động hóa rà soát

Có thể tự động hóa phần thu thập, đối chiếu và nhắc review, nhưng quyết định giữ quyền nhạy cảm cần có người chịu trách nhiệm hoặc policy độc lập.

Các khả năng nên triển khai:

- Đồng bộ vòng đời nhân sự qua IdP/SCIM để phát hiện joiner, mover và leaver.
- Dùng role template theo nhiệm vụ và cấp quyền tạm thời có TTL.
- Thu thập membership, app grant, deploy key, token metadata và IAM role qua API.
- Tính quyền hiệu lực, bao gồm nhóm lồng nhau và policy kế thừa.
- Cảnh báo danh tính không có owner, credential hết hạn, app có quyền rộng và quyền bypass mới được thêm.
- So sánh quyền với hoạt động thực tế và baseline đã phê duyệt.
- Tạo access review theo chu kỳ, gán owner và theo dõi quyết định tới khi hoàn tất.
- Tự động thu hồi quyền tạm thời khi TTL hết hạn nếu không có gia hạn được phê duyệt.
- Gửi log cấp/đổi/thu hồi quyền tới kho audit độc lập.

Không để hệ thống tự động hóa có quyền rộng hơn mọi danh tính mà nó quản lý nếu không có kiểm soát. Tách quyền đọc inventory, quyền đề xuất thay đổi và quyền thực thi thu hồi; yêu cầu approval cho hành động ảnh hưởng production hoặc owner/admin. Bảo vệ cả cấu hình automation, API token và audit log của hệ thống rà soát.

### Luồng rà soát quyền

```mermaid
flowchart TD
    EVENT["Sự kiện đổi nhiệm vụ / kỳ rà soát"] --> COLLECT["Thu thập danh tính và quyền từ các hệ thống"]
    COLLECT --> EFFECTIVE["Tính quyền hiệu lực và credential liên quan"]
    EFFECTIVE --> COMPARE["So với nhiệm vụ, owner và baseline"]
    COMPARE --> REVIEW["Owner / reviewer quyết định"]
    REVIEW -->|Giữ| RETAIN["Ghi nhận lý do và ngày review tiếp"]
    REVIEW -->|Giảm / thu hồi| CHANGE["Thực hiện thay đổi quyền"]
    REVIEW -->|Ngoại lệ| EXCEPTION["Đặt scope, kiểm soát bù trừ và hạn dùng"]
    CHANGE --> VERIFY["Đọc lại quyền và thử xác minh truy cập"]
    VERIFY --> AUDIT["Cập nhật inventory và audit evidence"]
    RETAIN --> AUDIT
    EXCEPTION --> AUDIT
```

## 13. Kịch bản rà soát trong pipeline CI/CD

| Kịch bản | Dấu hiệu | Hành động phù hợp |
|---|---|---|
| Maintainer chuyển sang nhóm khác | Vẫn là CODEOWNER, reviewer hoặc branch bypass actor của repository cũ | Tính lại quyền theo nhiệm vụ mới; gỡ nhóm, approval và bypass không còn cần. |
| Cộng tác viên kết thúc hợp đồng | Tài khoản bị khóa nhưng PAT/deploy key vẫn hoạt động | Thu hồi credential và grant ở từng hệ thống; kiểm tra audit sau thời điểm kết thúc. |
| Pipeline publish được thay thế | Service account cũ không có workflow active nhưng vẫn có `packages: write` | Xác minh dependency, chuyển sang workload identity mới nếu cần, thu hồi account cũ. |
| Repository được chuyển owner | App và deploy key cũ còn quyền tại tổ chức trước | Xác nhận owner mới, điều chỉnh app installation và gỡ quyền ở nơi không còn quản lý. |
| Dự án staging kết thúc | Deploy role, namespace và secret vẫn tồn tại | Lưu bằng chứng cần thiết, xóa resource theo quy trình và thu hồi role/credential staging. |
| Bot có quyền quá rộng | Bot cập nhật version có quyền admin hoặc bypass | Giảm xuống quyền tạo nhánh/PR; giữ branch protection và review. |
| OIDC trust policy cũ | Role cloud chấp nhận repository/workflow đã bị ngừng | Thu hẹp subject/claim hoặc xóa trust relationship; xác minh token không còn được nhận. |
| Không xác định owner của app | App có quyền ghi nhiều repository nhưng nhóm quản lý đã giải thể | Tạm dừng hoặc thu hẹp quyền theo đánh giá tác động; xác định owner mới hoặc gỡ cài đặt. |

## 14. Chỉ số theo dõi chất lượng rà soát quyền

Đo lường giúp xác định quy trình đang giảm rủi ro hay chỉ tạo thêm ticket. Một số chỉ số hữu ích:

- Tỷ lệ danh tính có owner và mục đích được ghi nhận.
- Tỷ lệ quyền nhạy cảm đã được review đúng hạn.
- Số quyền admin, bypass, publish và deploy production không có owner rõ ràng.
- Số service account, app grant và workload identity không có hoạt động hoặc không có dependency xác nhận.
- Số credential không có hạn dùng hoặc đã quá hạn.
- Số quyền được giảm/thu hồi sau review và thời gian trung bình để hoàn tất.
- Số ngoại lệ đang hiệu lực, ngoại lệ quá hạn và thời gian tồn tại trung bình.
- Số danh tính có quyền trùng lặp hoặc scope rộng hơn role template.
- Số quyền còn sót sau mover/leaver và thời gian xử lý.
- Số lần truy cập bị từ chối sau khi thu hồi, giúp xác nhận credential cũ không còn hoạt động.

Không tối ưu chỉ số bằng cách thu hồi hàng loạt mà không hiểu dependency. Chất lượng được thể hiện qua quyền có owner, scope đúng, ngoại lệ có thời hạn và khả năng chứng minh credential cũ đã mất hiệu lực.

## 15. Checklist rà soát quyền dư thừa và quyền còn sót

- [ ] Đã kiểm kê danh tính con người, service account, app integration và workload identity.
- [ ] Mỗi danh tính có owner, mục đích, tài nguyên, thời hạn và nguồn cấp quyền.
- [ ] Quyền hiệu lực đã tính cả nhóm lồng nhau, role tổ chức, policy kế thừa và quyền bypass.
- [ ] Quyền đọc source, ghi source, publish package và deploy được phân tách theo nhiệm vụ.
- [ ] Sự kiện joiner/mover/leaver kích hoạt cập nhật quyền ở IdP, SCM, CI/CD, registry và cloud.
- [ ] Người chuyển nhiệm vụ được gỡ quyền cũ trước khi quyền mới tích lũy ngoài nhu cầu.
- [ ] Credential, deploy key, PAT, OAuth grant và app installation được rà soát riêng với membership.
- [ ] Service account và workload identity có owner, dependency, scope và thời hạn rõ ràng.
- [ ] Quyền admin, bypass, ký, publish và deploy production được review độc lập theo chu kỳ ngắn hơn.
- [ ] Last-used được đối chiếu với log, nhiệm vụ và dependency; không tự động kết luận quyền không dùng là vô dụng.
- [ ] Mọi ngoại lệ có lý do, owner, phê duyệt, kiểm soát bù trừ và ngày hết hạn.
- [ ] Quyền thu hồi được xác minh tại nguồn cấp; credential cũ không còn hoạt động.
- [ ] Audit lưu được người quyết định, thay đổi trước/sau, thời điểm và kết quả xác minh.
- [ ] Quy trình rà soát có theo dõi phần chưa phản hồi và không coi im lặng là phê duyệt.

Nếu một mục chưa đạt, ghi rõ danh tính, quyền, tài nguyên, nguồn cấp, chủ sở hữu, rủi ro và thời hạn xử lý. Ưu tiên các quyền có thể sửa source, bỏ qua review, publish artifact hoặc triển khai production.

## Kết luận

Quyền dư thừa và quyền còn sót hình thành khi nhiệm vụ thay đổi nhưng membership, token, ứng dụng, role và trust policy không được cập nhật đồng bộ. Rà soát hiệu quả phải bao phủ con người lẫn workload, tính quyền hiệu lực qua các nhóm và policy kế thừa, so sánh với nhiệm vụ hiện tại và xác minh credential sau khi thu hồi. Khi quy trình mover/leaver, access review định kỳ, ngoại lệ có thời hạn và audit được vận hành xuyên suốt SCM, CI/CD, registry và môi trường triển khai, quyền truy cập sẽ tiếp tục phù hợp với công việc thực tế và giảm khả năng một danh tính cũ trở thành đường xâm nhập vào pipeline.
