# Chuẩn bị artifact cũ, cấu hình tương thích và khả năng cấp phát lại

> **Chương:** Rollback và Roll-forward  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** bảo toàn release artifact đã biết tốt, phiên bản manifest và cấu hình tương thích; xác minh khả năng triển khai lại phiên bản cũ trên Kubernetes hoặc cloud; lựa chọn rollback hay roll-forward dựa trên code, schema, dữ liệu và mức độ có thể đảo ngược của thay đổi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đầy đủ những thành phần cần lưu để triển khai lại một release cũ.
2. Phân biệt artifact bất biến với tag, cấu hình runtime và secret được cấp lúc triển khai.
3. Gắn image digest, chart/manifest version, config version và migration version vào một release record.
4. Thiết kế retention và replication để artifact cũ còn truy cập được trong thời gian cần rollback.
5. Kiểm tra phiên bản ứng dụng cũ có tương thích với schema, event, API và dữ liệu hiện tại không.
6. Quản lý cấu hình và secret theo phiên bản mà không đưa credential vào artifact hoặc Git.
7. Thực hiện redeploy trên Kubernetes, Helm và GitOps với nguồn trạng thái có thẩm quyền.
8. Phân biệt khi nào rollback an toàn, khi nào cần roll-forward hoặc phục hồi dữ liệu.
9. Diễn tập khả năng cấp phát lại và đo thời gian phục hồi thực tế.

## 2. Vì sao phải chuẩn bị release cũ trước khi có sự cố?

Rollback chỉ khả thi khi đội vận hành có thể lấy lại đúng phiên bản đã biết tốt và khởi chạy nó trong điều kiện hiện tại. Việc giữ một dòng image tag cũ trong file YAML chưa đủ.

Khi một release mới gây lỗi, đội có thể cần khôi phục đồng thời nhiều thành phần:

- Binary/container image.
- Manifest, Helm chart hoặc package triển khai.
- Cấu hình runtime và schema cấu hình.
- Tham chiếu secret/certificate còn hợp lệ.
- Feature flag và routing policy.
- Migration version và điều kiện tương thích database.
- Sidecar, init container, plugin hoặc dependency runtime.
- Chính sách network, IAM/workload identity và resource profile.

Nếu image cũ đã bị registry garbage collection, chart cũ bị xóa, secret version đã bị thu hồi hoặc schema mới không còn tương thích, lệnh rollback có thể chạy nhưng dịch vụ vẫn không khôi phục.

**Khả năng cấp phát lại (redeployability)** là khả năng lấy đúng release bundle, tái tạo đúng cấu hình được phê duyệt, triển khai nó vào môi trường mục tiêu và xác minh dịch vụ hoạt động. Đây là năng lực cần được kiểm chứng định kỳ, không chỉ là giả định rằng artifact vẫn còn.

## 3. Phân biệt artifact, cấu hình và trạng thái runtime

Ba nhóm này liên quan nhưng có vòng đời khác nhau.

| Thành phần | Nội dung | Cách quản lý |
|---|---|---|
| Artifact | Image, binary, package, chart, manifest đã đóng gói | Bất biến, định danh bằng digest/version, lưu trong registry/repository |
| Configuration | Tham số môi trường, feature flag, routing, resource setting | Có version, schema, lịch sử thay đổi và quy tắc tương thích |
| Secret/credential | Password, token, private key, certificate private material | Secret manager, version/rotation, quyền truy cập và audit |
| Runtime state | Database, queue, cache, session, dữ liệu người dùng | Backup, replication, migration và recovery policy |
| Deployment record | Artifact/config/secret reference đã áp dụng ở từng môi trường | Release ledger/audit record |

Một image digest giống nhau không đảm bảo hai môi trường chạy giống nhau nếu ConfigMap, feature flag, secret, service endpoint hoặc policy khác nhau. Ngược lại, giữ config cũ không giúp ích nếu image cũ không còn tồn tại.

Không gộp secret vào image hoặc release bundle. Bundle chỉ nên chứa tên secret, secret version/reference và yêu cầu quyền truy cập. Giá trị bí mật được cấp từ secret manager lúc deploy.

## 4. Xây dựng release bundle có thể tái triển khai

Một release nên được mô tả bằng một manifest/record duy nhất để biết chính xác thành phần nào đã được phát hành.

### 4.1. Thành phần tối thiểu

| Thành phần | Thông tin nên lưu |
|---|---|
| Application image | Registry, repository, immutable digest, architecture |
| Source | Git commit, source repository, build ID |
| Build provenance | Builder, pipeline run, build parameters và chữ ký nếu có |
| Software inventory | SBOM, dependency versions, vulnerability scan result |
| Deployment package | Helm chart version/digest hoặc manifest package revision |
| Runtime config | Config bundle version, config schema version, checksum |
| Secret references | Secret manager path/version hoặc certificate reference; không lưu giá trị |
| Feature flags | Snapshot hoặc version/targeting rule tại thời điểm release |
| Database | Migration version, schema compatibility range |
| Event/API contract | OpenAPI/AsyncAPI/schema version và compatibility notes |
| Platform requirements | Kubernetes version, CRD/controller, runtime và policy cần thiết |
| Rollback metadata | Phiên bản trước, lệnh/runbook và các điều kiện dữ liệu |
| Validation | Smoke test, health gate và kết quả promotion |

Không phải mọi hệ thống đều cần một file duy nhất; có thể lưu release record trong artifact metadata hoặc deployment ledger. Điều quan trọng là có một ID bất biến nối các thành phần trên với lần phát hành thực tế.

### 4.2. Ví dụ release manifest

```yaml
apiVersion: delivery.example.com/v1
kind: ReleaseRecord
metadata:
  name: checkout-api-2026-11-30.4
spec:
  service: checkout-api
  releaseId: checkout-api-2026-11-30.4
  source:
    commit: 4c2f9a8
    buildId: ci-88421
  image:
    repository: registry.example.com/checkout-api
    digest: sha256:REPLACE_WITH_REAL_DIGEST
  deployment:
    chart: checkout-api
    chartVersion: 3.8.2
    manifestRevision: deploy-129
  config:
    bundleVersion: checkout-prod-v17
    schemaVersion: 4
    checksum: sha256:REPLACE_WITH_CONFIG_CHECKSUM
  secrets:
    - name: checkout-db
      version: "42"
    - name: payment-client
      version: "18"
  data:
    migrationVersion: 2026_11_29_02
    compatibleSchemaRange: "2026_11_20_01..2026_11_29_02"
  validation:
    smokeTest: passed
    promotionGate: passed
```

Đây là cấu trúc minh họa, không phải Kubernetes API resource có sẵn. Digest, commit, chart version và secret reference phải lấy từ lần build/deploy thực tế. Không dùng giá trị placeholder như một release record hợp lệ.

### 4.3. Dùng digest thay vì tag có thể thay đổi

Một image tag như stable hoặc v2 có thể bị push lại nếu registry policy cho phép. Cùng tên tag ở hai thời điểm có thể trỏ tới hai image khác nhau.

Ưu tiên tham chiếu image bằng digest:

```yaml
containers:
  - name: checkout-api
    image: registry.example.com/checkout-api@sha256:ACTUAL_IMMUTABLE_DIGEST
```

Tag vẫn hữu ích để con người đọc và tra cứu, nhưng digest xác định chính xác nội dung image. Lưu digest vào release record và triển khai bằng digest khi yêu cầu tái lập chính xác.

### 4.4. Bảo toàn provenance và tính toàn vẹn

Với release quan trọng, lưu thêm:

- Chữ ký artifact hoặc image.
- Build provenance/attestation.
- SBOM gắn với digest.
- Kết quả scan tại thời điểm build.
- Danh tính pipeline và quyền publish.
- Quy tắc xác minh chữ ký trước khi deploy.

Khi redeploy, kiểm tra artifact có đúng digest và nguồn phát hành được tin cậy. Không bỏ qua chính sách xác minh chỉ vì đang xử lý incident; dùng quy trình break-glass đã được phê duyệt nếu cần.

## 5. Retention: giữ artifact đủ lâu để rollback

Artifact cũ phải tồn tại lâu hơn thời gian có thể phát hiện lỗi và cần phục hồi. Retention quá ngắn có thể xóa đúng release cần dùng trong incident.

### 5.1. Xác định retention window

Cần tính đến:

- Thời gian quan sát sau deploy.
- Chu kỳ nghiệp vụ: ngày, tuần, tháng, kỳ thanh toán.
- Độ trễ phát hiện lỗi.
- Thời gian xử lý incident và phê duyệt.
- Cửa sổ rollback được cam kết.
- Quy định lưu trữ, audit và yêu cầu bảo mật.
- Thời gian cần để điều tra hoặc tái hiện lỗi.

Một lỗi tính toán chỉ xuất hiện khi chốt sổ cuối tháng có thể được phát hiện sau nhiều tuần. Nếu image và config của release trước bị xóa sau vài ngày, đội có thể không tái triển khai được phiên bản tốt.

Không áp dụng một số ngày retention cố định cho mọi service. Xác định retention theo criticality, chu kỳ nghiệp vụ và chính sách tổ chức.

### 5.2. Bảo vệ artifact khỏi garbage collection ngoài ý muốn

- Dùng repository hoặc retention rule riêng cho release production.
- Không để cleanup job xóa image đang được tham chiếu bởi release ledger.
- Pin digest của các release trong rollback window.
- Lưu chart/package/manifest cùng kỳ hạn với image.
- Bảo đảm quyền pull từ cluster và pipeline incident.
- Theo dõi dung lượng registry và cảnh báo trước khi retention policy xóa release cần giữ.

### 5.3. Replicate artifact tới vùng cần khôi phục

Với hệ thống đa vùng hoặc DR:

- Replicate image tới registry/region dự phòng.
- Replicate chart và package triển khai.
- Đồng bộ manifest và config bundle.
- Xác minh digest sau replication.
- Kiểm tra credential/quota và network path để pull image từ vùng dự phòng.
- Không phụ thuộc hoàn toàn vào registry nằm trong chính region đang gặp sự cố.

Có artifact ở registry chính nhưng không truy cập được trong incident vùng đó vẫn chưa đáp ứng khả năng redeploy.

### 5.4. Lưu artifact không đồng nghĩa giữ lại lỗ hổng

Release cũ có thể chứa dependency có CVE hoặc cấu hình không còn đạt policy bảo mật. Giữ artifact để rollback cần đi kèm:

- Scan lại theo dữ liệu vulnerability mới khi cần redeploy.
- Ghi nhận exception nếu phải dùng tạm.
- Giới hạn thời gian và phạm vi exposure.
- Ưu tiên roll-forward nếu release cũ có rủi ro bảo mật nghiêm trọng.
- Không tự động redeploy artifact cũ chỉ vì nó từng chạy tốt.

## 6. Quản lý cấu hình tương thích với phiên bản cũ

Cấu hình thường thay đổi độc lập với application image. Nếu release v1 cần biến môi trường PAYMENT_MODE nhưng config v2 đã xóa biến đó, rollback image về v1 có thể khiến ứng dụng khởi động lỗi.

### 6.1. Version hóa config bundle

Mỗi release nên tham chiếu tới một config version rõ ràng. Có thể lưu:

- Config bundle ID.
- Schema/version.
- Checksum.
- Environment/region.
- Ngày hiệu lực.
- Người thay đổi và approval.
- Phiên bản ứng dụng tương thích.

Không chỉ lưu config hiện tại. Cần biết config nào đã chạy cùng release nào và có thể tái áp dụng không.

### 6.2. Thiết kế thay đổi config theo hướng tương thích

Khi thay đổi config:

- Thêm field mới với default an toàn trước khi code mới phụ thuộc vào nó.
- Giữ field cũ trong mixed-version window.
- Tránh đổi tên/xóa key trong cùng release nếu phiên bản cũ vẫn có thể chạy.
- Nếu đổi kiểu dữ liệu, hỗ trợ cả kiểu cũ và mới qua giai đoạn chuyển tiếp.
- Validate config trước khi rollout.
- Tách config bắt buộc khỏi config tùy chọn và khai báo rõ default.
- Không để giá trị mặc định production âm thầm làm thay đổi nghiệp vụ.

Ví dụ, thay PAYMENT_MODE=legacy bằng PAYMENT_PROVIDER=stripe cần một giai đoạn code đọc cả hai key hoặc có adapter. Không xóa PAYMENT_MODE trước khi mọi instance cũ không còn dùng nó.

### 6.3. ConfigMap/Secret trong Kubernetes

Kubernetes ConfigMap và Secret có thể được tham chiếu theo tên trong Pod spec. Nếu ghi đè nội dung object hiện tại, Pod mới có thể nhận config mới trong khi Pod cũ vẫn đang chạy với dữ liệu đã mount hoặc environment cũ. Hành vi cập nhật phụ thuộc cách mount và ứng dụng reload.

Cách dễ kiểm soát hơn là dùng tên/version riêng cho bundle, ví dụ:

```yaml
envFrom:
  - configMapRef:
      name: checkout-config-v17
  - secretRef:
      name: checkout-secret-ref-v42
```

Tên Secret minh họa không có nghĩa giá trị secret nằm trong Git. Trong môi trường thật, có thể dùng External Secrets Operator, CSI Secret Store hoặc workload identity để lấy secret từ secret manager. Cần kiểm tra cách rotate và refresh của cơ chế đã chọn.

Khi rollback, cập nhật Pod template để tham chiếu config/secret version tương thích. Không sửa nội dung ConfigMap/Secret đang được nhiều release dùng chung nếu cần giữ khả năng tái lập.

### 6.4. Feature flags và routing policy

Feature flag có thể làm cùng một image hoạt động theo hai logic khác nhau. Release record nên lưu flag version hoặc snapshot các rule quan trọng:

- Flag name và variant.
- Default value.
- Targeting rule theo tenant/region/cohort.
- Thời điểm bật/tắt.
- Owner và approval.
- Tác động dữ liệu/side effect.

Khi rollback, có thể cần tắt feature flag trước hoặc đồng thời với việc quay image. Không giả định image cũ sẽ tự đảo ngược dữ liệu hoặc side effect do flag mới đã tạo.

## 7. Secret và certificate: tham chiếu có phiên bản, không đóng gói giá trị

Secret thường có vòng đời và chính sách rotation riêng. Một release cũ có thể không khởi động nếu credential đã bị thu hồi hoặc certificate hết hạn.

### 7.1. Ghi reference thay vì ghi secret

Release record có thể lưu:

- Secret manager path.
- Secret version ID.
- Certificate serial/reference.
- Identity/role cần có quyền đọc.
- Thời hạn và quy tắc rotation.

Không lưu password, API token, private key hoặc nội dung secret trong image, chart, manifest version control hay release record.

### 7.2. Tương thích khi rotate credential

Khi rotate database credential hoặc API key:

1. Cấp credential mới và cho phép cả credential cũ/mới hoạt động trong giai đoạn overlap nếu hệ thống hỗ trợ.
2. Cập nhật ứng dụng để dùng credential mới.
3. Xác minh mọi instance và worker đã chuyển.
4. Chờ rollback window hoặc xác nhận không còn release cũ cần credential cũ.
5. Thu hồi credential cũ theo policy.

Nếu thu hồi credential cũ ngay khi deploy v2, rollback v1 có thể thất bại dù image/config còn nguyên. Với credential bị lộ hoặc cần thu hồi khẩn cấp, bảo mật được ưu tiên; khi đó phải chuẩn bị config/adapter tương thích cho phiên bản cũ hoặc roll-forward.

### 7.3. Certificate và trust bundle

Cần giữ chain/trust configuration tương thích với phiên bản runtime cũ trong thời gian hỗ trợ. Certificate private key vẫn nằm trong secret manager. Khi redeploy, kiểm tra hostname, SAN, CA trust, expiration và quyền truy cập certificate.

## 8. Tương thích database và dữ liệu trong rollback window

Giữ được image cũ chưa đủ nếu database đã thay đổi theo cách phiên bản cũ không thể đọc hoặc ghi.

### 8.1. Expand-migrate-contract

Một quy trình migration an toàn thường gồm:

1. **Expand:** thêm cột/bảng/index mới nhưng giữ cấu trúc cũ.
2. **Deploy compatible code:** phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint.
4. **Switch reads/writes:** chuyển ứng dụng sang cấu trúc mới.
5. **Observe:** đối soát dữ liệu và giữ rollback window.
6. **Contract:** chỉ xóa cấu trúc cũ trong một release sau khi không còn consumer cần nó.

Không gộp expand và destructive contract vào một lần deploy nếu cần khả năng rollback code.

### 8.2. Compatibility matrix

Trước khi release, lập bảng phiên bản ứng dụng với schema:

| Application | Schema cũ | Schema mở rộng | Schema đã contract |
|---|---|---|---|
| v1 | Hỗ trợ | Hỗ trợ nếu thay đổi additive | Có thể không hỗ trợ |
| v2 | Có thể hỗ trợ trong giai đoạn chuyển tiếp | Hỗ trợ | Hỗ trợ |
| v3 | Không giả định | Theo migration contract | Hỗ trợ |

Đây là ma trận minh họa; phải điền theo migration thực tế. Không ghi compatible chỉ vì ứng dụng khởi động được. Kiểm tra query, write path, constraint, index, enum, stored procedure và data format.

### 8.3. Dữ liệu mới có thể làm rollback không an toàn

Sau khi v2 chạy, dữ liệu có thể đã được ghi theo semantics mới. Ví dụ:

- v2 ghi enum mới mà v1 không hiểu.
- v2 ghi JSON field với kiểu khác.
- v2 chuyển tiền sang đơn vị nhỏ hơn.
- v2 tạo event mới mà consumer v1 không parse được.
- v2 đã phát payment/refund/email không thể đảo ngược.

Rollback image không tự hoàn tác các side effect này. Cần xác định dữ liệu nào tương thích, cần adapter/translation hay phải roll-forward. Nếu dữ liệu đã bị thay đổi không thể đảo ngược, phục hồi từ backup có thể làm mất giao dịch hợp lệ phát sinh sau backup; chỉ thực hiện theo data recovery plan và RPO được phê duyệt.

### 8.4. Kiểm tra backward và forward compatibility

- **Backward compatibility:** code mới đọc được dữ liệu/schema cũ.
- **Forward compatibility:** code cũ có thể đọc/tiếp tục hoạt động với dữ liệu mới trong phạm vi đã định.
- **Mixed-version compatibility:** hai phiên bản cùng hoạt động trong thời gian Rolling Update.
- **Event compatibility:** producer/consumer cũ và mới xử lý được schema message trong cửa sổ chuyển tiếp.

Rollback thường cần backward/forward compatibility theo chiều cụ thể của thao tác. Hãy viết rõ phiên bản nào đọc/ghi được loại dữ liệu nào, không chỉ dùng từ tương thích chung chung.

## 9. Chuẩn bị artifact và config theo từng chiến lược triển khai

### 9.1. Recreate

Recreate dừng phiên bản cũ trước khi chạy phiên bản mới. Nếu phiên bản mới lỗi, cần khôi phục artifact/config cũ và khởi động lại. Vì không còn replica cũ phục vụ, thời gian pull image, tạo Pod, startup và smoke test ảnh hưởng trực tiếp tới downtime.

Chuẩn bị:

- Image digest và manifest/chart của release cũ.
- Config/secret reference tương thích.
- Image có sẵn trong registry vùng triển khai.
- Readiness/startup budget đã đo.
- Runbook redeploy cũ và kiểm tra nghiệp vụ sau phục hồi.

### 9.2. Rolling Update

Trong Rolling Update, v1 và v2 có thể cùng chạy. Vì vậy artifact/config/schema phải hỗ trợ mixed-version:

- Giữ config key cũ trong thời gian Pod v1 còn tồn tại.
- Không contract schema trước khi v1 không còn cần.
- Đảm bảo event/API contract tương thích.
- Lưu revision cũ và kiểm tra revisionHistoryLimit.
- Giữ capacity để v1 nhận lại traffic nếu rollback.

Kubernetes Deployment có thể lưu lịch sử Pod template, nhưng history không thay thế image registry retention, config history hoặc data compatibility.

### 9.3. Blue-Green

Blue và Green cùng tồn tại, nên cần lưu bundle riêng cho mỗi environment và đảm bảo dữ liệu dùng chung tương thích:

- Blue bundle vẫn có thể deploy/scale.
- Green bundle có digest và config version rõ.
- Global routing có thể chuyển về Blue.
- Hai phiên bản không xung đột với shared database hoặc background worker.
- Không xóa Blue trước khi hết rollback window và đã đối soát side effect.

### 9.4. Canary

Canary cần giữ cả Stable và Candidate trong lúc quan sát:

- Pin digest cho cả hai track.
- Config/feature flag tách theo track hoặc variant.
- Metric phân biệt release.
- Có thể giảm weight/abort và đưa traffic về Stable.
- Kiểm tra dữ liệu Candidate đã ghi có đọc được bởi Stable không.
- Theo dõi side effect đã phát sinh trong thời gian Canary.

Canary có blast radius nhỏ hơn nhưng không bảo đảm dữ liệu chỉ tác động trong nhóm Canary nếu database hoặc dependency dùng chung.

## 10. Quy trình chuẩn bị rollback trước khi phát hành

### Bước 1 — Đóng gói release

- Build image một lần và lưu bằng digest.
- Lưu chart/manifest package và deployment revision.
- Sinh SBOM/provenance nếu pipeline yêu cầu.
- Lưu config schema/version và secret references.
- Ghi migration/API/event compatibility.

### Bước 2 — Xác minh artifact còn truy cập

- Kiểm tra registry có digest cũ.
- Kiểm tra cluster/region có quyền pull.
- Kiểm tra chart/package repository có đúng version.
- Kiểm tra retention không xóa artifact đang trong rollback window.
- Xác minh digest sau replication nếu có nhiều region.

### Bước 3 — Xác minh cấu hình có thể khôi phục

- Tải được config bundle cũ.
- Secret manager còn version phù hợp hoặc có kế hoạch credential overlap.
- Feature flag/routing policy có thể trở về trạng thái an toàn.
- Config schema được phiên bản cũ hỗ trợ.
- Không có config bắt buộc đã bị xóa hoặc đổi tên.

### Bước 4 — Xác minh dữ liệu tương thích

- Code cũ đọc được schema hiện tại hay không?
- Migration có destructive change không?
- Event/queue có payload mới mà worker cũ không hiểu không?
- Có side effect không thể đảo ngược không?
- Có backup/restore/compensation plan và RPO/RTO phù hợp không?

### Bước 5 — Diễn tập redeploy

- Deploy bundle cũ vào staging hoặc môi trường rehearsal.
- Dùng config/secret reference tương đương production.
- Chạy smoke test và luồng nghiệp vụ đại diện.
- Đo thời gian từ quyết định tới khi service phục hồi.
- Thử tình huống image pull hoặc config fetch lỗi.
- Lưu kết quả và sửa runbook.

### Bước 6 — Phê duyệt release

Chỉ bắt đầu release khi owner biết:

- Release trước là gì và lấy ở đâu.
- Cấu hình nào tương thích.
- Điều kiện nào cho phép rollback.
- Điều kiện nào bắt buộc roll-forward.
- Ai có quyền quyết định và ai thực hiện.
- Thời gian dự kiến khôi phục và rủi ro dữ liệu còn lại.

## 11. Triển khai lại artifact cũ trên Kubernetes

### 11.1. Kiểm tra revision và image hiện tại

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl get deployment checkout-api -n production -o yaml
kubectl get pods -n production -l app=checkout-api -o wide
```

Các lệnh trên giúp xem Pod template và lịch sử Deployment. Cần xác nhận kube-context/namespace trước khi thao tác. Không phải mọi chi tiết config ngoài Pod template đều được lưu trong revision.

### 11.2. Redeploy bằng image digest đã biết

Có thể cập nhật Pod template về image digest cũ:

```bash
kubectl set image deployment/checkout-api \
  api=registry.example.com/checkout-api@sha256:KNOWN_GOOD_DIGEST \
  -n production

kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

Lệnh này chỉ thay image của container tên api. Nếu release cũ còn khác command, environment, volume, probe, service account, sidecar hoặc resource setting, phải khôi phục cả Pod template/manifest tương ứng. Không chỉ thay image rồi coi đó là rollback đầy đủ.

### 11.3. Rollout undo theo revision

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl rollout undo deployment/checkout-api -n production --to-revision=KNOWN_GOOD_REVISION
kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

rollout undo khôi phục Pod template của revision trong lịch sử Deployment. Nó không khôi phục ConfigMap/Secret đã bị ghi đè, database schema, feature flag, routing policy hay external dependency. Revision cần còn trong lịch sử; kiểm tra revisionHistoryLimit và image digest vẫn tồn tại.

### 11.4. GitOps

Nếu GitOps là nguồn trạng thái có thẩm quyền, thay đổi trực tiếp bằng kubectl có thể bị controller reconcile ngược lại. Quy trình phù hợp thường là:

1. Tạo revert commit hoặc chọn release manifest cũ đã được duyệt.
2. Cập nhật image digest, chart và config references về bundle cần khôi phục.
3. Review diff để bảo đảm không đưa config/secret không tương thích vào.
4. Merge theo quyền incident/break-glass.
5. Để GitOps reconcile.
6. Xác minh live state và smoke test.

Không sửa live cluster rồi quên cập nhật GitOps source; trạng thái mong muốn phải phản ánh quyết định rollback.

## 12. Helm và package release

Helm lưu release revisions và hỗ trợ rollback về revision trước:

```bash
helm history checkout-api -n production
helm rollback checkout-api KNOWN_GOOD_REVISION -n production --wait --timeout 10m
helm status checkout-api -n production
```

Cần bảo đảm chart revision và image digest mà revision đó tham chiếu vẫn tồn tại. Helm rollback khôi phục Kubernetes resources theo release revision; nó không tự đảo ngược database migration hoặc external side effect. Hook có thể chạy trong rollback và cần được kiểm tra trước.

Nếu chart cũ tham chiếu image bằng tag có thể thay đổi, revision cũ chưa chắc tái tạo đúng image. Dùng digest hoặc immutable tag và lưu package chart trong repository retention window.

## 13. Cấu hình cloud và hạ tầng đi kèm

Một release có thể phụ thuộc vào tài nguyên cloud ngoài Kubernetes:

- Load balancer listener/rule và target group.
- API gateway route/policy.
- IAM role/service account.
- Security group/network policy/firewall.
- DNS record và certificate.
- Queue/topic/subscription.
- Secret manager reference.
- Autoscaling policy và quota.
- Database parameter hoặc endpoint.

Cần lưu phiên bản IaC/module và deployment plan đã áp dụng. Khi rollback hạ tầng, kiểm tra state và dependency hiện tại; không áp dụng một plan cũ mù quáng nếu tài nguyên đã thay đổi hoặc có drift. Có thể cần một roll-forward infrastructure change thay vì quay lại state cũ.

Với cloud resource có tên hoặc ID thay đổi, release record cần ánh xạ environment/region và resource reference thực tế. Không giả định cấu hình ở region A có thể dùng nguyên trạng ở region B.

## 14. Rollback hay Roll-forward?

Rollback đưa ứng dụng/config về trạng thái trước đó. Roll-forward sửa lỗi bằng một release mới hơn. Lựa chọn phụ thuộc loại lỗi và khả năng đảo ngược.

| Tình huống | Hướng xử lý thường cân nhắc | Điều kiện |
|---|---|---|
| Regression logic, dữ liệu chưa thay đổi không tương thích | Rollback | Artifact/config cũ còn và schema hỗ trợ |
| Config sai, code cũ tương thích | Khôi phục config hoặc rollback | Secret/flag/reference cũ còn hợp lệ |
| Destructive schema migration đã chạy | Roll-forward hoặc migration phục hồi | Code cũ không đọc được schema mới |
| Dữ liệu mới đã tạo theo semantics mới | Roll-forward/adapter/compensation | Side effect không thể đảo ngược an toàn |
| Lỗi bảo mật trong artifact cũ | Roll-forward/hotfix | Không redeploy release có lỗ hổng nghiêm trọng |
| Region/cluster hỏng nhưng release không lỗi | Failover/redeploy cùng release ở vùng khác | Data plane, capacity và artifact sẵn sàng |
| Release và hạ tầng cùng lỗi | Phối hợp rollback/roll-forward và recovery | Xác định thứ tự dependency |

### 14.1. Khi rollback phù hợp

Rollback phù hợp khi:

- Nguyên nhân nằm ở release mới.
- Phiên bản trước đã biết tốt.
- Artifact và config cũ còn khả dụng.
- Schema/event/data vẫn tương thích với phiên bản cũ.
- Side effect có thể xử lý hoặc không phát sinh.
- Rollback nhanh hơn và ít rủi ro hơn roll-forward.

### 14.2. Khi roll-forward an toàn hơn

Roll-forward thường phù hợp khi:

- Database đã contract hoặc destructive migration không thể đảo ngược.
- Release mới đã ghi dữ liệu mà code cũ không hiểu.
- Artifact cũ có lỗ hổng hoặc dependency không còn được phép dùng.
- Rollback tạo thêm downtime hoặc làm mất dữ liệu mới.
- Một bản vá nhỏ có thể khôi phục dịch vụ mà không đảo ngược dữ liệu.

Roll-forward không có nghĩa tiếp tục promotion mù quáng. Cần giới hạn traffic, kiểm tra compatibility, triển khai bản sửa và xác minh kết quả.

### 14.3. Có thể rollback code nhưng giữ schema mới

Đây là cách phổ biến khi schema được thiết kế backward-compatible. Ví dụ v2 thêm cột nullable và v1 vẫn bỏ qua cột đó. Khi v2 lỗi, có thể rollback application về v1 nhưng giữ schema mở rộng.

Không chạy down migration tự động nếu nó có thể drop dữ liệu hoặc phá ứng dụng khác. Schema rollback là một quyết định riêng với application rollback.

## 15. Runbook: khôi phục release cũ khi Candidate gây lỗi

**Bối cảnh:** checkout-api v3 vừa được rollout bằng Rolling Update. Sau khi tăng traffic, error ratio và p95 tăng. Release v2 là phiên bản đã biết tốt. Database đã được thêm cột mới theo migration additive; v2 vẫn đọc/ghi được schema này.

### Giai đoạn 1 — Giữ blast radius

1. Dừng promotion hoặc tăng Canary weight.
2. Ghi release ID, image digest, config version và migration version.
3. So sánh metric v3 với Stable v2 theo endpoint/region.
4. Xác nhận lỗi thuộc release hay dependency dùng chung.
5. Giữ lại log/trace và deployment event phục vụ điều tra.

### Giai đoạn 2 — Xác minh release cũ

1. Tra release record của v2.
2. Xác nhận image digest và chart/manifest package còn trong registry.
3. Xác nhận config bundle v2 và secret references còn dùng được.
4. Kiểm tra certificate/credential chưa hết hạn hoặc bị thu hồi.
5. Xác nhận v2 tương thích schema hiện tại.
6. Kiểm tra capacity Stable đủ nhận traffic.

### Giai đoạn 3 — Khôi phục

1. Thực hiện rollback qua GitOps/Helm/Kubernetes theo nguồn trạng thái chuẩn.
2. Khôi phục đúng image digest và Pod template.
3. Khôi phục config/flag/routing cần thiết.
4. Chờ Pod startup/readiness và rollout hoàn tất.
5. Chạy smoke test qua Gateway.
6. Kiểm tra error ratio, latency và business invariant.

### Giai đoạn 4 — Hậu kiểm

- Đối soát dữ liệu do v3 ghi trong thời gian rollout.
- Kiểm tra queue/event do v3 phát và consumer xử lý.
- Xác định side effect đã hoàn tất và không thể đảo ngược.
- Giữ v3 artifact và release record để điều tra.
- Chỉ xóa hoặc contract thành phần cũ sau khi rollback window kết thúc và owner phê duyệt.

Nếu bước kiểm tra schema cho thấy v2 không đọc được dữ liệu mới, dừng application rollback và chọn roll-forward/adapter/data recovery theo runbook. Không ép rollback chỉ vì image cũ còn trong registry.

## 16. Diễn tập khả năng cấp phát lại

Một quy trình redeploy chỉ đáng tin khi đã thử trong điều kiện gần production.

### 16.1. Bài diễn tập tối thiểu

1. Chọn một release cũ trong rollback window.
2. Lấy release record và xác minh digest.
3. Tải image/chart/config bundle từ repository.
4. Lấy secret theo reference/version từ secret manager.
5. Deploy vào staging hoặc rehearsal environment.
6. Xác minh schema/contract tương thích.
7. Chạy health check và smoke test.
8. Kiểm tra metric và business workflow.
9. Đo thời gian từ quyết định tới service Ready và tới khi nghiệp vụ được xác nhận.
10. Xác minh artifact vẫn có thể pull từ region dự phòng nếu kịch bản DR yêu cầu.
11. Ghi lại bước thủ công, lỗi quyền hoặc dependency còn thiếu.
12. Cập nhật runbook và retention policy.

### 16.2. Đo các mốc phục hồi

Có thể tách thời gian:

```text
T_redeploy =
  T_decision
+ T_locate_artifact
+ T_restore_config
+ T_deploy
+ T_startup
+ T_smoke_test
+ T_traffic_restore
```

Đo cả thời gian tới Pod Ready và thời gian tới nghiệp vụ thực sự phục vụ được. Pod Ready không phải điểm kết thúc phục hồi nếu Gateway, authentication hoặc database còn lỗi.

### 16.3. Kiểm thử tình huống thiếu artifact

Không chỉ diễn tập happy path. Thử:

- Image digest không tồn tại.
- Registry vùng chính không truy cập được.
- Chart package bị xóa.
- Config version không còn.
- Secret đã rotate/revoke.
- Certificate hết hạn.
- Kubernetes CRD/controller không tương thích.
- Schema đã contract.
- Release cũ có CVE bị policy chặn.
- GitOps source không truy cập được.

Mỗi lỗi cần có cách phát hiện trước khi incident hoặc phương án thay thế đã được phê duyệt.

## 17. Bài thực hành: tạo release bundle có thể rollback

**Bối cảnh:** checkout-api có ba release gần nhất: v1, v2 và v3. v3 thêm field mới vào bảng order và thay đổi config payment provider. Trong rollout, v3 gây timeout ở một nhóm request. Đội cần xác định có thể quay về v2 không.

### Nhiệm vụ

1. Tạo release record cho v2 gồm image digest, source commit, chart, manifest revision và config version.
2. Xác định secret reference và certificate version mà v2 cần.
3. Kiểm tra v2 còn pull được từ registry production và registry vùng dự phòng.
4. Lập compatibility matrix giữa v2/v3 với schema trước và sau migration.
5. Xác định field mới có nullable/default và v2 có bỏ qua được không.
6. Kiểm tra v3 đã phát event hoặc side effect payment theo contract mới chưa.
7. Chọn rollback code, rollback config, giữ schema mở rộng hay roll-forward.
8. Viết lệnh redeploy v2 bằng digest và phương án GitOps/Helm tương ứng.
9. Chạy smoke test qua Gateway và xác nhận đúng version.
10. Đo thời gian khôi phục từ lúc quyết định tới khi business flow thành công.
11. Mô phỏng image v2 bị xóa khỏi registry và đề xuất biện pháp retention/replication.
12. Ghi exception nếu phải dùng artifact cũ có vulnerability hoặc secret version không còn hợp lệ.

### Mẫu release readiness record

| Hạng mục | v2 | Kiểm tra |
|---|---|---|
| Image digest | | Pull và verify digest |
| Source/build ID | | Provenance |
| Chart/manifest | | Package còn tồn tại |
| Config bundle/schema | | Tương thích và checksum |
| Secret references | | Version còn hợp lệ |
| Feature flag | | Có snapshot/rule |
| DB migration | | Schema tương thích |
| API/event contract | | Consumer cũ/mới |
| Registry region | | Pull test |
| Smoke test | | PASS |
| Rollback owner/runbook | | Đã xác nhận |

### Câu hỏi tự kiểm tra

1. **Vì sao image tag cũ không đủ để bảo đảm rollback?**  
   *Tag có thể bị ghi đè hoặc xóa; cần digest bất biến và release record để xác định đúng nội dung.*

2. **Release bundle có nên chứa password và private key không?**  
   *Không. Bundle chỉ tham chiếu secret version; giá trị bí mật lấy từ secret manager khi deploy.*

3. **Kubernetes rollout undo có khôi phục database và ConfigMap đã ghi đè không?**  
   *Không. Nó khôi phục Pod template của Deployment revision; config ngoài revision và dữ liệu cần quy trình riêng.*

4. **Khi nào rollback code vẫn an toàn sau khi schema đã thay đổi?**  
   *Khi schema thay đổi theo hướng tương thích và phiên bản cũ vẫn đọc/ghi đúng dữ liệu hiện tại.*

5. **Vì sao credential cũ cần overlap trong rotation?**  
   *Để phiên bản cũ còn có thể hoạt động trong rollback window; thu hồi sớm có thể làm release cũ không khởi động.*

6. **Khi nào nên roll-forward thay vì rollback?**  
   *Khi migration hoặc side effect không thể đảo ngược an toàn, artifact cũ không còn được phép dùng hoặc code cũ không tương thích dữ liệu hiện tại.*

## 18. Checklist chuẩn bị artifact cũ và khả năng redeploy

**Artifact và provenance**

- [ ] Image/package được pin bằng digest/version bất biến.
- [ ] Source commit, build ID và provenance được lưu.
- [ ] SBOM/chữ ký/scan result có thể truy xuất theo artifact.
- [ ] Helm chart, manifest và deployment package được giữ cùng rollback window.
- [ ] Registry retention không xóa artifact còn được tham chiếu.
- [ ] Artifact được replicate tới vùng dự phòng nếu cần DR.
- [ ] Pipeline/cluster có quyền pull và verify artifact.

**Configuration và secret**

- [ ] Config bundle có version, schema và checksum.
- [ ] Config cũ vẫn tương thích với application cũ.
- [ ] Feature flag/routing state có thể khôi phục.
- [ ] Secret chỉ được tham chiếu, không đóng gói giá trị.
- [ ] Secret/certificate version còn hợp lệ hoặc có overlap rotation.
- [ ] IAM/workload identity và quyền truy cập đã được kiểm tra.

**Data compatibility**

- [ ] Migration version và compatibility matrix được lưu.
- [ ] Schema cũ/mới hỗ trợ mixed-version trong rollout.
- [ ] Không chạy destructive contract trong rollback window.
- [ ] Event/API payload tương thích với consumer cần hỗ trợ.
- [ ] Side effect không thể đảo ngược có reconciliation/compensation plan.
- [ ] Backup/restore và RPO/RTO được xác định.

**Redeploy và rollback**

- [ ] Có release record cho phiên bản đã biết tốt.
- [ ] Runbook khôi phục image, chart, config và routing rõ ràng.
- [ ] GitOps/Helm/Kubernetes là nguồn thao tác có thẩm quyền được xác định.
- [ ] Smoke test và business validation sau redeploy được định nghĩa.
- [ ] Stable capacity đủ nhận traffic nếu cần.
- [ ] Đã diễn tập lấy artifact, cấp config/secret và redeploy.
- [ ] Đã đo thời gian tới service Ready và business recovery.
- [ ] Có quyết định rõ khi nào rollback, roll-forward hoặc phục hồi dữ liệu.

**Kết luận:** rollback đáng tin cậy bắt đầu từ lúc chuẩn bị release, không phải khi incident xảy ra. Hãy lưu image và package bất biến bằng digest, giữ manifest/config/secret reference tương thích, ghi rõ schema và contract version, đồng thời bảo vệ artifact khỏi retention cleanup và sự cố registry. Trước mỗi release, xác minh phiên bản cũ còn triển khai được và dữ liệu hiện tại vẫn tương thích. Khi code cũ không còn an toàn với schema hoặc side effect mới, chọn roll-forward hay phục hồi dữ liệu theo runbook thay vì ép rollback. Khả năng redeploy chỉ được chứng minh khi đã diễn tập lấy đúng bundle, triển khai lại và xác nhận nghiệp vụ phục hồi.
