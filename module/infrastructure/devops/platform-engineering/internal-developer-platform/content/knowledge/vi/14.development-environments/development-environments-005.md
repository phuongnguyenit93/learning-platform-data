# Cấp quyền truy cập tạm mà không phát tán bí mật dùng chung

Lập trình viên cần truy cập nhiều hệ thống để phát triển và kiểm thử: repository, registry, database, cloud account, cluster, message broker, secrets manager và môi trường chạy ứng dụng. Nếu mỗi nhóm chia sẻ một bộ mật khẩu, token hoặc SSH key dùng chung, việc bắt đầu công việc có vẻ đơn giản nhưng tổ chức sẽ khó biết ai đã sử dụng quyền, khó thu hồi khi một người rời nhóm và khó giới hạn tác động khi bí mật bị lộ.

Internal Developer Platform (IDP) nên cung cấp cách cấp quyền theo danh tính, đúng phạm vi và trong thời gian cần thiết. Người dùng xác thực bằng danh tính cá nhân; workload sử dụng danh tính máy riêng; nền tảng cấp credential ngắn hạn hoặc token được giới hạn theo nhiệm vụ. Bí mật được lưu và phân phối qua cơ chế có kiểm soát, thay vì được sao chép vào chat, file cấu hình, biến môi trường dùng chung hoặc repository.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, cấp quyền truy cập tạm (temporary access) giúp nhóm phát triển tự phục vụ mà vẫn duy trì least privilege, audit và khả năng thu hồi. Bài học này trình bày các mô hình truy cập, cách dùng identity federation và secrets manager, quy trình just-in-time, cách bảo vệ môi trường phát triển và những bước cần thiết để chuyển khỏi bí mật dùng chung.

## 1. Vấn đề của bí mật dùng chung

Bí mật (secret) là thông tin xác thực hoặc dữ liệu nhạy cảm cho phép một chủ thể truy cập hệ thống hay giải mã thông tin. Ví dụ gồm mật khẩu, API token, access key, private key, certificate private key, connection string có mật khẩu và signing key.

Bí mật dùng chung thường xuất hiện khi một nhóm tạo một tài khoản kỹ thuật rồi gửi thông tin đăng nhập cho nhiều người, hoặc khi một pipeline và nhiều môi trường cùng sử dụng một access key dài hạn.

Những rủi ro thường gặp:

- **Không quy được trách nhiệm:** hệ thống chỉ ghi nhận một tài khoản chung, không biết người nào thực hiện hành động.
- **Thu hồi khó khăn:** khi một thành viên rời nhóm hoặc nghi ngờ lộ bí mật, phải thay credential ở mọi nơi đang sử dụng.
- **Quyền quá rộng:** một key có thể cấp quyền cho nhiều dự án, môi trường hoặc thao tác hơn mức cần thiết.
- **Thời gian tồn tại dài:** credential không hết hạn tự nhiên và có thể bị quên trong máy cá nhân, script hoặc runner.
- **Phát tán ngoài kiểm soát:** bí mật bị sao chép vào chat, ticket, wiki, file `.env`, log hoặc repository.
- **Khó phân tách môi trường:** cùng một credential được dùng ở development, staging và production.
- **Khó điều tra:** không có lịch sử cấp, đọc, sử dụng và thu hồi gắn với một danh tính cụ thể.

Vấn đề cốt lõi không chỉ là nơi lưu secret. Tổ chức cần kiểm soát ai được yêu cầu quyền, ai cấp quyền, quyền có phạm vi nào, credential sống bao lâu, được sử dụng ở đâu và cách thu hồi khi không còn cần.

## 2. Nguyên tắc thiết kế truy cập tạm

Một mô hình truy cập an toàn nên áp dụng các nguyên tắc sau:

1. **Danh tính riêng cho từng chủ thể:** người dùng dùng danh tính cá nhân; mỗi workload hoặc automation có workload identity riêng.
2. **Least privilege:** chỉ cấp đúng hành động, tài nguyên và phạm vi cần thiết.
3. **Just in time:** chỉ cấp quyền khi có nhu cầu và trong thời gian giới hạn.
4. **Credential ngắn hạn:** ưu tiên token hoặc credential tự hết hạn thay cho key dài hạn.
5. **Không chia sẻ bí mật qua kênh thủ công:** người dùng nhận quyền qua identity provider, broker hoặc secrets manager.
6. **Phân tách môi trường:** quyền và credential development, staging, production được tách biệt.
7. **Có thể truy vết:** ghi nhận yêu cầu, quyết định, chủ thể, phạm vi, thời điểm và kết quả sử dụng.
8. **Thu hồi được:** có cơ chế revoke, disable hoặc rotate khi hết hạn, thay đổi vai trò hoặc xảy ra sự cố.
9. **Tự động hóa an toàn:** workflow kiểm tra quyền và policy ở phía server, không dựa vào giao diện người dùng.
10. **Giảm thiểu dữ liệu bí mật:** chỉ tiết lộ secret cho thành phần thực sự cần sử dụng và trong khoảng thời gian ngắn nhất có thể.

Temporary access không có nghĩa mọi quyền đều chỉ tồn tại vài phút. Thời hạn cần tương xứng với công việc. Một phiên truy cập production để xử lý sự cố có thể kéo dài một giờ; quyền đọc log development có thể được cấp theo vai trò ổn định hơn. Điều quan trọng là quyền có owner, mục đích, phạm vi và cơ chế rà soát.

## 3. Phân biệt danh tính, quyền và credential

Ba khái niệm cần được tách biệt:

- **Danh tính (identity):** chủ thể đang truy cập, ví dụ một nhân viên, service account hoặc workload.
- **Quyền (permission):** hành động mà chủ thể được phép thực hiện trên tài nguyên cụ thể.
- **Credential:** bằng chứng kỹ thuật được dùng để chứng minh danh tính hoặc lấy quyền, ví dụ token, certificate hay key.

Một người dùng có thể xác thực qua SSO bằng danh tính cá nhân, sau đó nhận quyền tạm thời vào một cloud role. Credential của phiên có thể là token ngắn hạn; policy của role quyết định người dùng làm được gì. Khi phiên hết hạn, token không còn hợp lệ và quyền tạm thời kết thúc theo cơ chế của hệ thống.

Không nên nhầm việc có credential với việc được phép làm mọi thứ. Token có thể xác thực một danh tính nhưng authorization vẫn cần kiểm tra action, resource, environment và context. Tương tự, việc lưu token trong secrets manager không tự làm cho token có quyền phù hợp; policy của token vẫn cần giới hạn.

## 4. Các mô hình cấp quyền tạm

### 4.1. Identity federation

Identity federation cho phép một hệ thống tin cậy danh tính đã được xác thực bởi một identity provider khác. Thay vì tạo một mật khẩu hoặc key riêng cho mỗi hệ thống, người dùng hoặc workload dùng danh tính từ nguồn được tin cậy để nhận token hoặc credential phù hợp.

Ví dụ, nhân viên đăng nhập qua hệ thống SSO của tổ chức. Cloud provider tin cậy identity provider đó và cho phép người dùng nhận một role có thời hạn dựa trên nhóm hoặc claim trong token. Người dùng không cần giữ access key dài hạn của cloud account.

### 4.2. Short-lived credentials

Credential ngắn hạn có thời gian sống giới hạn. Ví dụ access token, session credential hoặc certificate có thời hạn. Khi hết hạn, chủ thể cần xác thực hoặc trao đổi token lại theo policy.

Ưu điểm là giảm khoảng thời gian credential bị lạm dụng nếu bị lộ. Tuy nhiên, short-lived không thay thế least privilege, bảo vệ token trong lúc sử dụng hoặc khả năng revoke khi cần.

### 4.3. Just-in-time access

Just-in-time (JIT) access cấp quyền khi người dùng có nhu cầu cụ thể. Người dùng gửi yêu cầu nêu tài nguyên, hành động, lý do và thời hạn. Workflow xác thực, kiểm tra policy, yêu cầu phê duyệt nếu cần, sau đó cấp role hoặc credential tạm.

JIT phù hợp với quyền đặc quyền, truy cập production, thao tác hỗ trợ và những quyền không cần tồn tại liên tục.

### 4.4. Brokered access

Access broker là thành phần trung gian xác thực người dùng hoặc workload, kiểm tra policy rồi cấp hoặc sử dụng credential thay mặt chủ thể. Người dùng có thể kết nối qua proxy hoặc API mà không cần nhìn thấy credential gốc.

Ví dụ, một database access broker xác thực danh tính SSO, kiểm tra quyền vào database staging và tạo session database ngắn hạn. Broker ghi audit theo người dùng và thu hồi session khi hết hạn.

### 4.5. Dynamic secrets

Dynamic secrets là credential được tạo theo yêu cầu, thường gắn với một lease hoặc thời hạn. Ví dụ, secrets manager có thể tạo database user với quyền đọc một schema trong 30 phút. Khi lease hết hạn hoặc bị thu hồi, user đó bị disable hoặc xóa theo cơ chế của backend.

Dynamic secret giảm nhu cầu dùng một mật khẩu tĩnh chung, nhưng backend phải hỗ trợ tạo và thu hồi credential đúng cách. Cần theo dõi lease bị bỏ quên, lỗi revoke và tài khoản tạm còn tồn tại.

## 5. Identity federation cho người dùng và workload

### 5.1. Người dùng qua SSO

Với người dùng, luồng phổ biến là:

1. Người dùng đăng nhập qua identity provider của tổ chức.
2. Identity provider xác thực danh tính và có thể áp dụng MFA hoặc điều kiện thiết bị.
3. IDP nhận thông tin danh tính và nhóm/claim đã được xác thực.
4. Người dùng chọn tài nguyên hoặc thao tác cần thực hiện.
5. Authorization service kiểm tra quyền và policy.
6. Hệ thống cấp session hoặc credential ngắn hạn nếu được phép.
7. Hành động được thực hiện và ghi audit theo danh tính cá nhân.

Không nên chỉ dựa vào email hoặc tên hiển thị trong token để quyết định quyền nếu tổ chức có định danh subject ổn định. Cần xác minh issuer, audience, thời hạn token, chữ ký và các claim cần thiết.

### 5.2. Workload identity

Workload identity là danh tính được cấp cho ứng dụng, job hoặc service đang chạy. Ví dụ một Kubernetes service account, cloud workload identity hoặc danh tính được cấp cho CI job.

Một workload có thể chứng minh danh tính qua token được nền tảng cấp, certificate hoặc federation với identity provider. Hệ thống đích xác minh danh tính và cấp quyền tương ứng. Điều này giúp workload truy cập database, object storage hoặc cloud API mà không cần nhúng access key dài hạn vào image.

Mỗi workload hoặc nhóm workload cần danh tính có phạm vi rõ. Không nên dùng một service account quản trị chung cho mọi pipeline và dịch vụ. Nếu một workload bị xâm nhập, quyền riêng biệt giúp giới hạn phạm vi tác động.

### 5.3. Phân biệt người dùng và workload

Người dùng tương tác trực tiếp và có thể cần MFA, JIT approval hoặc session có điều kiện. Workload hoạt động tự động và cần identity gắn với môi trường chạy, namespace, repository hoặc pipeline context. Không nên nhúng danh tính cá nhân vào automation để job chạy dưới quyền của một nhân viên cụ thể.

| Chủ thể | Danh tính nên dùng | Cơ chế cấp quyền phù hợp |
|---|---|---|
| Lập trình viên | Danh tính cá nhân qua SSO | Role hoặc session tạm theo nhóm và nhiệm vụ |
| Người trực vận hành | Danh tính cá nhân có MFA | JIT access, approval và session có thời hạn |
| CI job | Workload identity của pipeline/repository | Federation và token ngắn hạn theo job |
| Ứng dụng chạy trong cluster | Workload identity hoặc service account riêng | Token/certificate được cấp tự động và quyền tối thiểu |
| Automation nền tảng | Danh tính máy riêng cho workflow | Credential được broker hoặc cấp theo từng tác vụ |

## 6. Token exchange và quyền theo ngữ cảnh

Một mô hình thường dùng là token exchange: chủ thể xác thực với một hệ thống tin cậy rồi đổi token đó lấy credential dành cho một hệ thống hoặc tài nguyên đích.

Ví dụ, CI job có token OIDC chứng minh repository, branch hoặc workflow identity. Cloud provider xác minh issuer và claim, sau đó cấp session role ngắn hạn cho job. Không cần lưu cloud access key dài hạn trong CI secret store.

Các thuộc tính cần kiểm tra có thể gồm:

- `iss` (issuer): ai phát hành token.
- `sub` (subject): danh tính cụ thể của người dùng hoặc workload.
- `aud` (audience): token được phát hành cho hệ thống nhận nào.
- `exp` và `nbf`: thời điểm hết hạn và bắt đầu có hiệu lực.
- Claim về repository, project, branch, environment hoặc workflow nếu được tin cậy.
- Vai trò, nhóm hoặc thuộc tính thiết bị theo policy của tổ chức.

Không nên chấp nhận token chỉ vì nó có định dạng JWT. Hệ thống phải xác minh chữ ký, issuer, audience, thời hạn và các claim cần thiết. Claim chỉ có giá trị nếu issuer đáng tin cậy và quy tắc phát hành không cho người dùng giả mạo thuộc tính quan trọng.

### 6.1. Giới hạn audience và scope

Token nên được phát hành cho đúng audience và phạm vi cần dùng. Tránh token có thể sử dụng trên nhiều hệ thống không liên quan. Nếu API hỗ trợ scope hoặc resource restriction, chỉ yêu cầu các quyền cần thiết.

### 6.2. Không dùng token làm dữ liệu cấu hình lâu dài

Token ngắn hạn vẫn là credential. Không ghi token vào repository, artifact, log hoặc ticket. Không đưa token vào URL vì URL có thể xuất hiện trong log, browser history hoặc telemetry. Dùng header hoặc cơ chế truyền an toàn được hệ thống hỗ trợ.

## 7. Secrets manager và dynamic credentials

Secrets manager là hệ thống chuyên quản lý secret, policy truy cập, version, rotation và audit. IDP nên tích hợp secrets manager để workload hoặc người dùng được cấp secret khi cần thay vì lưu bản sao cố định trong nhiều nơi.

### 7.1. Các năng lực quan trọng

- Lưu secret được mã hóa và kiểm soát truy cập.
- Xác thực caller bằng identity thay vì một master key dùng chung.
- Policy theo path, secret, action, environment hoặc workload identity.
- Versioning và rotation.
- Lease, TTL và revoke cho dynamic secret.
- Audit việc đọc, ghi, rotate và revoke.
- Tích hợp với Kubernetes, CI/CD, cloud provider và ứng dụng.
- Khả năng khôi phục, backup và quản lý key mã hóa theo chính sách.

### 7.2. Cấp secret theo nhu cầu

Một workload khởi động có thể xác thực bằng workload identity, sau đó yêu cầu secrets manager cấp database credential ngắn hạn. Secret được đưa vào process hoặc volume được bảo vệ theo cơ chế phù hợp. Ứng dụng sử dụng credential trong thời gian lease và làm mới khi cần.

Không nên đưa secret vào image hoặc build artifact. Artifact cần có thể promote qua các môi trường mà không chứa credential riêng của từng môi trường. Secret được resolve ở runtime từ nguồn có thẩm quyền.

### 7.3. Dynamic database credentials

Secrets manager có thể kết nối database bằng tài khoản quản trị được bảo vệ, tạo user tạm với role cụ thể và trả credential cho workload. Khi lease hết hạn, hệ thống revoke user hoặc quyền tương ứng.

Thiết kế cần xác định:

- Role database được phép tạo và quyền của role đó.
- TTL tối đa và cơ chế renew.
- Cách revoke khi lease hết hạn hoặc yêu cầu bị hủy.
- Cách xử lý connection pool còn giữ session sau khi credential bị revoke.
- Theo dõi tài khoản tạm còn tồn tại do lỗi cleanup.

Nếu backend không hỗ trợ dynamic user, có thể dùng credential tĩnh được rotate định kỳ và cấp qua secrets manager, nhưng cần công bố rõ giới hạn và có kế hoạch giảm thời gian tồn tại.

## 8. JIT access workflow trong IDP

Một quy trình JIT có thể được tích hợp vào portal hoặc CLI. Người dùng chọn tài nguyên, quyền và thời hạn; nền tảng xử lý policy và phê duyệt rồi cấp session.

```mermaid
flowchart TD
    A[Người dùng đăng nhập SSO] --> B[Chọn tài nguyên và quyền cần thiết]
    B --> C[Khai báo lý do và thời hạn]
    C --> D[Xác thực danh tính, nhóm và MFA]
    D --> E[Đánh giá policy và rủi ro]
    E -->|Tự động được phép| F[Cấp role/session ngắn hạn]
    E -->|Cần duyệt| G[Gửi owner hoặc approver]
    G -->|Từ chối| H[Thông báo lý do]
    G -->|Chấp thuận| I[Kiểm tra lại điều kiện]
    I --> F
    F --> J[Truy cập tài nguyên]
    J --> K[Hết hạn hoặc revoke]
    K --> L[Ghi nhận kết quả và audit]
```

Một yêu cầu JIT nên có:

- Người yêu cầu và nhóm sở hữu.
- Tài nguyên, môi trường và hành động cụ thể.
- Lý do nghiệp vụ hoặc mã sự cố.
- Thời gian bắt đầu và thời hạn mong muốn.
- Quyền tối thiểu cần có.
- Kết quả kiểm tra policy và phê duyệt nếu có.
- Cách kết thúc session và xác nhận revoke.

### 8.1. Chọn thời hạn phù hợp

Thời hạn cần dựa trên công việc. Một phiên đọc log có thể cần thời gian ngắn; một thao tác migration có thể cần cửa sổ dài hơn nhưng phải có kiểm soát. Không nên cho phép người dùng tùy ý yêu cầu thời hạn rất dài mà không có lý do và policy.

Có thể áp dụng mức thời hạn tối đa theo loại quyền, môi trường và mức nhạy cảm. Khi hết hạn, session không được tiếp tục truy cập bằng credential cũ. Nếu cần thêm thời gian, người dùng yêu cầu gia hạn và hệ thống đánh giá lại quyền, policy và trạng thái công việc.

### 8.2. Thu hồi sớm

Quyền cần được thu hồi khi:

- Người dùng kết thúc công việc hoặc đóng incident.
- Người dùng rời nhóm hoặc thay đổi vai trò.
- Thiết bị hoặc phiên đăng nhập bị đánh giá không còn tin cậy.
- Có dấu hiệu credential bị lộ hoặc hoạt động bất thường.
- Owner hoặc security team yêu cầu thu hồi.
- Tài nguyên hoặc môi trường đã bị ngừng.

Thu hồi cần tác động tới session, token, role binding hoặc dynamic credential tùy cơ chế. Chỉ xóa yêu cầu trong portal không đủ nếu credential ở hệ thống đích vẫn còn hiệu lực.

## 9. Cấp quyền cho môi trường phát triển

Môi trường phát triển thường cần quyền linh hoạt để lập trình viên thử nghiệm, nhưng không nên trở thành vùng không kiểm soát.

### 9.1. Quyền theo môi trường

Tách identity, role và secret theo development, staging và production. Ví dụ, developer có thể tự tạo database development trong quota, có quyền deploy staging theo pipeline và chỉ nhận quyền production theo JIT khi nhiệm vụ yêu cầu.

Không dùng cùng một database password hoặc cloud key ở nhiều môi trường. Nếu một credential development bị lộ, nó không nên mở đường tới production.

### 9.2. Local development

Với ứng dụng chạy trên máy cá nhân, ưu tiên đăng nhập SSO hoặc dùng công cụ credential helper để lấy token ngắn hạn. Nếu ứng dụng cần truy cập database development, có thể dùng proxy hoặc broker xác thực người dùng và cấp session riêng.

File `.env` có thể hữu ích cho cấu hình local nhưng không nên được commit. Nếu chứa secret, cần bảo vệ quyền file, loại khỏi version control và có quy trình xóa/rotate khi bị lộ. Tốt hơn là công cụ phát triển lấy secret trực tiếp từ secrets manager hoặc dùng mock service không cần secret thật.

### 9.3. Dev container và preview environment

Dev container hoặc preview environment có thể được tạo tự động cho repository hoặc pull request. Workload identity nên gắn với environment ID và thời hạn. Khi môi trường hết hạn hoặc pull request đóng, workflow thu hồi credential, token, namespace và tài nguyên liên quan.

Không nên gắn credential của người tạo môi trường vào container để mọi người truy cập chung. Mỗi người dùng cần xác thực riêng; workload cần identity riêng cho các thao tác máy-máy.

## 10. Quyền cho CI/CD và automation

Pipeline thường cần truy cập source control, artifact registry, cloud account, cluster hoặc signing service. Lưu access key dài hạn trong CI variables tạo rủi ro nếu log, runner hoặc repository bị xâm nhập.

Một mô hình tốt hơn:

1. CI platform phát hành token workload identity cho job.
2. Token chứa claim về project/repository, branch, workflow và môi trường theo cấu hình tin cậy.
3. Cloud hoặc hệ thống đích xác minh token với issuer đã cấu hình.
4. Hệ thống cấp role ngắn hạn với quyền giới hạn.
5. Job sử dụng credential trong thời gian chạy.
6. Session hết hạn sau job hoặc được revoke khi workflow kết thúc.

### 10.1. Tách quyền build và deploy

Job build có thể cần đọc source, tải dependency và ghi artifact vào registry. Job deploy cần quyền cập nhật môi trường cụ thể. Không nên cấp quyền production deploy cho mọi job build hoặc mọi branch.

Có thể giới hạn federation theo repository, branch được bảo vệ, environment, workflow file hoặc approval state. Cần bảo đảm claim được xác minh đúng và người dùng không thể tạo một workflow giả để nhận quyền cao hơn.

### 10.2. Danh tính riêng cho từng pipeline

Tạo danh tính theo repository hoặc workload class giúp giảm blast radius. Nếu tất cả pipeline dùng một service account quản trị, việc xâm nhập một repository có thể ảnh hưởng toàn nền tảng.

### 10.3. Runner và môi trường thực thi

Runner xử lý job có thể tiếp xúc với token và secret trong lúc chạy. Cần dùng runner được quản lý, làm sạch workspace, giới hạn network egress, không tái sử dụng workspace giữa tenant không tin cậy và tránh để credential tồn tại sau job.

## 11. Broker và proxy để không lộ credential gốc

Trong một số trường hợp, người dùng hoặc ứng dụng không cần nhìn thấy credential của hệ thống đích. Access broker hoặc proxy có thể giữ credential gốc và thực hiện thao tác thay mặt chủ thể sau khi kiểm tra policy.

Ví dụ database access proxy:

- Người dùng xác thực qua SSO.
- Proxy xác định database và role được yêu cầu.
- Policy kiểm tra owner, environment, nhóm và thời hạn.
- Proxy tạo session hoặc credential database tạm.
- Kết nối được ghi nhận theo danh tính người dùng.
- Khi hết hạn, proxy đóng session và revoke credential nếu backend hỗ trợ.

Broker giảm phát tán secret nhưng trở thành thành phần quan trọng cần được bảo vệ và vận hành tốt. Cần có high availability, kiểm soát quyền của broker, audit, giới hạn kết nối và quy trình khi broker mất khả năng cấp quyền.

Không nên dùng proxy như một cách bỏ qua authorization của hệ thống đích. Broker phải thực thi policy rõ ràng và không cấp quyền vượt quá quyền được phép của người dùng.

## 12. Rotation, expiration và revocation

Ba hoạt động này bổ trợ nhau:

- **Expiration:** credential tự hết hạn tại thời điểm xác định.
- **Rotation:** thay credential hiện tại bằng credential mới theo lịch hoặc sự kiện.
- **Revocation:** vô hiệu hóa credential hoặc quyền trước thời hạn khi cần.

Credential ngắn hạn giảm nhu cầu rotation thủ công nhưng vẫn cần revocation khi xảy ra sự cố. Credential dài hạn chưa thể thay thế ngay cần được lưu trong secrets manager, giới hạn quyền, rotate theo chính sách và có owner.

### 12.1. Rotation không gây gián đoạn

Một quy trình rotation có thể tạo credential mới, cập nhật consumer, xác minh hoạt động rồi thu hồi credential cũ. Với hệ thống chỉ cho phép một credential tại một thời điểm, cần lên lịch chuyển đổi và chuẩn bị recovery.

### 12.2. Revocation và session đang hoạt động

Thu hồi token không nhất thiết kết thúc ngay mọi session đã được tạo nếu hệ thống đích không kiểm tra token liên tục. Cần hiểu cơ chế session, refresh token, connection pooling và cache quyền của hệ thống đích.

Với quyền nhạy cảm, có thể cần đóng session, disable user, xóa role binding hoặc rotate credential ở backend. Quy trình phải xác minh trạng thái sau revoke.

### 12.3. Lease của dynamic secret

Secrets manager có thể quản lý lease ID, TTL, renew và revoke. Workflow cần theo dõi lease được cấp cho request nào và thu hồi khi yêu cầu kết thúc. Nếu revoke thất bại, cần cảnh báo và hàng đợi xử lý lại thay vì đánh dấu hoàn tất.

## 13. Bảo vệ secret trong toàn bộ vòng đời

Secret có thể xuất hiện ở nhiều giai đoạn: tạo, lưu, cấp, sử dụng, ghi log, rotate và thu hồi. Mỗi giai đoạn cần kiểm soát phù hợp.

### 13.1. Không lưu secret trong mã nguồn

Không commit mật khẩu, token, private key hoặc connection string có credential vào repository. Dùng secret scanning trong pre-commit hoặc CI để phát hiện sớm. Nếu secret đã bị commit, xóa khỏi file không đủ; cần revoke/rotate vì secret có thể còn trong Git history, fork, cache hoặc artifact.

### 13.2. Không đưa secret vào log và telemetry

Không in token, header Authorization, connection string đầy đủ hoặc nội dung secret ra log. Cần redaction ở ứng dụng, runner, proxy và hệ thống log. Khi điều tra, lưu định danh credential hoặc secret version thay vì giá trị bí mật.

### 13.3. Truyền secret qua kênh phù hợp

Ưu tiên cơ chế lấy secret trực tiếp từ secrets manager hoặc secret mount được bảo vệ. Nếu buộc phải truyền qua environment variable, cần hiểu rằng biến môi trường có thể bị đọc bởi process cùng quyền, crash dump hoặc công cụ chẩn đoán. Giới hạn quyền process và thời gian tồn tại.

### 13.4. Bảo vệ máy cá nhân

Máy lập trình viên cần mã hóa ổ đĩa, khóa màn hình, cập nhật bảo mật và quản lý thiết bị theo policy. Công cụ credential helper nên dùng secure storage của hệ điều hành. Không lưu token trong shell history, script hoặc file đồng bộ cá nhân.

### 13.5. Giảm thiểu dữ liệu trong yêu cầu

Portal hoặc ticket không cần chứa secret để xin quyền. Người dùng chỉ khai báo resource, action, lý do và thời hạn. Credential được cấp sau khi policy cho phép và chỉ hiển thị hoặc chuyển tới thành phần cần dùng.

## 14. Audit và truy vết truy cập

Audit cần trả lời được ai đã yêu cầu, ai đã chấp thuận, hệ thống nào cấp credential, quyền nào được cấp, credential hoặc session nào đã được sử dụng và khi nào quyền kết thúc.

Một bản ghi audit nên có:

- Request ID và correlation ID.
- Subject ID của người dùng hoặc workload.
- Resource ID, environment và action.
- Role, scope hoặc policy được áp dụng.
- Thời điểm yêu cầu, phê duyệt, cấp, sử dụng và thu hồi.
- Approver và lý do khi có phê duyệt.
- Session/lease ID hoặc secret version, không phải giá trị secret.
- Kết quả truy cập, lỗi và trạng thái revoke.

Audit log cần có quyền truy cập giới hạn, tính toàn vẹn và retention phù hợp. Người được cấp quyền không nên có khả năng sửa hoặc xóa bằng chứng về chính hoạt động của mình.

### 14.1. Phân biệt audit cấp quyền và audit sử dụng

Một record cho biết token đã được cấp không chứng minh nó đã được dùng. Một record của hệ thống đích có thể ghi hành động thực tế nhưng không biết lý do hoặc request ban đầu. Kết hợp request ID, session ID và identity giúp liên kết quá trình cấp quyền với hành vi sử dụng.

### 14.2. Phát hiện bất thường

Có thể cảnh báo khi:

- Một người yêu cầu nhiều quyền đặc quyền trong thời gian ngắn.
- Workload identity được sử dụng từ repository, branch hoặc môi trường không mong đợi.
- Credential được dùng sau thời điểm yêu cầu đã kết thúc.
- Một token truy cập tài nguyên ngoài audience hoặc scope dự kiến.
- Dynamic credential không được revoke sau khi lease hết hạn.
- Có nhiều lần truy cập thất bại hoặc truy cập từ vị trí/thiết bị bất thường theo policy.

Cảnh báo cần được gắn với owner và quy trình xử lý. Không nên dựa trên một tín hiệu đơn lẻ để kết luận có xâm nhập; hãy kết hợp ngữ cảnh và bằng chứng.

## 15. Quyền khẩn cấp và break-glass

Trong sự cố nghiêm trọng, người trực có thể cần quyền cao hơn quyền thường ngày. Break-glass là cơ chế truy cập khẩn cấp có kiểm soát, không phải tài khoản dùng chung để thuận tiện.

Một thiết kế break-glass cần:

- Danh tính cá nhân và xác thực tăng cường.
- Điều kiện sử dụng rõ ràng, chẳng hạn incident nghiêm trọng.
- Quyền tối thiểu cho hành động khẩn cấp và thời hạn ngắn.
- Approval hoặc quy trình khẩn cấp theo policy.
- Audit bất biến và thông báo cho owner/security.
- Thu hồi quyền hoặc credential ngay sau khi kết thúc.
- Review sau sự cố, bao gồm lý do và hành động đã thực hiện.

Nếu một tài khoản khẩn cấp phải tồn tại để khôi phục hệ thống khi identity provider gặp sự cố, cần bảo vệ credential riêng, giới hạn người có thể truy cập, lưu trữ an toàn và kiểm tra định kỳ. Không gửi mật khẩu break-glass qua chat hoặc lưu trong tài liệu dễ truy cập.

## 16. Chuyển đổi khỏi bí mật dùng chung

Việc thay thế shared secret cần có kế hoạch để tránh làm gián đoạn ứng dụng hiện hữu.

1. **Kiểm kê:** tìm credential dùng chung trong CI variables, repository, file cấu hình, máy chủ, script và tài liệu.
2. **Xác định owner và consumer:** biết hệ thống nào sử dụng credential, quyền hiện tại và môi trường liên quan.
3. **Phân loại rủi ro:** quyền quản trị, production, thời hạn tồn tại và khả năng bị phát tán.
4. **Thiết kế identity mới:** chọn SSO/federation cho người dùng, workload identity cho automation hoặc dynamic secret cho backend phù hợp.
5. **Tạo policy tối thiểu:** giới hạn resource, action, environment và thời hạn.
6. **Thử nghiệm:** chuyển một workload hoặc nhóm nhỏ, xác minh truy cập và audit.
7. **Chuyển consumer:** cập nhật ứng dụng và pipeline để lấy credential mới.
8. **Theo dõi:** kiểm tra lỗi xác thực, session, quyền và hoạt động còn dùng credential cũ.
9. **Rotate/revoke:** thu hồi shared secret sau khi xác minh không còn consumer hợp lệ.
10. **Quét lại và đóng vòng:** tìm bản sao còn sót trong repository history, log, artifact và tài liệu; xử lý theo chính sách.

Không nên xóa shared secret trước khi xác minh tất cả consumer đã chuyển. Ngược lại, không nên để giai đoạn chuyển tiếp kéo dài vô hạn. Mỗi credential cũ cần owner, thời hạn loại bỏ và trạng thái migration.

## 17. Ví dụ: cấp quyền tạm cho lập trình viên truy cập database staging

Giả sử một lập trình viên trong `team-finance` cần kiểm tra dữ liệu staging để điều tra lỗi `invoice-api`.

**Yêu cầu.** Người dùng đăng nhập SSO, chọn `invoice-db-staging`, quyền đọc schema cần thiết, mã incident hoặc lý do và thời hạn 45 phút.

**Đánh giá.** IDP xác thực danh tính, kiểm tra thành viên nhóm, xác nhận môi trường staging, đánh giá phân loại dữ liệu và giới hạn quyền. Nếu policy cho phép nhóm tự truy cập read-only staging, yêu cầu có thể được tự động chấp thuận. Nếu dữ liệu hoặc quyền vượt phạm vi, workflow yêu cầu owner phê duyệt.

**Cấp quyền.** Access broker hoặc secrets manager tạo database user ngắn hạn với quyền chỉ đọc. Credential được cung cấp qua kênh được bảo vệ hoặc kết nối proxy mà người dùng không cần biết mật khẩu gốc.

**Sử dụng.** Kết nối được gắn với subject ID và session ID. Audit ghi database, role, thời gian bắt đầu và kết quả truy cập. Log ứng dụng không ghi credential.

**Kết thúc.** Khi người dùng đóng phiên hoặc hết 45 phút, broker đóng kết nối và secrets manager revoke user/lease. Workflow xác minh quyền đã bị thu hồi và ghi trạng thái cuối. Nếu revoke thất bại, tạo cảnh báo cho owner và đưa vào hàng đợi xử lý.

Nếu người dùng cần truy cập production, đó là một yêu cầu riêng với policy, phê duyệt và thời hạn phù hợp. Quyền staging không được tự động mở rộng sang production.

## 18. Ví dụ: CI job nhận credential cloud ngắn hạn

Một pipeline cần deploy `invoice-api` lên staging. Thay vì lưu cloud access key dài hạn trong repository secret, CI platform phát hành OIDC token cho job.

1. Job chạy từ repository và branch được phép.
2. CI phát token với issuer, subject, audience và claim môi trường.
3. Cloud provider xác minh token và claim theo trust policy.
4. Provider cấp session credential ngắn hạn cho role deploy staging.
5. Job triển khai artifact digest đã được kiểm tra.
6. Session hết hạn sau job; audit ghi role, session và hành động.

Role production có thể yêu cầu branch được bảo vệ, approval state hoặc môi trường deployment riêng. Job build không được nhận role deploy production chỉ vì nó có thể build artifact.

Mô hình này loại bỏ một shared key dài hạn khỏi pipeline và giúp quyền được ràng buộc với workload identity cụ thể. Tuy vậy, runner vẫn cần được bảo vệ vì token và session credential có thể bị đánh cắp trong lúc job đang chạy.

## 19. Những sai lầm thường gặp

**Chỉ chuyển shared secret vào secrets manager.** Nếu mọi người vẫn dùng chung một credential có quyền rộng, vấn đề quy trách nhiệm và least privilege chưa được giải quyết. Cần tách danh tính và quyền.

**Dùng một service account cho mọi workload.** Một workload bị xâm nhập có thể nhận quyền của tất cả workload. Hãy tạo identity theo ứng dụng, repository hoặc nhiệm vụ.

**Cấp token ngắn hạn nhưng quyền quá rộng.** TTL ngắn giảm thời gian phơi nhiễm nhưng không giảm tác động trong phiên. Scope và resource policy vẫn phải tối thiểu.

**Không xác minh issuer và audience.** Token từ nguồn không tin cậy hoặc dành cho hệ thống khác có thể bị chấp nhận sai. Hãy xác minh chữ ký, issuer, audience, subject và thời hạn.

**Lưu token trong log hoặc URL.** Token có thể bị sao chép qua telemetry, browser history hoặc proxy log. Hãy redaction và dùng kênh truyền phù hợp.

**Không thu hồi session đang hoạt động.** Disable user hoặc xóa request có thể không đóng session đã cấp. Cần hiểu và xác minh cơ chế revoke ở hệ thống đích.

**Coi `.env` là kho bí mật.** File local có thể bị đồng bộ, backup hoặc commit nhầm. Hãy tránh lưu secret dài hạn và dùng credential helper hoặc secrets manager.

**Không có owner cho credential cũ.** Shared key tồn tại sau khi hệ thống đã chuyển đổi. Hãy kiểm kê, đặt thời hạn loại bỏ và xác minh consumer trước revoke.

**Dùng break-glass như tài khoản tiện lợi.** Điều này làm mất khả năng kiểm soát. Break-glass cần danh tính cá nhân, giới hạn, audit và review.

## 20. Đo lường hiệu quả truy cập tạm

Một mô hình truy cập tốt cần giảm thời gian cấp quyền nhưng không làm tăng quyền dư thừa hoặc sự cố bảo mật.

| Chỉ số | Ý nghĩa |
|---|---|
| JIT fulfillment time | Thời gian từ yêu cầu hợp lệ đến khi quyền sẵn sàng |
| Temporary access adoption | Tỷ lệ tác vụ phù hợp sử dụng quyền tạm thay cho shared credential |
| Long-lived credential count | Số credential dài hạn còn hoạt động theo phạm vi |
| Shared credential retirement | Tỷ lệ shared credential đã được loại bỏ sau migration |
| Expired access cleanup rate | Tỷ lệ session/lease được thu hồi đúng hạn |
| Revocation latency | Thời gian từ yêu cầu revoke đến khi quyền thực sự mất hiệu lực |
| Privileged access duration | Tổng thời gian quyền đặc quyền được cấp |
| Overprivileged grant rate | Tỷ lệ cấp quyền vượt quá scope cần thiết theo review hoặc policy |
| Access approval lead time | Thời gian chờ phê duyệt đối với yêu cầu cần duyệt |
| Secret exposure incidents | Số sự cố secret xuất hiện trong repository, log hoặc kênh không phù hợp |
| Audit coverage | Tỷ lệ cấp quyền và hành động truy cập có audit liên kết được |

Chỉ số cần có phạm vi, mẫu số và cách tính. Ví dụ, số lượng long-lived credential cần phân biệt credential được miễn trừ có kiểm soát với credential bị bỏ quên. Revocation latency cần đo thời điểm quyền mất hiệu lực ở hệ thống đích, không chỉ thời điểm portal đánh dấu request đã thu hồi.

Không nên tối ưu JIT fulfillment time bằng cách tự động chấp thuận mọi yêu cầu. Cần theo dõi song song thời gian cấp quyền, scope, thời hạn, sự cố và tỷ lệ revoke thành công.

## 21. Danh sách kiểm tra thiết kế

- [ ] Người dùng dùng danh tính cá nhân; workload dùng identity riêng.
- [ ] Không dùng credential dùng chung cho công việc thường ngày nếu có thể dùng federation hoặc identity tạm.
- [ ] Token được xác minh issuer, audience, subject, chữ ký và thời hạn.
- [ ] Quyền gắn với resource, action, environment và thời hạn cụ thể.
- [ ] Least privilege được áp dụng cho cả role và token scope.
- [ ] JIT workflow thu thập lý do, owner, thời hạn và approval cần thiết.
- [ ] Credential được cấp qua secrets manager, broker hoặc identity federation.
- [ ] Dynamic secret có lease, renew, revoke và giám sát cleanup.
- [ ] Quyền development, staging và production được tách biệt.
- [ ] CI/CD dùng workload identity hoặc credential ngắn hạn khi hệ thống hỗ trợ.
- [ ] Runner, dev container và local machine không lưu credential lâu dài không cần thiết.
- [ ] Secret không xuất hiện trong repository, log, URL, artifact hoặc ticket.
- [ ] Có rotation, expiration và revocation theo policy.
- [ ] Audit liên kết request, subject, session, resource và hành động mà không lưu giá trị secret.
- [ ] Break-glass có điều kiện, quyền tối thiểu, thời hạn và review.
- [ ] Có kế hoạch chuyển đổi, rotate và retire shared credential cũ.
- [ ] Có chỉ số về thời gian cấp, credential dài hạn, revoke và audit coverage.

## 22. Bài tập áp dụng

Chọn một tình huống lập trình viên cần truy cập database staging và một tình huống CI job cần deploy lên cloud. Với mỗi tình huống, xác định chủ thể, danh tính, tài nguyên, hành động, thời hạn và policy. Thiết kế cách xác thực, cấp credential ngắn hạn, ghi audit và thu hồi khi hoàn tất.

Sau đó kiểm tra một shared secret hiện đang được nhiều người hoặc pipeline sử dụng. Liệt kê consumer, quyền, owner và cách thay thế bằng SSO/JIT, workload identity hoặc dynamic secret. Xác định thứ tự chuyển đổi, cách kiểm chứng consumer đã chuyển và điều kiện để revoke credential cũ mà không gây gián đoạn.

## Kết luận

Cấp quyền truy cập tạm giúp lập trình viên và workload nhận đúng quyền vào đúng tài nguyên trong khoảng thời gian cần thiết mà không phải phát tán bí mật dùng chung. IDP nên kết hợp danh tính cá nhân, workload identity, federation, short-lived credential, JIT workflow, secrets manager và audit. Khi quyền được giới hạn theo hành động, môi trường và thời hạn; credential có thể hết hạn hoặc bị thu hồi; còn shared secret cũ được loại bỏ theo kế hoạch, tổ chức vừa cải thiện trải nghiệm tự phục vụ vừa giảm rủi ro truy cập không kiểm soát.
