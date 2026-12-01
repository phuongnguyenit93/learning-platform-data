# Dùng cùng một image artifact qua các môi trường kiểm thử và triển khai

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một quy trình phân phối image đáng tin cậy cần bảo đảm artifact được kiểm thử ở môi trường trước chính là artifact được đưa tới môi trường sau.

Nguyên tắc cốt lõi là **build một lần, kiểm chứng một lần theo định danh artifact, rồi promote cùng artifact qua các môi trường**. Development, test, staging và production có thể dùng cấu hình, secret, endpoint, dữ liệu và giới hạn tài nguyên khác nhau, nhưng image digest của cùng một release cần được giữ nguyên. Nếu build lại riêng cho từng môi trường, dù cùng source commit, kết quả có thể khác do base image, package repository, dependency, build tool hoặc thời điểm build thay đổi.

Bài học này trình bày cách nhận diện artifact bằng digest, publish lên registry, ghi nhận bằng chứng kiểm thử, promote qua các stage, quản lý khác biệt cấu hình, kiểm soát quyền phát hành và xử lý rollback.

## 1. Vì sao cần dùng cùng một artifact?

Một image container là đầu ra của quá trình build. Nó có thể chứa binary ứng dụng, runtime, thư viện, package hệ điều hành, script và metadata. Sau khi build, image được lưu trong registry và có thể được triển khai ở nhiều môi trường.

Nếu mỗi môi trường tự build image, các khác biệt nhỏ có thể làm thay đổi nội dung:

- Base image tag đã trỏ tới digest mới.
- Package repository đã cập nhật package.
- Dependency chưa được khóa version.
- Build tool hoặc compiler khác phiên bản.
- Build argument hoặc biến môi trường làm thay đổi output.
- File được lấy từ URL thay đổi theo thời gian.
- Build context chứa file không giống nhau.
- Build diễn ra trên platform hoặc toolchain khác nhau.

Kết quả là image đã chạy qua integration test có thể không giống image được chạy ở production. Khi có lỗi, nhóm vận hành khó chứng minh artifact nào đã được kiểm thử.

Build một lần và promote cùng digest tạo ra chuỗi bằng chứng rõ hơn:

1. Source revision được xác định.
2. Pipeline build image và lấy digest.
3. Image được scan, kiểm tra chữ ký, SBOM và policy.
4. Image digest được triển khai vào môi trường test.
5. Test evidence được gắn với digest đó.
6. Cùng digest được promote sang staging và production.
7. Deployment record ghi lại digest, cấu hình và kết quả.

~~~mermaid
flowchart LR
    S[Source commit] --> B[Build image một lần]
    B --> R[Push vào registry]
    R --> D[Chốt image digest]
    D --> V[Scan và verify]
    V --> T[Deploy test]
    T --> I[Integration / acceptance tests]
    I --> G{Gate đạt?}
    G -->|Không| X[Block release]
    G -->|Có| P[Promote cùng digest]
    P --> ST[Staging]
    ST --> A[Approval]
    A --> PR[Production]
~~~

## 2. Phân biệt source revision, tag và digest

Ba định danh thường xuất hiện trong pipeline có ý nghĩa khác nhau:

| Định danh | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Source revision | Git commit SHA | Xác định trạng thái mã nguồn được dùng để build |
| Image tag | orders-api:2.4.0 | Tên dễ đọc, có thể được cập nhật để trỏ tới artifact khác |
| Image digest | orders-api@sha256:... | Định danh nội dung manifest hoặc image index bằng hash |

Tag hữu ích cho người vận hành và giao tiếp release, nhưng không phải định danh bất biến. Nếu registry cho phép ghi đè tag, cùng một tag có thể trỏ tới image khác ở hai thời điểm.

Digest xác định nội dung của manifest hoặc index. Khi một digest được dùng trong deployment manifest, runtime lấy đúng artifact được tham chiếu, miễn là registry còn lưu artifact đó và digest được xác minh.

Ví dụ:

~~~text
registry.example.com/team/orders-api:2.4.0
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Nên lưu cả tag và digest trong release metadata. Tag giúp tra cứu; digest là khóa để chứng minh image nào đã được kiểm thử và triển khai.

### Lấy digest sau khi push

Với Docker Buildx, pipeline có thể xuất metadata build:

~~~bash
docker buildx build \
  --tag registry.example.com/team/orders-api:2.4.0 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Sau đó đọc digest từ metadata theo schema của phiên bản Buildx đang dùng hoặc lấy digest từ registry. Không tự tạo digest từ tag và không giả định tag chưa bị cập nhật.

Có thể inspect image trên registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

Ghi lại digest được trả về cùng source commit và build run ID. Nếu tag được push lại, release record cũ vẫn giữ digest ban đầu.

## 3. Build một lần và publish vào registry

Một pipeline nên tạo image từ source revision đã xác định và publish vào registry có kiểm soát quyền.

Ví dụ pipeline build:

~~~bash
set -euo pipefail

IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG=2.4.0

docker buildx build \
  --tag "$IMAGE_REPO:$IMAGE_TAG" \
  --push \
  --provenance=true \
  --sbom=true \
  .
~~~

Đây là skeleton minh họa. Pipeline thực tế cần lấy tag từ release version hoặc commit, xác thực với registry, pin phiên bản builder và thu thập digest từ output. Không dùng tag mutable như latest làm khóa duy nhất của release.

Registry cần có các kiểm soát:

- Authentication cho CI và deployment agent.
- Authorization phân biệt quyền push, pull, delete và quản trị.
- TLS khi truyền dữ liệu.
- Audit log cho thao tác push/delete/tag.
- Retention policy không xóa image đang được triển khai hoặc cần rollback.
- Replication/cache nếu nhiều môi trường hoặc vùng địa lý cần truy cập.
- Chính sách immutable tag nếu registry hỗ trợ.
- Bảo vệ attestation, signature và SBOM đi kèm artifact.

Nên tách quyền build/push khỏi quyền deploy. Pipeline build có thể được phép push image vào repository release; deployment identity chỉ cần pull artifact đã được phê duyệt. Điều này giảm khả năng một workload runtime bị xâm phạm rồi ghi đè image phát hành.

## 4. Xác minh artifact trước khi đưa vào môi trường test

Không nên triển khai image chỉ vì lệnh build trả về thành công. Trước khi test, cần xác minh artifact:

| Kiểm tra | Bằng chứng |
| --- | --- |
| Identity | Repository, tag, manifest/index digest |
| Platform | OS, architecture và variant được publish |
| Source | Commit/revision và build context |
| Provenance | Builder, workflow, source và build parameters |
| SBOM | Danh sách component gắn với đúng digest |
| Vulnerability | Scanner result và policy decision |
| Signature | Signer identity hoặc key được tin cậy |
| Image configuration | Entrypoint, user, exposed ports và metadata |
| Build result | Build ID, timestamp và log |

Nếu pipeline ký image, xác minh chữ ký theo policy đã cấu hình. Ví dụ với cosign và public key:

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Nếu dùng keyless signing, verifier cần kiểm tra certificate identity, issuer và workflow identity được phép. Không chấp nhận chữ ký chỉ vì chữ ký tồn tại; phải xác định ai được quyền phát hành artifact.

Provenance cho biết artifact được tạo từ source và quy trình nào. SBOM mô tả các thành phần được phát hiện. Vulnerability scan đối chiếu inventory với dữ liệu lỗ hổng. Các bằng chứng này bổ sung cho nhau và cần cùng trỏ tới đúng digest.

## 5. Kiểm thử image theo digest

Môi trường test cần triển khai image bằng digest đã được xác minh. Ví dụ:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:IMAGE_DIGEST

docker run -d \
  --name orders-api-test \
  --env-file ./environments/test.env \
  --publish 127.0.0.1:18080:8080 \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

IMAGE_DIGEST là placeholder, phải được pipeline thay bằng digest thực. Không để script release dùng nguyên chuỗi placeholder.

Test nên bao gồm các lớp phù hợp với ứng dụng:

- Smoke test xác nhận process khởi động và endpoint cơ bản hoạt động.
- Integration test xác nhận kết nối database, queue, cache hoặc service phụ thuộc.
- Contract test xác nhận API tương thích với client/service liên quan.
- Functional test kiểm tra luồng nghiệp vụ chính.
- Security test kiểm tra cấu hình, quyền và bề mặt tấn công.
- Performance/load test kiểm tra latency, throughput và resource behavior.
- Migration test kiểm tra nâng cấp schema và khả năng tương thích ngược.
- Restart/recovery test kiểm tra process và dữ liệu sau khi container được tạo lại.

Kết quả test cần ghi image digest. Nếu test report chỉ ghi tag, sau này không thể chắc chắn nội dung nào đã được kiểm thử nếu tag bị thay đổi.

### Gắn test evidence với digest

Một test record tối thiểu có thể chứa:

~~~yaml
test_run:
  application: orders-api
  environment: test
  image:
    repository: registry.example.com/team/orders-api
    digest: sha256:IMAGE_DIGEST
    platform: linux/amd64
  source_revision: abc123def456
  config_revision: test-config-42
  pipeline_run: ci-1842
  suites:
    smoke: passed
    integration: passed
    contract: passed
    security: passed
  completed_at: "2026-12-01T08:30:00Z"
~~~

Các giá trị là ví dụ. Test system cần tạo record tự động từ artifact thực tế và kết quả chạy, không điền thủ công theo trí nhớ.

## 6. Promote cùng digest giữa các môi trường

Promote là thay đổi trạng thái phê duyệt hoặc phạm vi triển khai của một artifact đã tồn tại. Promote không cần build lại image.

Ví dụ một release được đưa qua ba môi trường:

| Stage | Image digest | Cấu hình môi trường | Gate |
| --- | --- | --- | --- |
| Test | Digest A | Test database, mock endpoint, logging chi tiết | Smoke và integration |
| Staging | Digest A | Dữ liệu đã ẩn danh, endpoint gần production | Acceptance, load và security |
| Production | Digest A | Secret production, resource limits và policy production | Approval và production checks |

Digest giữ nguyên; cấu hình được chọn theo môi trường. Nếu staging cần một bản image khác vì sửa lỗi, đó là artifact mới và cần chạy lại các gate tương ứng.

Quy trình promote:

1. Chọn release record đã qua gate trước.
2. Xác nhận digest trong record tồn tại ở registry.
3. Xác minh chữ ký, provenance và SBOM.
4. Xác nhận test evidence tham chiếu đúng digest.
5. Render cấu hình dành cho môi trường đích.
6. Kiểm tra secret reference, volume, network và resource settings.
7. Yêu cầu approval nếu policy quy định.
8. Triển khai digest đã phê duyệt.
9. Chạy smoke/health checks.
10. Ghi deployment record và kết quả.

### Không build lại ở stage sau

Nếu pipeline chạy build riêng khi chuyển từ staging sang production, dù cùng source commit, artifact có thể khác. Cách làm đó phá vỡ liên kết giữa test evidence và production artifact.

Thay vào đó, hãy chuyển cùng digest qua stage. Nếu có lý do bắt buộc phải rebuild, tạo release candidate mới, lấy digest mới và chạy lại các bước xác minh/test cần thiết.

## 7. Khác biệt môi trường nằm ở cấu hình

Cùng image không có nghĩa mọi môi trường phải giống hệt. Mỗi môi trường có thể cần endpoint, secret, mức log, tài nguyên, domain hoặc policy khác nhau.

Những cấu hình thường khác nhau:

- URL database, queue, cache và service phụ thuộc.
- Secret reference/version.
- Feature flags và business configuration.
- Log level và telemetry endpoint.
- CPU/memory limits và replica count.
- Public port, ingress/route và network policy.
- Volume/storage class và backup policy.
- Autoscaling và rollout parameters.
- Rate limit, timeout và retry policy.

Các giá trị này cần được quản lý dưới dạng cấu hình có phiên bản. Không bake endpoint production hoặc credential vào image. Nếu cấu hình thay đổi, cần ghi config revision hoặc checksum cùng deployment record.

~~~mermaid
flowchart TD
    I[Image digest A đã kiểm chứng] --> T[Test deployment]
    I --> S[Staging deployment]
    I --> P[Production deployment]
    T --> TC[Test config + test secrets]
    S --> SC[Staging config + staging secrets]
    P --> PC[Production config + production secrets]
~~~

## 8. Quản lý biến môi trường và secrets

Không phải mọi dữ liệu cấu hình đều có độ nhạy giống nhau:

- Giá trị không nhạy cảm như log level hoặc feature flag có thể nằm trong config file.
- Endpoint nội bộ có thể cần hạn chế quyền đọc nhưng không nhất thiết là secret.
- Password, API token, private key và certificate private key cần secret manager hoặc cơ chế secret mount.
- Release record chỉ nên lưu secret reference/version, không lưu secret value.

Trong Docker Compose, có thể dùng biến môi trường theo file riêng cho mỗi môi trường:

~~~bash
docker compose --env-file environments/test.env \
  -f compose.yaml \
  up -d
~~~

File test.env phải được quản lý theo chính sách phù hợp; không commit credential thật. Lưu ý file dùng để nội suy Compose và biến truyền vào container là hai khái niệm có thể khác nhau; khai báo service environment rõ ràng.

Với secret, dùng Compose secrets hoặc tích hợp secret manager tùy môi trường. Ví dụ secret được mount thành file:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    environment:
      APP_ENV: staging
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/staging-db-password.txt
~~~

Ví dụ giả định ứng dụng hỗ trợ biến DB_PASSWORD_FILE. Trong production, nên cấp secret từ secret manager hoặc nền tảng quản lý secret; file nguồn không được commit vào repository.

Secret rotation có thể diễn ra mà không cần build lại image. Cần ghi lại secret version/reference được dùng, xác minh ứng dụng đọc được secret mới và thu hồi version cũ sau khi rollout hoàn tất.

## 9. Render và validate cấu hình trước khi deploy

Cấu hình triển khai cần được render từ nguồn đã version hóa. Trước khi áp dụng, kiểm tra:

- Image reference là digest đã phê duyệt.
- Platform phù hợp với node/daemon.
- Biến bắt buộc đã được cấp.
- Secret reference tồn tại và workload identity có quyền đọc.
- Volume và mount source hợp lệ.
- Port không xung đột.
- CPU/memory/PID limits hợp lý.
- Healthcheck và dependency condition đúng.
- Security options và user phù hợp.
- Không có secret value trong output hoặc log.

Với Compose:

~~~bash
docker compose --env-file environments/staging.env \
  -f compose.yaml \
  config --quiet
~~~

Có thể liệt kê image reference:

~~~bash
docker compose --env-file environments/staging.env \
  -f compose.yaml \
  config --images
~~~

Nếu cần xem cấu hình đã nội suy, hãy xử lý output trong môi trường an toàn. Không ghi toàn bộ cấu hình ra CI log nếu có thể chứa secret.

Với Kubernetes, validate manifest bằng schema/tooling của cluster và policy trước khi apply. Cần kiểm tra image digest, namespace, service account, secret reference, volume claim và resource requests/limits.

## 10. Ví dụ một pipeline promote image qua test, staging và production

Một pipeline khái quát:

~~~text
BUILD
  - checkout source commit
  - resolve locked dependencies
  - build image
  - push image
  - capture immutable digest

VERIFY
  - inspect image manifest and platforms
  - generate SBOM
  - scan vulnerabilities and licenses
  - verify/sign image and attestations
  - store build metadata

TEST
  - deploy digest to test environment
  - run smoke and integration tests
  - attach test evidence to digest
  - block on failed policy or tests

STAGING
  - promote the same digest
  - apply staging configuration and secrets
  - run acceptance, load and security checks
  - collect release approval

PRODUCTION
  - promote the same digest
  - apply production configuration and secrets
  - perform controlled rollout
  - verify health and business smoke tests
  - store deployment record
~~~

Pipeline cần truyền digest qua các stage bằng artifact metadata hoặc release manifest. Không tìm lại image theo tag ở mỗi stage vì tag có thể thay đổi.

Một release manifest có thể chứa:

~~~yaml
release:
  name: orders-api
  version: "2.4.0"
  source_revision: abc123def456
  image:
    repository: registry.example.com/team/orders-api
    tag: "2.4.0"
    digest: sha256:IMAGE_DIGEST
    platforms:
      - linux/amd64
      - linux/arm64
  evidence:
    sbom: orders-api.sbom.cdx.json
    signature: verified
    provenance: verified
    vulnerability_policy: passed
  tests:
    test_run: ci-1842
    staging_run: deploy-581
    result: passed
~~~

Manifest này là metadata phát hành, không phải file cấu hình chứa secret. Pipeline cần tạo nội dung từ kết quả thực tế và giữ lại lịch sử từng release.

## 11. Image đa nền tảng và promote theo digest

Một image đa nền tảng có thể được publish dưới dạng OCI image index chứa manifest con cho linux/amd64, linux/arm64 hoặc platform khác.

Khi promote, cần hiểu digest đang tham chiếu tới:

- **Index digest:** nội dung index liệt kê nhiều manifest con.
- **Platform manifest digest:** nội dung image cho một platform cụ thể.

Nếu triển khai cùng index digest trên node amd64 và arm64, runtime có thể chọn manifest con tương ứng. Tuy nhiên, test evidence cần chứng minh các platform quan trọng đã được kiểm thử. Chỉ test amd64 không đủ để kết luận binary arm64 hoạt động.

Inspect image:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

Lưu index digest và các platform manifest digest trong release metadata khi cần truy vết. Không thay digest bằng tag khi chuyển stage.

Với workload có yêu cầu platform cụ thể, cấu hình platform trong deployment và kiểm tra node architecture. Nếu image chỉ có một platform, pipeline phải chặn promotion tới môi trường có node không tương thích.

## 12. Kiểm soát quyền trong quy trình phân phối

Một quy trình an toàn nên tách vai trò:

| Identity | Quyền cần thiết |
| --- | --- |
| Build runner | Đọc source/dependency, build và push vào repository được chỉ định |
| Scanner/verifier | Pull image, đọc SBOM/attestation và gửi kết quả |
| Release approver | Phê duyệt promotion theo policy |
| Deployment runner | Pull artifact đã phê duyệt và cập nhật workload |
| Runtime workload | Chỉ nhận quyền truy cập dependency và secret cần thiết |
| Registry administrator | Quản trị retention, repository và access policy |

Không dùng một credential quản trị registry cho mọi pipeline. Credential build không nên có quyền xóa image production; runtime workload không nên có quyền push image; deployment runner không cần quyền sửa repository.

Nên dùng short-lived credential hoặc workload identity nếu nền tảng hỗ trợ. Audit log cần cho biết identity nào push artifact, ký image, phê duyệt release và triển khai digest nào.

## 13. Retention và khả năng truy xuất artifact cũ

Promote cùng digest chỉ hoạt động nếu registry còn lưu image và metadata tương ứng. Retention policy cần cân bằng dung lượng và khả năng rollback/điều tra.

Cần giữ lại:

- Image digest đang chạy ở production.
- Image của các release trước trong cửa sổ rollback.
- SBOM và provenance/attestation liên quan.
- Signature và certificate/identity metadata cần để verify.
- Build logs và test evidence theo chính sách.
- Release manifest và deployment record.
- Image phục vụ điều tra sự cố hoặc yêu cầu audit.

Không xóa image chỉ vì tag đã bị loại bỏ. Một digest có thể vẫn đang được deployment tham chiếu. Trước khi garbage collection, cần kiểm tra deployment inventory, release retention và quy trình legal/security hold nếu có.

## 14. Rollback về artifact đã kiểm thử trước đó

Rollback nên chọn release record cũ đã được xác minh, sau đó triển khai lại đúng digest và cấu hình tương thích.

Quy trình:

1. Xác định release hiện tại và lỗi cần rollback.
2. Tra release record trước đó.
3. Kiểm tra image digest cũ còn trong registry.
4. Xác minh signature/provenance theo policy hiện tại.
5. Khôi phục deployment configuration revision tương ứng.
6. Xác minh secret reference còn hợp lệ.
7. Kiểm tra database schema/migration tương thích với phiên bản ứng dụng cũ.
8. Deploy digest cũ.
9. Chờ health/readiness và chạy smoke test.
10. Ghi nhận rollback event và kết quả.

Rollback image không tự khôi phục database, volume hay secret. Nếu migration không tương thích ngược, cần kế hoạch riêng để xử lý schema/data. Không tự động restore snapshot nếu chưa đánh giá dữ liệu phát sinh sau thời điểm snapshot.

~~~mermaid
flowchart TD
    A[Release mới gặp lỗi] --> B[Đọc deployment/release record]
    B --> C[Chọn digest đã kiểm thử trước]
    C --> D[Kiểm tra registry và signature]
    D --> E[Khôi phục config revision]
    E --> F[Kiểm tra secret và schema compatibility]
    F --> G[Deploy digest cũ]
    G --> H[Health + smoke test]
    H --> I[Record rollback outcome]
~~~

## 15. Những tình huống làm mất tính nhất quán giữa môi trường

| Triệu chứng | Nguyên nhân | Cách phòng ngừa |
| --- | --- | --- |
| Test pass nhưng production lỗi do binary khác | Build lại image ở production | Promote cùng digest |
| Cùng tag nhưng digest khác | Tag mutable hoặc bị push lại | Lưu và deploy digest |
| Staging dùng base image mới hơn test | Build stage riêng hoặc dependency không khóa | Build once, pin inputs |
| Production thiếu package/manifest | Chỉ publish một platform | Build và verify multi-platform index |
| Config staging vô tình dùng ở production | Override không rõ nguồn hoặc merge sai | Tách config theo môi trường, validate |
| Secret không có ở môi trường đích | Chưa provision secret/reference | Gate kiểm tra secret trước deploy |
| Image cũ không rollback được | Registry retention xóa artifact | Giữ digest theo release/rollback policy |
| Test report không truy ra image | Report chỉ ghi tag | Gắn test evidence với digest |
| Production drift so với Git | Sửa runtime trực tiếp | Desired-state source và drift detection |
| Signature verify thất bại ở stage sau | Trust policy/key/certificate khác nhau | Chuẩn hóa verifier policy và identity |
| Multi-arch test không đầy đủ | Chỉ test một platform | Test native trên từng platform quan trọng |

## 16. Checklist trước khi promote

| Hạng mục | Câu hỏi |
| --- | --- |
| Source | Source revision đã được ghi lại chưa? |
| Build | Build inputs và builder version có được kiểm soát không? |
| Artifact | Digest có được lấy từ output/registry và lưu lại không? |
| Registry | Artifact và attestation còn truy cập được không? |
| Platform | Tất cả platform đích có manifest và test evidence không? |
| Signature | Signer identity và signature có được verify không? |
| Provenance | Build provenance có đáp ứng policy không? |
| SBOM | SBOM có gắn đúng digest không? |
| Security | Vulnerability/license policy đã pass hoặc có exception hợp lệ chưa? |
| Tests | Smoke, integration, contract và acceptance test có tham chiếu digest không? |
| Config | Config revision đã review và validate chưa? |
| Secrets | Secret reference/version có sẵn và workload identity có quyền đọc không? |
| Storage | Volume, backup và migration plan đã sẵn sàng chưa? |
| Runtime | User, capabilities, limits, healthcheck và network policy đúng chưa? |
| Approval | Release đã có approval cần thiết chưa? |
| Rollback | Digest, config revision và dữ liệu cần thiết cho rollback còn sẵn không? |
| Record | Release/deployment record đã lưu đầy đủ chưa? |

## Những ngộ nhận thường gặp

**“Cùng source commit nghĩa là cùng image.”** Build inputs, base image, dependency repository, platform và builder có thể khác. Digest mới là định danh nội dung artifact.

**“Tag version là bất biến.”** Tag có thể được cập nhật theo quyền của registry. Dùng digest trong deployment.

**“Mỗi môi trường cần build image riêng để đổi cấu hình.”** Cấu hình môi trường nên được inject lúc deploy. Không bake endpoint hoặc secret môi trường vào image.

**“Promote là copy source sang stage tiếp theo.”** Promote là đưa cùng artifact đã kiểm chứng sang phạm vi triển khai mới, kèm evidence và approval.

**“Test pass trên amd64 chứng minh arm64 cũng chạy.”** Binary và dependency native có thể khác. Cần test platform thực tế.

**“Có chữ ký là image đã an toàn.”** Chữ ký xác minh nguồn và tính toàn vẹn theo trust policy; cần thêm SBOM, vulnerability scan, test và cấu hình runtime an toàn.

**“Rollback digest cũ là đủ.”** Cần khôi phục cả config tương thích và đánh giá secret, schema, volume/data.

**“Registry có tag cũ là đủ cho rollback.”** Tag có thể bị ghi đè hoặc xóa. Giữ digest, release record và retention policy.

## Kết luận

Dùng cùng một image artifact qua các môi trường giúp bảo đảm image được kiểm thử chính là image được phát hành. Pipeline cần build từ source revision có kiểm soát, push vào registry, lấy digest, xác minh chữ ký/provenance/SBOM và gắn mọi test evidence với digest đó. Khi promote, giữ nguyên digest và chỉ thay đổi cấu hình, secret reference, endpoint, tài nguyên cùng policy theo môi trường.

Để quy trình có thể lặp lại, hãy version hóa deployment configuration, tách quyền build và deploy, kiểm tra platform, giữ artifact theo retention policy và lưu release record. Trước mỗi lần promotion cần xác minh artifact, test evidence, config, secret, volume và rollback path. Khi có lỗi, khôi phục digest cùng cấu hình tương thích đã lưu, đồng thời đánh giá schema và dữ liệu persistent. Cách làm này tạo chuỗi bằng chứng từ source tới runtime và giảm rủi ro môi trường kiểm thử với production chạy hai image khác nhau.
