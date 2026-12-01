# Đánh giá lại kết quả khi cơ sở dữ liệu lỗ hổng thay đổi

Kết quả quét dependency phản ánh những gì scanner biết tại thời điểm nó chạy. Một package có thể được đánh giá là không có lỗ hổng hôm nay, nhưng ngày mai cơ sở dữ liệu advisory bổ sung một CVE mới hoặc sửa lại phiên bản bị ảnh hưởng. Ngược lại, một advisory có thể bị rút lại, thay đổi severity hoặc cập nhật dải phiên bản. Vì vậy, báo cáo cũ không phải là kết luận bảo mật vĩnh viễn cho cùng một sản phẩm.

Bài học thuộc chương **Kiểm tra chuỗi cung ứng** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào việc đánh giá lại dependency và sản phẩm đã tạo khi cơ sở dữ liệu lỗ hổng thay đổi, giữ được dấu vết của dữ liệu quét và đưa kết quả mới vào quyết định phát hành.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao cùng một dependency có thể có kết quả quét khác nhau theo thời điểm.
- Phân biệt cập nhật advisory database, nâng cấp scanner, quét lại và build lại sản phẩm.
- Đánh giá lại SBOM hoặc package đã được tạo mà không cần build lại nếu mục tiêu chỉ là cập nhật đánh giá lỗ hổng.
- Thiết kế pipeline định kỳ để quét lại dependency bằng dữ liệu advisory mới.
- Ghi nhận phiên bản scanner, thời điểm cập nhật database và định danh artifact/SBOM.
- So sánh finding mới, finding đã biết, finding đã sửa và advisory bị rút lại.
- Xử lý khi scanner không thể cập nhật database hoặc dữ liệu quét đã quá cũ.
- Áp dụng policy nhất quán cho merge request, default branch và release.
- Lưu báo cáo, bằng chứng và quyết định ngoại lệ có thể kiểm toán.

## 1. Vì sao kết quả quét có thể thay đổi theo thời gian?

Scanner phân tích dependency bằng cách đối chiếu package, phiên bản và đôi khi cả metadata khác với dữ liệu lỗ hổng. Nguồn dữ liệu có thể tổng hợp từ nhiều advisory feed, chẳng hạn cơ sở dữ liệu của nhà cung cấp, NVD, GitHub Security Advisories, OSV hoặc nguồn riêng của hệ sinh thái. Cách ánh xạ và mức độ hỗ trợ phụ thuộc scanner và phiên bản.

Kết quả thay đổi khi dữ liệu đầu vào thay đổi, ngay cả khi mã nguồn và package không đổi.

| Thay đổi trong dữ liệu advisory | Ảnh hưởng có thể có tới kết quả |
| --- | --- |
| Công bố CVE/advisory mới | Dependency trước đó không có finding nay được đánh dấu vulnerable |
| Sửa dải phiên bản bị ảnh hưởng | Package có thể được thêm vào hoặc loại khỏi danh sách bị ảnh hưởng |
| Thay đổi severity hoặc CVSS | Mức độ rủi ro và quyết định gate có thể thay đổi |
| Bổ sung phiên bản đã vá | Finding có thể chuyển từ chưa có fix sang có fix |
| Advisory bị rút lại hoặc đánh dấu sai | Finding có thể bị đóng, hạ mức hoặc loại khỏi kết quả mới |
| Bổ sung alias CVE/GHSA/OSV | Hai bản ghi trước đây tách rời có thể được nhận diện là cùng một vấn đề |
| Cập nhật thông tin package hoặc ecosystem | Scanner có thể ánh xạ dependency chính xác hơn hoặc khác đi |

Ví dụ: `library-x` phiên bản `1.4.2` được quét vào ngày 1 tháng 5 và không có finding. Ngày 8 tháng 5, advisory mới xác nhận dải `1.2.0` đến `1.5.0` có lỗ hổng. Nếu quét lại cùng SBOM với database mới, `1.4.2` sẽ được báo vulnerable dù source commit và binary không thay đổi.

Điều này không có nghĩa sản phẩm vừa bị thay đổi. Điều thay đổi là hiểu biết về rủi ro của sản phẩm.

## 2. Phân biệt bốn loại thay đổi

Khi kết quả mới khác kết quả cũ, cần xác định chính xác yếu tố nào đã thay đổi:

| Loại thay đổi | Đầu vào thay đổi | Có cần build lại không? |
| --- | --- | --- |
| Advisory refresh | Cơ sở dữ liệu lỗ hổng | Không, nếu chỉ đánh giá lại cùng SBOM/package |
| Scanner upgrade | Engine, logic nhận diện hoặc schema của scanner | Thường không cần build lại; cần chạy scanner mới trên cùng đầu vào |
| Dependency/source update | Lockfile, source hoặc dependency tree | Cần build/SBOM mới vì thành phần sản phẩm đã thay đổi |
| Artifact rebuild | Toolchain, build process hoặc môi trường build | Có thể tạo binary khác; cần kiểm tra và xác minh lại sản phẩm mới |

Không nên rebuild chỉ để cập nhật đánh giá advisory nếu package và SBOM hiện có đã đại diện chính xác cho sản phẩm cần đánh giá. Build lại có thể làm thay đổi binary, timestamp, dependency resolution hoặc metadata, khiến việc so sánh không còn cô lập được ảnh hưởng của database.

Ngược lại, nếu dependency đã được nâng cấp, lockfile thay đổi hoặc sản phẩm được đóng gói lại, phải tạo SBOM mới và đánh giá chính SBOM đó. Không dùng kết quả quét của bản cũ để chứng minh bản mới an toàn.

## 3. Mô hình dữ liệu cần giữ để đánh giá lại

Một báo cáo vulnerability hữu ích phải gắn với cả sản phẩm và thời điểm quét. Chỉ lưu danh sách CVE mà không lưu định danh artifact, SBOM và scanner sẽ khó xác định kết quả nào đang được so sánh.

Nên ghi nhận tối thiểu:

| Thông tin | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Project và pipeline | Project ID, pipeline ID | Truy vết job tạo SBOM và report |
| Commit/tag | SHA hoặc `v3.2.0` | Xác định source revision |
| Artifact identity | Package version, checksum, container digest | Xác định chính xác sản phẩm được đánh giá |
| SBOM identity | SHA-256 của file CycloneDX/SPDX | Chứng minh thành phần đầu vào không đổi |
| Scanner | Tên và phiên bản engine | Giải thích khác biệt do scanner |
| Advisory database | Nguồn, revision/timestamp nếu có | Xác định tri thức lỗ hổng tại thời điểm quét |
| Scan time | UTC timestamp | So sánh độ mới của kết quả |
| Policy version | Commit hoặc version của policy | Giải thích quyết định pass/fail |
| Report checksum | SHA-256 của report | Bảo vệ tính toàn vẹn của bằng chứng |

Không phải scanner nào cũng xuất database revision theo cùng cách. Nếu công cụ không cung cấp ID revision, lưu thời điểm database được cập nhật, metadata mà scanner công bố và phiên bản scanner. Không tự tạo một mã revision giả để lấp chỗ trống.

## 4. SBOM là đầu vào phù hợp để quét lại

Software Bill of Materials (SBOM) mô tả các thành phần phần mềm có trong một sản phẩm. SBOM thường chứa tên package, phiên bản, package URL (PURL), quan hệ dependency, license và metadata khác. Định dạng phổ biến gồm CycloneDX và SPDX.

Nếu sản phẩm không thay đổi, có thể dùng lại SBOM đã được tạo từ đúng artifact để chạy scanner với advisory database mới. Cách này giúp tách hai câu hỏi:

1. Sản phẩm gồm những thành phần nào?
2. Với dữ liệu lỗ hổng hiện tại, những thành phần đó có rủi ro gì?

Ví dụ một bước tạo SBOM cho artifact:

```yaml
stages:
  - package

create_sbom:
  stage: package
  script:
    - ./ci/build-release.sh
    - ./ci/create-sbom.sh dist/app.tar.gz --format cyclonedx --output dist/sbom.cdx.json
    - (cd dist && sha256sum app.tar.gz sbom.cdx.json > SHA256SUMS)
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/sbom.cdx.json
      - dist/SHA256SUMS
    expire_in: 1 week
```

`create-sbom.sh` là wrapper minh họa cho công cụ SBOM phù hợp với project. SBOM phải được tạo từ artifact thực tế hoặc từ build metadata đủ tin cậy để đại diện cho artifact đó. SBOM chỉ phân tích source tree có thể bỏ sót dependency được thêm trong bước đóng gói hoặc runtime image.

Lưu checksum SBOM cùng checksum artifact để lần quét sau có thể xác nhận đúng đầu vào. Nếu SBOM bị sửa hoặc được tạo từ commit khác, kết quả quét lại không còn chứng minh cho sản phẩm ban đầu.

## 5. Quét lại cùng SBOM với advisory database mới

Quét lại là chạy scanner trên cùng SBOM hoặc artifact, nhưng dùng advisory data mới hơn. Pipeline này không nhất thiết chạy build, test toàn bộ hay deploy.

Ví dụ cấu trúc job dùng scanner wrapper:

```yaml
stages:
  - security

rescan_existing_sbom:
  stage: security
  script:
    - (cd dist && sha256sum -c SHA256SUMS)
    - ./ci/update-advisory-db.sh
    - ./ci/scan-sbom.sh dist/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/validate-scan-report.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 30 days
```

Ví dụ giả định SBOM và `SHA256SUMS` đã được tải vào `dist/` từ kho lưu trữ của release. Nếu chúng đến từ job trước trong cùng pipeline, khai báo `needs:artifacts` cho job đó. Các script trên là wrapper của repository. Scanner phải tạo report theo schema mà phiên bản GitLab đang dùng hỗ trợ; tên file và khóa `dependency_scanning` không thể biến một JSON tùy ý thành report hợp lệ. Nếu scanner tích hợp của GitLab tự quản lý việc tải advisory database, dùng cấu hình scanner tương ứng thay vì tự thêm lệnh update không được hỗ trợ.

Job cần kiểm tra checksum trước khi scan để bảo đảm SBOM đúng với bộ bằng chứng đã lưu. `update-advisory-db.sh` phải xác nhận cập nhật thành công và trả lỗi nếu nguồn dữ liệu không thể truy cập, trừ khi policy đã quy định rõ một chế độ offline có kiểm soát.

Nguồn advisory cũng là một đầu vào chuỗi cung ứng. Chỉ lấy database từ nguồn chính thức hoặc mirror nội bộ đã được quản trị; xác minh TLS, chữ ký/checksum nếu nguồn cung cấp và giới hạn quyền ghi vào thư mục database. Không tải một file database tùy ý từ URL do nội dung MR hoặc biến không tin cậy cung cấp.

## 6. Quét lại artifact và quét lại SBOM khác nhau thế nào?

Quét SBOM thường nhanh và có thể đánh giá dependency đã được khai báo. Quét artifact hoặc image có thể phát hiện thêm thành phần được đóng gói, thư viện hệ thống, file nhị phân hoặc package không có trong SBOM ban đầu.

| Đầu vào scanner | Phát hiện phù hợp | Giới hạn |
| --- | --- | --- |
| Lockfile | Dependency được khai báo/resolved trong hệ sinh thái | Có thể không bao gồm package được thêm ở runtime hoặc image base |
| Source tree | Dependency và cấu trúc source mà scanner hỗ trợ | Có thể bỏ sót thành phần chỉ xuất hiện sau build |
| SBOM | Component inventory của sản phẩm | Chất lượng phụ thuộc độ đầy đủ và chính xác của SBOM |
| Container image | Package hệ điều hành, thư viện và component trong image | Cần registry access và scanner hỗ trợ image format/ecosystem |
| Binary/archive | Thành phần có thể nhận diện từ file đã đóng gói | Một số dependency khó nhận diện nếu thiếu metadata |

Khi advisory database thay đổi, chọn lại đúng đầu vào phù hợp với câu hỏi cần trả lời. Nếu mục tiêu là đánh giá dependency của release đã phát hành, ưu tiên scan SBOM/artifact của release đó. Nếu mục tiêu là phát hiện dependency mới trong source branch, chạy pipeline build/SBOM cho commit hiện tại.

## 7. Tạo pipeline định kỳ để cập nhật đánh giá

Pipeline chạy khi push hoặc merge request chỉ đánh giá dữ liệu advisory tại thời điểm pipeline đó chạy. Nếu advisory database thay đổi sau đó, không nên giả định GitLab tự chạy lại mọi pipeline cũ. Cần thiết kế lịch quét lại hoặc sự kiện kích hoạt từ hệ thống quản lý advisory.

Ví dụ job chạy trong scheduled pipeline:

```yaml
stages:
  - security

scheduled_dependency_rescan:
  stage: security
  script:
    - mkdir -p release
    - ./ci/fetch-current-release-sbom.sh --output release/sbom.cdx.json
    - ./ci/update-advisory-db.sh
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Job này minh họa ý tưởng. Scheduled pipeline phải được cấu hình trên GitLab và chạy với quyền đọc SBOM/package phù hợp. Nếu release SBOM được lưu ở Package Registry hoặc object storage, `fetch-current-release-sbom.sh` cần xác minh checksum và version trước khi scan.

### Chọn tần suất

Tần suất quét lại phụ thuộc mức độ rủi ro và tốc độ advisory feed:

| Mức độ sản phẩm | Ví dụ chính sách |
| --- | --- |
| Dịch vụ internet-facing quan trọng | Quét hằng ngày hoặc khi có advisory mới quan trọng |
| Ứng dụng nội bộ | Quét hằng tuần và khi phát hành |
| Công cụ ít thay đổi nhưng còn được triển khai | Quét định kỳ theo thời hạn chấp nhận rủi ro |
| Release đã ngừng hỗ trợ | Lưu kết quả cuối, đánh dấu trạng thái hỗ trợ và không nhầm với release đang vận hành |

Đây là mức khởi đầu để thảo luận, không phải lịch bắt buộc. Hãy căn cứ vào SLA xử lý lỗ hổng, mức độ phơi bày, yêu cầu hợp đồng và khả năng cập nhật của nhóm.

## 8. Tạo pipeline được kích hoạt khi có advisory mới

Nếu hệ thống quản lý vulnerability feed phát sự kiện khi có advisory mới, có thể gọi GitLab pipeline trigger/API để chạy đánh giá lại các sản phẩm bị ảnh hưởng. Cần giới hạn sự kiện và xác minh đầu vào để tránh tạo pipeline hàng loạt không cần thiết.

Một luồng tham khảo:

```text
Advisory feed updated
        |
        v
Normalize advisory identifiers
        |
        v
Find affected package/version ranges
        |
        v
Select projects and release SBOMs
        |
        v
Trigger targeted GitLab pipelines
        |
        v
Rescan with updated database
        |
        v
Compare findings and evaluate policy
        |
        v
Notify owners / open remediation work
```

Không nên kích hoạt lại toàn bộ pipeline build/deploy chỉ vì advisory database cập nhật. Tạo một workflow đánh giá bảo mật riêng, đọc đúng SBOM của release đang được triển khai và không có quyền deploy. Nếu scanner xác định package bị ảnh hưởng, quy trình remediation mới quyết định có cần nâng cấp dependency, build và phát hành bản mới hay không.

## 9. So sánh kết quả cũ và mới

Sau khi quét lại, cần phân loại thay đổi để người phụ trách biết phải làm gì. Không chỉ so sánh số lượng finding vì một finding có thể đổi severity, bị gộp hoặc được rút lại.

| Nhóm thay đổi | Diễn giải | Hành động gợi ý |
| --- | --- | --- |
| Finding mới | Advisory mới hoặc scanner mới nhận diện component | Đánh giá mức độ, exposure và thời hạn xử lý |
| Finding tăng severity | Advisory hoặc CVSS được cập nhật | Tính lại ưu tiên và kiểm tra SLA |
| Finding giảm severity | Advisory sửa mức độ hoặc context thay đổi | Cập nhật đánh giá, lưu lịch sử |
| Finding đã có fix | Feed bổ sung phiên bản vá | Lập kế hoạch nâng cấp dependency |
| Finding được rút lại | Advisory bị withdrawn hoặc đánh dấu không còn hợp lệ | Đánh giá bằng chứng, đóng finding theo quy trình |
| Finding biến mất do mapping | Scanner thay đổi cách nhận diện/alias | Xác minh không phải do component bị bỏ khỏi SBOM |
| Không thay đổi | Kết quả mới giống lần trước | Cập nhật thời điểm đánh giá và tuổi dữ liệu |

Nên đối chiếu theo định danh ổn định gồm advisory ID/alias, package URL, phiên bản, đường dẫn component và artifact identity. Chỉ dùng CVE ID có thể không đủ nếu advisory chưa có CVE hoặc nhiều feed dùng alias khác nhau.

## 10. Phân biệt finding mới với finding mới được biết đến

Một lỗ hổng vừa xuất hiện trong report hôm nay chưa chắc vừa được đưa vào sản phẩm hôm nay. Có thể package đã nằm trong release nhiều tháng nhưng advisory mới được công bố hôm nay.

Để phân loại đúng, cần giữ hai mốc thời gian:

- **Thời điểm sản phẩm được build/phát hành:** xác định thành phần đã có trong artifact từ khi nào.
- **Thời điểm advisory được công bố hoặc scanner biết đến:** xác định từ khi nào tổ chức có thông tin về rủi ro.

Điều này giúp phân biệt:

- Vulnerability introduced: dependency hoặc phiên bản dễ bị ảnh hưởng được đưa vào sản phẩm ở một thay đổi mới.
- Vulnerability newly disclosed: dependency đã tồn tại nhưng advisory mới được công bố.
- Vulnerability newly detected: scanner mới hoặc mapping mới phát hiện component đã có.

Ba trường hợp có thể có cùng hành động khắc phục nhưng trách nhiệm và phân tích nguyên nhân khác nhau. Không gắn nhãn “introduced by latest commit” chỉ dựa trên việc finding xuất hiện lần đầu trong báo cáo hiện tại.

## 11. Xử lý advisory bị rút lại hoặc sửa sai

Advisory database có thể sửa lỗi. Khi một finding biến mất sau lần quét mới, không nên tự động xóa mọi dấu vết của quyết định trước đó.

Quy trình phù hợp:

1. Ghi nhận advisory ID và nguồn dữ liệu đã tạo finding cũ.
2. Kiểm tra advisory hiện tại có trạng thái withdrawn, rejected hoặc revised hay không.
3. Chạy lại scanner trên cùng SBOM/artifact.
4. So sánh package, version range, alias và severity.
5. Đóng hoặc điều chỉnh finding trong hệ thống theo dõi với lý do rõ ràng.
6. Giữ lịch sử report và policy decision để phục vụ audit.

Nếu advisory bị rút lại, điều đó không tự động chứng minh dependency hoàn toàn an toàn. Có thể vẫn tồn tại advisory khác cho cùng package, hoặc scanner khác có nhận định khác. Kiểm tra nhiều alias và nguồn khi mức độ rủi ro cao.

## 12. Giữ scanner reproducible nhưng advisory data fresh

Có hai nhu cầu cần cân bằng:

- Reproducibility: có thể giải thích vì sao một lần quét tạo ra kết quả cụ thể.
- Freshness: đánh giá sản phẩm bằng tri thức lỗ hổng mới nhất.

Một cách thiết kế là pin phiên bản scanner/container image đã kiểm thử, nhưng cập nhật advisory database theo một quy trình có kiểm soát. Ghi metadata của database tại thời điểm quét. Khi cần tái hiện kết quả lịch sử, dùng snapshot database cũ nếu scanner và nguồn dữ liệu hỗ trợ; khi đánh giá hiện tại, chạy lại với database mới.

Ví dụ metadata:

```json
{
  "artifact": "my-service:3.2.0",
  "artifact_digest": "sha256:...",
  "sbom_sha256": "...",
  "scanner": "scanner-name",
  "scanner_version": "1.8.4",
  "advisory_sources": ["vendor-feed", "osv"],
  "database_updated_at": "2026-12-01T02:00:00Z",
  "scanned_at": "2026-12-01T02:15:00Z",
  "policy_revision": "security-policy-7"
}
```

Các giá trị trên chỉ minh họa cấu trúc metadata. Lưu đúng dữ liệu mà công cụ thực tế cung cấp; không tự gán timestamp hoặc version nếu không xác minh được.

Không dùng cache lâu ngày cho advisory database mà không kiểm tra tuổi dữ liệu. Nếu scanner tải database ở mỗi lần chạy, hãy bảo đảm cache không ngăn scanner lấy bản mới. Nếu dùng database mirror nội bộ, cần có lịch cập nhật, health check và thời gian đồng bộ tối đa được chấp nhận.

## 13. Khi advisory database không cập nhật được

Scanner có thể không tải được feed do mạng, proxy, rate limit, chứng thư TLS, registry hoặc mirror nội bộ bị lỗi. Nếu tiếp tục scan bằng database cũ mà không cảnh báo, pipeline có thể tạo cảm giác an toàn giả.

Đặt freshness policy cho database:

| Trạng thái dữ liệu | Cách xử lý gợi ý |
| --- | --- |
| Database cập nhật thành công và còn mới | Chạy scan và đánh giá policy bình thường |
| Database cũ hơn ngưỡng cho phép | Đánh dấu kết quả stale; không coi là scan hiện tại đạt yêu cầu |
| Không thể truy cập feed | Báo lỗi rõ ràng; dùng mirror/snapshot dự phòng nếu đã xác minh |
| Không biết database timestamp/revision | Ghi thiếu metadata và yêu cầu xử lý theo policy, không tự giả định fresh |
| Scanner không tương thích feed mới | Nâng scanner có kiểm thử rồi quét lại |

Ví dụ kiểm tra tuổi database trước khi gate:

```sh
./ci/update-advisory-db.sh
./ci/read-advisory-db-metadata.sh > advisory-db.json
./ci/check-db-freshness.sh advisory-db.json --max-age-hours 24
./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
```

Các script là ví dụ của repository. `check-db-freshness.sh` cần đọc timestamp thực từ scanner hoặc mirror và trả exit code khác 0 khi vượt ngưỡng. Không dùng `touch` file database hoặc ghi timestamp hiện tại để giả lập database vừa cập nhật.

Đối với release gate, nếu không có dữ liệu đủ mới thì nên fail closed hoặc chuyển sang quy trình ngoại lệ có người chịu trách nhiệm và thời hạn. Với pipeline phát triển không chặn phát hành, có thể cho phép chạy ở chế độ cảnh báo, nhưng phải ghi rõ kết quả chưa đầy đủ.

## 14. Đánh giá lại release đang vận hành

Khi database thay đổi, không chỉ quét branch hiện tại. Tổ chức cần biết phiên bản nào đang được triển khai ở staging/production và SBOM nào tương ứng với chúng.

Một inventory release nên giữ:

- Tên service và environment.
- Release version/tag.
- Image digest hoặc package checksum.
- SBOM đã ký/định danh checksum.
- Commit SHA và pipeline tạo sản phẩm.
- Lần scan gần nhất và database timestamp.
- Finding đang mở và exception còn hiệu lực.

Nếu cùng một image digest đang chạy ở nhiều môi trường, có thể đánh giá một lần cho artifact identity rồi liên kết kết quả tới các environment. Nếu production và staging chạy digest khác nhau, cần scan riêng từng digest.

Không quét tag `latest` rồi suy ra mọi environment đang chạy cùng một image. Dùng digest bất biến hoặc release identity đã được ghi nhận khi deploy.

## 15. Đưa kết quả đánh giá lại vào GitLab

GitLab có thể nhận security report từ job CI để hiển thị vulnerability findings. Với Dependency Scanning, report cần theo schema mà phiên bản GitLab hỗ trợ. Một job scan có thể khai báo report artifact tương ứng:

```yaml
stages:
  - security

dependency_rescan:
  stage: security
  script:
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/validate-scan-report.sh gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Nếu dùng GitLab-managed scanner/template, ưu tiên cấu hình chính thức của phiên bản GitLab thay vì tự tạo report. Nếu dùng scanner bên ngoài, cần chuyển đổi output sang schema được hỗ trợ và kiểm tra bằng validator. Chỉ lưu report dưới `artifacts:paths` thì GitLab có thể cho tải file nhưng không nhất thiết xử lý nó thành vulnerability report.

Khi so sánh finding giữa các lần scan, cần xem cách GitLab định danh finding và trạng thái vulnerability trên instance. Một finding có thể được cập nhật, gộp hoặc thay đổi trạng thái theo report mới và workflow vulnerability management. Không giả định upload một report mới sẽ tự động đóng mọi finding cũ trong mọi phiên bản/cấu hình.

## 16. Chính sách đánh giá rủi ro phải được version hóa

Database thay đổi có thể làm thay đổi finding; policy thay đổi có thể làm thay đổi quyết định dù finding giống nhau. Ví dụ, tổ chức có thể chuyển từ chặn Critical sang chặn High trở lên, hoặc thay đổi thời hạn khắc phục.

Ghi nhận policy revision cùng scan:

```yaml
stages:
  - security

evaluate_supply_chain:
  stage: security
  script:
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json --policy policies/release-policy.yml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Policy nên định nghĩa:

- Severity nào chặn phát hành.
- Cách xử lý CVSS, exploitability và mức độ phơi bày.
- Cách phân biệt runtime dependency với development/test dependency.
- SLA xử lý theo mức độ.
- Điều kiện chấp nhận exception và người phê duyệt.
- Cách xử lý advisory chưa có fix hoặc có tranh chấp.
- Tuổi tối đa cho kết quả scan và advisory database.

Không nên dùng severity đơn lẻ như tiêu chí duy nhất cho mọi sản phẩm. Một lỗ hổng High trong thành phần không thể truy cập từ production có thể cần đánh giá khác với lỗ hổng High có thể khai thác từ endpoint công khai. Quyết định cần có lý do, người chịu trách nhiệm và thời hạn xem xét lại.

## 17. Quản lý exception khi kết quả mới làm gate thất bại

Khi quét lại phát hiện finding mới, release có thể không còn đạt policy. Nếu tổ chức chấp nhận rủi ro tạm thời, exception phải có phạm vi hẹp:

- Gắn với finding, package và version cụ thể.
- Ghi lý do và bằng chứng đánh giá.
- Có người phê duyệt có thẩm quyền.
- Có thời hạn hết hiệu lực và owner xử lý.
- Không tự động áp dụng cho mọi version hoặc mọi project.
- Được xem xét lại khi advisory thay đổi severity, exploitability hoặc fix availability.

Không dùng allowlist vô thời hạn để làm finding biến mất. Exception là quyết định chấp nhận rủi ro có thời hạn, không phải thay thế cho việc cập nhật dependency.

## 18. Luồng remediation sau khi đánh giá lại

Nếu scan mới phát hiện lỗ hổng ảnh hưởng sản phẩm đang vận hành, nhóm cần quyết định có cần cập nhật dependency và phát hành bản mới hay không.

Luồng xử lý điển hình:

1. Xác định artifact/image digest và môi trường đang chạy.
2. Xác minh finding bằng package, version, advisory và phạm vi ảnh hưởng.
3. Kiểm tra phiên bản đã vá và khả năng tương thích.
4. Tạo thay đổi lockfile hoặc base image.
5. Chạy test, quality gate và security scan trên dependency mới.
6. Build artifact/SBOM mới và ghi checksum/provenance.
7. Phát hành phiên bản mới qua quy trình release đã bảo vệ.
8. Triển khai theo progressive delivery và theo dõi health.
9. Quét lại artifact mới bằng advisory database hiện hành.
10. Cập nhật inventory, exception và trạng thái remediation.

Đánh giá lại không tự sửa dependency. Nó cung cấp thông tin để quyết định có cần remediation hay không. Không thay đổi lockfile hoặc image tag mà không tạo sản phẩm mới có thể truy vết.

## 19. Ví dụ pipeline đầy đủ cho đánh giá định kỳ

Ví dụ sau minh họa một scheduled pipeline đọc SBOM đã lưu, xác minh checksum, cập nhật database, quét lại và đánh giá policy. Các script trong `ci/` là wrapper do repository quản lý.

```yaml
stages:
  - fetch
  - security
  - evaluate

fetch_release_sbom:
  stage: fetch
  script:
    - mkdir -p release
    - ./ci/fetch-release-sbom.sh "$RELEASE_VERSION" --output release/sbom.cdx.json
    - ./ci/fetch-release-checksums.sh "$RELEASE_VERSION" --output release/SHA256SUMS
    - cd release && sha256sum -c SHA256SUMS
    - ./ci/fetch-previous-scan-report.sh "$RELEASE_VERSION" --output previous-report.json
  artifacts:
    paths:
      - release/sbom.cdx.json
      - release/SHA256SUMS
      - previous-report.json
    expire_in: 1 day
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

rescan_sbom:
  stage: security
  needs:
    - job: fetch_release_sbom
      artifacts: true
  script:
    - ./ci/update-advisory-db.sh
    - ./ci/check-db-freshness.sh --max-age-hours 24
    - ./ci/scan-sbom.sh release/sbom.cdx.json --output gl-dependency-scanning-report.json
    - ./ci/write-scan-metadata.sh > scan-metadata.json
  artifacts:
    reports:
      dependency_scanning: gl-dependency-scanning-report.json
    paths:
      - gl-dependency-scanning-report.json
      - scan-metadata.json
    expire_in: 90 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

evaluate_findings:
  stage: evaluate
  needs:
    - job: fetch_release_sbom
      artifacts: true
    - job: rescan_sbom
      artifacts: true
  script:
    - ./ci/compare-scan-results.sh previous-report.json gl-dependency-scanning-report.json
    - ./ci/evaluate-security-policy.sh gl-dependency-scanning-report.json --policy policies/release-policy.yml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Ví dụ cần được điều chỉnh cho cách lưu release SBOM thực tế. `RELEASE_VERSION` phải được cung cấp từ schedule variable hoặc nguồn cấu hình đáng tin cậy; không lấy version tùy ý từ nội dung không tin cậy. `previous-report.json` cần được lấy từ kho lưu trữ có kiểm soát và xác định đúng artifact/version. Nếu scanner không tạo report schema GitLab hỗ trợ, phải chuyển đổi trước khi khai báo `artifacts:reports`.

Job `check-db-freshness.sh` phải dừng trước khi scan nếu dữ liệu quá cũ theo policy. Job evaluate chỉ được chạy khi report và metadata có đủ thông tin. `fetch-previous-scan-report.sh` phải lấy report của đúng artifact/version đang đánh giá, không lấy báo cáo mới nhất một cách mù quáng. Pipeline này không có quyền deploy; nếu policy fail, nhóm remediation sẽ tạo thay đổi và release riêng.

## 20. Các lỗi thường gặp khi đánh giá lại

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Kết quả scan không thay đổi dù advisory mới | Scanner dùng database cache cũ hoặc update thất bại nhưng job vẫn tiếp tục | Kiểm tra database timestamp, log update và freshness gate |
| Finding mới bị hiểu nhầm là vừa được thêm vào code | Advisory vừa công bố cho dependency đã tồn tại | So sánh artifact/SBOM cũ và mới, thời điểm advisory |
| Finding biến mất hoàn toàn | Advisory bị rút lại, mapping thay đổi hoặc component không còn trong SBOM | Kiểm tra source advisory, alias và component inventory |
| Scan lại release nhưng dùng SBOM của branch mới | Fetch step lấy sai version hoặc artifact | Xác minh release identity, checksum và tag |
| Scanner mới báo nhiều finding hơn | Engine hoặc mapping được nâng cấp | Tách ảnh hưởng scanner khỏi database và review finding mới |
| Pipeline xanh dù database không cập nhật | Script bỏ qua lỗi feed hoặc dùng cache cũ | Fail closed cho release gate hoặc phát hành trạng thái stale rõ ràng |
| Report không xuất hiện trong GitLab | File sai schema hoặc chỉ khai báo `paths` | Dùng report schema được hỗ trợ và khai báo `artifacts:reports` |
| Finding cũ không được đóng sau report mới | Workflow vulnerability management không tự đóng trong cấu hình hiện tại | Kiểm tra trạng thái finding và quy trình xử lý report của instance |
| Nhiều project bị quét lại không cần thiết | Trigger không lọc package/version bị ảnh hưởng | Chuẩn hóa advisory và chỉ chọn inventory liên quan |
| Kết quả không tái hiện được | Không lưu scanner/database/policy metadata | Ghi metadata, checksum và snapshot nếu nguồn hỗ trợ |

## Checklist hoàn thành

- [ ] Giải thích được vì sao advisory database làm kết quả scan thay đổi dù artifact không đổi.
- [ ] Phân biệt advisory refresh, scanner upgrade, source update và artifact rebuild.
- [ ] Xác định artifact digest và SBOM checksum trước khi đánh giá lại.
- [ ] Quét lại cùng SBOM bằng database mới khi mục tiêu chỉ là cập nhật đánh giá.
- [ ] Tạo lịch quét lại hoặc trigger theo advisory event.
- [ ] Ghi scanner version, database timestamp/revision, scan time và policy revision.
- [ ] So sánh finding theo advisory, PURL, version và artifact identity.
- [ ] Phân biệt vulnerability mới được công bố với vulnerability mới được đưa vào sản phẩm.
- [ ] Có freshness gate khi scanner không thể cập nhật database.
- [ ] Đánh giá các release đang vận hành bằng đúng digest/SBOM.
- [ ] Quản lý exception có owner, lý do và thời hạn.
- [ ] Tạo remediation release mới khi cần cập nhật dependency.

Khi lưu được SBOM và định danh artifact, cập nhật advisory database có kiểm soát và quét lại định kỳ, nhóm có thể phát hiện rủi ro mới trong cả những release đã phát hành. Kết quả đánh giá khi đó phản ánh tri thức bảo mật hiện tại, đồng thời vẫn truy vết được sản phẩm và dữ liệu đã dùng ở mỗi lần quyết định.
