# Chữ ký image và kiểm chứng nguồn phát hành trước khi chạy

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, image container là artifact được tạo, lưu trữ, chuyển giao và chạy qua nhiều hệ thống. Một image có tên và tag hợp lệ chưa đủ chứng minh nội dung bên trong đáng tin cậy. Tag có thể được di chuyển sang digest khác, registry có thể lưu image do nhiều publisher đẩy lên, và một image có thể bị thay thế sau khi pipeline kiểm thử hoàn tất. Chữ ký số cùng thông tin provenance giúp xác minh artifact đang dùng đúng với nội dung đã được publisher ký và được tạo từ quy trình phát hành được chấp thuận.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào chữ ký image, digest, identity của người phát hành, attestation và quy trình kiểm chứng nguồn gốc trước khi triển khai container.

Sau bài học, người học có thể:

- Phân biệt image tag, image digest, chữ ký và provenance.
- Giải thích chữ ký số chứng minh điều gì và không chứng minh điều gì.
- Ký image bằng khóa hoặc cơ chế keyless.
- Xác minh chữ ký gắn với đúng digest trước khi chạy.
- Kiểm tra identity của signer và OIDC issuer trong quy trình keyless.
- Đọc và xác minh attestation như SLSA provenance hoặc SBOM.
- Thiết lập policy gate để từ chối image không đáp ứng yêu cầu.
- Lưu bằng chứng kiểm chứng và xử lý các trường hợp chữ ký sai, thiếu hoặc không đáng tin.

## 1. Vì sao cần xác minh image trước khi chạy?

Một container runtime thường lấy image từ local image store hoặc registry rồi tạo container. Nếu chỉ kiểm tra tên image, người vận hành có thể không biết chính xác nội dung nào sẽ được chạy.

Ví dụ, một manifest có thể được tham chiếu bằng:

~~~text
registry.example.com/team/api:1.4.2
~~~

Tag 1.4.2 là nhãn dễ đọc, nhưng registry có thể cho phép tag được cập nhật. Sau một lần push mới, cùng tag có thể trỏ tới digest khác. Vì vậy, hai máy triển khai ở hai thời điểm có thể tải nội dung khác nhau dù cùng dùng một tag.

Image digest định danh nội dung manifest bằng hàm băm mật mã. Ví dụ:

~~~text
registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest giúp xác định artifact cụ thể. Tuy nhiên, digest chỉ cho biết nội dung đang tham chiếu; nó không tự chứng minh ai đã tạo image, source code nào được dùng hoặc quy trình build có đáng tin hay không.

Chữ ký và attestation bổ sung bằng chứng:

- **Digest:** xác định chính xác nội dung image.
- **Chữ ký:** chứng minh một identity hoặc chủ thể giữ khóa đã ký digest đó.
- **Certificate/identity:** cung cấp thông tin để xác minh signer và nguồn cấp chứng thư.
- **Provenance:** mô tả nguồn source, builder, quy trình và tham số tạo artifact.
- **SBOM attestation:** mô tả các thành phần phần mềm có trong artifact.
- **Policy:** quyết định bằng chứng nào đủ điều kiện để image được triển khai.

## 2. Chuỗi kiểm chứng trước khi chạy

Một quy trình kiểm chứng image có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    REF["Image reference từ release manifest"] --> DIGEST["Resolve và khóa digest"]
    DIGEST --> SIG["Xác minh chữ ký"]
    SIG --> ID{"Signer đúng identity được phép?"}
    ID -->|Không| DENY["Từ chối triển khai"]
    ID -->|Có| ATT["Xác minh provenance / attestation"]
    ATT --> SOURCE{"Source, builder, workflow đạt policy?"}
    SOURCE -->|Không| DENY
    SOURCE -->|Có| POLICY{"Policy gate cho phép?"}
    POLICY -->|Không| DENY
    POLICY -->|Có| RUN["Cho phép pull và chạy image theo digest"]
~~~

Thứ tự quan trọng:

1. Xác định digest của artifact sẽ triển khai.
2. Xác minh chữ ký gắn với digest đó.
3. Xác minh signer là publisher hoặc workload identity được tổ chức tin cậy.
4. Kiểm tra provenance, source repository, commit, builder và workflow.
5. Kiểm tra các attestation bổ sung như SBOM hoặc kết quả kiểm thử.
6. Đánh giá toàn bộ bằng chứng theo policy.
7. Chỉ chạy image theo digest đã được kiểm chứng.

Không dùng kết quả xác minh của một tag để suy ra mọi digest từng được tag đó trỏ tới đều đáng tin.

## 3. Digest, tag và chữ ký khác nhau như thế nào?

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Repository | registry.example.com/team/api | Vị trí lưu trữ artifact |
| Tag | 1.4.2 | Nhãn có thể thay đổi để người dùng tham chiếu |
| Digest | sha256:... | Định danh nội dung manifest |
| Signature | Chữ ký trên digest | Bằng chứng signer đã ký artifact |
| Certificate | Chứng thư gắn với identity | Cơ sở kiểm tra khóa và danh tính signer |
| Attestation | Provenance hoặc SBOM | Tuyên bố có cấu trúc về artifact |

Một image có thể có nhiều tag trỏ tới cùng digest. Một tag cũng có thể trỏ tới digest mới theo thời gian. Chữ ký phải được xác minh với digest thực tế sẽ chạy.

### Dùng digest khi phát hành

Sau khi build và push image, lấy digest do registry trả về hoặc inspect manifest:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Ghi nhận digest chính xác trong release metadata. Khi triển khai, dùng reference theo digest:

~~~bash
docker pull registry.example.com/team/api@sha256:<DIGEST>
docker run --rm registry.example.com/team/api@sha256:<DIGEST>
~~~

Thay <DIGEST> bằng digest đầy đủ do registry cung cấp. Không tự tạo hoặc cắt ngắn digest trong release manifest.

## 4. Chữ ký số chứng minh điều gì?

Chữ ký số được tạo bằng private key và xác minh bằng public key hoặc certificate tương ứng. Trong quy trình ký image, signer thường ký một payload liên kết với digest của image.

Nếu chữ ký hợp lệ:

- Nội dung được ký chưa bị thay đổi so với payload mà chữ ký bao phủ.
- Chữ ký được tạo bởi chủ thể giữ private key tương ứng hoặc identity được chứng minh qua certificate.
- Có thể xác minh artifact đã được một signer cụ thể chấp thuận, nếu trust policy xác định signer đó đáng tin.

Chữ ký hợp lệ không tự chứng minh:

- Source code không có lỗ hổng.
- Builder không bị xâm nhập.
- Dependency đều an toàn.
- Image đã được kiểm thử đầy đủ.
- Signer có quyền phát hành cho repository đó nếu policy chưa ràng buộc quyền.
- Image phù hợp với môi trường triển khai.

Do đó, chữ ký là một phần của chuỗi tin cậy. Cần kết hợp xác minh identity, provenance, scan, SBOM và policy.

## 5. Ký image bằng khóa với Cosign

Cosign thuộc hệ sinh thái Sigstore và hỗ trợ ký, xác minh image container cùng các artifact liên quan. Có thể dùng khóa riêng hoặc keyless signing.

Ví dụ tạo cặp khóa:

~~~bash
cosign generate-key-pair
~~~

Lệnh tạo private key và public key theo cơ chế của Cosign. Private key phải được bảo vệ trong secret manager hoặc hệ thống quản lý khóa; không commit private key vào source repository.

### Ký image theo digest

Trước tiên xác định digest của image đã push:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Sau đó ký reference digest:

~~~bash
cosign sign --key cosign.key registry.example.com/team/api@sha256:<DIGEST>
~~~

Thao tác ký có thể yêu cầu registry hỗ trợ lưu trữ chữ ký/artifact liên quan và thông tin xác thực registry phù hợp.

### Xác minh chữ ký

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Kết quả thành công cho biết chữ ký khớp với image reference theo public key được cung cấp. Nếu xác minh thất bại, không tiếp tục chạy image cho tới khi hiểu nguyên nhân.

### Quản lý khóa

Private key cần được:

- Lưu trong secret manager, HSM hoặc hệ thống quản lý khóa được tổ chức phê duyệt.
- Cấp quyền truy cập tối thiểu cho release workflow.
- Không đặt trong image, build context hoặc log.
- Luân chuyển theo quy trình khi nghi ngờ bị lộ.
- Thu hồi hoặc loại bỏ khỏi trust policy khi không còn được phép ký.

Public key có thể được phân phối cho hệ thống xác minh, nhưng phải có kênh tin cậy để người triển khai biết đó là public key chính thức của publisher.

## 6. Keyless signing và identity của publisher

Keyless signing cho phép workflow sử dụng danh tính workload được xác thực qua OIDC thay vì quản lý một private key dài hạn cho từng pipeline. Trong mô hình Sigstore, signer lấy certificate ngắn hạn gắn với identity đã được nhà cung cấp OIDC xác thực.

Một quy trình keyless điển hình:

1. CI workflow được cấp OIDC identity.
2. Cosign yêu cầu certificate ngắn hạn từ Fulcio.
3. Artifact được ký bằng khóa tạm thời tương ứng.
4. Chữ ký và certificate được lưu cùng artifact.
5. Transparency log như Rekor ghi nhận sự kiện ký theo cấu hình hệ sinh thái.
6. Bên triển khai xác minh chữ ký, certificate identity, issuer và bằng chứng transparency tương ứng.

Ưu điểm:

- Giảm nhu cầu lưu private key dài hạn trong CI.
- Có thể ràng buộc signer với repository, workflow hoặc service identity.
- Certificate ngắn hạn làm giảm thời gian hữu dụng nếu credential tạm thời bị lộ.
- Có thể kiểm tra nguồn identity theo OIDC issuer.

Keyless không có nghĩa là không cần trust policy. Người xác minh vẫn phải kiểm tra identity chính xác và issuer được phép.

## 7. Xác minh keyless theo certificate identity

Ví dụ xác minh image được ký bởi một GitHub Actions workflow cụ thể:

~~~bash
cosign verify \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/tags/v1.4.2" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Các giá trị ví dụ phải được thay bằng identity và issuer thực tế của tổ chức. Không dùng một biểu thức identity quá rộng nếu policy yêu cầu một repository hoặc workflow cụ thể.

Kiểm tra:

- Certificate identity có đúng organization/repository không?
- Workflow path có phải workflow phát hành được phê duyệt không?
- Ref/branch/tag có thuộc phạm vi release hợp lệ không?
- OIDC issuer có đúng nhà cung cấp CI đã được tin cậy không?
- Digest trong chữ ký có trùng digest sẽ chạy không?

Nếu identity chỉ chứng minh một workflow thuộc repository, cần kiểm tra thêm quyền sửa workflow và quy trình bảo vệ branch/tag. Một workflow bị sửa trái phép có thể trở thành nguồn phát hành không đáng tin.

## 8. Transparency log và khả năng kiểm toán

Transparency log ghi nhận các sự kiện ký để người khác có thể kiểm tra tính công khai và khả năng phát hiện sự kiện bất thường. Trong hệ sinh thái Sigstore, Rekor là transparency log thường được dùng cùng keyless signing.

Transparency log hỗ trợ:

- Kiểm tra chữ ký/certificate đã được ghi nhận.
- Tăng khả năng phát hiện việc ký artifact không minh bạch.
- Lưu bằng chứng có thể tham chiếu trong kiểm toán.
- Hỗ trợ điều tra khi có nhiều signer hoặc artifact cùng tên.

Transparency log không tự quyết định image có an toàn hay không. Một chữ ký có thể được ghi nhận công khai nhưng vẫn đến từ identity không được tổ chức cho phép.

Trong môi trường yêu cầu riêng tư hoặc offline, cần lựa chọn cách lưu trữ và xác minh bằng chứng phù hợp với chính sách tổ chức; không giả định mọi hệ thống đều có thể truy cập dịch vụ transparency log công cộng.

## 9. Xác minh provenance trước khi chạy

Provenance là attestation mô tả cách artifact được tạo. Một provenance statement có thể ghi:

- Source repository.
- Commit hoặc revision.
- Builder identity.
- Build workflow.
- Tham số và dependency đầu vào.
- Thời điểm build.
- Subject digest của artifact đầu ra.

Provenance giúp trả lời: image này được tạo từ source nào, bởi builder nào, qua workflow nào và artifact đầu ra có digest nào?

Một provenance hợp lệ về chữ ký vẫn cần được đánh giá nội dung. Ví dụ, provenance có thể được ký bởi một builder hợp lệ nhưng source repository hoặc workflow không nằm trong danh sách được chấp thuận.

### Xác minh SLSA provenance với Cosign

Nếu image có SLSA provenance attestation phù hợp, có thể xác minh:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Với keyless, dùng certificate identity và OIDC issuer tương ứng:

~~~bash
cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Tên loại predicate và cú pháp xác minh cần phù hợp với phiên bản Cosign và định dạng attestation được phát hành. Đọc nội dung statement sau khi xác minh chữ ký; xác minh cryptographic không thay thế việc đánh giá các trường provenance.

## 10. SBOM và các attestation khác

SBOM (Software Bill of Materials) liệt kê thành phần phần mềm có trong image, chẳng hạn package hệ điều hành, thư viện ứng dụng và phiên bản dependency.

SBOM giúp:

- Tra cứu image có chứa package bị ảnh hưởng bởi một CVE hay không.
- So sánh thành phần giữa các release.
- Hỗ trợ kiểm toán giấy phép.
- Theo dõi dependency trực tiếp và gián tiếp.
- Hỗ trợ phản ứng khi có lỗ hổng mới được công bố.

SBOM có thể được đính kèm image dưới dạng attestation. Cần xác minh chữ ký của attestation và kiểm tra subject digest để chắc chắn SBOM mô tả đúng image đang chạy.

Ví dụ xác minh attestation có predicate type SBOM theo cấu hình phát hành:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type spdxjson \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Loại predicate cụ thể phụ thuộc định dạng được pipeline phát hành. Một số hệ thống dùng SPDX, CycloneDX hoặc predicate tùy chỉnh.

Ngoài SBOM và provenance, tổ chức có thể phát hành attestation về:

- Kết quả vulnerability scan.
- Kết quả kiểm thử.
- Tuân thủ license.
- Chính sách build.
- Kiểm tra cấu hình image.

Không chấp nhận một attestation chỉ vì nó có tên phù hợp. Cần xác minh signer, subject digest, predicate type, nội dung và thời điểm.

## 11. Kiểm tra subject digest trong attestation

Một attestation phải mô tả đúng subject artifact mà policy đang xét. Nếu image có digest A nhưng attestation lại tham chiếu digest B, không được dùng attestation đó để chứng minh image A.

Khi đọc statement, kiểm tra:

- Subject name và digest.
- Predicate type.
- Builder identity.
- Source repository và revision.
- Build invocation hoặc workflow.
- Thời điểm và các tham số có ý nghĩa với policy.

Không lấy provenance của một image khác cùng tag hoặc cùng repository để thay thế. Digest là liên kết quan trọng giữa chữ ký, attestation và artifact.

## 12. Nguồn phát hành đáng tin cậy là gì?

Nguồn phát hành (publisher/source) là danh tính hoặc quy trình có thẩm quyền tạo và ký artifact. Tổ chức cần định nghĩa rõ nguồn nào được phép phát hành từng image.

Ví dụ policy có thể yêu cầu:

- Repository thuộc organization đã được phê duyệt.
- Workflow nằm trong đường dẫn release workflow được kiểm soát.
- Source revision là commit đã được review.
- Builder identity thuộc CI runner được quản lý.
- Release được tạo từ tag đã ký hoặc branch được bảo vệ.
- Image được ký bằng key hoặc workload identity được tin cậy.
- Provenance có subject digest trùng với image triển khai.
- SBOM và kết quả scan đáp ứng ngưỡng rủi ro của tổ chức.

Tên repository hoặc namespace registry không đủ chứng minh publisher. Bất kỳ ai có quyền push vào registry có thể đẩy image vào một namespace nếu ACL cho phép; chữ ký và identity policy giúp phân biệt nguồn phát hành.

## 13. Tạo release manifest khóa image theo digest

Một release manifest có thể ghi lại image và digest đã được kiểm chứng:

~~~yaml
release:
  version: "1.4.2"
  services:
    api:
      image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      source_commit: "abcdef1234567890"
      signer_identity: "release-workflow"
~~~

Manifest trên là ví dụ mô tả. Trong quy trình thực tế, digest phải lấy từ kết quả push/build và được kiểm chứng; không nhập thủ công một digest giả.

Khi cập nhật release:

1. Build image từ source revision đã được phê duyệt.
2. Push image lên registry.
3. Lấy digest từ registry.
4. Ký digest.
5. Phát hành provenance và SBOM attestation.
6. Xác minh chữ ký và attestation.
7. Ghi digest vào release manifest.
8. Triển khai theo digest thay vì tag di động.

Nếu tag được di chuyển sau khi manifest được tạo, triển khai theo digest vẫn giữ tham chiếu đến artifact đã chọn.

## 14. Kiểm tra image bằng policy trước khi chạy

Xác minh chữ ký thủ công hữu ích khi học hoặc điều tra. Trong môi trường nhiều service, nên tự động hóa thành policy gate ở pipeline hoặc admission controller.

Policy có thể yêu cầu:

| Điều kiện | Kết quả khi không đạt |
|---|---|
| Image reference phải có digest | Từ chối tag không khóa nội dung |
| Chữ ký hợp lệ | Từ chối image không có chữ ký hoặc chữ ký sai |
| Signer identity nằm trong allowlist | Từ chối signer không được phê duyệt |
| OIDC issuer đúng | Từ chối certificate từ issuer không tin cậy |
| Provenance subject khớp digest | Từ chối attestation không mô tả image |
| Source repository/workflow hợp lệ | Từ chối artifact từ pipeline không được phép |
| SBOM hoặc scan đạt yêu cầu | Từ chối artifact vi phạm ngưỡng policy |

Một số cách triển khai:

- CI pipeline chạy Cosign verify trước khi publish release.
- Admission controller xác minh image trước khi workload được tạo trong Kubernetes.
- Policy engine như Kyverno hoặc Gatekeeper áp dụng quy tắc về image registry, digest và attestation.
- Runtime/deployment platform tích hợp verifier để chặn image không đáp ứng policy.

Docker Engine không tự động thực thi mọi policy chữ ký và provenance chỉ vì image đã được ký. Cần có bước xác minh hoặc admission/policy component thực sự chạy trước khi container được tạo.

## 15. Kiểm chứng trước khi chạy với Docker CLI

Một quy trình thủ công có thể gồm:

### Bước 1: Chọn digest

~~~bash
IMAGE=registry.example.com/team/api@sha256:<DIGEST>
~~~

Trong pipeline, lấy giá trị này từ release metadata đã được xác thực. Không lấy từ một tag có thể bị thay đổi giữa bước verify và bước run.

### Bước 2: Xác minh chữ ký

Với public key:

~~~bash
cosign verify --key cosign.pub "$IMAGE"
~~~

Với keyless:

~~~bash
cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  "$IMAGE"
~~~

### Bước 3: Xác minh provenance

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  "$IMAGE"
~~~

Sau đó kiểm tra nội dung statement theo policy: source repository, revision, builder và subject digest.

### Bước 4: Pull theo digest và kiểm tra

~~~bash
docker pull "$IMAGE"
docker image inspect "$IMAGE"
~~~

### Bước 5: Chạy đúng reference đã xác minh

~~~bash
docker run --rm "$IMAGE"
~~~

Không thay biến IMAGE bằng tag khác giữa bước verify và run. Nếu hệ thống triển khai dùng manifest hoặc cấu hình Compose, phải bảo đảm service image reference trùng digest đã được xác minh.

## 16. Kết hợp xác minh với Docker Compose

Compose có thể khai báo image theo digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    restart: unless-stopped
~~~

Compose dùng đúng digest khi pull hoặc tạo container. Tuy nhiên, bản thân cấu hình này không chứng minh chữ ký hợp lệ.

Có thể thêm bước xác minh trước lệnh triển khai:

~~~bash
IMAGE=registry.example.com/team/api@sha256:<DIGEST>

cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  "$IMAGE"

cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  "$IMAGE"

docker compose pull
docker compose up -d
~~~

Trong pipeline thật, phải bảo đảm Compose file đang dùng đúng reference trong biến IMAGE đã xác minh. Có thể tạo Compose override hoặc release file từ manifest đã kiểm chứng. Không chỉ xác minh biến IMAGE nhưng lại chạy một tag khác trong Compose file.

## 17. Phân biệt chữ ký image với image scanning

Chữ ký và vulnerability scan trả lời các câu hỏi khác nhau:

| Cơ chế | Câu hỏi |
|---|---|
| Digest | Artifact cụ thể là nội dung nào? |
| Signature | Ai đã ký artifact này và chữ ký có hợp lệ không? |
| Provenance | Artifact được tạo từ source và quy trình nào? |
| SBOM | Artifact chứa những thành phần nào? |
| Vulnerability scan | Thành phần có lỗ hổng đã biết nào? |
| Policy | Artifact có đủ điều kiện triển khai không? |

Image có chữ ký hợp lệ vẫn có thể chứa package có CVE nghiêm trọng. Image scan sạch ở thời điểm build vẫn có thể bị ảnh hưởng bởi CVE được công bố sau đó. Vì vậy, policy cần kết hợp bằng chứng nguồn gốc với đánh giá rủi ro bảo mật cập nhật.

## 18. Xử lý khi xác minh thất bại

Không chạy image nếu chữ ký hoặc attestation không đạt policy. Điều tra theo nhóm nguyên nhân:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không tìm thấy chữ ký | Publisher chưa ký, registry không lưu artifact hoặc sai reference | Kiểm tra digest, registry và bước sign |
| Chữ ký không hợp lệ | Nội dung, payload hoặc signature không khớp | Lấy lại artifact và kiểm tra chuỗi phát hành |
| Public key không khớp | Dùng nhầm key hoặc key đã luân chuyển | Lấy key từ kênh trust chính thức và kiểm tra rotation |
| Identity không khớp | Workflow/repository/ref khác policy | Kiểm tra certificate identity và release workflow |
| OIDC issuer không khớp | Certificate đến từ issuer khác | Xác minh issuer được phê duyệt |
| Attestation thiếu | Pipeline chưa phát hành predicate cần thiết | Bổ sung bước tạo attestation |
| Subject digest khác | Attestation mô tả image khác | Từ chối và tạo lại bằng chứng cho đúng digest |
| Provenance sai source | Build từ repository hoặc commit không được phép | Kiểm tra source revision và builder workflow |
| Registry không trả artifact | Registry hoặc client chưa hỗ trợ cách lưu trữ đang dùng | Kiểm tra compatibility, referrers và phiên bản tool |

Không sửa policy để cho qua một lỗi xác minh mà chưa có phê duyệt. Nếu publisher hợp lệ vừa luân chuyển khóa hoặc thay workflow, cập nhật trust policy qua quy trình quản trị.

## 19. Luân chuyển khóa và thu hồi niềm tin

Chữ ký chỉ hữu ích khi trust anchor được quản lý tốt. Khi private key bị lộ hoặc signer không còn được phép phát hành:

1. Dừng sử dụng credential bị ảnh hưởng.
2. Xác định khoảng thời gian và artifact đã được ký bằng key/identity đó.
3. Thu hồi hoặc loại key/identity khỏi policy tin cậy.
4. Tạo key mới hoặc cập nhật workload identity.
5. Ký lại artifact cần tiếp tục phát hành theo quy trình.
6. Xem xét lại release manifest và workload đang chạy.
7. Lưu bằng chứng điều tra và thay đổi policy.

Với keyless, cần quản lý trust policy về OIDC issuer, repository, workflow và ref. Nếu workflow identity bị xâm nhập, certificate ngắn hạn không tự loại bỏ rủi ro phát hành trái phép trong thời gian credential bị kiểm soát.

## 20. Legacy signing và Docker Content Trust

Một số hệ thống cũ dùng Docker Content Trust/Notary v1 để ký và xác minh tag. Khi duy trì hệ thống legacy, cần hiểu trust metadata, key management và cách client xác minh tag trước khi pull/run.

Với hệ thống mới, cần chọn cơ chế ký và xác minh đang được registry, CI và runtime hỗ trợ, chẳng hạn Sigstore Cosign cùng OCI artifacts/attestations. Không trộn lẫn khái niệm chữ ký tag của hệ thống legacy với chữ ký digest theo workflow mới nếu chưa xác định rõ trust model.

Khi di chuyển:

- Liệt kê publisher, key và repository đang được tin cậy.
- Xác định artifact nào có metadata chữ ký legacy.
- Chọn định dạng chữ ký/attestation mới và cách lưu trong registry.
- Chuyển pipeline ký và pipeline xác minh theo từng giai đoạn.
- Chạy song song kiểm chứng nếu cần trong thời gian chuyển đổi.
- Chỉ bỏ cơ chế cũ sau khi consumer đã dùng được trust policy mới.

## 21. Thực hành tổng hợp: ký và xác minh một image

Giả sử nhóm phát triển phát hành API image lên registry. Mục tiêu là chỉ triển khai image có digest đã khóa, chữ ký từ release workflow được phê duyệt và provenance chỉ tới source repository đúng.

### Bước 1: Build và push

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Ghi nhận digest đầy đủ từ registry.

### Bước 2: Ký image

Với key pair:

~~~bash
cosign sign --key cosign.key registry.example.com/team/api@sha256:<DIGEST>
~~~

Hoặc dùng keyless trong CI có OIDC identity được phê duyệt:

~~~bash
cosign sign registry.example.com/team/api@sha256:<DIGEST>
~~~

### Bước 3: Phát hành provenance và SBOM

Pipeline build tạo provenance và SBOM cho đúng digest. Attestation phải được ký bởi identity được policy tin cậy.

### Bước 4: Xác minh chữ ký

~~~bash
cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

### Bước 5: Xác minh provenance

~~~bash
cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Kiểm tra subject digest, source repository, commit và builder identity trong statement.

### Bước 6: Đưa digest vào cấu hình triển khai

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST>
~~~

Release pipeline tạo file cấu hình từ digest đã xác minh. Bước triển khai phải chạy đúng reference đó.

### Bước 7: Kiểm tra policy gate

Thử các trường hợp:

- Chữ ký hợp lệ từ release workflow được phép: chấp nhận.
- Chữ ký hợp lệ nhưng identity từ fork hoặc workflow không được phép: từ chối.
- Không có chữ ký: từ chối.
- Provenance có subject digest khác image: từ chối.
- Provenance trỏ tới source commit không được phê duyệt: từ chối.
- Image có chữ ký đúng nhưng scan vượt ngưỡng policy: từ chối hoặc yêu cầu phê duyệt ngoại lệ.

Ghi nhận digest, signer identity, kết quả xác minh và quyết định policy vào log phát hành để có thể kiểm toán sau này.

## 22. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Vì sao triển khai theo tag có thể dẫn tới chạy image khác với image đã kiểm thử?
2. Digest chứng minh điều gì và không chứng minh điều gì?
3. Chữ ký hợp lệ có đủ để kết luận image không có lỗ hổng không?
4. Vì sao phải xác minh signer identity và OIDC issuer thay vì chỉ kiểm tra certificate có hợp lệ?
5. Keyless signing giảm nhu cầu quản lý private key dài hạn như thế nào?
6. Provenance giúp kiểm tra source repository, commit và builder ra sao?
7. Vì sao attestation có chữ ký hợp lệ nhưng subject digest sai vẫn phải bị từ chối?
8. Phân biệt SBOM với vulnerability scan.
9. Vì sao Docker không tự động áp dụng mọi policy chữ ký chỉ vì image đã được ký?
10. Khi registry không lưu hoặc trả về chữ ký, cần kiểm tra những thành phần nào của hệ thống?
11. Làm thế nào bảo đảm Compose chạy đúng digest đã được xác minh ở bước trước?
12. Khi private key bị lộ hoặc workflow identity bị xâm nhập, cần cập nhật trust policy như thế nào?

## 23. Ghi nhớ

- Tag là nhãn có thể thay đổi; digest xác định nội dung image cụ thể.
- Chữ ký liên kết signer với digest nhưng không tự chứng minh source an toàn hoặc image không có lỗ hổng.
- Xác minh chữ ký cần kiểm tra đúng digest và identity/key được tổ chức tin cậy.
- Keyless signing dùng workload identity và certificate ngắn hạn; trust policy vẫn phải ràng buộc OIDC issuer, repository và workflow.
- Provenance mô tả source, builder và quy trình tạo artifact; subject digest phải khớp image triển khai.
- SBOM liệt kê thành phần phần mềm; vulnerability scan đánh giá lỗ hổng đã biết.
- Docker default runtime không tự thực thi toàn bộ policy chữ ký/provenance; cần policy gate hoặc admission verifier.
- Triển khai theo digest đã xác minh để tránh tag thay đổi giữa bước kiểm chứng và bước chạy.
- Quản lý private key, certificate identity, transparency log và quy trình luân chuyển niềm tin.
- Từ chối image khi chữ ký, identity, provenance hoặc policy không đạt; không bỏ qua lỗi xác minh để tiếp tục phát hành.
