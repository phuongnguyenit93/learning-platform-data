# Cấp quyền tối thiểu cho danh tính chạy công cụ IaC

Công cụ Infrastructure as Code (IaC) có thể đọc trạng thái hạ tầng, tạo tài nguyên, thay đổi mạng, cấp quyền truy cập và xóa thành phần đang vận hành. Danh tính dùng để chạy Terraform hoặc một công cụ IaC khác vì thế có thể nắm quyền rất lớn. Nếu pipeline, máy cá nhân hoặc credential của người vận hành bị xâm nhập, kẻ tấn công có thể sử dụng chính các quyền đó để chiếm quyền kiểm soát hạ tầng.

Nguyên tắc quyền tối thiểu (*least privilege*) yêu cầu mỗi danh tính chỉ có những quyền cần thiết cho nhiệm vụ, trong phạm vi tài nguyên và thời gian phù hợp. Với IaC, điều này cần được áp dụng riêng cho người phát triển, job tạo plan, job apply, backend lưu state, workload và công cụ bảo mật. Không nên dùng một credential quản trị toàn tài khoản cho mọi bước chỉ vì nó giúp triển khai dễ dàng.

## 1. Danh tính chạy IaC có thể thực hiện những gì?

Một lần chạy IaC thường tương tác với nhiều hệ thống:

- **Cloud/provider API:** đọc thông tin tài nguyên và tạo, cập nhật hoặc xóa hạ tầng.
- **State backend:** đọc/ghi state, quản lý lock và có thể truy cập các giá trị nhạy cảm được lưu trong state.
- **Secret manager:** đọc bí mật hoặc tham chiếu bí mật mà cấu hình cần.
- **Artifact registry:** đọc image, module hoặc package đã được phê duyệt.
- **Hệ thống định danh:** đảm nhận role, lấy token hoặc cấp quyền cho workload.
- **Hệ thống CI/CD:** đọc repository, tải artifact, chạy pipeline và cập nhật trạng thái triển khai.

Các quyền này không nhất thiết thuộc cùng một vai trò. Một job có thể cần đọc state và truy vấn tài nguyên để tạo plan, nhưng không cần quyền tạo hoặc xóa tài nguyên. Một job khác được phê duyệt để apply mới cần quyền thay đổi hạ tầng. Backend state lại cần một bộ quyền riêng để đọc/ghi state và khóa thao tác.

## 2. Phân biệt các danh tính trong quy trình

Nên xác định danh tính theo người hoặc thành phần thực hiện hành động, thay vì dùng một tài khoản chung:

| Danh tính | Nhiệm vụ | Quyền thường cần |
|---|---|---|
| Developer | Sửa mã, chạy kiểm tra và có thể tạo plan trong môi trường dev | Đọc repository, dùng credential dev có giới hạn; không mặc nhiên đọc state hoặc secret production |
| Reviewer/approver | Xem thay đổi, plan và phê duyệt theo quy trình | Đọc diff và bằng chứng cần thiết; quyền apply chỉ khi vai trò vận hành yêu cầu |
| CI plan job | Chạy validate/plan và đọc trạng thái hạ tầng | Đọc API tài nguyên, đọc state, quản lý lock và đọc đúng đầu vào cần thiết |
| CI apply job | Thực hiện plan đã duyệt | Quyền thay đổi đúng loại tài nguyên trong đúng môi trường, cùng quyền backend cần thiết |
| Destroy/break-glass operator | Thực hiện xóa hoặc khôi phục khẩn cấp | Quyền đặc biệt, thời hạn ngắn, phê duyệt và audit tăng cường |
| Workload identity | Cho ứng dụng hoặc máy chủ truy cập dịch vụ khi chạy | Chỉ quyền runtime của ứng dụng; không có quyền triển khai hạ tầng |
| State administrator | Quản lý backend, khóa, backup và phục hồi state | Quyền backend chuyên biệt, số người rất hạn chế và có kiểm toán |

Tách danh tính giúp giới hạn hậu quả khi một credential bị lộ. Nếu developer chỉ có quyền trong dev, một máy tính cá nhân bị xâm nhập sẽ khó dùng trực tiếp credential đó để sửa production. Nếu plan job không có quyền thay đổi tài nguyên, việc chạy một pull request chưa được tin cậy sẽ ít rủi ro hơn.

## 3. Tách quyền plan và apply

Plan và apply có mục đích khác nhau nên thường cần bộ quyền khác nhau.

| Khả năng | Plan job | Apply job |
|---|---|---|
| Đọc cấu hình và module | Có | Có |
| Đọc state | Có | Có |
| Lấy/giữ state lock | Cần theo cơ chế backend | Cần theo cơ chế backend |
| Đọc trạng thái tài nguyên qua provider | Thường cần | Thường cần |
| Đọc data source và đầu vào được phép | Chỉ phạm vi cần cho plan | Chỉ phạm vi cần cho apply |
| Tạo/cập nhật tài nguyên | Không nên có nếu quy trình cho phép tách | Có, trong phạm vi được duyệt |
| Xóa tài nguyên | Không | Chỉ khi quy trình và quyền cho phép |
| Ghi state mới sau apply | Không thực hiện apply state | Có |

Một điểm cần chú ý: plan job không phải lúc nào cũng chỉ cần quyền đọc thuần túy. Remote backend có thể cần thao tác tạo/xóa lock để ngăn hai tiến trình cùng ghi state; provider có thể cần truy vấn API; data source có thể cần đọc một số giá trị. Vì vậy, nên tách quyền backend khỏi quyền provider và cấp đúng thao tác cần thiết cho backend locking.

Apply job thường cần quyền tạo và cập nhật tài nguyên. Quyền xóa nên được xem xét riêng. Với production, có thể yêu cầu một vai trò hoặc bước phê duyệt bổ sung cho các thay đổi destroy/replace, hoặc áp dụng policy chặn các loại thao tác nhạy cảm.

Không nên giả định mọi thao tác plan đều không có rủi ro. Plan có thể đọc state và secret, tạo saved plan chứa dữ liệu nhạy cảm hoặc gọi data source. Pull request từ nhánh không tin cậy không nên được cấp quyền đọc state production hay secret production chỉ để tạo plan đầy đủ.

## 4. Tách quyền backend state khỏi quyền cloud provider

Terraform có ít nhất hai bề mặt quyền quan trọng:

1. **Backend identity:** xác thực với nơi lưu state, đọc/ghi state và quản lý lock.
2. **Provider identity:** xác thực với cloud hoặc dịch vụ đích để đọc, tạo, sửa và xóa tài nguyên.

Hai danh tính này có thể được cấp riêng. Người có quyền đọc state có thể nhìn thấy thông tin nhạy cảm; người có quyền ghi state có thể làm sai lệch ánh xạ tài nguyên. Người có quyền provider có thể thay đổi hạ tầng. Cần giới hạn từng loại quyền và kiểm toán cả hai.

Ví dụ backend S3:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Job cần quyền backend phù hợp với state key và lock file của root module đó. Với backend S3 hỗ trợ native lock file, quyền trên object lock có thể bao gồm đọc, ghi và xóa lock object; quyền trên state object cần được giới hạn theo key. Cấu hình mã hóa, versioning, public access và audit log phải được thiết lập ở bucket và chính sách lưu trữ. `encrypt = true` không tự tạo ra toàn bộ các kiểm soát này.

Không cấp quyền đọc toàn bộ bucket state nếu job chỉ quản lý một state key. Không dùng một backend credential có thể truy cập state của mọi môi trường cho pipeline dev. Nếu tổ chức có nhiều state hoặc nhiều nhóm, hãy thiết kế phân quyền theo môi trường và quyền sở hữu.

## 5. Ưu tiên credential ngắn hạn và workload identity

Credential tĩnh như access key dài hạn, client secret hoặc private key có thể tồn tại trong biến CI, file cấu hình hoặc máy cá nhân trong thời gian dài. Nếu bị sao chép, chúng có thể được sử dụng lại cho đến khi bị thu hồi hoặc hết hạn.

Nên ưu tiên:

- **OIDC federation:** CI/CD nhận token định danh từ nền tảng chạy và đổi token đó lấy credential tạm thời ở cloud.
- **Workload identity:** máy chủ, container hoặc ứng dụng nhận danh tính từ môi trường chạy thay vì lưu access key trong mã.
- **Role assumption:** danh tính ban đầu chỉ được phép đảm nhận role cụ thể, với điều kiện trust được giới hạn.
- **Credential có thời hạn ngắn:** giới hạn thời gian sử dụng và thu hồi khi kết thúc job hoặc khi có sự cố.
- **Secret manager:** lưu credential cần thiết và cấp quyền đọc đúng bí mật cho đúng job/workload.

Với OIDC, trust policy nên ràng buộc token theo các claim phù hợp, chẳng hạn issuer, audience, repository, branch, tag hoặc protected environment. Không nên chỉ tin mọi token từ cùng một nền tảng CI. Một job từ fork hoặc branch không được bảo vệ không nên đảm nhận role apply production.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant CI as CI/CD job
    participant IDP as OIDC identity provider
    participant STS as Cloud STS / IAM
    participant API as Cloud API
    CI->>IDP: Yêu cầu token cho job
    IDP-->>CI: Token có claims về repository/branch/environment
    CI->>STS: Đổi token để đảm nhận role
    STS->>STS: Kiểm tra issuer, audience và trust conditions
    STS-->>CI: Credential tạm thời
    CI->>API: Gọi API trong phạm vi role
    API-->>CI: Kết quả thao tác được cấp quyền
```

Credential ngắn hạn làm giảm thời gian phơi lộ nhưng không thay thế quyền tối thiểu. Một role có quyền quản trị rộng trong 15 phút vẫn có thể gây thiệt hại lớn trong 15 phút đó.

## 6. Giới hạn quyền theo môi trường và phạm vi tài nguyên

Quyền nên được giới hạn ở nhiều chiều:

- **Môi trường:** dev, staging và production có danh tính và quyền riêng.
- **Tài khoản/project/subscription:** tách môi trường có mức độ tin cậy khác nhau ở ranh giới nền tảng khi phù hợp.
- **Loại hành động:** đọc, tạo, cập nhật, xóa, cấp quyền và thay đổi cấu hình bảo mật.
- **Tài nguyên:** giới hạn theo resource ARN/ID, resource group, project, tag hoặc phạm vi tương đương của nhà cung cấp.
- **Thời gian:** credential ngắn hạn và quyền đặc biệt chỉ bật khi cần.
- **Điều kiện:** branch, repository, protected environment, network source, region hoặc tag được phép.

Ví dụ, pipeline của ứng dụng `orders` ở dev có thể được phép quản lý nhóm tài nguyên dev của ứng dụng đó. Pipeline không cần quyền thay đổi network lõi, IAM organization-wide hoặc database production. Nếu ứng dụng cần sử dụng một VPC dùng chung, pipeline có thể chỉ đọc ID/subnet output đã công bố.

Không dựa vào tag đơn lẻ làm ranh giới bảo mật nếu người dùng có thể tự sửa tag đó. Tag có thể hỗ trợ policy, nhưng cần kết hợp account/project boundary, resource-level permission và kiểm soát ai có quyền thay đổi tag.

## 7. Cẩn trọng với quyền IAM và khả năng leo thang đặc quyền

IaC thường cần tạo hoặc cập nhật IAM role, policy, service account và trust relationship. Đây là nhóm quyền nhạy cảm vì có thể cho phép một workload hoặc người khác nhận thêm quyền.

Một pipeline triển khai ứng dụng không nên mặc nhiên có quyền:

- Tạo hoặc sửa mọi IAM policy trong tài khoản.
- Gắn bất kỳ policy quản trị nào vào role.
- Thay đổi trust relationship của role đặc quyền.
- Tạo credential dài hạn cho người dùng.
- Đảm nhận role quản trị tổ chức hoặc tài khoản.

Nếu IaC cần quản lý IAM, hãy giới hạn tên/path hoặc phạm vi role được tạo, giới hạn tập policy được phép gắn và dùng permission boundary hoặc cơ chế guardrail tương đương nếu nền tảng hỗ trợ. Các thay đổi có thể mở rộng đặc quyền cần review bảo mật và phê duyệt riêng.

Tách quyền nền tảng và quyền workload:

- Pipeline IaC có quyền tạo một workload role trong phạm vi được giao.
- Workload role chỉ có quyền runtime, ví dụ đọc một secret cụ thể hoặc ghi log vào một nhóm log.
- Workload không được sử dụng credential của pipeline để tự thay đổi hạ tầng.

## 8. Giới hạn quyền đọc secrets và dữ liệu nhạy cảm

Không phải mọi job plan/apply đều cần đọc mọi bí mật. Nếu Terraform đọc password từ secret manager bằng data source, giá trị có thể xuất hiện trong plan hoặc state tùy provider và resource. Hãy xác định chính xác job nào cần bí mật và có thể tránh đưa giá trị đó vào Terraform hay không.

Các nguyên tắc:

- Ưu tiên truyền secret reference để workload đọc bí mật lúc runtime.
- Nếu pipeline cần secret, cấp quyền chỉ đến đúng path/secret và chỉ trong thời gian job chạy.
- Tách secret theo môi trường và ứng dụng.
- Không cấp quyền list/read toàn bộ secret store nếu job chỉ cần một secret.
- Không in secret, state, plan JSON hoặc environment variables ra log.
- Đánh dấu biến/output `sensitive` để giảm hiển thị vô tình, nhưng vẫn bảo vệ state và artifact như dữ liệu nhạy cảm.
- Xoay vòng hoặc thu hồi credential khi nghi ngờ bị lộ.

Một job tạo plan từ pull request không tin cậy không nên nhận secret production. Nếu cần kiểm tra cấu hình, hãy dùng mock, giá trị không nhạy cảm hoặc môi trường thử nghiệm được cô lập.

## 9. Thiết kế quyền cho pull request và pipeline

Pipeline nên phân biệt nguồn thay đổi và mức độ tin cậy. Ví dụ:

| Loại pipeline | Quyền phù hợp |
|---|---|
| Pull request từ branch nội bộ | Format, validate, unit test; plan trong môi trường sandbox nếu cần |
| Pull request từ fork | Không có secret production; không cấp role cloud đặc quyền |
| Merge vào branch được bảo vệ | Plan với danh tính chỉ đọc provider và quyền backend cần thiết |
| Apply dev/staging | Role ghi tài nguyên trong account/project môi trường tương ứng |
| Apply production | Protected environment, phê duyệt, role riêng và credential ngắn hạn |
| Destroy production | Vai trò đặc biệt, phê duyệt bổ sung, xác nhận phạm vi và backup/restore plan |

Không để một pipeline có thể lấy credential production chỉ bằng cách thay đổi tên môi trường hoặc truyền biến tùy ý. Điều kiện trust và quyền cloud cần ràng buộc với protected branch/environment và danh tính job đã được xác thực.

Ví dụ điều kiện cần ràng buộc cho OIDC:

```text
issuer      = CI identity provider đã được tin cậy
audience    = audience dành riêng cho cloud role
repository = tổ chức/repository đã cho phép
ref         = branch hoặc tag được bảo vệ
environment = production environment đã được phê duyệt
```

Đây là danh sách claim khái niệm; tên claim và biểu thức trust policy khác nhau giữa nền tảng CI/CD và nhà cung cấp cloud. Cần đối chiếu tài liệu chính thức của hai bên và kiểm thử bằng token thực tế trước khi đưa vào production.

## 10. Xây dựng quyền theo nhu cầu thực tế

Không nên viết policy quá rộng rồi hy vọng sẽ thu hẹp sau. Có thể xây dựng quyền theo quy trình:

1. **Liệt kê thao tác:** xác định provider/resource cần đọc, tạo, cập nhật, xóa và truy vấn.
2. **Phân tách dịch vụ:** phân biệt quyền backend, provider, secret manager, registry và hệ thống định danh.
3. **Bắt đầu ở môi trường thử nghiệm:** chạy plan/apply với quyền giới hạn và ghi nhận API bị từ chối.
4. **Bổ sung quyền có lý do:** thêm đúng action/resource cần thiết, tránh dùng wildcard rộng để xử lý nhanh lỗi AccessDenied.
5. **Kiểm tra đường leo thang:** xem role có thể tạo policy, assume role hoặc thay đổi trust vượt phạm vi không.
6. **Thử các tình huống bị từ chối:** xác nhận job không thể sửa tài nguyên ngoài phạm vi hoặc đọc secret không được cấp.
7. **Review và version hóa policy:** thay đổi quyền phải qua pull request và người có trách nhiệm bảo mật.
8. **Rà soát định kỳ:** loại bỏ quyền không còn dùng, credential cũ và trust relationship không cần thiết.

Log AccessDenied hữu ích để nhận biết quyền còn thiếu, nhưng không nên cấp quyền theo kiểu “thấy lỗi gì thêm action đó” mà không hiểu vì sao công cụ cần hành động ấy. Một provider có thể gọi API để đọc hoặc xác minh tài nguyên; cần phân biệt quyền đọc cần thiết với quyền ghi nguy hiểm.

## 11. Ví dụ phân chia quyền ở mức khái niệm

Giả sử Terraform quản lý mạng và máy chủ cho ứng dụng trong một account dev. Có thể chia thành ba vai trò:

| Role | Phạm vi | Ví dụ quyền |
|---|---|---|
| `iac-dev-plan` | Đọc tài nguyên ứng dụng dev và đọc state dev | Describe/list cần thiết, đọc state key dev, quản lý lock |
| `iac-dev-apply` | Tài nguyên ứng dụng dev được giao | Tạo/cập nhật/xóa resource thuộc phạm vi; đọc state và quản lý lock |
| `iac-state-admin` | Backend state được tổ chức quản lý | Quản trị backend, versioning, backup và phục hồi; không dùng cho triển khai thường ngày |

Đây là mô hình minh họa. Action và resource cụ thể phải được suy ra từ tài nguyên/provider thực tế. Nếu pipeline tạo IAM role, thay đổi network lõi hoặc thao tác dữ liệu production, cần vai trò hoặc phê duyệt riêng. Không sao chép một policy wildcard tổng quát cho mọi môi trường.

Một mẫu trust policy OIDC trên AWS có thể ràng buộc GitHub Actions theo repository và branch. Ví dụ khái niệm:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub": "repo:example-org/infra-live:ref:refs/heads/main"
      }
    }
  }]
}
```

Các giá trị account và repository chỉ là ví dụ. Production có thể dùng claim `sub` gắn với protected environment theo cách nền tảng hỗ trợ. Trust policy này chỉ kiểm soát ai được đảm nhận role; nó chưa định nghĩa những API/resource role được phép thao tác. Cần một permissions policy riêng, giới hạn action và resource theo nhiệm vụ.

## 12. Audit, giám sát và quản lý vòng đời credential

Quyền tối thiểu cần được duy trì theo thời gian. Một role từng cần quyền tạo database có thể không còn cần sau khi chuyển sang đội nền tảng. Credential của runner cũ hoặc nhân viên đã đổi nhiệm vụ có thể vẫn tồn tại nếu không có quy trình thu hồi.

Nên ghi nhận:

- Danh tính đã đảm nhận role và thời điểm bắt đầu/kết thúc.
- Repository, branch, tag, environment và pipeline run đã yêu cầu credential.
- Resource API được gọi, hành động thực hiện và kết quả.
- Người phê duyệt apply hoặc destroy production.
- Thay đổi trust policy, permissions policy và backend access.
- Lần sử dụng secret, lần xoay vòng và sự kiện thu hồi credential.

Các dấu hiệu cần cảnh báo gồm:

- Role apply production được đảm nhận từ branch hoặc repository không mong đợi.
- Một job plan gọi API tạo/xóa tài nguyên.
- Danh tính IaC đọc secret ngoài phạm vi ứng dụng.
- Một role tạo policy quản trị hoặc sửa trust relationship bất thường.
- Credential dài hạn được sử dụng từ IP hoặc môi trường lạ.
- Có nhiều lần AccessDenied rồi đột ngột xuất hiện quyền mới rất rộng.

Rà soát định kỳ policy và audit log giúp phát hiện quyền thừa, nhưng cũng cần quy trình thu hồi khẩn cấp. Khi credential nghi bị lộ, vô hiệu hóa hoặc thu hồi nó, kiểm tra các phiên assume role liên quan, xoay vòng secret có thể bị ảnh hưởng và điều tra các thay đổi tài nguyên đã thực hiện.

## 13. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một admin key cho mọi pipeline | Một job bị xâm nhập có thể kiểm soát toàn bộ account | Tách role theo job, môi trường và phạm vi |
| Dùng credential dài hạn trong CI variables | Credential có thể bị sao chép và tái sử dụng | Dùng OIDC/workload identity và credential ngắn hạn |
| Cấp quyền apply cho job plan | Pull request chưa được duyệt có thể thay đổi hạ tầng | Tách quyền plan và apply khi phù hợp |
| Coi plan job là hoàn toàn read-only | Bỏ qua quyền lock backend, đọc state và data source | Phân tích riêng backend/provider/secret permissions |
| Cho phép mọi branch đảm nhận role production | Mã không tin cậy có thể nhận quyền production | Ràng buộc trust theo repository, ref và protected environment |
| Cấp `iam:*` hoặc quyền wildcard rộng để sửa AccessDenied | Tạo đường leo thang đặc quyền | Thêm action/resource tối thiểu có lý do |
| Dùng role pipeline cho ứng dụng runtime | Workload có thể triển khai hoặc xóa hạ tầng | Tách workload identity và deployment identity |
| Cho phép đọc toàn bộ state/secret store | Tăng phạm vi lộ dữ liệu | Giới hạn theo state key và secret path |
| Không audit quyền và trust policy | Quyền thừa tồn tại lâu dài | Rà soát, cảnh báo và thu hồi định kỳ |

## 14. Danh sách kiểm tra trước khi cấp quyền cho IaC

- [ ] Mỗi người, pipeline job, workload và backend có danh tính riêng phù hợp.
- [ ] Quyền backend state được tách khỏi quyền provider API.
- [ ] Plan job chỉ có quyền cần thiết để đọc tài nguyên, state và quản lý lock.
- [ ] Apply job có quyền ghi đúng tài nguyên và môi trường được giao.
- [ ] Quyền destroy, IAM administration và thay đổi bảo mật được kiểm soát bổ sung.
- [ ] Credential ngắn hạn hoặc workload identity được ưu tiên thay cho secret tĩnh.
- [ ] Trust policy OIDC ràng buộc issuer, audience, repository, branch/ref và environment phù hợp.
- [ ] Quyền được giới hạn theo account/project, resource, action và điều kiện.
- [ ] Job không tin cậy không thể đọc state hoặc secret production.
- [ ] Workload runtime không sử dụng credential triển khai IaC.
- [ ] Có kiểm tra các hành động được phép và bị từ chối.
- [ ] Policy, audit log, credential rotation và quy trình thu hồi được duy trì.

Danh tính chạy IaC là một phần của ranh giới bảo mật hạ tầng. Khi quyền được chia theo nhiệm vụ, môi trường và tài nguyên; backend được bảo vệ riêng; credential có thời hạn ngắn; và pipeline chỉ nhận quyền sau khi đáp ứng điều kiện tin cậy, nhóm có thể triển khai tự động mà vẫn giới hạn được hậu quả của lỗi hoặc credential bị xâm nhập.
