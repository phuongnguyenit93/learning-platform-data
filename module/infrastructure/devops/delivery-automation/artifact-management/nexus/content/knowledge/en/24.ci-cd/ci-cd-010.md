# Lưu thông tin truy vết giữa commit, pipeline và artifact

> **Chương:** CI/CD. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành, bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, backup và xử lý sự cố.

## 1. Bài toán: một artifact phải truy ngược được về lần build đã tạo nó

Một service được deploy lên production và phát sinh lỗi. Đội vận hành biết image đang chạy có tag 3.8.2, nhưng không trả lời được:

- Image được tạo từ commit nào?
- Commit thuộc branch, pull request hay release tag nào?
- Pipeline run nào đã build và ai đã kích hoạt?
- Build dùng workflow/configuration và builder image phiên bản nào?
- Dependency/SBOM nào được dùng?
- Image digest nào đã được scan, approve và publish?
- Artifact trong Nexus có đúng byte đã deploy hay đã bị thay thế sau đó?

Tên file hoặc version tag đơn lẻ không đủ để chứng minh các mối quan hệ này. Tag có thể di chuyển; một commit có thể được build nhiều lần; một pipeline run có thể tạo nhiều artifact; một release có thể chứa binary cho nhiều nền tảng. Muốn điều tra sự cố hoặc tái lập release, tổ chức cần hồ sơ truy vết nối các định danh bằng digest và bằng chứng có nguồn gốc rõ ràng.

Nexus Repository là nơi lưu trữ, quản lý và phân phối component/asset. Pipeline chịu trách nhiệm thu thập thông tin Git và build, tính digest, tạo manifest/provenance/SBOM, rồi publish chúng cùng artifact. Consumer dùng hồ sơ đó để xác minh artifact trước khi triển khai.

Sau bài này, người học có thể:

1. Thiết kế chuỗi truy vết từ Git commit đến pipeline run và artifact trong Nexus.
2. Phân biệt tên/version/tag với định danh nội dung bằng digest.
3. Tạo build manifest có source revision, pipeline identity, builder, dependencies và artifact inventory.
4. Đưa provenance/SBOM vào quy trình phát hành và lưu chúng cạnh release.
5. Tổ chức path/coordinates để truy vấn artifact theo sản phẩm, version, platform và build.
6. Kiểm tra artifact tải từ Nexus có đúng digest đã được build, scan và approve.
7. Xây dựng dashboard/runbook để điều tra từ commit hoặc digest theo hai chiều.

Tên host, repository và dữ liệu trong bài là ví dụ. Thay bằng định danh và chính sách của tổ chức.

## 2. Mô hình truy vết end-to-end

Một release có thể được biểu diễn thành chuỗi các thực thể liên kết:

```mermaid
flowchart LR
    G["Git repository + commit SHA"] --> P["Pipeline run ID / attempt"]
    P --> B["Builder + workflow/config + inputs"]
    B --> A["Artifact bytes"]
    A --> D["SHA-256 / OCI digest"]
    B --> V["Provenance + SBOM"]
    D --> V
    D --> N["Nexus component / asset URL"]
    V --> N
    N --> S["Scan + approval record"]
    S --> R["Release / deployment"]
```

Mỗi liên kết phải có bằng chứng. Pipeline ID trong manifest chỉ là dữ liệu do pipeline ghi; nếu cần mức tin cậy cao hơn, provenance phải được tạo và ký bởi build platform/identity đáng tin, sau đó consumer xác minh chữ ký và digest.

### 2.1. Các định danh không thay thế cho nhau

| Định danh | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Git commit SHA | Source tree nào đã được checkout? | Không cho biết pipeline đã build thành công hay artifact nào được tạo |
| Branch/tag | Luồng phát triển hoặc nhãn release là gì? | Có thể di chuyển; không bất biến như commit SHA |
| Pipeline run ID | Lần thực thi CI nào? | Phụ thuộc hệ thống CI; cần kèm instance/project |
| Job ID / attempt | Job/attempt cụ thể trong run nào? | Một run có thể có nhiều job/attempt |
| Build ID | Định danh build theo quy ước tổ chức | Phải có uniqueness và mapping rõ |
| Package coordinates | Package name/group/version/architecture | Không chứng minh byte hoặc source revision |
| SHA-256 digest | Nội dung byte cụ thể nào? | Không tự chứng minh ai tạo hoặc tạo bằng cách nào |
| OCI manifest digest | Image manifest/index cụ thể nào? | Tag có thể trỏ sang digest khác |
| Provenance attestation | Artifact được tạo ở đâu, khi nào, từ inputs nào? | Cần xác minh signer/identity và predicate |
| SBOM | Những component nào có trong artifact? | Không tự chứng minh nguồn gốc build hoặc độ an toàn |

Một build có thể tái sử dụng cùng commit nhưng tạo byte khác vì dependency, timestamp, build environment hoặc nondeterministic behavior. Commit SHA không thay cho artifact digest.

### 2.2. Quan hệ một-nhiều

Không thiết kế dữ liệu theo giả định một commit luôn tạo một artifact:

- Một commit có thể tạo binary Linux, Windows, macOS, container image và SBOM.
- Một pipeline run có thể build nhiều service.
- Một artifact có thể được promote qua dev, staging và production mà không rebuild.
- Một version có thể có nhiều build attempt; chỉ một attempt được chọn làm release.
- Một digest có thể được publish ở nhiều repository/mirror nhưng nội dung phải giống nhau.

Manifest phải có danh sách artifacts thay vì chỉ một filename. Tách release version khỏi pipeline run ID và build attempt để không làm mất lịch sử.

## 3. Chuẩn hóa thông tin source và pipeline

### 3.1. Source identity

Mỗi build cần ghi ít nhất:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| Repository URL | https://git.example.internal/platform/payments-api.git | Xác định project nguồn |
| Commit SHA | 4d3c2b1... | Source revision bất biến |
| Ref | refs/tags/v3.8.2 | Context release/branch |
| Branch | release/3.8 | Nhánh tại thời điểm build |
| Pull request/change ID | PR-1842 | Truy vết review/change |
| Dirty state | false | Xác nhận workspace không có thay đổi ngoài commit |
| Submodule revisions | Mapping path → commit | Tránh bỏ sót source phụ |

Không chỉ ghi branch hoặc tag. Branch/tag có thể được di chuyển sau build. Commit SHA là giá trị cần dùng để chỉ source tree cụ thể; nếu có submodule hoặc Git LFS, ghi thêm revision/object identity theo policy.

CI nên kiểm tra workspace sạch trước khi build. Nếu pipeline inject file hoặc patch ngoài Git, ghi rõ những input đó trong provenance/build manifest.

### 3.2. Pipeline identity

Ghi thông tin xác định lần chạy:

- CI provider và base URL của instance.
- Organization/group/project/repository identity.
- Pipeline/workflow run ID.
- Run attempt hoặc retry number.
- Job/stage ID và tên job build.
- Trigger source: push, tag, pull request, schedule hoặc manual.
- Actor/invoker identity nếu policy cho phép lưu.
- Started/finished timestamp theo UTC.
- Run URL để mở log và execution detail.

Một con số run ID đơn lẻ có thể trùng giữa hai project hoặc Git server. Luôn kết hợp CI instance + project identity + run ID + attempt.

### 3.3. Builder và build configuration

Ghi rõ môi trường thực thi có ảnh hưởng đến kết quả:

- Builder identity, runner image hoặc container image digest.
- OS, architecture và toolchain/compiler versions.
- Workflow file path và workflow/config commit.
- Build command/target/profile.
- Relevant build parameters.
- Dependency lockfile revision và dependency resolution result.
- Trusted signing identity nếu có bước ký.

Tránh lưu secret, token, private key hoặc giá trị credential trong manifest. Nếu build parameter chứa thông tin nhạy cảm, chỉ ghi tên parameter hoặc reference an toàn thay vì giá trị bí mật.

## 4. Artifact identity: coordinates kết hợp digest

### 4.1. Package coordinates mô tả vị trí logic

Nexus lưu artifact theo format-specific identity:

| Format | Identity thường dùng | Ví dụ |
| --- | --- | --- |
| Maven | groupId, artifactId, version, classifier, extension | com.acme:payments-api:3.8.2:jar |
| npm | package name và version | @acme/payments-api@3.8.2 |
| NuGet | package ID và version | Acme.Payments.Api 3.8.2 |
| PyPI | normalized project name và version | acme-payments-api 3.8.2 |
| Raw | repository path và filename theo quy ước | acme/payments-api/3.8.2/linux-x64/app.tar.gz |
| Docker/OCI | registry/repository và tag | nexus.example.internal/docker-release/acme/payments-api:3.8.2 |

Coordinates hữu ích để tìm package nhưng một version có thể bị publish lại hoặc repository có thể được cấu hình cho overwrite. Không dùng coordinates làm bằng chứng byte không thay đổi.

### 4.2. Digest xác định nội dung

Tính SHA-256 của từng file đã build:

```bash
sha256sum dist/payments-api-linux-amd64.tar.gz
sha256sum dist/payments-api-windows-amd64.zip
```

Ví dụ lưu:

```text
sha256:9d6f...64-hex-characters...a102
```

Digest phải được tính trên đúng file sẽ publish. Nếu pipeline nén, ký, thêm metadata hoặc repack sau khi tính hash, cần tính lại digest của output cuối cùng. Không dùng digest của thư mục staging thay cho digest từng artifact.

Với Docker/OCI, image tag chỉ là reference mutable. Lấy digest của manifest hoặc image index sau push và dùng digest đó để triển khai/đối chiếu:

```bash
docker build -t nexus.example.internal/docker-release/acme/payments-api:3.8.2 .
docker push nexus.example.internal/docker-release/acme/payments-api:3.8.2
docker buildx imagetools inspect nexus.example.internal/docker-release/acme/payments-api:3.8.2
```

Lệnh inspect cần trả digest manifest/index của image đã push. Lưu digest chính xác trong release manifest; nếu có multi-platform image, phân biệt index digest và platform-specific manifest digest.

## 5. Build manifest liên kết commit, pipeline và artifact

Manifest là file metadata do pipeline tạo. Có thể lưu cạnh artifact trong Raw hosted repository hoặc như một artifact riêng trong cùng release. Không nhầm manifest nội bộ với SLSA provenance đã ký.

### 5.1. Ví dụ manifest

```json
{
  "schemaVersion": 1,
  "release": {
    "product": "payments-api",
    "version": "3.8.2",
    "channel": "stable"
  },
  "source": {
    "repository": "https://git.example.internal/platform/payments-api.git",
    "commit": "4d3c2b1a9f00112233445566778899aabbccddee",
    "ref": "refs/tags/v3.8.2",
    "branch": "release/3.8",
    "dirty": false
  },
  "pipeline": {
    "provider": "github-actions",
    "instance": "https://github.example.internal",
    "project": "platform/payments-api",
    "runId": "842190",
    "runAttempt": 1,
    "job": "build-release",
    "runUrl": "https://github.example.internal/platform/payments-api/actions/runs/842190",
    "startedAt": "2026-11-30T02:10:00Z",
    "finishedAt": "2026-11-30T02:18:41Z"
  },
  "builder": {
    "image": "registry.example.internal/ci/build-tools@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "os": "linux",
    "architecture": "amd64",
    "toolchain": {
      "go": "1.24.2"
    }
  },
  "artifacts": [
    {
      "name": "payments-api-linux-amd64.tar.gz",
      "format": "raw",
      "repository": "raw-releases",
      "path": "acme/payments-api/stable/3.8.2/linux-amd64/payments-api-linux-amd64.tar.gz",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "sizeBytes": 48219304
    },
    {
      "name": "payments-api-sbom.cdx.json",
      "format": "raw",
      "repository": "raw-releases",
      "path": "acme/payments-api/stable/3.8.2/metadata/payments-api-sbom.cdx.json",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "sizeBytes": 18240
    }
  ],
  "dependencies": {
    "lockfiles": [
      {
        "path": "go.sum",
        "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
      }
    ]
  }
}
```

Giá trị digest, commit, run ID và URL là ví dụ. Pipeline phải thay bằng dữ liệu thực tế; digest placeholder không hợp lệ để xác minh artifact.

### 5.2. Quy tắc schema

- Version schema độc lập với product version: tăng schemaVersion khi format manifest thay đổi.
- Dùng timestamp UTC ISO 8601; không ghi giờ local thiếu timezone.
- Dùng string cho ID có thể chứa số 0 đầu hoặc format đặc biệt.
- Dùng relative artifact path cùng repository ID, hoặc URL đầy đủ theo policy; tránh URL phụ thuộc session.
- Ghi digest algorithm rõ ràng; không chỉ lưu chuỗi hex không biết thuật toán.
- Danh sách artifacts có thể có nhiều OS/architecture/classifier.
- Không nhúng credential hoặc secret trong repository URL, run URL hay environment dump.
- Manifest chỉ mô tả quan hệ; nếu cần chứng minh nguồn gốc mật mã, ký nó hoặc dùng attestation chuẩn.

## 6. Provenance và SBOM: bổ sung bằng chứng về cách tạo

### 6.1. Manifest và provenance khác nhau

Manifest là dữ liệu do pipeline hoặc release tooling tạo theo schema tổ chức. Provenance theo chuẩn là attestation có cấu trúc, gắn subject digest với build definition và run details. Một provenance đáng tin cần được tạo bởi build platform/identity có thể xác minh và được ký hoặc bảo vệ theo mô hình trust thích hợp.

SLSA Provenance v1 định nghĩa:

- subject: artifact đầu ra và digest.
- buildDefinition: build type, external parameters và resolved dependencies.
- runDetails: builder, metadata của lần chạy và byproducts hữu ích.

Mục tiêu là để consumer kiểm tra artifact được tạo ở đâu, khi nào, từ source/dependencies nào và theo build process nào. Xem [SLSA Build Provenance v1](https://slsa.dev/spec/v1.2/provenance).

### 6.2. Ví dụ provenance rút gọn

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "payments-api-linux-amd64.tar.gz",
      "digest": {
        "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.internal/buildtypes/release/v1",
      "externalParameters": {
        "repository": "https://git.example.internal/platform/payments-api",
        "ref": "refs/tags/v3.8.2"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.internal/platform/payments-api@refs/tags/v3.8.2",
          "digest": {
            "gitCommit": "4d3c2b1a9f00112233445566778899aabbccddee"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/runners/release-linux-amd64"
      },
      "metadata": {
        "invocationId": "https://ci.example.internal/platform/payments-api/runs/842190/attempts/1",
        "startedOn": "2026-11-30T02:10:00Z",
        "finishedOn": "2026-11-30T02:18:41Z"
      }
    }
  }
}
```

Đây là ví dụ rút gọn để minh họa liên kết. Trong triển khai thật phải tuân thủ đầy đủ schema, predicate, parsing rules và trust model của SLSA/in-toto; không tự nhận đạt SLSA Build Level chỉ vì file JSON có cấu trúc tương tự.

### 6.3. SBOM

SBOM mô tả component/dependency có trong sản phẩm. Có thể tạo SPDX hoặc CycloneDX, sau đó ghi:

- File SBOM và SHA-256.
- Tool/version tạo SBOM.
- Thời điểm tạo và build ID.
- Artifact subject mà SBOM mô tả.
- Relationship giữa SBOM digest và binary/image digest.

SBOM phải được tạo từ build output/dependency resolution phù hợp. SBOM tạo từ manifest source trước build không nhất thiết phản ánh chính xác nội dung cuối cùng.

## 7. Tổ chức artifact và metadata trong Nexus

### 7.1. Versioned path và release bundle

Với Raw hosted repository, có thể tổ chức:

```text
raw-releases/
  acme/
    payments-api/
      stable/
        3.8.2/
          linux-amd64/
            payments-api-linux-amd64.tar.gz
          windows-amd64/
            payments-api-windows-amd64.zip
          metadata/
            build-manifest.json
            provenance.intoto.jsonl
            sbom.cdx.json
            checksums.txt
            release-notes.md
```

Với Maven/npm/NuGet, package được publish qua native client theo coordinates của format. Manifest, SBOM và provenance có thể được lưu như file Raw theo cùng release hoặc dưới dạng asset/classifier nếu ecosystem và quy ước nội bộ hỗ trợ. Không giả định mọi format cho phép upload file metadata tùy ý vào package path.

### 7.2. Đường dẫn không nên chứa toàn bộ metadata

Path nên ổn định và có thể đọc:

```text
<team>/<product>/<channel>/<version>/<platform>/<filename>
```

Không nhồi commit SHA, pipeline URL và hàng chục field vào path. Lưu các trường đó trong manifest/provenance; path giữ vai trò định vị artifact. Versioned path nên bất biến sau khi release được xác nhận.

### 7.3. Nexus API và native client

Với Raw hosted, có thể upload file qua HTTP PUT:

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file ./dist/build-manifest.json \
  "https://nexus.example.internal/repository/raw-releases/acme/payments-api/stable/3.8.2/metadata/build-manifest.json"
```

Với Maven/npm/NuGet/Docker, dùng Maven deploy, npm publish, dotnet nuget push hoặc Docker/OCI push theo format. Tránh upload trực tiếp vào blob store hoặc ghi file ngoài API vì sẽ bỏ qua metadata, checksum, transaction và cơ chế quản lý repository.

Có thể dùng Components API để liệt kê component theo repository và Assets API để xem asset của component. REST API cụ thể khác theo format và phiên bản; lấy OpenAPI/Swagger từ instance trước khi tự động hóa:

```text
GET /service/rest/v1/components?repository=<repository-name>
GET /service/rest/v1/assets?repository=<repository-name>
GET /service/rest/swagger.json
```

Với pagination, tiếp tục theo continuation token do API trả về. Không giả định một response chứa toàn bộ release history.

## 8. Pipeline: build, hash, publish, verify, promote

### 8.1. Các giai đoạn đề xuất

1. Checkout commit cố định; ghi repository/ref/commit và kiểm tra workspace sạch.
2. Resolve dependencies từ Nexus group/proxy được quản lý; giữ lockfile.
3. Build trong runner/toolchain được pin bằng version hoặc image digest.
4. Tạo artifact và SBOM; không sửa artifact sau bước hash nếu chưa tính lại.
5. Tính digest/size cho từng output.
6. Tạo build manifest và provenance; ký attestation nếu pipeline/trust platform hỗ trợ.
7. Publish artifact và metadata vào Nexus hosted/versioned path.
8. Tải lại/đọc metadata từ Nexus; tính digest lần nữa và so với build output.
9. Scan/test/approval và ghi kết quả vào release record.
10. Promote cùng artifact/digest sang release channel hoặc deploy bằng digest đã xác minh.

### 8.2. Ví dụ pipeline bằng shell trung tính

Ví dụ sau giả định CI runner đã inject biến môi trường từ secret manager: NEXUS_URL, NEXUS_USER, NEXUS_PASSWORD, PRODUCT, VERSION, CI_INSTANCE, CI_PROJECT, CI_RUN_ID, CI_RUN_ATTEMPT và CI_RUN_URL. Các lệnh build phụ thuộc dự án. Token chỉ được cấp cho protected release job.

```bash
set -euo pipefail

mkdir -p dist
./scripts/build-release.sh

test -z "$(git status --porcelain)"
SOURCE_COMMIT="$(git rev-parse HEAD)"
SOURCE_REF="$(git describe --tags --exact-match HEAD)"

ARTIFACT="dist/payments-api-linux-amd64.tar.gz"
ARTIFACT_SHA256="$(sha256sum "$ARTIFACT" | cut -d ' ' -f 1)"
ARTIFACT_SIZE="$(wc -c < "$ARTIFACT" | tr -d ' ')"
LOCKFILE_SHA256="$(sha256sum go.sum | cut -d ' ' -f 1)"

jq -n \
  --arg product "$PRODUCT" \
  --arg version "$VERSION" \
  --arg repository "$CI_PROJECT" \
  --arg commit "$SOURCE_COMMIT" \
  --arg ref "$SOURCE_REF" \
  --arg ciInstance "$CI_INSTANCE" \
  --arg runId "$CI_RUN_ID" \
  --arg attempt "$CI_RUN_ATTEMPT" \
  --arg runUrl "$CI_RUN_URL" \
  --arg digest "$ARTIFACT_SHA256" \
  --arg size "$ARTIFACT_SIZE" \
  --arg lockDigest "$LOCKFILE_SHA256" \
  '{
    schemaVersion: 1,
    product: $product,
    version: $version,
    source: {repository: $repository, commit: $commit, ref: $ref, dirty: false},
    pipeline: {instance: $ciInstance, project: $repository, runId: $runId,
      runAttempt: $attempt, runUrl: $runUrl},
    dependencies: {lockfiles: [{path: "go.sum", sha256: $lockDigest}]},
    artifacts: [{name: "payments-api-linux-amd64.tar.gz",
      sha256: $digest, sizeBytes: ($size | tonumber)}]
  }' > dist/build-manifest.json

BASE_URL="$NEXUS_URL/repository/raw-releases/acme/$PRODUCT/stable/$VERSION"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file "$ARTIFACT" \
  "$BASE_URL/linux-amd64/payments-api-linux-amd64.tar.gz"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file dist/build-manifest.json \
  "$BASE_URL/metadata/build-manifest.json"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output dist/downloaded.tar.gz \
  "$BASE_URL/linux-amd64/payments-api-linux-amd64.tar.gz"

DOWNLOADED_SHA256="$(sha256sum dist/downloaded.tar.gz | cut -d ' ' -f 1)"
test "$DOWNLOADED_SHA256" = "$ARTIFACT_SHA256"
```

Đây là ví dụ học tập dùng Raw hosted. Kiểm tra cú pháp JSON/YAML, biến môi trường, path và lệnh build trong CI thực tế. Pipeline cần bổ sung SBOM/provenance/signature, scan/approval và artifact formats tương ứng. Nếu source checkout không có tag exact, xử lý ref theo policy thay vì để command thất bại khó hiểu. Không bật secret cho job chạy từ pull request không tin cậy.

### 8.3. Attestation trong GitHub Actions

Nếu dùng GitHub Actions, có thể bổ sung artifact attestation sau build. Action hiện hành là actions/attest; binary cần permission id-token: write và attestations: write, cùng subject-path trỏ tới output. Khả năng sử dụng với private repository phụ thuộc GitHub plan. Attestation được lưu trên GitHub; nếu consumer ở Nexus cần tìm thấy, publish thêm provenance file hoặc metadata reference cùng release và ghi URL attestation trong manifest. Xem [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

### 8.4. Kiểm soát secret của pipeline

- Chỉ protected release branch/tag mới nhận publisher secret.
- Pull request từ fork/untrusted source chỉ được build/test, không được publish.
- Consumer credential chỉ có read; publisher credential có quyền write đúng hosted repository.
- Không in command line chứa password, header Authorization hoặc secret environment.
- Dùng token có thời hạn/rotation và audit theo service account.
- Tách signing identity khỏi Nexus upload identity; người có quyền upload không tự động có quyền ký provenance.

## 9. Ghi nhận scan, approval và promotion

Artifact chỉ nên được release khi digest đã build, scan và approve là cùng một digest.

### 9.1. Release record

Ngoài build manifest, lưu một release record có:

| Trường | Mục đích |
| --- | --- |
| Release ID/version | Nhận diện release nghiệp vụ |
| Source commit | Truy về Git |
| Pipeline run/attempt | Mở đúng CI execution |
| Artifact digest | Chốt đúng bytes được phê duyệt |
| Nexus repository/path/component URL | Tải và kiểm tra artifact |
| Provenance reference/digest | Xác minh nguồn gốc |
| SBOM reference/digest | Phân tích dependency |
| Scan engine/policy/result | Biết kết quả bảo mật áp dụng |
| Approval identity/time | Audit quyết định phát hành |
| Deployment environment/time | Truy về nơi đã triển khai |

Nếu artifact được promote giữa repository hoặc môi trường, copy/promote cùng bytes và so digest sau khi promote. Không rebuild chỉ để đưa cùng version sang production nếu không có lý do; rebuild có thể tạo digest khác.

### 9.2. Deployment theo digest

Với OCI image, dùng digest đã approve:

```text
nexus.example.internal/docker-release/acme/payments-api@sha256:<manifest-digest>
```

Tag hữu ích cho con người, nhưng deployment spec nên pin digest khi cần bảo đảm đúng image đã scan. Với file installer/binary, release record ghi SHA-256 và consumer kiểm tra trước khi chạy.

## 10. Truy vấn và điều tra theo hai chiều

### 10.1. Từ commit đến artifact

1. Tìm pipeline run theo repository + commit SHA.
2. Mở run/attempt và xác định job build đã thành công.
3. Đọc build manifest/provenance để lấy artifact name, digest và repository/path.
4. Truy vấn Nexus theo coordinates/component/path.
5. Tải artifact và tính digest.
6. So với digest trong manifest/provenance.
7. Kiểm tra scan/approval/deployment record theo cùng digest.

### 10.2. Từ artifact/digest về commit

1. Lấy SHA-256/OCI digest của file/image.
2. Tìm manifest/provenance có subject digest trùng.
3. Xác minh chữ ký/attestation và issuer/builder identity.
4. Đọc source repository + commit SHA và CI run ID.
5. Mở pipeline run để xem log, workflow revision và dependency inputs.
6. Xác định release/deployment khác đã dùng cùng digest.

### 10.3. Không truy vết chỉ bằng filename hoặc tag

Hai artifact khác nhau có thể cùng filename ở hai release; image tag có thể đổi digest; nhiều pipeline run có thể tạo cùng version string. Query nên dựa trên digest hoặc kết hợp đầy đủ package coordinates + repository + version + build ID.

Nexus Components/Assets API có thể giúp tìm component/asset trong repository; pipeline manifest là nơi liên kết component với commit/pipeline nếu tổ chức không có provenance catalog riêng. Đừng giả định Nexus tự biết Git commit của mọi file được upload.

## 11. Kiểm soát thay đổi và tính bất biến

- Không overwrite artifact stable ở cùng version/path.
- Dùng build attempt/build ID khác khi cần lưu nhiều lần build.
- Không tái sử dụng version sau khi release đã promote.
- Dùng checksum để phát hiện file bị thay đổi.
- Giới hạn quyền edit/delete; giữ audit log.
- Tách pointer mutable như latest/current khỏi release path immutable.

Nếu phải hỗ trợ mutable tag, ghi rõ nó là pointer. Release record phải trỏ tới digest bất biến, không dựa vào tag mutable.

### 11.1. Rebuild và reproducibility

Cùng source commit không bảo đảm cùng output bytes. Để tăng khả năng tái lập:

- Pin toolchain và builder image bằng digest.
- Pin dependency versions và giữ lockfile.
- Giữ build scripts/workflow trong version control.
- Ghi input artifacts và digest của chúng.
- Chuẩn hóa timestamp/locale/path nếu build tool hỗ trợ reproducible output.
- Lưu build log/config digest phục vụ điều tra.

Nếu rebuild cùng commit tạo digest khác, không tự động kết luận có tấn công. So sánh builder, dependencies, environment, timestamp, generated metadata và input artifacts; ghi nguyên nhân khác biệt.

## 12. Bảo mật và phân quyền metadata

Manifest, provenance và SBOM có thể tiết lộ project name, internal host, dependency versions, source revision và cấu trúc build. Không phải mọi metadata đều public.

Thiết kế:

- Public downloads chỉ chứa metadata đã được duyệt công khai.
- Provenance nội bộ và build logs có thể đặt trong private repository.
- Không nhúng URL chứa username/password/token.
- Dùng HTTPS và xác minh certificate.
- Cấp publisher quyền add/edit trong namespace/repository cần thiết.
- Cấp consumer read cho nhóm cần thiết.
- Signing key được bảo vệ riêng, không lưu trong Nexus repository.
- Kiểm tra SBOM/provenance trước khi publish, tránh đưa secret hoặc internal path nhạy cảm.

Nexus lưu và phân phối metadata theo repository permission. Quyền tải artifact và quyền truy cập Git/CI run logs có thể khác nhau; bảo đảm consumer có đường truy cập phù hợp hoặc cung cấp bản provenance public đã được làm sạch.

## 13. Bài thực hành: truy vết một release từ commit tới Nexus

**Bối cảnh lab:** Service payments-api được build từ tag v3.8.2. Pipeline tạo Raw archive Linux và SBOM; Nexus có Raw hosted repository raw-releases. Mục tiêu là đi từ commit tới file trong Nexus và từ digest của file quay lại đúng pipeline run.

### Thực hiện

1. **Chọn source:** xác định Git repository, tag, commit SHA và kiểm tra workspace sạch.
2. **Xác định pipeline:** ghi CI instance/project, run ID, attempt, job name và URL.
3. **Pin builder:** ghi runner/OS/architecture/toolchain và builder image digest nếu có.
4. **Build:** tạo archive release trong staging directory; ghi build start/finish time UTC.
5. **Tạo SBOM:** xuất SPDX hoặc CycloneDX; lưu tool/version và source input.
6. **Tính digest:** tính SHA-256 cho archive, SBOM và mọi artifact đầu ra.
7. **Tạo manifest:** liên kết product/version, commit/ref, pipeline/run attempt, builder, artifact path, digest, size và lockfile digest.
8. **Tạo provenance:** nếu build platform hỗ trợ, tạo SLSA/in-toto provenance và ký/attest bằng identity được tin cậy.
9. **Publish:** upload archive, manifest, SBOM, provenance và checksum vào cùng versioned path của Raw hosted. Không dùng admin credential.
10. **Verify:** tải lại từng file từ Nexus, tính hash và so với manifest.
11. **Record release:** ghi Nexus URL, digest, scan result, approval identity và release ID.
12. **Reverse lookup:** bắt đầu từ digest archive, tìm manifest/provenance và mở đúng pipeline run.
13. **Tamper test:** trong repository lab, thay file hoặc tạo file khác cùng filename; xác nhận digest mismatch bị phát hiện.
14. **Promotion test:** promote/copy artifact sang release repository và kiểm tra digest vẫn giữ nguyên.
15. **Runbook:** ghi cách tìm theo commit, run ID, package coordinates, filename và digest.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| TRACE-01 | Git source identity có repository + commit SHA | Build manifest |
| TRACE-02 | Pipeline identity có instance/project/run/attempt | Build manifest và run URL |
| TRACE-03 | Builder/toolchain được ghi nhận | Provenance/manifest |
| TRACE-04 | Artifact có SHA-256 hoặc OCI digest | Digest inventory |
| TRACE-05 | Manifest liên kết source, pipeline và artifact | JSON manifest |
| TRACE-06 | SBOM gắn với đúng artifact digest | SBOM + manifest |
| TRACE-07 | Provenance có subject digest và build/run details | Attestation |
| TRACE-08 | Artifact và metadata đã publish vào Nexus | Repository URL/component/asset |
| TRACE-09 | Download từ Nexus có hash trùng build output | Verify log |
| TRACE-10 | Tìm ngược digest ra commit và pipeline run | Reverse lookup evidence |
| TRACE-11 | Promotion không đổi artifact digest | Before/after digest |
| TRACE-12 | Tamper test bị phát hiện | Hash mismatch test |
| TRACE-13 | Publisher/consumer/signing identity tách quyền | Role/secret review |

**Câu hỏi tự kiểm tra:** Vì sao commit SHA không đủ nhận diện artifact? Pipeline run ID cần những thành phần nào để duy nhất? Package coordinates khác digest ở đâu? Manifest khác provenance đã ký thế nào? SBOM trả lời câu hỏi gì và không chứng minh điều gì? Vì sao image nên deploy bằng digest thay vì tag mutable? Làm sao truy ngược từ file trong Nexus về commit? Tại sao phải kiểm tra digest sau promotion? Khi nào metadata truy vết cần đặt trong repository private?

Người học đạt yêu cầu khi có thể bắt đầu từ commit hoặc artifact digest, tìm được pipeline run tương ứng, tải đúng artifact từ Nexus, xác minh digest và cung cấp provenance/SBOM/release record đủ cho audit hoặc incident response.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — REST API](https://help.sonatype.com/en/rest-apis.html): OpenAPI/Swagger và API quản lý component/asset theo phiên bản Nexus.
- [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): truy vấn component và asset trong repository.
- [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): lưu trữ và upload/download file tùy ý qua Raw hosted.
- [SLSA — Build Provenance v1](https://slsa.dev/spec/v1.2/provenance): predicate provenance mô tả build definition, resolved dependencies và run details.
- [SLSA — Terminology](https://slsa.dev/spec/v1.2/terminology): source, build, package, distribution và provenance.
- [GitHub Docs — Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): tạo build provenance attestation trong GitHub Actions.
- [GitHub — actions/attest](https://github.com/actions/attest): action tạo attestation gắn subject digest với predicate theo in-toto.
