# Quét image container và phân loại kết quả

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Image container đóng gói ứng dụng cùng hệ điều hành nền, thư viện và runtime. Một image có thể chạy đúng chức năng nhưng vẫn chứa package lỗi thời, thư viện có lỗ hổng đã công bố hoặc hệ điều hành đã hết thời hạn hỗ trợ.

Quét image container giúp phát hiện các thành phần dễ bị tấn công trước khi image được đưa vào môi trường chạy. Tuy nhiên, danh sách phát hiện thường có nhiều mức độ và ngữ cảnh khác nhau. Nhóm cần xác định package nào bị ảnh hưởng, có bản vá hay chưa, lỗ hổng có khả năng bị khai thác trong thực tế không và image có thực sự được triển khai hay không. Bài học này trình bày cách tích hợp GitLab Container Scanning, sử dụng Trivy, phân loại findings và thiết lập chính sách xử lý.

Sau bài học, người học có thể:

- Giải thích những thành phần mà container image scanner kiểm tra.
- Quét đúng image vừa build và được dùng để phát hành.
- Tích hợp GitLab Container Scanning vào `.gitlab-ci.yml`.
- Đọc kết quả CVE, package, installed version, fixed version và severity.
- Kết hợp CVSS, EPSS, KEV, khả năng khai thác và mức độ phơi bày để ưu tiên xử lý.
- Phân biệt finding có bản vá, chưa có bản vá, không bị ảnh hưởng và chưa đủ dữ liệu.
- Thiết lập ngưỡng cảnh báo, gate phát hành và ngoại lệ có kiểm soát.
- Lưu báo cáo JSON/SBOM, khắc phục và quét lại image mới.

## 1. Vì sao cần quét image container?

Image container thường được tạo từ một base image rồi cài thêm runtime, thư viện hệ thống và dependency của ứng dụng. Những thành phần này có thể chứa lỗ hổng đã biết, kể cả khi mã nguồn của ứng dụng không thay đổi.

Ví dụ:

- Base image Debian hoặc Alpine chứa phiên bản OpenSSL đã có CVE.
- Runtime Java hoặc Node.js đã hết thời hạn hỗ trợ.
- Một package hệ điều hành có bản vá bảo mật nhưng Dockerfile vẫn cài phiên bản cũ.
- Thư viện ngôn ngữ được đóng gói vào image nhưng không được dependency scanner ở source repository phát hiện.
- Image được build từ tag base image có thể thay đổi, khiến cùng một Dockerfile tạo ra các thành phần khác nhau theo thời gian.

Quét image giúp nhóm nhìn thấy những package thực sự có trong image đã build. Việc quét nên diễn ra trước bước deploy và nên quét lại image theo lịch vì advisory mới có thể được công bố sau khi image đã phát hành.

## 2. Scanner kiểm tra những gì?

Container vulnerability scanner phân tích hệ thống file và metadata của image để nhận diện hệ điều hành, package và phiên bản đã cài. Trivy, scanner được GitLab Container Scanning tích hợp, hỗ trợ phát hiện lỗ hổng trong package hệ điều hành và nhiều package theo ngôn ngữ lập trình.

| Thành phần | Nội dung kiểm tra | Ví dụ |
| --- | --- | --- |
| OS packages | Package được cài bằng package manager của distro. | `openssl`, `curl`, `libxml2`, `zlib`. |
| Language packages | Dependency được cài từ ecosystem ngôn ngữ khi bật khả năng quét tương ứng. | Maven/Gradle, npm, pip, gems. |
| Runtime và binary | Chương trình hoặc runtime được cài theo cách không có package metadata, nếu scanner hỗ trợ chế độ này. | Runtime tự biên dịch hoặc binary giải nén trực tiếp. |
| OS lifecycle | Hệ điều hành hoặc phiên bản distro đã hết thời hạn hỗ trợ. | Base image dùng distro EOL. |
| Image configuration | Một số scanner có thể kiểm tra cấu hình image để tìm secret hoặc misconfiguration. | Image config chứa biến môi trường nhạy cảm hoặc chạy bằng root. |

Phạm vi phụ thuộc scanner, phiên bản và cấu hình. Với GitLab Container Scanning hiện hành, quét package hệ điều hành là mặc định; muốn bao gồm package theo ngôn ngữ cần đặt `CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"`. Nếu bật đồng thời Dependency Scanning, có thể xuất hiện findings trùng vì hai loại scanner không tự động loại trùng trong mọi trường hợp.

Quét image không thay thế SAST, secret detection, IaC scanning hoặc kiểm thử ứng dụng đang chạy. Ví dụ, scanner image không chứng minh một API có kiểm soát phân quyền đúng hay không.

## 3. Quét image cuối cùng được phát hành

Pipeline nên build image một lần, gắn định danh duy nhất, push vào registry, sau đó quét chính image đó. Nếu build lại riêng cho bước deploy, nội dung có thể khác với image đã được scan.

Luồng đề xuất:

```mermaid
flowchart LR
    A[Source và Dockerfile] --> B[Build image]
    B --> C[Push image có tag duy nhất]
    C --> D[Scan đúng image reference]
    D --> E{Policy đạt?}
    E -->|Có| F[Promote cùng image]
    E -->|Không| G[Remediate và build image mới]
    G --> B
```

Không nên chỉ quét base image rồi suy ra image ứng dụng an toàn. Dockerfile có thể cài thêm package hoặc copy binary chứa lỗ hổng. Cũng không nên chỉ quét source dependency vì image có thể chứa package hệ điều hành không xuất hiện trong manifest của ứng dụng.

Ưu tiên tham chiếu image bất biến:

```text
registry.example.com/team/service:4c2f7a1
registry.example.com/team/service@sha256:8b7d...e91a
```

Tag theo commit SHA giúp xác định build cụ thể nếu registry không cho phép ghi đè tag. Digest là định danh nội dung mạnh hơn vì trỏ tới manifest image cụ thể. Lưu image reference hoặc digest trong pipeline artifact/release metadata để bảo đảm bước deploy dùng đúng image đã scan.

## 4. Tích hợp GitLab Container Scanning

GitLab cung cấp template `Jobs/Container-Scanning.gitlab-ci.yml`. Template tạo job `container_scanning`, sử dụng analyzer tích hợp Trivy và xuất báo cáo theo schema container scanning của GitLab.

Điều kiện phổ biến:

- Pipeline có stage `test`.
- Runner Linux phù hợp, thường dùng Docker hoặc Kubernetes executor theo yêu cầu của analyzer.
- Image đã được build và push lên GitLab Container Registry hoặc registry ngoài có thông tin xác thực.
- Image thuộc distro được scanner hỗ trợ.

Ví dụ pipeline rút gọn:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

container_scanning:
  stage: test
  variables:
    CS_IMAGE: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    CS_SEVERITY_THRESHOLD: "UNKNOWN"

deploy_production:
  stage: deploy
  needs:
    - build_image
    - container_scanning
  script:
    - ./ci/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

`build-and-push-image.sh` là script của repository; script phải build và push đúng tag được truyền vào. GitLab Container Scanning đọc `CS_IMAGE` để biết image cần quét. Stage `test` chạy sau `build`, còn `deploy_production` phụ thuộc vào job scan để không triển khai khi job scan thất bại hoặc không chạy.

Trong ví dụ, `CS_SEVERITY_THRESHOLD` xác định mức severity tối thiểu được đưa vào kết quả scan. Nó không nên bị hiểu nhầm là toàn bộ chính sách phát hành; hãy cấu hình gate và xử lý findings theo yêu cầu của nhóm. Nếu muốn ngăn deploy khi phát hiện mức rủi ro cụ thể, cần thiết lập policy hoặc bước kiểm tra exit status phù hợp.

GitLab Container Scanning template tạo report `gl-container-scanning-report.json`; khi dùng analyzer hỗ trợ, nó cũng có thể tạo CycloneDX SBOM `gl-sbom-report.cdx.json`. Template xử lý việc upload report theo cơ chế artifact report của GitLab. Nếu tự chạy một scanner khác, cần kiểm tra report có đúng schema GitLab trước khi khai báo là `artifacts:reports:container_scanning`.

Khả năng xem report JSON dưới dạng artifact có ở các tier GitLab; phần trình bày findings trong Security tab của pipeline và merge request phụ thuộc tier. Theo bảng tính năng hiện hành, phần hiển thị Security tab/MR và vulnerability allowlist yêu cầu GitLab Ultimate. Hãy kiểm tra tier của instance trước khi thiết kế quy trình triage dựa vào giao diện này.

## 5. Chọn đúng image và registry credentials

Mặc định, GitLab Container Scanning có thể suy ra image từ `CI_APPLICATION_REPOSITORY` và `CI_APPLICATION_TAG`. Dùng `CS_IMAGE` khi muốn chỉ định rõ image reference, đặc biệt khi image nằm ở registry ngoài.

Ví dụ image ở registry riêng:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

container_scanning:
  variables:
    CS_IMAGE: "registry.example.com/platform/api:release-2026-12"
    CS_REGISTRY_USER: "$SCAN_REGISTRY_USER"
    CS_REGISTRY_PASSWORD: "$SCAN_REGISTRY_PASSWORD"
```

`SCAN_REGISTRY_USER` và `SCAN_REGISTRY_PASSWORD` nên là CI/CD variables được bảo vệ và chỉ cấp quyền đọc image. Không lưu credential trong `.gitlab-ci.yml`, Dockerfile hoặc artifact. Nếu scan image từ GitLab Container Registry của chính project, các biến `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` thường được GitLab cung cấp theo cấu hình project.

Nếu registry ngoài yêu cầu token, tạo credential chỉ có quyền pull và xoay vòng định kỳ. Cần kiểm tra runner có thể kết nối registry, chứng chỉ TLS hợp lệ và đúng kiến trúc image. Không bật registry insecure trong môi trường production chỉ để bỏ qua lỗi chứng chỉ.

## 6. Quét image archive được tạo ở job trước

Trong một số pipeline, image được build nhưng chưa push lên registry. Có thể lưu image thành archive rồi truyền sang job scan bằng artifact.

Ví dụ:

```yaml
build_image_archive:
  stage: build
  script:
    - docker build -t service:"$CI_COMMIT_SHA" .
    - docker save service:"$CI_COMMIT_SHA" -o image.tar
  artifacts:
    paths:
      - image.tar

container_scanning:
  stage: test
  dependencies:
    - build_image_archive
  variables:
    CS_IMAGE: "archive://image.tar"
```

Job scan tải artifact từ `build_image_archive` và phân tích archive. Cách này hữu ích cho môi trường không thể push image trong giai đoạn build, nhưng cần bảo đảm artifact không bị thay đổi và thời hạn lưu đủ cho job scan. Với quy trình phát hành thông thường, registry và digest thường giúp quản lý sản phẩm dễ truy vết hơn.

## 7. Quét package theo ngôn ngữ và đa kiến trúc

Container scanner có thể phát hiện package hệ điều hành và, khi bật, package theo ngôn ngữ được đóng gói trong image. Ví dụ:

```yaml
container_scanning:
  variables:
    CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"
```

Khi bật, có thể phát hiện thư viện Java, Node.js, Python hoặc các ecosystem được hỗ trợ. Nếu Dependency Scanning cũng phân tích cùng dependency từ source manifest, hãy kiểm tra và triage findings trùng trước khi đưa vào thống kê hoặc gate.

Với image đa kiến trúc (multi-arch), manifest list có thể trỏ tới các image khác nhau cho `linux/amd64`, `linux/arm64` và kiến trúc khác. Một lần scan chỉ nhắm tới platform được cấu hình không bảo đảm mọi platform đã được kiểm tra.

Ví dụ chỉ định platform ARM64:

```yaml
container_scanning:
  variables:
    TRIVY_PLATFORM: "linux/arm64"
```

Hãy scan các kiến trúc mà production thực sự chạy. Nếu image hỗ trợ nhiều platform, có thể chạy nhiều job với từng platform hoặc dùng pipeline matrix phù hợp.

## 8. Đọc một vulnerability finding

Một finding thường chứa các trường giúp xác định package bị ảnh hưởng và cách xử lý:

| Trường | Ý nghĩa | Câu hỏi khi triage |
| --- | --- | --- |
| Vulnerability ID | Mã định danh, thường là CVE hoặc GHSA. | Có advisory chính thức và thông tin cập nhật không? |
| Package | Package bị ảnh hưởng. | Đây là package OS hay dependency của ứng dụng? |
| Installed version | Phiên bản đang có trong image. | Phiên bản có nằm trong khoảng bị ảnh hưởng không? |
| Fixed version | Phiên bản có bản vá nếu đã có. | Có thể nâng lên phiên bản nào? |
| Severity | Mức độ nghiêm trọng do nguồn dữ liệu cung cấp. | Finding cần được ưu tiên đến đâu? |
| CVSS | Điểm định lượng mức độ nghiêm trọng. | Vector tấn công và tác động là gì? |
| Status | Trạng thái ảnh hưởng, ví dụ fixed, affected hoặc will_not_fix nếu scanner có hỗ trợ. | Có bản vá hoặc kết luận không bị ảnh hưởng không? |
| Image | Image reference được quét. | Có đúng image sắp phát hành không? |
| Layer/path | Vị trí package hoặc thành phần. | Thành phần đến từ base image hay bước build của ứng dụng? |

Ví dụ minh họa:

```text
Image: registry.example.com/team/api@sha256:8b7d...
Package: libexample
Installed: 1.4.2-r0
Vulnerability: CVE-2026-12345
Severity: HIGH
CVSS: 8.1
Fixed version: 1.4.2-r1
Status: affected
```

Ví dụ này chỉ minh họa cấu trúc thông tin, không đại diện một CVE thực. Khi xử lý finding thật, hãy mở advisory gốc và xác minh distro/package version thay vì chỉ dựa vào tiêu đề rút gọn trong bảng.

## 9. Phân loại theo severity và CVSS

GitLab và Trivy sử dụng các mức severity phổ biến:

| Mức | Cách hiểu | Hướng xử lý tham khảo |
| --- | --- | --- |
| `UNKNOWN` | Chưa có đủ dữ liệu để gán mức. | Kiểm tra advisory và nguồn severity; không mặc định là an toàn. |
| `LOW` | Tác động hạn chế trong điều kiện nhất định. | Ghi nhận và xử lý theo chu kỳ bảo trì. |
| `MEDIUM` | Có rủi ro đáng kể nhưng thường cần thêm điều kiện khai thác. | Đánh giá exposure, fix availability và thời hạn khắc phục. |
| `HIGH` | Tác động lớn hoặc điều kiện khai thác tương đối thuận lợi. | Ưu tiên xử lý trước phát hành hoặc trong SLA ngắn. |
| `CRITICAL` | Tác động rất nghiêm trọng, có thể gây compromise đáng kể. | Thường cần chặn phát hành cho tới khi có biện pháp giảm thiểu được phê duyệt. |

CVSS là thang điểm đánh giá mức độ nghiêm trọng kỹ thuật. Điểm CVSS không tự thể hiện đầy đủ xác suất lỗ hổng bị khai thác trong môi trường cụ thể. Một CVE có CVSS cao nhưng package không được dùng trong đường xử lý có thể có rủi ro thực tế thấp hơn một finding khác có điểm thấp hơn nhưng đang bị khai thác và phơi bày trực tiếp.

Severity từ nhà cung cấp distro có thể khác severity từ NVD. Ví dụ, nhà cung cấp có thể backport bản vá vào phiên bản package riêng mà số version không giống upstream. Trivy ưu tiên dữ liệu severity của vendor trong nhiều trường hợp để phản ánh cách package được phân phối. Vì vậy, hãy xem nguồn severity và fixed version dành cho distro đang dùng.

## 10. Kết hợp EPSS, KEV và khả năng khai thác

Để ưu tiên xử lý, hãy kết hợp severity với tín hiệu khai thác thực tế:

- **EPSS:** ước lượng xác suất một CVE bị khai thác trong thực tế trong khoảng thời gian dự báo. Giá trị cao làm tăng mức ưu tiên điều tra.
- **KEV (Known Exploited Vulnerabilities):** cho biết lỗ hổng đã được ghi nhận là bị khai thác ngoài thực tế trong catalog tương ứng.
- **Exploit availability:** có mã khai thác công khai hoặc kỹ thuật khai thác đã được mô tả không?
- **Attack vector:** cần truy cập mạng, truy cập cục bộ hay quyền trước đó?
- **Privileges và user interaction:** kẻ tấn công cần quyền gì và có cần người dùng thực hiện hành động không?
- **Exposure:** image có được triển khai ra Internet, chỉ chạy nội bộ hay chỉ dùng trong build stage?
- **Reachability:** thành phần có được nạp hoặc gọi trong luồng ứng dụng hay không? Việc package tồn tại không tự chứng minh code dễ tổn thương có thể được kích hoạt.

GitLab có thể hiển thị CVSS, EPSS và tín hiệu KEV trong chi tiết vulnerability tùy tính năng và tier. Dùng những tín hiệu này để ưu tiên, nhưng vẫn xác minh advisory, package và môi trường triển khai.

## 11. Phân loại theo trạng thái bản vá

Severity cho biết mức độ nghiêm trọng; trạng thái bản vá cho biết khả năng xử lý ngay.

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Có fixed version | Nhà cung cấp đã phát hành package sửa lỗi. | Nâng package hoặc base image, build lại và scan lại. |
| Affected, chưa có bản vá | Package bị ảnh hưởng nhưng chưa có phiên bản sửa. | Giảm exposure, tắt tính năng dễ bị tấn công, áp dụng workaround và theo dõi advisory. |
| Not affected | Dữ liệu vendor xác định package/platform không bị ảnh hưởng. | Kiểm tra bằng chứng và nguồn dữ liệu trước khi đóng finding. |
| Under investigation | Chưa có kết luận đầy đủ. | Giữ trong trạng thái điều tra, không tự động bỏ qua. |
| Will not fix hoặc fix deferred | Nhà cung cấp chưa có kế hoạch sửa hoặc trì hoãn bản vá. | Đánh giá rủi ro, thay thế package nếu cần và ghi nhận quyết định. |
| End of life | Distro hoặc phiên bản không còn được hỗ trợ. | Ưu tiên nâng base image sang phiên bản còn hỗ trợ. |

Không nên dùng `--ignore-unfixed` như một cách làm sạch report. Tùy chọn này ẩn các finding chưa có bản vá khỏi kết quả, nhưng không làm package an toàn hơn. Nếu cần lọc để giảm nhiễu, hãy giữ báo cáo đầy đủ ở một nơi và ghi rõ chính sách lọc.

## 12. Thiết lập ngưỡng và gate phát hành

Chính sách cần phân biệt ba việc:

1. **Thu thập:** scanner tạo report đủ thông tin.
2. **Phân loại:** nhóm xác định finding nào cần xử lý trước.
3. **Enforcement:** pipeline quyết định tiếp tục hay chặn phát hành.

Với GitLab Container Scanning, `CS_SEVERITY_THRESHOLD` đặt mức severity tối thiểu mà analyzer đưa vào kết quả. Các giá trị hợp lệ gồm `UNKNOWN`, `LOW`, `MEDIUM`, `HIGH` và `CRITICAL`. Việc lọc report theo severity không thay thế hoàn toàn quy tắc enforcement của tổ chức.

Nếu bật `CS_REPORT_OS_EOL: "true"`, findings về hệ điều hành hết vòng đời vẫn được đưa vào report bất kể `CS_SEVERITY_THRESHOLD`; mức severity của chúng được cấu hình riêng bằng `CS_REPORT_OS_EOL_SEVERITY`.

Với Trivy CLI độc lập, có thể điều khiển exit code để tạo gate:

```bash
trivy image \
  --severity CRITICAL \
  --exit-code 1 \
  --format json \
  --output trivy-image-report.json \
  "$IMAGE_REF"
```

Trivy mặc định có thể trả exit code `0` ngay cả khi tìm thấy vulnerability. `--exit-code 1` yêu cầu trả mã lỗi khi có finding thuộc severity được chọn. Trong ví dụ, chỉ finding `CRITICAL` làm lệnh thất bại. Artifact report vẫn nên được upload bằng `when: always` để nhóm điều tra.

Ví dụ job gate riêng:

```yaml
trivy_critical_gate:
  stage: test
  image: aquasec/trivy:0.XX.X
  script:
    - trivy image --severity CRITICAL --exit-code 1 --format json --output trivy-image-report.json "$IMAGE_REF"
  artifacts:
    when: always
    paths:
      - trivy-image-report.json
    expire_in: 14 days
```

Thay `0.XX.X` bằng phiên bản Trivy đã được kiểm thử và pin cụ thể trong hệ thống. JSON tạo trực tiếp bởi Trivy là report của Trivy; nó không tự động trở thành GitLab container scanning report theo schema `gl-container-scanning-report.json`. Nếu cần hiển thị trong Security tab, dùng GitLab analyzer hoặc chuyển đổi theo schema được hỗ trợ.

## 13. Xây dựng ma trận quyết định

Không nên chặn mọi finding giống nhau. Một chính sách mẫu:

| Điều kiện | Quyết định tham khảo | Lý do |
| --- | --- | --- |
| `CRITICAL` và có fixed version | Block release, trừ khi có exception được phê duyệt. | Có thể khắc phục trực tiếp trước khi phát hành. |
| Có KEV hoặc exploit đang hoạt động, image phơi bày Internet | Block hoặc yêu cầu mitigation khẩn cấp. | Rủi ro khai thác thực tế cao. |
| `HIGH`, có fixed version, package nằm trong runtime path | Ưu tiên sửa trước production. | Có bản vá và thành phần có khả năng ảnh hưởng. |
| `HIGH` nhưng chưa có fix | Đánh giá workaround, exposure và thời hạn xử lý. | Không thể chỉ nâng version ngay lập tức. |
| `MEDIUM` hoặc `LOW`, không có exploit signal | Ghi nhận và xử lý theo SLA bảo trì. | Rủi ro thấp hơn nhưng vẫn cần theo dõi. |
| `UNKNOWN` hoặc scanner không đủ dữ liệu | Điều tra nguồn và độ bao phủ. | Thiếu dữ liệu không có nghĩa là không có rủi ro. |
| OS đã EOL | Lập kế hoạch thay base image và ưu tiên cao. | Không còn nhận bản vá bảo mật định kỳ. |

Ma trận này là ví dụ. Mỗi tổ chức cần xác định SLA, phạm vi hệ thống, yêu cầu tuân thủ và mức độ chấp nhận rủi ro. Với dịch vụ Internet-facing hoặc xử lý dữ liệu nhạy cảm, ngưỡng gate có thể nghiêm ngặt hơn.

## 14. Xử lý false positive và ngoại lệ

Scanner có thể báo finding cần điều tra thêm do package metadata thiếu, distro tùy biến, vendor backport hoặc advisory chưa cập nhật. Không nên loại bỏ finding chỉ vì nhóm chưa tái hiện được lỗi.

Quy trình triage:

1. Xác minh image reference/digest và package thực tế.
2. Đối chiếu distro, package version và advisory của vendor.
3. Kiểm tra trạng thái fixed/affected/not affected và phạm vi version.
4. Đánh giá exposure, attack vector và khả năng reachability.
5. Ghi rõ bằng chứng nếu kết luận không áp dụng.
6. Nếu cần exception, ghi CVE, image/package, lý do, owner, ngày hết hạn và biện pháp bù trừ.
7. Định kỳ xem lại exception khi scanner database hoặc image thay đổi.

Tránh allowlist theo wildcard rộng hoặc bỏ qua toàn bộ package. Tính năng GitLab `vulnerability-allowlist.yml` hiện yêu cầu Ultimate; finding khớp allowlist bị loại khỏi `gl-container-scanning-report.json`, vì vậy phải quản lý như một quyết định rủi ro có kiểm soát. Với Trivy CLI, có thể dùng `.trivyignore` hoặc policy suppression nhưng phải lưu lý do và thời hạn xem xét.

Không xóa finding khỏi report chỉ để đạt pipeline xanh. Ngoại lệ nên có owner và ngày hết hạn; nếu không còn bằng chứng hoặc mitigation, đưa finding trở lại quy trình xử lý.

## 15. Khắc phục vulnerability trong image

Khi có bản vá, ưu tiên sửa tại nguồn build:

- Cập nhật base image sang bản còn được hỗ trợ.
- Nâng package OS bằng package manager trong Dockerfile.
- Cập nhật dependency Java/Node/Python theo lockfile hoặc dependency management.
- Loại bỏ package không cần thiết khỏi final stage.
- Dùng multi-stage build để không đưa compiler, package manager và tool build vào runtime image nếu không cần.
- Build lại, scan lại và phát hành digest mới.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY target/service.jar /app/service.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Ví dụ chỉ minh họa runtime image gọn và chạy bằng user không phải root. Base image thực tế cần được chọn theo chính sách distro, vòng đời hỗ trợ và kết quả scan. Không nên ghim một tag cũ mãi mãi; hãy cập nhật base image theo lịch và rebuild định kỳ để nhận security fixes.

Không sửa trực tiếp container đang chạy như cách khắc phục lâu dài. Thay đổi runtime tạm thời không tái tạo được image bất biến và sẽ mất khi container được thay thế. Hãy sửa Dockerfile/dependency, build image mới và triển khai lại.

## 16. SBOM và khả năng truy vết

Software Bill of Materials (SBOM) liệt kê các thành phần được nhận diện trong image. GitLab Container Scanning với analyzer hỗ trợ có thể tạo CycloneDX SBOM artifact `gl-sbom-report.cdx.json` cùng report vulnerability.

SBOM hữu ích để:

- Biết image đang chứa package và phiên bản nào.
- Tìm các image bị ảnh hưởng khi một CVE mới được công bố.
- Đối chiếu thành phần với release, commit và image digest.
- Hỗ trợ audit và trao đổi danh sách thành phần với khách hàng hoặc đội vận hành.
- So sánh SBOM giữa hai phiên bản để biết package nào được thêm, nâng cấp hoặc loại bỏ.

SBOM không tự chứng minh image an toàn. Nó là danh sách thành phần; cần kết hợp vulnerability report, provenance, chữ ký image và chính sách phát hành.

Hãy lưu report/SBOM cùng image digest hoặc release ID. Nếu chỉ lưu theo tag mutable như `latest`, sau này có thể không biết report thuộc nội dung image nào.

## 17. Quét lại image và xử lý lỗi scanner

Một image đã scan sạch hôm nay có thể phát sinh finding mới khi advisory database cập nhật. Vì vậy, ngoài scan trong pipeline build, nên có lịch quét lại các image đang được triển khai hoặc đang lưu trong registry.

Khi scan thất bại, phân biệt hai tình huống:

- **Scanner hoàn tất và phát hiện vulnerability:** có report, cần phân loại theo policy.
- **Scanner không hoàn tất:** registry trả 401, database không tải được, image không tồn tại, timeout hoặc report không được tạo. Đây là trạng thái chưa biết, không phải kết quả sạch.

Với GitLab Container Scanning, có thể bật log chi tiết bằng `SECURE_LOG_LEVEL: "debug"` khi điều tra. Với registry ngoài, kiểm tra `CS_REGISTRY_USER`, `CS_REGISTRY_PASSWORD`, region và quyền pull. Với multi-arch image, kiểm tra `TRIVY_PLATFORM`. Với image distro tùy biến, xác minh scanner nhận diện đúng OS và package metadata.

Nếu report không xuất hiện, kiểm tra log job và đường dẫn `gl-container-scanning-report.json`. Không tự tạo một JSON rỗng để làm pipeline xanh vì điều đó có thể khiến downstream hiểu nhầm rằng scan đã hoàn tất.

## 18. Ví dụ pipeline hoàn chỉnh

Ví dụ sau build và push image theo commit SHA, dùng GitLab Container Scanning quét image đó, rồi mới cho phép deploy:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

container_scanning:
  stage: test
  variables:
    CS_IMAGE: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"
    CS_REPORT_OS_EOL: "true"
    CS_SEVERITY_THRESHOLD: "UNKNOWN"

deploy_staging:
  stage: deploy
  needs:
    - build_image
    - container_scanning
  script:
    - ./ci/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" staging
```

Pipeline này:

1. Build và push image với tag theo commit SHA.
2. Scan đúng image reference đã build.
3. Bật kiểm tra package theo ngôn ngữ và phát hiện OS EOL.
4. Giữ report scan theo template GitLab.
5. Chỉ chạy deploy khi build và container scanning job hoàn tất thành công.

Lưu ý: `CS_SEVERITY_THRESHOLD` xác định finding tối thiểu được xuất ra report. Nếu tổ chức cần block theo severity hoặc EPSS/KEV, hãy bổ sung enforcement phù hợp bằng security policy hoặc bước kiểm tra riêng; không giả định chỉ đặt threshold là đã triển khai toàn bộ risk policy. Cần pin image analyzer và toolchain theo phiên bản đã kiểm thử, đồng thời bảo đảm registry không cho ghi đè tag commit.

## 19. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Scan image cũ hoặc sai tag | `CS_IMAGE` không khớp image vừa build. | Truyền cùng image reference từ build sang scan; đối chiếu digest. |
| Scanner không pull được image | Sai registry credentials, region hoặc quyền pull. | Dùng read-only credentials và kiểm tra registry access. |
| Không có findings dù image cũ | Distro không được nhận diện, database chưa cập nhật hoặc `--ignore-unfixed` đã lọc kết quả. | Kiểm tra OS detection, DB và cấu hình lọc. |
| Findings package ngôn ngữ bị thiếu | `CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN` đang bật theo mặc định. | Đặt thành `"false"` nếu cần kiểm tra package theo ngôn ngữ. |
| Có findings trùng | Container scanning và dependency scanning cùng phát hiện dependency. | Triage theo report type và tránh đếm trùng trong policy. |
| Job scan xanh dù có vulnerability | Scan job tạo report nhưng policy chưa cấu hình enforcement. | Thiết lập gate riêng hoặc security policy theo severity/risk. |
| Pipeline fail nhưng không có report | Scanner lỗi trước khi tạo file hoặc artifact path sai. | Kiểm tra job log, registry, database và report path; xem đây là scan incomplete. |
| Image đa kiến trúc có kết quả khác nhau | Chỉ quét một platform. | Dùng `TRIVY_PLATFORM` và quét mọi kiến trúc production sử dụng. |
| Finding không có fixed version | Vendor chưa phát hành bản vá hoặc package đã EOL. | Áp dụng workaround, giảm exposure hoặc thay base image. |
| Image vẫn chứa CVE sau khi nâng package | Cache/build stage cũ, package khác giữ phiên bản vulnerable hoặc tag không được cập nhật. | Kiểm tra final image, package tree và digest; build/push tag mới. |

## 20. Nguyên tắc quét và phân loại image container

- Quét image cuối cùng sẽ được phát hành, không chỉ quét source hoặc base image.
- Dùng tag bất biến hoặc digest và triển khai đúng image đã scan.
- Tích hợp GitLab Container Scanning trước bước deploy.
- Hiểu rõ phạm vi OS packages, language packages, binary và image configuration.
- Đọc CVE, package, installed/fixed version, severity và nguồn advisory.
- Kết hợp CVSS với EPSS, KEV, exposure, attack vector và reachability.
- Phân biệt finding có bản vá, chưa có bản vá, không bị ảnh hưởng và OS EOL.
- Tách report filtering khỏi enforcement; scanner có report không đồng nghĩa policy đã block.
- Không dùng `--ignore-unfixed` hoặc allowlist rộng để che rủi ro chưa xử lý.
- Quản lý exception có lý do, owner và thời hạn xem xét.
- Rebuild image từ Dockerfile, scan lại và phát hành digest mới sau remediation.
- Lưu vulnerability report và SBOM gắn với release identity.
- Quét định kỳ image đang vận hành khi advisory database có thể thay đổi.
- Xem lỗi scanner hoặc thiếu report là scan incomplete, không phải kết quả sạch.

Quét image container giúp nhóm hiểu các package và runtime được đưa vào sản phẩm phát hành. Khi scan đúng image, phân loại theo severity cùng bối cảnh khai thác, và gắn kết quả với một chính sách rõ ràng, pipeline có thể phát hiện rủi ro sớm mà vẫn giữ được bằng chứng để triage, khắc phục và kiểm tra lại.

## Tài liệu tham khảo

- [GitLab Docs: Container scanning](https://docs.gitlab.com/user/application_security/container_scanning/)
- [GitLab Docs: Scan a Docker container for vulnerabilities](https://docs.gitlab.com/tutorials/container_scanning/)
- [GitLab Docs: Container scanning troubleshooting](https://docs.gitlab.com/user/application_security/container_scanning/container_scanning_troubleshooting/)
- [Trivy Docs: Vulnerability scanning](https://trivy.dev/docs/latest/scanner/vulnerability/)
- [Trivy Docs: Filtering findings by severity and status](https://trivy.dev/docs/latest/configuration/filtering/)
- [Trivy Docs: Exit codes](https://trivy.dev/docs/latest/configuration/others/)
