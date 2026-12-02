# Provenance và mối liên hệ giữa mã nguồn, quy trình build với artifact

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, bài học này giải thích provenance: bằng chứng mô tả một artifact được tạo ra từ mã nguồn nào, bằng quy trình build nào, trên builder nào và với những dependency nào. Provenance giúp nhóm phát triển và vận hành lần theo mối liên hệ từ commit đến image được triển khai, kiểm tra nguồn gốc artifact và phát hiện những thay đổi không được phê duyệt trong chuỗi cung ứng.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trong quy trình container, image digest xác định artifact; provenance mô tả cách artifact được tạo; chữ ký và chính sách xác minh giúp quyết định artifact có đáng tin để triển khai hay không.

## 1. Provenance là gì?

Provenance là thông tin có thể kiểm chứng về nguồn gốc và quá trình tạo ra một sản phẩm. Với software artifact, provenance thường mô tả:

- Mã nguồn hoặc repository đã cung cấp đầu vào.
- Revision, commit hoặc source tree được dùng để build.
- Build definition, chẳng hạn Dockerfile, build script và pipeline workflow.
- Builder và danh tính của hệ thống thực hiện build.
- Tham số build, nền tảng và môi trường liên quan.
- Dependency hoặc vật liệu đầu vào đã được resolve.
- Artifact đầu ra, thường được nhận diện bằng cryptographic digest.
- Thời điểm và định danh lần chạy build.

Với container image, provenance trả lời câu hỏi: **Image digest đang được triển khai được tạo ra từ source revision nào, bởi pipeline nào, với build definition và dependency nào?**

Một tag như `orders-api:1.4.2` chỉ là tên tham chiếu có thể được di chuyển sang image khác. Digest như `sha256:...` nhận diện nội dung artifact. Provenance nên gắn với digest cụ thể để người xác minh biết bằng chứng đang nói về image nào.

## 2. Chuỗi liên kết từ source đến artifact

Một chuỗi build có thể được biểu diễn như sau:

```mermaid
flowchart LR
    SRC[Source repository<br/>commit / tree] --> CTX[Build context]
    DF[Dockerfile / build definition] --> RUN[Build invocation]
    CTX --> RUN
    DEP[Base images / dependencies] --> RUN
    BUILDER[Trusted builder<br/>identity / environment] --> RUN
    RUN --> ART[Container image<br/>OCI digest]
    RUN --> PROV[Provenance attestation]
    ART --> SIGN[Signature / verification]
    PROV --> SIGN
    SIGN --> DEPLOY[Deploy exact digest]
```

Để liên kết có ý nghĩa, mỗi thành phần cần được nhận diện đủ rõ:

1. **Source:** repository URI và revision bất biến, ví dụ commit ID.
2. **Build definition:** Dockerfile, workflow và các script quyết định cách tạo artifact.
3. **Build invocation:** lệnh hoặc pipeline run cùng tham số đã dùng.
4. **Builder:** hệ thống thực hiện build và danh tính mà verifier có thể tin cậy.
5. **Materials/dependencies:** base image, package, source archive và các đầu vào đã resolve.
6. **Artifact:** image manifest hoặc image index được xác định bằng digest.
7. **Attestation:** bản ghi có cấu trúc liên kết artifact với các đầu vào và quy trình.

Nếu thiếu một mắt xích, người vận hành có thể biết image đến từ registry nào nhưng không xác định được commit, workflow hoặc builder đã tạo nó.

## 3. Phân biệt tag, image ID và digest

Provenance phải trỏ đến đúng artifact. Vì vậy cần phân biệt các định danh:

| Định danh | Ý nghĩa | Có phù hợp làm định danh triển khai bất biến? |
|---|---|---|
| Image tag | Tên dễ đọc như `1.4.2`, `stable`, `latest` | Không; tag có thể được cập nhật để trỏ sang image khác |
| Docker image ID | Thường là digest của image configuration object trong local image store | Không nên dùng thay cho registry manifest digest trong policy phân phối |
| OCI manifest digest | Digest của manifest mô tả config và layer descriptors cho một image/platform | Có |
| OCI index/manifest-list digest | Digest của index trỏ đến nhiều manifest theo platform | Có; thường dùng cho multi-platform image |
| Layer digest | Digest của blob layer riêng lẻ | Không đại diện cho toàn bộ image |

Một tag có thể trỏ đến một OCI index cho `linux/amd64`, `linux/arm64` và các platform khác. Khi client pull theo platform, registry/runtime chọn manifest tương ứng. Nếu policy xác minh provenance của multi-platform image, cần xác định attestation gắn với index digest hay từng platform manifest digest và bảo đảm digest được triển khai khớp với subject trong attestation.

Ví dụ tham chiếu theo digest:

```text
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Digest trong ví dụ là chuỗi minh họa. Trong quy trình thật, lấy digest từ kết quả push/build hoặc registry, không tự tạo hay suy ra digest từ tag.

## 4. Source identity: xác định chính xác mã nguồn

### 4.1. Repository và revision

Provenance nên ghi repository URI và revision bất biến. Với Git, commit ID là điểm bắt đầu phổ biến vì commit định danh nội dung cây source và metadata commit theo hash của Git object format.

Ví dụ thông tin nguồn:

```text
Repository: https://git.example.com/platform/orders-api
Revision:   8f3a...c91d
Ref:        refs/heads/release/1.4
```

Tên branch hoặc tag hữu ích cho con người nhưng có thể thay đổi. Policy nên xác minh revision cụ thể, không chỉ xác minh branch có tên `main` hoặc tag `release`.

### 4.2. Build context phải tương ứng với source

Docker build dùng build context làm tập file đầu vào. Build context có thể chứa file chưa được commit, file được sinh ra trước build hoặc file bị loại trừ bởi `.dockerignore`. Vì vậy, commit ID một mình chưa chắc mô tả toàn bộ dữ liệu thực sự được gửi cho builder.

Để giữ mối liên hệ source-build rõ ràng:

- Build từ checkout sạch của commit đã chọn.
- Không chèn file không được kiểm soát vào build context.
- Dùng `.dockerignore` để loại file tạm, credential và artifact không cần thiết.
- Ghi nhận digest hoặc metadata của build context nếu builder cung cấp.
- Ghi nhận submodule revision và nguồn phụ thuộc được tải trong build.
- Tránh tải dependency không pin phiên bản hoặc thay đổi theo thời gian mà không lưu kết quả resolve.

### 4.3. Source tag không thay thế source revision

Build từ branch `main` vào hai thời điểm khác nhau có thể tạo hai source tree khác nhau. Provenance cần ghi revision thực tế đã checkout, không chỉ ghi tên branch. Khi build release, nên liên kết release tag với commit ID và xác nhận tag không bị di chuyển ngoài quy trình.

## 5. Build definition và build invocation

Build definition mô tả logic tạo artifact, ví dụ Dockerfile, build script, workflow CI và các bước đóng gói. Build invocation là lần chạy cụ thể của quy trình đó.

Hai lần build cùng một commit vẫn có thể tạo artifact khác nhau nếu:

- Dockerfile hoặc workflow ở thời điểm build khác nhau.
- Build argument hoặc biến môi trường khác nhau.
- Base image tag đã được cập nhật.
- Package repository trả về dependency mới.
- Builder version hoặc build platform thay đổi.
- Build context chứa file khác.
- Lệnh build dùng network resource không được pin.

Provenance cần mô tả đủ các yếu tố quan trọng để verifier đánh giá sự khác biệt. Với SLSA provenance, thông tin được chia thành build definition, resolved dependencies và run details.

### 5.1. Ghi nhận build parameters

Các tham số không nhạy cảm như target platform, build target, phiên bản compiler hoặc feature flags có thể cần được ghi nhận để giải thích artifact.

Không truyền secret qua Dockerfile `ARG` hoặc `ENV` chỉ để pipeline ghi nhận được. Build argument có thể xuất hiện trong metadata, provenance, cache hoặc log tùy builder. Dùng BuildKit secret mount hoặc credential provider cho dữ liệu xác thực; provenance chỉ nên mô tả rằng một secret input được sử dụng nếu cần, không chứa giá trị bí mật.

### 5.2. Pin build dependencies

Dockerfile nên pin base image bằng digest khi cần đảm bảo build lấy đúng nội dung:

```dockerfile
FROM eclipse-temurin:21-jre@sha256:0123456789abcdef... 
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Digest trong ví dụ chỉ minh họa cú pháp; cần thay bằng digest hợp lệ từ registry tin cậy. Với package manager, dùng lockfile và phiên bản đã resolve. Provenance nên ghi nhận digest của base image và dependency quan trọng, không chỉ tên tag có thể thay đổi.

## 6. Builder identity và môi trường build

Builder identity trả lời câu hỏi hệ thống nào đã thực hiện build. Đó có thể là:

- CI workflow hoặc build service có danh tính được xác thực.
- Build platform do tổ chức quản lý.
- Một builder được khai báo trong provenance với URI/identifier cụ thể.
- Hệ thống build chạy trong môi trường cô lập, có policy và log kiểm toán.

Verifier không nên tin một chuỗi text tự khai báo như `builder=trusted-ci` nếu không có cách xác thực ai đã phát hành attestation đó. Danh tính builder phải gắn với chữ ký, certificate identity hoặc trust root được policy chấp nhận.

Các thuộc tính của môi trường build có thể ảnh hưởng đến độ tin cậy:

- Builder được cập nhật và quản lý như thế nào.
- Ai có quyền sửa workflow và build definition.
- Build job có được cô lập giữa các repository/tenant không.
- Credential nào được cấp cho job và trong thời gian bao lâu.
- Artifact và attestation được phát hành qua kênh nào.
- Log và metadata có được lưu để điều tra hay không.

Một provenance có chữ ký vẫn có thể mô tả một build không an toàn nếu builder đã bị xâm nhập hoặc workflow được sửa độc hại. Chữ ký chứng minh nguồn phát hành attestation theo identity được xác minh; nó không tự chứng minh mọi bước build đều lành mạnh.

## 7. Provenance attestation và các chuẩn liên quan

Attestation là một tuyên bố có cấu trúc về một subject, kèm predicate mô tả một thuộc tính hoặc sự kiện. Với container image, subject thường chứa tên artifact và digest. Predicate có thể là build provenance, SBOM hoặc kết quả kiểm tra.

### 7.1. in-toto Statement

in-toto cung cấp mô hình statement có các trường chính:

- `_type`: phiên bản định dạng statement.
- `subject`: artifact mà statement nói đến, thường kèm digest.
- `predicateType`: loại tuyên bố.
- `predicate`: nội dung cụ thể của tuyên bố.

Ví dụ rút gọn minh họa cấu trúc:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/platform/orders-api",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/buildtypes/container-image/v1",
      "externalParameters": {
        "platform": ["linux/amd64"]
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.com/platform/orders-api",
          "digest": {
            "gitCommit": "8f3a...c91d"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/container-release"
      }
    }
  }
}
```

Đây là ví dụ khái niệm đã rút gọn để giải thích quan hệ giữa subject và predicate; không phải một provenance đầy đủ cho production. Một attestation thực tế cần tuân thủ schema và yêu cầu của predicate type đã chọn, ghi nhận đủ metadata và được ký/phát hành theo trust model của tổ chức.

### 7.2. SLSA provenance

SLSA (Supply-chain Levels for Software Artifacts) đưa ra một framework để đánh giá và cải thiện bảo đảm an toàn của chuỗi cung ứng phần mềm. SLSA provenance mô tả cách artifact được tạo ra và cung cấp dữ liệu để verifier kiểm tra nguồn, builder, build definition và dependencies.

Trong SLSA provenance v1, các vùng dữ liệu quan trọng gồm:

| Vùng | Nội dung điển hình |
|---|---|
| `buildDefinition.buildType` | Loại build platform hoặc quy trình build |
| `buildDefinition.externalParameters` | Tham số đầu vào do bên gọi build cung cấp |
| `buildDefinition.internalParameters` | Tham số nội bộ của build platform nếu có |
| `buildDefinition.resolvedDependencies` | Source, base image và dependency đã resolve |
| `runDetails.builder.id` | Định danh builder |
| `runDetails.metadata` | Invocation ID, thời điểm bắt đầu/kết thúc và metadata run |
| `runDetails.byproducts` | Các sản phẩm phụ do build tạo ra nếu có |

SLSA level mô tả mức bảo đảm theo các yêu cầu của framework và phiên bản áp dụng. Việc tạo ra một file provenance hoặc bật một cờ `--provenance` không tự động chứng minh build đạt một SLSA level cụ thể. Cần đánh giá cả nguồn, build platform, cách bảo vệ builder và quy trình xác minh theo yêu cầu của level đó.

### 7.3. DSSE và chữ ký attestation

DSSE (Dead Simple Signing Envelope) là định dạng envelope dùng để ký payload theo kiểu domain-separated. Một in-toto Statement có thể được đóng gói trong DSSE envelope rồi ký bằng key hoặc cơ chế identity-based signing.

Verifier cần kiểm tra:

1. Chữ ký hợp lệ với trust root hoặc certificate được chấp nhận.
2. Identity của người/builder phát hành đúng với policy.
3. Payload đúng loại statement/predicate mong đợi.
4. Subject digest khớp artifact đang xác minh.
5. Nội dung predicate thỏa điều kiện nguồn và quy trình build.

Chỉ parse JSON attestation không đủ để chứng minh authenticity. Chỉ kiểm tra chữ ký cũng chưa đủ nếu chưa kiểm tra subject, predicate và identity có được policy tin cậy hay không.

## 8. Phân biệt provenance, signature, SBOM và scan result

Các loại metadata chuỗi cung ứng thường được dùng cùng nhau nhưng trả lời các câu hỏi khác nhau:

| Thành phần | Câu hỏi trả lời | Không tự chứng minh |
|---|---|---|
| Provenance | Artifact được tạo từ nguồn và quy trình nào? | Artifact không có lỗ hổng hoặc build logic an toàn |
| Signature | Artifact/attestation có được ký bởi identity được tin cậy và nội dung có bị thay đổi không? | Nội dung artifact là lành mạnh hoặc builder không bị xâm nhập |
| SBOM | Artifact chứa những package/component nào? | Package không có lỗ hổng hoặc artifact được build từ source đã duyệt |
| Vulnerability scan | Công cụ đã phát hiện những vấn đề nào theo database/rule tại thời điểm scan? | Không có lỗ hổng chưa biết hoặc chưa được scanner nhận diện |
| Reproducible build | Có thể tái tạo artifact giống hệt từ cùng đầu vào và môi trường được mô tả không? | Build ban đầu chắc chắn an toàn nếu đầu vào hoặc builder bị xâm nhập |

Một quy trình đáng tin thường kết hợp provenance, chữ ký, SBOM, vulnerability scanning và policy deployment. Mỗi bằng chứng bổ sung một góc nhìn khác nhau.

## 9. Tạo provenance cho container image với BuildKit/Buildx

Docker Buildx tích hợp BuildKit có thể tạo provenance attestation và SBOM attestation trong quá trình build. Ví dụ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Ý nghĩa:

- `--platform` chỉ định các platform được build.
- `--tag` đặt tên tham chiếu cho image.
- `--push` đẩy image lên registry.
- `--provenance=mode=max` yêu cầu BuildKit tạo provenance với metadata chi tiết hơn chế độ tối thiểu.
- `--sbom=true` yêu cầu tạo SBOM attestation nếu BuildKit và SBOM generator được cấu hình hỗ trợ.
- `--metadata-file` lưu metadata kết quả build, có thể gồm digest của image.
- `.` là build context.

Các tùy chọn provenance/SBOM và định dạng metadata phụ thuộc phiên bản Docker Buildx/BuildKit. Pipeline nên pin và ghi nhận phiên bản builder, đồng thời kiểm tra output thực tế.

### 9.1. Lấy digest sau khi push

Có thể xem thông tin image trên registry:

```bash
docker buildx imagetools inspect registry.example.com/platform/orders-api:1.4.2
```

Ghi lại digest của image index hoặc manifest mà registry trả về. Có thể đọc metadata file do build tạo ra để lấy trường digest tương ứng, thay vì dùng tag làm bằng chứng nhận diện artifact.

Khi deploy, dùng tham chiếu theo digest:

```bash
docker pull registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Digest phải được lấy từ kết quả build/push thực tế. Ví dụ trên không phải digest dùng được.

### 9.2. Provenance không thay thế chữ ký

BuildKit có thể tạo provenance attestation và lưu cùng artifact theo cơ chế registry/OCI mà builder hỗ trợ. Để xác minh authenticity, tổ chức còn cần xác thực nguồn phát hành attestation và policy trust tương ứng. Tùy hệ thống, có thể dùng chữ ký key-based, keyless identity hoặc cơ chế ký do build platform quản lý.

Không giả định rằng bật `--provenance` đồng nghĩa image đã có chữ ký được policy production chấp nhận. Hãy kiểm tra cách attestation được lưu, ký và verifier có hỗ trợ định dạng đó hay không.

## 10. Ký và xác minh image/attestation

### 10.1. Ký image theo digest

Với Sigstore Cosign trong pipeline có hỗ trợ identity OIDC, có thể ký image digest:

```bash
cosign sign --yes \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Trong mô hình keyless, Cosign lấy identity từ môi trường OIDC được hỗ trợ và phát hành certificate ngắn hạn. Trong mô hình key-based, lệnh ký cần key phù hợp và quy trình quản lý/rotation key riêng.

### 10.2. Xác minh chữ ký image

Ví dụ xác minh theo certificate identity và OIDC issuer:

```bash
cosign verify \
  --certificate-identity="https://ci.example.com/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.example.com" \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Identity và issuer trong ví dụ là giá trị minh họa. Khi triển khai, dùng đúng identity/issuer mà CI thực tế phát hành và policy của tổ chức cho phép. Không chấp nhận bất kỳ certificate hợp lệ nào chỉ vì chữ ký đúng; cần giới hạn identity theo repository, workflow, ref hoặc builder được tin cậy.

### 10.3. Ký provenance attestation

Nếu pipeline phát hành một SLSA provenance predicate theo định dạng tương thích in-toto, có thể ký và gắn attestation cho image digest bằng Cosign:

```bash
cosign attest --yes \
  --type slsaprovenance \
  --predicate provenance.json \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

`provenance.json` phải là predicate phù hợp với loại attestation đã chọn; không dùng một JSON tùy ý rồi xem nó là provenance hợp lệ. Trong pipeline thực tế, ưu tiên lấy provenance từ builder đáng tin cậy và giữ nguyên mối liên kết đến digest đầu ra.

### 10.4. Xác minh attestation

```bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity="https://ci.example.com/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.example.com" \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Lệnh này xác minh attestation theo loại, chữ ký và identity được chỉ định. Sau đó vẫn phải đọc predicate để kiểm tra source repository, commit, build type, builder identity, resolved dependencies và subject digest theo policy. Xác minh chữ ký thành công không tự động đồng nghĩa provenance đáp ứng mọi yêu cầu bảo mật.

## 11. Policy xác minh provenance trước khi triển khai

Một policy có thể yêu cầu:

- Artifact được tham chiếu bằng digest, không chỉ bằng mutable tag.
- Digest của attestation subject khớp digest image sẽ deploy.
- Signature/attestation hợp lệ theo trust root đã cấu hình.
- Certificate identity thuộc repository và workflow release được cho phép.
- Source revision nằm trong repository và ref được chấp thuận.
- Build definition thuộc loại build platform được tin cậy.
- Builder identity thuộc danh sách builder được phép.
- Dependency/base image đáp ứng chính sách pinning và nguồn tin cậy.
- Build parameters không chứa giá trị ngoài allowlist.
- SBOM và scan result đáp ứng policy bổ sung nếu tổ chức yêu cầu.

Ví dụ policy dạng diễn giải:

```text
ALLOW image IF
  image.digest == provenance.subject.digest
  AND signature.identity == approved_release_workflow
  AND provenance.source.repository == approved_repository
  AND provenance.source.revision == approved_commit
  AND provenance.builder.id IN trusted_builders
  AND provenance.buildType IN approved_build_types
  AND provenance.materials satisfy dependency_policy
```

Đây là pseudo-policy để minh họa logic, không phải cú pháp của một policy engine cụ thể. Khi triển khai, chuyển điều kiện sang công cụ admission/policy đang dùng và kiểm thử cả trường hợp hợp lệ lẫn trường hợp phải từ chối.

## 12. Liên kết provenance với quy trình CI/CD

Một pipeline có thể được tổ chức theo các bước:

1. Checkout source revision đã được phê duyệt.
2. Xác nhận working tree/build context sạch và ghi nhận commit.
3. Resolve dependency từ lockfile hoặc nguồn đã pin.
4. Chạy test, lint và kiểm tra source theo policy.
5. Build image bằng builder đã được quản lý.
6. Tạo provenance và SBOM attestation.
7. Push image theo tag release và lấy digest.
8. Ký image/attestation bằng identity của pipeline.
9. Xác minh chữ ký, subject digest và predicate.
10. Promote chính digest đó qua staging và production.

Không build lại image cho mỗi môi trường nếu mục tiêu là chứng minh cùng một artifact đã được kiểm thử được đưa vào production. Hãy promote digest và thay đổi runtime configuration riêng theo môi trường.

### 12.1. Bảo vệ pipeline identity

Identity của workflow chỉ đáng tin khi quyền sửa workflow và quyền phát hành artifact được kiểm soát. Cần:

- Giới hạn ai có thể sửa workflow release và build scripts.
- Yêu cầu review cho thay đổi Dockerfile, pipeline và dependency lockfile.
- Dùng token ngắn hạn và quyền tối thiểu cho job.
- Tách quyền build, sign và deploy khi threat model yêu cầu.
- Cô lập job build từ pull request không tin cậy khỏi secret release.
- Bảo vệ runner/agent, cache và artifact storage.
- Ghi log invocation ID và giữ bằng chứng đủ lâu cho audit.

Nếu attacker có thể sửa workflow để build source độc hại rồi ký bằng identity release hợp lệ, chữ ký vẫn có thể xác minh thành công. Do đó policy phải kiểm tra nguồn, ref, workflow và điều kiện review, không chỉ kiểm tra certificate.

## 13. Reproducible build và provenance

Reproducible build là khả năng tái tạo cùng artifact từ cùng đầu vào và môi trường build được kiểm soát. Provenance ghi nhận nguồn và cách build; reproducibility cho phép một bên khác thử build lại và so sánh kết quả.

Hai khái niệm hỗ trợ nhau nhưng không đồng nghĩa:

- Có provenance không bảo đảm build tái lập được.
- Có thể tái lập artifact nhưng vẫn cần xác minh source và builder có đáng tin hay không.
- Hai lần build từ cùng commit có thể khác digest nếu timestamp, file ordering, dependency hoặc metadata không deterministic.
- Multi-platform image có nhiều manifest; cần so sánh đúng cấp digest.

Muốn tăng khả năng reproducible build:

- Pin base image và dependency bằng digest/version/lockfile.
- Kiểm soát thời gian, locale, timezone và build environment khi chúng ảnh hưởng output.
- Tránh tải dependency không pin trong lúc build.
- Dùng build toolchain và compiler version được xác định.
- Giảm dữ liệu không xác định trong image metadata.
- Kiểm tra output bằng một build độc lập trong môi trường được kiểm soát.

## 14. Lỗi thường gặp khi xây dựng và xác minh provenance

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Provenance chỉ ghi branch, không có commit | Pipeline chỉ truyền ref động | Ghi revision/commit ID thực tế từ checkout |
| Tag trỏ đến image mới nhưng attestation cũ | Tag mutable đã bị cập nhật | Xác minh và deploy theo digest; kiểm tra subject digest |
| Subject digest không khớp image deploy | Attestation gắn với manifest/index khác hoặc artifact đã thay đổi | Xác định cấp digest và platform; từ chối nếu không khớp policy |
| Provenance thiếu base image/dependency | Builder không ghi nhận materials hoặc build tải dependency không kiểm soát | Pin dependency và cấu hình builder tạo resolved dependency metadata |
| Signature hợp lệ nhưng source không được phép | Chỉ kiểm tra chữ ký, không kiểm tra predicate | Thêm policy kiểm tra repository, revision, workflow và builder |
| Buildx tạo provenance nhưng verifier không thấy | Attestation chưa được push/lưu đúng cách hoặc registry/tool không hỗ trợ cách lưu | Kiểm tra phiên bản Buildx/BuildKit, registry và cơ chế lưu attestation |
| `cosign verify-attestation` thất bại | Identity/issuer sai, attestation chưa ký hoặc subject khác digest | Kiểm tra certificate identity, issuer, chữ ký và subject |
| Provenance chứa thông tin nhạy cảm | Build args hoặc metadata đã ghi secret | Xoay vòng secret, dùng BuildKit secret mount và lọc dữ liệu provenance |
| Hai lần build cho digest khác nhau | Dependency, timestamp, builder hoặc build context khác | So sánh materials, parameters, environment và build definition |
| Builder identity được khai báo nhưng không xác thực | Chỉ tin trường text trong predicate | Xác minh chữ ký và trust identity từ build platform |

## 15. Thực hành: tạo và kiểm tra mối liên hệ source–build–image

Thực hiện trong repository và registry lab được phép. Thay các giá trị ví dụ bằng repository, image và identity của môi trường thực tế.

### 15.1. Ghi nhận source revision

```bash
git status --short
git rev-parse HEAD
git remote get-url origin
```

Xác nhận working tree sạch hoặc ghi nhận rõ mọi thay đổi được đưa vào build context. Lưu commit ID và repository URI trong metadata của pipeline.

### 15.2. Build image và provenance

```bash
docker buildx build \
  --tag registry.example.com/lab/orders-api:1.4.2 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Kiểm tra output build và metadata file để lấy digest. Không dùng tag làm định danh cuối cùng.

### 15.3. Kiểm tra digest trên registry

```bash
docker buildx imagetools inspect registry.example.com/lab/orders-api:1.4.2
```

Ghi lại digest của image index/manifest. Xác định platform mà môi trường triển khai sử dụng và đảm bảo provenance subject tương ứng với artifact đó.

### 15.4. Ký và xác minh

Trong CI có identity được cấu hình, ký digest bằng Cosign theo cơ chế keyless hoặc key-based của tổ chức. Sau đó xác minh chữ ký và attestation với identity/issuer được allowlist. Không sao chép các giá trị identity ví dụ trong bài vào policy production.

### 15.5. Kiểm tra predicate

Đối chiếu các trường:

- Subject digest có đúng digest vừa lấy từ registry không?
- Source repository và commit có đúng repository/revision đã review không?
- Build type và builder ID có thuộc danh sách được tin cậy không?
- Base image và dependency có được pin/resolved như mong muốn không?
- Invocation ID và thời gian build có khớp log CI không?
- Có tham số ngoài dự kiến hoặc dữ liệu nhạy cảm trong provenance không?

### 15.6. Deploy theo digest

Sau khi policy xác minh thành công, dùng digest đã xác minh trong manifest triển khai:

```yaml
services:
  api:
    image: registry.example.com/lab/orders-api@sha256:0123456789abcdef...
```

Digest trong ví dụ là placeholder. Thay bằng digest thật được xác minh từ registry và attestation. Khi promote sang môi trường khác, giữ nguyên digest; thay cấu hình runtime theo môi trường.

## 16. Nguyên tắc vận hành

- Liên kết source revision, build definition, builder identity, dependencies và artifact digest trong provenance.
- Dùng commit/revision bất biến thay cho branch name làm bằng chứng source.
- Build từ context sạch và ghi nhận đầu vào thực tế.
- Pin base image và dependency; hạn chế nguồn tải không xác định.
- Không đưa secret vào `ARG`, `ENV`, build log hoặc provenance.
- Gắn provenance với đúng OCI manifest/index digest.
- Phân biệt provenance, signature, SBOM, scan result và reproducible build.
- Xác minh chữ ký cùng certificate identity/issuer và kiểm tra nội dung predicate theo policy.
- Bảo vệ workflow, builder, runner, credential và quyền phát hành attestation.
- Promote cùng digest qua các môi trường thay vì build lại một artifact khác.
- Từ chối triển khai nếu subject digest, source, builder hoặc build parameters không đáp ứng policy.
- Lưu invocation metadata và bằng chứng để có thể điều tra sau này.

## 17. Kết luận

Provenance tạo mối liên hệ có thể kiểm tra giữa mã nguồn, quy trình build, builder, dependency và container image được phát hành. Với image, subject digest là điểm nối quan trọng: nó xác định chính xác artifact mà provenance đang mô tả. Tag giúp đặt tên cho release, còn digest giúp xác định nội dung bất biến để xác minh và triển khai.

Kết hợp SLSA provenance, in-toto Statement, chữ ký DSSE/Cosign, SBOM và policy verification giúp tổ chức đánh giá artifact dựa trên nguồn gốc và quy trình tạo ra nó. Bằng chứng chỉ có giá trị khi builder identity được tin cậy, nội dung predicate được kiểm tra và digest được giữ nguyên từ build đến deployment. Đây là nền tảng để truy vết, kiểm toán và giảm nguy cơ artifact bị thay thế trong chuỗi cung ứng container.
