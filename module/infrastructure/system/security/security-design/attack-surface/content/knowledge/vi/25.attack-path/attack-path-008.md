# Supply chain path (đường tấn công chuỗi cung ứng)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô hình hóa đường tấn công đi qua các thành phần và bên tham gia trong chuỗi cung ứng phần mềm.
- Nhận diện cách kẻ tấn công chuyển từ dependency, tài khoản nhà phát triển hoặc pipeline build tới artifact và môi trường production.
- Phân biệt điểm vào, điều kiện tiên quyết, bước pivot, quyền đạt được và tác động cuối cùng.
- Đánh giá đường đi dựa trên khả năng tiếp cận, quyền, mức độ kiểm soát và tác động thay vì chỉ đếm số lỗ hổng.
- Chọn biện pháp phòng ngừa, phát hiện và ngăn chặn tại các điểm có thể cắt đứt đường tấn công.
- Kiểm thử và theo dõi những thay đổi có thể tạo ra đường tấn công chuỗi cung ứng mới.

## 1. Supply chain path là gì?

Chuỗi cung ứng phần mềm gồm các thành phần, con người và dịch vụ tham gia tạo, đóng gói, phân phối, triển khai và vận hành phần mềm. Chuỗi này có thể bao gồm mã nguồn, nhà phát triển, hệ thống quản lý source code, thư viện bên thứ ba, công cụ build, CI/CD, runner, kho artifact, hệ thống ký, registry container, nhà cung cấp SaaS và nền tảng triển khai.

**Supply chain path (đường tấn công chuỗi cung ứng)** là chuỗi bước mà kẻ tấn công có thể đi qua để biến một điểm yếu hoặc quyền truy cập ban đầu trong chuỗi cung ứng thành khả năng thay đổi phần mềm, chiếm quyền build/deploy hoặc tác động tới môi trường chạy. Đường đi có thể bắt đầu từ một package độc hại, tài khoản maintainer bị chiếm, workflow CI sai quyền, runner bị xâm nhập, artifact bị thay thế hoặc credential triển khai bị lộ.

Phân tích theo đường đi giúp trả lời các câu hỏi quan trọng:

- Điểm vào nằm ở đâu và ai có thể tiếp cận nó?
- Kẻ tấn công cần điều kiện hoặc quyền gì để đi sang bước tiếp theo?
- Thành phần nào tin cậy kết quả của thành phần trước?
- Đường đi có thể chạm tới bí mật, artifact đã ký, quyền triển khai hoặc dữ liệu production không?
- Kiểm soát nào có thể chặn đường đi sớm nhất và kiểm soát nào giới hạn tác động nếu bước trước thất bại?

Trong phạm vi SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, supply chain path là một loại attack path nối các tài sản, danh tính, điểm vào, luồng dữ liệu và ranh giới tin cậy. Một package riêng lẻ có thể có lỗ hổng, nhưng rủi ro tăng mạnh khi package được build trong runner có bí mật, artifact được tin cậy tự động và pipeline có quyền triển khai production.

## 2. Mô hình chuỗi cung ứng dưới dạng đồ thị

Không nên chỉ vẽ chuỗi cung ứng như một danh sách công cụ. Hãy mô hình hóa nó thành đồ thị có nút và cạnh:

- **Nút (node):** repository, package, tài khoản maintainer, workflow, runner, secret store, artifact, registry, signing service, deployment identity, cluster hoặc workload.
- **Cạnh (edge):** đọc mã, tải dependency, chạy script, lấy secret, tạo artifact, ký, publish, kéo image, triển khai hoặc cấp quyền.
- **Ranh giới tin cậy:** giữa tổ chức và upstream, giữa pull request bên ngoài và pipeline có bí mật, giữa build và signing, giữa registry và production, hoặc giữa môi trường test và production.
- **Điều kiện:** token hợp lệ, quyền ghi, workflow được kích hoạt, artifact được chấp nhận hoặc policy cho phép triển khai.

Một đường tấn công thường có dạng:

```mermaid
flowchart LR
    A[Dependency / maintainer / PR] --> B[Source repository]
    B --> C[CI workflow]
    C --> D[Build runner]
    D --> E[Secrets và build identity]
    D --> F[Artifact]
    F --> G[Signing và provenance]
    G --> H[Artifact registry]
    H --> I[Deployment pipeline]
    I --> J[Production workload]
    J --> K[Data và service identities]
```

Sơ đồ thể hiện một đường tổng quát, không phải mọi hệ thống đều có đủ các nút hoặc đi theo đúng thứ tự này. Hãy bổ sung các nhánh như package mirror, cache, reusable workflow, self-hosted runner, GitOps controller, container base image, Terraform module và nhà cung cấp build bên ngoài khi chúng có trong kiến trúc thực tế.

### Phân biệt đường hợp lệ và đường có thể bị lạm dụng

Một cạnh hợp lệ như “CI đọc secret để publish artifact” cũng là cạnh có thể bị lạm dụng nếu workflow được kích hoạt từ pull request không đáng tin. Một service account được tạo để triển khai có thể là bước pivot nếu token của nó bị cấp cho job rộng hơn nhu cầu. Do đó, mỗi cạnh cần ghi nhận chủ thể, quyền, điều kiện kích hoạt, dữ liệu đi qua và kiểm soát.

## 3. Các điểm vào thường gặp

| Điểm vào | Cách bị lợi dụng | Bước tiếp theo có thể xảy ra |
|---|---|---|
| Dependency hoặc package manager | Package bị chiếm quyền, typosquatting, dependency confusion, phiên bản độc hại hoặc install script. | Mã độc chạy trong máy nhà phát triển hoặc build runner. |
| Repository và tài khoản maintainer | Tài khoản bị phishing, token bị lộ, quyền ghi quá rộng hoặc nhánh bảo vệ yếu. | Thay đổi mã, workflow, release hoặc file cấu hình build. |
| Pull request từ fork hoặc contributor ngoài | Workflow chạy mã không tin cậy trong runner có quyền hoặc secret. | Đọc biến môi trường, truy cập workspace, lấy token hoặc sửa artifact. |
| CI/CD action, plugin hoặc reusable workflow | Thành phần bên thứ ba bị thay đổi, tham chiếu không cố định hoặc quyền workflow rộng. | Thực thi mã trong pipeline và sử dụng danh tính của job. |
| Self-hosted runner | Runner dùng chung, lưu workspace/credential, không được làm sạch hoặc có mạng nội bộ rộng. | Pivot sang job khác, repository khác hoặc dịch vụ nội bộ. |
| Artifact registry và package repository | Credential ghi bị lộ, tag có thể ghi đè, quyền publish quá rộng hoặc kiểm soát nguồn gốc yếu. | Thay thế package/image mà môi trường triển khai sẽ kéo. |
| Signing service hoặc key management | Khóa ký có quyền truy cập rộng hoặc dịch vụ ký không xác minh nguồn build. | Ký artifact giả mạo khiến consumer tin cậy nhầm. |
| Deployment identity và GitOps | Token triển khai có quyền cluster/admin, môi trường không tách biệt. | Thay đổi workload, secret, policy hoặc cấu hình production. |
| Nhà cung cấp dịch vụ | Tài khoản hoặc hệ thống SaaS bên thứ ba bị xâm nhập. | Thay đổi workflow, artifact, bản cập nhật hoặc dữ liệu tích hợp. |

Điểm vào có thể nằm ngoài repository chính. Ví dụ, một base image được cập nhật từ registry công cộng, một action được tham chiếu bằng tag có thể thay đổi, hoặc một workflow được tái sử dụng từ repository khác đều là phụ thuộc có ảnh hưởng đến kết quả build.

## 4. Các đường tấn công tiêu biểu

### 4.1 Dependency độc hại đi tới build runner

Một package mới hoặc phiên bản cập nhật được thêm vào dependency tree. Khi cài đặt, package có thể chạy install script hoặc được import trong bước build. Nếu runner có token, secret hoặc quyền truy cập mạng nội bộ, mã của dependency có thể sử dụng các quyền đó. Artifact tạo ra sau đó có thể chứa mã bị sửa đổi.

Điều kiện làm đường đi khả thi thường gồm: package được chấp nhận không qua kiểm tra nguồn gốc, lockfile không được dùng hoặc không được review, install script chạy với quyền rộng, runner chứa secret dài hạn và artifact được publish tự động.

### 4.2 Pull request không tin cậy đi vào workflow có bí mật

Một workflow chạy kiểm thử cho pull request từ fork. Nếu workflow dùng sự kiện hoặc cấu hình cho phép truy cập secret, write token hoặc self-hosted runner có mạng nội bộ, mã do contributor kiểm soát có thể thực thi trong ngữ cảnh có quyền cao hơn.

Điểm cần kiểm tra là nguồn sự kiện, quyền token mặc định, secret được cấp, runner được chọn, bước checkout và việc workflow có thể gọi workflow khác hay không. Tách job kiểm thử mã không tin cậy khỏi job publish hoặc deploy có bí mật.

### 4.3 Thành phần CI bên thứ ba bị thay đổi

Workflow gọi action, plugin hoặc reusable workflow bằng tag dễ thay đổi. Nếu tham chiếu đó bị chiếm quyền hoặc bị cập nhật ngoài dự kiến, lần build tiếp theo có thể thực thi mã mới mà repository ứng dụng không có thay đổi tương ứng.

Khi rà soát, lần theo toàn bộ action và workflow gián tiếp, xác định nguồn, phiên bản hoặc commit được cố định, quyền mà job cấp cho chúng và cách phát hiện thay đổi.

### 4.4 Artifact hoặc image bị thay thế sau build

Build tạo artifact hợp lệ, nhưng registry cho phép ghi đè tag hoặc credential publish bị lộ. Deployment kéo image theo tag như `latest` và có thể nhận nội dung khác với artifact đã kiểm thử. Nếu không xác minh digest, chữ ký và provenance tại điểm triển khai, kiểm soát trong build không bảo vệ được consumer.

### 4.5 Credential triển khai bị lạm dụng

Một job CI có token dài hạn với quyền quản trị cluster. Nếu dependency, action hoặc runner bị xâm nhập, token có thể được dùng để sửa deployment, tạo workload mới hoặc đọc secret. Đường đi từ build tới production trở nên ngắn vì danh tính build được trao quyền quá rộng.

### 4.6 Maintainer hoặc upstream bị chiếm quyền

Kẻ tấn công chiếm tài khoản maintainer hoặc quyền publish của upstream. Phiên bản mới có thể được phát hành hợp lệ về mặt quy trình của upstream nhưng chứa nội dung độc hại. Nếu tổ chức tự động cập nhật và không có chính sách review hoặc kiểm tra nguồn gốc, thay đổi có thể đi vào build.

## 5. Ví dụ mô hình hóa một đường tấn công

Giả sử một ứng dụng web sử dụng package bên thứ ba, build bằng CI và triển khai lên Kubernetes. Pipeline có một runner tự quản lý, lấy token registry và credential deploy từ secret store. Deployment tham chiếu image bằng tag.

| Bước | Nút và cạnh | Điều kiện để đi tiếp | Tài sản hoặc quyền bị ảnh hưởng |
|---|---|---|---|
| 1 | Package độc hại được thêm vào dependency tree. | Pull request được merge hoặc dependency tự cập nhật. | Mã nguồn và dependency manifest. |
| 2 | Install/build script chạy trong runner. | Runner thực thi script mà không cô lập đủ. | Workspace, process và biến môi trường của job. |
| 3 | Mã độc đọc credential trong job. | Secret được cấp cho job build không cần thiết. | Token registry hoặc token deploy. |
| 4 | Artifact hoặc image bị sửa đổi rồi publish. | Job có quyền ghi registry và không có xác minh độc lập. | Artifact được phân phối. |
| 5 | Deployment kéo tag đã bị thay đổi. | Production dùng mutable tag và không kiểm tra digest/provenance. | Workload production. |
| 6 | Workload chạy mã bị cài cắm. | Admission và runtime không xác minh artifact hoặc giới hạn quyền. | Dữ liệu, service identity và dịch vụ nội bộ mà workload truy cập. |

```mermaid
flowchart TD
    A[Package bị xâm phạm] --> B[Build runner thực thi script]
    B --> C{Runner có secret hoặc quyền ghi?}
    C -- Có --> D[Credential bị lộ]
    C -- Không --> X[Đường đi bị chặn tại build]
    D --> E[Artifact / image bị thay đổi]
    E --> F{Registry và deploy xác minh digest, chữ ký, provenance?}
    F -- Không --> G[Image giả được triển khai]
    F -- Có --> Y[Artifact không đạt policy bị từ chối]
    G --> H[Workload production bị tác động]
```

Đường này minh họa cách một vấn đề dependency có thể chuyển thành rủi ro production khi nhiều điều kiện cùng tồn tại. Việc phát hiện package có CVE không đủ để kết luận đường tấn công khả thi; cần biết package có được sử dụng trong build hoặc runtime, mã bị ảnh hưởng có được thực thi, runner có quyền gì và artifact có đi tới production không.

## 6. Đánh giá đường tấn công

Với mỗi đường đi, ghi lại các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Entry point | Kẻ tấn công bắt đầu từ package, tài khoản, PR, workflow, runner hay registry nào? |
| Reachability | Điểm vào có thể truy cập công khai, từ contributor, nhà cung cấp hay chỉ từ mạng nội bộ? |
| Preconditions | Cần quyền ghi, token hợp lệ, hành động maintainer, trigger workflow hay cấu hình cụ thể nào? |
| Execution | Mã hoặc dữ liệu độc hại được thực thi/tiêu thụ ở bước nào? |
| Privilege transition | Quyền nào được tăng hoặc chuyển từ danh tính này sang danh tính khác? |
| Trust transition | Thành phần nào tin kết quả build, chữ ký, artifact hoặc release của thành phần trước? |
| Persistence | Thay đổi có thể tồn tại trong package, cache, artifact, tag, runner hay deployment không? |
| Impact | Có thể ảnh hưởng source code, signing key, production workload, dữ liệu hoặc dịch vụ nào? |
| Detection | Log, attestation, audit event hoặc telemetry nào có thể phát hiện bước đi? |
| Breakpoints | Kiểm soát nào có thể cắt cạnh hoặc giới hạn quyền tại điểm đó? |

### Ưu tiên theo khả năng và tác động

Không nên xếp hạng chỉ dựa trên số lượng CVE hoặc độ nghiêm trọng của một thành phần. Ưu tiên đường đi có điểm vào dễ tiếp cận, ít điều kiện tiên quyết, quyền cao, khả năng lan rộng và tác động lớn. Cũng cần xét mức tin cậy mà hệ thống đặt vào artifact hoặc identity ở cuối đường đi.

Một cách đánh giá định tính:

- **Khả năng:** mức độ dễ tiếp cận entry point, khả năng thực thi, yêu cầu quyền và mức độ phổ biến của thành phần.
- **Đường đi:** số ranh giới phải vượt qua, quyền cần có, kiểm soát độc lập và khả năng phát hiện từng bước.
- **Tác động:** môi trường bị ảnh hưởng, dữ liệu truy cập được, quyền ký/phát hành, khả năng thay đổi phần mềm và phạm vi tenant.
- **Độ tin cậy của bằng chứng:** log, inventory, SBOM, provenance và cấu hình có đủ để chứng minh đường đi hay không.

Nếu chưa biết runner có thể truy cập secret nào hoặc deployment có xác minh digest hay không, hãy ghi đó là khoảng trống bằng chứng và ưu tiên xác minh. Không tự giả định kiểm soát tồn tại chỉ vì nền tảng hỗ trợ tính năng đó.

## 7. Kiểm soát để cắt đường tấn công

### Bảo vệ mã nguồn và danh tính nhà phát triển

- Bật MFA chống phishing cho tài khoản có quyền ghi, release, quản trị repository và CI.
- Dùng branch protection, review bắt buộc, CODEOWNERS và quy tắc phê duyệt cho workflow, dependency manifest, build script và release configuration.
- Giới hạn quyền token theo repository, branch, environment và thời gian; thu hồi token không còn sử dụng.
- Bảo vệ quy trình phát hành và thay đổi quyền maintainer; cảnh báo khi có thêm maintainer hoặc thay đổi protection rule.
- Xác minh thay đổi bất thường trong dependency lockfile, workflow và file cấu hình build.

Chữ ký commit có thể bổ sung bằng chứng về người ký và tính toàn vẹn của commit, nhưng không chứng minh mã không độc hại hoặc tài khoản ký không bị chiếm. Cần kết hợp review, kiểm soát danh tính và kiểm thử.

### Quản lý dependency

- Dùng lockfile và cố định phiên bản; với môi trường cần độ tái lập cao, xác minh checksum hoặc digest của package.
- Giới hạn registry được phép, namespace và nguồn package; kiểm soát dependency confusion và typosquatting.
- Review thay đổi dependency trực tiếp và gián tiếp, đặc biệt package mới, maintainer mới, script cài đặt và quyền publish.
- Quét lỗ hổng và malware theo rủi ro; xác định package có được build hoặc runtime thực sự sử dụng hay không.
- Cân nhắc tắt install script hoặc chạy trong sandbox khi không cần; không cho package script truy cập secret và mạng nội bộ không liên quan.
- Quản lý mirror/cache có xác thực, retention và quy trình xử lý package bị thu hồi.

Lockfile tăng khả năng tái lập nhưng không làm package an toàn. Hash xác nhận nội dung khớp với giá trị được pin; nếu nguồn tạo ra giá trị pin đã bị xâm phạm, hash không chứng minh nguồn gốc đáng tin.

### Cô lập và giảm quyền CI/CD

- Dùng runner ephemeral cho job có rủi ro; hủy workspace và credential sau mỗi job.
- Tách runner cho PR không tin cậy, build nội bộ, release và deploy production.
- Cấp token read-only theo mặc định; chỉ bật quyền ghi cho job thực sự cần.
- Dùng credential ngắn hạn và workload identity/OIDC được giới hạn theo repository, ref, workflow và environment.
- Không cấp secret cho workflow chạy mã từ fork hoặc pull request chưa được tin cậy.
- Giới hạn egress và quyền truy cập mạng của runner; tránh cho build runner truy cập trực tiếp mọi hệ thống nội bộ.
- Pin action hoặc reusable workflow tới commit bất biến; review cập nhật và kiểm kê phụ thuộc gián tiếp.
- Tách bước build khỏi bước ký và publish; việc ký cần policy xác minh nguồn build và danh tính builder.

### Bảo vệ artifact, registry và signing

- Dùng artifact bất biến hoặc tham chiếu bằng digest; tránh triển khai production bằng tag có thể ghi đè.
- Giới hạn quyền push, delete, retag và quản trị registry; dùng danh tính riêng cho từng pipeline và môi trường.
- Ký artifact hoặc image bằng dịch vụ quản lý khóa; giới hạn ai được yêu cầu ký và artifact nào đủ điều kiện.
- Tạo provenance/attestation gắn artifact với repository, commit, builder, workflow và tham số build.
- Tạo SBOM cho artifact và giữ liên kết giữa SBOM, digest và phiên bản phát hành.
- Lưu artifact, chữ ký, provenance và log build theo chính sách retention để phục vụ điều tra.

SBOM là danh mục thành phần được khai báo hoặc phát hiện; nó không chứng minh artifact được build an toàn. Provenance mô tả nguồn và quy trình build; nó không tự chứng minh mã nguồn không độc hại. Chữ ký chứng minh nội dung không đổi kể từ khi ký và khóa tương ứng đã ký; nó không chứng minh người yêu cầu ký có thẩm quyền nếu signing policy yếu.

### Kiểm soát tại thời điểm triển khai và runtime

- Admission policy xác minh digest, chữ ký, provenance, builder identity, repository và điều kiện phát hành trước khi cho workload chạy.
- Từ chối image không rõ nguồn, tag mutable hoặc artifact không đáp ứng policy đã công bố.
- Dùng workload identity riêng và quyền tối thiểu; không nhúng credential dài hạn vào image.
- Tách namespace, account và môi trường; giới hạn quyền đọc secret, truy cập metadata service và gọi mạng ra ngoài.
- Theo dõi thay đổi image digest, deployment manifest, service account, admission policy và quyền cluster.
- Có quy trình rollback hoặc quarantine artifact khi phát hiện package hoặc image bị xâm phạm.

## 8. Artifact, SBOM, provenance và chữ ký bổ sung bằng chứng như thế nào?

Các bằng chứng này trả lời những câu hỏi khác nhau:

| Bằng chứng | Hỗ trợ trả lời | Không tự chứng minh |
|---|---|---|
| Digest/hash | Artifact hiện tại có khớp đúng nội dung được tham chiếu không? | Ai tạo artifact hoặc artifact có an toàn không. |
| Chữ ký | Khóa nào đã ký nội dung này và nội dung có thay đổi sau khi ký không? | Khóa không bị lạm dụng, người ký có quyền phù hợp hoặc mã không độc hại. |
| SBOM | Thành phần nào được liệt kê trong artifact tại thời điểm tạo SBOM? | Không có thành phần ẩn, không có lỗ hổng hoặc quy trình build đáng tin. |
| Provenance/attestation | Artifact được tạo từ nguồn, builder và quy trình nào theo tuyên bố được ký? | Source code không độc hại hoặc builder hoàn toàn không bị xâm nhập. |
| Vulnerability scan | Có lỗ hổng đã biết nào được công cụ phát hiện trong thành phần? | Không có lỗ hổng chưa biết hoặc mọi kết quả đều chính xác. |

Consumer cần xác minh các bằng chứng theo policy. Ví dụ, deployment có thể yêu cầu artifact phải được ký bởi identity của release pipeline được phép, provenance phải trỏ đến repository và branch được phê duyệt, builder phải thuộc nhóm runner chuẩn, digest phải khớp image được triển khai và SBOM phải gắn với cùng digest.

## 9. Ví dụ thực tế: cắt đường đi từ dependency tới production

Với đường tấn công trong mục 5, có thể đặt nhiều breakpoint độc lập:

1. Review dependency mới và khóa phiên bản làm giảm khả năng package ngoài ý muốn đi vào source tree.
2. Runner ephemeral, không có secret trong job build thông thường và egress giới hạn làm giảm khả năng package script lấy credential.
3. Token registry ngắn hạn, chỉ ghi vào repository riêng của ứng dụng và chỉ được cấp cho job release làm giảm quyền publish.
4. Signing service chỉ ký artifact từ builder identity và workflow được phê duyệt; job build tùy ý không thể yêu cầu ký.
5. Registry dùng digest bất biến; deployment không kéo tag mutable.
6. Admission controller xác minh chữ ký và provenance trước khi cho image chạy.
7. Workload production dùng service account tối thiểu, network policy và secret riêng; nếu artifact bị lọt qua các lớp trước, tác động vẫn bị giới hạn.

```mermaid
flowchart TD
    A[Dependency thay đổi] --> B{Review và policy dependency?}
    B -- Không đạt --> X[Từ chối merge]
    B -- Đạt --> C[Runner ephemeral, không secret không cần thiết]
    C --> D[Build và tạo provenance]
    D --> E{Builder và workflow được phép ký?}
    E -- Không --> Y[Không cấp chữ ký]
    E -- Có --> F[Ký artifact và publish digest]
    F --> G{Admission xác minh chữ ký và provenance?}
    G -- Không --> Z[Từ chối triển khai]
    G -- Có --> H[Production workload với quyền tối thiểu]
```

Không có một breakpoint duy nhất bảo đảm an toàn tuyệt đối. Các lớp cần độc lập đủ để một lỗi hoặc tài khoản bị chiếm không tự động mở toàn bộ đường tới production.

## 10. Kiểm thử và xác minh attack path

Kiểm thử nên xác minh cả việc kiểm soát được cấu hình lẫn hành vi thực tế:

- Thử dependency chưa được phê duyệt hoặc package từ registry ngoài; xác nhận pipeline từ chối theo policy.
- Kiểm tra pull request từ fork không nhận secret, write token hoặc runner nội bộ có quyền cao.
- Xác minh action và reusable workflow được pin; thay đổi tham chiếu không được review phải tạo cảnh báo hoặc bị chặn.
- Kiểm tra runner không còn credential hoặc workspace sau job; runner của PR không thể truy cập secret store hay mạng production.
- Thử publish artifact từ danh tính không được phép; registry phải từ chối.
- Thay đổi nội dung artifact sau khi ký hoặc dùng digest khác; consumer phải phát hiện mismatch.
- Dùng provenance sai repository, commit, builder hoặc workflow; policy triển khai phải từ chối.
- Thử triển khai image bằng tag mutable hoặc không có chữ ký; admission policy phải chặn.
- Xác minh workload production không có quyền vượt nhu cầu và không thể đọc secret của môi trường khác.
- Diễn tập thu hồi token, khóa ký, package hoặc artifact và xác minh rollback/quarantine.

Các bài kiểm thử cần nằm trong môi trường và phạm vi được phê duyệt. Không dùng package độc hại thật hoặc credential production để chứng minh đường đi; có thể dùng artifact thử nghiệm, token giả, runner sandbox và policy kiểm thử.

## 11. Giám sát và ứng phó sự cố chuỗi cung ứng

Theo dõi các sự kiện có thể chỉ ra một cạnh trong đường tấn công đang bị lạm dụng:

- Maintainer, deploy key, repository token hoặc quyền branch protection thay đổi bất thường.
- Dependency mới, package mới, phiên bản vừa publish hoặc registry nguồn thay đổi ngoài lịch.
- Workflow thay đổi quyền, runner label, action reference, reusable workflow hoặc trigger.
- Runner gọi mạng tới đích không liên quan, truy cập secret bất thường hoặc tạo process ngoài dự kiến.
- Signing request đến từ builder, repository, ref hoặc workflow không được phép.
- Artifact digest, tag, SBOM hoặc provenance thay đổi giữa build và deploy.
- Deployment kéo image không đúng digest, admission policy bị tắt hoặc service account được cấp thêm quyền.

Khi nghi ngờ chuỗi cung ứng bị xâm phạm, cần xác định phạm vi artifact và phiên bản bị ảnh hưởng, dừng phát hành liên quan, thu hồi credential, khóa hoặc identity có nguy cơ, cách ly runner, giữ log/provenance và xác định workload đã triển khai. Sau khi xác định artifact sạch, phát hành lại từ nguồn và builder được xác minh; không chỉ đổi tag hoặc xóa package khỏi registry mà bỏ qua việc kiểm tra các bản đã được consumer tải xuống.

## 12. Quy trình lập bản đồ supply chain path

1. **Kiểm kê tài sản:** liệt kê repository, dependency, package registry, CI provider, runner, secret store, signing service, artifact registry, deployment system và môi trường chạy.
2. **Xác định chủ thể:** ghi maintainer, developer, bot, service account, vendor, builder identity và consumer.
3. **Vẽ cạnh và ranh giới:** ghi quyền đọc/ghi, trigger, dữ liệu hoặc secret đi qua, trust transition và nơi artifact được chấp nhận.
4. **Xác định entry point:** package, tài khoản, PR, workflow, action, runner, registry hoặc vendor nào có thể bị kiểm soát.
5. **Lần theo pivot:** từ entry point tới source, build, credential, artifact, signing, deploy và runtime; ghi điều kiện cần cho từng cạnh.
6. **Đánh giá quyền và tác động:** xác định token, secret, role, môi trường, dữ liệu và dịch vụ có thể bị truy cập ở mỗi bước.
7. **Đánh dấu breakpoint:** chọn kiểm soát phòng ngừa, phát hiện và giới hạn tác động; xác minh bằng cấu hình và kiểm thử.
8. **Ưu tiên khắc phục:** xử lý đường có khả năng đi tới production, quyền cao hoặc phạm vi ảnh hưởng lớn trước; ghi rõ khoảng trống bằng chứng.
9. **Theo dõi thay đổi:** cập nhật mô hình khi thêm dependency, action, runner, registry, vendor, workflow, signing identity hoặc quyền triển khai.

Một bản ghi supply chain path nên có mã đường đi, entry point, nút/cạnh theo thứ tự, chủ thể và quyền, điều kiện tiên quyết, ranh giới tin cậy, artifact liên quan, tác động, bằng chứng hiện có, breakpoint, owner và trạng thái kiểm thử. Nhờ đó, nhóm có thể đánh giá lại đường đi khi một thành phần hoặc quyền thay đổi.

## 13. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ quét CVE trong dependency | Bỏ qua tài khoản, workflow, runner, registry và quyền deploy. | Phân tích đường đi từ package đến artifact và production. |
| Tin package vì có mặt lâu năm | Maintainer hoặc tài khoản publish vẫn có thể bị chiếm; phiên bản mới có thể thay đổi. | Theo dõi nguồn, phiên bản, quyền publish và hành vi thay đổi. |
| Cho mọi CI job quyền ghi và secret | Mã từ PR hoặc dependency có thể lấy credential. | Tách job, runner, identity và environment; cấp quyền tối thiểu. |
| Tin tag image | Tag có thể bị ghi đè hoặc trỏ sang nội dung khác. | Deploy bằng digest và xác minh chữ ký/provenance. |
| Xem SBOM là chứng nhận an toàn | SBOM không chứng minh nguồn gốc hoặc build an toàn. | Kết hợp SBOM với provenance, chữ ký, scan và policy consumer. |
| Chỉ ký artifact mà không kiểm soát ai được ký | Kẻ tấn công có thể yêu cầu signing service ký artifact không đáng tin. | Ràng buộc signing identity với nguồn, builder, workflow và điều kiện release. |
| Cho runner dùng chung giữa trust domain | Job không tin cậy có thể ảnh hưởng job sau hoặc truy cập tài nguyên còn sót. | Dùng runner ephemeral, tách miền và làm sạch sau job. |
| Không rà soát workflow phụ thuộc bên ngoài | Một action gián tiếp có thể thay đổi đường thực thi. | Kiểm kê, pin, review và theo dõi toàn bộ workflow dependency. |

## 14. Checklist rà soát supply chain path

- [ ] Đã kiểm kê source, dependency, workflow, runner, registry, signing, deploy và runtime.
- [ ] Đã xác định entry point và chủ thể có thể thay đổi từng nút.
- [ ] Đã mô tả các cạnh quyền đọc/ghi, thực thi, publish, ký và triển khai.
- [ ] Pull request và dependency không tin cậy không được tiếp cận secret hoặc runner đặc quyền.
- [ ] Dependency, action, base image và reusable workflow có nguồn và phiên bản được kiểm soát.
- [ ] Runner được cô lập, có quyền tối thiểu, credential ngắn hạn và workspace sạch.
- [ ] Signing service xác minh builder, repository, workflow và policy trước khi ký.
- [ ] Artifact có digest bất biến, SBOM và provenance gắn đúng digest.
- [ ] Registry giới hạn quyền push, delete, retag và quản trị.
- [ ] Deployment xác minh chữ ký, provenance, nguồn và digest trước khi chạy.
- [ ] Workload production có identity, secret, network và quyền tối thiểu.
- [ ] Có log, cảnh báo, kiểm thử breakpoint và quy trình thu hồi/rollback.
- [ ] Mô hình được cập nhật khi dependency, vendor, workflow, runner hoặc quyền thay đổi.

## 15. Tự kiểm tra

**Tình huống 1:** Một image có chữ ký hợp lệ nhưng được ký bởi identity của workflow thử nghiệm từ pull request bên ngoài. Có nên cho image chạy production không?

**Gợi ý trả lời:** Không, nếu policy chỉ cho phép release pipeline được phê duyệt. Chữ ký xác nhận identity đã ký theo cơ chế khóa, nhưng consumer phải kiểm tra builder, repository, ref, workflow và môi trường phát hành có được phép hay không.

**Tình huống 2:** SBOM không liệt kê package có lỗ hổng. Có thể kết luận artifact không bị ảnh hưởng không?

**Gợi ý trả lời:** Chưa thể kết luận chỉ từ SBOM. Cần xác minh SBOM gắn đúng digest, cách tạo và độ bao phủ, dependency gián tiếp, package được đóng gói hoặc tải động, và việc mã bị ảnh hưởng có được sử dụng hay không.

**Tình huống 3:** CI runner có quyền đọc secret registry nhưng không có quyền deploy. Đường tấn công đã bị chặn hoàn toàn chưa?

**Gợi ý trả lời:** Chưa. Kẻ tấn công vẫn có thể publish artifact độc hại nếu token cho phép ghi registry hoặc làm thay đổi artifact được consumer tin cậy. Cần xác định chính xác quyền token, policy registry, signing và xác minh tại deployment.

**Bài tập áp dụng:** Chọn một ứng dụng đang được build và triển khai. Vẽ supply chain path từ dependency hoặc repository tới production. Với từng cạnh, ghi chủ thể, quyền, điều kiện kích hoạt, dữ liệu/credential đi qua và bằng chứng xác minh. Chọn ba đường có tác động cao nhất, đánh dấu breakpoint hiện có, tạo ít nhất ba ca kiểm thử cho mỗi breakpoint và đề xuất thứ tự khắc phục dựa trên khả năng tiếp cận, quyền và tác động.

## Kết luận

Supply chain path cho thấy cách một điểm yếu trong package, tài khoản, workflow, runner hoặc registry có thể chuyển thành thay đổi artifact và tác động production. Muốn giảm rủi ro, cần nhìn toàn bộ đường đi, xác định quyền và ranh giới tin cậy tại từng bước, đồng thời xác minh artifact ở nơi consumer chấp nhận nó. Inventory, SBOM, chữ ký và provenance cung cấp bằng chứng bổ sung; hiệu quả bảo vệ phụ thuộc vào policy xác minh, quyền tối thiểu, runner cô lập, kiểm soát triển khai và khả năng phát hiện thay đổi bất thường.
