# Ranh giới giữa tổ chức, dự án, kho mã và môi trường

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bảo vệ pipeline CI/CD đòi hỏi phải xác định rõ ai được tin cậy, trong phạm vi nào và với điều kiện gì. Một tổ chức có thể chứa nhiều dự án; mỗi dự án có thể quản lý nhiều kho mã; mỗi kho mã có thể tạo artifact để triển khai vào nhiều môi trường. Các cấp này liên kết với nhau nhưng không có cùng mức độ tin cậy. Một người có quyền đọc mã trong một repository không vì thế được phép phát hành package của toàn tổ chức hoặc triển khai lên production.

**Ranh giới tin cậy** là điểm mà quyền, danh tính, dữ liệu hoặc trách nhiệm được chuyển từ một miền quản lý sang miền khác. Ranh giới cần được thể hiện bằng chính sách có thể kiểm tra: xác thực danh tính, phân quyền theo tài nguyên, điều kiện truy cập, kiểm soát dữ liệu đi qua và nhật ký kiểm toán. Chỉ chia folder, project, repository, runner hoặc environment trên giao diện quản trị không tự tạo ra ranh giới bảo mật nếu credential và quyền vẫn được dùng chung.

Bài học tập trung vào bốn cấp thường gặp:

- **Tổ chức (organization/tenant):** miền quản trị cao nhất trong nền tảng quản lý mã hoặc CI, nơi áp dụng danh tính, chính sách chung, quản trị thành viên và kiểm toán.
- **Dự án (project/team):** miền tập hợp repository, pipeline, tài nguyên và nhóm chịu trách nhiệm cho một sản phẩm hoặc workload.
- **Kho mã (repository):** miền chứa source, workflow, cấu hình build và lịch sử thay đổi; đây cũng là nơi mã không tin cậy có thể đi vào qua pull request hoặc dependency.
- **Môi trường (environment):** miền vận hành có mục đích và mức rủi ro riêng như development, test, staging và production, với dữ liệu, credential, mạng và quy tắc triển khai tương ứng.

Tên gọi và cách phân cấp cụ thể tùy nền tảng. Một số hệ thống dùng workspace, folder, group, namespace hoặc subscription thay cho organization/project. Khi thiết kế, cần xác định chức năng quản trị và quyền thực tế của từng lớp thay vì chỉ dựa vào tên gọi.

## 1. Mô hình các miền tin cậy

Mô hình phân cấp giúp định vị nơi đặt chính sách, nhưng quyền không nên tự động truyền từ cấp cha xuống mọi tài nguyên con. Ví dụ, chính sách bắt buộc MFA có thể áp dụng toàn tổ chức; quyền ghi repository chỉ dành cho nhóm phát triển của dự án; quyền triển khai production chỉ dành cho danh tính của một release job đã được xác minh.

```mermaid
flowchart TB
    O[Organization / Tenant<br/>Danh tính và chính sách chung]
    O --> P1[Project A<br/>Nhóm và tài nguyên A]
    O --> P2[Project B<br/>Nhóm và tài nguyên B]
    P1 --> R1[Repository service-a]
    P1 --> R2[Repository service-b]
    P2 --> R3[Repository service-c]
    R1 --> C[CI build và kiểm tra]
    C --> A[Artifact có digest và provenance]
    A --> D[Development]
    A --> S[Staging]
    A --> PR[Production]
    style O fill:#e8f1ff,stroke:#4776b8,color:#123
    style P1 fill:#eef6ff,stroke:#4776b8,color:#123
    style P2 fill:#eef6ff,stroke:#4776b8,color:#123
    style R1 fill:#e9f7ef,stroke:#39845a,color:#132
    style R2 fill:#e9f7ef,stroke:#39845a,color:#132
    style R3 fill:#e9f7ef,stroke:#39845a,color:#132
    style C fill:#fff4e5,stroke:#b7791f,color:#332
    style A fill:#f4edff,stroke:#8060aa,color:#213
    style D fill:#f5f5f5,stroke:#777,color:#222
    style S fill:#fff4e5,stroke:#b7791f,color:#332
    style PR fill:#fce8e8,stroke:#b65a5a,color:#321
```

Sơ đồ là một ví dụ tổ chức tài nguyên. Artifact được tạo từ một repository có thể được promote qua nhiều môi trường, nhưng mỗi lần chuyển phải có kiểm tra nguồn gốc, quyền và chính sách của môi trường nhận. Development, staging và production không nên trở thành ba tên gọi cho cùng một credential hoặc cùng một quyền quản trị.

Một ranh giới có ý nghĩa cần trả lời được bốn câu hỏi:

1. **Chủ thể nào được đi qua?** Người dùng, nhóm, service account, workflow, runner hay workload identity nào được phép truy cập?
2. **Được thực hiện hành động gì?** Đọc, sửa, tạo, ký, phát hành, phê duyệt, triển khai hay quản trị?
3. **Được tác động lên tài nguyên nào?** Một repository, project, package, namespace, cloud account hay environment cụ thể?
4. **Điều kiện kiểm tra là gì?** MFA, branch đã bảo vệ, workflow đã review, artifact có provenance hợp lệ, approval hoặc thời hạn của token?

## 2. Phân biệt bốn cấp ranh giới

| Cấp | Câu hỏi quản trị | Tài nguyên thường nằm trong phạm vi | Kiểm soát tiêu biểu |
|---|---|---|---|
| Tổ chức | Ai được tham gia và chính sách chung nào bắt buộc? | Thành viên, nhóm, SSO, policy, audit, runner pool, ứng dụng tích hợp | SSO/MFA, quyền quản trị tách biệt, chính sách repository, danh sách ứng dụng được phép |
| Dự án | Nhóm nào sở hữu sản phẩm và được truy cập tài nguyên dự án? | Repository, pipeline, registry namespace, service account, backlog, tài nguyên cloud | Nhóm theo vai trò, quyền theo dự án, ngân sách quyền, chủ sở hữu và review định kỳ |
| Kho mã | Mã và workflow nào được phép thay đổi, chạy và phát hành? | Source, branch, tag, workflow, secret cấp repository, cấu hình build | Branch protection, review bắt buộc, CODEOWNERS, token theo job, kiểm soát pull request |
| Môi trường | Bản dựng nào và danh tính nào được phép thay đổi hệ thống đích? | Secret môi trường, cluster, namespace, database, endpoint, dữ liệu runtime | Tài khoản riêng, approval, network policy, xác minh artifact, audit triển khai |

Không phải nền tảng nào cũng cung cấp đủ bốn cấp. Nếu một lớp không có cơ chế phân quyền riêng, tổ chức cần mô phỏng ranh giới bằng nhóm, policy, tài khoản hoặc tài nguyên tách biệt ở lớp kế cận. Cần ghi rõ nơi thực thi kiểm soát và bằng chứng chứng minh kiểm soát có hiệu lực.

## 3. Ranh giới ở cấp tổ chức

Tổ chức là nơi thiết lập danh tính và các quy tắc nền tảng cho những dự án trực thuộc. Nếu một tài khoản quản trị tổ chức bị chiếm quyền, kẻ tấn công có thể thay đổi thành viên, ứng dụng tích hợp, policy repository hoặc runner dùng chung. Vì vậy, quyền quản trị cấp tổ chức cần ít người nắm giữ, được bảo vệ mạnh và có nhật ký riêng.

### Danh tính và thành viên

- Kết nối nền tảng với nhà cung cấp danh tính doanh nghiệp khi có thể; áp dụng SSO, MFA và vòng đời tài khoản tập trung.
- Dùng nhóm theo vai trò và trách nhiệm. Nhóm quản trị danh tính, quản trị nền tảng, maintainer dự án, developer và auditor cần quyền khác nhau.
- Ưu tiên cấp quyền qua nhóm được quản lý thay vì thêm từng cá nhân vào nhiều repository. Việc rời tổ chức hoặc đổi nhóm phải tự động thu hồi quyền không còn phù hợp.
- Kiểm soát tài khoản khách, nhà thầu, bot và ứng dụng OAuth/Git integration. Gắn chủ sở hữu, phạm vi quyền và thời hạn cho từng quyền truy cập bên ngoài.
- Dùng tài khoản khẩn cấp riêng nếu quy trình yêu cầu, lưu trữ thông tin truy cập an toàn và kiểm toán mỗi lần sử dụng.

### Chính sách chung

Tổ chức có thể đặt các yêu cầu tối thiểu cho repository và pipeline: bắt buộc MFA, cấm token không thời hạn, yêu cầu review thay đổi workflow, giới hạn action hoặc ứng dụng bên thứ ba, bật audit log và quy định loại runner được phép dùng. Chính sách chung nên xác định mức sàn; dự án có rủi ro cao có thể áp dụng yêu cầu nghiêm ngặt hơn.

Không nên cấp một secret hoặc token có quyền quản trị tổ chức cho mọi workflow. Nếu cần tự động hóa ở cấp tổ chức, dùng ứng dụng hoặc service identity riêng, giới hạn repository được phép truy cập, chọn quyền nhỏ nhất và lưu nhật ký hoạt động. Credential của hệ thống tự động không nên phụ thuộc vào tài khoản cá nhân của nhân viên.

### Khi nào nên tách tổ chức hoặc tenant?

Tách tổ chức/tenant có thể phù hợp khi có ranh giới pháp lý, khách hàng, dữ liệu, quyền quản trị hoặc mức độ tin cậy khác biệt đáng kể. Ví dụ, repository sản phẩm nội bộ và repository của một khách hàng có thể cần nhóm thành viên, ứng dụng tích hợp và chính sách chia sẻ khác nhau. Việc tách chỉ có tác dụng khi danh tính, runner, secret, registry và kết nối giữa hai miền cũng được kiểm soát. Nếu hai tenant vẫn dùng chung một tài khoản quản trị hoặc credential toàn quyền, ranh giới bị suy yếu.

## 4. Ranh giới ở cấp dự án

Dự án thường là đơn vị gắn quyền truy cập với một sản phẩm, dịch vụ hoặc nhóm sở hữu. Cần phân biệt thành viên dự án với thành viên tổ chức: người có quyền truy cập một dự án không mặc nhiên cần truy cập tất cả dự án khác.

Thiết kế quyền dự án theo vai trò:

| Vai trò | Quyền phù hợp | Quyền cần kiểm soát riêng |
|---|---|---|
| Project owner | Quản lý thành viên và tài nguyên trong phạm vi dự án | Quyền quản trị tổ chức, quản trị tenant hoặc production toàn công ty |
| Maintainer | Quản lý repository, review thay đổi và cấu hình pipeline theo phân công | Thay đổi policy chung, cấp secret ngoài dự án, tự phê duyệt phát hành rủi ro cao |
| Developer | Đóng góp mã, mở pull request, chạy kiểm tra | Sửa branch bảo vệ, quản lý runner đặc quyền, phát hành production |
| Security reviewer | Xem kết quả scan, policy và bằng chứng phát hành | Sửa mã hoặc bỏ qua security gate mà không có quy trình ngoại lệ |
| Auditor | Đọc log, cấu hình và bằng chứng kiểm soát | Sửa workflow, secret, artifact hoặc môi trường |

Các biện pháp nên áp dụng:

- Mỗi dự án có owner chính và owner dự phòng; xác định người chịu trách nhiệm cho repository, pipeline, registry và môi trường.
- Tách namespace hoặc repository package theo dự án. Quyền publish của project A không nên ghi được vào package của project B.
- Tạo service account riêng cho tích hợp của dự án. Không dùng một token bot toàn tổ chức cho các dự án không cùng mức tin cậy.
- Quy định cách dự án sử dụng runner dùng chung. Runner tổ chức có thể phục vụ nhiều dự án, nhưng job không tin cậy không được chia sẻ workspace, credential hoặc quyền truy cập mạng với job phát hành.
- Rà soát thành viên và quyền khi dự án chuyển nhóm, kết thúc hoặc thay đổi chủ sở hữu. Xóa quyền cũ và thu hồi credential của pipeline không còn hoạt động.

Nếu nhiều sản phẩm có vòng đời phát hành, dữ liệu hoặc nhóm vận hành khác nhau, việc gom chúng vào một project chỉ vì tiện quản lý có thể làm quyền quá rộng. Ngược lại, chia project quá nhỏ nhưng vẫn cấp một nhóm quản trị chung có quyền toàn bộ sẽ tạo nhiều đơn vị hành chính mà không giảm rủi ro. Cần phân chia theo ranh giới trách nhiệm và mức độ tin cậy thực tế.

## 5. Ranh giới ở cấp kho mã

Repository là nơi chứa cả mã ứng dụng lẫn logic điều khiển pipeline. Người có quyền thay đổi workflow có thể thay đổi lệnh được thực thi, cách lấy secret, nơi gửi artifact hoặc quyền token của job. Vì thế, quyền ghi source và quyền sửa workflow là quyền có ảnh hưởng trực tiếp đến chuỗi cung ứng phần mềm.

### Bảo vệ thay đổi source và workflow

- Bảo vệ branch mặc định và branch phát hành; yêu cầu pull request, review độc lập, kiểm tra bắt buộc và quy tắc chống force-push hoặc xóa branch ngoài quy trình.
- Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu chủ sở hữu phù hợp review thư mục workflow, script build/deploy, policy, dependency lockfile và cấu hình runner.
- Giới hạn quyền tạo, sửa và xóa tag phát hành. Nếu tag được dùng làm căn cứ phát hành, cần quy tắc bảo vệ và xác minh commit được tag trỏ tới.
- Xem pull request từ fork và contributor chưa được tin cậy là đầu vào không tin cậy. Không cấp secret hoặc token ghi cho workflow thực thi mã đó.
- Rà soát workflow tái sử dụng và action bên thứ ba. Một workflow trung tâm có quyền cao có thể trở thành điểm tập trung rủi ro cho mọi repository gọi nó.
- Tránh cho mã từ pull request chạy trong ngữ cảnh có quyền cao. Với GitHub Actions, cần đánh giá kỹ `pull_request_target` và mọi bước checkout hoặc thực thi mã của pull request trong event này.

### Tách quyền theo repository

Không nên giả định các repository trong cùng tổ chức có cùng mức tin cậy. Repository thư viện công khai, repository thử nghiệm, repository hạ tầng và repository chứa logic phát hành production có bề mặt rủi ro khác nhau. Hãy áp dụng policy và runner tương ứng, đặc biệt khi workflow có thể truy cập mạng nội bộ hoặc secret.

Với monorepo, quyền theo thư mục và CODEOWNERS có thể giúp phân chia trách nhiệm review, nhưng chúng không nhất thiết tạo ranh giới bảo mật runtime. Nếu các job build của nhiều thành phần dùng chung token, runner, cache hoặc artifact store, một thành phần bị xâm nhập có thể ảnh hưởng thành phần khác. Khi cần cô lập thực sự, tách job, credential, runner, artifact và quyền triển khai theo service.

Với repository riêng tư được nhiều dự án sử dụng, cần quản lý quyền consumer rõ ràng. Quyền đọc source không nên đồng nghĩa với quyền thay đổi pipeline hoặc phát hành package. Nếu workflow trung tâm được dùng lại, pin phiên bản bất biến, review thay đổi và giới hạn quyền mà workflow được gọi có thể yêu cầu.

## 6. Ranh giới giữa các môi trường

Các môi trường phản ánh mức rủi ro và mục đích vận hành khác nhau. Development có thể chấp nhận dữ liệu giả lập và thay đổi thường xuyên; staging cần mô phỏng cấu hình phát hành; production chứa dữ liệu và dịch vụ thực tế nên yêu cầu quyền, giám sát và phê duyệt chặt hơn.

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Mục đích | Phát triển và kiểm tra sớm | Xác nhận ứng viên phát hành | Phục vụ người dùng và dữ liệu thật |
| Danh tính deploy | Tài khoản dev giới hạn project | Tài khoản staging riêng | Workload identity riêng, quyền theo service/resource |
| Secret | Dữ liệu giả lập, credential giới hạn | Credential staging, dữ liệu đã kiểm soát | Secret production, chỉ job được duyệt mới nhận |
| Nguồn artifact | Build hoặc artifact thử nghiệm | Artifact đã qua test và gate | Cùng digest đã xác minh và được promote |
| Phê duyệt | Theo quy trình nhóm | Có thể yêu cầu reviewer hoặc release owner | Approval độc lập và chính sách change/release |
| Mạng và dữ liệu | Cô lập, không truy cập production nếu không cần | Giới hạn kết nối đến hệ thống kiểm thử | Network policy chặt, truy cập theo allowlist và nhu cầu |
| Kiểm toán | Log build/test | Log xác nhận release candidate | Log approval, identity, digest, thay đổi và kết quả deploy |

Không chia môi trường chỉ bằng tên biến `ENV=production`. Cần có cơ chế thực thi tại identity provider, cloud account/subscription, cluster, namespace, secret store, network và deployment platform. Một pipeline có thể truyền nhầm biến môi trường; quyền thực tế phải bị giới hạn ở phía hệ thống đích.

### Tách biệt credential và dữ liệu

- Mỗi môi trường có secret store hoặc namespace credential riêng; token staging không được phép truy cập tài nguyên production.
- Dùng workload identity hoặc OIDC federation với điều kiện ràng buộc tới repository, branch, workflow và environment phù hợp. Kiểm tra issuer, audience và các claim được nền tảng phát hành.
- Không sao chép dữ liệu production xuống development hoặc staging nếu chưa có cơ chế giảm nhạy cảm, phê duyệt và kiểm soát truy cập tương ứng.
- Hạn chế kết nối mạng giữa môi trường. Một job ở development không nên có đường truy cập trực tiếp vào metadata service, database hoặc control plane production.
- Tách quyền deploy và quyền phê duyệt. Người hoặc danh tính tạo release candidate không nên tự động có quyền phê duyệt chính release đó khi chính sách yêu cầu kiểm soát độc lập.

### Promote artifact qua môi trường

Quy trình đáng tin cậy build một artifact từ source revision đã xác định, tính digest và tạo provenance. Sau đó cùng artifact đó được promote qua development, staging và production. Mỗi môi trường xác minh lại digest, provenance, policy và điều kiện phê duyệt trước khi nhận artifact.

Build lại ở mỗi môi trường có thể làm nội dung khác với bản đã kiểm thử. Nếu bắt buộc phải build lại vì khác cấu hình hoặc dữ liệu, cần xác định chính xác phần thay đổi, tạo bằng chứng nguồn gốc mới và chạy lại các kiểm tra cần thiết. Không dùng tên file hoặc tag mutable làm căn cứ duy nhất để nhận diện artifact.

## 7. Kiểm soát các đường đi xuyên ranh giới

Rủi ro thường xuất hiện ở điểm nối giữa các miền: thành viên tổ chức truy cập project, workflow repository gọi workflow trung tâm, job tải package từ registry, build job gửi artifact sang môi trường hoặc deploy job nhận token từ identity provider. Mỗi đường nối cần được mô hình hóa và kiểm tra riêng.

| Đường đi | Rủi ro thường gặp | Kiểm soát cần có |
|---|---|---|
| Tài khoản cá nhân → tổ chức | Tài khoản bị chiếm hoặc còn quyền sau khi nhân sự rời đi | SSO/MFA, nhóm tập trung, quy trình offboarding, audit đăng nhập |
| Nhóm tổ chức → dự án | Thành viên nhóm có quyền vượt quá trách nhiệm dự án | Nhóm theo vai trò, quyền dự án rõ ràng, rà soát membership |
| Pull request → workflow có quyền | Mã không tin cậy đọc secret hoặc lấy token ghi | Quyền read-only, không secret, runner cô lập, review workflow |
| Repository → workflow dùng lại | Workflow trung tâm được gọi với đầu vào không tin cậy hoặc quyền quá cao | Pin ref bất biến, giới hạn input, kiểm soát caller/callee và quyền job |
| Build → registry | Artifact hoặc package bị ghi đè, giả mạo hoặc phát hành sai namespace | Credential publish theo project, digest, provenance, immutability và audit |
| CI identity → cloud | Trust policy chấp nhận token từ repository hoặc branch không tin cậy | OIDC claim conditions, audience riêng, role scope nhỏ và token ngắn hạn |
| Staging → production | Artifact chưa xác minh hoặc approval không gắn với nội dung triển khai | Promote digest bất biến, gate, approval và xác minh ngay trước deploy |
| Runner → mạng nội bộ | Mã build có thể truy cập dịch vụ quản trị hoặc dữ liệu ngoài phạm vi | Network segmentation, egress allowlist, runner pool theo mức tin cậy |

Không nên dựa vào một kiểm soát duy nhất. Ví dụ, approval cho production không bù được việc artifact có thể bị thay đổi sau khi duyệt; OIDC không bảo đảm an toàn nếu trust policy cho phép mọi repository; runner riêng cũng không bảo vệ được secret nếu job không tin cậy được cấp secret đó.

## 8. Danh tính liên kết giữa CI và hệ thống đích

OIDC federation cho phép workload trong CI chứng minh danh tính với cloud hoặc dịch vụ bên ngoài mà không lưu access key dài hạn trong repository. Tuy nhiên, token OIDC chỉ là bằng chứng danh tính; hệ thống đích phải áp dụng trust policy để quyết định token nào được đổi thành quyền truy cập.

Trust policy nên ràng buộc các thuộc tính phù hợp:

- **Issuer:** chỉ chấp nhận nhà cung cấp danh tính CI đã cấu hình.
- **Audience:** token được phát hành cho đúng dịch vụ hoặc role mong muốn.
- **Organization và repository:** giới hạn repository được phép yêu cầu danh tính.
- **Ref hoặc branch:** chỉ branch/tag đã bảo vệ hoặc ref phát hành hợp lệ được phép.
- **Environment:** production role chỉ tin cậy job gắn với environment production có policy bảo vệ.
- **Workflow identity:** nếu nền tảng hỗ trợ, giới hạn workflow hoặc reusable workflow đã được review và pin.
- **Thời hạn và scope:** token ngắn hạn, quyền trên đúng project, account, namespace hoặc resource.

Claim và định dạng `subject` khác nhau theo nền tảng, cấu hình và phiên bản. Cần xem token thực tế trong môi trường thử nghiệm và tài liệu của nhà cung cấp để viết điều kiện chính xác; không sao chép một mẫu claim mà chưa xác minh. Tránh điều kiện wildcard quá rộng như chấp nhận mọi repository trong một tổ chức nếu chỉ một repository phát hành cần quyền đó.

Ví dụ chính sách dưới đây là mô tả logic, không phải cú pháp cấu hình của một cloud provider:

```yaml
federated_identity:
  issuer: trusted-ci-provider
  audience: deploy-service
  repository: company/payments-api
  ref: refs/heads/main
  environment: production
  workflow: .github/workflows/release.yml
  token_ttl: short-lived
permissions:
  resources:
    - production/payments-api
  actions:
    - deploy
    - read-release-status
```

Trong ví dụ, chỉ release workflow của repository đã xác định, chạy từ branch đã bảo vệ và được gắn với environment production mới có thể yêu cầu danh tính deploy. Quyền nhận được chỉ áp dụng cho service payments-api. Cần cấu hình thêm approval và xác minh artifact ở pipeline; trust policy không tự kiểm tra chất lượng hay provenance của bản dựng.

## 9. Bảo vệ workflow và runner dùng chung

Workflow trung tâm, runner pool và action nội bộ giúp chuẩn hóa cách build, scan và deploy, nhưng cũng có thể tạo rủi ro lan truyền nếu chúng có quyền rộng hoặc không kiểm soát caller.

Với workflow dùng lại:

- Xác định repository nào được phép gọi và input nào được chấp nhận. Không coi mọi caller cùng tổ chức là đáng tin như nhau.
- Pin workflow theo commit SHA hoặc phiên bản bất biến; cập nhật qua review và kiểm tra tác động tới caller.
- Cấp quyền ở job cần thiết và truyền secret tường minh. Tránh kế thừa toàn bộ secret hoặc token của caller khi không cần.
- Không thực thi script hoặc checkout nội dung caller không tin cậy trong job có quyền ký, publish hoặc deploy.
- Ghi lại workflow nguồn, caller, commit và danh tính chạy để điều tra khi có sự cố.

Với runner dùng chung:

- Chia pool theo mức tin cậy và loại tài nguyên có thể truy cập. Job từ fork không chạy trên pool có quyền mạng nội bộ hoặc credential nhạy cảm.
- Ưu tiên runner tạm thời, workspace riêng và hủy trạng thái sau job. Không để token, file, process hoặc cache từ job trước ảnh hưởng job sau.
- Giới hạn network egress; tránh gắn Docker socket, host filesystem hoặc credential quản trị vào job thông thường.
- Tách cache và artifact trung gian theo repository, branch và mức tin cậy. Kiểm tra tính toàn vẹn trước khi job tin cậy sử dụng dữ liệu do job khác tạo.
- Nếu runner được quản trị tập trung, quyền quản trị runner phải được tách khỏi quyền quản lý repository và quyền deploy production.

## 10. Ví dụ luồng phát hành có ranh giới rõ ràng

Giả sử tổ chức có nhiều dự án, trong đó dự án Payments quản lý repository `payments-api` và triển khai service vào staging rồi production. Luồng có thể được thiết kế như sau:

1. Contributor mở pull request. Workflow chỉ đọc source, chạy lint/test và scan trên runner cô lập. Không có secret production, quyền publish hoặc quyền truy cập mạng nội bộ.
2. Maintainer và owner phù hợp review source, workflow, dependency và policy. Branch bảo vệ chỉ nhận thay đổi sau khi các kiểm tra bắt buộc đạt.
3. Push lên branch tin cậy kích hoạt build. Job dùng identity build riêng, đọc source và dependency đã khóa, tạo artifact, digest, SBOM và provenance.
4. Artifact được lưu trong namespace registry của dự án Payments. Credential chỉ ghi đúng package đó; registry lưu audit và ngăn ghi đè phiên bản phát hành.
5. Release job xác minh provenance, digest, security gate và chính sách phát hành. Cùng digest được promote lên staging để kiểm thử tích hợp.
6. Khi staging đạt yêu cầu, release owner phê duyệt production. Deploy job lấy OIDC token với audience và claim phù hợp, chỉ truy cập tài nguyên Payments production.
7. Trước khi deploy, job xác minh lại digest và provenance. Hệ thống ghi actor, workflow run, commit, digest, approval, môi trường, kết quả và thời điểm.
8. Nếu phát hiện sự cố, nhóm có thể thu hồi identity, chặn digest hoặc phiên bản bị ảnh hưởng, rollback về artifact đã xác minh và truy vết các lần triển khai liên quan.

Luồng này tạo các điểm kiểm tra ở cả bốn cấp: tổ chức quản lý danh tính và policy; dự án quản lý owner và namespace; repository kiểm soát source và workflow; environment kiểm soát credential, approval và tài nguyên đích.

## 11. Các cấu hình làm mất ranh giới

| Cấu hình | Vì sao ranh giới không còn hiệu lực | Điều chỉnh |
|---|---|---|
| Token quản trị tổ chức nằm trong secret của nhiều repository | Mã chạy trong một repository có thể tác động toàn tổ chức | Dùng identity riêng, quyền theo dự án và token ngắn hạn |
| Mọi dự án dùng chung service account cloud | Một dự án bị xâm nhập có thể truy cập tài nguyên dự án khác | Tách service identity và scope theo project/resource |
| Repository thử nghiệm dùng runner production | Mã thử nghiệm có đường vào mạng và credential nhạy cảm | Tách runner pool và giới hạn network |
| Pull request được cấp secret hoặc token ghi | Mã do contributor kiểm soát có thể lấy credential | Không cấp secret, giới hạn token, kiểm soát event và workflow |
| Workflow trung tâm được tham chiếu bằng tag mutable | Nội dung workflow có thể đổi mà caller không nhận biết | Pin commit SHA và review cập nhật |
| Mọi environment dùng cùng credential | Quyền staging có thể trở thành quyền production | Credential và identity riêng cho từng environment |
| Deploy theo tag artifact có thể ghi đè | Artifact sau approval có thể khác artifact đã duyệt | Dùng digest, registry bất biến và xác minh trước deploy |
| Approval chỉ gắn với lần chạy, không gắn digest | Nội dung thực tế triển khai có thể thay đổi sau khi duyệt | Gắn approval với commit, digest và release metadata |
| Nhóm thành viên không được rà soát | Quyền cũ tồn tại sau khi đổi vai trò hoặc rời dự án | Quy trình offboarding và access review định kỳ |
| Runner dùng chung cache giữa job không tin cậy và tin cậy | Dữ liệu đầu vào build có thể bị đầu độc qua cache | Phân vùng cache, kiểm tra nguồn và tính toàn vẹn |

Một dấu hiệu khác là policy chỉ được mô tả trong tài liệu nhưng không có cơ chế cưỡng chế. Ví dụ, quy định “chỉ release manager được deploy production” không đủ nếu mọi developer đều có thể lấy credential hoặc gọi API deploy trực tiếp. Phải thực thi quy định ở identity provider và hệ thống đích, đồng thời kiểm tra đường truy cập thay thế.

## 12. Cách thiết kế và kiểm chứng ranh giới

Có thể triển khai theo quy trình sau:

1. **Kiểm kê miền và tài sản.** Liệt kê tổ chức/tenant, dự án, repository, workflow, runner, registry, secret store, cloud account, cluster và environment. Ghi chủ sở hữu cùng mức nhạy cảm.
2. **Vẽ luồng truy cập và luồng artifact.** Xác định người dùng, job và service identity đi từ miền nào sang miền nào; dữ liệu, token và artifact nào đi qua mỗi điểm nối.
3. **Phân loại mức tin cậy.** Phân biệt contributor bên ngoài, thành viên nội bộ, branch chưa bảo vệ, branch đã bảo vệ, workflow phát hành và deploy production. Ghi rõ giả định tin cậy cho từng nhóm.
4. **Xác định policy tại từng lớp.** Đặt policy danh tính ở tổ chức, quyền tài nguyên ở dự án, kiểm soát source/workflow ở repository và approval/credential ở environment.
5. **Thu hẹp quyền xuyên miền.** Mỗi kết nối chỉ có hành động, tài nguyên, điều kiện và thời hạn cần thiết. Không dùng wildcard nếu có thể ràng buộc cụ thể hơn.
6. **Bảo vệ dữ liệu đi qua.** Xác thực nguồn, kiểm tra input, dùng digest/provenance cho artifact, bảo vệ secret và ghi audit log tại điểm chuyển giao.
7. **Kiểm thử quyền cho phép và từ chối.** Kiểm tra cả danh tính hợp lệ lẫn trường hợp không hợp lệ: repository sai, branch sai, audience sai, environment sai, token hết hạn, artifact sai digest và người không có quyền approval.
8. **Rà soát thay đổi và ngoại lệ.** Khi chuyển repository, đổi owner, thêm workflow dùng lại, thay runner hoặc tạo environment mới, đánh giá lại các ranh giới bị ảnh hưởng. Mọi ngoại lệ phải có owner, lý do, phạm vi và ngày hết hạn.

### Ma trận kiểm chứng tối thiểu

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Thành viên dự án A truy cập registry của dự án B | Bị từ chối nếu không được cấp quyền rõ ràng |
| Contributor fork gửi pull request | Chỉ chạy job không có secret và quyền ghi nhạy cảm |
| Workflow từ repository chưa được phê duyệt yêu cầu cloud identity | Trust policy từ chối token |
| Token staging gọi API production | Bị từ chối ở hệ thống đích |
| Artifact có digest khác release metadata | Security gate hoặc deploy job từ chối |
| Provenance được ký bởi builder ngoài danh sách tin cậy | Không được promote lên môi trường nhạy cảm |
| Người không có vai trò reviewer phê duyệt production | Approval không được chấp nhận |
| Thành viên bị loại khỏi tổ chức | Quyền tổ chức, dự án và credential cá nhân liên quan được thu hồi |
| Job không tin cậy đọc cache của release job | Không truy cập được cache tin cậy |

Kiểm thử nên dùng cả log nền tảng, quyền hiệu lực ở hệ thống đích và một lần chạy thực tế. Một cấu hình YAML trông có vẻ giới hạn quyền không chứng minh được token hoặc role thực sự bị giới hạn như mong đợi.

## 13. Kiểm toán và ứng phó khi ranh giới bị vượt qua

Nhật ký cần giúp nối được hành động với danh tính, tài nguyên và artifact cụ thể. Tùy nền tảng, cần thu thập:

- Sự kiện đăng nhập, MFA, thay đổi thành viên và thay đổi nhóm ở cấp tổ chức.
- Thay đổi quyền dự án, service account, ứng dụng tích hợp và policy.
- Thay đổi branch protection, CODEOWNERS, workflow, secret và runner ở cấp repository.
- Workflow run, event nguồn, commit, runner identity, token audience, kết quả scan và security gate.
- Artifact digest, provenance, chữ ký, SBOM, registry event và thao tác promote.
- Người phê duyệt, environment, identity deploy, tài nguyên đích, kết quả và thời điểm triển khai.

Khi nghi ngờ một ranh giới bị vượt qua, xác định miền bị ảnh hưởng và các miền có thể bị tiếp cận thông qua quyền kế thừa hoặc kết nối dùng chung. Thu hồi token và session liên quan, vô hiệu hóa ứng dụng hoặc service identity bị xâm phạm, cô lập runner, chặn artifact/digest nghi vấn và tạm dừng promotion khi cần. Truy vết các repository, project và environment mà danh tính đó có thể truy cập; kiểm tra cả cache, registry và credential đã được sử dụng.

Sau khi xử lý, sửa trust policy và quyền tại đúng lớp, tái tạo credential nếu cần, khôi phục từ artifact đã xác minh và kiểm thử lại các trường hợp bị từ chối. Ghi nhận nguyên nhân gốc, thời gian tồn tại của quyền, các tài nguyên bị ảnh hưởng và biện pháp ngăn tái diễn. Mục tiêu là để một sự cố trong một repository hoặc project không tự động mở đường tới toàn tổ chức và production.

## 14. Câu hỏi tự đánh giá

- Tổ chức có thể chứng minh ai là thành viên, nhóm nào có quyền quản trị và ứng dụng bên thứ ba nào đang được cấp quyền không?
- Mỗi dự án có owner, service identity và namespace tài nguyên riêng không?
- Thay đổi workflow, script build/deploy và policy có được review bởi người chịu trách nhiệm không?
- Repository không tin cậy có thể chạy trên runner nội bộ hoặc đọc cache của job phát hành không?
- Token OIDC có ràng buộc repository, ref, workflow, audience và environment cụ thể không?
- Staging có thể truy cập secret hoặc tài nguyên production không?
- Artifact được promote có giữ nguyên digest từ build đến production và có provenance được xác minh không?
- Approval có gắn với commit và digest thực tế sẽ được triển khai không?
- Có thể truy vết từ một lần deploy ngược về workflow run, repository, commit, builder và người phê duyệt không?
- Khi nhân sự rời tổ chức hoặc dự án đổi owner, quyền và credential cũ được thu hồi bằng quy trình nào?

Các chỉ số hữu ích gồm tỷ lệ repository áp dụng policy branch/workflow, tỷ lệ service identity có scope theo dự án, số credential dùng chung giữa môi trường, tỷ lệ deploy production có provenance hợp lệ, số runner chia sẻ giữa các mức tin cậy và thời gian thu hồi quyền khi có thay đổi nhân sự hoặc sự cố. Cần xem các chỉ số này cùng bằng chứng từ hệ thống thực thi và các lần kiểm thử từ chối; trạng thái cấu hình xanh trên dashboard không tự chứng minh ranh giới đã được bảo vệ.
