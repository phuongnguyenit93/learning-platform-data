# Phân tích thành phần phụ thuộc (SCA) và dữ liệu lỗ hổng

Trong module `DEVSECOPS_PIPELINE_SECURITY`, Software Composition Analysis (SCA) giúp pipeline nhận diện thư viện, package, framework và thành phần hệ điều hành được sử dụng trong phần mềm, sau đó đối chiếu chúng với dữ liệu lỗ hổng đã biết. SCA hỗ trợ phát hiện dependency có phiên bản bị ảnh hưởng, ưu tiên nâng cấp và tạo security gate trước khi artifact được ký, publish hoặc deploy. Tuy nhiên, kết quả SCA chỉ đáng tin khi pipeline phân tích đúng dependency, nhận diện đúng package, sử dụng dữ liệu lỗ hổng đủ mới và hiểu rõ phạm vi mà công cụ đã kiểm tra.

Một cảnh báo CVE không tự chứng minh ứng dụng có thể bị khai thác; ngược lại, không có cảnh báo cũng không chứng minh dependency an toàn. Kết quả cần được đánh giá theo package identity, phiên bản thực tế, nguồn advisory, mức độ nghiêm trọng, khả năng package được sử dụng, đường đi đến chức năng dễ bị ảnh hưởng và môi trường triển khai. Vì vậy, SCA nên kết hợp lockfile, SBOM, dữ liệu vulnerability, phân tích reachability, kiểm tra container/OS package và quy trình xử lý ngoại lệ có kiểm toán.

## 1. SCA giải quyết vấn đề nào?

Ứng dụng hiện đại thường phụ thuộc vào hàng trăm hoặc hàng nghìn package trực tiếp và bắc cầu. Nhóm phát triển không thể chỉ dựa vào trí nhớ hoặc review thủ công để biết mọi dependency có advisory mới hay không. SCA tự động thu thập thành phần, chuẩn hóa định danh và đối chiếu với nguồn dữ liệu lỗ hổng.

Một quy trình SCA thường thực hiện các công việc:

- Phát hiện package từ manifest, lockfile, source tree, binary, filesystem hoặc container image.
- Xác định tên, phiên bản, hệ sinh thái, namespace, PURL/CPE và quan hệ dependency.
- Đối chiếu package với CVE, GHSA, OSV và advisory từ nhà cung cấp hoặc bản phân phối.
- Xác định dải phiên bản bị ảnh hưởng, phiên bản đã sửa và trạng thái advisory.
- Phân loại theo CVSS, EPSS, tình trạng khai thác đã biết và mức độ phơi nhiễm của ứng dụng.
- Hỗ trợ xác định dependency có thực sự được sử dụng hoặc có thể tiếp cận từ luồng dữ liệu hay không.
- Tạo report, SBOM, policy result và bằng chứng gắn với commit/build/artifact.
- Theo dõi thay đổi dữ liệu lỗ hổng để đánh giá lại artifact đã build hoặc đang triển khai.

SCA không thay thế kiểm tra mã nguồn, kiểm thử bảo mật, xác minh nguồn gói, malware analysis hoặc threat modeling. Một package có thể không có CVE nhưng vẫn chứa mã độc; một package có CVE có thể không bị ảnh hưởng trong cấu hình cụ thể. Nhóm cần kết hợp kết quả với ngữ cảnh ứng dụng và bằng chứng khác.

## 2. Phân tích manifest, lockfile và artifact thực tế

Chất lượng SCA phụ thuộc vào đầu vào. Manifest cho biết dependency được khai báo; lockfile thường ghi lại phiên bản đã phân giải; artifact cuối cùng cho biết những gì thực sự được đóng gói. Ba nguồn này có mục đích khác nhau.

| Đầu vào | Thông tin hữu ích | Điểm mù thường gặp |
|---|---|---|
| Manifest | Dependency trực tiếp, version range, optional feature | Không luôn xác định phiên bản cuối cùng hoặc dependency bắc cầu |
| Lockfile | Phiên bản đã phân giải, nguồn tải, checksum/integrity trong một số hệ sinh thái | Có thể lỗi thời, không được dùng trong build hoặc không bao phủ package tải động |
| Source tree | Manifest, package vendored, file dependency và script cài đặt | Có thể bỏ sót dependency chỉ xuất hiện sau build hoặc trong base image |
| Binary/filesystem | Library và package có mặt trong đầu ra | Nhận diện khó với static linking, stripped symbols hoặc định dạng riêng |
| Container image | Package hệ điều hành, thư viện và file trong image | Có thể bỏ sót dependency tải lúc runtime hoặc mount khi deploy |
| Build telemetry | Dependency được công cụ thực sự tải hoặc sử dụng | Phụ thuộc khả năng instrument và có thể bỏ sót đường tải ngoài luồng |

Với ứng dụng dùng lockfile, nên quét lockfile đã được commit và xác nhận pipeline thực sự cài đặt theo lockfile đó. Ví dụ, nếu build chạy chế độ cài đặt không cập nhật lockfile thì kết quả phân tích từ lockfile có giá trị cao hơn việc chỉ đọc version range trong manifest. Nếu pipeline bỏ qua lockfile hoặc cài dependency từ một nguồn khác, SCA có thể mô tả một dependency tree khác với artifact thực tế.

Một quy trình đầy đủ thường quét cả dependency source/lockfile lẫn artifact cuối cùng. So sánh hai kết quả để phát hiện package được thêm, bỏ hoặc thay đổi trong quá trình build. Với container, quét image theo digest sau khi build giúp phát hiện package OS và layer thực tế được phát hành.

## 3. Nhận diện package chính xác trước khi đối chiếu lỗ hổng

Tên package đơn lẻ thường không đủ để nhận diện một dependency. Nhiều hệ sinh thái có namespace, group, scope hoặc cách đặt version riêng. Cùng một tên có thể tồn tại ở registry khác nhau hoặc thuộc nhà cung cấp khác nhau.

Các thuộc tính nên dùng để nhận diện:

- Hệ sinh thái/package type: npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, distro package hoặc OCI image.
- Namespace, scope, group hoặc tổ chức phát hành.
- Tên package chính xác.
- Phiên bản đã phân giải, bao gồm epoch, revision hoặc build metadata nếu hệ sinh thái sử dụng.
- PURL (Package URL) hoặc định danh chuẩn tương đương.
- CPE khi nguồn advisory sử dụng CPE để mô tả sản phẩm.
- Nguồn registry, supplier và digest/checksum nếu có.

Ví dụ, `log4j-core` trong Maven cần được phân biệt theo group `org.apache.logging.log4j`; một package npm có scope `@acme` cần được phân biệt với package cùng tên ở scope khác. Với package hệ điều hành, version có thể chứa epoch hoặc bản vá do nhà phân phối backport. So sánh chuỗi version đơn giản có thể tạo false positive hoặc false negative.

Không nên tự ghép package chỉ theo tên gần giống. Nếu scanner không nhận diện chắc chắn, đưa kết quả vào trạng thái cần review thay vì tự động gán một CVE. Lưu package URL, ecosystem, namespace, version và source để người xử lý có thể xác minh.

## 4. Hiểu các nguồn dữ liệu lỗ hổng

SCA thường tổng hợp nhiều nguồn dữ liệu. Mỗi nguồn có phạm vi, cách mô tả affected range, thời gian cập nhật và chất lượng khác nhau.

| Nguồn | Vai trò | Lưu ý khi dùng |
|---|---|---|
| CVE | Định danh lỗ hổng công khai và liên kết hồ sơ liên quan | Bản ghi có thể được cập nhật, tranh luận hoặc thiếu chi tiết affected package |
| NVD | Bổ sung phân tích, CPE và dữ liệu đánh giá cho nhiều CVE | Có thể có độ trễ hoặc thiếu ánh xạ chính xác cho hệ sinh thái package |
| GitHub Security Advisories (GHSA) | Advisory cho package và hệ sinh thái được hỗ trợ | Kiểm tra package ecosystem, affected range và patched version |
| OSV | Cơ sở dữ liệu advisory theo hệ sinh thái và version range/commit | Kiểm tra package identity và dải phiên bản cụ thể |
| CISA KEV | Danh mục lỗ hổng có bằng chứng bị khai thác thực tế | Là tín hiệu ưu tiên cao, không phải danh sách đầy đủ mọi lỗ hổng đang bị khai thác |
| EPSS | Ước lượng xác suất khai thác trong một khoảng thời gian theo mô hình | Là xác suất thống kê, không phải xác nhận một hệ thống cụ thể đang bị tấn công |
| Advisory của vendor/distro | Thông tin về package do nhà cung cấp hoặc bản phân phối duy trì | Có thể phản ánh backport, cấu hình và trạng thái hỗ trợ riêng |

Một scanner có thể kết hợp dữ liệu từ nhiều nguồn và chuẩn hóa thành một finding. Cần biết công cụ sử dụng database nào, lần cập nhật gần nhất và cách xử lý advisory trùng lặp hoặc mâu thuẫn. Không giả định hai scanner có kết quả giống nhau chỉ vì chúng dùng cùng một CVE identifier.

## 5. Đọc CVE và affected version range

CVE identifier là mã tham chiếu, không phải mô tả đầy đủ về điều kiện bị ảnh hưởng. Khi nhận một finding, hãy kiểm tra advisory gốc và dải phiên bản áp dụng.

Thông tin cần xem:

- Package ecosystem và định danh package có khớp không?
- Các phiên bản bị ảnh hưởng là dải nào, có bao gồm version đang dùng không?
- Phiên bản sửa lỗi đầu tiên hoặc phiên bản được vendor khuyến nghị là gì?
- Có phiên bản bị ảnh hưởng chỉ trong một tính năng, module hoặc cấu hình cụ thể không?
- Advisory có bị sửa, rút lại, thay đổi mức độ hoặc thay đổi affected range không?
- Nhà phân phối có backport bản vá mà không đổi version upstream theo cách scanner mong đợi không?
- Có workaround hoặc biện pháp giảm thiểu nào được vendor xác nhận không?

Không chỉ so sánh version dạng số. Một số hệ sinh thái dùng version range, prerelease, epoch, revision hoặc quy tắc so sánh riêng. Package distro có thể giữ version upstream cũ nhưng đã backport bản vá; nếu scanner không hiểu vendor release metadata, nó có thể báo finding không chính xác. Ngược lại, version string cao hơn không tự động chứng minh đã có bản vá nếu package được fork hoặc build từ source khác.

Khi có nghi ngờ, kiểm tra advisory của nhà cung cấp package hoặc bản phân phối, changelog, package release metadata và commit vá. Ghi rõ nguồn xác minh trong ticket hoặc exception record.

## 6. Không dùng một điểm số duy nhất để quyết định ưu tiên

CVSS mô tả mức độ nghiêm trọng kỹ thuật của lỗ hổng theo các yếu tố như vector khai thác, độ phức tạp, yêu cầu đặc quyền và tác động. CVSS hữu ích để phân loại nhưng không phản ánh đầy đủ xác suất bị khai thác hoặc mức phơi nhiễm của hệ thống cụ thể.

EPSS ước lượng xác suất một CVE bị khai thác trong thực tế trong khoảng thời gian dự báo của mô hình. CISA KEV cho biết lỗ hổng đã có bằng chứng bị khai thác và được đưa vào danh mục. Các tín hiệu này bổ sung cho CVSS, nhưng cần kết hợp với bối cảnh triển khai.

| Tín hiệu | Trả lời câu hỏi | Không trả lời được |
|---|---|---|
| CVSS | Mức độ nghiêm trọng kỹ thuật theo mô hình đánh giá là bao nhiêu? | Hệ thống cụ thể có đang bị khai thác không? |
| EPSS | Khả năng khai thác được mô hình ước lượng cao hay thấp? | Package có thực sự reachable trong ứng dụng này không? |
| CISA KEV | Có bằng chứng khai thác thực tế được ghi nhận không? | Mọi hệ thống dùng package đều bị ảnh hưởng như nhau? |
| Exposure | Thành phần có nằm trên đường truy cập từ mạng/user không? | Lỗ hổng chắc chắn khai thác được? |
| Reachability | Code path dễ bị ảnh hưởng có thể được gọi trong ứng dụng không? | Không còn rủi ro ở các cấu hình hoặc luồng khác? |
| Business impact | Nếu bị khai thác, dịch vụ/dữ liệu nào chịu ảnh hưởng? | Xác suất kỹ thuật của việc khai thác? |

Một finding CVSS cao ở package không được đóng gói hoặc không có mặt trong runtime có thể cần xử lý khác với một finding CVSS thấp hơn nhưng đang bị khai thác trên endpoint public. Không bỏ qua CVSS; hãy dùng nó cùng EPSS, KEV, reachability, exposure, asset criticality và thời hạn khắc phục.

## 7. Đánh giá reachability và khả năng khai thác trong ứng dụng

Reachability analysis cố gắng xác định liệu code bị ảnh hưởng có thể được gọi trong ứng dụng hoặc có thể tiếp cận qua một đường dữ liệu thực tế hay không. Điều này giúp giảm cảnh báo không liên quan, nhưng kết quả phụ thuộc ngôn ngữ, framework, build mode, runtime và chất lượng call graph.

Các câu hỏi cần kiểm tra:

- Package có thực sự được đóng gói hoặc tải trong runtime không?
- Module/vulnerable function có được gọi trực tiếp hoặc gián tiếp không?
- Input do người dùng hoặc hệ thống bên ngoài kiểm soát có thể đến code path đó không?
- Chức năng bị ảnh hưởng có được bật trong cấu hình triển khai không?
- Có guard, validation hoặc mitigation nào ngăn đường khai thác không?
- Scanner có phân tích reflection, dynamic loading, plugin, native code và runtime dispatch không?

Reachable không đồng nghĩa chắc chắn khai thác được; nó chỉ cho thấy có đường gọi tiềm năng. Not reachable cũng không nên được coi là miễn trừ vĩnh viễn nếu phân tích không bao phủ dynamic path hoặc cấu hình production. Ghi lại phạm vi phân tích và bằng chứng để reviewer hiểu giới hạn.

Không dùng reachability làm lý do tự động bỏ qua lỗ hổng đang bị khai thác nếu chưa xác minh đầy đủ. Với finding trong CISA KEV hoặc package có quyền xử lý dữ liệu nhạy cảm, cần ưu tiên kiểm tra thủ công và biện pháp giảm thiểu.

## 8. Phân biệt dependency trực tiếp và bắc cầu

Dependency trực tiếp được khai báo bởi dự án; dependency bắc cầu được kéo vào bởi package khác. Cả hai đều có thể chứa lỗ hổng và ảnh hưởng đến artifact.

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Direct dependency | Ứng dụng khai báo `express` hoặc `requests` | Owner ứng dụng có thể nâng version hoặc thay package trực tiếp |
| Transitive dependency | `express` kéo một package parser khác | Tìm dependency cha, kiểm tra version constraint và cập nhật chuỗi phụ thuộc |
| Optional/dev dependency | Chỉ dùng trong test, build hoặc công cụ phát triển | Xác định có đi vào artifact/runtime hay chỉ ảnh hưởng build environment |
| Bundled/vendored dependency | Source hoặc binary được copy trực tiếp vào repository | Cần nhận diện bằng scanner source/binary và quản lý nguồn riêng |
| OS/base image package | OpenSSL, libc hoặc package của distro trong container | Quét image cuối cùng và theo dõi advisory của distro/vendor |

Không mặc định dev dependency vô hại. Một package chỉ dùng trong build có thể chạy lifecycle script trên runner có secret hoặc làm thay đổi artifact. Ngược lại, package chỉ có trong toolchain của runner có thể không nằm trong SBOM ứng dụng nhưng vẫn cần được quản lý ở inventory runner.

Để sửa dependency bắc cầu, thường cần nâng package cha, dùng version constraint tương thích hoặc áp dụng override/resolution có kiểm soát. Không sửa trực tiếp file trong `node_modules`, thư mục vendor hoặc cache vì thay đổi sẽ mất ở lần cài đặt sau và không có provenance rõ.

## 9. Phân tích dependency trong container và hệ điều hành

Container image thường kết hợp package ứng dụng, runtime, thư viện hệ thống và package từ base image. Quét lockfile ứng dụng không đủ để phát hiện lỗ hổng trong Alpine/Debian/Ubuntu/RHEL package, OpenSSL, libc hoặc công cụ hệ thống.

Quy trình nên gồm:

1. Quét dependency ứng dụng từ manifest/lockfile.
2. Quét filesystem hoặc image cuối cùng theo digest.
3. Nhận diện package OS theo metadata của bản phân phối.
4. Đối chiếu với advisory vendor/distro để nhận biết backport.
5. Xác định package nằm ở layer nào và có được giữ trong image cuối không.
6. Cập nhật base image và rebuild để loại bỏ package lỗi thời.
7. Xác minh digest mới và tạo SBOM mới sau khi rebuild.

Xóa package trong layer sau không nhất thiết loại bỏ byte khỏi layer trước hoặc khỏi lịch sử image. Hãy dùng multi-stage build và tạo image cuối từ base sạch, không chỉ xóa file trong layer mới. Nếu package không cần thiết, loại khỏi final image; nếu cần, cập nhật bản vá và xác minh vendor status.

## 10. Dữ liệu vulnerability có độ trễ và có thể mâu thuẫn

Database lỗ hổng thay đổi theo thời gian. Một advisory có thể được công bố sau khi artifact đã phát hành, affected range có thể được sửa, CVE có thể được gán lại hoặc vendor có thể công bố bản vá riêng. Vì vậy, kết quả scan tại thời điểm build chỉ phản ánh dữ liệu có sẵn lúc đó.

Pipeline cần theo dõi:

- Thời điểm cập nhật gần nhất của vulnerability database.
- Nguồn dữ liệu và phiên bản database/rule set được dùng.
- Thời điểm scanner thực hiện đối chiếu.
- Advisory mới, thay đổi affected range, CVSS, EPSS hoặc KEV status.
- Package alias, CPE/PURL mapping và dữ liệu vendor/distro.
- Lỗi tải database, lỗi parser hoặc nguồn dữ liệu không khả dụng.

Nếu scanner không tải được database hoặc database quá cũ, không nên âm thầm coi kết quả là sạch. Policy cần quy định thời hạn dữ liệu tối đa cho release gate. Với hệ thống build offline, mirror database nội bộ và ghi rõ timestamp/version của bản dữ liệu đã đồng bộ. Bản mirror cũng cần xác minh nguồn, chữ ký hoặc checksum và audit cập nhật.

Khi nguồn advisory mâu thuẫn, ghi nhận nguồn ưu tiên theo hệ sinh thái. Ví dụ, package distro có thể đã backport patch nhưng version upstream vẫn nằm trong affected range của advisory chung. Dữ liệu vendor/distro thường cần được xem xét để xác định trạng thái package thực tế. Nếu chưa đủ bằng chứng, để finding ở trạng thái cần review thay vì tự chọn kết luận thuận lợi.

## 11. Thiết kế SCA gate trong pipeline

SCA gate cần có tiêu chí định lượng và hành vi rõ ràng khi scan lỗi. Một gate chỉ có tác dụng khi nó chạy trên đúng đầu vào, dữ liệu đủ mới, report được kiểm tra và kết quả gắn với artifact/commit.

Các điều kiện gate thường gồm:

- Lockfile/manifest được phát hiện và phân tích thành công.
- Artifact/image cuối cùng được quét khi policy yêu cầu.
- Vulnerability database đáp ứng yêu cầu freshness.
- Package identity và affected range đủ chắc chắn.
- Finding được phân loại theo severity, KEV, EPSS và exposure.
- Finding vượt ngưỡng có ticket/exception hợp lệ hoặc được sửa.
- Report gắn với commit SHA, run ID, artifact digest và scanner/database version.
- Scan error, timeout hoặc report thiếu được xử lý như trạng thái không hoàn tất.

Ví dụ bảng policy:

| Điều kiện | Hành động gợi ý |
|---|---|
| Critical đang bị khai thác hoặc có trong KEV | Chặn release; yêu cầu khắc phục hoặc exception cấp cao có thời hạn |
| Critical/High có đường reachable và exposure đáng kể | Chặn hoặc yêu cầu review bảo mật trước publish |
| High chưa rõ reachability | Tạo finding ưu tiên cao, yêu cầu triage trong SLA ngắn |
| Medium/Low không có dấu hiệu khai thác | Theo dõi và xử lý theo SLA/risk acceptance |
| Advisory disputed hoặc package mapping chưa chắc | Chuyển review; không tự động kết luận pass |
| Scanner/database lỗi hoặc quá cũ | `error`/`incomplete`; chặn release theo policy hoặc dùng quy trình ngoại lệ |

Các ngưỡng cụ thể phải do tổ chức xác định theo sản phẩm, dữ liệu, exposure và cam kết vận hành. Không dùng bảng ví dụ làm chính sách phổ quát cho mọi ứng dụng.

## 12. Ví dụ chạy SCA với Trivy

Trivy có thể quét dependency trong filesystem và package trong container image. Ví dụ dưới đây minh họa tạo report JSON từ source tree và image đã định danh bằng digest. Cần pin phiên bản Trivy hoặc image scanner, cập nhật database theo quy trình và kiểm tra schema report trước khi dùng trong gate.

```bash
set -euo pipefail

mkdir -p reports

# Quét dependency và package có thể nhận diện trong source/workspace.
trivy fs \
  --scanners vuln \
  --format json \
  --output reports/sca-source.json \
  .

# Quét image cuối cùng theo digest, không chỉ theo tag di động.
IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"
trivy image \
  --scanners vuln \
  --format json \
  --output reports/sca-image.json \
  "$IMAGE_REF"

# Bước policy riêng đọc report, kiểm tra freshness và áp dụng ngưỡng.
./ci/evaluate-sca-policy.sh \
  reports/sca-source.json \
  reports/sca-image.json \
  "$IMAGE_REF"
```

`<VERIFIED_IMAGE_DIGEST>` là placeholder và phải được thay bằng digest từ build record đã xác minh. Ví dụ không bao gồm toàn bộ cấu hình Trivy, database mirror hoặc policy; các tùy chọn cần được pin và kiểm thử theo phiên bản scanner thực tế. `evaluate-sca-policy.sh` phải kiểm tra trạng thái scan, timestamp/database version, package identity, severity, KEV/EPSS nếu có và liên kết report với commit/run/digest. Không chỉ tìm chuỗi `CRITICAL` trong JSON.

Không chạy scanner với quyền ghi vào artifact cần bảo vệ nếu scanner chỉ cần đọc. Đặt report trong thư mục riêng, giới hạn quyền truy cập và tránh upload environment/credential vào report. Với image private, cấp token đọc registry tối thiểu cho job scan.

## 13. Ví dụ workflow tích hợp SCA gate

Workflow minh họa dưới đây tách quyền đọc source, quét dependency và quyết định policy. Action SHA là placeholder cần thay bằng commit SHA đầy đủ đã được review.

```yaml
name: dependency-security

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  sca:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run dependency scan
        run: |
          mkdir -p reports
          trivy fs --scanners vuln --format json \
            --output reports/sca.json .

      - name: Evaluate SCA policy
        run: ./ci/evaluate-sca-policy.sh reports/sca.json

      - name: Upload scan evidence
        if: always()
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: sca-evidence
          path: reports/sca.json
          if-no-files-found: warn
          retention-days: 14
```

Đây là cấu hình minh họa, không phải workflow phát hành hoàn chỉnh. Cần thay placeholder SHA, pin phiên bản scanner và xác định nguồn database. Nếu `if: always()` được dùng để giữ report khi gate thất bại, job vẫn phải trả trạng thái thất bại theo policy; upload report không được làm job chuyển thành pass. Với pull request từ fork, scanner không cần secret ghi hoặc deploy. Nếu cần truy cập private registry, cấp token đọc hẹp qua job riêng và không cho mã PR không tin cậy tiếp cận token.

Đối với release, nên thêm scan image cuối cùng theo digest, kiểm tra provenance và gắn report với artifact digest. Job publish chỉ chạy khi gate bắt buộc đạt và có approval tương ứng.

## 14. Triage finding và giảm false positive

Không nên đóng finding chỉ vì nó gây nhiễu hoặc không có cách nâng cấp ngay. Triage cần ghi nhận bằng chứng, mức độ ảnh hưởng và quyết định xử lý.

Các bước triage:

1. Xác nhận package identity, ecosystem, namespace, version và nguồn.
2. Đọc advisory gốc, affected range, patched version và trạng thái cập nhật.
3. Đối chiếu version thực tế với lockfile, SBOM và artifact.
4. Kiểm tra vendor/distro advisory và backport nếu áp dụng.
5. Xác định dependency trực tiếp/bắc cầu và có mặt trong runtime hay không.
6. Đánh giá reachability, exposure và dữ liệu mà code xử lý.
7. Kiểm tra KEV, EPSS và thông tin khai thác mới.
8. Chọn remediation, mitigation hoặc exception có thời hạn.
9. Ghi nguồn bằng chứng và người review.

False positive có thể xuất hiện do package mapping sai, version parser không hiểu quy tắc ecosystem, distro backport hoặc scanner nhận diện nhầm file. Khi xác nhận false positive, ghi rõ lý do và bằng chứng; tạo suppression có phạm vi hẹp theo package/version/advisory và ngày hết hạn review. Không tắt toàn bộ CVE hoặc scanner để xử lý một finding đơn lẻ.

## 15. Khắc phục và giảm thiểu lỗ hổng

Ưu tiên khắc phục thường là nâng dependency lên phiên bản đã sửa. Nếu không thể nâng trực tiếp, xem xét nâng package cha, thay package, tắt tính năng bị ảnh hưởng hoặc áp dụng mitigation được vendor xác nhận.

Các lựa chọn:

- **Upgrade:** cập nhật package lên version đã vá; review breaking change và chạy test.
- **Replace:** thay dependency bằng package được duy trì và có nguồn gốc rõ.
- **Remove:** loại bỏ dependency không còn cần thiết.
- **Configuration mitigation:** tắt module/feature dễ bị ảnh hưởng hoặc giới hạn input theo hướng dẫn vendor.
- **Isolation:** giới hạn network, privilege hoặc quyền truy cập dữ liệu của thành phần trong thời gian chờ vá.
- **Backport:** áp dụng bản vá đã được review và quản lý như thay đổi source có provenance.
- **Risk acceptance:** chấp nhận tạm thời với owner, lý do, thời hạn và biện pháp bù trừ.

Không chỉ nâng version trong manifest rồi đóng ticket. Cần cập nhật lockfile, rebuild artifact, chạy lại SCA/test, tạo SBOM/provenance mới và xác minh digest phát hành. Nếu artifact đã được deploy, xác định môi trường và instance đang dùng digest cũ; cập nhật dependency trong source không tự sửa artifact đang chạy.

## 16. SLA, ngoại lệ và quản lý rủi ro tồn đọng

SLA khắc phục cần phản ánh severity, khai thác thực tế, exposure, criticality của tài sản và khả năng giảm thiểu. Không áp dụng cùng thời hạn cho mọi finding.

Một exception hợp lệ nên có:

- CVE/advisory và package identity cụ thể.
- Artifact digest, repository, service và môi trường bị ảnh hưởng.
- Lý do chưa thể nâng cấp hoặc loại bỏ.
- Bằng chứng reachability/exposure và đánh giá rủi ro.
- Biện pháp bù trừ đang áp dụng.
- Người chịu trách nhiệm và người phê duyệt.
- Ngày hết hạn và thời điểm review lại.
- Điều kiện tự động đóng exception khi artifact/version thay đổi.

Không tạo suppression toàn cục theo CVE nếu chỉ một package hoặc một artifact được xác nhận không bị ảnh hưởng. Không gia hạn ngoại lệ vô thời hạn chỉ vì finding đã tồn tại lâu. Nếu lỗ hổng xuất hiện trong KEV hoặc có bằng chứng khai thác mới, đánh giá lại ngoại lệ ngay.

## 17. Quét lại artifact đã build và đang triển khai

SCA không kết thúc khi build pass. Vulnerability database tiếp tục thay đổi và một package trước đây không có advisory có thể bị phát hiện lỗ hổng sau đó.

Thiết lập quy trình đánh giá lại:

- Lưu SBOM, digest, provenance và scan result cho từng artifact release.
- Theo dõi advisory mới theo package identity trong SBOM.
- Tái quét artifact đã lưu hoặc tái tạo report từ SBOM khi dữ liệu mới xuất hiện.
- Ưu tiên artifact đang chạy production, có exposure cao hoặc chứa package trong KEV.
- Liên kết finding mới với deployment inventory để biết service nào bị ảnh hưởng.
- Mở remediation ticket và xác định version/artifact thay thế.
- Sau rebuild, tạo SBOM và scan result mới gắn với digest mới.
- Giữ lịch sử finding và trạng thái xử lý để phục vụ audit.

Nếu chỉ quét source branch hiện tại, nhóm có thể bỏ sót artifact cũ vẫn đang chạy. Cần biết digest nào đã được deploy ở từng môi trường và dùng SBOM tương ứng để truy tìm package bị ảnh hưởng.

## 18. Những lỗi SCA thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ quét manifest, bỏ qua lockfile | Không phản ánh dependency tree đã phân giải | Quét lockfile và xác nhận build dùng đúng lockfile |
| Chỉ quét source, bỏ qua image | Bỏ sót package OS/base image và thành phần được thêm khi đóng gói | Quét artifact/image cuối cùng theo digest |
| Ghép package chỉ theo tên | Nhận diện nhầm package hoặc namespace | Dùng ecosystem, namespace, PURL/CPE và version |
| Dùng version comparison chung | Sai với epoch, revision, prerelease hoặc distro backport | Dùng parser theo ecosystem và advisory vendor |
| Coi CVSS là toàn bộ rủi ro | Không xét khai thác thực tế và exposure | Kết hợp EPSS, KEV, reachability và business impact |
| Coi không có CVE là an toàn | Bỏ sót mã độc và lỗ hổng chưa công bố | Review nguồn, hành vi và quyền của dependency |
| Database quá cũ hoặc scan lỗi vẫn pass | Gate dựa trên dữ liệu thiếu | Kiểm tra freshness và fail closed theo policy |
| Tắt toàn bộ scanner vì false positive | Mất khả năng phát hiện finding khác | Suppression hẹp, có bằng chứng và hạn review |
| Chỉ sửa manifest | Lockfile/artifact cũ vẫn chứa dependency lỗi | Update lockfile, rebuild, rescan và deploy digest mới |
| Không lưu artifact digest trong report | Không biết finding áp dụng cho bản phát hành nào | Liên kết report với commit, run ID và digest |
| Không quét lại release cũ | Advisory mới không được phát hiện trong sản phẩm đang chạy | Theo dõi SBOM và tái đánh giá artifact đã deploy |

## 19. Checklist triển khai SCA và dữ liệu lỗ hổng

- [ ] Quét manifest và lockfile của dependency trực tiếp/bắc cầu.
- [ ] Quét artifact cuối cùng, container image và package OS theo digest khi phù hợp.
- [ ] Nhận diện package bằng ecosystem, namespace, version và PURL/CPE.
- [ ] Ghi nguồn advisory, scanner version và thời điểm cập nhật database.
- [ ] Phân biệt CVE, GHSA, OSV, vendor advisory, NVD, KEV và EPSS theo vai trò.
- [ ] Xác minh affected range, patched version và backport của vendor/distro.
- [ ] Đánh giá CVSS cùng EPSS, KEV, reachability, exposure và business impact.
- [ ] Phân biệt direct, transitive, dev/optional, vendored và OS dependency.
- [ ] Gate kiểm tra report, trạng thái scan và freshness; error/not_run không mặc định pass.
- [ ] Finding và exception gắn với package, artifact digest, owner và thời hạn.
- [ ] False positive có bằng chứng, suppression hẹp và lịch review.
- [ ] Remediation cập nhật lockfile, rebuild artifact, rescan và tạo SBOM/provenance mới.
- [ ] Có quy trình tái quét artifact đã publish/deploy khi advisory thay đổi.
- [ ] Audit liên kết commit, run ID, scanner/database version, finding và artifact digest.

SCA cung cấp góc nhìn có hệ thống về dependency và lỗ hổng đã biết, nhưng kết quả chỉ có giá trị khi package được nhận diện đúng, dữ liệu advisory đủ mới và finding được đặt trong ngữ cảnh ứng dụng. Kết hợp lockfile với quét artifact cuối cùng, CVSS với EPSS/KEV, reachability với exposure, và gate với exception có kiểm soát sẽ giúp pipeline ưu tiên đúng rủi ro. Mỗi quyết định cần gắn với digest của artifact để nhóm biết chính xác bản build nào được đánh giá, bản nào đã được sửa và bản nào vẫn đang chạy trong môi trường triển khai.
