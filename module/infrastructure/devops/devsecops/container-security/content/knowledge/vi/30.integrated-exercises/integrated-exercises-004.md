# Ký image rồi xác minh danh tính cùng nguồn gốc bản build

> **Chương:** Thực hành tổng hợp  
> **Bài học:** Ký image rồi xác minh danh tính cùng nguồn gốc bản build  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container xuyên suốt build, phân phối và chạy workload: thiết kế image, CVE/SBOM, provenance, registry, Linux privileges, Secrets, Kubernetes policies, runtime monitoring và incident response.

## 1. Bối cảnh: image đã được quét, nhưng ai chứng minh nó đến từ đâu?

Một nhóm phát hành container cho ứng dụng `orders-api`. CI build image, đẩy lên registry và triển khai Kubernetes. Scanner báo không có CVE Critical, nhưng một người dùng có quyền push có thể ghi đè tag `stable` bằng image khác. Manifest production chỉ tham chiếu tag, không có digest. Một image khác mang tên giống hệt có thể được build từ fork, workflow chưa review hoặc runner bị thay đổi. Khi sự cố xảy ra, đội vận hành không biết image đang chạy được tạo từ commit nào, workflow nào và ai đã ký.

**Quét lỗ hổng không chứng minh danh tính publisher. Digest không chứng minh ai build. Chữ ký không tự chứng minh build source an toàn. Provenance không tự bảo đảm workload đã triển khai đúng artifact.** Muốn có chuỗi tin cậy, phải nối các bằng chứng độc lập:

1. Source repository và commit đã được review.
2. Build workflow và builder identity được phép.
3. Image artifact có digest bất biến.
4. SBOM và kết quả vulnerability scan gắn đúng digest.
5. Chữ ký xác thực publisher/workflow identity.
6. Build provenance xác nhận source, builder, invocation và subject digest.
7. Registry giữ artifact và attestations đúng scope.
8. Deployment dùng chính digest đã được kiểm chứng.
9. Runtime status xác nhận imageID thực tế khớp artifact đã duyệt.

Bài này hướng dẫn một lab tích hợp sử dụng **GitHub Actions OIDC, Sigstore Cosign, GitHub artifact attestations, OCI registry, Syft và Trivy**. Mục tiêu là học cách ký image và xác minh **cả identity lẫn build origin** trước khi cho phép promotion/deploy.

### Kết quả học tập

Sau bài thực hành, người học có thể:

- Giải thích tag, manifest digest, image index, config digest và runtime imageID khác nhau thế nào.
- Xác định certificate identity, OIDC issuer và trust policy của keyless signing.
- Ký một image digest bằng workload identity của CI, không nhúng private signing key vào repository.
- Phân biệt image signature, SBOM, vulnerability report và build provenance.
- Tạo provenance attestation liên kết image digest với repository, commit và workflow.
- Verify chữ ký bằng identity **cụ thể**, không chỉ kiểm tra “có signature”.
- Verify provenance subject/source/builder và phát hiện attestation sai nguồn.
- Chặn promotion nếu image sai digest, sai signer, sai source hoặc thiếu provenance.
- Triển khai Kubernetes bằng digest đã xác minh và đối chiếu imageID thực tế.
- Lưu bằng chứng, xử lý lỗi xác minh, thu hồi trust khi signer/workflow bị compromise và dọn lab đúng phạm vi.

**Phạm vi:** dùng một repository, package/registry và cluster lab được cấp phép; ứng dụng mẫu chỉ trả nội dung tĩnh. Không sử dụng production signing keys, production credentials, dữ liệu khách hàng hoặc image không rõ nguồn. Không cố ý khai thác image, chạy malware hay thay đổi policy production.

## 2. Chuỗi bằng chứng: mỗi thành phần trả lời một câu hỏi khác nhau

| Thành phần | Câu hỏi được trả lời | Không chứng minh |
| --- | --- | --- |
| Git commit | Source tree nào được chọn? | Commit đã được review hoặc build từ đó |
| Protected branch/review | Ai phê duyệt source change? | Builder thực tế dùng commit đó |
| Build provenance | Builder/workflow nào tạo subject từ materials/invocation nào? | Source code không có lỗi |
| OCI digest | Artifact bytes/manifest nào được định danh? | Ai đã tạo hoặc ký |
| SBOM | Thành phần/package nào được khai báo trong artifact? | SBOM đầy đủ tuyệt đối hoặc không có CVE |
| Vulnerability scan | Scanner/version/database phát hiện gì tại thời điểm scan? | Artifact không có lỗ hổng chưa biết |
| Image signature | Signer identity đã ký digest nào? | Signer được tổ chức tin cậy hoặc image an toàn |
| OIDC certificate | Identity nào nhận short-lived signing certificate từ issuer? | Workflow/ref đó đã được review đúng nếu trust policy quá rộng |
| Registry audit | Principal nào push/pull/delete artifact? | Người đó là business owner hoặc signer |
| Admission verification | Artifact có đáp ứng policy tại thời điểm deploy? | Runtime không drift hoặc node không bị compromise |
| Runtime imageID | Runtime báo image reference/ID nào đang chạy? | Image có provenance hợp lệ nếu chưa verify attestation |

### 2.1. Mối quan hệ cần giữ

```mermaid
flowchart LR
  A["Reviewed source commit"] --> B["Approved CI workflow + builder identity"]
  B --> C["OCI image build"]
  C --> D["Immutable image digest"]
  D --> E["SBOM + CVE scan"]
  D --> F["Cosign signature"]
  D --> G["Build provenance attestation"]
  F --> H["Verify signer identity + OIDC issuer"]
  G --> I["Verify source + builder + materials"]
  E --> J["Risk gate"]
  H --> K["Promotion/deployment gate"]
  I --> K
  J --> K
  K --> L["Deploy digest"]
  L --> M["Compare actual runtime imageID"]
```

**Digest là điểm nối trung tâm.** Nếu SBOM, signature hoặc provenance gắn vào tag nhưng không được xác định đúng subject digest, người kiểm tra có thể xác minh một artifact khác với artifact đang chạy.

## 3. Tag, digest và identity của artifact

Ví dụ:

- `ghcr.io/acme-lab/orders-api:release-42` là reference có tag; tag có thể được cập nhật để trỏ sang manifest khác.
- `ghcr.io/acme-lab/orders-api@sha256:...` chỉ rõ digest của manifest/index; đây là reference nên dùng cho verification và deployment.
- OCI multi-platform image có thể có image index digest trỏ tới các platform-specific manifests. Runtime Linux/amd64 có thể báo digest của manifest nền tảng hoặc format imageID theo CRI.
- Image config digest, layer digests và manifest digest là các đối tượng khác nhau. Không thay thế lẫn nhau.
- Digest bảo đảm tính toàn vẹn theo hash algorithm khi nội dung được kiểm tra, nhưng **không xác nhận publisher, source hoặc policy**.

**Quy tắc:** sau build/push, lấy digest từ build output/registry; dùng chính digest đó cho scan, SBOM, signing, provenance verification và deployment. Tag chỉ tiện cho con người tra cứu, không phải trust anchor.

### 3.1. Tại sao không ký tag?

Nếu ký `:latest` rồi tag được cập nhật, reference đó có thể trỏ đến nội dung mới. Một chữ ký gắn với digest cũ không chứng minh digest mới được ký. Cosign ký artifact theo digest; khi verify, truyền image reference kèm digest.

### 3.2. Không tự tạo digest giả trong manifest

Ví dụ `sha256:REPLACE_WITH_DIGEST` chỉ là placeholder, không phải digest hợp lệ. Không điền một chuỗi 64 ký tự ngẫu nhiên để làm manifest “trông đúng”. Lấy digest từ build/registry output đã xác thực.

## 4. Chữ ký image và provenance khác nhau ra sao?

**Chữ ký (signature)** trả lời: *identity nào đã ký nội dung được định danh bởi digest?* Với Sigstore keyless signing, workflow lấy OIDC identity token từ CI, Fulcio cấp certificate ngắn hạn, Cosign tạo signature và Rekor transparency log lưu bằng chứng theo cấu hình trust.

**Build provenance** trả lời: *artifact này được build từ source/materials nào, bởi builder/workflow nào, qua invocation nào?* Attestation thường mang subject digest và predicate mô tả build.

**SBOM** liệt kê thành phần phần mềm. **Scan** đánh giá những thành phần đó dựa trên vulnerability database tại thời điểm thực hiện. Cả hai là bằng chứng bổ sung, không thay chữ ký hoặc provenance.

### 4.1. Trust policy phải cụ thể

Không nên verify theo kiểu:

- “Bất kỳ certificate do GitHub OIDC cấp đều được tin.”
- “Bất kỳ người nào trong organization đều được ký image này.”
- “Chỉ cần có một signature là đủ.”
- “Provenance có trường source repository là được.”
- “Workflow trên bất kỳ branch nào cũng có thể publish production.”

Thay vào đó, xác định trước:

- OIDC issuer chính xác, ví dụ GitHub Actions: `https://token.actions.githubusercontent.com`.
- Repository/organization được phép.
- Workflow file identity chính xác, không dùng regex quá rộng.
- Ref/branch/tag hoặc protected release environment được phép.
- Builder/workflow reusable identity nếu có.
- Source commit được review và thuộc repository được phê duyệt.
- Subject digest của provenance phải trùng image digest đang xác minh.
- Các materials/dependencies và policy version cần có.
- Điều kiện thu hồi khi workflow, repository hoặc signer bị compromise.

## 5. Hai mô hình ký: keyless OIDC và key-based

| Mô hình | Cách hoạt động | Ưu điểm | Trách nhiệm/rủi ro |
| --- | --- | --- | --- |
| **Keyless** | CI lấy OIDC token, cấp certificate ngắn hạn, ký digest | Không cần giữ private key dài hạn trong repo/runner | Phải trust đúng issuer/subject/workflow; bảo vệ OIDC permissions và CI |
| Key pair | Tạo key, lưu private key trong KMS/HSM/vault, ký digest | Có thể dùng trong môi trường không có OIDC | Quản lý key lifecycle, access, rotation, backup và compromise |
| KMS-backed key | Cosign gọi cloud KMS/HSM để ký | Private key không xuất ra runner theo thiết kế dịch vụ | IAM/KMS permissions và audit cần kiểm soát |

Bài lab chính dùng **keyless GitHub Actions OIDC**. Không tạo file private key, không lưu `COSIGN_PRIVATE_KEY` trong GitHub Secrets, không in OIDC token. Nếu tổ chức yêu cầu key-based signing, dùng KMS/HSM đã phê duyệt và policy riêng; không chuyển private key vào image hoặc build arguments.

## 6. Certificate identity và OIDC issuer: xác minh đúng người ký

Một certificate keyless có các claim/identity metadata do issuer xác nhận. Với GitHub Actions, identity thường chứa đường dẫn repository và workflow/ref. Ví dụ minh họa:

```text
OIDC issuer:
https://token.actions.githubusercontent.com

Certificate identity (example):
https://github.com/OWNER/REPOSITORY/.github/workflows/release.yml@refs/heads/main

Artifact subject:
ghcr.io/OWNER/REPOSITORY@sha256:<real-digest>
```

Đây là mẫu, **không phải identity của repository hiện tại**. Khi thiết lập trust policy, xác định đúng certificate identity được cấp cho workflow thực tế. Không dùng một regex như `.*OWNER.*` hoặc chỉ trust domain GitHub chung.

### 6.1. Identity không đồng nghĩa tác giả commit

GitHub Actions OIDC identity mô tả workflow execution context; commit author có thể là người khác, bot hoặc dependency automation. Cần kiểm protected branch, required reviewers, environment approvals, workflow file review và source commit. Một workflow hợp lệ chạy trên branch không bảo vệ có thể vẫn ký image nếu permissions được cấp rộng.

## 7. Provenance cần xác minh những trường nào?

Một build provenance/attestation tốt liên kết:

- **Subject:** image digest chính xác được build.
- **Source repository:** repository đã được tổ chức phê duyệt.
- **Source revision:** commit SHA, không chỉ branch/tag.
- **Builder identity:** CI service/workflow đã được tin.
- **Build invocation:** workflow/run ID, parameters, trigger và thời điểm.
- **Materials/dependencies:** base image digest, source inputs, dependencies liên quan.
- **Build type/predicate:** loại quy trình build và schema provenance.
- **Attestation signer/issuer:** identity xác nhận provenance.
- **Verification result:** policy nào đã được áp dụng, timestamp và verifier version.

Provenance có thể đúng về mặt cấu trúc nhưng build process vẫn bị cấu hình sai hoặc source có backdoor. Cần protected source, builder isolation, dependency pinning, review và tests; provenance cho biết **đã diễn ra điều gì theo lời khai có chữ ký**, không tự khẳng định mọi hoạt động đều an toàn.

## 8. Kiến trúc lab tổng thể

```mermaid
flowchart TD
  A["Source repo: app + Dockerfile"] --> B["Protected GitHub branch"]
  B --> C["Ephemeral approved CI runner"]
  C --> D["Buildx build and push to GHCR"]
  D --> E["Capture immutable digest"]
  E --> F["Trivy vulnerability scan"]
  E --> G["Syft SBOM"]
  E --> H["Cosign keyless sign"]
  E --> I["GitHub build provenance attestation"]
  F --> J["Risk policy gate"]
  G --> K["SBOM artifact/evidence"]
  H --> L["Cosign verify: exact workflow identity"]
  I --> M["GH attestation verify: source/builder"]
  J --> N["Promotion approval"]
  L --> N
  M --> N
  N --> O["Kubernetes lab deploy by digest"]
  O --> P["Compare Pod imageID + runtime controls"]
```

**Tách candidate và production:** lab push vào package/registry riêng hoặc repository package không chứa production images. Có thể dùng cùng GHCR package của repository lab, nhưng quyền write chỉ cấp cho workflow được review. Không để pull request từ fork có quyền `packages: write` hoặc `id-token: write`.

## 9. Prerequisites và ranh giới an toàn

### 9.1. Tài khoản và quyền

- GitHub repository lab do người học/đơn vị quản lý, branch `main` có protection/review theo quy trình.
- GitHub Container Registry (GHCR) package lab; repository Actions có `GITHUB_TOKEN` và quyền `packages: write`.
- GitHub Actions OIDC được phép cho workflow; permissions tối thiểu theo job.
- `attestations: write` và `id-token: write` chỉ cấp trong job phát hành đã được review.
- GitHub CLI đăng nhập với quyền đọc attestation/package cần thiết khi verify.
- Kubernetes dedicated test cluster/namespace nếu thực hiện deployment; không dùng production context.

### 9.2. Công cụ

| Công cụ | Mục đích | Kiểm tra |
| --- | --- | --- |
| Docker Engine + Buildx | Build OCI image | `docker version`, `docker buildx version` |
| Git | Commit/source identity | `git status`, `git rev-parse HEAD` |
| Syft | Tạo SBOM từ image | `syft version` |
| Trivy | Scan OS/library vulnerabilities | `trivy --version` |
| Cosign | Sign/verify image digest | `cosign version` |
| GitHub CLI | Verify GitHub artifact attestation | `gh version`, `gh auth status` |
| kubectl | Deploy/inspect test workload | `kubectl version --client`, current-context |

Phiên bản công cụ phải được pin trong lab/CI image và ghi trong report. Không tải binary từ mirror không rõ nguồn hoặc dùng action version trôi nổi trong production; pin GitHub Actions về full commit SHA đã review theo policy supply-chain của tổ chức.

### 9.3. Runner và registry

Lab workflow mẫu dùng runner label minh họa `[self-hosted, ephemeral, devsecops-lab]`. Runner thực tế phải được platform quản lý, ephemeral/clean per job, không có production credentials, có Docker Buildx, Cosign, Syft, Trivy và GH CLI versions đã được xác minh.

Nếu dùng GitHub-hosted runner hoặc runner khác, thay label theo policy và bảo đảm tool installation đến từ nguồn tin cậy. GHCR image name phải theo quy ước package của tổ chức; ví dụ bên dưới dùng lowercase repository path.

### 9.4. Không dùng tài sản thật

- Không build/push image của production service trong bài.
- Không dùng production signing keys, deploy keys, cloud tokens hoặc registry credentials dài hạn.
- Không nhúng `.env`, kubeconfig, SSH keys, certificates hoặc dữ liệu khách hàng vào build context.
- Không bật `pull_request_target` để build code không tin cậy với quyền package/OIDC.
- Không cho workflow của fork ký hoặc push artifact.
- Không triển khai image nếu digest/signature/provenance verification chưa PASS.
- Nếu không có GitHub OIDC/attestation permissions, đánh dấu phần tương ứng NOT_RUN; không hạ policy hoặc tạo key thật tùy tiện để lách.

## 10. Tạo source fixture tối giản

Tạo một repository lab mới hoặc thư mục lab được phê duyệt. Source chỉ trả một trang tĩnh, không gọi external API và không chứa credentials.

### 10.1. `index.html`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DevSecOps Image Signing Lab</title>
</head>
<body>
  <h1>GOVERNANCE_SIGNING_LAB_READY</h1>
  <p>Static synthetic content. No customer data or credentials.</p>
</body>
</html>
```

### 10.2. `Dockerfile`

```dockerfile
# BASE_IMAGE must be an approved immutable reference:
# python:<version>-slim@sha256:<verified-digest>
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

WORKDIR /app
COPY --chown=10001:10001 index.html /app/index.html

USER 10001:10001
EXPOSE 8080

CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/app"]
```

Build phải truyền `BASE_IMAGE` có digest thật đã được platform/Security duyệt. Nếu ARG rỗng hoặc chỉ là tag, build/release gate phải thất bại. Không thay placeholder bằng digest tự nghĩ.

### 10.3. `.dockerignore`

```text
.git
.github
.env
.env.*
*.pem
*.key
*.p12
*.pfx
kubeconfig
**/kubeconfig
secrets/
evidence/
*.tfstate
*.tfstate.*
```

Review build context trước build: ignore file giảm nguy cơ đưa credentials vào context nhưng **không thay secret scanning**. Không lưu key thật trong thư mục repository, kể cả file đã bị ignore, nếu có nguy cơ bị commit hoặc backup.

### 10.4. Review source trước commit

```bash
git status --short
git diff --check
git diff
git rev-parse HEAD
```

Nếu chưa commit, tạo commit theo quy trình repository lab; ghi source revision thực. Commit SHA phải được đưa vào provenance và report. Không commit secret/credentials để làm ví dụ.


## 11. Build và push candidate image theo digest

### 11.1. Chọn base image digest đã duyệt

Từ registry được duyệt, lấy base image reference dạng `python:<version>-slim@sha256:<64-hex-digest>`. Placeholder phải được thay bằng digest thật đã xác minh; không dùng tag mutable làm base image release. Nếu dùng multi-platform index, pin index digest và ghi platform trong build invocation.

### 11.2. Build local để smoke-test (tùy chọn)

```bash
export BASE_IMAGE='python:<approved-version>-slim@sha256:<verified-digest>'
export LOCAL_IMAGE='orders-signing-lab:local-test'

docker build --build-arg BASE_IMAGE="$BASE_IMAGE" --tag "$LOCAL_IMAGE" .
docker image inspect "$LOCAL_IMAGE" --format '{{.Id}} {{json .RepoDigests}}'
```

Nếu chưa có digest đã duyệt, ghi `NOT_RUN`. Không bỏ qua ARG rồi để Docker tự lấy `latest`. Local image ID không thay digest của registry artifact.

### 11.3. Smoke-test process với quyền thấp

```bash
docker run --rm --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only --pids-limit 32 --memory 128m --cpus 0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  "$LOCAL_IMAGE" \
  python -c 'import os; print("UID", os.getuid())'
```

**Kỳ vọng:** UID 10001 và exit code 0. Đây là smoke test runtime, không xác minh signature/provenance.

## 12. Cấu hình GitHub Actions OIDC với quyền tối thiểu

Workflow phát hành đặt tại `.github/workflows/sign-image.yml` trong repository lab. Dùng protected branch `main`, review workflow changes và hạn chế event có quyền ký.

Permissions cần thiết trong job phát hành:

- `contents: read` để checkout source.
- `packages: write` để push image/signature/attestation vào GHCR.
- `id-token: write` để lấy OIDC token cho Sigstore.
- `attestations: write` để tạo GitHub build provenance.

Không cấp `contents: write`, `administration: write` hoặc quyền cluster production nếu không cần. Không dùng `pull_request_target` để build code từ fork với quyền push/OIDC. Nếu kiểm PR, dùng job read-only tách biệt, không ký và không push.

### 12.1. Protected release conditions

1. Branch `main` có branch protection/ruleset và required review.
2. Workflow file được CODEOWNERS/security reviewer bảo vệ.
3. Chỉ merge commit đã qua CI checks; không ký mọi branch tùy ý.
4. GitHub Actions environment có required reviewers/deployment branch restrictions nếu áp dụng.
5. Runner ephemeral/clean giữa jobs, không giữ token/artifact từ job trước.
6. Package GHCR riêng cho lab; package write chỉ cấp cho workflow/repository được duyệt.
7. Không cho untrusted workflow sửa permissions rồi tự cấp OIDC.

## 13. Workflow tích hợp: build → scan → SBOM → sign → attest

Template sau dùng runner tự quản lý có Docker Buildx, Syft, Trivy, Cosign và GH CLI đã được cài/pin bởi platform. Action tags chỉ để minh họa; production phải pin từng action về full commit SHA đã review.

```yaml
name: sign-and-attest-lab-image

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  publish-candidate:
    runs-on: [self-hosted, ephemeral, devsecops-lab]
    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write
    env:
      IMAGE: ghcr.io/${{ github.repository }}
      EXPECTED_IDENTITY: https://github.com/${{ github.repository }}/.github/workflows/sign-image.yml@refs/heads/main
      OIDC_ISSUER: https://token.actions.githubusercontent.com

    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Check tools and pinned base
        shell: bash
        run: |
          set -euo pipefail
          docker buildx version
          syft version
          trivy --version
          cosign version
          gh version
          test -n "${{ vars.APPROVED_BASE_IMAGE }}"
          case "${{ vars.APPROVED_BASE_IMAGE }}" in
            *@sha256:*) ;;
            *) echo "BASE_IMAGE must be pinned by digest"; exit 1 ;;
          esac

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push candidate
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
          build-args: |
            BASE_IMAGE=${{ vars.APPROVED_BASE_IMAGE }}
          provenance: mode=max
          sbom: true

      - name: Scan exact digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          test -n "$DIGEST"
          trivy image --scanners vuln --severity HIGH,CRITICAL \
            --exit-code 1 "$IMAGE@$DIGEST"

      - name: Generate SBOM for exact digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          syft "$IMAGE@$DIGEST" -o cyclonedx-json=sbom.cdx.json
          test -s sbom.cdx.json

      - uses: actions/upload-artifact@v4
        with:
          name: image-sbom-${{ github.sha }}
          path: sbom.cdx.json
          if-no-files-found: error
          retention-days: 14

      - uses: sigstore/cosign-installer@v3

      - name: Sign immutable digest with OIDC
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$IMAGE@$DIGEST"

      - uses: actions/attest-build-provenance@v2
        with:
          subject-name: ${{ env.IMAGE }}
          subject-digest: ${{ steps.build.outputs.digest }}
          push-to-registry: true

      - name: Verify signer identity and issuer
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          cosign verify \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$OIDC_ISSUER" \
            "$IMAGE@$DIGEST"

      - name: Verify build provenance
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        shell: bash
        run: |
          set -euo pipefail
          gh attestation verify "oci://$IMAGE@$DIGEST" \
            --repo "$GITHUB_REPOSITORY" \
            --predicate-type "https://slsa.dev/provenance/v1"
```

**Trước khi dùng template:**

- GitHub repository variable `APPROVED_BASE_IMAGE` phải là base image reference đã pin digest, được duyệt và pull được bởi runner.
- `IMAGE` phải là GHCR package path hợp lệ theo naming policy (thường dùng lowercase); xác nhận quyền package.
- Runner phải có Syft, Trivy, Cosign, GH CLI và Docker Buildx versions được phê duyệt. Step Cosign installer chỉ cài Cosign.
- Workflow chỉ chạy trên `push main`; review mọi trigger khác nếu bổ sung.
- Build đẩy candidate trước khi scan; candidate chưa phải production. Promotion chỉ xảy ra sau khi toàn bộ gates pass.
- Trivy `--exit-code 1` làm job fail khi có findings ở severity được chọn; threshold/exception do tổ chức quy định.
- Buildx `provenance: mode=max`/`sbom: true` tạo build metadata/attestation theo BuildKit; GitHub attestation step tạo provenance có signer identity. Đây là các evidence khác nhau; kiểm subject/schema của từng loại.
- Cosign keyless ký digest bằng OIDC. Không cần private key repository.
- Action tags trong ví dụ không phải pin production; thay bằng commit SHA đầy đủ đã review.

## 14. Đọc output build và ghi digest duy nhất

Build action cung cấp output `steps.build.outputs.digest`. Biến `DIGEST` phải không rỗng và có dạng `sha256:...`. Lưu image repository, digest, commit SHA/ref, workflow path/run ID, base image digest, platform/build args không nhạy cảm, SBOM hash, Trivy version/database timestamp, Cosign verification và provenance verification.

Không lấy digest bằng cách nhìn tag trong UI rồi gõ lại. Dùng build output hoặc registry inspection đã xác thực.

### 14.1. Vì sao scan sau push candidate?

Cần scan **đúng bytes** sẽ được ký/promotion. Scan local rồi rebuild/push lần nữa có thể tạo digest khác; report scan khi đó không chứng minh artifact đã phát hành. Dù build deterministic, vẫn đối chiếu digest.

## 15. Tạo SBOM và vulnerability report độc lập

Dùng digest thật đã capture, trên máy học viên có quyền read-only tới package lab hoặc runner đã login:

```bash
export IMAGE='ghcr.io/OWNER/REPOSITORY'
export DIGEST='sha256:<real-digest-from-build-output>'

syft "$IMAGE@$DIGEST" -o cyclonedx-json=sbom.cdx.json

trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE@$DIGEST"
```

Placeholder `DIGEST` phải thay bằng digest thật; không chạy command với chuỗi giả. Nếu package private, dùng token read-only có thời hạn ngắn qua cơ chế login đã duyệt; không nhúng token vào shell history/artifact.

### 15.1. Expected output và interpretation

- Syft tạo file CycloneDX JSON không rỗng, có package/component inventory và metadata image.
- Trivy hiển thị scan target theo digest, database/version và finding theo severity.
- Exit code 0 nghĩa không phát hiện finding theo threshold/scanner/config hiện tại; **không** chứng minh không có vulnerability.
- Exit code 1 với HIGH/CRITICAL là gate fail theo lab policy; đọc finding, fixed version, exploitability/context và tạo remediation.
- Scanner DB unavailable/stale hoặc image pull fail là **INCONCLUSIVE**, không được đổi thành PASS.
- SBOM output phải được hash/lưu theo digest và scanner version; không gắn SBOM của tag khác vào image đang verify.

### 15.2. Không tự bỏ qua findings

Một vulnerability exception cần owner, CVE/advisory, affected package/version, exploitability assessment, compensating controls, approver, expiry và retest. `--ignore-unfixed` hoặc ignore file thay đổi kết quả scan; nếu dùng, lưu policy/lý do, không âm thầm thêm exception để pipeline xanh.


## 16. Ký image digest bằng Cosign keyless

Workflow ở mục 13 chạy lệnh:

```bash
cosign sign --yes "$IMAGE@$DIGEST"
```

Với OIDC được cấp đúng, Cosign thực hiện luồng keyless:

1. CI lấy OIDC identity token từ GitHub Actions.
2. Sigstore Fulcio xác thực issuer/token claims và cấp certificate ngắn hạn.
3. Cosign dùng certificate/key tạm thời để ký digest của image.
4. Signature bundle được lưu theo cơ chế registry/referrers và transparency log theo cấu hình Cosign/Sigstore.
5. Private key tạm không được lưu thành secret dài hạn trong repository.

**Kỳ vọng:** lệnh kết thúc exit code 0, log cho biết signature đã được upload/recorded. Cần ghi image digest đã ký và certificate identity. Không copy token/certificate private material vào ticket.

### 16.1. Điều gì có thể làm keyless signing thất bại?

- Job không có `id-token: write`.
- Workflow chạy từ event/branch không được OIDC trust policy cho phép.
- Fulcio/Rekor hoặc registry không truy cập được từ runner.
- Registry token không có quyền ghi signature/referrer.
- Certificate identity không đúng với workflow/ref dự kiến.
- Runner clock, proxy hoặc TLS trust cấu hình sai.

**Không khắc phục bằng cách cấp `id-token: write` cho mọi job.** Giới hạn permission vào job release đã được review và tách khỏi untrusted pull request builds.

## 17. Xác minh chữ ký: identity và issuer phải cùng khớp

Trên verifier đã có Cosign và registry read access:

```bash
export IMAGE='ghcr.io/OWNER/REPOSITORY'
export DIGEST='sha256:<real-digest-from-build-output>'
export EXPECTED_IDENTITY='https://github.com/OWNER/REPOSITORY/.github/workflows/sign-image.yml@refs/heads/main'
export OIDC_ISSUER='https://token.actions.githubusercontent.com'

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE@$DIGEST"
```

Thay OWNER/REPOSITORY, workflow path/ref và digest bằng giá trị thật đã được phê duyệt. Identity phải phản ánh workflow thực tế đã ký image. Không lấy một identity rộng từ output rồi chấp nhận bất kỳ workflow nào cùng organization.

### 17.1. Expected result

Khi đúng:

- Cosign tìm được signature gắn với digest.
- Certificate chain/issuer được xác minh theo Sigstore trust roots.
- Certificate identity khớp chính xác identity policy truyền vào.
- Digest trong signed payload khớp image reference được kiểm.
- Lệnh exit code 0 và trả verified signature/certificate information.

Khi sai:

- Không có signature hoặc signature không hợp lệ: verification thất bại.
- Digest khác: signature của digest cũ không xác minh cho artifact mới.
- Issuer khác: certificate không thuộc OIDC issuer được tin.
- Identity khác: signer không phải workflow/repository/ref được phép.
- Registry không truy cập hoặc thiếu credentials: kết quả **INCONCLUSIVE**, chưa kết luận signature sai.

### 17.2. Không dùng regex identity quá rộng

Nếu workflow identity thay đổi do reusable workflow, tag release hoặc environment subject, xác minh certificate thực tế và định nghĩa allowlist rõ ràng. Không dùng `--certificate-identity-regexp '.*'`, không bỏ `--certificate-oidc-issuer` và không verify chỉ bằng digest.

## 18. Xác minh GitHub build provenance attestation

Chữ ký image xác nhận signer đã ký digest. Attestation phải được kiểm tra riêng để xác minh **source repository, commit, builder/workflow và subject**.

Với GitHub artifact attestation được tạo bằng `actions/attest-build-provenance`, dùng GitHub CLI có phiên bản hỗ trợ OCI artifact:

```bash
gh auth status

gh attestation verify \
  "oci://$IMAGE@$DIGEST" \
  --repo "OWNER/REPOSITORY" \
  --predicate-type "https://slsa.dev/provenance/v1"
```

**Kỳ vọng:** GH CLI tìm thấy attestation cho OCI subject và xác minh signature/issuer/trust theo GitHub attestation service. Kết quả phải trỏ tới repository đã phê duyệt; nếu không tìm thấy attestation, digest hoặc repo scope sai, verification không PASS.

### 18.1. Đọc predicate, không chỉ đọc dòng “verified”

Đối chiếu tối thiểu:

| Field | Giá trị cần kiểm |
| --- | --- |
| Subject name | Đúng GHCR repository/package |
| Subject digest | Trùng chính xác digest đang verify |
| Source repository | Repository được phép phát hành |
| Source revision | Commit SHA đã được review |
| Builder/workflow | Workflow file và builder identity được trust |
| Ref/event | Branch/tag/environment đúng release policy |
| Materials | Base image digest và inputs phù hợp |
| Predicate type | Schema provenance được policy chấp nhận |
| Attestation signer | Issuer/identity tin cậy, không chỉ có chữ ký |

Tùy phiên bản GitHub CLI và schema attestation, cách hiển thị predicate có thể khác. Nếu output tóm tắt không thể chứng minh source revision hoặc workflow identity, tải/đọc attestation bundle bằng công cụ được tổ chức duyệt và kiểm đúng predicate fields. **Không tự suy source commit từ image tag.**

### 18.2. Phân biệt BuildKit provenance và GitHub attestation

Buildx `provenance: mode=max` có thể đính kèm BuildKit provenance metadata vào image index/attestations. `actions/attest-build-provenance` tạo GitHub artifact attestation có chữ ký của GitHub Actions identity. Hai loại có thể bổ trợ nhau nhưng schema, signer và nơi lưu khác nhau; phải xác định rõ verifier nào kiểm loại nào. Không lấy một output “provenance exists” làm bằng chứng cho tất cả.


## 19. Trust decision: ký đúng chưa đủ để promotion

Một promotion gate tối thiểu phải trả lời đồng thời:

- Digest có đúng artifact candidate được build và scan?
- Scan có dùng scanner/database hiện hành, policy threshold đạt và exceptions được duyệt?
- SBOM có gắn đúng digest và lưu lại được?
- Cosign signature có valid và identity/issuer đúng allowlist?
- GitHub provenance subject digest có trùng digest đó?
- Source repo/commit/ref/workflow/builder có đúng trust policy?
- Base image và materials có được pin/duyệt?
- Registry/package không bị đổi quyền hoặc artifact bị thay thế?
- Environment promotion có approval phù hợp?
- Deployment sẽ tham chiếu digest, không chuyển lại mutable tag?

Nếu một câu hỏi quan trọng là UNKNOWN, status không thể là PASS. Tùy risk policy, dùng FAIL (đã xác nhận vi phạm) hoặc INCONCLUSIVE/BLOCKED (thiếu dữ liệu/quyền).

Việc workflow tự verify ngay sau khi ký là smoke test của pipeline; nó không thay thế verifier độc lập ở consumer/deployment gate. Pipeline triển khai phải tự kiểm lại digest, identity, issuer và provenance theo trust policy của môi trường đích, để một workflow phát hành bị chiếm không thể tự tuyên bố artifact của nó đáng tin.

## 20. Negative test: sai signer identity phải bị từ chối

**Mục tiêu:** chứng minh verifier từ chối cùng một digest khi certificate identity không khớp allowlist. Không thay image, không thay registry và không sửa trust root.

```bash
export WRONG_IDENTITY='https://github.com/OTHER/UNTRUSTED/.github/workflows/release.yml@refs/heads/main'

if cosign verify \
  --certificate-identity "$WRONG_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE@$DIGEST"; then
  echo "UNEXPECTED_ACCEPT_WRONG_IDENTITY"
  exit 1
else
  echo "EXPECTED_REJECTION_WRONG_IDENTITY"
fi
```

**Oracle:** đúng registry/digest và network access vẫn hoạt động; Cosign từ chối vì certificate identity mismatch. Nếu fail do registry unreachable, timeout, issuer endpoint lỗi hoặc thiếu credentials, kết quả INCONCLUSIVE, không PASS. Không nới identity regex để làm negative test xanh.

## 21. Negative test: provenance từ repository khác không được chấp nhận

Dùng cùng digest lab và thử yêu cầu attestation thuộc repository khác:

```bash
gh attestation verify \
  "oci://$IMAGE@$DIGEST" \
  --repo "OTHER/UNTRUSTED-REPOSITORY" \
  --predicate-type "https://slsa.dev/provenance/v1"
```

**Kỳ vọng:** verification không chấp nhận attestation từ repository ngoài allowlist. Nếu GH CLI báo không tìm thấy attestation hoặc lỗi quyền đọc, cần phân loại reason; chỉ tính PASS khi bằng chứng cho thấy repository/signer/source policy mismatch đúng mục tiêu.

### 21.1. Negative test: image digest khác

Tạo một candidate khác trong **repository lab**, thay đổi một dòng nội dung tĩnh, build/push để nhận digest mới nhưng **không ký và không attest**. Khi verify digest mới bằng policy của digest đã ký, kết quả phải từ chối vì không có signature/provenance hợp lệ. Không ghi đè tag release cũ và không push vào production package.

Nếu không có quyền push candidate thứ hai, không tạo image giả hoặc dùng digest ngẫu nhiên; ghi test này NOT_RUN và giữ nguyên trust boundary.

## 22. Phân biệt PASS, FAIL và INCONCLUSIVE

| Tình huống | Kết quả |
| --- | --- |
| Digest đúng, signature valid, identity và issuer exact-match | PASS cho signature identity |
| Signature valid nhưng identity khác allowlist | FAIL cho signer trust |
| Digest không có signature | FAIL cho signed-image requirement |
| Provenance subject digest trùng và source/builder/ref đúng | PASS cho provenance policy |
| Provenance source repository hoặc workflow sai | FAIL cho provenance trust |
| Attestation thiếu hoặc subject digest khác | FAIL nếu absence/mismatch đã xác nhận |
| Registry/issuer không truy cập được | INCONCLUSIVE |
| GH CLI không có quyền đọc attestation | INCONCLUSIVE |
| Chỉ có scan xanh nhưng không signature | FAIL cho signed-image requirement |
| Có chữ ký nhưng không scan/SBOM theo policy | Chưa đủ điều kiện promotion |
| Chưa có OIDC/attestation capability | NOT_RUN/BLOCKED, không tự tạo trust giả |

**PASS là theo từng control.** Có thể signature PASS nhưng vulnerability gate FAIL; không gộp thành “image secure”. Promotion chỉ PASS khi tất cả controls bắt buộc đạt hoặc có exception hợp lệ, có thời hạn và đúng thẩm quyền.


## 23. Triển khai Kubernetes bằng digest đã xác minh

**Chỉ tiếp tục khi** scan/SBOM policy, Cosign identity verification và provenance verification đều PASS. Nếu bất kỳ bước nào NOT_RUN/INCONCLUSIVE, dừng promotion. Lab cluster phải là dedicated test cluster hoặc namespace mới được cấp quyền.

### 23.1. Preflight cluster và namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

Nếu context là production/shared cluster chưa được phê duyệt, **không chạy tiếp**. Tạo namespace lab riêng:

```bash
kubectl create namespace signing-lab

kubectl label namespace signing-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace signing-lab --show-labels
```

Nếu namespace đã tồn tại, không tự ghi đè labels hoặc tài nguyên; chọn namespace khác và cập nhật manifest. Production nên pin PSS version theo cluster release, không dùng `latest` tùy tiện.

### 23.2. Deployment chỉ tham chiếu digest

Tạo `signed-image-deployment.yaml` trên máy học viên, thay OWNER/REPOSITORY và digest bằng giá trị thật đã xác minh:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: signed-image-lab
  namespace: signing-lab
  labels:
    app.kubernetes.io/name: signed-image-lab
    app.kubernetes.io/part-of: devsecops-integrated-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: signed-image-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: signed-image-lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: ghcr.io/OWNER/REPOSITORY@sha256:REPLACE_WITH_VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /index.html
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Không apply nếu còn placeholder `REPLACE_WITH_VERIFIED_DIGEST`. Không thêm Service/Ingress/NodePort/LoadBalancer cho lab này; port-forward qua localhost là đủ. Package private cần imagePullSecret hoặc workload identity pull được cấp theo quy trình registry, nhưng không đưa pull token vào manifest hay repository.

### 23.3. Apply và kiểm tra rollout

```bash
kubectl apply --dry-run=server -f signed-image-deployment.yaml
kubectl apply -f signed-image-deployment.yaml

kubectl -n signing-lab rollout status \
  deployment/signed-image-lab --timeout=180s

kubectl -n signing-lab get deployment signed-image-lab -o wide
kubectl -n signing-lab get pods \
  -l app.kubernetes.io/name=signed-image-lab -o wide
```

**Kỳ vọng:** API chấp nhận PodSpec Restricted, Deployment tạo một Pod Ready. Nếu image pull/auth/architecture/quota/admission lỗi, xem Events và ghi nguyên nhân; không tắt PSS hoặc bỏ digest để ép chạy.

### 23.4. Kiểm tra HTTP chỉ qua loopback

```bash
kubectl -n signing-lab port-forward \
  --address 127.0.0.1 \
  deployment/signed-image-lab 8080:8080
```

Trong terminal thứ hai trên máy học viên:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:8080/index.html
```

**Kỳ vọng:** trang trả marker `GOVERNANCE_SIGNING_LAB_READY`. Dừng port-forward bằng Ctrl+C sau khi kiểm tra. Không bind `0.0.0.0` và không public service.

## 24. Đối chiếu actual runtime imageID với digest đã ký

Lấy image reference từ Deployment và imageID do CRI báo:

```bash
kubectl -n signing-lab get deployment signed-image-lab \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n signing-lab get pods \
  -l app.kubernetes.io/name=signed-image-lab \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].containerID}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

Ghi lại:

- Deployment desired image reference phải có `@sha256:...`.
- Pod UID và containerID xác định instance được quan sát.
- `status.containerStatuses[].imageID` là image identity/runtime reference mà CRI trả.
- Image index multi-platform có thể resolve thành manifest digest theo node platform; cần so sánh index→platform manifest mapping, không kết luận drift chỉ vì hai tầng digest khác nhau.
- Nếu Pod status thiếu imageID, Pod chưa pull/start hoặc runtime không báo theo expected format; kiểm Events/status trước.

**Đừng dùng tên Pod hoặc tag làm bằng chứng duy nhất.** Cần nối desired digest, registry artifact, provenance/signature và actual imageID ở cùng thời điểm.

## 25. Admission verification trong production: xác minh trước khi Pod chạy

Lab thủ công xác minh bằng Cosign/GH CLI trước khi apply. Production cần enforcement tự động ở admission/promotion layer để tránh người dùng bỏ qua lệnh kiểm tra.

Các lựa chọn kiến trúc:

- Admission controller/policy engine có khả năng verify OCI signatures/attestations, ví dụ Kyverno verifyImages hoặc Sigstore Policy Controller.
- Policy yêu cầu image reference theo digest, không chấp nhận tag-only.
- Attestor policy pin issuer, certificate identity/workflow, source repo, provenance predicate type và subject digest.
- Policy kiểm tra SBOM/vulnerability gate theo chuẩn của tổ chức, nếu tích hợp.
- Deny mặc định cho artifact unsigned/unknown signer/untrusted provenance; exception có scope, approver và expiry.
- Audit/deny event được chuyển tới control owner và workload owner.
- Negative admission tests chứng minh image unsigned, signer sai hoặc provenance sai bị chặn đúng lý do.

**Không triển khai policy mẫu ngay trên production cluster.** Admission rules có thể ảnh hưởng mọi workload; cần staging, policy dry-run/audit mode, exception inventory, owner và rollback plan. Một admission controller xác minh chữ ký nhưng không kiểm source/workflow identity vẫn có thể tin nhầm signer.


## 26. Troubleshooting theo tầng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Build không tìm thấy BASE_IMAGE | GitHub variable rỗng/sai | Kiểm variable đã được duyệt, yêu cầu digest |
| Docker build từ chối base digest | Reference sai hoặc registry access | Xác minh repository/digest và pull permission |
| Buildx không trả digest | Push lỗi hoặc output/action config | Đọc action logs, không tự gõ digest |
| GHCR push bị denied | GITHUB_TOKEN/package permissions | Kiểm packages:write, package visibility/link |
| Trivy không tải DB | Runner network/proxy/mirror | Dùng DB mirror được duyệt, ghi INCONCLUSIVE |
| Trivy exit 1 | Finding vượt severity gate | Review CVE, patch/rebuild hoặc exception |
| Syft không pull private image | Registry auth thiếu | Cấp read-only token ngắn hạn cho scanner |
| Cosign không có OIDC token | Thiếu id-token:write hoặc event không hỗ trợ | Sửa job scope/event theo policy |
| Fulcio/Rekor timeout | Network/TLS/proxy/availability | Kiểm endpoint và runner clock, không bypass trust |
| Cosign không tìm signature | Sai digest/registry ref hoặc push chưa hoàn tất | Dùng exact build output digest |
| Cosign identity mismatch | Workflow path/ref/issuer khác allowlist | Xác minh certificate subject; cập nhật trust policy qua review |
| GH attestation verify không tìm thấy | Attestation chưa push, sai OCI ref hoặc quyền đọc | Kiểm subject-name/digest, registry/CLI auth |
| Provenance subject mismatch | Attestation gắn digest khác | Fail promotion; rebuild/attest đúng digest |
| Source commit không như mong đợi | Workflow chạy commit/ref khác | Kiểm predicate source revision và trigger |
| K8s ImagePullBackOff | Package private/credential/architecture | Events, pull identity, image platform |
| PSS deny good Pod | SecurityContext thiếu/OS policy mismatch | Đọc chính xác field bị deny; không tắt Restricted |
| Pod Ready nhưng digest khác | Multi-platform manifest/runtime format hoặc wrong image | Đối chiếu index/platform manifest và actual imageID |
| Port-forward không trả HTTP | Pod chưa Ready, port/path sai | Pod logs/readiness và container port |
| Có chữ ký nhưng scan không đạt | Các controls độc lập | Không promote; xử lý vulnerability gate |

### 26.1. Phân loại kết quả trước khi sửa

- **FAIL:** evidence cho thấy policy bị vi phạm (wrong signer, wrong subject, CVE gate fail, missing signature).
- **INCONCLUSIVE:** registry/issuer/tool unavailable, credentials read-only thiếu hoặc logs không đủ để quy nguyên nhân.
- **NOT_RUN:** không có runner/cluster/quyền/phiên bản công cụ phù hợp.
- **PASS:** đúng oracle và có bằng chứng digest/identity/source/scope.

Không đổi INCONCLUSIVE thành PASS bằng cách tắt kiểm tra. Không đổi FAIL thành PASS bằng cách thay expected identity cho khớp signer lạ mà chưa có phê duyệt trust policy.

## 27. Evidence package cho một lần phát hành

Một report có thể tái lập cần lưu ít nhất:

| Evidence | Trường cần ghi | Mục đích |
| --- | --- | --- |
| Source | Repository, commit SHA, branch/ref, review/change ID | Truy vết code |
| Workflow | Path, workflow run ID, runner identity, trigger | Truy vết builder |
| Build | Buildx version, platform, base digest, materials | Tái lập build context |
| Image | Registry/repository, tag tham khảo, manifest/index digest | Artifact identity |
| SBOM | File format/version, digest subject, SHA-256 | Inventory package |
| Scan | Trivy version, DB timestamp, severity policy, findings/exceptions | Risk gate |
| Signature | Cosign version, certificate identity, OIDC issuer, transparency evidence reference | Publisher trust |
| Provenance | Predicate type, subject digest, source repo/revision, builder/workflow | Build origin |
| Verification | Verifier version, command/policy version, exit status, UTC timestamp | Proof of checks |
| Deployment | Cluster ID, namespace, controller UID, Pod UID, containerID, actual imageID | Runtime mapping |
| Approval | Promotion approver, environment, exception IDs/expiry | Governance |
| Cleanup | Candidate retention, temporary runner/resources removed | Lab closure |

Không lưu OIDC token, registry password, private key hoặc full environment dump. Raw JSON/attestation có thể chứa repository metadata nhạy cảm; lưu trong kho được phân quyền và chỉ chia sẻ bản đã redacted.

### 27.1. Hash evidence package

```bash
umask 077
EVIDENCE_DIR="$HOME/signing-lab-evidence"
mkdir -p "$EVIDENCE_DIR"
chmod 700 "$EVIDENCE_DIR"

sha256sum sbom.cdx.json > "$EVIDENCE_DIR/sbom.sha256"
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$EVIDENCE_DIR/collected-utc.txt"
```

Thêm verification output đã redacted, digest và run ID vào report theo quy trình. Hash chứng minh bytes không đổi kể từ lúc tạo checksum, không tự chứng minh nguồn file hoặc quyền của người thu thập.

## 28. Xử lý khi signing identity hoặc build workflow bị compromise

Nếu phát hiện workflow identity, runner hoặc signing path bị compromise:

1. Dừng promotion và chặn build workflow bị ảnh hưởng theo incident authority.
2. Giữ lại digest, signature bundle, transparency log entry, provenance, workflow run logs và registry audit.
3. Xác định khoảng thời gian/keyless identity/repository/ref/workflow có nguy cơ; tìm mọi digest đã được ký trong cửa sổ đó.
4. Revoke hoặc loại bỏ trust identity khỏi allowlist/admission policy; không chỉ xóa tag.
5. Xác minh source repository, branch protection, action dependencies, runner image và reusable workflows.
6. Rebuild từ source đã review trên builder sạch, phát hành digest mới và ký bằng identity đã khôi phục.
7. Kiểm tra mọi workloads đang chạy digest thuộc phạm vi compromise; rollout digest mới theo incident plan.
8. Theo dõi registry, CI và runtime telemetry; kiểm tra attempts dùng lại artifact/identity cũ.
9. Lưu exception và residual risk có approver/expiry; không coi “đã rotate key” là hoàn tất nếu old artifact vẫn được deploy.
10. Tạo regression tests để policy từ chối signer/workflow identity đã bị thu hồi.

**Keyless không có nghĩa không thể compromise.** Attacker chiếm quyền workflow hoặc branch có thể lấy OIDC token hợp lệ trong job context. Vì vậy protected source, minimal permissions, ephemeral runner và exact identity policy là các phần của trust chain.

## 29. Retention, revocation và thay đổi trust policy

- Giữ signature/provenance/SBOM theo retention phù hợp vòng đời image và audit.
- Không xóa transparency evidence chỉ vì image tag đã bị xóa; digest/attestation có thể còn được tham chiếu ở nơi khác.
- Khi thay workflow path/ref, cập nhật trust policy qua change review và kiểm negative tests.
- Khi thay GitHub organization/repository hoặc CI provider, lập kế hoạch chuyển trust roots/identity có overlap ngắn được kiểm soát.
- Không chấp nhận đồng thời identity cũ và mới vô thời hạn.
- Khi một signer bị thu hồi, xác định policy xử lý image đã ký trước đó: cần re-sign, quarantine hoặc deny tùy mức độ compromise.
- Registry retention và signature/attestation retention phải được phối hợp; garbage collection không được vô tình xóa evidence cần cho verification.
- Lưu version trust policy và thời điểm hiệu lực để giải thích vì sao một artifact từng được phép nhưng hiện không còn.

## 30. Ma trận end-to-end: expected output theo từng gate

| Gate | Input | Kỳ vọng | Bằng chứng PASS |
| --- | --- | --- | --- |
| G0 Source | Reviewed commit | Commit thuộc repo/branch được bảo vệ | Commit SHA + approval |
| G1 Build | Pinned base digest | Build/push candidate thành công | Build run + digest |
| G2 Scan | Exact image digest | Trivy đạt threshold | Scan output/version/database |
| G3 SBOM | Exact image digest | Syft tạo CycloneDX non-empty | SBOM file + hash |
| G4 Sign | Exact digest + OIDC | Cosign sign exit 0 | Signature reference |
| G5 Identity | Digest + expected identity/issuer | Cosign verify exit 0 | Certificate identity/issuer |
| G6 Provenance | OCI digest + repo scope | GH attestation verify exit 0 | Subject/source/builder fields |
| G7 Promotion | All prior gates | Approver cho phép promotion | Approval/change ID |
| G8 Deploy | Digest, PSS manifest | Pod Ready trên cluster lab | Desired ref + Pod UID |
| G9 Runtime | Pod status | Actual imageID đối chiếu được | ContainerID/imageID |
| G10 Cleanup | Lab inventory | Runner/temp resources được dọn | Cleanup report |

Một gate FAIL không được “bù” bằng gate khác. Ví dụ Trivy scan PASS không thể bù signature identity FAIL; provenance PASS không thể bù image digest khác với Pod đang chạy.

## 31. Bộ negative tests cần giữ trong CI

| Test ID | Thay đổi kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| SIGN-N-01 | Verify digest bằng sai certificate identity | Cosign deny |
| SIGN-N-02 | Verify với sai OIDC issuer | Cosign deny |
| SIGN-N-03 | Verify candidate digest chưa ký | No valid signature |
| PROV-N-01 | Verify provenance từ repository khác | GH attestation policy deny |
| PROV-N-02 | Subject digest khác image digest | Reject subject mismatch |
| PROV-N-03 | Source revision không thuộc approved ref | Reject theo provenance policy |
| BUILD-N-01 | Base image chỉ có mutable tag | Build/release gate fail |
| BUILD-N-02 | Workflow từ fork/untrusted PR cố push/sign | Permissions/policy deny |
| SCAN-N-01 | Finding vượt severity threshold | Pipeline fail |
| DEPLOY-N-01 | Manifest dùng tag thay digest | Admission/CI policy deny |
| DEPLOY-N-02 | Image thiếu signature/provenance | Admission deny nếu control được triển khai |
| DEPLOY-N-03 | Actual imageID không khớp expected mapping | Drift alert/reconciliation |

Negative tests phải xác nhận **đúng reason**. Nếu test sai signer nhưng registry unreachable, test không chứng minh signer policy hoạt động. Nếu test sai source nhưng GH CLI thiếu quyền đọc attestation, kết quả INCONCLUSIVE.

## 32. Promotion gate trong thực tế

Có thể mô hình hóa điều kiện promotion:

```text
PROMOTE =
  source_is_approved
  AND builder_identity_is_trusted
  AND base_image_is_pinned
  AND scan_policy_passed
  AND sbom_is_bound_to_digest
  AND signature_valid_for_digest
  AND signer_identity_and_issuer_match
  AND provenance_subject_matches_digest
  AND provenance_source_and_builder_match
  AND approval_is_valid
```

Nếu một điều kiện không áp dụng, phải có lý do và policy owner chấp nhận; không tự bỏ điều kiện bằng biến môi trường hoặc workflow input không được kiểm soát. CI should fail closed cho production promotion khi identity/provenance không xác minh được.

## 33. Bài tập mở rộng

1. **Thay đổi source có review:** sửa marker HTML, commit mới, build digest mới và chứng minh digest cũ không đổi.
2. **Sai signer:** dùng identity sai trong `cosign verify`, lưu lỗi và phân loại FAIL đúng nguyên nhân.
3. **Sai source:** kiểm provenance của một repository khác và xác nhận policy không cho promotion.
4. **Sai subject:** tạo một candidate chưa ký trong package lab và xác nhận verification từ chối.
5. **Base image drift:** đổi base digest đã duyệt, build lại và so SBOM/finding/digest.
6. **Runtime mapping:** deploy digest đã xác minh, lưu Pod UID/containerID/imageID, sau đó thay release và quan sát UID mới.
7. **Trust policy review:** mô tả tác động nếu allowlist identity dùng regex quá rộng; đề xuất policy chính xác.
8. **Incident drill:** giả định workflow signing bị chiếm, lập danh sách digest/Pod cần rà soát và owner chịu trách nhiệm.

Không chạy exploit hoặc cố chiếm runner/registry. Các bài tập dùng artifact tổng hợp và kiểm tra policy bằng negative cases an toàn.


## 34. Runbook end-to-end cho một lần phát hành

Thực hiện tuần tự và lưu evidence sau mỗi gate. Nếu gate fail, dừng promotion và tạo remediation ticket; không nhảy tới deploy.

| Bước | Hành động | Expected output | Quyết định |
| --- | --- | --- | --- |
| 0. Preflight | Kiểm repository, branch, runner, tool versions, base digest | Context/revision/tool versions xác định | BLOCK nếu source/runner không đáng tin |
| 1. Source | Review Dockerfile, .dockerignore, source và commit | Commit SHA đã review | BLOCK nếu có secret hoặc unreviewed change |
| 2. Build | Buildx build/push candidate | OCI digest không rỗng | BLOCK nếu base không pin hoặc push sai package |
| 3. Scan | Trivy scan đúng digest | Findings theo threshold và DB timestamp | BLOCK khi policy fail |
| 4. SBOM | Syft CycloneDX đúng digest | SBOM file có hash | BLOCK nếu SBOM thiếu/subject sai |
| 5. Sign | Cosign keyless sign digest | Signature reference | BLOCK nếu OIDC/signing fail |
| 6. Verify identity | Exact certificate identity + issuer | Cosign verify exit 0 | BLOCK nếu identity/issuer mismatch |
| 7. Attest | GitHub build provenance cho digest | Attestation có subject digest | BLOCK nếu attestation không tạo |
| 8. Verify provenance | GH CLI verify với repo/predicate scope | Signature/provenance valid | BLOCK nếu source/builder/subject sai |
| 9. Approve | Release/risk authority duyệt candidate | Approval/change ID | BLOCK nếu thiếu approval |
| 10. Deploy | Manifest pin digest trong cluster lab | Pod Ready | BLOCK nếu admission/pull/rollout fail |
| 11. Runtime compare | So desired ref với Pod imageID | Digest mapping đúng | BLOCK nếu mismatch chưa giải thích |
| 12. Close | Thu evidence, cleanup lab | Report, hashes, resource inventory | CLOSE khi retention/owner rõ |

### 34.1. Ví dụ trạng thái một release

```text
SOURCE_REVIEW: PASS
BUILD_DIGEST: sha256:<observed-digest>
TRIVY_SCAN: PASS
SBOM: PASS
COSIGN_SIGNATURE: PASS
COSIGN_IDENTITY: PASS
OIDC_ISSUER: PASS
GITHUB_PROVENANCE: PASS
PROVENANCE_SUBJECT: PASS
SOURCE_REVISION: PASS
PROMOTION_APPROVAL: PENDING
KUBERNETES_DEPLOYMENT: NOT_RUN
RUNTIME_IMAGEID_MATCH: NOT_RUN
FINAL_DECISION: BLOCKED_PENDING_APPROVAL_AND_RUNTIME_VALIDATION
```

Đây là ví dụ trạng thái minh họa, không phải kết quả của một workflow đã chạy. Không điền PASS cho bước chỉ được mô tả trong tài liệu.

## 35. Mẫu release verification report

Dùng mẫu sau trong ticket/release record. Thay placeholder bằng kết quả thật, **không ghi token hoặc private key**:

```yaml
release_record:
  release_id: SIGNING-LAB-EXAMPLE
  repository: OWNER/REPOSITORY
  source_commit: REPLACE_WITH_REVIEWED_COMMIT_SHA
  source_ref: refs/heads/main
  workflow_path: .github/workflows/sign-image.yml
  workflow_run_id: REPLACE_WITH_RUN_ID

artifact:
  image: ghcr.io/OWNER/REPOSITORY
  digest: sha256:REPLACE_WITH_BUILD_DIGEST
  platform: linux/amd64
  base_image_digest: sha256:REPLACE_WITH_APPROVED_BASE_DIGEST

sbom:
  format: cyclonedx-json
  file: sbom.cdx.json
  sha256: REPLACE_WITH_FILE_HASH

vulnerability_scan:
  scanner: trivy
  scanner_version: REPLACE_WITH_VERSION
  database_timestamp: REPLACE_WITH_TIMESTAMP
  severity_gate: HIGH,CRITICAL
  result: NOT_RUN

signature:
  tool: cosign
  identity: https://github.com/OWNER/REPOSITORY/.github/workflows/sign-image.yml@refs/heads/main
  oidc_issuer: https://token.actions.githubusercontent.com
  digest_verified: false
  result: NOT_RUN

provenance:
  predicate_type: https://slsa.dev/provenance/v1
  subject_digest_matches: false
  source_repository_verified: false
  source_revision_verified: false
  builder_identity_verified: false
  result: NOT_RUN

deployment:
  cluster_id: LAB_CLUSTER_ID
  namespace: signing-lab
  deployment: signed-image-lab
  pod_uid: NOT_RUN
  container_id: NOT_RUN
  actual_image_id: NOT_RUN

approval:
  approver_role: RELEASE_RISK_AUTHORITY
  change_id: CHANGE_REFERENCE
  decision: PENDING
  approved_at_utc: NOT_SET

verification:
  verifier_version: REPLACE_WITH_VERSION
  policy_revision: REPLACE_WITH_POLICY_REVISION
  collected_at_utc: REPLACE_WITH_TIMESTAMP
  evidence_location: RESTRICTED_EVIDENCE_REFERENCE
  residual_risks: []
```

Mẫu không phải chứng nhận chữ ký hoặc provenance. `digest_verified: false` và `NOT_RUN` là giá trị khởi tạo; chỉ thay khi có output/evidence thật. Không đưa OIDC JWT, GH token, registry password, private key hoặc raw .env vào report.

## 36. Cleanup và retention sau lab

### 36.1. Kubernetes

Chỉ xóa resource thuộc namespace lab do bạn tạo, sau khi đã thu evidence và xác nhận owner:

```bash
kubectl config current-context
kubectl -n signing-lab get deployments,pods -o wide

kubectl -n signing-lab delete deployment \
  signed-image-lab --ignore-not-found

kubectl -n signing-lab get deployments,pods
```

Chỉ khi namespace do bạn tạo và không có tài nguyên khác:

```bash
# Chỉ thực hiện sau owner check và evidence retention:
# kubectl delete namespace signing-lab
```

Không chạy `kubectl delete pods --all`, không xóa namespace shared và không xóa Secret/volume của người khác.

### 36.2. Docker và runner

- Dừng mọi container local test do chính bạn tạo.
- Không dùng `docker system prune` trên Docker host dùng chung.
- Ephemeral CI runner cần được platform terminate/clean theo lifecycle; không giữ workspace/cache chứa token hoặc artifacts ngoài policy.
- Xóa file tạm có chứa raw outputs sau khi evidence đã chuyển vào restricted store.
- Xác minh GitHub Actions artifacts/retention và registry package retention theo policy; không xóa signature/provenance cần cho audit.
- Candidate image có thể được giữ theo retention lab để negative tests; gắn owner và expiry.

### 36.3. Điều gì cần giữ lại?

Giữ release record, digest, SBOM, scan summary, signature/provenance verification results, policy version, approvals và cleanup status theo retention. Signature/provenance có thể cần tồn tại lâu hơn tag release; phối hợp registry garbage collection và audit retention.

## 37. Checklist hoàn tất lab

### Source và build

- [ ] Source commit thuộc repository và ref được review.
- [ ] Workflow file có review/branch protection; trigger không cấp quyền cho untrusted fork.
- [ ] Base image được pin bằng digest đã xác minh.
- [ ] Build runner được quản lý, ephemeral/clean và không có production credentials.
- [ ] Image digest lấy từ build output/registry, không gõ thủ công.

### SBOM và vulnerability

- [ ] Trivy scan chạy trên đúng digest; version/database timestamp được lưu.
- [ ] Severity gate/exception được xác định trước và có owner.
- [ ] Syft SBOM được tạo cho đúng digest, file có hash và retention.
- [ ] Không nhầm exit code 0 với “không có vulnerability”.

### Signature và provenance

- [ ] Cosign ký **digest**, không chỉ ký tag.
- [ ] Workflow có `id-token: write` đúng job; không lưu long-lived private key.
- [ ] Certificate identity khớp workflow/repository/ref được allowlist.
- [ ] OIDC issuer khớp issuer đã duyệt.
- [ ] GitHub attestation subject digest trùng image digest.
- [ ] Source repository, commit SHA, builder/workflow và materials được review.
- [ ] Negative test sai signer/provenance bị từ chối đúng lý do.
- [ ] Không bỏ qua failure do registry/issuer outage bằng cách nới trust policy.

### Deployment và evidence

- [ ] Deployment dùng image reference `repository@sha256:...`.
- [ ] Namespace lab áp PSS Restricted và workload non-root/least privilege.
- [ ] Actual Pod UID/containerID/imageID được ghi và đối chiếu.
- [ ] Không tạo public Service/Ingress/NodePort cho lab.
- [ ] Release report không chứa credentials/token/private key.
- [ ] Approval và exception có authority/scope/expiry.
- [ ] Cleanup đúng tài nguyên sở hữu; evidence giữ theo retention.
- [ ] Mọi NOT_RUN/INCONCLUSIVE vẫn được ghi rõ, không tự đổi PASS.


## 38. Câu hỏi tự kiểm tra

1. Vì sao image tag không đủ làm định danh artifact trong release policy?
2. Digest xác nhận điều gì và không xác nhận điều gì?
3. Phân biệt image signature, SBOM, vulnerability scan và build provenance.
4. Keyless signing dùng OIDC token để làm gì? Fulcio và Rekor giữ vai trò gì?
5. Vì sao phải pin cả OIDC issuer và certificate identity?
6. Tác giả commit có luôn là signer hoặc builder identity không?
7. Provenance subject digest khác image digest thì quyết định ra sao?
8. Vì sao scan local rồi rebuild/push có thể khiến report scan không còn gắn với artifact phát hành?
9. Buildx provenance và GitHub artifact attestation có giống nhau không?
10. Vì sao signature hợp lệ không chứng minh image không có CVE?
11. Vì sao `id-token: write` chỉ nên cấp cho job phát hành đã review?
12. Workflow từ fork có thể được cấp quyền ký image trong pipeline mẫu không?
13. Tại sao deployment nên pin digest?
14. Pod imageID có luôn cùng format/digest với image index không?
15. Vì sao một verifier khác môi trường CI cần đọc lại provenance?
16. Khi registry timeout, test verification nên ghi PASS hay INCONCLUSIVE?
17. Nếu sai certificate identity nhưng chữ ký toán học hợp lệ, image có được promotion không?
18. Nếu scan PASS nhưng provenance FAIL, release gate có được mở không?
19. Khi signing workflow bị compromise, tại sao xóa tag không đủ?
20. Những evidence nào cần giữ để audit lại một image sau vài tháng?

**Đáp án định hướng:** (1) tag mutable; (2) định danh nội dung, không định danh publisher; (3) signature = signer/digest, SBOM = component inventory, scan = findings theo database, provenance = source/builder/invocation; (4) token chứng minh workflow identity cho certificate ngắn hạn, Fulcio cấp certificate, Rekor transparency; (5) chặn issuer/subject không được phép; (6) không; (7) reject; (8) digest có thể thay đổi; (9) không, schema/signer/storage khác; (10) signer có thể ký code vulnerable; (11) giảm OIDC abuse; (12) không; (13) loại ambiguity của tag; (14) không, multi-platform resolution; (15) tách producer và consumer trust; (16) INCONCLUSIVE; (17) không; (18) không; (19) digest/Pod/attestation còn tồn tại; (20) digest, signature, identity, provenance, SBOM, scan, workflow/source, approval và runtime mapping.

## 39. Tài liệu tham khảo chính thức

Đối chiếu tài liệu theo phiên bản tool/platform đang triển khai:

- [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/) — ký và xác minh container image, keyless signing.
- [Sigstore keyless signing overview](https://docs.sigstore.dev/cosign/signing/overview/) — certificate identity và OIDC flow.
- [Sigstore Fulcio](https://docs.sigstore.dev/certificate_authority/overview/) — certificate authority cho keyless signing.
- [Sigstore Rekor](https://docs.sigstore.dev/logging/overview/) — transparency log.
- [GitHub: Using artifact attestations](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations) — tạo/xác minh attestations.
- [GitHub: Secure use reference](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — permissions, OIDC, runner và workflow hardening.
- [GitHub CLI attestation commands](https://cli.github.com/manual/gh_attestation_verify) — xác minh GitHub artifact attestations.
- [Docker Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/) — provenance/SBOM/build outputs.
- [Syft documentation](https://oss.anchore.com/docs/) — tạo SBOM.
- [Trivy documentation](https://trivy.dev/latest/docs/) — image vulnerability scanning.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest, image index, digest và config.
- [SLSA provenance specification](https://slsa.dev/spec/v1.0/provenance) — build provenance model.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — image references và pull behavior.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout và desired state.
- [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, seccomp, capabilities và privilege escalation.
- [Kyverno verifyImages](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/) — ví dụ admission verification cho image signatures/attestations.

**Giới hạn:** các lệnh và workflow trong bài là template cần đối chiếu version/permission/registry thực tế; action tags là minh họa, production cần pin full commit SHA. GitHub OIDC identity và attestation output phụ thuộc trigger/workflow/reusable workflow. Kubernetes imageID có thể biểu diễn platform manifest khác index digest. Các lab **chưa được thực thi** trên runner/registry/cluster thật; bước Content QA và kiểm thử thực tế thuộc giai đoạn tiếp theo.

## 40. Ghi nhớ

**Ký image chỉ tạo được trust khi chữ ký gắn với đúng digest và verifier xác nhận đúng danh tính signer; provenance chỉ có ý nghĩa khi subject digest, source commit và builder/workflow đều khớp policy.** SBOM và vulnerability scan cung cấp góc nhìn về thành phần/rủi ro, nhưng không thay signature hay provenance. Chuỗi kiểm chứng phải đi từ source được review, builder tin cậy, base image pin, candidate digest, scan/SBOM, Cosign keyless identity, GitHub build attestation đến deployment digest và actual runtime imageID. Khi bất kỳ bằng chứng nào thiếu hoặc sai, dừng promotion và phân loại rõ FAIL/INCONCLUSIVE/NOT_RUN. Chỉ cho phép triển khai sau khi tất cả control gates và approval bắt buộc đạt; sau đó lưu evidence, giám sát runtime và duy trì quy trình thu hồi trust khi workflow/signer bị compromise.
