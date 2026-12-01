# Kiểm soát truy cập và dữ liệu nhạy cảm trong môi trường thử nghiệm

Internal Developer Platform (IDP) thường cung cấp nhiều môi trường để developer xây dựng, kiểm thử, demo và vận hành ứng dụng. Môi trường development, test, staging và production có thể dùng chung một nền tảng điều phối nhưng cần có ranh giới truy cập, dữ liệu, network và credential phù hợp với mục đích của từng môi trường. Nếu môi trường thử nghiệm được cấp quyền quá rộng hoặc chứa bản sao dữ liệu production không được bảo vệ, nó có thể trở thành đường vòng để truy cập dữ liệu nhạy cảm, lộ secret hoặc tác động ngược tới hệ thống thật.

Một môi trường non-production không tự động là môi trường ít rủi ro. Developer thường có quyền debug rộng hơn, workload có thể chạy code chưa được kiểm chứng, dữ liệu có thể được sao chép để tái hiện lỗi và các endpoint thử nghiệm có thể mở tạm thời. Những điều kiện đó làm tăng khả năng lộ dữ liệu hoặc bị lợi dụng để di chuyển ngang trong hệ thống. Vì vậy, IDP cần biến các ranh giới an toàn thành mặc định của workflow: tạo môi trường với identity riêng, dữ liệu phù hợp, network được giới hạn, secret ngắn hạn và chính sách có thể kiểm tra.

Bài viết tập trung vào cách kiểm soát truy cập và bảo vệ dữ liệu nhạy cảm trong môi trường thử nghiệm. Các nội dung chính gồm phân vùng môi trường, phân biệt human identity với workload identity, least privilege, phân loại và tạo dữ liệu kiểm thử, quản lý secret, network isolation, logging, môi trường tạm thời, policy-as-code và ví dụ triển khai end-to-end trong IDP.

## Mục tiêu bảo vệ môi trường thử nghiệm

Một thiết kế an toàn cần bảo đảm developer vẫn có thể thử nghiệm nhanh, trong khi lỗi hoặc hành vi độc hại trong môi trường thử nghiệm không dễ lan sang dữ liệu và hệ thống quan trọng.

Các mục tiêu cần đạt:

- **Tách biệt quyền:** quyền truy cập non-production được cấp theo nhiệm vụ và phạm vi cụ thể; quyền production được quản lý riêng.
- **Giới hạn dữ liệu:** chỉ đưa dữ liệu cần thiết vào môi trường thử nghiệm, với mức bảo vệ tương xứng với độ nhạy cảm.
- **Tách biệt credential:** mỗi môi trường và workload dùng identity/secret riêng, ưu tiên credential ngắn hạn.
- **Giới hạn kết nối:** workload thử nghiệm chỉ kết nối tới dependency được phép; không mặc định truy cập mạng nội bộ hoặc production.
- **Có thể truy vết:** hành động truy cập dữ liệu, secret và resource nhạy cảm được ghi nhận theo chính sách.
- **Tự động hết hạn:** môi trường, dữ liệu và quyền tạm thời có vòng đời, owner và cơ chế thu hồi.
- **Duy trì khả năng kiểm thử:** dữ liệu synthetic hoặc đã xử lý vẫn phản ánh đủ đặc tính để kiểm thử chức năng, hiệu năng và tích hợp.

Không nên giải quyết an toàn bằng cách cấm mọi truy cập hoặc làm quy trình xin quyền quá phức tạp. Mục tiêu là cung cấp con đường được hỗ trợ để developer thực hiện công việc mà không cần tự tạo database, credential hay network rule ngoài kiểm soát.

## Phân vùng môi trường và ranh giới tin cậy

Các môi trường thường được chia theo giai đoạn phát triển, nhưng tên gọi không đủ để bảo đảm cách ly. Một namespace `dev` trong cùng cluster production có thể vẫn chia sẻ node, control plane, network, service account hoặc secret backend. Cần xác định ranh giới tin cậy ở từng lớp.

### Vai trò của từng môi trường

| Môi trường | Mục đích chính | Dữ liệu phù hợp | Quyền và kiểm soát gợi ý |
| --- | --- | --- | --- |
| Development | Phát triển tính năng và debug thường xuyên | Synthetic data, fixture hoặc dữ liệu đã khử định danh phù hợp | Quyền developer trong project; không dùng production credential; network giới hạn |
| Test / QA | Kiểm thử chức năng, tích hợp và regression | Dataset kiểm thử có version, synthetic hoặc masked theo policy | Quyền theo test role; dữ liệu được reset; truy cập service phụ thuộc có kiểm soát |
| Staging / Pre-production | Xác minh cấu hình gần production, release rehearsal | Dữ liệu synthetic hoặc dữ liệu đã xử lý được phê duyệt; quy mô có thể đại diện | Quyền deploy có kiểm soát; policy gần production; secret riêng |
| Preview / Ephemeral | Kiểm thử một pull request, branch hoặc thay đổi ngắn hạn | Dataset nhỏ, synthetic và có TTL | Tạo tự động, scope theo PR/team, xóa khi hết hạn |
| Production | Phục vụ người dùng và dữ liệu thật | Dữ liệu thật theo mục đích được phép | Quyền hạn chế, approval, audit, change control và monitoring tăng cường |

Staging có thể cần cấu hình gần production để kiểm thử hành vi, nhưng không vì thế mà cần bản sao dữ liệu production hoặc quyền production. Hãy mô phỏng topology, phiên bản, quota và policy ở mức cần thiết, rồi dùng dữ liệu phù hợp cho mục đích kiểm thử.

### Các lớp ranh giới cần xem xét

Ranh giới môi trường có thể được triển khai ở nhiều lớp:

| Lớp | Cơ chế tách biệt | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Organization / account / subscription | Tài khoản hoặc project cloud riêng | Non-production có thể truy cập IAM resource của production không? |
| Cluster / control plane | Cluster riêng hoặc cluster được harden và phân vùng | Một workload thử nghiệm có thể ảnh hưởng control plane hay node production không? |
| Namespace / project | Namespace, project hoặc tenant riêng | RBAC, quota và network policy có giới hạn đúng phạm vi không? |
| Network | VPC/VNet, subnet, firewall, security group và egress policy | Non-production có thể kết nối tới production database hoặc metadata endpoint không? |
| Identity | Service account, workload identity và role riêng | Credential của dev có được dùng trong prod không? |
| Secret store | Path, namespace, key hoặc vault riêng | Quyền đọc secret có bị kế thừa quá rộng không? |
| Data store | Database, schema, bucket và encryption key riêng | Test có đọc hoặc ghi dữ liệu thật không? |
| IaC state | Backend, workspace hoặc state scope riêng | Một workflow có thể thay đổi state của môi trường khác không? |
| Observability | Tenant, project, retention và access policy | Log hoặc trace non-production có chứa dữ liệu nhạy cảm không? |

Không phải mọi tổ chức đều cần một cluster riêng cho từng môi trường. Có thể dùng cluster chung nếu cơ chế isolation đủ mạnh và threat model chấp nhận được. Tuy nhiên, resource có rủi ro cao, workload không tin cậy hoặc yêu cầu compliance đặc biệt có thể cần boundary mạnh hơn như account, cluster, network hoặc key riêng.

### Tránh nhầm namespace với ranh giới bảo mật hoàn chỉnh

Namespace giúp tổ chức tài nguyên và áp dụng RBAC/quota trong Kubernetes, nhưng không tự tạo ra mọi ranh giới cần thiết. Cần kết hợp:

- RBAC giới hạn thao tác API theo namespace;
- NetworkPolicy hoặc cơ chế tương đương giới hạn traffic;
- Pod Security Standards hoặc chính sách admission phù hợp;
- resource quota và limit range;
- service account riêng và workload identity;
- secret scope và quyền đọc tối thiểu;
- node isolation hoặc cluster riêng khi mức rủi ro yêu cầu.

Nếu một pod có thể dùng host network, mount host path hoặc chạy privileged không cần thiết, ranh giới namespace có thể không đủ. Admission policy cần chặn cấu hình nguy hiểm theo baseline của tổ chức.

## Kiểm soát truy cập theo danh tính và ngữ cảnh

IDP cần phân biệt người dùng thực hiện thao tác, workload chạy ứng dụng và service của nền tảng. Ba loại principal này có vòng đời và quyền khác nhau. Không nên dùng một tài khoản kỹ thuật chung cho developer, pipeline và ứng dụng.

### Human identity và workload identity

| Danh tính | Ví dụ | Cách cấp quyền |
| --- | --- | --- |
| Human identity | Developer, tester, reviewer, operator | SSO/OIDC, MFA theo policy, group/role và quyền tạm thời |
| Workload identity | Pod, CI runner, deployment controller, test automation | OIDC federation, service account hoặc cơ chế identity của cloud |
| Platform service identity | Provisioning API, secret broker, policy engine | Service-to-service identity với scope tối thiểu và rotation |

Developer có thể được phép deploy vào development nhưng không có quyền đọc secret production. CI runner của project `payments` có thể deploy service trong namespace staging của project đó, nhưng không được dùng token của một pipeline khác. Secret broker có thể cấp credential cho workload đã xác thực mà không cần tiết lộ credential dài hạn cho developer.

Ưu tiên workload identity ngắn hạn thay cho access key tĩnh. Khi chạy trên Kubernetes hoặc cloud, có thể dùng OIDC federation để workload đổi token có audience và subject được ràng buộc thành credential ngắn hạn. Token cần có thời hạn, issuer đáng tin cậy và điều kiện về namespace, service account, repository hoặc pipeline identity.

### RBAC và ABAC

RBAC gán quyền theo vai trò như `developer`, `tester`, `service-owner` hoặc `platform-operator`. ABAC bổ sung điều kiện dựa trên thuộc tính của principal, resource và context như project, environment, data classification, criticality hoặc thời gian.

Ví dụ quyết định truy cập:

| Principal | Action | Resource | Kết quả mong muốn |
| --- | --- | --- | --- |
| Developer thuộc team payments | Deploy | payments/dev | Allow |
| Developer thuộc team payments | Read secret | payments/prod | Deny |
| CI workload của payments | Deploy | payments/staging | Allow nếu image và pipeline đạt policy |
| CI workload của payments | Read secret | identity/prod | Deny |
| Tester được chỉ định | Read test dataset | payments/qa | Allow theo thời hạn và dataset scope |
| Platform operator | Xem metadata | Project được phân công | Allow; nội dung secret vẫn bị che |

Policy nên kiểm tra ít nhất principal, action, resource, environment và điều kiện liên quan. Không nên dựa vào tên namespace do client gửi mà không xác minh resource thuộc project nào.

### Least privilege và quyền tạm thời

Quyền cần được cấp theo nhiệm vụ, giới hạn phạm vi và thời gian. Một số thực hành:

- mặc định developer có quyền trong project và môi trường non-production được phân công;
- production access cần role riêng, approval và audit theo policy;
- dùng just-in-time access cho thao tác debug hoặc điều tra đặc biệt;
- giới hạn thời hạn role binding và tự động thu hồi khi hết hạn;
- tránh group dùng chung quá rộng như `all-engineers-admin`;
- tách quyền đọc secret, deploy, thay đổi policy và quản trị hạ tầng;
- review quyền khi developer chuyển team hoặc rời tổ chức;
- kiểm tra quyền định kỳ và phát hiện role binding không còn owner.

Quyền debug rộng trong development vẫn có thể gây rủi ro nếu môi trường chứa dữ liệu nhạy cảm hoặc có kết nối tới hệ thống nội bộ. Hãy đánh giá quyền dựa trên tài sản có thể truy cập, không chỉ dựa vào nhãn `dev`.

## Phân loại dữ liệu trước khi đưa vào môi trường test

Một quy trình test cần dữ liệu đủ đại diện để tái hiện hành vi, nhưng không phải lúc nào cũng cần dữ liệu thật. Trước khi sao chép hoặc tạo dataset, phải biết dữ liệu thuộc loại nào, ai có quyền sử dụng, được lưu ở đâu và khi nào phải xóa.

### Phân loại dữ liệu

Một mô hình phân loại minh họa:

| Mức | Ví dụ | Quy tắc sử dụng trong non-production |
| --- | --- | --- |
| Public | Tài liệu công khai, dữ liệu demo đã phát hành | Có thể dùng theo license và mục đích đã cho phép |
| Internal | Metadata dịch vụ, dữ liệu vận hành không nhạy cảm | Chỉ chia sẻ trong phạm vi tổ chức và theo quyền |
| Confidential | Thông tin khách hàng nội bộ, dữ liệu giao dịch, dữ liệu nhân sự | Ưu tiên synthetic hoặc masking; truy cập và retention bị giới hạn |
| Restricted / Highly sensitive | Dữ liệu định danh, tài chính, sức khỏe, credential, key hoặc dữ liệu bị ràng buộc pháp lý | Không đưa vào non-production trừ khi có cơ sở, biện pháp bảo vệ và phê duyệt rõ ràng theo policy |

Tên phân loại và tiêu chí thực tế phải theo data classification policy của tổ chức. Một dataset có thể chứa nhiều loại trường với độ nhạy cảm khác nhau; phân loại dataset theo trường nhạy cảm nhất hoặc theo quy tắc tổng hợp được phê duyệt.

### Lựa chọn dữ liệu kiểm thử

| Phương pháp | Cách hoạt động | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Synthetic data | Tạo dữ liệu mới theo schema và đặc tính cần kiểm thử | Development, integration, performance test và demo | Không tạo dữ liệu có thể bị hiểu nhầm là người thật; giữ tính hợp lệ và phân phối phù hợp |
| Masking | Thay hoặc biến đổi trường nhạy cảm trong dữ liệu nguồn | Khi cần giữ cấu trúc và quan hệ của dataset | Masking yếu có thể đảo ngược hoặc vẫn nhận diện được cá nhân |
| Tokenization | Thay giá trị bằng token, ánh xạ được giữ riêng trong hệ thống bảo vệ | Test cần giữ quan hệ hoặc định dạng nhất định | Token vault và mapping vẫn là dữ liệu nhạy cảm; giới hạn quyền truy cập |
| Generalization | Giảm độ chi tiết, ví dụ ngày thành tháng hoặc tuổi thành nhóm | Phân tích và test không cần độ chính xác từng bản ghi | Có thể vẫn tái nhận diện khi kết hợp nhiều thuộc tính |
| Sampling có kiểm soát | Lấy tập con theo mục đích test | Khi cần dataset nhỏ | Không mặc định sampling làm dữ liệu an toàn; bản ghi gốc vẫn nhạy cảm |
| Fixture / test factory | Tạo bộ dữ liệu cố định trong test suite | Unit và integration test | Tránh hard-code secret hoặc dữ liệu thật vào repository |

Synthetic data thường là lựa chọn ưu tiên vì không cần đưa bản ghi thật sang môi trường thử nghiệm. Nếu cần dùng dữ liệu nguồn để tái hiện lỗi, masking hoặc tokenization phải được đánh giá theo khả năng tái nhận diện, quan hệ giữa các bảng, dữ liệu hiếm và các trường có thể kết hợp.

### Masking không đồng nghĩa với ẩn danh

Thay tên bằng chuỗi giả chưa chắc đã làm dữ liệu vô danh. Một bản ghi có thể nhận diện lại qua tổ hợp ngày sinh, địa điểm, mã giao dịch, lịch sử hành vi hoặc các thuộc tính hiếm. Hash email cũng có thể bị dò nếu không có biện pháp phù hợp và không nên được coi là ẩn danh mặc định.

Khi thiết kế masking:

- xác định mục đích test và các trường thực sự cần giữ;
- thay thế trực tiếp định danh như tên, email, số điện thoại và địa chỉ;
- xử lý các định danh gián tiếp và thuộc tính hiếm;
- giữ tính nhất quán giữa các bảng bằng mapping an toàn;
- đánh giá nguy cơ liên kết với nguồn dữ liệu khác;
- kiểm soát quyền truy cập mapping/token vault;
- kiểm tra output trước khi publish dataset;
- ghi lại phương pháp, phiên bản và thời điểm xử lý.

Nếu vẫn có thể liên kết lại với cá nhân hoặc dữ liệu gốc, dataset vẫn cần được bảo vệ theo policy tương ứng. Không quảng cáo dữ liệu là anonymous chỉ vì một số trường đã được che.

### Giữ tính hữu ích của dữ liệu test

Masking quá mạnh có thể làm mất các đặc tính cần kiểm thử. Ví dụ, thay mọi giá trị thành một chuỗi cố định có thể phá vỡ uniqueness constraint; xóa quan hệ giữa customer và order làm test tích hợp không còn ý nghĩa.

Hãy xác định thuộc tính cần giữ theo loại test:

- schema và constraint;
- cardinality và phân phối dữ liệu;
- quan hệ khóa chính/khóa ngoại;
- độ dài, định dạng và pattern;
- dữ liệu biên, null, duplicate và malformed input;
- thứ tự thời gian và trạng thái nghiệp vụ;
- skew hoặc hot key cho test hiệu năng.

Synthetic data generator có thể tạo dữ liệu phù hợp các đặc tính đó mà không sao chép bản ghi thật. Với performance test, cần tạo khối lượng và phân phối đủ đại diện, đồng thời tránh đưa dữ liệu nhạy cảm vào kết quả benchmark.

## Quản lý vòng đời và nguồn gốc dataset

Dataset trong môi trường thử nghiệm cần có owner, mục đích, nguồn gốc, phân loại, phương pháp xử lý, thời hạn và quy trình xóa. Nếu dữ liệu được refresh định kỳ, cần kiểm tra lại masking và quyền trước khi công bố bản mới.

Metadata dataset có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `dataset_id` và `version` | Định danh và phiên bản dataset |
| `owner_team` | Nhóm chịu trách nhiệm dữ liệu |
| `purpose` | Mục đích test hoặc phân tích được cho phép |
| `source_classification` | Phân loại dữ liệu nguồn |
| `output_classification` | Phân loại sau synthetic/masking |
| `transformation_method` | Synthetic, masking, tokenization hoặc generalization |
| `transformation_version` | Phiên bản generator hoặc quy tắc xử lý |
| `approved_environments` | Môi trường được phép sử dụng |
| `access_policy` | Vai trò và điều kiện truy cập |
| `created_at`, `expires_at` | Thời điểm tạo và hạn dùng |
| `retention_policy` | Thời hạn lưu và cách xóa |
| `lineage_reference` | Tham chiếu nguồn và quy trình tạo, không nhất thiết lộ vị trí dữ liệu gốc |

Khi hết hạn, dataset phải được xóa hoặc tái tạo theo quy trình. Xóa bản ghi metadata mà không xóa object, snapshot, replica hoặc backup có thể khiến dữ liệu vẫn tồn tại. Cần xác định rõ phạm vi xóa và thời hạn hết hiệu lực của bản sao lưu theo policy.

### Refresh dữ liệu an toàn

Nếu test cần dataset được làm mới hàng tuần, workflow có thể:

1. Xác minh nguồn dữ liệu và mục đích sử dụng còn được phê duyệt.
2. Đọc dữ liệu bằng identity chỉ có quyền trên tập nguồn cần thiết.
3. Chạy masking/synthetic transformation trong vùng xử lý cô lập.
4. Kiểm tra chất lượng, tính nhất quán và nguy cơ tái nhận diện.
5. Ghi metadata lineage, version và thời hạn.
6. Publish dataset vào môi trường được phép với quyền đọc giới hạn.
7. Thu hồi bản cũ theo retention và xác minh xóa.

Không nên để test environment truy cập trực tiếp production database chỉ để lấy dữ liệu mới nhất. Hãy dùng data pipeline được kiểm soát, snapshot đã xử lý hoặc generator chuyên dụng.

## Quản lý secret và credential theo môi trường

Secret có thể là password, API key, certificate, signing key, token, connection string hoặc private key. Secret của production không nên được sao chép vào development hoặc test để “cho giống thật”. Mỗi môi trường cần credential riêng, scope riêng và quy trình rotation riêng.

### Nguyên tắc secret management

- Lưu secret trong secret manager được phê duyệt; repository chỉ chứa reference hoặc tên secret.
- Cấp credential ngắn hạn cho workload qua workload identity khi có thể.
- Tách secret path, namespace hoặc vault theo project và environment.
- Giới hạn quyền đọc theo service account, operation và resource scope.
- Không ghi secret vào log, exception message, pipeline output hoặc artifact.
- Không dùng một key dùng chung cho nhiều project hoặc nhiều môi trường.
- Rotation và revoke phải có quy trình, owner và audit.
- Secret mẫu trong fixture phải là giá trị giả không có quyền truy cập hệ thống thật.

Ví dụ cấu hình chỉ tham chiếu secret:

```yaml
apiVersion: v1
kind: SecretProviderClass
metadata:
  name: payments-test-db
  namespace: payments-test
spec:
  parameters:
    vaultPath: nonprod/payments/test/database
    identityRef: workload:payments-test/ledger-api
```

Đây là YAML minh họa cho ý tưởng tích hợp secret provider. Schema thực tế tùy controller. Không đưa giá trị password vào file này; `vaultPath` và identity cần được kiểm tra bởi policy để tránh workload đọc secret ngoài project hoặc environment.

### Tách credential theo environment

Một workload chạy ở development chỉ nên nhận credential của dependency development. Nếu cần test tích hợp với một dịch vụ staging, cấp credential staging có scope giới hạn và thời hạn phù hợp; không dùng credential production để test. Credential cần được ràng buộc với principal và environment để giảm khả năng sử dụng nhầm.

Pipeline cũng cần tách identity. Một pipeline chạy unit test không cần quyền deploy production. Job deploy production nên dùng một workload identity riêng, được cấp quyền theo approval và release context. Không lưu token production trong biến môi trường của mọi pipeline chỉ để tiện sử dụng.

## Network isolation và kiểm soát luồng dữ liệu

Môi trường thử nghiệm thường cần truy cập package registry, source control, test API và một số dịch vụ dùng chung. Nhưng quyền kết nối rộng tới mạng nội bộ hoặc production có thể tạo đường di chuyển ngang nếu workload bị xâm nhập.

Các biện pháp phù hợp:

- tách VPC/VNet hoặc subnet theo environment khi cần boundary mạnh;
- áp dụng default-deny ingress/egress rồi mở các luồng cần thiết;
- giới hạn kết nối từ non-production tới production;
- dùng private endpoint hoặc proxy được quản lý để truy cập dependency;
- kiểm soát DNS và chặn truy cập metadata endpoint không cần thiết;
- phân tách network policy giữa namespace và workload;
- giới hạn outbound tới package registry, artifact store và external API;
- ghi nhận flow log theo retention và quyền phù hợp.

Không nên mặc định rằng traffic nội bộ là đáng tin cậy. Một service thử nghiệm có thể chứa dependency chưa được cập nhật hoặc code từ branch chưa review. Service-to-service communication cần xác thực và authorization, kể cả khi hai workload cùng cluster.

### Luồng truy cập mẫu

| Nguồn | Đích | Chính sách gợi ý |
| --- | --- | --- |
| Developer workstation | Dev portal / dev API | SSO, MFA theo policy, TLS và project scope |
| Dev workload | Test database | Allow qua private endpoint và workload identity riêng |
| Dev workload | Production database | Deny mặc định |
| CI runner | Artifact registry | Allow push/pull theo repository và job identity |
| CI runner | Production deploy API | Chỉ allow cho deployment job đã được phê duyệt |
| Test environment | External internet | Egress allowlist hoặc proxy theo nhu cầu |
| Ephemeral environment | Shared internal service | Chỉ mở endpoint được khai báo, giới hạn thời hạn |

Nếu cần tái hiện lỗi liên quan tới production integration, hãy tạo test double, contract test hoặc một luồng data transfer được kiểm soát. Mở network trực tiếp tới production cần được đánh giá như một ngoại lệ có scope và thời hạn.

## Policy-as-code trong workflow tạo môi trường

IDP có thể kiểm tra policy ngay khi developer yêu cầu môi trường và lặp lại kiểm tra trước khi deploy hoặc truy cập dữ liệu. Policy-as-code giúp quy tắc nhất quán giữa portal, CLI, API và CI/CD.

Một workflow provisioning có thể kiểm tra:

- project và owner hợp lệ;
- environment được phép tạo;
- data classification phù hợp với environment;
- workload identity và service account nằm trong allowlist;
- secret reference thuộc đúng project/environment;
- network rule không mở kết nối cấm;
- image và dependency đáp ứng baseline;
- resource quota và cost budget;
- TTL cho ephemeral environment;
- audit và telemetry được cấu hình.

Kết quả policy nên phân biệt:

| Kết quả | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `PASS` | Đáp ứng điều kiện | Cho phép workflow tiếp tục |
| `WARN` | Có rủi ro hoặc khuyến nghị cần xem xét | Hiển thị lý do và owner chịu trách nhiệm |
| `REQUIRES_APPROVAL` | Cần người có thẩm quyền chấp thuận | Chuyển tới approval workflow |
| `DENY` | Vi phạm điều kiện bắt buộc | Chặn thao tác và nêu remediation phù hợp |

Ví dụ policy giả mã:

```text
if environment != "production":
    require(dataset.classification in ["public", "internal", "masked"])
    deny(secret.environment == "production")
    deny(network.destination == "production-data-plane")
    require(workload.identity.environment == environment)
    require(environment.ttl <= policy.max_nonprod_ttl)
```

Đây là ví dụ logic, không phải cú pháp của policy engine cụ thể. Trong thực tế, quy tắc cần đánh giá data classification sau xử lý, danh sách ngoại lệ hợp lệ và loại workload. Không nên dùng một chuỗi tên `masked` do người dùng tự khai báo làm bằng chứng dữ liệu đã được xử lý an toàn; trạng thái cần đến từ pipeline đáng tin cậy.

### Kiểm tra tại nhiều thời điểm

Một policy pass lúc tạo môi trường không bảo đảm môi trường luôn an toàn. Team có thể thêm secret, mở network hoặc thay đổi workload sau đó. Cần kiểm tra ở các thời điểm phù hợp:

- khi tạo resource hoặc dataset;
- khi thay đổi manifest, pipeline hoặc network rule;
- khi deploy artifact;
- khi cấp hoặc gia hạn quyền;
- khi refresh dữ liệu;
- khi review định kỳ hoặc phát hiện drift.

Policy cần có owner, version và audit. Nếu policy thay đổi khiến một môi trường đang chạy không còn phù hợp, hệ thống cần xác định hành động: cảnh báo, chặn thay đổi mới, yêu cầu remediation hoặc cô lập theo mức rủi ro. Không nên xóa dữ liệu hay dừng workload production-like một cách bất ngờ nếu có thể gây ảnh hưởng kiểm thử quan trọng; xử lý cần theo quy trình.

## Môi trường ephemeral và tự động thu hồi

Ephemeral environment là môi trường được tạo cho một pull request, branch, test run hoặc buổi demo rồi tự động hết hạn. Nó giúp developer kiểm tra thay đổi trong môi trường cô lập, nhưng nếu không có TTL và cleanup, các môi trường tạm có thể tích lũy resource, secret và dữ liệu.

Mỗi ephemeral environment nên có:

- owner và liên kết tới PR/branch/test run;
- environment ID duy nhất;
- project và resource scope;
- dataset synthetic hoặc masked được phép;
- workload identity và secret riêng;
- network policy giới hạn;
- quota và budget;
- TTL, thời điểm hết hạn và quy tắc gia hạn;
- cleanup workflow có thể retry và đối soát.

Cleanup không chỉ xóa namespace. Cần xử lý database, bucket, snapshot, DNS, firewall rule, identity binding, secret lease, certificate và tài nguyên phụ thuộc. Một số dữ liệu có retention riêng hoặc cần giữ artifact kiểm thử; ngoại lệ phải được ghi rõ và có owner.

### Vòng đời ephemeral environment

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> PolicyChecked
    PolicyChecked --> Provisioning
    Provisioning --> Ready
    Ready --> ExpiryPending
    ExpiryPending --> Extended: owner gia hạn hợp lệ
    Extended --> Ready
    ExpiryPending --> Cleaning: TTL hết hạn
    Ready --> Cleaning: PR closed hoặc test kết thúc
    Cleaning --> Reconciliation: cleanup chưa hoàn tất
    Reconciliation --> Cleaning: retry cleanup
    Cleaning --> Deleted
    Deleted --> [*]
```

Nếu cleanup thất bại, môi trường phải được đánh dấu cần đối soát và tiếp tục retry theo chính sách. Không được coi job cleanup thành công chỉ vì namespace đã xóa trong khi cloud database hoặc public IP vẫn tồn tại.

## Bảo vệ log, trace và artifact kiểm thử

Môi trường thử nghiệm thường bật debug log chi tiết hơn production. Điều này có thể làm lộ request body, header authorization, email, số điện thoại, token hoặc dữ liệu nhạy cảm khác.

Các biện pháp:

- redact header và field nhạy cảm ở logger, collector và gateway;
- tránh log toàn bộ request/response trong môi trường có dữ liệu confidential;
- không đưa secret vào exception, test failure message hoặc screenshot;
- dùng correlation ID thay vì ghi định danh cá nhân không cần thiết;
- giới hạn ai có thể truy cập log, trace, dump và test artifact;
- đặt retention ngắn phù hợp với mục đích non-production;
- quét artifact trước khi chia sẻ hoặc upload lên hệ thống chung;
- bảo vệ core dump, heap dump và file database snapshot như dữ liệu có thể nhạy cảm.

Masking trong database không tự bảo vệ log. Một ứng dụng có thể log dữ liệu trước khi transformation hoặc gửi dữ liệu tới tracing backend. Hãy kiểm tra toàn bộ đường đi của dữ liệu, không chỉ database test.

## Break-glass và truy cập khẩn cấp

Đôi khi developer hoặc operator cần truy cập đặc biệt để điều tra một lỗi khó tái hiện. Break-glass access cần có lý do, phạm vi, thời hạn, người phê duyệt theo policy và audit đầy đủ.

Một quy trình break-glass có thể yêu cầu:

1. Người yêu cầu mô tả incident, resource và action cần thực hiện.
2. Identity service cấp role tạm thời theo scope nhỏ nhất.
3. MFA hoặc xác minh bổ sung được áp dụng theo policy.
4. Session và thao tác được ghi audit; secret không xuất hiện trong log.
5. Quyền tự hết hạn và được thu hồi ngay khi không còn cần.
6. Owner review lại hành động và xác nhận dữ liệu hoặc cấu hình không bị thay đổi ngoài dự kiến.

Break-glass không nên trở thành cách sử dụng thường ngày để tránh workflow self-service. Nếu cùng một ngoại lệ lặp lại, hãy cải thiện role, policy hoặc quy trình hỗ trợ thay vì cấp quyền khẩn cấp liên tục.

## Ví dụ end-to-end: tạo môi trường test cho payments service

Một developer muốn kiểm thử thay đổi trong `ledger-api` bằng một môi trường test riêng cho pull request.

1. **Yêu cầu:** developer chọn template `http-service-preview`, liên kết PR và project `payments`.
2. **Identity:** portal xác thực developer qua SSO; provisioning API kiểm tra membership và quyền tạo ephemeral environment.
3. **Policy:** policy yêu cầu owner hợp lệ, TTL tối đa, image từ registry được duyệt, workload identity riêng và không có egress tới production data plane.
4. **Dataset:** workflow tạo dataset synthetic có schema tương thích với test; metadata ghi version, purpose, owner và expiry.
5. **Secrets:** secret broker cấp credential ngắn hạn tới test database; không dùng production secret.
6. **Network:** network policy chỉ cho phép test workload gọi test database, mock payment gateway và artifact registry cần thiết.
7. **Provisioning:** IDP tạo namespace, database test, service account, secret reference, route nội bộ và dashboard.
8. **Test:** CI runner dùng workload identity của PR để deploy image và chạy integration test; output được redact trước khi gửi tới log backend.
9. **Review:** developer và reviewer xem kết quả test; nếu cần truy cập debug, họ dùng quyền tạm thời trong namespace preview.
10. **Cleanup:** khi PR đóng hoặc TTL hết hạn, workflow thu hồi identity, secret lease, network rule và xóa resource. Nếu một database không xóa được, job chuyển sang trạng thái cần reconciliation và cảnh báo owner.

Trong luồng này, developer có môi trường đủ gần với ứng dụng thật để kiểm thử nhưng không cần dữ liệu hoặc credential production. Các kiểm soát được áp dụng tự động từ template và policy, còn metadata giúp platform team truy ra owner và xử lý tài nguyên hết hạn.

## Đo lường hiệu quả và mức độ an toàn

Chỉ số cần phản ánh cả trải nghiệm developer lẫn hiệu quả bảo vệ. Nếu chỉ đo thời gian tạo môi trường, nhóm có thể vô tình nới quyền hoặc bỏ qua cleanup để đạt tốc độ.

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Provisioning | Time to ready, provisioning success rate | Developer có tạo được môi trường nhanh và ổn định không? |
| Access | Số quyền vượt scope, quyền tạm thời quá hạn | Quyền có được cấp và thu hồi đúng không? |
| Data protection | Tỷ lệ dataset có classification/provenance, số vi phạm policy | Dữ liệu test có được kiểm soát đúng không? |
| Secret | Secret scan finding, credential age, rotation compliance | Secret có bị lộ hoặc tồn tại quá lâu không? |
| Network | Số rule egress ngoại lệ, denied flow và cross-environment attempt | Môi trường có kết nối đúng phạm vi không? |
| Ephemeral lifecycle | Cleanup success rate, resource quá hạn, chi phí orphan | Tài nguyên tạm có được thu hồi đầy đủ không? |
| Observability | Redaction coverage, log access audit, retention compliance | Telemetry có hữu ích mà không lộ dữ liệu không? |
| Developer experience | Tỷ lệ tự phục vụ, số bước xin quyền, thời gian debug | Kiểm soát có hỗ trợ công việc hay tạo ma sát quá mức? |

Metric cần có mẫu số và phân loại theo environment, project và loại workload. Số lần truy cập bị từ chối tăng có thể là dấu hiệu policy chặn đúng hành vi bất thường, nhưng cũng có thể do role được cấu hình sai. Hãy kết hợp metric với audit, incident, feedback và review policy.

## Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho rằng non-production không chứa dữ liệu nhạy cảm | Dữ liệu thật hoặc secret bị sao chép vào môi trường thử nghiệm | Phân loại dữ liệu trước khi tạo dataset và kiểm tra provenance |
| Dùng chung credential giữa dev và prod | Workload thử nghiệm có thể truy cập hệ thống thật | Tách identity và secret theo environment |
| Coi namespace là ranh giới bảo mật đầy đủ | Workload có thể truy cập node, network hoặc secret ngoài scope | Kết hợp RBAC, NetworkPolicy, admission và isolation phù hợp |
| Chỉ che tên và email | Có thể tái nhận diện qua thuộc tính khác | Đánh giá quasi-identifier và nguy cơ liên kết |
| Cho phép egress rộng để test dễ hơn | Tăng khả năng di chuyển ngang và exfiltration | Default-deny và allowlist theo dependency |
| Ghi request body khi debug | Secret hoặc dữ liệu cá nhân lọt vào log | Redaction và giới hạn nội dung log |
| Dùng secret tĩnh trong pipeline | Credential tồn tại lâu và khó thu hồi | Workload identity và secret ngắn hạn |
| Tạo ephemeral environment không có cleanup | Tài nguyên, quyền và dữ liệu bị bỏ lại | TTL, cleanup workflow và reconciliation |
| Cấp quyền khẩn cấp không hết hạn | Break-glass trở thành quyền thường trực | JIT access, expiry và audit |
| Chỉ kiểm tra policy lúc tạo | Thay đổi sau đó có thể làm môi trường mất an toàn | Revalidate khi deploy, thay quyền, refresh data và phát hiện drift |

## Checklist trước khi mở môi trường thử nghiệm

Trước khi cấp một môi trường mới hoặc refresh dataset, nhóm ứng dụng và platform team nên xác nhận:

- mục đích, owner, environment và thời hạn được khai báo;
- ranh giới account/cluster/namespace/network/state được xác định theo rủi ro;
- human identity và workload identity được tách biệt;
- role và permission theo least privilege, có thời hạn và quy trình thu hồi;
- dataset được phân loại, có provenance và phù hợp môi trường;
- synthetic/masking/tokenization đã được kiểm tra theo nguy cơ tái nhận diện;
- secret riêng theo environment, không chứa credential production;
- network ingress/egress chỉ mở các dependency cần thiết;
- policy-as-code kiểm tra identity, data, secret, network, image, quota và TTL;
- log, trace, dump và artifact có redaction, access control và retention;
- ephemeral resource có cleanup và reconciliation;
- break-glass có approval, expiry và audit;
- dashboard theo dõi quyền, dữ liệu, secret, network và cleanup.

Môi trường thử nghiệm an toàn không phải là bản sao ít kiểm soát của production. Nó là một không gian được thiết kế cho mục đích phát triển và kiểm thử, với identity riêng, dữ liệu phù hợp, kết nối giới hạn và vòng đời rõ ràng. Khi IDP đưa các kiểm soát này vào template, policy và workflow tự phục vụ, developer có thể tạo môi trường nhanh mà không cần tự xử lý các rủi ro về quyền truy cập và dữ liệu nhạy cảm.
