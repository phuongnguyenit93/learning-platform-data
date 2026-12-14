# Promotion giữ nguyên danh tính gói thay vì dựng lại tùy môi trường

Pipeline CI/CD thường triển khai cùng một ứng dụng qua nhiều môi trường: kiểm thử, staging, pre-production và production. Một cách làm rủi ro là chạy build lại ở từng môi trường, truyền tên branch hoặc version rồi tạo ra một package mới cho mỗi lần triển khai. Dù mã nguồn có vẻ giống nhau, các lần build có thể nhận dependency khác, dùng toolchain khác, lấy biến môi trường khác hoặc chạy script khác. Kết quả là artifact đã được kiểm tra ở staging có thể không phải artifact thực sự được đưa vào production.

Promotion giải quyết vấn đề này bằng cách xây dựng artifact một lần trong quy trình tin cậy, gắn định danh bất biến cho nội dung, sau đó chuyển chính artifact đó qua các giai đoạn. Mỗi môi trường nhận cùng package identity và digest; các quyết định phê duyệt, cấu hình triển khai và trạng thái kiểm tra được ghi nhận riêng cho từng lần promotion. Việc thay đổi cấu hình môi trường được thực hiện bên ngoài artifact, thông qua cấu hình runtime hoặc deployment configuration có phiên bản và kiểm soát riêng.

Danh tính gói phải được giữ xuyên suốt quá trình promotion. Với OCI image, digest của manifest hoặc image index giúp xác định chính xác nội dung được tiêu thụ; với package khác, dùng tọa độ package/version cùng checksum hoặc digest được registry hỗ trợ. Tag như latest, stable hoặc production có thể di chuyển, nên không đủ để chứng minh hai môi trường đang dùng cùng một artifact.

Bài học này hướng dẫn thiết kế promotion giữ nguyên danh tính gói thay vì dựng lại tùy môi trường. Nội dung bao gồm build once/promote many, định danh package, provenance và chữ ký, cấu hình tách khỏi artifact, registry copy semantics, security gate, deployment record, rollback và kiểm thử tính toàn vẹn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao rebuild ở từng môi trường làm suy yếu khả năng chứng minh artifact đã được kiểm tra.
- Xác định package identity bằng tọa độ, version, digest, manifest và metadata liên quan.
- Thiết kế quy trình build một lần và promote cùng artifact qua các môi trường.
- Phân biệt artifact bất biến với tag/alias có thể thay đổi.
- Giữ và xác minh provenance, signature, SBOM và attestation trong quá trình promotion.
- Tách cấu hình môi trường, secret và deployment parameter khỏi binary/package được phát hành.
- Xử lý khác biệt registry, manifest conversion và referrer khi copy artifact.
- Ghi nhận approval, promotion event, deployment digest và rollback để kiểm toán.
- Kiểm thử rằng artifact ở staging và production có cùng danh tính nội dung.

## 1. Vì sao không nên dựng lại package cho từng môi trường

### Rebuild tạo ra một đầu vào mới

Một build mới có thể tạo ra nội dung khác ngay cả khi source revision không đổi. Nguyên nhân có thể gồm:

- Dependency range được resolve lại và nhận phiên bản mới.
- Registry hoặc mirror trả về package khác.
- Base image, compiler, SDK hoặc build plugin đã thay đổi.
- Build script sử dụng thời gian, random value hoặc dữ liệu bên ngoài.
- Biến môi trường hoặc build argument khác giữa staging và production.
- Cache có nội dung khác hoặc được tạo bởi job khác trust tier.
- Công cụ ký, đóng gói hoặc chuẩn hóa archive tạo output khác.
- Build lấy thêm source hoặc submodule từ branch mutable.

Nếu staging được kiểm tra với digest A nhưng production được build lại thành digest B, kết quả scan và approval của A không chứng minh an toàn cho B. Cùng source commit chỉ là một phần của bằng chứng; nó không chứng minh hai artifact có cùng bytes hoặc cùng manifest.

### Build once, promote many

Mô hình khuyến nghị:

1. Build artifact từ source revision đã được chấp nhận trong runner có trust phù hợp.
2. Khóa dependency và toolchain; tạo artifact bất biến.
3. Tính digest và tạo provenance/SBOM/signature gắn với artifact đó.
4. Đưa artifact vào repository candidate hoặc release-candidate.
5. Quét và kiểm tra policy trên đúng digest.
6. Promote chính digest đó qua staging và các môi trường tiếp theo.
7. Mỗi môi trường áp dụng cấu hình triển khai riêng, có version và approval.
8. Deploy đúng digest đã được promote và ghi lại kết quả.

Mỗi lần promotion là một sự kiện có kiểm toán. Promotion có thể thêm metadata hoặc attestation về việc artifact đã qua gate nào, nhưng không được âm thầm thay đổi nội dung package.

### Khi nào cần build lại

Rebuild có thể cần thiết khi source, dependency, toolchain hoặc build definition thay đổi; khi artifact bị lỗi hoặc có lỗ hổng; hoặc khi quy trình yêu cầu một biến thể thực sự khác. Khi đó, artifact mới phải được xem là một candidate mới: có digest mới, provenance mới, scan mới và approval mới.

Không gọi một lần rebuild là promotion. Nếu nội dung thay đổi, phải tạo một định danh artifact mới và chạy lại các gate liên quan. Việc gắn lại tag cũ không làm artifact mới trở thành artifact đã được phê duyệt trước đó.

## 2. Định nghĩa package identity

### Identity gồm tọa độ và nội dung

Tên package hoặc version đơn lẻ không luôn xác định duy nhất bytes. Một định danh đáng tin cậy cần kết hợp thông tin phù hợp với hệ sinh thái:

| Thành phần | Vai trò |
|---|---|
| Ecosystem/type | OCI image, npm, Maven, NuGet, Python wheel, binary bundle hoặc định dạng khác |
| Registry/repository | Nguồn lưu trữ artifact |
| Namespace/package name | Tọa độ logic của package |
| Version/tag | Nhãn phiên bản hoặc alias |
| Digest/checksum | Định danh nội dung bất biến |
| Manifest/index | Mô tả package, layer hoặc tập artifact con |
| Platform | OS/architecture/variant nếu package đa nền tảng |
| Provenance | Source, builder, workflow và tham số build |
| Signature/attestation | Bằng chứng xác thực và kiểm tra liên quan |

Với package manager truyền thống, version và checksum trong lockfile có thể xác định package. Với container image, digest của manifest hoặc image index thường là định danh được dùng trong pull/deploy. Hãy xác định chính xác digest nào được đo: digest của manifest, index, config hay layer có ý nghĩa khác nhau.

### Digest là căn cứ triển khai

Tag có thể thay đổi theo thời gian. Một tag như 1.4, stable hoặc production có thể được cập nhật để trỏ đến digest mới. Vì vậy:

- Dùng digest khi promote và deploy.
- Ghi lại tag như metadata hỗ trợ tìm kiếm, không dùng nó làm bằng chứng duy nhất.
- Xác minh digest sau khi tải từ repository đích.
- Gắn deployment record với digest thực tế mà runtime đã nhận.
- Nếu dùng multi-platform image index, ghi digest index và platform manifest được runtime chọn khi cần điều tra.

Không suy ra nội dung giống nhau chỉ vì hai registry hiển thị cùng tên và tag. Cần so sánh digest theo đúng định dạng và canonicalization của registry.

### Artifact đa nền tảng

Một image index có thể tham chiếu nhiều manifest cho kiến trúc khác nhau. Promotion phải giữ nguyên index và các manifest con, hoặc chứng minh rõ ràng việc chuyển đổi đã giữ nguyên nội dung từng platform. Nếu deploy trên amd64 và arm64, xác minh runtime chọn đúng manifest con từ index đã được phê duyệt.

Nếu registry đích không hỗ trợ một platform hoặc media type, không tự động build lại tại môi trường đích. Tạo biến thể platform như một artifact riêng trong pipeline build tin cậy, ghi provenance riêng và đưa qua cùng security gate trước khi promote.

## 3. Thiết kế quy trình build một lần

### Khóa các đầu vào build

Để artifact có thể được tái lập và xác minh:

- Pin source revision, submodule và generated source.
- Dùng lockfile hoặc dependency constraint bất biến.
- Pin base image, compiler, SDK, build plugin và action/tool.
- Ghi nhận build arguments có ảnh hưởng đến output.
- Giới hạn network access của build; dùng dependency proxy đã kiểm soát.
- Không lấy script hoặc tool từ URL mutable trong lúc build.
- Tách secret khỏi build output và không đưa credential vào image layer.
- Ghi lại builder identity, workflow run ID và thời điểm build.

Build hermetic hoặc gần hermetic giúp giảm phụ thuộc vào trạng thái bên ngoài. Nếu build cần truy cập mạng, ghi lại nguồn dependency và digest thực tế đã sử dụng.

### Tạo candidate duy nhất

Build job nên tạo artifact candidate với định danh riêng, ví dụ commit ID cộng build run ID. Sau khi tạo:

1. Tính digest từ artifact cuối cùng.
2. Tạo SBOM cho đúng digest.
3. Tạo provenance mô tả source, builder, workflow và tham số.
4. Ký artifact hoặc attestation theo trust policy.
5. Upload vào repository candidate có quyền ghi giới hạn.
6. Đọc lại artifact theo digest và xác minh nội dung sau upload.

Không tạo một candidate riêng cho staging rồi một candidate khác cho production. Các môi trường phải tham chiếu cùng digest đã được xác minh.

### Không để cấu hình môi trường làm thay đổi package

Các giá trị như URL dịch vụ, feature flag, endpoint, tên cluster và mức log nên được cấp lúc deploy hoặc runtime khi kiến trúc cho phép. Không nhúng production secret hoặc endpoint riêng vào binary trong bước build.

Nếu ứng dụng cần config file đóng gói, hãy phân biệt config bất biến thuộc sản phẩm với config triển khai theo môi trường. Config triển khai cần được version hóa, review và kiểm soát độc lập; nó không được làm thay đổi digest artifact đã được promotion.

## 4. Tách artifact khỏi cấu hình môi trường

### Cấu hình runtime và deployment configuration

Mỗi môi trường có thể cần:

- Endpoint của API/database/message broker.
- Secret reference hoặc workload identity binding.
- Resource request/limit và autoscaling policy.
- Feature flag, logging level và telemetry destination.
- Network policy, ingress/egress và certificate reference.
- Replica count, rollout strategy và health check.
- Chính sách backup, retention hoặc data migration.

Các giá trị này thuộc deployment configuration hoặc secret manager, không nên khiến package ứng dụng phải build lại.

Ví dụ manifest triển khai có thể tham chiếu image bằng digest, còn endpoint và replica count được cấu hình ở deployment layer:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
          env:
            - name: SERVICE_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: service-a-runtime
                  key: endpoint
```

Đây là ví dụ cấu trúc minh họa; schema và cách quản lý secret phụ thuộc nền tảng. Secret nên được tham chiếu từ secret manager hoặc workload identity, không ghi trực tiếp vào manifest trong repository.

### Version hóa cấu hình riêng

Để biết một deployment đã dùng cấu hình nào, ghi nhận:

- Repository và commit của deployment configuration.
- Version hoặc digest của config bundle.
- Secret reference/version nếu hệ thống hỗ trợ, không ghi giá trị secret.
- Environment và approval record.
- Artifact digest được triển khai.
- Deployment run ID và thời điểm.

Cùng một application digest có thể được triển khai với cấu hình khác nhau ở staging và production. Điều đó không làm thay đổi package identity, nhưng cần được kiểm soát và kiểm toán như một thay đổi triển khai riêng.

### Tránh build-time environment branching

Các pattern như `if ENV=production then compile ...` hoặc thay endpoint vào binary khi đóng gói làm cho artifact khác nhau giữa môi trường. Nếu có yêu cầu compile-time feature hoặc platform-specific output, hãy coi mỗi biến thể là artifact riêng và xác định rõ lý do, nguồn, digest, provenance và gate. Không tuyên bố các biến thể đó là cùng một package identity.

## 5. Promotion qua các repository và môi trường

### Candidate, staging và release repository

Một registry có thể chia repository theo trạng thái:

| Vùng | Mục đích | Quyền ghi điển hình |
|---|---|---|
| Candidate | Lưu artifact vừa build, chờ kiểm tra | Trusted build publisher |
| Verified/staging | Lưu artifact đã qua scan, chờ triển khai staging | Promotion service |
| Release | Lưu artifact đủ điều kiện triển khai production | Release promotion principal |
| Retained/archive | Giữ artifact phục vụ rollback và audit | Retention service hoặc admin được phê duyệt |

Tách repository giúp tạo ranh giới quyền khi registry không hỗ trợ action scope đủ chi tiết. Tuy nhiên, tên repository không tự bảo đảm policy; cần cấu hình ACL, token và network access tương ứng.

### Copy, retag và promote

Các thao tác thường gặp có semantics khác nhau:

- **Retag:** tạo hoặc cập nhật tag trỏ đến cùng manifest/digest. Nội dung có thể giữ nguyên nhưng tag mutable có thể bị di chuyển.
- **Copy/replicate:** chuyển manifest và blob sang repository hoặc registry khác. Cần xác minh digest sau copy.
- **Promote:** chuyển artifact sang trạng thái hoặc repository có trust cao hơn sau khi policy/approval đạt.
- **Rebuild:** tạo artifact mới từ source/build inputs; digest có thể khác và cần kiểm tra lại.

Không dùng từ promote cho một thao tác rebuild. Trong audit record, lưu loại thao tác thực tế và digest trước/sau.

### Promotion phải bảo toàn digest

Khi copy giữa repository:

1. Xác minh source artifact theo digest.
2. Copy manifest và toàn bộ blob/layer cần thiết.
3. Xác minh registry đích đã lưu đủ nội dung.
4. Đọc lại digest từ repository đích.
5. So sánh digest với source digest.
6. Xác minh signature, provenance, SBOM và attestation được truy xuất tại đích.
7. Ghi promotion record với principal, source/destination, digest, approval và thời gian.

Nếu digest thay đổi do registry chuyển media type, serialize lại manifest hoặc biến đổi nội dung, dừng promotion tự động. Điều tra nguyên nhân và xác định đây là artifact mới hay biểu diễn tương đương được chuẩn hóa theo một quy tắc có thể kiểm chứng. Không coi hai digest khác nhau là giống nhau chỉ vì tên/tag trùng.

## 6. Giữ signature, provenance, SBOM và attestation

### Chữ ký gắn với nội dung cụ thể

Chữ ký artifact hoặc attestation thường gắn với digest. Nếu digest không đổi, chữ ký có thể tiếp tục xác minh nội dung sau promotion, miễn là hệ thống xác minh tìm được chữ ký và trust policy vẫn hợp lệ. Nếu digest thay đổi, chữ ký cũ không xác thực nội dung mới.

Một số registry lưu signature/referrer trong namespace hoặc repository cụ thể. Copy image không đảm bảo signature và attestation tự động được copy. Cần kiểm tra:

- Signature có được chuyển cùng artifact không?
- Referrer hoặc artifact liên quan có được replicate không?
- Trust root và signer identity có được chấp nhận ở repository đích không?
- Policy có kiểm tra source repository và builder không?
- SBOM có tham chiếu đúng subject digest không?
- Attestation có bị mất do registry không hỗ trợ media type không?

Nếu registry đích không giữ referrer, sao chép attestation bằng quy trình được kiểm soát và xác minh subject digest. Không tự tạo lại bằng chứng như thể nó được tạo trong build ban đầu; promotion event phải được ghi thành attestation riêng nếu cần bổ sung thông tin.

### Provenance mô tả nguồn tạo artifact

Provenance nên xác định:

- Source repository và immutable revision.
- Builder identity và build platform.
- Workflow/run ID và definition đã thực thi.
- Dependency và materials quan trọng.
- Build parameters ảnh hưởng đến output.
- Artifact subject digest.
- Thời điểm và trạng thái build.

Promotion không thay đổi source hoặc builder provenance ban đầu. Có thể tạo thêm promotion attestation ghi nhận artifact được chuyển qua môi trường nào, bởi principal nào, sau gate/approval nào. Giữ hai loại bằng chứng riêng để không nhầm quá trình tạo với quá trình phân phối.

### SBOM phải khớp artifact được promote

SBOM cần tham chiếu digest của artifact mà nó mô tả. Khi promote cùng digest, SBOM vẫn mô tả cùng nội dung, nhưng phải bảo đảm file SBOM và liên kết subject được lưu trữ/di chuyển đầy đủ. Nếu package được biến đổi, đóng gói lại hoặc thay layer, tạo SBOM mới và kiểm tra lại.

Không chỉ copy một file SBOM có tên giống package. Xác minh subject digest, format, producer identity và nguồn lưu trữ.

## 7. Security gate trước mỗi lần promotion

### Gate xác minh nội dung và bằng chứng

Trước khi nâng artifact sang trust tier tiếp theo, kiểm tra:

- Digest candidate khớp digest đã được build ghi nhận.
- Provenance hợp lệ và source revision được chấp nhận.
- Builder/workflow nằm trong allowlist.
- Signature hợp lệ theo trust root.
- SBOM tồn tại và subject digest khớp.
- Vulnerability, malware, license và policy scan đạt ngưỡng.
- Required review/approval đã hoàn tất.
- Artifact không bị quarantine hoặc thu hồi.
- Version/tag không bị thay đổi ngoài policy.
- Artifact đích sau copy có digest giống artifact nguồn.

Gate phải đánh giá đúng artifact sẽ được deploy. Nếu scan chạy trên tag rồi tag bị di chuyển trước deploy, cần xác minh lại digest.

### Gate khác nhau theo môi trường

Staging có thể cho phép candidate sau các scan tự động. Production có thể yêu cầu thêm approval, thời gian chờ, change record, kiểm tra provenance nghiêm ngặt hoặc xác nhận rollout. Các gate có thể khác nhau, nhưng artifact identity vẫn giữ nguyên.

| Giai đoạn | Kiểm tra tối thiểu | Điều kiện chuyển tiếp |
|---|---|---|
| Candidate | Digest, build provenance, SBOM, vulnerability scan | Candidate đạt policy |
| Staging | Digest sau copy, smoke/integration test, config review | Test đạt, không có drift artifact |
| Pre-production | Regression, performance, operational readiness | Approval theo release policy |
| Production | Provenance/signature, approval/change record, digest pin | Promote/deploy được phê duyệt |

Kết quả kiểm thử môi trường không sửa artifact. Nếu kiểm thử phát hiện lỗi cần sửa code hoặc binary, tạo build candidate mới và chạy lại gate.

### Approval phải gắn với digest

Approval chỉ có giá trị cho nội dung được xem xét. Ghi digest, source revision, environment, policy version và approver trong approval record. Nếu digest thay đổi sau approval, yêu cầu gate và approval mới theo policy.

Không phê duyệt một tag mutable mà không ghi digest thực tế tại thời điểm phê duyệt.

## 8. Phân quyền promotion và deployment

### Tách build publisher, promoter và deployer

Mỗi principal có nhiệm vụ riêng:

- Build publisher: tạo candidate và upload vào candidate repository.
- Scanner: đọc candidate, ghi kết quả kiểm tra.
- Promotion service: copy/promote digest đã qua gate.
- Approver: quyết định chuyển sang environment tiếp theo.
- Deploy job: đọc digest được phê duyệt và triển khai.
- Registry administrator: quản trị policy, retention và principal ngoài workflow ứng dụng.

Build publisher không nên tự cấp quyền promote sang production. Deploy job không cần quyền push hoặc overwrite. Promotion service không nên có quyền xóa artifact release nếu chỉ cần copy.

### Credential theo môi trường

Dùng workload identity hoặc token ngắn hạn với scope rõ ràng. Production promotion/deploy identity cần điều kiện như repository/workflow được bảo vệ, ref hợp lệ, environment approval và audience chính xác.

Không lưu credential production trong candidate job hoặc staging runner dùng chung. Cấp credential sát thời điểm promotion/deploy và thu hồi khi job kết thúc.

### Approval độc lập

Với production, người phê duyệt không nên là cùng principal đã tạo candidate hoặc có thể thay đổi nội dung artifact. Tách người/role phê duyệt với service account thực hiện promotion để tạo separation of duties.

Approval có thể do policy engine tự động cho các trường hợp đáp ứng điều kiện, nhưng policy version, kết quả và lý do phải được ghi lại.

## 9. Deployment record và khả năng rollback

### Ghi lại chính xác những gì đã được triển khai

Mỗi deployment record cần liên kết:

- Service và environment.
- Artifact package coordinate và digest.
- Platform/manifest digest nếu có.
- Source revision, build run và provenance reference.
- SBOM, signature và scan result reference.
- Deployment configuration revision/digest.
- Secret reference/version hoặc identity binding, không lưu secret value.
- Approval/change record.
- Promotion event ID và deploy run ID.
- Thời điểm, principal và trạng thái rollout.

Record này cho phép trả lời artifact nào đang chạy, được tạo từ source nào, đã qua gate nào và cấu hình triển khai nào được dùng.

### Rollback bằng digest đã biết

Rollback nên chọn digest trước đó đã được xác minh và còn được giữ trong registry. Không rebuild từ tag cũ hoặc branch cũ rồi giả định nội dung sẽ giống phiên bản trước.

- Lưu digest của các release đã triển khai.
- Giữ artifact và signature/provenance theo retention.
- Kiểm tra compatibility của database/schema và config khi rollback.
- Ghi deployment event mới tham chiếu digest rollback.
- Giữ audit trail liên kết release hiện tại và bản quay lại.

Nếu artifact cũ bị thu hồi do lỗ hổng hoặc compromise, không tự động rollback về nó. Dùng quy trình incident để chọn phiên bản an toàn.

### Rollback config độc lập

Vì config được tách khỏi artifact, có thể cần rollback application digest và deployment config theo hai phiên bản tương thích. Ghi cả hai trong record và kiểm tra dependency giữa chúng. Không thay đổi config trực tiếp ngoài GitOps hoặc hệ thống có audit.

## 10. Ví dụ: promote cùng image digest từ candidate đến production

Giả sử service A build container image từ commit đã hợp nhất. Pipeline tạo candidate, scan và triển khai qua staging rồi production.

Quy trình:

1. Trusted build job tạo image một lần và push vào candidate/service-a.
2. Pipeline ghi digest image index/manifest và xác minh digest sau upload.
3. Build job tạo provenance, SBOM và signature tham chiếu digest đó.
4. Scanner đọc image theo digest, lưu kết quả scan gắn với cùng digest.
5. Release gate kiểm tra source, builder, signature, SBOM, vulnerability policy và approval.
6. Promotion service copy manifest và layer sang repository staging.
7. Promotion service đọc lại digest ở staging; nếu khác source digest thì dừng.
8. Staging deploy job dùng chính digest đó và áp dụng staging config riêng.
9. Smoke/integration test chạy trên deployment; kết quả được gắn với digest.
10. Production approval tham chiếu cùng digest và deployment config revision đã review.
11. Promotion service đưa cùng digest sang release repository; xác minh signature/referrer và digest.
12. Production deploy job pull image bằng digest, không dùng tag mutable.
13. Deployment record lưu digest, provenance, SBOM, config revision, approval và run ID.

Ví dụ tham chiếu image:

```yaml
image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
```

Tag như v2.7.1 có thể được gắn để thuận tiện tìm kiếm, nhưng deployment manifest vẫn pin digest. Nếu staging và production cùng tham chiếu digest đó, có bằng chứng rằng cùng nội dung image được triển khai ở cả hai môi trường.

Mô hình luồng:

```mermaid
flowchart TD
    SRC["Source revision được chấp nhận"] --> BUILD["Build một lần"]
    BUILD --> CAND["Candidate artifact + digest"]
    CAND --> EVID["Provenance + SBOM + signature"]
    CAND --> SCAN["Scan đúng digest"]
    EVID --> GATE{"Security gate"}
    SCAN --> GATE
    GATE -->|Đạt| PROMOTE1["Promote cùng digest"]
    GATE -->|Không đạt| HOLD["Quarantine / sửa và build candidate mới"]
    PROMOTE1 --> STAGE["Staging deploy + config staging"]
    STAGE --> TEST["Smoke/integration test"]
    TEST --> APPROVAL{"Production approval"}
    APPROVAL -->|Đạt| PROMOTE2["Promote cùng digest"]
    APPROVAL -->|Không đạt| HOLD
    PROMOTE2 --> PROD["Production deploy + config production"]
    PROD --> RECORD["Deployment record"]
```

Nếu phải sửa artifact sau khi staging test, tạo candidate mới từ source đã cập nhật và lặp lại scan/promotion. Không patch trực tiếp package trong registry rồi tiếp tục dùng approval cũ.

## 11. Kiểm thử promotion giữ nguyên danh tính

Kiểm thử trên repository và môi trường staging trước khi áp dụng production.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Candidate được promote sang staging | Digest đích bằng digest nguồn |
| Candidate được promote sang production | Digest đích bằng digest đã được gate/approval |
| Registry đích tự thay đổi manifest/media type | Promotion dừng hoặc yêu cầu quy trình chuyển đổi có kiểm chứng |
| Tag bị di chuyển sau scan | Gate/deploy phát hiện digest không khớp |
| Provenance subject digest không khớp artifact | Từ chối promotion |
| Signature không xác minh được ở repository đích | Dừng promotion hoặc chuyển referrer theo policy |
| SBOM tham chiếu digest khác | Gate từ chối |
| Staging và production dùng config khác nhau | Cho phép nếu config được version hóa và phê duyệt riêng |
| Job cố rebuild trong production | Policy từ chối; chỉ cho deploy digest đã duyệt |
| Approval gắn với digest cũ nhưng candidate đã đổi | Yêu cầu approval mới |
| Multi-platform index thiếu manifest con | Promotion thất bại hoặc artifact được coi là không đầy đủ |
| Rollback chọn digest cũ đã lưu | Deploy đúng digest cũ và ghi deployment event mới |
| Artifact bị quarantine/revoked | Không thể promote hoặc deploy |
| Deploy job cố push/overwrite artifact | Registry từ chối |

### Tiêu chí chấp nhận

- Artifact được build một lần từ source revision và dependency đã pin.
- Digest được ghi nhận sau build và xác minh sau upload.
- Mọi môi trường tham chiếu cùng artifact digest khi không có biến thể được khai báo.
- Tag mutable không được dùng làm định danh triển khai duy nhất.
- Provenance, signature, SBOM và attestation tham chiếu đúng subject digest.
- Copy/promote giữ nguyên digest hoặc dừng khi có biến đổi không được phê duyệt.
- Cấu hình môi trường và secret được quản lý riêng với artifact.
- Security gate và approval gắn với digest cụ thể.
- Build, promotion và deployment dùng principal/credential tách biệt.
- Deployment record liên kết digest, config revision, approval và run ID.
- Rollback sử dụng artifact đã lưu và xác minh, không rebuild từ tag cũ.
- Các bài kiểm thử digest, signature, SBOM, config và permission đều đạt.

## 12. Giám sát và ứng phó khi danh tính artifact bị thay đổi

### Tín hiệu cần theo dõi

Cảnh báo khi:

- Cùng version/tag cho ra digest khác giữa hai lần truy cập.
- Artifact ở staging và production có digest khác nhau ngoài policy.
- Registry copy làm mất signature/referrer hoặc SBOM.
- Candidate bị thay sau khi scan hoặc approval.
- Deploy job tham chiếu tag mutable thay vì digest.
- Có build mới chạy trong bước promotion/deployment.
- Approval không gắn với digest được triển khai.
- Artifact bị xóa hoặc quarantine trong lúc đang được promote.
- Deployment record thiếu source, provenance hoặc config revision.

### Ứng phó

Khi phát hiện digest thay đổi hoặc promotion không đúng:

1. Dừng promotion/deployment tiếp theo.
2. Ghi nhận digest nguồn, digest đích, tag, repository và thời điểm.
3. Xác định bước nào đã biến đổi artifact: build, copy, retag, manifest conversion hay deploy.
4. Quarantine artifact đích nếu không chứng minh được tính toàn vẹn.
5. Thu hồi credential của principal có thể đã thay đổi package.
6. Xác định môi trường và consumer đã tải digest sai.
7. Kiểm tra signature, provenance, SBOM và scan record liên quan.
8. Promote lại artifact đã xác minh từ candidate/release store tin cậy.
9. Nếu nội dung thực sự thay đổi, tạo artifact identity mới, chạy lại gate và approval.
10. Cập nhật deployment record và thông báo owner của các môi trường bị ảnh hưởng.

Không chỉ sửa tag để trỏ lại digest cũ rồi coi sự cố đã kết thúc. Cần xác định consumer nào đã tải nội dung trong khoảng thời gian tag bị thay đổi.

## 13. Checklist review promotion

- [ ] Build một lần từ source revision và dependency đã pin.
- [ ] Artifact candidate có digest bất biến được ghi nhận.
- [ ] Provenance, SBOM và signature gắn với đúng digest.
- [ ] Candidate được scan trước khi promote.
- [ ] Promotion copy/replicate giữ nguyên manifest và digest.
- [ ] Signature/referrer/attestation được xác minh tại repository đích.
- [ ] Tag mutable chỉ là alias; deployment pin digest.
- [ ] Config môi trường, secret và deployment parameters được quản lý riêng.
- [ ] Mỗi môi trường có approval/gate riêng nhưng cùng tham chiếu artifact identity.
- [ ] Build publisher, promotion service, approver và deployer có quyền riêng.
- [ ] Production approval tham chiếu digest và config revision cụ thể.
- [ ] Deployment record ghi artifact digest, source, evidence, config và principal.
- [ ] Rollback chọn digest đã lưu và xác minh, không rebuild từ tag cũ.
- [ ] Có cảnh báo khi digest, signature, provenance hoặc SBOM không khớp.
- [ ] Đã kiểm thử multi-platform manifest, registry copy và trường hợp tag bị di chuyển.
- [ ] Có quy trình quarantine và xử lý khi artifact identity bị thay đổi.

Promotion giữ nguyên danh tính gói giúp kết quả kiểm tra gắn với đúng nội dung được triển khai. Khi pipeline build một lần, xác định artifact bằng digest, bảo toàn provenance/signature/SBOM, tách config môi trường và ghi approval theo từng promotion event, staging và production có thể sử dụng cùng một package identity với lịch sử kiểm toán rõ ràng. Nếu nội dung phải thay đổi, pipeline tạo candidate mới và chạy lại các gate thay vì kế thừa sự phê duyệt của artifact cũ.
