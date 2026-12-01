# Ghi nhận nguồn gốc bản dựng từ commit đến artifact hoặc image

Bài học thuộc chương **Kiểm tra chuỗi cung ứng** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một package hoặc container image được phát hành, nhóm vận hành cần trả lời được: bản dựng đến từ repository và commit nào, pipeline/job nào tạo ra, dùng builder và dependency nào, đã qua kiểm tra gì, và artifact/image đang triển khai có đúng là đầu ra của lần build đó không. Tập hợp thông tin này được gọi là **build provenance** (nguồn gốc bản dựng).

Provenance nối các bước trong chuỗi cung ứng:

**Commit → Pipeline → Job/build environment → Dependencies → Artifact hoặc image → Registry → Deployment.**

Nếu chỉ ghi tên branch hoặc tag, nhóm khó xác định chính xác nội dung đã được build vì branch và tag có thể thay đổi. Nếu chỉ ghi checksum, nhóm có thể phát hiện nội dung bị thay đổi nhưng chưa biết ai tạo ra nó. Một hồ sơ provenance tốt kết hợp định danh source bất biến, thông tin lần chạy, digest của đầu ra và bằng chứng xác thực phù hợp.

Sau bài học, bạn có thể:

- Xác định thông tin cần ghi nhận từ source commit đến artifact hoặc container image.
- Dùng predefined variables của GitLab để liên kết repository, commit, pipeline và job.
- Tạo manifest provenance và checksum cho package.
- Gắn OCI labels vào image và lưu image digest sau khi push.
- Phân biệt tag, digest, checksum, metadata và attestation có chữ ký.
- Kết nối provenance với SBOM, build attestation và quy trình xác minh trước khi deploy.
- Truy vết ngược một artifact đang chạy về đúng commit và lần build đã tạo ra nó.

## 1. Build provenance trả lời những câu hỏi nào?

Một file artifact thường chỉ cho biết tên và phiên bản, ví dụ app-2.4.1.tar.gz. Tên này không đủ để xác định source hoặc lần build. Hai pipeline có thể tạo ra file cùng tên nhưng khác nội dung; một tag có thể được di chuyển; một package có thể bị thay thế sau khi upload.

Provenance ghi lại những dữ kiện giúp xác định nguồn gốc và đường đi của đầu ra:

| Nhóm thông tin | Nội dung cần ghi nhận | Mục đích |
|---|---|---|
| Source | Project URL/path, commit SHA đầy đủ, ref, repository | Xác định source đã được build. |
| Invocation | Pipeline ID/URL, job ID/URL, pipeline source, thời điểm | Tìm đúng lần chạy trong GitLab. |
| Builder | Runner/executor, image build, toolchain và phiên bản | Biết môi trường đã tạo đầu ra. |
| Dependencies | Lockfile, package versions, base image, dependency digests | Xác định vật liệu đầu vào của build. |
| Build process | Lệnh hoặc build type, tham số build có ảnh hưởng | Giải thích cách tạo đầu ra. |
| Subject | Tên artifact/image và SHA-256 hoặc OCI digest | Gắn hồ sơ với đúng nội dung được tạo. |
| Verification | Test, scan, SBOM, chữ ký và kết quả policy | Biết những kiểm tra nào đã chạy. |
| Publication | Registry/repository, package version, thời điểm phát hành | Theo dõi đầu ra sau khi rời job build. |

Không phải mọi dự án đều cần lưu mọi trường. Hãy chọn dữ liệu đủ để truy vết, tái dựng hoặc xác minh theo mức rủi ro của sản phẩm. Tránh đưa password, access token, private key hoặc nội dung secret vào provenance.

~~~mermaid
flowchart LR
    A[Repository và commit SHA] --> B[GitLab pipeline]
    B --> C[Build job và builder]
    C --> D[Dependencies và build parameters]
    C --> E[Artifact hoặc container image]
    E --> F[SHA-256 hoặc OCI digest]
    B --> G[Pipeline/job metadata]
    D --> H[Provenance manifest]
    F --> H
    G --> H
    H --> I[Attestation và chữ ký]
    E --> J[Registry]
    I --> J
    J --> K[Verify trước deploy]
    K --> L[Deployment theo digest]
~~~

## 2. Dùng GitLab predefined variables để định danh source và lần build

GitLab cung cấp predefined CI/CD variables cho project, commit, ref, pipeline và job. Có thể dùng chúng để tạo manifest mà không phải suy đoán tên branch hoặc ID từ log.

| Variable | Ý nghĩa |
|---|---|
| CI_PROJECT_ID | ID số của project. |
| CI_PROJECT_PATH | Đường dẫn namespace/project. |
| CI_PROJECT_URL | URL repository/project. |
| CI_COMMIT_SHA | Commit SHA đầy đủ của source được pipeline chạy. |
| CI_COMMIT_REF_NAME | Tên branch hoặc tag. |
| CI_COMMIT_REF_SLUG | Ref đã chuẩn hóa để dùng trong tên tài nguyên hoặc URL. |
| CI_COMMIT_TAG | Tên tag khi pipeline chạy trên tag; rỗng nếu không phải tag pipeline. |
| CI_PIPELINE_ID | ID pipeline. |
| CI_PIPELINE_URL | URL pipeline trong GitLab. |
| CI_PIPELINE_SOURCE | Nguồn tạo pipeline, ví dụ push, merge_request_event, schedule hoặc trigger. |
| CI_JOB_ID | ID job đang thực thi. |
| CI_JOB_URL | URL job trong GitLab. |
| CI_COMMIT_TIMESTAMP | Thời điểm commit được tạo. |

CI_COMMIT_REF_NAME hữu ích để đọc và hiển thị, nhưng không phải định danh source bất biến. Khi truy vết một bản dựng, luôn ghi CI_COMMIT_SHA đầy đủ. Ref có thể bị force-push hoặc tag có thể được di chuyển; SHA cho biết chính xác commit mà pipeline sử dụng.

Ví dụ xem metadata trong job:

~~~sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Commit: %s\n' "$CI_COMMIT_SHA"
printf 'Ref: %s\n' "$CI_COMMIT_REF_NAME"
printf 'Pipeline: %s\n' "$CI_PIPELINE_URL"
printf 'Job: %s\n' "$CI_JOB_URL"
printf 'Source: %s\n' "$CI_PIPELINE_SOURCE"
~~~

Không đưa toàn bộ môi trường (env hoặc printenv) vào manifest hay log. Chỉ chọn các predefined variables cần thiết vì môi trường job có thể chứa credential và dữ liệu nhạy cảm.

## 3. Tạo manifest provenance cho package

Với package dạng file như .tar.gz, .zip, .jar hoặc binary, cách đơn giản là tạo:

- Artifact.
- Checksum SHA-256 của artifact.
- Manifest provenance ghi source, pipeline/job và digest.

Ví dụ sau giả định job build Node.js tạo dist/app.tar.gz và có package-lock.json. Image build cần có jq, sha256sum và công cụ build của dự án.

~~~yaml
stages:
  - build
  - verify
  - release

build_package:
  stage: build
  image: registry.example.com/ci/node-build-tools:4.2.1
  script:
    - npm ci
    - npm test
    - npm run build
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
    - ARTIFACT_SHA256="$(sha256sum dist/app.tar.gz | awk '{print $1}')"
    - LOCKFILE_SHA256="$(sha256sum package-lock.json | awk '{print $1}')"
    - CREATED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - |
      jq -n \
        --arg project_url "$CI_PROJECT_URL" \
        --arg project_path "$CI_PROJECT_PATH" \
        --arg project_id "$CI_PROJECT_ID" \
        --arg commit_sha "$CI_COMMIT_SHA" \
        --arg ref "$CI_COMMIT_REF_NAME" \
        --arg pipeline_id "$CI_PIPELINE_ID" \
        --arg pipeline_url "$CI_PIPELINE_URL" \
        --arg pipeline_source "$CI_PIPELINE_SOURCE" \
        --arg job_id "$CI_JOB_ID" \
        --arg job_url "$CI_JOB_URL" \
        --arg created_at "$CREATED_AT" \
        --arg artifact_sha256 "$ARTIFACT_SHA256" \
        --arg lockfile_sha256 "$LOCKFILE_SHA256" \
        '{
          schema_version: 1,
          source: {
            project_url: $project_url,
            project_path: $project_path,
            project_id: $project_id,
            commit_sha: $commit_sha,
            ref: $ref
          },
          invocation: {
            pipeline_id: $pipeline_id,
            pipeline_url: $pipeline_url,
            pipeline_source: $pipeline_source,
            job_id: $job_id,
            job_url: $job_url
          },
          builder: {
            image: "registry.example.com/ci/node-build-tools:4.2.1",
            created_at: $created_at
          },
          materials: [
            {
              name: "package-lock.json",
              digest: {sha256: $lockfile_sha256}
            }
          ],
          subject: [
            {
              name: "dist/app.tar.gz",
              digest: {sha256: $artifact_sha256}
            }
          ]
        }' > provenance.json
  artifacts:
    name: "package-$CI_COMMIT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - provenance.json
    expire_in: 30 days
~~~

Manifest này là ví dụ có cấu trúc do dự án tự định nghĩa, không phải tự động trở thành SLSA provenance hoặc attestation được GitLab ký. Nó ghi nhận các trường cần thiết để nhóm truy vết và có thể dùng làm đầu vào cho bước tạo attestation chuẩn sau đó.

Trong hệ thống thực tế, nên pin image builder bằng digest thay vì chỉ dùng tag phiên bản. Nếu dùng image tag như ví dụ, cần bảo đảm tag được quản lý bất biến hoặc ghi thêm digest image thực tế đã chạy. Có thể mở rộng builder với phiên bản Node.js, npm, hệ điều hành, Runner version và lệnh build.

### Kiểm tra manifest và checksum

Job verify có thể kiểm tra artifact và manifest:

~~~yaml
verify_package:
  stage: verify
  image: registry.example.com/ci/verification-tools:2.1.0
  needs:
    - job: build_package
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - EXPECTED_SHA="$(jq -r '.subject[0].digest.sha256' provenance.json)"
    - ACTUAL_SHA="$(sha256sum dist/app.tar.gz | awk '{print $1}')"
    - test "$EXPECTED_SHA" = "$ACTUAL_SHA"
    - test "$(jq -r '.source.commit_sha' provenance.json)" = "$CI_COMMIT_SHA"
    - test "$(jq -r '.source.project_path' provenance.json)" = "$CI_PROJECT_PATH"
~~~

Checksum xác nhận file đang kiểm tra có cùng nội dung với giá trị đã ghi. So sánh commit/project xác nhận manifest ghi đúng source của pipeline hiện tại. Nếu attacker có thể thay cả artifact lẫn manifest trong cùng luồng không tin cậy, các phép so sánh này không chứng minh provenance đáng tin cậy; cần chữ ký hoặc attestation được xác minh bằng trust policy độc lập.

## 4. Phân biệt tên file, version, tag và digest

Các giá trị này thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

| Định danh | Ví dụ | Có xác định nội dung bất biến không? |
|---|---|---|
| Tên file | app.tar.gz | Không. Nhiều nội dung có thể dùng cùng tên. |
| Version | 2.4.1 | Không nhất thiết. Quy ước version không ngăn package bị thay thế. |
| Branch | main | Không. Branch có thể tiến tới commit mới. |
| Git tag | v2.4.1 | Có thể di chuyển nếu repository cho phép thay tag. |
| Commit SHA | a1b2... | Định danh commit cụ thể trong Git object database. |
| SHA-256 của file | sha256:... | Định danh nội dung file theo digest. |
| OCI image digest | registry.example.com/app@sha256:... | Định danh manifest/image content trong registry. |

Với package, lưu checksum SHA-256 bên cạnh artifact. Với container image, lưu image reference dạng repository@sha256:digest. Có thể giữ tag theo commit SHA để con người tìm kiếm dễ hơn, nhưng deployment nên dùng digest đã xác minh.

Checksum không xác thực ai tạo ra file. Nếu người tấn công có thể thay cả package và file checksum, checksum mới vẫn hợp lệ. Chữ ký số hoặc attestation được xác minh bằng public key/identity đáng tin cậy giúp ràng buộc digest với nguồn phát hành.

## 5. Ghi source metadata vào container image bằng OCI labels

OCI image labels lưu metadata ngay trong image config. Các label chuẩn từ Open Containers Initiative thường dùng:

- org.opencontainers.image.source: URL repository source.
- org.opencontainers.image.revision: commit revision đã tạo image.
- org.opencontainers.image.version: version hoặc release.
- org.opencontainers.image.created: thời điểm tạo.
- org.opencontainers.image.title: tên image hoặc ứng dụng.
- org.opencontainers.image.description: mô tả.
- org.opencontainers.image.licenses: license áp dụng.

Ví dụ Dockerfile:

~~~dockerfile
FROM nginx:1.27-alpine

ARG VCS_URL
ARG VCS_REF
ARG BUILD_VERSION
ARG BUILD_DATE

LABEL org.opencontainers.image.source="$VCS_URL" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.version="$BUILD_VERSION" \
      org.opencontainers.image.created="$BUILD_DATE"

COPY dist/ /usr/share/nginx/html/
~~~

Ví dụ dùng tag để cấu hình dễ đọc. Với build cần tái lập, hãy pin base image bằng digest, ví dụ tham chiếu dạng nginx@sha256:<digest-đã-xác-minh>, rồi ghi digest đó vào materials của provenance.

Build job truyền giá trị từ GitLab:

~~~sh
docker build \
  --build-arg VCS_URL="$CI_PROJECT_URL" \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --build-arg BUILD_VERSION="$CI_COMMIT_SHA" \
  --build-arg BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  .
~~~

Labels giúp người vận hành tra cứu source từ image bằng công cụ container. Chúng là metadata do người build khai báo, không phải bằng chứng độc lập: một người có quyền build có thể gắn commit SHA sai. Hãy xác minh image digest và attestation nếu cần tin cậy nguồn gốc.

## 6. Push image và ghi nhận digest

Sau khi push, registry trả về digest của image manifest. Dùng digest này làm định danh cho đầu ra được phát hành.

Ví dụ với Docker Buildx:

~~~sh
echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" \
  --username "$CI_REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
  --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest"' image-metadata.json)"
test -n "$IMAGE_DIGEST"
test "$IMAGE_DIGEST" != "null"
printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
~~~

Lệnh trên giả định job có Docker Buildx, quyền truy cập daemon/builder phù hợp và biến registry của GitLab đã được cấp. Với job không tin cậy, không dùng Runner privileged hoặc Docker socket chỉ để chạy ví dụ này; hãy chọn builder ít quyền hơn và Runner cô lập.

Lưu image-reference.txt, image-metadata.json và provenance.json thành artifact. Bước deploy đọc image reference có digest:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
./ci/deploy-image.sh "$IMAGE_REF"
~~~

Không triển khai bằng tag latest hoặc tag branch khi cần bảo đảm đúng nội dung đã kiểm tra. Tag có thể trỏ tới digest khác sau lần push tiếp theo; digest giữ nguyên định danh nội dung image.

## 7. Tạo provenance cho container image

Manifest cho image cần ghi ít nhất:

- Repository và commit SHA đầy đủ.
- Pipeline/job đã tạo image.
- Builder image hoặc builder identity.
- Dependencies và base image digest.
- Image repository và digest trả về sau push.
- Các bước kiểm thử, scan và SBOM đã hoàn thành.
- Thời điểm tạo và thông tin phát hành.

Ví dụ phần subject trong manifest:

~~~json
{
  "source": {
    "project_url": "https://gitlab.example.com/team/web",
    "commit_sha": "a1b2c3d4e5f6..."
  },
  "invocation": {
    "pipeline_url": "https://gitlab.example.com/team/web/-/pipelines/1234",
    "job_url": "https://gitlab.example.com/team/web/-/jobs/5678"
  },
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ]
}
~~~

Đây là ví dụ rút gọn để minh họa quan hệ source/invocation/subject. Hệ thống cần tuân theo schema provenance đã chọn nếu muốn công cụ khác đọc và xác minh tự động. Đối với OCI image, subject digest phải là digest thực tế của image đã push, không phải tag hoặc digest của file metadata.

## 8. Phân biệt manifest, checksum, SBOM và attestation

Các loại bằng chứng này bổ sung cho nhau:

| Thành phần | Ghi nhận điều gì? | Trả lời câu hỏi |
|---|---|---|
| Build manifest | Source, pipeline/job, builder, tham số và đầu ra | Bản dựng được tạo trong bối cảnh nào? |
| Checksum | Digest của file hoặc image | Nội dung hiện tại có khớp giá trị đã ghi không? |
| SBOM | Thành phần, thư viện và dependency có trong sản phẩm | Sản phẩm chứa những gì? |
| Provenance attestation | Quan hệ có cấu trúc giữa subject, build process và materials | Đầu ra này được tạo từ source và builder nào? |
| Digital signature | Chữ ký gắn với digest hoặc attestation | Bằng chứng có được ký bởi identity/key được tin cậy không? |

Một SBOM không thay thế provenance: nó mô tả thành phần, nhưng không nhất thiết chứng minh commit và quy trình đã tạo artifact. Một checksum không thay thế chữ ký: nó phát hiện thay đổi nội dung khi giá trị tham chiếu được bảo vệ, nhưng không xác thực người tạo. Một chữ ký không tự chứng minh build an toàn: cần xác minh identity, nguồn, builder và policy.

## 9. Dùng in-toto/SLSA provenance attestation

Khi cần định dạng chuẩn có thể được hệ thống khác xác minh, có thể biểu diễn provenance bằng in-toto Statement và SLSA provenance predicate. Attestation gắn với subject digest, chứa build definition, resolved dependencies và thông tin builder/invocation.

Ví dụ cấu trúc rút gọn:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/buildtypes/gitlab-ci/v1",
      "externalParameters": {
        "repository": "https://gitlab.example.com/team/web",
        "ref": "refs/tags/v2.4.1"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://gitlab.example.com/team/web",
          "digest": {
            "gitCommit": "a1b2c3d4e5f6..."
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://gitlab.example.com/team/web/-/pipelines/1234"
      },
      "metadata": {
        "invocationId": "https://gitlab.example.com/team/web/-/jobs/5678"
      }
    }
  }
}
~~~

Đây là cấu trúc minh họa, chưa phải attestation hoàn chỉnh cho mọi mức SLSA. Khi triển khai, cần điền đầy đủ trường bắt buộc theo phiên bản schema và build type đã chọn, ghi đúng digest của subject, dependencies đã resolve và identity của builder.

### Ký attestation

Có thể dùng Sigstore Cosign để tạo chữ ký/attestation cho image. Ví dụ khái quát:

~~~yaml
attest_image:
  stage: release
  needs:
    - job: build_container_image
      artifacts: true
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - cosign attest --yes
        --identity-token "$SIGSTORE_ID_TOKEN"
        --type slsaprovenance
        --predicate provenance.json
        "$IMAGE_REF"
~~~

Job này cần nhận IMAGE_REF và provenance.json từ job đã tạo image. Cần cấu hình Sigstore/Fulcio/Rekor hoặc hạ tầng ký tương ứng, issuer/audience phù hợp và identity policy rõ ràng. Cú pháp và khả năng keyless signing phụ thuộc phiên bản Cosign và hệ thống Sigstore đang dùng; hãy kiểm tra tài liệu công cụ trước khi áp dụng.

Không đặt signing key dài hạn trong repository hoặc image. Nếu dùng khóa quản lý riêng, lưu trong secret manager hoặc KMS/HSM và giới hạn quyền ký cho job tin cậy. Nếu dùng OIDC keyless, xác minh issuer, subject/identity và audience thay vì chỉ tin rằng token được GitLab cấp.

## 10. Xác minh provenance trước khi phát hành hoặc triển khai

Provenance chỉ hữu ích khi bên nhận kiểm tra nó. Trước khi deploy package hoặc image, xác minh:

1. Subject digest trong manifest/attestation trùng digest của artifact/image đang nhận.
2. Source repository đúng project được phép phát hành.
3. Commit SHA thuộc ref/tag được phê duyệt.
4. Pipeline/job được tạo trong project và workflow tin cậy.
5. Builder identity, image và toolchain nằm trong danh sách được phép.
6. Dependencies/base image có nguồn và digest đã được kiểm tra.
7. Các test, scan, policy và approval bắt buộc đã thành công.
8. Chữ ký attestation hợp lệ theo issuer, certificate identity hoặc public key được tin cậy.
9. Artifact/image lấy từ registry hoặc storage được phép, không phải nguồn thay thế.

Ví dụ verify attestation image bằng Cosign:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_CERTIFICATE_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

Sau khi chữ ký hợp lệ, hệ thống vẫn phải đọc predicate và áp dụng policy: project path, commit, ref, builder và subject digest có đúng kỳ vọng không. Chỉ xác minh rằng có chữ ký là chưa đủ nếu bất kỳ identity nào cũng được phép ký.

Với package dạng file, có thể xác minh checksum và chữ ký detached:

~~~sh
sha256sum -c app.tar.gz.sha256
gpg --verify app.tar.gz.sig app.tar.gz
~~~

Lệnh xác minh chữ ký cần public key hoặc trust store đã được phân phối qua kênh đáng tin cậy. Không tải public key từ cùng vị trí không tin cậy với package rồi tự động tin nó.

## 11. Build once, promote the same artifact

Một nguyên tắc quan trọng của chuỗi cung ứng là **build một lần, phát hành cùng một đầu ra**. Không nên build lại source ở mỗi môi trường dev, staging và production nếu mục tiêu là chứng minh artifact production chính là artifact đã được kiểm thử.

Luồng khuyến nghị:

1. Build từ commit SHA xác định.
2. Tạo artifact/image và digest.
3. Tạo provenance, SBOM và attestation.
4. Kiểm tra artifact, scan và xác minh provenance.
5. Đưa cùng artifact/image qua staging và production.
6. Ghi nhận deployment environment, pipeline và digest đã triển khai.

Ví dụ release job dùng lại artifact từ job build:

~~~yaml
release_package:
  stage: release
  needs:
    - job: build_package
      artifacts: true
    - job: verify_package
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./ci/publish-package.sh dist/app.tar.gz "$CI_COMMIT_TAG"
~~~

Job release lấy package từ job build trong cùng pipeline và chỉ chạy trên protected tag. Trong hệ thống thực tế, script publish cần kiểm tra provenance và quyền registry trước khi upload. Nếu staging và production dùng image, deploy theo repository@sha256:digest đã được verify thay vì build lại hoặc dùng tag di động.

## 12. Liên kết provenance với SBOM và kết quả kiểm tra

Provenance cho biết artifact được tạo ra như thế nào; SBOM mô tả những dependency có trong artifact. Hai loại bằng chứng này nên cùng tham chiếu đến một subject digest.

Ví dụ job tạo SBOM CycloneDX:

~~~yaml
generate_sbom:
  stage: verify
  script:
    - ./ci/generate-sbom.sh --format cyclonedx --output gl-sbom.cdx.json
  artifacts:
    reports:
      cyclonedx: gl-sbom.cdx.json
    paths:
      - gl-sbom.cdx.json
~~~

Đảm bảo SBOM được tạo từ đúng artifact/image đã phát hành, không chỉ từ source tree nếu build có tải dependency hoặc tạo nội dung bổ sung trong runtime. Ghi digest của subject vào provenance và lưu liên kết tới SBOM, scan report và test result tương ứng.

Nếu artifact thay đổi sau khi SBOM được tạo, SBOM cũ không còn mô tả chính xác đầu ra mới. Khi rebuild hoặc thay dependency, tạo lại SBOM và provenance cho digest mới.

## 13. Rủi ro và giới hạn của provenance

Provenance tăng khả năng truy vết, nhưng không tự làm cho build an toàn.

| Rủi ro | Vì sao đáng chú ý | Biện pháp |
|---|---|---|
| Manifest tự khai báo sai | Job có thể ghi commit hoặc builder không đúng thực tế. | Tạo từ predefined variables, xác minh source và ký bằng identity tin cậy. |
| Build job bị chiếm quyền | Attacker có thể tạo artifact độc hại và provenance hợp lệ về mặt cú pháp. | Cô lập Runner, bảo vệ source và hạn chế quyền job. |
| Tag bị di chuyển | Cùng tag có thể trỏ tới nội dung khác sau đó. | Ghi commit SHA và digest; triển khai theo digest. |
| Artifact bị thay thế | File trong storage/registry có thể khác file đã kiểm tra. | Kiểm tra digest tại mỗi điểm nhận và dùng storage/registry có kiểm soát. |
| Signing key bị lộ | Attacker có thể ký provenance giả. | Dùng KMS/HSM hoặc keyless OIDC, hạn chế quyền ký và rotate/revoke khi sự cố. |
| Builder không đáng tin | Một builder bị sửa đổi có thể tạo đầu ra độc hại nhưng ghi metadata đúng. | Dùng builder được quản lý, pin image, ghi identity và kiểm tra policy. |
| Dependency bị thay đổi | Build phụ thuộc package hoặc base image không cố định. | Lock dependency, ghi digest/version và ưu tiên nguồn đã xác minh. |
| Provenance bị tách khỏi subject | Attestation hợp lệ nhưng gắn với image/package khác. | Bắt buộc subject digest khớp chính xác đầu ra đang deploy. |

Một manifest tự tạo trong cùng job là bước đầu cho traceability. Để đạt mức bảo đảm cao hơn, cần attestation chuẩn, chữ ký có thể xác minh, builder tin cậy và policy độc lập ở bước phát hành/triển khai.

## 14. Quy trình thiết kế provenance cho GitLab CI/CD

Khi đưa provenance vào module hoặc dự án:

1. **Chọn subject:** xác định artifact hoặc image nào cần truy vết.
2. **Ghi source:** lưu project URL/path, commit SHA đầy đủ và ref.
3. **Ghi invocation:** pipeline ID/URL, job ID/URL, pipeline source và timestamp.
4. **Ghi builder:** image builder, Runner/executor, toolchain và build type.
5. **Ghi materials:** lockfiles, dependency versions, base image và digest.
6. **Tạo output:** build artifact/image một lần và tạo checksum hoặc digest.
7. **Tạo manifest:** liên kết source, invocation, builder, materials và subject.
8. **Tạo SBOM/test evidence:** gắn kết quả với đúng subject digest.
9. **Ký attestation:** dùng identity hoặc key được quản lý, không để key trong repository.
10. **Xác minh:** kiểm tra chữ ký, source, builder, digest và policy trước publish/deploy.
11. **Promote:** dùng lại cùng artifact/image digest giữa các môi trường.
12. **Lưu bằng chứng:** giữ provenance, SBOM, signature và metadata theo thời hạn truy vết/audit.

## 15. Tự kiểm tra

**Tình huống 1:** Hai pipeline chạy trên branch main vào hai thời điểm khác nhau. Vì sao ghi CI_COMMIT_REF_NAME=main chưa đủ để truy vết?

Đáp án: branch main có thể trỏ tới commit khác sau mỗi lần push. Cần ghi CI_COMMIT_SHA đầy đủ để xác định chính xác source đã build.

**Tình huống 2:** Một package có file checksum SHA-256 khớp. Có thể kết luận package do pipeline tin cậy tạo ra không?

Đáp án: chưa. Checksum xác nhận nội dung khớp giá trị tham chiếu, nhưng nếu cả package và checksum bị thay thế cùng nhau thì vẫn có thể khớp. Cần chữ ký/attestation từ identity tin cậy và policy xác minh nguồn.

**Tình huống 3:** Image web:v2.4.1 đã được kiểm thử ở staging. Vì sao production nên deploy theo digest?

Đáp án: tag có thể được cập nhật để trỏ tới image khác. Digest định danh nội dung image cụ thể, giúp production dùng đúng đầu ra đã kiểm thử.

**Tình huống 4:** OCI label ghi org.opencontainers.image.revision đúng commit SHA. Điều đó có chứng minh image được build từ commit này không?

Đáp án: không. Label là metadata do builder khai báo và có thể bị giả mạo. Cần liên kết image digest với provenance attestation đã ký và xác minh builder/source identity.

**Tình huống 5:** SBOM được tạo từ source tree nhưng image build còn cài thêm package trong Dockerfile. Có thể coi SBOM đó mô tả đầy đủ image không?

Đáp án: không. Cần tạo hoặc bổ sung SBOM phản ánh các thành phần thực tế trong artifact/image cuối cùng và gắn với digest của subject.

**Tình huống 6:** Staging và production đều build lại từ cùng tag Git. Vì sao điều này yếu hơn build once, promote the same artifact?

Đáp án: dependency, base image, toolchain hoặc tag có thể thay đổi giữa hai lần build, tạo ra hai đầu ra khác nhau. Build một lần, lưu digest và promote cùng artifact giúp chứng minh production dùng đúng nội dung đã kiểm thử.

Ghi nhận provenance biến artifact hoặc image thành một đầu ra có thể truy vết về commit, pipeline, job, builder và dependency. Khi kết hợp digest bất biến, SBOM, attestation có chữ ký và policy xác minh trước triển khai, nhóm có thể chứng minh sản phẩm đang phát hành đến từ đúng lần build được tin cậy.

## Tài liệu tham khảo

- [GitLab: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: Container registry](https://docs.gitlab.com/user/packages/container_registry/)
- [Open Containers Initiative: Image specification](https://github.com/opencontainers/image-spec)
- [SLSA: Provenance](https://slsa.dev/spec/v1.1/provenance)
- [in-toto Attestation Framework](https://github.com/in-toto/attestation)
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/)
- [CycloneDX](https://cyclonedx.org/)
