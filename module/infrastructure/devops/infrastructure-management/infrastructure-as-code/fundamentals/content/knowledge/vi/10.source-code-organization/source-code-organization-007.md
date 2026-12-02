# Tài liệu về điều kiện chạy, quyền truy cập và chủ sở hữu

Một repository Infrastructure as Code (IaC) không chỉ cần mô tả tài nguyên sẽ được tạo. Người vận hành còn cần biết mã được chạy ở đâu, cần những kết nối và công cụ nào, danh tính nào được phép đọc hoặc thay đổi tài nguyên, state được lưu ở đâu và ai chịu trách nhiệm cho từng phần cấu hình.

Nếu những thông tin này chỉ nằm trong trí nhớ của một vài kỹ sư, người mới khó chạy dự án, sự cố khó được chuyển giao và quyền truy cập dễ bị cấp quá rộng hoặc không được thu hồi. Tài liệu vận hành cần trả lời được ba câu hỏi: **điều kiện nào phải có để chạy IaC, ai được phép làm gì và ai chịu trách nhiệm cho kết quả**.

Tài liệu nên nằm cùng repository hoặc ở một nơi có phiên bản và liên kết rõ ràng với repository. Khi mã, pipeline, quyền hoặc hạ tầng thay đổi, phần hướng dẫn liên quan cũng cần được review và cập nhật trong cùng quy trình.

## 1. Tài liệu cần giúp người đọc thực hiện được việc gì?

Một bộ tài liệu tốt cần phục vụ ít nhất bốn nhóm người đọc:

- **Người phát triển IaC:** cần biết cách chuẩn bị môi trường, format, validate, tạo plan và kiểm thử thay đổi.
- **Người review:** cần biết phạm vi tài nguyên, rủi ro, quyền cần thiết và người có thẩm quyền phê duyệt.
- **Người vận hành hoặc phát hành:** cần biết runner, backend state, danh tính triển khai, thứ tự thao tác và cách xác minh sau apply.
- **Người xử lý sự cố hoặc quản trị:** cần biết ai sở hữu hệ thống, cách liên hệ, cách cấp/thu hồi quyền và quy trình khẩn cấp.

Không nhất thiết phải viết một tài liệu khổng lồ cho tất cả đối tượng. Có thể chia thành README, hướng dẫn phát triển, runbook triển khai, ma trận quyền và danh sách chủ sở hữu. Điều quan trọng là có một trang bắt đầu chỉ rõ tài liệu nào dành cho công việc nào và thông tin nào là nguồn chính thức.

### Những câu hỏi tối thiểu cần trả lời

| Nhóm thông tin | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Repository quản lý tài khoản, subscription, project, vùng và môi trường nào? |
| Điều kiện chạy | Cần phiên bản Terraform, provider, CLI, runtime và công cụ nào? |
| Mạng | Runner cần truy cập endpoint nào, qua DNS, route, firewall hay proxy nào? |
| Danh tính | Người chạy local và pipeline xác thực bằng cơ chế nào? |
| Quyền | Ai được đọc state, tạo plan, apply, import hoặc xóa tài nguyên? |
| State | Backend, workspace/key, locking, backup và quy trình phục hồi ở đâu? |
| Chủ sở hữu | Ai chịu trách nhiệm kỹ thuật, review, phê duyệt và xử lý sự cố? |
| Vận hành | Các bước plan/apply, kiểm tra sau triển khai và xử lý lỗi là gì? |

## 2. Ghi rõ phạm vi và ranh giới quản lý

Trước khi mô tả cách chạy, hãy cho người đọc biết repository chịu trách nhiệm quản lý những gì. Một repository có thể quản lý một nền tảng dùng chung, một ứng dụng, một tài khoản cloud hoặc một môi trường riêng.

Nên ghi rõ:

- Tên hệ thống hoặc dịch vụ được quản lý.
- Cloud account, subscription, project hoặc tenant đích.
- Các region hoặc location được phép triển khai.
- Môi trường thuộc phạm vi: development, staging, production hoặc tên tương đương.
- Các thư mục root module và state tương ứng.
- Những tài nguyên nằm ngoài phạm vi repository.
- Các repository hoặc hệ thống phụ thuộc.
- Nhóm chịu trách nhiệm cho từng miền tài nguyên.

Ví dụ về bảng phạm vi:

| Root configuration | Môi trường | Phạm vi chính | State identifier |
|---|---|---|---|
| live/dev | Development | Mạng và compute thử nghiệm | iac/dev/network |
| live/staging | Staging | Nền tảng kiểm thử trước production | iac/staging/platform |
| live/prod | Production | Tài nguyên phục vụ người dùng | iac/prod/platform |

Các giá trị trên chỉ minh họa cách ghi tài liệu. Trong dự án thực tế, thay bằng tên môi trường, backend key và phạm vi thật; không đưa endpoint nội bộ hoặc định danh nhạy cảm vào tài liệu công khai nếu chính sách không cho phép.

Phần phạm vi cần nói rõ repository có quyền tạo và thu hồi loại tài nguyên nào. Ví dụ, repository quản lý mạng và máy ảo có thể không sở hữu database schema, phiên bản ứng dụng hoặc dữ liệu nghiệp vụ. Ranh giới này giúp tránh một pipeline IaC vô tình thực hiện công việc thuộc quy trình khác.

## 3. Điều kiện chạy và phiên bản công cụ

Tài liệu cần chỉ rõ môi trường thực thi được hỗ trợ. Các máy cá nhân, container và runner CI có thể có phiên bản công cụ hoặc thiết lập khác nhau; khác biệt này dẫn tới plan không nhất quán hoặc lỗi khi khởi tạo provider.

Một mục điều kiện chạy nên ghi:

- Phiên bản Terraform hoặc OpenTofu được hỗ trợ.
- Phiên bản provider và cách quản lý lockfile.
- Phiên bản hệ điều hành hoặc container image của runner.
- Các công cụ bổ trợ như Git, cloud CLI, jq, make hoặc công cụ kiểm thử.
- Cách cài đặt và kiểm tra phiên bản.
- Nguồn tải công cụ và cách xác minh checksum/chữ ký nếu tổ chức yêu cầu.
- Cách cấu hình plugin cache hoặc provider mirror khi môi trường hạn chế Internet.

Ví dụ:

~~~text
Prerequisites
- Terraform: version constrained by required_version in the root module
- Provider versions: constrained in required_providers
- Dependency lock file: .terraform.lock.hcl is committed
- Git: supported organization-managed version
- Cloud CLI: optional for identity diagnostics
- Network: access to provider APIs, state backend and approved registry
~~~

Trong Terraform, required_version và required_providers trong mã là hợp đồng phiên bản có thể kiểm tra. Tài liệu vận hành nên giải thích cách cài đúng phiên bản và cách cập nhật có kiểm soát. Không ghi một phiên bản trong README rồi để cấu hình yêu cầu phiên bản khác.

Nên cung cấp các lệnh kiểm tra cơ bản:

~~~bash
terraform version
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

terraform init -backend=false phù hợp cho một số bước kiểm tra cấu hình không cần khởi tạo backend, nhưng không thay thế việc khởi tạo đầy đủ khi cần truy cập state thật. Tài liệu phải phân biệt lệnh kiểm tra local với lệnh có thể đọc hoặc thay đổi tài nguyên từ xa.

## 4. Mô tả môi trường thực thi và đường kết nối

Không phải mọi người dùng đều chạy IaC từ laptop. Production thường được triển khai từ runner có kiểm soát, nằm trong mạng phù hợp và sử dụng danh tính riêng.

Tài liệu cần nêu:

- Runner là hosted runner, self-hosted runner, container hay remote execution agent.
- Runner chạy trong mạng hoặc vùng nào.
- Endpoint cần truy cập: provider API, backend state, registry, Git, secrets manager và target.
- DNS resolver, proxy và CA nội bộ nếu có.
- Các kết nối riêng tư như VPN, private endpoint, bastion hoặc peering.
- Cách kiểm tra kết nối từ đúng execution context.

Bảng ví dụ:

| Nguồn | Đích | Giao thức thường dùng | Mục đích |
|---|---|---|---|
| IaC runner | Cloud provider API | HTTPS/TCP 443 | Đọc và quản lý tài nguyên |
| IaC runner | State backend | HTTPS/TCP 443 | Đọc/ghi state và locking |
| IaC runner | Provider/module registry | HTTPS/TCP 443 | Tải dependency |
| IaC runner | Secrets manager | HTTPS/TCP 443 | Lấy credential hoặc secret cần thiết |
| IaC runner | Linux target | SSH/TCP 22 nếu dùng Ansible | Quản lý cấu hình máy |
| IaC runner | Kubernetes API | HTTPS, port theo cấu hình cluster | Quản lý tài nguyên cluster |

Các cổng trong bảng là ví dụ phổ biến. Tài liệu chính thức cần ghi endpoint và port theo kiến trúc thật, đồng thời giải thích cách yêu cầu mở kết nối. Không lưu mật khẩu proxy, private key hoặc token trong bảng này.

Nếu local execution không có đường kết nối production, cần nói rõ và hướng dẫn dùng pipeline hoặc runner được phê duyệt. Điều đó ngăn người mới cố gắng mở kết nối trực tiếp từ máy cá nhân để chạy apply.

## 5. Danh tính và phương thức xác thực

Tài liệu cần giải thích **danh tính nào** được dùng khi gọi provider, backend và hệ thống đích. Không nên chỉ ghi “đăng nhập cloud trước khi chạy” vì điều đó không cho biết dùng tài khoản người dùng, role tạm thời, workload identity hay credential lưu lâu dài.

Các cơ chế thường gặp:

- **SSO và role tạm thời:** người dùng xác thực qua hệ thống danh tính tổ chức rồi nhận phiên có thời hạn.
- **OIDC workload identity:** pipeline trao đổi token với identity provider để nhận quyền cloud mà không lưu access key dài hạn trong repository.
- **Managed identity/service account:** workload hoặc runner được gắn danh tính do nền tảng quản lý.
- **Credential ngắn hạn:** token hoặc session credential được cấp cho một job và hết hạn sau thời gian định trước.
- **Chứng chỉ client hoặc SSH certificate:** dùng trong môi trường cần xác thực máy hoặc kênh quản trị.

Tài liệu cần nêu rõ cách chọn profile, role hoặc identity cho từng môi trường; cách xác minh danh tính hiện tại; thời hạn phiên; nơi lấy credential; và cách xử lý khi token hết hạn.

Ví dụ, với AWS CLI, có thể kiểm tra danh tính hiện tại bằng:

~~~bash
aws sts get-caller-identity
~~~

Với Azure hoặc Google Cloud, dùng lệnh kiểm tra account/project tương ứng theo quy trình của tổ chức. Không đưa output chứa thông tin nội bộ vào tài liệu công khai nếu có thể nhận diện tài khoản hoặc hệ thống.

### Local identity và pipeline identity

Danh tính local của kỹ sư thường chỉ nên có quyền đọc, validate hoặc tạo plan trong phạm vi được phép. Pipeline plan có thể dùng role chỉ đọc cộng với quyền đọc state. Pipeline apply dùng danh tính riêng có quyền thay đổi đúng tài nguyên được quản lý.

Nếu cùng một credential được chia sẻ cho tất cả kỹ sư và pipeline, việc truy nguyên ai thực hiện thao tác trở nên khó khăn và credential khó thu hồi có chọn lọc. Mỗi actor nên có danh tính riêng hoặc danh tính workload được xác định rõ.

## 6. Ma trận quyền truy cập

Quyền cần được mô tả theo hành động và phạm vi, không chỉ theo tên nhóm chung. Ví dụ, “quyền DevOps” không cho biết người dùng có thể đọc state production, thay đổi IAM hay xóa database hay không.

Một ma trận quyền có thể gồm:

| Vai trò | Đọc mã và plan | Đọc state | Apply development | Apply production | Quản lý IAM/backend |
|---|---:|---:|---:|---:|---:|
| Developer | Có | Theo nhu cầu | Theo quy trình | Không mặc định | Không |
| Reviewer | Có | Theo nhu cầu | Không mặc định | Không | Không |
| CI plan identity | Có | Có | Không | Không | Không |
| CI apply identity | Có | Có | Theo pipeline | Theo phê duyệt | Chỉ quyền cần thiết |
| Platform/IaC owner | Có | Có | Có | Theo quy trình | Theo trách nhiệm |
| Security/IAM administrator | Theo nhu cầu | Theo nhu cầu | Không mặc định | Không mặc định | Có |
| Break-glass operator | Theo sự cố | Có kiểm soát | Theo phê duyệt khẩn cấp | Theo phê duyệt khẩn cấp | Giới hạn và audit |

Đây là mẫu để thiết kế, không phải cấu hình quyền mặc định. Cần điều chỉnh theo mô hình tổ chức, phân tách nhiệm vụ và chính sách bảo mật. Không cấp quyền production chỉ vì một người có thể review mã.

### Quyền theo lớp tài nguyên

Ngoài vai trò, tài liệu nên chỉ rõ quyền ở các lớp:

- **Repository:** đọc, tạo branch, mở pull request, approve, merge và quản lý CODEOWNERS.
- **CI/CD:** chạy workflow, sửa biến môi trường, quản lý secret, approve deployment environment.
- **Provider/API:** tạo, đọc, cập nhật, xóa các loại tài nguyên trong phạm vi cần thiết.
- **State backend:** đọc/ghi state, lấy lock, xem version và phục hồi backup.
- **Secrets manager:** đọc đúng secret path hoặc secret version cần thiết.
- **Target system:** SSH, WinRM, Kubernetes RBAC hoặc quyền quản trị tương ứng.

Một pipeline có quyền apply tài nguyên nhưng không có quyền ghi state sẽ thất bại hoặc tạo ra tình trạng khó quản lý. Ngược lại, quyền ghi state không đồng nghĩa được phép thay đổi mọi tài nguyên cloud. Hãy tài liệu hóa hai phạm vi quyền riêng biệt.

## 7. Least privilege và phân tách plan/apply

Nguyên tắc least privilege yêu cầu mỗi danh tính chỉ có quyền tối thiểu để hoàn thành nhiệm vụ. Trong IaC, điều này thường có nghĩa:

- Kỹ sư không cần quyền admin toàn tài khoản để tạo plan.
- Job validate không cần credential cloud.
- Job plan chỉ có quyền đọc tài nguyên và state cần thiết.
- Job apply có quyền ghi trong phạm vi root module hoặc môi trường được giao.
- Quyền quản lý IAM, policy và backend được tách riêng khi rủi ro cao.
- Quyền production chỉ được cấp qua pipeline hoặc quy trình có kiểm soát.
- Quyền truy cập secret được giới hạn theo path, môi trường và thời gian.

Nên phân tách plan và apply khi có yêu cầu review. Plan artifact phải gắn với commit, môi trường, workspace và đầu vào đã kiểm tra. Khi apply, pipeline cần bảo đảm đang dùng đúng plan đã được review hoặc tạo lại plan theo quy trình được quy định; không dùng một plan cũ sau khi state hoặc đầu vào đã thay đổi mà không kiểm tra.

Một số pipeline có thể dùng cùng danh tính cho plan và apply do giới hạn của nền tảng hoặc provider. Nếu vậy, tài liệu cần nêu rõ lý do, biện pháp bù trừ và cách giới hạn ai có thể kích hoạt bước apply.

## 8. State backend, khóa và quyền dữ liệu

State là dữ liệu vận hành quan trọng. Nó ánh xạ cấu hình với tài nguyên thật và có thể chứa thuộc tính nhạy cảm. Tài liệu cần chỉ ra:

- Backend được dùng và cách xác định đúng môi trường/state key.
- Cách bật locking và hành vi khi lock đang được giữ.
- Ai được đọc, ghi hoặc phục hồi state.
- Cơ chế mã hóa, versioning và backup.
- Cách xử lý khi state bị lỗi hoặc mất liên kết với tài nguyên.
- Quy trình import hoặc chuyển state.
- Cách tránh nhiều root module cùng quản lý một tài nguyên.

Không ghi nội dung state vào README, ticket hoặc log. Không hướng dẫn người dùng tải state production về máy cá nhân nếu không có nhu cầu và quyền được phê duyệt.

Các lệnh kiểm tra state có thể có tác động khác nhau. terraform state list đọc danh sách địa chỉ tài nguyên; terraform state pull có thể xuất toàn bộ state ra đầu ra và cần được xử lý như dữ liệu nhạy cảm. Tài liệu phải cảnh báo đúng chỗ và nêu cách lưu trữ an toàn nếu cần thực hiện thao tác phục hồi.

## 9. Chủ sở hữu và trách nhiệm

Mỗi repository hoặc phạm vi tài nguyên cần có người chịu trách nhiệm kỹ thuật. Chủ sở hữu không chỉ là người tạo ra mã ban đầu; họ phải biết cách tiếp nhận thay đổi, review, xử lý sự cố và duy trì tài liệu.

Một hồ sơ ownership nên ghi:

- Nhóm hoặc vai trò sở hữu chính.
- Người/nhóm dự phòng khi owner vắng mặt.
- Người có thẩm quyền review thay đổi nhạy cảm.
- Nhóm quản trị IAM, network, security hoặc cloud platform liên quan.
- Kênh liên hệ nội bộ hoặc quy trình tạo yêu cầu.
- Giờ trực hoặc cơ chế escalation nếu có.
- Phạm vi mà owner chịu trách nhiệm và những phần cần chuyển cho nhóm khác.

Ví dụ ma trận trách nhiệm:

| Hoạt động | IaC owner | Platform team | Security/IAM | Service owner |
|---|---|---|---|---|
| Duy trì module và root config | Responsible | Consulted | Consulted | Consulted |
| Duy trì runner và backend | Consulted | Responsible | Consulted | Informed |
| Phê duyệt quyền IAM nhạy cảm | Consulted | Consulted | Accountable | Informed |
| Xác nhận tác động dịch vụ | Consulted | Consulted | Consulted | Accountable |
| Xử lý drift hạ tầng | Responsible | Consulted | Consulted khi liên quan quyền | Informed |
| Cập nhật runbook | Responsible | Consulted | Consulted | Consulted |

Ma trận RACI hoặc biến thể chỉ có ý nghĩa khi mỗi nhiệm vụ có người chịu trách nhiệm cuối cùng rõ ràng. Không để nhiều nhóm cùng được ghi Accountable cho một quyết định nếu quy trình không quy định ai là người quyết định cuối.

### CODEOWNERS và review tự động

Với repository hỗ trợ CODEOWNERS, có thể gán người hoặc nhóm review theo đường dẫn. Ví dụ cú pháp GitHub:

~~~text
# Example CODEOWNERS
/live/prod/          @org/platform-iac
/modules/network/    @org/network-team
/modules/iam/        @org/security-iam
/.github/workflows/  @org/devops-platform
~~~

Các tên @org/... là placeholder. Thay bằng nhóm thật và xác minh quyền repository. CODEOWNERS hỗ trợ định tuyến review, nhưng không tự thay thế quy trình phê duyệt production, policy check hoặc quyền apply.

Nếu repository dùng nền tảng khác, hãy dùng cơ chế tương đương và ghi rõ nơi cấu hình. Tài liệu cần chỉ ra các đường dẫn nhạy cảm nào bắt buộc có owner review.

## 10. Quy trình cấp, rà soát và thu hồi quyền

Quyền truy cập phải có vòng đời. Việc cấp quyền cần dựa trên nhiệm vụ và thời hạn; quyền cũ cần được rà soát và thu hồi khi vai trò thay đổi.

Một quy trình cơ bản:

1. Người dùng hoặc nhóm yêu cầu quyền, nêu môi trường và nhiệm vụ cần thực hiện.
2. Owner của repository hoặc tài nguyên xác nhận phạm vi.
3. Security/IAM hoặc quản trị nền tảng phê duyệt quyền nhạy cảm.
4. Quản trị viên cấp role/group phù hợp, ưu tiên quyền tạm thời.
5. Người nhận xác minh danh tính và thực hiện đúng quy trình.
6. Quyền được rà soát định kỳ hoặc khi thay đổi vai trò.
7. Khi người dùng rời nhóm hoặc nhiệm vụ kết thúc, quyền được thu hồi và phiên/credential liên quan được vô hiệu hóa.

Nên ghi lại thời điểm cấp, người phê duyệt, phạm vi, thời hạn và người chịu trách nhiệm rà soát. Không gửi access key hoặc private key qua chat hay email thông thường.

## 11. Quy trình plan, review và apply

Tài liệu cần đưa ra luồng triển khai chuẩn để mọi người thực hiện cùng một cách. Một ví dụ:

~~~mermaid
flowchart TD
    A["Tạo branch và thay đổi IaC"] --> B["Format, validate và test"]
    B --> C["Mở pull request"]
    C --> D["CODEOWNERS và policy review"]
    D --> E["CI tạo plan theo môi trường"]
    E --> F{"Plan được chấp thuận?"}
    F -->|Không| G["Điều chỉnh mã hoặc đầu vào"]
    G --> B
    F -->|Có| H["Phê duyệt deployment environment"]
    H --> I["Apply bằng CI identity"]
    I --> J["Kiểm tra trạng thái và dịch vụ"]
    J --> K["Lưu kết quả, commit và audit trail"]
~~~

Runbook nên ghi:

- Root module hoặc working directory cần chạy.
- Workspace/backend key hoặc cơ chế chọn môi trường.
- Các biến đầu vào bắt buộc và nguồn cung cấp.
- Lệnh kiểm tra và plan.
- Người/nhóm phải review.
- Điều kiện cho phép apply.
- Cách xác minh sau apply.
- Cách xử lý khi apply lỗi từng phần hoặc state lock.
- Cách hủy hoặc dừng quy trình an toàn.

Ví dụ lệnh local chỉ dùng khi quy trình cho phép:

~~~bash
terraform fmt -check -recursive
terraform init
terraform validate
terraform plan -out=tfplan
~~~

Tài liệu cần nêu rõ terraform apply tfplan có được phép chạy local hay chỉ chạy trong CI. Với production, có thể yêu cầu apply chỉ qua workflow có phê duyệt để giữ audit trail và giới hạn danh tính.

## 12. Break-glass và thay đổi khẩn cấp

Sự cố có thể cần thay đổi ngay cả khi quy trình thông thường chưa thể hoàn tất. Cần có quy trình break-glass rõ ràng, nhưng quyền khẩn cấp không nên trở thành tài khoản dùng hàng ngày.

Tài liệu cần nêu:

- Điều kiện kích hoạt quyền khẩn cấp.
- Ai có thể phê duyệt hoặc xác nhận khi không liên hệ được owner.
- Cách lấy credential tạm thời và thời hạn sử dụng.
- Phạm vi hành động được phép.
- Cách ghi lại lệnh và thay đổi đã thực hiện.
- Cách thông báo cho owner và security.
- Cách kiểm tra drift sau sự cố.
- Cách đưa thay đổi hợp lệ trở lại mã nguồn hoặc hoàn nguyên.
- Cách thu hồi credential và kết thúc quyền khẩn cấp.

Sau khi thao tác ngoài IaC, cần chạy plan và đối chiếu audit log. Nếu thay đổi cần tồn tại, cập nhật mã qua pull request và review. Nếu thay đổi chỉ là biện pháp tạm thời, xác định thời điểm và người chịu trách nhiệm hoàn nguyên.

## 13. Cấu trúc tài liệu gợi ý trong repository

Một cấu trúc đơn giản có thể là:

~~~text
.
├── README.md
├── docs/
│   ├── architecture.md
│   ├── prerequisites.md
│   ├── access-and-identity.md
│   ├── ownership.md
│   └── runbooks/
│       ├── plan-and-apply.md
│       ├── state-recovery.md
│       └── break-glass.md
├── live/
│   ├── dev/
│   ├── staging/
│   └── prod/
├── modules/
└── .github/
    └── CODEOWNERS
~~~

README nên là điểm vào, nêu mục đích repository, phạm vi, trạng thái hỗ trợ và liên kết tới tài liệu chuyên sâu. prerequisites.md mô tả phiên bản, runner, mạng và dependency. access-and-identity.md mô tả danh tính và quyền. ownership.md ghi nhóm chịu trách nhiệm và đường dẫn escalation. Runbook mô tả từng thao tác vận hành.

Không cần tạo mọi file nếu repository nhỏ. Có thể gộp nội dung khi ngắn, nhưng vẫn giữ các phần dễ tìm và không để hướng dẫn quan trọng bị chôn trong một tài liệu dài.

## 14. Giữ tài liệu đồng bộ với mã và quy trình

Tài liệu vận hành có thể lỗi thời nhanh hơn mã nếu không được cập nhật cùng thay đổi. Ví dụ, pipeline chuyển sang runner mới nhưng README vẫn hướng dẫn chạy từ laptop; backend đổi key nhưng runbook vẫn chỉ đường dẫn cũ; nhóm owner thay đổi nhưng CODEOWNERS không được cập nhật.

Nên áp dụng các nguyên tắc:

- Thay đổi yêu cầu chạy, quyền, backend, runner hoặc owner phải cập nhật tài liệu liên quan trong cùng pull request.
- Dùng CODEOWNERS hoặc reviewer phù hợp để kiểm tra nội dung nhạy cảm.
- Gắn tài liệu với phiên bản module/provider hoặc commit mà nó mô tả khi cần.
- Có ngày rà soát hoặc chu kỳ review cho quyền, owner và endpoint.
- Dùng link nội bộ ổn định thay vì sao chép cùng một hướng dẫn vào nhiều nơi.
- Kiểm tra link và ví dụ lệnh trong CI nếu có thể.
- Đánh dấu rõ tài liệu nào áp dụng cho production và tài liệu nào chỉ dành cho môi trường thử nghiệm.

Có thể dùng một bảng kiểm cập nhật tài liệu trong pull request:

| Thay đổi trong mã/quy trình | Tài liệu cần xem lại |
|---|---|
| Đổi Terraform/provider version | Prerequisites |
| Đổi runner, container image hoặc mạng | Prerequisites và access |
| Đổi backend hoặc state key | Architecture và state runbook |
| Thêm loại tài nguyên hoặc môi trường | Scope và permissions |
| Đổi role hoặc policy | Access and identity |
| Đổi owner hoặc reviewer | Ownership và CODEOWNERS |
| Đổi bước deploy hoặc recovery | Runbook |
| Thêm secret hoặc certificate | Access and identity, secrets procedure |

## 15. Checklist cho người mới tiếp nhận repository

Trước khi chạy một lệnh có thể truy cập hoặc thay đổi hạ tầng, người mới nên xác nhận:

- [ ] Đã đọc phạm vi repository và đúng root module.
- [ ] Đã chọn đúng môi trường, account/subscription/project và region.
- [ ] Đã cài đúng phiên bản Terraform/provider theo cấu hình và lockfile.
- [ ] Đã hiểu runner và đường kết nối cần thiết.
- [ ] Đã xác minh danh tính hiện tại.
- [ ] Đã được cấp đúng quyền cho hành động định thực hiện.
- [ ] Đã xác định backend, state key và workspace tương ứng.
- [ ] Đã biết owner và reviewer của phạm vi thay đổi.
- [ ] Đã kiểm tra biến đầu vào và nguồn lấy secret.
- [ ] Đã chạy format, validate và plan.
- [ ] Đã xem các thao tác tạo, cập nhật, thay thế và xóa.
- [ ] Đã có phê duyệt cần thiết trước apply.
- [ ] Đã biết cách kiểm tra kết quả và nơi xem log/audit.

Checklist này là công cụ hỗ trợ onboarding. Các bước phê duyệt và quyền thực thi chính thức vẫn phải được cưỡng chế bằng hệ thống IAM, repository và CI/CD; tài liệu đơn thuần không thể ngăn một danh tính có quyền rộng thực hiện thao tác.

## 16. Những lỗi thường gặp

**Chỉ ghi lệnh chạy mà không ghi điều kiện tiên quyết.** Người đọc có thể chạy đúng lệnh nhưng dùng sai phiên bản, account hoặc backend. Ghi rõ công cụ, danh tính, môi trường và kết nối trước khi hướng dẫn thao tác.

**Dùng một danh tính cho mọi người và pipeline.** Điều này làm giảm khả năng truy nguyên và khiến thu hồi quyền khó khăn. Tách danh tính người dùng, plan và apply theo trách nhiệm.

**Ghi “liên hệ DevOps” mà không có owner cụ thể.** Khi sự cố xảy ra, không ai biết nhóm nào quyết định. Ghi nhóm chính, nhóm dự phòng, kênh liên hệ và quy trình escalation.

**Ghi quyền bằng tên nhóm chung.** “Admin”, “Developer” hoặc “DevOps” không mô tả được phạm vi thực tế. Ghi hành động và tài nguyên mà mỗi vai trò được phép truy cập.

**Đưa credential hoặc nội dung state vào tài liệu.** Tài liệu thường được nhiều người đọc và lưu lâu. Chỉ mô tả nơi lấy secret và cách dùng; không ghi giá trị secret.

**Cho phép apply production từ máy cá nhân mà không có kiểm soát.** Nếu tổ chức yêu cầu triển khai qua CI, tài liệu phải nói rõ và quyền IAM phải hỗ trợ quy tắc đó.

**Không cập nhật owner và CODEOWNERS.** Pull request có thể được review bởi nhóm không còn chịu trách nhiệm. Đưa ownership vào quy trình thay đổi và rà soát định kỳ.

**Không có quy trình break-glass.** Khi sự cố, kỹ sư có thể dùng tài khoản cá nhân hoặc credential không được kiểm soát. Chuẩn bị quy trình khẩn cấp có thời hạn, audit và hậu kiểm.

**Tài liệu và mã mô tả hai quy trình khác nhau.** Hướng dẫn cũ có thể khiến người vận hành chọn nhầm workspace hoặc apply sai môi trường. Cập nhật tài liệu trong cùng pull request với thay đổi vận hành.

## 17. Ghi nhớ

Tài liệu điều kiện chạy, quyền truy cập và chủ sở hữu giúp repository IaC có thể được tiếp nhận và vận hành an toàn. Người đọc cần biết phạm vi tài nguyên, phiên bản công cụ, môi trường runner, đường kết nối, danh tính, quyền state và provider, người review và quy trình apply.

Hãy mô tả quyền theo hành động và phạm vi, áp dụng least privilege, phân tách plan/apply khi phù hợp, xác định owner và reviewer cho từng phần mã, đồng thời ghi rõ quy trình cấp/thu hồi quyền và break-glass. Giữ tài liệu cùng phiên bản với mã, pipeline và cấu hình thực tế để hướng dẫn luôn phản ánh cách hệ thống được vận hành.
