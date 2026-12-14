# Attestation và bằng chứng nguồn gốc bản build

Một container image có thể vượt qua kiểm tra lỗ hổng nhưng vẫn không phải là artifact do pipeline mà tổ chức tin cậy tạo ra. Chẳng hạn, kẻ tấn công có thể đẩy image khác lên cùng một tag, thay đổi dependency ngay trước khi build hoặc giả mạo một file JSON nói rằng image được tạo từ nhánh `main`. Người vận hành cần trả lời được các câu hỏi: **Image chính xác nào được tạo? Ai hoặc hệ thống nào tạo ra nó? Từ mã nguồn và đầu vào nào? Bằng quy trình nào? Bằng chứng đó có thể kiểm tra và có đáng tin không?**

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, an toàn container được theo dõi suốt vòng đời build, phân phối và chạy workload: từ thiết kế image, quét lỗ hổng, SBOM, registry, secrets đến kiểm soát đặc quyền Linux, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài thuộc chương **Xác thực image** này tập trung vào **attestation** (bản xác nhận có cấu trúc) và **build provenance** (bằng chứng nguồn gốc bản build), hai nền tảng để kiểm tra tính toàn vẹn của chuỗi cung ứng phần mềm.

**Ý tưởng chính:** Provenance ghi lại những khẳng định về quá trình tạo artifact; chữ ký và danh tính đáng tin giúp xác thực nguồn đưa ra khẳng định; policy quyết định **có chấp nhận đúng image theo digest để triển khai hay không**. Ba lớp này cần được kiểm tra riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt image digest, signature, attestation, provenance, SBOM và báo cáo quét lỗ hổng.
2. Giải thích mô hình in-toto Statement, SLSA Provenance, DSSE envelope và danh tính của builder.
3. Tạo và quan sát provenance/SBOM bằng Docker Buildx, đồng thời nhận biết giới hạn khi lưu vào image store hoặc registry.
4. Xác minh chữ ký/attestation và các thuộc tính policy: digest, danh tính builder, source commit, workflow, thời hạn và nguồn tin cậy.
5. Thiết lập quy trình từ build → phát hành bằng chứng → kiểm tra → chấp thuận → admission, có cơ chế từ chối khi thiếu bằng chứng.
6. Thực hiện lab kiểm tra một Statement minh họa, thử nghiệm phát hiện thay đổi digest và hiểu vì sao kiểm tra JSON chưa phải xác minh bằng chứng mật mã.

## 1. Phân biệt các loại bằng chứng

| Khái niệm | Trả lời câu hỏi | Phạm vi và giới hạn |
| --- | --- | --- |
| **OCI digest** | “Chính xác byte manifest/image index nào đang được tham chiếu?” | Cố định nội dung theo hash; không cho biết ai build hoặc image có an toàn hay không. |
| **Chữ ký image** | “Chủ thể nào đã ký tham chiếu digest này?” | Cần xác minh khóa/chứng thư, trust root và danh tính ký; chữ ký hợp lệ không đồng nghĩa mã nguồn sạch. |
| **Attestation** | “Ai khẳng định điều gì về artifact cụ thể?” | Statement chứa subject và predicate; có thể được ký, nhưng nội dung có thể sai nếu người tạo không đáng tin. |
| **Build provenance** | “Image được tạo từ đâu, bằng builder và đầu vào nào?” | Một loại attestation mô tả quy trình build, không thay thế kiểm thử và quét bảo mật. |
| **SBOM** | “Thành phần/phụ thuộc nào có trong artifact?” | Hữu ích để đánh giá CVE/license; không tự chứng minh quy trình build đáng tin. |
| **Vulnerability scan report** | “Scanner tìm thấy rủi ro nào ở thời điểm quét?” | Phụ thuộc phạm vi, phiên bản scanner và cơ sở dữ liệu; không đồng nghĩa chứng minh nguồn gốc. |
| **Approval/exception record** | “Theo chính sách nào, ai cho phép phát hành digest này?” | Cần ACL, audit và hiệu lực; không được dựa vào một file tự khai báo có thể sửa tùy ý. |

Ví dụ image `registry.example.com/team/payments:1.4.2` là **tag** có thể thay đổi. Image `registry.example.com/team/payments@sha256:<64-ký-tự-hex>` định danh **digest** của một manifest hoặc index cụ thể. Nếu ký/duyệt theo digest A nhưng triển khai tag đã chuyển sang digest B, bằng chứng cho A không đủ bảo vệ B.

Đối với image đa kiến trúc, cần phân biệt **digest của OCI image index** và **digest manifest cho từng platform** như `linux/amd64` hoặc `linux/arm64`. Chính sách có thể yêu cầu kiểm tra index và/hoặc từng manifest theo loại bằng chứng mà builder tạo ra; không được tự giả định chúng là cùng một digest.

## 2. Mô hình một build provenance có thể xác minh

Một quy trình phát hành có bằng chứng thường gồm các chủ thể:

```mermaid
flowchart LR
    A["Source repository + commit"] --> B["CI / builder tin cậy"]
    C["Base image + dependencies"] --> B
    B --> D["Image và OCI digest"]
    B --> E["Provenance: subject + buildDefinition + runDetails"]
    B --> F["SBOM / scan result"]
    E --> G["Ký / ghi attestation"]
    D --> G
    G --> H["Registry / evidence store"]
    D --> H
    H --> I["Verifier: crypto + identity + policy"]
    F --> I
    I --> J{"Đủ điều kiện?"}
    J -- "Có" --> K["Promote / Admission / Deploy theo digest"]
    J -- "Không / lỗi" --> L["Block và điều tra"]
```

Một bản provenance nên có khả năng liên kết các thông tin sau:

| Thành phần | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| **Subject** | Artifact được mô tả, thường là tên và digest | Khớp đúng image/manifest/index đang chuẩn bị sử dụng |
| **Source revision** | Repository và commit hoặc tài liệu đầu vào | Đúng nguồn/nhánh hoặc commit được phép, tránh tag chuyển hướng |
| **Builder identity** | Nền tảng/hệ thống đã thực hiện build | Thuộc tập builder được tổ chức tin cậy |
| **Build type & parameters** | Loại quy trình, tham số có thể ảnh hưởng output | Workflow được phê duyệt, không có lựa chọn đầu vào trái policy |
| **Resolved dependencies / materials** | Đầu vào mà builder ghi nhận | Đánh giá mức độ đầy đủ, nguồn và digest của dependency |
| **Invocation / timestamps** | Lượt build và thời điểm thực thi | Dùng cho audit, giới hạn hiệu lực theo chính sách |
| **Signer/issuer hoặc khóa xác minh** | Danh tính đứng sau attestation có chữ ký | Kiểm tra đường tin cậy và quyền phát hành cho subject |

**Cảnh báo:** Commit trong một file provenance có thể chỉ là giá trị do người dùng nhập. Vì vậy cần hỏi **ai tạo bằng chứng, trong môi trường nào, nó có chống sửa đổi không**. Một build script tự tạo JSON rồi tự ký bằng khóa bất kỳ không tương đương provenance do nền tảng CI được kiểm soát sinh và ký.

## 3. in-toto Statement, SLSA provenance và DSSE

### 3.1 Statement là khung chứa một lời khẳng định

in-toto Statement v1 gồm các trường chính:

- `_type`: loại Statement, thường là `https://in-toto.io/Statement/v1`.
- `subject`: một hoặc nhiều artifact được mô tả bằng tên/digest.
- `predicateType`: chỉ ra loại thông tin được khẳng định, ví dụ `https://slsa.dev/provenance/v1`.
- `predicate`: nội dung dành riêng cho kiểu attestation.

Ví dụ **minh họa cấu trúc**, không phải bằng chứng thật hay đã ký:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/payments",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/container-v1",
      "externalParameters": {
        "source": "https://github.com/example-org/payments",
        "ref": "refs/heads/main"
      },
      "internalParameters": {},
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/payments",
          "digest": {
            "gitCommit": "1111111111111111111111111111111111111111"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/protected"
      },
      "metadata": {
        "invocationId": "build-8241"
      }
    }
  }
}
```

Trong SLSA Provenance v1, `buildDefinition` mô tả cách gọi build và các input, còn `runDetails` mô tả việc thực thi cụ thể cùng builder. Ví dụ trên dùng URL và giá trị giả, cố ý tối giản; các trường provenance do BuildKit hay nền tảng CI thật phát ra có thể khác về mức độ chi tiết và metadata mở rộng.

### 3.2 Chữ ký và DSSE bảo vệ điều gì?

Một Statement **chỉ là dữ liệu** nếu nó được lưu ở dạng JSON chưa ký. Để làm bằng chứng có thể kiểm tra tính xác thực, một phương án phổ biến là ký attestation theo chuẩn **DSSE (Dead Simple Signing Envelope)**. Envelope mang loại payload, payload được mã hóa và các chữ ký. Ký theo DSSE giúp ràng buộc cả loại dữ liệu và payload được ký, tránh một số cách diễn giải sai kiểu thông điệp.

```mermaid
flowchart TD
    A["in-toto Statement (subject, predicate)"] --> B["DSSE: payloadType + payload"]
    B --> C["Signature bằng key hoặc danh tính workload"]
    C --> D["Registry / OCI referrer hoặc evidence store"]
    D --> E["Xác minh chữ ký + khóa/chứng thư"]
    E --> F["Kiểm tra subject + predicate + builder + policy"]
```

Ở mô hình keyless Sigstore, chủ thể ký có thể dùng chứng thư ngắn hạn gắn với danh tính OIDC, ví dụ workflow GitHub Actions. Bên kiểm chứng cần so sánh **certificate identity** và **OIDC issuer** với giá trị cụ thể đã cho phép, dùng trust root phù hợp và kiểm tra bằng chứng thời gian/nhật ký minh bạch khi policy yêu cầu. “Chữ ký hợp lệ” mà không kiểm tra signer là kiểm tra **chưa đủ**.

**Không phải mọi attestation Buildx tạo ra đều đã được ký.** BuildKit có thể đưa provenance/SBOM vào OCI image metadata, nhưng bản thân dữ liệu được lưu trong registry chưa mặc nhiên có chữ ký của danh tính CI đáng tin. Muốn có bảo đảm mật mã, cần thêm cơ chế ký hoặc nguồn provenance đã chứng thực, rồi kiểm tra bằng tool/policy tương ứng.

### 3.3 Phân biệt tính xác thực và tính đúng đắn

Có ba câu hỏi cần trả lời lần lượt:

1. **Integrity/authenticity:** Bằng chứng và subject có bị sửa không? Chữ ký có hợp lệ theo trust root? Người ký có được nhận diện?
2. **Provenance semantics:** Bằng chứng nói image được tạo từ source/builder/workflow nào? Những trường nào là do builder quan sát, trường nào do người gọi tự khai báo?
3. **Policy compliance:** Builder, commit, đường build, thời điểm, SBOM, kết quả scan và approval có đáp ứng yêu cầu triển khai không?

Attestation có chữ ký **không** chứng minh pipeline không bị xâm nhập và **không** chứng minh code an toàn. Nó làm tăng khả năng truy vết và kiểm soát khi **builder, hệ thống quản lý khóa và chính sách xác minh** thực sự đáng tin.

## 4. SLSA và cấp độ tin cậy của provenance

SLSA (Supply-chain Levels for Software Artifacts) cung cấp cách mô tả và nâng dần bảo đảm an toàn chuỗi cung ứng. Với **Build Track**, yêu cầu tăng theo mức: có provenance, provenance được bảo vệ/chứng thực bởi nền tảng build, rồi nền tảng build được gia cố để chống can thiệp trong quá trình thực thi. Mức yêu cầu cụ thể phải đối chiếu phiên bản tiêu chuẩn đang áp dụng.

| Tư duy đánh giá | Câu hỏi |
| --- | --- |
| **Có bằng chứng không?** | Artifact và statement có tồn tại, có subject digest và schema phù hợp? |
| **Bằng chứng có thể được tin không?** | Builder có đáng tin? Có cơ chế xác thực nguồn phát hành và chống sửa đổi? |
| **Builder có được cách ly/bảo vệ không?** | Có ngăn người gọi build giả mạo thông tin, đọc/ghi job khác hoặc thay đổi bước build đã xét duyệt? |
| **Đầu vào có được kiểm soát không?** | Source revision và base image/dependency được pin và/hoặc ghi nhận theo chính sách? |
| **Có verifier thực thi policy không?** | Khi sai digest, sai issuer, thiếu attestation hoặc không đạt gate, deployment có bị chặn không? |

Đừng gắn nhãn “đạt SLSA L3” chỉ vì build có `--provenance=mode=max` hoặc đã chạy `cosign sign`. Một cấp SLSA là **tập yêu cầu đối với quy trình và nền tảng**, không phải một flag hay file đơn lẻ.

## 5. BuildKit/Buildx tạo provenance cho image

Docker Buildx có hỗ trợ build attestations, gồm **provenance** và **SBOM**. Trong nhiều cấu hình Buildx hiện đại, provenance tối thiểu (`mode=min`) được sinh mặc định; vẫn nên chỉ định rõ option để pipeline và người review thấy được ý định.

### 5.1 Ví dụ build và đẩy image

Giả sử CI có quyền push tới một repository registry riêng, source đã được review và runner sử dụng Buildx:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
WORKDIR /app
RUN printf '%s\n' 'Attested image lab' > /app/message.txt
USER 65534:65534
CMD ["cat", "/app/message.txt"]
```

Lệnh build minh họa:

```bash
# Thay bằng repository bạn kiểm soát và đã docker login.
IMAGE_TAG="registry.example.com/team/attestation-demo:build-8241"

docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE_TAG" \
  --push .
```

Đây là build một platform để đơn giản hóa lab. Với `--platform linux/amd64,linux/arm64`, cần xem cả image index và dữ liệu cho từng platform; không được gắn provenance của manifest này cho manifest khác.

**Tại sao dùng `--push`?** Attestation Buildx được gắn với image/index trong registry theo định dạng mà exporter hỗ trợ. `--load` vào **classic Docker image store** có thể không giữ được attestation vì image store cổ điển không hỗ trợ image index kiểu này. Có thể dùng image store dựa trên containerd hoặc builder/exporter phù hợp. Nếu không thấy provenance ở `docker image inspect` sau `--load`, chưa thể kết luận builder không tạo provenance; phải kiểm tra cách lưu/export.

### 5.2 Đọc provenance từ registry

```bash
docker buildx imagetools inspect "$IMAGE_TAG"

# Với Buildx có hỗ trợ template .Provenance:
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .Provenance.SLSA}}'

# Có thể quan sát SBOM nếu builder đã xuất attestation đó.
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .SBOM}}'
```

Output phải được đọc trên đúng image đã push. Nếu thấy `null` hoặc trường provenance không có, cần kiểm tra phiên bản Buildx, driver, image store, exporter, quyền registry và việc registry có giữ image index/attestation hay không. Với multi-platform, API format có thể yêu cầu chọn platform cụ thể. Đừng sửa bằng cách giả lập JSON từ tag rồi công bố là provenance đã được xác minh.

Có thể resolve digest từ registry bằng công cụ như `crane`:

```bash
# Cần cài crane từ go-containerregistry và đăng nhập registry phù hợp.
IMAGE_DIGEST="$(crane digest "$IMAGE_TAG")"
printf 'Image digest: %s\n' "$IMAGE_DIGEST"

# Từ đây sử dụng digest, tránh phụ thuộc tag có thể đổi.
IMAGE_REF="${IMAGE_TAG%:*}@$IMAGE_DIGEST"
printf 'Pinned image: %s\n' "$IMAGE_REF"
```

Ví dụ dùng repo/tag không chứa dấu hai chấm trong tên repository hoặc port; nếu registry dùng port, nên tách biến `IMAGE_REPO` và `IMAGE_TAG` rõ ràng thay vì cắt chuỗi thủ công. Ở production, định danh cần **được ghi lại từ kết quả build/push đáng tin**, kiểm tra đúng repo, tag và digest trước khi phê duyệt.

### 5.3 Chọn `mode=min` hay `mode=max`

| Chế độ | Công dụng | Rủi ro / cân nhắc |
| --- | --- | --- |
| `mode=min` | Metadata tối thiểu: frontend, thời điểm, platform, nguồn và materials mà builder có thể ghi nhận | Có thể không đủ chi tiết cho policy phức tạp |
| `mode=max` | Metadata build chi tiết hơn, có thể bao gồm tham số build và nội dung Dockerfile | Có nguy cơ bộc lộ thông tin nội bộ hoặc **giá trị ARG** nếu dùng sai; phải rà soát kỹ trước khi phát hành |
| `--provenance=false` | Tắt provenance | Làm mất bằng chứng cần thiết; không dùng để lách policy |

**Không truyền secret qua `ARG` hoặc `ENV`.** Với BuildKit hãy dùng `RUN --mount=type=secret` hoặc `type=ssh`; việc chọn `mode=min` không biến `ARG` thành kênh secret an toàn. Nên coi metadata provenance cũng là một artifact cần phân loại, giới hạn quyền đọc khi có thông tin build nội bộ.

### 5.4 Build metadata khác với attestation có chữ ký

Buildx hỗ trợ `--metadata-file` để ghi metadata kết quả build, trong đó có thể có trường `containerimage.digest`. File metadata này hữu ích để đưa digest vào bước tiếp theo của CI:

```bash
docker buildx build \
  --provenance=mode=min \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

# Nếu có jq, lấy digest dưới key do Buildx cung cấp:
IMAGE_DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test "$IMAGE_DIGEST" != "null" && test -n "$IMAGE_DIGEST"
```

**Chú ý:** `build-metadata.json` là output cục bộ của bước build và có thể bị sửa nếu runner không tin cậy. Nó **không tự là chứng thư có chữ ký**. Trước deploy vẫn phải resolve và xác minh provenance/attestation cho đúng digest từ nguồn tin cậy.

## 6. Xác thực attestation bằng Cosign

### 6.1 Những điều phải có trước khi verify

Giả sử tổ chức đã có pipeline **thực sự ký attestation in-toto** cho image bằng Cosign, lưu bằng chứng trong registry hỗ trợ và công bố danh tính signer đáng tin. Lệnh xác minh keyless minh họa:

```bash
# IMAGE_REF ở dạng registry.example.com/team/app@sha256:<digest-thật>.
cosign verify-attestation \
  --type slsaprovenance1 \
  --certificate-identity \
    "https://github.com/example-org/app/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

Lệnh này **chỉ phù hợp khi đã tồn tại attestation do signer tin cậy ký**, định dạng/phiên bản được Cosign hiện tại hỗ trợ và identity đúng với chứng thư thực tế. **BuildKit `--provenance=true` một mình không bảo đảm lệnh Cosign trên thành công**, vì metadata không đồng nghĩa một attestation đã được ký theo cơ chế Sigstore. Kiểm tra tài liệu CLI của phiên bản Cosign mà tổ chức sử dụng; tên type/flag có thể thay đổi giữa các phiên bản.

Với cơ chế ký bằng public/private key do tổ chức quản lý, cú pháp minh họa:

```bash
cosign verify-attestation \
  --key /secure/trust/cosign.pub \
  --type slsaprovenance1 \
  "$IMAGE_REF"
```

Public key **chỉ hữu ích nếu đến từ nguồn tin cậy và được pin/kiểm soát**; lấy public key từ cùng một nguồn không đáng tin với artifact rồi verify sẽ không tạo ra sự bảo đảm mong muốn.

### 6.2 Không dừng ở exit code của chữ ký

Sau khi Cosign xác minh chữ ký và xác định người ký, phải **kiểm tra nội dung Statement đã được xác thực**:

- `subject.digest.sha256` khớp digest image đang phát hành; nếu multi-platform, đánh giá subject manifest/index đúng cách.
- `predicateType` đúng loại `SLSA provenance` mà policy chấp nhận.
- `predicate.runDetails.builder.id` là builder nằm trong allowlist; danh tính signer không thay cho builder ID.
- `buildDefinition.externalParameters` và `resolvedDependencies` (hoặc các trường tương ứng) phản ánh source/commit/workflow được phép theo chính sách.
- Provenance và approval record còn hiệu lực tại **thời điểm quyết định deploy**; không có ngoại lệ hết hạn.
- Báo cáo SBOM, scanner, chữ ký image và provenance đều tham chiếu **đúng subject**; không so sánh tài liệu của digest A với image digest B.

Không nên dùng một lệnh tìm chuỗi `grep "main"` trong JSON làm policy bảo mật. Hãy giải mã/và parse JSON theo schema, kiểm tra trường chính xác, kiểm soát nguồn tin cậy và chặn khi thiếu trường.

## 7. Lab A — Kiểm tra nội dung provenance với dữ liệu giả

Lab này chạy **cục bộ**, không cần registry hay credential. Công cụ: Bash, `jq`. Nó giúp hiểu `subject` và `predicate` cùng một policy đơn giản. **Đây là phép kiểm tra nội dung JSON, chưa xác minh chữ ký, danh tính hoặc tính thật của bằng chứng**.

### Bước 1 — Chuẩn bị dữ liệu trong thư mục riêng

```bash
mkdir -p provenance-lab
cd provenance-lab

cat > statement.json <<'EOF'
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [{
    "name": "registry.example.com/team/app",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  }],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/container-v1",
      "externalParameters": {
        "source": "https://github.com/example-org/app",
        "ref": "refs/heads/main"
      },
      "resolvedDependencies": [{
        "uri": "git+https://github.com/example-org/app",
        "digest": { "gitCommit": "1111111111111111111111111111111111111111" }
      }]
    },
    "runDetails": {
      "builder": { "id": "https://ci.example.com/builders/protected" },
      "metadata": { "invocationId": "run-001" }
    }
  }
}
EOF

jq empty statement.json
```

`jq empty` thành công cho biết JSON hợp cú pháp; chưa nói gì về nguồn gốc.

### Bước 2 — Viết policy gate tối thiểu

```bash
EXPECTED_DIGEST="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
EXPECTED_BUILDER="https://ci.example.com/builders/protected"
EXPECTED_SOURCE="https://github.com/example-org/app"

check_statement() {
  jq -e \
    --arg digest "$EXPECTED_DIGEST" \
    --arg builder "$EXPECTED_BUILDER" \
    --arg source "$EXPECTED_SOURCE" \
    '
      ._type == "https://in-toto.io/Statement/v1"
      and .predicateType == "https://slsa.dev/provenance/v1"
      and any(.subject[]; .name == "registry.example.com/team/app"
          and .digest.sha256 == $digest)
      and .predicate.runDetails.builder.id == $builder
      and .predicate.buildDefinition.externalParameters.source == $source
      and .predicate.buildDefinition.externalParameters.ref == "refs/heads/main"
      and any(.predicate.buildDefinition.resolvedDependencies[];
          .digest.gitCommit == "1111111111111111111111111111111111111111")
    ' "$1" >/dev/null
}

if check_statement statement.json; then
  printf '%s\n' 'PASS: statement meets this demo content policy'
else
  printf '%s\n' 'FAIL: statement does not meet the demo policy' >&2
  exit 1
fi
```

Policy này minh họa các điều kiện đúng trường (không dùng `grep`). Nó **chưa kiểm tra schema đầy đủ, chữ ký, trust root, builder thực sự chạy hay digest thực sự tồn tại trong registry**.

### Bước 3 — Thử sai digest

```bash
jq '.subject[0].digest.sha256 = ("b" * 64)' \
  statement.json > wrong-digest.json

if check_statement wrong-digest.json; then
  printf '%s\n' 'FAIL: changed digest was incorrectly accepted' >&2
  exit 1
else
  printf '%s\n' 'PASS: changed digest rejected'
fi
```

**Kết quả mong đợi:** bản gốc `PASS`, bản đổi digest bị từ chối. Nếu thay `.predicate.runDetails.builder.id` bằng URL builder khác, policy cũng phải từ chối.

Thử kiểm chứng thêm điều kiện về builder:

```bash
jq '.predicate.runDetails.builder.id = "https://ci.example.com/builders/untrusted"' \
  statement.json > wrong-builder.json

if check_statement wrong-builder.json; then
  printf '%s\n' 'FAIL: untrusted builder was incorrectly accepted' >&2
  exit 1
else
  printf '%s\n' 'PASS: untrusted builder rejected'
fi
```

### Bước 4 — Tự đánh giá giới hạn

Hãy thử thay giá trị `EXPECTED_DIGEST` đồng thời sửa file JSON cùng một lúc: policy có thể lại PASS. Điều này chứng minh một file Statement **tự khai báo, không ký và không ràng buộc với artifact thực** chưa phải bằng chứng đáng tin. Trong production, bước xác thực chữ ký, signer identity/trust root và đối chiếu digest thật từ registry phải xảy ra **trước** khi policy nội dung được chấp thuận.

Khi hoàn thành, có thể xóa các file giả `statement.json`, `wrong-digest.json` và `wrong-builder.json` trong thư mục lab nếu không cần lưu. Không dùng dữ liệu giả của lab để quảng bá image thật.

## 8. Lab B — Quan sát provenance của image thật được push

Lab này cần Docker/Buildx, quyền push vào **repository registry thử nghiệm** và một registry hỗ trợ lưu trữ attestations. Môi trường có thể là GitHub Container Registry, Harbor hoặc registry tương thích; sử dụng namespace riêng, không dùng credential production.

### Bước 1 — Chuẩn bị Dockerfile lab

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN printf 'hello provenance\n' > /message.txt
USER 65534
CMD ["cat", "/message.txt"]
```

Lưu nội dung này thành `Dockerfile` trong thư mục thử nghiệm và chọn tag có thể push:

```bash
# Ví dụ: export IMAGE_TAG='ghcr.io/your-org/attestation-lab:run-001'
# Đặt đúng giá trị của registry thử nghiệm bạn có quyền push.
test -n "${IMAGE_TAG:-}"

docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE_TAG" \
  --push .

docker buildx imagetools inspect "$IMAGE_TAG"
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .Provenance.SLSA}}'
```

**Kết quả mong đợi:** image được push; lệnh inspect trả manifest/index và phần provenance nếu builder/registry lưu được. Không đưa thông tin đăng nhập registry dưới dạng literal vào Dockerfile, `ARG` hoặc câu lệnh hiển thị. Sử dụng credential store hoặc cơ chế đăng nhập CI được bảo vệ.

### Bước 2 — Pin digest và kiểm tra lại

```bash
# Cần công cụ crane được cài riêng và quyền đọc image.
DIGEST="$(crane digest "$IMAGE_TAG")"
case "$DIGEST" in
  sha256:*) printf 'Pinned digest: %s\n' "$DIGEST" ;;
  *) printf '%s\n' 'Could not resolve image digest' >&2; exit 1 ;;
esac
```

Sau đó dùng repo và digest để tạo tham chiếu bất biến, ví dụ `ghcr.io/your-org/attestation-lab@sha256:...`. Nếu tag bị đổi sau đó, **không tự thay digest đang xét duyệt**. Đối với image đa platform, đọc index và per-platform provenance theo dữ liệu thực.

### Bước 3 — Câu hỏi đánh giá thực hành

1. Provenance có xuất hiện sau `--push` không? Nó được lưu dưới dạng OCI attestation hay một dạng metadata khác?
2. `builder.id`, source và resolved dependencies ghi gì? Chúng có đủ cho policy dự kiến không?
3. Nếu đổi `mode=min` sang `mode=max`, khác biệt nào xuất hiện? Có thông tin nội bộ cần hạn chế không?
4. Nếu chỉ chạy `docker build --load` trên classic image store, bằng chứng có còn thấy bằng `docker image inspect` không? Vì sao?
5. Nếu lệnh `cosign verify-attestation` thất bại trong khi `imagetools inspect` thấy provenance, đây có phải mâu thuẫn không?

**Đáp án định hướng cho câu 5:** không mâu thuẫn; có dữ liệu provenance ở registry và có **attestation ký được bởi danh tính tin cậy** là hai yêu cầu khác nhau. Lab này chủ yếu quan sát quá trình **phát sinh và lưu** provenance; để kiểm tra **chữ ký thật**, tổ chức cần pipeline ký hoặc chứng thực provenance và policy kiểm chứng tương ứng.

## 9. Thiết kế cổng xác minh trước promotion/deploy

Một cổng xác minh nên làm theo trình tự sau:

```mermaid
flowchart TD
    A["Ứng viên từ quarantine"] --> B["Resolve tag thành OCI digest"]
    B --> C["Tải attestation và chữ ký theo digest"]
    C --> D{"Có và hợp lệ về mật mã?"}
    D -- "Không" --> X["DENY / lưu audit"]
    D -- "Có" --> E{"Signer, issuer, builder tin cậy?"}
    E -- "Không" --> X
    E -- "Có" --> F{"Subject, source, workflow, dependency, policy khớp?"}
    F -- "Không" --> X
    F -- "Có" --> G["Đối chiếu SBOM, scan, approval"]
    G --> H{"Tất cả gate đạt?"}
    H -- "Không" --> X
    H -- "Có" --> I["Promote đúng digest và xác minh đích"]
    I --> J["Admission policy cho phép deploy đúng digest"]
```

### Ma trận chính sách minh họa

| Yêu cầu | Ví dụ policy | Khi không đạt |
| --- | --- | --- |
| Artifact | `sha256` đúng index/manifest được xét duyệt | Chặn, không đổi tag để né |
| Signer | Chỉ chấp nhận workflow OIDC có identity cố định hoặc khóa được pin | Chặn khi signer không tin cậy |
| Builder | Chỉ cho phép builder ID trong allowlist đã kiểm soát | Chặn builder giả hoặc tự quản không được duyệt |
| Source | Repository/commit thuộc tổ chức, ref theo policy bảo vệ nhánh | Chặn nguồn không được phép |
| Build recipe | Workflow/buildType đúng version đã review | Chặn bước build không rõ |
| Materials | Base image/dependency đủ metadata và đáp ứng danh sách nguồn cho phép | Chặn hoặc yêu cầu review |
| Time / validity | Bằng chứng mới, chứng thư hợp lệ tại thời điểm ký, approval chưa hết hạn | Chặn hoặc yêu cầu re-approve |
| Security gate | Scan/SBOM/secret checks theo cùng digest, exception còn hạn | Chặn nếu lỗi hoặc thiếu bằng chứng |
| Distribution | Chữ ký/attestation còn truy xuất và hợp lệ sau promotion | Chặn deploy nếu bằng chứng không theo image |

**Fail closed** là nguyên tắc: HTTP 404 khi lấy provenance, chứng thư không khớp, signature verify lỗi, schema sai hoặc parser không nhận dạng được type đều phải được phân biệt và báo lỗi rõ ràng, nhưng **không mặc định cho qua**. Cần thiết kế tính sẵn sàng của verifier để lỗi phụ trợ không làm dừng deploy quá lâu mà vẫn giữ ranh giới an toàn.

### CI minh họa với Buildx

Ví dụ GitHub Actions dưới đây sinh metadata provenance/SBOM và push image ứng viên. Nó **chưa bao gồm bước ký attestation, phê duyệt và admission production**:

```yaml
name: Publish candidate image with provenance
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - name: Build candidate and attach evidence
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          provenance: mode=min
          sbom: true
```

Với dự án thực tế, cần cấp đúng permission/token, bảo vệ nhánh/workflow, giới hạn quyền sửa Dockerfile và tránh cấp credential cho mã PR không tin cậy. Action version ở ví dụ là dạng major tag để dễ đọc; môi trường yêu cầu chuỗi cung ứng nghiêm ngặt nên pin action theo commit đã thẩm định. Cần bổ sung bước **ký provenance bằng cơ chế đáng tin**, lưu bằng chứng phù hợp và một job/verifier khác kiểm tra đúng digest trước promotion.

### Ràng buộc triển khai Kubernetes

Kubernetes Deployment nên tham chiếu image theo digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments
  template:
    metadata:
      labels:
        app: payments
    spec:
      containers:
        - name: payments
          image: registry.example.com/release/payments@sha256:<approved-digest>
          ports:
            - containerPort: 8080
```

Đây là ví dụ manifest có placeholder, cần thay bằng digest thật (64 ký tự hex) trước khi áp dụng. Việc pin digest **không tự kiểm tra attestation**. Cần admission controller như Kyverno/Gatekeeper kết hợp giải pháp xác minh chữ ký/provenance phù hợp, với rule allowlist registry, signer, source và builder. Admission thường đánh giá lúc tạo/cập nhật Pod; nếu provenance bị thu hồi sau đó thì Pod đang chạy cần quy trình giám sát, cảnh báo và rollout riêng.

## 10. Các tình huống sai và chẩn đoán

| Hiện tượng | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Buildx push thành công nhưng không thấy provenance | Driver, exporter, registry/image store không lưu attestation; dùng sai tag | Kiểm tra `--push`, Buildx/BuildKit version, image index và `imagetools inspect` |
| Có provenance JSON nhưng Cosign verify-attestation thất bại | Dữ liệu chưa được ký theo cơ chế Cosign hoặc dùng sai type/identity | Xác nhận pipeline ký, signer, format attestation và lệnh tương ứng |
| Chữ ký hợp lệ nhưng policy DENY | Signer/builder/source/workflow không trong allowlist; subject khác | Đối chiếu trust root, issuer, subject digest và trường predicate |
| Image bị đổi sau quét | Tag bị retag/push đè giữa scan và deploy | Pin digest từ đầu đến cuối và đối chiếu tại đích |
| Multi-platform có provenance không đồng nhất | Builder xuất evidence theo platform hoặc registry thay đổi index | Phân biệt index digest và từng manifest, kiểm tra bằng chứng từng subject |
| Không kiểm tra được provenance sau copy registry | OCI referrers/chữ ký không được copy hoặc digest biến đổi | Đồng bộ bằng chứng, verify ở đích; không gán approval cũ sang digest mới |
| `mode=max` lộ thông tin nội bộ | Build args hoặc Dockerfile được phản ánh trong metadata | Rà soát provenance trước công bố; dùng secret mount, giới hạn registry |
| CI giả mạo builder ID trong JSON | Bằng chứng do script không đáng tin tự tạo | Dùng provenance do builder được kiểm soát sinh/ký; xác minh signer/trust |
| Token bị lộ trong log hoặc attestation | Ghi secret vào ARG/ENV, debug hoặc metadata | Thu hồi/xoay credential, cô lập log/artifact, sửa pipeline và rà soát bản sao |

## 11. Ứng phó khi bằng chứng không còn tin cậy

Một image có provenance hợp lệ hôm qua vẫn có thể bị thu hồi hôm nay. Ví dụ có bằng chứng khóa ký builder bị lộ hoặc workflow phát hành bị chiếm quyền:

1. **Khoanh vùng:** tìm các image digest, build invocation, signer identity, workflow và registry liên quan; giữ audit logs an toàn.
2. **Ngăn phát hành mới:** gỡ khóa/identity khỏi trust policy hoặc chuyển trạng thái approval thành `REVOKED`; chặn promotion/deploy theo digest.
3. **Đánh giá tính hợp lệ của bằng chứng cũ:** provenance của các image bị ảnh hưởng có thể vẫn có chữ ký hợp lệ về mặt mật mã nhưng signer **không còn đáng tin** trong khoảng thời gian sự cố.
4. **Phân tích workload đã triển khai:** tìm Pod và runtime đang chạy các digest liên quan, kiểm tra tác động và ưu tiên xử lý.
5. **Khôi phục chuỗi tin cậy:** bảo vệ lại builder, rotate credential/keys, build lại từ nguồn đã kiểm tra, tạo và ký provenance mới, quét/duyệt/quảng bá lại.
6. **Hậu kiểm:** rà soát audit, bổ sung giám sát và kiểm tra regression cho các tình huống thiếu/sai bằng chứng; quy định thời hạn xử lý và thông báo nội bộ.

**Xóa tag hoặc tệp JSON không đủ**: blob có thể còn trong cache, mirror, artifact store hoặc backup. Và admission mới chặn **lần tạo workload mới** không có nghĩa nó tự chấm dứt những container đang chạy.

## 12. Checklist đưa vào quy trình DevSecOps

- [ ] Image được pin bằng OCI digest; phân biệt image index và manifest theo kiến trúc.
- [ ] Pipeline phát provenance từ builder được kiểm soát, không tin vào JSON tự khai báo không được chứng thực.
- [ ] Provenance gắn đúng subject, builder, source revision, buildType và các materials theo phạm vi policy.
- [ ] Chọn `mode=min`/`mode=max` có chủ đích; không truyền secrets qua `ARG`/`ENV` hoặc in dữ liệu nhạy cảm ra log/attestation.
- [ ] Nguồn lưu attestation (registry/evidence store) hỗ trợ truy xuất, lưu giữ và quyền truy cập phù hợp.
- [ ] Có cơ chế ký/chứng thực bằng chứng theo trust root/danh tính được tổ chức cho phép; biết phân biệt attestation unsigned với signed.
- [ ] Verifier kiểm tra chữ ký và subject, signer/issuer, builder identity, workflow, commit và policy version.
- [ ] Có SBOM và kết quả quét phù hợp subject digest; không coi chúng là thay thế cho provenance.
- [ ] Kiểm tra fail closed khi không có bằng chứng, không xác minh được, lệch digest hoặc hết hạn.
- [ ] Quarantine/promotion copy đúng digest đã duyệt; xác minh lại chữ ký/attestation và digest sau copy.
- [ ] Admission controller trong Kubernetes hạn chế registry, image digest và danh tính/bằng chứng theo chính sách.
- [ ] Có quy trình audit, thu hồi trust/approval, xử lý workload đang chạy và incident response khi builder hoặc key bị lộ.

## 13. Câu hỏi tự kiểm tra

1. Chữ ký image và build provenance khác nhau ở điểm nào? Một trong hai có thay thế được cái còn lại không?
2. Vì sao một Statement in-toto không có chữ ký hoặc nguồn phát hành đáng tin chỉ là “lời tự khai”?
3. Vai trò của `subject.digest`, `buildDefinition` và `runDetails.builder.id` trong SLSA Provenance v1?
4. Điều gì khác biệt giữa provenance `mode=min` và `mode=max` của BuildKit? Vì sao không nên truyền secret qua `ARG`?
5. Vì sao có provenance trong `docker buildx imagetools inspect` nhưng `cosign verify-attestation` vẫn có thể thất bại?
6. Kết quả `cosign verify-attestation` thành công đã đủ quyết định production deploy chưa? Cần kiểm thêm những gì?
7. Tại sao phải kiểm tra cùng digest khi ký, scan, phê duyệt, promote và admission?
8. Nếu trust root của builder bị thu hồi, cần làm gì với image đã triển khai trước đó?

## Tài liệu tham khảo

- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): cơ chế SBOM/provenance, cách gắn attestation và giới hạn image store.
- [Docker Docs — SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`mode=max` và inspect provenance.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): đọc OCI manifest, SBOM và provenance từ registry.
- [SLSA — Provenance specification](https://slsa.dev/spec/v1.1/provenance): cấu trúc `buildDefinition`, `runDetails`, builder và materials.
- [SLSA — Tracks](https://slsa.dev/spec/v1.2/tracks): ý nghĩa tăng dần của mức bảo đảm đối với builder và provenance.
- [Sigstore — Verify attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): ký và xác minh in-toto attestation bằng Cosign.
- [Sigstore — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): xác thực chữ ký, keyless identity và OIDC issuer.

**Ghi nhớ:** Attestation chỉ có giá trị bảo mật khi **bằng chứng gắn đúng artifact, nguồn phát hành được xác thực và policy thật sự kiểm tra những điều tổ chức mong đợi**. Provenance góp phần trả lời “image này đến từ đâu và được tạo thế nào?”, còn chữ ký, digest, danh tính builder, SBOM/scanner và admission policy kết hợp để quyết định “có được phép triển khai image này không?”.
