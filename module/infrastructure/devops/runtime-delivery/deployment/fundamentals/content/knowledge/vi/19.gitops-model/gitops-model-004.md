# Cập nhật danh tính gói trong cấu hình triển khai

Trong mô hình GitOps, cấu hình lưu trong Git mô tả trạng thái mong muốn của hệ thống. Khi cần phát hành phiên bản ứng dụng mới, nhóm cập nhật danh tính gói trong cấu hình triển khai; bộ điều khiển GitOps đọc thay đổi, đối chiếu trạng thái thực tế và đưa môi trường về trạng thái được khai báo.

Cách làm này tạo một đường đi có thể truy vết từ artifact đã build đến phiên bản đang chạy. Thay vì chỉ ghi một tag dễ thay đổi như latest, cấu hình nên tham chiếu đến một danh tính gói xác định, thường gồm registry, repository và digest bất biến. Pull request (PR), review, commit và trạng thái reconcile trở thành bằng chứng cho quyết định phát hành.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cập nhật package identity là một thao tác quan trọng nối CI với CD theo GitOps. CI tạo và xác minh artifact; thay đổi cấu hình Git mô tả artifact nào được phép chạy; GitOps controller áp dụng cấu hình; hệ thống quan sát xác nhận đúng digest đã được triển khai và workload sẵn sàng.

## 1. Package identity là gì?

Package identity là thông tin xác định chính xác gói phần mềm được triển khai. Tùy loại artifact, identity có thể là:

- OCI container image: registry, repository và image digest.
- Helm chart: chart name, version và OCI digest hoặc repository đã được kiểm soát.
- Package ứng dụng: tên package, version và checksum.
- Binary hoặc archive: artifact URL có kiểm soát cùng checksum.
- Bộ manifest hoặc bundle: version, revision và digest của nội dung.

Với container image, một tham chiếu có dạng:

~~~text
registry.example.com/platform/orders-api@sha256:0123...cdef
~~~

Phần trước dấu @ xác định repository; phần sau là digest của nội dung manifest hoặc image index. Digest giúp tham chiếu đến đúng nội dung đã được publish. Nếu tag bị di chuyển sang nội dung khác, tham chiếu digest vẫn chỉ đến artifact cũ.

### Phân biệt tag, version và digest

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Repository | registry.example.com/platform/orders-api | Vị trí lưu image |
| Tag | 2.4.1 hoặc release-2026-12-02 | Nhãn dễ đọc, có thể thay đổi |
| Digest | sha256:... | Định danh theo nội dung |
| Git commit | a1b2c3d... | Phiên bản cấu hình nguồn |
| Chart version | 1.8.0 | Phiên bản Helm chart |
| Chart digest | sha256:... | Định danh nội dung chart OCI |

Tag hữu ích để con người nhận diện release, nhưng tag không nhất thiết bất biến. Một registry có thể cho phép push lại tag cùng tên. Khi cần triển khai có thể tái lập, nên pin theo digest và giữ version/tag như metadata phục vụ tra cứu.

### Identity của ứng dụng có thể gồm nhiều artifact

Một release có thể gồm image của ứng dụng, sidecar, init container, Helm chart và package phụ thuộc. Cần xác định tất cả thành phần nào ảnh hưởng đến runtime. Chỉ pin image chính nhưng để chart dependency hoặc sidecar dùng tag mutable vẫn có thể làm kết quả triển khai thay đổi giữa hai lần reconcile.

## 2. GitOps giữ cấu hình triển khai làm nguồn trạng thái mong muốn

GitOps là mô hình vận hành trong đó trạng thái mong muốn được khai báo trong Git và một controller trong môi trường đích liên tục đồng bộ trạng thái thực tế với cấu hình đã được phê duyệt.

Các nguyên tắc phổ biến:

- Cấu hình triển khai được lưu dưới dạng khai báo và có version.
- Thay đổi đi qua commit hoặc PR có review.
- Controller kéo cấu hình từ nguồn đã tin cậy và reconcile.
- Trạng thái thực tế được so sánh với trạng thái mong muốn.
- Drift được phát hiện và xử lý theo policy.
- Lịch sử Git cung cấp dấu vết thay đổi và cơ sở rollback.

Git là nguồn của desired state. Registry là nơi lưu artifact. GitOps controller thực thi desired state trong cluster hoặc môi trường đích. Ba thành phần có vai trò khác nhau và cần được nối bằng package identity rõ ràng.

~~~mermaid
flowchart LR
    A[Source code] --> B[CI build và test]
    B --> C[Publish artifact]
    C --> D[Digest, signature, provenance]
    D --> E[PR cập nhật package identity trong Git]
    E --> F[Review và merge]
    F --> G[GitOps controller]
    G --> H[Reconcile môi trường]
    H --> I[Runtime workload]
    I --> J[Verify digest và health]
~~~

CI không cần tự ý ghi trực tiếp vào cluster để hoàn thành deployment. Trong GitOps, CI thường tạo artifact và đề xuất thay đổi desired state; controller chịu trách nhiệm áp dụng thay đổi sau khi Git được cập nhật theo quy trình.

## 3. Luồng cập nhật package identity

Một luồng phát hành có kiểm soát có thể gồm:

1. CI checkout source revision đã xác định.
2. Chạy test, scan và build artifact.
3. Publish artifact lên registry.
4. Lấy digest từ kết quả publish hoặc registry.
5. Xác minh signature, provenance và SBOM theo policy.
6. Tạo PR cập nhật package identity trong cấu hình môi trường.
7. Review nội dung thay đổi và bằng chứng artifact.
8. Merge commit đã được phê duyệt.
9. GitOps controller phát hiện revision mới và reconcile.
10. Kiểm tra workload đang chạy đúng digest, readiness và release metrics.

Mỗi bước phải giữ liên kết giữa source revision, build, artifact digest, cấu hình Git và runtime. Nếu chỉ ghi version string mà không có cách xác minh nội dung artifact, chuỗi truy vết có thể bị đứt.

### Vì sao CI nên cập nhật Git thay vì deploy trực tiếp?

Khi CI deploy trực tiếp bằng lệnh imperative, trạng thái cluster có thể thay đổi mà không có commit tương ứng trong desired state. Lần reconcile sau có thể ghi đè thay đổi đó, hoặc người vận hành không biết cấu hình nào là nguồn chuẩn.

PR cập nhật Git tạo một thay đổi có thể review, diff, approve, audit và revert. Nó cũng giúp phân biệt rõ artifact đã được build với artifact đã được chấp nhận cho một môi trường.

## 4. Pin image theo digest trong cấu hình

Với Kubernetes manifest, trường image có thể chứa tag hoặc digest. Ví dụ dùng digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest trong ví dụ chỉ minh họa định dạng; dự án cần thay bằng digest thực tế do registry trả về. Không tự tạo hoặc đoán digest.

Khi dùng tag:

~~~yaml
image: registry.example.com/platform/orders-api:2.4.1
~~~

Tag giúp đọc version dễ hơn nhưng độ tin cậy phụ thuộc registry policy. Nếu tag có thể bị ghi đè, hai cluster reconcile cùng commit ở hai thời điểm khác nhau có thể lấy nội dung khác nhau. Pin digest tránh sự mơ hồ này.

### Tag và digest có thể cùng được lưu

Một số hệ thống lưu version/tag trong metadata để hiển thị và digest trong trường image để triển khai:

~~~yaml
metadata:
  annotations:
    delivery.example.com/release-version: "2.4.1"
    delivery.example.com/source-revision: "a1b2c3d"
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Annotation là metadata phục vụ truy vết; runtime vẫn lấy nội dung theo digest. Cần tránh lưu các giá trị mâu thuẫn, ví dụ annotation ghi 2.4.1 nhưng digest thuộc một build khác.

## 5. Cập nhật image qua Kustomize

Kustomize có thể quản lý image reference trong overlay của từng môi trường. Một base khai báo workload chung; overlay production xác định image cụ thể được triển khai.

Ví dụ cấu hình:

~~~yaml
# overlays/production/kustomization.yaml
resources:
  - ../../base

images:
  - name: registry.example.com/platform/orders-api
    newName: registry.example.com/platform/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Cách này giúp chỉ thay package identity ở overlay production trong khi base giữ cấu trúc chung. Cần kiểm tra phiên bản Kustomize và schema cấu hình mà repository đang sử dụng; cú pháp và cách render phải được xác minh bằng build output.

### Không sửa nhầm overlay

Một repository có thể có dev, staging, production và region-specific overlay. Pipeline phải xác định chính xác file đích từ release target đã được chọn. Không nên tìm kiếm rồi thay thế mọi chuỗi image trong toàn repository vì có thể cập nhật nhầm môi trường hoặc component.

Trước khi merge, kiểm tra rendered manifest:

- Image của từng container đúng digest.
- Không có tag mutable còn sót ở component cần pin.
- Namespace, replica, resource và policy không bị thay đổi ngoài dự kiến.
- Chỉ overlay mục tiêu được cập nhật.
- Diff phản ánh đúng artifact vừa build.

## 6. Cập nhật image qua Helm values

Với Helm, package identity của ứng dụng thường nằm trong values được chart sử dụng.

Ví dụ values:

~~~yaml
image:
  repository: registry.example.com/platform/orders-api
  digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  pullPolicy: IfNotPresent
~~~

Template chart có thể tạo image reference từ repository và digest:

~~~yaml
image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
~~~

Đây là cách tổ chức minh họa; chart có thể dùng cấu trúc khác. Cần kiểm tra template đã render thành đúng chuỗi image@digest trước khi cập nhật môi trường.

### Chart package identity và application image identity

Hai identity này không giống nhau:

- Chart version xác định template và logic render Kubernetes resource.
- Chart digest xác định chính xác nội dung chart đã đóng gói.
- Image digest xác định nội dung container được chạy.

Có thể cập nhật image digest mà không đổi chart version nếu template không thay đổi. Ngược lại, chart có thể thay đổi deployment configuration dù image giữ nguyên. Release record nên lưu cả hai khi cả chart và image đều là đầu vào triển khai.

### Khóa dependency chart

Nếu chart khai báo dependency, cần khóa version và xác minh dependency artifact. Không dùng constraint rộng hoặc repository mutable mà không có policy. Nếu dependency thay đổi ngoài dự kiến, cùng một chart version có thể render khác nhau tùy cách resolve.

## 7. Promotion artifact giữa các môi trường

Một nguyên tắc quan trọng là build một lần, promote cùng một artifact qua các môi trường. Không nên build lại source riêng cho staging rồi build lần nữa cho production nếu mục tiêu là triển khai chính xác nội dung đã được kiểm thử.

Luồng ví dụ:

- CI build image và lấy digest D.
- Dev overlay tham chiếu digest D.
- Sau khi test đạt, staging overlay được cập nhật cùng digest D.
- Production overlay được cập nhật cùng digest D sau approval.
- Runtime của từng môi trường được kiểm tra để xác nhận đang chạy D.

Promotion có thể dùng cùng digest nhưng cấu hình môi trường khác nhau. Secret, endpoint, replica và resource limits không nên đóng gói vào image; chúng được quản lý riêng theo môi trường.

### Không build lại khi promote

Nếu staging chạy digest D1 nhưng production được build lại thành D2 từ cùng commit, hai môi trường không còn chạy cùng artifact. Dependency resolution, base image, build timestamp hoặc toolchain có thể làm nội dung khác nhau.

Nếu cần rebuild vì lý do bảo mật hoặc policy, đó là artifact mới với digest mới và cần trải qua xác minh tương ứng trước khi promote.

### Theo dõi release manifest

Một release manifest hoặc metadata record có thể ghi:

- Source commit.
- Build run ID.
- Artifact repository và digest.
- Image tag hiển thị.
- Signature/provenance reference.
- SBOM reference.
- Chart version/digest.
- Config commit.
- Môi trường đã promote.
- Kết quả test và approval.

Không nhất thiết phải đưa mọi metadata vào manifest chạy trong cluster; có thể lưu ở release record hoặc hệ thống metadata có liên kết ổn định.

## 8. Tạo PR cập nhật package identity

PR là ranh giới review giữa artifact đã được build và artifact được chấp nhận triển khai.

PR nên thể hiện:

- Service và môi trường mục tiêu.
- Image/chart package identity cũ và mới.
- Digest đầy đủ.
- Source revision và CI run.
- Kết quả test, scan và provenance verification.
- Các file cấu hình được thay đổi.
- Tác động dự kiến và kế hoạch rollback.
- Các thay đổi cấu hình khác nếu có.

### Review diff

Reviewer cần xác minh:

1. Digest mới đến từ registry đáng tin cậy.
2. Artifact gắn với source revision đã được kiểm tra.
3. Signature và provenance đáp ứng policy.
4. PR chỉ thay package identity hoặc các cấu hình đã được nêu rõ.
5. Overlay/namespace đúng môi trường.
6. Không có secret bị commit.
7. Không có chart dependency hoặc sidecar bị thay đổi ngoài ý muốn.
8. Rollback digest cũ còn khả dụng trong registry.

Một PR tự động vẫn cần policy review phù hợp. Tự động hóa việc mở PR không đồng nghĩa tự động bỏ qua kiểm soát.

## 9. GitOps reconciliation sau khi merge

Sau khi commit được merge, GitOps controller quan sát repository hoặc nhận thông báo thay đổi, tải revision mới và reconcile trạng thái cluster.

Một chu kỳ reconcile có thể:

1. Fetch hoặc checkout revision được cấu hình.
2. Render manifest/Helm chart.
3. So sánh desired state với live state.
4. Tạo hoặc cập nhật resource.
5. Theo dõi health và readiness theo policy.
6. Báo trạng thái sync/reconcile.
7. Tiếp tục quan sát drift.

Merge commit chỉ chứng minh desired state đã thay đổi trong Git. Nó không tự chứng minh controller đã áp dụng thành công hoặc mọi Pod đang chạy đúng digest.

### Trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| PR merged | Thay đổi cấu hình đã được chấp nhận vào Git |
| Revision observed | Controller đã nhìn thấy commit mới |
| Reconcile applied | Controller đã áp dụng cấu hình |
| Workload ready | Instance/Pod đạt điều kiện sẵn sàng |
| Runtime verified | Image digest thực tế khớp desired state |
| Release accepted | Các gate kỹ thuật và nghiệp vụ đã đạt |

Tùy controller, tên trạng thái và cách báo cáo khác nhau. Cần dùng trạng thái tương ứng với nền tảng đang vận hành, không đồng nhất “Synced” với “ứng dụng khỏe”.

## 10. Xác minh runtime đang chạy đúng digest

Sau reconcile, cần xác minh digest trong cấu hình và digest của image thực tế đã được pull/run.

Trong Kubernetes, trường spec của Pod có thể hiển thị image reference mong muốn; status container có imageID do runtime báo. Cần hiểu cách runtime biểu diễn imageID, đặc biệt với image index đa kiến trúc, vì giá trị có thể khác cách biểu diễn digest ở manifest cấp trên.

Các kiểm tra cần thực hiện:

- Deployment/StatefulSet/DaemonSet đã có image reference mong muốn.
- ReplicaSet mới đã được tạo từ template mới.
- Pod mới đã pull image và Ready.
- Container imageID tương ứng với artifact dự kiến theo semantics của registry/runtime.
- Không còn Pod cũ ngoài thời gian rollout cho phép.
- Không có ImagePullBackOff hoặc lỗi admission.
- Smoke test và metric sau deploy đạt.

Không chỉ so sánh tag trong Pod spec. Nếu tag có thể thay đổi, spec vẫn hiển thị cùng tag dù nội dung registry đã bị thay thế.

### Image index và multi-architecture

Một image digest có thể trỏ đến OCI index chứa manifest cho nhiều kiến trúc CPU. Runtime trên amd64 và arm64 có thể pull manifest con khác nhau từ cùng index digest. Đây là hành vi bình thường nếu index đã được tạo và xác minh đúng.

Khi kiểm tra, cần phân biệt digest của index với digest của platform-specific manifest. Release record nên giữ index digest được promote và công cụ xác minh cần hiểu quan hệ giữa hai cấp digest.

## 11. Xác minh provenance, signature và SBOM

Digest xác định nội dung artifact nhưng tự nó không chứng minh ai tạo artifact hoặc artifact được build từ source nào. Cần kết hợp digest với bằng chứng supply chain.

### Signature

Signature giúp xác minh artifact được ký bởi identity được tin cậy và nội dung chưa bị thay đổi sau khi ký. Admission policy hoặc pipeline có thể từ chối artifact không có signature hợp lệ.

### Provenance

Provenance ghi nhận nguồn và quá trình tạo artifact, ví dụ source repository, commit, builder identity, build parameters và materials. Policy có thể yêu cầu artifact production phải được tạo từ workflow được phép và source revision đã review.

### SBOM

Software Bill of Materials liệt kê các thành phần phần mềm trong artifact. SBOM giúp kiểm tra dependency, license và vulnerability theo policy.

Một chuỗi xác minh có thể:

1. Lấy digest từ kết quả publish.
2. Tải hoặc truy vấn signature và provenance gắn với digest.
3. Xác minh signer/builder identity.
4. Kiểm tra source revision và build workflow.
5. Kiểm tra SBOM và vulnerability policy.
6. Gắn bằng chứng vào PR hoặc release record.
7. Chỉ cho phép merge/reconcile khi policy đạt.

Không nên chỉ kiểm tra tên tag hoặc metadata do người build tự khai báo. Bằng chứng cần được ràng buộc với digest.

## 12. Quản lý registry và khả năng pull artifact

Một cấu hình đúng digest vẫn có thể không triển khai được nếu registry không sẵn sàng hoặc cluster không có quyền pull.

Cần kiểm tra:

- Repository tồn tại và digest có thể truy cập.
- Registry retention không xóa artifact còn đang được triển khai hoặc cần rollback.
- Image pull identity có quyền tối thiểu.
- Network/DNS/TLS từ cluster đến registry hoạt động.
- Rate limit và cache/mirror có capacity.
- Multi-region replication đã hoàn tất nếu cluster ở vùng khác.
- Artifact không bị quarantine hoặc policy block.

Không nên xóa tag/digest cũ ngay sau khi promote. Rollback phụ thuộc khả năng pull lại artifact trước đó. Retention policy nên giữ artifact đang chạy và các release nằm trong rollback window.

## 13. Thay đổi package identity và rollout strategy

GitOps controller có thể áp dụng manifest mới, nhưng chiến lược rollout được thực hiện bởi Kubernetes controller, deployment controller hoặc cơ chế delivery khác.

Với Deployment rolling update:

- Cập nhật image digest làm Pod template thay đổi.
- Kubernetes tạo ReplicaSet mới.
- Pod mới được khởi động và kiểm tra readiness.
- Traffic được chuyển theo Service/endpoint readiness.
- Replica cũ giảm dần theo strategy.

Cần cấu hình maxSurge, maxUnavailable, readiness, startup và termination grace phù hợp. GitOps sync thành công không đồng nghĩa rollout đã đạt SLO.

Với canary hoặc progressive delivery, package identity mới có thể được đưa vào một nhóm nhỏ trước. Controller hoặc delivery controller điều chỉnh traffic theo metric và policy. Cấu hình canary cần liên kết với digest cụ thể để biết chính xác artifact nào đang được thử nghiệm.

## 14. Rollback bằng thay đổi Git

Trong GitOps, cách rollback thường là revert commit cập nhật package identity hoặc tạo commit mới khôi phục digest trước đó. Controller sẽ reconcile desired state mới.

Ví dụ:

- Commit A: image digest D1.
- Commit B: cập nhật sang digest D2.
- D2 gây lỗi.
- Revert B hoặc tạo commit C tham chiếu lại D1.
- Controller áp dụng D1 và workload rollout lại.

Cách này giữ lịch sử Git phản ánh trạng thái mong muốn. Thao tác rollback vẫn cần kiểm tra schema, message và dữ liệu tương thích; quay về digest cũ không thể tự đảo ngược migration phá vỡ tương thích.

### Vì sao không sửa cluster trực tiếp?

Một lệnh imperative thay image trong cluster mà không cập nhật Git tạo drift. Controller có thể đưa cluster về digest đang khai báo trong Git, khiến thay đổi trực tiếp bị ghi đè.

Trong sự cố khẩn cấp, thao tác trực tiếp có thể được policy cho phép như biện pháp tạm thời, nhưng phải ghi nhận, đồng bộ lại desired state trong Git và xác minh không còn drift sau khi phục hồi.

### Rollback commit và forward fix

Rollback bằng Git phù hợp khi artifact trước đó vẫn tương thích với trạng thái dữ liệu hiện tại. Nếu schema hoặc event đã thay đổi theo cách không tương thích, có thể cần forward fix hoặc một bridge version. Quyết định rollback phải dựa trên compatibility matrix, không chỉ dựa trên việc digest cũ còn tồn tại.

## 15. Drift detection và sửa đổi ngoài Git

Drift xảy ra khi trạng thái thực tế khác desired state trong Git. Nguyên nhân có thể là:

- Người vận hành chỉnh resource trực tiếp.
- Một controller khác thay đổi field.
- Admission webhook mutate resource.
- HPA thay đổi replica count.
- Secret/config được quản lý bởi một hệ thống riêng.
- Một công cụ imperative cập nhật image.
- Controller chưa reconcile hoặc mất quyền.

Không phải mọi khác biệt đều là lỗi. Một số field được thiết kế để controller khác quản lý. Cần xác định ownership và ignore policy rõ ràng.

Với package identity, nếu image thực tế khác digest Git khai báo, cần điều tra:

1. Có ai thay đổi workload trực tiếp không?
2. GitOps controller có đang reconcile không?
3. Resource có bị controller khác quản lý không?
4. Pod cũ còn trong thời gian rollout hay đã vượt thời hạn?
5. Admission policy có thay đổi image không?
6. Registry/runtime có biểu diễn digest khác do multi-arch không?

Không nên tắt drift detection chỉ để trạng thái hiển thị xanh. Cần phân loại drift, xác định owner và khôi phục trạng thái mong muốn hoặc cập nhật Git theo quy trình.

## 16. Cập nhật tự động package identity

Một số công cụ có thể phát hiện image tag mới và đề xuất cập nhật Git. Quy trình tự động nên tạo PR thay vì ghi thẳng vào nhánh production nếu policy yêu cầu review.

Cần giới hạn:

- Chỉ theo dõi registry/repository được cho phép.
- Chỉ chấp nhận tag theo quy ước version.
- Lấy digest thực tế và xác minh signature/provenance.
- Không tự động nâng production khi chưa qua promotion gate.
- Tạo PR có diff rõ và bằng chứng CI.
- Không cập nhật nhiều image không liên quan trong một PR khó review.
- Có concurrency control để tránh PR cạnh tranh cùng sửa một file.

### Bot update và quyền ghi Git

Bot cần quyền tối thiểu để mở PR hoặc cập nhật branch tự động. Không cấp quyền quản trị repository hoặc quyền deploy trực tiếp nếu không cần. Token bot phải được quản lý qua secret manager, có thời hạn và audit.

Tự động hóa update package identity không làm thay đổi trách nhiệm review. Owner dịch vụ vẫn cần xác nhận artifact và môi trường đích phù hợp với kế hoạch phát hành.

## 17. Ví dụ end-to-end: promote orders-api từ staging lên production

Giả sử CI build orders-api từ commit source 8f31c2a và publish image lên registry. Registry trả về digest D.

**Build và verify:** CI chạy unit/integration test, scan image, tạo SBOM, ký artifact và phát hành provenance. Kết quả được gắn với D và source commit.

**Staging:** PR cập nhật overlay staging sang image@D. Sau khi merge, GitOps controller reconcile. Pipeline xác minh Pod Ready, runtime image identity tương ứng D và smoke test đạt.

**Production PR:** bot tạo PR thay digest production hiện tại từ D-old sang D. PR ghi source commit, digest, build run, test results, signature/provenance và staging verification. Reviewer kiểm tra diff và kế hoạch rollback.

**Reconcile production:** sau merge, controller quan sát commit mới, render manifest và áp dụng Deployment. Rolling update tạo Pod mới. Pipeline theo dõi rollout và kiểm tra runtime digest.

**Release verification:** smoke test qua route production, theo dõi error rate, p95 latency, database connection và chỉ số nghiệp vụ trong cửa sổ đã định.

**Rollback giả định:** nếu D gây lỗi, nhóm tạo revert commit đưa desired state về D-old. Controller reconcile và rollout lại artifact cũ. Nhóm xác minh D-old tương thích với schema/dữ liệu hiện tại trước khi thực hiện.

Chuỗi bằng chứng gồm source commit, build, digest, PR, Git commit, reconcile revision và runtime image identity. Nhờ vậy, nhóm có thể truy ngược phiên bản đang chạy đến artifact và thay đổi cấu hình đã được phê duyệt.

## 18. Những lỗi thường gặp

- **Dùng tag mutable làm identity duy nhất:** cùng một commit Git có thể kéo nội dung image khác nhau ở lần sau.
- **Build lại khi promote:** staging và production chạy artifact khác nhau dù cùng source revision.
- **Chỉ pin image chính:** sidecar hoặc init container vẫn dùng tag không xác định.
- **Cập nhật nhầm overlay:** production nhận digest dành cho staging hoặc ngược lại.
- **PR không có provenance:** reviewer không biết artifact được build từ source nào.
- **Merge rồi coi là deploy xong:** controller có thể chưa reconcile hoặc workload chưa Ready.
- **Chỉ kiểm tra Pod spec:** không xác minh runtime image identity.
- **Không giữ digest cũ trong registry:** rollback không thể pull artifact trước đó.
- **Sửa cluster trực tiếp mà không cập nhật Git:** controller đưa trạng thái trở lại desired state cũ.
- **Không kiểm tra chart dependency:** cùng chart reference có thể resolve dependency khác nhau.
- **Không phân biệt chart digest và image digest:** release record không xác định đầy đủ package.
- **Không xác minh multi-arch digest:** so sánh nhầm index digest với platform manifest digest.
- **Bot có quyền quá rộng:** lỗi automation có thể thay đổi mọi môi trường.
- **Rollback chỉ đổi image:** bỏ qua schema, message và dữ liệu đã thay đổi.

## 19. Checklist cập nhật package identity trong GitOps

### Artifact

- [ ] Artifact được build từ source revision xác định.
- [ ] Registry trả về digest thực tế và digest được lưu trong release record.
- [ ] Image/chart/package identity được pin theo nội dung bất biến phù hợp.
- [ ] Signature, provenance và SBOM được kiểm tra theo policy.
- [ ] Các image phụ và chart dependency cũng được xác định.
- [ ] Artifact cũ còn được giữ trong rollback window.

### Git configuration

- [ ] PR cập nhật đúng overlay/môi trường.
- [ ] Diff chỉ gồm package identity và thay đổi đã được giải thích.
- [ ] Rendered manifest chứa đúng digest.
- [ ] Tag/version metadata không mâu thuẫn với digest.
- [ ] Không có secret hoặc credential trong Git.
- [ ] Review và approval đáp ứng policy.

### Reconciliation và runtime

- [ ] GitOps controller đã quan sát đúng commit.
- [ ] Reconcile/apply hoàn tất.
- [ ] Workload rollout và readiness đạt.
- [ ] Runtime image identity khớp artifact mong muốn.
- [ ] Không còn drift hoặc Pod cũ ngoài thời gian cho phép.
- [ ] Smoke test và SLO/business guardrails đạt.

### Promotion và recovery

- [ ] Staging và production promote cùng digest đã được xác minh.
- [ ] Production target và approval được xác định rõ.
- [ ] Rollback commit/revert path đã được chuẩn bị.
- [ ] Digest cũ còn pull được.
- [ ] Database/message compatibility cho rollback đã được đánh giá.
- [ ] Release record liên kết source, artifact, Git và runtime.

## Kết luận

Trong GitOps, cập nhật package identity là thay đổi desired state trong Git để chỉ rõ artifact nào được phép chạy. CI build và xác minh artifact; PR đưa digest vào cấu hình đúng môi trường; GitOps controller reconcile; bước xác minh sau đó kiểm tra runtime thực sự chạy đúng package và đáp ứng điều kiện phục vụ.

Pin theo digest, promote cùng artifact giữa các môi trường, review diff, xác minh signature/provenance, theo dõi reconcile và giữ artifact cũ cho rollback giúp release có thể tái lập và truy vết. Git là nguồn của desired state, registry giữ nội dung package và runtime cung cấp bằng chứng trạng thái thực tế; cả ba cần khớp trước khi đánh dấu phát hành hoàn tất.

