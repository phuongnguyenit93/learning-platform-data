# Ký sản phẩm và xác minh trước triển khai khi có yêu cầu

Bài học này thuộc chương **Kiểm tra chuỗi cung ứng** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một package hoặc container image được build thành công chưa đủ để chứng minh nó đến từ pipeline đáng tin cậy. Checksum giúp phát hiện dữ liệu bị thay đổi, nhưng người nhận vẫn cần biết ai đã tạo sản phẩm và có được phép phát hành sản phẩm đó hay không. Chữ ký số liên kết sản phẩm với danh tính của signer; attestation bổ sung các tuyên bố có cấu trúc như nguồn mã, builder, quy trình build, dependency và SBOM.

Khi triển khai, pipeline cần xác minh chữ ký và kiểm tra policy trước khi đưa sản phẩm vào môi trường. Bài học này trình bày cách ký binary và container image, dùng GitLab OIDC ID token để ký keyless với Sigstore/Cosign, xác minh signer identity và issuer, kiểm tra provenance/SBOM, và tạo deploy gate chỉ chấp nhận sản phẩm đã được xác minh.

## 1. Vì sao cần ký sản phẩm phát hành?

Trong CI/CD, một sản phẩm có thể đi qua nhiều hệ thống: source repository, runner, artifact storage, package registry, container registry, môi trường staging và production. Ở mỗi bước, nhóm cần trả lời:

- Sản phẩm có đúng là file/image đã được build và kiểm thử không?
- Sản phẩm được tạo bởi project, pipeline và commit nào?
- Ai hoặc hệ thống nào đã ký sản phẩm?
- Chứng thư ký có đến từ issuer được tin cậy không?
- Sản phẩm có đúng phiên bản và digest mà release process phê duyệt không?
- Có provenance/SBOM và các thuộc tính cần thiết để đánh giá rủi ro không?

Chữ ký số giúp người nhận kiểm tra tính toàn vẹn và nguồn gốc theo danh tính signer. Attestation mô tả các thuộc tính của sản phẩm hoặc quy trình tạo ra sản phẩm. Hai cơ chế này bổ sung cho nhau: chữ ký xác nhận ai đã ký dữ liệu; policy xác định nội dung tuyên bố nào được chấp nhận.

```mermaid
flowchart TD
    A[Source commit] --> B[Build trên runner tin cậy]
    B --> C[Artifact hoặc image]
    C --> D[Test và kiểm tra chất lượng]
    D --> E[Generate SBOM và provenance]
    E --> F[Sign sản phẩm và attestation]
    F --> G[Package registry hoặc Container Registry]
    G --> H[Verify chữ ký và signer identity]
    H --> I[Kiểm tra provenance và policy]
    I --> J{Đạt policy?}
    J -- Không --> K[Chặn triển khai]
    J -- Có --> L[Deploy]
```

Quy trình nên ký đúng sản phẩm đã được test. Nếu build lại ở job publish hoặc deploy, binary có thể khác sản phẩm đã kiểm thử dù cùng source commit. Hãy build một lần, chuyển artifact qua các job, ký artifact đó và xác minh lại trước khi triển khai.

## 2. Phân biệt checksum, chữ ký và attestation

| Cơ chế | Nó chứng minh điều gì? | Nó không tự chứng minh điều gì? |
| --- | --- | --- |
| Checksum (SHA-256) | File nhận được có cùng nội dung với file dùng để tạo checksum | Ai tạo file hoặc checksum; kẻ tấn công có thể thay cả hai |
| Chữ ký số | Dữ liệu được ký bởi private key tương ứng; verify có thể kiểm tra chữ ký và chứng thư | Sản phẩm an toàn, không có lỗ hổng hoặc được build đúng quy trình |
| Chứng thư/identity | Liên kết public key với danh tính do issuer xác nhận | Danh tính đó có được policy của tổ chức tin cậy hay không |
| Attestation | Một chủ thể đưa ra tuyên bố có cấu trúc về sản phẩm, build hoặc dependency | Tuyên bố đúng nếu builder không đáng tin hoặc policy không kiểm tra nội dung |
| SBOM | Danh sách thành phần/phụ thuộc được công cụ nhận diện | Không tự chứng minh thành phần không có lỗ hổng hoặc không bị khai báo thiếu |
| Provenance | Thông tin về nguồn, builder, tham số và vật liệu đầu vào của build | Không tự bảo đảm builder hoặc quy trình build an toàn |

### Checksum không thay thế chữ ký

Ví dụ:

```bash
sha256sum app.tar.gz > app.tar.gz.sha256
sha256sum -c app.tar.gz.sha256
```

Lệnh này kiểm tra file có khớp checksum đã lưu. Nếu attacker có thể thay cả `app.tar.gz` và `app.tar.gz.sha256`, phép kiểm tra vẫn có thể pass. Checksum hữu ích để phát hiện lỗi truyền tải hoặc hỏng dữ liệu; để xác minh nguồn gốc, cần một chữ ký được tạo bởi signer tin cậy và được kiểm tra bằng trust policy.

### Chữ ký cũng cần policy

Một chữ ký hợp lệ chỉ cho biết dữ liệu được ký bởi private key tương ứng. Hệ thống triển khai còn phải xác định signer nào được phép ký release, issuer nào được chấp nhận, ref nào được phép phát hành và sản phẩm có đúng commit/version dự kiến hay không. Không chấp nhận mọi chữ ký chỉ vì công cụ verify trả về thành công.

## 3. Chọn mô hình quản lý khóa ký

Có hai cách phổ biến để ký sản phẩm:

| Mô hình | Cách hoạt động | Điểm cần quản lý |
| --- | --- | --- |
| Ký bằng khóa dài hạn | Private key được quản lý trong secret store/HSM hoặc CI secret; signer dùng key đó để ký | Bảo vệ, phân quyền, backup, rotation, thu hồi và audit khóa |
| Keyless signing | Job nhận OIDC ID token; Sigstore Fulcio cấp chứng thư ngắn hạn cho danh tính workload; chữ ký và bằng chứng transparency được lưu cùng sản phẩm | Tin cậy OIDC issuer, claim/identity, audience, policy xác minh và transparency log |

Keyless signing giảm nhu cầu lưu private key dài hạn trong CI. Tuy nhiên, nó không loại bỏ yêu cầu bảo vệ pipeline: nếu một job không tin cậy có thể lấy ID token với identity được phép ký, job đó có thể ký sản phẩm giả mạo dưới danh tính hợp lệ.

Với GitLab CI, có thể cấp OIDC ID token bằng `id_tokens` trong job. Cosign sử dụng token này để yêu cầu chứng thư ngắn hạn từ Sigstore. Cần pin phiên bản Cosign và image công cụ, đồng thời xác định rõ OIDC issuer và identity nào được chấp nhận ở bước verify.

## 4. Ký keyless bằng GitLab OIDC và Cosign

Ví dụ job ký một file binary đã build và test:

```yaml
sign-release-artifact:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  script:
    - test -f dist/app.tar.gz
    - cosign sign-blob --yes --identity-token "$SIGSTORE_ID_TOKEN" --bundle dist/app.tar.gz.sigstore.json dist/app.tar.gz
  artifacts:
    paths:
      - dist/app.tar.gz.sigstore.json
    expire_in: 30 days
```

Các điểm cần hiểu:

- `id_tokens` yêu cầu GitLab cấp OIDC token với audience `sigstore`.
- `SIGSTORE_ID_TOKEN` là token tạm thời dùng để xác thực workload với hệ thống ký keyless.
- `cosign sign-blob` ký nội dung `dist/app.tar.gz`.
- `--bundle` lưu chữ ký và thông tin xác minh liên quan vào file bundle để chuyển cùng artifact.
- Job chỉ chạy trên protected stable tag trong ví dụ; đây là điều kiện giảm khả năng pipeline không tin cậy nhận quyền ký.
- `needs` lấy đúng artifact từ job build và chờ job test hoàn tất thành công.

`registry.example.invalid/ci/cosign:PINNED_VERSION` là image minh họa. Dự án cần thay bằng image có Cosign version đã pin và được quản lý. Không dùng tag `latest` cho công cụ ký trong pipeline phát hành nếu cần tính lặp lại.

### OIDC issuer và audience

`aud: sigstore` yêu cầu token có audience mà Sigstore Fulcio chấp nhận theo cấu hình. OIDC issuer là GitLab.com hoặc issuer của GitLab self-managed. Cấu hình issuer thực tế phụ thuộc instance và trust setup; không tự suy đoán issuer từ tên project.

Không đưa ID token vào artifact, log hoặc cache. Token chỉ cần tồn tại trong job ký, có thời hạn ngắn và chỉ được cấp cho job cần nó. Không cấp token ký cho job lint/test chạy mã từ fork hoặc branch chưa được tin cậy.

### Ký bằng private key khi không dùng keyless

Một số môi trường offline hoặc chính sách tổ chức yêu cầu khóa ký được quản lý riêng. Khi đó, private key cần nằm trong HSM/KMS hoặc secret store; CI chỉ nhận quyền ký theo policy. Nếu phải dùng CI variable, ưu tiên file variable/protected variable, hạn chế người có thể sửa pipeline, không in nội dung key và có quy trình rotation/thu hồi.

Không commit private key vào repository, không đưa key vào Docker image, artifact hay cache. Việc chỉ masked một biến không bảo đảm bí mật nếu script độc hại có thể đọc và gửi giá trị ra ngoài.

## 5. Xác minh chữ ký của binary trước triển khai

Với file được ký bằng `cosign sign-blob`, bước verify cần kiểm tra cả chữ ký lẫn danh tính chứng thư:

```bash
cosign verify-blob \
  --bundle dist/app.tar.gz.sigstore.json \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  dist/app.tar.gz
```

`EXPECTED_SIGNER_IDENTITY` và `EXPECTED_OIDC_ISSUER` phải đến từ policy tin cậy của project/organization, không nhận tùy ý từ pipeline variable do người gửi MR điều khiển. Identity phải xác định đúng project/workload/ref được phép ký release; issuer phải đúng OIDC provider được tổ chức tin cậy.

Không dùng identity regex quá rộng như `.*` hoặc chỉ kiểm tra issuer mà bỏ qua signer identity. Nếu nhiều project có thể lấy token từ cùng issuer, kiểm tra issuer đơn lẻ không phân biệt project nào được phép ký sản phẩm này.

### Identity cần khớp với pipeline phát hành

Danh tính chứng thư phụ thuộc OIDC claims mà GitLab cấp và cách Sigstore biểu diễn identity. Hãy kiểm tra certificate identity của chữ ký phát hành thực tế, rồi đặt policy chính xác cho project, ref/tag và workload mong muốn. Với GitLab self-managed, issuer URL phải khớp issuer được cấu hình và tin cậy trong hệ thống verify.

Nếu dùng `--certificate-identity-regexp`, regex cần được neo đầu/cuối và chỉ cho phép project/ref được phê duyệt. Nếu dùng `--certificate-identity`, so khớp chính xác danh tính đã xác minh. Không copy một identity ví dụ từ project khác rồi coi đó là giá trị đúng.

### Bundle cần được lưu cùng sản phẩm

Bundle `app.tar.gz.sigstore.json` là bằng chứng cần thiết để xác minh chữ ký blob theo luồng keyless. Khi chuyển package sang registry hoặc kho phát hành, lưu bundle cùng binary và bảo đảm chúng cùng version/digest. Không lưu bundle ở nơi có thể bị thay độc lập mà không kiểm tra.

## 6. Ký và xác minh container image

Với container image, Cosign ký theo digest của image. Tag như `v2.4.1` có thể được cập nhật; digest định danh manifest cụ thể nên phù hợp hơn cho xác minh và triển khai bất biến.

Ví dụ sau khi image đã được push:

```yaml
sign-container-image:
  stage: sign
  image: registry.example.invalid/ci/cosign-crane:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - IMAGE_TAG="$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}"
    - IMAGE_DIGEST="$(crane digest "$IMAGE_TAG")"
    - IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - cosign sign --yes --identity-token "$SIGSTORE_ID_TOKEN" "$IMAGE_REF"
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" > image.env
  artifacts:
    reports:
      dotenv: image.env
```

Job dùng `crane digest` để lấy digest của image tag sau khi push, sau đó ký image theo digest. Image `cosign-crane` cần chứa các công cụ đã pin version. Trong pipeline thật, bảo đảm image được build/test trước khi ký và tag không bị ghi đè giữa bước lấy digest và bước ký.

Xác minh image:

```bash
cosign verify \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
```

`IMAGE_REF` nên có dạng `registry.example.com/group/project@sha256:...`. Khi verify thành công, pipeline đã kiểm tra chữ ký của image digest theo identity và issuer được yêu cầu. Sau đó, deploy nên dùng chính digest đó, không resolve lại một tag mutable khác.

## 7. Attestation, provenance và SBOM

Chữ ký sản phẩm xác nhận signer đã ký binary/image. Attestation bổ sung dữ liệu có cấu trúc về sản phẩm, chẳng hạn:

- **Provenance:** source repository, commit, builder identity, build type, tham số và materials/dependencies đầu vào.
- **SBOM:** danh sách thư viện, package, module hoặc thành phần được nhận diện trong sản phẩm.
- **Vulnerability scan result:** kết quả quét tại một thời điểm và theo database/policy cụ thể.
- **Test attestation:** kết quả kiểm thử hoặc quality gate gắn với digest sản phẩm.

Attestation thường được đóng gói theo định dạng in-toto/DSSE và có chữ ký. Consumer cần verify signer trước, sau đó kiểm tra nội dung predicate theo policy. Không nên chấp nhận attestation chỉ vì file JSON tồn tại cạnh package.

### Tạo SBOM

Ví dụ dùng Syft để tạo SBOM định dạng SPDX JSON:

```bash
syft dir:dist -o spdx-json=dist/sbom.spdx.json
```

Trong CI, pin Syft version và ghi nhận nguồn scan. Với container image, có thể tạo SBOM từ image digest đã build. SBOM cần gắn với đúng sản phẩm; không tạo từ source tree khác hoặc từ image tag đã bị thay đổi.

### Ký attestation cho SBOM

Với image đã push, có thể đính kèm SBOM dưới dạng attestation:

```bash
cosign attest \
  --yes \
  --identity-token "$SIGSTORE_ID_TOKEN" \
  --type spdxjson \
  --predicate dist/sbom.spdx.json \
  "$IMAGE_REF"
```

Attestation được gắn với image reference/digest. Hãy xác minh signer của attestation và kiểm tra SBOM có mô tả đúng image được triển khai hay không. Một SBOM thiếu thành phần hoặc được tạo bởi công cụ không đáng tin không trở nên chính xác chỉ vì đã ký.

### Provenance

Provenance nên mô tả ít nhất source commit, repository, builder identity, build type và materials quan trọng. Ví dụ nội dung khái niệm:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "app.tar.gz",
      "digest": {"sha256": "<artifact-sha256>"}
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-types/gitlab-ci/v1",
      "externalParameters": {
        "repository": "group/project",
        "ref": "refs/tags/v2.4.1"
      },
      "resolvedDependencies": [
        {"uri": "git+https://example.invalid/group/project", "digest": {"gitCommit": "<commit-sha>"}}
      ]
    },
    "runDetails": {
      "builder": {"id": "https://gitlab.example.invalid/group/project"}
    }
  }
}
```

Đây là cấu trúc minh họa để giải thích các trường provenance; không phải một chứng thư provenance hoàn chỉnh được bảo đảm hợp chuẩn cho mọi builder. Trong triển khai thực tế, dùng generator tương thích SLSA/in-toto và giữ đúng schema/version mà policy yêu cầu. Không tự điền provenance thủ công rồi coi đó là bằng chứng độc lập nếu các giá trị không được lấy từ build system đáng tin cậy.

### Ký provenance và xác minh attestation

Có thể dùng Cosign để ký predicate:

```bash
cosign attest \
  --yes \
  --identity-token "$SIGSTORE_ID_TOKEN" \
  --type slsaprovenance \
  --predicate dist/provenance.json \
  "$IMAGE_REF"
```

Và xác minh attestation:

```bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
```

Lệnh verify kiểm tra chữ ký attestation theo signer/issuer. Sau đó cần policy check predicate: subject digest phải bằng image đang triển khai; repository và commit phải đúng release; builder phải được cho phép; materials/build parameters phải đáp ứng yêu cầu. Verify chữ ký mà không đọc predicate chưa đủ để xác nhận nguồn gốc theo policy.

## 8. Xây dựng policy xác minh trước deploy

Một deploy gate nên kiểm tra ít nhất bốn lớp:

1. **Đúng sản phẩm:** digest/checksum của file hoặc image khớp với sản phẩm định triển khai.
2. **Chữ ký hợp lệ:** cryptographic verification thành công.
3. **Đúng signer:** certificate identity và OIDC issuer nằm trong allowlist.
4. **Đúng nguồn gốc:** provenance/attestation khớp repository, commit, builder, version và policy của môi trường.

Tùy yêu cầu, policy có thể bổ sung:

- SBOM tồn tại và ở định dạng được chấp nhận.
- Không có vulnerability vượt ngưỡng severity hoặc exploitability.
- License dependency tuân thủ chính sách.
- Build được tạo từ protected tag/branch.
- Pipeline đã chạy test/scan bắt buộc.
- Image được triển khai theo digest và không resolve lại tag mutable.
- Attestation không quá cũ và được ký bởi identity còn được tin cậy.

### Trust policy phải đến từ nguồn đáng tin

Các giá trị `EXPECTED_SIGNER_IDENTITY`, `EXPECTED_OIDC_ISSUER`, danh sách repository được phép và ngưỡng vulnerability là policy của tổ chức. Không nhận chúng từ biến do merge request hoặc trigger không tin cậy truyền vào. Có thể lưu trong protected variables, policy repository được bảo vệ hoặc cấu hình deploy đã được review.

Nếu attacker có thể thay policy cùng với artifact trong một merge request, họ có thể nới điều kiện verify để chấp nhận sản phẩm không mong muốn. Bảo vệ policy config, CODEOWNERS và quyền sửa CI/deploy script là một phần của supply chain security.

## 9. Pipeline mẫu: build, test, sign, verify và deploy binary

Ví dụ sau minh họa luồng release cho một file archive. Các image công cụ và script là placeholder cần thay bằng thành phần đã được tổ chức quản lý.

```yaml
stages:
  - build
  - test
  - sign
  - verify
  - deploy

build-release:
  stage: build
  image: registry.example.invalid/ci/build-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
    - printf 'commit=%s\ntag=%s\npipeline=%s\n' "$CI_COMMIT_SHA" "$CI_COMMIT_TAG" "$CI_PIPELINE_ID" > dist/build-info.txt
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - dist/build-info.txt
    expire_in: 30 days

test-release-artifact:
  stage: test
  image: registry.example.invalid/ci/test-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-release
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/test-release.sh dist/app.tar.gz

sign-release-artifact:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  script:
    - cosign sign-blob --yes --identity-token "$SIGSTORE_ID_TOKEN" --bundle dist/app.tar.gz.sigstore.json dist/app.tar.gz
  artifacts:
    paths:
      - dist/app.tar.gz.sigstore.json
    expire_in: 30 days

verify-release-signature:
  stage: verify
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-release
      artifacts: true
    - job: sign-release-artifact
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - cosign verify-blob --bundle dist/app.tar.gz.sigstore.json --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" dist/app.tar.gz
    - ./scripts/check-release-metadata.sh dist/build-info.txt "$CI_COMMIT_SHA" "$CI_COMMIT_TAG"

deploy-production:
  stage: deploy
  image: registry.example.invalid/ci/cosign-deploy:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  needs:
    - job: build-release
      artifacts: true
    - job: sign-release-artifact
      artifacts: true
    - job: verify-release-signature
      artifacts: false
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - cosign verify-blob --bundle dist/app.tar.gz.sigstore.json --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" dist/app.tar.gz
    - ./scripts/deploy-archive.sh dist/app.tar.gz "$CI_COMMIT_TAG"
```

Trong ví dụ:

- Build tạo archive, checksum và metadata từ commit được tag trỏ tới.
- Test xác minh checksum và chạy smoke/integration test trên đúng archive.
- Sign job chỉ chạy trên protected stable tag và nhận OIDC ID token.
- Verify job kiểm tra checksum, chữ ký, signer identity/issuer và metadata nguồn.
- Deploy job phụ thuộc vào verify gate, tải đúng artifact từ build/sign job và xác minh lại ngay trước khi triển khai.
- Production deploy là manual, gắn với environment và resource group riêng.

`EXPECTED_SIGNER_IDENTITY` và `EXPECTED_OIDC_ISSUER` phải được thiết lập từ policy tin cậy. `check-release-metadata.sh` là script của dự án để đối chiếu build metadata với commit/tag; nó không thay thế việc verify một SLSA provenance attestation đã được ký. Trong triển khai thực tế, cần cấu hình protected environment và quyền deploy ở project settings.

## 10. Pipeline mẫu cho container image

Với image, pipeline thường build và push image trước, lấy digest, ký digest, rồi verify trước khi deploy:

```yaml
stages:
  - build
  - test
  - sign
  - verify
  - deploy

build-image:
  stage: build
  image: registry.example.invalid/ci/image-builder:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/build-and-push-image.sh "$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}"
    - IMAGE_DIGEST="$(crane digest "$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}")"
    - printf 'IMAGE_REF=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image.env
  artifacts:
    reports:
      dotenv: image.env

test-image:
  stage: test
  image: registry.example.invalid/ci/image-test-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-image
      artifacts: true
  script:
    - ./scripts/test-image-by-digest.sh "$IMAGE_REF"

sign-image:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-image
      artifacts: true
    - job: test-image
      artifacts: false
  script:
    - cosign sign --yes --identity-token "$SIGSTORE_ID_TOKEN" "$IMAGE_REF"

verify-image:
  stage: verify
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-image
      artifacts: true
    - job: sign-image
      artifacts: false
  script:
    - cosign verify --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" "$IMAGE_REF"
    - ./scripts/check-image-attestations.sh "$IMAGE_REF"

deploy-image:
  stage: deploy
  image: registry.example.invalid/ci/cosign-deploy:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  needs:
    - job: build-image
      artifacts: true
    - job: verify-image
      artifacts: false
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  resource_group: production
  script:
    - cosign verify --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" "$IMAGE_REF"
    - ./scripts/deploy-image-by-digest.sh "$IMAGE_REF"
```

Ví dụ giả định `build-and-push-image.sh` push image thành công và `crane digest` trả về digest. `image.env` chuyển image reference bất biến tới job sau bằng dotenv report. `check-image-attestations.sh` cần xác minh và kiểm tra provenance/SBOM theo policy của dự án.

Không deploy theo tag mutable nếu mục tiêu là đúng image đã ký. Hãy dùng `IMAGE_REF` có digest và kiểm tra chữ ký trên chính digest đó ngay trước deploy.

## 11. Lưu trữ chữ ký và bằng chứng cùng sản phẩm

Chữ ký/bundle cần có vòng đời phù hợp với package hoặc image:

| Sản phẩm | Bằng chứng cần lưu | Nơi lưu phù hợp |
| --- | --- | --- |
| Binary/archive | Binary, checksum, Cosign bundle, build metadata | Package registry hoặc release storage có retention phù hợp |
| Container image | Image digest, signature, SBOM/provenance attestations | Container Registry và Sigstore-compatible registry/referrers theo cấu hình |
| Release notes | Tag, commit, package link, digest và thông tin phát hành | GitLab Release hoặc hệ thống release management |
| Policy result | Kết quả verify, signer identity, issuer, policy version | Job log/artifact có kiểm soát hoặc audit system |

Job artifact phù hợp để chuyển file giữa các job trong cùng pipeline. Nếu cần verify lại nhiều ngày hoặc nhiều tháng sau, không nên chỉ dựa vào artifact ngắn hạn. Publish binary và bundle vào package registry/kho phát hành, hoặc lưu bằng chứng trong nơi có retention và quyền truy cập phù hợp.

Đối với container image, signature và attestation có thể được lưu như OCI artifacts/referrers hoặc theo cơ chế registry mà Cosign sử dụng. Kiểm tra cấu hình registry, cleanup policy và khả năng giữ signature khi image được mirror/copy giữa registry.

## 12. Xác minh provenance và policy trước khi deploy

Một chữ ký hợp lệ không đồng nghĩa sản phẩm được build từ source commit dự kiến. Policy checker cần đọc attestation và xác nhận các trường quan trọng:

| Thuộc tính | Điều cần kiểm tra |
| --- | --- |
| Subject digest | Digest trong attestation khớp sản phẩm đang triển khai |
| Source repository | Đúng project/repository được phép |
| Source ref/tag | Đúng protected tag hoặc ref được phê duyệt |
| Commit SHA | Đúng commit mà release pipeline dự kiến build |
| Builder identity | Đúng GitLab project/workload và runner/builder được tin cậy |
| Build type | Dùng quy trình build được tổ chức cho phép |
| Materials | Dependency, base image và source input được ghi nhận theo yêu cầu |
| Test/scan result | Quality gate bắt buộc đã pass trên cùng sản phẩm/digest |
| SBOM | Có định dạng, nội dung và mức đầy đủ theo policy |

### Ví dụ policy logic

```text
ALLOW deploy IF
  signature_valid == true
  AND signer_identity IN approved_signers
  AND oidc_issuer IN trusted_issuers
  AND subject_digest == deployment_digest
  AND source_repository == expected_repository
  AND source_commit == approved_commit
  AND source_ref IS protected_release_tag
  AND builder_identity IN approved_builders
  AND required_tests == passed
  AND required_attestations == present_and_valid
```

Đây là mô tả policy logic, không phải cú pháp của một công cụ cụ thể. Có thể triển khai bằng script, policy engine hoặc admission controller tùy kiến trúc. Điều quan trọng là điều kiện được kiểm tra từ dữ liệu đã xác minh, không lấy giá trị mong đợi từ cùng nguồn không tin cậy đang được kiểm tra.

### Fail closed khi verify không thành công

Nếu chữ ký không hợp lệ, bundle thiếu, issuer không được tin cậy, identity sai, digest không khớp hoặc attestation không đạt policy, deploy job phải thất bại. Không dùng `allow_failure: true` cho verification gate bắt buộc và không bỏ qua lỗi verify bằng fallback triển khai không ký.

Nếu policy không yêu cầu ký cho một loại môi trường cụ thể, hãy ghi rõ phạm vi áp dụng: ví dụ review environment có thể chỉ dùng package nội bộ, còn staging/production bắt buộc signature. Điều kiện ngoại lệ cần được quản lý như policy có review, không để job tự quyết định bỏ qua verify khi lỗi.

## 13. Bảo vệ job ký và job xác minh

Signing job có quyền tạo bằng chứng mà consumer tin cậy. Nếu job ký chạy trên mã không tin cậy, attacker có thể dùng chính identity hợp lệ để ký một artifact độc hại. Vì vậy:

- Chỉ cấp OIDC ID token cho job ký cần nó.
- Giới hạn job ký trên protected tag/branch và pipeline source được phép.
- Bảo vệ `.gitlab-ci.yml`, include và script build/sign bằng review/approval.
- Dùng runner riêng hoặc runner có mức tin cậy phù hợp cho signing/release.
- Pin Cosign, Syft, builder image và dependency của công cụ.
- Không dùng cache/artifact từ pipeline untrusted làm đầu vào tin cậy cho signing job.
- Không để pipeline variable override signer identity, issuer hoặc policy.
- Tách quyền publish package khỏi quyền sửa policy và quyền deploy production khi có thể.
- Giữ audit log cho job ký, người tạo tag và deployment.

Verification job cũng cần được bảo vệ. Nếu attacker có thể sửa script verify để bỏ qua chữ ký, hoặc thay `EXPECTED_SIGNER_IDENTITY` bằng wildcard, deploy gate sẽ mất ý nghĩa. Policy checker và expected identity phải nằm trong ref/repository được bảo vệ hoặc nguồn policy độc lập có kiểm soát.

## 14. Chẩn đoán khi ký hoặc xác minh thất bại

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không lấy được chứng thư keyless | ID token thiếu, audience sai hoặc issuer không được Fulcio tin cậy | Kiểm tra `id_tokens`, `aud`, issuer và cấu hình Sigstore |
| Cosign báo không có identity token | Biến token không được truyền hoặc flag/env không đúng | Kiểm tra job token binding và phiên bản Cosign |
| Verify báo certificate identity mismatch | Expected identity không khớp subject của chứng thư | Kiểm tra identity thực tế và thu hẹp policy đúng project/ref |
| Verify báo issuer mismatch | OIDC issuer kỳ vọng sai hoặc dùng GitLab instance khác | Kiểm tra issuer URL và trust roots |
| Signature không khớp | File/image đã thay đổi sau khi ký hoặc bundle thuộc artifact khác | So sánh digest, pipeline ID và producer artifact |
| Bundle không tồn tại | Sign job không upload artifact hoặc job verify tải sai dependency | Kiểm tra `artifacts:paths`, `needs` và retention |
| Image tag đúng nhưng verify sai | Tag đã được cập nhật sang digest khác | Lấy và verify digest; deploy theo digest |
| Attestation có chữ ký nhưng policy fail | Subject, commit, repository hoặc builder không khớp | Kiểm tra predicate và policy checker |
| SBOM thiếu package | Công cụ scan không nhận diện được layer/manifest hoặc quét sai target | Xác nhận nguồn scan, image digest và tool version |
| Deploy chạy dù verify fail | `needs` không phụ thuộc verify, gate allow-failure hoặc job deploy có đường đi khác | Bắt buộc dependency verify và loại bỏ bypass |

Quy trình điều tra:

1. Xác nhận build job tạo artifact/image nào và ghi lại digest.
2. Kiểm tra sign job chạy trên protected ref và đúng commit.
3. Xác nhận OIDC token có audience/issuer phù hợp, không in token ra log.
4. Kiểm tra signer certificate identity và issuer của chữ ký.
5. Đối chiếu bundle/signature với đúng binary hoặc image digest.
6. Verify attestation và kiểm tra subject/source/builder/materials.
7. Kiểm tra job deploy có dependency bắt buộc vào verification gate.
8. Ghi lại policy version và lý do từ chối để xử lý có kiểm soát.

## 15. Checklist ký và xác minh sản phẩm

- Xác định loại sản phẩm cần ký: binary, archive, package hoặc container image.
- Build một lần và test đúng artifact/digest sẽ được phát hành.
- Phân biệt checksum với chữ ký; không dùng checksum đơn lẻ làm bằng chứng nguồn gốc.
- Chọn keyless OIDC hoặc khóa được quản lý trong HSM/KMS/secret store.
- Cấp ID token chỉ cho signing job, với audience và issuer được cấu hình rõ.
- Signing job chỉ chạy trên protected ref/tag và pipeline source được phép.
- Pin phiên bản Cosign, builder image và công cụ tạo SBOM/provenance.
- Lưu signature bundle/attestation cùng package hoặc image theo retention phù hợp.
- Verify chữ ký, certificate identity và OIDC issuer bằng policy hẹp.
- Đối chiếu subject digest, source repository, commit, ref và builder identity.
- Xác minh SBOM/provenance và kiểm tra nội dung predicate theo yêu cầu.
- Deploy dùng đúng binary/image đã verify, ưu tiên image digest bất biến.
- Verification là gate bắt buộc; lỗi verify phải chặn triển khai.
- Bảo vệ policy, CI config, expected identity và secrets khỏi pipeline không tin cậy.
- Ghi nhận kết quả verify, package digest, pipeline ID và người triển khai.

Ký sản phẩm tạo bằng chứng về nguồn gốc và tính toàn vẹn; xác minh trước deploy biến bằng chứng đó thành một điều kiện thực thi. Khi signer identity, issuer, digest và provenance được kiểm tra theo policy tin cậy, pipeline có thể chỉ triển khai đúng sản phẩm đã được build, test và phát hành từ quy trình được cho phép.
