# Liên kết thông tin xuất xứ và danh mục thành phần với artifact phát hành

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một service có thể được build thành container image, package, binary, Helm chart hoặc một tập hợp artifact khác nhau. Trước khi artifact được đưa lên môi trường tiếp theo, đội phát hành cần biết chính xác artifact được tạo từ source nào, builder nào, quy trình nào, phụ thuộc vào thành phần gì và bằng chứng nào xác nhận các thông tin đó.

Software Bill of Materials (SBOM) mô tả danh mục thành phần có trong một artifact hoặc sản phẩm phần mềm. Provenance mô tả nguồn gốc và quá trình tạo artifact, chẳng hạn source repository, commit, build definition, builder identity và các materials đầu vào. Hai loại thông tin này bổ sung cho nhau: SBOM trả lời “artifact chứa những thành phần nào?”, provenance trả lời “artifact này được tạo ra từ đâu và bằng quy trình nào?”.

Để sử dụng được trong release pipeline, SBOM và provenance phải được liên kết với đúng artifact phát hành. Điểm liên kết đáng tin cậy là digest mật mã của artifact, không phải tên hoặc tag có thể thay đổi. Các bằng chứng nên được đóng gói thành attestation có subject là artifact digest, được ký bởi identity của builder hoặc hệ thống phát hành tin cậy, lưu cùng artifact hoặc trong kho bằng chứng có thể truy xuất, rồi được xác minh tại promotion gate.

Nếu chỉ tạo một file SBOM và lưu cạnh source code, không thể chứng minh file đó mô tả đúng image đã phát hành. Nếu chỉ có provenance nhưng không ràng buộc với digest, một attestation có thể bị gắn nhầm sang artifact khác. Nếu không xác minh chữ ký và danh tính builder, nội dung provenance có thể bị giả mạo. Vì vậy, IDP cần xây một chuỗi bằng chứng nhất quán từ build đến release và deployment.

## Phân biệt artifact, SBOM, provenance và attestation

Các khái niệm này có vai trò khác nhau:

| Thành phần | Nội dung | Câu hỏi được trả lời |
| --- | --- | --- |
| Artifact | Image, package, binary, chart hoặc bundle được phát hành | Chính xác thứ gì sẽ được triển khai? |
| Artifact digest | Hash của nội dung artifact, ví dụ SHA-256 | Làm sao định danh chính xác nội dung bất biến? |
| SBOM | Danh sách package, library, module và quan hệ phụ thuộc | Artifact chứa những thành phần nào? |
| Provenance | Source, builder, build recipe, materials và invocation | Artifact được tạo ra như thế nào và từ đâu? |
| Attestation | Statement có subject, predicate và metadata, thường được ký | Ai đang xác nhận thông tin nào về artifact? |
| Signature | Bằng chứng mật mã xác nhận nội dung và signer identity | Attestation hoặc artifact có bị sửa sau khi ký không? |
| Release record | Bản ghi kết hợp artifact, bằng chứng, policy và môi trường | Artifact nào được phép đi qua release stage nào? |

SBOM không tự chứng minh artifact được build từ source đã khai báo. Provenance không tự liệt kê toàn bộ package runtime. Signature chỉ xác nhận dữ liệu được ký bởi identity tương ứng và không bị thay đổi; nó không tự chứng minh builder an toàn hoặc nội dung statement đúng. Promotion policy cần kiểm tra tất cả thuộc tính liên quan.

## Liên kết bằng artifact digest

Tên image hoặc tag thường dễ đọc, nhưng tag có thể được trỏ sang digest khác. Ví dụ, tag latest hoặc release-4.8 có thể được cập nhật khi build lại. Nếu SBOM gắn với tag thay vì digest, sau đó tag trỏ sang image mới thì người đọc có thể nhầm SBOM cũ là bằng chứng cho nội dung mới.

Artifact digest tạo định danh dựa trên nội dung:

~~~text
registry.example.com/team-commerce/order-api@sha256:9f3a...c81d
~~~

Mỗi SBOM và provenance cần khai báo subject tương ứng với digest này. Release record cũng phải tham chiếu cùng digest. Khi promotion từ staging sang production, pipeline dùng lại artifact đã được kiểm tra thay vì build lại từ cùng source rồi giả định kết quả giống nhau.

~~~mermaid
flowchart TD
    S[Source repository and commit] --> B[Trusted build]
    B --> A[Immutable artifact]
    A --> D[Artifact digest]
    B --> P[Build provenance]
    A --> M[SBOM generated from artifact]
    P --> AP[Signed provenance attestation]
    M --> AM[Signed SBOM attestation]
    D --> AP
    D --> AM
    A --> R[Release record]
    AP --> R
    AM --> R
    R --> V[Signature and policy verification]
    V --> G{Promotion allowed?}
    G -->|Yes| E[Deploy same digest]
    G -->|No| H[Block or quarantine]
~~~

Điểm quan trọng là cả provenance attestation và SBOM attestation đều tham chiếu đúng digest của artifact được phát hành. Release record tổng hợp các tham chiếu này và lưu kết quả xác minh theo từng stage.

### Tag và digest có vai trò khác nhau

- Tag dùng để con người tìm phiên bản hoặc channel.
- Digest xác định chính xác nội dung.
- Release version mô tả ý nghĩa phát hành trong quy trình sản phẩm.
- Deployment record cho biết digest nào thực sự chạy trong environment.

Một release có thể có tag 4.8.0, nhưng deployment cần lưu image digest. Nếu tag được cập nhật hoặc registry mirror copy artifact, digest được xác minh phải được giữ nguyên hoặc có một quy trình xác minh equivalence rõ ràng.

### Artifact đa nền tảng

Container image đa nền tảng có thể có một manifest index digest trỏ đến nhiều platform-specific manifest digest. Cần xác định SBOM và provenance mô tả:

- Manifest index tổng hợp.
- Từng image manifest cho linux/amd64, linux/arm64 hoặc nền tảng khác.
- Các layer và package trong từng platform image.

Nếu SBOM chỉ mô tả một platform image nhưng release triển khai platform khác, policy cần biết phạm vi đó. Một cách làm là tạo SBOM cho từng platform manifest và một attestation tổng hợp tham chiếu index digest cùng các digest con.

## SBOM: danh mục thành phần của artifact

SBOM là inventory có cấu trúc của các thành phần phần mềm. Một SBOM hữu ích cho release cần cho biết component identity, version, nguồn hoặc package URL, quan hệ dependency và metadata đủ để đối chiếu vulnerability hoặc license.

### Thành phần thường có trong SBOM

- Tên package hoặc component.
- Version hoặc revision.
- Package URL (PURL) nếu xác định được.
- Supplier hoặc publisher khi có dữ liệu.
- Hash của package hoặc component.
- License expression hoặc license metadata.
- Quan hệ dependency: direct, transitive, runtime hoặc build-time.
- Metadata về tool tạo SBOM, thời điểm và target artifact.
- File path hoặc scope khi cần điều tra.

SBOM có thể bao gồm dependency từ nhiều lớp:

1. Dependency được khai báo trực tiếp trong manifest.
2. Dependency bắc cầu do package manager giải quyết.
3. Runtime package có trong container base image.
4. OS package được cài trong image.
5. Library được vendored hoặc copy trực tiếp vào binary.
6. Module, plugin hoặc component được đóng gói trong release bundle.

SBOM chỉ đọc package manifest ở source có thể bỏ sót những gì thực sự nằm trong final image. Với container, nên tạo hoặc kiểm tra SBOM trên artifact sau build để phản ánh runtime filesystem; đồng thời có thể tạo SBOM từ source/build graph để hiểu dependency trước khi đóng gói.

### SPDX và CycloneDX

SPDX và CycloneDX là hai định dạng SBOM phổ biến. Chúng có cấu trúc và mục tiêu khác nhau nhưng đều có thể mô tả component và dependency.

| Tiêu chí | SPDX | CycloneDX |
| --- | --- | --- |
| Trọng tâm | Software package/component, license và metadata liên quan | Component inventory, dependency graph và thông tin phục vụ security analysis |
| Mô hình | Package, file, snippet, relationship và annotation | Component, service, dependency, vulnerability và composition |
| Định dạng thường gặp | JSON, YAML, tag-value, RDF/XML | JSON, XML, Protocol Buffers |
| Ứng dụng | License compliance, component inventory và trao đổi SBOM | Security analysis, dependency graph và supply chain workflows |

Không nên chọn định dạng chỉ vì công cụ scanner đang dùng. Cần xem downstream consumer, schema version, dữ liệu bắt buộc, khả năng lưu trữ và tương thích. Có thể chuyển đổi giữa định dạng khi cần, nhưng cần giữ nguyên ý nghĩa và kiểm tra mất mát field.

### Ví dụ SBOM CycloneDX rút gọn

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "version": 1,
  "metadata": {
    "component": {
      "type": "container",
      "name": "order-api",
      "version": "4.8.0",
      "purl": "pkg:oci/order-api@4.8.0"
    },
    "properties": [
      {
        "name": "platform.artifact.digest",
        "value": "sha256:9f3a...c81d"
      }
    ]
  },
  "components": [
    {
      "type": "library",
      "name": "example-http",
      "version": "2.4.1",
      "purl": "pkg:golang/example-http@2.4.1"
    },
    {
      "type": "library",
      "name": "example-crypto",
      "version": "1.9.0",
      "purl": "pkg:golang/example-crypto@1.9.0"
    }
  ],
  "dependencies": [
    {
      "ref": "pkg:oci/order-api@4.8.0",
      "dependsOn": [
        "pkg:golang/example-http@2.4.1",
        "pkg:golang/example-crypto@1.9.0"
      ]
    }
  ]
}
~~~

Đây là ví dụ rút gọn để minh họa cấu trúc. PURL, component reference, dependency reference và metadata cần tuân thủ schema của phiên bản CycloneDX được chọn. Digest trong ví dụ phải là digest thực của artifact trong pipeline.

## Provenance: thông tin xuất xứ của artifact

Provenance ghi lại các yếu tố đã tạo ra artifact. Một build provenance tốt cần mô tả:

- **Subject:** artifact được tạo, định danh bằng digest.
- **Source:** repository URI, revision/commit và source context.
- **Builder:** identity của hệ thống thực thi build.
- **Build definition:** workflow, pipeline, build config hoặc recipe.
- **Invocation:** tham số và trigger đã dùng để chạy build.
- **Materials:** dependency, base image, toolchain và các input khác.
- **Environment:** thông tin môi trường build có liên quan.
- **Timing:** thời điểm bắt đầu/kết thúc hoặc build invocation metadata.
- **Metadata:** version của predicate/schema và thông tin run.

Provenance cần được sinh bởi builder hoặc hệ thống tin cậy có quyền quan sát build. Nếu developer tự viết file provenance rồi upload cùng artifact, file đó chỉ là dữ liệu do developer khai báo, chưa phải bằng chứng độc lập về quy trình build.

### SLSA và in-toto

SLSA (Supply-chain Levels for Software Artifacts) cung cấp khung yêu cầu để cải thiện bảo đảm của build platform và provenance. in-toto định nghĩa mô hình statement/attestation để liên kết subject với predicate mô tả một claim. Các chuẩn này có thể kết hợp:

- in-toto Statement biểu diễn subject và predicate.
- SLSA provenance predicate mô tả quá trình build.
- Attestation envelope hoặc định dạng lưu trữ mang theo statement.
- Signature và trust identity xác nhận nguồn phát hành attestation.

Mức bảo đảm phụ thuộc vào cách builder được triển khai, cách identity được cấp, mức độ cô lập build, nguồn materials và khả năng chống sửa đổi. Có file JSON trông giống SLSA provenance không tự động chứng minh pipeline đạt một mức SLSA cụ thể.

### Ví dụ provenance statement rút gọn

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team-commerce/order-api",
      "digest": {
        "sha256": "9f3a...c81d"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://platform.example/build/container/v1",
      "externalParameters": {
        "repository": "https://git.example.com/team-commerce/order-api",
        "ref": "refs/heads/main"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.com/team-commerce/order-api",
          "digest": {
            "gitCommit": "4a1b2c3d..."
          }
        },
        {
          "uri": "oci://registry.example.com/base/go",
          "digest": {
            "sha256": "7d2e...a912"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://platform.example/builders/isolated-container-builder"
      },
      "metadata": {
        "invocationId": "build-20261201-0415"
      }
    }
  }
}
~~~

Đây là ví dụ khái niệm, được rút gọn để dễ đọc; provenance thực tế phải tuân thủ đúng schema predicate version và envelope được lựa chọn. Không tự thêm field tùy ý vào predicate chuẩn nếu không có namespace/extension phù hợp.

## Liên kết SBOM và provenance với cùng một artifact

Một release cần tạo mối quan hệ có thể kiểm tra:

1. Build tạo artifact và xác định digest.
2. Builder sinh provenance với subject là digest đó.
3. SBOM generator quét final artifact và tạo SBOM.
4. SBOM được gắn với cùng artifact digest qua attestation hoặc metadata được xác minh.
5. Hệ thống ký provenance và SBOM attestation bằng identity tin cậy.
6. Registry hoặc evidence store lưu artifact và các attestation liên quan.
7. Release record tham chiếu digest, SBOM, provenance, signature và kết quả policy.
8. Promotion gate xác minh mọi bằng chứng trước khi cho phép triển khai.

### Vì sao cần hai attestation riêng?

Provenance và SBOM có chu kỳ tạo và predicate khác nhau. Provenance thường được tạo trong hoặc ngay sau build bởi builder. SBOM có thể được tạo từ final image bởi scanner chuyên dụng. Tách hai attestation giúp mỗi bằng chứng có producer, schema và policy riêng.

Có thể tạo một release statement tổng hợp tham chiếu:

- Artifact subject digest.
- Provenance attestation digest/reference.
- SBOM attestation digest/reference.
- Signature verification result.
- Policy evaluation reference.
- Release ID và source revision.

Release statement tổng hợp không thay thế các bằng chứng gốc. Nó giúp consumer truy xuất nhanh và giữ liên kết giữa các bằng chứng trong một release.

## Lưu trữ và truy xuất attestation

Attestation cần được lưu sao cho người kiểm tra có thể tìm bằng artifact digest và xác minh nguồn gốc. Các lựa chọn thường gặp:

- OCI registry dùng referrers/artifact manifest để lưu attestation liên quan image.
- Kho artifact hoặc evidence store có content addressing.
- Transparency log để ghi nhận sự kiện ký và hỗ trợ kiểm tra tính công khai/không thể chối bỏ theo mô hình sử dụng.
- Release metadata store của IDP lưu reference, digest và kết quả policy.

Không nên chỉ lưu SBOM trong workspace của CI runner hoặc dưới dạng file đính kèm một pipeline run đã hết retention. Release cần còn truy xuất được bằng chứng sau khi job kết thúc, team đổi owner hoặc artifact được triển khai nhiều tháng sau.

### OCI artifact và referrers

Với OCI registry, artifact chính có digest; SBOM hoặc attestation có thể được lưu như artifact liên quan và tham chiếu đến subject. Registry hỗ trợ OCI referrers có thể cho phép tìm các artifact liên quan từ subject digest. Cần xác minh registry và client hỗ trợ cùng semantics, đặc biệt khi copy hoặc mirror artifact giữa registry.

Khi mirror:

- Kiểm tra digest của artifact đích có giữ nguyên không.
- Kiểm tra referrers/attestations có được copy đầy đủ không.
- Nếu registry đích không hỗ trợ referrers, lưu reference trong release metadata/evidence store.
- Xác minh lại chữ ký và subject digest sau khi copy.
- Không tự động tạo lại attestation mới rồi coi đó là bằng chứng của build cũ nếu không giữ liên kết nguồn.

## Ký và xác minh attestation

Signature ràng buộc nội dung attestation với identity của signer. Trong CI/CD hiện đại, có thể dùng key trong KMS/HSM hoặc keyless signing dựa trên workload identity/OIDC và trust policy.

Một verifier cần kiểm tra:

1. Signature hợp lệ trên đúng payload/envelope.
2. Certificate hoặc key chain được tin cậy.
3. Signer identity đúng builder/workflow được cho phép.
4. Issuer, audience, repository và workflow claims khớp policy.
5. Subject digest trong attestation khớp artifact đang promotion.
6. Predicate type và schema version được hỗ trợ.
7. Attestation không bị thu hồi hoặc vi phạm trust policy hiện tại.
8. Transparency evidence có mặt nếu policy yêu cầu.

Không chỉ kiểm tra “có chữ ký”. Một attacker có thể ký bằng một identity hợp lệ nhưng không được phép build artifact production. Trust policy cần ràng buộc signer với repository, organization, workflow, branch/tag protection và builder identity cụ thể.

### Phân biệt artifact signature và attestation signature

Artifact signature xác nhận digest của artifact. Attestation signature xác nhận statement chứa subject digest và predicate. Có thể ký cả artifact lẫn attestation:

- Artifact signature giúp xác minh artifact không bị thay đổi và được signer tin cậy phát hành.
- Attestation signature giúp xác minh claim về provenance hoặc SBOM đến từ producer được tin cậy.

Một artifact đã ký nhưng không có provenance vẫn thiếu bằng chứng build origin. Một provenance đã ký nhưng subject không khớp artifact đang triển khai cũng không có giá trị cho release đó.

## Promotion gate: chỉ phát hành khi bằng chứng khớp

Promotion gate là điểm kiểm tra trước khi artifact chuyển từ build sang staging, production hoặc một release channel khác. Gate nên xác minh cả tính toàn vẹn, tính đầy đủ và policy của bằng chứng.

### Kiểm tra provenance

- Subject digest khớp artifact.
- Source repository nằm trong allowlist.
- Commit/revision hợp lệ và có thể truy xuất.
- Builder identity thuộc danh sách tin cậy.
- Build workflow/version được phê duyệt.
- Build parameters không chứa giá trị ngoài policy.
- Materials và base image có digest, không chỉ tag mutable.
- Không có source branch hoặc workflow không được bảo vệ khi build production.
- Provenance predicate/schema được hỗ trợ.

### Kiểm tra SBOM

- SBOM tồn tại và gắn đúng subject digest.
- SBOM format/version được hỗ trợ.
- Component identity và version đủ để phân tích.
- Dependency graph có dữ liệu hợp lý.
- SBOM không rỗng bất thường hoặc thiếu runtime packages.
- Vulnerability scan được chạy trên đúng SBOM/artifact.
- License policy và prohibited component policy đạt.
- SBOM có thời điểm tạo và tool identity.

### Kiểm tra release context

- Release record tham chiếu đúng artifact digest.
- Digest được build và kiểm tra ở stage trước.
- Attestation references còn truy cập được.
- Policy version và scanner database version được ghi.
- Exception/waiver có owner, lý do và expiry.
- Deployment manifest dùng đúng digest đã xác minh.

Ví dụ promotion rule:

~~~yaml
apiVersion: platform.example/v1
kind: SupplyChainPromotionPolicy
metadata:
  name: production-artifact-policy
spec:
  subject:
    requireImmutableDigest: true
  provenance:
    required: true
    predicateType: https://slsa.dev/provenance/v1
    trustedBuilders:
      - https://platform.example/builders/isolated-container-builder
    allowedSourceRepositories:
      - https://git.example.com/team-commerce/order-api
    requireProtectedRevision: true
  sbom:
    required: true
    formats:
      - CycloneDX
      - SPDX
    requireRuntimeInventory: true
  signatures:
    requireArtifactSignature: true
    requireProvenanceSignature: true
    requireSbomAttestationSignature: true
  vulnerability:
    blockUnwaivedCritical: true
    maxHighCount: 0
  exceptions:
    requireOwner: true
    requireExpiry: true
  effect: deny-unless-all-checks-pass
~~~

Đây là policy minh họa. Ngưỡng vulnerability, builder allowlist, repository và schema phải được điều chỉnh theo risk appetite, SLO và quy tắc security của tổ chức. Không nên sao chép ngưỡng ví dụ thành policy production mà chưa có review.

### Không đồng nhất “SBOM tồn tại” với “artifact an toàn”

SBOM là inventory, không phải verdict bảo mật. Artifact có SBOM vẫn có thể chứa vulnerability nghiêm trọng, license không phù hợp hoặc dependency độc hại. Ngược lại, scanner không phát hiện vulnerability không chứng minh không có lỗ hổng. Promotion gate cần kết hợp SBOM với vulnerability intelligence, license policy, provenance trust và risk exception.

## Phát hiện vulnerability và quản lý thay đổi dependency

SBOM giúp tra cứu component khi một CVE mới được công bố. Nếu mỗi release gắn SBOM với digest, đội security có thể truy vấn artifact nào chứa package/version bị ảnh hưởng mà không phải đoán theo source branch.

Quy trình:

1. Nhận vulnerability advisory hoặc cập nhật vulnerability database.
2. Tìm component theo PURL, CPE hoặc định danh tương ứng trong SBOM.
3. Liệt kê artifact digest và release đang sử dụng component đó.
4. Xác minh package thực sự reachable/loaded nếu công cụ hỗ trợ; không tự kết luận chỉ từ presence.
5. Đánh giá severity, exploitability, exposure và compensating controls.
6. Tạo ticket/remediation hoặc exception có expiry.
7. Rebuild artifact từ dependency đã cập nhật.
8. Tạo SBOM và provenance mới.
9. Ký và xác minh attestation mới.
10. Promotion lại artifact mới theo policy.

Không sửa SBOM cũ để phản ánh dependency đã được cập nhật. SBOM là snapshot của artifact cụ thể; khi artifact đổi digest, phải tạo bằng chứng mới. Nếu advisory thay đổi nhưng artifact không đổi, có thể cập nhật vulnerability assessment riêng và liên kết với cùng SBOM digest.

### SBOM diff giữa hai release

So sánh SBOM của release cũ và mới giúp phát hiện:

- Component mới được thêm.
- Component bị loại bỏ.
- Version được nâng hoặc hạ.
- License expression thay đổi.
- Dependency graph thay đổi.
- Base image hoặc OS package thay đổi.
- Component bị thay bằng package khác có cùng vai trò.

Diff cần chuẩn hóa PURL/version và xử lý package alias. Không coi mọi component mới là rủi ro; cũng không bỏ qua component bị thay tên. Review các thay đổi quan trọng trước khi promotion, đặc biệt với crypto, authentication, serialization và network libraries.

## Liên kết với release record và service catalog

IDP nên lưu một release record làm điểm truy cập đến artifact và bằng chứng. Service catalog cho biết artifact thuộc service nào, owner team nào và đang được triển khai ở đâu.

Một release record có thể gồm:

- Service ID và owner team.
- Release ID/version.
- Artifact name và digest.
- Source repository và commit.
- Build run ID và builder identity.
- Provenance attestation reference/digest.
- SBOM attestation reference/digest.
- Artifact signature reference.
- Vulnerability/license assessment.
- Policy evaluation result và policy version.
- Deployment environment và thời điểm promotion.
- Waiver/exception reference nếu có.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: SoftwareRelease
metadata:
  releaseId: rel-order-api-4.8.0
  serviceId: svc-7f31
  ownerTeam: team-commerce
spec:
  source:
    repository: https://git.example.com/team-commerce/order-api
    revision: 4a1b2c3d
  build:
    runId: build-20261201-0415
    builderId: https://platform.example/builders/isolated-container-builder
  artifact:
    uri: registry.example.com/team-commerce/order-api
    digest: sha256:9f3a...c81d
    signatureRef: registry.example.com/attestations/order-api-signature
  evidence:
    provenance:
      predicateType: https://slsa.dev/provenance/v1
      digest: sha256:4c21...8b10
      reference: oci://registry.example.com/order-api-attestations/provenance
    sbom:
      format: CycloneDX
      digest: sha256:77ab...f921
      reference: oci://registry.example.com/order-api-attestations/sbom
  verification:
    policy: production-artifact-policy
    policyVersion: "3.2"
    result: PASSED
~~~

Đây là schema nội bộ minh họa. Reference và digest phải là giá trị thực do pipeline tạo. Release record nên bất biến hoặc có audit version; nếu kết quả verification thay đổi do policy mới, tạo evaluation record mới thay vì âm thầm ghi đè bằng chứng cũ.

### Từ build đến deployment

Khi deploy, controller hoặc deployment adapter cần lấy artifact digest từ release record đã được xác minh. Không resolve lại tag mutable ở thời điểm deploy. Deployment record lưu digest thực tế và liên kết ngược về release ID, provenance, SBOM và policy decision.

Điều này cho phép trả lời:

- Service nào đang chạy artifact có component bị ảnh hưởng?
- Artifact này được build từ commit nào?
- Builder nào tạo ra nó?
- SBOM nào mô tả đúng digest?
- Policy version nào đã cho phép promotion?
- Có waiver nào còn hiệu lực?
- Artifact nào cần rebuild hoặc rollback?

## Quản lý nhiều artifact trong một release

Một release có thể chứa nhiều artifact:

- Container image cho API.
- Worker image.
- Migration job image.
- Helm chart hoặc OCI package.
- Frontend bundle.
- CLI binary.
- Policy bundle hoặc template package.

Không nên tạo một SBOM duy nhất rồi gắn cho toàn bộ release nếu các artifact có nội dung khác nhau. Mỗi artifact cần digest và SBOM riêng; provenance có thể là per-artifact hoặc build attestation có nhiều subject nếu schema và quy trình hỗ trợ.

Release manifest tổng hợp các artifact:

| Artifact | Digest | SBOM | Provenance |
| --- | --- | --- | --- |
| order-api image | sha256:...a1 | sbom-api | provenance-api |
| order-worker image | sha256:...b2 | sbom-worker | provenance-worker |
| migration image | sha256:...c3 | sbom-migration | provenance-migration |
| Helm chart | sha256:...d4 | sbom-chart nếu phù hợp | provenance-chart |

Promotion chỉ thành công khi tất cả artifact bắt buộc đạt policy. Nếu chỉ một image bị thiếu provenance, release bundle không nên được coi là hoàn chỉnh.

## Bảo vệ chuỗi tạo bằng chứng

SBOM và provenance chỉ đáng tin khi pipeline tạo chúng được bảo vệ:

- Build chạy trên runner được quản lý và cô lập theo trust level.
- Workflow được bảo vệ khỏi thay đổi trái phép.
- Builder identity riêng, không dùng credential developer.
- Dependency và base image được pin bằng digest hoặc immutable version.
- Build parameters được kiểm soát và ghi vào provenance.
- Artifact được tạo một lần và promotion cùng digest qua các stage.
- SBOM generator và scanner được quản lý version.
- Attestation signing key hoặc keyless identity được bảo vệ.
- Quyền publish artifact/attestation giới hạn theo repository và service.
- Log không chứa token, signing key hoặc secret.
- Build output và attestation được lưu với retention phù hợp.

Nếu người dùng có thể sửa build workflow rồi yêu cầu builder ký provenance như bình thường, trust policy phải kiểm tra source revision và workflow path. Chỉ tin signer identity mà không ràng buộc workflow có thể cho phép một pipeline không được bảo vệ tạo artifact được coi là trusted.

### Tách quyền build, sign và promote

Có thể phân tách:

- Build worker tạo artifact và build metadata.
- Attestation service xác minh run context rồi ký provenance/SBOM statement.
- Release controller đánh giá policy.
- Deployment adapter chỉ triển khai digest đã được promotion.

Tách quyền giảm nguy cơ một job tùy ý vừa build, tự ký bằng key production, vừa tự promote. Với hệ thống nhỏ, các bước có thể cùng một nền tảng nhưng cần identity, permission và audit boundary rõ.

## Xử lý khi bằng chứng thiếu, sai hoặc không khớp

Promotion gate cần trả lý do cụ thể:

| Tình huống | Quyết định thường phù hợp |
| --- | --- |
| Không có SBOM | Block nếu policy yêu cầu SBOM |
| Không có provenance | Block artifact không chứng minh được nguồn gốc |
| Subject digest không khớp | Block; xem là evidence mismatch |
| Signature không hợp lệ | Block và cảnh báo security |
| Signer không thuộc trusted builder | Block hoặc quarantine |
| Source repository ngoài allowlist | Block |
| SBOM schema không hỗ trợ | Block hoặc yêu cầu regenerate theo format được hỗ trợ |
| SBOM thiếu runtime inventory | Block hoặc yêu cầu bổ sung theo policy |
| Vulnerability vượt ngưỡng | Block hoặc yêu cầu exception có owner/expiry |
| Attestation store tạm thời không truy cập | Retry có giới hạn; giữ release ở trạng thái pending |
| Evidence bị thu hồi | Block promotion và đánh giá release đang chạy |
| Policy evaluator không khả dụng | Fail closed cho production promotion |

Không tự động bỏ qua bằng chứng chỉ vì registry hoặc verifier tạm thời lỗi. Có thể retry hoặc chuyển trạng thái PENDING_VERIFICATION; không đánh dấu PASSED khi chưa xác minh.

## Vòng đời SBOM và provenance

Artifact có thể tồn tại lâu hơn build job. SBOM, provenance, signature và policy evaluation cần được lưu đủ lâu để phục vụ audit, incident response và vulnerability remediation.

Nên xác định:

- Retention theo loại artifact và môi trường.
- Cách lưu evidence khi artifact được mirror hoặc chuyển registry.
- Cách thu hồi signing identity hoặc đánh dấu key compromise.
- Cách đánh dấu attestation không còn được tin cậy.
- Cách cập nhật vulnerability assessment khi intelligence mới xuất hiện.
- Cách giữ release history và deployment mapping.
- Cách xử lý artifact bị xóa nhưng còn đang được triển khai.
- Cách truy xuất evidence cho release cũ.

Khi signing key bị compromise, cần xác định khoảng thời gian và artifact đã được ký bởi key đó, đánh giá transparency evidence và policy, rồi rebuild/re-sign khi phù hợp. Không chỉ rotate key mới rồi coi mọi chữ ký cũ tự động an toàn.

### Không sửa bằng chứng lịch sử

Provenance và SBOM mô tả một artifact tại một thời điểm. Nếu cần bổ sung dữ liệu, tạo attestation mới hoặc assessment mới có version, giữ lại tham chiếu tới bằng chứng cũ. Điều này giúp audit hiểu release đã được đánh giá bằng dữ liệu nào khi quyết định được đưa ra.

## Đo chất lượng liên kết evidence

Đội platform và security có thể theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Artifact digest coverage | Tỷ lệ release dùng digest bất biến thay cho tag-only |
| SBOM coverage | Tỷ lệ artifact phát hành có SBOM hợp lệ |
| Provenance coverage | Tỷ lệ artifact có provenance subject khớp |
| Attestation signature coverage | Tỷ lệ evidence có chữ ký được xác minh |
| Trusted builder compliance | Tỷ lệ build dùng builder/workflow được cho phép |
| Evidence lookup success | Tỷ lệ artifact có thể truy xuất đủ SBOM/provenance |
| SBOM completeness | Mức độ component/dependency inventory đạt yêu cầu |
| Promotion block rate | Tỷ lệ release bị block theo reason code |
| Evidence mismatch count | Số trường hợp digest, subject hoặc reference không khớp |
| Vulnerability remediation lead time | Thời gian từ advisory đến artifact đã sửa được phát hành |
| Stale evidence rate | Tỷ lệ release thiếu evidence hoặc policy assessment cần cập nhật |
| Deployment traceability | Tỷ lệ deployment truy ngược được về release và source commit |

Không tối ưu chỉ bằng cách đạt 100% số file SBOM được tạo. Cần đo SBOM gắn đúng digest, provenance từ builder tin cậy, signature verification và khả năng truy xuất ở promotion/deployment.

## Ví dụ end-to-end: phát hành order-api

Team-commerce tạo release 4.8.0 cho order-api qua Golden Path:

1. Developer merge commit đã qua review vào repository được bảo vệ.
2. CI pipeline chạy trên isolated builder với workflow version đã phê duyệt.
3. Builder lấy source commit và base image theo digest, build image và push lên registry.
4. Registry trả artifact digest bất biến.
5. Builder tạo provenance statement ghi source, commit, workflow, builder identity, materials và invocation.
6. SBOM generator quét final image, bao gồm application packages và OS packages, rồi tạo CycloneDX SBOM.
7. Attestation service xác minh build context, tạo attestation cho provenance và SBOM, ký bằng identity được tin cậy.
8. Registry/evidence store lưu hai attestation liên kết với artifact digest.
9. IDP tạo release record liên kết service ID, release ID, artifact digest, SBOM, provenance và signature references.
10. Promotion gate xác minh signer, subject digest, builder, source, SBOM schema, vulnerability và license policy.
11. Nếu tất cả điều kiện đạt, artifact digest được promote sang staging rồi production mà không build lại.
12. Deployment record lưu digest đang chạy và release ID để truy vết về source commit và component inventory.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant CI as Trusted CI Builder
    participant REG as Artifact Registry
    participant SB as SBOM Generator
    participant AT as Attestation Service
    participant IDP as IDP Release Control
    participant G as Promotion Gate
    participant DEP as Deployment Adapter
    D->>CI: Merge protected source revision
    CI->>REG: Push image
    REG-->>CI: Immutable artifact digest
    CI->>AT: Build context and materials
    CI->>SB: Scan final image
    SB-->>AT: SBOM for artifact digest
    AT->>AT: Create and sign attestations
    AT->>REG: Store provenance and SBOM evidence
    CI->>IDP: Register release and evidence references
    IDP->>G: Verify digest, signatures and policy
    G-->>IDP: Promotion decision
    IDP->>DEP: Deploy approved digest
    DEP->>REG: Pull exact digest
    DEP-->>IDP: Deployment record with digest
~~~

Nếu SBOM được tạo cho image digest khác, hoặc provenance ghi một commit khác với release record, gate phải block. Nếu tag 4.8.0 bị trỏ sang digest mới sau khi kiểm tra, deployment vẫn phải dùng digest đã được phê duyệt.

## Các lỗi thiết kế thường gặp

- **Gắn SBOM bằng tag mutable:** tag đổi có thể khiến SBOM mô tả nhầm artifact.
- **Tạo SBOM chỉ từ source manifest:** bỏ sót OS package hoặc runtime content trong final image.
- **Provenance do developer tự khai báo:** không có bằng chứng builder độc lập.
- **Không có subject digest:** attestation không ràng buộc với artifact cụ thể.
- **Ký nhưng không xác minh signer identity:** chữ ký hợp lệ từ builder không được phép vẫn có thể lọt qua.
- **Chỉ kiểm tra có file SBOM:** không kiểm tra schema, completeness hoặc artifact match.
- **Coi SBOM là security verdict:** bỏ qua vulnerability, license và exploitability assessment.
- **Build lại khi promotion:** artifact ở production có thể khác artifact đã được kiểm tra.
- **Không lưu attestation lâu dài:** mất khả năng truy vết sau khi CI job hết retention.
- **Mirror artifact nhưng bỏ referrers:** digest còn nhưng bằng chứng liên quan bị mất.
- **Một SBOM dùng cho nhiều artifact khác nhau:** không phản ánh chính xác component inventory.
- **Không kiểm tra multi-platform image:** SBOM có thể không khớp platform thực tế.
- **Không version hóa policy evaluation:** khó giải thích vì sao release từng được cho phép.
- **Không giữ lịch sử bằng chứng:** sửa SBOM/provenance cũ làm mất audit trail.
- **Fail open khi verifier lỗi:** production nhận artifact chưa được xác minh.

## Lộ trình triển khai

1. **Chuẩn hóa artifact identity:** dùng digest bất biến cho mọi release và deployment record.
2. **Tạo SBOM cho final artifact:** chọn SPDX hoặc CycloneDX và xác định component scope.
3. **Tạo build provenance:** ghi source, commit, builder, workflow, materials và invocation.
4. **Định nghĩa attestation contract:** subject digest, predicate type, schema version và producer identity.
5. **Bảo vệ signing identity:** KMS/HSM hoặc keyless workload identity, trust policy và rotation.
6. **Lưu evidence cùng artifact:** registry referrers hoặc evidence store có lookup theo digest.
7. **Tạo release record:** liên kết service, source, artifact, SBOM, provenance và signature.
8. **Xây promotion gate:** xác minh subject, signer, builder, source, SBOM, vulnerability và license.
9. **Triển khai cùng digest qua các stage:** không build lại khi promote.
10. **Tích hợp deployment traceability:** lưu digest thực tế và release ID vào catalog.
11. **Thiết lập vulnerability response:** tra cứu SBOM, tạo remediation, rebuild và phát hành evidence mới.
12. **Đo coverage và cải tiến:** theo dõi mismatch, missing evidence, trusted builder và lookup success.

Có thể bắt đầu với một Golden Path container service. Sau khi liên kết image digest, SBOM, provenance và signature hoạt động ổn định, mở rộng sang worker image, Helm chart, CLI binary và các artifact khác.

## Checklist trước khi promotion artifact

1. Artifact có digest bất biến và release record tham chiếu đúng digest không?
2. SBOM được tạo cho final artifact hay chỉ từ source manifest?
3. SBOM có component identity, version, dependency và metadata cần thiết không?
4. SBOM subject hoặc metadata có khớp artifact digest không?
5. Provenance có source repository, commit, builder, workflow, materials và invocation không?
6. Provenance subject có khớp cùng artifact digest không?
7. Provenance được tạo bởi builder được tin cậy hay chỉ do caller upload?
8. Artifact signature và attestation signatures có được xác minh không?
9. Signer identity, issuer, audience và workflow claims có nằm trong trust policy không?
10. Base image và dependency quan trọng có định danh bất biến không?
11. Vulnerability và license assessment có chạy trên đúng artifact/SBOM không?
12. Exception có owner, lý do và expiry không?
13. SBOM/provenance có thể truy xuất sau khi CI job kết thúc không?
14. Artifact mirror có giữ digest và evidence references không?
15. Deployment có dùng đúng digest đã được promotion không?
16. Release record có policy version và verification result không?
17. Multi-platform hoặc multi-artifact release có evidence riêng phù hợp không?
18. Khi verifier hoặc evidence store lỗi, promotion có chuyển sang pending/blocked không?
19. Có quy trình xử lý signing key compromise và evidence revocation không?
20. Có thể truy ngược từ deployment đến release, artifact, SBOM, provenance và source commit không?

## Kết luận

Liên kết thông tin xuất xứ và danh mục thành phần với artifact phát hành cần một định danh bất biến và một chuỗi bằng chứng có thể xác minh. Artifact digest là điểm neo; SBOM mô tả component inventory; provenance ghi source, builder, materials và quy trình build; attestation và signature ràng buộc các claim đó với identity tin cậy. Release record của IDP kết hợp các reference và kết quả policy, còn promotion gate xác minh trước khi artifact được triển khai.

Khi pipeline tạo SBOM từ final artifact, sinh provenance từ builder được quản lý, ký attestation, lưu evidence theo digest và promote cùng một digest qua mọi stage, đội platform có thể truy vết thành phần và nguồn gốc của phần mềm đang chạy. Điều này hỗ trợ điều tra vulnerability, đánh giá license, kiểm soát builder, phản ứng sự cố và chứng minh release tuân thủ policy của tổ chức.
