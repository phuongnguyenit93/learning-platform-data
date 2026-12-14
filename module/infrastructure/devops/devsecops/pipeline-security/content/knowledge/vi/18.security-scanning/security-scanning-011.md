# Cập nhật công cụ và dữ liệu kiểm tra có quản lý nguồn

Trong module **DEVSECOPS_PIPELINE_SECURITY**, kết quả security scanning phụ thuộc trực tiếp vào phiên bản scanner, plugin, rule set, policy bundle và dữ liệu lỗ hổng được nạp tại thời điểm kiểm tra. Một scanner không đổi nhưng vulnerability database được cập nhật có thể tạo thêm finding; một rule pack mới có thể thay đổi cách phân tích; một plugin bị thay thế có thể thực thi mã trong runner; và một bản scanner mới có thể thay đổi định dạng report hoặc logic gate. Vì vậy, cập nhật công cụ và dữ liệu kiểm tra là một phần của chuỗi cung ứng phần mềm, cần được quản lý nguồn, xác minh tính toàn vẹn, kiểm thử tương thích và lưu bằng chứng.

Không nên để mỗi job tự tải phiên bản mới nhất của scanner hoặc rule database từ Internet rồi chạy ngay trong pipeline phát hành. Cách làm đó khiến kết quả giữa các lần build khó tái lập, mở đường cho nội dung cập nhật bị thay thế và có thể làm thay đổi quyết định release mà không có review. Thay vào đó, tổ chức cần xác định nguồn cập nhật được phép, pin phiên bản/digest, lưu snapshot có thể truy vấn, triển khai theo giai đoạn và có khả năng rollback.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt scanner binary/image, plugin, rule set, policy bundle và vulnerability intelligence data.
- Xác định nguồn chính thức, mirror và cơ chế xác minh cho từng loại nội dung cập nhật.
- Pin scanner/tool bằng version và digest; xác minh chữ ký hoặc nguồn phát hành trước khi sử dụng.
- Quản lý snapshot của vulnerability database, rule set và policy để giải thích kết quả scan.
- Đánh giá freshness, độ trễ cập nhật và tác động của dữ liệu mới tới security gate.
- Kiểm thử cập nhật trong môi trường thử nghiệm trước khi triển khai rộng.
- Thiết kế rollback, exception và quy trình xử lý khi nguồn cập nhật bị xâm nhập.
- Lưu bằng chứng về nguồn, phiên bản, digest, thời điểm và quyết định cập nhật.

## 1. Những thành phần nào cần được quản lý cập nhật?

Một hệ thống scanning thường có nhiều thành phần độc lập. Chỉ ghi phiên bản scanner là chưa đủ để tái tạo kết quả.

| Thành phần | Nội dung | Rủi ro khi cập nhật không kiểm soát |
|---|---|---|
| Scanner engine | Binary, container image hoặc dịch vụ phân tích source/image/API | Mã thực thi mới, thay đổi parser, rule execution hoặc định dạng report. |
| Plugin/extension | Module mở rộng hệ sinh thái, framework hoặc định dạng file | Plugin có thể chạy mã trong runner, truy cập file và network. |
| Rule set | Quy tắc SAST, IaC, secret, container hoặc cấu hình | Finding mới, thay đổi severity, false positive hoặc bỏ sót rule. |
| Vulnerability database | CVE, advisory, package metadata, exploitability và severity | Kết quả SCA/image scan thay đổi theo dữ liệu mới hoặc dữ liệu sai. |
| Malware/signature database | Dấu hiệu nhận diện file hoặc hành vi độc hại | Có thể bỏ sót mẫu mới hoặc tạo cảnh báo sai nếu feed bị lỗi. |
| License policy data | License identifier, exception và policy classification | Quyết định phân phối package có thể thay đổi. |
| Policy bundle | Ngưỡng severity, allowlist/denylist, exception và gate logic | Thay đổi trực tiếp quyết định pass/fail hoặc điều kiện phát hành. |
| Scanner configuration | Profile, include/exclude, timeout, target và auth context | Thay đổi coverage hoặc mức độ chủ động mà không được nhận biết. |
| Runtime/browser/toolchain | Browser engine, parser, OS package và runtime hỗ trợ scanner | Thay đổi hành vi scan, tương thích hoặc bề mặt tấn công của chính scanner. |

Các thành phần này có chu kỳ phát hành và mức độ tin cậy khác nhau. Scanner image có thể được phát hành theo version; vulnerability feed có thể cập nhật nhiều lần mỗi ngày; policy bundle có thể thay đổi theo quyết định nội bộ. Cần quản lý từng loại theo cơ chế phù hợp, nhưng tất cả phải có định danh và lịch sử.

## 2. Vì sao phải quản lý nguồn cập nhật?

Scanner và dữ liệu của nó thường chạy trong môi trường có quyền đọc source, package, artifact và report. Nếu nguồn cập nhật bị chiếm quyền, nội dung độc hại có thể được thực thi trong runner hoặc dữ liệu giả có thể khiến security gate đưa ra quyết định sai.

Các rủi ro chính:

- **Tool substitution:** image hoặc binary scanner bị thay bằng nội dung khác nhưng vẫn dùng cùng tag/version.
- **Plugin compromise:** plugin mới thực thi script hoặc tải thêm mã trong lúc scan.
- **Rule tampering:** rule độc hại đọc file ngoài phạm vi, gửi dữ liệu ra ngoài hoặc bỏ qua lỗi quan trọng.
- **Feed poisoning:** advisory giả, severity sai hoặc package metadata bị sửa làm sai kết quả SCA.
- **Policy drift:** threshold hoặc suppression thay đổi mà không có approval.
- **Uncontrolled freshness:** mỗi job tải snapshot khác nhau, khiến cùng một commit có kết quả không nhất quán.
- **Rollback failure:** không thể quay về database/rule version trước khi phát hiện bản cập nhật lỗi.
- **Source ambiguity:** không xác định được bản cập nhật đến từ vendor, mirror hay một URL không được phê duyệt.

Quản lý nguồn không chỉ là dùng HTTPS. TLS bảo vệ kết nối tới endpoint; nó không tự chứng minh nội dung được phát hành bởi đúng nhà cung cấp hoặc đúng người duy trì. Cần kết hợp nguồn allowlist, chữ ký/checksum khi có, digest bất biến, audit và kiểm tra nội dung.

## 3. Xây dựng danh mục nguồn cập nhật được phép

Trước khi cấu hình tự động cập nhật, lập danh mục cho từng thành phần. Không dùng một danh sách domain chung cho mọi scanner và mọi loại dữ liệu.

Một hồ sơ nguồn nên có:

- Tên sản phẩm/thành phần và loại nội dung được tải.
- Vendor hoặc tổ chức duy trì upstream.
- Repository, registry, feed endpoint hoặc release channel chính thức.
- Namespace/project và hostname được phép.
- Cơ chế xác thực, TLS và chữ ký/checksum được cung cấp.
- Người sở hữu tích hợp và nhóm chịu trách nhiệm vận hành.
- Tần suất cập nhật, mức độ quan trọng và freshness target.
- Quy trình mirror/cache và nơi lưu snapshot nội bộ.
- Kênh thông báo security advisory hoặc incident của vendor.
- Cách thu hồi, quarantine và chuyển sang nguồn dự phòng.

Ví dụ nguồn có thể gồm registry container của vendor, release repository có ký, feed vulnerability chính thức, repository rule pack nội bộ hoặc mirror được quản trị. Tên nguồn phải được xác nhận theo tài liệu hiện hành của sản phẩm; không suy ra endpoint từ tên miền gần giống hoặc bài viết không chính thức.

### Allowlist và kiểm soát redirect

Chỉ cho phép scanner updater truy cập endpoint đã được phê duyệt. Nếu vendor dùng CDN hoặc redirect, xác định trước domain phụ cần thiết và kiểm tra certificate/hostname. Không tự động theo redirect tới host bất kỳ. Chặn truy cập trực tiếp từ runner tới Internet nếu policy yêu cầu updater phải đi qua proxy/mirror nội bộ.

Nếu vendor thay đổi endpoint, thực hiện change review và cập nhật allowlist có kiểm soát. Không giải quyết lỗi kết nối bằng cách cho phép wildcard domain rộng hoặc tắt TLS verification.

## 4. Xác minh tính toàn vẹn và nguồn gốc của scanner

Scanner engine, plugin và browser/runtime hỗ trợ là mã thực thi. Trước khi đưa bản mới vào runner, xác minh nguồn phát hành và nội dung.

Thứ tự kiểm tra tham khảo:

1. Lấy release từ repository/registry được phê duyệt.
2. Ghi version, release ID, platform và digest của binary/image.
3. Xác minh chữ ký của vendor hoặc publisher nếu có.
4. Xác minh certificate identity, key fingerprint hoặc signer theo trust policy.
5. So checksum với giá trị lấy từ kênh có độ tin cậy phù hợp.
6. Đối chiếu release notes, changelog và security advisory.
7. Kiểm tra SBOM/provenance nếu nhà cung cấp công bố.
8. Quét chính scanner image/binary theo policy nội bộ.
9. Lưu bản đã xác minh vào mirror hoặc artifact store nội bộ.
10. Chỉ cho runner sử dụng digest đã được phê duyệt.

Checksum tải cùng một file từ cùng một endpoint chỉ giúp phát hiện lỗi truyền tải; nếu endpoint bị xâm nhập, cả file và checksum có thể bị thay. Chữ ký cần được xác minh bằng trust anchor đã được quản lý độc lập. Nếu vendor không cung cấp chữ ký, ghi rõ giới hạn và dùng kiểm soát bù trừ như kênh release chính thức, TLS, digest pinning, review và mirror có audit.

### Pin theo digest thay vì tag mutable

Với container scanner, ưu tiên tham chiếu image bằng digest:

    registry.example.internal/security/scanner@sha256:<APPROVED_IMAGE_DIGEST>

Tag version giúp người vận hành đọc và tìm kiếm, nhưng tag có thể di chuyển nếu registry cho phép. Digest phải được lấy từ image đã xác minh và lưu trong cấu hình runner hoặc pipeline template được review.

Với binary, lưu SHA-256 hoặc digest tương ứng cùng version và nguồn tải. Với plugin, pin package version và integrity hash; nếu plugin được phát hành dưới dạng source, pin commit SHA và xác minh repository/tag theo policy.

## 5. Cập nhật vulnerability database và advisory feed

Vulnerability database giúp scanner liên kết package/version với CVE, vendor advisory, affected range, severity và thông tin exploitability. Dữ liệu có thể đến từ nhiều nguồn và được cập nhật liên tục.

Một snapshot dữ liệu nên ghi:

- Tên feed/provider và loại dữ liệu.
- Database version, sequence number hoặc snapshot ID nếu nguồn cung cấp.
- Thời điểm phát hành upstream và thời điểm mirror tiếp nhận.
- Thời điểm scanner import/activate snapshot.
- Digest của archive/database bundle.
- Chữ ký hoặc checksum và kết quả xác minh.
- Schema version và phiên bản importer.
- Nguồn bổ sung hoặc mapping nội bộ được kết hợp.
- Trạng thái import, validation và số lượng record.

Không phải feed nào cũng cung cấp chữ ký hoặc sequence number. Trong trường hợp đó, dùng metadata nguồn chính thức, TLS, digest snapshot nội bộ, log tiếp nhận và quy trình review. Ghi rõ mức đảm bảo thay vì tuyên bố mọi feed đều được ký.

### Nguồn dữ liệu và sự khác nhau giữa advisory

Các nguồn như NVD, OSV, GitHub Security Advisories và advisory từ nhà cung cấp có thể khác nhau về thời điểm công bố, cách biểu diễn affected version, severity và package identity. Không nên gộp chúng mà bỏ mất nguồn gốc.

Khi hợp nhất feed:

- Giữ provider/source reference của từng record.
- Chuẩn hóa package identity nhưng giữ lại định danh gốc.
- Ghi ngày phát hành, ngày sửa đổi và thời điểm mirror nhận.
- Xử lý record trùng lặp theo quy tắc rõ ràng.
- Không ghi đè advisory vendor-specific bằng dữ liệu tổng quát nếu mất thông tin affected range.
- Ghi lại cách tính severity nội bộ và dữ liệu exploitability bổ sung.

Scanner cần có khả năng giải thích finding được tạo từ record/feed nào. Khi một advisory được sửa, có thể đánh giá lại finding mà không phải suy đoán database version đã được dùng.

## 6. Freshness và độ trễ dữ liệu

Dữ liệu mới giúp phát hiện lỗ hổng mới công bố, nhưng cập nhật liên tục không kiểm soát có thể làm pipeline không ổn định. Cần đặt freshness target theo mức độ quan trọng của ứng dụng và loại dữ liệu.

Các mốc thời gian cần phân biệt:

- Upstream published time: thời điểm nhà cung cấp phát hành snapshot/advisory.
- Mirror received time: thời điểm hệ thống nội bộ nhận dữ liệu.
- Verified time: thời điểm xác minh checksum/chữ ký và nguồn.
- Imported time: thời điểm scanner nạp dữ liệu.
- Activated time: thời điểm snapshot được dùng cho scan/gate.
- Scan time: thời điểm artifact/source được kiểm tra.

Freshness không chỉ là “scanner vừa chạy”. Scanner có thể chạy hôm nay nhưng sử dụng database đã cũ nhiều ngày. Report phải ghi database snapshot/version và thời điểm activate.

### Đặt freshness target

Ví dụ mục tiêu vận hành cần được tổ chức điều chỉnh theo rủi ro:

| Loại dữ liệu | Mục tiêu tham khảo | Kiểm soát |
|---|---|---|
| Critical vendor advisory | Tiếp nhận và đánh giá khẩn theo SLA sự cố | Alert riêng, không chờ chu kỳ sync thông thường. |
| Vulnerability feed chính | Cập nhật theo lịch ngắn và theo dõi độ trễ | Mirror có giám sát, snapshot ID và cảnh báo stale. |
| Malware signature | Theo lịch vendor và nhu cầu môi trường | Xác minh nguồn, kiểm tra import và rollback. |
| SAST rule pack | Cập nhật định kỳ qua thử nghiệm | Regression corpus và review thay đổi rule. |
| Policy bundle | Chỉ phát hành theo change approval | Version bất biến, review và rollout có kiểm soát. |
| Scanner engine | Theo release/security advisory và compatibility | Pin digest, canary, regression test và rollback. |

Không dùng một SLA chung cho mọi nguồn. Một feed quan trọng có thể cần freshness tính bằng giờ; một rule pack ít thay đổi có thể cập nhật theo chu kỳ phát hành. Mục tiêu phải có owner và được đo từ upstream publication tới activation.

## 7. Quản lý rule set và policy bundle

Rule set và policy bundle có thể thay đổi trực tiếp finding và quyết định gate. Cần phân biệt:

- **Detection rule:** cách nhận diện một pattern hoặc hành vi.
- **Vulnerability intelligence:** dữ liệu về package, CVE, affected range và exploitability.
- **Policy:** cách tổ chức đánh giá finding và quyết định pass/fail/exception.
- **Suppression/allowlist:** ngoại lệ có phạm vi và thời hạn.
- **Scanner profile:** phạm vi, chế độ, timeout và tham số thực thi.

Một rule mới có thể làm tăng finding; policy mới có thể đổi finding từ warning sang blocking; suppression có thể làm finding biến mất khỏi gate. Vì vậy, các thay đổi này cần được review riêng và lưu version.

### Quản lý policy như mã nguồn

Policy nên nằm trong repository được bảo vệ bằng branch protection, CODEOWNERS và review phù hợp. Mỗi thay đổi cần:

- Mô tả mục tiêu và phạm vi.
- Rule/policy ID bị thêm, sửa hoặc xóa.
- Finding mẫu trước/sau và tác động tới repository.
- Test case positive/negative.
- Exception và suppression thay đổi.
- Người đề xuất, reviewer và approver.
- Version phát hành và ngày có hiệu lực.
- Rollback reference.

Không cho workflow PR tự sửa policy production rồi dùng chính policy mới để tự phê duyệt. Policy release cần có quyền và approval riêng với source code thông thường.

## 8. Kiểm thử cập nhật rule và database trước khi kích hoạt

Một snapshot mới có thể thêm finding hợp lệ, nhưng cũng có thể gây false positive hàng loạt do thay đổi schema, mapping package hoặc rule logic. Trước khi triển khai rộng, chạy dữ liệu mới trên một tập mẫu đã biết.

Regression corpus nên có:

- Source code có finding đã xác nhận.
- Source code sạch để đo false positive.
- Package/version có advisory đã biết.
- Package không bị ảnh hưởng để kiểm tra affected range.
- IaC manifest có cấu hình nguy hiểm và cấu hình hợp lệ.
- Secret test giả để xác nhận secret scanner.
- Container image chứa package có lỗ hổng và image đã vá.
- File malformed hoặc dữ liệu biên để kiểm tra parser.

Đánh giá:

- Finding mới và finding biến mất.
- Thay đổi severity/confidence.
- False positive/false negative đã biết.
- Thời gian scan và mức tiêu thụ tài nguyên.
- Tương thích schema/report format.
- Hành vi gate với policy hiện hành.
- Lỗi import, missing record và dữ liệu bất thường.

Không dùng một bộ mẫu nhỏ để tuyên bố scanner không có false negative. Regression corpus chỉ kiểm tra các hành vi đã biết; vẫn cần nguồn dữ liệu đa dạng, review và kiểm tra độc lập.

## 9. Rollout theo giai đoạn

Không nên thay scanner, rule set và policy trên toàn bộ repository cùng lúc nếu thay đổi có thể ảnh hưởng release. Dùng rollout theo giai đoạn để quan sát tác động.

Một quy trình tham khảo:

1. **Lab:** cài snapshot mới vào môi trường thử nghiệm, chạy regression corpus.
2. **Shadow:** chạy song song với phiên bản hiện tại, không dùng kết quả mới để chặn release.
3. **Canary:** áp dụng cho một nhóm repository hoặc project có owner tham gia.
4. **Evaluate:** so sánh finding, runtime, false positive, gate impact và coverage.
5. **Approve:** security/tool owner và nhóm chịu ảnh hưởng phê duyệt activation.
6. **Broad rollout:** triển khai theo batch, theo dõi lỗi và freshness.
7. **Retire old version:** giữ snapshot cũ trong thời hạn cần thiết để tái tạo kết quả và rollback.

Với critical advisory, có thể cần kích hoạt dữ liệu nhanh hơn quy trình thông thường. Khi đó, dùng emergency update path đã định nghĩa trước: xác minh nguồn, test tối thiểu, approval khẩn và audit sau triển khai. Không bỏ qua kiểm tra tính toàn vẹn chỉ vì cần cập nhật nhanh.

## 10. Kiểm soát plugin và extension

Plugin có thể chạy trong cùng process hoặc container với scanner và có quyền đọc source, report, token hoặc filesystem. Do đó, plugin là mã thực thi cần review như dependency quan trọng.

Kiểm soát:

- Chỉ cho phép plugin từ vendor/repository được phê duyệt.
- Pin version, digest hoặc commit SHA.
- Xác minh chữ ký/checksum nếu có.
- Review permission, network access, filesystem access và hook.
- Kiểm tra dependency bắc cầu và license.
- Chạy plugin trong sandbox nếu kiến trúc hỗ trợ.
- Tách plugin thử nghiệm khỏi scanner release.
- Lưu plugin inventory và phiên bản trong scan record.
- Theo dõi advisory/compromise notice của plugin maintainer.

Không tự động tải plugin mới nhất khi scanner khởi động. Nếu plugin bị thu hồi hoặc nguồn phát hành bị xâm nhập, quarantine plugin, xác định các job đã nạp nó và đánh giá dữ liệu source/report mà plugin có thể đã truy cập.

## 11. Cập nhật scanner engine và runtime hỗ trợ

Bản scanner mới có thể sửa lỗ hổng trong parser, thêm ngôn ngữ, đổi report schema hoặc thay đổi rule engine. Nhưng nâng version cũng có thể làm plugin không tương thích hoặc tăng thời gian scan.

Trước khi nâng:

- Đọc release notes, security advisory và breaking changes.
- Xác minh image/binary digest và signer.
- Kiểm tra SBOM/provenance của scanner nếu có.
- Đánh giá CVE trong scanner và runtime/browser engine.
- Kiểm tra plugin/API compatibility.
- Chạy regression corpus và test report parser.
- So sánh hiệu năng trên workload đại diện.
- Kiểm tra memory/CPU limit và timeout.
- Xác định migration config và cách rollback.

Với scanner chạy như container, pin base image và image digest. Với scanner cài trên runner, ưu tiên tool image riêng hoặc package được quản lý, không tự cài global package từ Internet trong mỗi job.

### Không cập nhật scanner giữa chừng trong một lần scan

Một job cần dùng cùng engine, rule set và database snapshot trong suốt lần chạy. Nếu updater thay file database trong khi scanner đang phân tích, kết quả có thể không nhất quán hoặc không tái tạo được. Hãy kích hoạt snapshot mới cho job mới; không sửa nội dung đang được job hiện tại sử dụng.

## 12. Snapshot và mirror nội bộ

Mirror giúp giảm tải upstream, kiểm soát egress và giữ lại dữ liệu để tái tạo scan. Mirror cần lưu snapshot bất biến thay vì chỉ giữ một thư mục luôn bị ghi đè.

Một snapshot record nên có:

- Provider và feed/repository ID.
- Upstream release/version/sequence nếu có.
- Digest của archive hoặc database bundle.
- Thời điểm nhận, xác minh, import và activate.
- Tool/importer version và schema version.
- Kết quả kiểm tra record count, schema và regression test.
- Người/workload thực hiện update.
- Trạng thái current, previous, quarantined hoặc revoked.

Runner chỉ nên đọc snapshot đã activate. Updater có quyền ghi vùng staging riêng; sau khi xác minh và phê duyệt mới promote snapshot sang vùng read-only cho scanner. Không cho job PR ghi hoặc thay đổi database dùng bởi release scan.

### Replication và cache

Nếu snapshot được replicate tới nhiều vùng, xác minh digest ở từng destination. Cache key cần gắn với snapshot ID/digest, không chỉ tên latest. Khi mirror lỗi, dùng snapshot gần nhất còn được phép theo freshness policy hoặc dừng gate; không tự chuyển sang URL bất kỳ.

## 13. Quản lý policy version và kết quả scan

Một report cần đủ metadata để giải thích tại sao finding xuất hiện hoặc biến mất. Tối thiểu nên ghi:

- Scanner engine version và image/binary digest.
- Plugin/extension name, version và digest.
- Rule pack version/digest.
- Vulnerability database snapshot ID/digest và activation time.
- Policy bundle version/digest.
- Scanner profile/config version.
- Source commit hoặc artifact digest.
- Scan start/end time và runner identity.
- Report schema/version và trạng thái hoàn tất.
- Gate decision và exception reference.

Nếu report chỉ ghi scanner version mà không ghi database/rule/policy version, tổ chức không thể tái tạo chính xác kết quả khi các thành phần này thay đổi độc lập.

### Phân biệt finding thay đổi do code và do intelligence

Khi finding mới xuất hiện, xác định nguyên nhân:

- Source/dependency/artifact thay đổi.
- Vulnerability database có advisory mới hoặc affected range được sửa.
- Rule pack thay đổi.
- Policy threshold hoặc suppression thay đổi.
- Scanner engine thay đổi parser hoặc logic.

Lưu diff giữa hai snapshot và giải thích lý do finding được thêm, xóa hoặc đổi severity. Điều này giúp tránh quy kết nhầm cho commit mới hoặc bỏ qua advisory mới chỉ vì source không thay đổi.

## 14. Freshness gate và xử lý dữ liệu stale

Nếu vulnerability database quá cũ, scanner có thể bỏ sót lỗ hổng mới. Nếu policy bundle quá cũ, gate có thể không phản ánh yêu cầu hiện hành. Cần có freshness gate riêng.

Ví dụ policy:

- Critical advisory feed quá freshness target: cảnh báo khẩn và yêu cầu xác minh nguồn dự phòng.
- Vulnerability database vượt tuổi tối đa: không cho release production nếu policy yêu cầu dữ liệu mới.
- Rule pack không đạt baseline version: yêu cầu cập nhật trước khi scan.
- Policy bundle không có chữ ký/approval hợp lệ: từ chối sử dụng.
- Snapshot import lỗi hoặc thiếu dữ liệu: trạng thái unavailable, không coi là scan sạch.

Mốc tuổi phải được cấu hình theo nguồn và mức rủi ro. Không đặt một số giờ tùy ý rồi áp dụng cho mọi hệ thống. Ghi rõ cách tính freshness từ upstream publication hoặc modified time; tránh nhầm thời điểm mirror tải lại một dữ liệu cũ với thời điểm dữ liệu thực sự được cập nhật.

### Khi upstream gián đoạn

Nếu upstream không khả dụng, dùng snapshot cuối cùng đã xác minh trong giới hạn freshness được policy cho phép. Báo cáo phải nêu snapshot age và trạng thái feed. Nếu vượt giới hạn, dừng gate bắt buộc hoặc yêu cầu exception có thời hạn. Không dùng dữ liệu cũ mà báo cáo như thể đã cập nhật thành công.

## 15. Phân biệt lỗi cập nhật với thay đổi finding hợp lệ

Một snapshot mới có thể làm finding tăng mạnh. Điều đó không nhất thiết là lỗi: feed mới có thể thêm CVE hoặc sửa affected range. Ngược lại, finding giảm đột ngột có thể là do rule bị xóa, feed import thiếu hoặc mapping sai.

Khi số liệu thay đổi bất thường:

1. So snapshot ID/digest và thời điểm upstream.
2. Kiểm tra import log, record count và schema validation.
3. So finding theo package/rule/CVE trước và sau.
4. Kiểm tra thay đổi severity, affected range và package identifier.
5. Đối chiếu với advisory vendor hoặc nguồn độc lập.
6. Chạy regression corpus và scan lại mẫu đại diện.
7. Xác định thay đổi do dữ liệu, rule, engine hay policy.
8. Nếu nghi feed bị poisoning hoặc import lỗi, quarantine snapshot và giữ snapshot trước.

Không tự động hạ severity hoặc xóa finding hàng loạt để làm pipeline xanh. Cần có giải thích và review cho thay đổi ảnh hưởng gate.

## 16. Cập nhật tự động có kiểm soát

Automation có thể tải release metadata, phát hiện version mới, tạo pull request và chạy regression test. Tuy nhiên, không nên để automation tự thay đổi production scanner/policy mà không có cơ chế xác minh và approval phù hợp.

Automation có thể:

- Kiểm tra release mới từ nguồn allowlist.
- Tải vào staging mirror.
- Xác minh signature/checksum và tính digest.
- Tạo snapshot bất biến.
- Chạy scanner regression corpus và compatibility tests.
- So sánh finding/gate impact với snapshot hiện tại.
- Tạo pull request cập nhật version/digest/policy reference.
- Gửi cảnh báo khi feed stale hoặc vendor phát hành security fix.
- Promote sau approval theo rollout policy.

Automation không nên:

- Chấp nhận mọi tag latest hoặc URL tùy ý.
- Bỏ qua lỗi chữ ký/checksum.
- Tự sửa suppression để giảm finding.
- Cấp quyền admin registry hoặc runner cho updater.
- Thay database đang được job release sử dụng.
- Xóa snapshot cũ ngay sau khi cập nhật.
- Đánh dấu PASS khi updater hoặc import job thất bại.

### Tách updater khỏi scanner job

Updater có quyền tải và ghi snapshot vào staging. Scanner job chỉ đọc snapshot đã activate. Việc tách này giảm khả năng source đang được scan có thể sửa dữ liệu scanner dùng để quyết định gate.

## 17. Ví dụ quy trình cập nhật snapshot có kiểm soát

Ví dụ shell sau minh họa cách ghi nhận digest và so sánh với giá trị được xác minh trước khi promote snapshot. Đây là pseudoworkflow; lệnh tải, xác minh chữ ký và import cần được thay bằng công cụ chính thức của sản phẩm.

    set -euo pipefail

    UPDATE_SOURCE="https://feeds.example.internal/security/dbundle.tar"
    STAGING_FILE="staging/dbundle.tar"
    EXPECTED_SHA256="REPLACE_WITH_APPROVED_DIGEST"

    ./trusted-tools/fetch-approved-feed \
      --source "$UPDATE_SOURCE" \
      --output "$STAGING_FILE"

    printf '%s  %s\n' "$EXPECTED_SHA256" "$STAGING_FILE" | sha256sum --check

    ./trusted-tools/validate-feed \
      --input "$STAGING_FILE" \
      --schema approved-schema.json

    ./trusted-tools/import-to-versioned-snapshot \
      --input "$STAGING_FILE" \
      --staging-id "snapshot-candidate"

    ./trusted-tools/run-scanner-regression \
      --snapshot "snapshot-candidate" \
      --corpus "security-regression-corpus"

    ./trusted-tools/promote-snapshot \
      --snapshot "snapshot-candidate" \
      --approval "CHANGE_APPROVAL_ID"

Trong ví dụ, digest kỳ vọng phải được lấy từ nguồn xác minh độc lập hoặc release record đã được phê duyệt. Nếu feed không có checksum/chữ ký chính thức, không được tự tạo EXPECTED_SHA256 từ chính file vừa tải rồi coi đó là xác minh nguồn; hãy ghi giới hạn và áp dụng kiểm soát bù trừ. Công cụ import/regression/promote phải được pin và bảo vệ; approval ID phải được xác minh bởi control plane chứ không chỉ là chuỗi do job cung cấp.

## 18. Rollback scanner, rule set và database

Rollback cần được chuẩn bị trước khi cập nhật. Nếu bản mới làm scanner crash, thay đổi report schema, gây false positive hàng loạt hoặc làm mất advisory, cần quay lại một snapshot đã biết.

Yêu cầu:

- Giữ ít nhất một snapshot trước đó đã được xác minh.
- Giữ scanner image/binary digest và plugin version tương ứng.
- Lưu policy bundle và config version tương thích.
- Ghi quan hệ giữa scanner engine, rule schema và database schema.
- Có lệnh/automation kích hoạt snapshot cũ theo approval.
- Kiểm tra report parser và gate sau rollback.
- Ghi rõ khoảng thời gian scan bị ảnh hưởng.
- Re-scan artifact/release bị ảnh hưởng nếu quyết định gate có thể sai.

Không rollback vulnerability database chỉ để làm finding biến mất. Rollback là biện pháp khôi phục khi bản cập nhật lỗi kỹ thuật hoặc dữ liệu không đáng tin; advisory hợp lệ vẫn cần được xử lý bằng remediation hoặc exception có kiểm soát.

Nếu một bản feed bị nghi poisoning, giữ bản đó ở trạng thái quarantined để điều tra; không xóa bằng chứng. Cần xác định các report và release đã sử dụng snapshot bị ảnh hưởng.

## 19. Ứng phó khi nguồn cập nhật bị xâm nhập

Khi vendor thông báo compromise, chữ ký không hợp lệ, digest thay đổi bất thường hoặc rule/feed có hành vi đáng ngờ, xử lý như một sự cố chuỗi cung ứng.

1. Dừng promote snapshot hoặc scanner version nghi vấn.
2. Quarantine package/image/feed và giữ digest, signature, metadata, log.
3. Xác minh advisory qua kênh độc lập và thông báo của vendor.
4. Xác định updater identity, runner và repository đã nhận nội dung.
5. Xác định scanner job nào đã chạy plugin/tool/feed đó.
6. Kiểm tra network egress, file access và secret mà updater/scanner có thể đọc.
7. Thu hồi token/credential có khả năng bị lộ.
8. Quay về scanner/snapshot đã xác minh nếu an toàn và policy cho phép.
9. Chạy lại các scan quan trọng với dữ liệu tin cậy; đánh giá release decision bị ảnh hưởng.
10. Cập nhật allowlist, trust anchor, mirror và quy trình review.
11. Ghi incident report, artifact/report liên quan và biện pháp phòng ngừa.

Nếu scanner có quyền đọc source hoặc report nhạy cảm, cần đánh giá khả năng dữ liệu đã bị truy cập hoặc gửi ra ngoài. Không chỉ thay image digest rồi coi sự cố đã kết thúc.

## 20. Quản lý thay đổi policy và suppression

Policy có thể ảnh hưởng trực tiếp tới quyết định release. Thay đổi threshold, severity mapping, allowlist, suppression hoặc exception cần được xem như một thay đổi bảo mật có ảnh hưởng rộng.

Quy trình review:

- Ghi policy ID/version và nội dung diff.
- Mô tả finding hoặc workflow bị ảnh hưởng.
- Chạy test policy trên tập finding mẫu.
- So sánh gate decision trước/sau.
- Kiểm tra exception có bị mở rộng hoặc kéo dài ngoài ý muốn.
- Yêu cầu reviewer độc lập cho thay đổi critical/release policy.
- Ký hoặc phát hành policy bundle bất biến.
- Triển khai canary và lưu audit.
- Có rollback reference và expiry cho exception.

Không để scanner updater thay đổi policy chỉ vì vendor đề xuất severity mapping mới. Dữ liệu vendor là đầu vào; policy chấp nhận của tổ chức vẫn cần owner và approval.

## 21. Báo cáo và audit về cập nhật

Mỗi lần cập nhật nên tạo record để trả lời: nội dung nào thay đổi, đến từ đâu, ai phê duyệt, đã kiểm tra ra sao và pipeline nào đã sử dụng.

Một update record nên gồm:

- Component type/name và version cũ/mới.
- Upstream source, repository/feed ID và release reference.
- Digest trước/sau, signature/signer và verification result.
- Snapshot ID, schema version và timestamp nhận/import/activate.
- Scanner/plugin/rule/policy version liên quan.
- Regression corpus version và kết quả test.
- Finding/gate impact summary.
- Change request, owner, reviewer và approver.
- Rollout group, activation time và rollback reference.
- Các scan run đã sử dụng phiên bản mới.

Audit log phải được lưu ở hệ thống độc lập với updater và runner. Không cho updater xóa lịch sử snapshot hoặc sửa report của lần scan trước. Nếu report cần được tái tạo, giữ snapshot scanner/data/policy tương ứng trong thời hạn phù hợp với retention của artifact.

## 22. Chỉ số vận hành

Theo dõi chất lượng và độ tin cậy của quá trình cập nhật:

- Tuổi của vulnerability database và rule pack so với freshness target.
- Độ trễ từ upstream publication tới mirror receive, verification và activation.
- Tỷ lệ update có chữ ký/checksum/provenance được xác minh.
- Số update bị quarantine hoặc rollback.
- Số lỗi import, schema mismatch và regression failure.
- Thay đổi finding/severity/gate decision sau mỗi update.
- Tỷ lệ scanner job ghi nhận đầy đủ engine, plugin, rule, database và policy version.
- Số job tải trực tiếp từ upstream thay vì mirror đã phê duyệt.
- Số exception phát sinh do scanner/feed unavailable hoặc stale.
- Thời gian xử lý security update khẩn cấp.

Không đặt mục tiêu freshness bằng cách bỏ qua integrity check. Một feed rất mới nhưng chưa xác minh có thể nguy hiểm hơn snapshot cũ vẫn nằm trong giới hạn policy. Theo dõi cả freshness và trust status.

## 23. Checklist cập nhật công cụ và dữ liệu kiểm tra có quản lý nguồn

- [ ] Đã lập danh mục scanner engine, plugin, rule set, vulnerability feed, policy bundle và runtime hỗ trợ.
- [ ] Mỗi loại có upstream/repository/feed được allowlist, owner và quy trình cập nhật.
- [ ] Redirect, TLS, certificate và network egress được kiểm soát; không dùng endpoint tùy ý.
- [ ] Scanner binary/image được pin bằng version và digest; chữ ký/checksum được xác minh theo khả năng nguồn.
- [ ] Plugin được pin, review permission/dependency và không tự tải latest khi job chạy.
- [ ] Vulnerability snapshot có provider, ID/version, digest, schema, thời điểm nhận/import/activate và verification status.
- [ ] Rule/policy bundle có version bất biến, review, test case và approval riêng.
- [ ] Freshness target được xác định theo nguồn/rủi ro; stale/unavailable được thể hiện rõ.
- [ ] Updater ghi vào staging; scanner chỉ đọc snapshot đã activate.
- [ ] Regression corpus kiểm tra finding, false positive, schema, hiệu năng và gate impact.
- [ ] Rollout có lab, shadow/canary, approval và theo dõi trước khi triển khai rộng.
- [ ] Scanner/data/policy version được ghi vào mọi scan report.
- [ ] Update snapshot không thay đổi giữa một lần scan đang chạy.
- [ ] Có snapshot cũ, scanner image và policy reference để rollback.
- [ ] Nguồn nghi bị xâm nhập được quarantine; credential và scan run liên quan được rà soát.
- [ ] Audit độc lập ghi source, digest, signer, approval, activation và các scan run sử dụng bản cập nhật.
- [ ] Exception cho stale feed hoặc unavailable scanner có owner, lý do, compensating control và expiry.

Nếu một mục chưa đạt, ghi rõ thành phần, nguồn, snapshot/version, mức ảnh hưởng đến scan và gate, owner cùng thời hạn khắc phục. Ưu tiên cập nhật có thể thực thi mã trong runner, thay đổi policy release hoặc làm mất khả năng phát hiện vulnerability nghiêm trọng.

## Kết luận

Cập nhật scanner và dữ liệu kiểm tra là một thay đổi trong chuỗi cung ứng bảo mật. Hãy quản lý riêng engine, plugin, rule set, vulnerability database và policy; xác định nguồn được phép, pin digest, xác minh chữ ký/checksum khi có, lưu snapshot bất biến và ghi rõ thời điểm dữ liệu được kích hoạt. Cập nhật cần qua regression test, shadow/canary, approval và có rollback; mỗi report phải ghi đầy đủ phiên bản công cụ, rule, database và policy để giải thích kết quả. Khi freshness được đo cùng với tính toàn vẹn và nguồn gốc, pipeline có thể tiếp nhận intelligence mới kịp thời mà vẫn giữ được tính nhất quán, khả năng kiểm toán và độ tin cậy của security gate.
