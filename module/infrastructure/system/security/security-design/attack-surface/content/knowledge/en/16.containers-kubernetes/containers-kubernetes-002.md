# Image registry

Image registry là dịch vụ lưu trữ, quản lý và phân phối container image cho quy trình build, kiểm thử, triển khai và vận hành. Registry thường lưu OCI image hoặc Docker-compatible image theo repository, tag và digest; đồng thời có thể quản lý quyền truy cập, metadata, chữ ký, provenance, SBOM, vulnerability scan và chính sách retention.

Trong container và Kubernetes attack surface, registry là ranh giới tin cậy giữa mã nguồn, hệ thống build, artifact và môi trường runtime. Nếu attacker có thể đẩy image độc hại, thay tag đang được triển khai, đọc image private hoặc chiếm credential pull/push, họ có thể tác động tới workload ở nhiều môi trường. Một image được build từ source đáng tin cậy vẫn có thể bị thay thế trong quá trình publish, mirror, promotion hoặc pull nếu chuỗi cung ứng không được bảo vệ xuyên suốt.

Quản lý registry an toàn cần xác định ai có quyền publish và pull, image đến từ pipeline nào, nội dung được định danh ra sao, cách kiểm tra nguồn gốc và lỗ hổng, cách triển khai theo digest, cũng như cách thu hồi image khi phát hiện compromise. Registry cần được xem như một thành phần production quan trọng, có owner, baseline cấu hình, audit log và kế hoạch phục hồi.

## 1. Vai trò của image registry trong vòng đời container

Một luồng container thường gồm các bước:

1. Developer thay đổi source code và dependency.
2. CI pipeline kiểm tra source, chạy test và build image.
3. Build system gắn metadata, tag và digest cho image.
4. Image được push tới registry.
5. Registry lưu manifest, config và các layer của image.
6. Scanner, signer hoặc hệ thống provenance đánh giá artifact.
7. Quy trình promotion đưa image đã duyệt sang môi trường tiếp theo.
8. Kubernetes hoặc runtime pull image theo reference được khai báo.
9. Workload chạy image và được theo dõi trong runtime.

Mỗi bước tạo ra một ranh giới tin cậy. Quyền push vào repository production có thể cho phép thay đổi mã sẽ chạy trong cluster. Quyền pull có thể làm lộ source code, package nội bộ hoặc thông tin nhúng nhầm trong layer. Quyền quản trị registry có thể ảnh hưởng nhiều repository và môi trường.

Registry không chỉ là nơi lưu file. Nó tham gia vào kiểm soát nguồn gốc phần mềm, tính toàn vẹn artifact, quyền triển khai và khả năng ứng phó sự cố.

## 2. Thành phần và thuật ngữ cơ bản

| Thành phần | Ý nghĩa | Điểm cần bảo vệ |
|---|---|---|
| Registry | Dịch vụ quản lý và phân phối image | Endpoint, identity, cấu hình và audit |
| Project/namespace | Phạm vi tổ chức repository | Quyền truy cập và ranh giới môi trường |
| Repository | Nhóm image theo ứng dụng hoặc component | Owner, policy và quyền push/pull |
| Tag | Tên tham chiếu dễ đọc như v1.4.2 hoặc stable | Có thể bị di chuyển nếu không khóa |
| Digest | Định danh nội dung dựa trên hash, thường dạng sha256 | Dùng để pin chính xác artifact |
| Manifest | Mô tả config, layer và platform của image | Tính toàn vẹn và quan hệ giữa các thành phần |
| Layer | Các lớp filesystem tạo nên image | Secret, package và dữ liệu thừa trong layer |
| Image index | Tham chiếu nhiều image theo kiến trúc CPU hoặc platform | Đảm bảo mọi platform variant đều được kiểm tra |
| Robot/service account | Danh tính tự động cho pipeline hoặc workload | Scope, thời hạn và rotation credential |
| Signature | Bằng chứng mật mã về người hoặc hệ thống ký artifact | Trust root, key và policy xác minh |
| Attestation/SBOM | Metadata về build hoặc thành phần phần mềm | Nguồn tạo, tính liên kết và khả năng kiểm chứng |

Tag hữu ích cho con người nhưng không phải định danh bất biến. Digest gắn với nội dung cụ thể; khi nội dung thay đổi, digest cũng thay đổi. Đối với triển khai production, image reference theo digest giúp tránh trường hợp tag bị cập nhật sau khi đã được review.

## 3. Threat model và ranh giới tin cậy

Trước khi thiết kế quyền và policy, hãy xác định các actor và đường tấn công liên quan:

- Developer có quyền thay đổi source hoặc Dockerfile.
- CI runner có quyền đọc source, lấy dependency và push image.
- Registry administrator có quyền quản trị repository hoặc cấu hình.
- Scanner và signer có thể đọc image, tạo report hoặc ký artifact.
- Deployment controller có quyền chọn image cho workload.
- Kubernetes node hoặc runtime có credential pull image.
- Người dùng hoặc đối tác có thể truy cập public repository.
- Hệ thống mirror hoặc replication có thể chuyển image giữa registry.

Các kịch bản cần xem xét:

- Credential push bị đánh cắp và dùng để publish image độc hại.
- Tag production bị ghi đè sau khi image đã được phê duyệt.
- CI runner bị xâm nhập và tạo artifact không đúng source.
- Image public giả mạo tên hoặc tag gần giống image chính thức.
- Registry bị cấu hình anonymous pull hoặc push ngoài dự kiến.
- Image chứa secret trong layer cũ dù file đã bị xóa ở layer sau.
- Mirror hoặc cache phân phối image không còn được tin cậy.
- Node dùng credential quá rộng để pull image từ repository không cần thiết.
- Scanner bỏ sót platform variant hoặc image mới.
- Image đã bị thu hồi vẫn chạy trong cluster hoặc được cache trên node.

Threat model cần liên kết asset, actor, trust boundary, credential, action và tác động. Với mỗi repository, cần biết image nào được phép chạy ở môi trường nào và ai chịu trách nhiệm phê duyệt.

## 4. Phân loại repository và public access

Không phải mọi image đều có cùng yêu cầu truy cập. Có thể phân loại repository:

- **Public image:** được chủ động công bố cho cộng đồng hoặc người dùng bên ngoài.
- **Internal base image:** image nền do tổ chức duy trì và dùng trong nhiều dự án.
- **Application image:** artifact của từng dịch vụ hoặc sản phẩm.
- **Build/test image:** công cụ và image dùng trong CI.
- **Release image:** artifact đã qua kiểm thử và được phép triển khai.
- **Restricted image:** chứa thành phần hoặc mã thuộc phạm vi truy cập hạn chế.

Với mỗi repository, cần ghi owner, mục đích, data classification, môi trường sử dụng, người dùng được phép và chính sách public/private. Không dùng một repository dùng chung với quyền rộng cho development, staging và production nếu có thể tách quyền và luồng promotion.

Public pull có thể hợp lệ cho image mã nguồn mở hoặc image phát hành công khai. Public push cần được kiểm soát rất chặt và chỉ nên tồn tại khi có thiết kế publish công khai rõ ràng. Không để anonymous access bật do cấu hình mặc định hoặc thử nghiệm.

Cần rà soát cả quyền kế thừa từ project/organization và quyền riêng của repository. Một repository private có thể vẫn được chia sẻ cho account hoặc group bên ngoài thông qua policy khác.

## 5. Authentication và phân quyền registry

Registry cần xác thực danh tính cho thao tác quản trị, push, pull, xóa, tạo repository và thay đổi policy. Phân quyền nên theo least privilege và tách vai trò.

Các nguyên tắc:

- Developer không mặc nhiên có quyền push vào repository release hoặc production.
- CI job chỉ được push vào repository và namespace cần thiết.
- Deployment system chỉ cần pull image đã được duyệt.
- Scanner chỉ cần đọc image và ghi kết quả scan vào nơi được phép.
- Signer chỉ được ký artifact đáp ứng điều kiện pipeline.
- Registry administrator được quản lý qua nhóm riêng, MFA và audit.
- Tách quyền xóa image, thay policy, quản lý user và quản lý signing key.
- Rà soát quyền cross-project, cross-account và external collaborator.

Ưu tiên workload identity hoặc cơ chế credential ngắn hạn thay cho password tĩnh. Nếu phải dùng robot account hoặc service account, hãy tạo danh tính riêng theo pipeline, môi trường hoặc chức năng; đặt scope tối thiểu; lưu secret trong secret manager; giới hạn thời hạn; và xoay vòng khi owner hoặc hệ thống thay đổi.

Không chia sẻ một tài khoản push cho nhiều developer hoặc nhiều pipeline. Khi credential bị lộ, danh tính riêng giúp xác định nguồn và thu hồi đúng phạm vi.

## 6. Bảo vệ credential và endpoint registry

Credential registry có thể xuất hiện trong CI variable, runner environment, Docker config, Kubernetes Secret, developer workstation hoặc log. Cần kiểm soát toàn bộ nơi lưu và sử dụng credential.

Các biện pháp:

- Không hardcode token hoặc password trong Dockerfile, source code hay script.
- Không truyền secret qua build argument nếu giá trị có thể lưu trong image metadata hoặc build history.
- Dùng secret manager hoặc secret mount dành riêng cho build.
- Mask secret trong CI log và hạn chế quyền đọc log.
- Không lưu credential trong artifact hoặc cache không cần thiết.
- Dùng credential riêng cho pull và push.
- Giới hạn quyền của node hoặc workload theo repository cần thiết.
- Thu hồi credential khi runner, node hoặc account bị xâm nhập.
- Kiểm tra developer workstation và automation config khi có sự cố.

Client có thể lưu thông tin đăng nhập trong file cấu hình hoặc credential helper. Cần hiểu cách công cụ mã hóa, lưu hoặc gọi credential store trên từng nền tảng. Không coi việc file config nằm trong home directory là đủ an toàn.

Client, CI runner, node và registry trao đổi manifest, layer và credential qua network. Cần dùng HTTPS/TLS, xác minh certificate chain và hostname, quản lý gia hạn/thu hồi certificate, hạn chế endpoint quản trị và không tắt certificate verification để xử lý lỗi tạm thời trong production. Registry nội bộ vẫn cần TLS vì traffic có thể đi qua node, overlay network, VPN hoặc proxy.

## 7. Tag immutability và triển khai theo digest

Tag như latest, stable hoặc v1.2.3 là tên tham chiếu. Tùy registry và policy, tag có thể được di chuyển để trỏ tới manifest khác. Điều này có thể khiến cùng một manifest triển khai hôm nay và ngày mai chạy nội dung khác.

Các biện pháp:

- Bật immutable tag cho repository release nếu nền tảng hỗ trợ.
- Dùng tag theo phiên bản hoặc release ID để dễ tra cứu.
- Pin image production bằng digest.
- Ghi digest trong deployment manifest, release record và provenance.
- Không dùng tag floating như latest cho workload production.
- Khi promote image, giữ nguyên digest thay vì build lại cùng source ở từng môi trường.
- Nếu cần rebuild, coi đó là artifact mới và chạy lại quy trình kiểm tra, ký và phê duyệt.
- Kiểm tra tag trùng, tag bị di chuyển và manifest không còn tag.

Ví dụ image reference theo digest:

~~~yaml
spec:
  containers:
    - name: api
      image: registry.example.test/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest trong ví dụ là giá trị minh họa. Khi triển khai thực tế, lấy digest được registry và pipeline xác nhận. Digest giúp cố định nội dung nhưng không tự chứng minh image an toàn hoặc đến từ source đáng tin cậy; cần kết hợp signature, provenance và policy.

## 8. Image signing và xác minh chữ ký

Image signing cung cấp bằng chứng rằng artifact được ký bởi một identity hoặc key được tin cậy và nội dung chưa bị thay đổi sau khi ký. Hệ thống triển khai có thể xác minh chữ ký trước khi cho phép image chạy.

Thiết kế cần xác định:

- Ai hoặc pipeline nào được phép ký.
- Key được quản lý bằng KMS, HSM, keyless identity hay cơ chế phù hợp.
- Trust root và identity nào được chấp nhận.
- Chữ ký gắn với digest nào.
- Cách xác minh certificate, issuer, subject và thời điểm ký.
- Quy trình rotation và thu hồi signing key.
- Cách xử lý chữ ký thiếu, không hợp lệ hoặc hết hạn.
- Nơi lưu signature và cách mirror/replicate chúng cùng image.

Công cụ như Sigstore Cosign có thể hỗ trợ ký và xác minh OCI artifact. Dù dùng công cụ nào, policy cần xác minh đúng digest và identity được phép. Chỉ kiểm tra rằng “có chữ ký” là chưa đủ nếu attacker cũng có thể dùng một identity không được tin cậy để ký.

Signing không bảo đảm source code không có lỗ hổng. Nó cung cấp bằng chứng về nguồn gốc và tính toàn vẹn theo trust policy; scanner, review và build provenance vẫn cần thiết.

## 9. Provenance, attestation và SBOM

Provenance mô tả artifact được tạo ra từ đâu và bằng quy trình nào. Attestation có thể chứa thông tin về source repository, commit, builder identity, build workflow, tham số build và dependency.

Một provenance hữu ích cần trả lời:

- Source repository và commit nào tạo image?
- Builder hoặc CI workflow nào thực hiện build?
- Build có chạy trong môi trường được kiểm soát không?
- Dependency và base image nào được sử dụng?
- Artifact digest nào tương ứng với build?
- Có review và approval cần thiết không?
- Build có tái lập hoặc xác minh được không?

Nên tạo provenance trong pipeline đáng tin cậy, ký hoặc bảo vệ attestation và liên kết nó với image digest. Admission policy có thể yêu cầu provenance đáp ứng điều kiện trước khi workload được tạo.

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm trong image, chẳng hạn package hệ điều hành, thư viện, runtime và dependency ứng dụng. SBOM giúp xác định image nào bị ảnh hưởng khi một thư viện có CVE hoặc khi license policy thay đổi.

Cần xác minh issuer, chữ ký, subject digest và policy của provenance/SBOM. Không tin metadata chỉ vì nó nằm cạnh image trong registry. Nếu attacker kiểm soát builder hoặc signing identity, metadata có thể mô tả một build độc hại nhưng vẫn hợp lệ về mặt mật mã.

## 10. Vulnerability scanning và base image hygiene

Image scanning thường kiểm tra:

- OS package và version.
- Application dependency.
- Known vulnerability và mức độ nghiêm trọng.
- Secret hoặc credential bị nhúng.
- Malware hoặc nội dung bất thường theo khả năng scanner.
- Misconfiguration trong image metadata hoặc Dockerfile nếu công cụ hỗ trợ.
- Base image đã hết hỗ trợ hoặc không còn được cập nhật.

Scanning có giới hạn: có thể thiếu dữ liệu package, không phát hiện lỗi logic, không đánh giá runtime behavior và có thể báo false positive. Cần xem xét khả năng khai thác, exposure, quyền của workload, bản vá có sẵn và mức độ quan trọng của ứng dụng.

Tạo SBOM tại build time, gắn với digest và lưu kết quả để truy vấn sau này. Quét lại image định kỳ vì vulnerability database thay đổi ngay cả khi image không thay đổi. Khi phát hiện CVE mới, cần xác định mọi workload đang chạy digest bị ảnh hưởng.

Base image ảnh hưởng trực tiếp tới mọi image dẫn xuất. Ưu tiên base image chính thức hoặc được tổ chức phê duyệt, chọn phiên bản còn hỗ trợ, pin bằng digest khi phù hợp, cập nhật package, dùng multi-stage build và loại bỏ tool không cần thiết khỏi runtime image. Không chỉ cập nhật tag rồi giả định artifact đã được vá; cần rebuild, scan lại, ký lại và promote image mới.

## 11. Secret và dữ liệu nhạy cảm trong image layer

Xóa file secret trong một layer sau không loại bỏ nội dung khỏi layer trước. Vì image gồm nhiều layer, credential có thể vẫn được khôi phục từ layer history hoặc manifest dù filesystem cuối cùng không hiển thị file đó.

Các nguồn rò rỉ thường gặp:

- Copy file .env, credential hoặc private key vào build context.
- Đặt token trong Dockerfile hoặc build argument.
- Ghi secret trong command history của build.
- Copy source, test fixture hoặc backup không cần thiết vào runtime image.
- Để secret trong cache hoặc intermediate layer.
- Ghi credential vào log build hoặc package config.
- Đóng gói file cấu hình production vào image.

Biện pháp:

- Dùng .dockerignore hoặc cơ chế build context tương đương.
- Dùng BuildKit secret mount hoặc secret mechanism của builder.
- Không đưa secret vào layer, environment mặc định hoặc image label.
- Dùng runtime secret manager hoặc Kubernetes Secret với bảo vệ phù hợp.
- Quét image và build context trước khi publish.
- Nếu secret từng được đưa vào image, coi là đã lộ: thu hồi và xoay vòng, sau đó build image sạch.
- Dùng multi-stage build và chỉ copy artifact runtime cần thiết.

Không dựa vào việc xóa secret khỏi Dockerfile hoặc tạo image mới để kết luận credential cũ an toàn. Nếu layer cũ từng được push, nó có thể vẫn tồn tại trong registry, mirror, cache hoặc bản sao của người khác.

## 12. CI/CD và quyền publish image

CI pipeline là một trong những điểm có quyền cao nhất trong chuỗi cung ứng container. Runner có thể đọc source, lấy dependency, truy cập secret, push image và đôi khi cập nhật deployment.

Cần bảo vệ:

- Runner dùng image/toolchain được quản lý và cập nhật.
- Job chạy với quyền tối thiểu theo repository và branch.
- Pull request từ fork hoặc source không tin cậy không được tiếp cận secret publish.
- Tách build/test khỏi release/publish khi cần.
- Protected branch, required review và approval cho release workflow.
- Pin action/plugin/dependency quan trọng theo version hoặc digest khi phù hợp.
- Giới hạn network egress của runner.
- Bảo vệ cache và artifact giữa các project.
- Không cho job không tin cậy ghi vào repository release.
- Ghi audit cho lần push, tag, ký và promotion.

Credential push nên được cấp ngay trước bước publish và thu hồi hoặc hết hạn sau khi job hoàn tất. Tránh lưu token dài hạn trong runner chung hoặc cho phép mọi pipeline dùng chung một identity có quyền ghi toàn registry.

## 13. Promotion giữa các môi trường

Promotion là quá trình đưa cùng một artifact qua các môi trường với mức kiểm soát tăng dần. Cách an toàn thường là build một lần, kiểm tra và promote cùng digest thay vì build lại độc lập cho mỗi môi trường.

Một luồng tham khảo:

1. Build image từ commit đã xác định.
2. Tạo digest, SBOM và provenance.
3. Scan image và kiểm tra policy.
4. Ký digest bằng identity release được phê duyệt.
5. Deploy vào staging theo digest.
6. Chạy integration, security và acceptance test.
7. Ghi approval và promote chính digest đó.
8. Production admission kiểm tra signature, provenance và policy.
9. Theo dõi runtime và liên kết workload với digest.

Nếu registry dùng nhiều repository hoặc mirror, cần bảo đảm digest giữ nguyên và signature/attestation được chuyển tiếp, hoặc được xác minh lại theo cơ chế tương ứng. Không nên copy image rồi thay đổi nội dung nhưng vẫn coi là cùng release.

## 14. Kubernetes pull image và imagePullSecrets

Kubernetes node cần lấy image từ registry trước khi khởi chạy container, trừ khi image đã có sẵn và policy cho phép dùng cache. Credential pull có thể được cấu hình qua imagePullSecrets, service account hoặc cơ chế credential provider của node tùy nền tảng.

Các điểm cần rà soát:

- Namespace và workload chỉ tham chiếu registry/repository được phép.
- imagePullSecrets nằm trong đúng namespace và chỉ workload cần thiết được dùng.
- Service account không có quyền đọc Secret rộng hơn nhu cầu.
- Kubernetes Secret được mã hóa at rest theo cấu hình cluster và hạn chế RBAC.
- Credential pull có scope chỉ đọc repository cần thiết.
- Node role hoặc managed identity không có quyền pull toàn bộ registry nếu không cần.
- Không nhúng registry password vào manifest, Helm values công khai hoặc Git.
- Image reference production dùng digest.
- Admission policy kiểm tra registry allowlist, signature và provenance.

Ví dụ khai báo image theo digest cùng pull secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      imagePullSecrets:
        - name: registry-readonly
      containers:
        - name: orders-api
          image: registry.example.test/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          imagePullPolicy: IfNotPresent
~~~

Ví dụ chỉ minh họa cấu trúc; digest và secret name phải lấy từ hệ thống thật. IfNotPresent có thể dùng cache image đã có trên node; digest vẫn xác định nội dung mong muốn. Chính sách pull cần cân nhắc cách cập nhật image và yêu cầu kiểm tra lại nguồn artifact.

## 15. Admission control và policy runtime

Admission control có thể ngăn workload dùng image không đáp ứng policy trước khi object được lưu hoặc chạy. Đây là lớp quan trọng để bảo đảm quy tắc registry được áp dụng nhất quán trên cluster.

Các policy có thể yêu cầu:

- Chỉ dùng registry hoặc repository trong allowlist.
- Không dùng tag floating như latest cho workload production.
- Image phải được pin theo digest.
- Image phải có signature hợp lệ từ identity được tin cậy.
- Provenance phải đến từ builder/workflow được phê duyệt.
- SBOM và scan result phải đáp ứng ngưỡng policy.
- Image không có CVE vượt ngưỡng hoặc có exception được duyệt.
- Workload không được dùng image từ repository public ngoài danh sách.
- Image được dùng phải có owner và release record.

Có thể triển khai bằng admission controller, policy engine hoặc tính năng tương đương của nền tảng. Cần thử nghiệm ở audit mode trước khi enforce để hiểu tác động tới workload hiện có. Exception phải có owner, lý do, thời hạn và biện pháp bù trừ.

Admission control không thay thế runtime security. Image hợp lệ vẫn có thể bị khai thác do cấu hình container, quyền Linux, secret, network policy hoặc lỗi ứng dụng. Cần kết hợp image trust với runtime hardening.

## 16. Replication, mirror, cache và retention

Tổ chức có thể dùng registry mirror hoặc cache để giảm latency, hỗ trợ vùng mạng hạn chế hoặc duy trì hoạt động khi registry chính không khả dụng. Những thành phần này tạo thêm trust boundary.

Cần xác định:

- Mirror lấy image từ registry nào và theo policy nào.
- Có xác minh digest và signature sau replication không.
- Cache có giữ image đã bị thu hồi hoặc tag cũ không.
- Replication có chuyển SBOM, signature và attestation không.
- Ai có quyền thay đổi upstream, mirror rule và cache policy.
- Có audit cho pull, push, replication và deletion không.
- Registry có backup, restore và disaster recovery không.
- Retention có giữ artifact cần thiết cho rollback và điều tra không.

Mirror không nên tự động tin mọi repository upstream. Dùng allowlist upstream, xác minh digest và provenance, và ghi lại nguồn gốc image. Nếu upstream bị compromise, cần xác định mirror nào đã nhận artifact bị ảnh hưởng.

Registry cần chính sách vòng đời để quản lý dung lượng, nhưng xóa artifact sai có thể phá hỏng rollback, điều tra hoặc phục hồi. Xác định repository nào cần giữ lâu, tag/digest được bảo vệ, ai có quyền xóa, cách garbage collection xử lý manifest/layer, và thời gian lưu signature, SBOM, provenance cùng scan report.

Không xóa image bị nghi ngờ compromise trước khi bảo toàn bằng chứng cần thiết. Có thể quarantine hoặc chặn pull trước, lưu digest, manifest, signature, scan report và audit event, rồi cleanup theo incident process.

## 17. Xử lý khi image hoặc registry bị compromise

Khi phát hiện image độc hại, credential bị lộ hoặc registry bị truy cập trái phép, cần xử lý cả artifact lẫn workload đang chạy.

Quy trình tham khảo:

1. Xác định registry, repository, digest, tag, thời điểm và identity liên quan.
2. Bảo toàn manifest, layer metadata, signature, provenance, SBOM, scan report và audit log.
3. Tạm dừng push hoặc pull theo phạm vi cần thiết; quarantine artifact bị nghi ngờ.
4. Thu hồi credential, token, robot account hoặc signing key có nguy cơ bị lộ.
5. Xác định pipeline, runner, source commit và upstream dependency tạo artifact.
6. Tìm digest liên quan trong deployment, pod, node cache và registry mirror.
7. Chặn rollout mới và thay workload bằng image đã xác minh.
8. Đánh giá hành vi runtime và dữ liệu có thể đã bị truy cập.
9. Rebuild từ source và builder đáng tin cậy, scan, ký và promote lại.
10. Rà soát quyền, policy, runner và trust root để ngăn tái diễn.

Xóa tag không đủ để thu hồi image nếu workload đã pull hoặc digest vẫn tồn tại. Cần phối hợp registry policy, admission control, deployment update và runtime response. Nếu signing key bị lộ, cần xác định phạm vi chữ ký chịu ảnh hưởng và cập nhật trust policy trước khi chấp nhận artifact mới.

## 18. Logging, metrics và checklist

Audit log cần ghi các thao tác có tác động tới tính toàn vẹn và khả năng truy cập image:

- Login, token issuance và authentication failure.
- Push, pull, tag, retag, delete và manifest update.
- Tạo hoặc xóa repository.
- Thay đổi permission, public access và retention.
- Thay đổi robot account hoặc service credential.
- Ký image, verify signature và tạo attestation.
- Scan result và policy decision.
- Replication, mirror và cache activity.
- Thay đổi cấu hình registry hoặc signing trust root.

Các tín hiệu cần cảnh báo:

- Push vào repository release từ identity hoặc pipeline không thường lệ.
- Tag production bị di chuyển hoặc image digest thay đổi ngoài release.
- Anonymous pull hoặc public access bật bất ngờ.
- Nhiều lần authentication failure hoặc pull từ nguồn lạ.
- Image không có provenance hoặc signature bị từ chối nhưng vẫn được deploy.
- CVE nghiêm trọng xuất hiện trong image đang chạy.
- Registry admin thay đổi policy, retention hoặc signing configuration.
- Pull volume tăng đột biến hoặc image được tải từ repository không được duyệt.
- Credential push được dùng ngoài thời gian pipeline.
- Mirror nhận digest không khớp hoặc nguồn upstream thay đổi.

Log không nên chứa token, password, private key hoặc signed URL đầy đủ. Dùng principal ID, repository, digest, action, source, timestamp và request ID để điều tra.

Các chỉ số có thể theo dõi:

- Tỷ lệ repository có owner và mục đích rõ ràng.
- Tỷ lệ image production được pin theo digest và tag release immutable.
- Tỷ lệ image có signature hợp lệ, provenance và SBOM.
- Tỷ lệ image được scan và số image đang chạy có CVE vượt ngưỡng.
- Số credential registry quá hạn hoặc dùng chung.
- Tỷ lệ pipeline publish dùng identity ngắn hạn.
- Số repository public hoặc có quyền write rộng.
- Thời gian thu hồi image/credential bị compromise.
- Tỷ lệ workload đáp ứng admission policy.
- Tỷ lệ mirror và replication có xác minh integrity.

Khi thiết kế hoặc rà soát image registry, hãy kiểm tra:

- [ ] Mỗi registry và repository có owner, mục đích, môi trường và classification chưa?
- [ ] Public/private access được cấu hình rõ ràng và không có anonymous push ngoài thiết kế không?
- [ ] Quyền admin, push, pull, delete, scan và sign được tách theo least privilege không?
- [ ] CI, developer, scanner, signer và runtime dùng identity riêng không?
- [ ] Credential có thời hạn phù hợp, được lưu trong secret manager và có rotation không?
- [ ] Endpoint registry dùng TLS và client xác minh certificate không?
- [ ] Tag release có immutable policy và production image được pin theo digest không?
- [ ] Image được ký bởi identity được tin cậy và chữ ký được xác minh trước deployment không?
- [ ] Provenance và SBOM gắn đúng digest và có thể kiểm chứng không?
- [ ] Vulnerability scan có chạy khi build và định kỳ sau khi publish không?
- [ ] Base image và dependency có owner, version policy và lịch cập nhật không?
- [ ] Build context, Dockerfile và image layer được kiểm tra secret không?
- [ ] CI runner, cache và publish workflow có quyền tối thiểu và được bảo vệ không?
- [ ] Promotion giữ nguyên digest qua staging và production không?
- [ ] Kubernetes pull secret, service account và node identity chỉ có quyền pull cần thiết không?
- [ ] Admission policy kiểm tra registry, digest, signature và provenance không?
- [ ] Mirror, replication, cache và retention có xác minh integrity và vòng đời không?
- [ ] Audit log ghi push, pull, tag, delete, permission và policy change không?
- [ ] Có quy trình quarantine, revoke, rebuild và thay workload khi image bị compromise không?
- [ ] Inventory liên kết digest với source commit, pipeline, release và workload đang chạy không?

Image registry là một mắt xích có quyền lực trong chuỗi cung ứng container vì nó quyết định artifact nào được lưu, phân phối và đưa vào runtime. Khi quyền registry được tách rõ, credential được bảo vệ, image được định danh bằng digest, nguồn gốc và chữ ký được xác minh, lỗ hổng được theo dõi liên tục và admission policy kiểm soát deployment, tổ chức có thể giảm nguy cơ image bị thay thế, phát hành sai nguồn hoặc tiếp tục được sử dụng sau khi đã bị thu hồi.
