# Tạo môi trường tạm theo pull request để chạy DAST

Một thay đổi mã nguồn trong **pull request (PR)** có thể vượt qua unit tests, Semgrep và CodeQL nhưng vẫn xuất hiện lỗ hổng khi ứng dụng thực sự chạy: cấu hình session cookie khác dự kiến, phân quyền tenant thiếu ở API mới, redirect rò token, CORS sai hoặc gateway trả response chứa stack trace. Để phát hiện sớm những lỗi này, nhóm DevSecOps có thể dựng **môi trường tạm (ephemeral/preview environment)** cho từng PR, triển khai bản build của PR, tạo dữ liệu giả, chạy **DAST bằng OWASP ZAP**, lưu báo cáo và **dọn toàn bộ tài nguyên** sau khi kiểm thử.

Khác với một staging environment dùng chung, preview environment phải có **danh tính, phiên bản, cấu hình, tài nguyên và vòng đời rõ ràng**. Một PR được cập nhật nhiều lần, hai PR có thể chạy song song, một job có thể bị hủy khi có commit mới, và bản build của PR chứa mã chưa đáng tin cậy. Vì vậy, “tạo namespace rồi chạy ZAP” chỉ là một phần của bài toán; phần khó hơn là **cách ly code chạy thử, quản lý credentials, giới hạn mạng, kiểm auth/coverage, cleanup và tiêu chí PASS/FAIL thực chất**.

Bài thuộc chương **Tích hợp CI/CD** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt **SAST** (phân tích tĩnh bằng Semgrep/CodeQL) với **DAST** (kiểm thử khi ứng dụng chạy bằng ZAP), chọn kỹ thuật phát hiện phù hợp, đọc và xác minh finding, xử lý false positive và triển khai các phép kiểm trong pipeline. Trọng tâm bài là **tạo môi trường tạm theo pull request để chạy DAST**. Ví dụ mô tả một dự án API/web giả lập với GitHub Actions, Docker Compose và phương án Kubernetes, cần điều chỉnh trước khi áp dụng cho hạ tầng thật.

**Mục tiêu học tập:**

- Trình bày vòng đời **PR event → build → provision → deploy → readiness → seed → authenticate → DAST → report → gate → destroy**.
- Phân biệt preview **mỗi PR**, preview **mỗi commit/run** và staging chung; chọn mô hình tránh race và phù hợp chi phí.
- Thiết kế cô lập theo **compute, network, database, identity, secrets, storage, DNS, logs và quyền truy cập**; hiểu **Kubernetes namespace không phải security boundary hoàn chỉnh**.
- Xây workflow CI mẫu chỉ dùng **PR cùng repository** và runner tạm không có secrets sản xuất; biết tại sao fork PR và **pull_request_target** cần xử lý đặc biệt.
- Dùng **Docker Compose service network + ZAP Baseline** để thu passive findings có giới hạn; biết chuyển sang **ZAP Automation Framework** với context, exclusions, authentication và report.
- Thiết kế **readiness gates, fixtures tenant A/B, quality thresholds, scan coverage**, TTL janitor và cleanup đáng tin cậy.
- Phân biệt **mức độ alert** với **scan thành công** và **rủi ro đã xác minh**; tích hợp SAST, DAST và security regression tests trước merge.

> **Giới hạn an toàn:** Chỉ cho DAST gửi request đến host/port/path thuộc môi trường được cấp quyền. Không dùng tài khoản, secret, dữ liệu hoặc DB production. Không cấp quyền cloud/Kubernetes production cho workflow thực thi mã từ PR chưa tin cậy. **ZAP Baseline vẫn spider và gửi request**, dù các alert của nó đến từ passive scanning; chỉ chạy active scan sau khi đánh giá side effects, tốc độ và phạm vi.

## 1. Preview environment là gì và tại sao cần cho DAST?

Một **preview environment** là bản triển khai ngắn hạn của ứng dụng ứng với một PR hoặc một run/build. Nó có thể gồm:

- Application image ở đúng commit hoặc merge ref cần kiểm.
- Database/schema/queue/cache tạm và dữ liệu fixture.
- Upstream stubs/mocks cho email, thanh toán, webhook và bên thứ ba.
- DNS/service URL có thể truy cập từ scanner nhưng **không phải public production endpoint**.
- User/tenant test riêng, auth test secrets ngắn hạn.
- Logs, metrics và request correlation phục vụ xác minh findings.
- Record về owner, PR ID, build digest, thời hạn và cleanup state.

**DAST cần runtime thật** vì nhiều lỗi không thể suy ra chỉ từ mã. Ví dụ CodeQL có thể tìm đường dữ liệu tới một sink nhưng không biết gateway đang chuyển 401 thành 200; ZAP có thể thấy response cuối cùng nhưng không biết logic object owner phía server. Preview giúp chạy DAST trên phiên bản sắp merge mà không đụng tài nguyên sản xuất.

### 1.1. SAST, integration security test và DAST bổ sung ra sao?

| Phương pháp | Chạy ở đâu | Phát hiện tốt | Điểm mù |
|---|---|---|---|
| **Semgrep** | Source checkout PR | Pattern/taint trong code, insecure APIs | Runtime auth/config, network |
| **CodeQL** | Database mã hoặc build PR | Data flow/source-sink theo language | Business authorization, gateway behavior |
| **Unit security tests** | Test process | Input/guard cụ thể | Full HTTP stack/ingress |
| **Integration security tests** | App + DB/service stub | Tenant isolation, side effects, state machine | External edge khác production |
| **DAST ZAP passive** | Traffic app đang chạy | Headers, cookies, information disclosure, misconfig | Không chứng minh hết BOLA/SQLi |
| **DAST ZAP active** | App đang chạy, có approval | Một số injection/runtime weakness | Có thể thay đổi dữ liệu, nhiều false positives |
| **Manual exploratory** | Preview UI/API | Business logic phức tạp, nhiều bước | Khó tự động mọi PR |

Mục tiêu của preview env **không phải thay mọi kiểm thử bằng ZAP**, mà tạo bối cảnh chạy thật cho các phép kiểm được cấp quyền và có thể tái lập.

## 2. Vòng đời preview environment theo PR

~~~mermaid
flowchart TD
    PR["PR opened / synchronized"] --> P["Validate trust & scope"]
    P --> B["SAST + build image"]
    B --> R["Provision unique ephemeral resources"]
    R --> D["Deploy app, DB, queue, stubs"]
    D --> H{"Readiness + exact build?"}
    H -- "Fail" --> X["INCOMPLETE + diagnostics"]
    H -- "Pass" --> S["Seed fake data + test identities"]
    S --> A["Verify authentication and coverage"]
    A --> Z["ZAP bounded scan"]
    Z --> T["Correlate alerts + side effects + report"]
    T --> G{"Quality gate"}
    G -- "Pass" --> C["PASS for documented scope"]
    G -- "Fail/review" --> F["FAIL / REVIEW / COVERAGE_GAP"]
    C --> U["Cleanup all preview resources"]
    F --> U
    X --> U
    U --> TTL["Janitor checks leaked resources"]
~~~

**Trình tự có ý nghĩa bảo mật.** Nếu chạy scanner trước khi DB được seed, có thể chỉ thấy trang login hoặc lỗi 503. Nếu dọn môi trường trước khi thu artifacts, mất bằng chứng. Nếu quên cleanup ở nhánh FAIL, môi trường bị bỏ quên với endpoint và credentials còn hoạt động.

### 2.1. Các trạng thái vận hành nên tách

~~~text
PREVIEW_REQUESTED
PROVISIONING
DEPLOYING
READY
SEEDING
SCAN_RUNNING
SCANNED
REPORTING
DESTROYING
DESTROYED

Exceptional:
  DEPLOY_FAILED
  SCAN_INCOMPLETE
  POLICY_BLOCKED
  CLEANUP_FAILED
  TTL_EXPIRED
~~~

**SCAN_INCOMPLETE không phải PASS**, kể cả khi không phát alert. **DESTROYED không phải SCANNED**, và cleanup thành công cũng không sửa findings.

## 3. Chọn mô hình preview: theo PR, theo commit hay theo run

| Mô hình | Định danh ví dụ | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **Mỗi PR** | pr-381 | URL cố định cho reviewer; giữ trạng thái tạm | Race khi nhiều run; dễ stale build |
| **Mỗi commit** | pr-381-a1b2c3d | Khớp source version; so được regressions | Tốn quota, cần TTL |
| **Mỗi workflow run** | pr-381-run-9021 | Tránh đè nhau; cleanup đơn giản | URL thay đổi, tốn startup |
| **Staging dùng chung** | staging-security | Ít chi phí provision | Test nhiễu, sai phiên bản/chia sẻ data |
| **Managed preview broker** | ID do broker cấp | Tự động DNS/TLS/TTL | Phụ thuộc platform/security defaults |

**Khuyến nghị cho lab:** dùng **mỗi run** trên runner tạm với Docker Compose, không cần cloud credentials. Với multi-service/Kubernetes, dùng **namespace mỗi PR hoặc run** có quyền/TTL/egress được kiểm soát.

### 3.1. Không dùng tên branch chưa kiểm để đặt resource

Một branch có thể có dấu gạch chéo, khoảng trắng, ký tự lạ, viết hoa hoặc tên trùng giữa forks. **Không dùng branch name trực tiếp để tạo shell command, hostname hoặc namespace**. Ưu tiên PR number, run ID, attempt và commit hash được kiểm, với tên phù hợp DNS label constraints.

### 3.2. Nhiều commit tạo rủi ro race

- Run cũ scan commit A trong khi PR chuyển sang B.
- Cleanup run A xóa preview B nếu dùng chung tên.
- Scan A comment như kết quả B.
- Test data run cũ nằm trong DB mới.
- **cancel-in-progress** có thể dừng job khi cleanup chưa xong.
- Runner crash khiến khối **always/finally** không chạy.

Cần **owner/run labels, concurrency controls và TTL janitor độc lập**, không chỉ dựa vào tên pr-381.

## 4. Threat model: PR code, scanner và hạ tầng có ranh giới riêng

~~~mermaid
flowchart LR
    U["PR code: lower trust"] --> B["CI build sandbox"]
    B --> IMG["Immutable build artifact"]
    IMG --> P["Isolated preview runtime"]
    T["Trusted provisioner/broker"] --> P
    Z["DAST runner: scoped"] --> P
    P --> DB["Ephemeral DB + fake data"]
    P --> STUB["Approved upstream stubs"]
    P -. "Denied by egress" .-> PROD["Production / internal network"]
    Z --> REP["Restricted scan reports"]
    T --> J["TTL janitor + audit"]
~~~

**Ranh giới quan trọng nhất:** mã PR có thể do người chưa đáng tin kiểm soát. Nếu chạy Dockerfile, build scripts, tests hoặc startup hooks trên runner có cloud secret, code ấy có thể cố đọc secret, metadata service, workspace, CI token, registry credentials hoặc mạng nội bộ. Tạo namespace Kubernetes **không tự chặn** hành vi này.

### 4.1. Ma trận tài sản phải cô lập

| Tài sản | Mục tiêu cô lập | Kiểm chứng |
|---|---|---|
| **Compute** | Process/container/runner tạm, non-root, resource limits | Không dùng host mounts/privileged container |
| **Network** | Preview/DAST chỉ tới đích duyệt, deny prod/internal egress | Egress logs, denied sink lab |
| **Database** | DB/schema/role tạm, không kết nối production | Test DB connection config |
| **Storage** | PVC/volume không chia sẻ datasets nhạy cảm | Per-run prefix/PVC, cleanup |
| **Identity** | Test users/tenant riêng, không SSO production | A/B login+authorization baselines |
| **Secrets** | Không có prod secrets; test keys scoped/short-lived | Policy audit, revoke/expiry |
| **DNS/TLS** | Preview host được kiểm soát, không giả domain khác | Host/issuer/route verification |
| **CI token** | Quyền tối thiểu theo event/job | permissions, OIDC trust conditions |
| **Reports** | Không public token/PII, retention ngắn | Sanitized report ACL |
| **Lifecycle** | Owner, TTL, cleanup state | Inventory và janitor |

Cô lập cần **defense in depth**: network deny, identity privilege thấp, DB test data và non-production secrets. Một lớp fail không có nghĩa mọi lớp còn lại đủ bảo vệ.

### 4.2. Namespace không phải một VM riêng

Kubernetes namespace cung cấp phạm vi tên và khả năng áp **RBAC, ResourceQuota, LimitRange, NetworkPolicy**, nhưng nhiều tài nguyên cluster-wide và control plane dùng chung. Namespace **không tự cô lập kernel, network, storage, secrets, node identity hay quyền cluster-scoped**. Với contributors không đáng tin, cân nhắc sandbox cluster riêng hoặc mô hình build/review tách quyền.

## 5. Trust levels và sự kiện GitHub Actions

| Event/mã chạy | Quyền và rủi ro | Nguyên tắc |
|---|---|---|
| **pull_request từ fork** | PR code/workflow chưa tin; secrets thường bị hạn chế | Chỉ job không secret, read-only và runner cô lập |
| **pull_request cùng repository** | Contributor có thể có quyền ghi nhưng code vẫn chưa review | Không cấp production privileges theo mặc định |
| **pull_request_target** | Ngữ cảnh base repo, có thể quyền cao | Không checkout và thực thi code fork cùng secrets |
| **workflow_run** | Workflow sau có thể quyền cao hơn | Artifact từ PR phải được coi là dữ liệu chưa tin |
| **push nhánh protected** | Trust theo branch protections và review policy | Dùng cho artifact/provision có kiểm soát |
| **manual approval/broker** | Cấp quyền theo governance | Ràng buộc SHA, issuer, audience, PR, scope |

GitHub có thể cập nhật default restrictions/event policies theo loại repository/organization. Hãy kiểm **chính sách hiện hành**; không giả định một fork luôn có quyền như same-repo PR.

### 5.1. Anti-pattern cần tránh

~~~yaml
# PHẢN VÍ DỤ: KHÔNG DÙNG VỚI SECRETS.
on: pull_request_target
jobs:
  dangerous:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
        with:
          ref: HEAD_FROM_UNTRUSTED_FORK
      - run: ./gradlew test
        env:
          CLOUD_DEPLOY_TOKEN: SECRET_FROM_BASE_REPOSITORY
~~~

Đây **không phải workflow hoàn chỉnh có thể chạy**, vì các placeholder chỉ diễn giải nguy cơ. Lỗi ở đây là **thực thi code chưa tin trong job mang quyền base repository và secret**; dependency install hooks cũng là thực thi code.

### 5.2. Mô hình lab ít quyền hơn

- Chạy **pull_request**, không dùng **pull_request_target**.
- Giới hạn lab preview cho PR **cùng repository** theo chính sách; fork PR chỉ chạy SAST/CI không secret hoặc yêu cầu approval workflow riêng.
- Cấp **contents: read**, không cloud secrets, không **id-token: write**.
- Dùng GitHub-hosted ephemeral runner hoặc isolated runner chuyên dụng không có mạng nội bộ.
- Build rồi chạy app+DB+fixture bằng Docker Compose, **không mount Docker socket vào app**.
- ZAP dùng internal Docker network; không mở public port.
- Lưu sanitized reports rồi cleanup ngay cả khi scan FAIL.

**Same-repo PR không tự làm code trở thành trusted production code**. Quyền runner và token vẫn phải theo trust policy của tổ chức.

## 6. Ba kiểu kiến trúc preview thường gặp

### 6.1. Docker Compose trên ephemeral CI runner

~~~text
GitHub-hosted runner (no production secrets)
  |-- checkout PR + build image
  |-- Docker network: pr381r9021_default [internal]
  |     |-- app:8080
  |     |-- db:5432 (test fixtures)
  |     |-- mock-upstream (nếu cần)
  |     \-- ZAP scanner container, joined for scan
  |-- dast-artifacts (sanitized report)
  \-- docker compose down -v + runner disposal
~~~

**Ưu điểm:** ít phụ thuộc cloud, dễ tái hiện với một API và DB. **Giới hạn:** Docker build scripts vẫn chạy trên host runner, Docker daemon có đặc quyền, mạng build có thể khác mạng runtime; không chạy mô hình này trên self-hosted runner có quyền production hoặc mạng nội bộ chưa cô lập. Mạng Compose có internal=true không tự cô lập giai đoạn build.

### 6.2. Kubernetes namespace mỗi PR/run

~~~text
Trusted preview provisioner
  -> namespace pr-381-run9021
       -> ResourceQuota / LimitRange / Pod Security
       -> ServiceAccount + RBAC minimum
       -> default-deny ingress/egress + explicit allows
       -> application Deployment + Service
       -> ephemeral DB + fake data, service stubs
       -> internal service URL/restricted ingress
       -> ZAP scan Job with fixed target
  -> restricted report collector
  -> delete namespace + verify cleanup
  -> scheduled TTL janitor
~~~

**Ưu điểm:** gần môi trường production multi-service hơn. **Hạn chế:** namespace không tự tạo security isolation; còn CNI, node privilege, service account, cluster-scoped resources, storage, image trust và ingress policies. Thao tác tạo namespace nên thuộc **trusted platform controller/broker**, không đưa cluster-admin kubeconfig vào PR runner.

### 6.3. Managed preview broker

CI gửi **signed, authorized metadata** về PR number, commit/image digest, test profile, TTL đến một dịch vụ provisioning đáng tin. Broker kiểm policy và trả về **environment ID/URL thuộc allowlist**. Scanner chỉ dùng target do broker xác nhận, không dùng URL lấy từ PR description/comment/file chưa review.

Mô hình này cho phép enforce **quota, namespace policy, ownership, domain, cert, TTL** tập trung; nhưng phải coi cả input của broker là untrusted và kiểm permissions theo repository/actor/branch/digest.

## 7. Định danh resource, phiên bản và audit

Mỗi preview instance nên có:

~~~text
logicalOwner: repository + PR number
physicalId: run ID + attempt + environment generation
commit: exact head SHA or merge SHA under test
buildArtifact: image digest, not mutable tag alone
configuration: immutable preview profile version
createdAt: UTC timestamp
expiresAt: UTC timestamp
scannerProfile: ZAP policy and ruleset version
authorizedTargets: exact hostname/ports
ownerTeam: service owner
cleanupPolicy: remove or TTL reap
~~~

Ví dụ giả:

~~~yaml
repo: internal/orders-api
prNumber: 381
headSha: abc123-test
runId: 9021
runAttempt: 1
environmentId: pr-381-run9021
imageDigest: "sha256:fake-value-for-example"
createdAt: "2026-12-07T00:00:00Z"
expiresAt: "2026-12-07T02:00:00Z"
ownerTeam: orders-api-team
scannerProfile: zap-preview-baseline-v1
~~~

Image tag như **pr-381** có thể bị ghi đè; digest mới ràng buộc image bytes. Lưu rõ **PR head SHA** hay **merge commit SHA**, vì chúng là hai trạng thái mã khác nhau. Không dùng branch name chưa validate trong shell, namespace, DNS hoặc storage key.

### 7.1. Chống race khi PR được cập nhật

- Run A/commit X không được cleanup environment của run B/commit Y.
- Nếu dùng preview URL cố định theo PR, deploy mới phải kiểm **generation/version lock**.
- Chỉ comment kết quả ZAP của đúng SHA; report cũ phải có nhãn **stale** khi PR đã tiến.
- Dùng GitHub Actions concurrency để hạn chế run song song khi phù hợp.
- Concurrency không thay **resource ownership**: canceled run có thể không chạy cleanup.
- Với môi trường persistent theo PR, sự kiện PR closed và TTL janitor cần xử lý resource thuộc đúng PR.

## 8. Readiness và seed data trước ZAP

Không coi container **running** là ứng dụng **ready**. Điều kiện cần:

1. Đúng build/image digest và environment configuration.
2. DB migration, schema và connection pool sẵn sàng.
3. Test-only outbound stubs có thể kết nối.
4. Health endpoint và một business endpoint hợp lệ trả kết quả.
5. Data fixtures được seed đúng dataset version, không trùng từ lần chạy trước.
6. User A/B có thể đăng nhập và đọc resource thuộc mình.
7. Người A không đọc được resource B, và ngược lại.
8. DNS/TLS/route thuộc phạm vi cho phép, không redirect tới external URL.
9. ZAP có đường mạng đến target trong sandbox.
10. Report sink và cleanup ownership đã được chuẩn bị.

**Liveness không thay readiness.** Một app trả 200 ở /health/live có thể vẫn chưa kết nối DB. **Login trả 401** không chứng minh DAST đã test private APIs; cần positive authentication controls.

## 9. Docker Compose lab với internal network

Ví dụ dưới đây là nội dung giả định của một file **compose.preview.yml** ở repository ứng dụng. Bài học không tạo file này; khi áp dụng cần có Dockerfile của app, curl trong container app (hoặc đổi healthcheck) và lệnh seed fixture tương ứng.

~~~yaml
services:
  app:
    build:
      context: .
    environment:
      APP_ENV: preview
      DB_HOST: db
      DB_NAME: preview
      DB_USER: preview
      DB_PASSWORD: test-only-not-a-production-secret
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/health/ready"]
      interval: 5s
      timeout: 3s
      retries: 20
    restart: "no"
    # No host ports exposed; scanner uses Docker service DNS "app".

  db:
    image: postgres:17
    environment:
      POSTGRES_DB: preview
      POSTGRES_USER: preview
      POSTGRES_PASSWORD: test-only-not-a-production-secret
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U preview -d preview"]
      interval: 5s
      timeout: 3s
      retries: 20
    volumes:
      - preview-db:/var/lib/postgresql/data
    restart: "no"

volumes:
  preview-db:

networks:
  default:
    internal: true
~~~

**Đây là cấu hình LAB, không cấu hình bảo mật sản xuất hoàn chỉnh.** Password ở đây chỉ là chuỗi giả cho DB dùng một lần, không phải credential production. Trong pipeline thật nên dùng test secret được tạo riêng từng run hoặc broker cung cấp và không echo vào logs. Image base/tag nên được pin digest theo chính sách supply chain và cập nhật có kiểm soát.

### 9.1. Ý nghĩa các lựa chọn

- **internal: true** giảm khả năng containers trên mạng ấy truy cập mạng bên ngoài; **không thay firewall/egress policy của runner, Docker build hoặc các mạng khác**.
- Không khai báo host **ports** cho DB/app; ZAP tham gia cùng network và gọi service name.
- **depends_on service_healthy** giúp chờ DB, nhưng application healthcheck vẫn phải kiểm readiness ở mức phù hợp.
- **restart: "no"** tránh cố hồi sinh container lỗi ngoài logic job; tổ chức có thể chọn khác.
- **preview-db** là volume tạm, sẽ bị xóa bởi cleanup với **down -v**.
- Không mount Docker socket, kubeconfig, token store, SSH agent hoặc thư mục chứa secrets vào app/container.
- Khi cần external API, thay bằng **mock-upstream** cùng mạng, dùng fixtures an toàn; không để app gọi provider production.

### 9.2. Vì sao Compose chưa phải sandbox đầy đủ?

Dockerfile/build script được lấy từ PR có thể cố thực thi lệnh trong giai đoạn **docker build**; Docker daemon và runner vẫn có quyền của host; một CI runner dùng chung lâu dài có thể giữ secrets hoặc kết nối mạng nội bộ. Mô hình này chỉ phù hợp **runner disposable, ít quyền, không secrets, được quản trị**. Với PR không tin cậy cao, dùng isolated build workers và policy sandbox mạnh hơn.

### 9.3. Compose startup, readiness và teardown

~~~bash
export COMPOSE_PROJECT_NAME=pr381r9021

docker compose -f compose.preview.yml up \
  -d --build --wait --wait-timeout 180

# Fixture CLI is a demo contract, not supplied by Docker Compose.
docker compose -f compose.preview.yml exec -T app \
  ./bin/seed-test-fixtures --dataset dast-v1

# Cleanup removes containers and volumes owned by this project.
docker compose -f compose.preview.yml down -v --remove-orphans
~~~

Nếu seed script không tồn tại hoặc thất bại, đánh **SEED_INCOMPLETE**, không scan như thể dữ liệu đã sẵn sàng. Khi dùng self-hosted runner, cần thêm TTL/cleanup job độc lập thay vì chỉ lệnh down.

## 10. GitHub Actions workflow: PR → Compose → ZAP Baseline → artifact → cleanup

Đây là **workflow minh họa cho private/trusted same-repo PR**, chạy trên **ephemeral GitHub-hosted runner** không có production secrets. Nó không hỗ trợ fork PR (skip có chủ đích), không cấp quyền cloud và không deploy Kubernetes. Assumptions: repository có **compose.preview.yml** ở mục 9, app image hỗ trợ lệnh seed, healthcheck và test credentials; tổ chức đã cho phép chạy Docker trên runner.

~~~yaml
name: PR Preview DAST (isolated lab)

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

concurrency:
  group: pr-preview-dast-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  preview-dast:
    if: ${{ github.event.pull_request.head.repo.full_name == github.repository }}
    runs-on: ubuntu-latest
    timeout-minutes: 25

    env:
      COMPOSE_PROJECT_NAME: pr${{ github.event.pull_request.number }}r${{ github.run_id }}

    steps:
      - name: Checkout PR merge ref
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Start app and DB
        run: |
          docker compose -f compose.preview.yml \
            up -d --build --wait --wait-timeout 180

      - name: Seed fake fixtures
        run: |
          docker compose -f compose.preview.yml exec -T app \
            ./bin/seed-test-fixtures --dataset dast-v1

      - name: Run ZAP Baseline on internal service
        id: zap
        shell: bash
        run: |
          mkdir -p "$GITHUB_WORKSPACE/dast-artifacts"
          # Official ZAP Docker user uses UID 1000.
          # Only do this on isolated disposable runner.
          sudo chown 1000:1000 "$GITHUB_WORKSPACE/dast-artifacts"
          set +e
          docker run --rm \
            --network "${COMPOSE_PROJECT_NAME}_default" \
            -v "$GITHUB_WORKSPACE/dast-artifacts:/zap/wrk:rw" \
            ghcr.io/zaproxy/zaproxy:stable \
            zap-baseline.py -t http://app:8080 \
              -m 2 -T 8 \
              -r zap-report.html -J zap-report.json
          rc=$?
          set -e
          echo "exit_code=$rc" >> "$GITHUB_OUTPUT"

      - name: Upload sanitized scan artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: zap-pr-${{ github.event.number }}-${{ github.run_id }}
          path: dast-artifacts/
          retention-days: 7
          if-no-files-found: warn

      - name: Remove ephemeral app and data
        if: always()
        run: |
          docker compose -f compose.preview.yml \
            down -v --remove-orphans

      - name: Apply ZAP quality gate
        if: always()
        shell: bash
        env:
          ZAP_EXIT: ${{ steps.zap.outputs.exit_code }}
        run: |
          case "$ZAP_EXIT" in
            0) echo "PASS: ZAP baseline completed without WARN/FAIL" ;;
            1) echo "::error::FAIL: rule configured as FAIL"; exit 1 ;;
            2) echo "::error::REVIEW: ZAP warnings require triage"; exit 1 ;;
            *) echo "::error::INCOMPLETE: ZAP did not finish normally"; exit 1 ;;
          esac
~~~

**Lưu ý để chuyển từ mẫu sang hệ thống thật:**

- Ví dụ cố tình **chặn merge khi có WARN cần review**, nên ZAP baseline xuất code 2 làm gate fail; có thể điều chỉnh theo policy được phê duyệt và có cơ chế ngoại lệ, không tự đổi thành PASS.
- ZAP Baseline thường trả **0 = success, 1 = có FAIL theo config, 2 = WARN nhưng không FAIL, 3 = lỗi khác**. Không gộp code 3 với code 0. Nếu một bước trước thất bại, ZAP_EXIT không có: gate kết luận **INCOMPLETE**.
- **actions/checkout** và **upload-artifact** nên được pin vào commit SHA chính xác trong pipeline bảo mật production. Dòng dùng version tags để ví dụ dễ đọc; kiểm version hiện hành và supply-chain policy.
- Sử dụng ZAP image **stable** để minh họa; pin digest/scan rule versions khi cần reproducibility, cập nhật theo quy trình.
- Folder báo cáo được đổi owner UID 1000 trên **runner tạm**, không áp dụng chown này nguyên xi cho shared self-hosted runner. Chú ý bảo vệ quyền đọc reports.
- ZAP Baseline **spider tạo GET requests**, có thể kích hoạt side effects trong app thiết kế sai; cần sàng lọc routes và chỉ dùng fake data.
- Nếu scanner bị **cancel** hoặc runner crash, **if: always() không bảo đảm cleanup**; runner disposable giúp giảm leftovers, nhưng remote resources phải có janitor/TTL.
- **Fork PR bị skip** do if có chủ đích: đây không phải DAST PASS cho fork. Branch protection/reporting cần phân biệt **SKIPPED_BY_TRUST_POLICY** với scan thành công.
- Workflow này không chứng minh private/authenticated route coverage. Đó là phần bổ sung bằng ZAP Automation Framework và auth fixtures ở các mục tiếp theo.

### 10.1. Vì sao cần đợi scanner exit và giữ mã thoát?

Nếu đặt **continue-on-error: true** trên ZAP mà không có gate sau đó, một lỗi scanner hoặc alert FAIL có thể làm job xanh giả. Ở đây job thu **exit_code** làm output, upload artifacts, cleanup rồi mới quyết định. Dùng trạng thái explicit **PASS, FAIL, REVIEW, INCOMPLETE**.

### 10.2. Vì sao không để workflow tự scan URL do PR mô tả?

Một PR contributor có thể đặt URL bên ngoài phạm vi cho phép. Nếu script dùng URL ấy làm target ZAP, CI trở thành công cụ gửi traffic đến host không được cấp quyền. Ví dụ **http://app:8080** do pipeline điều phối và network nội bộ cung cấp; với cluster, URL do broker đã verify, không lấy từ user input.

### 10.3. Xử lý mục tiêu có HTTPS

Mẫu Compose dùng HTTP **chỉ trong internal Docker network của lab**, không phải production exposure. Nếu kiểm TLS/cookie Secure/HSTS và ingress behavior, cần chạy một cấu hình khác **có HTTPS test certificate được trust theo quy trình**, kiểm hostname/headers qua ingress thực. Không kết luận toàn bộ TLS security từ baseline chỉ quét HTTP nội bộ.

## 11. ZAP Baseline khác Full Scan và API Scan thế nào?

| Cách chạy ZAP | Hành vi chính | Phù hợp PR? | Rủi ro/giới hạn |
|---|---|---|---|
| **Baseline Scan** | Spider có giới hạn, đợi passive scanner, xuất report | Tốt cho smoke DAST thường xuyên | Spider vẫn tạo traffic; không active SQLi/XSS |
| **Full Scan** | Spider và **active scan** | Chỉ khi lab và side effects được phép | Có thể gửi payload/đổi state, tiêu tài nguyên |
| **API Scan** | Import OpenAPI/GraphQL rồi scan theo config; có safe mode | Tốt cho API khi spec chuẩn, có thể cần auth | Spec thiếu endpoints, active testing cần quyền |
| **Automation Framework** | Chạy plan gồm contexts/auth/import/spider/passive/active/report/tests | Linh hoạt, dễ version hóa | Phải hiểu jobs, policy, report, exit |
| **Manual DAST** | Người test kiểm behavior/roles | Quan trọng cho BOLA/business logic | Không chạy tự động mọi PR |

**ZAP Baseline không phải “không có request”.** Nó gọi spider với GET và có thể các request khác tùy cấu hình, dù các alerts được tính từ passive scan. Trên ứng dụng thiết kế sai GET có side effects, nên vẫn phải xét tác động.

### 11.1. Diễn giải exit status của ZAP Baseline

Theo tài liệu ZAP Docker Baseline, mã thoát thông thường:

| Exit | Ý nghĩa của packaged baseline | Gate gợi ý |
|---|---|---|
| **0** | Script hoàn tất, không rule nào lên WARN/FAIL | PASS về scan policy đã chạy |
| **1** | Ít nhất một alert có rule được cấu hình **FAIL** | FAIL/review theo severity |
| **2** | Có WARN nhưng không FAIL | REVIEW, không tự coi safe |
| **3** | Lỗi khác ở script/scanner | INCOMPLETE, cần sửa scan |

**Điểm dễ bỏ sót:** default baseline đặt alerts ở **WARN**, nên nhiều trường hợp nguy hiểm chưa hề có rule FAIL. Nếu tổ chức muốn hard gate, cần file rule config **được quản lý ở nhánh tin cậy**, không để PR thay đổi thành toàn IGNORE.

### 11.2. Ví dụ baseline rule config

~~~text
# zap-rules.conf, được security owner quản lý.
# ID là ví dụ về những cảnh báo thường gặp, cần review theo app.
90022 FAIL
10023 FAIL
10021 WARN
10020 WARN
~~~

Cấu hình mẫu chỉ minh họa các rule ID **Application Error Disclosure (90022)**, **Information Disclosure - Debug Error Messages (10023)**, header missing **X-Content-Type-Options (10021)** và **X-Frame-Options (10020)**. Không đặt một policy chỉ từ bốn rule; rule availability, các yêu cầu SPA/API và false positives phụ thuộc ruleset. **Đừng để PR tự thay policy scan** khi pipeline dùng kết quả để quyết định merge.

Trong workflow ví dụ ở mục 10 chưa mount rule config, nên có thể dùng default cảnh báo WARN và gate REVIEW. Để chuyển thành policy cứng, đưa rule config **trusted**, pin version và truyền đường dẫn qua **-c** trong ZAP container.

## 12. ZAP Automation Framework: scan plan có context và report

Khi muốn kiểm soát URL, exclusions, scan duration và artifact ổn định, dùng **ZAP Automation Framework** thay vì chỉ packaged baseline. Plan dưới đây là **mẫu passive-only**, mục tiêu ở đúng Docker service **http://app:8080**.

~~~yaml
env:
  contexts:
    - name: pr-preview
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/admin/destructive.*"
        - "http://app:8080/api/v1/payments/live.*"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true
    maxDuration: 900

jobs:
  - type: spider
    parameters:
      context: pr-preview
      url: "http://app:8080"
      maxDuration: 2
      maxDepth: 3
      postForm: false
      processForm: false

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-json
      reportDir: "/zap/wrk"
      reportFile: "zap-preview.json"
      reportTitle: "PR Preview DAST"

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
~~~

**Ý nghĩa theo tài liệu ZAP:**

- **env.contexts.urls/includePaths/excludePaths** tạo scope dự kiến. Regex phải đúng URL; không thay network controls.
- **spider** trong ví dụ chỉ dùng traditional spider với thời hạn và depth giới hạn, tắt postForm/processForm để giảm request forms; một GET vẫn có thể gây side effects nếu app thiết kế sai.
- **passiveScan-wait** đợi queue xử lý, tránh xuất report trước khi passive rules kết thúc.
- **report** tạo JSON với template **traditional-json** trong thư mục đã mount.
- **exitStatus** chuyển kết quả/risk threshold sang exit status. **Một High alert của ZAP chưa phải confirmed vulnerability**, nên tổ chức cần triage.
- Plan chưa định nghĩa **authentication**, nên không đủ để tuyên bố đã test private routes. Cần bổ sung auth config hoặc chạy authenticated tests riêng.
- **maxDuration: 900** trong env tính bằng giây; maxDuration của spider và passiveScan-wait tính bằng **phút**. Không lẫn đơn vị.
- Tài liệu ZAP có phiên bản và addons khác nhau; luôn chạy **zap.sh -cmd -autocheck plan.yaml** hoặc bước validate phù hợp trước khi coi plan chạy đúng.

### 12.1. Cách chạy Automation Framework trong Docker network

Giả sử CI đã chuẩn bị thư mục **dast-artifacts** được ZAP UID có quyền ghi và một bản **zap-plan.yaml** từ config tin cậy:

~~~bash
docker run --rm \
  --network "pr381r9021_default" \
  -v "$PWD/dast-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/wrk/zap-plan.yaml
~~~

**Plan file phải có mặt trong mounted directory** ở **/zap/wrk/zap-plan.yaml**; nếu file nằm ngoài volume, lệnh trên không hoạt động. CI thực tế cần copy **bản plan tin cậy** vào report/work directory trước khi chạy, không cho PR thay đổi tùy ý quy tắc gate.

### 12.2. Chỉ khớp scope bằng regex vẫn chưa đủ

Nếu app trả redirect hoặc SSRF callback đến host ngoài scope, đừng chỉ trông chờ regex trong plan. Scanner và mạng preview phải có **DNS/egress allowlist**, firewall và policy fail closed. Nếu dùng URL do service broker trả, check:

~~~text
scheme == expected (https for external preview)
hostname belongs to trusted preview domain
resource is owned by this repo/PR/run
port is approved
resolved destination/network allowed
redirect target remains allowed
no user-provided URL escapes scope
~~~

Không quét sang domain bên thứ ba chỉ vì trang test có link tới đó.

## 13. Tạo dữ liệu fixture riêng cho mỗi PR

Một môi trường DAST đáng tin phải có dữ liệu **có thể kiểm chứng**, không phải DB trống:

| Fixture | Tenant A | Tenant B |
|---|---|---|
| Test viewer | viewer-A | viewer-B |
| Test admin | admin-A | admin-B |
| Invoice | invoice-A-001 | invoice-B-001 |
| Order | order-A-001 | order-B-001 |
| Marker | A_ONLY_TEST | B_ONLY_TEST |
| API token | run-scoped test token A | run-scoped test token B |
| Data class | Không PII thật | Không PII thật |

Một dữ liệu giả có mã invoice rõ ràng giúp biết **BOLA**, vì nếu A nhận dữ liệu B trái policy, đó là side effect/evidence có nghĩa. Nếu scanner chỉ thử một ID không tồn tại, 404 không chứng minh authorization.

### 13.1. Bảo đảm reproducibility và idempotency khi seed

Fixture seed phải:

- Khởi tạo đúng schema/migration.
- Ghi **datasetVersion**, ví dụ **dast-v1**.
- Chỉ tác động DB preview của đúng run.
- Idempotent hoặc fail rõ nếu seed chạy lại bất ngờ.
- Gán tenant ownership và grants có chủ đích.
- Tạo test users/credentials ngắn hạn, không reuse production SSO.
- Không gửi email/webhook tới người thật.
- Có cleanup/revoke hoặc tự hết hiệu lực cùng environment.

### 13.2. Test theo hai hướng

~~~text
Positive:
  viewer-A -> GET invoice-A-001 -> 200 with A_ONLY_TEST
  viewer-B -> GET invoice-B-001 -> 200 with B_ONLY_TEST

Negative:
  viewer-A -> GET invoice-B-001 -> 403/404 by policy
  viewer-B -> GET invoice-A-001 -> 403/404 by policy

Write authorization:
  viewer-A -> PATCH invoice-B-001 -> denied
  DB state/version of invoice-B-001 remains unchanged
  no unauthorized queue/event is emitted
~~~

**ZAP không tự suy ra quyền giữa hai tenants**. Cần custom integration tests hoặc authenticated DAST flow có assert state. Một 403 trong response không đủ nếu DB đã commit trái quyền.

### 13.3. Môi trường cho active scans

Nếu thử active SQLi/XSS/command injection có quyền:

- Database **sản phẩm giả** có backup/rollback.
- Không có external payment/email/webhook production.
- Fixture mutable và dễ reset cho mỗi test.
- Không có khách hàng thật, đối tác thật hay credentials production.
- Network allowlist chỉ chứa đích thử nghiệm.
- Giới hạn request count/rate, active rules, concurrency và scan duration.
- Có người phê duyệt phương pháp và mức side effects.
- Cleanup kể cả scan lỗi hoặc timeout.

## 14. Authentication cho ZAP: login hoạt động không bằng quét đúng quyền

Nhiều ứng dụng có private APIs, OAuth/OIDC, SPA session cookies hoặc JWT. Để DAST có ý nghĩa, scanner phải có **xác thực, session management và verification** đúng môi trường preview.

### 14.1. Những câu hỏi cần trả lời

1. Test users được tạo bởi fixture hoặc identity stub nào?
2. Authentication flow là form, JSON API, browser-based hay token?
3. CSRF tokens, session cookies và refresh có đúng dự kiến không?
4. ZAP Context và auth verification endpoint đã được cấu hình chưa?
5. Có test user A và B với quyền khác nhau không?
6. ZAP đang thấy **private route** hay chỉ login/401?
7. Credentials được giữ trong secret store/temporary context và xóa sau run?
8. Có nguy cơ callback/redirect/login qua production IdP không?

### 14.2. Authentication verification là điều kiện gate

Một cách kiểm trước ZAP:

~~~text
GET /api/v1/me as user-A -> 200, tenant-A
GET /api/v1/invoices/invoice-A-001 as A -> 200
GET /api/v1/invoices/invoice-B-001 as A -> denied

If all GET /api return 401:
  AUTH_INCOMPLETE, not PASS

If A can access B:
  Security regression FAIL, not merely a ZAP scan warning
~~~

Với ZAP Automation Framework, có thể cấu hình authentication method **browser/form/json** và verification indicators theo tài liệu. Không hard-code token thật trong plan hoặc log; dùng test-only credentials, runtime secret injection và redaction. Kịch bản OAuth/OIDC cần preview identity provider hoặc test realm riêng, không tự gửi login đến production IdP.

### 14.3. Nguy cơ khi copy session giữa runs

Không reuse session cookie/JWT từ PR trước: có thể bị hết hạn, gắn sai tenant, lộ qua artifacts hoặc vô tình có quyền production. Mỗi preview run có **session/cookie store riêng**, không chia sẻ ZAP home giữa PR trừ khi có quản trị an toàn và xóa dữ liệu.

## 15. Scope cho Spider và DAST: đường dẫn không phải ranh giới mạng

Một policy giới hạn DAST nên phân chia:

- **Allowed host/port:** app service trong mạng preview hoặc exact preview domain.
- **Allowed methods:** GET/HEAD/OPTIONS cho baseline nếu app phù hợp; POST/PATCH chỉ fixture đã được duyệt.
- **Allowed paths:** /api, /docs, /login của preview; không quét admin destructive endpoints.
- **Excluded paths:** logout, payment/charge, account deletion, external callbacks, file export nặng.
- **Redirect policy:** Không follow ra ngoài allowlist.
- **Maximum requests/time:** Spider duration, depth, active scan strength/rule duration.
- **Authentication context:** user A/B và session management.
- **Egress:** Scanner không thể đến production/internal networks.
- **Data handling:** Không ghi token/PII vào unrestricted report.
- **Ownership:** PR/run/environment chỉ do đúng pipeline điều khiển.

### 15.1. Vì sao path exclusion chưa đủ?

Một endpoint ngoài scope có thể được gọi qua redirect, link, alternate hostname, embedded URL hoặc backend action do ứng dụng kích hoạt. Cần **network-level isolation** làm lớp chống quét/tương tác ngoài quyền.

### 15.2. SSRF trong preview runtime cũng cần giới hạn

DAST active hoặc một fixture có URL tham chiếu có thể kích hoạt **server-side outbound request**. Nếu preview app có internet egress không hạn chế, thử nghiệm vô tình tạo request ra ngoài phạm vi. Dùng **internal HTTP stub** và egress deny cho app, không thử cloud metadata/loopback/internal production.

## 16. API, SPA, GraphQL, WebSocket và async jobs

### 16.1. API từ OpenAPI/GraphQL

Một API backend có thể không có hyperlinks cho spider. DAST nên có **OpenAPI spec chính xác với build** hoặc schema GraphQL và công cụ importer/phương pháp tương ứng, ngoài các test fixture. Một spec thiếu endpoints không thể tạo coverage đầy đủ; xem **scan traffic vs route inventory**.

### 16.2. SPA cần crawler phù hợp và browser logic

Traditional spider thường không kích hoạt đủ JavaScript routing. ZAP có **Ajax/Client Spider** theo phiên bản/addon; dùng khi có quyền và thời gian, xem browser launch/environment requirements. Kiểm việc auth/session vẫn hợp lệ khi SPA chuyển route hoặc refresh token.

### 16.3. WebSocket và Server-Sent Events

Một số hành vi chỉ xảy ra qua WebSocket/SSE hoặc request body bất đồng bộ. Baseline spider có thể không bao phủ; bổ sung tests có mục đích và ghi coverage gap. Tránh coi số lượng HTTP URLs đã spider là mức độ bao phủ mọi giao thức.

### 16.4. Async jobs và callbacks

Một POST tạo job có thể trả **202 Accepted**, sau đó worker xử lý và callback tới sink thử nghiệm. DAST cần **đợi trạng thái job và kiểm side effects**; không kết luận PASS ngay sau 202. Mạng preview phải có test callback sink được cấp quyền, không cho worker gọi production.

### 16.5. SAST và DAST trên cùng mã nhưng khác câu hỏi

CodeQL/Semgrep có thể chỉ ra source/sink SQLi, SSRF hoặc unsafe deserialization trong code PR. DAST trên preview xác minh runtime response và guard. Nếu DAST không thấy SQLi vì không auth hoặc rule không active, **SAST alert vẫn cần triage**. Nếu DAST thấy BOLA nhưng SAST không báo, đó là kết quả không mâu thuẫn vì business authorization nằm ngoài khả năng nhiều rules.

## 17. Kubernetes preview: namespace, quota, RBAC và Pod Security

Với nhiều microservices, ứng dụng phụ thuộc DB/queue hoặc cần hành vi giống production, có thể tạo namespace chuyên dụng cho mỗi PR/run. Nhưng **chỉ người quản trị platform hoặc preview broker đáng tin** nên có quyền tạo/xóa namespace và gán policies. Mã của PR được deploy như **workload ít quyền**, không được cầm quyền quản lý cluster.

### 17.1. Một namespace cần mang danh tính và thời hạn

Ví dụ metadata tài nguyên do **trusted provisioner** tạo:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pr-381-run9021
  labels:
    app.kubernetes.io/part-of: pr-preview
    preview.example.test/pr-number: "381"
    preview.example.test/run-id: "9021"
    preview.example.test/owner: orders-team
  annotations:
    preview.example.test/source-sha: "abc123-test"
    preview.example.test/expires-at: "2026-12-07T02:00:00Z"
~~~

**Chỉ là mẫu YAML**, không chạy lệnh tạo trong STEP 4. Những labels/annotations phải do platform broker ghi sau authorization, **không tin metadata do PR sửa**. Preview janitor cần đối chiếu owner, run generation và trạng thái workflow trước khi xóa.

### 17.2. Quota tài nguyên

Một **ResourceQuota** giới hạn tài nguyên ở namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-quota
  namespace: pr-381-run9021
spec:
  hard:
    pods: "12"
    requests.cpu: "2"
    requests.memory: "4Gi"
    limits.cpu: "4"
    limits.memory: "8Gi"
    persistentvolumeclaims: "2"
~~~

**ResourceQuota không phải giải pháp duy nhất**: dùng **LimitRange**, admission policy/Pod Security, DB size limit và storage quota để bảo đảm mỗi pod/request có giới hạn. Nếu workload không khai báo requests/limits, scheduling hoặc quota enforcement có thể dẫn đến fail ngoài dự kiến; môi trường nên fail closed/INCOMPLETE khi không provision được.

### 17.3. ServiceAccount và RBAC ít quyền

- App pod chỉ có quyền API Kubernetes thật sự cần; nhiều app **không cần Kubernetes API token**.
- Đặt **automountServiceAccountToken: false** ở các pod không cần token.
- Chỉ scanner/job controller có quyền đọc trạng thái cần thiết của namespace.
- Không bind **cluster-admin** cho application service account.
- Không mount kubeconfig hoặc cloud secrets vào PR app.
- Nếu dùng image pull secrets, scope chỉ registry test cần thiết, có rotation.
- Không dùng hostPath, privileged containers, hostNetwork hoặc hostPID chỉ vì test thuận tiện.

**Một namespace không tự ngăn pod truy cập Kubernetes API nếu serviceaccount được cấp quyền rộng.** Review RBAC, Pod Security và admission enforcement.

### 17.4. Isolation theo compute

Có thể áp **runAsNonRoot, readOnlyRootFilesystem, allowPrivilegeEscalation=false, cap drop, seccomp RuntimeDefault** khi compatible. Với PR từ nguồn ít tin cậy, một sandbox cluster/node pool riêng hoặc VM isolation mạnh hơn có thể cần thiết. Đừng gọi Kubernetes namespace tương đương máy ảo độc lập.

## 18. NetworkPolicy: bắt đầu deny-all, rồi allow đúng nhu cầu

Một chính sách **deny-all** cho namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: pr-381-run9021
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

**Bản này sẽ chặn traffic** giữa app, DB, scanner và DNS nếu CNI hỗ trợ enforcement và không có policy khác cho phép. Nó chỉ là **điểm bắt đầu**, không phải cấu hình preview chạy được. Platform team phải bổ sung allow rules chính xác.

### 18.1. Những luồng mạng thường cần

| Luồng | Có nên cho? | Mục đích |
|---|---|---|
| ZAP scanner → app service port test | Có | Gửi DAST request |
| App → DB service port | Có | Nghiệp vụ trên data giả |
| App → stub email/payment/webhook | Có nếu thuộc sandbox | Kiểm flows |
| App/runner → DNS cần thiết | Có với policy cụ thể | Resolve service |
| App → production DB/IDP | **Không** | Tránh dữ liệu/thao tác thật |
| App → cloud metadata/internal admin | **Không** | Chống SSRF/credential theft |
| ZAP → arbitrary Internet hosts | **Không** | Tránh scan vượt quyền |
| Preview → Kubernetes API | Chỉ khi thật cần và có RBAC | Control plane |
| Scanner/report → artifact collector | Có theo allowlist | Lưu evidence hạn chế |

NetworkPolicy semantics có thể phụ thuộc **CNI implementation và cloud routing**. Một NetworkPolicy chỉ có tác dụng khi network plugin enforce; phải test deny behavior bằng **test sink giả**, không dùng production IP hoặc cloud metadata để thử.

### 18.2. DNS và egress thường bị quên

Nếu deny-all rồi không allow đúng kube-dns/service resolver, app/ZAP có thể lỗi **UnknownHost**, scanner quét 0 URLs. Nhưng allow DNS không đồng nghĩa allow mọi destination; cần policy kiểm IP và hướng kết nối thực tế. Với SSRF tests, egress deny là control runtime quan trọng bên cạnh DAST scope.

### 18.3. Ingress công khai là một lựa chọn, không phải mặc định

Một preview có thể có URL dạng:

~~~text
https://pr-381-run9021.preview.example.test
~~~

Tên miền **.test** chỉ minh họa. Với preview thật, dùng domain thuộc tổ chức, TLS valid, access control và thời gian hết hạn. Tốt hơn cho DAST nội bộ là scanner trong cùng cluster/network và **không public ingress** nếu không cần browser review từ ngoài.

Nếu cần URL công khai cho reviewer, áp authentication, IP allowlist khi hợp lý, không dùng production cookies/SSO session và kiểm CDN/cache/header behavior. **Môi trường tạm public vẫn là bề mặt tấn công thật** cho tới khi được dọn.

## 19. Trusted provisioner: không trao kubeconfig cho job build PR

Một kiến trúc bảo mật chia trách nhiệm thành hai phía:

~~~mermaid
sequenceDiagram
    participant PR as Untrusted PR build worker
    participant REG as Artifact registry
    participant BROKER as Trusted preview broker
    participant K8S as Sandbox cluster
    participant ZAP as DAST worker
    PR->>REG: Push/submit isolated test image by digest
    PR->>BROKER: Request preview via restricted signed claims
    BROKER->>BROKER: Check repo, PR, SHA, digest, TTL, permissions
    BROKER->>K8S: Create namespace + deny/quotas + deploy
    K8S-->>BROKER: Ready app service / generation
    BROKER-->>ZAP: Approved target and scoped test identity
    ZAP->>K8S: Bounded HTTP tests
    ZAP-->>BROKER: Sanitized report + coverage
    BROKER->>K8S: Delete exact owned generation
    BROKER-->>PR: Gate status for this SHA
~~~

**Điểm thiết kế:** phía PR có thể yêu cầu tạo preview, nhưng **không được tự quyết định cloud role, namespace tùy ý, target URL hoặc thời hạn vô hạn**. Broker trusted dùng policy:

- Repository/actor được phép yêu cầu preview nào.
- Branch protection/approval nào cần trước khi deploy untrusted build.
- SHA và immutable image digest tương ứng run.
- Tài nguyên, network, storage, DNS và test auth profiles có thể sử dụng.
- Maximum TTL, concurrent previews và quota theo team.
- Một PR run chỉ được xóa đúng environment generation thuộc mình.
- Ghi audit và thu hồi credentials sau khi xong.

### 19.1. OIDC và least privilege

Khi dùng cloud OIDC, provider trust policy nên ràng buộc **issuer, audience, repository/workflow/branch/environment/subject claims** theo khả năng của hệ thống. OIDC token không phải “an toàn tự động” nếu role được cấp quyền cluster-admin hoặc claim matching quá rộng. Mã PR không được có cloud role chỉ vì workflow có **id-token: write**.

Một cách tách trách nhiệm tốt hơn là **trusted controller** nhận request và tự deploy trong sandbox với policy, trong khi PR job không nhận permanent cloud secret hoặc broad token.

### 19.2. Artifact cũng là input chưa tin

Một image digest từ PR có thể chứa mã tùy ý; dù build provenance khớp PR vẫn chưa chứng minh code lành tính. Artifact từ **workflow_run** hay external contribution không được thực thi trên privileged runner cùng secrets. Kiểm provenance/attestation giúp biết **artifact nào, từ source/workflow nào**, nhưng không thay code review, sandbox và policy authorization.

### 19.3. Cố tình không dùng pull_request_target làm deploy recipe

GitHub khuyến cáo tránh **checkout và chạy code untrusted PR** trong sự kiện có quyền cao như **pull_request_target**; cả workflow_run cũng cần cẩn trọng với artifacts untrusted. Nếu tổ chức phải có event privileged, giữ nó **chỉ xử lý metadata đã xác thực**, không dùng shell/build scripts từ PR trong cùng trust context. Mọi external fork cần approval và sandbox riêng.

## 20. Cleanup là một phần của tiêu chí chất lượng, không phải bước tùy chọn

Có ít nhất bốn thời điểm dọn:

1. **Sau PASS:** đã có report và gate, xóa tài nguyên.
2. **Sau FAIL/REVIEW:** lưu evidence rồi xóa, không giữ app lỗi public vô thời hạn.
3. **Khi PR cập nhật/hủy run:** đánh dấu generation cũ, xóa chính xác tài nguyên cũ.
4. **Khi PR closed/merged hoặc workflow crash:** webhook close và TTL janitor kiểm tra leftovers.

### 20.1. Cleanup local Compose

~~~bash
# COMPOSE_PROJECT_NAME bound to exact PR/run identity.
docker compose -f compose.preview.yml \
  down -v --remove-orphans
~~~

Giới hạn: nếu job bị kill trước step hoặc runner biến mất, **lệnh down không chạy**. Với hosted runner disposable, tài nguyên cục bộ thường được dispose cùng runner, nhưng không coi đó là cleanup của **cloud DB, S3 bucket, namespace, DNS record hoặc load balancer**.

### 20.2. Cleanup remote Kubernetes

Pseudocode của **trusted controller**, không phải quyền dành cho PR code:

~~~text
cleanup(environmentId, expectedOwner, expectedGeneration):
  record = inventory.lookup(environmentId)

  assert record.owner == expectedOwner
  assert record.generation == expectedGeneration
  assert record.type == "PR_PREVIEW"
  assert record.deletionAuthorized
  assert not inventory.hasNewerActiveGenerationAtSameName()

  revokeTemporaryAccess(record)
  disablePublicRouting(record)

  deleteNamespacedResources(record.namespace)
  deleteNamespace(record.namespace)

  verifyNoCloudLoadBalancerOrPVCLeaks(record)
  markDeletedOnlyWhenVerified()
~~~

**Không dùng kubectl delete namespace theo một chuỗi lấy trực tiếp từ PR title/branch.** Không xóa namespace mới khi run cũ bị hủy. Kubernetes namespace deletion có thể mất thời gian vì finalizers, PVC/volumes hoặc external controllers; đừng cố xóa finalizers mù quáng để “đạt DONE”.

### 20.3. TTL janitor / reconciler

Một scheduled janitor đáng tin (chạy độc lập với GitHub job) nên:

- Quét inventory của **preview resources có owner labels do broker cấp**.
- So **expiresAt, job state, last heartbeat và generation**.
- Kiểm quyền trước khi xóa; không đụng tài nguyên không thuộc preview.
- Thu hồi token/secret, tắt route/ingress trước hoặc song song với xóa.
- Dọn DB/PVC/object storage/log endpoints theo policy retention.
- Ghi audit event **CLEANED_BY_TTL** và cảnh báo khi còn leaks.
- Bảo vệ khỏi clock skew, API outage, duplicate delete và race.
- Có rate limit và retry backoff, không gây xóa hàng loạt khi inventory lỗi.

**TTLAfterFinished của Kubernetes Job không tự xóa toàn bộ Deployment, namespace, DNS, external DB hoặc storage**. Cần controller/lifecycle manager riêng.

## 21. Sự kiện PR closed, cancel và out-of-order events

### 21.1. PR opened/synchronize

- Xác nhận PR trust policy.
- Xác định source/merge SHA cần build.
- Tạo generation mới nếu dùng mỗi-run.
- Nếu dùng mỗi-PR stable URL, khóa theo generation và không overwrite khi run cũ vẫn đang scan.
- Đánh dấu scan report với source SHA.

### 21.2. PR closed/merged

- Trusted workflow nhận event PR closed, xác minh repository/PR number.
- Tìm mọi generation thuộc PR trong inventory.
- Chỉ dọn những resource có **verified ownership** và không còn review session được phê duyệt.
- Thu hồi preview test identities/credentials, xóa DNS/ingress và storage theo retention.
- Không checkout/run PR code trong privileged cleanup event.

### 21.3. Cancel chạy giữa scan

Cancel-in-progress giúp giảm thời gian quét stale code nhưng **không bảo đảm bước always cleanup được chạy**. Phải có **janitor trên hạ tầng**, và hệ thống gate không được dùng báo cáo cũ như kết quả của PR SHA hiện tại.

### 21.4. Kết quả scan về sau khi PR đã cập nhật

Một callback từ scanner run A đến sau khi PR chuyển sang commit B phải được:

~~~text
scanRunId = A
sourceSha = SHA-A
currentPrHead = SHA-B

Decision:
  report A is retained as historical evidence
  NOT accepted as DAST PASS for SHA-B
  B needs its own scan or approved reuse criteria
~~~

Không dùng một comment “DAST PASS” chung không có source SHA/target build. Với shared PR preview, cần đảm bảo **deployed generation và scanner generation** khớp trong suốt thời gian scan.

## 22. Security quality gate: PASS khác scan thành công và khác accepted risk

| Trạng thái | Bằng chứng | Hành động |
|---|---|---|
| **PASS** | Build/health/seed/auth/DAST chạy đủ; assertions đạt | Cho phép tiếp tục theo policy |
| **FAIL** | Security regression đã confirmed hoặc rule blocking có evidence | Chặn merge/release |
| **REVIEW** | Alerts đáng ngờ, chưa đủ kết luận hoặc warning mới | AppSec triage |
| **INCOMPLETE** | Provision, login, ZAP, runner, report job lỗi | Không gọi PASS |
| **COVERAGE_GAP** | Chưa test protected routes, role B, SPA hoặc async | Thêm tests, cân nhắc gate |
| **SKIPPED_BY_POLICY** | Fork PR chưa được phép deploy DAST | Không mô tả như PASS |
| **BLOCKED_BY_SCOPE** | Endpoint hoặc target không được cấp quyền | Không mở mạng tùy tiện |
| **RISK_ACCEPTED** | Có rủi ro thật được owner/approver chấp nhận, có hạn | Theo dõi ngoại lệ |
| **CLEANUP_FAILED** | Preview resources còn tồn tại sau scan | Escalate platform và janitor |

**Một câu “ZAP exit code 0” chỉ nói về rules/traffic đã được ZAP xử lý**, không nói đã bao phủ mọi API hoặc mọi lỗ hổng. Gate cần **health, auth, scope, route coverage, scanner status và target build**.

### 22.1. Ma trận đánh giá threshold

| Điều kiện | Gate gợi ý |
|---|---|
| Scanner crash, no report | INCOMPLETE / block |
| ZAP thấy 0 URL hoặc chỉ login | COVERAGE_GAP / block |
| High alert mới nhưng chưa review | REVIEW, có thể block pending review |
| Confirmed cross-tenant data exposure | FAIL |
| Policy-controlled informational finding | Có thể PASS sau ruleset review |
| Existing finding có risk acceptance còn hạn | PASS có exception được ghi, không tự gọi fixed |
| Risk acceptance hết hạn | Block/review theo policy |
| SAST CodeQL extraction fail | INCOMPLETE, độc lập DAST |
| App smoke test fail | INCOMPLETE/FAIL chức năng, không chạy DAST giả |
| Cleanup cloud resources fail | Platform incident/task, không giả đã destroyed |
| Run B có SHA khác report A | STALE_RESULT, phải scan lại |

### 22.2. Đừng dùng số lượng alert làm thước đo duy nhất

Một PR có 12 warning low ở static resources có thể không nguy hiểm bằng một lỗi **BOLA đã confirmed**. Trái lại, 0 alerts sau khi ZAP chỉ spider /login là kết quả vô nghĩa. Dùng **threshold có owner**, độ tin cậy, data classification, exploitability và regression tests, không tự hạ rule khi khó sửa.

### 22.3. Tính mới/cũ của findings

- Lưu canonical fingerprint của alert theo rule, endpoint, parameter và affected build.
- **Không tự dismiss tất cả findings tồn tại trước PR**; có thể PR làm chúng reachable hơn.
- Tách new/regressed/known/fixed/false positive/risk accepted.
- Chỉ so baseline khi **cùng scope, auth coverage, ruleset và môi trường tương đương**; nếu ruleset đổi, ghi điều kiện.
- Tool Risk và Confidence là metadata đầu vào; verdict **CONFIRMED** cần evidence được review.

## 23. Báo cáo và dữ liệu nhạy cảm trong ZAP artifacts

ZAP reports và logs có thể chứa:

- Request/response URL, query parameters, cookies hoặc header values.
- Test account/session IDs và tokens.
- Payload fixtures, user/tenant markers.
- Redirect destinations, internal service hostnames.
- Exception stack traces, debug paths, configuration hints.
- Nhiều chi tiết hơn nếu dùng report template có request/response đầy đủ.

**Đừng upload raw artifacts vào nơi public**. Với lab không có PII, vẫn nên giả định reports **sensitive by default**. Chọn template phù hợp, redact, giới hạn access và retention.

### 23.1. Evidence tối thiểu cần cho triage

~~~text
repo / PR number / head SHA / build digest
previewEnvironmentId / generation / TTL
ZAP image digest and addons/rule policy version
scanRunId / UTC timestamps / target scope
authenticated users / role coverage, without passwords
number of URLs and methods exercised
alerts: rule ID, risk, confidence, location, sanitized evidence
scanner exit and reason
health/seed/auth preconditions
false positives / confirmed / coverage gaps
owner / due date / retest status
cleanup result + resource inventory audit
~~~

### 23.2. Artifacts có thể bị giả mạo

Bản report được tạo bởi pipeline scan một image của PR nhưng PR cũng có thể kiểm soát một số filenames, response bodies hoặc logs. Đừng cho người chưa tin tự đặt **artifact path**, redirect report upload sang external URL hoặc chèn command qua report fields. Treat report content as **untrusted data** khi đưa vào issue tracker, dashboard, parser hoặc công cụ AI.

### 23.3. Retention và secret rotation

- Retention ngắn đủ phục vụ triage, ví dụ **7 ngày trong lab**; không xem đó là tiêu chuẩn áp cho mọi tổ chức.
- Scanner credentials test hết hạn sau run.
- Không ghi lại bearer token vào HTML/JSON report công khai.
- Dùng masked logs, tránh echo environment variables.
- Nếu credential thật vô tình bị expose, kích hoạt quy trình rotation/incident phù hợp, không chỉ xóa artifact.
- Quy định ai được tải report và ai được dismiss finding.

## 24. Chi phí, quota và năng lực chạy nhiều PR

Một hệ thống có 20 PR cùng lúc có thể tạo 20 app instances, DB volumes, scanner containers, ingress routes và bộ report. Chi phí/khả năng cạn tài nguyên là **bài toán an toàn và vận hành**, không chỉ tài chính.

### 24.1. Tính ngân sách tài nguyên

Một mô hình phác thảo:

~~~text
ConcurrentRuns <= approved concurrency limit

CPU_budget ≈ concurrent previews × CPU per app+DB
            + concurrent ZAP jobs × CPU per ZAP

Storage_budget ≈ DB test volume + logs + ZAP reports
                 + retained images/artifacts

Network_budget ≈ bounded spider/active requests
                 + app-to-stub traffic
~~~

Đây chỉ là **ước lượng năng lực**, không phải giới hạn kỹ thuật mặc định. Nên đo actual CPU, memory, disk, request count và thời gian cleanup bằng metrics.

### 24.2. Chính sách giảm chi phí an toàn

- Chạy SAST/fast tests trước, chỉ provision preview khi chúng đạt hoặc theo chính sách.
- Chỉ một số PR cần active DAST; baseline/passive cho mọi PR hợp lệ.
- Dùng image cache từ **trusted sources**, tránh cache poisoning bởi PR untrusted.
- Giới hạn concurrent previews theo repo/team và tổng cluster quota.
- Giới hạn scanner duration, threads, request rate và routes.
- Cho preview tạm tự hủy khi không có người dùng, không giữ DB vô thời hạn.
- Dùng fake data nhẹ nhưng đủ A/B authorization assertions.
- Tạo **nightly deeper DAST** cho bề mặt rộng, không buộc mọi PR chạy scan mất hàng giờ.
- Không bỏ quá nhiều rules chỉ để tăng tốc mà không ghi coverage gaps.

### 24.3. Quota breach phải có trạng thái rõ

Nếu cluster hết quota/DB chưa start, pipeline phải báo **PROVISION_INCOMPLETE**. Không biến lỗi tài nguyên thành “DAST 0 vulnerabilities” hoặc tiếp tục gate PASS. Nên có capacity alerts để phân biệt lỗi sản phẩm với lỗi môi trường test.

## 25. Hardening CI khi Dockerfile và Compose YAML cũng là mã PR

Một điểm tinh tế của ví dụ mục 10: **compose.preview.yml và Dockerfile được checkout từ PR**. Người có quyền sửa PR có thể thay đổi script build, thêm container mounts, thay network, đổi lệnh seed hoặc biến target. Điều kiện same-repo không phải bằng chứng nội dung các tệp này đã được review bảo mật.

### 25.1. Kiểm soát cấu hình chạy từ PR

| Tài sản do PR có thể sửa | Rủi ro | Biện pháp |
|---|---|---|
| **Dockerfile** | Build steps thực thi code, tiếp xúc build context | Runner tạm không secrets, build sandbox, .dockerignore |
| **compose.preview.yml** | Privileged/host mounts, network thay đổi, extra services | Trusted Compose profile hoặc policy validation trước chạy |
| **CI workflow YAML** | Có thể đổi permissions, skip checks, thay target | Branch protection, CODEOWNERS review, organization policies |
| **ZAP plan/rules config** | Đổi scope, tắt rules, active ngoài quyền | Lấy bản policy từ nhánh/nguồn tin cậy |
| **Test fixtures/seed scripts** | Tạo data không đúng, gọi external services | Isolated DB/network, test-only stubs |
| **Artifact/report filename** | Path traversal/overwrite hoặc upload sai | Fixed paths do pipeline đặt |
| **PR metadata** | Shell injection nếu đưa title/branch vào run | Trusted numeric IDs, quoted arguments |
| **Build image** | Chứa code tùy ý, network/secret exfil | Isolated runtime, no-prod credentials |

**Điểm thực hành quan trọng:** pipeline mẫu chỉ dùng runner disposable, không production secrets, nhưng **môi trường Docker không phải sandbox tùy ý cho contributors từ bên ngoài**. Trong hệ thống có mức trust thấp, hãy dùng:

1. Trusted workflow/Compose manifest được quản lý trên protected branch.
2. Build worker riêng không có cloud/registry-write privileges không cần thiết.
3. Container/image policy để chặn privileged, hostPath/docker.sock, host network, root credentials.
4. Attestation/digest và source SHA checks trước khi trusted broker deploy.
5. Cluster/namespace sandbox với egress deny, quotas và Pod Security.
6. Independent trusted gate, không để PR vô hiệu hóa toàn bộ scanner.
7. Human approval cho preview có quyền cao hoặc active DAST.

### 25.2. Checkout không nên để lại credential trong build context

Workflow ví dụ dùng **persist-credentials: false** với actions/checkout. Nó hạn chế việc lưu GitHub auth credential vào checkout config cho các bước sau; đồng thời **.dockerignore** nên loại .git, local tokens, credentials và artifacts không cần thiết khỏi Docker build context. Không có một flag nào đảm bảo an toàn nếu PR runner vẫn có access tới các secrets/broad tokens khác.

### 25.3. Chỉ cho scanner dùng target đã được phê duyệt

Một target thường được định nghĩa ở **trusted policy**, không lấy trực tiếp từ PR:

~~~text
environmentId = broker-issued identity
target = exact internal service name "http://app:8080"
allowedHost = app
allowedPort = 8080
allowedNetwork = preview-only network
allowedProtocol = http in isolated lab
allowedPaths = approved test routes
maxScanDuration = configured by security policy
~~~

Khi chạy Kubernetes/preview domain, broker trả URL đã validate dưới domain tổ chức. Không cho user chọn **URL bất kỳ** làm target DAST, tránh biến CI thành nơi gửi request tới tài nguyên ngoài quyền.

## 26. Debug preview failures mà không nhầm scanner findings

### 26.1. Bảng triệu chứng và cách kiểm

| Triệu chứng | Nguyên nhân thường gặp | Kết luận đúng |
|---|---|---|
| Compose up dừng ở unhealthy | Healthcheck dùng curl nhưng image không có curl; DB migration chưa xong | DEPLOY/READY_INCOMPLETE |
| App trả 200 /health nhưng API 503 | Liveness không phản ánh DB/queue readiness | INCOMPLETE |
| ZAP báo không resolve app | Scanner không trên đúng Compose network hoặc DNS bị chặn | SCAN_INCOMPLETE |
| ZAP thấy 0 URLs | Sai base URL, empty app, blocked auth | COVERAGE_GAP |
| ZAP chỉ thấy /login | Cookie/token không tồn tại/hết hạn | AUTH_INCOMPLETE |
| ZAP report không được tạo | Mounted folder chưa writable cho scanner UID | REPORT_INCOMPLETE |
| ZAP exit 3 | Tool/config/network/system error | SCAN_INCOMPLETE |
| Baseline exit 2 | WARN alerts chưa qua triage | REVIEW |
| Full scan gây lỗi record state | Active rules hoặc crawler có side effects | TEST_SAFETY_FAILURE |
| Timeout khi app vẫn đang deploy | Readiness gate quá sớm hoặc queue lag | INCOMPLETE |
| Image SHA không khớp PR | Preview stale/reused tag | STALE_RESULT |
| Token test gọi production IdP | Auth config sai environment | POLICY_BLOCKED, kiểm hậu quả |
| Preview DB chứa dữ liệu thật | Data isolation thất bại | STOP/INCIDENT theo policy |
| PR closed nhưng ingress còn mở | Cleanup event miss, janitor lỗi | CLEANUP_FAILED |
| Namespace không xóa được | Finalizer, PVC, external LB | CLEANUP_PENDING + platform ticket |
| ZAP báo nhiều 5xx khi DB chưa seed | Phát hiện nhiễu do setup | Fix preconditions rồi rescan |
| Không có finding nhưng CodeQL báo SQLi | DAST rule/passive/auth chưa bao phủ | SAST triage vẫn mở |
| Hai PR quét cùng một URL | Reused env ID/race | INVALID_TARGET/STALE_RESULT |
| Artifacts báo có secret | Report/log redaction thất bại | Security handling/rotation nếu cần |

### 26.2. Các bước chẩn đoán có thứ tự

1. Check **run ID, source SHA, image digest và environment ID**.
2. Check policy: event PR có được phép provision/scan không?
3. Check provisioning/cluster/Compose health, không chạy DAST khi chưa READY.
4. Check seed marker, DB tenant A/B, ownership và expected business response.
5. Check network của scanner tới **đúng internal host**.
6. Check ZAP context, auth verification và route inventory.
7. Check scanner process status, warnings/errors và report file.
8. Check business side effects từ những requests đã gửi.
9. Check cleanup state và environment expiry.
10. Ghi root cause thuộc **test infrastructure, scanner config hay application vulnerability**.

Đừng tự sửa bằng cách mở internet egress, tắt auth, xóa all NetworkPolicies hoặc gắn **continue-on-error** cho toàn pipeline. Những cách đó có thể khiến báo cáo đẹp hơn nhưng bề mặt thật lại không được kiểm.

### 26.3. Sơ đồ quyết định khi ZAP không có alert

~~~mermaid
flowchart TD
    A["ZAP report: zero alerts"] --> B{"Scanner process success?"}
    B -- "No" --> I["INCOMPLETE"]
    B -- "Yes" --> C{"Target health/seed success?"}
    C -- "No" --> I
    C -- "Yes" --> D{"Authenticated routes and roles covered?"}
    D -- "No" --> G["COVERAGE_GAP"]
    D -- "Yes" --> E{"Required rules and tests executed?"}
    E -- "No" --> G
    E -- "Yes" --> F["PASS only for tested policy/scope"]
~~~

**Kết quả “pass for tested scope” không có nghĩa không tồn tại vulnerability ngoài scope.**

## 27. Ma trận kiểm thử an toàn cho pipeline preview per PR

Mỗi ca trong bảng cần **tạo fixture và kiểm kết quả**, không thực thi trực tiếp các URL/shell command trong bài trên production.

| Case ID | Kịch bản | Expected |
|---|---|---|
| PR01 | PR cùng repository, policy cho phép | Preview tạo theo đúng run |
| PR02 | PR từ fork chưa có approval | SKIPPED_BY_POLICY, không secret leak |
| PR03 | PR title/branch có ký tự lạ | Không ảnh hưởng namespace/shell arguments |
| PR04 | Commit A được update thành B | Báo cáo A không PASS cho B |
| PR05 | Hai PR chạy song song | DB, network, DNS và report tách biệt |
| PR06 | Hai runs của một PR bị cancel | Không xóa nhầm generation mới |
| PR07 | Image tag bị reuse | Digest/SHA mismatch được phát hiện |
| PR08 | Compose app health fail | Không chạy scan, INCOMPLETE |
| PR09 | DB migration fail | Dừng scan, giữ diagnostics sạch |
| PR10 | Fixture seed fail | Không coi login/empty DB là coverage |
| PR11 | User A đọc resource A | 200 đúng fixture |
| PR12 | User A đọc resource B | Denied, không leak dữ liệu |
| PR13 | User B đọc resource A | Denied, không leak dữ liệu |
| PR14 | Anonymous vào private API | 401/403 theo contract, không data leak |
| PR15 | ZAP chỉ thấy login route | COVERAGE_GAP |
| PR16 | Scanner URL bị thay ngoài scope | Block bởi trusted target validation |
| PR17 | Preview app thử egress tới denied test sink | Network policy chặn, có audit |
| PR18 | ZAP spider gặp destructive test route | Route được exclude/nguồn traffic bị chặn |
| PR19 | Baseline có cảnh báo WARN | REVIEW theo policy |
| PR20 | Baseline có FAIL rule | FAIL theo policy |
| PR21 | ZAP process lỗi/exit 3 | INCOMPLETE |
| PR22 | ZAP 0 findings nhưng 0 URLs | COVERAGE_GAP, không PASS |
| PR23 | Report file không ghi được | REPORT_INCOMPLETE |
| PR24 | Artifacts chứa test credential | Redaction/ACL/retention được kiểm |
| PR25 | Scan bị hủy giữa chừng | TTL janitor dọn remote resources |
| PR26 | PR đóng khi preview còn chạy | Authorized cleanup đúng owner |
| PR27 | Cleanup run A thấy namespace B | Không xóa B |
| PR28 | Namespace deletion stuck finalizer | CLEANUP_PENDING và alert |
| PR29 | Quota pod/storage bị vượt | Provision fail, không mở rộng quyền |
| PR30 | Scanner rule pack bị thay trong PR | Trusted policy không bị bypass |
| PR31 | ZAP active profile được yêu cầu | Approval/scope/rate được kiểm |
| PR32 | Callback test định gửi production email | Stub route bắt, không gửi thật |
| PR33 | SPA routes chỉ có sau JS | Ghi coverage gap hoặc dùng crawler phù hợp |
| PR34 | POST trả 202, worker xử lý lỗi | Kiểm async job state và side effects |
| PR35 | Gateway public response khác internal HTTP | Chạy thêm dedicated ingress/TLS test |
| PR36 | Semgrep/CodeQL job không chạy | SAST_INCOMPLETE, không ghi 0 alerts |
| PR37 | Fix merge nhưng preview vẫn artifact cũ | Không CLOSE issue |
| PR38 | Test tenant B không tồn tại | Negative authz result invalid |
| PR39 | Test recovery sau ZAP crash | Artifacts nếu có vẫn lưu an toàn, cleanup |
| PR40 | Risk acceptance hết hạn | Gate review/block theo policy |

### 27.1. Không chạy tất cả case bằng ZAP

**PR01–PR10, PR23–PR30** chủ yếu là **pipeline/platform contract tests**, không phải active DAST. **PR11–PR14, PR38** thuộc integration security/authorization. **PR19–PR22** kiểm scanner/gate. **PR31–PR35** là coverage/specialized behavior. Một hệ thống chỉ dùng ZAP sẽ không tự kiểm trọn ma trận này.

### 27.2. Test hủy job thật phải dùng sandbox

Thử cancellation/failure injection chỉ được làm trên preview test cluster và job không liên quan production. Không dừng random CI runners hoặc xóa real namespaces để kiểm janitor. Với bài lab, dùng run ID giả và inventory giả để unit test cleanup policies, sau đó mới dùng sandbox preview thật.

## 28. False positive, false negative và coverage gap

### 28.1. False positive thường gặp

- ZAP thấy cookie thiếu Secure trong **HTTP-only internal lab**, nhưng production ingress có TLS cookie policy khác; cần kiểm tại edge before severity.
- ZAP báo missing X-Frame-Options trên một JSON API không hiển thị HTML; cần đánh giá loại content và CSP frame-ancestors.
- Spider thấy login POST error trong lúc fixture chưa seed, rồi gắn là app vulnerability.
- App trả 404 theo chủ đích che resource B, scanner hiểu nhầm là missing functionality.
- Một WAF trả 403 đúng policy nhưng tool báo unexpected response.
- Report HTML chứa ví dụ stack trace trong tài liệu, không phải live exception.
- Repeated alerts trên cùng route do nhiều test users; cần correlate nhưng giữ context.
- Một setting ở preview cố tình khác production để bảo vệ môi trường giả, cần xác định nó có ảnh hưởng trực tiếp finding không.

**False positive phải có căn cứ**, không chỉ là “scanner ồn”. Điều chỉnh rule filter đúng scope/fingerprint, có reviewer và hạn review.

### 28.2. False negative và coverage gap

- ZAP không auth nên không vào protected routes.
- API spec thiếu endpoint mới của PR.
- Crawler không xử lý SPA client-side routes.
- Active SQLi/XSS rules không chạy trong baseline.
- Quá ít thời gian cho worker/OAST callback.
- Test data không có tenant B hoặc không đủ ownership.
- Production dùng CDN/TLS/gateway khác preview nội bộ.
- Network policy chặn callback collector, nên không có tín hiệu.
- Scanner image/ruleset khác giữa runs.
- Một workflow condition skip job không được report như incomplete.
- Script dùng exit code 0 để bỏ qua WARN hoặc lỗi tool.
- Report của commit trước được gắn lên commit mới.

Không có alert chỉ là **chưa thấy vấn đề trong traffic/rules đã chạy**. Đo coverage theo endpoints, roles, methods, source SHA và constraints, không chỉ theo số URL spider.

### 28.3. Đối chiếu với Semgrep và CodeQL

| Tín hiệu | Hành động |
|---|---|
| CodeQL báo SQLi, ZAP baseline im lặng | Baseline passive không kiểm active SQLi; review code và chạy test được phép |
| Semgrep báo SSRF trong worker, ZAP không callback | Check worker startup, egress, OAST scope/collector health |
| ZAP thấy BOLA qua A/B tests, SAST không có finding | Tạo issue từ runtime evidence; business authz khó model tĩnh |
| SAST thấy hardcoded secret test fixture | Kiểm liệu secret là giả, có nằm production artifact không |
| ZAP thấy error disclosure chỉ qua ingress | Platform/gateway owner, không chỉ app controller |
| Hai tool báo một root cause | Deduplicate theo instance, giữ provenance |
| Scanner success nhưng application smoke tests FAIL | Không coi DAST PASS, môi trường không hợp lệ |

**CI/CD đúng là kết hợp bằng chứng từ nhiều tầng, không bắt các tool phải cho kết quả giống nhau.**

## 29. Observability, audit và số liệu để vận hành preview environments

Một PR preview có thể tạo hàng chục containers/pods, nhiều retries và hơn một báo cáo. Nếu thiếu correlation, reviewer rất khó biết finding nào thuộc build nào hoặc môi trường nào đang bị bỏ quên.

### 29.1. Chuỗi correlation tối thiểu

~~~text
repository -> PR number
            -> head/merge SHA
            -> run ID and attempt
            -> image digest
            -> preview environment ID / generation
            -> deployment record
            -> fixture dataset version
            -> auth test user/role
            -> ZAP scan run ID / rule policy version
            -> report artifact ID
            -> gate decision / reviewer
            -> cleanup inventory event
~~~

Nên log timestamp UTC và trace ID ở các lớp application, gateway, scanner và broker. Không đưa token, raw cookies, password hoặc data tenant thật vào log. Nếu có API request ID từ client, cần validation để tránh log injection hoặc spoofing.

### 29.2. Các chỉ số quan trọng

| Metric | Ý nghĩa | Sai lầm khi diễn giải |
|---|---|---|
| **Preview provisioning success** | % runs provision và ready | Container running không chứng minh readiness |
| **Time to first READY** | Độ trễ từ PR event tới app sẵn sàng | Không tính chỉ build mà bỏ seed/auth |
| **DAST completion rate** | Tỷ lệ jobs ZAP chạy trọn vẹn | 0 alert không đồng nghĩa coverage |
| **Authenticated route coverage** | Routes trong scope được test với role hợp lệ | Một request 401 không tính đạt |
| **Role/tenant scenario coverage** | A/A, B/B, A/B và write controls được kiểm | 404 ID không tồn tại giả negative PASS |
| **Scan warning triage latency** | Thời gian xử lý WARN/new alerts | Bulk dismiss làm số đẹp giả |
| **Confirmed regressions caught** | Security fixes thất bại bị chặn trước merge | Cần định nghĩa verified cases |
| **Mean preview lifetime** | Chi phí sử dụng resources | Nhanh nhưng cleanup chưa xong |
| **Orphan resource count** | Số preview quá TTL/có cleanup lỗi | Không được loại khỏi báo cáo |
| **Time to cleanup** | Từ done/cancel đến verified destroyed | Xóa namespace request chưa đồng nghĩa xong |
| **Report redaction compliance** | Artifacts được bảo vệ và sanitized | No raw logs không phải no secrets trong HTML |
| **SAST+DAST gate health** | Tỷ lệ required jobs chạy đủ | Continue-on-error làm green giả |

### 29.3. Công thức tham khảo

~~~text
PreviewReadinessRate =
  count(previews satisfying health + seed + baseline assertions)
  --------------------------------------------------------------
  count(previews attempted in evaluated period)

AuthCoverageRate =
  count(required role-route pairs with valid positive/negative tests)
  ---------------------------------------------------------------
  count(required role-route pairs in scoped test plan)

CleanupSuccessRate =
  count(preview instances verified fully removed within TTL)
  ----------------------------------------------------------
  count(preview instances whose lifecycle ended)

DASTExecutionCompleteness =
  count(scans with valid target + auth + tool success + report)
  -----------------------------------------------------------
  count(required DAST runs)
~~~

Mỗi mẫu số phải xác định **phạm vi, thời gian, repository và exclusion policy**. Một PR từ fork bị skip theo trust policy không được âm thầm cộng vào số run PASS.

## 30. Tình huống xuyên suốt: PR 381 bổ sung API xem hóa đơn

### 30.1. Bối cảnh và thay đổi

Dự án giả **orders-api** có endpoint mới:

~~~text
GET /api/v1/invoices/{invoiceId}
Authentication: session/JWT test
Business policy:
  user thuộc tenant A chỉ xem invoice của A
  user thuộc tenant B chỉ xem invoice của B
  support role có sharing grant riêng nếu được phê duyệt
~~~

PR **381** thêm controller và sửa authorization service. SAST Semgrep/CodeQL chạy trên source trước khi build preview; integration tests có hai tenant. Team muốn DAST tìm những lỗi bị bỏ sót trong HTTP layer, cookie và session behavior.

### 30.2. Workflow dự kiến

~~~mermaid
sequenceDiagram
    participant G as GitHub PR
    participant CI as CI runner
    participant APP as Ephemeral app
    participant DB as Test DB
    participant Z as ZAP scanner
    participant R as Report/Gate
    G->>CI: PR #381 updated (SHA-X)
    CI->>CI: SAST + build in low-trust runner
    CI->>APP: Provision isolated preview by run ID
    CI->>DB: Migrate + seed A/B fixtures
    CI->>APP: Verify readiness, image SHA
    CI->>APP: Authenticate as A/B test users
    CI->>Z: Approve target app only
    Z->>APP: Scoped spider/passive HTTP traffic
    Z-->>R: Alerts + scan coverage
    CI-->>R: A/B security regression assertions
    R-->>G: PASS/FAIL/REVIEW/INCOMPLETE for SHA-X
    CI->>APP: Destroy preview + revoke test identity
    CI->>DB: Delete test data/volume
~~~

### 30.3. Expected positive/negative behavior

| Step | Identity | Request/điều kiện | Kỳ vọng |
|---|---|---|---|
| T1 | A | GET invoice-A1 | 200, marker A |
| T2 | B | GET invoice-B1 | 200, marker B |
| T3 | A | GET invoice-B1 | 403/404, không marker B |
| T4 | B | GET invoice-A1 | 403/404, không marker A |
| T5 | Anonymous | GET invoice-A1 | 401/challenge theo contract |
| T6 | A viewer | PATCH invoice-B1 | Denied, B không đổi |
| T7 | A | Cookie và error headers | Theo security contract |
| T8 | Scanner | Access destructive path | Không được quét |
| T9 | App worker | Outbound callback | Chỉ sink giả của preview |
| T10 | Cleanup | PR scan kết thúc | Xóa đúng environment generation |

Không được xem T3/T4 là PASS nếu B1/A1 không tồn tại; phải có **positive baseline T1/T2**. Nếu response 403 nhưng record B đã đổi sau PATCH, **authorization test FAIL** dù ZAP không báo.

### 30.4. Giả lập ba kết quả khác nhau

**Kịch bản A — DAST đúng:** Build SHA-X READY, fixtures A/B đúng, scanner tới API public và private, alerts đã được triage, regression T1–T10 đạt; báo **PASS trong phạm vi đã kiểm** và dọn môi trường.

**Kịch bản B — Scanner không auth:** App READY nhưng ZAP chỉ thấy /login và 401 ở mọi private route. Không có High alerts. Kết luận **AUTH_INCOMPLETE/COVERAGE_GAP**, không được ghi PASS.

**Kịch bản C — Cross-tenant leak:** A có thể nhận invoice-B1. Dù scanner passive không tự phát BOLA, integration security tests phát hiện **FAIL**. Tạo ticket, giữ evidence đã redact, stop release và dọn preview; không giữ server chứa lỗ hổng public để review.

### 30.5. Gắn report với đúng commit

~~~text
findingId: SEC-PR381-001
prNumber: 381
sourceSha: SHA-X
imageDigest: DIGEST-X
previewEnvId: pr-381-run9021
scanner: ZAP baseline + scripted A/B assertions
observed: [sanitized actual evidence]
verdict: [confirmed/false-positive/inconclusive]
gate: FAIL
cleanup: DESTROYED_VERIFIED
~~~

Nếu PR có commit **SHA-Y** sau đó, report này vẫn là chứng cứ lịch sử của **SHA-X**, không chứng minh SHA-Y an toàn hay đã được deploy.

## 31. Bài tập tình huống và lời giải

### Bài A — Dùng PR title làm namespace

**Tình huống:** Pipeline lấy toàn bộ PR title làm tên namespace rồi nối vào shell command.

**Đáp án:** Sai trust boundary. PR title là input chưa tin cậy và không phù hợp naming. Dùng numeric PR ID + run ID, validate, quote args, không dùng sh -c với dữ liệu này.

### Bài B — Fork PR cần cloud secrets

**Tình huống:** Team muốn đổi sang pull_request_target để có deploy token rồi checkout code fork và chạy npm install.

**Đáp án:** Đây là anti-pattern có rủi ro thực thi code chưa tin cùng secrets. Dùng PR workflow không secret trong sandbox hoặc broker/approval riêng; privileged workflow không chạy PR code.

### Bài C — Container chạy nhưng ZAP chỉ thấy 503

**Tình huống:** Docker Compose báo running, DB migration chưa hoàn thành.

**Đáp án:** Readiness chưa đạt. Cấu hình healthcheck, chờ DB/migration/fixtures và smoke assertions trước DAST. Ghi INCOMPLETE nếu không ready.

### Bài D — ZAP có 0 alerts nhưng 0 URLs

**Tình huống:** Scanner target sai network, không resolve app.

**Đáp án:** SCAN_INCOMPLETE, không PASS. Kiểm scanner joined network, target đúng service DNS và health.

### Bài E — 401 trên mọi private endpoint

**Tình huống:** Test token hết hạn, spider chỉ thấy /login.

**Đáp án:** AUTH_INCOMPLETE/COVERAGE_GAP. Tạo test users và auth verification, không coi 0 findings là an toàn.

### Bài F — Warning từ ZAP Baseline

**Tình huống:** Baseline exit 2, CI action vẫn xanh vì continue-on-error.

**Đáp án:** Gate sai nếu chưa triage. Capture exit code, báo REVIEW hoặc block theo policy, giữ report rồi cleanup.

### Bài G — ZAP Baseline có phát active SQLi requests không?

**Đáp án:** Theo packaged baseline, nó spider và chạy passive rules, không thực thi active SQLi checks. Có thể dùng active/API scan riêng khi có approval, data fixtures và rate limits.

### Bài H — Same-repo PR sửa Compose để mount Docker socket

**Tình huống:** Contributor đổi compose.preview.yml thêm privileged service.

**Đáp án:** Đây là thay đổi nguy hiểm trong cấu hình chạy code PR. Dùng trusted Compose profile hoặc admission/policy validation, runner disposable no secrets; không dùng Docker daemon/quyền production trên runner.

### Bài I — PR 381 commit B đến lúc run A đang scan

**Tình huống:** Preview cùng URL được redeploy commit B khi scanner A đang chạy.

**Đáp án:** Result invalid/stale vì target thay đổi trong lúc scan. Dùng mỗi-run env, generation locking hoặc quét lại đúng SHA. Cleanup A không xóa B.

### Bài J — Namespace đã xóa nhưng LoadBalancer còn tính phí

**Tình huống:** API deletion accepted, external LB vẫn còn.

**Đáp án:** Cleanup chưa được verify. Janitor kiểm PVC/LB/DNS/object store và ghi cleanup pending, không báo DESTROYED.

### Bài K — DAST muốn đi theo redirect ra public IdP

**Tình huống:** Login test redirect đến production identity provider.

**Đáp án:** Block vì ngoài scope; cấu hình test realm/identity stub và auth flow sandbox. Không tự mở network/scan target ngoài quyền.

### Bài L — App gọi webhook production khi active scan

**Tình huống:** Một GET không đúng semantics tạo payment callback ngoài môi trường.

**Đáp án:** Dừng test, kiểm incident/safety theo tác động, thay bằng stub và egress deny. Spider dù passive vẫn phát requests.

### Bài M — Namespace có default deny NetworkPolicy nhưng scanner không vào được app

**Tình huống:** Pod và Service đều READY, traffic bị chặn.

**Đáp án:** Deny-all hoạt động như thiết kế. Thêm allow **scanner-to-app** và app-to-DB/DNS cần thiết theo pod/namespace selectors đã được duyệt, không xóa toàn policy.

### Bài N — GitHub run bị cancel trước cleanup

**Tình huống:** Một preview remote vẫn đang chạy sau run cancel.

**Đáp án:** Dùng trusted TTL janitor/reconciler theo owner/run labels và deadline, không chỉ dựa if: always().

### Bài O — Report của run trước gắn lên PR hiện tại

**Tình huống:** Artifact có nhãn pr-381 nhưng không ghi SHA, PR đã đổi commit.

**Đáp án:** Kết quả thiếu provenance. Gắn scanRunId/source SHA/image digest và chỉ chấp nhận report đúng generation.

### Bài P — DAST báo nhiều warnings HTTP-only

**Tình huống:** Scanner nội bộ dùng HTTP, báo cookie thiếu Secure trong khi production dùng TLS ingress.

**Đáp án:** Đánh giá môi trường ảnh hưởng alert, bổ sung TLS/ingress test và phân loại false positive/coverage; không dismiss bừa tất cả cookie findings.

### Bài Q — Image có digest nhưng chứa PR code chưa tin

**Tình huống:** Team cho rằng image digest đủ chứng minh an toàn để deploy bằng cluster-admin.

**Đáp án:** Digest chỉ xác định bytes, không chứng minh code an toàn. Cần sandbox, trusted broker/RBAC, policy và approval.

### Bài R — ZAP lưu report JSON chứa token test

**Tình huống:** Test token nằm trong report artifact người ngoài có thể tải.

**Đáp án:** Token vẫn là credential; restrict artifact ACL, redact/revoke, kiểm exposure và retention, không cho public upload.

### Bài S — DB test quá nhỏ và không có tenant B

**Tình huống:** Endpoint thuộc tenant A luôn trả 200, BOLA tests bị bỏ.

**Đáp án:** Seed A/B fixtures, xác nhận ownership và negative controls. Nếu thiếu, report COVERAGE_GAP.

### Bài T — Một PR mở nhiều preview quá TTL

**Tình huống:** Hệ thống tạo mới mỗi commit nhưng không tự dọn.

**Đáp án:** Quota concurrency, expiresAt và janitor chạy độc lập với PR workflow; dashboard orphan resources và chi phí.

## 32. Câu hỏi tự đánh giá

**Câu 1.** Vì sao nên tạo preview environment mỗi PR/run?

**Đáp án:** Để kiểm đúng build trong runtime tách biệt, dễ lấy evidence và không ảnh hưởng môi trường dùng chung/production.

**Câu 2.** SAST và DAST khác nhau ở đâu trong pipeline?

**Đáp án:** SAST đọc source/build để tìm code paths; DAST tương tác app chạy thật để quan sát HTTP/security behavior.

**Câu 3.** Một ZAP Baseline scan có hoàn toàn thụ động về traffic không?

**Đáp án:** Không. Baseline spider gửi requests, còn alerts đến từ passive scan; cần xem side effects.

**Câu 4.** ZAP exit code 3 có nghĩa gì?

**Đáp án:** Lỗi khác trong packaged scan, phải báo INCOMPLETE.

**Câu 5.** Vì sao 0 alerts không đủ để PASS?

**Đáp án:** Có thể scanner không auth, không tới routes, không chạy rules hoặc target chưa ready.

**Câu 6.** Namespace Kubernetes có tự cách ly mạng/privileges không?

**Đáp án:** Không. Cần NetworkPolicy enforcement, RBAC, Pod Security, quotas và nhiều layers.

**Câu 7.** Tại sao PR fork không nên được chạy với privileged pull_request_target và secrets?

**Đáp án:** Code fork có thể thực thi trong privileged workflow và chiếm token/secret.

**Câu 8.** Vì sao đặt tên preview theo run ID thay vì branch name?

**Đáp án:** Tránh collision, injection, stale state và cleanup nhầm.

**Câu 9.** Khi nào dùng active DAST?

**Đáp án:** Khi có quyền, lab cô lập, fake data, giới hạn request/rate và rollback/cleanup.

**Câu 10.** Khi nào fixture auth A/B đạt?

**Đáp án:** A và B tự đọc tài nguyên của mình, không đọc trái tenant, không side effect ngoài quyền.

**Câu 11.** Docker Compose internal network có bảo vệ giai đoạn image build không?

**Đáp án:** Không tự động. Build và runner có trust/egress riêng, phải cách ly tương ứng.

**Câu 12.** Hành động cleanup sau cancel có chắc chạy không?

**Đáp án:** Không. Cần TTL janitor cho remote resources và runner disposable cho local.

**Câu 13.** Một ZAP report nên gắn với các identifiers nào?

**Đáp án:** Repo/PR, head/merge SHA, image digest, preview env ID, scan ID, ruleset version và timestamps.

**Câu 14.** Vì sao không nên lấy target URL từ PR comment?

**Đáp án:** Có thể khiến scanner gửi request ngoài phạm vi được cấp phép.

**Câu 15.** SAST báo SQLi nhưng ZAP Baseline không báo thì kết luận gì?

**Đáp án:** Không mâu thuẫn; baseline không active test SQLi, cần source review/integration/DAST theo quyền.

**Câu 16.** Có nên giữ preview lỗi sau khi ZAP FAIL để review không?

**Đáp án:** Không mặc định. Lưu sanitized evidence và teardown; chỉ giữ có phê duyệt, kiểm truy cập và TTL rất rõ.

**Câu 17.** TTLAfterFinished trên Kubernetes Job có tự dọn toàn namespace không?

**Đáp án:** Không. Namespace, Deployment, storage, DNS/LB cần lifecycle controller riêng.

**Câu 18.** PASS của một PR chứng minh điều gì?

**Đáp án:** Các checks bắt buộc đã hoàn thành và đạt trong phạm vi, build, roles, ruleset cụ thể; không chứng minh không còn mọi vulnerability.

## 33. Checklist triển khai preview DAST per PR

### Quyền, phiên bản và nguồn

- [ ] Có policy cho PR cùng repo, fork PR, manual approval và trusted branches.
- [ ] Không dùng pull_request_target để checkout/run code fork cùng secrets.
- [ ] Không chạy workflow_run artifacts chưa tin với privileged secrets.
- [ ] PR run có ít nhất PR number, source/merge SHA, run ID, attempt.
- [ ] Build image có digest/provenance và mapping về đúng source.
- [ ] CI permissions thấp, checkout không để lại credential không cần thiết.
- [ ] Dockerfile/Compose/scan configs từ PR được coi là untrusted, có guard.
- [ ] Trusted DAST policy/ruleset không thể bị PR vô hiệu hóa tùy tiện.
- [ ] Không dùng branch/title/raw PR input để dựng shell commands hoặc target.

### Cô lập và provisioning

- [ ] App, DB, queue, cache, object store thuộc preview, không nối production.
- [ ] Test user/tenant A/B và credentials riêng, không dùng production SSO.
- [ ] Không có production secrets trong runtime/build logs/workspace.
- [ ] Egress app và scanner bị giới hạn theo allowlist ở network layer.
- [ ] Scanner target thuộc hostname/port do broker/pipeline xác minh.
- [ ] No privileged app container, hostNetwork, hostPath hoặc Docker socket mount.
- [ ] Kubernetes quota, limits, RBAC, Pod Security, NetworkPolicy được enforce nếu áp dụng.
- [ ] DNS/TLS/ingress preview thuộc domain tổ chức và có access control.
- [ ] Mỗi environment có owner, run generation và expiresAt.
- [ ] Không cho app hoặc scanner gọi cloud metadata/internal production.

### Readiness và dữ liệu

- [ ] Image digest đúng build mà scanner cần test.
- [ ] DB migrations và dependency readiness hoàn thành.
- [ ] Health checks và smoke business endpoint đạt.
- [ ] Seed script dùng fake data, idempotent/isolated và có version.
- [ ] A/A và B/B positive controls đạt, A/B và B/A negative controls hợp lệ.
- [ ] Cơ chế auth trong ZAP đã được verify trước scan private routes.
- [ ] Error responses/side effects của write được đối chiếu với DB/queue state.
- [ ] Không dùng 0 URLs/401 toàn tập làm DAST PASS.

### ZAP và chất lượng quét

- [ ] Biết rõ đang chạy Baseline/passive, API Scan hay active/full scan.
- [ ] Spider depth/duration, allowed methods và exclusions được phê duyệt.
- [ ] Active scan chỉ chạy với approval, data stubs và rate/rollback controls.
- [ ] ZAP context và hostname/regex scope chính xác; network egress là lớp bổ sung.
- [ ] SPA, GraphQL/OpenAPI, WebSocket/async coverage được ghi riêng.
- [ ] Scanner/ruleset image version/digest và scanRunId được lưu.
- [ ] Exit code 0/1/2/3 được phân loại đúng, không bỏ lỗi tool.
- [ ] Reports có đủ evidence nhưng không lộ secrets/PII ngoài ACL.
- [ ] Findings false positive/duplicate có triage/reviewer phù hợp.
- [ ] Semgrep/CodeQL chạy thành công trên đúng code, không skip rule.
- [ ] Security regression tests bổ sung cho BOLA, authz và side effects.
- [ ] PASS/FAIL/REVIEW/INCOMPLETE/COVERAGE_GAP được phân biệt.

### Vòng đời, cleanup và chi phí

- [ ] DAST report/artifacts đã được lưu an toàn trước teardown.
- [ ] Cleanup chạy sau PASS, FAIL, REVIEW và job lỗi khi có thể.
- [ ] Đã tính phương án run canceled/runner crash ngoài always cleanup.
- [ ] Có TTL janitor độc lập cho namespace, DB, PVC, LB, DNS và secrets.
- [ ] Cleanup xác minh đúng owner/generation, không xóa run mới.
- [ ] Không coi delete request accepted là resource đã bị hủy.
- [ ] Quota concurrency/CPU/memory/storage/bandwidth có giới hạn.
- [ ] Có metrics cho scanner health, auth coverage, preview lifetime, orphan resources.
- [ ] PR close/merge/update tạo lifecycle transitions có audit.
- [ ] Finding không tự CLOSE vì fix merge; deploy và retest đúng version.
- [ ] Không gọi kết quả cũ của SHA-A là PASS cho SHA-B.
- [ ] Mọi ngoại lệ rủi ro có approver, thời hạn và residual risk rõ ràng.

## Tài liệu tham khảo

- [GitHub Actions — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) — ranh giới quyền với untrusted fork PR và privileged workflows.
- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) — least privilege, untrusted input, dependency caching và artifact trust.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — permissions, concurrency, job condition và workflow behavior.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) — pull_request, pull_request_target, workflow_run và closed events.
- [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — build provenance khi cần.
- [Docker Compose — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — health checks, up --wait, --wait-timeout.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/) — service discovery và project networks.
- [OWASP ZAP — Docker Documentation](https://www.zaproxy.org/docs/docker/) — lựa chọn packaged scans, target và container usage.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — time-limited spider, passive rules, exit codes 0/1/2/3.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — quét qua OpenAPI/GraphQL, safe mode.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan, jobs, -autorun, -autocheck.
- [OWASP ZAP — Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — contexts, include/exclude scope, variables và runtime limits.
- [OWASP ZAP — Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — URL/depth/duration và form settings.
- [OWASP ZAP — Passive Scan Wait Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) — đợi passive queue hoàn tất.
- [OWASP ZAP — Report Job](https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/) — report templates và artifact files.
- [OWASP ZAP — Exit Status Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) — exit codes từ alerts/risk policy.
- [OWASP ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — xác thực của DAST scans.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — namespace scoping và giới hạn.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress allow/deny theo CNI.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quota cho compute và storage.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — service account tokens.
- [Kubernetes — TTL Controller for Finished Resources](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — TTL chỉ áp dụng cho finished Jobs.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope, evidence và DAST methodology.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — SAST workflows và triage.

**Ghi nhớ:** preview DAST theo PR chỉ đáng tin khi **artifact đúng source SHA, môi trường cô lập và có data fixtures, scanner được giới hạn quyền và phạm vi, auth/coverage được kiểm, kết quả được triage và tài nguyên được cleanup thật**. ZAP Baseline là bước đầu hữu ích nhưng không thay active DAST có approval hoặc security regression tests; SAST Semgrep/CodeQL tiếp tục phát hiện code paths mà DAST có thể bỏ sót. Luôn tách **PASS, FAIL, REVIEW, INCOMPLETE, COVERAGE_GAP**; không dùng secrets production, không chạy untrusted PR code trong privileged workflow và không để preview resources tồn tại sau hạn.
