# Không coi pipeline xanh là bằng chứng tuyệt đối về an toàn sản phẩm

Một pipeline GitLab CI/CD màu xanh cho biết những job được tạo trong pipeline đã đạt trạng thái thành công theo cấu hình và điều kiện chạy của lần đó. Nó không chứng minh rằng mọi thành phần của sản phẩm đều an toàn, mọi kiểm tra cần thiết đều đã chạy, artifact được tạo ra đúng từ mã nguồn đã review hoặc môi trường production đang vận hành an toàn.

Pipeline chỉ kiểm tra những gì nhóm đã cấu hình, những đầu vào mà công cụ nhận diện được và những điều kiện mà job thực sự thực thi. Một kiểm tra có thể bị bỏ qua bởi rules, chạy với dữ liệu thiếu, dùng cơ sở dữ liệu lỗ hổng cũ hoặc không bao phủ một loại dependency. Runner, pipeline configuration, package registry và artifact cũng nằm trong chuỗi cung ứng; nếu một mắt xích bị thay đổi, kết quả kiểm thử có thể không còn đại diện cho sản phẩm được phát hành.

Vì vậy, trạng thái xanh là một tín hiệu vận hành hữu ích. Quyết định phát hành cần thêm bằng chứng về nguồn gốc, thành phần, tính toàn vẹn và danh tính của artifact, cùng chính sách xác minh trước khi triển khai.

## 1. Pipeline xanh thực sự chứng minh điều gì?

GitLab tạo pipeline graph từ cấu hình tại ref/commit được chọn, sau đó chạy các job thỏa mãn rules, needs, stage, điều kiện thủ công và quyền truy cập. Trạng thái pipeline được tổng hợp từ những job và quan hệ mà GitLab đã tạo.

Một pipeline xanh thường cho biết:

- Các job bắt buộc đã được tạo và hoàn tất thành công theo cấu hình.
- Các script trả về trạng thái thành công theo quy ước của Runner và shell.
- Những dependency giữa job trong pipeline đã thỏa mãn.
- Các report mà job tạo ra đã được upload nếu cấu hình và quá trình upload thành công.
- Các điều kiện pipeline được khai báo đã cho phép pipeline kết thúc thành công.

Pipeline xanh không tự chứng minh:

- Tất cả loại kiểm tra bảo mật hoặc kiểm thử đã được cấu hình.
- Các job bị skipped, manual, allow_failure hoặc không được tạo đã được kiểm tra.
- Scanner đã đọc được mọi file, mọi dependency hoặc mọi kiến trúc của sản phẩm.
- Cơ sở dữ liệu advisory đã biết mọi lỗ hổng hoặc gói độc hại.
- Runner, image build, dependency, file include và cache đều đáng tin cậy.
- Artifact đang được triển khai là đúng artifact đã được kiểm thử.
- Artifact không bị thay đổi sau khi build.
- Môi trường production, secret, quyền truy cập và dịch vụ runtime an toàn.

| Quan sát trong pipeline | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Unit test màu xanh | Những test đã chạy không báo lỗi. | Không có lỗi trong các nhánh chưa được test hoặc trong runtime. |
| Dependency scan màu xanh | Scanner hoàn tất theo cấu hình và dữ liệu đầu vào đã nhận. | Không có dependency độc hại hoặc lỗ hổng chưa được công bố. |
| Container scan màu xanh | Image được quét không có finding vượt ngưỡng mà job đang áp dụng. | Image an toàn trước mọi kiểu tấn công hoặc đúng image sẽ deploy. |
| Secret detection màu xanh | Scanner không báo secret theo phạm vi và quy tắc hiện tại. | Không có secret trong log, artifact, cache, biến runtime hoặc định dạng chưa nhận diện. |
| Build thành công | Toolchain đã tạo được đầu ra. | Đầu ra được tạo từ đúng nguồn, toolchain và dependency đáng tin cậy. |
| Deploy thành công | Lệnh triển khai đã hoàn tất theo cách script báo cáo. | Ứng dụng không có lỗi nghiệp vụ, cấu hình hoặc rủi ro runtime. |

Một job có thể thành công vì script không phát hiện lỗi, vì dữ liệu đầu vào không có nội dung để quét hoặc vì lỗi scanner được xử lý như cảnh báo. Hãy xem log, report và điều kiện của job trước khi dùng trạng thái xanh làm bằng chứng.

## 2. Chuỗi cung ứng có nhiều ranh giới tin cậy

Sản phẩm được tạo từ nhiều thành phần, không chỉ từ source code:

~~~mermaid
flowchart TD
    A["Source code, commit, review"] --> B["CI configuration và includes"]
    B --> C["Dependencies, package sources, build tools"]
    C --> D["Runner, executor, secrets, cache"]
    D --> E["Build và test"]
    E --> F["Artifact, image, package"]
    F --> G["SBOM, provenance, signature"]
    G --> H["Registry và release gate"]
    H --> I["Deploy vào staging/production"]
    I --> J["Runtime, data, identity và network"]
~~~

Mỗi mũi tên là một điểm cần kiểm soát. Ví dụ:

- Source có thể bị thay đổi sau review hoặc branch protection cấu hình sai.
- File CI có thể nạp một template bên ngoài đã bị thay đổi.
- Package manager có thể tải nhầm package cùng tên từ registry không tin cậy.
- Runner có thể bị xâm nhập, dùng image build đã thay đổi hoặc để lại dữ liệu từ job trước.
- Cache có thể chứa đầu ra không phù hợp với commit hiện tại hoặc bị chia sẻ qua ranh giới tin cậy.
- Registry có thể cho phép ghi đè tag hoặc xóa image cũ.
- Deployment job có thể lấy artifact khác với artifact đã được test.
- Runtime có thể gặp cấu hình sai, secret lộ hoặc lỗ hổng mới sau khi phát hành.

Một chuỗi cung ứng đáng tin cậy cần kiểm tra từng ranh giới và lưu lại bằng chứng để người nhận artifact có thể xác minh.

## 3. Những lý do thường gặp khiến pipeline xanh tạo cảm giác an toàn sai

### 3.1. Job không chạy nhưng pipeline vẫn xanh

GitLab chỉ đánh giá job được tạo trong pipeline. Một job có thể không xuất hiện do:

- **rules** hoặc **workflow:rules** không khớp nguồn pipeline, branch hoặc điều kiện changes.
- Job được cấu hình **when: manual** và chưa được người có quyền khởi chạy.
- Job bị loại bởi điều kiện include hoặc biến điều khiển.
- Scanner chỉ chạy trên default branch trong khi thay đổi đang ở một branch khác.
- Pipeline con không được trigger hoặc trigger job không chờ trạng thái downstream.

Ngoài ra, job có **allow_failure: true** có thể thất bại mà không làm pipeline thất bại. Cấu hình này hữu ích cho kiểm tra thử nghiệm hoặc cảnh báo, nhưng không nên dùng cho gate bắt buộc nếu tổ chức kỳ vọng lỗi sẽ chặn phát hành.

Khi review pipeline, kiểm tra danh sách job đã chạy, skipped, manual và allowed to fail. Không chỉ nhìn màu tổng thể.

### 3.2. Scanner chỉ thấy phần dữ liệu được cung cấp

Dependency scanner cần lockfile, dependency graph hoặc manifest được hỗ trợ. Nếu repository thiếu lockfile, có nhiều package manager hoặc dependency được tải trong script tùy biến, kết quả có thể không bao phủ toàn bộ thành phần.

Container scanning và dependency scanning có phạm vi khác nhau. Dependency scanning phân tích dependency ứng dụng được nhận diện từ lockfile/graph; container scanning kiểm tra thành phần trong image, thường gồm package hệ điều hành và các lớp image. Một loại scan không thay thế hoàn toàn loại còn lại.

Scanner có thể không phát hiện:

- Package độc hại chưa có advisory hoặc chưa được nhận diện.
- Dependency được tải động trong runtime hoặc script mà analyzer không theo dõi.
- Lỗ hổng logic nghiệp vụ, cấu hình sai hoặc lỗi phân quyền.
- Secret được mã hóa, ghép chuỗi hoặc gửi ra ngoài sau khi job chạy.
- Thành phần nằm ngoài phạm vi thư mục, lockfile hoặc loại file được hỗ trợ.

Kết quả không có finding chỉ có ý nghĩa trong phạm vi scanner đã quét.

### 3.3. Cơ sở dữ liệu lỗ hổng thay đổi theo thời gian

Một dependency có thể chưa có CVE hoặc advisory tại thời điểm pipeline chạy. Vài ngày sau, nhà cung cấp có thể công bố lỗ hổng hoặc xác định package là độc hại. Pipeline cũ không tự chạy lại chỉ vì advisory database được cập nhật.

SBOM có thể được dùng để kiểm tra lại dependency khi có advisory mới, nếu hệ thống hỗ trợ continuous vulnerability scanning. Đây là lý do cần giữ SBOM và gắn nó với đúng artifact đã phát hành.

### 3.4. Source đã review nhưng pipeline có thể bị thay đổi

File **.gitlab-ci.yml**, các file include, CI/CD components, script build và Dockerfile đều có thể thay đổi kết quả build. Nếu pipeline tải template theo branch thay đổi tự do, lần chạy sau có thể dùng nội dung khác dù source code ứng dụng không đổi.

Cần bảo vệ thay đổi pipeline bằng merge request review, CODEOWNERS hoặc quy trình phê duyệt tương ứng. Pin file include và component vào tag/commit được quản lý. Với include remote, cân nhắc kiểm tra integrity bằng SHA-256.

### 3.5. Runner hoặc cache không đáng tin cậy

Job chạy mã do repository cung cấp. Nếu Runner dùng chung giữa project có mức tin cậy khác nhau, một job độc hại có thể tìm cách đọc file, socket, cache hoặc dữ liệu còn lại từ job khác khi executor không cô lập đúng.

Cache tăng tốc pipeline nhưng không phải bằng chứng về nguồn gốc artifact. Không dùng cache dùng chung giữa pipeline từ fork và pipeline phát hành có secret hoặc quyền ghi registry. Tách cache key theo trust boundary, kiểm tra quyền ghi và tránh để build release phụ thuộc vào cache không xác định.

### 3.6. Tag không xác định nội dung artifact

Container tag như **latest**, **stable** hoặc thậm chí tag commit có thể bị ghi đè nếu registry cho phép. Nếu test theo tag rồi deploy theo tag sau đó, hai lần pull có thể nhận hai image khác nhau.

Ghi lại digest của image sau khi push và dùng digest đó cho scan, test, signing, staging và production. Digest định danh nội dung image; tag chỉ là nhãn trỏ đến digest.

### 3.7. Test trong môi trường khác production

Staging có thể dùng dữ liệu giả, secret khác, network mở hơn hoặc cấu hình đơn giản hơn. Test thành công trong staging không chứng minh rằng production có cùng điều kiện. Một release còn phụ thuộc IAM, network policy, database schema, feature flags, TLS, cấu hình runtime và quyền triển khai.

Kiểm tra pipeline cần được nối với health check, smoke test, monitoring và quy trình rollback sau deploy.

## 4. Phân biệt các loại bằng chứng bảo đảm chuỗi cung ứng

Không có một report đơn lẻ chứng minh sản phẩm an toàn. Mỗi loại bằng chứng trả lời một câu hỏi khác nhau:

| Bằng chứng | Câu hỏi được trả lời | Giới hạn |
|---|---|---|
| Test report | Những test nào đã chạy và kết quả ra sao? | Phụ thuộc chất lượng, phạm vi và dữ liệu test. |
| Security scan report | Scanner phát hiện điều gì trong phạm vi đã quét? | Phụ thuộc loại scanner, cấu hình, phiên bản và advisory data. |
| SBOM | Artifact chứa những thành phần nào? | Là danh mục thành phần, không phải kết luận chúng an toàn. |
| Artifact digest | Nội dung artifact chính xác là gì? | Không tự cho biết ai tạo artifact hoặc tạo bằng cách nào. |
| Build provenance | Source, builder, toolchain và đầu vào nào tạo artifact? | Chỉ đáng tin khi nguồn provenance và builder được xác thực. |
| Signature | Danh tính nào đã ký artifact hoặc attestation? | Chữ ký hợp lệ không chứng minh nội dung vô hại. Cần kiểm tra identity và trust policy. |
| Attestation | Một tuyên bố có cấu trúc về artifact, ví dụ SBOM hoặc provenance, được gắn với artifact nào? | Cần xác minh chữ ký, subject digest, nội dung và chính sách chấp nhận. |
| Approval/deployment record | Ai chấp nhận và triển khai phiên bản nào? | Phê duyệt không thay thế kiểm tra kỹ thuật. |

SBOM thường dùng định dạng CycloneDX hoặc SPDX. SBOM cần bao gồm các dependency trực tiếp và gián tiếp mà công cụ có thể nhận diện, đồng thời gắn với đúng phiên bản artifact. Một SBOM tách rời không có digest hoặc metadata liên kết có thể bị dùng nhầm cho một bản build khác.

Provenance mô tả nguồn gốc và cách artifact được tạo ra. SLSA cung cấp các hướng dẫn tăng dần về bảo đảm build integrity và provenance. Sigstore/Cosign hỗ trợ ký và xác minh artifact hoặc attestation. in-toto cung cấp cách mô tả và xác minh các bước trong chuỗi cung ứng. Các khái niệm này bổ sung cho nhau, không thay thế nhau.

## 5. Tạo danh tính rõ ràng cho artifact

Mỗi bản build có thể được mô tả bằng một release manifest:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| Repository | **group/catalog-api** | Nguồn mã tạo artifact. |
| Source commit | **a81f...d20c** | Commit cụ thể đã build. |
| Ref | **refs/heads/main** | Branch hoặc tag tạo pipeline. |
| Pipeline/job | **84521 / 912345** | Dấu vết thực thi trên GitLab. |
| Builder identity | Project, pipeline, Runner/executor | Danh tính môi trường build. |
| Build inputs | Image digest, tool versions, lockfile | Đầu vào ảnh hưởng kết quả. |
| Artifact | **catalog-api@sha256:...** | Nội dung chính xác được tạo. |
| SBOM | CycloneDX report và digest | Danh mục dependency gắn với artifact. |
| Scan results | SAST, dependency, container, secret | Kết quả kiểm tra tại thời điểm build. |
| Signature/attestation | Cosign bundle hoặc registry reference | Bằng chứng ký và tuyên bố về artifact. |

Manifest không chứa secret. Nó cần được lưu cùng artifact hoặc trong một kho phát hành có quyền truy cập và retention phù hợp. Khi thăng hạng, job deploy phải kiểm tra manifest trỏ đến đúng digest đã được kiểm thử.

Ví dụ, với container image:

~~~sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json .

IMAGE_DIGEST="$(jq -er '."containerimage.digest"' build-metadata.json)"
IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"

printf '%s\n' "$IMAGE_REF" > image-reference.txt
printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > release.env
printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" >> release.env
~~~

Đây là ví dụ minh họa cho Docker Buildx; Runner phải có Docker Buildx và quyền push vào registry. Job cần lưu **image-reference.txt**, **build-metadata.json** và manifest như artifact hoặc package. Các bước sau phải pull theo **IMAGE_REF**, không pull lại tag để lấy nội dung mới.

## 6. Khóa và xác minh đầu vào của pipeline

Pipeline integrity bắt đầu từ đầu vào có thể kiểm tra:

### Khóa dependency

| Hệ sinh thái | Cách cài đặt có thể tái lập hơn |
|---|---|
| Node.js/npm | Dùng lockfile và **npm ci**. |
| Yarn | Dùng **yarn install --frozen-lockfile**. |
| Python/pip | Pin phiên bản và hash bằng **--require-hashes** hoặc lockfile. |
| Go | Commit **go.sum** và chạy **go mod verify**. |
| Container | Pin base image bằng digest thay vì tag. |

Khóa phiên bản không tự bảo đảm package an toàn. Nó giúp biết chính xác package nào đã được sử dụng và tránh thay đổi âm thầm giữa các lần build. Cần thêm package source controls, review dependency mới, kiểm tra maintainer và quét lỗ hổng.

### Khóa pipeline configuration và build tools

Với include từ project khác, pin ref vào commit hoặc protected tag:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8b0c8b318857c8211c15c6643b0894345a238c4e
    file: /templates/build.yml
  - project: platform/security
    ref: v2.1.0
    file: /templates/scans.yml
~~~

Với remote include, có thể khai báo integrity SHA-256:

~~~yaml
include:
  - remote: https://example.com/ci/security.yml
    integrity: sha256-L3/GAoKaw0Arw6hDCKeKQlV1QPEgHYxGBHsH4zG1IY8=
~~~

Ví dụ hash cần được tính từ nội dung file thực tế. Nếu nội dung tải về khác hash đã khai báo, GitLab không xử lý file include và pipeline thất bại. Với cấu hình quan trọng, ưu tiên lưu template đã review trong repository hoặc project nội bộ được bảo vệ.

Khi tải tool trong job, pin version cụ thể và xác minh checksum hoặc chữ ký của gói cài đặt. Tránh cài tool theo tag thay đổi tự do hoặc tải script rồi thực thi mà không kiểm tra nguồn.

## 7. Kiểm soát Runner, identity và secrets

Runner là một phần của software factory. Job có thể thực thi shell, tải package, đọc biến và ghi artifact. Nếu Runner bị chiếm quyền, pipeline xanh không còn là bằng chứng đáng tin cậy.

Các biện pháp nên áp dụng theo mức độ nhạy cảm:

- Dùng Runner riêng hoặc executor cô lập cho build/release nhạy cảm.
- Ưu tiên Runner ephemeral cho workload không tin cậy; hủy workspace và credential sau job.
- Không mount Docker socket của host hoặc bật privileged mode cho job không cần.
- Không chia sẻ shell executor giữa project không cùng mức tin cậy.
- Cập nhật Runner, executor image và host; giới hạn quyền hệ thống của Runner.
- Tách Runner cho fork/MR không tin cậy khỏi Runner có quyền publish hoặc deploy.
- Hạn chế network egress và chỉ cho phép truy cập registry, package source, cloud API cần thiết.
- Không để credential dài hạn trên filesystem hoặc trong cache.

Với secrets, ưu tiên secret manager hoặc workload identity/OIDC để cấp credential ngắn hạn. Nếu dùng CI/CD variables, giới hạn protected refs và environment scope, đồng thời chỉ cấp biến cho job thực sự cần. Masked chỉ che log theo quy tắc; nó không ngăn script đọc và gửi secret ra ngoài.

Không chạy mã từ fork hoặc branch chưa review trên Runner có secret production. Protected variables và protected Runner cần được cấu hình đúng điều kiện branch/ref và quyền người kích hoạt; không dùng rules trong YAML làm lớp bảo vệ duy nhất vì contributor có thể sửa YAML.

## 8. Kết hợp scanner nhưng hiểu đúng phạm vi

Một quy trình kiểm tra thường kết hợp nhiều loại scanner:

| Kiểm tra | Nội dung chính | Ví dụ rủi ro còn sót |
|---|---|---|
| SAST | Phân tích source code tĩnh. | Lỗi logic chỉ xuất hiện khi chạy với dữ liệu thực. |
| Secret detection | Tìm credential theo pattern và nguồn dữ liệu hỗ trợ. | Secret bị mã hóa, ghép chuỗi hoặc xuất hiện trong runtime log. |
| Dependency scanning | Phân tích package ứng dụng và advisory đã biết. | Package độc hại chưa có advisory hoặc dependency không được nhận diện. |
| Container scanning | Kiểm tra image và package hệ điều hành. | Cấu hình runtime, secret trong môi trường hoặc lỗi ứng dụng. |
| IaC scanning | Kiểm tra cấu hình hạ tầng dạng mã. | Drift hoặc cấu hình thay đổi trực tiếp sau deploy. |
| DAST/API testing | Kiểm tra ứng dụng đang chạy từ bên ngoài. | Chức năng, vai trò hoặc dữ liệu chưa được bao phủ bởi test. |
| License checks | Đánh giá giấy phép dependency theo chính sách. | Thành phần không được nhận diện hoặc ngoại lệ chưa được review. |

Không cần bật mọi scanner cho mọi project theo cùng một cấu hình. Chọn công cụ theo ngôn ngữ, kiến trúc, artifact, dữ liệu và rủi ro. Nhưng với các kiểm tra được coi là bắt buộc, cần bảo đảm chúng được tạo và chạy ở mọi pipeline/ref liên quan.

### Kiểm tra report có thực sự tồn tại

Job scan có thể hoàn tất nhưng không tạo report mong đợi, hoặc report không được upload. Job tổng hợp bằng chứng nên kiểm tra cả sự tồn tại lẫn nội dung và liên kết đến đúng commit/artifact.

Ví dụ:

~~~yaml
verify_security_evidence:
  stage: verify
  needs:
    - job: dependency_scanning
      artifacts: true
    - job: container_scanning
      artifacts: true
  script:
    - test -s gl-sbom-report.cdx.json
    - test -s gl-dependency-scanning-report.json
    - test -s gl-container-scanning-report.json
    - ./scripts/validate-release-evidence.sh
~~~

Tên job và report path trong ví dụ là minh họa; dùng đúng tên và đường dẫn mà template của phiên bản GitLab đang chạy tạo ra. Lệnh **test -s** chỉ kiểm tra file không rỗng. Script xác minh cần parse report, kiểm tra schema, subject/digest và điều kiện policy. Không xem việc có file là bằng chứng nội dung hợp lệ.

Các đoạn YAML trong bài là fragment để giải thích một kiểm soát. Khi ghép vào pipeline thực tế, khai báo các stage tương ứng trong **stages**, dùng đúng tên job của template và xác nhận artifacts được truyền qua **needs**.

Nếu một scanner không hỗ trợ ngôn ngữ hoặc lockfile của dự án, ghi rõ giới hạn đó và bổ sung cách kiểm tra khác. Không đánh dấu “đã quét toàn bộ” chỉ vì job scanner thành công.

## 9. SBOM là danh mục, không phải chứng nhận an toàn

SBOM liệt kê thành phần phần mềm, phiên bản và quan hệ dependency mà công cụ có thể xác định. Nó giúp trả lời:

- Release này chứa package nào?
- Package nào là dependency trực tiếp và package nào là dependency bắc cầu?
- Release nào bị ảnh hưởng khi một advisory mới xuất hiện?
- Có package hoặc phiên bản nào không được chính sách cho phép?

SBOM không tự trả lời:

- Package có mã độc hay không nếu chưa có dữ liệu nhận diện.
- Dependency có lỗ hổng logic chưa được công bố hay không.
- Artifact có đúng là artifact được mô tả trong SBOM hay không.
- SBOM có đầy đủ nếu quá trình build tải dependency động hoặc scanner không hỗ trợ loại package đó hay không.

Hãy lưu SBOM cùng digest artifact. Nếu dùng CycloneDX, kiểm tra schema version và property taxonomy theo công cụ tiêu thụ. Khi phát hành, có thể ký SBOM hoặc gắn nó thành attestation của image để người nhận xác minh SBOM thuộc về đúng digest.

Dependency scanning bằng SBOM của GitLab hiện hỗ trợ phân tích dependency trực tiếp và bắc cầu, nhưng phụ thuộc gói GitLab, phiên bản, analyzer, lockfile và package metadata. Hãy xác nhận phạm vi hỗ trợ của instance trước khi đặt nó làm gate bắt buộc.

## 10. Ký artifact và xác minh trước khi deploy

Digest giúp nhận diện nội dung; chữ ký giúp xác minh danh tính đã ký; provenance mô tả nguồn và cách build. Người nhận cần xác minh cả ba theo chính sách.

### Ký image bằng Cosign trên GitLab.com

GitLab hỗ trợ dùng OIDC ID token với Sigstore/Cosign để ký không cần lưu khóa riêng dài hạn. Ví dụ rút gọn:

~~~yaml
sign_image:
  stage: attest
  image: alpine:3.22
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - cosign sign --yes "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

Job cần cài Cosign, xác thực registry và nhận **IMAGE_DIGEST** từ job build đã push image. Chữ ký phải gắn với digest, không phải tag có thể thay đổi.

Với GitLab.com, tài liệu Sigstore mô tả keyless signing dùng OIDC identity của người chạy pipeline. Với GitLab Self-Managed, cần hạ tầng Sigstore riêng (Fulcio, Rekor và transparency log) để ký/xác minh bằng identity của instance. Kiểm tra điều kiện phiên bản, project CI configuration và khả năng hỗ trợ trước khi áp dụng; một số luồng keyless signing có giới hạn với child pipeline hoặc cấu hình include bên ngoài.

### Xác minh chữ ký trước khi deploy

Ví dụ xác minh image đã được ký bởi pipeline trong project và default branch dự kiến:

~~~sh
cosign verify \
  --certificate-identity "https://gitlab.com/$CI_PROJECT_PATH//.gitlab-ci.yml@refs/heads/$CI_DEFAULT_BRANCH" \
  --certificate-oidc-issuer "https://gitlab.com" \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

Địa chỉ identity trong ví dụ dành cho GitLab.com và CI configuration mặc định của project. Với GitLab Self-Managed hoặc cấu hình CI file khác, phải dùng OIDC issuer và certificate identity tương ứng với hạ tầng ký. Nếu xác minh thất bại, job verify phải thất bại và deployment không được tiếp tục.

Chữ ký hợp lệ chỉ xác nhận một identity đã ký nội dung tương ứng. Chính sách phải kiểm tra identity đó có phải builder được chấp nhận, project/ref có được phép phát hành và digest có đúng với artifact đã kiểm thử hay không.

### Gắn SBOM hoặc provenance thành attestation

Một attestation là statement có chữ ký gắn với artifact. Ví dụ, khi có CycloneDX SBOM:

~~~sh
cosign attest --yes \
  --type cyclonedx \
  --predicate gl-sbom-report.cdx.json \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

File SBOM trong ví dụ phải là report thật do scanner tạo ra và đã được xác minh. Để xác minh attestation, dùng **cosign verify-attestation** với identity, issuer và loại predicate phù hợp. Không chấp nhận attestation chỉ vì nó tồn tại; kiểm tra subject digest, signer identity, predicate type và các trường bắt buộc.

## 11. Đặt release gate theo rủi ro

Một release gate đáng tin cậy nên kết hợp nhiều điều kiện:

1. Source commit nằm trên ref được bảo vệ và đã qua review.
2. Pipeline configuration và các include dùng phiên bản được quản lý.
3. Job kiểm thử và scanner bắt buộc đã chạy; không bị skipped hoặc allowed to fail ngoài chính sách.
4. Security reports và SBOM có mặt, hợp lệ và gắn với đúng source/artifact.
5. Artifact digest là digest đã được test.
6. Signature và provenance hợp lệ theo identity/builder được chấp nhận.
7. Vulnerability findings nằm trong ngưỡng cho phép hoặc có exception được phê duyệt, có owner và ngày hết hạn.
8. Người phê duyệt và người triển khai đáp ứng separation of duties nếu môi trường yêu cầu.
9. Sau deploy có health check, smoke test và theo dõi runtime.

Ví dụ job gate:

~~~yaml
release_evidence_gate:
  stage: release
  needs:
    - job: build_image
      artifacts: true
    - job: dependency_scanning
      artifacts: true
    - job: container_scanning
      artifacts: true
    - job: verify_image_signature
      artifacts: false
  script:
    - ./scripts/check-source-policy.sh "$CI_COMMIT_SHA"
    - ./scripts/check-sbom.sh gl-sbom-report.cdx.json "$IMAGE_DIGEST"
    - ./scripts/check-vulnerability-policy.sh gl-dependency-scanning-report.json
    - ./scripts/check-provenance.sh release-provenance.json "$IMAGE_DIGEST"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Các script policy trong ví dụ là phần logic tổ chức cần xây dựng theo ngưỡng rủi ro của sản phẩm. **needs** phải tham chiếu đúng job thực tế; nếu job scanner bị bỏ qua hoặc không tạo artifact, gate cần thất bại thay vì tự coi dữ liệu thiếu là sạch.

Không đặt một ngưỡng severity duy nhất cho mọi sản phẩm mà không xem xét exploitability, exposure, reachable code, loại dữ liệu và môi trường. Mọi ngoại lệ cần có lý do, người phê duyệt, phạm vi, biện pháp giảm thiểu và ngày hết hạn. Khi advisory thay đổi, đánh giá lại ngoại lệ.

### Enforce kiểm tra trên nhiều project

Ở quy mô tổ chức, có thể dùng GitLab security policies để yêu cầu scan hoặc pipeline job trên nhiều project. Scan execution policies và pipeline execution policies thuộc GitLab Ultimate. Chính sách tập trung giúp giảm phụ thuộc vào việc từng nhóm tự thêm scanner, nhưng vẫn phải kiểm tra:

- Policy được liên kết đúng project/group.
- Rules và workflow của project không vô tình loại pipeline cần kiểm tra.
- Số lượng policy và giới hạn instance không làm policy bị bỏ qua.
- Các job bắt buộc thực sự xuất hiện và chạy.
- Child pipeline và downstream workflow có được kiểm soát theo phiên bản GitLab đang dùng.

Policy được bật không tự chứng minh report đúng hoặc artifact an toàn. Nó chỉ giúp bảo đảm những job/policy đã định nghĩa được đưa vào quy trình theo điều kiện hỗ trợ.

## 12. Các tình huống pipeline xanh nhưng sản phẩm vẫn có rủi ro

| Tình huống | Vì sao pipeline vẫn xanh | Bằng chứng/kiểm soát còn thiếu |
|---|---|---|
| Dependency mới có mã độc nhưng chưa có advisory | Scanner chưa biết package đó là độc hại. | Review package source/maintainer, kiểm soát registry, provenance và malware advisory. |
| Job dependency scan bị rules loại khỏi MR pipeline | Job không được tạo nên không có lỗi để làm pipeline đỏ. | Kiểm tra job matrix, policy enforcement và report bắt buộc. |
| Scanner báo không có finding nhưng lockfile không được nhận diện | Phạm vi quét thiếu dependency. | Kiểm tra input, hỗ trợ ecosystem, SBOM completeness và log analyzer. |
| Image tag bị ghi đè sau test | Test và deploy có thể pull digest khác nhau. | Ghim digest, bảo vệ/immutable tag và xác minh chữ ký trước deploy. |
| CI template tải từ branch bên ngoài đã bị sửa | Pipeline vẫn chạy thành công với logic mới. | Pin ref, integrity hash, review template và audit thay đổi. |
| Runner bị xâm nhập | Runner có thể sửa output hoặc làm giả kết quả job. | Runner isolation, ephemeral execution, provenance và xác minh builder. |
| Report SBOM thuộc build khác | File report vẫn hợp lệ về cú pháp nhưng không mô tả artifact hiện tại. | Gắn SBOM vào digest bằng attestation và xác minh subject. |
| Secret nằm trong log hoặc artifact | Scanner source không nhất thiết quét mọi output runtime. | Kiểm soát log/artifact, secret manager, audit và quy trình rotate. |
| Deployment dùng cấu hình production sai | Pipeline chỉ test trên staging hoặc script báo thành công. | Environment protection, config validation, smoke test và runtime monitoring. |
| Advisory mới xuất hiện sau release | Pipeline cũ không tự chạy lại. | Continuous scanning, giữ SBOM, inventory release và quy trình patch/rollback. |

Các ví dụ cho thấy trạng thái xanh là kết quả của một lần chạy trong một phạm vi cụ thể. Khi phạm vi, dữ liệu hoặc threat intelligence thay đổi, quyết định phát hành cần được xem xét lại.

## 13. Quy trình điều tra khi nghi ngờ artifact không đáng tin

Nếu có dấu hiệu pipeline bị sửa, package bị thay thế hoặc artifact không khớp, hãy:

1. Ghi nhận pipeline ID, job ID, commit SHA, ref, Runner ID và artifact digest.
2. Bảo toàn log, report, SBOM, manifest, provenance và audit events cần cho điều tra.
3. Tạm dừng promotion/deployment của artifact bị nghi ngờ.
4. So sánh digest hiện tại với digest trong registry, manifest và deployment record.
5. Kiểm tra commit, merge request, CI includes, build image, dependency lockfiles và package source.
6. Kiểm tra Runner, cache, credentials và log của registry/cloud để tìm dấu hiệu truy cập trái phép.
7. Xác minh chữ ký, signer identity, issuer, source commit và builder claims.
8. Build lại trong môi trường tin cậy nếu cần, tạo artifact mới và ký lại.
9. Thu hồi credential bị lộ, thay thế artifact và triển khai phiên bản đã xác minh.
10. Ghi nguyên nhân gốc, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

Không xóa artifact hoặc log trước khi bảo toàn bằng chứng theo incident response policy. Nếu credential bị lộ, revoke/rotate ở hệ thống phát hành credential; xóa nó khỏi source hoặc log không làm credential cũ mất hiệu lực.

## 14. Bài thực hành

Tạo một project thử nghiệm và một container image không chứa dữ liệu thật:

1. Tạo pipeline build image, push vào Container Registry và lưu digest cùng commit SHA.
2. Thay tag base image bằng digest cố định; thử thay tag **latest** để quan sát vì sao kết quả build có thể thay đổi.
3. Tạo lockfile và bật dependency scanning cho ecosystem được hỗ trợ; kiểm tra log để xác định file đầu vào đã được đọc.
4. Tạo CycloneDX SBOM và xác nhận report mô tả đúng package trực tiếp/bắc cầu.
5. Bật container scanning và so sánh phạm vi dependency ứng dụng với package hệ điều hành trong image.
6. Cấu hình một job kiểm tra evidence; cố ý bỏ report trong project sandbox và xác nhận gate thất bại.
7. Pin một CI include vào commit/tag; thay đổi ref trong môi trường thử nghiệm và so sánh cấu hình được nạp.
8. Ký image theo digest bằng Cosign nếu GitLab offering và hạ tầng hỗ trợ.
9. Xác minh chữ ký theo đúng project, CI configuration path, issuer và protected ref.
10. Gắn SBOM thành attestation, sau đó kiểm tra subject digest và signer identity.
11. Thử đổi digest đầu vào của deploy job; xác nhận gate từ chối artifact không khớp với artifact đã test.
12. Viết release manifest gồm source commit, pipeline/job ID, builder, image digest, SBOM, scan reports và signature.
13. Thêm một advisory thử nghiệm hoặc finding giả lập để thực hành exception có owner và ngày hết hạn.

Không dùng secret production, không chạy thử mã độc thật và không thay đổi Runner hoặc registry đang phục vụ hệ thống thật.

## 15. Tự kiểm tra

- [ ] Tôi giải thích được pipeline xanh chỉ phản ánh các job và điều kiện đã cấu hình.
- [ ] Tôi nhận diện được job skipped, manual và allow_failure có thể ảnh hưởng kết luận như thế nào.
- [ ] Tôi mô tả được các ranh giới tin cậy từ source, CI configuration, dependency, Runner đến artifact và runtime.
- [ ] Tôi phân biệt dependency scanning, container scanning, SAST, secret detection và IaC scanning.
- [ ] Tôi hiểu scanner chỉ có thể đánh giá dữ liệu và loại rủi ro mà nó hỗ trợ.
- [ ] Tôi giải thích được SBOM là inventory, không phải verdict an toàn.
- [ ] Tôi phân biệt digest, provenance, signature và attestation.
- [ ] Tôi biết pin dependency, build image, CI include và tool version.
- [ ] Tôi biết tách Runner theo mức tin cậy và giới hạn secrets/cache.
- [ ] Tôi biết xác minh chữ ký và provenance trước khi promote/deploy.
- [ ] Tôi thiết kế release gate kiểm tra đúng artifact digest và report.
- [ ] Tôi biết advisory mới có thể làm thay đổi đánh giá một release cũ.
- [ ] Tôi biết điều tra và bảo toàn bằng chứng khi nghi ngờ artifact bị thay đổi.

## Tài liệu tham khảo

- [GitLab Docs: Pipeline security and pipeline integrity](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)
- [GitLab Docs: Dependency scanning by using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/)
- [GitLab Docs: Container scanning](https://docs.gitlab.com/user/application_security/container_scanning/)
- [GitLab Docs: Scan execution policies](https://docs.gitlab.com/user/application_security/policies/scan_execution_policies/)
- [GitLab Docs: Pipeline execution policies](https://docs.gitlab.com/user/application_security/policies/pipeline_execution_policies/)
- [GitLab Docs: Use Sigstore for keyless signing and verification](https://docs.gitlab.com/ci/yaml/signing_examples/)
- [GitLab Docs: Sign and verify container images](https://docs.gitlab.com/artifact-registry/workflows/sign_images/)
- [GitLab Docs: Sign artifacts and container images with self-hosted Sigstore](https://docs.gitlab.com/ci/yaml/signing_self_hosted/)
- [GitLab: How to secure the software supply chain](https://about.gitlab.com/topics/software-supply-chain-security/)
- [SLSA: Build provenance](https://slsa.dev/spec/v1.1/provenance)
- [SLSA: Verifying artifacts](https://slsa.dev/spec/v1.1/verifying-artifacts)
