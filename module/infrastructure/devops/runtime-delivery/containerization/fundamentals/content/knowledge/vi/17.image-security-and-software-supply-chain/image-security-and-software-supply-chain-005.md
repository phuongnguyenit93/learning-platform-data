# Quét lỗ hổng trong image và hiểu giới hạn của kết quả quét

Container image mang theo hệ điều hành nền, thư viện, runtime và dependency của ứng dụng. Một image có thể chạy ổn định nhưng vẫn chứa package có CVE, thư viện đã hết hỗ trợ hoặc thành phần không còn được vá. Quét image giúp phát hiện các thành phần đã biết có vấn đề để nhóm phát triển ưu tiên cập nhật trước khi phát hành và trong suốt vòng đời triển khai.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image được tạo từ layer, phân phối qua registry và chạy trong runtime. Bài học này hướng dẫn quét image bằng các công cụ phổ biến, đọc kết quả theo ngữ cảnh và hiểu vì sao một báo cáo không thể chứng minh image hoàn toàn an toàn.

## 1. Scanner tìm kiếm điều gì?

Image scanner thường phân tích filesystem và metadata của image để nhận diện các thành phần phần mềm, sau đó đối chiếu phiên bản với cơ sở dữ liệu lỗ hổng. Tùy công cụ, scanner có thể nhận diện:

- Package của hệ điều hành như OpenSSL, curl, glibc, busybox hoặc package manager.
- Dependency của ứng dụng như npm, Maven, Gradle, pip, RubyGems và Go modules.
- Binary hoặc thư viện có metadata đủ để nhận diện phiên bản.
- Một số cấu hình nguy hiểm, secret hoặc license nếu bật các scanner tương ứng.

Khi tìm thấy package có phiên bản bị ảnh hưởng, công cụ đối chiếu với advisory/CVE và báo cáo các trường như package, installed version, fixed version, CVE ID, severity và đường dẫn hoặc nguồn package nếu xác định được.

Quét lỗ hổng tập trung vào thành phần phần mềm đã biết có vấn đề. Nó không tự động chứng minh:

- Ứng dụng không có lỗi logic hoặc lỗ hổng do chính mã nguồn tạo ra.
- Không có malware hoặc hành vi độc hại.
- Không có secret bị lộ trong layer, log hoặc cấu hình.
- Runtime, kernel, host và network được cấu hình an toàn.
- Mọi dependency đều được scanner nhận diện chính xác.

Các loại kiểm tra này bổ sung cho nhau; không nên gộp kết quả của một image vulnerability scan thành kết luận tổng thể về bảo mật.

## 2. CVE, advisory và cơ sở dữ liệu lỗ hổng

**CVE (Common Vulnerabilities and Exposures)** là mã định danh cho một lỗ hổng đã được công bố. Bản ghi CVE có thể liên kết tới mô tả, sản phẩm bị ảnh hưởng, tham chiếu và thông tin đánh giá mức độ nghiêm trọng.

Scanner thường kết hợp nhiều nguồn:

- Cơ sở dữ liệu CVE và dữ liệu từ NVD.
- Advisory của bản phân phối Linux như Debian, Ubuntu, Alpine, Red Hat hoặc các vendor khác.
- Advisory từ hệ sinh thái package và ngôn ngữ.
- Metadata riêng của nhà cung cấp scanner.

Không phải mọi nguồn đều cập nhật cùng lúc hoặc dùng cùng cách biểu diễn phiên bản. Một bản phân phối có thể backport bản vá bảo mật vào package mà vẫn giữ phần lớn version upstream. Vì vậy, so sánh số version đơn giản có thể cho kết quả sai nếu không xét release revision và advisory của vendor.

Ví dụ, package có version upstream thấp hơn bản phát hành mới nhất không nhất thiết còn lỗ hổng nếu vendor đã backport bản vá. Ngược lại, package có version mới hơn một ngưỡng chung vẫn có thể bị ảnh hưởng bởi một advisory đặc thù của vendor.

Kết quả scan phụ thuộc thời điểm cập nhật database. Báo cáo cần lưu thời điểm quét, phiên bản scanner và trạng thái database để có thể tái hiện và giải thích sự khác biệt giữa hai lần quét.

## 3. Những loại kết quả thường thấy

| Trường | Ý nghĩa |
|---|---|
| Package | Thành phần được nhận diện |
| Installed version | Phiên bản tìm thấy trong image |
| Fixed version | Phiên bản được advisory xác định đã sửa, nếu có |
| Vulnerability ID | CVE hoặc mã advisory |
| Severity | Mức nghiêm trọng theo nguồn đánh giá |
| Package type | OS package hoặc dependency của ứng dụng |
| Location | Đường dẫn, manifest hoặc metadata giúp truy vết |
| Data source | Nguồn advisory hoặc database dùng để kết luận |
| Published/modified time | Thời điểm advisory được công bố hoặc cập nhật |

Một package có thể liên quan nhiều CVE. Một CVE cũng có thể xuất hiện qua nhiều package hoặc đường dẫn trong cùng image. Cần xem package identity, ecosystem và advisory trước khi cộng số lượng thành phần bị ảnh hưởng.

Các mức Critical, High, Medium, Low là cách phân loại mức độ nghiêm trọng, thường dựa trên CVSS hoặc quy tắc của nguồn dữ liệu. Severity không trực tiếp cho biết xác suất khai thác thành công trong môi trường của tổ chức.

## 4. Quét image bằng Trivy

Trivy là scanner có thể kiểm tra image, filesystem, repository và một số loại cấu hình. Để chỉ quét lỗ hổng trong image và lọc mức High/Critical:

~~~bash
trivy image --scanners vuln --severity HIGH,CRITICAL registry.example.com/team/api:1.2.0
~~~

Quét image local:

~~~bash
docker build -t payments-api:local .
trivy image payments-api:local
~~~

Chỉ hiển thị lỗ hổng đã có bản vá được scanner nhận diện:

~~~bash
trivy image --ignore-unfixed --severity HIGH,CRITICAL payments-api:local
~~~

Tùy chọn `--ignore-unfixed` giúp tập trung vào phát hiện có hướng cập nhật, nhưng cũng ẩn các lỗ hổng chưa có bản vá. Không dùng kết quả đã lọc này làm báo cáo duy nhất nếu chính sách yêu cầu biết toàn bộ exposure.

Xuất báo cáo JSON để lưu artifact CI:

~~~bash
trivy image --format json --output trivy-report.json payments-api:local
~~~

Tên tùy chọn và hành vi chi tiết có thể thay đổi theo phiên bản Trivy. Hãy lưu phiên bản công cụ cùng report và kiểm tra tài liệu tương ứng với phiên bản đang dùng.

## 5. Quét image bằng Grype

Grype là công cụ quét lỗ hổng cho image và các nguồn artifact được hỗ trợ. Ví dụ:

~~~bash
grype payments-api:local
~~~

Quét image từ registry:

~~~bash
grype registry.example.com/team/api:1.2.0
~~~

Xuất JSON:

~~~bash
grype registry.example.com/team/api:1.2.0 -o json > grype-report.json
~~~

Grype dùng catalog các package và vulnerability database để ghép package với advisory. Kết quả có thể khác Trivy vì cách catalog package, dữ liệu nguồn, quy tắc so sánh version và thời điểm cập nhật database khác nhau.

Nếu hai scanner không đồng ý, không nên chọn kết quả ít nghiêm trọng hơn theo cảm tính. So sánh package name, ecosystem, distro release, installed version, fixed version, advisory source và thời điểm database được cập nhật.

## 6. Quét bằng Docker Scout

Docker Scout cung cấp phân tích thành phần và lỗ hổng cho image. Ví dụ:

~~~bash
docker scout cves payments-api:local
~~~

Quét image đã push:

~~~bash
docker scout cves registry.example.com/team/api:1.2.0
~~~

Kết quả có thể nhóm theo package, vulnerability và khả năng remediation. Khả năng sử dụng phụ thuộc phiên bản Docker CLI, plugin và quyền truy cập dịch vụ Docker Scout.

Không giả định ba công cụ Trivy, Grype và Docker Scout phải đưa ra số lượng CVE giống nhau. Mỗi công cụ có nguồn dữ liệu, thuật toán nhận diện, cách xử lý package và tùy chọn lọc riêng.

## 7. Quy trình quét một image có thể lặp lại

Một quy trình lab đơn giản:

1. Build image từ Dockerfile.
2. Ghi lại image tag và digest.
3. Cập nhật database của scanner theo cơ chế công cụ.
4. Chạy scan với cấu hình severity và scanner đã định.
5. Lưu báo cáo JSON hoặc định dạng máy đọc được.
6. Kiểm tra các phát hiện Critical/High và xác định package nguồn.
7. Cập nhật package/base image hoặc ghi nhận exception có lý do.
8. Build image mới và quét lại.
9. So sánh report trước và sau khi sửa.

Ví dụ:

~~~bash
docker build -t payments-api:1.2.0 .
docker image inspect --format '{{index .RepoDigests 0}}' payments-api:1.2.0
trivy image --severity HIGH,CRITICAL --format json --output scan-before.json payments-api:1.2.0
~~~

Nếu image chưa được push, trường RepoDigests có thể rỗng. Có thể dùng image ID để truy vết image local; sau khi push, lưu digest registry trả về để xác định artifact bất biến.

Không chỉ lưu report cuối cùng. Báo cáo trước/sau giúp chứng minh bản vá đã loại bỏ phát hiện nào và phát hiện nào còn tồn tại.

## 8. Đọc kết quả theo mức độ rủi ro

Severity là điểm bắt đầu để ưu tiên, không phải quyết định tự động duy nhất. Khi đánh giá một phát hiện, xem xét:

- **Mức nghiêm trọng:** CVSS hoặc severity của vendor.
- **Khả năng khai thác:** exploit đã được công bố hoặc có bằng chứng khai thác thực tế hay chưa.
- **Mức độ phơi lộ:** package có được sử dụng trong tiến trình, endpoint hoặc đường truy cập từ bên ngoài không.
- **Điều kiện khai thác:** cần quyền local, tương tác người dùng, cấu hình đặc biệt hay truy cập mạng?
- **Ảnh hưởng:** có thể đọc dữ liệu, thực thi mã, leo thang quyền hoặc gây từ chối dịch vụ?
- **Bản vá:** đã có fixed version hoặc workaround được vendor hỗ trợ chưa?
- **Vai trò image:** image chạy production, build-only, test hay công cụ nội bộ?

Một CVE Critical trong package có thể truy cập từ mạng và được tiến trình sử dụng cần ưu tiên cao. Một CVE High trong thành phần không được nạp hoặc chỉ tồn tại trong môi trường build có thể có mức rủi ro thực tế khác, nhưng vẫn cần đánh giá vì package có thể bị gọi trong một đường chạy khác hoặc bị sao chép vào runtime image.

Các nguồn như CISA Known Exploited Vulnerabilities (KEV) và EPSS có thể bổ sung tín hiệu về khai thác đã biết hoặc xác suất khai thác ước lượng. Chúng không thay thế phân tích điều kiện khai thác và exposure của hệ thống cụ thể.

## 9. Fixed version và giới hạn của remediation

Nếu scanner báo fixed version, kiểm tra package đó đến từ đâu:

- OS package được cài bằng apt, apk, dnf hoặc package manager khác.
- Dependency được khai báo trong lockfile.
- Binary được tải trực tiếp hoặc copy vào image.
- Runtime hoặc base image cung cấp thư viện.

Ưu tiên cập nhật bằng package manager hoặc dependency manager chính thức, sau đó build lại image. Không sửa trực tiếp container đang chạy như cách vá lâu dài; thay đổi trong container có thể mất khi recreate và không tạo artifact có thể kiểm chứng.

Fixed version có thể không xuất hiện vì:

- Vendor chưa phát hành bản vá.
- Bản phân phối dùng backport và scanner cần advisory để nhận diện.
- Package đã hết hỗ trợ hoặc không còn được database theo dõi.
- Scanner không biết bản vá riêng của vendor.
- Dependency cần nâng phiên bản lớn có nguy cơ breaking change.

Khi chưa có bản vá, có thể giảm exposure bằng cách bỏ package không cần thiết, tắt tính năng dễ bị ảnh hưởng, giới hạn network hoặc quyền process, thay image base được hỗ trợ và theo dõi advisory. Đây là biện pháp giảm rủi ro tạm thời, không đồng nghĩa CVE đã được sửa.

## 10. Vì sao kết quả scan có false positive?

False positive là phát hiện được báo cáo nhưng package thực tế không bị ảnh hưởng theo trạng thái của môi trường hoặc vendor. Một số nguyên nhân:

- Scanner so sánh version upstream mà không nhận biết bản vá backport của distro.
- Package được nhận diện sai do metadata thiếu hoặc binary vendor-customized.
- Advisory áp dụng cho một release khác của distro.
- Package trùng tên nhưng khác ecosystem hoặc cách đóng gói.
- Scanner chưa cập nhật dữ liệu advisory mới nhất.
- Package đã được vá theo cách riêng nhưng metadata không thể hiện rõ.

Khi nghi ngờ false positive:

1. Xác định chính xác distro, release, package name và revision.
2. Đọc advisory của vendor thay vì chỉ dựa vào CVE summary.
3. Kiểm tra changelog/package release và bằng chứng bản vá.
4. So sánh kết quả của scanner khác nếu cần.
5. Ghi exception có người chịu trách nhiệm, lý do và ngày hết hạn.

Không loại bỏ phát hiện chỉ vì package “có vẻ không được dùng”. Cần có bằng chứng về package, cách triển khai và phạm vi ảnh hưởng.

## 11. Vì sao kết quả scan có false negative?

False negative là lỗ hổng tồn tại nhưng scanner không phát hiện. Nguyên nhân thường gặp:

- Scanner không nhận diện được binary hoặc package không có metadata.
- Dependency được vendor bundle trực tiếp, không có manifest/lockfile.
- Thành phần được tải lúc runtime thay vì nằm trong image.
- Database chưa có CVE/advisory hoặc chưa cập nhật.
- Package ecosystem hoặc distro chưa được hỗ trợ đầy đủ.
- Scanner chỉ quét một platform của image đa kiến trúc.
- Lỗ hổng nằm trong cấu hình, logic ứng dụng hoặc hành vi runtime chứ không phải package đã biết.
- Phần mềm được copy từ stage khác hoặc cài đặt theo cách scanner không catalog được.

Không có finding không có nghĩa image không có lỗ hổng. Nó chỉ có nghĩa scanner không phát hiện thành phần khớp với dữ liệu và phạm vi kiểm tra tại thời điểm đó.

## 12. Ảnh hưởng của Docker layer và multi-stage build

Scanner thường phân tích filesystem cuối cùng của image, nhưng cách xử lý layer và artifact có thể khác nhau theo công cụ. Image OCI lưu các layer bất biến; thao tác xóa file ở layer sau không xóa byte đã được ghi trong layer trước.

Ví dụ:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update && apt-get install -y curl
RUN apt-get purge -y curl && rm -rf /var/lib/apt/lists/*
~~~

Filesystem cuối cùng có thể không còn package curl theo trạng thái nhìn thấy ở merged root filesystem, nhưng layer cũ vẫn chứa dữ liệu đã tải. Tùy scanner và mục tiêu kiểm tra, package đã bị xóa có thể không xuất hiện trong catalog cuối cùng dù dữ liệu vẫn tồn tại trong layer. Vì vậy, tránh cài package không cần thiết rồi xóa ở layer sau; hãy gộp thao tác cài/xóa trong cùng layer hoặc dùng multi-stage build để chỉ copy artifact cần thiết.

Với multi-stage build, image runtime cuối cùng không nhất thiết chứa package của builder stage. Scanner quét runtime image sẽ tập trung vào artifact được đưa vào image cuối. Nếu chính sách yêu cầu kiểm tra cả toolchain/build environment, cần quét riêng build stage hoặc build artifact tương ứng.

Không nhầm scan filesystem image với scan source/build context. Secret bị copy vào layer rồi xóa ở layer sau có thể vẫn tồn tại trong image history/layer data. Dùng secret mount trong build và secret scanning riêng cho repository/build context.

## 13. Image đa kiến trúc và phạm vi quét

Một tag multi-platform có thể trỏ tới OCI image index hoặc Docker manifest list, trong đó mỗi platform có child manifest riêng, ví dụ:

- `linux/amd64`
- `linux/arm64`
- `linux/arm/v7`

Mỗi child manifest có thể chứa package và binary khác nhau. Scanner chạy trên máy AMD64 có thể chọn manifest AMD64 khi phân giải tag, trong khi production ARM64 chạy một image khác dưới cùng tag.

Để tránh bỏ sót:

1. Xem image index và danh sách platform được publish.
2. Xác định child manifest digest của từng platform được hỗ trợ.
3. Quét từng platform hoặc chỉ định platform theo khả năng scanner.
4. Lưu digest và platform trong report.
5. Chỉ phát hành sau khi các platform mục tiêu đều được đánh giá.

Có thể kiểm tra image index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.0
~~~

Kết quả hiển thị manifest/platform được registry công bố. Khi scanner hỗ trợ lựa chọn platform, dùng tùy chọn tương ứng theo tài liệu phiên bản. Nếu không, kéo hoặc tham chiếu child manifest digest riêng để bảo đảm scanner đang phân tích đúng artifact.

## 14. SBOM bổ sung ngữ cảnh cho kết quả scan

Software Bill of Materials (SBOM) là danh mục thành phần phần mềm có trong artifact. SBOM có thể mô tả package, version, supplier, dependency relationship và định danh component.

Có thể tạo SBOM bằng Syft:

~~~bash
syft payments-api:local -o cyclonedx-json > payments-api.sbom.json
~~~

SBOM giúp:

- Biết image chứa những package nào.
- So sánh thành phần giữa hai release.
- Đối chiếu một CVE mới công bố với các image đã phát hành.
- Lưu bằng chứng thành phần cùng image digest.
- Hỗ trợ điều tra khi một thư viện hoặc package bị phát hiện có vấn đề.

SBOM không phải chứng nhận image an toàn. Nó có thể thiếu component nếu scanner không nhận diện được, không phản ánh trạng thái runtime và không tự đánh giá khả năng khai thác. Cần lưu công cụ tạo SBOM, định dạng, phiên bản và digest artifact.

## 15. Tổ chức scan trong CI/CD

Một pipeline hợp lý có thể chia thành các cổng:

~~~mermaid
flowchart TD
    A[Source và lockfile] --> B[Dependency/source checks]
    B --> C[Build image]
    C --> D[Tạo SBOM]
    D --> E[Quét image theo platform]
    E --> F[Đánh giá policy]
    F -->|Đạt| G[Push/publish artifact]
    F -->|Không đạt| H[Fix hoặc exception có thời hạn]
    H --> C
    G --> I[Sign và lưu provenance]
    I --> J[Deploy theo digest]
    J --> K[Rescan định kỳ khi database thay đổi]
~~~

Các bước nên lưu:

- Commit/source revision.
- Dockerfile và build configuration.
- Image digest, tag và platform.
- Scanner name/version và database timestamp.
- SBOM và scan report.
- Policy threshold và exception đã được phê duyệt.
- Kết quả remediation và release.

Không chỉ quét một lần khi build. CVE mới có thể được công bố sau ngày image đã phát hành; cần quét lại registry hoặc inventory image đang triển khai theo lịch và khi có advisory quan trọng.

## 16. Xây dựng policy chặn phát hành

Policy scan cần xác định điều kiện chặn pipeline. Ví dụ:

| Điều kiện | Hành động gợi ý |
|---|---|
| Critical có exploit đã biết và image phơi lộ | Chặn release, ưu tiên remediation khẩn |
| Critical/High có fixed version | Chặn theo policy hoặc yêu cầu xử lý trước release |
| High chưa có bản vá | Đánh giá exposure, giảm thiểu và exception có thời hạn |
| Medium/Low | Ghi nhận, theo dõi và xử lý theo SLA |
| Finding nghi false positive | Yêu cầu bằng chứng và review exception |
| OS đã hết vòng đời | Nâng base image hoặc lập kế hoạch chuyển nền tảng |

Đây là mẫu để thiết kế policy, không phải ngưỡng áp dụng chung. Mức chặn cần xét loại workload, dữ liệu, exposure, SLO, khả năng vá và quy định tổ chức.

Exception cần có:

- Vulnerability/package cụ thể.
- Image digest hoặc release bị ảnh hưởng.
- Lý do chấp nhận tạm thời và bằng chứng.
- Biện pháp giảm thiểu.
- Người chịu trách nhiệm phê duyệt.
- Ngày hết hạn và điều kiện đóng exception.

Không dùng file ignore không thời hạn để làm sạch dashboard. Exception phải được xem xét lại khi có fixed version, exploit mới hoặc image được build lại.

## 17. Giới hạn khi đánh giá severity và exploitability

CVSS mô tả mức độ nghiêm trọng theo các thuộc tính kỹ thuật của lỗ hổng. Nó không luôn phản ánh exposure thực tế. Ví dụ:

- Một thư viện có CVSS cao nhưng chỉ được dùng ở build stage, không có trong runtime image.
- Một package High nằm trong API public có đường gọi tới chức năng bị ảnh hưởng.
- Một CVE có exploit công khai nhưng container không bật tính năng liên quan.
- Một lỗ hổng cần local access nhưng container chạy privileged hoặc mount host path nhạy cảm, làm điều kiện khai thác thay đổi.

Khi ưu tiên, kết hợp CVSS với KEV/EPSS, network exposure, privilege, package reachability, runtime configuration và dữ liệu mà workload xử lý.

Không tự khẳng định một package “không reachable” chỉ vì tìm kiếm mã nguồn không thấy tên package. Dependency có thể được load gián tiếp, plugin, reflection hoặc gọi từ binary khác. Reachability analysis cần công cụ và bằng chứng phù hợp với ecosystem.

## 18. Scanner không thay thế kiểm tra cấu hình và runtime

Image vulnerability scan không đánh giá đầy đủ:

- Container chạy root hay non-root.
- Có bật `privileged` hoặc capabilities quá rộng không.
- Root filesystem có read-only không.
- Docker socket hoặc host path nhạy cảm có bị mount không.
- Secret có bị đưa vào image hoặc environment không.
- Network policy và port publishing có phù hợp không.
- Runtime có đang dùng image digest đã scan không.
- Host kernel, runtime và orchestration layer có được vá không.

Nên kết hợp:

| Kiểm tra | Phạm vi |
|---|---|
| Image vulnerability scan | Package và dependency đã biết có CVE |
| SBOM | Thành phần phần mềm có trong artifact |
| Secret scan | Credential/token bị lộ trong source hoặc artifact |
| Misconfiguration scan | Dockerfile, Compose, Kubernetes và cấu hình liên quan |
| Malware/integrity scan | Dấu hiệu mã độc hoặc thay đổi không mong muốn theo khả năng công cụ |
| Runtime monitoring | Hành vi process, network, file và drift khi container chạy |
| Host/platform patching | Kernel, Docker Engine, containerd và hệ điều hành host |

## 19. Xử lý một finding từ đầu đến cuối

Giả sử scanner báo một CVE High trong package OpenSSL của image API:

1. Ghi lại image digest, platform, package name, installed version và advisory.
2. Kiểm tra package thuộc OS hay được ứng dụng bundle.
3. Đọc advisory của distro/vendor để xác định release đã được vá chưa.
4. Xem fixed version và khả năng tương thích của ứng dụng.
5. Cập nhật base image hoặc package trong Dockerfile.
6. Build lại image từ source đã kiểm soát.
7. Tạo SBOM và quét lại đúng digest/platform.
8. So sánh report trước/sau; xác nhận finding đã biến mất hoặc giải thích vì sao còn.
9. Chạy test chức năng và security checks khác.
10. Publish artifact theo digest, lưu report và provenance.

Nếu không có fixed version, ghi nhận exception, giảm exposure và theo dõi advisory. Không sửa package trực tiếp trong container production đang chạy vì thay đổi đó không được thể hiện trong image artifact và có thể biến mất ở lần recreate.

## 20. Các lệnh hỗ trợ điều tra image

Xem image và digest:

~~~bash
docker image inspect --format '{{.Id}} {{json .RepoDigests}}' payments-api:local
~~~

Xem lịch sử layer:

~~~bash
docker history --no-trunc payments-api:local
~~~

Kiểm tra OS metadata trong container nếu image có shell và package metadata:

~~~bash
docker run --rm --entrypoint sh payments-api:local -c 'cat /etc/os-release'
~~~

Image distroless hoặc scratch có thể không có shell và package manager. Khi đó, dùng scanner/SBOM tool đọc image trực tiếp hoặc kiểm tra metadata từ build pipeline; không kết luận image không có package chỉ vì không thể chạy `sh`.

Đối với image đã push, dùng digest thay vì tag mutable khi cần bằng chứng scan gắn với artifact chính xác:

~~~text
registry.example.com/team/api@sha256:<digest>
~~~

Tag có thể được trỏ sang digest khác sau lần scan. Nếu triển khai theo tag mà không xác minh digest, workload thực tế có thể không phải artifact đã được quét.

## 21. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Scanner báo không tìm thấy package database | Image tối giản hoặc không có metadata package manager | Dùng catalog từ binary/SBOM và xác minh thành phần thủ công |
| Hai scanner cho số CVE khác nhau | Database, advisory mapping hoặc package detection khác nhau | So sánh package/version/source và thời điểm DB |
| Package version cũ nhưng vendor nói đã vá | Backport hoặc revision riêng của distro | Đối chiếu advisory/changelog của vendor |
| Không có fixed version | Vendor chưa phát hành bản vá hoặc package EOL | Giảm exposure, thay nền tảng hoặc exception có hạn |
| Image tag scan ra platform khác mong muốn | Scanner chọn platform theo host hoặc tag/index | Xác định child manifest digest và quét từng platform |
| Scan sạch nhưng runtime vẫn bị khai thác | CVE chưa biết, lỗi logic, config hoặc runtime exposure | Kết hợp source, config, secret và runtime checks |
| Finding biến mất sau khi xóa package ở layer sau | Scanner chỉ catalog filesystem cuối hoặc không báo layer cũ | Kiểm tra layer/history và tránh để dữ liệu nhạy cảm trong layer |
| Scan report không tái hiện | Scanner/DB đã thay đổi hoặc image tag đã trỏ digest mới | Lưu scanner version, DB timestamp và image digest |

## 22. Checklist trước khi phát hành image

- [ ] Xác định image digest và tất cả platform được phát hành.
- [ ] Cập nhật vulnerability database và ghi thời điểm scan.
- [ ] Quét OS packages và application dependencies.
- [ ] Lưu SBOM và scan report.
- [ ] Đánh giá Critical/High theo exposure, exploitability và fixed version.
- [ ] Đối chiếu advisory của vendor khi nghi backport/false positive.
- [ ] Kiểm tra package không được nhận diện hoặc thành phần được bundle thủ công.
- [ ] Quét mọi child manifest/platform cần hỗ trợ.
- [ ] Xử lý finding có fixed version bằng rebuild image.
- [ ] Ghi exception có chủ sở hữu, lý do và ngày hết hạn cho finding chưa thể sửa.
- [ ] Kết hợp secret, misconfiguration và runtime checks.
- [ ] Triển khai đúng digest đã scan và ký/ghi provenance theo quy trình.
- [ ] Lập lịch rescan image đang dùng khi database/advisory thay đổi.

## 23. Ghi nhớ

- Image scanner nhận diện package/dependency và đối chiếu với cơ sở dữ liệu CVE/advisory.
- Kết quả phụ thuộc scanner, database, distro metadata, package detection và thời điểm quét.
- Backport của vendor có thể khiến so sánh version đơn giản tạo false positive.
- Binary không có metadata, dependency bundle hoặc platform không được quét có thể tạo false negative.
- Severity không đồng nghĩa với khả năng khai thác trong môi trường cụ thể; cần xét exposure, reachability, KEV/EPSS và fixed version.
- Scanner thường phân tích image artifact; source, build context, runtime và host cần các kiểm tra riêng.
- Multi-platform image có child manifest khác nhau; phải xác định và quét đúng từng platform.
- SBOM giúp biết thành phần nhưng không chứng minh image an toàn.
- Lưu report cùng image digest, scanner version và database timestamp để có thể truy vết.
- Rebuild image từ nguồn đã kiểm soát sau khi vá; không xem sửa container đang chạy là remediation bền vững.
- Rescan định kỳ vì advisory mới có thể xuất hiện sau khi image đã phát hành.

Quét image là một nguồn bằng chứng quan trọng trong chuỗi cung ứng phần mềm, nhưng kết quả chỉ phản ánh những thành phần scanner nhận diện được và dữ liệu có tại thời điểm kiểm tra. Khi gắn report với digest, đánh giá theo ngữ cảnh, xử lý ngoại lệ có thời hạn và kết hợp các lớp kiểm tra khác, nhóm vận hành có thể đưa ra quyết định phát hành dựa trên rủi ro thực tế hơn.
