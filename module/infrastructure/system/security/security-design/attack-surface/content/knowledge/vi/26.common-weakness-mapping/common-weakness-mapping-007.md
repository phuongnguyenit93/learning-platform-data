# Vulnerable component

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Common weakness mapping**. Nội dung hướng dẫn cách nhận diện thành phần phần mềm có lỗ hổng, xác định nơi thành phần đó được sử dụng và đánh giá khả năng bị khai thác trong kiến trúc thực tế. Thư viện, framework, plugin, image nền, runtime và gói hệ điều hành đều có thể mở rộng bề mặt tấn công. Quản lý rủi ro cần kết hợp kiểm kê thành phần, thông tin lỗ hổng, mức phơi bày, đường dữ liệu và khả năng tác động đến tài sản.

## 1. Vulnerable component là gì?

**Vulnerable component** là một thành phần phần mềm có phiên bản, cấu hình hoặc cách sử dụng chứa điểm yếu bảo mật có thể bị khai thác. Thành phần có thể do tổ chức tự phát triển hoặc được lấy từ bên thứ ba. Các loại thường gặp gồm:

- Thư viện trực tiếp và thư viện phụ thuộc bắc cầu (transitive dependency).
- Framework web, SDK, plugin, extension và module tích hợp.
- Runtime, compiler, package manager và công cụ build.
- Gói hệ điều hành, driver, firmware và thành phần trong thiết bị.
- Base image, container image, appliance và image máy ảo.
- Agent giám sát, công cụ quản trị, CI/CD runner và phần mềm cài trên máy chủ.
- Thành phần được nhúng trong sản phẩm thương mại hoặc dịch vụ do nhà cung cấp vận hành.

Một component có thể dễ bị tấn công vì lỗi trong mã, cấu hình mặc định không an toàn, chức năng nguy hiểm được bật, thiếu bản vá hoặc không còn được nhà cung cấp hỗ trợ. Thành phần không nhất thiết phải được gọi trực tiếp bởi ứng dụng: một dependency bắc cầu hoặc gói trong image nền vẫn có thể ảnh hưởng đến tiến trình đang chạy.

Không phải mọi cảnh báo về component đều có mức rủi ro như nhau. Phiên bản có lỗ hổng nhưng không được triển khai, không nằm trên đường thực thi hoặc không thể tiếp cận từ vùng bị đe dọa có thể có mức phơi bày thấp hơn. Ngược lại, một thư viện dễ khai thác trong endpoint công khai có thể tạo đường tấn công trực tiếp đến dữ liệu hoặc quyền nhạy cảm.

## 2. Vì sao component tạo thêm bề mặt tấn công?

Ứng dụng hiện đại thường được ghép từ nhiều gói, image và dịch vụ. Mỗi thành phần mang theo mã, quyền chạy, cấu hình, nguồn phân phối và vòng đời riêng. Khi tổ chức không biết đầy đủ thành phần nào đang được sử dụng, việc đánh giá và vá lỗi có thể bỏ sót một đường vào quan trọng.

| Nguồn rủi ro | Ví dụ | Tác động có thể có |
|---|---|---|
| Lỗ hổng đã công bố | Thư viện xử lý request có lỗi thực thi mã từ xa | Kẻ tấn công thực thi mã trong tiến trình ứng dụng |
| Dependency bắc cầu | Gói phụ thuộc sâu trong cây package có lỗi phân tích dữ liệu | Ứng dụng bị ảnh hưởng dù nhóm phát triển không gọi trực tiếp gói đó |
| Thành phần hết hỗ trợ | Runtime cũ không còn nhận bản vá | Lỗ hổng mới không được sửa chính thức |
| Cấu hình yếu | Plugin bật giao diện quản trị hoặc chế độ debug | Lộ thông tin hoặc mở chức năng ngoài dự kiến |
| Nguồn cung ứng bị xâm nhập | Package hoặc build artifact bị thay đổi | Mã độc được đưa vào pipeline hoặc sản phẩm |
| Nhầm lẫn package | Dependency confusion hoặc typosquatting | Cài nhầm package độc hại từ registry không đáng tin |
| Image không được kiểm soát | Container chứa gói OS cũ hoặc secret trong layer | Kẻ tấn công khai thác dịch vụ hoặc lấy bí mật |
| Không có chủ sở hữu | Không ai chịu trách nhiệm cập nhật plugin cũ | Lỗ hổng tồn tại lâu và không được theo dõi |

Thành phần có thể xuất hiện ở cả môi trường phát triển, build, kiểm thử và production. Công cụ build hoặc runner có quyền truy cập source code, signing key và deployment credential có thể là mục tiêu có giá trị cao, ngay cả khi nó không phục vụ request Internet.

## 3. Kiểm kê component và tạo SBOM

Muốn quản lý lỗ hổng, trước hết cần biết thành phần nào tồn tại, ở đâu và được dùng cho mục đích gì. Tạo kiểm kê từ nhiều nguồn: manifest và lockfile của package manager, build output, SBOM, container registry, inventory máy chủ, image firmware, công cụ SCA và kết quả kiểm tra runtime.

**Software Bill of Materials (SBOM)** là danh mục các thành phần phần mềm trong một sản phẩm hoặc artifact. SBOM giúp liên kết tên package, phiên bản, nhà cung cấp và quan hệ phụ thuộc với các thông báo lỗ hổng. SBOM cần được gắn với artifact hoặc bản phát hành cụ thể; một SBOM chung cho toàn dự án có thể không phản ánh chính xác những gì đã được đóng gói và triển khai.

Một bản ghi component hữu ích nên có các trường:

| Trường | Ý nghĩa |
|---|---|
| Component ID | Định danh ổn định, ví dụ Package URL (PURL) hoặc CPE khi phù hợp |
| Name và version | Tên package và phiên bản chính xác đã phân giải |
| Supplier / source | Nhà cung cấp, registry, repository hoặc nguồn tải |
| Dependency relation | Trực tiếp, bắc cầu, runtime, build-time hoặc embedded |
| Artifact | Image, binary, package hoặc bản phát hành chứa component |
| Deployment location | Service, host, cluster, region hoặc thiết bị đang sử dụng |
| Owner | Nhóm chịu trách nhiệm cập nhật và chấp nhận rủi ro |
| Reachability | Chức năng, endpoint, parser hoặc luồng dữ liệu có thể kích hoạt component |
| Privilege and data | Quyền tiến trình và tài sản mà component có thể tác động |
| Support status | Còn hỗ trợ, sắp hết hỗ trợ hoặc đã hết vòng đời |
| Evidence | SBOM, manifest, scanner result, image digest và thời điểm thu thập |

Phân biệt component khai báo trong manifest với component thực sự được đóng gói. Lockfile cho biết phiên bản dependency đã phân giải; SBOM của artifact cho biết nội dung được đóng gói; inventory runtime giúp xác nhận artifact đang chạy ở đâu. Kết hợp các nguồn này để giảm điểm mù.

## 4. Xác định lỗ hổng và đối chiếu phiên bản

Nguồn thông tin lỗ hổng có thể gồm advisory của nhà cung cấp, cơ sở dữ liệu CVE, cảnh báo package registry, thông báo bảo mật của dự án và kết quả công cụ SCA. Mỗi cảnh báo cần được đối chiếu với định danh component, phiên bản, phạm vi bị ảnh hưởng và điều kiện khai thác.

Không chỉ so sánh chuỗi phiên bản bằng thứ tự ký tự. Các hệ sinh thái có quy tắc versioning và backport khác nhau. Một bản phân phối hệ điều hành có thể giữ số phiên bản cũ nhưng đã backport bản vá. Hãy dùng advisory của nhà cung cấp hoặc quy tắc so sánh phiên bản phù hợp, đồng thời ghi nhận bằng chứng.

Các khái niệm cần phân biệt:

- **CVE:** mã định danh công khai cho một lỗ hổng đã được ghi nhận.
- **CWE:** phân loại dạng điểm yếu trong phần mềm, ví dụ kiểm soát truy cập không đúng hoặc xử lý đầu vào thiếu an toàn.
- **CVSS:** điểm và vector mô tả mức độ nghiêm trọng kỹ thuật của lỗ hổng theo một phiên bản tiêu chuẩn.
- **EPSS:** ước lượng xác suất khai thác một CVE trong thực tế trong một khoảng thời gian dự báo.
- **Known exploited vulnerability catalog:** danh mục các lỗ hổng được cơ quan có thẩm quyền xác nhận đang bị khai thác trong thực tế, nếu áp dụng trong phạm vi tổ chức.

Các chỉ số này hỗ trợ phân tích nhưng không thay thế đánh giá kiến trúc. CVSS cao không tự động có nghĩa mọi instance đều có thể khai thác từ Internet; CVSS thấp cũng không đảm bảo an toàn nếu component nằm trong đường tấn công quan trọng hoặc có thể dẫn đến quyền cao.

## 5. Đánh giá khả năng bị khai thác trong kiến trúc

Sau khi xác định component bị ảnh hưởng, cần trả lời liệu điều kiện khai thác có tồn tại trong môi trường đang vận hành hay không. Đánh giá theo nhiều chiều:

1. **Presence:** phiên bản bị ảnh hưởng có thực sự nằm trong artifact hoặc runtime không?
2. **Reachability:** chức năng dễ bị lỗi có được gọi bởi request, message, tệp hoặc dữ liệu do bên ngoài kiểm soát không?
3. **Exposure:** component nằm sau Internet, trong mạng nội bộ, trên endpoint quản trị hay chỉ trong build pipeline?
4. **Exploit preconditions:** kẻ tấn công cần quyền, tương tác người dùng, cấu hình hoặc điều kiện nào?
5. **Privilege:** tiến trình chạy component có quyền đọc secret, ghi dữ liệu, truy cập cloud metadata hoặc quản trị hệ thống không?
6. **Impact:** nếu khai thác thành công, tài sản nào bị ảnh hưởng và có thể di chuyển sang hệ thống nào?
7. **Compensating controls:** segmentation, sandbox, WAF, quyền hạn chế hoặc cấu hình giảm thiểu có thực sự chặn đường khai thác không?

Một component có thể nằm trong dependency tree nhưng code path bị loại khỏi artifact hoặc không được kích hoạt trong cấu hình triển khai. Đây là bằng chứng hữu ích để đánh giá reachability, nhưng cần kiểm tra lại khi build, cấu hình hoặc tính năng thay đổi. Không nên chỉ dựa vào việc scanner không tìm thấy call site để kết luận không thể khai thác.

Sơ đồ sau minh họa cách một lỗ hổng trong thư viện có thể nối điểm vào bên ngoài với tài sản nhạy cảm:

```mermaid
flowchart LR
    X[Attacker-controlled request] --> E[Public API endpoint]
    E --> P[Request parser]
    P --> L[Vulnerable library]
    L --> R[Application process]
    R --> S[Runtime secrets / sensitive data]
    style L stroke-width:3px
```

Khi component có thể xử lý dữ liệu do kẻ tấn công kiểm soát và tiến trình có quyền cao, mức ưu tiên thường tăng. Nếu thành phần chỉ có trong build tool, đường tấn công có thể bắt đầu từ source repository hoặc pipeline thay vì endpoint runtime. Hãy xác định đúng đường vào và tài sản cuối.

## 6. Ưu tiên xử lý lỗ hổng

Không nên xếp hàng xử lý chỉ theo điểm CVSS hoặc số lượng cảnh báo. Hãy kết hợp mức độ nghiêm trọng, bằng chứng khai thác, mức phơi bày, khả năng tiếp cận code path, quyền tiến trình, độ nhạy cảm tài sản và mức độ quan trọng của dịch vụ.

| Yếu tố | Câu hỏi đánh giá | Ảnh hưởng đến ưu tiên |
|---|---|---|
| Exploit status | Có bằng chứng khai thác thực tế hoặc mã khai thác công khai không? | Tăng ưu tiên khi có hoạt động khai thác đáng tin cậy |
| External exposure | Component có thể bị kích hoạt từ Internet hoặc đối tác không? | Tăng ưu tiên với điểm vào công khai |
| Reachability | Đầu vào có thể đến được chức năng bị lỗi không? | Tăng ưu tiên khi đường thực thi rõ ràng |
| Privilege | Tiến trình có quyền cao hoặc truy cập secret không? | Tăng tác động tiềm tàng |
| Asset criticality | Component nằm trong hệ thống thanh toán, danh tính hoặc dữ liệu nhạy cảm không? | Tăng ưu tiên với tài sản quan trọng |
| Blast radius | Một instance bị khai thác có thể ảnh hưởng bao nhiêu hệ thống? | Tăng ưu tiên khi phạm vi lan rộng |
| Mitigation | Có kiểm soát đã được kiểm thử chặn đường khai thác không? | Có thể giảm rủi ro tạm thời nếu bằng chứng đủ mạnh |
| Fix availability | Có bản vá, bản nâng cấp hoặc hướng dẫn giảm thiểu chính thức không? | Ảnh hưởng thời gian và cách xử lý |

Có thể dùng nhóm ưu tiên vận hành như khẩn cấp, cao, trung bình và thấp, nhưng cần định nghĩa tiêu chí và thời hạn nội bộ cho từng nhóm. Nếu một lỗ hổng có dấu hiệu đang bị khai thác và ảnh hưởng đến dịch vụ công khai, cần đánh giá ngay biện pháp cô lập hoặc giảm phơi bày trong khi chuẩn bị bản vá.

Ghi lại lý do ưu tiên để người xử lý và người chấp nhận rủi ro hiểu được quyết định. Nếu giảm mức ưu tiên do component không reachable, phải lưu bằng chứng về artifact, cấu hình và code path đã kiểm tra, cùng điều kiện cần rà soát lại.

## 7. Khắc phục và giảm thiểu

Chọn biện pháp dựa trên khả năng hỗ trợ của nhà cung cấp và tác động vận hành:

- **Upgrade hoặc patch:** chuyển sang phiên bản đã sửa theo advisory; xác nhận phiên bản đích và các dependency liên quan.
- **Remove:** gỡ component không còn cần thiết để giảm bề mặt tấn công và chi phí bảo trì.
- **Replace:** thay bằng component được duy trì và có chức năng tương đương khi không có bản vá khả dụng.
- **Reconfigure:** tắt chức năng dễ bị lỗi, loại endpoint quản trị khỏi vùng công khai hoặc áp dụng cấu hình an toàn theo khuyến nghị.
- **Isolate:** giới hạn mạng, quyền tiến trình, filesystem, syscall hoặc khả năng truy cập secret để giảm tác động.
- **Virtual patching:** dùng WAF, rule hoặc lớp bảo vệ khác để chặn mẫu khai thác đã hiểu rõ trong thời gian chờ bản vá.
- **Retire:** ngừng dịch vụ hoặc thiết bị đã hết hỗ trợ khi không thể kiểm soát rủi ro ở mức chấp nhận được.

Biện pháp tạm thời phải có chủ sở hữu, phạm vi áp dụng, bằng chứng kiểm thử, thời hạn hết hiệu lực và kế hoạch thay thế. WAF hoặc rule chặn không sửa lỗi trong component và có thể không bao phủ mọi đường khai thác.

Khi nâng cấp, kiểm tra tương thích API, thay đổi cấu hình, migration dữ liệu, license, dependency bắc cầu và ảnh hưởng hiệu năng. Tạo artifact mới từ nguồn đã kiểm soát, quét lại SBOM, chạy kiểm thử phù hợp và triển khai theo quy trình rollback. Không sửa trực tiếp package đã cài trên production nếu điều đó làm mất khả năng tái tạo artifact.

## 8. Ngăn component dễ bị tổn thương đi vào bản build

Kiểm soát cần được đặt trong toàn bộ vòng đời phát triển và phân phối:

### Chọn nguồn và dependency

- Dùng registry và repository đã được phê duyệt; hạn chế nguồn package tùy ý.
- Kiểm tra tên, nhà cung cấp, lịch sử và tính chính thống của package trước khi thêm dependency mới.
- Dùng lockfile và quy tắc pin phiên bản phù hợp; cập nhật có kiểm soát thay vì để dependency tự thay đổi không được rà soát.
- Rà soát dependency bắc cầu và loại bỏ gói không cần thiết.
- Theo dõi trạng thái bảo trì, chính sách phát hành và thông báo bảo mật của dự án.

### Bảo vệ pipeline và artifact

- Tách quyền giữa người viết mã, người phê duyệt, hệ thống build và người phát hành.
- Hạn chế quyền của build runner, không để job không tin cậy truy cập signing key hoặc production secret.
- Tạo SBOM gắn với artifact và lưu lại digest, nguồn build, commit, dependency lock và kết quả kiểm tra.
- Xác minh chữ ký và provenance của artifact trước khi đưa vào registry hoặc triển khai.
- Dùng quy tắc admission hoặc policy để chặn artifact có lỗ hổng vượt ngưỡng đã định nghĩa.
- Quét image nền và gói hệ điều hành, không chỉ dependency ứng dụng.

### Duy trì sau khi triển khai

Theo dõi advisory mới và đối chiếu với SBOM của các bản phát hành đang chạy. Khi component được cập nhật, thay thế hoặc hết hỗ trợ, cập nhật inventory và đánh giá lại đường tấn công. Kiểm tra cả image cũ còn chạy, bản sao ở vùng dự phòng và thiết bị ngoại tuyến sẽ kết nối lại sau này.

## 9. Ví dụ: thư viện xử lý tệp trong API công khai

Một dịch vụ nhận tệp đính kèm từ khách hàng và dùng thư viện bên thứ ba để giải nén. Scanner phát hiện phiên bản thư viện có lỗ hổng xử lý tên đường dẫn trong archive. Chỉ biết CVE và phiên bản chưa đủ để xác định tác động; cần xem luồng thực tế.

**Đường dữ liệu:** người dùng tải tệp lên API, tệp được lưu tạm, worker đọc archive bằng thư viện bị ảnh hưởng, sau đó ghi tệp đã giải nén vào thư mục xử lý. Nếu thư viện cho phép đường dẫn tương đối thoát khỏi thư mục đích, dữ liệu có thể ghi đè file ngoài vùng cho phép.

**Đánh giá:** endpoint công khai nhận dữ liệu do người dùng kiểm soát; worker gọi chức năng giải nén; tiến trình có quyền ghi vào thư mục dùng chung. Điều kiện khai thác có thể tồn tại nếu không kiểm tra đường dẫn archive và phiên bản thư viện chưa được vá. Tác động phụ thuộc quyền filesystem của worker và các service đọc file sau đó.

**Xử lý:** nâng cấp lên phiên bản đã sửa, xác minh advisory và lockfile, tạo image mới, quét lại SBOM, kiểm thử archive có tên đường dẫn bất thường trong môi trường an toàn. Đồng thời, giải nén vào thư mục riêng với quyền tối thiểu, chuẩn hóa đường dẫn sau khi resolve và xác nhận đường dẫn cuối vẫn nằm trong thư mục đích. Giới hạn kích thước, số lượng entry và tỷ lệ nén để giảm nguy cơ cạn tài nguyên.

```text
for each archive_entry in archive:
    candidate = resolve(extraction_root, archive_entry.name)

    if not path_is_within(candidate, extraction_root):
        reject_entry()
        continue

    if entry_size(candidate) > MAX_ENTRY_SIZE:
        reject_entry()
        continue

    extract_to_restricted_directory(archive_entry, candidate)
```

Pseudocode trên chỉ minh họa kiểm tra đường dẫn và giới hạn kích thước. Triển khai thật cần xử lý symlink, race condition, tên tệp theo hệ điều hành, archive lồng nhau và tổng kích thước giải nén. Biện pháp kiểm tra đầu vào bổ sung giúp giảm rủi ro, nhưng việc nâng cấp component vẫn cần được hoàn thành.

## 10. Xác minh sau khắc phục và quản lý ngoại lệ

Một ticket khắc phục nên liên kết CVE hoặc advisory, component ID, phiên bản bị ảnh hưởng, artifact, service, chủ sở hữu, đường tấn công, mức ưu tiên, biện pháp và thời hạn. Sau khi sửa, xác minh:

1. Artifact mới thực sự chứa phiên bản đã vá hoặc không còn component bị ảnh hưởng.
2. Image và instance cũ đã được thay thế, dừng hoặc cách ly; không còn bản sao triển khai bị bỏ sót.
3. Scanner/SBOM sau build phản ánh trạng thái mới và không còn cảnh báo tương ứng, hoặc giải thích rõ nếu scanner không nhận diện được backport.
4. Kiểm thử hồi quy xác nhận chức năng hợp lệ vẫn hoạt động.
5. Kiểm thử bảo mật xác nhận đường khai thác đã bị loại bỏ hoặc bị chặn bằng kiểm soát có bằng chứng.
6. Inventory, owner, exception và lịch rà soát được cập nhật.

Nếu chưa thể vá, tạo ngoại lệ có thời hạn. Ngoại lệ cần ghi rõ component và phiên bản, môi trường, tài sản, lý do, rủi ro còn lại, biện pháp bù, người phê duyệt, ngày hết hạn và điều kiện thu hồi. Rà soát lại khi có exploit mới, thay đổi exposure, thay đổi quyền hoặc bản vá mới. Ngoại lệ hết hạn phải được xử lý hoặc phê duyệt lại theo quy trình.

## 11. Kiểm thử và giám sát quản lý component

Kiểm thử quy trình quản lý component bằng các tình huống:

1. Thêm dependency trực tiếp và dependency bắc cầu có advisory đã biết; xác nhận công cụ phát hiện đúng phiên bản và artifact.
2. Đưa một package từ registry không được phê duyệt vào thử nghiệm; xác nhận policy nguồn package chặn hoặc yêu cầu review.
3. Build image có package hệ điều hành lỗi thời; xác nhận image scanner và policy phát hành phát hiện.
4. Thay dependency lockfile nhưng không cập nhật SBOM; xác nhận pipeline phát hiện artifact metadata không nhất quán.
5. Triển khai bản vá lên một nhóm instance; xác nhận inventory phân biệt instance đã cập nhật và instance cũ còn chạy.
6. Tạo ngoại lệ có thời hạn; xác nhận cảnh báo trước khi hết hạn và yêu cầu rà soát khi có bằng chứng khai thác mới.
7. Thu hồi hoặc thay thế một package hết hỗ trợ; xác nhận không còn bản build hoặc môi trường chạy phụ thuộc vào package cũ.

Theo dõi các chỉ số như tỷ lệ artifact có SBOM, tỷ lệ component có owner, số lỗ hổng theo mức ưu tiên và tuổi tồn tại, thời gian từ phát hiện đến khắc phục, số ngoại lệ quá hạn, số image cũ còn chạy và tỷ lệ build bị policy chặn. Chỉ số cần gắn với phạm vi artifact và môi trường để tránh báo cáo tổng hợp che khuất các dịch vụ quan trọng.

## 12. Checklist quản lý vulnerable component

- [ ] Có inventory và SBOM gắn với artifact hoặc bản phát hành cụ thể.
- [ ] Dependency trực tiếp, bắc cầu, runtime, build-time, image và firmware được xem xét.
- [ ] Component có định danh, phiên bản, nguồn, vị trí triển khai và owner.
- [ ] Advisory được đối chiếu đúng hệ sinh thái, quy tắc versioning và backport.
- [ ] Đánh giá presence, reachability, exposure, exploit preconditions, privilege và impact.
- [ ] Ưu tiên dựa trên bằng chứng khai thác và bối cảnh tài sản, không chỉ dựa vào một điểm số.
- [ ] Có quy trình patch, upgrade, remove, replace, isolate hoặc retire.
- [ ] Pipeline kiểm soát registry, lockfile, quyền build, SBOM, provenance và artifact signature.
- [ ] Image và instance đang chạy được đối chiếu với bản phát hành đã sửa.
- [ ] Ngoại lệ có chủ sở hữu, biện pháp bù, thời hạn và điều kiện rà soát.
- [ ] Sau khắc phục có full verification, cập nhật inventory và kiểm thử hồi quy.
- [ ] Có giám sát advisory mới, component hết hỗ trợ và lỗ hổng đang bị khai thác.

## Kết luận

Quản lý vulnerable component bắt đầu từ việc biết chính xác phần mềm nào đang được build và triển khai. Sau đó, đối chiếu advisory với phiên bản, xác định code path và mức phơi bày, đánh giá quyền cùng tài sản có thể bị ảnh hưởng rồi ưu tiên xử lý theo rủi ro thực tế. SBOM, kiểm soát pipeline, bản vá có thể tái tạo và xác minh sau triển khai giúp giảm khả năng một dependency bị lỗi trở thành đường tấn công vào hệ thống.
