# Xác định artifact bất biến và phiên bản được phép triển khai

Một bản phát hành production cần xác định chính xác phần mềm nào sẽ chạy, được tạo từ mã nguồn nào, đã qua những kiểm tra nào và có được phép triển khai vào môi trường đích hay không. Nếu cùng một tên phiên bản có thể trỏ đến nội dung khác nhau, hoặc pipeline build lại artifact ở mỗi môi trường, đội vận hành khó chứng minh rằng phiên bản đã kiểm thử chính là phiên bản đang chạy.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần thiết lập danh tính artifact bất biến và chính sách xác định phiên bản được phép triển khai. Artifact phải có định danh ổn định, nội dung được bảo vệ khỏi việc thay thế âm thầm, nguồn gốc có thể xác minh và lịch sử promotion rõ ràng. Việc triển khai cần tham chiếu đúng artifact đã được phê duyệt, đồng thời kiểm soát cấu hình môi trường, dependency, quyền phát hành và điều kiện quay lui.

## Artifact là gì và vì sao cần định danh chính xác?

Artifact là đầu ra có thể phân phối của quá trình build hoặc đóng gói. Tùy kiến trúc, nó có thể là:

- Container image hoặc image index/manifest đa kiến trúc.
- JAR, WAR, ZIP, binary, package hoặc installer.
- Static assets, frontend bundle hoặc bộ tài nguyên web.
- Helm chart, package triển khai hoặc bundle cấu hình đã đóng gói.
- Function package, serverless deployment bundle hoặc machine learning model package.
- Database migration package hoặc schema bundle được quản lý phiên bản.

Artifact là thứ được triển khai hoặc được tham chiếu trong quá trình triển khai. Source code, Git tag, branch và build number là thông tin liên quan, nhưng không nhất thiết định danh nội dung artifact cuối cùng.

Ví dụ, hai container image cùng có tag `orders-api:2.4.1` có thể chứa nội dung khác nhau nếu tag bị ghi đè. Ngược lại, cùng một image có thể được gắn nhiều tag như `2.4.1`, `release-candidate` hoặc `production`, dù nội dung của chúng giống nhau tại thời điểm gắn tag. Vì vậy, tag hữu ích cho con người và quy trình phát hành, còn digest là định danh nội dung phù hợp để triển khai chính xác.

## Phân biệt tên phiên bản, tag và digest

### Version

Version là nhãn phiên bản do nhóm sản phẩm hoặc kỹ thuật quản lý. Nó thường biểu diễn mức thay đổi và khả năng tương thích. Ví dụ `2.4.1` theo Semantic Versioning có thể biểu thị major, minor và patch. Version giúp người dùng và đội vận hành trao đổi về một bản phát hành.

Version không tự chứng minh nội dung artifact. Nếu registry cho phép publish lại cùng version, `2.4.1` có thể trỏ đến nội dung khác theo thời gian. Chính sách phát hành cần ngăn tình huống đó hoặc phát hiện và từ chối.

### Tag

Tag là tên tham chiếu có thể được gắn vào artifact trong registry. Tag có thể mang tính bất biến nếu registry áp dụng immutable tag policy, nhưng ở nhiều hệ thống tag vẫn có thể được di chuyển hoặc ghi đè.

Ví dụ:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api:stable
registry.example.com/platform/orders-api:production
~~~

Tag `stable` hoặc `production` có thể thay đổi để trỏ đến phiên bản khác. Điều này thuận tiện cho việc tra cứu hoặc promotion, nhưng không đủ để làm bằng chứng triển khai chính xác. Với production, manifest triển khai nên lưu digest cụ thể và có thể lưu tag như metadata bổ sung.

### Digest

Digest là giá trị hash được tính từ nội dung artifact hoặc manifest theo quy tắc của định dạng và registry. Với OCI container image, tham chiếu thường có dạng:

~~~text
registry.example.com/platform/orders-api@sha256:<digest>
~~~

Digest giúp xác định chính xác nội dung được tham chiếu. Nếu nội dung thay đổi, digest tương ứng cũng thay đổi. Với image đa kiến trúc, cần phân biệt digest của image index/manifest list với digest của manifest cho từng nền tảng; việc triển khai theo index cho phép runtime chọn manifest tương ứng với kiến trúc máy.

Digest không chứng minh artifact an toàn, đúng nguồn hoặc đã được phê duyệt. Nó chỉ định danh nội dung. Để quyết định có được triển khai hay không, cần kết hợp digest với provenance, chữ ký, kết quả kiểm thử, SBOM và chính sách phát hành.

| Thuộc tính | Version | Tag | Digest |
|---|---|---|---|
| Mục đích | Diễn đạt phiên bản sản phẩm | Tên tham chiếu dễ dùng | Định danh nội dung |
| Có thể thay đổi theo chính sách registry | Không nên tái sử dụng nhưng phụ thuộc quy ước | Có thể thay đổi nếu registry cho phép | Thay đổi khi nội dung được tham chiếu thay đổi |
| Dễ đọc với con người | Cao | Cao | Thấp hơn |
| Phù hợp làm định danh triển khai chính xác | Chưa đủ nếu đứng riêng | Chưa đủ nếu có thể di chuyển | Phù hợp |
| Cần bổ sung bằng chứng nguồn gốc/phê duyệt | Có | Có | Có |

## Xây dựng một danh tính artifact đầy đủ

Một artifact production nên có đủ thông tin để truy ngược từ runtime về quá trình tạo ra nó. Hồ sơ định danh thường gồm:

- Tên artifact và loại package.
- Version phát hành và build identifier.
- Digest hoặc checksum của artifact.
- Repository và commit SHA của source code.
- Nhánh hoặc Git tag nguồn tại thời điểm build.
- Build pipeline, workflow hoặc build run ID.
- Builder identity và phiên bản công cụ build.
- Dependency lockfile, base image và toolchain quan trọng.
- Thời điểm build và môi trường build.
- SBOM, provenance và chữ ký/attestation liên quan.
- Kết quả test, security scan và policy gate.
- Release ID, ticket/change record và người phê duyệt.

Thông tin này tạo thành chuỗi truy xuất:

~~~text
Source repository + commit
          |
          v
Trusted build pipeline
          |
          v
Artifact + digest
          |
          +----> SBOM
          +----> Build provenance
          +----> Signature / attestation
          +----> Test and scan results
          |
          v
Release record and approval
          |
          v
Deployment references the exact digest
          |
          v
Runtime reports the deployed identity
~~~

Khi có sự cố, đội vận hành có thể lấy digest từ workload đang chạy, tìm release record tương ứng, xem source commit, dependency, kết quả kiểm thử và người phê duyệt. Nếu không có chuỗi này, việc xác định chính xác phần mềm đang chạy có thể mất nhiều thời gian và dễ dẫn đến quyết định rollback sai.

## Áp dụng nguyên tắc build once, promote many

Một quy trình phát hành đáng tin cậy thường build artifact một lần từ một commit đã xác định, sau đó đưa chính artifact đó qua các môi trường kiểm thử và production. Các môi trường khác nhau được cấu hình bằng tham số hoặc secret bên ngoài artifact theo thiết kế.

~~~text
Commit A
   |
   v
Build once
   |
   v
Artifact digest D
   |
   +----> Test environment
   |          |
   |          v
   |       Verify D
   |
   +----> Staging
   |          |
   |          v
   |       Approve D
   |
   +----> Production
              |
              v
           Verify D
~~~

Nếu pipeline build lại cho staging và production, dù cùng commit, artifact vẫn có thể khác do:

- Dependency được tải từ nguồn thay đổi theo thời gian.
- Base image hoặc package không được pin phiên bản.
- Build timestamp, generated file hoặc thứ tự archive thay đổi.
- Compiler, plugin hoặc toolchain khác nhau.
- Build script đọc biến môi trường hoặc dữ liệu bên ngoài.
- Secret hoặc cấu hình môi trường bị nhúng vào package.

Build lại không bảo đảm tạo ra cùng một nội dung. Build once, promote many giúp bảo đảm artifact đã kiểm thử là artifact được triển khai, giảm khác biệt và hỗ trợ audit.

### Tách cấu hình môi trường khỏi artifact

Các giá trị như database endpoint, feature flag, replica count, URL dependency, resource limits và secret thường khác nhau giữa dev, staging và production. Nếu các giá trị này không cần đóng gói cùng phần mềm, hãy cung cấp chúng qua configuration management, secret manager, deployment manifest hoặc nền tảng runtime.

Không nhúng secret production vào container image hoặc package. Nếu secret bị đóng gói, cùng một artifact có thể làm lộ credential ở môi trường kiểm thử hoặc yêu cầu build riêng cho production, phá vỡ khả năng promotion nhất quán.

Một số thành phần như frontend static bundle có thể cần cấu hình runtime hoặc bootstrap config. Cần chọn cơ chế phù hợp để vẫn có thể chứng minh artifact bất biến và biết cấu hình nào đã được áp dụng tại thời điểm triển khai.

## Bảo vệ tính bất biến trong artifact registry

Artifact registry là nơi lưu trữ và phân phối package. Registry cần được cấu hình để ngăn ghi đè phiên bản đã phát hành, kiểm soát xóa và duy trì artifact trong suốt thời gian cần vận hành hoặc quay lui.

Các kiểm soát thường dùng:

- Bật immutable tags hoặc quy tắc cấm ghi đè version đã phát hành.
- Tách quyền publish, promote, deploy và delete.
- Chỉ pipeline build tin cậy được phép publish vào repository release.
- Không cho người dùng hoặc pipeline thông thường xóa artifact đã được production tham chiếu.
- Áp dụng retention phù hợp với thời gian hỗ trợ, rollback và audit.
- Bảo vệ release repository bằng versioning, object lock hoặc chính sách retention khi nền tảng hỗ trợ.
- Ghi audit log cho push, pull, tag, delete, retention change và policy change.
- Tách repository thử nghiệm khỏi repository release nếu cần giới hạn nguồn artifact được phép.

Immutable tag policy giúp ngăn tag version bị ghi đè, nhưng cần hiểu phạm vi của nó. Policy có thể không bảo vệ tag mutable như `latest`, không ngăn xóa toàn bộ manifest hoặc không áp dụng cho mọi repository. Cần xác minh hành vi của registry và kiểm thử bằng một lần push lại cùng tag trong repository thử nghiệm.

Không nên coi retention là bất biến. Lifecycle policy có thể xóa artifact cũ khi hết thời gian giữ. Trước khi bật cleanup, phải xác định artifact nào đang được production hoặc môi trường DR sử dụng, artifact nào là bản quay lui hợp lệ và ai chịu trách nhiệm bảo đảm khả năng truy xuất.

## Xác minh nguồn gốc artifact bằng provenance và chữ ký

### Provenance

Provenance mô tả artifact được tạo ra như thế nào và từ đâu. Một provenance record đáng tin cậy thường nêu:

- Source repository và commit.
- Builder hoặc pipeline identity.
- Build parameters và build process.
- Dependency hoặc material đầu vào.
- Artifact digest đầu ra.
- Thời điểm build và thông tin môi trường.

Provenance giúp kiểm tra artifact có được tạo từ repository, commit và builder được phép hay không. Có thể sử dụng định dạng attestation chuẩn như in-toto Statement và SLSA provenance tùy hệ sinh thái.

Provenance chỉ có giá trị khi nguồn tạo ra nó được tin cậy và record được gắn với đúng digest. Một file JSON do bất kỳ ai tự tạo và upload cạnh image không tự động là bằng chứng đáng tin.

### Chữ ký artifact

Chữ ký số liên kết danh tính signer với digest. Khi verify, hệ thống có thể xác minh artifact không bị thay đổi sau khi ký và chữ ký đến từ identity được tin cậy theo policy.

Với OCI image, một số hệ thống sử dụng Sigstore Cosign. Ví dụ minh họa:

~~~bash
# Ký image đã được push bằng key được quản lý phù hợp
cosign sign --key cosign.key \
  registry.example.com/platform/orders-api@sha256:<digest>

# Xác minh chữ ký bằng public key tin cậy
cosign verify --key cosign.pub \
  registry.example.com/platform/orders-api@sha256:<digest>
~~~

Trong môi trường dùng keyless signing, identity có thể được xác minh qua certificate và trust root theo cấu hình của hệ thống. Không lưu private signing key trong repository hoặc image. Cần quản lý key rotation, quyền ký, thu hồi và audit.

Chữ ký không có nghĩa artifact đã an toàn hoặc đã được phê duyệt production. Nó chứng minh mối liên hệ với signer theo trust policy. Policy triển khai cần kiểm tra signer, provenance, digest, scan và approval cùng nhau.

### SBOM

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm trong artifact, chẳng hạn package, thư viện, phiên bản và quan hệ dependency. SBOM hỗ trợ:

- Xác định artifact có chứa một thư viện bị ảnh hưởng bởi lỗ hổng mới hay không.
- Theo dõi dependency trực tiếp và gián tiếp.
- Hỗ trợ license review và kiểm kê thành phần.
- So sánh thành phần giữa các release.
- Đánh giá tác động khi cần thu hồi hoặc thay thế artifact.

SBOM phải được liên kết với đúng artifact digest và được tạo từ quá trình build hoặc phân tích đáng tin cậy. SBOM cũ của một version không thể tự động đại diện cho image đã được rebuild hoặc thay dependency.

## Xác định phiên bản được phép triển khai

Không phải artifact nào tồn tại trong registry cũng được phép triển khai production. Tổ chức cần định nghĩa policy xác định artifact đủ điều kiện và phạm vi môi trường được phép nhận artifact đó.

Một release có thể cần thỏa các điều kiện:

- Artifact nằm trong repository release được phép.
- Version và digest có trong release manifest hoặc deployment catalog đã phê duyệt.
- Digest khớp với artifact đã qua test và security gate.
- Chữ ký hợp lệ và signer thuộc danh sách tin cậy.
- Provenance chỉ ra source commit và builder được phép.
- SBOM đã được tạo và đánh giá theo policy.
- Không có lỗ hổng hoặc vi phạm policy ở mức chặn phát hành.
- Integration, performance, compatibility và migration checks đạt yêu cầu.
- Release đã được owner hoặc approver phù hợp phê duyệt.
- Artifact chưa bị thu hồi hoặc đánh dấu cấm triển khai.

### Allowlist theo digest

Allowlist là danh sách artifact hoặc digest được phép triển khai vào một môi trường hoặc phạm vi cụ thể. So với allowlist theo tag, allowlist theo digest xác định nội dung chính xác.

Ví dụ policy khái niệm:

~~~yaml
service: orders-api
environment: production
approved_artifacts:
  - version: "2.4.1"
    image: "registry.example.com/platform/orders-api"
    digest: "sha256:abc123...redacted-example"
    source_commit: "8f31c2d..."
    release_id: "REL-2026-041"
    approved_by: "service-owner"
    approved_at: "2026-12-01T09:30:00Z"
    status: approved
~~~

Các giá trị trong ví dụ chỉ minh họa. Trong hệ thống thực tế, digest phải là giá trị đầy đủ do registry trả về; không dùng chuỗi rút gọn hoặc digest giả định. Allowlist có thể được lưu trong release catalog, GitOps repository hoặc policy service. Quyền cập nhật danh sách phải được kiểm soát và audit.

### Promotion giữa các môi trường

Promotion là quá trình cho phép một artifact đã kiểm thử đi đến môi trường có mức rủi ro cao hơn. Một quy trình có thể yêu cầu:

1. Build pipeline publish artifact và digest vào release registry.
2. CI xác minh test, scan, SBOM và provenance.
3. Artifact được triển khai vào integration hoặc staging bằng digest.
4. Kết quả kiểm thử và deployment identity được lưu.
5. Service owner và approver xem xét bằng chứng.
6. Release catalog ghi digest được phép promotion.
7. Production deployment tham chiếu đúng digest đã duyệt.
8. Runtime xác nhận digest thực tế đang chạy khớp với release record.

Promotion không nên tạo artifact mới. Nếu cần sửa phần mềm, phải tạo artifact mới với digest mới, chạy lại các kiểm tra cần thiết và ghi nhận release mới hoặc revision theo chính sách.

## Quản lý version và tương thích

Versioning giúp người dùng hiểu mức thay đổi, nhưng cần quy ước phù hợp với loại artifact.

### Semantic Versioning

Với thư viện hoặc API có quy tắc tương thích, Semantic Versioning thường dùng dạng:

~~~text
MAJOR.MINOR.PATCH
~~~

- MAJOR tăng khi có thay đổi không tương thích theo hợp đồng version.
- MINOR tăng khi bổ sung chức năng tương thích ngược.
- PATCH tăng khi sửa lỗi tương thích ngược.

Pre-release identifier như `2.5.0-rc.1` có thể dùng cho release candidate; build metadata như `2.5.0+build.1042` có thể bổ sung thông tin build. Cần tuân thủ quy tắc so sánh version của công cụ và hệ sinh thái đang dùng.

Không phải mọi artifact đều phù hợp với SemVer. Container của một ứng dụng triển khai độc lập có thể dùng release version theo lịch hoặc build ID, miễn là định danh không mơ hồ và policy xác định được thứ tự, nguồn gốc và khả năng tương thích.

### Tương thích giữa các thành phần

Một artifact hợp lệ về chữ ký vẫn có thể không tương thích với môi trường:

- Binary yêu cầu phiên bản OS hoặc kiến trúc CPU khác.
- Container image yêu cầu runtime hoặc kernel feature chưa có.
- API thay đổi contract khiến consumer cũ không hoạt động.
- Database migration không tương thích với phiên bản ứng dụng đang chạy.
- Helm chart yêu cầu Kubernetes API hoặc CRD chưa được cài.
- Frontend bundle gọi endpoint chưa được backend cung cấp.
- Plugin hoặc extension không tương thích với host version.

Release policy cần có compatibility matrix hoặc điều kiện kiểm tra tương ứng. Đặc biệt, database migration cần xem xét chiến lược expand-and-contract, khả năng chạy song song nhiều phiên bản ứng dụng và khả năng rollback khi schema đã thay đổi.

### Phân biệt version ứng dụng với version cấu hình

Artifact có thể giữ nguyên digest trong khi cấu hình môi trường thay đổi. Để tái hiện deployment, cần ghi lại cả hai:

- Artifact digest và release version.
- Config revision hoặc commit của repository cấu hình.
- Secret reference/version, không ghi secret value.
- Feature flag snapshot hoặc version nếu có.
- Deployment manifest, chart version và parameter set.
- Runtime/platform version có ảnh hưởng đến hành vi.

Nhờ vậy, khi rollback, đội vận hành biết cần quay lại artifact nào và cấu hình nào. Rollback artifact nhưng giữ một cấu hình không tương thích vẫn có thể khiến dịch vụ tiếp tục lỗi.

## Từ chối artifact không đủ điều kiện

Policy triển khai cần có hành vi từ chối rõ ràng, không chỉ ghi cảnh báo. Các trường hợp thường cần chặn:

- Digest không có trong release catalog được phê duyệt.
- Tag trỏ đến digest khác với digest đã kiểm thử.
- Chữ ký thiếu, sai signer hoặc không xác minh được.
- Provenance thiếu source commit hoặc builder không đáng tin cậy.
- SBOM không có hoặc vi phạm policy bắt buộc.
- Artifact bị thu hồi do lỗ hổng nghiêm trọng hoặc phát hiện supply-chain.
- Release chưa có approval cần thiết.
- Version không tương thích với runtime hoặc schema hiện tại.
- Artifact đã hết thời hạn được phép triển khai hoặc bị đánh dấu deprecated.

Thông báo từ chối cần chỉ rõ policy nào không đạt, digest liên quan, nguồn quyết định và cách xử lý. Không tự động thay artifact bị từ chối bằng tag `latest` hoặc một version gần nhất; việc thay thế phải được phê duyệt như một release khác.

## Ví dụ: phát hành một container image qua staging đến production

Giả sử nhóm phát hành `orders-api` version `2.4.1`. Pipeline lấy commit `8f31c2d...`, build image, chạy unit/integration tests và tạo image digest `sha256:...`.

Quy trình:

1. Pipeline build image một lần và push vào release registry.
2. Registry áp dụng immutable policy cho tag version `2.4.1`.
3. Pipeline tạo SBOM và provenance gắn với digest.
4. Image được ký bằng identity của builder được tin cậy.
5. CI verify chữ ký, source commit, test report và vulnerability policy.
6. Staging deploy tham chiếu `image@sha256:digest`, không chỉ dùng tag.
7. Smoke test, performance check và migration compatibility đạt.
8. Release record ghi digest, config revision, test evidence và approval.
9. Production promotion sử dụng cùng digest.
10. Runtime inventory xác minh digest thực tế của pod khớp release record.

Nếu production cần sửa một lỗi cấu hình, nhóm cập nhật config revision theo quy trình riêng và ghi nhận thay đổi. Nếu cần sửa code, pipeline tạo artifact mới, ví dụ version `2.4.2`, với digest mới; artifact mới phải đi qua các gate trước khi được triển khai.

## Mẫu release manifest

Một release manifest có thể gom các thông tin cần thiết để tái hiện và kiểm tra deployment:

~~~yaml
release:
  id: REL-2026-041
  service: orders-api
  version: 2.4.1
  source:
    repository: platform/orders-api
    commit: 8f31c2d...
  artifact:
    type: oci-image
    reference: registry.example.com/platform/orders-api
    digest: sha256:<full-digest>
    immutable: true
  supply_chain:
    provenance: evidence/provenance.json
    sbom: evidence/sbom.spdx.json
    signature: verified
    signer_identity: trusted-build-workflow
  verification:
    unit_tests: passed
    integration_tests: passed
    vulnerability_policy: passed
    compatibility: passed
  deployment:
    config_revision: 21ab4e...
    chart_version: 1.8.0
    environments:
      - staging
      - production
  approval:
    status: approved
    approver_role: service-owner
    approved_at: 2026-12-01T09:30:00Z
~~~

Manifest thực tế nên dùng schema có kiểm tra, lưu artifact evidence ở nơi được kiểm soát và tránh ghi secret. Trạng thái `immutable: true` chỉ là metadata; tính bất biến phải được bảo đảm bằng registry policy, quyền truy cập và kiểm tra digest, không phải bằng một trường YAML.

## Xác minh artifact đang chạy

Sau triển khai, cần so sánh định danh trong release record với runtime. Với Kubernetes, có thể xem image reference của pod:

~~~bash
# Xem image được khai báo trong pod
kubectl get pods -n production \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.image}{" "}{end}{"\n"}{end}'

# Xem image ID do runtime báo cáo
kubectl describe pod <pod-name> -n production
~~~

`spec.containers[].image` cho biết image reference trong workload spec; `imageID` trong status thường cung cấp định danh image mà runtime đã kéo. Cách hiển thị phụ thuộc container runtime và image index. Cần chuẩn hóa cách đối chiếu digest ở cấp index hay platform-specific manifest để không so sánh hai loại digest khác nhau.

Với VM hoặc package deployment, runtime inventory có thể lấy package version, file checksum, build ID hoặc release metadata từ agent quản lý cấu hình. Nên thu thập từ nguồn runtime có thể kiểm chứng và đối chiếu với deployment record, thay vì chỉ dựa trên thông báo thành công của pipeline.

## Quản lý artifact được phép quay lui

Khả năng quay lui phụ thuộc vào việc artifact cũ còn truy xuất được, tương thích với dữ liệu và cấu hình hiện tại, và có thể được triển khai an toàn.

Một release catalog nên xác định:

- Phiên bản hiện tại và digest production.
- Phiên bản trước đó đã được xác minh là có thể quay lui.
- Artifact và config revision tương ứng.
- Thời gian giữ artifact và điều kiện hết hạn.
- Các migration hoặc thay đổi dữ liệu ảnh hưởng đến rollback.
- Trạng thái thu hồi hoặc lỗ hổng đã biết của từng release.
- Người có quyền phê duyệt rollback và điều kiện kích hoạt.

Không mặc định version cũ luôn an toàn. Artifact có thể chứa lỗ hổng mới được phát hiện, certificate hoặc API đã hết hạn, hoặc không tương thích với schema đã migration. Rollback cần đánh giá dữ liệu và dependency, không chỉ đổi tag container.

Với database, ưu tiên migration có khả năng tương thích ngược trong giai đoạn rollout. Nếu schema đã xóa cột hoặc thay đổi semantics mà version cũ cần dùng, rollback ứng dụng có thể không hoạt động. Khi đó có thể cần roll-forward fix, restore dữ liệu hoặc quy trình khôi phục riêng.

## Những sai lầm thường gặp

- **Dùng tag mutable cho production:** tag có thể trỏ đến nội dung khác sau khi phê duyệt.
- **Build lại ở mỗi môi trường:** staging và production không còn chạy cùng một artifact.
- **Coi version là bằng chứng nội dung:** cùng version có thể bị publish lại nếu registry không chặn.
- **Chỉ kiểm tra digest:** digest không chứng minh nguồn gốc, chữ ký hoặc chất lượng artifact.
- **Ký nhưng không verify:** chữ ký tồn tại nhưng deployment policy không kiểm tra signer hoặc trust root.
- **SBOM không gắn digest:** không biết SBOM mô tả chính xác artifact nào.
- **Provenance do nguồn không tin cậy tạo:** metadata nguồn gốc có thể bị giả mạo.
- **Không kiểm soát quyền xóa:** artifact đã triển khai bị xóa khiến rollback không thể thực hiện.
- **Nhúng secret vào image:** tăng nguy cơ lộ credential và buộc phải build riêng theo môi trường.
- **Chỉ lưu artifact, không lưu config revision:** không thể tái hiện deployment đầy đủ.
- **Rollback về version bị thu hồi:** khôi phục một artifact không còn đạt policy bảo mật.
- **Không xác minh runtime digest:** pipeline báo thành công nhưng workload có thể chạy image khác.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Quy ước version, build ID, tag và digest được định nghĩa.
- Artifact production được tham chiếu bằng digest bất biến.
- Build once, promote many được thực hiện; không build lại khi promotion.
- Registry có immutable policy, retention, audit và quyền publish/delete phù hợp.
- Provenance chỉ ra source commit và builder được tin cậy.
- Chữ ký được verify theo trust policy; key hoặc keyless identity được quản lý.
- SBOM gắn với đúng digest và có kết quả đánh giá dependency.
- Release catalog hoặc allowlist ghi artifact được phép triển khai theo môi trường.
- Test, security, compatibility và approval evidence liên kết với cùng digest.
- Config revision, chart/manifest version và secret reference được ghi nhận riêng.
- Runtime inventory có thể xác minh digest thực tế đang chạy.
- Artifact quay lui còn truy xuất được và đã đánh giá tương thích dữ liệu/schema.
- Có quy trình thu hồi artifact và chặn deployment khi phát hiện rủi ro mới.

Nếu không thể chứng minh artifact production là artifact đã kiểm thử, hoặc một tag có thể bị thay thế mà không bị phát hiện, chuỗi phát hành chưa đủ khả năng kiểm soát. ORR cần ghi rõ khoảng trống, tác động và điều kiện phải hoàn tất trước khi cho phép triển khai.

## Duy trì kiểm soát sau khi triển khai

Service owner chịu trách nhiệm về version được phép chạy và khả năng quay lui. Build/release engineering duy trì pipeline, provenance, signing và registry. Security quản lý trust policy, SBOM, vulnerability response và thu hồi artifact. Platform team thực thi policy ở admission/deployment layer và duy trì runtime inventory. SRE/operations xác minh release identity, theo dõi thay đổi và sử dụng runbook khi cần rollback.

Rà soát chính sách khi đổi registry, build system, base image, signing identity, package format, runtime hoặc quy trình phê duyệt. Khi phát hiện lỗ hổng mới, cần tra SBOM và provenance để xác định artifact bị ảnh hưởng, sau đó đánh dấu release không còn được phép triển khai và chọn bản thay thế đã qua kiểm tra. Khi thay đổi version hoặc schema, đánh giá lại tương thích và danh sách artifact quay lui.

Xác định artifact bất biến và phiên bản được phép triển khai giúp đội ngũ biết chính xác phần mềm nào đang chạy, ai tạo ra nó, bằng chứng nào đã được kiểm tra và ai đã phê duyệt. Khi digest, provenance, chữ ký, SBOM, release catalog và runtime inventory được liên kết, quá trình phát hành và quay lui có thể được kiểm soát, kiểm toán và vận hành an toàn hơn.
