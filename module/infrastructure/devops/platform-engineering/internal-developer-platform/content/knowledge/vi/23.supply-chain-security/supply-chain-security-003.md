# Liên kết thông tin xuất xứ và danh mục thành phần với artifact phát hành

## 1. Tình huống mở đầu: đã quét, đã ký nhưng chưa biết đang triển khai cái gì

Đội `team-commerce` tạo dịch vụ `orders-api` bằng template chuẩn của **Internal Developer Platform (IDP)**. Pipeline chạy Software Composition Analysis (SCA), xuất Software Bill of Materials (SBOM), xây container image và tạo một file provenance mô tả source commit cùng build workflow. Sau đó release được gắn tag `v1.8.0`, đẩy vào registry và triển khai production.

Hai ngày sau, một advisory liên quan tới thư viện bên trong image xuất hiện. Nhóm bảo mật có ba câu hỏi: **image đang chạy chứa thư viện nào**, **image đó được tạo từ source/build nào**, và **bằng chứng SBOM/provenance có thực sự thuộc về cùng image đang chạy không**? Nếu các báo cáo chỉ mang tên `orders-api:latest`, lưu trong một job CI đã hết hạn hoặc được tạo trước lần rebuild cuối, tổ chức không trả lời được chắc chắn.

Đây là một vấn đề **liên kết bằng chứng với artifact** chứ không chỉ là "chạy thêm scanner".

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** để developer tự tạo dịch vụ, cấp tài nguyên và triển khai theo *golden paths*, với service catalog, template, self-service API, chính sách bảo vệ, vận hành và cách đo trải nghiệm nhà phát triển. Ở chương **An toàn chuỗi cung ứng**, nền tảng cần đưa thông tin **xuất xứ** và **danh mục thành phần** thành một phần có thể xác minh của **mỗi artifact được phát hành**, không phải hai tệp báo cáo rời rạc.

**Nguyên tắc cốt lõi:** phải chứng minh rằng **SBOM này, provenance này, kết quả kiểm tra này và chữ ký này cùng nói về đúng tập byte artifact được phát hành và triển khai**, trong phạm vi chính sách xác minh cụ thể. Một tài liệu SBOM có tồn tại không có nghĩa nó đúng; một provenance đã ký không có nghĩa mọi dependency an toàn; một tag release không bảo đảm nội dung bất biến.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt artifact, release, digest, SBOM, provenance, attestation, signature và policy decision.
2. Thiết kế chuỗi nhận diện **source revision → trusted build → artifact digest → evidence → promotion → deployed digest**.
3. Tạo và quản lý SBOM phù hợp với source, build environment, runtime artifact và từng kiến trúc.
4. Xác minh provenance, signer identity, builder, subject digest và trust roots theo phạm vi cho phép.
5. Lựa chọn phương án gắn evidence với OCI artifacts hoặc evidence store, xử lý trường hợp di chuyển registry/air-gapped.
6. Bảo vệ pipeline khỏi artifact substitution, mutable tag, metadata swapping và dùng nhầm evidence của bản khác.
7. Sử dụng bằng chứng cho admission, audit, inventory, vulnerability response và self-service UX trong IDP.
8. Kiểm thử và đo độ bao phủ, tính chính xác cùng khả năng phục hồi của chuỗi bằng chứng.

## 2. Ngữ nghĩa của sáu đối tượng thường bị đánh đồng

| Đối tượng | Điều nó mô tả | Không nên suy ra |
| --- | --- | --- |
| **Source revision** | Snapshot của code/config tại một commit có thể xác định | Binary chắc chắn tương ứng commit nếu chưa chứng thực build |
| **Artifact** | Byte cụ thể: container image, package, binary, chart hoặc template bundle | Nội dung an toàn hoặc người phát hành đáng tin |
| **Release** | Phiên bản sản phẩm được công bố với tập artifact, release notes và phạm vi hỗ trợ | Tất cả artifact trong release có cùng digest hoặc đã triển khai |
| **SBOM** | Thành phần phần mềm và quan hệ được công cụ/người tạo ghi nhận | Danh mục đầy đủ, không có CVE hoặc license hợp lệ |
| **Build provenance** | Tuyên bố/bằng chứng về nguồn, builder, workflow và quá trình tạo artifact | Source/build không chứa code độc hại |
| **Attestation/signature** | Cơ chế gắn một phát biểu hoặc digest với danh tính ký có thể kiểm tra | Signer tự động thuộc trust policy hoặc phát biểu luôn đúng |

**Policy assessment** là đối tượng thứ bảy đáng lưu: nó ghi rằng tại thời điểm xác định, một tập evidence cho **đúng artifact và môi trường** đã đạt hay không đạt những rule nào. Đây là **quyết định có điều kiện**; không phải tính chất vĩnh viễn của artifact.

### Ví dụ về một câu khẳng định đúng phạm vi

> Artifact `registry.example.internal/team-commerce/orders-api@sha256:…` được xây từ commit đã chỉ định bởi builder được chấp thuận; có SBOM gắn với digest đó; việc kiểm tra release theo policy phiên bản 7 đã PASS tại thời điểm đánh giá. Triển khai production vẫn phải kiểm tra quyền, revocation và policy áp dụng khi deploy.

Câu này chính xác hơn "image đã scan nên an toàn".

## 3. Hình thành đồ thị liên kết, không phải một thư mục chứa các tệp JSON

Thông tin chuỗi cung ứng là **một đồ thị quan hệ**. Mỗi mối liên kết cần khóa định danh và nguồn bằng chứng.

~~~mermaid
flowchart TD
    SRC["Repository + immutable commit"] --> BUILD["Trusted build workflow / builder identity"]
    INPUT["Dependency resolution + build inputs"] --> BUILD
    BUILD --> OUT["Artifact digest A"]
    OUT --> SBOM["SBOM: subject A"]
    OUT --> PROV["Provenance: subject A"]
    OUT --> SCAN["Scan result: subject A"]
    OUT --> SIGN["Signature / signed attestations"]
    SBOM --> DEC["Release policy assessment"]
    PROV --> DEC
    SCAN --> DEC
    SIGN --> DEC
    DEC --> REL["Release manifest / catalog"]
    OUT --> REL
    REL --> PROMOTE["Promotion by digest"]
    PROMOTE --> ADM["Environment admission: reverify"]
    ADM --> DEP["Deployment observed digest"]
    DEP --> INVENTORY["Service catalog + runtime inventory"]
~~~

**Không phải một mũi tên trên sơ đồ đều cần một microservice.** Có thể lưu evidence dưới dạng OCI referrers, artifact store hoặc database quan hệ. Tuy nhiên, ít nhất mỗi quan hệ phải trả lời được:

- **Subject**: bằng chứng này nói về artifact nào?
- **Issuer/producer**: ai tạo evidence và bằng cách nào?
- **Integrity**: bằng chứng có bị thay đổi hoặc tráo đổi không?
- **Scope**: loại kiểm tra này đủ cho môi trường/capability nào?
- **Time**: tạo, ký và đánh giá khi nào?
- **Verification**: ai/điểm nào xác minh, dựa vào trust roots/policy nào?
- **Consumption**: release, deployment và service nào đã thực sự dùng artifact?

Nếu thiếu subject digest, một SBOM đúng định dạng vẫn có thể bị ghép nhầm vào image khác.

## 4. Artifact identity: tên, version và digest phục vụ ba mục đích khác nhau

Một artifact có thể được nhắc đến bằng tên repo, tag/version hoặc digest:

~~~text
registry.example.internal/team-commerce/orders-api
registry.example.internal/team-commerce/orders-api:v1.8.0
registry.example.internal/team-commerce/orders-api@sha256:<digest-of-artifact>
~~~

Trong ví dụ này `<digest-of-artifact>` là ký hiệu giải thích, **không phải digest dùng được**.

| Định danh | Phục vụ | Điểm yếu |
| --- | --- | --- |
| Repository/package name | Khám phá, ownership, quyền truy cập | Không chỉ ra bản cụ thể |
| Semantic version | Release notes, compatibility, hỗ trợ người dùng | Tag/version có thể bị ghi đè nếu không khóa |
| Git branch/tag | Chọn source thuận tiện | Reference có thể di chuyển |
| Commit hash | Snapshot source có thể tra cứu | Chưa chứng minh artifact được build từ snapshot ấy |
| Content digest | Ràng buộc **byte** cụ thể qua băm mật mã | Không tự chứng minh publisher, build hay mức độ an toàn |
| Release ID | Gom nhiều artifact, metadata và chính sách phát hành | Cần liệt kê digests con rõ ràng |

**Đừng lấy `latest` hoặc `stable` làm khóa liên kết SBOM/provenance cuối cùng.** Khi tag di chuyển, báo cáo có thể chỉ vào một nội dung khác. Version là cách con người gọi release; **digest là điểm neo của bằng chứng nội dung**.

### Tính đúng của digest

Một digest kiểu `sha256` được tính trên **đối tượng và biểu diễn byte xác định**. Không nên tự lấy hash của file Dockerfile, rồi coi đó là digest của image. Với OCI, đối tượng có thể là index hoặc manifest; digest của một đối tượng không thay thế digest đối tượng khác.

## 5. Container image OCI: index, manifest, config và layer có quan hệ nhưng không cùng digest

Một image multi-platform có thể được phát hành bằng **OCI image index** trỏ tới nhiều image manifest theo kiến trúc, mỗi manifest lại tham chiếu config và layer blobs.

~~~mermaid
flowchart TD
    IDX["Image index digest I"] --> AMD["linux/amd64 manifest digest A"]
    IDX --> ARM["linux/arm64 manifest digest B"]
    AMD --> C1["Config + layers cho amd64"]
    ARM --> C2["Config + layers cho arm64"]
    IDX --> REL["Release-level evidence subject I"]
    AMD --> SA["Platform SBOM subject A"]
    ARM --> SB["Platform SBOM subject B"]
~~~

Điều cần quyết định sớm:

- Release dùng **index digest** để đại diện sản phẩm multi-platform hay dùng một manifest digest riêng?
- SBOM bao phủ **toàn bộ index**, từng platform hay một tập artifacts?
- Trình xác minh admission kiểm tra index, manifest được chọn để chạy hay cả hai theo policy?
- Runtime inventory ghi **deployed reference và resolved manifest digest** nào?
- Nếu image chỉ hỗ trợ một kiến trúc, model có được đơn giản hóa mà không nhầm lẫn?
- Khi bổ sung `arm64`, có build/release và evidence mới hay vẫn dùng bản cũ?

**Một SBOM của `amd64` không được mặc nhiên coi là SBOM cho `arm64`.** OS packages hoặc binary có thể khác. Một signature chỉ gắn index có thể đủ cho một số quyết định identity nhưng **không chứng minh chi tiết thành phần của từng manifest** trừ khi policy/evidence giải thích rõ phạm vi.

## 6. Thời điểm sinh SBOM: trước hay sau khi build?

Cần phân biệt **bốn phạm vi khác nhau**.

| Loại inventory | Đối tượng | Có thể chứa | Không nhất thiết chứa |
| --- | --- | --- | --- |
| **Source SBOM** | Source repo/revision | Package manifest, lockfile, module references | Tập package thực của image |
| **Build environment SBOM** | Toolchain/runner/build image | Compiler, build plugins, tool dependencies | Chỉ runtime dependencies |
| **Artifact/runtime SBOM** | Image/package/binary cuối | Runtime libs, OS packages, file/binaries | Tool đã bị loại trong multi-stage build |
| **Deployment inventory** | Dịch vụ đang chạy | Digest đã deploy, sidecars/agents/config resources | Mọi dependency ở source/build stage |

Không thể chọn một loại SBOM rồi tuyên bố nó trả lời mọi câu hỏi. **Artifact SBOM** là trọng tâm của bài vì cần gắn vào **byte phát hành**. Tuy nhiên, build-time dependency vẫn quan trọng cho tấn công vào compiler/toolchain; có thể cần một SBOM hoặc provenance materials riêng.

### Ví dụ khác biệt trong multi-stage build

Dockerfile build Node.js với công cụ phát triển ở stage đầu, copy output tối thiểu sang stage runtime. SBOM lấy từ package manifest có thể chứa test/build dependencies; SBOM quét final image có thể không chứa chúng, nhưng lại có OS libraries được image base mang theo.

Hai kết quả **không nhất thiết mâu thuẫn**. Chúng là các khẳng định về **hai subject/phạm vi khác nhau**. IDP cần ghi scope rõ để người đánh giá không đòi mọi package trong source phải hiện trong runtime image, hoặc bỏ qua rủi ro build environment.

## 7. SPDX và CycloneDX: dùng chuẩn trao đổi, nhưng phải định nghĩa chất lượng

**SPDX** và **CycloneDX** là những định dạng phổ biến cho SBOM. Hai hệ sinh thái có cách mô hình hóa và tính năng riêng; chọn định dạng dựa trên công cụ, policy, đối tượng và khả năng trao đổi. Không giả định mọi phiên bản hoặc converter hỗ trợ đầy đủ mọi quan hệ.

### Các thành phần nội dung nên hiểu

- Danh tính SBOM document: format/spec version, generation time, creator/tool.
- **Subject**: artifact hoặc package root mà inventory mô tả.
- Component identity: name, version, package ecosystem, identifiers.
- Hash hoặc integrity metadata khi nguồn cung cấp đáng tin.
- Dependency/relationship edges.
- License metadata và thông tin nguồn, khi có.
- Evidence về phạm vi/độ bao phủ, các thành phần chưa biết.
- Liên kết riêng tới artifact digest hoặc release manifest.

### Package URL (purl), CPE và bom-ref/SPDXID không thay artifact digest

| Định danh | Vai trò |
| --- | --- |
| **purl** | Chỉ ra một package trong ecosystem/version cụ thể theo cú pháp chuẩn |
| **CPE** | Định danh sản phẩm/platform trong một số hệ thống advisory; matching có thể mơ hồ |
| **CycloneDX bom-ref** | Tham chiếu nội bộ giữa các thành phần của một BOM |
| **SPDXID / element identifier** | Tham chiếu phần tử và quan hệ trong tài liệu SPDX |
| **Cryptographic file/hash** | Ràng buộc nội dung của đối tượng được hash theo thuật toán |
| **OCI digest** | Định danh manifest/index/blob OCI cụ thể |

Khi tham chiếu vulnerability advisory, cần ghi nhận **confidence của package matching**. CPE hoặc tên package khớp tương đối không đồng nghĩa có bằng chứng chắc chắn rằng runtime đang chứa thành phần có thể khai thác.

## 8. Ví dụ SBOM giản lược và phạm vi của nó

Đoạn sau minh họa **các trường thông tin cần suy nghĩ**, không phải tài liệu CycloneDX/SPDX hoàn chỉnh để đưa vào tool sản xuất:

~~~json
{
  "format": "illustrative-sbom",
  "schemaVersion": "1",
  "documentId": "sbom-orders-api-release-180",
  "subject": {
    "artifactType": "oci-image-manifest",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST",
    "platform": "linux/amd64"
  },
  "generatedAt": "2026-12-01T08:00:00Z",
  "generator": {"name": "approved-image-sbom-generator", "version": "example"},
  "components": [
    {"id": "pkg-1", "name": "example-runtime", "version": "1.2.0", "type": "library"},
    {"id": "pkg-2", "name": "example-os-lib", "version": "4.1", "type": "os-package"}
  ],
  "relationships": [
    {"from": "root-image", "to": "pkg-1", "type": "contains"},
    {"from": "root-image", "to": "pkg-2", "type": "contains"}
  ],
  "coverage": {"scope": "final-runtime-image", "completeness": "tool-dependent"}
}
~~~

Các package và phiên bản đều **giả định**; chuỗi digest là placeholder **không hợp lệ**. Triển khai thật nên xuất SBOM bằng công cụ hỗ trợ định dạng chuẩn, gắn digest thực và xác minh kiểu dữ liệu theo schema tương ứng.

### Dễ nhầm "đầy đủ" và "chưa biết"

Nếu scanner không nhận diện một binary tự build, nó có thể không xuất hiện hoặc chỉ xuất hiện dưới dạng file. Không nên ghi `100% complete` khi chưa có phương pháp kiểm tra độ bao phủ. Cần nêu những giới hạn: dynamic linking, binary vendoring, language packages, generated code, transitive dependencies hoặc artifact được tải khi runtime.

## 9. Kỹ thuật sinh SBOM cho đúng artifact

Một quy trình thực dụng:

1. Build final image/package trong **trusted build environment**.
2. Lấy digest của output thực từ registry/build output.
3. Sinh SBOM **trên đúng artifact hoặc đối tượng có thể đối chiếu**; nếu sinh từ source thì ghi phạm vi riêng.
4. Kiểm tra syntax/schema của SBOM.
5. Đảm bảo root/subject metadata liên kết đúng digest và loại artifact.
6. So sánh inventory với dependency lockfile/build outputs khi có ích để tìm lỗ hổng coverage.
7. Ghi SBOM generator version, thời điểm và input scope.
8. Bảo vệ integrity của SBOM (chữ ký/attestation/evidence store theo policy).
9. Lưu SBOM có thể tìm theo digest lâu hơn tuổi thọ CI job.
10. Đưa **SBOM reference** vào release manifest, portal và API.

### Tránh hai sự nhầm lẫn

- **SBOM tồn tại** không bảo đảm package enumeration đúng hoặc đủ.
- **SBOM gắn digest** không chứng minh tự nó do pipeline đáng tin tạo; cần xác minh **producer identity và integrity của SBOM/evidence**, nhất là khi dùng để quyết định admission.

Một đơn vị kiểm thử hữu ích là: cùng digest nhưng tool khác nhau có thể cho số components khác nhau. Chính sách không nên vội kết luận một tool sai chỉ vì số lượng khác; phải xét **phạm vi, chiến lược phát hiện và nhận diện thành phần**.

## 10. Provenance: "ai tạo", "từ đâu" và "bằng quy trình nào"

Build provenance cung cấp thông tin để liên kết artifact với **source và môi trường xây dựng**:

- Source repository và **immutable commit/revision**.
- Workflow hoặc build definition được áp dụng.
- Builder identity và trust boundary của build platform.
- Inputs/materials/dependencies được khai báo hoặc quan sát theo định dạng.
- Build invocation/environment metadata trong giới hạn được cung cấp.
- Output subject: **artifact name và digest**.
- Attestation producer, signature và identity claims.
- Thời điểm/nguồn xác minh và policy version.

### Không suy luận provenance từ tên image

Image `orders-api:v1.8.0` có label `org.opencontainers.image.revision=a1b2c3`. Label đó hữu ích cho tra cứu, nhưng nếu chỉ là nội dung mà người build có thể tự đặt, nó **chưa chứng minh** image được build từ commit ấy. Cần **bằng chứng được phát hành bởi builder được tin cậy**, gắn với digest và kiểm tra signature/identity.

### Không đồng nhất độ tin cậy của repository và builder

Repo có branch protection tốt nhưng build worker có quyền tải dependency từ nguồn không kiểm soát vẫn có rủi ro. Ngược lại, một builder có danh tính hợp lệ có thể được yêu cầu xây source chưa review. Policy phải xét **cả source identity/revision và builder/workflow** theo từng cấp rủi ro.

## 11. Attestation: phát biểu có cấu trúc về một subject

Một mô hình phổ biến là **in-toto Statement**, có subject và predicate; **SLSA provenance** là một dạng provenance có cấu trúc phù hợp hệ sinh thái cụ thể. Chức năng của attestation là cho máy hiểu **phát biểu gì được đưa ra, nói về artifact nào và bởi ai**, không phải chỉ đính kèm file PDF cho người đọc.

Ví dụ **cấu trúc minh họa tương tự** statement, chưa đầy đủ để xác minh thật:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.internal/team-commerce/orders-api",
      "digest": {"sha256": "REPLACE_WITH_REAL_64_HEX_DIGEST"}
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build/container",
      "externalParameters": {
        "sourceRevision": "commit-abc123"
      },
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {"id": "https://builder.example.internal/approved-release"}
    }
  }
}
~~~

**Đây không phải một SLSA provenance đầy đủ hay bằng chứng thực**: digest, buildType, revision và phần còn thiếu là placeholder. Khi triển khai, dùng generator/verifier chính thức tương thích phiên bản predicate, không tự chế JSON rồi gọi là provenance đã xác minh.

### Điều verifier cần kiểm tra

1. Envelope/signature hoặc kênh bảo vệ integrity của attestation.
2. Trust root và danh tính người ký/attester.
3. `_type` và `predicateType` đúng định dạng được policy chấp nhận.
4. **Subject digest khớp artifact đang đánh giá**.
5. Builder identity/workflow/source repo nằm trong allow policy cho capability/environment.
6. Những thuộc tính bắt buộc của predicate có mặt và đúng semantics.
7. Evidence không bị revoke hoặc trái chính sách phiên bản.
8. Quyết định cuối cùng có scope, thời điểm và audit.

**Việc đọc JSON và thấy chuỗi `builder.id` đúng là chưa phải xác minh provenance.** Phải kiểm tra tính xác thực của phát biểu và quyền của bên phát biểu.

## 12. Chữ ký artifact và chữ ký attestation không phải một

Có thể có:

- **Artifact signature**: ký content digest hoặc một artifact descriptor theo cơ chế được chọn.
- **Attestation signature**: bảo vệ phát biểu SBOM/provenance/policy assessment gắn với một subject.
- **Release manifest signature**: bảo vệ danh sách artifacts/evidence refs của một release.
- **Repository commit/tag signature**: liên quan tới source/change history.

Các chữ ký **không hoán đổi lẫn nhau** nếu policy không định nghĩa quan hệ đủ mạnh. Một signed commit không chứng minh image tương ứng; một signed image không chứng minh SBOM liệt kê đúng package; một signed SBOM không bảo đảm runtime đang chạy đúng image đó.

### Ba điều kiện trước khi chấp nhận một chữ ký

| Điều kiện | Câu hỏi |
| --- | --- |
| **Cryptographic validity** | Signature có khớp message/digest mà nó bảo vệ? |
| **Identity trust** | Signer/issuer/key có thuộc policy cho artifact type và scope? |
| **Semantic binding** | Message được ký có ràng buộc **đúng artifact, release, workflow** cần dùng? |

Nếu thiếu một trong ba, câu "signature verified" có thể gây hiểu nhầm. Từ `PASS` trên portal phải mô tả **kiểm tra nào đã đạt**, không ngầm bảo đảm toàn bộ chuỗi.

## 13. Quy trình ký và trust roots

Một hệ thống ký có thể dựa vào khóa được quản lý, KMS/HSM, chứng chỉ ngắn hạn từ workload identity hoặc cơ chế tương đương. Chọn phương pháp theo mô hình tin cậy của tổ chức.

### Thiết kế danh tính cho builder/publisher

- Dùng workload identity của pipeline phát hành, hạn chế theo repo/ref/workflow.
- Tránh private signing key nằm lâu trong repository hoặc secret CI dùng chung mọi job.
- Tách job xử lý untrusted pull request khỏi job có quyền publish/ký.
- Kiểm soát ai có quyền thay build workflow, issuer trust policy và registry permissions.
- Có kế hoạch key/certificate rotation và revocation.
- Ghi provenance của **đường phát hành** chứ không chỉ code ứng dụng.
- Test verifier tại điểm release/admission, không chỉ kiểm tra khi pipeline vừa ký.

### Nếu sử dụng hệ thống keyless

Cơ chế ký bằng chứng chỉ ngắn hạn có thể giảm quản trị private key dài hạn, nhưng **không loại bỏ việc xác minh identity, issuer, thời điểm/trust evidence và điều kiện chính sách**. Không mặc định bất kỳ chữ ký keyless nào cũng chấp nhận được.

Không cần mọi developer hiểu chi tiết trust root. IDP nên tự thực thi và khi chặn thì giải thích: "Artifact được ký, nhưng danh tính phát hành không nằm trong danh sách được phép cho production."

## 14. Ràng buộc bằng chứng chính xác với subject digest

Một ví dụ đơn giản:

~~~text
Image digest A
  +-- SBOM subject A          PASS
  +-- Provenance subject A    PASS
  +-- Signature on A          PASS
  +-- Policy assessment A     PASS

Image digest B
  +-- SBOM subject A          NOT APPLICABLE
  +-- Provenance subject A    NOT APPLICABLE
  +-- Signature on A          NOT APPLICABLE
~~~

Nếu source commit trùng nhưng build B có khác biệt một byte, B có **digest khác** và phải được đánh giá theo bằng chứng ràng buộc với B. Không "di chuyển" SBOM/attestation từ A sang B chỉ bằng đổi tên tệp.

### Kiểm tra ở hai chiều

**Từ artifact → evidence:** truy vấn registry/evidence store theo digest và xác minh tất cả subject/evidence tương ứng.

**Từ evidence → artifact:** xem evidence trỏ tới digest nào, tìm đúng bytes và đối chiếu registry đã có hoặc tài nguyên đang chạy.

Trong cả hai chiều, đừng coi URL đến tệp báo cáo như bằng chứng cryptographic binding. URL có thể đổi nội dung; phải có digest/signature/reference có khả năng kiểm tra.

## 15. Phát hành theo digest, không theo kết quả scan của tag mutable

Trình tự không an toàn:

1. Scan image `orders-api:release-candidate`.
2. Tạo SBOM cho nội dung tại thời điểm đó.
3. Ghi `PASS` trong CI.
4. Một job khác đẩy nội dung mới vào cùng tag.
5. GitOps kéo tag và triển khai digest B.

**Kết quả PASS của digest A không áp dụng cho B.** Đây là lỗi *time-of-check/time-of-use (TOCTOU)*.

### Trình tự đáng tin hơn

1. Build final artifact, tính/lấy **digest A**.
2. Sinh SBOM/provenance/scan evidence với **subject A**.
3. Xác minh integrity, signer và policy cho A.
4. Cố định release manifest với `artifactDigest=A`.
5. Promotion bằng reference tới A, không tự rebuild dưới cùng tên.
6. Admission hoặc deployment controller xác minh **actual digest A** tại điểm tiêu thụ.
7. Runtime inventory ghi digest thực đã áp dụng.
8. Nếu có thay đổi build, tạo digest B và chuỗi evidence mới.

Một tag có thể tiếp tục tồn tại như **bí danh thân thiện**, nhưng không được dùng thay khóa subject của bằng chứng.

## 16. Nơi lưu evidence: cùng registry hay kho metadata riêng?

Không có một lựa chọn triển khai áp dụng cho mọi IDP. Quan trọng là **truy xuất theo digest, integrity và retention**.

| Phương án | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **OCI artifact/referrers** gắn với image | Tự nhiên cho container registry, có thể truy vấn evidence theo subject | Registry/copy tool cần hỗ trợ và bảo toàn referrer graph |
| **Evidence store riêng** | Thống nhất nhiều artifact types và retention | Phải có khóa subject digest, signer và integrity riêng |
| **CI artifact storage** | Dễ tạo ban đầu | CI job hết hạn, URL khó ổn định, dễ mất linkage khi promote |
| **Release manifest có evidence refs** | Gom multi-artifact release, dễ audit | Refs phải immutable và kiểm tra được; không tin manifest tự khai |
| **Source repository** | Thuận tiện review | Không bảo đảm nội dung SBOM trùng final built artifact |

Một kiến trúc tốt có thể **kết hợp** OCI referrers để gắn evidence với image, release metadata store để tìm kiếm, và archive có retention phù hợp. Không nhất thiết nhân đôi mọi byte nếu có content-addressed storage tin cậy.

### OCI referrers và artifacts liên quan

Trong hệ sinh thái OCI, artifact có thể tham chiếu một **subject** là manifest/index digest. Cơ chế registry discovery/referrers giúp tìm những tài liệu liên quan. Công cụ sao chép, cleanup và retention phải được kiểm thử: **copy image không đương nhiên có nghĩa SBOM và provenance referrers đã được copy**.

Khi registry hoặc tooling không hỗ trợ đầy đủ, có thể dùng phương án lưu/truy xuất khác, nhưng **không được bỏ ràng buộc subject digest**.

## 17. Release manifest: gói các đầu ra và bằng chứng thành một đơn vị phát hành

Một release có thể gồm image, Helm chart, config bundle, plugin, template và nhiều platform variants. Nên có một **release manifest/bill of release** ghi rõ **tập immutable artifact references** và evidence links.

Ví dụ mô hình **tưởng tượng**:

~~~yaml
apiVersion: idp.example.internal/v1
kind: ReleaseRecord
metadata:
  releaseId: orders-api-1.8.0
  serviceRef: team-commerce/orders-api
spec:
  source:
    repository: https://git.example.internal/team-commerce/orders-api
    revision: commit-abc123
  artifacts:
    - id: runtime-image-index
      kind: oci-image-index
      repository: registry.example.internal/team-commerce/orders-api
      digest: "sha256:REPLACE_WITH_VALID_DIGEST"
      evidence:
        sbom:
          ref: "evidence://sbom/orders-api-index-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
        provenance:
          ref: "evidence://provenance/orders-api-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
        signature:
          ref: "evidence://signature/orders-api-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
    - id: deployment-chart
      kind: helm-chart
      digest: "sha256:REPLACE_WITH_CHART_DIGEST"
      evidence:
        provenance:
          ref: "evidence://provenance/orders-chart-180"
  assessment:
    policyId: standard-service-release
    policyVersion: "7"
    decision: PASS
    evaluatedAt: "2026-12-01T08:15:00Z"
~~~

**Đây là schema ví dụ, các URI và digest không có thật, không thể dùng để cài đặt.** Triển khai thực phải khai báo **manifest identity/integrity** và signed release record nếu manifest đóng vai trò quyết định phát hành.

### Không ký một manifest mơ hồ

Nếu release manifest chỉ ghi `image:orders-api:v1.8.0` mà không có digest, bản ghi không chứng minh phiên bản nào đã được đánh giá. Nếu manifest có digest nhưng không được bảo vệ integrity, kẻ có quyền sửa metadata có thể tráo cặp artifact/evidence. Do đó bản ghi cần **immutable data và validation ở mỗi lần consume**.

## 18. Multi-architecture release: không để coverage biến mất sau một lần ký index

Giả sử `orders-api` được xây cho `linux/amd64` và `linux/arm64`. Runtime image trên mỗi kiến trúc có thể chứa package và binary khác nhau. Nên thiết kế **evidence coverage** minh bạch:

| Subject | Bằng chứng phù hợp | Có thể khẳng định |
| --- | --- | --- |
| Index digest I | Release-level provenance/signature và manifest inventory | Index nào đã được phát hành |
| Manifest digest A | SBOM + scan cho amd64, attestation phù hợp | Thành phần/known vulnerabilities của image amd64 |
| Manifest digest B | SBOM + scan cho arm64, attestation phù hợp | Thành phần/known vulnerabilities của image arm64 |
| Source commit C | Source SAST, secret scan và review evidence | Những kiểm tra nào đã chạy trên source C |
| Deployed workload D | Runtime observed index/manifest digest | Node/workload thực sự kéo image nào |

Một release-level summary có thể tổng hợp kết quả từ A và B, nhưng phải ghi **kiến trúc nào đã bao phủ, kiến trúc nào thiếu evidence**. Nếu admission chỉ kiểm tra index signature còn runtime kéo manifest B chưa được quét, điều này cần được policy chấp nhận có ý thức hoặc chặn.

### Tình huống mở rộng platform

Hôm nay release chỉ có amd64. Ngày mai thêm arm64 dưới cùng semantic version; index digest mới và evidence mới phải được xét. Không đơn giản tái dùng `SBOM_PASS` của amd64 cho platform mới.

## 19. Cùng source commit nhưng hai build không nhất thiết giống nhau

Việc tái build từ cùng commit có thể tạo artifact khác vì:

- Lockfile/dependency registry thay đổi hoặc resolution không được pin.
- Base image tag đổi digest.
- Build timestamp hoặc build metadata khác.
- Toolchain/compiler/build plugin thay đổi.
- Nondeterministic file ordering/compression hoặc generated outputs.
- Build secrets/feature flags/environment differences.
- Runner compromise hoặc dependency chưa được kiểm soát.

**Reproducible build** là một mục tiêu mạnh khi có thể đạt; hai build độc lập tạo cùng bytes giúp tăng độ tin cậy, nhưng không phải mọi workflow hiện tại đều reproducible hoàn toàn.

### Cách dùng khái niệm đúng

- Provenance **ghi nhận** các đầu vào và quá trình build theo mức bảo đảm thực.
- Artifact digest **định danh kết quả**.
- Reproducibility tests có thể tăng assurance, nhưng **không thay** signer/identity/policy.
- Nếu rebuild tạo digest khác, **phải có evidence riêng** cho digest mới, dù source giống.
- Các phụ thuộc cần pin nguồn và version để giảm biến động bất ngờ.

Đừng tuyên bố build reproducible chỉ vì version của ứng dụng không đổi.

## 20. Chọn phạm vi kiểm tra theo loại artifact

| Artifact | Evidence cần cân nhắc | Điểm khác biệt |
| --- | --- | --- |
| **OCI image** | Final-image SBOM, scan, provenance, signature | Index/manifest, OS packages, runtime deps |
| **Language package** | Package SBOM, dependency/lock metadata, provenance, signature | Package registry identity và install scripts |
| **Executable/binary** | SBOM theo khả năng, provenance, hash/signature | Static/dynamic libs có thể khó nhận diện |
| **Helm chart** | Chart digest, source/build provenance, config/IaC policy | Chart có thể tham chiếu image digest riêng |
| **Terraform module** | Module source/version, provider dependencies, policy results | Plan/apply context và cloud effects |
| **Service template** | Bundle digest, provenance, dependency/hook assessment | Phải quét cả **generated repo** sau scaffolding |
| **Backend plugin** | Package/image SBOM, provenance, permissions attestation | Runtime API scopes, isolation, egress |
| **Integration connector** | Adapter binary/package, provenance, OAuth/webhook policy | Host identity, token scopes và dữ liệu trao đổi |

**Một artifact có thể chứa tham chiếu tới artifact khác.** Ví dụ Helm chart được ký nhưng image nó triển khai chưa được kiểm chứng. Cần liên kết **chart digest → declared image digest → actual deployed image digest** rồi kiểm tra từng đối tượng theo policy. Không suy ra mọi image có chữ ký chỉ vì chart đã ký.

## 21. Tính tin cậy của scanner/generator cũng là một mắt xích

Nếu SBOM generator chạy trong job không đáng tin, attestation producer do người dùng tự chỉnh hoặc scan result được lưu trong artifact có thể sửa, gate có thể bị qua mặt bằng **bằng chứng giả**.

### Quy tắc bảo vệ quá trình tạo evidence

1. Chạy các bước tạo evidence trong môi trường CI/build có identity được quản trị.
2. Pin/kiểm soát phiên bản scanner, SBOM generator, signing tool và reusable workflow.
3. Tách secret và quyền ký khỏi job chạy mã PR chưa được review.
4. Bảo đảm outputs `SBOM/provenance/scan` gắn với **subject artifact đã kiểm tra**.
5. Ngăn job khác ghi đè tệp evidence đã được đánh giá mà không tạo revision.
6. Lưu evidence bằng content-addressed reference hoặc cơ chế integrity tương đương.
7. Phân biệt **scan chạy xong và không thấy finding** với **scan không chạy hoặc lỗi**.
8. Xác minh source/identity của evidence theo trust policy khi quyết định.
9. Lưu scanner/ruleset/advisory data snapshot khi cần tái đánh giá lịch sử.
10. Có audit và khả năng thu hồi decision khi phát hiện build/evidence producer bị xâm nhập.

Một pipeline có thể tạo SBOM đúng về mặt cú pháp nhưng **thiếu hẳn OS packages** vì tool không hỗ trợ hệ điều hành bên trong image. Chữ ký không thể biến kết quả thiếu coverage thành đầy đủ.

## 22. Thiết kế release pipeline sinh bằng chứng đúng thứ tự

Một golden path không nên yêu cầu mỗi service owner tự tìm hiểu cách ký và đính kèm SBOM. IDP có thể cung cấp **reusable release workflow** sinh evidence theo mặc định, trong khi vẫn giữ quyền và chính sách ở backend.

### Trình tự tham khảo

1. **Checkout** source revision bất biến từ repository được xác minh và workflow được phép.
2. **Resolve dependencies** theo lockfile, registry policy và build environment được quản lý.
3. **Build** artifact trong runner có identity, quyền và provenance collection thích hợp.
4. **Publish hoặc stage** artifact để lấy immutable digest thực; xác nhận bytes được định danh.
5. **Generate SBOM** từ artifact và những phạm vi bổ sung nếu policy yêu cầu.
6. **Scan** source/dependencies/final artifact, lưu scope và coverage.
7. **Emit provenance** được builder được tin tạo ra, gắn subject digest.
8. **Sign** artifact/attestation theo trust policy và bảo vệ evidence bytes.
9. **Verify** lại digest, signer identity, predicate, SBOM metadata và policy.
10. **Record release** gồm digest, evidence refs, policy assessment, owner và timestamps.
11. **Promote** đúng digest qua môi trường, không tự ghép lại image dưới tag khác mà thiếu xác minh.
12. **Admission/reconcile** xác thực tại điểm triển khai và ghi digest thực vào service inventory.

~~~mermaid
sequenceDiagram
    participant Git as Approved Git Revision
    participant CI as Trusted Builder
    participant Reg as Artifact Registry
    participant Store as Evidence Store
    participant Gate as Policy Verifier
    participant IDP as Release Catalog
    Git->>CI: Immutable revision
    CI->>CI: Build, collect build provenance
    CI->>Reg: Publish image by digest
    Reg-->>CI: Subject digest A
    CI->>Store: Publish SBOM, provenance, scan for A
    CI->>Gate: Evaluate A + signed evidence
    Gate->>Store: Fetch/verify subject and identities
    Gate-->>CI: PASS / BLOCK / REVIEW
    CI->>IDP: Record release A + refs + decision
    IDP-->>CI: Release record ID
~~~

Sơ đồ không ngụ ý rằng mọi bằng chứng được tạo **sau** build. Một số source scans xảy ra trước; chỉ có **liên kết bằng chứng cuối cùng tới artifact digest** phải rõ và không được tạo từ dự đoán.

### Tách mức quyền theo giai đoạn

PR validation có thể chạy trên input ít tin cậy với quyền đọc giới hạn. Job ký và phát hành nên dùng identity ngắn hạn riêng, không có mặt trong job chạy untrusted PR code. Job promotion cần quyền triển khai môi trường đích nhưng không nhất thiết được sửa source hoặc forge provenance.

## 23. Workflow minh họa dạng YAML: hợp đồng chứ không phụ thuộc nhà cung cấp CI

~~~yaml
# Pseudocode YAML: tên job/action là ví dụ, KHÔNG phải pipeline chạy được.
workflow: idp-standard-release
version: "1"
inputs:
  serviceRef: team-commerce/orders-api
  sourceRevision: commit-abc123

jobs:
  verify-source:
    identity: read-only-pr-checker
    steps:
      - run-sast-and-secret-checks
      - resolve-approved-lockfile
      - check-dependency-and-license-policy

  build-artifact:
    requires: verify-source
    identity: trusted-release-builder
    steps:
      - fetch-immutable-source-revision
      - build-using-approved-toolchain
      - publish-content-addressed-artifact
    outputs:
      artifactDigest: resolved-by-registry

  produce-evidence:
    requires: build-artifact
    identity: trusted-attestation-producer
    steps:
      - generate-runtime-sbom-for-artifact-digest
      - perform-final-artifact-scan
      - emit-provenance-with-subject-digest
      - sign-artifact-and-attestations
      - publish-evidence-references

  release-gate:
    requires: produce-evidence
    identity: release-policy-verifier
    steps:
      - reverify-evidence-signatures-and-identity
      - require-evidence-subject-equals-artifact-digest
      - evaluate-policy-and-record-decision
      - publish-release-record-on-pass
~~~

**Các action chỉ minh họa ý tưởng.** Khi dùng GitHub Actions, GitLab CI, Tekton, Argo, Jenkins hoặc nền tảng khác, phải kiểm tra semantics runner/job permissions và chọn implementation đã được đánh giá. Cú pháp `requires` và các field trên không phải standard CI.

### Bất biến cần áp dụng bằng test

- Job build chỉ nhận source revision đã định danh.
- Evidence producer không thay đổi artifact sau khi lấy digest.
- Policy gate kiểm tra subject của từng SBOM/provenance/signature.
- Release record chỉ tham chiếu artifact digest được chấp thuận.
- Bước promotion không được lấy tag mutable mới rồi gán PASS cũ.

## 24. Release assessment: một "PASS" cần đi kèm điều kiện

Decision không nên là một boolean toàn cục. Nó có ít nhất:

| Thuộc tính | Nội dung |
| --- | --- |
| **Subject** | Artifact digest, loại artifact và (nếu có) platform |
| **Policy** | Policy ID/version và environment/capability scope |
| **Evidence set** | SBOM, provenance, signature, scan, checks và references |
| **Verifier** | Danh tính/trust roots và phiên bản công cụ/chính sách |
| **Time** | Lúc đánh giá, thời gian có hiệu lực/freshness |
| **Decision** | PASS/BLOCK/REVIEW/UNKNOWN hoặc trạng thái được công bố |
| **Reason codes** | Quy tắc đạt, thiếu và sai |
| **Exceptions** | Phạm vi, approver, expiry nếu policy cho phép |
| **Actor/ownership** | Ai đề nghị, ai ký, ai có quyền promote |
| **Audit/correlation** | Operation ID, assessment ID, request ID liên quan |

Ví dụ bản ghi tưởng tượng:

~~~json
{
  "assessmentId": "assessment-rel-180",
  "subject": {
    "artifactKind": "oci-image-index",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "targetEnvironment": "staging",
  "policy": {"id": "standard-service-release", "version": "7"},
  "evidence": {
    "sbomRefs": ["evidence://sbom/index180", "evidence://sbom/amd64-180", "evidence://sbom/arm64-180"],
    "provenanceRef": "evidence://provenance/rel180",
    "signatureRef": "evidence://signature/rel180"
  },
  "checks": [
    {"code": "SUBJECT_DIGEST_MATCH", "status": "PASS"},
    {"code": "PUBLISHER_IDENTITY_VERIFIED", "status": "PASS"},
    {"code": "PLATFORM_SBOM_COVERAGE", "status": "PASS"}
  ],
  "decision": "PASS",
  "evaluatedAt": "2026-12-01T08:15:00Z"
}
~~~

Đây là **dữ liệu minh họa**: chưa có chứng từ thật, không phải API đã triển khai. Trong hệ thống sản xuất, `PASS` phải là kết quả verifier đưa ra **sau khi đọc evidence thật**, không phải field client tự gửi.

## 25. Promotion: giữ nguyên artifact, đánh giá lại phạm vi sử dụng

Một artifact đã PASS trong staging không tự động được phép chạy production. **Artifact identity** có thể giữ nguyên nhưng **policy và ngữ cảnh môi trường** khác nhau.

~~~mermaid
flowchart LR
    A["Release digest A + evidence"] --> G1{"Staging policy"}
    G1 -- "PASS" --> STG["Deploy staging A"]
    STG --> TEST["Runtime/acceptance checks"]
    TEST --> G2{"Production policy + approval"}
    A --> G2
    G2 -- "PASS" --> PROD["Deploy production A"]
    G2 -- "BLOCK" --> REPAIR["Remediate / review"]
    PROD --> OBS["Observe actual deployed digest"]
~~~

### Có thể giữ lại và phải đánh giá lại điều gì?

- **Giữ:** content digest, provenance của quá trình build, SBOM thuộc cùng subject (nếu không đổi artifact).
- **Đánh giá lại:** policy và quyền của production, vulnerability intelligence/freshness, revocation, required approvals, runtime constraints.
- **Không tự động chuyển:** exception chỉ hợp lệ trong dev/staging, quyền truy cập secret, yêu cầu backup hoặc approval của môi trường khác.
- **Nếu rebuild:** artifact digest mới và evidence mới, dù cùng tag hay cùng commit.

Một chiến lược phát hành thường là **build once, promote by digest**, nhưng nếu tổ chức cần rebuild theo môi trường, workflow phải công nhận các artifact khác nhau và thiết lập chuỗi bằng chứng riêng.

## 26. Admission: điểm cuối chặn bằng chứng sai hoặc thiếu

IDP có thể tích hợp policy-as-code, image policy, GitOps controller hoặc cơ chế admission tương ứng. **Verifier ở nơi consume** phải đọc đúng artifact/manifest sẽ được sử dụng, không chỉ tin nhãn `approved` lưu ở portal.

### Các điều kiện đáng kiểm tra ở điểm triển khai

1. Actual image/helm/package digest khớp release record có hiệu lực.
2. Artifact signature và attestation đúng **subject digest**.
3. Publisher/build identity và provenance đáp ứng policy environment.
4. SBOM/scanning evidence bắt buộc hiện diện, integrity và coverage phù hợp.
5. Không bị revocation/suspension hoặc exception hết hạn.
6. Quyền deploy, target service/environment và manifest revision được phép.
7. Không có drift làm thay artifact reference sau approval.
8. Những policy bổ sung về runtime/IaC/network/secret vẫn được áp dụng.
9. Decision có audit và reason codes để operator/developer sửa.
10. Runtime inventory có thể ghi **digest thực đã chạy**, không chỉ label ban đầu.

**Không coi admission chỉ là chức năng "kiểm tra image signature".** Mỗi tổ chức quyết định độ sâu kiểm tra, nhưng policy phải nói rõ điều gì đã được chấp nhận và điều gì còn được xác minh ở bước khác.

## 27. GitOps: merge commit không thay thế release evidence

Với GitOps, repository mô tả desired state. Một PR có thể chỉ thay image reference hoặc chart version; controller sau đó reconcile và rollout.

### Luồng đáng tin

1. PR chứa **image/helm digest** hoặc một reference được resolver quản trị chặt chẽ.
2. PR check xác minh **release evidence** và tạo plan/diff.
3. Reviewer xem thay đổi và rủi ro theo environment.
4. Merge ghi desired revision được chấp thuận.
5. GitOps controller re-check policy/admission theo artifact được resolve.
6. Runtime xác nhận actual digest đã áp dụng và tình trạng READY/DEGRADED.
7. IDP nối **PR → desired revision → release assessment → deployed digest**.

### Tình huống thường bị hiểu sai

PR cập nhật `orders-api:v1.8.0` merge thành công, nhưng admission phát hiện image digest không có provenance bắt buộc. Đây là:

- **PR state**: MERGED.
- **Release evidence**: không đủ cho production.
- **Deployment operation**: BLOCKED/FAILED theo contract.
- **Resource health**: bản cũ có thể vẫn READY; bản mới chưa rollout.

Portal không được hiển thị "đã phát hành production" chỉ vì Git merge. Tính đúng của release đòi cả **bằng chứng artifact** và **quan sát runtime**.

## 28. API cho truy vấn bằng chứng: automation không cần scrape portal

Một IDP API có thể công bố những khả năng sau (đường dẫn **minh họa**):

| Mục đích | Endpoint giả định | Điểm cần lưu ý |
| --- | --- | --- |
| Tìm release theo service | `GET /v1/services/{id}/releases` | Quyền, pagination, owner |
| Tra artifact theo digest | `GET /v1/artifacts/{digest}` | Digest encoding và kind rõ |
| Tra evidence refs | `GET /v1/artifacts/{id}/evidence` | Trả loại, subject, issuer, verification status |
| Xem assessment | `GET /v1/assessments/{id}` | Policy version, reason codes, timestamp |
| Yêu cầu verify | `POST /v1/artifacts:verify` | Idempotent hoặc async semantics rõ |
| Xem runtime deployment | `GET /v1/deployments/{id}` | Desired/observed digest và health |
| Tìm impacted services | `POST /v1/supply-chain/impact-query` | Scope/authorization, không lộ tenant khác |

### Ví dụ request xác minh

~~~http
POST /v1/artifacts:verify
Authorization: Bearer <authorized-workload-token>
Content-Type: application/json

{
  "artifact": {
    "kind": "oci-image-index",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "policyId": "standard-service-release",
  "targetEnvironment": "production"
}
~~~

Ví dụ kết quả kiểm tra:

~~~json
{
  "verificationId": "verify-180-prod",
  "decision": "BLOCK",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "reasonCodes": ["MISSING_ARM64_SBOM"],
  "evidence": [
    {"kind": "provenance", "status": "VERIFIED"},
    {"kind": "sbom", "platform": "linux/amd64", "status": "VERIFIED"},
    {"kind": "sbom", "platform": "linux/arm64", "status": "MISSING"}
  ],
  "nextActions": [
    {
      "type": "REGENERATE_EVIDENCE",
      "label": "Bổ sung SBOM cho artifact arm64"
    }
  ]
}
~~~

API thật không nên cho client tự định nghĩa trust policy tùy ý. Khi phép xác minh kéo dài, có thể trả `202 Accepted` và operation ID; **đã nhận yêu cầu verify khác với verify PASS**.

## 29. CLI/SDK: lệnh và output cần có tính kiểm toán

CLI là giao diện hữu ích cho CI và developer chuyên nghiệp, nhưng không được triển khai một policy khác portal.

~~~bash
# Lệnh giả định minh họa; không phải CLI IDP hiện hữu
idp artifacts inspect --digest <digest> --output json
idp artifacts evidence list --digest <digest>
idp artifacts verify --digest <digest> --environment production
idp releases get orders-api-1.8.0
idp deployments describe dep-42 --output json
~~~

CLI nên:

- Trả exit code nhất quán với kết luận policy và lỗi transport.
- Phân biệt **FAIL, UNKNOWN, UNAVAILABLE**; không xem timeout là PASS.
- Có JSON để script đọc `decision`, `reasonCodes` và `assessmentId`.
- Hiển thị subject digest, policy version, signer identity đã xác minh và các links.
- Không in private key/token hoặc nội dung evidence nhạy cảm không cần thiết.
- Hỗ trợ xem chi tiết bằng chứng theo quyền.
- Không ép CI chạy browser login; dùng workload identity có scope.
- Có version/compatibility policy cho schema/CLI output.

**Đừng để một script xử lý "PASS" bằng cách tìm chuỗi trong đoạn mô tả tiếng Việt.** Dùng field máy đọc được theo hợp đồng.

## 30. Trải nghiệm service catalog: chứng minh chứ không chỉ gắn huy hiệu

Catalog có thể hiển thị mỗi service và release cùng **dấu vết nguồn gốc dễ kiểm tra**.

### Một release detail nên cho thấy

| Trường | Ví dụ |
| --- | --- |
| Service và owner | `team-commerce/orders-api` / `team-commerce` |
| Release | `1.8.0` / release ID |
| Source revision | Commit và repository, link có quyền |
| Build workflow | Trusted builder + workflow/revision |
| Artifact identity | Index/manifest digest, platform variants |
| SBOM | Định dạng, ngày tạo, coverage, link có quyền |
| Provenance | Predicate type, builder/source và verification status |
| Signatures | Signer identity và result, không chỉ "signed" |
| Policy assessment | Profile/version, PASS/BLOCK/REVIEW/UNKNOWN |
| Deployment | Environment, desired và actual digest, readiness |
| Lifecycle | Deprecated/revoked, available upgrade/rollback |
| Support | Runbook và owner cho evidence failure |

Thứ tự cần ưu tiên **kết luận có thể hành động**: developer muốn biết có thể deploy không và vì sao. Chi tiết SBOM/provenance nên mở rộng được cho chuyên gia, không bắt mọi người đọc raw JSON.

### Ví dụ câu thông báo

> **Chưa đủ bằng chứng để triển khai production.** Bản release đã có provenance từ builder được phê duyệt, nhưng thiếu SBOM cho biến thể arm64. Hãy xuất SBOM từ đúng image manifest digest, gắn lại vào release và chạy kiểm tra. Artifact chưa được triển khai.

**Tránh:** "Security ❌" không có nguyên nhân, hoặc "100% secure" chỉ vì có chữ ký.

## 31. Những lỗi ghép bằng chứng phổ biến và cách phản hồi

| Lỗi | Hậu quả | Phản hồi/phục hồi |
| --- | --- | --- |
| SBOM `subject=A`, deploy `B` | Bằng chứng không áp dụng | BLOCK và tạo/tra evidence đúng B |
| Provenance thiếu source revision | Không truy vết đầy đủ nguồn | REVIEW/BLOCK theo policy, bổ sung attestation |
| Attestation ký bởi identity lạ | Không đạt trust policy | BLOCK; không chấp nhận chỉ vì signature math đúng |
| SBOM dạng chuẩn nhưng rỗng bất thường | Có thể thiếu coverage | Gắn trạng thái nghi vấn, xác minh generator/input |
| Tag mutable đổi sau scan | TOCTOU | Pin digest, verify tại consume |
| OCI referrers không được copy qua registry | Mất chứng từ ở đích | Copy/preserve và đối chiếu evidence hoặc dùng evidence store |
| SBOM chỉ của source, claim runtime | Đánh giá sai dependencies | Phát hành runtime SBOM riêng |
| Một SBOM cho cả index nhưng thực tế chỉ amd64 | Arm64 bị bỏ sót | Khai báo coverage, sinh SBOM cho biến thể thiếu |
| Signature hợp lệ, issuer không được phép | Danh tính publisher không đủ | Chính sách identity chặn, review nguồn nếu hợp lệ |
| Scan evidence đã hết thời hạn | Quyết định cũ có thể không còn phù hợp | Re-evaluate advisory/policy, không giả PASS mới |
| Evidence store không truy cập được | Chưa đủ dữ liệu kết luận | `VERIFICATION_UNAVAILABLE`, retry/fallback theo policy |
| Release manifest bị sửa sau approval | Mất integrity của mapping | Verify signed/immutable release record |
| Container runtime đang chạy digest khác desired | Triển khai khác bản đã duyệt | Báo drift, kiểm tra actual digest và admission |
| Plugin ký đúng nhưng tăng quyền runtime | Tăng rủi ro không được kiểm soát | Permission diff + review độc lập |
| SBOM có thành phần chưa xác định | Inventory không đầy đủ | Công bố uncertainty, bổ sung cách nhận diện |

### Không tự sửa bằng cách "thay subject"

Nếu SBOM đã ký cho A mà deploy B, **không được sửa field subject của SBOM thành B** để qua gate. Phải xác định contents của B và tạo evidence đúng, hoặc triển khai A theo phê duyệt còn hiệu lực.

## 32. Nguồn dữ liệu CVE thay đổi: SBOM cũ vẫn hữu ích để đánh giá lại

SBOM là một **ảnh chụp danh mục thành phần** của artifact tại thời điểm sinh. Nguồn advisory và chính sách bảo mật có thể thay đổi sau đó.

### Khi có CVE mới

1. Xác thực nguồn advisory và package identity/equivalence.
2. Tìm affected components bằng SBOM/inventory gắn digests.
3. Phân loại version, dependency path, runtime exposure và confidence.
4. Xác định deployed workloads từ artifact digest.
5. Đối chiếu với service owner, data class và môi trường.
6. Đề xuất fix/rebuild/mitigation hoặc exception có hạn theo policy.
7. Sinh digest và evidence mới cho artifact đã vá.
8. Promote bản mới, xác minh deployed digest và health.
9. Lưu lịch sử quyết định, không thay thế kết quả assessment cũ bằng verdict mới không có timestamp.

**SBOM không nhất thiết phải được tạo lại khi một advisory mới xuất hiện** nếu artifact không đổi và SBOM đủ chính xác. Có thể chạy đánh giá vulnerability mới trên cùng SBOM/digest. Nhưng nếu phát hiện SBOM thiếu thành phần hoặc tool mapping sai, cần **evidence correction có provenance riêng**, không âm thầm sửa báo cáo đã ký.

### Phân biệt ba thời điểm

- **Artifact build time**: bytes được tạo.
- **SBOM/attestation generation time**: bằng chứng được tạo/phát hành.
- **Risk/policy evaluation time**: tổ chức xét bằng chứng dưới dữ liệu advisory và policy ở thời điểm hiện tại.

Không xem quyết định PASS sáu tháng trước như bảo đảm artifact không còn bị ảnh hưởng bởi CVE mới.

## 33. Lineage: tìm toàn bộ nơi đã dùng một artifact khi xảy ra sự cố

Một IDP có service catalog là nơi thích hợp để giữ **đường truy vết từ source đến runtime**.

~~~mermaid
flowchart TD
    SRC["Source commit C"] --> ART["Artifact digest A"]
    ART --> SBOM["SBOM / provenance / assessment"]
    ART --> REL["Release R"]
    REL --> DEP1["Deployment staging"]
    REL --> DEP2["Deployment production"]
    DEP1 --> SVC["Service orders-api"]
    DEP2 --> SVC
    ART --> PR["GitOps desired revision"]
    SVC --> OWNER["Team ownership + support"]
    ISSUE["Advisory / trust revocation"] --> SBOM
    SBOM --> IMP["Impact query: digests → deployments → owners"]
~~~

### Những khóa liên kết quan trọng

- `serviceId` và owner hiện hành trong catalog.
- `sourceRepository` và `sourceRevision`.
- `releaseId` với danh sách artifact digests.
- `artifactDigest` và artifact kind/platform.
- `sbomRef`, `provenanceRef`, `signatureRef` cùng subject.
- `assessmentId`, policy profile/version, decision/evaluation time.
- `deploymentId`, environment, desired/observed digest, readiness.
- `templateId/version/digest` với generated services nếu liên quan.
- `revocation/incidentId` và trạng thái remediation của từng consumer.

**Không lấy tag làm khóa join duy nhất.** Khi tag bị di chuyển, một phép tìm `image:latest` không chứng minh những workload nào đã chạy digest bị ảnh hưởng.

### Vấn đề dữ liệu đến trễ

Service catalog có thể cập nhật chậm hơn runtime. Impact query cần thể hiện **thời điểm và nguồn quan sát**, phân biệt "đang chạy theo inventory" với "đã từng được deploy". Với yêu cầu incident, có thể cần đối soát live cluster/provider để xác định consumer thực tế.

## 34. Thu hồi signer hoặc provenance: bảo vệ các bản đã phát hành

Một build identity, signing key hoặc publisher có thể bị compromise. Khi đó vấn đề không chỉ là "có CVE trong dependency" mà là **nguồn chứng thực không còn đáng tin**.

### Những việc cần làm

1. Xác định phạm vi: signer identity, trust root, workflow, time window và digests liên quan.
2. Tạm chặn release/admission mới dựa vào identity bị nghi ngờ theo incident policy.
3. Kiểm kê các artifact đã ký/attest bởi identity ấy, cả đang chạy lẫn đã lưu trữ.
4. Đánh giá khả năng giả mạo/tráo source, artifact hoặc evidence.
5. Thu hồi hoặc xoay credentials/trust root theo quy trình bảo đảm tính liên tục.
6. Rebuild/reattest artifacts cần thiết từ đường tin cậy mới, hoặc xác minh độc lập nếu policy cho phép.
7. Promote/rollback tới **digest còn được trust** và không vi phạm policy.
8. Xác nhận runtime actual digest cùng các side effects có thể đã xảy ra.
9. Ghi quyết định, scope và bằng chứng audit cho kết luận incident.

**Không nhất thiết mọi artifact ký bởi khóa từng bị compromise đều chắc chắn độc hại**, nhưng không được tiếp tục tin chúng vô điều kiện. Chính sách cần cách quyết định theo thời điểm, evidence và mức độ đảm bảo thực.

### Chữ ký cũ và thời gian

Một chữ ký có thể được tạo trước khi khóa bị phát hiện compromise. Việc có thể tin nó hay không phụ thuộc timestamp/trust evidence, khoảng thời gian nghi xâm nhập và chính sách xử lý. Không kết luận chỉ từ trường `createdAt` tự khai trong JSON.

## 35. Lưu trữ, retention và dữ liệu nhạy cảm trong bằng chứng

SBOM và provenance có thể chứa **tên package nội bộ, địa chỉ repository riêng, build parameters, đường dẫn source, danh tính workload**, vì vậy cần bảo vệ dữ liệu như tài sản nội bộ.

### Điều phải xác định

- **Retention:** evidence được lưu bao lâu so với lifetime artifact và yêu cầu audit.
- **Integrity:** ai có thể ghi, sửa, xóa evidence; có archive/immutable storage hay không.
- **Access:** developer có thể xem summary, security/operator có thể xem chi tiết theo quyền.
- **Redaction:** không đưa access token, private key, password hoặc secret build vào predicate/SBOM.
- **Garbage collection:** xóa image/tag có xóa referrers/evidence không?
- **Portability:** copy/mirror qua registry có bảo toàn evidence relationships không?
- **Incident:** giữ bằng chứng cần điều tra ngay cả khi artifact bị revoke.
- **Deletion/offboarding:** xử lý data retention khi service hoặc team bị xóa khỏi catalog.
- **Trust root version:** lưu đủ reference để hiểu quyết định tại thời điểm lịch sử.
- **Time format:** UTC/ISO timestamps và provenance của nguồn thời gian khi cần.

Một deep link `/artifacts/{digest}/sbom` nên xác minh quyền, không nhúng token dài hạn. Evidence store không được sử dụng như **hộp thư bí mật** chứa toàn bộ biến môi trường của CI.

## 36. Registry migration, mirror và môi trường air-gapped

Khi đưa artifact từ registry staging sang production hoặc sao chép sang môi trường không có Internet, IDP có thể đánh mất mối liên kết SBOM/provenance nếu chỉ copy image manifests.

### Checklist cho việc sao chép

1. Xác định subject artifact và digest **trước** transfer.
2. Copy artifact cùng các referrers/attestations theo công cụ/protocol hỗ trợ; hoặc mang evidence dưới dạng bundle được xác minh.
3. Kiểm tra digest tại registry đích. Không giả định rằng đổi định dạng manifest luôn giữ nguyên digest.
4. Xác nhận evidence subject trùng đúng digest ở đích.
5. Nếu artifact bị chuyển đổi làm đổi digest, cần policy cho **derived artifact** với provenance/evidence mới, không chỉ đổi chuỗi subject.
6. Xác minh signer identity, trust roots và tình trạng revocation với dữ liệu có sẵn.
7. Với offline verification, công bố **freshness window** của trust data/advisory.
8. Admission ở đích ghi decision và deployed digest.
9. Bảo đảm garbage collection không vô tình xóa evidence vẫn cần.
10. Test quy trình phục hồi sau khi mirror thất bại giữa chừng.

### Offline không đồng nghĩa bỏ xác minh

Một verifier air-gapped có thể kiểm tra chữ ký và nhiều chứng từ offline nếu **trust roots/bundle** đủ và policy cho phép, nhưng có thể không biết revocation/advisory mới nhất. Khi thiếu độ mới dữ liệu cần thiết, kết luận phải phản ánh **giới hạn**, không gán `PASS` tuyệt đối.

## 37. Bài tập tình huống A: cùng tag, khác digest sau khi đã kiểm tra

**Bối cảnh:** pipeline tạo image `orders-api:rc`, scan và sinh SBOM cho digest A. Một job sửa Dockerfile rồi build lại, đẩy image mới lên cùng tag. GitOps deploy tag `rc`, thực tế kéo digest B.

### Điểm đứt liên kết

~~~text
Source commit C
    |
    +-- Build #1 → digest A → SBOM A → provenance A → PASS
    |
    +-- Build #2 → digest B → no SBOM/provenance for B
                                   |
                              Deployed B
~~~

Kết quả `PASS` của A không áp dụng cho B dù repository và tag giống nhau.

### Cách khắc phục

- Ghi và truyền digest A như output bất biến từ build.
- Release record chỉ chứa A và evidence subject A.
- Nếu có build B thì sinh SBOM/provenance/signature mới cho B.
- GitOps refer đúng approved digest.
- Admission verify actual digest, không chỉ lấy commit/tag metadata.
- Lưu deployed digest vào service catalog để audit/incident.

### Câu hỏi thảo luận

1. Nếu build B dùng cùng source commit nhưng base image tag đã thay đổi, provenance nào giúp điều tra?
2. Ký `orders-api:rc` thay vì digest có đủ chặn tag mutation không?
3. Nếu tag A bị đổi sau PR approval, ai phải phát hiện và ở bước nào?
4. Có thể tái dùng quyết định vulnerability triage của A cho B dưới điều kiện gì và không được tái dùng evidence nào?

## 38. Bài tập tình huống B: multi-arch release thiếu SBOM của arm64

**Bối cảnh:** release `orders-api:1.8.0` là OCI image index I gồm manifest A (amd64) và B (arm64). Pipeline tạo SBOM từ image mà runner amd64 đã resolve, nhưng metadata portal ghi "SBOM available" cho cả release.

### Phân tích

- SBOM có thể thực sự chỉ mô tả A.
- Index I là một subject khác A, dù A thuộc index.
- Production trên arm64 có thể chạy B với OS package khác A.
- Release policy phải có định nghĩa **platform coverage**.
- Một nhãn "SBOM available" không đủ để kết luận coverage cho cả index.

### Thiết kế lại

| Kiểm tra | Kết quả cần |
| --- | --- |
| Resolve index | Biết I và danh sách manifest/platform |
| Generate SBOM | SBOM A và SBOM B hoặc cơ chế bao phủ tương đương được chứng minh |
| Subject validation | Mỗi SBOM chỉ tới đúng digest/scope của nó |
| Scan | Đánh giá package/vuln cho từng platform cần hỗ trợ |
| Release record | Liệt kê platform coverage và refs |
| Production admission | Kiểm tra chính sách cho image/platform sẽ chạy |
| Inventory | Ghi observed manifest digest theo workload/node khi cần |

### Câu hỏi

1. Có nên cho production amd64 deploy khi SBOM B thiếu? Điều này phụ thuộc policy/scope nào?
2. Nếu chỉ index I được ký, cần xác minh gì để tin từng manifest?
3. Làm sao tránh đánh đồng "đã có SBOM" với "SBOM đủ bao phủ mọi kiến trúc"?

## 39. Bài tập tình huống C: template được ký nhưng repository sinh ra khác nhau

**Bối cảnh:** `service-node-standard` version 2.1.3 được ký và có provenance đầy đủ. Khi dùng template, scaffolder chọn dependency `latest`, tải một script ngoài registry được chấp thuận và tạo Dockerfile với base image tag mutable.

### Vì sao evidence của template chưa đủ?

Template artifact đã được xác minh, nhưng **generated service** có những dependency/inputs được resolve lúc chạy. Hai lần scaffold ở hai thời điểm có thể sinh **source code và CI khác nhau**. SBOM của **template bundle** không phải SBOM của **container image sau này**.

### Chuỗi cần lưu

~~~mermaid
flowchart TD
    T["Trusted template digest T"] --> OP["Scaffold operation S"]
    INPUT["User inputs + pinned action/config"] --> OP
    OP --> REPO["Generated repository commit C"]
    REPO --> BUILD["Service build workflow"]
    BUILD --> IMG["Runtime image digest A"]
    IMG --> SB["Runtime SBOM subject A"]
    IMG --> PR["Build provenance subject A"]
    T --> LIN["Template lineage"]
    OP --> LIN
    REPO --> LIN
    IMG --> LIN
~~~

### Bài học

1. Kiểm soát hooks/remote dependencies ngay trong scaffolder.
2. Lưu template ID/version/digest, inputs đã lọc và operation ID.
3. Ghi generated repository revision để audit.
4. Quét/test repo và workflow được sinh.
5. Khi build image, tạo SBOM/provenance **cho image mới** chứ không dùng SBOM của template.
6. Nếu template bị revoke, tìm generated services qua lineage và lập remediation plan.

Không coi việc xóa template khỏi catalog là đã sửa những service mà nó từng tạo ra.

## 40. Bài tập tình huống D: provenance hợp lệ nhưng builder bị xâm nhập

**Bối cảnh:** một release có artifact signature, SBOM và provenance gắn đúng digest. Sau đó phát hiện build runner identity bị chiếm trong một khoảng thời gian, có thể tạo bản phát hành từ source khác ngoài dự kiến.

### Điều cần xác minh

- Signer/attestation producer nào bị ảnh hưởng, trong khoảng thời gian nào?
- Có thể giả mạo provenance hoặc thay đổi build inputs không?
- Registry có giữ immutable artifact digests và audit publish không?
- Những release/deployed workloads nào được xây bởi builder này?
- Có build/review evidence độc lập từ nguồn tin cậy khác không?
- Có khả năng secret/signing credential bị lộ cần rotate không?
- Quy trình revocation và admission sẽ xử lý artifacts đang chạy thế nào?

### Hướng ứng phó

1. Tạm khóa đường phát hành bị nghi compromised.
2. Revoke/rotate identities và giới hạn blast radius theo chính sách.
3. Truy vấn lineage builder → artifact digests → deployments.
4. Đánh giá ảnh hưởng thực tế và lưu bằng chứng điều tra.
5. Rebuild từ source/runner sạch, tạo evidence mới.
6. Thử nghiệm rồi rollout digest thay thế, xác nhận runtime actual state.
7. Không mô tả "đã an toàn" chỉ vì ký lại artifact bị nghi ngờ mà chưa xác minh source/build.

**Một provenance được ký hợp lệ là bằng chứng về một phát biểu từ một identity**, không phải phép chứng minh identity ấy chưa từng bị xâm nhập.

## 41. Ma trận nghiệm thu kỹ thuật

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Build tạo artifact digest A | SBOM/provenance/signature tham chiếu A đúng loại và scope |
| Tag release di chuyển từ A sang B | B không kế thừa PASS của A |
| SBOM có root/subject sai | Gate BLOCK/REVIEW, không sửa subject bằng tay |
| Provenance subject khác image | Verifier từ chối |
| Attestation chữ ký đúng nhưng signer lạ | Không đạt identity policy |
| Builder không thuộc allowlist production | Production admission BLOCK |
| Có SBOM nhưng không có package inventory đáng tin | Coverage đánh giá riêng, không mặc định PASS |
| Runtime SBOM thiếu OS package do generator không hỗ trợ | Báo scope/uncertainty và cải thiện scan coverage |
| Image index có hai kiến trúc | Policy đánh giá platform evidence theo scope |
| Bổ sung kiến trúc mới | Sinh/đánh giá evidence cho manifest và index mới |
| Helm chart ký đúng nhưng image ref mutable | Policy kiểm tra image reference và actual digest |
| CI generate SBOM nhưng không đưa ra ngoài job | Release gate báo missing evidence |
| Evidence OCI referrers không được mirror | Có BLOCK/fallback, không cho rằng bản đích có evidence |
| Artifact byte thay đổi vì rebuild cùng source | Digest mới và evidence riêng |
| Release manifest bị sửa sau approval | Integrity/version check chặn hoặc buộc đánh giá lại |
| SBOM signed nhưng không đúng producer policy | Không dùng làm bằng chứng tin cậy |
| Scanner bị outage | Trạng thái UNAVAILABLE/UNKNOWN, không giả PASS |
| Advisory mới xuất hiện | Re-evaluate artifact inventory theo dữ liệu mới |
| Exception staging hết hạn | Không dùng cho production hoặc release mới ngoài scope |
| Publisher/signing identity bị revoke | Tái đánh giá digests và consumers bị ảnh hưởng |
| GitOps merge thành công nhưng admission chặn | Deployment không báo READY |
| Runtime vẫn chạy digest cũ sau fix | Catalog/status phản ánh observed digest |
| Developer không có quyền đọc chi tiết provenance | Summary được phép, detail bị bảo vệ |
| CI token hết hạn khi verify | Có lỗi auth rõ; không đổi thành PASS |
| Evidence store mất kết nối | Verifier báo chưa xác minh được, theo fail-safe policy |
| Offline verifier có trust data cũ | Thông báo giới hạn freshness theo policy |
| Source template bị revoke | Truy vết generated repos/services qua lineage |
| Query impact advisory theo purl | Package match được đánh giá confidence và mapping digest |
| Replay assessment cũ cho release mới | Không áp dụng khi subject/policy context thay đổi |
| Build job thiếu attestation vì worker crash | Release gate phát hiện missing evidence |
| Portal và CLI xác minh cùng digest/scope | Nhận cùng quyết định backend và reason codes |
| Artifact đã đánh giá bị registry GC | Lịch sử/evidence retention hoạt động theo chính sách |
| Container image được copy qua vùng khác | Digest/referrers được đối soát hoặc xử lý derived artifact |

### Các tiêu chí Given–When–Then

**Given** release manifest gắn SBOM và provenance với digest A, **when** deployment sử dụng digest B, **then** backend/admission không cho dùng evidence của A để xác nhận B.

**Given** image index có amd64 và arm64, **when** policy yêu cầu SBOM cho tất cả platform được hỗ trợ, **then** release gate chỉ PASS khi từng manifest thuộc scope có evidence phù hợp.

**Given** commit nguồn không thay đổi nhưng build tạo digest mới, **when** release mới được đưa đi promote, **then** SBOM/provenance/signature/assessment cần gắn với digest mới hoặc bằng chứng hợp lệ đặc biệt theo contract, không sao chép kết luận PASS cũ.

**Given** một package advisory mới được công bố, **when** đội security truy vấn impacted services, **then** nền tảng tìm từ SBOM components đến artifact digests rồi deployed workloads/owners, ghi rõ dữ liệu chưa chắc và thời điểm quan sát.

**Given** builder signing identity không còn được tin, **when** production admission nhận artifact ký bởi identity ấy, **then** policy xử lý theo trạng thái revoke/suspension chứ không chỉ nhìn signature cryptographic validity.

**Given** SBOM scan tool báo 0 vulnerabilities nhưng SBOM generation thất bại, **when** release gate đánh giá, **then** thiếu evidence không bị coi như PASS.

## 42. Chỉ số vận hành và Developer Experience

| Chỉ số | Cách định nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| **Artifact evidence coverage** | % digests phát hành có đủ evidence theo profile | Có release nào bỏ sót SBOM/provenance? |
| **Subject binding correctness** | % evidence có subject khớp digest thực của release | Có nhầm phiên bản? |
| **Platform coverage** | % manifest/index variants có SBOM/scan phù hợp | Multi-arch đã được bao phủ? |
| **Trusted provenance coverage** | % artifacts có provenance được verify từ builder/identity cho phép | Nguồn build có đáng tin? |
| **Verification pass rate by reason** | PASS/BLOCK/UNKNOWN và reason codes | Rule nào gây nhiều lỗi thật hoặc blocker sai? |
| **Time to complete evidence** | Từ artifact build tới evidence verification hoàn tất | Phát hành bị chậm ở bước nào? |
| **Evidence lookup latency** | Phân vị thời gian tìm SBOM/provenance theo digest | Incident và UI có truy vấn nhanh? |
| **Missing referrer/mirror rate** | % bản copy registry thiếu evidence cần thiết | Promotion có giữ nguyên bằng chứng? |
| **SBOM quality indicators** | Unknown components, missing versions, unmatched packages | Inventory có usable? |
| **Advisory-to-impact time** | Từ advisory mới tới danh sách consumer/owner | Có thể phản ứng nhanh không? |
| **Revocation propagation lag** | Từ revoke tới admission/consumers nhận cập nhật | Độ trễ containment thế nào? |
| **Deployed digest reconciliation** | % workload có observed digest khớp release record | Có drift hoặc rollout chưa xong? |
| **Developer remediation time** | Từ policy BLOCK đến evidence mới đạt | Feedback có giúp tự sửa? |
| **False block/appeal rate** | Trường hợp policy/generator nhầm có evidence | Trải nghiệm có quá ồn? |

**Không dùng "nhiều SBOM được tạo" làm thước đo duy nhất.** Có thể pipeline tạo 100 SBOM nhưng không cái nào gắn đúng digest deployed. Ngoài coverage, cần đo **binding correctness, trust verification và khả năng truy vết**.

### Event telemetry ví dụ

~~~json
{
  "event": "idp.release.evidence_verified",
  "releaseId": "orders-api-1.8.0",
  "serviceId": "team-commerce/orders-api",
  "artifactKind": "oci-image-index",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "policyVersion": "7",
  "decision": "PASS",
  "verifiedEvidenceKinds": ["sbom", "provenance", "artifact-signature"],
  "platformCoverage": ["linux/amd64", "linux/arm64"],
  "verificationDurationMs": 820
}
~~~

Chỉ là mẫu dữ liệu cho thiết kế telemetry, không chứng minh một artifact có thật đã được verify. Không log key, token, source secrets hoặc toàn bộ private repository metadata ngoài nhu cầu tối thiểu.

## 43. Lộ trình triển khai theo từng mức trưởng thành

### Mức 1 — Bắt đầu từ một golden path có artifact rõ

Chọn một service template tạo container image. Xác định service owner, source revision, digest thực và registry. Đảm bảo CI lưu được artifact digest sau build và dùng nó cho deployment thay vì tag mutable.

### Mức 2 — Sinh SBOM cho final artifact và lưu theo digest

Bổ sung image SBOM generator với version/coverage rõ, kiểm thử schema và subject binding. Xuất SBOM vào kho bền vững, truy vấn từ service catalog qua artifact digest.

### Mức 3 — Thêm provenance, signature và verifier

Xác định trusted builder/publisher identity, phát hành attestation có subject chính xác, bảo vệ signing path và viết policy kiểm chứng issuer/source/build workflow.

### Mức 4 — Release record và policy gate

Gắn evidence vào release manifest immutable, lưu policy assessment theo environment, thêm PR feedback, API và CLI cho self-service diagnosis. Chặn thiếu/mismatch evidence ở release gate.

### Mức 5 — Promotion/admission và multi-platform

Promote cùng digest; kiểm tra artifact tại điểm tiêu thụ. Hỗ trợ OCI referrers/evidence stores, mirror, multi-platform SBOM và observed runtime digest.

### Mức 6 — Incident, continuous re-evaluation và trải nghiệm

Liên kết SBOM components với advisory và deployed inventory, hỗ trợ revoke/rotate, tìm impacted services, cải thiện false blocks, remediation links và giám sát DX.

### Ownership nên rõ

| Vai trò | Trách nhiệm |
| --- | --- |
| **IDP product owner** | Trải nghiệm release/evidence cho developer |
| **Build platform owner** | Trusted builders, source/build links và signing |
| **SBOM/scanner owner** | Generator versions, coverage, validation, quality |
| **Artifact registry owner** | Immutability, referrers, copy/GC/retention |
| **Policy/security owner** | Trust roots, verification, scope và revocation |
| **Capability/template owner** | Golden path mặc định, output và generated-service lineage |
| **Service owner** | Release approval, remediation và runtime impact |
| **GitOps/deployment owner** | Promotion/admission và actual digest inventory |
| **Incident response** | Impact query và phục hồi khi bằng chứng bị nghi ngờ |

## 44. Checklist trước khi phát hành artifact cùng thông tin xuất xứ và SBOM

- [ ] Có định nghĩa artifact/release ID và immutable digest làm khóa liên kết chính.
- [ ] Phân biệt source commit, image manifest/index, package/chart và deployed digest.
- [ ] Release record liệt kê đúng artifact types và digests, không chỉ tag mutable.
- [ ] Source checks gắn với revision; runtime SBOM gắn với final artifact.
- [ ] SBOM có định dạng/schema được hỗ trợ, producer, thời gian, subject, component identity và scope.
- [ ] Có chính sách về completeness/unknown components và tool limitations.
- [ ] Với multi-platform, index/manifest và coverage theo kiến trúc được ghi rõ.
- [ ] SBOM integrity/producer identity được bảo vệ theo mức rủi ro.
- [ ] Provenance có source revision, build workflow, trusted builder identity và subject digest.
- [ ] Attestation signature, issuer, identity và predicate được verifier kiểm tra.
- [ ] Không chỉ tin builder/source fields tự khai trong JSON.
- [ ] Artifact signature và attestation signature được phân biệt theo mục đích.
- [ ] Signing keys/trust roots có quản trị, rotation/revocation và audit.
- [ ] Job ký/publish tách khỏi đường thực thi untrusted PR code.
- [ ] Scan result có subject, scanner version, coverage và policy context.
- [ ] Policy decision có PASS/BLOCK/REVIEW/UNKNOWN và reason codes rõ ràng.
- [ ] Một SBOM/provenance của digest A không dùng được cho digest B.
- [ ] Release manifest/evidence references có integrity và thời hạn lưu thích hợp.
- [ ] Registry copy/mirror không âm thầm mất referrers; có reconciliation.
- [ ] Promotion theo digest, không tự rebuild mà kế thừa verdict cũ.
- [ ] GitOps/admission xác minh đúng digest thực được consume.
- [ ] Deployed inventory ghi desired/actual digest và runtime health độc lập.
- [ ] Service catalog truy ngược source → artifact → evidence → deployment → owner.
- [ ] Template/service lineage lưu digest và phiên bản template được dùng.
- [ ] Plugin/integration có evidence riêng và permission/scope review bổ sung.
- [ ] Có đường re-evaluate CVE/advisory mới trên inventory cũ.
- [ ] Revocation và builder compromise có runbook, impact query và đường thay thế.
- [ ] Verifier outage, stale trust data, missing SBOM được phản hồi trung thực.
- [ ] Evidence storage không lộ token, private key hoặc private build parameters.
- [ ] API, CLI, portal và PR dùng cùng subject, policy decision và mã lỗi.
- [ ] Có test tag mutation, multi-arch mismatch, evidence substitution và GC/mirror.
- [ ] Đo coverage, binding correctness, time to verify, time to impact và developer recovery.
- [ ] Không quảng bá "đã ký/đã có SBOM" thành lời bảo đảm an toàn tuyệt đối.

## 45. Kết luận

**Liên kết thông tin xuất xứ và danh mục thành phần với artifact phát hành** không phải thao tác lưu thêm hai tệp JSON vào kết quả CI. Đó là việc thiết kế **mối quan hệ có thể xác minh** giữa source revision, builder được tin cậy, artifact digest, SBOM, provenance, chữ ký, policy assessment và digest thực sự được triển khai.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, mô hình này phải nằm trong *golden paths* và self-service API của nền tảng để developer không phải tự ghép công cụ theo từng service. Service catalog giúp khám phá và truy vết, template tạo pipeline theo chuẩn, policy ngăn evidence sai ở điểm phát hành/triển khai, còn operation history và observability cho biết bản nào thực sự đang chạy.

Khi mỗi release có **bằng chứng gắn đúng byte, đúng nguồn, đúng phạm vi và đúng thời điểm**, đội platform có thể xử lý advisory, thay đổi nhà cung cấp, rollback, thu hồi chứng thư hoặc điều tra sự cố nhanh hơn. Developer nhận được thông báo rõ nguyên nhân, đường sửa và kết quả thay vì một badge khó kiểm chứng. Đó là nền tảng cho **chuỗi cung ứng phần mềm an toàn và trải nghiệm tự phục vụ đáng tin cậy**, được quản trị như một sản phẩm nội bộ.
