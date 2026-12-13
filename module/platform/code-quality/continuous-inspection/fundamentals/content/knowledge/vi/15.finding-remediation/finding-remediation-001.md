# Tiếp nhận cảnh báo và xác định chủ sở hữu

Phân tích mã liên tục tạo ra findings ở nhiều thời điểm: khi developer chạy kiểm tra cục bộ, khi commit được đẩy lên repository, khi pull request (PR) được tạo hoặc cập nhật, và trong pipeline CI định kỳ. Để một cảnh báo dẫn đến cải thiện thực tế, nhóm cần tiếp nhận nó có hệ thống, xác minh đúng ngữ cảnh, xác định người chịu trách nhiệm và theo dõi đến khi có kết quả được kiểm chứng.

Nếu cảnh báo chỉ xuất hiện trong dashboard mà không có owner, nó dễ bị bỏ quên. Nếu tự động giao mọi cảnh báo cho người tạo commit, nhóm có thể giao sai người, nhất là khi code thuộc module khác hoặc cần chuyên môn bảo mật. Nếu gửi thông báo trùng lặp từ nhiều lần chạy CI, người nhận sẽ dần bỏ qua tín hiệu. Quy trình tiếp nhận tốt cần bảo đảm mỗi finding có định danh, ngữ cảnh, mức ưu tiên, owner và trạng thái rõ ràng.

## Mục tiêu của bước tiếp nhận

Tiếp nhận (intake) là bước chuyển kết quả thô từ scanner hoặc CI thành một công việc có thể quản lý. Nó thường gồm các hoạt động:

1. Thu nhận finding từ đúng repository, project, commit và pipeline.
2. Chuẩn hóa thông tin để các nhóm có thể đọc và xử lý theo cùng cách.
3. Kiểm tra finding có mới, có hợp lệ và có trùng với vấn đề đang được theo dõi không.
4. Phân loại loại vấn đề, severity, phạm vi ảnh hưởng và mức ưu tiên.
5. Xác định team hoặc cá nhân chịu trách nhiệm xử lý.
6. Ghi nhận kỳ vọng phản hồi, thời hạn hoặc mức dịch vụ theo chính sách của tổ chức.
7. Theo dõi việc sửa, xác minh và đóng finding bằng bằng chứng.

Mục tiêu không phải là giao thật nhiều ticket. Mục tiêu là bảo đảm vấn đề quan trọng có người chịu trách nhiệm, người đó hiểu cần làm gì và nhóm có thể biết finding đang ở đâu trong vòng đời xử lý.

## Nguồn tiếp nhận và thời điểm tạo finding

Findings có thể đến từ nhiều nguồn:

| Nguồn | Thông tin thường có | Cách sử dụng |
|---|---|---|
| Phân tích cục bộ trong IDE | Rule, file, dòng và gợi ý sửa. | Giúp developer xử lý sớm trước khi commit; không phải lúc nào cũng là bản ghi trung tâm. |
| Scanner trong CI của PR | Project, commit, PR, finding mới, severity và trạng thái Quality Gate. | Nguồn chính để review và quyết định hợp nhất thay đổi. |
| Phân tích nhánh chính | Findings trên snapshot sau khi hợp nhất. | Phát hiện vấn đề tồn tại hoặc còn lại trên nhánh chính. |
| Quét định kỳ/toàn repository | Findings trên mã cũ, dependency hoặc khu vực chưa được thay đổi gần đây. | Bổ sung backlog rủi ro tồn đọng và lập kế hoạch cải thiện. |
| Kiểm thử hoặc kiểm tra bảo mật | Test failure, hotspot, vulnerability hoặc dấu hiệu rủi ro khác. | Chuyển đúng loại vấn đề đến owner test, code hoặc chuyên gia bảo mật. |

Một finding có thể xuất hiện ở nhiều lần phân tích vì cùng một vấn đề còn tồn tại. Không nên tạo ticket mới ở mỗi lần chạy. Hệ thống tiếp nhận cần nhận diện finding ổn định theo project, rule, vị trí hoặc định danh issue của scanner; khi công cụ thay đổi vị trí hoặc cách định danh, cần có bước đối chiếu để tránh nhân bản hoặc đóng nhầm.

## Thu thập đủ ngữ cảnh trước khi giao việc

Một cảnh báo chỉ có tiêu đề như “possible null dereference” thường chưa đủ để người nhận xử lý. Bản ghi finding nên giữ các thông tin sau khi có sẵn:

- **Định danh dự án:** repository, project key, service hoặc module.
- **Phiên bản mã:** branch, commit SHA, PR ID và thời điểm phân tích.
- **Vị trí:** đường dẫn file, dòng hoặc vùng mã, symbol/hàm liên quan.
- **Quy tắc:** rule ID, mô tả, loại finding và phiên bản Quality Profile.
- **Mức độ:** severity do công cụ gán và các thông tin confidence/evidence nếu có.
- **Phạm vi:** mã mới hay mã cũ, file thuộc module nào, có nằm trong PR hiện tại không.
- **Bằng chứng:** luồng dữ liệu, source/sink, đoạn mã liên quan, log, test hoặc liên kết báo cáo.
- **Trạng thái:** mới, đang xác minh, đã giao, đang sửa, chờ xác nhận hoặc đã đóng.
- **Liên kết công việc:** ticket, PR, incident hoặc finding tương tự đã tồn tại.

Không nên chép dữ liệu nhạy cảm vào ticket hoặc thông báo rộng nếu không cần thiết. Với phát hiện bảo mật, chỉ chia sẻ chi tiết khai thác, dữ liệu khách hàng hoặc cấu hình nhạy cảm qua kênh có quyền truy cập phù hợp. Bản ghi thường chỉ cần vị trí, loại rủi ro và liên kết tới hệ thống được kiểm soát.

## Xác minh finding trước khi giao owner

Tiếp nhận không có nghĩa là tin mọi cảnh báo một cách máy móc. Trước khi giao việc, người triage nên thực hiện một lượt kiểm tra ngắn:

1. **Đúng snapshot:** finding có thuộc commit và branch mới nhất không? Nếu PR đã có commit mới, kết quả cũ có thể không còn phản ánh mã hiện tại.
2. **Đúng phạm vi:** file có thuộc repository và module dự kiến không? Nó có bị loại trừ có chủ đích hoặc là generated source không?
3. **Đúng loại:** đây là bug, vulnerability, code smell, security hotspot, test failure hay lỗi hạ tầng CI?
4. **Có trùng lặp không:** finding đã có ticket hoặc issue đang mở cho cùng nguyên nhân chưa?
5. **Có đủ bằng chứng không:** rule và vị trí có rõ? Cần chuyên gia xác minh trước khi coi là defect đã xác nhận không?
6. **Có tác động khẩn cấp không:** finding có thể ảnh hưởng dữ liệu, quyền truy cập, dịch vụ đang chạy hoặc một release sắp diễn ra không?

Nếu dữ liệu phân tích thiếu hoặc không khớp commit, cần sửa nguồn dữ liệu trước khi giao một công việc sửa mã. Nếu cảnh báo cần chuyên môn để kết luận, có thể giao cho người triage hoặc security reviewer xác minh thay vì gán ngay cho developer sửa code.

## Severity, priority và mức phản hồi

Severity mô tả mức độ nghiêm trọng của vấn đề theo quy tắc hoặc hệ thống phân loại. Priority phản ánh thứ tự xử lý mà nhóm quyết định sau khi xem xét khả năng xảy ra, tác động, mức phơi bày, phạm vi ảnh hưởng và thời điểm phát hành.

Ví dụ, một vulnerability severity cao trên endpoint công khai xử lý dữ liệu nhạy cảm thường cần ưu tiên cao. Một code smell có severity thấp trong module ít thay đổi có thể được đưa vào backlog. Tuy nhiên, một finding trung bình ở luồng thanh toán đang chuẩn bị phát hành có thể cần xử lý sớm vì rủi ro và thời điểm.

Nhóm có thể dùng các mức ưu tiên nội bộ như sau:

| Priority | Tình huống tham khảo | Cách phản hồi |
|---|---|---|
| **P0 / Khẩn cấp** | Có dấu hiệu khai thác đang diễn ra, lỗ hổng nghiêm trọng có đường khai thác rõ hoặc lỗi gây ảnh hưởng lớn đến dịch vụ/dữ liệu. | Kích hoạt quy trình incident/security response; thông báo trực tiếp cho owner và người phụ trách. |
| **P1 / Cao** | Rủi ro lớn, ảnh hưởng luồng quan trọng hoặc cần xử lý trước release gần. | Giao owner ngay, thống nhất kế hoạch và mốc xử lý ngắn theo chính sách. |
| **P2 / Trung bình** | Vấn đề có thật nhưng phạm vi hoặc khả năng xảy ra hạn chế hơn. | Đưa vào sprint/backlog có owner và ngày xem xét. |
| **P3 / Thấp** | Code smell hoặc cải thiện bảo trì không gây rủi ro tức thời. | Xử lý khi thay đổi khu vực liên quan hoặc theo kế hoạch kỹ thuật. |

Đây là ví dụ về cách đặt tên priority, không phải thang bắt buộc. Mỗi tổ chức cần định nghĩa tiêu chí, thời gian phản hồi và quyền escalation phù hợp. Không nên tự đặt một SLA phổ quát cho mọi loại finding; thời hạn phải dựa trên chính sách bảo mật, vận hành và cam kết sản phẩm.

## Xác định đúng chủ sở hữu

Owner là người hoặc nhóm có trách nhiệm bảo đảm finding được điều tra và đưa tới kết quả. Owner không nhất thiết là người đầu tiên viết dòng mã hoặc người tạo commit gần nhất.

Một số vai trò thường gặp:

- **Triage owner:** tiếp nhận, kiểm tra dữ liệu, phân loại sơ bộ và điều phối việc giao đúng nhóm.
- **Code owner/module owner:** chịu trách nhiệm về chất lượng và thay đổi trong khu vực mã hoặc module.
- **Remediation owner:** người trực tiếp thực hiện sửa mã, test hoặc cấu hình.
- **Security owner/reviewer:** xác minh vulnerability, hotspot hoặc quyết định giảm thiểu rủi ro bảo mật.
- **CI/platform owner:** xử lý lỗi scanner, pipeline, artifact, cấu hình phân tích hoặc dữ liệu SCM.
- **Risk approver:** người có thẩm quyền chấp nhận ngoại lệ hoặc rủi ro còn tồn tại.

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Nhưng trách nhiệm cuối cùng vẫn cần rõ: ai theo dõi finding đến khi được xác minh và đóng?

### Các tín hiệu để định tuyến

Khi chọn owner, ưu tiên thông tin có quan hệ trực tiếp với trách nhiệm kỹ thuật:

1. **CODEOWNERS hoặc cơ chế ownership của repository:** ánh xạ đường dẫn tới team hoặc reviewer chịu trách nhiệm.
2. **Module/service ownership registry:** cho biết nhóm vận hành và bảo trì thành phần.
3. **Metadata trong catalog dịch vụ:** owner, criticality, kênh hỗ trợ và quan hệ phụ thuộc.
4. **Rule domain/expertise:** vulnerability cần chuyên gia bảo mật; lỗi pipeline cần platform/CI owner; lỗi test cần test owner hoặc nhóm sở hữu chức năng.
5. **PR và lịch sử thay đổi:** người viết hoặc reviewer gần đây có thể cung cấp bối cảnh, nhưng chỉ là tín hiệu hỗ trợ chứ không tự động xác định trách nhiệm.
6. **Lịch trực hoặc cơ chế escalation:** dùng khi vấn đề khẩn cấp và owner thông thường không phản hồi.

Không nên giao finding cho người được blame chỉ vì Git gán họ cho dòng mã. Blame cho biết commit gần nhất được gán cho dòng hiện tại; nó không chứng minh người đó đang sở hữu module, hiểu hệ thống hoặc phải chịu trách nhiệm sửa. Tương tự, người mở PR không nhất thiết sở hữu toàn bộ file bị ảnh hưởng.

### Ma trận định tuyến minh họa

| Dấu hiệu finding | Owner đầu tiên phù hợp | Người cần phối hợp |
|---|---|---|
| Bug trong logic của module | Code owner/module owner | Developer sửa, reviewer của module. |
| Vulnerability hoặc hotspot | Security triage hoặc security owner | Code owner, chuyên gia bảo mật, risk approver nếu cần ngoại lệ. |
| Code smell/duplication/complexity | Code owner của khu vực | Developer và reviewer; kiến trúc sư nếu ảnh hưởng ranh giới module. |
| Test không chạy hoặc coverage report thiếu | CI/test owner tùy bước lỗi | Người viết test, platform team hoặc owner scanner. |
| Scanner không tìm thấy source/SCM metadata | CI/platform owner | Repository admin hoặc owner build. |
| Finding trong generated code | Owner của generator/schema hoặc pipeline tạo mã | Code owner đầu ra và security owner nếu mã được thực thi có rủi ro. |

## Quy trình giao việc và xác nhận owner

Một finding được giao không nên chỉ là một thông báo. Bản giao việc cần giúp người nhận hiểu trách nhiệm và bước tiếp theo.

1. **Chọn nhóm chịu trách nhiệm:** dùng ownership metadata và loại vấn đề để xác định team.
2. **Chọn người thực hiện:** nhóm owner phân công developer phù hợp, có năng lực và quyền truy cập cần thiết.
3. **Ghi mục tiêu rõ:** mô tả vấn đề, điều kiện xảy ra, tác động, file/line, rule và bằng chứng.
4. **Đặt priority và mốc phản hồi:** dựa trên rủi ro, release, SLA nội bộ và khả năng xử lý.
5. **Yêu cầu xác nhận tiếp nhận:** người hoặc nhóm nhận việc xác nhận owner và trạng thái; nếu giao sai, trả lại với lý do và nhóm đề xuất.
6. **Escalate khi không có owner:** chuyển tới module lead, engineering manager hoặc security/platform lead theo loại vấn đề.
7. **Theo dõi đến khi xác minh:** không đóng chỉ vì ticket được nhận hoặc PR được mở.

Owner cần được chỉ định rõ ràng. Một ticket giao cho cả một nhóm chung mà không có người theo dõi thường dễ bị bỏ quên. Có thể giao một team chịu trách nhiệm chính và một cá nhân làm assignee; những nhóm khác được ghi là collaborator hoặc reviewer.

## Mẫu nội dung một finding có thể hành động

Một bản ghi tốt thường trả lời các câu hỏi: vấn đề ở đâu, vì sao cần quan tâm, ai chịu trách nhiệm và bằng chứng nào xác nhận đã sửa?

```text
Tiêu đề: [P1] Xác minh kiểm soát quyền truy cập tại API tra cứu hồ sơ

Project: customer-profile-service
Commit/PR: <source-sha> / PR-123
Vị trí: src/api/ProfileController.java:84
Rule: <rule-id> - kiểm tra quyền truy cập đối tượng
Loại: Vulnerability candidate
Severity: High
Priority: P1

Mô tả:
Scanner phát hiện đường đi từ tham số profileId tới thao tác đọc hồ sơ.
Chưa xác nhận đầy đủ kiểm tra quyền ở lớp service.

Tác động cần xác minh:
Người dùng có thể đọc hồ sơ ngoài phạm vi được cấp quyền hay không?

Owner:
Team Customer Profile (module owner)
Security reviewer: <security-owner>

Việc cần làm:
1. Truy vết profileId từ request đến repository.
2. Xác nhận quyền sở hữu/ủy quyền được kiểm tra ở mọi đường gọi.
3. Bổ sung test cho truy cập hợp lệ và bị từ chối.
4. Chạy lại phân tích trên commit sửa.

Evidence:
<link-to-analysis> / <link-to-pull-request>
```

Đây là ví dụ về cấu trúc, không phải dữ liệu của một finding thực tế. Không ghi chi tiết nhạy cảm hoặc hướng khai thác đầy đủ trong ticket có phạm vi truy cập rộng.

## Vòng đời trạng thái của finding

Trạng thái cần phản ánh tiến độ thực tế. Một mô hình đơn giản có thể là:

```text
New
 |
 v
Triaged -----> Duplicate / Not applicable
 |
 v
Assigned
 |
 v
In progress -----> Blocked / Needs specialist review
 |
 v
Resolved
 |
 v
Verified -----> Closed
```

Ngoài luồng chính, finding có thể chuyển sang `Accepted risk`, `Deferred` hoặc `False positive` nếu có căn cứ và phê duyệt phù hợp. Không nên dùng các trạng thái này thay thế cho nhau:

| Trạng thái | Ý nghĩa |
|---|---|
| **New** | Hệ thống mới ghi nhận finding; chưa triage. |
| **Triaged** | Đã xác minh ngữ cảnh, loại vấn đề và priority sơ bộ. |
| **Assigned** | Đã có team/person chịu trách nhiệm. |
| **In progress** | Đang điều tra hoặc thực hiện remediation. |
| **Blocked** | Có phụ thuộc hoặc thiếu quyền/dữ liệu khiến công việc chưa thể tiếp tục; cần ghi nguyên nhân và người gỡ vướng. |
| **Resolved** | Đã có thay đổi hoặc biện pháp xử lý, đang chờ xác minh. |
| **Verified** | Test, scanner hoặc reviewer xác nhận kết quả trên phiên bản mới. |
| **Closed** | Quy trình xử lý hoàn tất và bằng chứng được lưu. |
| **False positive** | Finding không áp dụng hoặc cảnh báo sai, có lý do kỹ thuật. |
| **Accepted risk** | Rủi ro được xác nhận hoặc chưa thể loại bỏ nhưng được người có thẩm quyền chấp nhận. |
| **Deferred** | Vấn đề được hoãn với owner, lý do và mốc xem xét lại. |

Một trạng thái `Resolved` chưa đồng nghĩa `Closed`. Ví dụ, developer đã sửa mã nhưng scanner vẫn phát hiện issue trên commit mới; hoặc test chưa chạy. Chỉ đóng khi có bằng chứng phù hợp. Nếu finding được đánh dấu false positive, lý do cần đủ rõ để lần triage sau không phải điều tra lại từ đầu.

## Xử lý finding trùng lặp và finding thay đổi vị trí

Một vấn đề có thể được phát hiện qua nhiều rule hoặc nhiều lần chạy. Hệ thống tiếp nhận nên phân biệt:

- **Cùng một finding qua nhiều snapshot:** giữ một bản ghi logic, cập nhật commit, lần xuất hiện gần nhất và lịch sử trạng thái.
- **Nhiều finding cùng nguyên nhân gốc:** có thể gom thành một parent issue hoặc remediation task, nhưng vẫn giữ liên kết tới từng vị trí để xác minh đầy đủ.
- **Cảnh báo tương tự nhưng khác luồng:** không gộp nếu điều kiện, owner hoặc tác động khác nhau.
- **Finding di chuyển theo refactor:** đối chiếu rule, symbol, file history và diff để tránh tạo bản ghi mới không cần thiết hoặc đóng nhầm issue cũ.
- **Finding tái xuất hiện sau khi đã đóng:** mở lại hoặc tạo liên kết regression theo chính sách, giữ lịch sử lần xử lý trước.

Không nên chỉ dùng tiêu đề để khử trùng lặp. Hai finding cùng tên có thể nằm ở hai service khác nhau; hai finding cùng file có thể phản ánh hai đường dữ liệu độc lập. Định danh nên kết hợp project, rule, vị trí/symbol, snapshot và thông tin của scanner.

## Escalation khi không xác định được owner

Không có owner là một trạng thái rủi ro của quy trình. Nếu không thể định tuyến tự động, cần có luồng xử lý:

1. Kiểm tra CODEOWNERS và registry module/service.
2. Hỏi owner của repository hoặc nhóm nền tảng nếu đường dẫn không có mapping.
3. Nếu finding bảo mật, chuyển đến security triage để xác định phạm vi và owner kỹ thuật.
4. Nếu module thuộc nhiều nhóm, chỉ định một nhóm chịu trách nhiệm điều phối và ghi các nhóm phụ thuộc.
5. Nếu finding có priority cao, dùng kênh escalation hoặc lịch trực; không chờ đến buổi triage định kỳ.
6. Sau khi giải quyết, cập nhật ownership metadata để lần sau hệ thống định tuyến đúng.

Không nên gán tạm cho một cá nhân không có quyền sửa chỉ để trường assignee không trống. Nếu chưa xác định được owner, hãy giữ trạng thái `Unassigned`/`Needs ownership` với người điều phối tạm thời và thời điểm cần escalation.

## Tích hợp tiếp nhận với PR và CI

Trong PR, findings mới nên được hiển thị gần diff, có liên kết tới rule và hướng xử lý. Hệ thống có thể tự động:

- Nhận kết quả scanner sau khi phân tích hoàn tất.
- Gắn source SHA, target SHA và PR ID.
- Đối chiếu finding với issue đang mở để tránh tạo trùng.
- Định tuyến dựa trên CODEOWNERS hoặc service ownership.
- Tạo thông báo phù hợp theo priority và loại finding.
- Cập nhật trạng thái Quality Gate và liên kết điều kiện thất bại.
- Đưa finding cũ từ scan định kỳ vào backlog của owner tương ứng.

Tự động hóa cần có cơ chế xử lý khi mapping không chắc chắn. Nếu một file được nhiều team cùng sở hữu hoặc finding cần chuyên gia bảo mật, hệ thống có thể giao cho triage queue thay vì tự chọn cá nhân. Owner được đề xuất cần có khả năng xác nhận hoặc chuyển giao có lý do.

Không nên gửi một thông báo riêng cho mọi finding ở mọi lần chạy. Hãy gom các findings theo PR/module, chỉ thông báo khi có thay đổi trạng thái hoặc phát hiện mới có ý nghĩa, và giữ liên kết tới danh sách chi tiết. Với priority khẩn cấp, dùng kênh cảnh báo trực tiếp theo chính sách on-call.

Quality Gate và ownership có quan hệ nhưng là hai quyết định khác nhau. Gate quyết định PR có đạt điều kiện tự động hay không; owner quyết định ai phải điều tra và xử lý. Gate có thể thất bại trong khi finding chưa được xác nhận, và một finding nghiêm trọng ở mã cũ có thể cần owner xử lý dù không làm gate của PR hiện tại thất bại.

## Ví dụ: tiếp nhận một finding trong PR

Một PR thay đổi API lấy thông tin khách hàng. Scanner tạo finding về kiểm tra quyền truy cập tại `ProfileService`. CI gắn finding với commit mới và Quality Gate thất bại do điều kiện vulnerability mới.

Quy trình có thể diễn ra như sau:

1. Hệ thống intake nhận finding, kiểm tra source SHA và PR ID, rồi đối chiếu với issue đang mở.
2. Triage xác nhận file thuộc module Customer Profile, finding là vulnerability candidate và cần kiểm tra luồng dữ liệu.
3. CODEOWNERS xác định Team Customer Profile; rule domain yêu cầu security reviewer tham gia.
4. Team chỉ định một developer làm remediation owner và security reviewer xác minh quyền truy cập.
5. Developer truy vết request đến service/repository, phát hiện một đường gọi nội bộ bỏ qua kiểm tra quyền, bổ sung kiểm soát và test cho người dùng sở hữu/không sở hữu hồ sơ.
6. CI chạy lại trên commit mới. Scanner không còn finding và test xác nhận đường truy cập bị từ chối đúng cách.
7. Reviewer xác nhận diff và bằng chứng; finding chuyển Resolved, sau đó Verified/Closed theo quy trình.

Nếu phân tích cho thấy mọi đường gọi đều có kiểm tra quyền đáng tin cậy, security reviewer có thể kết luận false positive với bằng chứng. Khi đó, cần ghi rõ lớp bảo vệ và phạm vi đã xem xét; không chỉ đóng finding vì test hiện tại pass.

## Theo dõi hiệu quả của quy trình tiếp nhận

Để biết quy trình intake có hoạt động, nhóm có thể theo dõi:

- Thời gian từ khi finding được tạo đến khi được triage.
- Tỷ lệ findings có owner trong khoảng thời gian theo chính sách.
- Số finding không có owner hoặc bị trả lại do định tuyến sai.
- Thời gian từ Assigned đến In progress và từ Resolved đến Verified.
- Số finding trùng lặp được hợp nhất và số regression tái xuất hiện.
- Tuổi của findings P0/P1 còn mở và số ngoại lệ chưa được xem xét lại.
- Tỷ lệ false positive theo rule/profile để cải thiện chất lượng cấu hình.
- Số findings mới được xử lý ngay trong PR so với chuyển sang backlog.

Không nên dùng số ticket đóng hoặc số cảnh báo giảm làm chỉ số thành công duy nhất. Ticket có thể được đóng bằng trạng thái sai, finding có thể biến mất do thay đổi profile hoặc phạm vi phân tích. Hãy audit mẫu các quyết định, kiểm tra bằng chứng xác minh và theo dõi vấn đề có tái xuất hiện hay không.

## Checklist tiếp nhận và giao chủ sở hữu

- [ ] Finding gắn với đúng repository, project, branch, commit và PR/snapshot.
- [ ] Rule, loại finding, severity, vị trí và bằng chứng được lưu đầy đủ.
- [ ] Phạm vi mã mới/mã cũ và module sở hữu đã được xác định.
- [ ] Finding được đối chiếu với các issue đang mở để tránh tạo trùng.
- [ ] Cảnh báo cần xác minh được phân biệt với defect đã xác nhận.
- [ ] Priority được quyết định dựa trên tác động, khả năng xảy ra và thời điểm.
- [ ] Team owner được xác định từ ownership metadata hoặc triage chuyên môn.
- [ ] Có một người chịu trách nhiệm theo dõi và các collaborator cần thiết.
- [ ] Người nhận đã xác nhận tiếp nhận hoặc có escalation khi chưa có owner.
- [ ] Trạng thái và mốc phản hồi phản ánh tiến độ thực tế.
- [ ] Việc sửa được xác minh trên commit mới bằng test, scanner hoặc review phù hợp.
- [ ] False positive, accepted risk và deferred có lý do, phê duyệt và thời điểm xem lại khi cần.
- [ ] Thông báo không gây spam và không làm lộ thông tin nhạy cảm.

Tiếp nhận cảnh báo và xác định chủ sở hữu là cầu nối giữa phân tích tự động với hành động của nhóm. Một finding cần có đúng snapshot, bằng chứng, loại vấn đề, priority và người chịu trách nhiệm. Định tuyến theo ownership của module cùng chuyên môn cần thiết, xác nhận việc nhận trách nhiệm và theo dõi đến khi có kết quả được kiểm chứng sẽ giúp cảnh báo không bị bỏ quên, tránh giao sai người và tạo vòng cải thiện chất lượng mã có thể đo lường.
