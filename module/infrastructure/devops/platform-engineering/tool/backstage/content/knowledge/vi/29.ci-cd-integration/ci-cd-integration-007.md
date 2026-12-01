# Triển khai staging rồi xác minh các luồng trọng yếu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế pipeline đưa một phiên bản Backstage từ pull request đến môi trường staging có thể kiểm thử.
2. Tạo artifact có định danh bất biến và triển khai đúng artifact đã được kiểm tra.
3. Chuẩn bị cấu hình, secrets, database và identity riêng cho staging.
4. Triển khai Backstage theo rolling update và kiểm tra readiness/liveness.
5. Xác minh các luồng Software Catalog, authentication/permission, Software Templates, TechDocs và CI/CD integrations.
6. Đọc log, metrics, traces và phân loại lỗi sau deployment.
7. Quyết định promote hoặc rollback dựa trên tiêu chí rõ ràng.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata ownership, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Một lần nâng cấp portal có thể ảnh hưởng đến đăng nhập, entity ingestion, tạo repository, tài liệu và trạng thái pipeline. Vì vậy staging cần xác minh các luồng này bằng tài khoản và tài nguyên thử nghiệm trước khi promote phiên bản lên production.

## 1. Vai trò của staging trong vòng đời phát hành

Staging là môi trường tiền production dùng để xác nhận một artifact, cấu hình và tập tích hợp có thể vận hành cùng nhau. Nó nên gần production về kiến trúc, phiên bản dependency, network policy, authentication, database engine và cách triển khai. Dữ liệu và credential phải được cô lập.

Một staging deployment tốt trả lời được bốn câu hỏi:

- Artifact có được build từ đúng commit và có thể truy xuất nguồn gốc không?
- Backend có khởi động, kết nối database, xác thực và phục vụ traffic không?
- Những luồng người dùng quan trọng có chạy xuyên suốt qua frontend, backend plugin và hệ thống ngoài không?
- Khi kiểm tra thất bại, nhóm vận hành có thể dừng rollout hoặc quay về phiên bản trước không?

Staging không phải nơi chạy lại toàn bộ unit test. Unit test và static checks chạy trong CI trước đó; staging tập trung vào hành vi tích hợp trên artifact đã đóng gói trong môi trường gần production.

### 1.1. Luồng phát hành

```mermaid
flowchart TD
    PR[Pull request] --> CI[Lint, typecheck, tests, config validation]
    CI --> BUILD[Build backend and frontend]
    BUILD --> IMAGE[Build and scan container image]
    IMAGE --> REG[Push immutable image to registry]
    REG --> PRE[Prepare staging config, secrets and database]
    PRE --> DEPLOY[Deploy staging]
    DEPLOY --> HEALTH[Readiness and liveness]
    HEALTH --> SMOKE[Smoke tests]
    SMOKE --> E2E[Critical flow tests]
    E2E --> OBS[Observe metrics, logs and traces]
    OBS --> GATE{Release gate passes?}
    GATE -->|Yes| PROMOTE[Promote same image digest]
    GATE -->|No| ROLLBACK[Rollback or stop rollout]
    PROMOTE --> PROD[Production rollout]
```

Một nguyên tắc quan trọng là build một lần rồi promote cùng artifact. Không build lại image riêng cho production từ cùng source commit vì kết quả có thể khác do dependency, build environment hoặc thời điểm tải package.

### 1.2. Phân biệt ba tầng kiểm tra

| Tầng | Mục đích | Ví dụ |
| --- | --- | --- |
| CI checks | Phát hiện lỗi code và cấu hình sớm | Lint, TypeScript, unit tests, config check |
| Deployment health | Xác nhận process và backend sẵn sàng nhận traffic | Startup, readiness/liveness, database connection |
| Business smoke/E2E | Xác nhận người dùng hoàn thành luồng quan trọng | Sign in, mở entity, tạo service thử, đọc TechDocs, xem CI status |

Một health endpoint trả 200 không chứng minh Catalog ingestion, OAuth callback hoặc Scaffolder publish action hoạt động. Cần kiểm tra từng luồng nghiệp vụ sau khi deployment đã sẵn sàng.

## 2. Chuẩn bị môi trường staging

### 2.1. Cô lập tài nguyên

Staging nên có:

- Namespace, deployment và service riêng.
- PostgreSQL database hoặc cluster riêng; không dùng chung database production.
- Object storage bucket/prefix riêng cho TechDocs và artifact.
- OAuth client, callback URL và test identity riêng.
- SCM sandbox organization/repository hoặc project thử nghiệm.
- CI/CD credentials chỉ có quyền đọc trạng thái hoặc chạy pipeline thử nghiệm.
- Secret store path và service account riêng.
- DNS/ingress riêng, ví dụ backstage-staging.company.example.

Không sao chép nguyên credential production sang staging. Nếu cần dữ liệu gần thực tế, tạo bản dữ liệu đã khử thông tin nhạy cảm hoặc dùng fixture do nhóm sở hữu.

### 2.2. Kiểm tra parity có chủ đích

Staging không cần giống production về dung lượng, nhưng cần giống về các yếu tố ảnh hưởng đến hành vi:

- Cùng Backstage release và lockfile.
- Cùng Node.js runtime và OS/container base image.
- Cùng loại database và migration strategy.
- Cùng auth provider class, sign-in resolver và permission policy.
- Cùng plugin set, integrations và TechDocs builder/publisher mode.
- Cùng ingress, TLS termination, proxy headers và service-to-service auth pattern.
- Resource limits đủ để phát hiện lỗi startup, memory hoặc concurrency.

Ghi rõ mọi khác biệt có thể ảnh hưởng kết quả. Ví dụ staging dùng bucket nhỏ hơn hoặc CI provider sandbox; điều đó cần được đưa vào test plan.

### 2.3. Chuẩn bị cấu hình và secrets

Tách cấu hình không nhạy cảm khỏi secret:

- app-config.yaml và app-config.staging.yaml chứa URL, plugin settings, auth environment, database client và TechDocs publisher.
- Secret store cung cấp database password, OAuth client secret, SCM token, cloud credentials và signing key.
- Không ghi secret vào repository, Docker image, ConfigMap hoặc pipeline log.
- Kiểm tra biến môi trường bắt buộc có mặt trước khi rollout.
- Giới hạn quyền đọc secret cho đúng workload identity.

Ví dụ cấu hình staging minh họa:

```yaml
app:
  baseUrl: https://backstage-staging.company.example

backend:
  baseUrl: https://backstage-staging.company.example
  database:
    client: pg
    connection:
      host: ${STAGING_DB_HOST}
      port: 5432
      database: backstage_staging
      user: ${STAGING_DB_USER}
      password: ${STAGING_DB_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/staging-postgres-ca.pem

auth:
  environment: staging

techdocs:
  builder: external
  publisher:
    type: awsS3
    bucketName: backstage-staging-techdocs
```

Đây là cấu hình minh họa. Cấu trúc auth provider, database connection, TechDocs publisher và secret reference phải khớp với Backstage release cùng hạ tầng đang dùng. Nếu auth provider yêu cầu callback URL riêng, đăng ký đúng URL staging tại identity provider.

### 2.4. Database và migration

Trước khi deploy:

1. Xác nhận database staging tồn tại và backend identity có quyền cần thiết.
2. Xác nhận backup/snapshot gần nhất và quy trình restore đã biết.
3. Kiểm tra migration mới có tương thích với phiên bản backend hiện tại không.
4. Ưu tiên migration kiểu expand-contract: thêm cột/bảng tương thích trước, chuyển ứng dụng, rồi mới loại bỏ schema cũ ở release sau.
5. Không chạy migration thủ công song song với nhiều backend replicas nếu plugin không có cơ chế coordination.
6. Kiểm tra thời gian migration và lock trên staging có dữ liệu đại diện.
7. Xác nhận rollback ứng dụng có thể chạy với schema sau migration.

Rollback container image không tự động rollback schema. Migration phá hủy hoặc đổi tên cột có thể làm phiên bản cũ không khởi động được; phải có kế hoạch dữ liệu riêng.

## 3. CI gates trước khi triển khai staging

Một pipeline Backstage nên kiểm tra code, cấu hình và artifact trước khi deploy.

### 3.1. Static checks và tests

Các lệnh thường dùng trong monorepo Backstage:

```bash
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn backstage-cli repo list-deprecations
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.staging.yaml
yarn build:all
yarn build-image
```

Giải thích:

- repo lint kiểm tra style, unused imports và lỗi lint trên các package.
- tsc:full chạy typecheck đầy đủ, không dựa vào incremental build.
- repo test chạy test suite của monorepo.
- repo list-deprecations giúp phát hiện API đã deprecated.
- config:check xác minh cấu trúc config theo schema; --lax cho phép biến môi trường chưa resolve trong CI và --strict vẫn kiểm tra schema.
- build:all tạo các bundle cần cho backend/frontend.
- build-image xác minh Docker image có thể đóng gói.

Tên script có thể khác theo template repository và Backstage version. Hãy kiểm tra scripts thực tế trong package.json của ứng dụng.

### 3.2. Kiểm tra cấu hình theo môi trường

Không đưa secret thật vào bước config validation. Dùng placeholder hoặc biến chưa resolve với chế độ lax, sau đó kiểm tra sự hiện diện của secret bằng secret manager ở bước deploy.

Nên có validation riêng cho:

- baseUrl của frontend/backend.
- auth environment và callback URL.
- database client, host, database name và TLS mode.
- plugin integrations và SCM host allowlist.
- TechDocs builder, publisher và bucket.
- permission policy và default auth policy.
- plugin bắt buộc phải có trong backend bundle.

### 3.3. Artifact, provenance và security scan

Sau khi build:

- Gắn commit SHA vào image tag để truy xuất source.
- Ghi nhận image digest từ registry.
- Tạo SBOM nếu tổ chức yêu cầu.
- Scan image và dependencies theo policy.
- Không dùng tag mutable như latest làm định danh duy nhất để promote.
- Lưu build logs, test report và scan report cùng release metadata.
- Chỉ deploy artifact đã qua gate.

Ví dụ quy ước:

```text
Image tag: registry.company.example/devops-backstage:<commit-sha>
Image digest: registry.company.example/devops-backstage@sha256:<digest>

Release record:
  commit: <commit-sha>
  imageDigest: sha256:<digest>
  ciRun: <pipeline-run-id>
  testReport: <artifact-reference>
  scanReport: <artifact-reference>
```

Không đặt secret trong image label, build argument hoặc release metadata.

## 4. Deploy staging

### 4.1. Triển khai image đã pin digest

Kubernetes Deployment nên tham chiếu image digest đã được build và scan. Ví dụ phần container:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.company.example/devops-backstage@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: backend
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-staging-secrets
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: backend
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 6
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: backend
            initialDelaySeconds: 30
            periodSeconds: 20
            timeoutSeconds: 3
            failureThreshold: 3
```

Manifest cần được điều chỉnh theo port, securityContext, resources, service account, ingress và deployment conventions của cluster. Không dùng ví dụ này như một manifest production hoàn chỉnh.

### 4.2. Readiness và liveness

Backstage new backend cung cấp:

- /.backstage/health/v1/readiness: cho biết backend đã sẵn sàng phục vụ traffic.
- /.backstage/health/v1/liveness: cho biết process backend còn sống.

Readiness thất bại thì orchestrator có thể ngừng đưa traffic vào pod. Liveness thất bại liên tục có thể khiến pod bị restart.

Không cấu hình liveness phụ thuộc vào mọi hệ thống ngoài như SCM, CI provider hoặc object storage. Một sự cố tạm thời ở provider không nên tạo vòng restart toàn backend. Hãy quyết định readiness có cần phụ thuộc database hay service thiết yếu dựa trên semantics của health service và yêu cầu ứng dụng.

### 4.3. Theo dõi rollout

Các lệnh Kubernetes thường dùng:

```bash
kubectl -n backstage-staging rollout status deployment/backstage
kubectl -n backstage-staging get pods -o wide
kubectl -n backstage-staging describe deployment backstage
kubectl -n backstage-staging logs deployment/backstage --since=15m
```

Nếu rollout không hoàn tất:

1. Xem pod đang Pending, ImagePullBackOff, CrashLoopBackOff hay readiness failed.
2. Kiểm tra event của namespace và log container.
3. Xác minh image digest, pull permission và architecture.
4. Kiểm tra secret mount, config, database connectivity và auth configuration.
5. Kiểm tra migration error trước khi tăng replica hoặc restart liên tục.
6. Dừng rollout nếu có dấu hiệu lỗi dữ liệu hoặc side effect.

### 4.4. Kiểm tra health bằng HTTP

Từ máy hoặc runner có network tới staging:

```bash
curl --fail --silent --show-error \
  https://backstage-staging.company.example/.backstage/health/v1/readiness

curl --fail --silent --show-error \
  https://backstage-staging.company.example/.backstage/health/v1/liveness
```

Nếu endpoint chỉ truy cập nội bộ, chạy curl từ pod hoặc qua port-forward. Không mở health endpoint ra Internet rộng hơn mức cần thiết; dùng ingress/network policy phù hợp.
 
## 5. Smoke test sau deployment

Smoke test là tập kiểm tra nhỏ, chạy nhanh, xác nhận các chức năng nền tảng vẫn hoạt động sau rollout. Chạy sau khi readiness thành công và trước khi cho nhóm thử nghiệm rộng hơn truy cập.

### 5.1. Kiểm tra frontend và backend

- Mở staging URL qua ingress và xác nhận TLS certificate hợp lệ.
- Tải trang chủ, static assets và route của các plugin chính.
- Xác nhận frontend gọi đúng backend base URL, không gọi nhầm production.
- Kiểm tra browser console và network tab không có lỗi JS, CORS hoặc 401/403 bất thường.
- Kiểm tra backend health endpoints và xác nhận response đến đúng service.

Không chỉ kiểm tra trang chủ trả 200; một bundle frontend có thể tải được trong khi API plugin phía sau đang lỗi.

### 5.2. Kiểm tra Software Catalog

Chọn một tập entity staging đã biết trước, ví dụ Component, API, Resource và Group:

1. Mở Catalog và tìm entity theo tên.
2. Mở entity detail và xác nhận metadata, owner, lifecycle, system và relations.
3. Mở tab API/Dependencies hoặc các tab plugin gắn với entity nếu có.
4. Kiểm tra entity source/location và thời điểm refresh.
5. Sửa một metadata fixture trong repository sandbox, chờ provider/refresh xử lý rồi xác nhận Catalog phản ánh thay đổi.
6. Kiểm tra entity processing errors và backend logs nếu entity không xuất hiện.

Catalog là hệ thống eventually consistent. Một thay đổi source không nhất thiết xuất hiện ngay tức thì; test cần có timeout hợp lý và phân biệt ingestion delay với processing error.

### 5.3. Kiểm tra Authentication và Permission

Dùng ít nhất hai test identity đại diện cho hai vai trò:

- Developer thông thường.
- Platform maintainer hoặc operator.

Kiểm tra:

- Đăng nhập qua đúng identity provider staging.
- User identity được resolve thành đúng Backstage user entity.
- Group membership và ownership được đồng bộ như mong đợi.
- Developer truy cập được trang và action được phép.
- Developer bị từ chối khi thử action chỉ dành cho operator.
- Operator thực hiện được thao tác quản trị được cấp quyền.
- API trả 401 khi thiếu authentication và 403 khi đã xác thực nhưng không đủ quyền, nếu policy áp dụng như vậy.
- Sign-out/session expiry hoạt động và không giữ session production.

Không chỉ kiểm tra nút trên giao diện bị ẩn. Gọi API hoặc action tương ứng với identity không đủ quyền để xác nhận backend policy thực sự chặn.

### 5.4. Kiểm tra Software Templates và Scaffolder

Chọn template thử nghiệm tạo một service repository trong SCM sandbox:

1. Mở trang Create và xác nhận template mong đợi hiển thị.
2. Mở form và kiểm tra required fields, enum, defaults và validation.
3. Đi tới review page và xác nhận các input quan trọng hiển thị đúng.
4. Chạy template bằng tên repository duy nhất dành cho staging.
5. Theo dõi task cho tới trạng thái terminal và kiểm tra step logs.
6. Xác nhận repository được tạo trong đúng SCM organization/project.
7. Kiểm tra file skeleton, catalog-info.yaml, CI workflow và docs files.
8. Xác nhận Catalog ingest entity mới với owner và metadata đúng.
9. Xác nhận action không tạo repository ngoài sandbox hoặc sử dụng production credential.

Nếu template gọi cloud API hoặc deployment action, dùng project/namespace test có quota giới hạn. Không dùng nút Start Over để retry thao tác có side effect trước khi xác định task cũ đã tạo tài nguyên hay chưa.

### 5.5. Kiểm tra TechDocs

Với entity có docs đã được publish:

- Mở tab Docs từ entity page.
- Xác nhận trang TechDocs tải được và navigation đúng.
- Mở ít nhất một trang con và một asset (ảnh hoặc diagram).
- Kiểm tra version/content mới nhất đã được publish từ CI.
- Xác nhận staging dùng đúng bucket hoặc storage prefix.
- Nếu builder external, xác nhận CI đã chạy generate và publish; backend chỉ đọc site đã tạo.
- Kiểm tra log publisher và object storage khi docs trả 404.

Ví dụ hai lệnh trong CI job dùng TechDocs CLI và publisher S3:

```bash
npx @techdocs/cli generate --no-docker --source-dir ./repo --output-dir ./site
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/component/payments \
  --directory ./site
```

CI job cần cấp quyền ghi vào bucket staging và đặt entity reference đúng với entity trong Catalog. Không dùng bucket hoặc cloud credential production trong job staging.

Nếu dùng TechDocs local builder trong staging, ghi rõ đây là khác biệt so với production nếu production dùng external builder. Với deployment production khuyến nghị, build và publish docs từ CI giúp tách công việc generate khỏi backend request.

### 5.6. Kiểm tra CI/CD integration

Chọn một repository sandbox đã kết nối CI provider:

1. Mở entity page và tìm card/tab CI/CD tương ứng.
2. Xác nhận repository URL và project mapping đúng.
3. Trigger một pipeline an toàn hoặc dùng pipeline run fixture đã hoàn tất.
4. Xác nhận Backstage hiển thị trạng thái, branch, commit và thời điểm run.
5. Mở chi tiết run nếu plugin hỗ trợ và xác nhận link trỏ đúng CI system staging.
6. Kiểm tra webhook hoặc polling cập nhật trạng thái sau khi pipeline chạy.
7. Thử credential hết hạn hoặc thiếu quyền trong môi trường kiểm thử để xác nhận lỗi được ghi nhận rõ ràng.
8. Xác nhận token/secret không xuất hiện trong UI, log hoặc task output.

Tên route, card và dữ liệu trạng thái phụ thuộc CI/CD plugin đã cài. Xác định plugin owner và expected behavior trong test plan trước khi chạy.

### 5.7. Ma trận smoke test

| Luồng | Thao tác | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| Frontend/backend | Mở staging và gọi health | UI tải, API phản hồi | HTTP result, browser console |
| Catalog | Tìm entity fixture | Entity và metadata đúng | Entity ref, owner, relation |
| Ingestion | Cập nhật catalog-info fixture | Catalog cập nhật trong timeout | Entity refresh time, logs |
| Authentication | Sign in bằng test user | Identity được resolve đúng | User entity, session |
| Permission | Gọi action bị cấm | Backend từ chối | 403/policy audit |
| Scaffolder | Chạy template sandbox | Task completed và repo tạo đúng | Task ID, repository URL |
| TechDocs | Mở docs của entity | Trang và assets tải được | Entity ref, page URL |
| CI/CD | Xem pipeline run | Trạng thái/commit đúng | Run ID, plugin view |
| Observability | Tìm trace/log theo task | Có correlation và lỗi rõ ràng | Trace ID, structured logs |

Mỗi test nên ghi lại timestamp, commit SHA, image digest, test identity, entity ref, task ID hoặc CI run ID tương ứng. Nhờ đó có thể đối chiếu chính xác lỗi với release đang thử.

## 6. End-to-end verification cho luồng tạo service

Một luồng E2E giá trị là đi từ form tới repository, Catalog, TechDocs và CI:

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage UI
    participant SF as Scaffolder
    participant SCM as SCM Sandbox
    participant CAT as Software Catalog
    participant CI as CI Provider
    participant TD as TechDocs Storage
    Dev->>UI: Sign in and open Create
    UI->>SF: Submit template parameters
    SF->>SCM: Create repository and files
    SCM-->>SF: Repository URL and commit
    SF-->>UI: Task completed and outputs
    SCM->>CAT: Publish catalog-info.yaml
    CAT-->>UI: Entity appears in Catalog
    SCM->>CI: Trigger pipeline
    CI->>TD: Generate and publish docs
    UI->>TD: Open entity TechDocs page
    TD-->>UI: Render published documentation
```

Luồng này kiểm tra các integration nối với nhau, không chỉ từng plugin riêng lẻ.

### 6.1. Điều kiện pass cho E2E

- Task Scaffolder hoàn tất, không có step nào bị skip ngoài dự kiến.
- Repository được tạo đúng organization, project và visibility.
- Default branch có catalog-info.yaml hợp lệ.
- Entity xuất hiện với namespace, owner và lifecycle mong đợi.
- CI pipeline được trigger từ commit mới và hoàn tất thành công.
- TechDocs site được generate/publish và mở được từ entity page.
- Các URL trả về đều trỏ staging/sandbox.
- Không có secret trong file, commit, task output hoặc log.

### 6.2. Cleanup sau E2E

Tạo danh sách resource test để cleanup có kiểm soát:

- Repository sandbox được tạo cho test run.
- Cloud resources hoặc deployment trong test namespace.
- Catalog fixture entity nếu nguồn fixture được quản lý riêng.
- Task logs/artifacts theo retention policy.
- TechDocs object/prefix chỉ khi không còn được test hoặc team khác sử dụng.

Không xóa resource chỉ dựa vào tên gần giống. Dùng task ID, commit SHA, resource ID hoặc label riêng của test run để xác định chính xác đối tượng do test tạo.

## 7. Kiểm tra API, plugin và integration quan trọng

Ngoài các luồng người dùng chính, chọn một API/endpoint đại diện cho mỗi plugin quan trọng:

- Catalog API trả entity fixture và filter đúng.
- Scaffolder API liệt kê task và trả trạng thái cho task test.
- Permission API/policy cho kết quả nhất quán với identity.
- Search trả kết quả cho entity vừa được ingest.
- CI/CD plugin trả dữ liệu từ provider đã cấu hình.
- Kubernetes plugin hiển thị cluster/resource được phép xem nếu portal cài plugin này.
- API plugin hiển thị OpenAPI metadata cho API entity fixture.
- Custom backend plugin trả response đúng và có auth/service-to-service policy.

Không cần gọi mọi endpoint của mọi plugin trong mỗi deployment. Chọn critical path theo mức độ sử dụng, quyền tác động và hậu quả nếu hỏng. Các plugin ít dùng có thể được kiểm tra theo lịch hoặc theo release riêng.

### 7.1. Kiểm tra tích hợp SCM

Xác minh:

- Host được chọn từ integration config staging.
- Repository URL được parse đúng provider/organization/project.
- Token có scope vừa đủ để thao tác cần test.
- Publish action tạo repository hoặc pull request đúng nơi.
- Catalog location đọc được catalog-info.yaml từ repository.
- Link trên entity page mở đúng repository và branch.

### 7.2. Kiểm tra CI webhook và polling

Nếu provider đẩy webhook:

- Kiểm tra webhook URL staging, signing secret và event subscription.
- Kiểm tra signature validation và replay protection nếu plugin hỗ trợ.
- Kiểm tra event delivery, retry và duplicate event.
- Xác nhận trạng thái cũ được cập nhật khi có event mới.

Nếu plugin polling:

- Kiểm tra schedule, API rate limit và token permission.
- Kiểm tra trạng thái cập nhật sau một chu kỳ polling.
- Xác nhận lỗi provider không làm backend restart hoặc queue backlog tăng liên tục.

### 7.3. Kiểm tra callback và URL ngoài

Một số tích hợp dùng callback, redirect hoặc webhook. Kiểm tra:

- External callback URL được đăng ký đúng với hostname staging.
- Reverse proxy chuyển đúng forwarded headers.
- Cookie có Secure/SameSite phù hợp.
- Redirect không quay về production.
- CORS chỉ cho origin cần thiết.
- Webhook secret staging khác production.
 
## 8. Quan sát sau deployment

Smoke test xác nhận chức năng tại một thời điểm. Observability giúp xác nhận hệ thống tiếp tục ổn định khi traffic, ingestion và scheduled task tăng.

### 8.1. Metrics

Backstage hỗ trợ OpenTelemetry ở backend. Các metric ví dụ có thể theo dõi:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| catalog_entities_count | Tổng số entity trong Catalog | Giảm đột ngột sau deploy |
| catalog.processed.entities.count | Số entity đã được xử lý | Backlog hoặc ingestion dừng |
| catalog.processing.duration | Thời gian xử lý entity | Tăng kéo dài |
| scaffolder.task.count | Số task Scaffolder | Đột biến task fail hoặc volume bất thường |
| scaffolder.task.duration | Thời gian chạy task | Tăng mạnh hoặc timeout |

Tên metric cụ thể có thể thay đổi theo plugin và version. Hãy kiểm tra metrics thực tế của deployment trước khi viết alert rule; không giả định mọi plugin đều phát ra toàn bộ metric trên.

Ngoài metric Backstage, theo dõi:

- HTTP request rate, latency và error rate.
- Node.js CPU, memory, event loop delay và process restarts.
- PostgreSQL connections, query latency, lock và pool acquire timeout.
- SCM/CI provider API latency, rate limit và error.
- TechDocs publish failures và object storage error.
- Kubernetes pod readiness, restarts và rollout status.

### 8.2. Structured logs và traces

Backend Backstage mặc định phát structured JSON logs trên stdout với các trường như service, plugin, level và message. Thu thập log theo pod, release, namespace và timestamp.

Với OpenTelemetry tracing:

- Gắn trace/correlation ID vào test run và task.
- Tìm trace của request sign-in, Catalog query hoặc Scaffolder task nếu instrumentation hỗ trợ.
- Đối chiếu span lỗi với backend plugin, database hoặc external provider.
- Không ghi token, authorization header, secret hay nội dung form nhạy cảm vào span attribute.

### 8.3. Phân biệt lỗi ứng dụng và lỗi phụ thuộc

| Triệu chứng | Hướng kiểm tra đầu tiên |
| --- | --- |
| Backend không readiness | Startup logs, config, database, plugin init |
| UI tải nhưng API 401 | Session, auth base URL, cookie, proxy |
| API 403 | Permission policy, user/group identity, resource condition |
| Catalog thiếu entity | Provider schedule, source URL, processing errors |
| Scaffolder task fail | Action step logs, SCM credentials, permissions, external API |
| TechDocs 404 | Entity docs annotation, CI generate/publish, bucket/prefix |
| CI status stale | Webhook delivery, polling schedule, provider API/rate limit |
| Latency tăng sau deploy | Database query, plugin init, external call, resource limits |

Không tăng timeout hoặc restart liên tục trước khi xác định lớp gây lỗi. Giữ lại release digest, trace ID, task ID và timestamp để có thể tái hiện.

## 9. Release gate: điều kiện promote staging

Định nghĩa gate trước khi bắt đầu test. Ví dụ:

| Gate | Điều kiện pass |
| --- | --- |
| Artifact | Image digest khớp release record và security scan đạt policy |
| Deployment | Rollout hoàn tất, pod ổn định, readiness/liveness đạt |
| Database | Migration hoàn tất, không có lock/error bất thường |
| Authentication | Test identities sign in và resolve đúng |
| Permission | Luồng allowed và denied đều cho kết quả mong đợi |
| Catalog | Entity fixtures tồn tại, metadata/relations đúng |
| Scaffolder | Template sandbox hoàn tất và tạo đúng repository |
| TechDocs | Site và assets đọc được từ storage staging |
| CI/CD | Pipeline run hoặc webhook/polling cập nhật đúng trạng thái |
| Observability | Không có regression vượt ngưỡng đã định nghĩa |
| Security | Không lộ secret, không gọi nhầm production endpoint |
| Operations | Có rollback owner, image cũ và phương án schema recovery |

Ngưỡng latency, error rate, thời gian chờ Catalog ingestion và thời gian hoàn tất Scaffolder phải được xác định từ SLO hoặc baseline của tổ chức. Không dùng một con số chung cho mọi Backstage installation.

### 9.1. Quy tắc dừng rollout

Dừng rollout và không promote nếu:

- Readiness không ổn định hoặc pod restart liên tục.
- Database migration lỗi hoặc làm mất tương thích với phiên bản trước.
- Người dùng đăng nhập sai identity hoặc permission bị mở rộng ngoài ý muốn.
- Template tạo resource sai project/organization hoặc dùng credential production.
- Catalog mất entity quan trọng hoặc ingestion error tăng bất thường.
- TechDocs/CI integration không hoạt động trong critical path.
- Secret xuất hiện trong log, task output, repository hoặc artifact.
- Có dấu hiệu data corruption, duplicate side effect hoặc security regression.

Không đánh dấu release pass chỉ vì phần lớn test xanh nếu một luồng có tác động bảo mật hoặc dữ liệu thất bại.

## 10. Rollback và khôi phục

### 10.1. Rollback ứng dụng

Khi release gate thất bại:

1. Dừng promote và thông báo release owner.
2. Ghi lại image digest, deployment revision, task ID và lỗi quan sát được.
3. Xác định lỗi chỉ nằm ở ứng dụng hay đã thay đổi dữ liệu/schema.
4. Nếu schema tương thích ngược, triển khai lại image digest trước đó.
5. Theo dõi readiness, error rate và các smoke test bị ảnh hưởng.
6. Xác nhận các side effect của Scaffolder hoặc CI pipeline không bị lặp lại khi retry.
7. Mở incident/change record và giữ log phục vụ phân tích.

Ví dụ Kubernetes có thể undo deployment revision:

```bash
kubectl -n backstage-staging rollout history deployment/backstage
kubectl -n backstage-staging rollout undo deployment/backstage
kubectl -n backstage-staging rollout status deployment/backstage
```

Trong pipeline chuẩn, rollback bằng cách pin lại image digest đã biết tốt thường dễ kiểm soát hơn phụ thuộc vào revision number. Hãy dùng phương thức phù hợp với công cụ release của tổ chức.

### 10.2. Database migration và rollback

Rollback ứng dụng không đồng nghĩa rollback database. Với migration:

- Ưu tiên migration tương thích ngược qua ít nhất một release.
- Không xóa cột hoặc đổi kiểu dữ liệu trước khi tất cả phiên bản ứng dụng không còn dùng schema cũ.
- Nếu migration có destructive change, phải có backup và restore rehearsal.
- Chỉ chạy down migration khi đã đánh giá việc mất dữ liệu và tính tương thích.
- Nếu không thể rollback schema an toàn, giữ schema mới và phát hành hotfix tương thích.

### 10.3. Side effect ngoài Backstage

Một template hoặc pipeline có thể đã tạo repository, pull request, cloud resource hoặc deployment trước khi task báo lỗi. Trước khi retry hoặc rollback:

- Kiểm tra task output và external resource ID.
- Kiểm tra provider có idempotency key hoặc operation history không.
- Xác định resource đã được tạo một phần hay hoàn tất.
- Dùng cleanup/compensation action đã được review.
- Không xóa tài nguyên production tự động chỉ vì task staging thất bại.

## 11. Promote cùng artifact lên production

Sau khi staging pass:

1. Đóng băng release record gồm commit SHA, image digest, scan report và test evidence.
2. Promote đúng image digest đã chạy trên staging.
3. Nạp production config và secrets từ secret manager production.
4. Xác nhận production database, auth provider, callback URL và TechDocs storage đã được provision.
5. Kiểm tra migration compatibility và backup.
6. Triển khai canary hoặc rolling update theo deployment policy.
7. Chạy health check và smoke test production có tính read-only hoặc side effect được kiểm soát.
8. Quan sát metrics/logs/traces trong release observation window.
9. Mở rộng rollout khi error rate và critical flows ổn định.
10. Ghi nhận release outcome và liên kết với change record.

Production smoke test nên hạn chế side effect. Không tạo repository hoặc deploy resource mới chỉ để test production nếu chưa có test plan và cleanup owner rõ ràng. Có thể dùng entity fixture và pipeline run read-only/đã được phê duyệt.

### 11.1. Pseudocode pipeline

Ví dụ provider-neutral mô tả thứ tự stage; cú pháp thực tế cần chuyển sang GitHub Actions, GitLab CI, Jenkins hoặc hệ thống đang dùng:

```text
on pull_request:
  lint
  typecheck
  unit_tests
  config_check
  build_all
  build_image
  scan_image

on merge_to_release_branch:
  build_and_publish_immutable_image
  record_image_digest
  deploy_staging_using_digest
  wait_for_rollout
  check_readiness_and_liveness
  run_catalog_smoke
  run_auth_and_permission_smoke
  run_scaffolder_sandbox_flow
  verify_techdocs
  verify_ci_status_integration
  observe_metrics_and_logs
  require_release_approval
  promote_same_image_digest
  deploy_production
  run_production_read_only_smoke
```

Giữ approval ở đúng điểm release governance yêu cầu. Approval không thay thế bằng chứng test; người duyệt cần xem digest, test report, migration status và rollback plan.

## 12. Bài thực hành: triển khai DEVOPS_BACKSTAGE lên staging

**Bối cảnh:** Nhóm Platform Engineering chuẩn bị phát hành một phiên bản Backstage có thay đổi plugin Catalog, custom Scaffolder action và CI/CD integration. Bạn cần deploy staging và xác minh luồng tạo service từ form đến repository, Catalog, TechDocs và pipeline.

### Nhiệm vụ

1. Chọn commit SHA và chạy lint, typecheck, tests, config validation.
2. Build frontend/backend và container image.
3. Scan image, lưu SBOM nếu quy trình yêu cầu và ghi image digest.
4. Chuẩn bị namespace, PostgreSQL, bucket TechDocs và OAuth client staging.
5. Inject database, OAuth và SCM secrets từ secret manager.
6. Chạy migration tương thích ngược và kiểm tra trạng thái database.
7. Deploy đúng image digest vào staging.
8. Chờ rollout và kiểm tra readiness/liveness.
9. Sign in bằng developer và platform maintainer test identities.
10. Kiểm tra permission cho một thao tác được phép và một thao tác bị từ chối.
11. Tìm entity fixture trong Catalog, xác minh owner và relation.
12. Chạy template tạo repository trong SCM sandbox.
13. Xác nhận task status, repository content và Catalog ingestion.
14. Chạy CI pipeline sandbox và xác nhận trạng thái hiển thị trong Backstage.
15. Xác nhận TechDocs site được publish và mở từ entity page.
16. Thu thập logs, metrics, trace IDs và test evidence.
17. Đánh giá release gate; quyết định promote hoặc rollback.
18. Dọn tài nguyên test theo danh sách resource ID đã ghi nhận.

### Mẫu ghi chép release

```markdown
# DEVOPS_BACKSTAGE Staging Release Report

## Release identity
- Release:
- Commit SHA:
- Image tag:
- Image digest:
- CI run:
- Deployment revision:
- Backstage version:

## Environment
- Staging URL:
- Namespace:
- Database:
- Auth provider:
- TechDocs bucket/prefix:
- SCM sandbox:
- CI provider:

## Pre-deploy gates
- Lint:
- Typecheck:
- Unit tests:
- Config validation:
- Build:
- Image scan:
- Migration compatibility:

## Deployment
- Rollout:
- Readiness:
- Liveness:
- Pod restarts:
- Database migration:
- Config/secrets validation:

## Critical flows
- Frontend/backend:
- Catalog entity:
- Catalog ingestion:
- Authentication:
- Permission allow:
- Permission deny:
- Scaffolder task ID:
- Sandbox repository:
- CI run ID:
- TechDocs entity/page:

## Observability
- Error rate:
- Latency:
- Catalog processing:
- Scaffolder duration:
- Database connections:
- Trace IDs:
- Relevant log references:

## Release decision
- Gate result:
- Known differences from production:
- Risks:
- Rollback image digest:
- Database recovery plan:
- Decision owner:
- Decision timestamp:
```

### Tiêu chí tự đánh giá

- Có thể truy xuất image digest về đúng commit và pipeline run.
- Staging dùng database, auth client, secret và storage riêng.
- Deployment hoàn tất và health probes hoạt động đúng.
- Catalog entity và ingestion được xác minh.
- Authentication identity và permission allow/deny được kiểm tra.
- Scaffolder tạo repository sandbox và task hoàn tất.
- CI status và TechDocs site hiển thị đúng trên entity.
- Có logs, metrics, traces và test evidence.
- Có release gate, rollback image và database recovery plan.
- Promote đúng artifact đã chạy trên staging.

## 13. Liên hệ với các năng lực DEVOPS_BACKSTAGE

Quy trình staging xác minh các thành phần của developer portal cùng vận hành:

- **Software Catalog:** xác nhận entity ingestion, ownership và relations không bị regression.
- **Software Templates:** xác nhận form, action, publish và task logs hoạt động trong sandbox.
- **TechDocs:** xác nhận CI generate/publish và portal đọc được tài liệu.
- **Authentication và Permission:** xác nhận user identity, group membership và policy.
- **CI/CD integrations:** xác nhận pipeline status, webhook hoặc polling cập nhật đúng.
- **Plugin ecosystem:** xác nhận frontend route, backend API và external dependency.
- **Platform operations:** xác nhận database, health checks, observability, deployment và rollback.

Staging chỉ có giá trị khi test phản ánh đúng hành vi người dùng và quyền thực tế. Gắn mỗi kết quả với commit, image digest, identity, entity, task hoặc pipeline run sẽ giúp nhóm phát hành quyết định dựa trên bằng chứng và khôi phục có kiểm soát.

## Tài liệu tham khảo

Tài liệu Backstage chính thức:

- [Setting up CI](https://backstage.io/docs/getting-started/ci/): lint, typecheck, tests, deprecation checks, config validation và build.
- [Deploying Backstage to production](https://backstage.io/docs/next/golden-path/deployment/): Docker image, PostgreSQL, authentication, deployment và monitoring.
- [Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Backstage stateless deployment, external PostgreSQL, Kubernetes resources và rollout.
- [Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): readiness và liveness endpoints.
- [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/): OpenTelemetry, metrics, structured logs và health checks.
- [Software Templates](https://backstage.io/docs/features/software-templates/): template execution và task lifecycle.
- [Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): test custom action và mock context.
- [Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): build/publish TechDocs từ CI.
- [TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/): local/external builder và publisher.
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): mapping external identity sang Backstage user.
- [Authentication Troubleshooting](https://backstage.io/docs/auth/troubleshooting/): lỗi provider và sign-in resolver.
- [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): Catalog ingestion, processing và entity errors.
