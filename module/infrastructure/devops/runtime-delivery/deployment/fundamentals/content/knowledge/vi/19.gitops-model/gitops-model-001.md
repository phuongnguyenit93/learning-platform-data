# GitOps mô tả trạng thái mong muốn trong nguồn được quản lý phiên bản

Trong triển khai truyền thống, một pipeline có thể kết nối trực tiếp đến cluster rồi chạy lệnh cập nhật workload. Cách này hoạt động, nhưng trạng thái thực tế của môi trường có thể dần khác với cấu hình mà nhóm nghĩ rằng mình đã phát hành. Một thao tác thủ công, một script khẩn cấp hoặc một pipeline khác có thể thay đổi tài nguyên mà không cập nhật tài liệu cấu hình gốc. Khi đó, việc tìm hiểu hệ thống đang chạy theo quyết định nào và khôi phục trạng thái mong muốn trở nên khó khăn.

GitOps giải quyết vấn đề này bằng cách lưu **trạng thái mong muốn (desired state)** của hệ thống trong nguồn được quản lý phiên bản, thường là Git. Một controller trong môi trường đích liên tục đọc trạng thái đó, so sánh với trạng thái đang chạy và thực hiện hoặc đề xuất thay đổi để hai bên hội tụ. Git trở thành nơi ghi nhận cấu hình đã được review và có thể truy vết; controller chịu trách nhiệm đồng bộ cấu hình đó vào môi trường.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, GitOps là mô hình kết nối artifact, cấu hình, môi trường đích và rollout. Nó bổ sung một cách kiểm soát việc triển khai: thay đổi mong muốn được thể hiện bằng commit, được kiểm tra qua quy trình review và được controller áp dụng, theo dõi liên tục.

## 1. GitOps là gì?

GitOps là mô hình vận hành và triển khai trong đó trạng thái mong muốn của hệ thống được mô tả theo cách khai báo, lưu trong hệ thống quản lý phiên bản và được tự động đồng bộ đến môi trường thực thi.

Một mô hình GitOps thường có bốn đặc điểm:

1. **Khai báo (declarative):** mô tả kết quả cần đạt, ví dụ số replica, image, service, policy và cấu hình; không chỉ liệt kê các lệnh cần chạy.
2. **Được quản lý phiên bản:** trạng thái mong muốn được lưu trong Git hoặc nguồn tương đương có lịch sử, review và khả năng truy vết.
3. **Tự động áp dụng:** một agent/controller quan sát nguồn cấu hình và áp dụng thay đổi vào môi trường đích.
4. **Liên tục đối chiếu:** controller theo dõi sự khác biệt giữa desired state và live state, sau đó đồng bộ hoặc cảnh báo theo chính sách.

Ví dụ, repository khai báo orders API cần chạy ba replica với một image digest cụ thể. GitOps controller đọc cấu hình đó và bảo đảm Deployment trong Kubernetes phản ánh mong muốn này. Nếu một Pod bị lỗi, Kubernetes tự tạo Pod thay thế; nếu ai đó sửa Deployment thủ công thành hai replica, controller GitOps có thể phát hiện drift và đưa cấu hình về ba replica tùy chính sách đồng bộ.

## 2. Desired state và live state

Hai khái niệm trung tâm:

- **Desired state:** trạng thái mà nhóm muốn môi trường đạt được, được mô tả trong repository hoặc nguồn cấu hình được quản lý.
- **Live state:** trạng thái thực tế đang tồn tại trong cluster hoặc nền tảng đích.

Ví dụ desired state:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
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
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          ports:
            - containerPort: 8080
~~~

Đoạn YAML trên mô tả kết quả cần có: Deployment tên orders-api, thuộc namespace orders, có ba replica và dùng image được định danh bằng digest. Nó không mô tả chuỗi lệnh để tạo từng Pod.

Live state có thể khác desired state vì:

- Người vận hành chỉnh sửa trực tiếp tài nguyên bằng kubectl hoặc console.
- Một controller khác thay đổi trường cấu hình.
- Autoscaler điều chỉnh số replica theo tải.
- Một tài nguyên bị xóa hoặc thay đổi ngoài dự kiến.
- GitOps controller chưa đồng bộ commit mới.
- Một thao tác apply thất bại giữa chừng.

Sự khác biệt này được gọi là **configuration drift**. Drift không phải lúc nào cũng là lỗi: một số trường được thiết kế để thay đổi động, ví dụ replicas do HPA quản lý. Cần phân biệt trường nào GitOps chịu trách nhiệm quản lý và trường nào được giao cho controller khác.

## 3. Vòng lặp reconciliation

GitOps controller thường hoạt động theo vòng lặp:

1. Đọc revision hoặc trạng thái mong muốn từ repository.
2. Render manifest nếu cấu hình dùng Helm, Kustomize hoặc công cụ tương tự.
3. Đọc trạng thái live từ API của môi trường đích.
4. So sánh desired state và live state.
5. Tính toán thay đổi cần thiết.
6. Áp dụng thay đổi hoặc chờ phê duyệt tùy chính sách.
7. Theo dõi trạng thái đồng bộ và sức khỏe workload.
8. Lặp lại khi có commit mới, thay đổi live state hoặc đến chu kỳ kiểm tra tiếp theo.

~~~mermaid
flowchart TD
    A["Git repository: desired state"] --> B["GitOps controller đọc revision"]
    B --> C["Render và kiểm tra manifest"]
    C --> D["Đọc live state từ cluster"]
    D --> E["So sánh desired và live"]
    E --> F{"Có drift hoặc revision mới?"}
    F -- "Không" --> G["Đánh dấu Synced / theo dõi health"]
    G --> B
    F -- "Có" --> H{"Chính sách tự động?"}
    H -- "Có" --> I["Apply thay đổi"]
    H -- "Không" --> J["Chờ review / sync thủ công"]
    J --> I
    I --> K["Theo dõi rollout và health"]
    K --> B
~~~

Reconciliation là quá trình lặp, không phải một lần chạy script. Nếu một thay đổi chưa hội tụ, controller có thể tiếp tục thử lại hoặc báo lỗi. Vì vậy, cần quan sát trạng thái đồng bộ, sức khỏe ứng dụng và nguyên nhân controller không thể áp dụng manifest.

## 4. Pull-based deployment và push-based deployment

Trong mô hình push-based, pipeline bên ngoài kết nối đến cluster rồi gửi lệnh triển khai. Pipeline cần có credential và quyền truy cập môi trường đích.

Trong mô hình pull-based GitOps, controller chạy bên trong hoặc gần môi trường đích, chủ động lấy cấu hình từ repository rồi áp dụng. Hệ thống CI chủ yếu build, kiểm tra artifact và cập nhật tham chiếu mong muốn trong Git. Controller ở môi trường đích phát hiện commit và đồng bộ.

| Khía cạnh | Push-based | Pull-based GitOps |
| --- | --- | --- |
| Ai khởi tạo thay đổi | Pipeline hoặc operator bên ngoài | Controller trong môi trường đích |
| Credential truy cập cluster | Thường nằm ở pipeline/runner | Chủ yếu nằm trong môi trường của controller |
| Nguồn trạng thái mong muốn | Có thể phân tán trong script và pipeline | Repository được quản lý phiên bản |
| Drift | Cần cơ chế riêng để phát hiện | Controller có thể liên tục đối chiếu |
| Audit | Phụ thuộc log của pipeline và nền tảng | Commit/review kết hợp controller event |
| Mạng | Runner cần đường truy cập đến cluster | Controller cần truy cập repository và API đích |

Pull-based có thể giảm nhu cầu mở quyền truy cập cluster từ runner bên ngoài, nhưng không tự động làm hệ thống an toàn. Controller vẫn cần credential có quyền phù hợp; repository và pipeline cập nhật cấu hình cũng phải được bảo vệ.

Một số hệ thống hỗ trợ cả hai kiểu hoặc mô hình lai. Điều quan trọng là phải xác định rõ thành phần nào là nguồn quyết định trạng thái và tránh để nhiều pipeline/controller cùng ghi một tài nguyên mà không có quy tắc sở hữu.

## 5. Vai trò của Git, CI và GitOps controller

Một luồng GitOps thường chia trách nhiệm:

**CI pipeline**

- Nhận thay đổi source code.
- Build và kiểm thử ứng dụng.
- Quét bảo mật và kiểm tra policy.
- Tạo artifact bất biến.
- Ghi nhận digest, provenance và test result.
- Cập nhật tham chiếu artifact trong repository cấu hình qua pull request hoặc commit được kiểm soát.

**Git repository**

- Lưu desired state theo môi trường.
- Lưu manifest, Helm values, Kustomize overlays hoặc tham chiếu cấu hình.
- Giữ lịch sử thay đổi, review và approval.
- Làm nguồn truy vết cho release.

**GitOps controller**

- Theo dõi repository và revision.
- Render cấu hình.
- Đối chiếu desired state với live state.
- Đồng bộ tài nguyên theo chính sách.
- Báo trạng thái sync, health và drift.

**Nền tảng đích**

- Thực thi workload.
- Quản lý scheduling, networking, storage và health.
- Cung cấp trạng thái để controller theo dõi.

GitOps không thay thế CI. CI thường tạo artifact và kiểm tra source; GitOps quản lý việc đưa desired state đến môi trường. Hai phần phối hợp để giữ cùng một artifact đã kiểm thử xuyên suốt các môi trường.

## 6. Cấu trúc repository GitOps

Có nhiều cách tổ chức repository. Một cách thường gặp là tách source code và cấu hình triển khai:

~~~text
orders-api/
  src/
  tests/
  Dockerfile

platform-config/
  apps/
    orders-api/
      base/
        deployment.yaml
        service.yaml
      overlays/
        development/
          kustomization.yaml
        staging/
          kustomization.yaml
        production/
          kustomization.yaml
~~~

Repository ứng dụng chứa code và quy trình build. Repository cấu hình chứa desired state của môi trường. CI sau khi tạo artifact có thể mở pull request cập nhật digest trong overlay staging. Sau khi staging được xác minh, cùng digest được promote sang production qua một thay đổi có review.

### Một repository hay nhiều repository?

**Monorepo cấu hình** có thể giúp xem trạng thái nhiều ứng dụng và môi trường ở một nơi, thuận tiện cho thay đổi đồng bộ. Tuy nhiên, cần kiểm soát quyền theo thư mục hoặc project để một nhóm không sửa nhầm tài nguyên của nhóm khác.

**Nhiều repository** giúp tách quyền, owner và vòng đời từng ứng dụng hoặc môi trường. Nhưng có thể làm tăng số lượng repository, quy trình promotion và việc theo dõi thay đổi liên dịch vụ.

Không có cấu trúc duy nhất phù hợp mọi tổ chức. Nên chọn theo ranh giới sở hữu, số lượng môi trường, yêu cầu bảo mật và khả năng review.

### Phân tách theo môi trường

Có thể dùng thư mục, branch hoặc repository riêng cho từng môi trường. Dù chọn cách nào, cần bảo đảm:

- Production chỉ nhận thay đổi qua luồng được phê duyệt.
- Commit/revision áp dụng được xác định rõ.
- Không dùng alias di động làm định danh duy nhất cho artifact.
- Quyền sửa production config được giới hạn.
- Có thể so sánh khác biệt giữa staging và production.

Branch riêng cho mỗi môi trường có thể gây khó khăn khi merge và theo dõi thay đổi. Thư mục overlay hoặc repository riêng thường giúp biểu diễn rõ ràng hơn, nhưng cần phù hợp với quy trình của nhóm.

## 7. Helm và Kustomize trong GitOps

GitOps repository có thể chứa Kubernetes manifest thuần hoặc dùng công cụ tạo manifest.

**Kustomize** cho phép dùng một base chung và overlay để điều chỉnh theo môi trường. Ví dụ, base định nghĩa ứng dụng và staging/production thay đổi replica, hostname hoặc resource limit.

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: deployment-patch.yaml
~~~

**Helm** dùng chart và values để render tài nguyên theo cấu hình. Một chart có thể được tái sử dụng với values riêng cho development, staging và production.

~~~yaml
replicaCount: 3
image:
  repository: registry.example.com/orders-api
  digest: sha256:4d3f...full-digest
service:
  port: 8080
~~~

Khi dùng Helm hoặc Kustomize, cần kiểm tra manifest đã render, không chỉ kiểm tra file đầu vào. Một values sai hoặc patch áp dụng nhầm có thể tạo ra tài nguyên khác với mong đợi.

## 8. Promotion artifact qua các môi trường

GitOps không có nghĩa mỗi môi trường build một image khác nhau. Một quy trình đáng tin cậy thường build một artifact, kiểm tra artifact đó rồi promote cùng digest qua các môi trường.

Ví dụ:

1. CI build orders API từ commit A.
2. Image được lưu trong registry với digest D.
3. CI chạy test, scan và ghi provenance cho D.
4. Pull request cập nhật overlay development sang D.
5. GitOps controller đồng bộ development; nhóm chạy kiểm thử.
6. Pull request tiếp theo promote D sang staging.
7. Sau khi staging đạt, thay đổi production config tham chiếu cùng D được review và phê duyệt.
8. Controller production đồng bộ revision đã được chấp thuận.

Điều này tạo liên kết giữa source revision, artifact digest, config revision và môi trường. Nếu build lại image riêng cho production, nhóm mất bằng chứng rằng production đang chạy đúng artifact đã được kiểm thử.

## 9. Sync policy: tự động hay cần phê duyệt?

GitOps controller thường cung cấp chính sách đồng bộ tự động hoặc thủ công.

**Automatic sync** cho phép controller tự áp dụng thay đổi khi desired state trong Git thay đổi. Cách này phù hợp khi quality gate, review và policy trước merge đã đủ tin cậy.

**Manual sync** yêu cầu người vận hành hoặc quy trình được ủy quyền xác nhận thời điểm đồng bộ. Nó hữu ích với môi trường có cửa sổ thay đổi hoặc cần phê duyệt production riêng.

Một số controller còn hỗ trợ tùy chọn:

- **Prune:** xóa tài nguyên live không còn được khai báo trong desired state.
- **Self-heal:** đưa tài nguyên bị sửa ngoài Git trở lại trạng thái được quản lý.
- **Retry:** thử lại thao tác đồng bộ khi gặp lỗi tạm thời.
- **Health assessment:** đánh giá trạng thái tài nguyên sau khi áp dụng.

Prune cần đặc biệt thận trọng. Xóa một manifest khỏi Git có thể dẫn đến xóa tài nguyên thật nếu prune được bật. Với resource chứa dữ liệu hoặc có vòng đời độc lập, cần quy tắc bảo vệ và review trước khi cho phép xóa tự động.

Self-heal cũng cần phân biệt drift ngoài ý muốn với trường do controller khác quản lý. Nếu HPA chịu trách nhiệm điều chỉnh replicas, GitOps không nên liên tục ghi đè số replica về một giá trị cố định trừ khi thiết kế chủ đích như vậy.

## 10. Drift detection và quản lý thay đổi ngoài Git

Drift xảy ra khi live state khác desired state. Nguyên nhân có thể là:

- Operator sửa trực tiếp bằng kubectl.
- Một công cụ khác cập nhật tài nguyên.
- Controller tự động điều chỉnh trường thuộc phạm vi quản lý của GitOps.
- Resource bị xóa hoặc thay đổi thủ công.
- Một lần sync áp dụng không đầy đủ.

Khi phát hiện drift, cần:

1. Xác định trường nào khác biệt.
2. Xác định actor hoặc controller tạo ra thay đổi nếu có audit.
3. Xác định thay đổi là hợp lệ hay ngoài quy trình.
4. Nếu hợp lệ, cập nhật desired state trong Git qua review.
5. Nếu không hợp lệ, cho controller self-heal hoặc thực hiện sync có kiểm soát.
6. Kiểm tra ứng dụng sau khi trạng thái hội tụ.

Không nên coi mọi khác biệt là lỗi cần ghi đè ngay. Một số trường có thể do Kubernetes defaulting, status field hoặc controller khác cập nhật. Cần cấu hình ignore/diff rule một cách có chủ đích và tài liệu hóa owner của trường đó.

## 11. Bảo mật GitOps

Git trở thành nguồn mô tả trạng thái production, vì vậy quyền ghi vào repository cấu hình có thể tương đương quyền thay đổi môi trường.

Các biện pháp cần có:

- Bảo vệ branch production bằng pull request và review.
- Yêu cầu status check và policy gate trước khi merge.
- Giới hạn ai có thể approve hoặc bypass protection.
- Dùng CODEOWNERS hoặc cơ chế ownership tương đương cho vùng cấu hình quan trọng.
- Tách quyền đọc repository khỏi quyền sửa và merge.
- Xác minh commit, artifact digest và nguồn build khi phù hợp.
- Giới hạn quyền của GitOps controller theo namespace/resource cần quản lý.
- Bảo vệ token hoặc deploy key mà controller dùng để đọc repository.
- Audit thay đổi và cảnh báo khi có thay đổi bất thường.

Nếu kẻ tấn công có thể merge một manifest độc hại vào nhánh production, controller có thể tự động áp dụng nó. Vì vậy, bảo mật repository, danh tính người review và pipeline cập nhật config quan trọng ngang với bảo vệ cluster.

### Secret trong Git

Không nên commit secret dạng rõ vào repository, kể cả repository private. Secret có thể bị sao chép vào clone, cache, log hoặc lịch sử commit và rất khó thu hồi triệt để.

Các cách quản lý thường gặp:

- Secret manager bên ngoài, controller chỉ đồng bộ tham chiếu.
- External Secrets Operator hoặc cơ chế tương đương.
- Sealed/encrypted secret với khóa giải mã được quản lý riêng.
- Workload identity để ứng dụng lấy secret khi chạy.

Git có thể chứa tên secret, path hoặc version reference. Giá trị bí mật cần được mã hóa và quản lý qua hệ thống có quyền truy cập, rotation và audit riêng.

## 12. Rollback trong GitOps

Vì desired state được quản lý phiên bản, một cách khôi phục phổ biến là revert commit đã đưa cấu hình lỗi vào repository. Controller phát hiện revision mới và đồng bộ trạng thái mong muốn trước đó.

Quy trình minh họa:

1. Phát hiện release mới gây lỗi qua metric hoặc smoke test.
2. Dừng mở rộng traffic hoặc rollout.
3. Tạo revert commit cho thay đổi cấu hình hoặc artifact digest.
4. Review/approve theo quy trình khẩn cấp đã định.
5. Merge revert vào nhánh môi trường.
6. GitOps controller đồng bộ revision đã khôi phục.
7. Xác minh workload, routing và nghiệp vụ sau rollback.

Rollback bằng Git giúp lưu lại lịch sử thay đổi. Tuy nhiên, nó không tự đảo ngược mọi side effect. Nếu phiên bản mới đã chạy database migration phá hủy, ghi dữ liệu theo schema mới hoặc phát message không tương thích, revert manifest không thể tự khôi phục dữ liệu. Cần migration tương thích ngược, backup/restore hoặc roll-forward plan riêng.

Không nên sửa lịch sử Git production bằng force push để xóa dấu vết thay đổi. Revert commit tạo lịch sử rõ ràng và dễ audit hơn.

## 13. GitOps và các controller khác

Một cluster Kubernetes có nhiều controller cùng hoạt động:

- Deployment controller tạo và cập nhật ReplicaSet/Pod.
- HPA điều chỉnh replicas theo metric.
- cert-manager quản lý certificate.
- External Secrets controller đồng bộ secret.
- GitOps controller quản lý desired state từ Git.

Các controller có thể cùng quan sát hoặc cập nhật một tài nguyên. Nếu không xác định rõ quyền sở hữu trường, chúng có thể ghi đè lẫn nhau hoặc tạo vòng lặp reconciliation.

Ví dụ, Git khai báo replicas: 3 nhưng HPA điều chỉnh lên 6. Nếu GitOps self-heal liên tục ghi replicas về 3, hai controller sẽ xung đột. Cần để HPA sở hữu trường replicas hoặc cấu hình GitOps bỏ qua trường đó theo cơ chế được hỗ trợ.

Tương tự, secret do External Secrets controller tạo ra không nên bị GitOps prune hoặc thay đổi nếu GitOps không phải owner của secret object đó. Cần xác định rõ resource ownership và thứ tự phụ thuộc.

## 14. GitOps không thay thế mọi phần của CI/CD

GitOps tập trung vào desired state và reconciliation ở môi trường đích. Nó không tự động giải quyết:

- Build và unit test mã nguồn.
- Quét lỗ hổng và tạo SBOM.
- Kiểm tra chất lượng artifact.
- Phê duyệt thay đổi source code.
- Kiểm thử nghiệp vụ end-to-end.
- Quản lý database migration không tương thích.
- Quan sát SLI/SLO và xử lý incident.

Những việc đó vẫn cần CI pipeline, hệ thống quản lý release, policy engine và quy trình vận hành phù hợp.

Một cách phân chia trách nhiệm:

| Thành phần | Trách nhiệm chính |
| --- | --- |
| CI | Build, test, scan và publish artifact |
| Git/config repository | Lưu desired state và lịch sử thay đổi |
| Review/policy | Xác minh và phê duyệt thay đổi cấu hình |
| GitOps controller | Reconcile desired state vào môi trường |
| Kubernetes/platform | Chạy workload và cung cấp trạng thái live |
| Observability | Đánh giá sức khỏe và hành vi người dùng |
| Release process | Quyết định rollout, mở rộng traffic hoặc khôi phục |

## 15. Ví dụ: triển khai orders API bằng GitOps

Một nhóm muốn phát hành orders API phiên bản mới lên staging rồi production.

1. Developer merge source code sau khi CI chạy unit test, integration test và security scan.
2. CI tạo image bất biến với digest D và lưu provenance.
3. CI mở pull request cập nhật digest D trong repository platform-config ở overlay staging.
4. Reviewer kiểm tra thay đổi, target, resource limit và config reference rồi merge.
5. GitOps controller staging phát hiện commit mới, render manifest và đồng bộ.
6. Nhóm xác minh Pod ready, smoke test qua domain staging và kiểm tra metric.
7. Sau khi đạt, một pull request promote cùng digest D sang overlay production.
8. Production approver review release evidence và phê duyệt.
9. GitOps controller production đồng bộ commit đã được merge, triển khai theo rollout strategy.
10. Hệ thống quan sát error rate, latency và release ID. Nếu có lỗi, nhóm revert commit hoặc thực hiện roll-forward theo runbook.

Ở đây CI không cần giữ credential quản trị cluster để trực tiếp cập nhật Deployment. CI tạo artifact và thay đổi repository cấu hình; controller trong cluster đọc desired state và thực hiện sync. Quyền ghi repository production vẫn được kiểm soát nghiêm ngặt vì nó có thể dẫn đến thay đổi môi trường.

## 16. Những lỗi thường gặp

**Coi GitOps chỉ là lưu YAML trong Git:** nếu không có controller reconciliation, review và quy trình đồng bộ, đó mới chỉ là quản lý manifest bằng Git.

**Cho nhiều công cụ cùng sở hữu một trường:** HPA và GitOps có thể ghi đè replicas của nhau. Cần phân định field/resource ownership.

**Commit secret rõ vào repository private:** lịch sử Git và bản clone có thể lưu secret lâu dài. Dùng secret manager hoặc cơ chế mã hóa phù hợp.

**Bật prune mà không đánh giá resource lifecycle:** xóa file có thể xóa resource live. Cần bảo vệ resource dữ liệu và review thay đổi xóa.

**Cho controller quyền cluster-admin không cần thiết:** nếu repository hoặc controller bị xâm phạm, phạm vi ảnh hưởng rất lớn. Dùng least privilege.

**Dùng tag image di động:** controller có thể pull nội dung khác với artifact đã kiểm thử. Pin digest hoặc định danh bất biến.

**Sửa live state nhưng không cập nhật Git:** self-heal có thể hoàn tác thay đổi thủ công. Nếu thay đổi hợp lệ, ghi lại desired state trong repository.

**Cho rằng revert commit hoàn tác được database:** Git chỉ khôi phục desired state khai báo. Side effect và dữ liệu cần phương án riêng.

**Không kiểm tra manifest đã render:** Helm values hoặc Kustomize overlay có thể tạo ra tài nguyên ngoài dự kiến. Kiểm tra output trước khi merge.

**Không quan sát trạng thái sync và health:** commit đã merge không có nghĩa controller đã áp dụng thành công hoặc ứng dụng đã phục vụ tốt.

## 17. Checklist thiết kế mô hình GitOps

- [ ] Desired state được khai báo và lưu trong repository được quản lý phiên bản.
- [ ] Repository có owner, branch protection và quy trình review phù hợp.
- [ ] Artifact được định danh bằng digest hoặc version bất biến.
- [ ] Cùng artifact được promote qua các môi trường.
- [ ] GitOps controller có quyền tối thiểu trên resource cần quản lý.
- [ ] Đường truy cập repository và credential của controller được bảo vệ.
- [ ] Secret không được lưu dạng rõ trong Git.
- [ ] Sync policy, manual approval và automatic sync được xác định theo môi trường.
- [ ] Prune và self-heal được bật theo phạm vi có chủ đích.
- [ ] Field ownership với HPA và controller khác được xác định.
- [ ] Drift được phát hiện, phân loại và xử lý qua quy trình rõ ràng.
- [ ] Manifest đã render được kiểm tra trước khi merge.
- [ ] Trạng thái sync, health, rollout và release ID được quan sát.
- [ ] Rollback bằng revert được kiểm thử và có kế hoạch riêng cho database/data side effect.
- [ ] Có runbook xử lý controller lỗi, repository không truy cập được hoặc reconciliation bị kẹt.

## Kết luận

GitOps mô tả trạng thái mong muốn trong nguồn được quản lý phiên bản và dùng controller để liên tục đưa môi trường thực tế về trạng thái đó. Git cung cấp lịch sử, review và khả năng truy vết; controller thực hiện reconciliation, phát hiện drift và báo trạng thái đồng bộ. Khi kết hợp với CI tạo artifact bất biến, quyền repository được bảo vệ, secret được quản lý riêng và ownership giữa các controller được xác định rõ, GitOps giúp triển khai có thể lặp lại, kiểm toán và khôi phục có kiểm soát hơn.
