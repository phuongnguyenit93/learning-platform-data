# Gắn phiên bản cấu hình với lần triển khai và giữ khả năng truy vết

> **Chương:** Cấu hình và bí mật  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một container image giống nhau vẫn có thể chạy thành hai hệ thống khác nhau nếu nhận cấu hình, feature flag, certificate hoặc credential khác nhau. Khi sự cố xảy ra, chỉ biết image tag là chưa đủ để tái dựng bản phát hành. Đội vận hành cần biết chính xác binary nào đã chạy cùng phiên bản cấu hình nào, secret được tham chiếu tới version nào, môi trường nào đã nhận thay đổi, ai phê duyệt và Pod nào đã dùng bộ cấu hình đó.

Mục tiêu là gắn **một release identity** với artifact, cấu hình, tham chiếu secret và các thay đổi liên quan. Cấu hình có thể được version hóa và kiểm tra như một artifact; secret phải được quản lý bằng hệ thống chuyên dụng, truy cập có kiểm soát và chỉ lưu metadata/version reference trong release record. Không đưa giá trị bí mật vào manifest, log, annotation, metric hoặc lịch sử triển khai.

Sau bài học, người học có thể:

- Phân biệt application artifact, non-secret configuration và secret material.
- Gắn image digest, config revision, secret version ID và release ID vào cùng một release record.
- Tạo cấu hình bất biến theo revision và promote đúng revision giữa môi trường.
- Quản lý ConfigMap, Secret và external secret provider trên Kubernetes.
- Chọn cách inject/reload config và secret phù hợp với vòng đời process.
- Xoay credential/certificate mà vẫn giữ khả năng phục hồi và rollback.
- Phát hiện config drift, secret rotation ngoài quy trình và deployment không tái lập được.
- Truy vết Pod/request tới release, config revision và secret version mà không lộ giá trị bí mật.

## 1. Vì sao phải gắn cấu hình với release?

Release không chỉ là image mới. Hành vi thực tế của ứng dụng phụ thuộc vào nhiều thành phần:

- **Artifact:** image digest, package/build ID, source commit và provenance.
- **Configuration:** endpoint, timeout, feature setting, resource limit, routing rule, cache policy và các tham số không bí mật.
- **Secrets:** database credential, API token, signing key, private key, certificate và thông tin xác thực.
- **Feature flags:** trạng thái bật/tắt hoặc rollout percentage tại thời điểm phát hành.
- **Runtime/deployment settings:** environment, namespace, service account, resource request/limit và deployment strategy.
- **Data/schema dependency:** schema version, migration ID và message contract version nếu release phụ thuộc chúng.

Nếu chỉ ghi `image: checkout:latest`, không thể biết Pod cũ và mới đã nhận cùng một config hay chưa. Nếu secret được trỏ tới alias `current` thay đổi ngoài lần deploy, cùng một Pod template có thể chạy với credential khác vào ngày hôm sau. Nếu không lưu release metadata, điều tra sự cố phải đoán dựa trên trạng thái hiện tại thay vì bằng chứng tại thời điểm xảy ra lỗi.

### 1.1. Ba loại version cần tách biệt

| Thành phần | Định danh nên lưu | Không nên dùng thay thế |
|---|---|---|
| Application artifact | Image digest hoặc package checksum bất biến | Mutable tag như `latest` hoặc `stable` |
| Non-secret config | Config revision, immutable object name và content digest | Tên file chung bị ghi đè |
| Secret | Provider version ID/secret revision hoặc opaque reference | Secret value, Base64 value hoặc hash không an toàn |

Kubernetes `resourceVersion` là metadata phục vụ concurrency của API object, không phải version nghiệp vụ ổn định để định danh một bộ cấu hình trong release. Tương tự, timestamp tạo object không đủ để chứng minh nội dung giống nhau.

### 1.2. Release identity

Một release identity liên kết những thành phần cần thiết để tái dựng runtime:

```text
release_id
  ├── artifact_digest
  ├── source_commit / build_provenance
  ├── config_revision + config_digest
  ├── secret_provider + secret_reference + secret_version_id
  ├── feature_flag_snapshot / flag revision
  ├── schema_migration / contract version
  ├── environment + deployment strategy
  ├── approval / change record
  └── rollout timestamps + runtime instances
```

Release ID không cần chứa mọi giá trị. Nó là khóa để nối metadata đã được lưu an toàn trong artifact registry, configuration repository, secret manager, deployment system và audit log.

## 2. Tách configuration khỏi secrets

### 2.1. Non-secret configuration

Đây là những giá trị có thể review và version hóa trong source control theo policy:

- Port, timeout, retry count và circuit breaker threshold.
- URL/service endpoint không chứa credential.
- Log level, cache TTL và feature setting không nhạy cảm.
- Resource request/limit và concurrency limit.
- Tên queue/topic và schema version.
- Các giới hạn nghiệp vụ đã được phê duyệt.

Non-secret config vẫn có thể nhạy cảm về kiến trúc hoặc vận hành. Ví dụ endpoint nội bộ, tenant routing hoặc topology không nhất thiết là secret nhưng có thể cần hạn chế quyền đọc. Phân loại theo tác động khi bị lộ, không chỉ theo việc có phải mật khẩu hay không.

### 2.2. Secret material

Secret là dữ liệu mà người không được phép biết có thể gây truy cập trái phép, giả mạo hoặc giải mã dữ liệu:

- Password, API key, access token và refresh token.
- Private key, signing key, encryption key.
- Database credential và broker credential.
- TLS client certificate/private key.
- Cloud credential và service account key nếu hệ thống còn sử dụng dạng key dài hạn.

Không commit secret vào Git, không nhúng vào image, không truyền qua command line dễ bị ghi lại, không in vào CI log và không ghi vào annotation của Pod. Base64 trong Kubernetes Secret chỉ là encoding; nó không tự mã hóa giá trị.

### 2.3. Chỉ lưu tham chiếu secret trong release metadata

Release record nên lưu:

- Tên provider hoặc secret manager.
- Secret path/reference đã được kiểm soát quyền đọc.
- Version ID/revision do provider cấp.
- Tên Kubernetes Secret hoặc workload identity reference nếu có.
- Thời điểm version được phát hành/rotation và owner.

Release record không chứa secret value. Cẩn trọng cả với checksum: hash không khóa của một secret có entropy thấp có thể cho phép dò từ điển. Ưu tiên version ID opaque do provider cấp; nếu cần fingerprint nội bộ, dùng cơ chế keyed digest được quản lý riêng và đánh giá nguy cơ trước khi lưu.

## 3. Version hóa non-secret configuration

### 3.1. Mỗi revision là một snapshot có thể tái lập

Một config revision nên đại diện cho toàn bộ bộ cấu hình cần thiết của một release hoặc một service scope. Có thể dùng:

- Git commit/tag bất biến.
- Versioned configuration bundle trong artifact registry.
- Immutable ConfigMap/Secret object name trong Kubernetes.
- Config service revision ID có lịch sử và audit.

Không ghi đè một file `production.yaml` đang được nhiều release tham chiếu. Thay đổi tạo revision mới; release record trỏ chính xác revision đã dùng.

### 3.2. Cấu hình theo môi trường

Tách phần dùng chung và phần overlay theo environment:

```text
config/
  base/
    application.yaml
    limits.yaml
  environments/
    dev.yaml
    staging.yaml
    production.yaml
```

Quy trình build cần xác định thứ tự merge, nguồn nào có quyền ghi đè và cách kiểm tra kết quả cuối. Không để thứ tự merge phụ thuộc thứ tự file tình cờ trong thư mục.

Artifact binary có thể promote giống nhau giữa staging và production, trong khi config overlay khác theo môi trường. Release record phải lưu cả revision của base config, overlay và resolved config bundle để tái dựng chính xác kết quả cuối.

### 3.3. Immutable configuration

Ưu tiên tạo object mới cho mỗi revision thay vì sửa object đang được Pod sử dụng. Lợi ích:

- Pod cũ tiếp tục tham chiếu snapshot cũ.
- Pod mới tham chiếu snapshot mới.
- Rollback có thể trỏ lại object cũ nếu vẫn còn tồn tại.
- Diff giữa hai revision rõ ràng.
- Không có race do nhiều controller ghi đè cùng một object.

Giữ lại các revision theo retention policy đủ dài cho rollback, incident investigation và audit. Không xóa object đang được workload hoặc rollback window tham chiếu.

### 3.4. Kiểm tra config trước khi phát hành

Pipeline nên:

1. Parse và validate schema/config type.
2. Kiểm tra required key, enum, range và cross-field invariant.
3. Kiểm tra endpoint, timeout và dependency policy.
4. Kiểm tra secret reference tồn tại và workload có quyền truy cập, không đọc/in secret value vào log.
5. Render resolved config theo environment và lưu revision/digest.
6. Chạy smoke/contract test với đúng resolved config.
7. Đóng gói metadata vào release record.

Config hợp lệ về cú pháp vẫn có thể sai nghiệp vụ. Ví dụ `timeout=0` parse được nhưng có thể làm request bị từ chối ngay; `maxConnections=100000` có thể vượt giới hạn database.

## 4. Release manifest: liên kết artifact, config và secret version

### 4.1. Manifest là bằng chứng của lần deploy

Release manifest nên bất biến sau khi campaign bắt đầu. Nếu cần đổi config hoặc secret version, tạo revision/release record mới hoặc một event thay đổi có liên kết rõ với release gốc.

Ví dụ cấu trúc metadata:

```yaml
release:
  id: checkout-prod-2026-11-30-03
  service: checkout-api
  environment: production
  artifact:
    image: registry.example.test/checkout
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
    sourceCommit: REPLACE_WITH_COMMIT
    buildId: build-1842
  configuration:
    bundleRevision: checkout-config-r42
    resolvedDigest: sha256:REPLACE_WITH_CONFIG_DIGEST
    configMapName: checkout-config-r42
  secrets:
    - provider: vault
      reference: production/checkout/database
      versionId: "42"
      kubernetesSecretName: checkout-db-credentials-v42
    - provider: cloud-secret-manager
      reference: production/checkout/payment-client
      versionId: "17"
  featureFlags:
    snapshotRevision: checkout-flags-r18
  data:
    schemaVersion: 12
    migrationId: checkout-expand-012
  rollout:
    strategy: Canary
    steps: [5, 20, 50, 100]
  approval:
    changeId: CHG-1842
    approvedBy: release-approver
```

Các giá trị digest, commit, path, version và approval ở trên chỉ là placeholder minh họa. Manifest không chứa secret value. Chỉ lưu secret reference khi quyền truy cập metadata đó đã được kiểm soát.

### 4.2. Manifest cần nối được với runtime instance

Mỗi Pod/instance nên có thể truy ngược về release ID và config revision bằng label/annotation hoặc metadata của nền tảng. Log startup nên ghi release ID, artifact digest rút gọn, config revision và secret version ID/opaque reference đã resolve.

Không log giá trị config nhạy cảm hoặc dump toàn bộ environment. Nếu ứng dụng cần báo config đang chạy, endpoint diagnostics chỉ trả metadata được phép và phải được bảo vệ.

### 4.3. Không sửa manifest sau khi phát hành

Nếu một secret được rotate giữa rollout, ghi nhận rotation event với version cũ/mới, thời điểm, phạm vi Pod và lý do. Không âm thầm cập nhật release manifest cũ vì sẽ làm mất khả năng xác định Pod nào đã chạy version nào tại một thời điểm.

## 5. Kubernetes ConfigMap và Secret

### 5.1. ConfigMap cho non-secret config

ConfigMap phù hợp với dữ liệu cấu hình không bí mật. Có thể tạo ConfigMap versioned và `immutable: true` để tránh sửa nội dung tại chỗ.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-r42
  namespace: production
  labels:
    app: checkout-api
    config-revision: r42
immutable: true
data:
  LOG_LEVEL: "info"
  PAYMENT_TIMEOUT_MS: "700"
  CACHE_TTL_SECONDS: "60"
  ORDER_SCHEMA_VERSION: "12"
```

Khi thay đổi config, tạo `checkout-config-r43` và cập nhật Pod template tham chiếu revision mới. Không sửa ConfigMap r42 đang được release trước sử dụng.

### 5.2. Secret object

Kubernetes Secret là API object để cung cấp dữ liệu nhạy cảm cho workload. Secret manifest cần được quản lý qua pipeline/provider có quyền phù hợp. Không commit giá trị secret đã Base64 vào repository công khai hoặc private repository nếu policy không cho phép.

Nếu tổ chức quản lý versioned Secret object, có thể dùng tên gắn version như `checkout-db-credentials-v42` và đặt immutable khi quy trình rotation tạo object mới. Cần bảo đảm quyền đọc namespace/Secret chỉ cấp cho workload và operator cần thiết.

### 5.3. Deployment tham chiếu version cụ thể

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        release-id: checkout-prod-2026-11-30-03
      annotations:
        release.example.com/config-revision: checkout-config-r42
        release.example.com/secret-version-set: checkout-secrets-r17-r42
    spec:
      serviceAccountName: checkout-api
      containers:
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          envFrom:
            - configMapRef:
                name: checkout-config-r42
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credentials-v42
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credentials-v42
                  key: password
```

Tên Secret trong ví dụ là versioned reference. Annotation `secret-version-set` là ID tổng hợp không chứa secret value; phải được tạo từ release metadata đã xác thực. Không đưa secret value hoặc hash không khóa của password vào annotation.

### 5.4. Config checksum và rollout trigger

Một số pipeline gắn checksum của non-secret config vào Pod template annotation để tạo rollout khi nội dung thay đổi. Khi dùng versioned immutable ConfigMap, đổi tên ConfigMap trong Pod template thường đã làm template thay đổi và kích hoạt rollout.

Nếu dùng checksum, chỉ tính từ nội dung non-secret đã render. Không đặt `sha256(secret)` vào annotation một cách máy móc: secret có entropy thấp có thể bị dò từ hash. Với secret, dùng provider version ID hoặc một opaque revision do secret manager cấp.

### 5.5. ConfigMap/Secret update không đồng nghĩa process đã reload

- Giá trị đưa qua environment variable được đọc khi process/container khởi động; cập nhật ConfigMap/Secret không sửa environment của process đang chạy.
- Volume mount dạng projected có thể cập nhật nội dung sau một khoảng trễ; ứng dụng vẫn cần đọc lại file hoặc hỗ trợ reload.
- Mount qua `subPath` không nhận cập nhật tự động theo cách projected volume thông thường.
- Secret CSI rotation phụ thuộc driver/provider và cấu hình rotation; việc file thay đổi không đảm bảo ứng dụng tự reload.
- Một số thư viện đọc config đúng một lần khi startup, nên cần rollout/restart để áp dụng revision mới.

Quy trình phải xác định rõ: config thay đổi sẽ trigger Pod rollout, ứng dụng reload nóng hay một controller thực hiện restart. Không giả định mọi hình thức mount đều cập nhật runtime giống nhau.

## 6. External secret manager và workload identity

### 6.1. Lấy secret từ hệ thống chuyên dụng

Các lựa chọn thường gặp:

- Cloud secret manager của nhà cung cấp cloud.
- Vault hoặc secret manager nội bộ.
- External Secrets Operator đồng bộ secret vào Kubernetes Secret.
- Secrets Store CSI Driver mount secret từ provider vào Pod.
- Workload identity/federated identity để workload nhận credential ngắn hạn mà không lưu static cloud key.

Chọn một cơ chế phù hợp với nền tảng, threat model và yêu cầu rotation. Không nên tạo nhiều bản sao secret nếu không cần; mỗi bản sao làm tăng bề mặt truy cập và khó thu hồi.

### 6.2. Pin version thay vì alias trôi nổi

Secret manager thường hỗ trợ version ID hoặc alias như `current`, `latest`, `AWSCURRENT` tùy provider. Alias tiện cho rotation nhưng có thể thay đổi mà không có release mới.

Với release cần tái lập và rollback, lưu version ID cụ thể đã resolve. Nếu chủ đích dùng alias động, phải ghi rõ đây là secret binding động, theo dõi rotation event và lưu version thực tế mà từng workload đã nhận.

Không ghi nhận `latest` là bằng chứng version cụ thể. Tại thời điểm điều tra, alias có thể đã trỏ tới version khác.

### 6.3. Workload identity

Ưu tiên identity gắn với workload (ví dụ Kubernetes service account được liên kết với cloud IAM role) để cấp quyền lấy đúng secret path. Policy nên giới hạn:

- Namespace/service account nào được đọc secret nào.
- Environment nào được truy cập provider/path nào.
- Quyền chỉ đọc, rotate hay quản trị được tách biệt.
- Token có thời hạn và được cấp tự động khi có thể.
- Audit log ghi identity và secret version access.

Không dùng một cloud credential tĩnh có quyền đọc toàn bộ secret cho mọi Pod trong cluster.

### 6.4. External Secrets Operator và CSI

Với External Secrets Operator, controller có thể đồng bộ dữ liệu từ provider vào Kubernetes Secret theo refresh policy. Với CSI driver, secret có thể được mount trực tiếp vào Pod. Hành vi version pin, refresh và rotation phụ thuộc provider/controller/driver version và cấu hình cụ thể.

Trước khi dùng trong production, xác minh:

- Cách chỉ định version ID cụ thể.
- Cách refresh khi alias/version thay đổi.
- Secret được lưu ở đâu và có được mã hóa at rest không.
- Pod nhận cập nhật qua file hay cần restart.
- Điều gì xảy ra khi provider unavailable hoặc permission bị revoke.
- Secret version cũ được giữ bao lâu và ai có thể truy cập.

## 7. Gắn config/secret revision với deployment strategy

### 7.1. Recreate

Recreate dừng Pod cũ rồi tạo Pod mới. Trước khi bắt đầu:

- Xác minh config revision và secret version tồn tại.
- Kiểm tra credential mới đã được provider cấp và workload identity đọc được.
- Validate config trong môi trường tương ứng.
- Giữ release manifest và version cũ trong rollback window.
- Xác định nếu Pod mới không khởi động thì có thể quay lại config/secret cũ hay không.

Vì có downtime, cần tránh phát hiện thiếu key hoặc credential sai sau khi toàn bộ replica cũ đã dừng. Có thể preflight secret access và config validation bằng một job/Pod kiểm tra riêng có giới hạn quyền.

### 7.2. Rolling Update

Pod cũ và mới chạy song song trong thời gian rollout. Cần bảo đảm:

- Pod cũ tiếp tục dùng config/secret revision cũ.
- Pod mới dùng đúng revision mới.
- Hai bộ credential cùng hợp lệ trong giai đoạn overlap nếu chúng truy cập cùng dependency.
- Thay đổi config không làm Pod cũ mất quyền trước khi drain xong.
- Rollback giữ lại config/secret cũ đủ lâu.

Không mutate một Secret dùng chung tại chỗ nếu Pod cũ và mới cần version khác nhau. Tạo object/revision riêng giúp xác định rõ Pod nào dùng bộ credential nào.

### 7.3. Blue-Green

Blue và green có thể cùng tồn tại với config/secret revision riêng:

- Blue tham chiếu config r42/secret v42.
- Green tham chiếu config r43/secret v43.
- Trước cutover, kiểm tra cả hai bộ quyền truy cập và dependency compatibility.
- Sau cutover, giữ blue cùng revision cũ trong rollback window.
- Nếu secret v42 bị revoke vì security incident, không chuyển traffic về blue chỉ vì blue là bản cũ; phải dùng credential mới an toàn hoặc roll-forward.

### 7.4. Canary

Canary chỉ đưa một phần traffic vào candidate, nhưng Pod candidate có thể tạo side effect hoặc dùng secret có quyền rộng hơn. Cần:

- Gắn release/config/secret revision riêng cho candidate.
- Giới hạn IAM scope và blast radius.
- Theo dõi metric theo release ID/config revision.
- Kiểm tra feature flag snapshot và config drift.
- Khi abort, xác định candidate đã dùng secret nào và có cần revoke/rotate hay không.

### 7.5. Bảng so sánh

| Chiến lược | Cách gắn revision | Điểm cần kiểm tra |
|---|---|---|
| Recreate | Một release manifest mới cho toàn bộ Pod | Config/secret mới phải sẵn sàng trước khi dừng Pod cũ |
| Rolling Update | Pod template mới tham chiếu config/secret revision mới | Old/new credential phải overlap; Pod cũ giữ revision cũ |
| Blue-Green | Blue và green có bộ revision độc lập | Giữ bộ cũ cho rollback nhưng không dùng credential đã bị compromise |
| Canary | Candidate có revision riêng và tỷ lệ traffic nhỏ | Đo theo candidate; hạn chế quyền và theo dõi secret access |

## 8. Xoay secret an toàn

Secret rotation là một thay đổi runtime có thể ảnh hưởng availability như một release. Cần phối hợp provider, ứng dụng, connection pool và deployment.

### 8.1. Rotation có overlap

Với credential hỗ trợ nhiều key/credential đồng thời, quy trình thường gồm:

1. Tạo credential mới nhưng chưa thu hồi credential cũ.
2. Cấp quyền đúng phạm vi cho credential mới.
3. Tạo secret version mới trong provider.
4. Deploy/reload workload để dùng version mới.
5. Xác minh connection/authentication mới thành công trên tất cả replica.
6. Theo dõi lỗi xác thực, connection pool và audit access.
7. Xác nhận không còn workload dùng credential cũ.
8. Thu hồi credential cũ và ghi rotation event.

Overlap giảm rủi ro khi Rolling Update/Blue-Green vì Pod cũ vẫn cần credential cũ trong lúc Pod mới khởi động. Nếu provider không hỗ trợ hai credential cùng lúc, cần kế hoạch maintenance hoặc cơ chế chuyển đổi khác.

### 8.2. Rotation không thể overlap

Một số key/certificate hoặc provider chỉ cho phép một active key. Khi đó:

- Xác định chính xác thời điểm cutover và các client đang dùng key.
- Có thể dùng dual-key verification hoặc key ring nếu ứng dụng hỗ trợ.
- Chuẩn bị rollout/reload đồng bộ và kiểm tra health ngay sau thay đổi.
- Giữ một phương án emergency rotation nếu key mới không hoạt động.
- Với key bị compromise, ưu tiên revoke/contain theo security policy; không kéo dài overlap chỉ để tiện rollback.

### 8.3. Credential database

Với database user/password, có thể tạo user mới với quyền tương đương nhưng giới hạn, cập nhật workload dùng credential mới, xác minh connection pool đã chuyển, rồi disable user cũ. Không xóa user cũ ngay khi một Pod mới kết nối thành công; cần xác nhận tất cả replica, worker, cron job và migration runner đã chuyển.

### 8.4. TLS certificate và signing key

Certificate rotation cần tính đến:

- Trust bundle/CA cũ và mới cùng được tin cậy trong giai đoạn chuyển tiếp nếu cần.
- Certificate chain, SAN, expiry và clock skew.
- Client/server reload behavior.
- Connection hiện tại có cần reconnect để dùng certificate mới không.
- Signing key rotation phải giữ public key cũ đủ lâu để verify token đã phát trước đó.

Không thu hồi public key cũ trước khi token hợp lệ được phát bằng key đó hết hạn hoặc có cơ chế xác minh tương thích.

## 9. Rollback config và secret có an toàn không?

Rollback application binary, config và secret là ba quyết định liên quan nhưng không nhất thiết phải đảo cùng lúc.

### 9.1. Config rollback

Config cũ có thể không còn phù hợp với schema hoặc dependency hiện tại. Trước khi trỏ về revision cũ, kiểm tra:

- Key/enum còn được binary hiện tại hỗ trợ.
- Endpoint/service cũ còn tồn tại.
- Timeout/concurrency không gây overload.
- Feature flag có thể tắt mà không làm mất state.
- Config không yêu cầu schema đã bị xóa hoặc API đã thay đổi.

### 9.2. Secret rollback

Không phải lúc nào secret version cũ cũng được phép dùng lại:

- Credential cũ có thể đã bị revoke hoặc hết hạn.
- Key cũ có thể bị compromise.
- Provider có thể đã chuyển quyền hoặc policy.
- Certificate cũ có thể không còn được trust.
- Secret version cũ có thể bị xóa theo retention.

Nếu version cũ không an toàn, không khôi phục nó chỉ để đưa release về trạng thái trước. Có thể rollback binary/config nhưng giữ secret mới; hoặc roll-forward binary để tương thích credential mới.

### 9.3. Compatibility matrix

| Binary | Config | Secret | Đánh giá |
|---|---|---|---|
| Cũ | Cũ | Cũ còn hợp lệ | Có thể rollback nếu schema/data tương thích |
| Cũ | Mới | Mới | Chỉ dùng nếu binary cũ hỗ trợ config và credential mới |
| Mới | Cũ | Cũ | Chỉ dùng nếu code mới vẫn hỗ trợ revision cũ và secret còn an toàn |
| Mới | Mới | Mới | Bộ release dự kiến; vẫn cần health/functional gate |
| Cũ | Cũ | Cũ đã revoke/compromise | Không rollback toàn bộ bộ version; cần credential mới an toàn |
| Cũ | Cũ | Secret mới | Có thể là phương án rollback binary giữ credential mới nếu compatibility đã kiểm chứng |

### 9.4. Rollback record

Khi rollback, ghi rõ artifact/config/secret version thực tế sau hành động. Ví dụ `binary=old`, `config=r42`, `secret=v43` là một tổ hợp có chủ đích; không gắn nhãn chung “release cũ” nếu các thành phần không cùng revision.

## 10. Truy vết runtime và config drift

### 10.1. Metadata cần có trên mỗi instance

Tối thiểu nên xác định được:

- Service, environment, namespace và workload identity.
- Pod UID/instance ID và node/region.
- Release ID và artifact digest.
- Config revision và resolved config bundle digest.
- Secret provider/version ID hoặc opaque reference đã resolve.
- Feature flag snapshot/revision.
- Startup time, last reload/rotation time và deployment campaign.

Không cần đưa mọi metadata thành label selector. Dùng label cho trường có cardinality được kiểm soát và cần query thường xuyên; dùng annotation, log hoặc release inventory cho thông tin chi tiết.

### 10.2. Log startup và reload

Ví dụ log an toàn:

```json
{
  "event": "runtime_configuration_loaded",
  "service": "checkout-api",
  "release_id": "checkout-prod-2026-11-30-03",
  "artifact_digest": "sha256:...",
  "config_revision": "checkout-config-r42",
  "secret_version_refs": ["vault:version-42", "cloud-sm:version-17"],
  "feature_flag_revision": "checkout-flags-r18"
}
```

Không ghi username/password, token, private key, certificate private material hoặc toàn bộ environment. Nếu secret reference cũng nhạy cảm về topology, log opaque ID thay vì path.

### 10.3. Phát hiện drift

Config drift xảy ra khi runtime khác với revision được release manifest khai báo, ví dụ:

- Operator sửa ConfigMap trực tiếp.
- Secret manager alias chuyển sang version mới ngoài campaign.
- Feature flag được thay đổi bằng dashboard.
- Helm/GitOps desired state khác live state.
- Pod cũ còn chạy sau khi rollout được đánh dấu hoàn tất.
- Một worker/cron job dùng credential hoặc config revision khác API chính.

Phát hiện drift bằng cách so sánh desired revision, live object metadata và runtime-reported revision. Không đọc secret value để so sánh; dùng provider version ID hoặc metadata an toàn.

### 10.4. Audit trail

Lưu ai thay đổi config, secret version, feature flag hoặc policy; khi nào; từ đâu; lý do/change ID; approval; revision cũ/mới; workload bị ảnh hưởng; kết quả validation. Audit log cần có quyền truy cập và retention phù hợp, tránh ghi payload nhạy cảm.

## 11. Bảo vệ secrets trong pipeline và cluster

### 11.1. CI/CD

- Dùng secret store/short-lived token của CI runner.
- Không truyền secret qua command argument hoặc echo/debug output.
- Masking log là lớp bảo vệ phụ; không thay thế việc tránh in secret.
- Không cache artifact có chứa secret đã render.
- Tách quyền build artifact, deploy config và đọc secret production.
- Dùng approval/environment protection cho thao tác truy cập secret production.
- Thu hồi token runner sau job hoặc dùng identity có thời hạn.

### 11.2. Kubernetes

- Bật encryption at rest cho Secret trong datastore theo yêu cầu nền tảng.
- Áp dụng RBAC least privilege; hạn chế `get/list/watch` Secret.
- Phân tách namespace và service account theo workload/environment.
- Hạn chế shell/exec vào Pod production.
- Dùng NetworkPolicy/egress control nếu phù hợp để giảm khả năng exfiltration.
- Không mount mọi Secret vào mọi container; chỉ expose key cần thiết.
- Không đưa Secret vào label, annotation, event message hoặc crash dump.

### 11.3. Không nhầm Base64 với encryption

Manifest Secret dạng:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example
type: Opaque
data:
  password: BASE64_ENCODED_VALUE
```

`BASE64_ENCODED_VALUE` chỉ là placeholder minh họa. Base64 có thể decode trực tiếp. Bảo vệ Secret cần encryption at rest, RBAC, audit, transport security và kiểm soát quyền đọc.

### 11.4. Secret scanning và policy gate

Pipeline nên scan source, manifest, artifact và generated output để phát hiện secret vô tình bị commit. Khi phát hiện secret thật trong repository/log, xóa khỏi history không đủ: phải revoke/rotate credential vì giá trị có thể đã bị sao chép.

## 12. Ví dụ quy trình release gắn config và secret version

Giả sử `checkout-api` cần nâng timeout payment và rotate database password.

### 12.1. Chuẩn bị

1. Tạo config revision `checkout-config-r43`, chỉ chứa non-secret values.
2. Validate timeout mới và chạy integration test với staging config.
3. Tạo credential DB mới `v43` trong secret manager; giữ `v42` hoạt động trong overlap window.
4. Xác nhận service account của staging/production có quyền đọc đúng reference.
5. Build image và pin digest bất biến.
6. Tạo release manifest liên kết image digest, config r43, secret v43, schema version và change approval.

### 12.2. Deploy

1. Canary candidate với image digest và config/secret revision đã pin.
2. Kiểm tra startup log chỉ chứa metadata an toàn.
3. Xác nhận kết nối DB bằng credential v43 và metric authentication error.
4. So sánh candidate/stable về latency, error, DB pool và business success.
5. Tăng traffic theo từng wave khi quality gate đạt.
6. Khi toàn bộ Pod/worker đã dùng v43, kiểm tra access log không còn workload sử dụng v42.
7. Thu hồi v42 theo rotation policy và ghi rotation event.

### 12.3. Nếu candidate lỗi

- Pause/rollback traffic theo release gate.
- Nếu binary cũ tương thích với credential v43, giữ secret v43 và chỉ rollback binary/config cần thiết.
- Nếu binary cũ chỉ hỗ trợ v42 nhưng v42 vẫn an toàn, có thể rollback cả bộ revision theo runbook.
- Nếu v42 đã compromise/revoke, không tái sử dụng; roll-forward binary/config để tương thích v43 hoặc phát hành credential an toàn khác.
- Ghi trạng thái thực tế sau rollback vào release record.

## 13. Quy trình promotion giữa môi trường

### 13.1. Promote artifact, resolve environment config

Thường nên promote cùng một artifact digest qua dev → staging → production để giảm khác biệt binary. Mỗi môi trường có config overlay và secret reference riêng. Release manifest của từng environment cần ghi resolved config revision và secret version ID cụ thể.

Không copy secret staging sang production. Không build lại image riêng cho production chỉ để nhúng config; việc đó làm mất khả năng chứng minh artifact đã test chính là artifact được deploy.

### 13.2. Environment approval

Trước promotion, kiểm tra:

- Artifact digest đã qua test và scan.
- Config revision được review, validate và gắn đúng environment.
- Secret reference/version tồn tại, quyền truy cập đúng và rotation window phù hợp.
- Schema/migration tương thích với version ứng dụng.
- Feature flag snapshot và routing policy đã được phê duyệt.
- Rollback manifest/revision còn khả dụng.

### 13.3. Config promotion khác config copy

Promote một config bundle đã kiểm chứng hoặc tạo environment-specific resolved revision từ source có kiểm soát. Không copy live config từ staging sang production một cách mù quáng vì endpoint, limits, feature flags và security policy có thể khác.

## 14. Runbook khi cần truy vết một Pod

Khi điều tra lỗi trên một instance:

1. Lấy Pod UID, namespace, node, region và timestamp.
2. Xác định release ID và image digest thực tế.
3. Đọc config revision và resolved config digest từ metadata.
4. Tra secret provider/version ID mà workload đã resolve; không đọc/đưa giá trị vào ticket.
5. Kiểm tra feature flag snapshot và config reload/rotation event.
6. Đối chiếu deployment campaign, approval và Git/config commit.
7. So sánh với Pod stable hoặc Pod khác region.
8. Kiểm tra drift giữa desired state và live/runtime state.
9. Ghi kết luận bằng ID/revision, không ghi secret material.

Nếu secret manager không lưu version ID hoặc workload chỉ dùng alias động mà không ghi nhận version thực tế, kết luận về secret tại thời điểm lỗi có thể không xác định được. Ghi rõ khoảng trống bằng chứng và bổ sung version audit cho release sau.

## 15. Bài thực hành: truy vết và rollback config/secret revision

Thực hiện trong Kubernetes staging hoặc môi trường cloud thử nghiệm. Dùng credential giả lập, không dùng secret production.

1. **Tạo config r1.** Định nghĩa timeout, log level và cache TTL; validate schema.
2. **Tạo secret v1.** Lưu password giả trong secret manager hoặc Kubernetes Secret staging; ghi lại opaque version ID.
3. **Tạo release manifest.** Liên kết image digest, config r1, secret v1, environment và release ID.
4. **Deploy stable.** Gắn release/config metadata vào Pod template; xác minh Pod report đúng revision.
5. **Tạo config r2.** Thay đổi một non-secret value và tạo ConfigMap immutable mới.
6. **Rotate secret v2.** Tạo credential mới với overlap; tạo Secret object/reference version mới.
7. **Canary/rolling deploy.** Đưa một phần Pod sang image/config r2/secret v2; xác minh stable vẫn dùng r1/v1.
8. **Quan sát.** So sánh authentication error, latency, connection pool, config revision và release ID theo Pod.
9. **Mô phỏng drift.** Thay đổi feature flag/config ngoài campaign; xác minh drift detector phát hiện và ghi actor/revision.
10. **Diễn tập rollback.** Rollback binary/config theo compatibility; quyết định giữ v2 hay quay về v1 dựa trên credential validity/security.
11. **Hoàn tất rotation.** Xác nhận không còn workload dùng v1 rồi revoke credential giả cũ.
12. **Truy vết.** Từ một log/Pod UID, tìm được artifact digest, config revision, secret version ID và approval.

Bảng kết quả:

| Trường | Stable | Candidate/rollback |
|---|---|---|
| Release ID | … | … |
| Artifact digest | … | … |
| Source commit/build ID | … | … |
| Config revision/digest | … | … |
| Secret provider/version ID | … | … |
| Feature flag revision | … | … |
| Schema/migration version | … | … |
| Pod UID/region | … | … |
| Credential authentication result | … | … |
| Config drift detected | … | … |
| Rollback compatibility | … | … |
| Approval/change record | … | … |

**Tiêu chí hoàn thành:** người học truy vết được một Pod tới artifact, config revision và secret version ID; chứng minh Pod cũ/mới dùng đúng bộ revision trong rollout; phát hiện config drift; rollback được binary/config mà không tái sử dụng secret đã revoke hoặc compromise; và audit record không chứa secret value.

## 16. Checklist trước khi phát hành

- [ ] Image/package được pin bằng digest hoặc checksum bất biến.
- [ ] Config non-secret có revision, schema validation và owner.
- [ ] Config snapshot không bị ghi đè tại chỗ trong rollback window.
- [ ] Resolved config theo environment được lưu và có thể tái dựng.
- [ ] Secret nằm trong secret manager/provider hoặc cơ chế được phê duyệt.
- [ ] Release record chỉ lưu secret reference/version ID, không lưu secret value.
- [ ] Không dùng Base64, log masking hoặc unkeyed hash như biện pháp bảo mật secret.
- [ ] Workload identity/RBAC giới hạn quyền đọc đúng secret cần thiết.
- [ ] Secret version/alias behavior và rotation policy đã được xác minh.
- [ ] Đã biết config/secret thay đổi có cần restart hay app reload nóng.
- [ ] ConfigMap/Secret mount behavior (`env`, volume, `subPath`, CSI) đã được kiểm tra.
- [ ] Pod template gắn release ID/config revision và secret version reference an toàn.
- [ ] Metric/log/trace có thể phân biệt stable và candidate mà không lộ dữ liệu nhạy cảm.
- [ ] Rotation có overlap hoặc cutover plan và xác nhận không còn consumer cũ.
- [ ] Rollback matrix xét riêng binary, config, secret, schema và feature flags.
- [ ] Secret bị compromise được revoke/rotate, không rollback về version cũ.
- [ ] Drift detection và audit trail được bật cho thay đổi ngoài campaign.
- [ ] Đã diễn tập truy vết một Pod và rollback trong staging.

**Nguyên tắc vận hành:** mỗi lần triển khai cần một release record liên kết artifact digest, config revision, secret version ID và môi trường. Giữ cấu hình có thể tái lập, quản lý secret trong provider có audit, pin hoặc ghi nhận version thực tế, và truy vết runtime bằng metadata an toàn. Khi rollback, đánh giá từng thành phần riêng để không khôi phục credential đã hết hạn, bị thu hồi hoặc bị lộ.
