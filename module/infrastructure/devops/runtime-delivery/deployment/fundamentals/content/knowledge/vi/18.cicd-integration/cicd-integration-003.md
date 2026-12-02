# Chuyển cùng danh tính gói qua các môi trường

Một quy trình CI/CD đáng tin cậy cần bảo đảm phiên bản được kiểm thử ở staging chính là phiên bản được đưa lên production. Nếu pipeline build lại source code cho từng môi trường, kết quả có thể khác nhau dù commit giống nhau: dependency được giải quyết ở thời điểm khác, base image thay đổi, build tool khác phiên bản hoặc biến môi trường vô tình đi vào artifact. Khi có sự cố, đội ngũ cũng khó chứng minh chính xác binary nào đã được kiểm tra và binary nào đang chạy.

Giải pháp là build artifact một lần, xác định danh tính của nó bằng digest bất biến, sau đó promote cùng artifact qua các môi trường. Mỗi môi trường có thể dùng cấu hình, secret, quota và endpoint riêng, nhưng nội dung artifact phải được giữ nguyên. CI tạo artifact và bằng chứng build; CD chọn target, áp dụng cấu hình đã được phê duyệt, kiểm tra điều kiện phát hành và ghi lại kết quả.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào cách nối CI với CD để cùng một artifact đi từ development/test đến staging và production. Trọng tâm là artifact identity, digest, registry, signature, provenance, cấu hình theo môi trường, promotion gate, release evidence và khả năng truy vết khi rollback.

## 1. Artifact identity là gì?

Artifact là đầu ra có thể triển khai được của quá trình build. Tùy loại ứng dụng, artifact có thể là container image, package, binary, archive, chart, bundle frontend hoặc một tập manifest đã đóng gói.

Artifact identity là thông tin xác định chính xác nội dung artifact. Với container image, digest thường được biểu diễn bằng thuật toán hash và giá trị, ví dụ sha256:... Với package hoặc file archive, có thể dùng checksum được tạo từ nội dung file.

Các định danh thường gặp:

- **Source revision:** commit hoặc revision của source code dùng để build.
- **Build ID:** định danh lần chạy pipeline tạo artifact.
- **Version/tag:** tên dễ đọc, ví dụ 2.4.1 hoặc release-2026.12.
- **Digest/checksum:** định danh nội dung bất biến.
- **Registry/repository:** nơi lưu artifact.
- **Platform metadata:** kiến trúc CPU, hệ điều hành hoặc manifest platform mà artifact hỗ trợ.

Tag giúp con người nhận diện phiên bản, nhưng có thể bị di chuyển nếu registry cho phép ghi đè. Digest gắn với nội dung cụ thể, vì vậy phù hợp hơn để làm định danh triển khai. Một release record nên lưu cả tag để dễ đọc và digest để xác định nội dung chính xác.

### 1.1. Tag và digest khác nhau thế nào?

Ví dụ:

~~~text
registry.example.com/payments/api:2.4.1
registry.example.com/payments/api@sha256:8b1f...d920
~~~

Tag 2.4.1 là tên tham chiếu. Nếu registry cho phép ghi đè tag, cùng một tag có thể trỏ đến digest khác tại thời điểm khác. Tham chiếu theo digest xác định nội dung đã được kiểm tra.

Trong pipeline:

- Có thể build và push image với tag chứa commit hoặc build number.
- Sau khi push, lấy digest do registry trả về.
- Ghi digest vào release metadata.
- Dùng digest đó trong mọi bước deploy tiếp theo.
- Không resolve lại tag mutable ở mỗi môi trường.

Không nên chỉ lưu tag trong deployment manifest rồi giả định nó luôn trỏ đến nội dung ban đầu.

### 1.2. Digest của multi-platform image

Một OCI image index có thể tham chiếu đến nhiều image manifest con, ví dụ linux/amd64 và linux/arm64. Khi deploy cùng digest của index qua các môi trường, runtime có thể chọn manifest con phù hợp với node architecture.

Điều cần giữ nhất quán là digest của index đã được kiểm tra và promote. Nếu pipeline thay index bằng một manifest con hoặc build lại image riêng cho từng kiến trúc, cần ghi rõ quan hệ giữa digest cấp index và digest từng platform. Không được coi hai image khác digest là cùng artifact chỉ vì chúng được gắn cùng tag.

## 2. Build một lần, promote nhiều lần

Mô hình build-once, promote-many tách quá trình tạo nội dung phần mềm khỏi quá trình triển khai nội dung đó.

### 2.1. Giai đoạn build

CI thực hiện:

1. Lấy source revision đã xác định.
2. Dùng build toolchain và dependency policy được kiểm soát.
3. Chạy compile, unit test, static analysis và các kiểm tra cần thiết.
4. Đóng gói artifact.
5. Tính digest hoặc lấy digest từ registry.
6. Tạo SBOM, provenance và các bằng chứng liên quan.
7. Ký artifact hoặc tạo attestation theo chính sách.
8. Lưu artifact và release metadata vào nơi có thể truy xuất.

Sau giai đoạn này, artifact đã có identity. Pipeline CD không cần biên dịch lại source để đưa cùng nội dung sang môi trường khác.

### 2.2. Giai đoạn promotion

CD nhận artifact identity và target environment. Mỗi lần promote cần:

- Xác minh artifact có tồn tại và digest đúng.
- Xác minh chữ ký, provenance và chính sách build nếu yêu cầu.
- Chọn cấu hình dành riêng cho môi trường.
- Kiểm tra quyền, quota, dependency và preflight.
- Chạy approval hoặc policy gate.
- Deploy chính digest đã được chọn.
- Xác minh runtime đang chạy đúng digest.
- Ghi lại release event và kết quả.

Promotion không có nghĩa sao chép source hoặc build lại package. Nó là quá trình cho phép cùng một artifact được triển khai ở một môi trường mới sau khi đáp ứng các điều kiện.

### 2.3. Luồng tổng quát

~~~mermaid
flowchart TD
    A["Source revision đã khóa"] --> B["CI build một lần"]
    B --> C["Test, scan và đóng gói"]
    C --> D["Push artifact vào registry"]
    D --> E["Ghi digest, SBOM, provenance và signature"]
    E --> F["Deploy digest vào test"]
    F --> G{"Test gate đạt?"}
    G -->|Không| H["Dừng promotion và xử lý lỗi"]
    G -->|Có| I["Promote cùng digest lên staging"]
    I --> J{"Staging gate và approval đạt?"}
    J -->|Không| H
    J -->|Có| K["Promote cùng digest lên production"]
    K --> L["Post-deployment verification"]
    L --> M["Ghi release evidence"]
~~~

Các môi trường có thể không theo đúng chuỗi này trong mọi tổ chức. Có thể có integration, performance, security hoặc pre-production riêng. Nguyên tắc vẫn là cùng artifact identity được giữ nguyên qua các promotion stage.

## 3. Vì sao không build lại ở từng môi trường?

Build lại theo môi trường có thể tạo ra nhiều artifact từ cùng source revision. Sự khác nhau có thể đến từ:

- Dependency được tải từ repository tại thời điểm khác.
- Base image hoặc package manager thay đổi.
- Compiler, SDK hoặc build plugin khác phiên bản.
- Thứ tự file, timestamp hoặc metadata trong archive khác nhau.
- Build script đọc biến môi trường hoặc secret để thay nội dung package.
- Một dependency không được pin hoặc registry trả về phiên bản khác.
- Build diễn ra trên runner có toolchain khác nhau.

Khi đó, test ở staging không còn là bằng chứng trực tiếp cho artifact chạy ở production. Việc điều tra cũng khó hơn vì không thể đối chiếu bằng digest.

### 3.1. Khi nào artifact khác nhau là có chủ đích?

Một số hệ thống tạo artifact riêng theo platform, kiến trúc CPU hoặc runtime. Điều này có thể hợp lệ nếu mỗi artifact được xác định rõ và có ma trận kiểm thử tương ứng. Tuy nhiên, không nên âm thầm build khác nhau chỉ vì target environment khác nhau.

Nếu thật sự cần artifact riêng:

- Ghi rõ platform/variant và digest từng artifact.
- Chứng minh mỗi variant được build từ source revision tương ứng.
- Chạy test trên đúng variant sẽ deploy.
- Gắn từng variant với promotion policy và release record.
- Không tuyên bố cùng artifact nếu digest khác nhau.

Với container multi-platform, có thể giữ một image index digest chung và để runtime chọn platform manifest tương ứng, miễn pipeline kiểm soát rõ các manifest con.

## 4. Registry và quy tắc bất biến

Artifact registry là kho lưu trữ package hoặc image để CI/CD sử dụng. Registry cần hỗ trợ quyền truy cập, retention, audit và khả năng truy xuất theo digest.

### 4.1. Tách repository theo mục đích

Có thể tổ chức repository theo service hoặc domain:

~~~text
registry.example.com/platform/order-api
registry.example.com/platform/catalog-api
registry.example.com/platform/web-frontend
~~~

Không nhất thiết tạo repository riêng cho dev, staging và production. Một repository chung với digest bất biến giúp cùng artifact được tham chiếu ở nhiều môi trường. Quyền pull/promotion có thể được phân theo identity của pipeline và target.

### 4.2. Không ghi đè artifact đã phát hành

Quy tắc nên áp dụng:

- Tag release đã phát hành không được ghi đè.
- Digest được dùng làm identity chính trong deployment record.
- Quyền push và quyền promote được tách biệt khi cần.
- Artifact đã được production sử dụng cần có retention phù hợp.
- Xóa artifact phải xét thời gian rollback và yêu cầu audit.
- Registry cần log ai push, pull, tag, delete hoặc thay đổi policy.

Nếu registry không hỗ trợ immutable tag, pipeline cần dùng digest và policy kiểm soát tag. Digest không thay thế kiểm soát quyền xóa; artifact có thể vẫn không truy xuất được nếu bị xóa khỏi registry.

### 4.3. Retention và khả năng rollback

Artifact của phiên bản trước cần được giữ trong thời gian tổ chức cam kết hỗ trợ rollback. Retention nên xét:

- Số release được giữ.
- Thời gian hỗ trợ từng release.
- Thời hạn audit/compliance.
- Khả năng khôi phục từ backup registry.
- Dependency hoặc base image có thể đã bị thu hồi.

Không nên cleanup artifact cũ ngay sau khi release mới thành công nếu rollback window vẫn mở.

## 5. Cấu hình theo môi trường không làm thay đổi artifact

Cùng một artifact thường cần kết nối đến endpoint và tài nguyên khác nhau ở từng môi trường. Ví dụ:

- Development dùng database local hoặc dev database.
- Test dùng database và dependency riêng.
- Staging dùng sandbox hoặc hệ thống mô phỏng production.
- Production dùng endpoint, identity và quota thật.

Các giá trị này thuộc cấu hình triển khai hoặc runtime, không nên được đóng cứng vào artifact nếu có thể cung cấp bên ngoài.

### 5.1. Phân loại cấu hình

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Runtime config | Port, log level, timeout, feature flag | Config file hoặc config service theo môi trường |
| Endpoint | Database host, API URL, broker address | Environment-specific configuration |
| Secret | Password, token, private key | Secret manager hoặc workload identity |
| Resource policy | Replica, CPU/memory, autoscaling | Manifest/overlay hoặc platform policy |
| Business policy | Giới hạn nghiệp vụ, tỷ lệ rollout | Config được review và version hóa |
| Deployment metadata | Target, release ID, digest | Release manifest hoặc deployment record |

Không nên đưa production password, API key hoặc certificate private key vào image layer, build argument có thể bị lưu lại, hoặc source repository. Artifact cần giữ cùng identity; secret được cấp ở runtime theo quyền và target.

### 5.2. Externalized configuration

Ví dụ một release manifest tham chiếu cùng image digest nhưng cấu hình khác theo môi trường:

~~~yaml
artifact:
  image: registry.example.com/order-api@sha256:8b1f...d920
  source_revision: 7d92a1f
  build_id: build-1842

targets:
  staging:
    replicas: 2
    config_ref: config://order-api/staging/rev-18
    secret_ref: secret://order-api/staging
  production:
    replicas: 6
    config_ref: config://order-api/production/rev-42
    secret_ref: secret://order-api/production
~~~

Đây là ví dụ minh họa, không phải schema chuẩn của một công cụ cụ thể. Điểm quan trọng là image digest không đổi, còn config reference và secret reference được chọn theo target.

### 5.3. Config revision cũng cần được truy vết

Nếu artifact giữ nguyên nhưng config production thay đổi, hành vi runtime vẫn có thể khác. Vì vậy, release record nên lưu:

- Artifact digest.
- Config revision/hash.
- Secret version hoặc secret reference, không lưu secret value.
- Feature flag snapshot hoặc revision.
- Infrastructure/manifest revision.
- Target environment identity.

Điều này giúp điều tra được sự khác biệt do code hay do cấu hình.

## 6. Provenance, SBOM và chữ ký artifact

Digest cho biết nội dung artifact. Để đánh giá artifact có đáng tin cậy hay không, cần thêm bằng chứng về nguồn gốc và quá trình tạo ra nó.

### 6.1. Build provenance

Provenance mô tả artifact được tạo ra như thế nào và từ những đầu vào nào. Tùy hệ thống, bằng chứng có thể gồm:

- Source repository và commit.
- Build workflow hoặc pipeline identity.
- Builder image/toolchain.
- Dependency và base image.
- Build parameters.
- Thời điểm và môi trường build.
- Artifact digest được tạo ra.

Provenance cần được tạo bởi builder hoặc hệ thống có danh tính tin cậy. Một file JSON do người dùng tự khai báo không tự chứng minh được build đã diễn ra như mô tả.

### 6.2. SBOM

Software Bill of Materials liệt kê các thành phần phần mềm được đóng gói, ví dụ thư viện, package, phiên bản và quan hệ phụ thuộc. SBOM giúp đánh giá thành phần có lỗ hổng hoặc giấy phép cần xem xét.

SBOM nên gắn với artifact digest. Nếu artifact thay đổi, SBOM cũ có thể không còn mô tả đúng nội dung. Có thể dùng định dạng như SPDX hoặc CycloneDX tùy công cụ và yêu cầu.

### 6.3. Signature và attestation

Chữ ký số giúp xác minh artifact hoặc statement được ký bởi identity được tin cậy và nội dung chưa bị thay đổi sau khi ký. Attestation có thể chứa tuyên bố về build, test, scan hoặc policy result.

Khi promotion:

1. Xác định digest đích.
2. Tìm signature và attestation gắn với digest.
3. Xác minh signer identity và trust policy.
4. Xác minh provenance chỉ ra source/workflow được phép.
5. Kiểm tra SBOM và kết quả security policy.
6. Từ chối promotion nếu bằng chứng thiếu, sai digest hoặc không hợp lệ theo policy.

Không nên xác minh chữ ký chỉ bằng cách kiểm tra có file signature. Cần xác minh cryptographic signature, identity, issuer, thời hạn và policy tin cậy.

### 6.4. Bằng chứng test phải gắn với đúng artifact

Một test report chỉ có ý nghĩa đối với artifact mà test đã thực thi. Release evidence cần gắn:

- Artifact digest.
- Test suite và test run ID.
- Environment/test data revision.
- Kết quả và thời điểm chạy.
- Phiên bản test harness.
- Policy version hoặc threshold áp dụng.

Nếu test chạy trên image tag mutable rồi tag bị ghi đè, khó chứng minh test report áp dụng cho digest production. Vì vậy, test nên lấy artifact theo digest hoặc ghi lại digest thực tế đã được test.

## 7. Promotion gate giữa các môi trường

Promotion gate là tập điều kiện cần đạt trước khi cùng artifact được đưa đến môi trường tiếp theo. Gate có thể tự động hoặc cần người phê duyệt.

### 7.1. Gate ở từng giai đoạn

| Giai đoạn | Kiểm tra thường gặp | Bằng chứng |
|---|---|---|
| Build | Compile, unit test, lint, static analysis | Build record và test report |
| Artifact publication | Digest, signature, provenance, SBOM | Registry metadata và attestations |
| Integration/test | Contract test, integration, migration test | Test run gắn digest |
| Staging | Smoke, performance, security, operational readiness | Staging verification record |
| Production approval | Change window, risk, owner, approval | Approval record và release plan |
| Post-deploy | Runtime digest, health, SLI/SLO, business check | Deployment verification evidence |

Gate cần có điều kiện pass/fail rõ. Nếu hệ thống quan sát mất dữ liệu hoặc không đủ số mẫu, kết quả nên là inconclusive/pause thay vì tự động coi là pass.

### 7.2. Promotion không đồng nghĩa auto-deploy mọi môi trường

Một pipeline có thể tự động promote đến test và staging, nhưng yêu cầu phê duyệt trước production. Phê duyệt cần gắn với:

- Artifact digest.
- Target environment.
- Config/manifest revision.
- Thời hạn hiệu lực.
- Phạm vi và chiến lược rollout.

Nếu artifact hoặc plan thay đổi sau approval, cần review lại theo chính sách. Không nên dùng approval cũ cho một digest khác.

### 7.3. Tái sử dụng kết quả kiểm tra có giới hạn

Một số bằng chứng có thể tái sử dụng giữa môi trường nếu artifact digest không đổi, ví dụ unit test, static analysis hoặc SBOM. Các kiểm tra phụ thuộc môi trường vẫn cần chạy lại:

- Endpoint và network connectivity.
- Secret access và identity.
- Database migration readiness.
- Capacity và quota.
- Smoke test và health check.
- Policy hoặc compliance riêng của production.

Build-once không có nghĩa verify-once. Artifact giữ nguyên, nhưng môi trường đích có điều kiện khác nhau và cần preflight/post-deploy verification phù hợp.

## 8. Ví dụ pipeline promotion cùng digest

Ví dụ dưới đây minh họa cấu trúc pipeline ở mức khái niệm:

~~~yaml
release:
  source_revision: 7d92a1f
  artifact:
    repository: registry.example.com/order-api
    digest: sha256:8b1f...d920
    tag: 5.7.0
  evidence:
    build_id: build-1842
    sbom: sbom/order-api-5.7.0.cdx.json
    provenance: attestations/build-1842.json
    signature: signatures/sha256-8b1f.sig

promotion:
  - environment: test
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    gates:
      - integration-tests
      - contract-tests
  - environment: staging
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    gates:
      - smoke-tests
      - performance-policy
      - security-policy
  - environment: production
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    approval: required
    gates:
      - preflight
      - rollout-health
      - business-verification
~~~

Ví dụ này dùng cùng digest ở cả ba môi trường. Tên gate, cú pháp và cấu trúc YAML thực tế phụ thuộc CI/CD platform. Không lưu secret value trong release manifest.

### 8.1. Các bước pipeline chi tiết

1. **Checkout:** lấy source revision đã khóa.
2. **Build:** chạy builder với toolchain và dependency đã pin.
3. **Test:** chạy test cần thiết trước khi publish.
4. **Publish:** push artifact vào registry.
5. **Resolve identity:** lấy digest chính xác từ registry.
6. **Attest:** tạo SBOM, provenance và signature gắn digest.
7. **Test by digest:** triển khai test environment bằng digest đó.
8. **Promote:** truyền cùng digest sang staging sau khi gate đạt.
9. **Approve:** yêu cầu approval theo release digest và target.
10. **Deploy production:** triển khai cùng digest với config production.
11. **Verify:** xác nhận runtime digest và các health/business gate.
12. **Record:** lưu toàn bộ release evidence.

## 9. Kiểm tra cùng artifact thực sự đang chạy

Pipeline có thể khai báo đúng digest nhưng runtime vẫn chạy image khác do tag bị resolve lại, cache, manifest sai hoặc thao tác thủ công. Vì vậy, cần kiểm tra actual state sau deploy.

### 9.1. Kiểm tra ở cấp workload

Với container platform, có thể đọc image reference trong workload spec và image identity mà runtime báo cáo. Cần hiểu sự khác nhau giữa:

- Image reference được khai báo trong manifest.
- Digest của image index.
- Digest của platform-specific manifest.
- Image ID do runtime hiển thị.

Đối chiếu cần dựa trên semantics của registry và runtime. Không nên so sánh chuỗi không cùng cấp rồi kết luận sai artifact.

### 9.2. Kiểm tra theo release metadata

Một deployment record nên liên kết:

- Release ID.
- Artifact repository và digest.
- Source revision.
- Build ID.
- Config revision.
- Target environment.
- Deployment ID.
- Runtime-observed image identity.
- Rollout result và thời điểm.

Nếu runtime digest khác digest được phê duyệt, cần pause hoặc điều tra trước khi đánh dấu release thành công.

### 9.3. Phát hiện tag drift

Tag drift xảy ra khi tag đã từng trỏ đến một digest nhưng sau đó được cập nhật để trỏ sang digest khác. Có thể giảm rủi ro bằng:

- Dùng digest trong deployment manifest.
- Bật immutable tag policy nếu registry hỗ trợ.
- Giới hạn quyền ghi đè tag.
- Lưu digest lúc publish và lúc deploy.
- Audit thay đổi tag.
- Kiểm tra runtime identity sau deploy.

## 10. Cùng artifact nhưng môi trường vẫn khác nhau

Giữ cùng digest giúp kiểm soát nội dung phần mềm, nhưng không làm mọi yếu tố runtime giống nhau. Hành vi có thể khác do:

- Cấu hình hoặc feature flag.
- Secret và service identity.
- Phiên bản database hoặc dependency.
- Quy mô và topology.
- Dữ liệu và traffic.
- Network policy, TLS certificate hoặc DNS.
- Quyền truy cập và quota.

Vì vậy, khi test staging đạt nhưng production lỗi, không nên mặc định artifact bị thay đổi. Cần so sánh config revision, target metadata, dependency version, data shape và runtime observations.

### 10.1. Config drift

Nếu cùng artifact nhưng config staging và production khác nhau, cần ghi rõ các khác biệt được chấp nhận. Một config revision mới ở production sau approval cũng cần được ghi vào release record.

### 10.2. Secret và identity

Secret không nên nằm trong artifact. Mỗi môi trường dùng secret reference và workload identity phù hợp. Release evidence chỉ ghi version/reference hoặc metadata cần thiết, không ghi secret value.

### 10.3. Migration và compatibility

Cùng artifact không bảo đảm database schema đã sẵn sàng. Migration phải được quản lý riêng, có thứ tự và tương thích với các phiên bản có thể cùng chạy. Release record cần chỉ rõ migration đã chạy, schema version và kết quả xác minh.

## 11. Rollback bằng artifact identity đã biết

Khi release mới gây lỗi, rollback cần chọn artifact digest của release trước đó đã được kiểm chứng. Không nên chỉ triển khai lại một tag như latest hoặc stable vì tag có thể đã đổi.

Một quy trình rollback:

1. Xác định release ổn định trước đó từ deployment history.
2. Lấy artifact digest và config revision tương ứng.
3. Kiểm tra artifact còn trong registry và signature/provenance còn hợp lệ.
4. Đánh giá compatibility với schema, session, cache, message và dependency hiện tại.
5. Chọn cấu hình rollback phù hợp với trạng thái production.
6. Chuyển traffic hoặc rollout về digest cũ.
7. Xác minh runtime digest, health, SLI và business state.
8. Ghi rollback event và nguyên nhân.

Rollback code không tự động đảo migration hoặc dữ liệu đã ghi. Cần tách rollback artifact khỏi phục hồi database/config/traffic và đánh giá từng phần.

### 11.1. Artifact retention là điều kiện rollback

Digest chỉ hữu ích nếu artifact vẫn tồn tại và có thể pull. Registry retention cần giữ các release trong rollback window, bao gồm image, package, chart và bằng chứng liên quan. Có thể lưu metadata lâu hơn artifact, nhưng khi cần rollback phải bảo đảm nội dung thực sự có thể phục hồi.

## 12. Bảo mật promotion pipeline

Promotion pipeline có quyền đưa phần mềm vào môi trường quan trọng, vì vậy cần bảo vệ cả artifact lẫn quy trình phê duyệt.

### 12.1. Tách quyền CI và CD

- CI có quyền build và publish vào repository phù hợp.
- CD có quyền pull artifact và deploy vào target được chỉ định.
- Production deployment identity có quyền tối thiểu cần thiết.
- Người phê duyệt không nhất thiết có quyền sửa artifact.
- Quyền xóa artifact và thay đổi retention được giới hạn riêng.

Không nên dùng một credential có quyền quản trị toàn bộ registry, cluster và production secret cho mọi job.

### 12.2. Bảo vệ pipeline definition

Pipeline definition, reusable workflow, runner image và deployment script là một phần của chuỗi cung ứng phần mềm. Cần:

- Review thay đổi pipeline như thay đổi code.
- Pin action/plugin theo version hoặc digest phù hợp.
- Hạn chế quyền runner và tách runner cho môi trường nhạy cảm.
- Không chạy code không tin cậy với production credential.
- Ghi audit cho approval và deployment.
- Bảo vệ artifact và attestation khỏi bị thay thế.

### 12.3. Promotion policy

Policy có thể yêu cầu:

- Digest phải tồn tại trong registry được phép.
- Signature đến từ signer identity được tin cậy.
- Provenance chỉ ra repository, branch và workflow được chấp nhận.
- SBOM không vi phạm ngưỡng vulnerability/license.
- Test evidence gắn đúng digest.
- Artifact được promote theo thứ tự môi trường hoặc có ngoại lệ được duyệt.
- Production target có approval và change window hợp lệ.

Nếu một policy fail, pipeline cần lưu lý do và evidence để điều tra; không nên bỏ qua gate bằng một biến môi trường không được audit.

## 13. Các lỗi thường gặp khi promote artifact

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Build lại source ở từng môi trường | Artifact khác nhau dù cùng commit | Build một lần và promote digest |
| Chỉ lưu tag | Tag có thể trỏ sang nội dung khác | Ghi và deploy bằng digest |
| Registry cho ghi đè release tag | Test evidence không còn khớp artifact | Immutable tag policy và digest verification |
| Test report không gắn digest | Không chứng minh được artifact production đã được test | Gắn report với digest/build ID |
| Cấu hình hoặc secret đóng trong image | Cùng artifact không thể dùng an toàn ở nhiều môi trường | Externalize config và secret |
| Dùng chung credential CI/CD | Runner hoặc job có quyền vượt phạm vi | Tách identity và least privilege |
| Promote dù signature/provenance thiếu | Artifact không có nguồn gốc tin cậy | Policy verification trước deploy |
| Cleanup artifact cũ quá sớm | Không thể rollback về release đã biết | Retention theo rollback window |
| Không kiểm tra runtime digest | Khai báo và thực tế có thể khác nhau | Post-deploy identity verification |
| Approval không gắn digest/target | Phê duyệt có thể bị tái sử dụng sai | Bind approval với release record cụ thể |
| Coi cùng digest là mọi môi trường giống nhau | Bỏ sót config, data và dependency drift | Ghi config revision và environment metadata |
| Không lưu deployment history | Khó xác định release trước đó | Lưu release/deployment record có thể truy xuất |

## 14. Checklist build-once, promote-many

### Build và artifact

- [ ] Source revision và build toolchain đã được xác định.
- [ ] Dependency và base image được pin theo policy.
- [ ] Artifact được build một lần cho release.
- [ ] Digest được lấy từ registry sau khi publish.
- [ ] Tag release không bị ghi đè hoặc pipeline dùng digest làm identity.
- [ ] Multi-platform image index và manifest con được hiểu đúng.

### Bằng chứng và bảo mật

- [ ] Test report gắn với đúng artifact digest.
- [ ] SBOM được tạo cho artifact.
- [ ] Provenance xác định source, builder và workflow.
- [ ] Signature/attestation được xác minh theo trust policy.
- [ ] CI và CD dùng identity có quyền tối thiểu.
- [ ] Không có secret value trong artifact hoặc release metadata.

### Promotion

- [ ] Mỗi môi trường nhận cùng artifact digest.
- [ ] Config, secret reference và resource policy được chọn theo target.
- [ ] Preflight và environment-specific gates đã đạt.
- [ ] Approval gắn với digest, target và plan revision.
- [ ] Không build lại artifact khi promote.
- [ ] Ngoại lệ được ghi nhận và có owner.

### Sau triển khai và rollback

- [ ] Runtime-observed image identity khớp digest được duyệt.
- [ ] Config revision và target metadata được lưu.
- [ ] Health, SLI/SLO và business verification đạt.
- [ ] Release evidence và deployment history có thể truy xuất.
- [ ] Artifact cũ còn trong registry theo rollback policy.
- [ ] Rollback compatibility với schema, session, cache và dependency đã được đánh giá.

## 15. Đo lường chất lượng quy trình promotion

Một số chỉ số hữu ích:

- **Artifact identity consistency:** tỷ lệ môi trường chạy đúng digest được phê duyệt.
- **Build-once compliance:** tỷ lệ release không tạo lại artifact giữa các môi trường.
- **Promotion lead time:** thời gian từ khi artifact đủ điều kiện đến khi được promote.
- **Gate pass/fail rate:** tỷ lệ release đạt hoặc bị chặn ở từng stage.
- **Provenance/signature verification rate:** tỷ lệ artifact có bằng chứng hợp lệ.
- **Runtime digest mismatch count:** số lần actual runtime khác digest trong release record.
- **Rollback artifact availability:** tỷ lệ release trước còn có thể pull trong rollback window.
- **Configuration drift count:** số khác biệt cấu hình ngoài kế hoạch giữa các môi trường.
- **Evidence completeness:** tỷ lệ release có đủ source, digest, test, approval và deployment record.

Chỉ số cần được đọc cùng mức độ rủi ro và loại ứng dụng. Promotion nhanh không có ý nghĩa nếu bỏ qua gate; build-once không đủ nếu runtime config không được kiểm soát; digest consistency cao không chứng minh dữ liệu và dependency tương thích.

## 16. Kết luận

Chuyển cùng danh tính artifact qua các môi trường giúp kết quả kiểm thử có thể gắn trực tiếp với nội dung đang chạy ở production. CI nên build và publish một lần, xác định digest, tạo SBOM/provenance/signature và gắn test evidence với digest đó. CD promote đúng digest qua từng target, áp dụng cấu hình riêng, chạy gate phù hợp và ghi lại release metadata.

Artifact identity cần được giữ bất biến; tag chỉ hỗ trợ con người đọc, còn digest là định danh nội dung. Cấu hình, secret, resource policy và migration được quản lý riêng theo môi trường. Sau deploy, cần xác minh runtime digest và trạng thái nghiệp vụ; khi rollback, dùng digest của release đã biết và kiểm tra tương thích dữ liệu. Cách tổ chức này giúp CI/CD có thể chứng minh artifact nào được build, kiểm thử, phê duyệt, triển khai và phục hồi.
