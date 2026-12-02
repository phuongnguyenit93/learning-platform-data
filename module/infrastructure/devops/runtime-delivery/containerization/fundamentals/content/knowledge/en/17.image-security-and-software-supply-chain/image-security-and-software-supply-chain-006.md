# Phân loại mức độ ảnh hưởng theo gói, phiên bản và khả năng khai thác thực tế

Kết quả quét lỗ hổng image thường chứa nhiều finding với điểm CVSS, tên package và phiên bản bị ảnh hưởng. Nếu chỉ sắp xếp theo điểm CVSS hoặc số lượng finding, đội vận hành có thể bỏ sót lỗ hổng đang bị khai thác trên một dịch vụ công khai, đồng thời tốn thời gian xử lý một package không được đưa vào runtime hoặc đã được nhà phân phối backport bản vá. Muốn ưu tiên đúng, cần xác minh package và phiên bản, kiểm tra advisory của nguồn phát hành, đánh giá khả năng khai thác và đường tiếp cận trong ứng dụng, rồi cân nhắc mức độ quan trọng của workload cùng phương án khắc phục.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào cách đọc và phân loại finding bảo mật trong image theo package, phiên bản và khả năng khai thác thực tế để tạo thứ tự xử lý có căn cứ.

## 1. Vì sao không thể chỉ dựa vào điểm CVSS?

Scanner có thể báo hàng chục hoặc hàng trăm lỗ hổng trong một image. CVSS giúp mô tả mức độ nghiêm trọng kỹ thuật của một lỗ hổng theo các thuộc tính như vector tấn công, độ phức tạp, quyền cần có, tương tác người dùng và tác động đến tính bí mật, toàn vẹn, sẵn sàng.

Tuy nhiên, CVSS Base Score không trả lời đầy đủ các câu hỏi vận hành:

- Package bị ảnh hưởng có thực sự nằm trong image cuối cùng không?
- Phiên bản đang chạy có nằm trong dải bị ảnh hưởng theo advisory của đúng nhà phân phối không?
- Nhà phân phối đã backport bản vá nhưng vẫn giữ số phiên bản upstream cũ chưa?
- Thành phần dễ bị tấn công có được ứng dụng gọi tới không?
- Đường khai thác có thể được tiếp cận từ mạng hoặc từ dữ liệu không tin cậy không?
- Image được triển khai ở production, test hay chỉ dùng trong build?
- Container có quyền cao, host mount, secret hoặc dữ liệu quan trọng nào?
- Đã có exploit công khai, bằng chứng khai thác thực tế hoặc bản vá khả dụng chưa?

Một finding CVSS 9.8 trong thư viện chỉ dùng ở bước build và không có trong image runtime có thể ít cấp bách hơn một lỗ hổng CVSS thấp hơn nhưng đang bị khai thác, nằm trong dịch vụ Internet-facing và có đường gọi tới chức năng dễ tổn thương.

CVSS vẫn là đầu vào quan trọng. Nó cần được kết hợp với dữ liệu khai thác, ngữ cảnh triển khai và khả năng sửa chữa.

## 2. Phân biệt các khái niệm dùng để đánh giá

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Vulnerability severity | Lỗ hổng có thể gây hậu quả nghiêm trọng đến đâu theo mô hình kỹ thuật? | CVSS 9.8 |
| Exploit likelihood | Khả năng lỗ hổng bị khai thác ngoài thực tế cao đến đâu? | EPSS cao, exploit công khai |
| Known exploitation | Có bằng chứng lỗ hổng đang bị khai thác trong thực tế không? | Có trong CISA KEV |
| Applicability | Package và phiên bản trong image có thực sự bị ảnh hưởng không? | Phiên bản nằm trong dải vendor advisory |
| Reachability | Dữ liệu hoặc luồng thực thi có thể đi tới đoạn mã dễ tổn thương không? | Endpoint công khai gọi tới hàm bị lỗi |
| Exposure | Workload có thể bị tiếp cận từ đâu và qua những ranh giới nào? | API công khai, service nội bộ, job offline |
| Business impact | Nếu bị khai thác, tài sản và hoạt động nào bị ảnh hưởng? | Dữ liệu khách hàng, thanh toán, production |
| Remediation feasibility | Có bản vá hoặc biện pháp giảm thiểu khả thi không? | Bản image mới đã sửa package |

Không đồng nhất **severity** với **priority**. Severity mô tả mức nghiêm trọng của lỗ hổng; priority là thứ tự tổ chức cần xử lý dựa trên rủi ro đối với môi trường cụ thể.

## 3. Xác định đúng package trong image

Trước khi đánh giá lỗ hổng, phải xác định chính xác thành phần mà scanner phát hiện. Tên package có thể khác nhau giữa các hệ sinh thái:

- Debian/Ubuntu dùng package .deb, tên package và revision của nhà phân phối.
- Alpine dùng package apk, thường có hậu tố release riêng.
- Fedora/RHEL và các hệ RPM dùng epoch, version, release và architecture.
- Java dùng Maven coordinates hoặc Gradle module.
- Node.js dùng package name, version trong lockfile và dependency tree.
- Python dùng tên distribution và version theo metadata package.
- Go có module path và version, đôi khi được build tĩnh vào binary.

Không chỉ ghi tên hiển thị như openssl hoặc libxml2. Một finding nên được gắn với danh tính package đủ rõ để đối chiếu advisory:

- Tên package.
- Hệ sinh thái/package manager.
- Phiên bản được phát hiện.
- Phiên bản hoặc release của nhà phân phối.
- Architecture nếu advisory phân biệt theo kiến trúc.
- Nguồn package hoặc repository.
- Layer/image digest chứa package.
- PURL (Package URL) hoặc định danh tương đương nếu scanner cung cấp.

PURL giúp phân biệt các package cùng tên nhưng thuộc ecosystem khác nhau. Ví dụ package curl của hệ điều hành và package cùng tên trong registry ngôn ngữ không nhất thiết là cùng một thành phần.

## 4. Đọc dải phiên bản bị ảnh hưởng

Advisory thường mô tả phiên bản bị ảnh hưởng theo một hoặc nhiều điều kiện:

- Các phiên bản nhỏ hơn một bản phát hành đã sửa.
- Một dải phiên bản đóng/mở.
- Các nhánh được bảo trì riêng.
- Một phiên bản package của hệ điều hành cụ thể.
- Một tập kiến trúc hoặc biến thể package nhất định.

Ví dụ minh họa:

~~~text
Thành phần: lib-example
Upstream affected: 2.4.0 đến trước 2.4.7
Upstream fixed: 2.4.7
~~~

Nếu image có 2.4.5, phiên bản có thể nằm trong dải bị ảnh hưởng. Nếu image có 2.4.8, theo thông tin upstream này có thể đã được sửa. Nhưng kết luận cuối cùng vẫn cần kiểm tra advisory của nhà phân phối và cách họ đóng gói bản vá.

Không dùng phép so sánh chuỗi đơn giản để xác định phiên bản. So sánh phiên bản có thể có quy tắc riêng về epoch, prerelease, revision và release suffix. Hãy dùng package manager hoặc thư viện so sánh đúng hệ sinh thái.

## 5. Version upstream và version của nhà phân phối

Các bản phân phối Linux thường backport bản vá bảo mật vào nhánh package đang được duy trì mà không nhất thiết nâng lên phiên bản upstream mới nhất.

Ví dụ minh họa:

~~~text
Upstream version: 1.2.3
Vendor package:   1.2.3-4ubuntu0.5
Advisory:         bản vá CVE được backport trong revision 4ubuntu0.5
~~~

Scanner chỉ so sánh 1.2.3 với phiên bản upstream có thể báo lỗ hổng dù package của nhà phân phối đã có bản vá. Ngược lại, một số package có version trông mới nhưng vẫn mang patch set hoặc cấu hình bị ảnh hưởng.

Khi image dùng package của Debian, Ubuntu, Alpine, RHEL hoặc nhà phân phối khác:

1. Xác định đúng distribution và release.
2. Lấy đầy đủ version, release và epoch của package.
3. Đối chiếu security advisory chính thức của distribution.
4. Kiểm tra package revision chứa bản vá.
5. Ghi nhận nguồn xác minh và trạng thái finding.

Không tự đánh dấu false positive chỉ vì version upstream trông cũ. Cũng không kết luận package đã an toàn chỉ vì số version lớn hơn nếu advisory có ngoại lệ theo nhánh hoặc biến thể.

## 6. Kiểm tra package thực tế trong image

Có thể dùng package manager trong image hoặc công cụ phân tích image offline.

Với Debian/Ubuntu:

~~~bash
dpkg-query -W
~~~

Với Alpine:

~~~bash
apk info -v
~~~

Với RPM:

~~~bash
rpm -qa --qf '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n'
~~~

Các lệnh cần chạy trong môi trường có package database tương ứng. Image distroless hoặc image tối giản có thể không chứa shell và package manager; khi đó dùng scanner/SBOM generator phân tích filesystem và metadata của image.

Ví dụ tạo SBOM bằng Syft:

~~~bash
syft example/api:1.0 -o cyclonedx-json > sbom.cdx.json
~~~

Ví dụ quét vulnerability bằng Trivy:

~~~bash
trivy image --scanners vuln example/api:1.0
~~~

Hoặc dùng Grype:

~~~bash
grype example/api:1.0
~~~

Tên trường, độ bao phủ ecosystem và cách phát hiện phụ thuộc phiên bản công cụ và nguồn dữ liệu vulnerability database. SBOM là danh mục thành phần được nhận diện; nó không tự chứng minh package an toàn hoặc bị khai thác.

## 7. Đối chiếu scanner với advisory của nhà phát hành

Scanner kết hợp metadata package với cơ sở dữ liệu vulnerability. Kết quả có thể sai hoặc thiếu do:

- Không nhận diện chính xác distribution/release.
- Không hiểu revision hoặc backport.
- SBOM thiếu package được nhúng trong binary.
- Dependency được vendoring vào source hoặc binary.
- Package bị strip metadata.
- Database vulnerability chưa cập nhật hoặc advisory thay đổi.
- CPE/PURL mapping không chính xác.

Quy trình đối chiếu:

1. Lưu finding gốc gồm CVE/GHSA, package, version, image digest và scanner.
2. Mở advisory chính thức của upstream hoặc vendor.
3. Xác nhận dải affected/fixed và điều kiện áp dụng.
4. Kiểm tra bản vá có được backport hay không.
5. So sánh với SBOM và package metadata trong đúng image digest.
6. Ghi kết luận: affected, fixed, not affected, under investigation hoặc trạng thái tương đương của quy trình VEX.

Nếu chưa có đủ bằng chứng, để trạng thái chưa xác định và tiếp tục điều tra. Không đóng finding chỉ vì scanner không tái hiện được trong một lần chạy.

## 8. CVSS: mức nghiêm trọng kỹ thuật

CVSS (Common Vulnerability Scoring System) cung cấp điểm số và vector mô tả đặc tính của lỗ hổng. Trong các phiên bản CVSS phổ biến, điểm Base thường được chia thành các mức:

| CVSS Base Score | Mức severity |
|---:|---|
| 0.0 | None |
| 0.1–3.9 | Low |
| 4.0–6.9 | Medium |
| 7.0–8.9 | High |
| 9.0–10.0 | Critical |

Luôn ghi rõ phiên bản CVSS và vector đi kèm. Không trộn điểm CVSS v3.1 và v4.0 như thể chúng có cùng phương pháp tính. CVSS v4 có các nhóm metric và cách diễn giải khác so với v3.1.

CVSS Base mô tả đặc tính chung của lỗ hổng, không biết hệ thống của tổ chức có bật tính năng dễ tổn thương hay dữ liệu nào bị phơi lộ. Environmental và Threat metrics có thể giúp điều chỉnh đánh giá theo ngữ cảnh nếu tổ chức có đủ dữ liệu.

## 9. EPSS: xác suất khai thác trong thực tế

EPSS (Exploit Prediction Scoring System) ước tính xác suất một CVE sẽ bị khai thác trong thực tế trong khoảng thời gian dự báo tiếp theo, thường được diễn giải theo cửa sổ 30 ngày. Điểm EPSS là xác suất, không phải mức độ thiệt hại.

Ví dụ:

| EPSS | Cách diễn giải |
|---:|---|
| 0.02 | Mô hình ước tính xác suất thấp hơn so với CVE có điểm cao |
| 0.45 | Xác suất dự báo đáng chú ý, cần xem xét cùng exposure |
| 0.90 | Xác suất dự báo rất cao, nên điều tra và ưu tiên nhanh |

Các con số trên chỉ minh họa cách đọc xác suất, không phải ngưỡng xử lý phổ quát. Điểm EPSS thay đổi theo thời gian khi có thêm dữ liệu. Cần lưu ngày lấy điểm để có thể giải thích quyết định đã đưa ra.

EPSS cao không chứng minh workload cụ thể đang bị khai thác. EPSS thấp cũng không bảo đảm không có rủi ro, nhất là với lỗ hổng mới, ít dữ liệu hoặc exploit nhắm mục tiêu hẹp.

## 10. KEV và bằng chứng khai thác đã biết

CISA Known Exploited Vulnerabilities (KEV) catalog liệt kê các lỗ hổng có bằng chứng bị khai thác trong thực tế theo tiêu chí của CISA. Việc một CVE xuất hiện trong KEV là tín hiệu mạnh để tăng ưu tiên xử lý.

Khi kiểm tra KEV, ghi nhận:

- CVE có nằm trong catalog không.
- Ngày được thêm vào.
- Due date hoặc khuyến nghị xử lý nếu áp dụng cho tổ chức.
- Ghi chú về hành vi khai thác và biện pháp giảm thiểu.
- Hệ thống của tổ chức có package và điều kiện dễ tổn thương tương ứng không.

KEV không có nghĩa mọi instance của package đều có thể bị khai thác. Vẫn phải xác minh applicability, version, cấu hình và exposure. Nhưng một CVE có bằng chứng khai thác thực tế thường cần được ưu tiên cao hơn finding chưa có tín hiệu khai thác tương tự.

## 11. Exploit công khai và mức trưởng thành của exploit

Ngoài EPSS và KEV, có thể đánh giá trạng thái exploit:

- Chưa có exploit công khai được biết đến.
- Có mô tả kỹ thuật hoặc proof of concept (PoC).
- PoC có thể chạy trong điều kiện giới hạn.
- Exploit đã được tích hợp vào công cụ phổ biến.
- Có báo cáo khai thác ngoài thực tế hoặc chiến dịch tấn công.
- Có dấu hiệu khai thác nhắm vào tổ chức/ngành cụ thể.

Không phải PoC nào cũng hoạt động trên mọi phiên bản, kiến trúc hoặc cấu hình. Một PoC có thể cần quyền local, điều kiện race hiếm gặp hoặc một module không được bật. Cần ghi rõ điều kiện exploit thay vì chỉ gắn nhãn exploit available.

Không tải và chạy exploit không tin cậy trực tiếp trên production để xác minh. Ưu tiên advisory, sandbox và môi trường kiểm thử được cô lập.

## 12. Applicability: package có thực sự bị ảnh hưởng?

Một finding chỉ đáng xử lý như lỗ hổng đang tồn tại nếu thành phần trong artifact thực sự nằm trong điều kiện bị ảnh hưởng.

Kiểm tra:

1. Package có trong image digest đang triển khai không?
2. Package có đúng ecosystem và nguồn phát hành không?
3. Version/release có nằm trong affected range không?
4. Advisory có áp dụng cho distribution và architecture đó không?
5. Package có được vendor backport bản vá không?
6. Lỗ hổng có phụ thuộc compile option, module hoặc feature flag không?
7. Finding có thuộc build stage đã bị loại khỏi final image không?

Ví dụ, multi-stage build có thể dùng compiler và package build tools trong stage đầu nhưng chỉ copy binary sang runtime image. Finding trong stage build cần được phân loại theo artifact và policy của tổ chức; không nên trình bày như package đang chạy trong production nếu package đó không có trong final image.

Tuy vậy, build environment vẫn có rủi ro riêng: toolchain bị xâm nhập có thể tạo artifact độc hại. Phải phân biệt rủi ro runtime image với rủi ro build pipeline, không bỏ qua hoàn toàn stage build.

## 13. Reachability: mã dễ tổn thương có thể được gọi không?

Reachability analysis tìm hiểu liệu ứng dụng có đường thực thi tới package, function hoặc đoạn mã dễ tổn thương hay không.

Ví dụ:

- Một thư viện parser có lỗ hổng nhưng ứng dụng không gọi parser đó.
- Một dependency được cài nhưng chỉ dùng trong test.
- Một module plugin được đóng gói nhưng không được kích hoạt.
- Một endpoint công khai nhận file do người dùng tải lên và chuyển dữ liệu tới parser dễ tổn thương.

Các trường hợp cuối có đường tiếp cận rõ hơn và thường cần ưu tiên cao.

Reachability có thể được đánh giá ở nhiều mức:

| Mức | Bằng chứng |
|---|---|
| Package presence | Package xuất hiện trong SBOM hoặc filesystem |
| Dependency path | Package nằm trong dependency tree của ứng dụng |
| Code path | Hàm hoặc module dễ tổn thương có thể được gọi |
| Input reachability | Dữ liệu không tin cậy có thể đi tới đoạn mã đó |
| Runtime observation | Telemetry hoặc trace ghi nhận luồng thực thi liên quan |

Không có call path được phát hiện không đồng nghĩa chắc chắn không thể khai thác. Reflection, dynamic loading, plugin, native library, code generation và cấu hình runtime có thể khiến phân tích tĩnh bỏ sót đường gọi.

## 14. Exposure: kẻ tấn công có thể tiếp cận workload không?

Reachability trong code cần kết hợp với exposure của dịch vụ:

- Internet-facing: endpoint có thể được truy cập trực tiếp từ Internet.
- Internal network: chỉ có thể tiếp cận từ mạng nội bộ hoặc service được phép.
- Restricted management plane: chỉ quản trị viên hoặc hệ thống quản trị được truy cập.
- Offline batch: không nhận request mạng trực tiếp nhưng có thể xử lý file hoặc message không tin cậy.
- Build-only: thành phần chỉ xuất hiện trong build environment.

Một workload offline vẫn có thể có rủi ro nếu xử lý archive, file upload, artifact hoặc message từ nguồn không tin cậy. Không gắn nhãn không thể khai thác chỉ vì không mở port.

Kiểm tra:

- Port và interface được publish.
- Ingress, gateway, reverse proxy và firewall.
- Network policy hoặc segmentation.
- Nguồn dữ liệu đầu vào.
- Service-to-service authorization.
- Quyền truy cập vào metadata service hoặc control plane.

## 15. Impact: nếu khai thác thành công thì điều gì xảy ra?

Đánh giá tác động cần xem xét cả kỹ thuật lẫn nghiệp vụ:

- **Confidentiality:** lộ secret, dữ liệu khách hàng, token hoặc thông tin nội bộ.
- **Integrity:** sửa dữ liệu, artifact, cấu hình hoặc kết quả xử lý.
- **Availability:** dừng service, làm cạn tài nguyên hoặc gây lỗi dây chuyền.
- **Privilege escalation:** tăng quyền trong container, sang host hoặc sang workload khác.
- **Lateral movement:** dùng service bị xâm nhập làm điểm pivot tới hệ thống khác.
- **Supply-chain impact:** chèn mã độc vào image, dependency hoặc artifact phát hành.

Mức tác động phụ thuộc quyền của container và tài nguyên được gắn:

- Container chạy non-root, read-only và không có host mount có phạm vi tác động khác container privileged.
- Container có Docker socket, host path ghi được hoặc secret production có thể mở rộng hậu quả.
- Workload xử lý dữ liệu nhạy cảm có thể cần ưu tiên cao dù chỉ phục vụ nội bộ.

## 16. Context của image và container đang triển khai

Một finding cần gắn với đúng artifact:

- Image name và tag.
- Image digest bất biến.
- Registry/repository.
- Build timestamp và source revision.
- Base image và digest của base image.
- SBOM của đúng digest.
- Environment triển khai và workload sử dụng image.
- Số lượng instance/replica đang chạy.

Tag như latest hoặc 1.0 có thể được di chuyển sang digest khác. Kết quả scan theo tag hôm qua có thể không mô tả image đang chạy hôm nay. Dùng digest để đối chiếu artifact đã scan với artifact được deploy.

Nếu một image digest được triển khai ở nhiều môi trường, một bản vá có thể cần cập nhật nhiều workload. Ghi nhận tất cả deployment đang sử dụng digest đó trước khi đóng finding.

## 17. Kết hợp tín hiệu để xác định priority

Không có một công thức số duy nhất phù hợp với mọi tổ chức. Có thể dùng ma trận định tính:

| Tín hiệu | Tác động tới ưu tiên |
|---|---|
| CVSS Critical/High | Tăng mức nghiêm trọng nền |
| Có trong KEV hoặc bằng chứng khai thác thực tế | Tăng mạnh mức khẩn cấp |
| EPSS cao hoặc exploit trưởng thành | Tăng khả năng bị khai thác |
| Package/version được xác nhận affected | Xác nhận finding áp dụng |
| Input không tin cậy tới code path dễ tổn thương | Tăng khả năng khai thác |
| Service Internet-facing | Tăng exposure |
| Container có privileged, host mount hoặc secret quan trọng | Tăng impact |
| Workload production hoặc dữ liệu trọng yếu | Tăng business impact |
| Không có bản vá và có biện pháp giảm thiểu | Có thể cần containment ngay |
| Package đã được vendor backport hoặc không affected | Giảm/đóng finding nếu có bằng chứng |
| Package chỉ có trong build stage không được đưa vào runtime | Điều chỉnh phạm vi và chủ sở hữu xử lý |

Thứ tự xử lý phải có lý do giải thích được. Một ví dụ rubric:

1. **Khẩn cấp:** lỗ hổng được xác nhận affected, đang bị khai thác hoặc có exploit đáng tin cậy, đường tiếp cận thực tế và tác động lớn.
2. **Cao:** lỗ hổng nghiêm trọng, package affected, workload production có exposure hoặc dữ liệu quan trọng, dù chưa có bằng chứng khai thác thực tế.
3. **Trung bình:** lỗ hổng có điều kiện khai thác hạn chế, exposure thấp hơn hoặc có kiểm soát bù trừ hiệu quả.
4. **Thấp/theo dõi:** package không reachable theo bằng chứng hiện có, chỉ nằm trong build/test, hoặc tác động hạn chế; vẫn cần theo dõi thay đổi cấu hình và advisory.
5. **Không áp dụng/đã khắc phục:** có bằng chứng package không affected, đã backport bản vá hoặc artifact được cập nhật; lưu căn cứ và thời điểm xác minh.

Rubric cần được điều chỉnh theo SLA, ngành, yêu cầu tuân thủ và khả năng chấp nhận rủi ro của tổ chức.

## 18. Ví dụ so sánh hai finding

Giả sử có hai finding:

| Thuộc tính | Finding A | Finding B |
|---|---|---|
| CVSS | 9.8 Critical | 8.1 High |
| EPSS | 0.03 | 0.82 |
| KEV | Không | Có |
| Package | Thư viện build tool | Parser của API runtime |
| Version | Có thể affected, cần xác minh vendor | Đã xác nhận affected |
| Reachability | Không thấy trong final runtime image | Endpoint nhận file gọi tới parser |
| Exposure | Build environment hạn chế | API Internet-facing |
| Tác động | Phụ thuộc khả năng xâm nhập build pipeline | Có thể đọc/ghi dữ liệu production |

Finding A có CVSS cao hơn nhưng có thể không nằm trong image runtime đang triển khai. Finding B có CVSS thấp hơn nhưng có bằng chứng khai thác, package affected, code path reachable và endpoint công khai. B thường cần xử lý trước.

Điều đó không có nghĩa bỏ qua Finding A. Nếu build pipeline có quyền ký và phát hành image, lỗ hổng build tool vẫn có thể gây ảnh hưởng chuỗi cung ứng. Cần phân loại riêng build và runtime.

## 19. Ví dụ backport và false positive

Giả sử scanner báo:

~~~text
CVE-20XX-12345
Package: libfoo
Detected version: 2.1.4-3vendor2
Scanner conclusion: affected
~~~

Advisory của vendor cho biết bản vá đã được backport trong revision 2.1.4-3vendor2. Nếu image thực sự dùng đúng package build đó và advisory áp dụng cho distribution/release tương ứng, finding có thể được đánh dấu not affected hoặc fixed theo quy trình VEX nội bộ.

Các bước xác minh:

1. Xác định distribution và release từ image.
2. Xác nhận package name, architecture và version đầy đủ.
3. Tra advisory chính thức.
4. Xác nhận revision chứa bản vá.
5. Kiểm tra SBOM hoặc package database của đúng image digest.
6. Lưu liên kết advisory, ngày xác minh và người xác nhận.

Không dùng kết quả xác minh của một distribution để đóng finding cho distribution khác chỉ vì cùng tên package và upstream version.

## 20. VEX và trạng thái ảnh hưởng

VEX (Vulnerability Exploitability eXchange) cung cấp cách diễn đạt có cấu trúc về trạng thái ảnh hưởng của một sản phẩm đối với vulnerability.

Các trạng thái thường gặp:

- **Affected:** sản phẩm/package bị ảnh hưởng.
- **Not affected:** có bằng chứng sản phẩm không bị ảnh hưởng.
- **Fixed:** sản phẩm đã có bản sửa.
- **Under investigation:** chưa đủ dữ liệu để kết luận.

Lý do bổ sung có thể mô tả:

- Vulnerable code không được gọi.
- Thành phần dễ tổn thương không được build hoặc không có trong artifact.
- Cấu hình không bật chức năng bị ảnh hưởng.
- Bản vá đã được backport.
- Có biện pháp giảm thiểu làm đường khai thác không khả thi trong phạm vi đã xác định.

VEX không nên được dùng như nhãn miễn trừ chung. Mỗi kết luận cần có phạm vi sản phẩm, version/digest, CVE, lý do, nguồn bằng chứng và thời điểm xem xét. Khi image hoặc cấu hình thay đổi, kết luận có thể cần đánh giá lại.

## 21. Đánh giá khả năng khắc phục

Priority không chỉ phụ thuộc mức rủi ro mà còn cần xác định hành động khả thi:

- Đã có package version đã sửa trong repository chưa?
- Base image có bản vá mới không?
- Có cần nâng major version hoặc thay thư viện?
- Bản vá có thay đổi API/ABI hoặc hành vi ứng dụng không?
- Có thể rebuild image ngay hay phụ thuộc release window?
- Có thể vô hiệu hóa feature dễ tổn thương tạm thời không?
- Có thể chặn endpoint, giới hạn input hoặc giảm quyền để containment không?
- Có cần rollback nếu bản vá gây lỗi?

Nếu chưa có bản vá, tạo biện pháp giảm thiểu có chủ sở hữu và thời hạn xem xét. Không coi workaround là trạng thái fixed. Khi vendor phát hành bản vá, cần cập nhật image, triển khai và xác minh digest mới.

## 22. Quy trình phân loại finding từ scanner

Một quy trình có thể thực hiện như sau:

1. Quét đúng image digest đã build hoặc chuẩn bị deploy.
2. Xuất SBOM và danh sách finding.
3. Chuẩn hóa package identity, ecosystem, version, release và CVE.
4. Loại trùng finding theo package/CVE/artifact nhưng giữ quan hệ tới các image đang dùng.
5. Đối chiếu affected range và vendor advisory.
6. Kiểm tra backport, patch status và điều kiện cấu hình.
7. Tra CVSS, EPSS, KEV và trạng thái exploit.
8. Đánh giá reachability, exposure, privilege và business impact.
9. Xác định bản vá hoặc mitigation.
10. Gán priority, owner, SLA và bằng chứng.
11. Rebuild image, scan lại và kiểm tra digest mới.
12. Theo dõi các deployment đã chuyển sang digest đã sửa.

Không chỉ scan tag phát triển. Phải scan artifact đúng với image digest được đưa vào registry và triển khai.

## 23. Ví dụ ghi nhận finding có thể kiểm toán

Một bản ghi hữu ích nên có:

| Trường | Giá trị ví dụ |
|---|---|
| CVE | CVE-20XX-12345 |
| Package | pkg:deb/debian/libfoo@2.1.4-3 |
| Image | registry.example/app/api@sha256:... |
| CVSS | 8.1 High, CVSS version và vector |
| EPSS | Điểm cùng ngày lấy dữ liệu |
| KEV | Có/không, ngày kiểm tra |
| Applicability | Affected / fixed / not affected / under investigation |
| Reachability | Endpoint hoặc call path liên quan |
| Exposure | Public / internal / restricted / offline |
| Impact | Dữ liệu, service và quyền có thể bị ảnh hưởng |
| Remediation | Package version hoặc base image đã sửa |
| Priority | Khẩn cấp / cao / trung bình / thấp |
| Owner | Nhóm chịu trách nhiệm |
| SLA | Hạn xử lý theo policy |
| Evidence | Vendor advisory, SBOM, scan report, VEX và ngày xác minh |

Không lưu dữ liệu giả định như kết quả xác minh thật. Ví dụ trên chỉ minh họa cấu trúc bản ghi; digest, CVE và điểm số cần lấy từ finding thực tế.

## 24. Thiết lập SLA theo priority

SLA nên được tổ chức định nghĩa theo khả năng xử lý và mức chấp nhận rủi ro. Ví dụ minh họa:

| Priority | Mốc phản hồi | Mục tiêu xử lý minh họa |
|---|---:|---:|
| Khẩn cấp | Trong vài giờ | Mitigate/patch trong 24–72 giờ |
| Cao | Trong 1 ngày làm việc | Trong 7 ngày |
| Trung bình | Trong 5 ngày làm việc | Trong 30 ngày |
| Thấp | Theo lịch review | Trong 90 ngày hoặc chu kỳ bảo trì |

Các mốc này không phải chuẩn bắt buộc chung. Tổ chức phải điều chỉnh theo yêu cầu pháp lý, SLA khách hàng, chính sách bảo mật, năng lực release và mức độ phơi lộ.

Lỗ hổng có bằng chứng khai thác thực tế hoặc nằm trong KEV có thể cần thời hạn riêng, kể cả khi điểm CVSS không ở mức Critical.

## 25. Từ finding tới bản image đã sửa

Khi package cần nâng cấp:

1. Sửa base image hoặc dependency manifest/lockfile.
2. Rebuild image từ nguồn tin cậy.
3. Tạo SBOM mới.
4. Quét lại đúng digest mới.
5. Xác nhận CVE đã hết hoặc trạng thái đã thay đổi có căn cứ.
6. Kiểm thử chức năng và compatibility.
7. Ký/attest artifact theo quy trình của tổ chức nếu có.
8. Triển khai digest mới.
9. Xác nhận workload production đã chạy digest đã sửa.
10. Đóng finding với bằng chứng build, scan và deployment.

Không đóng finding chỉ vì một tag đã được cập nhật. Tag có thể trỏ tới image mới trong registry trong khi container đang chạy vẫn dùng digest cũ.

## 26. Lỗi thường gặp khi phân loại mức độ ảnh hưởng

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Sắp xếp chỉ theo CVSS | Bỏ qua khai thác thực tế và exposure | Kết hợp EPSS, KEV, reachability và impact |
| So sánh version như chuỗi | Kết luận sai affected/fixed | Dùng version semantics của ecosystem/vendor |
| Bỏ qua backport | Gắn nhãn vulnerable cho package đã sửa | Tra advisory của đúng distribution/release |
| Tin tuyệt đối vào scanner | False positive hoặc false negative không được phát hiện | Đối chiếu SBOM, advisory và package metadata |
| Coi package presence là reachable | Ưu tiên sai các dependency không được dùng | Phân tích dependency và call path |
| Coi không reachable là an toàn tuyệt đối | Bỏ sót dynamic loading hoặc input path | Ghi giới hạn bằng chứng và đánh giá lại khi thay đổi |
| Bỏ qua build stage | Không quản lý rủi ro toolchain/build pipeline | Phân loại riêng build và runtime artifact |
| Quét tag thay vì digest | Scan report không khớp image đang chạy | Gắn finding với digest bất biến |
| Đóng finding khi rebuild local | Production có thể vẫn chạy digest cũ | Theo dõi deployment và xác minh runtime digest |
| Dùng mitigation như bản vá | Rủi ro bị hiểu nhầm là đã fixed | Ghi trạng thái mitigation riêng và ngày review |

## 27. Checklist phân loại và ưu tiên

Trước khi đóng hoặc gán priority cho finding, xác nhận:

- Đã xác định image digest và môi trường triển khai.
- Đã nhận diện package, ecosystem, version, release và architecture.
- Đã đối chiếu affected range của advisory phù hợp.
- Đã kiểm tra vendor backport và package revision.
- Đã xác nhận package có trong final image hay chỉ có trong build stage.
- Đã ghi CVSS version, score và vector.
- Đã kiểm tra EPSS cùng ngày lấy dữ liệu.
- Đã kiểm tra KEV và exploit availability.
- Đã đánh giá code reachability và nguồn input không tin cậy.
- Đã đánh giá exposure, privilege, secret và tài sản bị ảnh hưởng.
- Đã xác định fixed version hoặc mitigation.
- Đã gán owner, priority, SLA và bằng chứng.
- Đã rebuild, scan lại và xác minh deployment dùng digest mới khi khắc phục.
- Mọi kết luận not affected/false positive có lý do và nguồn xác minh.

## Kết luận

Phân loại mức độ ảnh hưởng của lỗ hổng image cần bắt đầu từ danh tính package và phiên bản chính xác, sau đó đối chiếu advisory của đúng nhà phân phối để nhận biết affected range và backport. CVSS mô tả severity kỹ thuật; EPSS, KEV và trạng thái exploit cung cấp tín hiệu về khả năng khai thác; reachability, exposure, quyền container và business impact cho biết rủi ro trong môi trường đang chạy. Gắn finding với image digest, SBOM, bằng chứng, owner và SLA giúp đội vận hành ưu tiên có thể giải thích, sửa đúng artifact và xác nhận workload production đã dùng bản đã khắc phục.
