# Tạo SBOM cho sản phẩm được xuất bản

## Mục tiêu

Sau bài này, bạn có thể tạo Software Bill of Materials (SBOM) cho đúng sản phẩm được phát hành, kiểm tra định dạng và lưu SBOM cùng artifact hoặc container image. Bạn sẽ biết cách xác định phạm vi thành phần cần liệt kê, tạo CycloneDX từ gói Java hoặc image, gắn SBOM với commit và digest, đưa SBOM vào GitLab pipeline và duy trì nó khi sản phẩm được cập nhật.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Khi xuất bản phần mềm, người dùng và nhóm vận hành cần biết sản phẩm chứa những thư viện, package và thành phần nào. SBOM cung cấp bản kiểm kê có cấu trúc để hỗ trợ quản lý lỗ hổng, giấy phép, truy vết và phản ứng khi một dependency gặp sự cố.

## SBOM là gì?

SBOM là danh sách có cấu trúc mô tả các thành phần tạo nên một sản phẩm phần mềm. Tùy phạm vi và công cụ, nó có thể chứa:

- Tên, phiên bản và nhà cung cấp của package hoặc component.
- Định danh package như Package URL (PURL), CPE hoặc định danh hệ sinh thái tương ứng.
- Hash của component hoặc file khi công cụ thu thập được.
- Thông tin license và nguồn tải dependency.
- Quan hệ phụ thuộc giữa các component.
- Metadata về sản phẩm, công cụ tạo SBOM, thời điểm tạo và phiên bản định dạng.

SBOM có thể được trao đổi bằng các định dạng như CycloneDX hoặc SPDX. CycloneDX thường được dùng trong các luồng security và dependency inventory; SPDX cũng phổ biến trong quản lý license và chuỗi cung ứng. Chọn định dạng mà hệ thống tiêu thụ, khách hàng hoặc quy định của tổ chức yêu cầu. Tránh tạo nhiều định dạng khác nhau nếu không có nhu cầu cụ thể, vì chúng có thể có phạm vi và dữ liệu không giống nhau.

SBOM không phải bản scan lỗ hổng, chữ ký số hay bằng chứng build. Nó mô tả những gì công cụ nhận diện được trong phạm vi quét. Muốn đánh giá lỗ hổng, cần đối chiếu component và version với nguồn advisory. Muốn chứng minh SBOM thuộc đúng artifact, cần liên kết nó với digest hoặc attestation có thể xác minh.

## Chọn đúng phạm vi sản phẩm

SBOM chỉ hữu ích khi người đọc hiểu nó mô tả sản phẩm nào và những gì nằm ngoài phạm vi. Với ứng dụng Java, có thể có nhiều lớp dependency:

| Phạm vi | Ví dụ | Cách đưa vào SBOM |
| --- | --- | --- |
| Runtime dependencies | Thư viện được đóng gói trong executable JAR hoặc thư mục `lib/`. | Quét gói phân phối cuối cùng và/hoặc dependency graph đã resolve. |
| Container OS packages | Alpine/Debian packages trong image runtime. | Quét container image theo digest. |
| Build/test dependencies | Maven plugin, compiler, test framework và công cụ build. | Tạo SBOM riêng cho build environment nếu cần quản lý rủi ro build. |
| External services | Database, SaaS API hoặc dịch vụ do hệ thống khác vận hành. | Ghi nhận riêng trong tài liệu kiến trúc hoặc inventory dịch vụ; chúng không nhất thiết là package nằm trong artifact. |

Không trộn lẫn runtime và build-time components mà không ghi rõ mục đích. Ví dụ, JUnit có thể chỉ dùng lúc test và không được đóng gói vào ứng dụng chạy thật. Nếu SBOM dành cho khách hàng hoặc production, cần xác định có bao gồm build dependencies hay không.

Quét source tree, lock file và artifact cuối cùng có thể cho kết quả khác nhau. Source manifest cho biết dependency được khai báo hoặc resolve; quét artifact cho biết những thành phần công cụ tìm thấy trong gói thực tế. Với sản phẩm phát hành, hãy tạo SBOM từ đúng package hoặc image được publish, rồi bổ sung dependency graph nếu định dạng đóng gói làm một số dependency không thể quan sát.

### Lưu ý với JAR mỏng và JAR đóng gói đầy đủ

Executable/fat JAR có thể chứa dependency bên trong, ví dụ các thư viện được đóng gói trong `BOOT-INF/lib`. Một thin JAR có thể chỉ chứa ứng dụng và trông đợi thư viện nằm ở thư mục khác hoặc được cung cấp bởi runtime.

Nếu chỉ quét thin JAR, SBOM có thể thiếu các thư viện bên ngoài. Khi đó, hãy quét toàn bộ thư mục distribution có cả JAR và thư mục `lib/`, hoặc tạo SBOM từ dependency graph Maven đã resolve. Ghi rõ phạm vi trong metadata phát hành để người tiêu thụ không hiểu nhầm danh sách là đầy đủ.

## Chọn định dạng và công cụ

Ví dụ trong bài dùng CycloneDX JSON. Đây là định dạng máy đọc được, có thể lưu cùng package và được các công cụ quản lý chuỗi cung ứng tiêu thụ.

Syft là công cụ có thể catalog package từ thư mục, archive, filesystem hoặc container image. Với dự án Java, có thể dùng Syft để quét JAR/distribution sau khi build. Với container, quét image đã push theo digest để SBOM phản ánh đúng image được phát hành.

Công cụ cần được ghim phiên bản đã kiểm tra. Trong pipeline thực tế, nên dùng image công cụ được quản lý nội bộ hoặc pin image theo digest; ví dụ `anchore/syft:v1.20.0` dưới đây chỉ minh họa một phiên bản cố định, không phải khuyến nghị dùng phiên bản mới nhất.

## Tạo SBOM từ artifact Java trong GitLab CI

Luồng ví dụ gồm ba job:

1. `build_package` biên dịch, kiểm thử và tạo JAR.
2. `generate_sbom` tải đúng JAR đó, tạo CycloneDX SBOM và checksum.
3. `publish_package` upload JAR, SBOM và checksum cùng một package version.

```mermaid
flowchart LR
    A[Commit / protected tag] --> B[Build + tests]
    B --> C[orders-api.jar]
    C --> D[Syft catalog]
    D --> E[CycloneDX SBOM]
    C --> F[Package Registry]
    E --> F
    F --> G[Consumers / scanners]
```

Ví dụ `.gitlab-ci.yml`:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - build
  - sbom
  - publish

build_package:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -s target/orders-api.jar
  artifacts:
    paths:
      - target/orders-api.jar
    expire_in: 7 days

generate_sbom:
  stage: sbom
  image: anchore/syft:v1.20.0
  needs:
    - job: build_package
      artifacts: true
  script:
    - syft file:target/orders-api.jar -o cyclonedx-json=target/orders-api.cdx.json
    - test -s target/orders-api.cdx.json
    - sha256sum target/orders-api.jar > target/orders-api.jar.sha256
    - sha256sum target/orders-api.cdx.json > target/orders-api.cdx.json.sha256
    - jq -e '.bomFormat == "CycloneDX" and (.specVersion | type == "string") and (.components | type == "array")' target/orders-api.cdx.json > /dev/null
  artifacts:
    reports:
      cyclonedx:
        - target/orders-api.cdx.json
    paths:
      - target/orders-api.jar
      - target/orders-api.cdx.json
      - target/orders-api.jar.sha256
      - target/orders-api.cdx.json.sha256
    expire_in: 90 days

publish_package:
  stage: publish
  image: alpine:3.21
  needs:
    - job: generate_sbom
      artifacts: true
  script:
    - apk add --no-cache curl
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      for FILE in orders-api.jar orders-api.cdx.json orders-api.jar.sha256 orders-api.cdx.json.sha256; do
        curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
          --upload-file "target/${FILE}" "${PACKAGE_URL}/${FILE}"
      done
```

Giải thích:

- Pipeline mẫu chỉ chạy trên protected tag. Hãy tạo tag theo quy trình review và bảo vệ tag trong GitLab.
- `build_package` chạy test và tạo JAR một lần. Nếu build hoặc test thất bại, artifact không được đưa sang bước SBOM.
- `generate_sbom` nhận đúng JAR qua `needs:artifacts`, sau đó Syft tạo file CycloneDX JSON.
- `artifacts:reports:cyclonedx` cho GitLab nhận SBOM như một report nếu phiên bản GitLab đang dùng hỗ trợ loại report này. `artifacts:paths` đồng thời giữ file để job sau tải và để người dùng tải xuống.
- Hai checksum giúp phát hiện file JAR hoặc SBOM bị thay đổi sau khi tạo.
- `jq` chỉ kiểm tra một số trường cấu trúc cơ bản; nó không thay thế kiểm tra đầy đủ theo JSON schema CycloneDX.
- `publish_package` upload JAR, SBOM và checksum dưới cùng package version dựa trên commit SHA.

Ví dụ giả định Maven đã cấu hình để tạo `target/orders-api.jar`. Nếu tên file hoặc đường dẫn khác, hãy chỉnh `test`, lệnh Syft và `artifacts:paths`. `CI_JOB_TOKEN` cần có quyền upload Generic Package Registry trong project; kiểm tra package registry settings và quyền token trên GitLab instance.

Image Syft ở ví dụ cần được kiểm tra và pin theo digest trong môi trường phát hành thật. Có thể dùng image nội bộ chứa Syft và các công cụ validate để tránh cài công cụ động trong job.

## Tạo SBOM bằng Maven dependency graph

Quét JAR cuối cùng là một cách để kiểm kê nội dung đóng gói. Với dự án Maven, CycloneDX Maven plugin có thể tạo SBOM từ dependency graph mà Maven resolve, bao gồm các dependency bắc cầu theo cấu hình plugin.

Cách này hữu ích khi:

- Artifact là thin JAR và dependency nằm ngoài archive.
- Muốn ghi nhận dependency theo scope Maven như compile, runtime hoặc test.
- Dự án multi-module cần một SBOM tổng hợp.
- Muốn so sánh dependency graph khai báo với package thực tế.

Plugin cần được ghim phiên bản đã được tổ chức chấp thuận và cấu hình rõ phạm vi module, dependency scope, output format và schema version. Với multi-module, chọn goal tạo aggregate BOM nếu mục tiêu là một inventory tổng hợp cho sản phẩm; nếu mỗi module được phát hành độc lập, tạo SBOM riêng cho từng sản phẩm.

Không coi SBOM từ dependency graph là bằng chứng mọi dependency đều có mặt trong binary. Có thể có dependency optional không được đóng gói, shaded/relocated library hoặc thành phần được copy thủ công. Ngược lại, archive có thể chứa file không được khai báo trong dependency graph. So sánh SBOM từ dependency graph với SBOM quét artifact sẽ giúp tìm khoảng trống.

## Tạo SBOM cho container image

Nếu sản phẩm được phát hành dưới dạng container, SBOM nên mô tả image thực sự được đẩy lên registry. Container SBOM có thể chứa:

- OS packages từ base image.
- Runtime và framework packages.
- Application dependencies được đóng gói trong filesystem của image.
- Metadata của image và các component mà cataloger nhận diện.

Quy trình:

1. Build container image từ artifact đã kiểm thử.
2. Push image lên Container Registry.
3. Lấy digest của image đã push.
4. Quét image theo digest bằng Syft.
5. Lưu SBOM cùng release metadata và image digest.
6. Deploy cùng digest đã được kiểm tra.

Ví dụ lệnh quét:

```sh
syft registry.example.com/team/orders-api@sha256:<image-digest> \
  -o cyclonedx-json=orders-api-image.cdx.json
```

`<image-digest>` là placeholder cần thay bằng digest thực do registry trả về. Không quét tag mutable như `latest` rồi mặc định SBOM sẽ luôn tương ứng với image sau này. Nếu image được push lại dưới cùng tag, digest có thể thay đổi; hãy tạo SBOM mới cho digest mới.

Job quét cần quyền đọc image từ registry. Cấp credential theo job với quyền pull tối thiểu, không ghi credential vào SBOM, artifact hoặc log. Nếu job quét chạy ở project khác, kiểm tra quyền truy cập registry và job token allowlist.

## Xác minh SBOM trước khi xuất bản

SBOM cần được kiểm tra trước khi công bố. Có thể kiểm tra theo các lớp:

1. **Định dạng:** file là JSON hợp lệ và `bomFormat` là `CycloneDX` nếu đã chọn CycloneDX.
2. **Schema:** tài liệu tuân theo schema version được khai báo trong SBOM.
3. **Phạm vi:** SBOM mô tả đúng JAR, distribution hoặc image được phát hành.
4. **Thành phần:** có các package runtime dự kiến; không vô tình chỉ chứa dependency build/test.
5. **Định danh:** component có tên, version và PURL khi có thể xác định.
6. **Quan hệ:** dependency relationships được tạo khi công cụ và nguồn dữ liệu hỗ trợ.
7. **Metadata:** ghi nhận công cụ, phiên bản công cụ, thời điểm tạo và sản phẩm gốc.
8. **Tính nhất quán:** checksum của artifact và SBOM được lưu cùng package version.

Đoạn `jq` trong pipeline là smoke check. Với release pipeline, nên dùng CycloneDX CLI hoặc validator tương thích schema đã ghim phiên bản để xác thực toàn bộ tài liệu. Nếu validator không chạy được hoặc schema không hợp lệ, dừng publish và điều tra; không bỏ qua lỗi để phát hành SBOM rỗng hoặc sai định dạng.

### Kiểm tra phạm vi nội dung

SBOM rỗng hoặc có rất ít component chưa chắc là lỗi định dạng. Có thể công cụ không nhận diện được hệ sinh thái, archive không chứa dependency hoặc file đầu vào không đúng sản phẩm. So sánh số lượng component với dependency graph và kiểm tra một số thư viện quan trọng bằng tên/version/PURL.

Không tự thêm component bằng tay chỉ để làm danh sách có vẻ đầy đủ. Nếu cần bổ sung dữ liệu, dùng nguồn có thể kiểm chứng và ghi rõ cách thu thập. Tránh đưa secret, URL nội bộ nhạy cảm hoặc thông tin cá nhân vào metadata.

## Gắn SBOM với đúng artifact

Đặt JAR và SBOM trong cùng package version là hữu ích, nhưng chỉ tên file giống nhau chưa chứng minh chúng thuộc cùng sản phẩm. Cần liên kết bằng định danh và hash:

| Dữ liệu | Ví dụ định danh | Vai trò |
| --- | --- | --- |
| Source | Commit SHA đầy đủ | Xác định revision tạo sản phẩm. |
| Package | `orders-api/<commit-sha>` | Địa chỉ package bất biến theo revision trong quy trình. |
| Artifact | SHA-256 của JAR hoặc image digest | Xác định nội dung sản phẩm. |
| SBOM | SHA-256 của file CycloneDX | Xác định đúng tài liệu SBOM được phát hành. |
| Pipeline | Pipeline ID và job ID | Truy vết nơi tạo artifact và SBOM. |

Checksum phát hiện thay đổi ngoài ý muốn nhưng không tự chứng minh nguồn gốc: người có quyền thay cả artifact và checksum có thể thay thế cả hai. Với quy trình yêu cầu assurance cao, ký SBOM hoặc tạo attestation theo chuẩn như in-toto/SLSA, trong đó subject là digest của artifact và predicate chứa SBOM/provenance. Consumer cần xác minh chữ ký và subject digest trước khi tin tài liệu.

SBOM và provenance trả lời hai câu hỏi khác nhau: SBOM mô tả thành phần; provenance mô tả cách, nơi và nguồn đã tạo sản phẩm. Có thể phát hành cả hai cùng artifact để người nhận vừa kiểm kê dependencies vừa truy vết build.

## SBOM không thay thế vulnerability scanning

SBOM là inventory; vulnerability scanner đối chiếu component/version với advisory database để tìm lỗ hổng đã biết. Một component có trong SBOM không nhất thiết có lỗ hổng, và SBOM không chứa kết luận rằng sản phẩm an toàn.

Trong pipeline, có thể:

- Đưa CycloneDX report vào GitLab nếu instance hỗ trợ `artifacts:reports:cyclonedx`.
- Chạy dependency scanning hoặc container scanning bằng công cụ phù hợp với ngôn ngữ và image.
- Theo dõi kết quả theo component/version/PURL và cập nhật khi advisory mới xuất hiện.
- Đặt policy xử lý severity, exception, thời hạn khắc phục và người chịu trách nhiệm.
- Tạo lại SBOM khi dependency, base image hoặc nội dung sản phẩm thay đổi.

Kết quả scan có thể thay đổi theo thời điểm do advisory database cập nhật dù artifact và SBOM không đổi. Hãy lưu timestamp và phiên bản dữ liệu scanner để phân biệt thay đổi sản phẩm với thay đổi thông tin lỗ hổng.

## Cập nhật SBOM khi sản phẩm thay đổi

SBOM gắn với một sản phẩm cụ thể, không phải một file tài liệu dùng chung cho mọi release. Cần tạo SBOM mới khi:

- Dependency runtime được thêm, xóa hoặc nâng cấp.
- Base image hoặc OS package trong container thay đổi.
- Build configuration làm nội dung đóng gói thay đổi.
- Một thư viện được shade, relocate hoặc thay bằng implementation khác.
- Release được rebuild với nội dung khác, kể cả khi version hiển thị không đổi.

Nếu chỉ thay đổi tài liệu hoặc metadata không nằm trong sản phẩm, có thể không cần SBOM mới cho binary đó; hãy dựa trên digest sản phẩm thay vì chỉ nhìn commit. Nếu artifact digest thay đổi, cần xác định SBOM có còn mô tả chính xác artifact mới không.

Giữ SBOM cũ cùng release cũ theo retention policy. Khi một lỗ hổng mới được công bố, tổ chức có thể truy vấn inventory các release đang dùng component bị ảnh hưởng mà không phải đoán từ source branch hiện tại.

## Chia sẻ SBOM với người tiêu thụ

SBOM có thể được phân phối qua:

- Generic Package Registry cùng JAR, checksum và manifest.
- Container Registry hoặc OCI artifact/referrer nếu registry và công cụ hỗ trợ.
- GitLab CycloneDX report để xem trong project và tích hợp với security workflow.
- Release record có liên kết tới SBOM của đúng package version.
- Kho lưu trữ nội bộ dành cho khách hàng hoặc nhóm vận hành.

Quyết định phạm vi truy cập phù hợp. SBOM thường không chứa secrets nhưng có thể tiết lộ tên package nội bộ, phiên bản component, cấu trúc sản phẩm hoặc dependency chưa công bố. Không mặc định mọi SBOM đều phải public; áp dụng chính sách phân loại thông tin của tổ chức.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| SBOM không có dependency Java dự kiến | Quét thin JAR hoặc archive không chứa thư viện. | Quét distribution đầy đủ hoặc tạo SBOM từ Maven dependency graph; ghi rõ phạm vi. |
| SBOM chỉ có OS packages | Đã quét container base layer nhưng application dependencies không được nhận diện. | Kiểm tra image có chứa ứng dụng, đường dẫn archive và cataloger hỗ trợ. |
| GitLab không hiển thị CycloneDX report | Phiên bản hoặc cấu hình GitLab chưa hỗ trợ report, path sai hoặc file không hợp lệ. | Kiểm tra hỗ trợ `artifacts:reports:cyclonedx`, artifact path và JSON/schema. |
| SBOM được tạo nhưng publish job không thấy file | `needs:artifacts` thiếu hoặc `artifacts:paths` không chứa SBOM. | Kiểm tra dependency giữa job và đường dẫn output. |
| Checksum không khớp | Artifact và SBOM đến từ hai lần build hoặc file bị thay thế. | Dừng publish, đối chiếu commit/pipeline và tạo lại từ cùng sản phẩm. |
| Package upload bị từ chối | `CI_JOB_TOKEN` không có quyền ghi package hoặc registry bị tắt. | Kiểm tra project settings và quyền job token; không chuyển sang token rộng hơn nếu chưa cần. |
| SBOM thiếu license hoặc PURL | Metadata không có trong nguồn hoặc công cụ không nhận diện được package. | Kiểm tra cataloger, dependency metadata và bổ sung nguồn có thể xác minh. |
| Scanner báo component nhưng không tìm thấy trong source hiện tại | SBOM thuộc artifact/release cũ hoặc dependency nằm trong base image. | Đối chiếu package version, image digest và commit đã phát hành. |
| SBOM của hai lần phát hành khác nhau | Dependency, build, base image hoặc công cụ catalog thay đổi. | So sánh component list, source digest và phiên bản công cụ; xác định thay đổi có chủ đích. |

Khi điều tra, đối chiếu commit SHA, pipeline ID, artifact digest, SBOM checksum, tool version và package version. Những định danh này giúp xác định liệu sự khác biệt đến từ sản phẩm, cách quét hay dữ liệu advisory.

## Bài thực hành

1. Tạo một ứng dụng Maven tạo `target/orders-api.jar` và chạy `mvn clean verify`.
2. Thêm job SBOM dùng phiên bản Syft đã ghim để quét JAR hoặc thư mục distribution.
3. Xuất CycloneDX JSON, kiểm tra file không rỗng và xác nhận `bomFormat`, `specVersion`, `components`.
4. Dùng validator tương thích CycloneDX để kiểm tra schema đầy đủ.
5. Sinh SHA-256 cho JAR và SBOM; lưu cùng nhau thành artifact.
6. Khai báo `artifacts:reports:cyclonedx` nếu GitLab instance hỗ trợ và giữ SBOM trong `artifacts:paths`.
7. Upload JAR, SBOM và checksum vào Generic Package Registry theo commit SHA.
8. Tải lại package ở job tiêu thụ và xác minh checksum trước khi sử dụng.
9. Thay một dependency hoặc base image rồi build lại; so sánh SBOM cũ và mới.
10. Nếu phát hành container image, quét theo digest đã push và liên kết SBOM với đúng digest đó.

Khi hoàn thành, bạn có thể phát hành sản phẩm cùng SBOM có thể kiểm tra và truy vết. Tạo inventory từ đúng artifact hoặc image, gắn với commit và digest, xác minh trước khi upload và cập nhật khi nội dung sản phẩm thay đổi sẽ giúp SBOM hữu ích cho cả người dùng, vận hành và quy trình xử lý lỗ hổng.
