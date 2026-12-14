# Đối chiếu gói công bố với gói thực sự được triển khai

Trong module **DEVSECOPS_PIPELINE_SECURITY**, việc publish một package hoặc container image thành công không chứng minh production đang chạy đúng nội dung đã được công bố. Một tag có thể bị di chuyển, registry mirror có thể trả về nội dung khác, deployment manifest có thể tham chiếu nhầm version, admission controller có thể biến đổi workload và runtime có thể resolve một image digest khác với digest mà pipeline đã kiểm tra.

Để bảo vệ chuỗi phát hành, cần nối liền ba trạng thái: **artifact được build và công bố**, **artifact được yêu cầu triển khai**, và **artifact thực tế đang được cài đặt hoặc chạy**. Việc đối chiếu phải dựa trên định danh nội dung bất biến, thường là digest, cùng bằng chứng chữ ký, provenance, release record và deployment/runtime record. Tên package, version hoặc tag giúp tìm artifact; chúng không đủ để chứng minh bytes thực tế đang chạy.

Mục tiêu của bài học là xây dựng quy trình xác minh xuyên suốt từ registry đến runtime, phát hiện sai lệch trước và sau triển khai, đồng thời lưu bằng chứng để điều tra và kiểm toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt package được công bố, package được yêu cầu triển khai và package thực tế được cài đặt/chạy.
- Liên kết release record, digest, chữ ký, provenance và deployment record.
- Xác minh artifact sau khi tải từ registry, mirror hoặc cache.
- Đối chiếu image digest trong manifest với image được runtime resolve và thực thi.
- Xử lý khác biệt giữa OCI index digest và platform-specific manifest digest.
- Phát hiện drift do tag mutable, manifest mutation, sidecar injection, rollout cũ hoặc thay đổi ngoài pipeline.
- Thiết kế admission policy, runtime inventory, reconciliation và audit.
- Ứng phó khi artifact triển khai không khớp artifact đã công bố hoặc phê duyệt.

## 1. Ba trạng thái cần đối chiếu

Một chuỗi triển khai có ít nhất ba trạng thái riêng. Nếu chỉ kiểm tra một trạng thái, tổ chức có thể bỏ sót việc artifact bị thay thế giữa các bước.

| Trạng thái | Ý nghĩa | Bằng chứng tiêu biểu |
|---|---|---|
| Published artifact | Nội dung đã được build, ký, kiểm tra và đưa vào registry/release store | Package/version, registry, digest, chữ ký, provenance, SBOM, scan result và approval record. |
| Deployment intent | Nội dung mà pipeline hoặc người vận hành yêu cầu môi trường đích triển khai | Deployment manifest, Helm release, GitOps commit, release request, image reference và digest dự kiến. |
| Deployed artifact | Nội dung thực tế được node/runtime tải, cài đặt và chạy | Runtime image ID/digest, package inventory, file hash, pod/container identity, deployment revision và thời điểm quan sát. |

Các trạng thái phải liên kết được với nhau. Ví dụ, release record phê duyệt image digest A; deployment intent phải yêu cầu digest A; runtime evidence phải chứng minh workload đang chạy digest tương ứng với A. Nếu bất kỳ bước nào chỉ ghi tag `stable`, không thể kết luận nội dung giống nhau nếu không resolve và kiểm tra digest ở từng điểm.

### Vì sao tên và version chưa đủ?

Tên `service-api:3.1.0` có thể được dùng trong nhiều registry, namespace hoặc môi trường. Tag có thể bị thay đổi; package version có thể bị ghi đè nếu registry cho phép; URL có thể phục vụ bytes khác theo thời gian. Hai artifact có cùng tên/version nhưng digest khác là hai nội dung khác nhau.

Do đó, mọi quyết định phê duyệt và deployment nên tham chiếu digest của artifact cụ thể. Tên và version vẫn được lưu để dễ đọc, nhưng digest là khóa đối chiếu nội dung.

## 2. Thiết lập nguồn sự thật cho release

Trước khi đối chiếu runtime, cần có một release record đáng tin cậy. Record này được tạo sau khi build và kiểm tra, lưu trong hệ thống có quyền ghi được kiểm soát và liên kết với artifact digest.

Một release record nên có:

- Tên artifact, loại package, version và registry/repository.
- Digest của artifact đã công bố; với OCI image, ghi rõ digest của image index và/hoặc manifest theo platform.
- Source repository, commit SHA và release/tag reference.
- Builder identity, workflow/run ID và thời điểm build.
- Provenance/attestation và kết quả xác minh signer.
- SBOM, vulnerability/license scan và policy version.
- Approval identity, thời điểm và environment được phép sử dụng.
- Trạng thái artifact: approved, deprecated, quarantined, revoked hoặc blocked.
- Các ràng buộc triển khai như platform, architecture hoặc cấu hình tương thích.

Không dùng một bảng release có thể sửa tùy ý mà không có audit. Nếu digest, trạng thái approval hoặc metadata phát hành thay đổi, cần ghi lại actor, thời điểm, giá trị cũ/mới và lý do. Release record phải được bảo vệ độc lập với runner tạo artifact.

### Liên kết artifact với bằng chứng

Chữ ký, provenance, SBOM và scan result cần tham chiếu đúng subject digest. Một báo cáo scan chỉ ghi tên package hoặc tag không đủ để chứng minh nó áp dụng cho bytes hiện tại. Nếu artifact được chuyển đổi sau scan, cần tính digest mới và thực hiện các bước kiểm tra phù hợp trên nội dung đích.

## 3. Đối chiếu ngay sau khi publish

Bước publish có thể gặp lỗi upload một phần, registry proxy, replication delay hoặc nhầm repository. Sau khi upload, pipeline cần đọc lại artifact từ registry đích và xác minh digest thay vì chỉ tin exit code của lệnh push.

Quy trình:

1. Tính digest của artifact cục bộ đã qua security gate.
2. Publish artifact vào repository staging/release theo quyền phù hợp.
3. Resolve reference ở registry đích và lấy digest do registry trả về.
4. Tải hoặc đọc lại nội dung từ registry theo digest.
5. So sánh digest nguồn và digest đích nếu thao tác không thay đổi bytes.
6. Xác minh chữ ký, provenance, SBOM và approval references còn truy cập được.
7. Ghi publish record với registry, digest, identity và run ID.
8. Chỉ đánh dấu publish hoàn tất khi digest và bằng chứng đều đạt policy.

Nếu registry thực hiện chuyển đổi manifest/media type hoặc đóng gói lại, digest có thể khác. Khi đó không được coi là mismatch vô hại hoặc tự bỏ qua; cần ghi rõ phép chuyển đổi, digest nguồn/đích, công cụ thực hiện và bằng chứng mới cho nội dung được lưu. Security gate phải áp dụng với digest mà consumer sẽ thực sự lấy.

### Kiểm tra digest file package

Với archive hoặc binary, tính hash trước và sau khi tải từ registry:

```bash
sha256sum dist/service-api.tar.gz
sha256sum downloaded/service-api.tar.gz
```

Hai giá trị phải khớp nếu registry lưu nguyên bytes. Nếu không khớp, dừng promotion và điều tra. Không cập nhật digest tham chiếu theo file vừa tải chỉ để cho phép pipeline tiếp tục.

## 4. Triển khai bằng digest đã được phê duyệt

Deployment manifest nên sử dụng digest bất biến thay vì chỉ dùng tag. Điều này giúp cố định nội dung mà scheduler hoặc runtime cần lấy.

Ví dụ OCI image:

```text
registry.example.internal/team/service-api:3.1.0
registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

Tag có thể giữ lại trong release metadata, nhưng workload nên tham chiếu digest. Nếu công cụ triển khai chỉ nhận tag, pipeline cần resolve tag thành digest trước, ghi digest vào deployment record và xác minh lại sau khi môi trường nhận cấu hình.

### GitOps và manifest generation

Với GitOps, commit trong repository cấu hình là deployment intent. Cần ghi commit SHA của cấu hình, image digest được khai báo và phiên bản controller/renderer. Nếu Helm, Kustomize hoặc template tạo manifest cuối cùng, lưu hoặc truy vấn output sau render để biết image reference thực tế.

Không chỉ review file values hoặc template đầu vào. Một chart có thể tạo nhiều workload, init container hoặc sidecar; overlay môi trường có thể thay image; mutating admission webhook có thể thêm hoặc sửa container. Đối chiếu cần dựa trên cấu hình cuối cùng đã được API server chấp nhận và trạng thái runtime.

## 5. Xác minh artifact tại admission và trước khi chạy

Admission control tạo một điểm thực thi policy ngay trước khi workload được chấp nhận. Đây là lớp quan trọng vì không phải mọi deployment đều nhất thiết đi qua cùng pipeline CI/CD.

Policy có thể yêu cầu:

- Image phải đến từ registry/repository được phép.
- Image reference phải dùng digest hoặc được resolve và khóa theo digest.
- Chữ ký phải hợp lệ và signer identity nằm trong allowlist.
- Provenance subject phải khớp digest; source repository, commit và builder đáp ứng policy.
- Artifact phải có approval còn hiệu lực cho đúng service/environment.
- SBOM/scan evidence phải gắn với cùng digest và đạt ngưỡng bảo mật.
- Artifact không ở trạng thái revoked, quarantined hoặc blocked.
- Init container, sidecar, ephemeral container và container mới đều phải tuân cùng policy.
- Nếu verifier hoặc policy service không khả dụng, xử lý theo fail-closed policy cho workload nhạy cảm.

Admission policy cần được bảo vệ độc lập. Chỉ người có thẩm quyền mới được thay policy hoặc tắt webhook; mọi quyết định allow/deny và exception cần được audit. Một policy chỉ kiểm tra image chính nhưng bỏ qua init container hoặc sidecar có thể để lại đường đưa mã chưa xác minh vào pod.

### Admission không chứng minh runtime vẫn giữ nguyên

Admission kiểm tra cấu hình tại thời điểm workload được chấp nhận. Sau đó, node có thể tải image, restart container, controller tạo revision mới hoặc một thao tác quản trị thay đổi workload. Vì vậy, cần thêm bước xác minh runtime và reconciliation liên tục.

## 6. Đối chiếu image thực tế trong Kubernetes

Trong Kubernetes, trường `spec.containers[].image` thể hiện image reference trong PodSpec. Trường `status.containerStatuses[].imageID` do runtime báo cáo có thể cung cấp định danh image đã resolve. Cần dùng dữ liệu runtime và registry để xác minh chính xác; cách biểu diễn `imageID` có thể khác theo container runtime và phiên bản nền tảng.

Các trường cần thu thập:

- Namespace, workload, Pod UID và node.
- Container name, loại container (regular/init/ephemeral) và image reference trong spec.
- Image ID/digest do runtime báo cáo.
- Container ID, restart count và thời điểm bắt đầu.
- ReplicaSet/StatefulSet/DaemonSet revision hoặc owner reference.
- Node OS, architecture và runtime version.
- Deployment manifest/config commit và release record tương ứng.

Ví dụ xem image reference và image ID:

```bash
kubectl get pods -n production \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.containers[*]}{"  spec: "}{.name}{"="}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{"  runtime: "}{.name}{"="}{.imageID}{"\n"}{end}{end}'
```

Đây là lệnh quan sát ban đầu. Cần mở rộng để kiểm tra `initContainers`, `ephemeralContainers`, trạng thái pod chưa ready và các container status tương ứng. Không phải mọi runtime đều biểu diễn `imageID` giống hệt reference registry; hãy xác minh ý nghĩa theo runtime đang dùng và đối chiếu với manifest/digest của registry.

### Đọc dữ liệu pod có cấu trúc

```bash
kubectl get pod <POD_NAME> -n production -o json
```

Trong output, so sánh `spec.containers[].image` với `status.containerStatuses[].imageID`. Đồng thời kiểm tra `spec.initContainers`, `status.initContainerStatuses` và các container được thêm trong quá trình vận hành. Ghi Pod UID và thời điểm quan sát để tránh nhầm một pod cũ đã bị thay thế.

Không chỉ kiểm tra một pod đại diện. Một Deployment có thể có nhiều replica ở node khác nhau hoặc rollout chưa hoàn tất; cần đối chiếu tất cả pod thuộc revision đang phục vụ traffic.

## 7. OCI index và digest theo kiến trúc

Một image đa kiến trúc có thể dùng OCI index/manifest list chứa nhiều manifest con, ví dụ linux/amd64 và linux/arm64. Deployment reference có thể trỏ tới digest của index, trong khi runtime trên từng node chọn manifest phù hợp với architecture.

Khi đối chiếu, ghi rõ:

- Index digest được release record phê duyệt.
- Platform/architecture của node.
- Manifest digest tương ứng với platform.
- Digest/layer mà runtime thực tế sử dụng theo cơ chế của nền tảng.
- Chữ ký, provenance, SBOM và scan evidence áp dụng cho index hay manifest con.

Nếu policy chỉ xác minh index digest, cần bảo đảm index và các manifest con được liên kết và bảo vệ theo cơ chế registry/signature đang dùng. Nếu policy xác minh từng manifest, phải kiểm tra manifest tương ứng với node. Không so sánh một platform-specific digest với index digest rồi kết luận có thay thế chỉ vì hai giá trị khác nhau; chúng là hai lớp định danh khác nhau trong OCI.

## 8. Đối chiếu package được cài trên máy ảo hoặc máy chủ

Không phải artifact nào cũng chạy dưới dạng container. Với VM hoặc server, package manager có thể cài package theo tên/version, hoặc agent triển khai có thể tải binary vào filesystem. Cần thu thập bằng chứng từ máy đích để xác định nội dung thực tế.

Với package hệ điều hành, ghi:

- Package name, version, architecture và repository source.
- Package manager transaction ID và thời điểm cài đặt.
- Checksum/signature hoặc package digest nếu có.
- Trạng thái package sau cài đặt và lịch sử upgrade/downgrade.
- Host identity, OS image/version và deployment run ID.

Với binary hoặc archive được triển khai trực tiếp, ghi:

- Đường dẫn cài đặt và file identity.
- SHA-256 digest của file thực tế trên host.
- Release digest và chữ ký/provenance tương ứng.
- Owner, permission, file modification time và package/build metadata cần thiết.
- Process/service đang chạy file nào, executable path và process start time.

Ví dụ trên Linux:

```bash
sha256sum /opt/service/bin/service-api
stat /opt/service/bin/service-api
```

Hash file xác định bytes tại thời điểm kiểm tra; `stat` cung cấp metadata file. Cần thu thập bằng agent hoặc cơ chế quản trị đáng tin cậy và gửi kết quả tới hệ thống audit độc lập. Không để tiến trình ứng dụng tự khai báo digest của chính nó làm bằng chứng duy nhất.

Nếu dùng package manager, cần xác minh repository và signature policy đã được cấu hình; version string đơn lẻ không chứng minh package bytes khớp release đã phê duyệt.

## 9. Đối chiếu package trong các nền tảng khác

Nguyên tắc digest và runtime evidence áp dụng cho nhiều loại workload:

| Loại triển khai | Bằng chứng thực tế cần thu thập | Điểm cần chú ý |
|---|---|---|
| OCI/Kubernetes | Pod spec, runtime image ID, node platform, container ID | Kiểm tra mọi container, revision và runtime resolution. |
| VM/server package | Package inventory, repository, version, package signature/digest | Đối chiếu transaction cài đặt và package bytes. |
| Binary/file release | File hash trên host, executable path, process metadata | File có thể bị thay sau khi deploy; kiểm tra định kỳ. |
| Helm release | Chart version/digest, rendered manifest, release revision | Chart có thể render image khác do values hoặc template. |
| Serverless/function | Function package/version, deployed code digest hoặc revision ID | Alias có thể trỏ sang version khác; kiểm tra resolved version đang nhận traffic. |
| Mobile/desktop distribution | Package hash, signing identity, store release/build ID | Store processing hoặc platform packaging có thể tạo artifact khác; cần xác định lớp digest được đối chiếu. |
| Static site/CDN | Release manifest, file digest, object version và CDN cache identity | Cache hoặc edge node có thể phục vụ bản cũ hoặc bản bị thay. |

Với dịch vụ serverless, alias như `prod` có thể trỏ sang function version khác; cần ghi version đã resolve và traffic routing. Với static site, kiểm tra manifest/file digest tại origin và các edge/cache cần thiết. Với mobile app, phân biệt package do pipeline ký với bản được store phân phối nếu store có bước xử lý lại.

## 10. Đối chiếu cấu hình triển khai riêng với artifact

Artifact bytes và cấu hình runtime là hai đối tượng khác nhau. Cùng một image digest có thể hoạt động khác nhau do environment variable, secret reference, mounted config, feature flag, command/args, resource limit hoặc network policy.

Deployment record nên ghi riêng:

- Artifact digest và release record.
- Deployment manifest/config commit.
- Helm values hoặc Kustomize overlay đã render.
- Environment variable không nhạy cảm và secret reference/version, không ghi secret value.
- Command, args, volume, mount, service account và security context.
- Feature flag/config version và external configuration reference.
- Admission mutation hoặc policy decision có liên quan.
- Environment, namespace, cluster/account và target identity.

Không gộp cấu hình vào kết luận rằng package đã được xác minh. Nếu artifact digest đúng nhưng cấu hình production bị thay đổi trái phép, đó là configuration drift cần phát hiện riêng. Ngược lại, cấu hình đúng không bù được việc image/package digest sai.

## 11. Sidecar, init container và mutation của nền tảng

Một workload có thể chạy nhiều thành phần ngoài container chính. Init container có thể tải dữ liệu hoặc thay đổi volume; sidecar có thể proxy traffic hoặc thu thập log; mutating webhook có thể thêm agent, volume hoặc thay image reference.

Đối chiếu cần bao gồm:

- Tất cả regular containers trong PodSpec.
- Init containers và image digest tương ứng.
- Ephemeral containers được thêm để debug.
- Sidecar được inject tự động bởi service mesh hoặc security agent.
- Image được thêm bởi operator/controller.
- Volume init/download job hoặc init script đưa binary vào shared volume.
- Admission mutation và policy result.

Mỗi thành phần cần có owner, mục đích, nguồn, digest, chữ ký/provenance và approval phù hợp. Không cho phép một sidecar được inject tự động bỏ qua policy chỉ vì nó không xuất hiện trong manifest nguồn ban đầu.

Khi so sánh desired state và actual state, cần biết trường nào được phép thay đổi do admission hoặc controller. Duy trì allowlist mutation có version và audit; mutation ngoài policy phải tạo cảnh báo hoặc bị từ chối.

## 12. Deployment record cần liên kết những gì?

Một deployment record tốt nối release artifact với target thực tế. Record có thể được tạo bởi deployment controller hoặc hệ thống CD và bổ sung bằng runtime observation.

Các trường đề xuất:

- Deployment ID, run ID, request ID và thời điểm bắt đầu/kết thúc.
- Artifact name/version, registry và digest được yêu cầu.
- Digest sau pull/runtime resolution, platform và architecture.
- Release record, approval, signature và provenance reference.
- Source commit, builder identity và workflow run.
- Deployment manifest/config commit và rendered configuration digest.
- Environment, cluster/account, namespace, service, workload revision và target identity.
- Actor/initiator, approver và deployment identity.
- Admission decision, policy version và mutation record.
- Pod/VM/function instance IDs, node/host identity và runtime state.
- Kết quả rollout, health check, traffic shift và rollback nếu có.
- Kết quả reconciliation sau deploy và mọi mismatch.

Không lưu raw secret hoặc token trong deployment record. Với credential, ghi role/reference/version cần thiết. Dữ liệu cần được bảo vệ khỏi sửa/xóa bởi workload đang triển khai và gửi tới kho audit độc lập.

## 13. Quy trình đối chiếu từ publish đến runtime

Một quy trình chuẩn có thể tổ chức thành các cổng kiểm tra liên tiếp:

1. **Build:** tạo artifact, tính digest, tạo SBOM/provenance và chữ ký.
2. **Publish:** upload vào registry; đọc lại digest ở đích và xác minh bằng chứng.
3. **Approve:** ghi quyết định gắn với digest, policy version và environment.
4. **Promote:** chuyển cùng artifact; xác minh digest ở repository đích.
5. **Deploy intent:** render manifest và xác nhận image/package reference đúng digest được duyệt.
6. **Admission:** xác minh registry, digest, signature, provenance, approval và trạng thái revoke.
7. **Runtime pull:** thu thập digest thực tế mà node/runtime resolve.
8. **Post-deploy verify:** so runtime evidence với release/deployment record và kiểm tra mọi replica.
9. **Reconcile:** định kỳ phát hiện pod/host/function mới, thay đổi ngoài pipeline và drift.
10. **Audit:** lưu bằng chứng xuyên suốt theo digest, deployment ID và target.

Nếu bất kỳ bước bắt buộc nào không thể xác minh, đánh dấu trạng thái unverifiable và dừng promotion/deploy theo policy. Không coi lỗi kết nối registry hoặc verifier là kết quả PASS.

## 14. Ví dụ luồng triển khai Kubernetes theo digest

Ví dụ dưới đây minh họa manifest khai báo digest được phê duyệt:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-api
  template:
    metadata:
      labels:
        app: service-api
    spec:
      containers:
        - name: service-api
          image: registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
```

`<APPROVED_DIGEST>` là placeholder, phải được thay bằng digest từ release record đã xác minh. Pipeline nên kiểm tra manifest sau render để chắc chắn không có overlay thay image. Admission policy tiếp tục xác minh chữ ký/provenance và approval. Sau rollout, hệ thống thu thập PodSpec và runtime image ID từ mọi replica để đối chiếu.

### Đọc trạng thái rollout

```bash
kubectl rollout status deployment/service-api -n production
kubectl get rs -n production -l app=service-api -o wide
kubectl get pods -n production -l app=service-api -o wide
```

Các lệnh giúp xem rollout và tập pod thuộc workload. Chúng chưa chứng minh runtime digest đúng; cần thu thập PodSpec, `imageID`, node platform và đối chiếu với release record. Đảm bảo selector chỉ lấy đúng workload và bao gồm mọi replica đang nhận traffic.

## 15. Xác minh package thực tế sau khi triển khai

Sau rollout, không dừng ở trạng thái “Deployment available”. Cần có bước kiểm tra nội dung thực tế.

### Với container

- Thu thập image reference trong PodSpec.
- Thu thập image ID/runtime digest từ từng container status.
- Xác định node architecture và digest platform-specific tương ứng.
- Đối chiếu với index/manifest digest đã được phê duyệt.
- Kiểm tra init container, sidecar và ephemeral container.
- Xác nhận pod thuộc workload revision mong muốn và đang nhận traffic.

### Với VM/server

- Thu thập package inventory hoặc file hash từ host.
- Đối chiếu version/digest với package đã tải và release record.
- Kiểm tra process đang chạy executable path nào.
- Kiểm tra file đã bị thay đổi sau cài đặt hay chưa.
- Ghi host identity và deployment transaction.

### Với serverless/function

- Lấy version/revision cụ thể mà alias hoặc traffic routing đã resolve.
- Đối chiếu package digest hoặc code hash với release record.
- Kiểm tra tỷ lệ traffic giữa các version trong canary/blue-green rollout.
- Ghi lại runtime configuration và deployment identity.

### Với static content

- Đối chiếu release manifest và digest của file ở origin.
- Kiểm tra object version và cache invalidation.
- Lấy mẫu từ CDN edge theo vùng cần thiết để phát hiện nội dung cũ hoặc khác.
- Ghi cache key, deployment revision và thời điểm xác minh.

## 16. Phát hiện drift sau khi triển khai

Một deployment có thể đúng tại thời điểm rollout nhưng bị thay đổi sau đó. Drift là khác biệt giữa trạng thái được phê duyệt và trạng thái đang tồn tại.

Các dạng drift:

- Tag được di chuyển và controller tạo pod mới từ digest khác.
- Người vận hành sửa image reference trực tiếp trong cluster.
- Replica mới được tạo từ template cũ hoặc image cache khác.
- Sidecar/init container không được phê duyệt được thêm vào.
- Binary trên VM bị thay sau khi cài đặt.
- Serverless alias được chuyển sang revision khác.
- Static file trong object storage hoặc CDN bị thay đổi.
- Admission webhook hoặc operator thay đổi workload ngoài policy.
- Deployment config/secret reference/feature flag thay đổi làm hành vi runtime khác release đã duyệt.

### Reconciliation liên tục

Định kỳ so sánh:

1. Release record đã phê duyệt.
2. Desired state trong GitOps/deployment system.
3. State được API server hoặc control plane chấp nhận.
4. Runtime inventory thực tế.

Mỗi khác biệt cần được phân loại: thay đổi hợp lệ đã có approval, mutation được policy cho phép, trạng thái tạm thời trong rollout hoặc drift trái phép. Không bỏ qua khác biệt chỉ vì service vẫn healthy.

Với workload nhạy cảm, nên xác minh lại digest khi container restart, node thay thế hoặc replica mới được tạo, không chỉ tại lần deploy đầu tiên. Đối với VM/server, dùng agent inventory hoặc file integrity monitoring theo lịch phù hợp.

## 17. TOCTOU và race condition trong quá trình triển khai

TOCTOU xuất hiện khi pipeline kiểm tra một digest nhưng deployment controller sau đó resolve một tag hoặc alias khác. Race condition cũng có thể xảy ra nếu tag được cập nhật trong lúc nhiều job promotion/deploy chạy đồng thời.

Biện pháp:

- Resolve tag thành digest một lần ở bước intake.
- Truyền digest bất biến qua scan, approval, promotion và deploy.
- Dùng release record làm đầu vào của deployment controller.
- Kiểm tra digest tại destination sau replication và sau pull.
- Không để deployment job tự resolve `latest`, `stable` hoặc version tag mutable.
- Dùng lock/concurrency control cho promotion cùng release nếu nền tảng cần.
- Invalidate approval nếu digest, signer, provenance hoặc policy-relevant metadata thay đổi.
- Kiểm tra trạng thái revoke ngay trước deploy và tại admission nếu có thể.

Không dùng tên release làm khóa đồng bộ duy nhất. Hai job có thể cùng xử lý một version nhưng tham chiếu digest khác; cần khóa hoặc so sánh trên digest và release ID.

## 18. Kiểm soát rollout, canary và rollback

Canary và blue/green deployment có thể chạy nhiều version cùng lúc. Khi đó, cần biết digest nào đang phục vụ bao nhiêu traffic và có được phê duyệt cho giai đoạn rollout đó không.

Deployment record nên ghi:

- Digest cũ và mới.
- Revision/replica set/function version tương ứng.
- Tỷ lệ traffic theo digest/version.
- Thời điểm chuyển traffic và kết quả health check.
- Approval cho canary, mở rộng rollout và hoàn tất release.
- Digest được dùng khi rollback.

Rollback phải dùng artifact cũ đã được xác minh và còn được phép sử dụng. Không lấy lại tag cũ nếu tag có thể đã bị di chuyển. Nếu artifact cũ bị revoke do compromise hoặc lỗ hổng nghiêm trọng, không rollback mù quáng; cần chọn phiên bản an toàn khác và thực hiện quyết định incident/release có phê duyệt.

## 19. Xử lý khi package triển khai không khớp package công bố

Nếu digest thực tế khác digest được phê duyệt, coi đó là sự cố integrity cho đến khi giải thích được. Không chỉ sửa manifest để che mismatch.

1. **Ngăn mở rộng rollout:** dừng rollout, promotion hoặc tạo replica mới từ reference nghi vấn.
2. **Xác định khác biệt:** ghi digest published, digest approved, digest trong deployment intent và digest runtime.
3. **Bảo toàn bằng chứng:** lưu release record, manifest/rendered output, admission log, registry audit, runtime status và deployment ID.
4. **Cách ly:** ngăn artifact nghi vấn được pull tiếp; quarantine tag/package nếu cần nhưng giữ digest và bằng chứng phục vụ điều tra.
5. **Xác định phạm vi:** tìm mọi workload, host, region, replica và release đã dùng digest đó.
6. **Kiểm tra nguồn:** xác minh registry, mirror, cache, signer, provenance và quyền publisher.
7. **Đánh giá tác động:** xác định artifact có chứa mã chưa phê duyệt, secret exposure hoặc thay đổi cấu hình không.
8. **Thu hồi quyền:** rotate/revoke token hoặc identity có thể đã bị lạm dụng.
9. **Khôi phục:** triển khai digest đã xác minh bằng release mới hoặc rollback tới digest an toàn đã được kiểm tra.
10. **Khắc phục gốc:** sửa registry ACL, admission policy, pipeline reference, runtime reconciliation hoặc audit gap.

Nếu mismatch chỉ do cách runtime biểu diễn digest index/platform-specific, cần chứng minh quan hệ giữa hai digest theo OCI metadata và platform. Không được dùng giải thích này để bỏ qua một digest không thể liên kết với artifact đã phê duyệt.

## 20. Kiểm thử khả năng đối chiếu end-to-end

Các bài kiểm thử nên dùng artifact và registry thử nghiệm, không cố tình thay thế release production.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Tag đổi digest sau khi scan | Deploy vẫn dùng digest đã khóa hoặc bị từ chối khi reference không còn khớp. |
| Registry trả bytes khác sau publish | Digest mismatch làm publish/promotion thất bại. |
| Mirror trả image khác upstream | Verification thất bại, artifact bị quarantine. |
| Deployment manifest dùng tag mutable | Policy từ chối hoặc pipeline resolve và khóa digest trước deploy. |
| Runtime image ID khác release digest | Reconciliation cảnh báo/chặn rollout; có phân tích index/child manifest trước khi kết luận. |
| Một sidecar không có approval được inject | Admission từ chối hoặc yêu cầu policy exception được kiểm toán. |
| Replica cũ còn chạy trong rollout | Báo cáo rõ digest/revision và traffic; không đánh dấu hoàn tất khi chưa đạt điều kiện. |
| Binary trên VM bị thay sau cài đặt | File integrity check phát hiện hash khác release record. |
| Serverless alias trỏ sang version ngoài approval | Deployment policy phát hiện revision thực tế không khớp. |
| Artifact bị revoke sau khi đã deploy | Chặn deploy mới, cảnh báo workload đang chạy và kích hoạt quy trình đánh giá. |
| Admission service không khả dụng | Hành vi theo fail-closed policy; không âm thầm bỏ qua xác minh bắt buộc. |
| Rollback tham chiếu tag cũ đã di chuyển | Quy trình yêu cầu digest rollback đã xác minh. |

Kiểm thử cần xác nhận cả quyết định allow/deny và audit event. Với mọi mismatch, lưu digest mong đợi, digest quan sát được, thời điểm, nguồn dữ liệu và hành động xử lý.

## 21. Chỉ số và báo cáo đối chiếu

Các chỉ số sau giúp đánh giá mức độ kiểm soát từ registry tới runtime:

- Tỷ lệ deployment sử dụng digest bất biến thay vì tag mutable.
- Tỷ lệ artifact có release record, chữ ký và provenance được xác minh.
- Tỷ lệ publish có bước đọc lại và kiểm tra digest từ registry đích.
- Tỷ lệ workload có runtime image/package digest được thu thập.
- Số mismatch giữa published digest, deployment intent và runtime digest.
- Số workload có container/sidecar/init image không có approval.
- Thời gian từ phát hiện drift tới khi cách ly/khắc phục.
- Số deployment không có đầy đủ deployment record hoặc approver.
- Số lần registry overwrite, retag, delete hoặc replication mismatch.
- Tỷ lệ rollout/rollback có digest và revision được ghi nhận.

Không dùng tỷ lệ mismatch bằng 0 làm mục tiêu duy nhất nếu hệ thống không thu thập runtime evidence đầy đủ. Một báo cáo không có dữ liệu không chứng minh không có drift. Theo dõi cả coverage, độ mới và nguồn gốc của dữ liệu quan sát.

## 22. Mẫu hồ sơ đối chiếu release và runtime

```markdown
## Artifact deployment reconciliation

- Service / environment:
- Release ID:
- Artifact name / version:
- Registry / repository:
- Published digest:
- Approval reference / policy version:
- Signature / provenance verification:
- Source commit / builder identity:
- Deployment ID / config commit:
- Desired artifact digest:
- Admission decision / mutation record:
- Runtime target IDs (pods, hosts, functions):
- Observed runtime digest or package hash:
- Platform / architecture:
- Replica and traffic coverage:
- Match status: match / mismatch / unverifiable
- Evidence references and observation time:
- Exceptions / owner / expiry:
- Remediation or rollback decision:
```

Không đưa secret value hoặc token vào hồ sơ. Nếu chưa thu thập được runtime digest, đánh dấu `unverifiable` và chỉ ra nguồn dữ liệu còn thiếu; không ghi `match` dựa trên version label.

## 23. Checklist đối chiếu gói công bố với gói thực sự được triển khai

- [ ] Release record xác định artifact name/version, registry và digest bất biến.
- [ ] Chữ ký, provenance, SBOM và scan result tham chiếu đúng subject digest.
- [ ] Sau publish, pipeline đọc lại artifact từ registry đích và xác minh digest.
- [ ] Promotion truyền digest đã duyệt; sau replication/copy kiểm tra digest và bằng chứng ở destination.
- [ ] Deployment intent dùng digest, không chỉ dùng tag mutable hoặc alias.
- [ ] Rendered manifest/config được kiểm tra; image reference không bị overlay hoặc template thay đổi ngoài ý muốn.
- [ ] Admission policy xác minh registry, digest, signer, provenance, approval và trạng thái revoke.
- [ ] Policy áp dụng cho regular, init, sidecar và ephemeral containers cũng như artifact được inject.
- [ ] Runtime evidence được thu thập từ từng replica/node/host/function có liên quan.
- [ ] OCI index digest được đối chiếu đúng với platform-specific manifest/runtime digest.
- [ ] Package trên VM/server được kiểm tra version, source, package signature hoặc file hash.
- [ ] Deployment record liên kết release, digest, config commit, approver, target và runtime identity.
- [ ] Reconciliation định kỳ phát hiện tag movement, image drift, file modification và alias change.
- [ ] Rollout/canary/rollback ghi digest, revision và traffic distribution.
- [ ] Mismatch hoặc trạng thái unverifiable làm dừng promotion/deploy theo policy.
- [ ] Audit độc lập lưu publish, approval, promotion, admission, pull, runtime observation và remediation.
- [ ] Có kiểm thử tag replacement, registry mismatch, runtime drift, unauthorized sidecar và revoked artifact.

Nếu một mục chưa đạt, ghi rõ service/environment, artifact digest, target, nguồn bằng chứng thiếu hoặc sai lệch, owner và thời hạn khắc phục. Ưu tiên mismatch ở production, artifact có quyền cao và đường triển khai có thể bỏ qua admission hoặc release approval.

## Kết luận

Đối chiếu gói công bố với gói thực sự được triển khai cần liên kết release record, deployment intent và runtime evidence bằng digest bất biến. Hãy xác minh artifact sau publish và promotion, dùng digest trong manifest, áp dụng admission policy, thu thập image/package identity từ runtime và reconciliation định kỳ để phát hiện drift. Với OCI multi-architecture, phân biệt index digest và manifest digest theo platform; với VM, serverless hoặc static content, thu thập package hash/revision thực tế tương ứng. Khi mismatch hoặc thiếu bằng chứng, dừng promotion/deploy theo policy, bảo toàn audit và điều tra trước khi khôi phục. Quy trình này giúp chứng minh môi trường chạy đúng nội dung đã được kiểm tra và phê duyệt trong toàn bộ pipeline CI/CD.
