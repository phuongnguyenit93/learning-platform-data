# Giới hạn của việc chỉ thêm nhiều công cụ mà thiếu quyết định xử lý

Một pipeline có thể chạy SAST, SCA, secret scanning, IaC scanning, container scanning, DAST và nhiều bộ kiểm tra khác nhưng vẫn để lỗ hổng nghiêm trọng tồn tại trong sản phẩm. Công cụ tạo ra phát hiện; chúng không tự quyết định ai phải xử lý, rủi ro nào cần chặn phát hành, ngoại lệ nào được chấp nhận hoặc khi nào một vấn đề được xem là đã khắc phục. Khi tổ chức chỉ tăng số scanner mà không xây dựng quy trình ra quyết định, số cảnh báo và chi phí vận hành thường tăng nhanh hơn mức giảm rủi ro.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần đánh giá hiệu quả bảo mật theo khả năng biến tín hiệu thành hành động có trách nhiệm và có thể kiểm chứng. Mỗi finding quan trọng phải có ngữ cảnh, owner, quyết định, thời hạn và bằng chứng đóng. Công cụ chỉ có giá trị khi chúng hỗ trợ một mục tiêu kiểm soát cụ thể, tích hợp vào quy trình làm việc và giúp giảm rủi ro có thể đo lường.

## 1. Vì sao thêm công cụ chưa chắc làm hệ thống an toàn hơn?

Mỗi scanner có phạm vi, cách phân tích, định dạng kết quả và giới hạn riêng. Khi thêm công cụ mà không điều chỉnh cách xử lý, các vấn đề sau thường xuất hiện:

- **Cảnh báo trùng lặp:** nhiều công cụ báo cùng một dependency, secret hoặc cấu hình nhưng tạo nhiều ticket và số liệu riêng.
- **Không có người chịu trách nhiệm:** finding xuất hiện trong dashboard nhưng không gắn với repository owner, service owner hoặc nhóm có khả năng sửa.
- **Không có quyết định ưu tiên:** mọi cảnh báo đều được xếp hàng như nhau, dù khả năng khai thác, mức phơi nhiễm và tác động khác nhau.
- **Alert fatigue:** số lượng cảnh báo lớn khiến developer và security analyst bỏ qua hoặc đóng nhanh để giảm backlog.
- **Gate không rõ ràng:** pipeline fail vì finding ít rủi ro, hoặc pass vì scanner không chạy đầy đủ hay finding nghiêm trọng bị suppression.
- **Không theo dõi khắc phục:** dashboard đếm finding mới nhưng không biết vấn đề đã được sửa trong mã, artifact hay môi trường runtime chưa.
- **Chi phí và độ phức tạp tăng:** scanner bổ sung làm pipeline chậm, tăng quyền truy cập source/secret và tạo thêm thành phần cần cập nhật.
- **Cảm giác an toàn giả:** nhiều công cụ cùng quét một lớp rủi ro nhưng vẫn bỏ trống các lớp khác như runtime, identity, quy trình release hoặc cấu hình thực tế.

Số lượng công cụ, số lần quét hoặc tổng số finding là chỉ số hoạt động. Chúng không trực tiếp chứng minh rủi ro đã giảm.

## 2. Bắt đầu từ rủi ro và quyết định cần hỗ trợ

Trước khi mua, bật hoặc tích hợp một công cụ mới, xác định quyết định nào hiện chưa được hỗ trợ. Ví dụ:

| Rủi ro/nhu cầu | Quyết định cần đưa ra | Bằng chứng hữu ích |
|---|---|---|
| Mã mới có thể chứa injection | Có cho phép merge/release không; cần sửa ở đâu? | SAST finding có source/sink, commit, severity và kết quả triage |
| Dependency có CVE | Có cần nâng cấp, giảm phơi nhiễm hay chặn phát hành? | SBOM, phiên bản thực tế, khả năng khai thác và artifact bị ảnh hưởng |
| Secret bị commit | Credential nào cần thu hồi và lịch sử nào bị ảnh hưởng? | Secret finding, repository history, owner và audit sử dụng credential |
| Hạ tầng khai báo không an toàn | Có được phép apply thay đổi không? | IaC finding, plan, tài nguyên đích và policy exception |
| Image có package dễ bị khai thác | Image digest nào được phép deploy? | Scan theo digest, provenance và môi trường runtime |
| Endpoint runtime có hành vi nguy hiểm | Cần sửa ứng dụng hay cấu hình triển khai? | DAST/IAST evidence, endpoint, request/response đã khử dữ liệu nhạy cảm |

Một công cụ mới chỉ nên được thêm khi nó cải thiện độ bao phủ, độ chính xác, tốc độ hoặc chất lượng bằng chứng cho một quyết định đã xác định. Nếu không thể chỉ ra quyết định nào thay đổi nhờ kết quả đó, cần xem lại nhu cầu tích hợp.

## 3. Lập bản đồ kiểm soát thay vì lập danh sách scanner

Hãy lập bản đồ từ tài sản và rủi ro đến kiểm soát, công cụ, owner và quyết định. Một rủi ro có thể cần nhiều lớp kiểm tra; một công cụ có thể hỗ trợ nhiều kiểm soát. Điều quan trọng là xác định khoảng trống và phần trùng lặp.

| Lớp kiểm soát | Câu hỏi chính | Tín hiệu có thể dùng | Quyết định cần gắn với tín hiệu |
|---|---|---|---|
| Source code | Mã mới có đường đi nguy hiểm không? | SAST, review, test | Sửa code, thêm test, chặn merge hoặc chấp nhận rủi ro có thời hạn |
| Dependency | Thành phần nào có lỗ hổng hoặc nguồn không tin cậy? | SCA, SBOM, advisory | Nâng cấp, thay thế, cô lập hoặc chặn artifact |
| Secret | Credential có bị lộ hoặc cấp quá rộng không? | Secret scanning, secret manager audit | Thu hồi/rotate, giới hạn quyền và điều tra sử dụng |
| IaC/configuration | Hạ tầng dự kiến có vi phạm policy không? | IaC scan, policy-as-code, plan review | Sửa cấu hình, từ chối apply hoặc phê duyệt ngoại lệ |
| Container/artifact | Artifact có thành phần hoặc cấu hình không an toàn không? | Image scan, signature/provenance verification | Chặn publish/promote/deploy hoặc rebuild |
| Runtime | Hệ thống đang chạy có hành vi dễ khai thác không? | DAST, IAST, runtime telemetry | Sửa endpoint, cấu hình, rule bảo vệ hoặc rollout bản vá |
| Pipeline identity | Job có quyền vượt quá nhu cầu không? | Workflow policy, IAM review, audit | Giảm quyền, tách job hoặc thay runner |

Bản đồ này giúp nhìn thấy lớp chưa có kiểm soát, kiểm soát chưa có owner và những công cụ đang đo cùng một điều mà không tạo thêm quyết định hữu ích.

## 4. Chuẩn hóa finding trước khi giao xử lý

Các công cụ có thể dùng tên rule, severity, định dạng và fingerprint khác nhau. Nếu đưa mọi kết quả thẳng vào một backlog, cùng một vấn đề có thể xuất hiện nhiều lần hoặc mất ngữ cảnh quan trọng.

Chuẩn hóa một finding nên gồm:

- Định danh finding ổn định và nguồn scanner/rule/version.
- Loại tài sản: repository, file, package, image digest, cloud resource hoặc endpoint.
- Vị trí hoặc thành phần cụ thể, kèm commit/digest/run ID tương ứng.
- Mô tả rủi ro và bằng chứng kỹ thuật; với SAST có thể là source/sink, với SCA là package/version và đường phụ thuộc.
- Severity gốc của công cụ và mức rủi ro sau triage được lưu riêng.
- Trạng thái, owner, nhóm chịu trách nhiệm và ticket liên quan.
- Thời điểm phát hiện, hạn xử lý, SLA và lịch sử thay đổi.
- Quyết định: sửa, giảm thiểu, chấp nhận có thời hạn, false positive hoặc không áp dụng.

Khi gộp finding trùng, giữ lại nguồn scanner và bằng chứng gốc. Không gộp các vấn đề chỉ vì cùng tên CVE hoặc rule nếu chúng ảnh hưởng artifact, phiên bản, endpoint hay môi trường khác nhau. Một finding duy nhất có thể cần nhiều hành động nếu cùng dependency xuất hiện trong nhiều sản phẩm.

## 5. Triage theo khả năng khai thác và tác động

Severity do scanner cung cấp là điểm khởi đầu. Quyết định cần xem thêm khả năng khai thác, mức tiếp xúc, quyền, dữ liệu và bối cảnh triển khai.

Các câu hỏi triage:

1. Thành phần hoặc endpoint có thực sự được sử dụng trong sản phẩm hoặc môi trường đang chạy không?
2. Dữ liệu đầu vào có thể bị người dùng, mạng bên ngoài hoặc workload khác kiểm soát không?
3. Có exploit công khai, khai thác thực tế hoặc điều kiện khai thác dễ đáp ứng không?
4. Thành phần chạy với quyền gì và có thể truy cập secret, dữ liệu hoặc hạ tầng nào?
5. Có biện pháp giảm thiểu hiện hữu như network isolation, authentication hoặc feature disable không?
6. Finding ảnh hưởng một repository thử nghiệm hay artifact production đang được triển khai?
7. Có thể khắc phục bằng bản vá, cấu hình, thay dependency hoặc biện pháp tạm thời nào?

Ghi lại lý do điều chỉnh mức ưu tiên. Không hạ severity chỉ để làm pipeline xanh hoặc giảm backlog. Nếu chưa đủ dữ liệu, đặt trạng thái cần điều tra, chỉ định owner và thời hạn bổ sung bằng chứng.

## 6. Mỗi finding phải dẫn đến một quyết định rõ ràng

Một finding không nên kết thúc ở trạng thái “đã xem”. Quy trình cần yêu cầu chọn một trong các quyết định có thể kiểm tra:

| Quyết định | Khi phù hợp | Bằng chứng cần có |
|---|---|---|
| Sửa | Lỗ hổng xác nhận và có phương án sửa | Commit/PR, test hồi quy và scan xác nhận |
| Giảm thiểu | Chưa thể sửa ngay nhưng có biện pháp giảm khả năng khai thác | Thay đổi cấu hình, network/identity control, owner và ngày đánh giá lại |
| Chấp nhận rủi ro có thời hạn | Rủi ro còn lại được người có thẩm quyền chấp nhận | Lý do, tác động, approver, hạn hết hiệu lực và điều kiện thu hồi |
| False positive | Bằng chứng cho thấy rule không áp dụng trong ngữ cảnh cụ thể | Phân tích kỹ thuật, vị trí/phạm vi và reviewer |
| Không áp dụng | Tài sản không thuộc phạm vi hoặc không còn được sử dụng | Bằng chứng loại bỏ, trạng thái triển khai và xác nhận owner |
| Chặn phát hành | Rủi ro vượt ngưỡng policy hoặc thiếu bằng chứng bắt buộc | Gate result, finding liên quan và hành động cần hoàn tất |

Không coi “đã tạo ticket” là quyết định cuối cùng. Ticket cần owner, mức ưu tiên, hạn xử lý và trạng thái; quyết định chấp nhận rủi ro phải được phê duyệt bởi vai trò phù hợp, không chỉ bởi người đang sửa mã.

## 7. Gắn owner và trách nhiệm cho từng loại hành động

Security team thường sở hữu phương pháp và policy, còn nhóm phát triển hoặc vận hành sở hữu hệ thống cần sửa. Nếu trách nhiệm không rõ, finding dễ bị chuyển qua lại giữa các nhóm.

- **Security/AppSec:** duy trì rule/policy, hỗ trợ triage, đánh giá ngoại lệ và theo dõi rủi ro toàn hệ thống.
- **Repository/service owner:** xác nhận ảnh hưởng, ưu tiên công việc và chịu trách nhiệm sửa mã hoặc cấu hình.
- **Platform/DevOps:** duy trì scanner integration, runner, registry, identity và pipeline gate.
- **Dependency owner:** cập nhật hoặc thay thế package, image, action và công cụ dùng chung.
- **Release owner:** xác minh điều kiện phát hành, artifact digest và phê duyệt promotion.
- **Risk approver:** chấp nhận rủi ro còn lại trong phạm vi thẩm quyền và thời hạn được phép.

Một finding cần có một owner chịu trách nhiệm chính, dù việc sửa cần nhiều nhóm. RACI hoặc ma trận trách nhiệm có thể giúp xác định ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần tham vấn và ai cần được thông báo.

## 8. Thiết kế security gate để hỗ trợ hành động

Gate cần phản ánh rủi ro và gắn với điểm kiểm soát thích hợp. Không phải finding nào cũng nên chặn mọi giai đoạn; nhưng rủi ro nghiêm trọng hoặc thiếu bằng chứng bắt buộc phải có quyết định rõ.

Ví dụ cách đặt gate:

- Pull request: chặn finding mới đã xác nhận ở mức nghiêm trọng theo policy; hiển thị vị trí và hướng sửa.
- Merge/protected branch: yêu cầu scan đầy đủ trên revision được hợp nhất và không có finding vượt ngưỡng.
- Publish artifact: yêu cầu SBOM, provenance, digest, scan result và chữ ký theo policy.
- Promotion: kiểm tra finding còn mở, exception còn hiệu lực và artifact digest đúng.
- Deploy production: yêu cầu approval, provenance hợp lệ, policy pass và digest đã kiểm tra.

Gate phải phân biệt `passed`, `failed` và `incomplete`. Scanner timeout, thiếu quyền, không quét được một phần source hoặc báo cáo không được upload không nên bị hiểu nhầm là không có finding. Quy tắc fail-open/fail-closed phải được quyết định theo mức rủi ro và ghi rõ trong policy.

## 9. Quản lý ngoại lệ và thời hạn khắc phục

Ngoại lệ cần giúp tổ chức vận hành có kiểm soát khi chưa thể sửa ngay. Ngoại lệ không được biến thành đường tắt vĩnh viễn.

Hồ sơ ngoại lệ cần có:

- Finding và tài sản cụ thể, bao gồm repository, package/version, image digest hoặc môi trường.
- Lý do chưa thể sửa, phương án đã xem xét và tác động nếu trì hoãn.
- Mức rủi ro còn lại và biện pháp giảm thiểu.
- Người phê duyệt đúng thẩm quyền và owner chịu trách nhiệm.
- Ngày bắt đầu, ngày hết hạn và lịch đánh giá lại.
- Điều kiện thu hồi sớm, ví dụ exploit mới, thay đổi phơi nhiễm hoặc bản vá sẵn có.

Đặt SLA theo mức rủi ro và khả năng khai thác. Một lỗ hổng nghiêm trọng đang bị khai thác cần thời hạn phản ứng ngắn hơn một cảnh báo ít phơi nhiễm trong công cụ phát triển. Khi hết hạn, finding phải được mở lại hoặc escalated nếu chưa có quyết định mới.

## 10. Giảm trùng lặp và nhiễu giữa các công cụ

Trước khi thêm scanner, so sánh phạm vi, rule, dữ liệu đầu vào và khả năng tích hợp với công cụ đang có. Công cụ mới có thể đáng dùng nếu cải thiện một khoảng trống thực sự; nếu chỉ tạo thêm bản sao cảnh báo, hãy cân nhắc cấu hình hoặc thay thế công cụ hiện có.

Các cách giảm nhiễu:

- Chuẩn hóa finding theo asset, rule/CVE, version, location và fingerprint.
- Gộp kết quả trùng nhưng giữ bằng chứng từ mọi nguồn.
- Phân biệt finding mới với backlog đã biết.
- Loại trừ có kiểm soát các file sinh ra hoặc test fixture không thuộc phạm vi, có review và lý do.
- Tinh chỉnh source/sink, framework model và rule để tăng độ chính xác.
- Tách cảnh báo cần hành động ngay khỏi thông tin chỉ mang tính khuyến nghị.
- Kiểm tra định kỳ các suppression và baseline; tự động hết hạn nếu policy yêu cầu.
- Đo tỷ lệ cảnh báo được xác nhận và thời gian triage, không chỉ tổng số finding.

Không tối ưu dashboard bằng cách xóa cảnh báo hoặc nâng ngưỡng mà không đánh giá rủi ro. Mục tiêu là giảm nhiễu mà vẫn giữ khả năng phát hiện vấn đề quan trọng.

## 11. Tích hợp kết quả vào nơi developer làm việc

Finding có khả năng được xử lý cao hơn khi xuất hiện trong quy trình hiện tại của nhóm phát triển và chứa đủ thông tin để hành động.

- Hiển thị finding liên quan đến pull request ngay tại file/dòng hoặc check summary.
- Tạo ticket tự động cho finding cần xử lý dài hạn, gắn owner và SLA.
- Liên kết finding với commit, workflow run, artifact digest và môi trường bị ảnh hưởng.
- Cung cấp hướng dẫn sửa, ví dụ an toàn hoặc liên kết rule/documentation.
- Cập nhật trạng thái khi có scan mới xác nhận đã sửa; không đóng chỉ vì ticket được merge.
- Escalate khi quá hạn hoặc owner không phản hồi.
- Tránh gửi quá nhiều thông báo giống nhau qua email, chat và ticket.

Kết quả scanner cần được bảo vệ. SARIF, log và code snippet có thể chứa source nội bộ, đường dẫn và lỗ hổng chưa vá. Cấp quyền đọc theo nhóm có trách nhiệm và đặt retention phù hợp.

## 12. Đo kết quả bảo mật thay vì số lượng công cụ

Chọn chỉ số cho biết quy trình phát hiện và xử lý có làm giảm rủi ro hay không. Mỗi chỉ số cần định nghĩa rõ mẫu số, phạm vi, nguồn dữ liệu và cách xử lý finding trùng.

| Chỉ số | Ý nghĩa | Cách đọc thận trọng |
|---|---|---|
| Mean/median time to triage | Thời gian từ phát hiện đến quyết định ban đầu | Tách theo severity và loại finding; không chỉ tính ticket đã được nhận |
| Time to remediate | Thời gian từ xác nhận đến khắc phục được xác minh | Đo theo mức rủi ro và trạng thái triển khai, không chỉ thời điểm merge |
| SLA compliance | Tỷ lệ finding được xử lý trong thời hạn | Công khai finding đang chờ owner hoặc đang có exception |
| Recurrence/reopen rate | Finding tương tự xuất hiện lại hoặc được mở lại | Có thể chỉ ra sửa chưa triệt để hoặc thiếu test hồi quy |
| Actionable rate | Tỷ lệ cảnh báo sau triage dẫn đến hành động thực tế | Phân tích theo scanner/rule để xác định nguồn nhiễu |
| Coverage of critical assets | Tỷ lệ repository/artifact quan trọng có kiểm soát cần thiết | Không đồng nghĩa mọi mã đều được phân tích đầy đủ |
| Gate bypass/exception rate | Tỷ lệ phát hành cần bypass hoặc ngoại lệ | Tăng bất thường có thể báo hiệu policy không phù hợp hoặc backlog |
| Verified remediation | Tỷ lệ finding đã sửa và được scan/test xác nhận | Cần liên kết với commit/artifact/runtime tương ứng |

Không đặt mục tiêu đơn giản như “giảm 50% finding” nếu không phân biệt finding đã xử lý với finding bị ẩn. Khi nâng cấp scanner, số finding có thể tăng vì phát hiện tốt hơn; cần phân tích thay đổi coverage và chất lượng trước khi kết luận rủi ro tăng.

## 13. Quyết định có nên thêm, thay thế hay loại bỏ công cụ

Đánh giá công cụ theo khả năng cải thiện kiểm soát:

1. Xác định rủi ro và tài sản mà công cụ dự kiến kiểm tra.
2. Xác định công cụ hiện có đã bao phủ đến đâu và bằng chứng nào đang thiếu.
3. So sánh độ chính xác, ngôn ngữ/framework hỗ trợ, thời gian chạy và khả năng tích hợp.
4. Đánh giá quyền truy cập source, secret, registry, cloud và dữ liệu gửi ra ngoài.
5. Xác định owner vận hành, người triage và SLA xử lý kết quả.
6. Thử nghiệm trên tập repository đại diện, đo finding hữu ích, false positive, false negative và tác động pipeline.
7. Quyết định thêm, cấu hình lại, thay thế hoặc loại bỏ; ghi rõ lý do và cách chuyển dữ liệu.

Một công cụ có thể được giữ vì đáp ứng yêu cầu kiểm toán hoặc hỗ trợ hệ sinh thái riêng, nhưng cần ghi nhận mục tiêu và chi phí vận hành. Không giữ công cụ chỉ vì đã mua license hoặc dashboard có nhiều biểu đồ.

## 14. Ví dụ quy trình từ finding đến quyết định

```mermaid
flowchart TD
    A[Scanner produces finding] --> B[Normalize and deduplicate]
    B --> C[Attach asset, commit/digest and evidence]
    C --> D[Assign owner and triage risk]
    D --> E{Decision}
    E -->|Fix| F[Create remediation change and regression test]
    E -->|Mitigate| G[Apply compensating control and expiry]
    E -->|Accept risk| H[Obtain authorized time-bound approval]
    E -->|False positive| I[Record technical rationale and reviewer]
    F --> J[Rescan and verify artifact/runtime]
    G --> K[Review residual risk before expiry]
    H --> K
    I --> L[Audit suppression and reassess on change]
    J --> M[Close with evidence]
    K --> N[Renew, remediate or escalate]
```

Ví dụ: scanner SCA phát hiện một dependency có CVE trong ba image. Thay vì tạo ba cảnh báo rời rạc không có owner, hệ thống chuẩn hóa theo package/version nhưng vẫn giữ ba digest và môi trường bị ảnh hưởng. Service owner xác định một image đang chạy production, một image chỉ dùng trong test và một image đã hết triển khai. Finding production được ưu tiên, nhóm nâng dependency, build lại, tạo digest mới, quét xác nhận và cập nhật deployment. Hai trường hợp còn lại được xử lý theo phạm vi sử dụng thực tế. Quyết định và bằng chứng được liên kết với từng digest.

## 15. Checklist vận hành chương trình scanning

- [ ] Mỗi công cụ có mục tiêu kiểm soát, owner, tài sản và quyết định cần hỗ trợ rõ ràng.
- [ ] Có bản đồ rủi ro → kiểm soát → công cụ → owner → gate.
- [ ] Finding được chuẩn hóa, chống trùng và vẫn giữ nguồn/bằng chứng gốc.
- [ ] Finding quan trọng có owner, mức rủi ro sau triage, SLA và trạng thái.
- [ ] Mỗi finding dẫn đến sửa, giảm thiểu, chấp nhận có thời hạn, false positive hoặc chặn phát hành.
- [ ] Gate phân biệt pass, fail và incomplete; lỗi scanner không bị hiểu nhầm là pass.
- [ ] Suppression/exception có lý do, approver, owner, thời hạn và lịch đánh giá lại.
- [ ] Kết quả được đưa đến pull request/ticket/workflow nơi nhóm có thể hành động.
- [ ] Sửa chữa được xác minh bằng scan/test và liên kết với artifact hoặc môi trường liên quan.
- [ ] Có quy trình escalation khi quá hạn hoặc không có owner.
- [ ] Công cụ mới được đánh giá về coverage, độ chính xác, quyền, chi phí và overlap trước khi rollout.
- [ ] Chỉ số đo thời gian triage/remediation, SLA, recurrence, coverage và bypass/exception.
- [ ] Báo cáo scanner và code snippet có quyền truy cập, retention và audit phù hợp.
- [ ] Có review định kỳ để cấu hình lại, thay thế hoặc loại bỏ công cụ không còn giá trị.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi finding và quyết định bảo mật, lưu:

1. **Nguồn phát hiện:** scanner/version, rule, thời điểm, commit/digest và phạm vi quét.
2. **Tài sản:** repository, service, package/version, image digest, cloud resource hoặc endpoint.
3. **Bằng chứng:** vị trí, source/sink, advisory, scan report, log và điều kiện khai thác.
4. **Triage:** severity gốc, mức rủi ro sau đánh giá, khả năng khai thác, tác động và người đánh giá.
5. **Trách nhiệm:** owner, nhóm, ticket, SLA, thời hạn và lịch sử chuyển giao.
6. **Quyết định:** sửa, giảm thiểu, chấp nhận, false positive, không áp dụng hoặc block; kèm lý do và approver.
7. **Khắc phục:** commit/PR, test, scan xác nhận, artifact digest và trạng thái triển khai.
8. **Ngoại lệ/gate:** policy version, bypass, exception expiry, biện pháp bù và người phê duyệt.
9. **Hiệu quả:** thời gian triage/remediation, SLA, recurrence, actionable rate và gate bypass.

Rà soát lại khi thêm scanner, thay rule pack, đổi quy trình triage hoặc mở rộng phạm vi repository. Một chương trình scanning hiệu quả không được đánh giá bằng số lượng công cụ; nó được đánh giá bằng việc finding quan trọng có dẫn đến quyết định đúng, hành động đúng hạn và bằng chứng xác minh rủi ro đã được xử lý hay chưa.
