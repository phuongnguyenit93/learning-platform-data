# Artifact provenance: bằng chứng nguồn gốc và quá trình tạo artifact

**Artifact provenance** là tập hợp thông tin có thể kiểm chứng về nguồn gốc, đầu vào, công cụ và quy trình đã tạo ra một artifact phần mềm. Artifact có thể là container image, package, binary, thư viện, firmware, file cài đặt, manifest triển khai hoặc một bundle phát hành. Provenance trả lời các câu hỏi: artifact này được tạo từ repository và commit nào, bởi builder/workflow nào, dùng dependency và tham số nào, trong lần chạy nào, và digest của sản phẩm đầu ra là gì?

Trong chuỗi cung ứng phần mềm, chỉ biết tên package hoặc tag phiên bản không đủ để xác định artifact có đáng tin cậy. Tag có thể bị ghi đè; package có thể được tải từ registry không đúng; binary có thể được build từ source khác với commit đã review; pipeline có thể bị sửa; hoặc artifact có thể bị thay sau khi kiểm thử. Provenance tạo ra một liên kết có thể xác minh giữa **source, build process, dependencies và artifact digest**. Khi được tạo bởi builder đáng tin cậy, ký hoặc đóng gói thành attestation có thể xác minh, provenance giúp tổ chức quyết định artifact nào được phép phát hành và triển khai.

Provenance không chứng minh source code không có lỗ hổng, dependency không độc hại hay builder hoàn toàn an toàn. Nó chứng minh những claim về quá trình tạo artifact được một danh tính/builder cụ thể đưa ra và bảo vệ khỏi sửa đổi theo cơ chế đã chọn. Độ tin cậy cuối cùng phụ thuộc vào danh tính ký, hệ thống build, quy trình cấp quyền, dữ liệu đầu vào và cách consumer xác minh.

## Provenance nằm ở đâu trong software supply chain?

Một artifact thường đi qua nhiều chặng: developer commit source, CI lấy source, builder resolve dependency, build và test, artifact được đẩy lên registry, ký/attest, sau đó release pipeline hoặc cluster tải và triển khai. Mỗi chặng có thể thay đổi artifact hoặc tạo thêm artifact trung gian.

~~~mermaid
flowchart LR
    DEV[Developer] --> SRC[Source repository]
    SRC --> CI[Trusted CI workflow]
    CI --> BUILDER[Isolated builder]
    DEPS[Dependencies and base images] --> BUILDER
    CONFIG[Build config and parameters] --> BUILDER
    BUILDER --> ART[Artifact bytes]
    ART --> DIGEST[Immutable digest]
    BUILDER --> PROV[Provenance statement]
    DIGEST --> PROV
    PROV --> SIGN[Signed attestation]
    SIGN --> STORE[Attestation / transparency storage]
    ART --> REG[Artifact registry]
    REG --> VERIFY[Release / admission verification]
    STORE --> VERIFY
    VERIFY --> DEPLOY[Deploy exact verified digest]
    DEPLOY --> RUNTIME[Runtime workload]
~~~

Sơ đồ thể hiện luồng khái quát. Với một hệ thống thực tế, source có thể là Git repository, package source hoặc firmware tree; builder có thể là hosted runner, self-hosted runner, build service hoặc thiết bị build chuyên dụng. Attestation có thể được lưu cạnh artifact trong registry, transparency log hoặc hệ thống provenance riêng.

### Các khái niệm cần phân biệt

| Khái niệm | Trả lời câu hỏi | Vai trò |
|---|---|---|
| Artifact | Sản phẩm nào được tạo? | File, package, image hoặc bundle phát hành |
| Digest | Chính xác byte nào? | Định danh nội dung bằng hash, ví dụ SHA-256 |
| Version/tag | Artifact được gọi tên là gì? | Nhãn tiện dùng, có thể thay đổi tùy registry |
| Signature | Ai ký và artifact có bị thay đổi không? | Xác minh tính toàn vẹn và danh tính ký |
| Provenance | Artifact được tạo từ đâu và bằng cách nào? | Ghi nhận source, builder, dependency, tham số và lần build |
| Attestation | Claim có cấu trúc nào được một identity phát hành? | Đóng gói statement cùng chữ ký/bằng chứng xác thực |
| SBOM | Artifact chứa thành phần phần mềm nào? | Kiểm kê package, thư viện và dependency |
| Vulnerability scan | Thành phần có vấn đề đã biết nào? | Đánh giá rủi ro bảo mật của artifact |
| Reproducible build | Build độc lập có tạo cùng byte không? | Kiểm chứng khả năng tái tạo kết quả |

Các khái niệm này bổ sung cho nhau. Chữ ký artifact không tự cung cấp provenance; SBOM không chứng minh artifact được build từ commit đã review; provenance không thay thế scan lỗ hổng; reproducible build không tự chứng minh builder được phép phát hành.

## Vì sao artifact provenance thuộc attack surface?

Attacker thường nhắm vào điểm mà source, dependency, build system, registry hoặc release pipeline có thể bị thay đổi. Một artifact độc hại có thể được đưa vào hệ thống dù source repository vẫn trông bình thường.

Các đường tấn công thường gặp:

- **Source substitution:** pipeline build từ branch, tag hoặc commit khác với source đã review.
- **Workflow compromise:** thay đổi CI workflow để lấy secret, chạy mã khác hoặc phát hành artifact giả.
- **Dependency confusion:** resolve package cùng tên từ registry không tin cậy hoặc registry ưu tiên sai.
- **Dependency tampering:** package, module hoặc base image bị thay thế sau khi đã được chấp thuận.
- **Builder compromise:** runner hoặc build service bị kiểm soát và tạo artifact không đúng source.
- **Parameter injection:** tham số build không được kiểm soát làm thay đổi nội dung artifact.
- **Artifact substitution:** artifact bị thay trong registry, cache, mirror hoặc quá trình phân phối.
- **Tag mutation:** tag/version trỏ sang digest khác sau review hoặc sau khi triển khai.
- **Attestation forgery:** người không có thẩm quyền tạo statement giả hoặc ký bằng identity không phù hợp.
- **Identity confusion:** consumer chấp nhận chữ ký hợp lệ từ builder/repository không được phép.
- **Replay:** attestation cũ được dùng cho artifact, môi trường hoặc mục đích khác.
- **Verification bypass:** pipeline kiểm tra chữ ký nhưng không kiểm tra provenance predicate, source, builder hoặc digest.

Provenance hữu ích khi nó được ràng buộc với artifact digest và consumer có policy rõ về identity, source, builder, build type, dependency và release context. Một file JSON tự khai báo "được build từ main" mà không có chữ ký hoặc nguồn phát hành đáng tin cậy chỉ là lời khẳng định.

## Artifact identity: digest quan trọng hơn tag

Artifact cần được nhận diện bằng digest của nội dung, không chỉ bằng tên hoặc tag có thể thay đổi. Với container image, reference dạng repository@sha256:digest xác định nội dung cụ thể. Với package hoặc binary, lưu SHA-256 của file phát hành và xác minh lại trước khi ký, lưu trữ hoặc triển khai.

Nguyên tắc:

- Tạo digest từ artifact bytes cuối cùng sau khi build và đóng gói.
- Gắn digest đó vào subject của provenance/attestation.
- Ký hoặc attest đúng digest đã được kiểm thử.
- Đưa digest vào release manifest hoặc deployment reference.
- Xác minh digest ở registry, mirror, cache và deployment stage.
- Không chuyển từ tag sang một digest mới mà không chạy lại verification và approval.
- Nếu artifact được transform, repackage, strip hoặc ký code-signing sau build, coi kết quả sau transform là artifact mới và tạo bằng chứng tương ứng.

Tag như latest, stable hoặc v1.4.2 có ích cho discovery nhưng không phải bằng chứng bất biến. Một tag có thể trỏ sang digest mới; vì vậy policy release nên resolve tag thành digest và lưu digest đó làm định danh triển khai.

### Digest không phải chữ ký

Hash cho biết nội dung có khớp với digest được cung cấp hay không. Nếu attacker có thể thay cả artifact và digest trong manifest, hash đơn lẻ không xác thực nguồn phát hành. Chữ ký/attestation giúp gắn digest với một identity hoặc key được tin cậy; policy phải xác minh identity đó đúng với repository, builder và môi trường mong đợi.

## Provenance statement và attestation

Provenance thường được biểu diễn bằng statement có cấu trúc. Một statement có thể khai báo:

- **Subject:** artifact đầu ra và digest của nó.
- **Predicate type:** loại claim, ví dụ SLSA provenance.
- **Build definition:** build type, tham số bên ngoài, tham số nội bộ và dependency đã resolve.
- **Builder:** định danh hệ thống thực hiện build.
- **Run details:** invocation ID, thời điểm bắt đầu/kết thúc và thông tin chạy.
- **Resolved dependencies:** source repository, commit, package, base image hoặc dependency với digest/ref tương ứng.

Attestation là bằng chứng được phát hành bởi một identity. Nó có thể được đóng gói bằng DSSE (Dead Simple Signing Envelope) hoặc cơ chế tương thích; chữ ký bảo vệ payload và giúp xác minh danh tính phát hành. In-toto Statement cung cấp cấu trúc statement phổ biến; SLSA provenance định nghĩa predicate để mô tả build process.

### Ví dụ statement provenance

Đoạn JSON sau là ví dụ minh họa cấu trúc In-toto Statement dùng predicate SLSA provenance. Giá trị digest và định danh builder được giả lập; đây không phải attestation hoàn chỉnh có chữ ký.

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/payments/api",
      "digest": {
        "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/container/v1",
      "externalParameters": {
        "source": {
          "uri": "git+https://example.com/org/payments-api",
          "ref": "refs/heads/main",
          "commit": "89abcdef0123456789abcdef0123456789abcdef"
        },
        "buildTarget": "release"
      },
      "internalParameters": {
        "runnerClass": "isolated-linux-amd64"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://example.com/org/payments-api",
          "digest": {
            "gitCommit": "89abcdef0123456789abcdef0123456789abcdef"
          }
        },
        {
          "uri": "pkg:docker/library/node@22",
          "digest": {
            "sha256": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/release"
      },
      "metadata": {
        "invocationId": "build-2026-11-28-1842",
        "startedOn": "2026-11-28T11:40:00Z",
        "finishedOn": "2026-11-28T11:44:30Z"
      }
    }
  }
}
~~~

Tên field và cách serialize cần tuân theo phiên bản predicate/schema mà hệ thống chọn. Ví dụ trên minh họa những claim quan trọng, không thay thế việc validate statement theo schema chính thức. Consumer không nên tin giá trị trong JSON nếu attestation chưa được xác minh chữ ký và policy.

## Các trường provenance cần thu thập

Một provenance có giá trị cần đủ thông tin để consumer trả lời "artifact này được tạo bởi ai, từ đâu và bằng quy trình nào?"

| Nhóm thông tin | Dữ liệu cần ghi | Lý do |
|---|---|---|
| Artifact subject | Tên, loại, digest thuật toán và giá trị | Ràng buộc bằng chứng với đúng byte đầu ra |
| Source | Repository URI, immutable commit, ref và source tree identity | Xác định mã nguồn đầu vào |
| Build config | Build definition, workflow/config digest và build target | Xác định quy trình build |
| Builder identity | Builder ID, service identity, runner class | Xác định hệ thống tạo artifact |
| Invocation | Build/run ID, thời điểm, environment và run reference | Truy vết một lần build cụ thể |
| Dependencies | Package, module, base image, source và digest/version | Xác định đầu vào đã resolve |
| Parameters | Tham số bên ngoài và tham số nội bộ có liên quan | Phát hiện thay đổi ngoài dự kiến |
| Materials | Toolchain, compiler, build image, script và input artifact | Mô tả vật liệu ảnh hưởng đầu ra |
| Output | Digest của từng artifact được tạo | Liên kết build với release |
| Test evidence | Kết quả test/scan hoặc reference đến kết quả | Hỗ trợ đánh giá release policy |
| Attestation identity | Issuer, certificate/key ID và signature metadata | Xác minh ai phát hành claim |
| Transparency evidence | Log entry/inclusion proof khi dùng transparency log | Hỗ trợ phát hiện thay đổi và kiểm toán |

Không phải mọi định dạng provenance đều có một trường chuẩn cho mọi dữ liệu trong bảng. Chỉ đưa claim vào nơi được schema hỗ trợ; thông tin bổ sung có thể được lưu trong attestation riêng hoặc hệ thống evidence liên kết bằng digest/invocation ID. Không ghi secret, token, private key hoặc environment dump vào provenance.

## Source identity và commit integrity

Provenance chỉ hữu ích nếu source identity đủ chính xác. Tên branch như main hoặc release/1.x có thể di chuyển theo thời gian. Cần ghi commit bất biến và, khi cần, source tree digest hoặc reference được hệ thống source control xác thực.

Kiểm soát:

- Build từ commit đã review và được merge theo policy.
- Ghi repository URI và commit SHA đầy đủ.
- Ghi tag/release ref như metadata bổ sung, không dùng thay commit.
- Ràng buộc build trigger với protected branch hoặc signed release tag theo policy.
- Xác minh commit thuộc repository/organization được phép.
- Ghi nhận submodule, generated source và vendored dependency.
- Xác định cách xử lý dirty working tree hoặc file sinh ngoài commit.
- Không để pipeline tự lấy source khác với commit đã được duyệt.

Nếu build dùng source checkout có thay đổi chưa commit, generated file hoặc script được tải trong lúc build, provenance cần phản ánh các input đó. Một commit SHA chính xác không chứng minh toàn bộ build input chỉ gồm nội dung commit.

## Builder identity và độ tin cậy của CI

Builder là hệ thống thực hiện quá trình build và đưa ra provenance. Identity của builder cần xác định được hệ thống, workflow hoặc service cụ thể, không chỉ tên chung như "CI" hoặc "runner".

Các câu hỏi:

- Builder do tổ chức hay nhà cung cấp nào vận hành?
- Ai có quyền sửa workflow, runner image, build template và policy?
- Build được chạy trên runner ephemeral hay host dùng chung?
- Builder có cô lập job và credential giữa repository/tenant không?
- Builder lấy source và dependency từ nguồn nào?
- Ai có thể phát hành attestation hoặc ký artifact?
- Provenance được tạo bởi builder platform hay do script trong repository tự viết?
- Có audit và cách phát hiện builder bị compromise không?

Ưu tiên provenance được tạo bởi dịch vụ build có identity và boundary được kiểm soát. Nếu workflow tự tạo JSON rồi tự ký bằng secret có sẵn trong job, một commit độc hại có thể sửa cả artifact lẫn claim. Khi đó chữ ký vẫn có thể hợp lệ về mặt mật mã nhưng không chứng minh builder độc lập đã quan sát đúng quy trình.

### Cô lập builder

- Dùng runner ephemeral hoặc môi trường build được reset sau mỗi invocation.
- Tách build production khỏi job xử lý pull request không tin cậy.
- Giới hạn network egress và quyền filesystem.
- Cấp token ngắn hạn theo repository, workflow, branch và environment.
- Không chia sẻ credential giữa các job hoặc project.
- Pin build image, compiler, action và toolchain.
- Ghi lại builder version và build template digest.
- Bảo vệ control plane của runner, cache và artifact upload.
- Có quy trình rotate/revoke signing identity khi builder bị compromise.

## Dependency provenance và resolved materials

Build có thể lấy dependency từ package registry, Git, container registry, artifact store hoặc mirror nội bộ. Chỉ ghi tên/version là chưa đủ nếu version có thể bị thay hoặc registry trả về nội dung khác.

Nên ghi:

- Package coordinate và ecosystem.
- Version đã resolve.
- Digest của package/archive/image.
- Registry hoặc source URI.
- Commit SHA cho dependency lấy từ Git.
- Base image digest thay vì chỉ tag.
- Module/provider version và checksum khi phù hợp.
- Lock file digest và resolver/tool version.
- Dependency được lấy trực tiếp hay qua mirror/cache.

Provenance của artifact chính không tự chứng minh từng dependency an toàn. Cần kết hợp SBOM, dependency scanning, source policy và provenance riêng của dependency quan trọng. Với base image, cần xác minh cả digest lẫn nguồn phát hành; tên tag phổ biến không phải bằng chứng nguồn gốc.

### Dependency confusion và registry substitution

Attacker có thể lợi dụng tên package nội bộ chưa được namespace hoặc registry priority không rõ để khiến build tải package khác. Biện pháp:

- Dùng namespace nội bộ và registry allowlist.
- Cấu hình thứ tự ưu tiên registry rõ ràng.
- Pin version và kiểm tra digest/checksum.
- Không cho build script chọn registry từ tham số không tin cậy.
- Theo dõi package mới, package trùng tên và thay đổi maintainer.
- Mirror dependency quan trọng vào registry được quản lý.
- Ghi registry/source thực tế đã được resolver sử dụng vào provenance.

## Build parameters và hermetic build

Artifact có thể phụ thuộc vào biến môi trường, build argument, feature flag, thời điểm, network fetch, locale, timezone hoặc runner image. Nếu các tham số này không được kiểm soát, hai lần build cùng commit có thể tạo artifact khác nhau.

### External và internal parameters

- **External parameters:** tham số do người gọi/build trigger cung cấp, ví dụ source ref, target, release channel hoặc build option.
- **Internal parameters:** tham số do builder hoặc hệ thống build kiểm soát, ví dụ builder version, runner class, toolchain config và execution policy.

Provenance cần phản ánh các tham số có ảnh hưởng đến artifact. Không đưa secret vào parameter record; nếu cần xác minh secret version, chỉ ghi immutable secret reference/version hoặc policy metadata, không ghi giá trị.

### Hermetic build

Hermetic build giới hạn đầu vào build ở các dependency và toolchain đã khai báo, tránh tải tùy ý từ network hoặc phụ thuộc trạng thái máy chạy. Điều này giúp provenance đầy đủ và kết quả có thể tái tạo hơn.

Kiểm soát:

- Pin toolchain và build container image bằng digest.
- Khóa dependency bằng lock file và checksum.
- Tải dependency từ registry được allowlist.
- Hạn chế network trong bước compile/package.
- Ghi nhận generated source, compiler plugin và code generator.
- Cố định locale/timezone hoặc tham số có ảnh hưởng khi phù hợp.
- Không để build đọc file không được khai báo từ runner workspace.
- Tách bước resolve dependency khỏi bước build nếu workflow hỗ trợ.

Hermetic không đồng nghĩa an toàn tuyệt đối. Một dependency độc hại đã được khóa vẫn có thể tạo mã độc; một compiler hoặc builder bị compromise vẫn có thể tạo artifact sai.

## Artifact signing và attestation signing

Chữ ký giúp ràng buộc nội dung với identity hoặc key. Có hai đối tượng thường cần phân biệt:

- **Artifact signature:** ký digest của artifact để xác minh nội dung và signer.
- **Attestation signature:** ký statement/provenance để xác minh claim về nguồn gốc và quá trình tạo.

Một hệ thống có thể ký cả hai. Consumer cần xác minh artifact digest và attestation subject khớp nhau; không chấp nhận attestation của một digest khác chỉ vì repository hoặc tag giống nhau.

### Key-based signing

Private key được lưu trong KMS/HSM hoặc signing service, không đặt trong repository, image hay runner filesystem lâu dài. Quyền ký cần tách khỏi quyền build thông thường và chỉ cấp cho workflow/release identity phù hợp.

### Keyless signing

Keyless signing dùng identity token ngắn hạn của CI/workload để lấy certificate có thời hạn ngắn từ hệ thống cấp certificate; chữ ký và certificate có thể được ghi vào transparency log. Consumer xác minh certificate identity, issuer, thời hạn, chữ ký và bằng chứng transparency theo policy.

Keyless không có nghĩa không cần trust. Cần giới hạn OIDC issuer, subject/identity, repository, workflow, branch hoặc protected environment. Nếu bất kỳ workflow nào trong repository cũng có thể nhận identity ký release, attacker có thể sửa workflow để phát hành artifact giả.

### Quản lý vòng đời khóa

- Giới hạn ai có thể yêu cầu ký và loại artifact được ký.
- Lưu private key trong KMS/HSM hoặc dịch vụ ký có kiểm soát.
- Tách quyền quản lý key khỏi quyền phát hành artifact.
- Dùng key ID và rotation policy rõ ràng.
- Thu hồi hoặc distrust key/identity khi có compromise.
- Xác minh thời điểm ký và trạng thái trust theo policy.
- Bảo vệ audit log của signing service.
- Diễn tập quy trình ký lại và xử lý artifact đã ký bởi identity bị thu hồi.

## Transparency log và bằng chứng kiểm toán

Transparency log ghi nhận sự kiện ký/attestation theo cách có thể phát hiện thay đổi hoặc xóa dấu vết. Log có thể cung cấp entry reference và inclusion proof để verifier kiểm tra statement đã được ghi nhận.

Lợi ích:

- Hỗ trợ kiểm tra thời điểm attestation được công bố.
- Giúp phát hiện một identity phát hành nhiều claim bất thường.
- Cung cấp bằng chứng để audit và điều tra.
- Hỗ trợ kiểm tra certificate/key theo chính sách trust.

Transparency log không tự chứng minh nội dung provenance là đúng. Nó chứng minh entry được ghi vào log theo cơ chế của log. Nếu builder tạo claim sai, log có thể ghi lại claim sai một cách minh bạch. Cần xác minh identity và nội dung predicate độc lập.

## SLSA và in-toto

**SLSA (Supply-chain Levels for Software Artifacts)** là khung yêu cầu nhằm nâng cao mức bảo đảm của quy trình build và provenance. Các phiên bản SLSA mô tả yêu cầu theo mức/track và có thể thay đổi theo thời gian; khi áp dụng, cần chốt phiên bản specification và kiểm tra đúng yêu cầu của phiên bản đó.

Các chủ đề thường được đánh giá:

- Nguồn build và source control có được xác định, bảo vệ không?
- Build service có identity và provenance đáng tin cậy không?
- Build có chạy trên môi trường cô lập, chống can thiệp từ job khác không?
- Dependency và build parameters có được ghi nhận không?
- Provenance có được tạo và bảo vệ bởi hệ thống build không?
- Artifact có thể được consumer xác minh không?

**in-toto** cung cấp mô hình metadata/attestation cho chuỗi supply chain, gồm statement về subject và predicate, cùng cơ chế layout/step link trong một số workflow. SLSA provenance có thể được biểu diễn dưới dạng in-toto Statement.

Không nên gắn nhãn "SLSA level X" chỉ vì pipeline tạo một file provenance. Cần đánh giá toàn bộ yêu cầu của level và phiên bản tương ứng, đặc biệt là builder trust, isolation, source integrity và provenance authenticity.

## Verification policy: consumer phải kiểm tra điều gì?

Provenance chỉ có giá trị vận hành khi release pipeline, registry admission hoặc deployment platform thực sự xác minh nó. Policy nên định nghĩa rõ:

1. Artifact digest phải khớp với digest đang được triển khai.
2. Attestation phải có chữ ký hợp lệ hoặc cơ chế xác thực tương đương.
3. Signer identity và issuer phải nằm trong trust policy.
4. Builder ID phải là builder được phê duyệt.
5. Source repository và commit phải thuộc phạm vi được phép.
6. Build workflow/config phải đúng release workflow đã review.
7. Build type và parameters phải nằm trong allowlist.
8. Dependency quan trọng phải có digest/source phù hợp.
9. Attestation phải có thời điểm/invocation hợp lệ và không bị replay sai ngữ cảnh.
10. Artifact phải qua các gate khác như test, SBOM, vulnerability policy và approval.

### Ví dụ xác minh attestation bằng Cosign

Ví dụ sau minh họa xác minh attestation SLSA provenance cho container image theo digest. Thay identity, issuer và digest bằng giá trị được tổ chức cho phép; cú pháp/loại predicate cần được đối chiếu với phiên bản Cosign đang dùng.

~~~bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "https://github.com/example-org/payments/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "registry.example.com/payments/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
~~~

Lệnh xác minh chữ ký/attestation theo identity và issuer đã chỉ định. Kết quả thành công chưa tự chứng minh mọi claim trong predicate đáp ứng release policy. Pipeline cần tiếp tục parse/validate statement và kiểm tra source URI, commit, builder ID, build type, dependencies, thời điểm và subject digest. Không dùng identity wildcard rộng hoặc chỉ kiểm tra rằng "có một chữ ký".

### Fail closed

Nếu artifact production bắt buộc có provenance mà attestation không có, chữ ký sai, builder không được phép hoặc subject digest không khớp, release nên bị chặn theo policy. Cần có quy trình exception khẩn cấp với owner, lý do, phạm vi, thời hạn và audit; không biến bypass thành mặc định.

## Provenance cho các loại artifact

| Artifact | Subject cần ràng buộc | Nguồn/build evidence cần xem |
|---|---|---|
| Container image | Image digest theo manifest/index và platform | Git commit, Dockerfile/build definition, base image digest, build platform |
| Language package | Digest của archive phát hành | Source commit, package manifest, dependency lock, build job và publisher identity |
| Binary/installer | SHA-256 của file cuối cùng | Compiler/toolchain, source, build flags, signing step và packaging |
| Firmware | Digest của image/firmware bundle | Source tree, toolchain, configuration, signing key và release process |
| Mobile application | APK/IPA hoặc package digest | Source commit, build environment, signing identity và release channel |
| Helm chart/manifests | Digest của chart/bundle và image references | Chart source, dependency, render parameters và release workflow |
| SBOM | Digest hoặc reference đến artifact mà SBOM mô tả | Tool/version tạo SBOM, scope và thời điểm |
| Machine learning model | Digest của model artifact | Dataset reference, training code, model configuration, builder/training identity |

Với multi-platform container image, cần xác định provenance ràng buộc manifest index hay từng platform-specific image, và policy phải kiểm tra đúng digest được runtime kéo về. Với package được ký sau khi đóng gói, cần ghi rõ signing/packaging step và digest của file cuối cùng.

## Build provenance và reproducible builds

Reproducible build là khả năng tạo cùng artifact bytes khi build lại với cùng input và môi trường được kiểm soát. Nó hữu ích để phát hiện sai khác giữa build của nhà phát hành và build độc lập.

Provenance và reproducibility trả lời hai câu hỏi khác nhau:

- Provenance: artifact này được tạo bởi builder nào, từ source/dependency/parameter nào?
- Reproducibility: một build độc lập có thể tạo ra byte giống hệt artifact đó không?

Nếu build không reproducible, provenance vẫn có thể hữu ích nếu builder được tin cậy và input được ghi đầy đủ. Nếu build reproducible nhưng source hoặc builder không được phép, kết quả tái tạo giống nhau vẫn có thể là phần mềm không an toàn. Kết hợp hai cơ chế giúp tăng độ bảo đảm.

## Provenance, SBOM và vulnerability evidence

Các bằng chứng này bổ sung cho nhau:

- **Provenance** mô tả artifact được tạo như thế nào và từ đâu.
- **SBOM** mô tả thành phần nào có trong artifact.
- **Vulnerability report** nêu lỗ hổng đã biết trong thành phần hoặc artifact tại thời điểm scan.
- **Test attestation** ghi kết quả test hoặc policy gate đã chạy.
- **Signature** xác minh nội dung và identity phát hành.

SBOM cần được ràng buộc với digest artifact cụ thể; nếu artifact đổi, SBOM cũ có thể không còn chính xác. Vulnerability scan cũng cần ghi scanner/version, database snapshot hoặc thời điểm scan, scope và policy. Một artifact có provenance tốt vẫn có thể chứa dependency dễ tổn thương; một artifact không có CVE đã biết vẫn có thể bị build từ source bị cấy mã độc.

## Release manifest và deployment binding

Release manifest liên kết artifact digest, provenance, SBOM, test evidence và môi trường đích. Manifest nên bất biến hoặc được ký để deployment biết chính xác bộ artifact đã được phê duyệt.

Ví dụ manifest rút gọn:

~~~yaml
release:
  id: payments-2026.11.28.3
  source:
    repository: https://example.com/org/payments
    commit: 89abcdef0123456789abcdef0123456789abcdef
  artifacts:
    - name: payments-api
      reference: registry.example.com/payments/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      provenance: oci://registry.example.com/attestations/payments-api
      sbom: oci://registry.example.com/sbom/payments-api
  target:
    environment: production
~~~

Đây là ví dụ minh họa; URI attestation/SBOM phụ thuộc registry và công cụ. Manifest không tự đáng tin chỉ vì nằm trong repository; cần ký hoặc được tạo bởi release system có identity tin cậy. Deployment phải xác minh digest, attestation và policy trước khi tải/chạy artifact.

### Kiểm tra tại admission/deployment

- Chỉ chấp nhận registry được phê duyệt.
- Chỉ chấp nhận image/package theo digest.
- Xác minh signature và provenance trước khi chạy.
- Kiểm tra source repository, commit, builder ID và workflow identity.
- Kiểm tra dependency/base image theo policy.
- Yêu cầu SBOM và scan evidence khi cần.
- Chặn artifact có attestation thiếu, không hợp lệ hoặc không đáp ứng policy.
- Ghi decision, digest, attestation reference và policy version vào audit.

Admission controller không nên chỉ xác minh image signature rồi bỏ qua provenance predicate. Ngược lại, chỉ xác minh provenance mà không ràng buộc artifact digest cũng không đủ.

## Xử lý provenance thiếu hoặc không hợp lệ

Khi provenance verification thất bại, cần phân loại nguyên nhân:

- Không có attestation: builder không phát hành hoặc artifact đến từ kênh ngoài quy trình.
- Signature invalid: payload bị thay, chữ ký lỗi hoặc certificate/key không hợp lệ.
- Identity mismatch: signer hợp lệ nhưng không phải workflow/repository được phép.
- Subject mismatch: attestation mô tả digest khác artifact đang triển khai.
- Source mismatch: commit/repository không khớp release đã duyệt.
- Builder mismatch: build đến từ runner/service không được phê duyệt.
- Parameter/dependency mismatch: build sử dụng input ngoài allowlist.
- Expired/revoked trust: certificate/key/identity không còn được tin cậy.
- Schema/predicate unsupported: verifier không hiểu version hoặc predicate type.

Không nên tự động chấp nhận artifact khi verifier không hiểu predicate. Có thể nâng cấp verifier hoặc chuyển qua quy trình exception có kiểm soát. Lưu bằng chứng lỗi và không ghi toàn bộ payload/secret vào log.

## Provenance compromise và ứng phó sự cố

Nếu nghi ngờ source, builder, signer hoặc registry bị compromise:

1. Xác định artifact digest, repository, commit, workflow, builder và khoảng thời gian ảnh hưởng.
2. Tạm dừng phát hành/triển khai từ identity hoặc pipeline liên quan.
3. Thu hồi/revoke signing identity, key hoặc trust binding theo quy trình.
4. Tìm artifact và attestation đã được phát hành trong thời gian nghi ngờ.
5. So sánh digest với bản build độc lập hoặc bản lưu trữ đáng tin cậy nếu có.
6. Kiểm tra cloud/CI audit, workflow change, runner image, dependency fetch và registry log.
7. Xác định deployment đang chạy digest nào và phạm vi khách hàng bị ảnh hưởng.
8. Rebuild từ source đã xác minh trong builder sạch, với dependency được kiểm tra.
9. Phát hành artifact/attestation mới và cập nhật deployment policy.
10. Lưu evidence, thông báo theo quy trình và rà soát nguyên nhân gốc.

Không chỉ xóa tag hoặc artifact bị nghi ngờ khỏi registry; mirror, cache, deployment node và bản sao bên ngoài có thể vẫn giữ nội dung. Cần theo dõi digest và xác minh những nơi đã tải artifact.

## Thiết kế Artifact provenance inventory

Mỗi loại artifact và pipeline phát hành cần một bản ghi để liên kết source, builder, dependency, attestation và consumer.

| Trường | Nội dung cần ghi |
|---|---|
| Artifact ID | Định danh sản phẩm/package/image |
| Artifact digest | Thuật toán và digest của artifact cuối cùng |
| Version/tag | Nhãn release, không thay thế digest |
| Source repository | URI, organization/project và owner |
| Source commit | Immutable commit SHA và release ref |
| Build definition | Workflow/build type, config digest và build target |
| Builder identity | Builder ID, service, runner class và version |
| Invocation | Build/run ID, thời gian và environment |
| Dependencies/materials | Package, module, base image, toolchain và digest |
| Parameters | External/internal parameters đã redaction |
| Provenance format | In-toto statement, SLSA predicate và version |
| Attestation | Reference, signature, issuer và certificate/key ID |
| Transparency evidence | Log entry/inclusion proof nếu áp dụng |
| SBOM/test evidence | Reference, digest, tool version và thời điểm |
| Release/deployment | Release manifest, environment và deployed digest |
| Verification policy | Allowed identity, source, builder, dependency và rule version |
| Owner/lifecycle | Team, status, exception, retention và review date |

Không lưu private key, OIDC token, signing secret hoặc payload nhạy cảm trong inventory. Dùng reference đến attestation, registry và evidence store có kiểm soát. Mỗi record phải chỉ ra artifact digest cuối cùng, tránh chỉ ghi tag.

## Quy trình khám phá và đánh giá Artifact provenance

### 1. Xác định phạm vi artifact

Liệt kê container image, package, binary, firmware, installer, chart, model và bundle được phát hành. Xác định registry, mirror, release channel, deployment consumer, owner và mức nhạy cảm.

### 2. Truy vết source và build definition

Xác định repository, immutable commit, branch/tag trigger, workflow file, build script, compiler, build image, build parameters và generated input. Kiểm tra build có sử dụng source hoặc dependency ngoài commit không.

### 3. Đánh giá builder và CI identity

Xác minh builder ID, runner isolation, workflow permission, OIDC trust, signing identity, job separation và audit. Xác định ai có thể sửa pipeline hoặc yêu cầu builder phát hành attestation.

### 4. Kiểm kê dependency và materials

Ghi package, module, provider, base image, toolchain, registry, version và digest đã resolve. Kiểm tra lock file, registry allowlist, dependency confusion và nguồn mirror.

### 5. Kiểm tra provenance và attestation

Xác định predicate/version, subject digest, source commit, builder, invocation, parameters và resolved dependencies. Xác minh chữ ký, issuer, identity, certificate/key và transparency evidence theo policy.

### 6. Kiểm tra release/deployment verification

Xác minh release pipeline/admission controller kiểm tra đúng digest, identity, source, builder và predicate. Kiểm tra tag mutation, artifact replacement, exception, fail-closed và audit decision.

### 7. Kiểm thử có phạm vi

Dùng artifact thử nghiệm và registry sandbox. Kiểm tra signature invalid, identity sai, digest mismatch, source mismatch, builder không được phép, attestation thiếu, dependency sai và replay. Không thay artifact production hoặc tắt verification trên hệ thống đang phục vụ người dùng.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi artifact, digest, source, builder, dependency, attestation, policy, consumer, owner, evidence và mức ưu tiên. Cập nhật khi đổi pipeline, builder, key, registry, dependency hoặc release process.

## Ví dụ: phát hành container image có provenance

Một nhóm Payments phát hành image cho API. Repository có branch protection; release workflow chỉ chạy trên commit đã merge vào nhánh được bảo vệ. CI dùng runner ephemeral, build từ commit SHA, lấy base image theo digest và resolve dependency qua registry được allowlist. Builder tạo image và provenance attestation; signing identity được cấp ngắn hạn qua OIDC và ràng buộc vào đúng workflow.

Luồng phát hành:

1. Pull request được review và merge theo policy.
2. Release job nhận commit SHA bất biến.
3. Builder xác minh source và ghi build invocation.
4. Dependency/base image được resolve và ghi digest.
5. Image được build, test và scan.
6. Builder tạo provenance gắn subject với image digest.
7. Signing service ký image và attestation.
8. Artifact cùng attestation được đẩy lên registry có ACL.
9. Release manifest ghi digest, provenance reference, SBOM và test evidence.
10. Deployment admission xác minh identity, issuer, source, builder, predicate và digest trước khi cho chạy.

### Ma trận xác minh

| Trường hợp | Kết quả mong đợi |
|---|---|
| Image digest khớp attestation, identity và builder hợp lệ | Cho phép nếu các gate khác đạt |
| Tag hợp lệ nhưng digest đã đổi | Từ chối hoặc yêu cầu verification lại |
| Signature hợp lệ từ repository khác | Từ chối vì identity không nằm trong allowlist |
| Provenance trỏ commit khác release đã duyệt | Từ chối |
| Builder ID không được phê duyệt | Từ chối |
| Attestation subject digest khác image | Từ chối |
| Dependency/base image không nằm trong policy | Từ chối hoặc yêu cầu exception có kiểm soát |
| Attestation thiếu | Chặn nếu policy bắt buộc provenance |
| Attestation cũ được dùng cho release context khác | Từ chối theo audience/invocation/expiry policy |
| Artifact được repackage sau khi ký | Tạo digest và provenance mới rồi xác minh lại |

Ví dụ này tạo liên kết từ source đến artifact và deployment. Việc image có provenance hợp lệ vẫn phải đi kèm kiểm tra lỗ hổng, cấu hình runtime, secret, quyền workload và kiểm thử nghiệp vụ.

## Ưu tiên rủi ro Artifact provenance

Các yếu tố nên dùng khi xếp hạng:

- Artifact production không có provenance hoặc attestation không thể xác minh.
- Builder identity không rõ, runner dùng chung hoặc có quyền quá rộng.
- Workflow có thể bị sửa bởi người không có quyền phát hành.
- Provenance được tạo bởi script cùng job mà không có builder trust độc lập.
- Subject digest không khớp artifact đang triển khai.
- Source chỉ ghi branch/tag có thể thay đổi, không có commit bất biến.
- Dependency/base image chỉ ghi tag hoặc version không có digest/source.
- Signing key nằm trong repository, runner hoặc secret dùng chung.
- Consumer chỉ kiểm tra chữ ký mà không kiểm tra signer/source/builder/predicate.
- Tag mutation, registry replacement hoặc mirror không được kiểm soát.
- Không có audit, transparency evidence hoặc quy trình revoke.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Artifact production có dấu hiệu bị thay hoặc builder/signer bị chiếm; provenance giả có thể được triển khai | Dừng release/triển khai liên quan, thu hồi identity và điều tra digest/deployment |
| Cao | Không ràng buộc source/builder/digest, signing key lộ hoặc CI identity quá rộng | Cô lập builder, rotate/revoke identity, bắt buộc attestation và verification |
| Trung bình | Dependency evidence, transparency, SBOM hoặc release binding chưa đầy đủ | Bổ sung evidence và policy theo thời hạn |
| Thấp | Source, builder, dependency, digest và attestation có thể xác minh; consumer enforce policy | Duy trì review và diễn tập sự cố |

Mức ưu tiên thực tế phụ thuộc loại artifact, quyền runtime, phạm vi triển khai, mức tin cậy của builder và khả năng phát hiện/thu hồi.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh provenance gắn đúng artifact và consumer thực thi đúng policy:

- Build tạo provenance cho mọi artifact production trong phạm vi.
- Source repository và commit là bất biến, đúng release được duyệt.
- Builder ID và workflow identity khớp allowlist.
- Dependency/base image có source và digest được ghi nhận.
- Subject digest khớp artifact cuối cùng.
- Signature và attestation được xác minh bằng trust policy cụ thể.
- Key/identity không thể được yêu cầu từ workflow hoặc branch không được phép.
- Attestation bị sửa, thiếu chữ ký hoặc sai issuer bị từ chối.
- Provenance từ repository/builder khác bị từ chối.
- Tag mutation không thay đổi artifact đã được phê duyệt mà không bị phát hiện.
- Plan/release manifest gắn với đúng digest và evidence.
- Deployment admission từ chối artifact thiếu provenance khi policy bắt buộc.
- Repackaging/re-signing tạo evidence mới cho digest mới.
- Revoked identity/key không còn được chấp nhận theo policy.
- Audit ghi digest, identity, predicate version và quyết định allow/deny.
- SBOM và vulnerability evidence tham chiếu đúng artifact digest.

Dùng artifact thử nghiệm, signing identity sandbox và registry thử nghiệm. Không dùng private key production hoặc thay tag production để kiểm tra. Kiểm thử fail-closed trong môi trường có thể rollback và có owner chịu trách nhiệm.

## Duy trì provenance theo vòng đời

Provenance cần được tạo và xác minh mỗi lần artifact mới được build hoặc phát hành. Cần rà soát lại khi:

- Thay source repository, branch protection hoặc release tag policy.
- Thay CI workflow, builder service, runner image hoặc build template.
- Thay OIDC issuer, subject claim, signing key hoặc certificate policy.
- Thay provider, compiler, build image, package manager hoặc dependency registry.
- Thay base image, module, package hoặc resolved dependency.
- Thay provenance predicate/version, attestation format hoặc verifier.
- Thay registry, mirror, cache, release manifest hoặc deployment admission.
- Repackage, sign, strip, compress hoặc transform artifact.
- Phát hiện builder compromise, key leak, artifact substitution hoặc provenance mismatch.

Đưa provenance generation vào build pipeline và verification vào release/deployment pipeline. Định kỳ kiểm tra identity allowlist, signer trust, builder isolation, artifact retention và consumer coverage. Khi ngừng một builder hoặc key, thu hồi trust, xử lý attestation cũ theo policy và xác định artifact nào cần rebuild.

Các chỉ số hữu ích gồm tỷ lệ artifact production có provenance, tỷ lệ attestation subject digest khớp, tỷ lệ consumer enforce verification, số build không có source commit, số dependency không có digest, số identity ngoài allowlist, số verification failure, thời gian thu hồi signer/builder và tỷ lệ release có SBOM/test evidence gắn đúng digest.

## Những nhầm lẫn thường gặp

- **Có checksum là có provenance.** Checksum chỉ nhận diện nội dung nếu digest được tin cậy; nó không chỉ ra ai tạo artifact.
- **Artifact được ký là artifact an toàn.** Chữ ký xác minh signer và integrity, không chứng minh code không có lỗ hổng.
- **Tag phiên bản là định danh bất biến.** Tag có thể thay đổi; cần triển khai theo digest.
- **Provenance là SBOM.** Provenance mô tả quá trình tạo; SBOM liệt kê thành phần.
- **Build từ main nghĩa là source đã được review.** Cần xác minh commit, branch protection, workflow và approval thực tế.
- **Provenance do script tự tạo luôn đáng tin.** Nếu script và key cùng bị kiểm soát bởi job không tin cậy, claim có thể bị giả mạo.
- **Keyless signing không cần trust policy.** OIDC issuer, subject, audience và workflow identity vẫn cần allowlist.
- **Transparency log chứng minh claim đúng.** Log ghi nhận claim; nó không xác minh sự thật của nội dung provenance.
- **SLSA label có thể dùng chỉ vì đã tạo attestation.** Cần đáp ứng yêu cầu đầy đủ của phiên bản/level được tuyên bố.
- **Reproducible build thay thế provenance.** Build tái tạo được không tự chứng minh builder hoặc source được phép.
- **Attestation hợp lệ có thể dùng cho mọi môi trường.** Cần ràng buộc digest, audience, release context và policy consumer.
- **Provenance tốt có nghĩa dependency an toàn.** Dependency vẫn cần SBOM, vulnerability scan, source review và policy.

## Tự kiểm tra

1. Artifact provenance trả lời những câu hỏi nào về source, builder và dependency?
2. Phân biệt artifact digest, signature, attestation, provenance và SBOM.
3. Vì sao deployment theo tag có thể tạo rủi ro thay thế artifact?
4. Subject digest trong attestation cần khớp với artifact nào?
5. Builder identity và CI isolation ảnh hưởng độ tin cậy provenance ra sao?
6. Những dependency/material nào nên được ghi nhận bằng digest?
7. Key-based signing và keyless signing có trust boundary nào?
8. Transparency log cung cấp bằng chứng gì và không chứng minh điều gì?
9. Consumer cần kiểm tra những claim nào trước khi triển khai artifact?
10. Vì sao provenance hợp lệ không thay thế vulnerability scan và runtime security?

## Kết luận

Artifact provenance liên kết artifact cụ thể với source, dependency, build parameters, builder và lần chạy đã tạo ra nó. Để bằng chứng có giá trị, cần ràng buộc statement với digest bất biến, tạo attestation từ builder có identity đáng tin cậy, bảo vệ signing key hoặc OIDC trust, ghi nhận dependency đã resolve và buộc release/deployment consumer xác minh chữ ký lẫn nội dung predicate. Kết hợp provenance với SBOM, vulnerability evidence, reproducible build, registry control và runtime policy giúp phát hiện artifact bị thay thế hoặc được tạo ngoài quy trình được phê duyệt.
