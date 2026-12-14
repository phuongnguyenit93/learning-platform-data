# Kiểm tra cấu hình hạ tầng, container và môi trường triển khai

Một pipeline có thể build mã nguồn đúng, quét dependency và ký artifact đầy đủ nhưng vẫn triển khai một hệ thống không an toàn nếu cấu hình hạ tầng hoặc môi trường chạy có sai sót. Container chạy bằng root, image nền chứa package lỗi thời, Pod mount filesystem của node, storage mở công khai, workload dùng service account quá quyền hoặc security group cho phép truy cập rộng đều có thể làm mất hiệu lực các kiểm soát ở tầng source code.

Kiểm tra cấu hình hạ tầng, container và môi trường triển khai (configuration security scanning) giúp phát hiện những sai lệch này trước khi chúng trở thành tài nguyên đang vận hành. Phạm vi kiểm tra bao gồm Infrastructure as Code (IaC), Dockerfile và image, Kubernetes manifest/Helm chart, cấu hình cloud, network, identity, storage, runtime và các thiết lập theo môi trường. Scanner tự động hóa việc tìm quy tắc vi phạm; policy của tổ chức xác định mức độ, ngữ cảnh, người xử lý và điều kiện chặn phát hành.

Với `DEVSECOPS_PIPELINE_SECURITY`, kết quả phải gắn với commit, workflow, artifact digest và môi trường mục tiêu. Kiểm tra ở pull request giúp ngăn cấu hình nguy hiểm được hợp nhất; kiểm tra image và manifest sau build xác nhận nội dung thực tế; admission/deployment gate kiểm tra cấu hình cuối cùng trước khi chạy; giám sát drift phát hiện thay đổi sau triển khai.

## 1. Phạm vi kiểm tra cấu hình

Không nên giới hạn kiểm tra ở một file Terraform hoặc Dockerfile. Cấu hình bảo mật hình thành qua nhiều lớp và có thể bị thay đổi khi render template, merge overlay hoặc áp dụng giá trị môi trường.

| Lớp | Đối tượng cần kiểm tra | Ví dụ sai cấu hình |
|---|---|---|
| IaC và cloud foundation | Terraform, CloudFormation, Bicep, Pulumi, module và policy | Security group mở toàn Internet, storage public, encryption tắt |
| Container build | Dockerfile, build arguments, base image, image layer | Chạy root, image mutable, copy secret vào layer, package không được vá |
| Container runtime | Runtime options, mounts, capabilities, namespaces, resource limits | Privileged, host socket, host PID, filesystem ghi rộng |
| Kubernetes | Pod/Deployment/Job, Service, RBAC, NetworkPolicy, admission config | Service account quá quyền, hostPath, thiếu resource limit, ingress mở rộng |
| Helm/Kustomize | Template, values, overlays và manifest đã render | Giá trị production vô tình kế thừa debug mode hoặc privileged flag |
| Cloud workload | VM, managed container, serverless, cluster, load balancer | Metadata endpoint không được bảo vệ, public admin port, identity dài hạn |
| Network | VPC/VNet, subnet, route, firewall, security group, ingress/egress | Egress không giới hạn, subnet quản trị có thể truy cập từ workload |
| Identity và secret | IAM role, service account, workload identity, secret reference | Wildcard permission, token dài hạn, secret đưa vào environment không cần thiết |
| Data và storage | Bucket, database, volume, backup, snapshot, encryption key | Public read/write, backup không mã hóa, quyền truy cập chéo môi trường |
| Runtime và host | OS baseline, kernel, daemon, agent, logging và monitoring | Agent cũ, audit tắt, container runtime không được harden |

Kiểm tra cần xét cả cấu hình khai báo và cấu hình thực tế. IaC có thể an toàn nhưng console change hoặc controller khác đã sửa tài nguyên. Manifest có thể an toàn nhưng Helm values hoặc admission mutation làm kết quả cuối khác đi. Một lớp scan không thể đại diện cho tất cả lớp còn lại.

## 2. Phân biệt kiểm tra tĩnh, kiểm tra image và kiểm tra môi trường đang chạy

Ba loại kiểm tra giải quyết ba thời điểm khác nhau:

- **Static configuration scan:** đọc IaC, Dockerfile, Helm chart và manifest trước khi áp dụng. Phát hiện sớm cấu hình rủi ro mà không cần tạo tài nguyên thật.
- **Image/container scan:** kiểm tra filesystem, package, metadata và cấu hình image đã build. Nó có thể phát hiện package lỗi thời, user mặc định, file nhạy cảm hoặc cấu hình không phù hợp.
- **Runtime/environment assessment:** kiểm tra tài nguyên và workload đang hoạt động, bao gồm quyền IAM, network exposure, storage policy, admission result và drift.

Một kết quả pass ở giai đoạn IaC không chứng minh môi trường thực tế vẫn đạt policy. Một image scan không nhìn thấy security group hoặc IAM role được gắn lúc deploy. Một cloud posture scan không thay thế việc kiểm tra Dockerfile và image layer. Hãy liên kết kết quả qua resource ID, image digest, deployment revision và môi trường.

## 3. Xây dựng baseline bảo mật theo loại tài nguyên

Baseline là tập yêu cầu tối thiểu được tổ chức chấp thuận cho một loại tài nguyên hoặc workload. Baseline cần có owner, phiên bản, phạm vi áp dụng và quy trình thay đổi. Không nên dùng một bộ rule duy nhất cho mọi workload: database, public web service, batch worker và runner CI có nhu cầu khác nhau.

Ví dụ nhóm baseline:

- **Compute:** image/OS được hỗ trợ, cập nhật bảo mật, non-root khi phù hợp, resource limits, metadata protection và logging.
- **Container:** image ghim theo digest, user không đặc quyền, capabilities tối thiểu, root filesystem read-only khi có thể, không privileged và không mount host socket.
- **Kubernetes:** service account riêng, RBAC least privilege, Pod Security controls, NetworkPolicy, resource requests/limits, probes và secret handling.
- **Network:** public ingress chỉ qua điểm vào được phê duyệt, admin port không công khai, egress theo nhu cầu và phân đoạn subnet.
- **Storage:** private by default, encryption at rest, access policy theo workload, logging và retention.
- **Identity:** role ngắn hạn, audience/subject ràng buộc, không dùng wildcard hoặc credential dài hạn nếu có lựa chọn tốt hơn.
- **Observability:** audit log, runtime events, alert cho thay đổi quyền và tài nguyên nhạy cảm.

Baseline cần phân biệt yêu cầu bắt buộc và khuyến nghị. Ví dụ, read-only root filesystem là mục tiêu tốt nhưng có thể cần volume tạm cho một số ứng dụng. Khi có ngoại lệ, phải ghi rõ lý do và biện pháp thay thế.

## 4. Quét Infrastructure as Code trước khi áp dụng

IaC giúp review thay đổi hạ tầng như review mã nguồn. Static scanner có thể đọc cấu hình Terraform, CloudFormation, Bicep, Kubernetes YAML hoặc template khác để tìm public exposure, quyền quá rộng, encryption thiếu và cấu hình không phù hợp.

Quy trình nên gồm:

1. Format/validate cú pháp và schema.
2. Quét policy trên source IaC và module đã resolve.
3. Render template/plan khi có thể để đánh giá giá trị cuối.
4. Review diff của tài nguyên sẽ tạo, sửa hoặc xóa.
5. Chạy policy gate trước khi apply.
6. Lưu report, commit, tool version và policy version.
7. Sau apply, đối chiếu cấu hình thực tế với trạng thái mong muốn.

Ví dụ với Terraform:

```sh
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
```

Sau đó chạy scanner/policy engine đã được tổ chức phê duyệt trên source và/hoặc plan JSON. Không coi `terraform validate` là security scan: lệnh này chủ yếu kiểm tra tính hợp lệ của cấu hình theo provider/schema và không quyết định cấu hình có an toàn hay không. Plan có thể chứa giá trị nhạy cảm; cần bảo vệ file plan và output, không in secret vào log.

## 5. Những lỗi IaC thường cần phát hiện

Các rule nên tập trung vào tác động thực tế và phạm vi phơi lộ:

| Nhóm | Dấu hiệu cần kiểm tra | Rủi ro |
|---|---|---|
| Public network | Security group/firewall mở cổng quản trị hoặc dải nguồn quá rộng | Dịch vụ nội bộ bị truy cập từ Internet hoặc mạng không tin cậy |
| Storage | Bucket/container public, ACL rộng, anonymous access | Rò rỉ hoặc sửa dữ liệu |
| Encryption | Volume, database, object storage hoặc backup không mã hóa theo policy | Lộ dữ liệu khi lưu trữ hoặc sao lưu |
| Identity | IAM wildcard, quyền admin, trust policy không giới hạn subject | Workload hoặc principal có thể làm nhiều hơn nhiệm vụ |
| Secrets | Secret hardcode, output/log nhạy cảm, secret nằm trong state | Credential bị lộ qua repository hoặc artifact |
| Logging | Audit/data access logging tắt hoặc retention không đủ | Khó phát hiện và điều tra truy cập trái phép |
| Network routing | Route tới subnet quản trị hoặc metadata không được kiểm soát | Di chuyển ngang hoặc truy cập dịch vụ nhạy cảm |
| Backup | Snapshot public, backup không mã hóa hoặc quyền restore quá rộng | Lộ dữ liệu và khôi phục trái phép |
| Availability | Không có giới hạn tài nguyên, health check hoặc redundancy theo yêu cầu | Cạn tài nguyên hoặc gián đoạn dịch vụ |

Không phải mọi cấu hình `0.0.0.0/0` đều có cùng ý nghĩa. Public HTTPS ingress qua load balancer có thể là chủ đích; SSH/RDP hoặc database port mở rộng thường có rủi ro cao. Rule cần xét port, protocol, source, target, môi trường và kiến trúc được phê duyệt thay vì chỉ tìm chuỗi CIDR.

## 6. Đánh giá IAM và workload identity trong IaC

Quyền IAM thường khó đánh giá chỉ bằng số lượng action. Một role có thể chứa nhiều action nhưng bị giới hạn resource và condition; một action tưởng hẹp có thể cho phép truy cập dữ liệu rộng. Scanner nên phát hiện wildcard, policy quản trị, trust relationship mở và quyền impersonation, sau đó yêu cầu review ngữ cảnh.

Kiểm tra các điểm:

- `Action: "*"` hoặc resource wildcard trong policy nhạy cảm.
- Principal/trust policy cho phép account, tenant hoặc workload không được xác định.
- OIDC subject/audience condition thiếu hoặc quá rộng.
- Role có thể assume role khác tạo thành chuỗi privilege escalation.
- Service account có quyền đọc secret, tạo Pod hoặc sửa RBAC vượt nhu cầu.
- Credential dài hạn được nhúng vào cấu hình hoặc user data.
- Quyền ghi registry, ký artifact và deploy bị gom vào một identity.

Policy cần đối chiếu quyền với chức năng job. Ví dụ, build job có thể cần đọc dependency và ghi staging artifact nhưng không cần quyền deploy production. Signing job chỉ nên ký artifact đáp ứng điều kiện và không có quyền sửa source hoặc release policy.

## 7. Kiểm tra Dockerfile và container build definition

Dockerfile là một phần của chuỗi cung ứng phần mềm vì mỗi lệnh build có thể tải package, chạy script và tạo layer. Kiểm tra Dockerfile trước build giúp phát hiện cấu hình yếu; quét image sau build giúp kiểm tra kết quả thực tế.

Các điểm nên kiểm tra:

- Có chỉ định `USER` không đặc quyền ở giai đoạn runtime hay không.
- Base image có nguồn được phê duyệt và được ghim theo digest không.
- Package cài đặt có được cập nhật và loại bỏ cache/package manager metadata không cần thiết không.
- Secret có bị truyền qua `ARG`, `ENV`, build context hoặc layer không.
- Có copy toàn bộ repository, `.git`, file `.env` hoặc credential vào image không.
- Có chạy package install script hoặc tải binary từ URL không xác minh không.
- Có dùng `ADD` URL hoặc script curl-pipe-shell mà không xác minh checksum/chữ ký không.
- Image có shell, compiler, debug tool không cần thiết trong runtime stage không.
- Có health check, signal handling và giới hạn tiến trình phù hợp không.

Ví dụ Dockerfile nhiều stage:

```dockerfile
FROM golang:1.24@sha256:APPROVED_BUILDER_DIGEST AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM gcr.io/distroless/static-debian12:nonroot@sha256:APPROVED_RUNTIME_DIGEST
COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Digest ở đây là placeholder cần thay bằng digest thực tế đã được phê duyệt. Phiên bản ví dụ chỉ minh họa cách tách builder và runtime; hãy chọn image đang được hỗ trợ, cập nhật theo quy trình và kiểm tra tương thích ứng dụng. Multi-stage build giảm công cụ build trong runtime image nhưng không tự chứng minh binary an toàn.

## 8. Quét image sau build

Quét Dockerfile trước build không thể nhìn thấy toàn bộ package và file cuối cùng. Image scanner nên kiểm tra layer, package manager database, binary, cấu hình và metadata. Kết quả cần gắn với image digest chứ không chỉ tag.

Các nhóm phát hiện:

- OS package và thư viện ứng dụng có advisory.
- Image nền đã hết hỗ trợ hoặc không được phê duyệt.
- User mặc định là root hoặc cấu hình runtime nguy hiểm.
- Secret, private key, token hoặc file cấu hình nhạy cảm trong layer.
- Binary không rõ nguồn, file setuid hoặc quyền file bất thường.
- Shell/tool debug không cần thiết trong production image.
- License hoặc thành phần không có trong SBOM dự kiến.
- Image metadata thiếu label/owner/version hoặc không truy nguyên được.

Ví dụ lệnh Trivy image:

```sh
trivy image --scanners vuln,misconfig,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.internal/team/service-api@sha256:FULL_DIGEST
```

Đây là ví dụ cấu hình; cần pin phiên bản Trivy, kiểm tra scanner/module khả dụng và điều chỉnh severity theo policy. Một lệnh scan thành công không đồng nghĩa image không có rủi ro nếu scanner không tải được database, không nhận diện được package hoặc không quét được một định dạng. Lưu scan status, database timestamp, report và digest.

## 9. Không nhầm scan image với scan container đang chạy

Image là đầu vào bất biến trước khi chạy; container là instance có cấu hình runtime, mount, network, identity và trạng thái riêng. Một image đạt baseline vẫn có thể được chạy với `--privileged`, host network, hostPath hoặc secret mount không phù hợp.

Vì vậy, kiểm tra cần bao gồm:

- Image digest và signature/provenance.
- Runtime security context: UID/GID, capabilities, seccomp, LSM và privilege escalation.
- Namespace, host networking/PID/IPC và device mapping.
- Volume mount, writable path và quyền truy cập filesystem host.
- Network policy, egress và endpoint metadata.
- Service account, workload identity và secret injection.
- Resource limits, process limits và health/readiness probes.
- Logging, runtime monitoring và chính sách cập nhật.

Đừng kết luận container an toàn chỉ từ kết quả image scan. Cần đánh giá cấu hình mà orchestrator hoặc runtime thực sự áp dụng.

## 10. Kiểm tra Kubernetes manifest và Pod Security

Kubernetes manifest mô tả workload và các quyền nó nhận trong cluster. Các sai cấu hình thường liên quan đến privileged mode, host namespace, hostPath, capabilities, service account, RBAC, network exposure và resource limits.

Kiểm tra Pod/Container SecurityContext:

- `runAsNonRoot: true` và `runAsUser` phù hợp.
- `allowPrivilegeEscalation: false` khi workload không cần nâng quyền.
- `privileged: false`.
- Drop capabilities mặc định, chỉ add quyền được phê duyệt.
- `readOnlyRootFilesystem: true` nếu ứng dụng hỗ trợ.
- `seccompProfile` theo baseline, thường dùng profile runtime mặc định hoặc profile riêng đã kiểm thử.
- Không dùng `hostPID`, `hostNetwork`, `hostIPC` nếu không có nhu cầu đặc biệt.
- Không mount hostPath nhạy cảm, đặc biệt socket runtime và thư mục hệ thống.

Ví dụ Pod với security context hạn chế:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-api
  template:
    metadata:
      labels:
        app: service-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: service
          image: registry.example.internal/team/service-api@sha256:FULL_DIGEST
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
```

Manifest này là ví dụ khởi điểm, không phải cấu hình phù hợp cho mọi ứng dụng. Cần bổ sung volume ghi riêng nếu ứng dụng cần dữ liệu tạm, probes và policy network. `automountServiceAccountToken: false` chỉ phù hợp khi container không cần Kubernetes API; nếu cần, cấp service account riêng với RBAC tối thiểu.

## 11. Kiểm tra RBAC và service account

Một Pod non-root vẫn có thể gây tác động lớn nếu service account có quyền quản trị cluster. Kiểm tra RBAC phải xem Role/ClusterRole, RoleBinding/ClusterRoleBinding và quyền mà workload thực sự sử dụng.

Các dấu hiệu cần review:

- `cluster-admin` hoặc wildcard `verbs`, `resources`, `apiGroups`.
- Quyền tạo Pod/Job trong namespace có secret hoặc service account nhạy cảm.
- Quyền `get/list/watch secrets` không có lý do rõ.
- Quyền tạo/sửa RoleBinding, ClusterRoleBinding hoặc service account.
- Quyền `impersonate`, `bind` hoặc `escalate`.
- Service account mặc định được dùng bởi nhiều workload không liên quan.
- Token tự động mount dù ứng dụng không gọi Kubernetes API.

Tạo một service account cho mỗi ứng dụng hoặc nhóm chức năng. Nếu workload cần API, dùng projected service account token hoặc workload identity với audience, thời hạn và quyền phù hợp. Không đặt kubeconfig admin hoặc token dài hạn vào image/container environment.

## 12. Kiểm tra NetworkPolicy và exposure

NetworkPolicy trong Kubernetes hoặc firewall/security group ở cloud giúp giới hạn giao tiếp giữa workload và mạng ngoài. Một cấu hình thiếu egress restriction có thể cho phép container bị xâm nhập kết nối metadata service, control plane, database hoặc endpoint ngoài không cần thiết.

Kiểm tra:

- Ingress chỉ cho nguồn và cổng được phê duyệt.
- Egress được giới hạn theo service dependency và DNS/endpoint cần thiết.
- Namespace nhạy cảm không cho workload không tin cậy truy cập.
- Admin endpoint không public trực tiếp.
- Metadata endpoint được bảo vệ theo nền tảng; không dựa vào NetworkPolicy nếu CNI không enforce đường đó.
- Load balancer, ingress controller và service type không vô tình public backend.
- NetworkPolicy thực sự được hỗ trợ/enforce bởi CNI đang dùng.

Không giả định có NetworkPolicy YAML đồng nghĩa network đã được chặn. Một số CNI hoặc cấu hình cluster có thể không enforce policy như mong đợi. Cần kiểm tra khả năng của dataplane và test kết nối từ workload canary.

## 13. Kiểm tra secret và biến môi trường trong môi trường triển khai

Secret có thể bị lộ qua manifest, image layer, environment variable, command line, debug endpoint, log hoặc crash dump. Việc lưu Kubernetes Secret không tự động giải quyết mã hóa và quyền truy cập; cần kiểm tra encryption at rest, RBAC, external secret provider và cách workload nhận credential.

Thực hành:

- Không hardcode secret trong IaC, Dockerfile, Helm values hoặc manifest.
- Không đưa secret vào build argument, image label hoặc artifact.
- Dùng secret manager hoặc workload identity để cấp credential theo runtime.
- Chỉ mount secret vào container/volume cần dùng.
- Không chia sẻ một credential giữa nhiều ứng dụng hoặc môi trường.
- Xoay vòng và thu hồi secret theo vòng đời; ưu tiên token ngắn hạn.
- Hạn chế quyền đọc Secret và audit truy cập.
- Mask log không thay thế việc tránh ghi secret vào log.

Scanner có thể phát hiện chuỗi trông giống token hoặc private key nhưng có false positive/false negative. Nếu finding chỉ là test fixture, cần xác minh và suppression có phạm vi; không tắt secret scanning toàn repository.

## 14. Kiểm tra cấu hình cloud và storage

Cloud configuration scanner cần xem cả quyền truy cập, exposure, encryption, logging và lifecycle. Ví dụ với object storage, policy cần kiểm tra public access, cross-account sharing, quyền ghi/xóa và encryption. Với database, cần kiểm tra public endpoint, network ACL, encryption, backup và credential rotation.

Các tài nguyên quan trọng:

- Object storage bucket/container và access policy.
- Database, cache, message broker và snapshot.
- VM disk, managed volume, backup và image snapshot.
- KMS key, key policy, rotation và quyền decrypt.
- Load balancer, API gateway, DNS và TLS certificate.
- Security group, firewall, route table, subnet và peering.
- Audit logging, flow logs, access logs và retention.
- Cloud identity role, trust policy và service principal.

Policy cần phân biệt public access được chủ đích cho web endpoint với public access không cần thiết cho dữ liệu. Với tài nguyên public, yêu cầu TLS, authentication, WAF/rate limiting hoặc các biện pháp phù hợp theo loại dịch vụ. Với dữ liệu nhạy cảm, ưu tiên private endpoint và quyền truy cập theo identity.

## 15. Render template và kiểm tra cấu hình cuối cùng

Helm, Kustomize, Jsonnet và các hệ thống template có thể tạo manifest cuối từ nhiều file và giá trị môi trường. Quét file template thô có thể bỏ sót giá trị được chèn qua values hoặc overlay.

Quy trình nên kiểm tra ít nhất hai mức:

1. **Source template:** phát hiện cấu hình nguy hiểm được khai báo trực tiếp, default value không an toàn và tham số có thể làm giảm policy.
2. **Rendered output:** kiểm tra manifest sau khi áp dụng values, overlay và biến môi trường tương ứng.

Ví dụ Helm:

```sh
helm lint ./chart
helm template service-api ./chart \
  --values values-production.yaml > rendered-production.yaml
```

Sau đó chạy schema validation và policy scan trên `rendered-production.yaml`. File rendered có thể chứa giá trị nhạy cảm tùy chart; không lưu output chứa secret vào log hoặc artifact công khai. Nếu secret được resolve tại runtime từ external provider, kiểm tra reference và quyền truy cập thay vì ghi secret thực vào manifest.

Không chỉ quét values mặc định. Cần quét đúng bộ values được dùng cho staging/production và kiểm tra các overlay được release workflow chọn.

## 16. Kiểm tra drift giữa IaC và môi trường thật

Configuration drift xảy ra khi tài nguyên thực tế khác trạng thái được khai báo trong IaC hoặc baseline. Nguyên nhân có thể là console change, automation khác, controller, hotfix hoặc thao tác trái phép.

Drift detection nên:

- So sánh resource state với cấu hình đã phê duyệt.
- Phân loại thay đổi bảo mật như mở cổng, public storage, đổi IAM hoặc tắt logging.
- Ghi actor, thời điểm và nguồn thay đổi nếu audit log có dữ liệu.
- Tạo finding/ticket có owner và mức ưu tiên.
- Chặn hoặc yêu cầu approval cho drift có rủi ro cao.
- Reconcile về trạng thái mong muốn theo quy trình change management.
- Tránh tự động revert mọi thay đổi nếu có thể gây gián đoạn hoặc xóa dữ liệu.

Không coi `terraform plan` trong repository là bằng chứng đầy đủ về trạng thái cloud nếu state hoặc tài nguyên bị thay đổi ngoài luồng. Cần kiểm tra drift từ API/control plane hoặc công cụ posture management và đối chiếu với source of truth.

## 17. Policy as Code và security gate

Policy as Code biến baseline thành quy tắc có thể kiểm thử và thực thi nhất quán. Quy tắc có thể chạy trên IaC source, plan JSON, rendered Kubernetes manifest hoặc request admission. OPA/Rego, Conftest và các scanner/policy engine khác là các lựa chọn; chọn công cụ theo định dạng, khả năng enforcement và quy trình quản trị.

Ví dụ policy đơn giản bằng Rego để từ chối container privileged trong một cấu trúc input giả định:

```rego
package pipeline.container

deny[msg] {
  container := input.spec.template.spec.containers[_]
  container.securityContext.privileged == true
  msg := sprintf("container %q must not run privileged", [container.name])
}

deny[msg] {
  container := input.spec.template.spec.containers[_]
  container.securityContext.allowPrivilegeEscalation != false
  msg := sprintf("container %q must disable privilege escalation", [container.name])
}
```

Đây là ví dụ minh họa theo một cấu trúc input cụ thể; schema thực tế phụ thuộc tài nguyên và policy engine. Rule thứ hai có thể cần xử lý field vắng mặt rõ ràng theo ngữ nghĩa của engine. Hãy viết unit test cho policy, bao gồm cấu hình hợp lệ, không hợp lệ và thiếu field.

Gate có thể được đặt ở các giai đoạn:

| Giai đoạn | Kiểm tra | Quyết định |
|---|---|---|
| Pull request | IaC, Dockerfile, Helm source, policy diff | Chặn lỗi nghiêm trọng trước merge |
| Build | Image scan, package/config scan, secret scan | Chặn artifact không đạt baseline |
| Pre-release | Rendered manifest, deployment values, signature/provenance | Chặn promotion nếu cấu hình hoặc bằng chứng sai |
| Admission/deploy | Policy trên workload request và image digest | Từ chối workload không đạt policy |
| Runtime | Drift, cloud posture, workload behavior | Cảnh báo, cô lập hoặc mở change tùy mức độ |

Không để cùng một job không tin cậy sửa policy rồi tự đánh giá theo policy đã bị sửa. Policy phải được review và lấy từ nguồn có quyền kiểm soát riêng.

## 18. Chọn công cụ quét theo lớp

Không có một scanner duy nhất bao phủ mọi cấu hình. Có thể kết hợp công cụ theo loại đầu vào:

| Lớp | Ví dụ công cụ/nhóm công cụ | Phạm vi sử dụng |
|---|---|---|
| IaC | Checkov, Trivy config, tfsec-compatible rules, cloud-native policy scanner | Terraform, template cloud và cấu hình hạ tầng |
| Container image | Trivy, Grype, scanner registry | Package, vulnerability, secret và một phần misconfiguration |
| Kubernetes manifest | kube-linter, Kubescape, Polaris hoặc policy engine | SecurityContext, RBAC, network và workload configuration |
| Kubernetes cluster | kube-bench và công cụ posture/runtime phù hợp | Đánh giá baseline cluster/node theo phạm vi hỗ trợ |
| Policy as Code | OPA/Conftest, Gatekeeper, Kyverno | Enforce quy tắc trên file, admission request hoặc cluster |
| Cloud posture | CSPM/cloud security posture tools và API inventory | Public exposure, IAM, storage, logging, encryption và drift |

Danh sách trên là ví dụ, không phải khẳng định công cụ nào bao phủ toàn bộ hoặc luôn phù hợp. Kiểm tra phiên bản, rule set, hỗ trợ provider, mức cập nhật và giới hạn của scanner trước khi đưa vào gate. Tránh chạy nhiều scanner trùng lặp mà không có quy trình hợp nhất finding và owner.

## 19. Chuẩn hóa finding và ưu tiên xử lý

Một finding cấu hình cần có đủ thông tin để nhóm vận hành hiểu tác động và sửa đúng chỗ. Severity của rule không nên là tiêu chí duy nhất; cần xét exposure, dữ liệu, quyền, môi trường và khả năng khai thác.

Finding nên bao gồm:

- Resource/file/path và dòng hoặc thuộc tính liên quan.
- Rule ID, scanner và phiên bản rule set.
- Mức độ và lý do xếp hạng.
- Môi trường, account/project, cluster/namespace và owner.
- Exposure (public/private), dữ liệu và quyền liên quan.
- Hướng khắc phục và bằng chứng xác nhận.
- Commit, build run, image digest hoặc resource ID.
- Trạng thái: open, triaged, fixed, accepted/exception hoặc false positive.

Ưu tiên cao cho cấu hình public resource nhạy cảm, credential/identity quá quyền, privileged container trên node dùng chung, storage public chứa dữ liệu nhạy cảm và đường truy cập metadata/control plane. Một cấu hình dev cô lập có thể có mức ưu tiên thấp hơn production, nhưng vẫn cần owner và thời hạn xử lý.

## 20. Xử lý false positive và ngoại lệ

Scanner có thể hiểu sai context hoặc không biết một cấu hình được bảo vệ bởi lớp khác. Ví dụ, một security group mở port có thể chỉ nhận traffic từ load balancer đã giới hạn; một volume có thể không cần encryption do loại dữ liệu và policy riêng; một container cần ghi filesystem tạm nhưng có thể dùng emptyDir thay vì root filesystem writable.

Không xóa finding hoặc tắt rule toàn cục chỉ vì một trường hợp ngoại lệ. Quy trình nên:

1. Xác minh resource, environment và cấu hình thực tế.
2. Xác định rule có đúng với provider/runtime version không.
3. Kiểm tra lớp kiểm soát bù và bằng chứng enforcement.
4. Ghi lý do, phạm vi resource, owner, approver và thời hạn.
5. Suppress đúng finding/resource/version, không dùng wildcard rộng.
6. Rà soát lại khi resource, môi trường hoặc baseline thay đổi.

Ngoại lệ cho production cần người có thẩm quyền phù hợp và thời hạn rõ. Khi ngoại lệ hết hạn, gate phải đánh giá lại. Không dùng ngoại lệ cho một resource để tự động áp dụng cho toàn bộ module hoặc cluster.

## 21. Xử lý scanner lỗi hoặc dữ liệu không đầy đủ

Scanner có thể không đọc được module, không tải được provider schema, không truy cập registry hoặc không nhận diện được một loại resource. Trạng thái này không đồng nghĩa cấu hình an toàn.

Nên phân biệt:

- `PASS`: toàn bộ rule bắt buộc đã chạy và không phát hiện vi phạm theo policy.
- `FAIL`: có vi phạm vượt ngưỡng hoặc rule bắt buộc bị vi phạm.
- `WARN`: có finding cần theo dõi nhưng policy cho phép tiếp tục.
- `UNKNOWN`: scanner không hỗ trợ hoặc không đủ dữ liệu để kết luận.
- `ERROR`: scanner hoặc nguồn dữ liệu gặp lỗi vận hành.
- `EXEMPT`: finding được miễn theo ngoại lệ còn hiệu lực và có audit.

Với release production, policy thường cần fail-closed đối với các kiểm tra bắt buộc. Nếu cho phép chế độ suy giảm, phải giới hạn thời gian, tạo audit record và yêu cầu đánh giá bù trước khi deploy. Không dùng `continue-on-error` hoặc bỏ qua exit code mà không lưu trạng thái unknown/error riêng.

## 22. Kiểm tra cấu hình runtime sau khi triển khai

Một số sai lệch chỉ xuất hiện khi workload được admission mutation, service mesh injection, secret injection hoặc controller cập nhật. Vì vậy, cần kiểm tra cấu hình sau khi apply và khi workload đang chạy.

Kiểm tra hậu triển khai có thể gồm:

- Pod spec thực tế sau admission mutation.
- Image digest runtime đã kéo.
- Effective service account và quyền RBAC.
- Volume mount, secret projection và filesystem permission.
- NetworkPolicy và kết nối thực tế.
- Container capabilities, UID, seccomp và privileged state.
- Cloud IAM role, instance profile hoặc workload identity thực tế.
- Load balancer, ingress, firewall và public exposure.
- Logging, audit và monitoring đang hoạt động.

Kết quả cần gắn với deployment revision và resource UID. Nếu controller tự thay đổi Pod spec, lưu cả desired manifest và effective state để so sánh. Không đưa secret value vào report; chỉ ghi reference, version hoặc trạng thái tồn tại khi cần.

## 23. Kiểm tra drift và thay đổi khẩn cấp

Hotfix trực tiếp trên cloud console hoặc cluster có thể giải quyết sự cố nhưng tạo drift khỏi IaC. Nếu không được ghi nhận và hợp nhất trở lại source of truth, lần apply tiếp theo có thể ghi đè thay đổi hoặc để cấu hình không được review tồn tại lâu dài.

Quy trình cho emergency change:

1. Ghi nhận người thực hiện, ticket, lý do và tài nguyên bị tác động.
2. Đánh giá thay đổi có mở rộng quyền, exposure hoặc làm yếu logging không.
3. Tạo bản cập nhật IaC/manifest tương ứng sau khi ổn định sự cố.
4. Chạy lại scanner và review diff.
5. Đối chiếu trạng thái thực tế với source of truth.
6. Đóng drift hoặc ghi ngoại lệ có thời hạn nếu chưa thể đồng bộ.

Không tự động rollback mọi drift mà không đánh giá tác động. Một thay đổi có thể là biện pháp giảm thiểu sự cố đang diễn ra. Tuy nhiên, thay đổi bảo mật không có owner và không được đưa vào quy trình quản lý sẽ tạo rủi ro lâu dài.

## 24. Liên kết kết quả cấu hình với artifact và deployment

Kết quả scan IaC mô tả cấu hình dự kiến của hạ tầng; image scan mô tả nội dung container; deployment scan mô tả manifest/environment. Để truy nguyên, cần lưu các định danh tương ứng:

- Repository, commit và workflow revision.
- IaC plan ID hoặc digest của rendered manifest.
- Container image digest và SBOM reference.
- Scanner version, policy version và thời điểm dữ liệu.
- Cloud account/project, region, cluster, namespace và resource ID.
- Deployment revision, release ID và approval reference.

Nếu image digest không đổi nhưng Kubernetes manifest thay đổi, cần đánh giá lại deployment policy. Nếu IaC commit không đổi nhưng tài nguyên cloud bị sửa ngoài luồng, drift scan cần tạo finding mới. Không gắn một kết quả pass chung cho cả release nếu nó chỉ kiểm tra một lớp.

## 25. Ví dụ pipeline kiểm tra IaC, image và manifest

Pseudocode sau minh họa các gate riêng biệt:

```yaml
stages:
  - validate
  - config_scan
  - build
  - image_scan
  - render_deploy
  - deploy_gate

jobs:
  validate_iac:
    stage: validate
    script:
      - terraform fmt -check -recursive
      - terraform validate

  scan_iac:
    stage: config_scan
    script:
      - run_iac_scanner --policy policy/iac/
      - run_policy_tests policy/iac/

  build_image:
    stage: build
    script:
      - build_image_with_approved_builder
      - push_to_staging_and_record_digest

  scan_image:
    stage: image_scan
    script:
      - scan_image_by_digest
      - create_sbom_and_scan_attestation

  render_manifest:
    stage: render_deploy
    script:
      - render_environment_values
      - validate_rendered_manifest
      - scan_rendered_manifest

  deploy_gate:
    stage: deploy_gate
    script:
      - verify_signature_provenance_and_digest
      - verify_environment_policy_and_approval
      - deploy_exact_digest
```

Đây là pseudocode, không phải cú pháp native của một CI provider. Các job cần truyền artifact/report qua cơ chế có integrity, không dùng workspace chia sẻ có thể ghi giữa job không tin cậy và job đặc quyền. `deploy_exact_digest` phải dùng digest đã xác minh, không resolve lại tag.

## 26. Bảo vệ công cụ scanner và policy repository

Scanner và rule set là thành phần của pipeline, do đó cũng cần được bảo vệ:

- Ghim phiên bản scanner hoặc kiểm soát cập nhật theo quy trình.
- Xác minh nguồn tải và checksum/chữ ký của scanner image/binary.
- Quản lý rule set và policy trong repository được bảo vệ.
- Review thay đổi làm giảm mức độ nghiêm ngặt hoặc thêm ngoại lệ.
- Không cho pull request không tin cậy sửa policy rồi dùng chính policy đó để pass.
- Tách quyền quản trị scanner, policy và deployment.
- Ghi tool version, rule version, policy version và feed timestamp.
- Kiểm thử rule với fixture hợp lệ/không hợp lệ trước khi áp dụng rộng.
- Bảo vệ report khỏi bị sửa sau khi job hoàn tất.

Một scanner lỗi thời có thể không nhận diện resource type mới hoặc rule mới. Cần theo dõi phiên bản và cập nhật định kỳ, đồng thời tránh cập nhật không kiểm soát làm thay đổi kết quả release bất ngờ. Thử nghiệm rule set mới trên môi trường canary trước khi áp dụng bắt buộc toàn hệ thống.

## 27. Chỉ số đo lường và cải tiến

Đo lường nên cho biết phạm vi bao phủ và tốc độ xử lý, không chỉ đếm số finding.

Chỉ số tham khảo:

- Tỷ lệ repository có IaC/Dockerfile/manifest được quét trong pull request.
- Tỷ lệ image phát hành được scan theo digest.
- Tỷ lệ workload production có security context và network policy đáp ứng baseline.
- Tỷ lệ cloud resource có audit logging, encryption và owner được xác định.
- Số finding nghiêm trọng theo exposure, môi trường và loại tài nguyên.
- Thời gian từ phát hiện đến khắc phục.
- Tỷ lệ ngoại lệ còn hiệu lực và tuổi trung bình của ngoại lệ.
- Tỷ lệ scanner run ở trạng thái pass so với unknown/error.
- Số drift bảo mật được phát hiện và thời gian xử lý.
- Tỷ lệ deployment có audit record liên kết image digest, manifest revision và policy version.

Không đặt mục tiêu giảm finding bằng cách tắt rule hoặc mở rộng suppression. Theo dõi tỷ lệ false positive, finding bị mở lại và ngoại lệ hết hạn sẽ giúp đánh giá chất lượng policy.

## 28. Checklist trước khi cho phép triển khai

Trước khi promote artifact hoặc áp dụng thay đổi hạ tầng, hãy xác nhận:

- [ ] IaC source đã được validate, quét và review diff tài nguyên.
- [ ] Terraform plan/rendered output được bảo vệ và kiểm tra theo đúng environment.
- [ ] IAM role, trust policy và service account tuân theo least privilege.
- [ ] Public exposure, security group, firewall và egress được phê duyệt.
- [ ] Storage, database, backup và snapshot có access/encryption/logging phù hợp.
- [ ] Dockerfile dùng base image được phê duyệt, ghim digest và không đưa secret vào layer.
- [ ] Image cuối đã được quét theo digest; package, secret và cấu hình được đánh giá.
- [ ] Container chạy non-root khi phù hợp, drop capabilities và không privileged ngoài ngoại lệ.
- [ ] Không mount host socket, hostPath hoặc host namespace ngoài allowlist.
- [ ] Kubernetes manifest/Helm chart đã được render và quét theo values của môi trường đích.
- [ ] RBAC, service account, NetworkPolicy, resource limits và probes đáp ứng baseline.
- [ ] Secret được cấp qua cơ chế phù hợp, không hardcode hoặc lưu trong artifact/log.
- [ ] Admission/deployment policy enforce đúng digest và security context.
- [ ] Runtime state đã được kiểm tra sau apply; drift và thay đổi ngoài luồng có owner.
- [ ] Scanner/policy/feed version và trạng thái pass/fail/unknown được lưu.
- [ ] Ngoại lệ có phạm vi, approver, biện pháp bù và thời hạn.
- [ ] Có audit record nối commit, image digest, resource ID và deployment revision.

## 29. Nguyên tắc áp dụng

Hãy kiểm tra cấu hình ở cả ba thời điểm: IaC và manifest trước khi áp dụng, image sau khi build, và môi trường thực tế trước/sau deployment. Dùng baseline theo loại workload, policy as code và scanner phù hợp với từng lớp; render template bằng đúng values của môi trường đích; kiểm tra IAM, network, storage, secret, runtime security context và drift.

Gắn finding với commit, image digest, resource ID và deployment revision để biết cấu hình nào tạo ra rủi ro và đang ảnh hưởng môi trường nào. Xử lý rõ trạng thái pass, fail, warn, unknown và exception; bảo vệ scanner, rule set và policy khỏi thay đổi từ job không tin cậy. Chỉ cho phép publication/deployment khi các gate bắt buộc đạt hoặc có ngoại lệ hợp lệ, đồng thời tiếp tục kiểm tra runtime để phát hiện drift sau khi hệ thống đi vào hoạt động.
