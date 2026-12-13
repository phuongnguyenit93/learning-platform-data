# Xác định nhu cầu trước khi chọn nền tảng kiểm tra liên tục

Chọn nền tảng kiểm tra chất lượng mã liên tục là quyết định ảnh hưởng trực tiếp đến cách developer viết mã, cách nhóm review pull request (PR), thời gian pipeline CI và khả năng kiểm soát rủi ro của sản phẩm. Một công cụ có nhiều rule hoặc dashboard đẹp chưa chắc phù hợp với repository. Nếu nó không hỗ trợ ngôn ngữ chính, không tích hợp được với quy trình PR, không nhập được coverage report hoặc không đáp ứng yêu cầu bảo mật dữ liệu, nhóm sẽ phải duy trì nhiều bước thủ công và khó tin vào kết quả.

Vì vậy, hãy xác định nhu cầu kỹ thuật và vận hành trước khi chọn sản phẩm. Bắt đầu từ mục tiêu chất lượng, kiến trúc repository, ngôn ngữ, workflow, dữ liệu cần phân tích, mức kiểm soát và nguồn lực duy trì. Sau đó chuyển nhu cầu thành tiêu chí có thể kiểm chứng, thử nghiệm trên dự án đại diện và đánh giá bằng bằng chứng. Cách làm này giúp nhóm chọn được giải pháp phù hợp với cách phát triển phần mềm thực tế, thay vì điều chỉnh quy trình quanh một danh sách tính năng.

## Bắt đầu từ vấn đề cần giải quyết

Trước khi xem tên công cụ, hãy mô tả vấn đề hiện tại bằng các tình huống cụ thể. Ví dụ:

- Bug hoặc vulnerability thường chỉ được phát hiện sau khi merge hoặc khi phát hành.
- Reviewer phải tự tìm code smell, duplication và complexity mà không có dữ liệu nhất quán.
- Các nhóm dùng rule khác nhau nên cùng một mẫu mã được đánh giá không đồng nhất.
- Coverage report có ở một số repository nhưng pipeline không nhập hoặc không gắn với đúng commit.
- Nợ kỹ thuật cũ khiến Quality Gate chặn mọi PR, nên nhóm không thể áp dụng chính sách mới.
- Dashboard có nhiều cảnh báo nhưng không có owner, priority hoặc quy trình xác minh.
- CI mất nhiều thời gian, kết quả không ổn định hoặc thường thất bại vì scanner và artifact.

Với mỗi vấn đề, ghi rõ ai gặp phải, xảy ra ở bước nào, hậu quả gì và hiện đang xử lý bằng cách nào. Một yêu cầu như “cần công cụ phân tích mã tốt” quá chung chung. Một yêu cầu có thể kiểm chứng hơn là “khi PR thêm vulnerability nghiêm trọng, hệ thống phải hiển thị finding trên PR, gắn với đúng commit và làm required check thất bại”.

### Xác định mục tiêu ưu tiên

Các mục tiêu thường gặp:

| Mục tiêu | Kết quả mong muốn | Dấu hiệu có thể đo |
|---|---|---|
| Phát hiện lỗi sớm | Tìm bug trước khi hợp nhất hoặc phát hành. | Số lỗi mới được phát hiện ở PR; thời gian từ lúc tạo finding đến lúc xử lý. |
| Giảm rủi ro bảo mật | Nhận diện và quản lý vulnerability/hotspot theo mức rủi ro. | Findings bảo mật mới theo severity; thời gian xác minh và khắc phục. |
| Ngăn nợ kỹ thuật tăng | Kiểm soát chất lượng của mã mới qua từng thay đổi. | Coverage, duplication, complexity và code smell trên new code. |
| Chuẩn hóa quy tắc | Các repository áp dụng profile và gate nhất quán. | Tỷ lệ repository dùng policy đã phê duyệt; số ngoại lệ và độ lệch cấu hình. |
| Cải thiện review | Reviewer thấy cảnh báo đúng ngữ cảnh và có thể hành động. | Thời gian review, tỷ lệ finding được xác nhận và false positive. |
| Tăng khả năng quan sát | Theo dõi xu hướng chất lượng theo module và release. | Dashboard, lịch sử snapshot và dữ liệu có thể truy vết theo commit. |

Không nên đặt tất cả mục tiêu ở cùng mức ưu tiên. Nếu vấn đề lớn nhất là vulnerability trong hệ thống xử lý dữ liệu nhạy cảm, khả năng phân tích bảo mật và quy trình xác minh quan trọng hơn một dashboard complexity nhiều biểu đồ. Nếu nhóm đang bị chặn bởi coverage report thiếu, tích hợp test report và độ tin cậy của pipeline có thể là điều kiện tiên quyết.

## Khảo sát bối cảnh kỹ thuật của repository

Một nền tảng chỉ phù hợp khi có thể phân tích đúng hệ thống đang được phát triển. Hãy lập bản đồ bối cảnh trước khi đánh giá sản phẩm.

### Ngôn ngữ và hệ sinh thái

Ghi lại:

- Ngôn ngữ chính và ngôn ngữ phụ trong repository.
- Phiên bản runtime/compiler và framework.
- Build tool, package manager và định dạng artifact.
- Ngôn ngữ dùng trong test, script, infrastructure-as-code và pipeline.
- Các file sinh tự động, vendor code, generated source và thư mục build.
- Tỷ lệ mã mới so với mã cũ và các khu vực ít được kiểm thử.

Đừng chỉ kiểm tra trang giới thiệu có liệt kê ngôn ngữ hay không. Hãy xác nhận công cụ hỗ trợ đúng phiên bản, cú pháp, framework và cách build thực tế. Một công cụ có thể hỗ trợ Java nhưng không phân tích chính xác cấu hình compiler, module hoặc generated code của dự án nếu thiếu bytecode và classpath.

Với hệ thống đa ngôn ngữ, cần xác định liệu một nền tảng có thể thống nhất findings và policy hay cần kết hợp nhiều analyzer chuyên biệt. Việc dùng nhiều công cụ có thể tăng độ bao phủ, nhưng cũng làm tăng chi phí tích hợp, trùng lặp cảnh báo và công sức quản trị.

### Kiến trúc repository và quy mô

Xác định repository là đơn ứng dụng, monorepo, nhiều service hay thư viện dùng chung. Ghi lại số module, số file, kích thước mã, tần suất commit, số PR mỗi ngày và số pipeline chạy đồng thời.

Các câu hỏi quan trọng:

- Có cần phân tích toàn monorepo hay chỉ module bị thay đổi?
- Có thể gắn finding với đúng project/module và owner không?
- Có cần branch analysis cho nhiều nhánh release song song không?
- Có cần phân tích incremental để giảm thời gian CI không?
- Có bao nhiêu người dùng dashboard và bao nhiêu nhóm cần quản trị rule?
- Dữ liệu lịch sử cần lưu trong bao lâu để so sánh xu hướng?

Quy mô không chỉ là số dòng mã. Số repository, số ngôn ngữ, tần suất PR, số người dùng và độ phức tạp của quyền truy cập có thể ảnh hưởng đáng kể đến hiệu năng và chi phí.

### Workflow phát triển hiện tại

Vẽ luồng từ lúc developer tạo commit tới khi code được triển khai:

```text
Developer commit/push
        |
        v
CI build và test
        |
        v
Coverage + static analysis
        |
        v
Pull request review
        |
        v
Quality Gate / required checks
        |
        v
Merge vào nhánh chính
        |
        v
Phân tích nhánh chính và phát hành
```

Sơ đồ chỉ là luồng khái quát. Thực tế có thể chạy scanner ở IDE, pre-commit, PR, nhánh chính hoặc lịch định kỳ. Hãy xác định trigger nào cần phản hồi nhanh, trigger nào cần phân tích đầy đủ và nơi cần lưu kết quả. Nền tảng phù hợp phải hỗ trợ luồng thực tế hoặc có cách tích hợp rõ ràng với CI/SCM đang dùng.

## Chuyển nhu cầu thành nhóm yêu cầu

Một danh sách yêu cầu tốt phân biệt điều kiện bắt buộc với tính năng hữu ích. Có thể chia thành các nhóm sau.

### Khả năng phân tích mã

Xác định loại vấn đề cần phát hiện:

- Bug và lỗi logic có thể gây hành vi sai.
- Vulnerability và các mẫu mã có rủi ro bảo mật.
- Security hotspot cần chuyên gia xem xét theo ngữ cảnh.
- Code smell và vấn đề maintainability.
- Duplication ở cấp dòng/khối mã.
- Complexity ở cấp hàm, class hoặc module.
- Các quy tắc riêng của tổ chức hoặc domain.

Đối với từng nhóm, hỏi công cụ phát hiện bằng cách nào, có cung cấp vị trí và bằng chứng không, có phân loại severity không và có cho phép điều chỉnh rule/profile không. Đừng đánh đồng số lượng rule với chất lượng phân tích. Một rule ít nhưng chính xác và có thể hành động có thể hữu ích hơn hàng trăm cảnh báo gây nhiễu.

### Metrics và dữ liệu kiểm thử

Nếu Quality Gate cần coverage, duplication hoặc complexity, công cụ phải đo hoặc nhập được metric với định nghĩa rõ. Xác định:

- Coverage cần line, branch hay condition coverage?
- Công cụ có đọc report do test runner tạo không?
- Định dạng report nào được hỗ trợ và cần converter hay plugin không?
- Coverage được tính cho toàn bộ mã hay chỉ new code?
- Duplication có loại trừ generated code, vendor và test source theo chính sách không?
- Complexity dùng cyclomatic, cognitive hay metric khác?
- Có lưu tử số, mẫu số, phạm vi file và snapshot để giải thích số liệu không?

Phải phân biệt công cụ đo coverage với công cụ chạy test. Một nền tảng phân tích có thể cần nhận report từ JaCoCo, Cobertura hoặc công cụ tương đương; việc có tính năng coverage không có nghĩa nó tự chạy toàn bộ test. Hãy thử với report thật của repository.

### Rule, profile và Quality Gate

Nhóm cần biết có thể:

- Chọn rule theo ngôn ngữ và mục tiêu.
- Thay đổi severity hoặc tham số trong phạm vi được phép.
- Tạo profile riêng và kế thừa profile chuẩn.
- Áp dụng profile khác nhau theo repository hoặc module khi có lý do.
- Xác định gate cho mã mới và gate cho toàn bộ mã.
- Thiết lập điều kiện bắt buộc, cảnh báo và mục tiêu cải thiện.
- Quản lý ngoại lệ, false positive và accepted risk có dấu vết.
- Lưu lịch sử thay đổi cấu hình để giải thích kết quả trước/sau.

Đừng chọn công cụ chỉ vì nó có một Quality Gate mặc định. Hãy xác minh nhóm có thể diễn đạt chính sách của mình, quản lý baseline và xử lý dữ liệu thiếu mà không biến trạng thái chưa phân tích thành đạt.

### Tích hợp SCM và CI

Kiểm tra khả năng tích hợp với hệ thống đang dùng:

- Git hosting và PR provider.
- CI runner, build system và container image.
- Status check hoặc commit status gắn với đúng SHA.
- Hiển thị finding ngay trong diff/PR hoặc liên kết tới dashboard.
- Trigger khi commit, PR update, merge queue, push main và lịch định kỳ.
- Xử lý force push, rebase, đổi tên nhánh và run bị superseded.
- API, webhook và cơ chế tự động tạo/cập nhật ticket.

Một tích hợp chỉ đăng link dashboard có thể chưa đủ nếu reviewer cần xem finding trong PR. Ngược lại, comment trực tiếp vào diff cần tránh spam và phải cập nhật khi finding được sửa hoặc di chuyển.

### Báo cáo và quản trị

Xác định người dùng cần những góc nhìn nào:

- Developer: finding tại file/dòng, lý do và hướng sửa.
- Reviewer: findings mới, thay đổi metric và điều kiện gate.
- Module owner: backlog theo module, priority và thời gian xử lý.
- Security team: vulnerability, hotspot, trạng thái xác minh và ngoại lệ.
- Engineering leadership: xu hướng theo repository, release và nhóm.
- Platform team: độ ổn định pipeline, thời gian phân tích và lỗi tích hợp.

Kiểm tra khả năng phân quyền theo project/team, ownership, audit log, export dữ liệu và retention. Dashboard tổng hợp chỉ hữu ích khi số liệu có định nghĩa thống nhất và có thể truy vết tới commit.

## Xác định ràng buộc phi chức năng

Ngoài tính năng, cần xem các ràng buộc ảnh hưởng đến việc triển khai và vận hành.

### Bảo mật và quyền riêng tư

Source code, log, finding và metadata repository có thể chứa thông tin nhạy cảm. Hãy xác định:

- Mã nguồn được gửi tới dịch vụ bên ngoài hay phân tích trong hạ tầng của tổ chức?
- Dữ liệu được lưu ở khu vực địa lý nào và trong bao lâu?
- Ai có quyền xem source snippet, finding và báo cáo?
- Có hỗ trợ SSO, nhóm người dùng, RBAC và audit log không?
- Token kết nối SCM/CI có thể giới hạn theo repository và quyền tối thiểu không?
- Có chính sách xóa dữ liệu khi ngừng sử dụng hoặc hết thời hạn lưu trữ không?
- Dữ liệu có được dùng cho mục đích khác theo điều khoản dịch vụ không?

Nếu tổ chức có yêu cầu data residency, phân loại dữ liệu hoặc kiểm soát truy cập đặc biệt, hãy đưa chúng thành điều kiện bắt buộc và yêu cầu bằng chứng từ nhà cung cấp. Không suy đoán từ nhãn “cloud”, “private” hoặc “enterprise”.

### Triển khai và vận hành

So sánh mô hình SaaS, self-hosted hoặc hybrid theo nhu cầu thực tế:

| Mô hình | Điểm cần đánh giá | Chi phí/trách nhiệm thường gặp |
|---|---|---|
| SaaS | Khu vực lưu dữ liệu, tích hợp, SLA, giới hạn phân tích và khả năng quản trị. | Nhà cung cấp vận hành nền tảng; tổ chức quản lý cấu hình, quyền và kết nối. |
| Self-hosted | Hạ tầng, backup, nâng cấp, HA, bảo mật, capacity và plugin. | Tổ chức chịu trách nhiệm vận hành, cập nhật và phục hồi dịch vụ. |
| Hybrid | Thành phần nào chạy trong mạng nội bộ, dữ liệu nào được gửi ra ngoài và cách đồng bộ. | Cần quản lý cả hai môi trường, kết nối và ranh giới dữ liệu. |

Đánh giá thêm thời gian triển khai, yêu cầu quản trị viên, khả năng mở rộng, backup/restore, nâng cấp và hỗ trợ sự cố. Self-hosted không tự động an toàn hơn nếu tổ chức không có nguồn lực vá lỗi và vận hành. SaaS cũng không tự động phù hợp nếu điều khoản dữ liệu không đáp ứng chính sách nội bộ.

### Hiệu năng và trải nghiệm developer

Đo thời gian phân tích ở repository đại diện, không chỉ dựa trên con số benchmark của nhà cung cấp. Kiểm tra thời gian cold run và incremental run, số job chạy đồng thời, mức tài nguyên CI, cache và khả năng xử lý monorepo.

Đánh giá trải nghiệm sử dụng:

- Developer có thể xem finding ngay trong IDE hoặc PR không?
- Thông báo có nêu rule, vị trí, severity và lý do không?
- Có cách đánh dấu false positive hoặc yêu cầu review không?
- Finding được cập nhật khi sửa mã hay vẫn để lại comment cũ?
- Dashboard có tải nhanh và lọc theo project/module/owner không?
- Người dùng có thể tìm tài liệu và tự xử lý lỗi tích hợp không?

Một nền tảng tạo nhiều cảnh báo nhưng khó hiểu có thể làm developer mất niềm tin. Hãy đánh giá cả độ chính xác, mức hữu ích và thời gian cần để xử lý một finding.

## Phân biệt công cụ chuyên biệt và nền tảng tổng hợp

Không phải mọi nhu cầu đều cần một sản phẩm duy nhất. Có thể kết hợp nhiều loại công cụ:

| Nhóm công cụ | Vai trò thường gặp | Điểm cần kiểm tra |
|---|---|---|
| Static analyzer theo ngôn ngữ | Rule về bug, style, type và maintainability. | Độ sâu theo ngôn ngữ, khả năng tùy chỉnh và tích hợp build. |
| Nền tảng quản lý chất lượng mã | Tập trung findings, metrics, profiles, gates và dashboard. | New-code analysis, branch/PR integration, quyền và lịch sử. |
| Công cụ phân tích bảo mật mã nguồn | Tìm pattern dễ dẫn đến vulnerability và hỗ trợ triage. | Độ chính xác, dữ liệu luồng, severity, hotspot và quy trình xác minh. |
| Công cụ coverage | Ghi nhận dòng/nhánh được chạy trong test. | Tích hợp test runner, report format và source mapping. |
| Công cụ lint/format | Chuẩn hóa style và phát hiện vấn đề nhanh trong editor/CI. | Tốc độ, cấu hình dùng chung và khả năng chặn commit/PR. |
| Nền tảng CI/SCM | Kích hoạt workflow, chạy job và áp required checks. | Trigger, artifact, status theo SHA, quyền và concurrency. |

Một nền tảng tổng hợp có thể giảm công sức tích hợp và thống nhất dashboard. Công cụ chuyên biệt có thể phân tích sâu hơn một số ngôn ngữ hoặc loại rủi ro. Nếu kết hợp, cần quy định nguồn dữ liệu chính, cách khử trùng lặp, định danh finding và nơi đánh giá Quality Gate để tránh hai hệ thống đưa ra quyết định mâu thuẫn.

### Ví dụ về nhóm công cụ cần khảo sát

Tùy ngôn ngữ và nhu cầu, nhóm có thể đưa các nhóm/sản phẩm sau vào danh sách nghiên cứu:

- Nền tảng quản lý chất lượng mã như SonarQube/SonarQube Cloud hoặc Qodana.
- Công cụ phân tích bảo mật mã nguồn như CodeQL hoặc Semgrep.
- Analyzer theo hệ sinh thái Java như PMD, Checkstyle, SpotBugs.
- Công cụ coverage như JaCoCo cho Java.
- Lint/type checker gắn với ngôn ngữ như ESLint/TypeScript compiler hoặc analyzer tương ứng của từng hệ sinh thái.

Đây là ví dụ để xây dựng shortlist, không phải khuyến nghị sản phẩm hay khẳng định mọi phiên bản đều có cùng tính năng. Trước khi chọn, hãy kiểm tra phiên bản hiện hành, ma trận hỗ trợ, license, mô hình triển khai, giới hạn sử dụng và cách tích hợp trong môi trường thực tế.

## Phân loại tiêu chí: bắt buộc, nên có và tùy chọn

Nếu mọi tính năng đều được đánh dấu bắt buộc, nhóm có thể loại bỏ các giải pháp phù hợp chỉ vì một tiện ích ít sử dụng. Hãy phân cấp yêu cầu:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| **Must-have** | Không đáp ứng thì không thể triển khai hoặc vi phạm ràng buộc. | Hỗ trợ ngôn ngữ chính, PR integration, RBAC, data residency bắt buộc, xuất report coverage. |
| **Should-have** | Rất có giá trị nhưng có thể giải quyết bằng cách khác trong giai đoạn đầu. | IDE feedback, API/webhook, dashboard theo module, branch analysis. |
| **Could-have** | Hữu ích nếu chi phí hợp lý, không quyết định lựa chọn. | Báo cáo tùy biến nâng cao, gợi ý sửa tự động, tích hợp bổ sung. |
| **Out of scope** | Chưa cần hoặc không thuộc mục tiêu hiện tại. | Phân tích loại artifact không được dùng trong sản phẩm. |

Mỗi must-have cần có cách xác minh. Ví dụ “hỗ trợ Java” cần được kiểm tra trên project thực tế, còn “bảo mật tốt” phải được chuyển thành tiêu chí như SSO, RBAC, audit log, mã hóa, vị trí lưu dữ liệu và quy trình xóa dữ liệu.

## Xây dựng ma trận đánh giá có trọng số

Sau khi lọc các điều kiện bắt buộc, có thể chấm điểm các giải pháp còn lại. Chọn tiêu chí gắn với mục tiêu đã thống nhất, đặt trọng số và định nghĩa thang điểm trước khi xem kết quả để giảm thiên lệch.

Ví dụ ma trận minh họa:

| Tiêu chí | Trọng số | Bằng chứng cần thu thập |
|---|---:|---|
| Phân tích ngôn ngữ/framework chính xác | 20% | Kết quả trên repository đại diện, độ bao phủ file và rule. |
| Tích hợp PR/CI và status theo SHA | 20% | PR thử nghiệm, required check, xử lý commit mới và force push. |
| Chất lượng findings và khả năng triage | 15% | Mẫu bug/vulnerability, false positive, vị trí và hướng xử lý. |
| Metrics, baseline và Quality Gate | 15% | Coverage import, duplication, complexity, new-code gate. |
| Bảo mật và quản trị dữ liệu | 15% | Tài liệu triển khai, quyền, audit, data location và retention. |
| Hiệu năng và trải nghiệm developer | 10% | Thời gian cold/incremental run, usability và thông báo. |
| Tổng chi phí và khả năng vận hành | 5% | License, hạ tầng, nhân lực, nâng cấp và hỗ trợ. |

Trọng số trên chỉ là ví dụ. Nếu dữ liệu nhạy cảm là ràng buộc hàng đầu, bảo mật có thể là điều kiện loại trừ thay vì chỉ được chấm 15%. Nếu tổ chức có nhiều ngôn ngữ, độ bao phủ ngôn ngữ có thể cần trọng số cao hơn.

Có thể dùng thang 1-5:

- **1:** không đáp ứng hoặc chỉ có workaround không chấp nhận được.
- **2:** đáp ứng một phần, cần nhiều thao tác thủ công.
- **3:** đáp ứng yêu cầu cơ bản với một số giới hạn đã biết.
- **4:** đáp ứng tốt, tích hợp ổn định và có bằng chứng.
- **5:** đáp ứng đầy đủ, đã kiểm chứng trong nhiều tình huống đại diện.

Điểm tổng có thể tính theo công thức:

\[
Score=\sum_{i=1}^{n} Weight_i\times Rating_i
\]

Nếu trọng số được biểu diễn dưới dạng phần trăm, chuẩn hóa hoặc giữ cùng thang để các phương án có thể so sánh. Không dùng điểm tổng để bù cho một must-have bị thiếu. Một sản phẩm có điểm trung bình cao nhưng không đáp ứng yêu cầu dữ liệu bắt buộc vẫn phải bị loại.

## Thiết kế proof of concept (PoC)

Tài liệu sản phẩm và demo giúp lập shortlist, nhưng quyết định nên dựa trên thử nghiệm với repository thật hoặc bản sao đã được làm sạch. PoC cần đủ đại diện nhưng có phạm vi kiểm soát.

### Chọn repository thử nghiệm

Chọn ít nhất một repository có đặc điểm đại diện cho hệ thống:

- Có ngôn ngữ/framework chính.
- Có test và coverage report thực tế.
- Có PR với thay đổi nhỏ và thay đổi lớn.
- Có một phần mã cũ để thử baseline/new-code analysis.
- Có module hoặc file với findings đã biết để đối chiếu kết quả.
- Có build và CI gần với production.

Nếu hệ thống có monorepo hoặc nhiều ngôn ngữ, thêm một repository/module thứ hai để kiểm tra giới hạn. Không nên chỉ thử trên một dự án mẫu nhỏ do nhà cung cấp cung cấp.

### Kịch bản PoC cần thực hiện

1. Kết nối repository và phân tích snapshot ban đầu.
2. Kiểm tra file/ngôn ngữ bị bỏ qua và lý do.
3. Nhập test execution report và coverage report.
4. Mở PR có bug/code smell mẫu và xác nhận finding xuất hiện đúng vị trí.
5. Tạo một finding bảo mật hoặc dùng ví dụ an toàn đã biết để kiểm tra phân loại.
6. Thay đổi mã để xác nhận finding được cập nhật/đóng trên commit mới.
7. Kiểm tra baseline, new-code scope và cách phân loại finding cũ/mới.
8. Cấu hình Quality Profile và Quality Gate cho một repository thí điểm.
9. Thử gate pass, fail, missing report và scanner error.
10. Force push/rebase hoặc cập nhật PR để kiểm tra kết quả stale và status theo SHA.
11. Kiểm tra phân quyền, audit log, export và xóa dữ liệu thử nghiệm.
12. Đo thời gian chạy, tài nguyên, độ ổn định và công sức vận hành.

Ghi lại cấu hình, commit SHA, thời gian, log và kết quả của từng kịch bản. Nếu phải thay đổi cấu hình để một công cụ hoạt động, lưu lại thao tác và đánh giá chi phí duy trì sau này.

### Đánh giá chất lượng findings

Không chỉ đếm số cảnh báo. Lấy một mẫu findings theo nhóm:

- Vấn đề đã biết mà công cụ phải phát hiện.
- Cảnh báo mới có khả năng là bug hoặc vulnerability.
- False positive hoặc cảnh báo thiếu ngữ cảnh.
- Finding trùng lặp giữa các lần chạy hoặc nhiều analyzer.
- Finding cần security reviewer xác minh.

Đánh giá độ chính xác, mức độ hữu ích, độ rõ của bằng chứng, khả năng gán owner và thời gian xử lý. Công cụ báo nhiều finding hơn không nhất thiết tốt hơn nếu nhóm không thể phân biệt rủi ro thật với nhiễu.

## Tính tổng chi phí sở hữu (TCO)

Giá license chỉ là một phần chi phí. Hãy ước tính:

- License/subscription theo người dùng, dòng mã, repository, lần phân tích hoặc mức sử dụng.
- Hạ tầng server, database, storage, backup và network nếu self-hosted.
- Runner time, cache, artifact storage và chi phí CI tăng thêm.
- Thời gian cài đặt, tích hợp SCM/CI, viết rule và chuyển đổi dữ liệu.
- Công sức quản trị user, profile, gate, exception và nâng cấp.
- Đào tạo developer, reviewer và security team.
- Chi phí xử lý false positive và duy trì các analyzer bổ sung.
- Hỗ trợ nhà cung cấp, SLA và chi phí gián đoạn.

So sánh chi phí theo cùng khoảng thời gian và quy mô dự kiến. Một giải pháp rẻ ở giai đoạn thử nghiệm có thể tăng giá mạnh khi số dòng mã hoặc người dùng tăng. Một giải pháp tự host có thể không thu license cao nhưng cần đội vận hành và thời gian cập nhật bảo mật.

## Quyết định chọn nền tảng theo lộ trình

Không nhất thiết triển khai mọi khả năng ngay từ ngày đầu. Có thể chia lộ trình:

### Giai đoạn 1: kiểm soát cơ bản

- Tích hợp scanner vào CI và PR.
- Bảo đảm build/test/report hợp lệ.
- Áp Quality Profile chuẩn cho ngôn ngữ chính.
- Đặt gate cho mã mới với một số điều kiện rủi ro cao.
- Gắn finding với owner và lưu trạng thái.

### Giai đoạn 2: mở rộng và chuẩn hóa

- Mở rộng sang repository/module khác.
- Quản lý baseline và backlog legacy.
- Chuẩn hóa profile, gate và exception process.
- Bổ sung dashboard theo team/module.
- Kết nối ticketing, API và thông báo.

### Giai đoạn 3: tối ưu liên tục

- Hiệu chỉnh rule theo dữ liệu false positive và sự cố.
- Theo dõi xu hướng quality metrics và thời gian remediation.
- Tự động hóa ownership, deduplication và báo cáo.
- Tối ưu incremental analysis và CI cost.
- Định kỳ đánh giá lại sản phẩm, license, rủi ro và khả năng đáp ứng.

Lộ trình nên dựa trên năng lực nhóm và mức rủi ro. Đừng mở rộng trước khi một repository thí điểm có kết quả ổn định và owner có thể vận hành.

## Những sai lầm thường gặp khi chọn công cụ

- **Chọn theo độ nổi tiếng:** tên tuổi không chứng minh công cụ phù hợp với ngôn ngữ, CI và yêu cầu dữ liệu của tổ chức.
- **Chỉ xem danh sách rule:** số lượng rule không phản ánh độ chính xác, ngữ cảnh hoặc khả năng xử lý.
- **Bỏ qua tích hợp PR:** dashboard riêng khiến reviewer phải chuyển ngữ cảnh và findings khó gắn với thay đổi.
- **Không thử report thật:** coverage có thể thiếu hoặc sai source mapping dù tài liệu nói có hỗ trợ.
- **Đặt mọi cảnh báo thành blocking:** pipeline chậm, PR bị chặn bởi nhiễu và developer tìm cách bỏ qua công cụ.
- **Không quản lý mã cũ:** baseline thiếu khiến gate không thể áp dụng hoặc tạo cảm giác an toàn giả.
- **Không tính TCO:** quên runner, vận hành, quản trị, nâng cấp và đào tạo.
- **Không kiểm tra quyền dữ liệu:** source code hoặc finding có thể được lưu ở nơi không phù hợp chính sách.
- **Không có owner vận hành:** profile, gate và integration lỗi dần theo thời gian mà không ai duy trì.
- **Đánh giá bằng một demo đẹp:** không kiểm tra PR thật, run bị hủy, force push, missing report và tình huống lỗi.

## Ví dụ: chọn giải pháp cho nhóm phát triển nhiều service

Giả sử một tổ chức có 25 repository, phần lớn là Java và TypeScript, dùng Git hosting nội bộ và CI chạy trên runner tự quản. Nhóm muốn phát hiện bug/vulnerability mới trong PR, theo dõi coverage và duplication, đồng thời giữ source code trong hạ tầng được kiểm soát.

Nhóm xác định các điều kiện must-have:

- Phân tích chính xác Java và TypeScript ở phiên bản đang dùng.
- Có PR integration hoặc API để công bố status theo đúng commit SHA.
- Nhập được coverage report từ công cụ hiện tại.
- Có baseline/new-code analysis và Quality Gate.
- Hỗ trợ mô hình triển khai đáp ứng chính sách dữ liệu.
- Có RBAC, audit và cơ chế quản lý nhiều repository.

Các tiêu chí should-have gồm IDE feedback, dashboard theo team, API tạo ticket và khả năng tái sử dụng profile. Nhóm chọn hai giải pháp đáp ứng must-have để chạy PoC trên một service Java có coverage và một service TypeScript có nhiều PR.

Trong PoC, nhóm kiểm tra một PR có finding bảo mật mới, một PR chỉ thay đổi tài liệu, một PR thiếu coverage report và một PR được force push khi CI đang chạy. Kết quả cho thấy một giải pháp phân tích sâu Java nhưng cần nhiều cấu hình thủ công cho TypeScript; giải pháp còn lại tích hợp PR thuận tiện hơn nhưng cần kiểm tra kỹ giới hạn của một số rule bảo mật. Nhóm ghi điểm theo ma trận, tính chi phí vận hành và xác định có cần giữ một analyzer chuyên biệt bổ sung hay không.

Ví dụ này không kết luận sản phẩm nào tốt hơn. Quyết định phụ thuộc bằng chứng của PoC, ràng buộc dữ liệu, năng lực vận hành và ưu tiên của tổ chức. Điều quan trọng là nhóm có thể giải thích vì sao một giải pháp được chọn và những giới hạn nào đã được chấp nhận.

## Mẫu tài liệu yêu cầu lựa chọn

Trước khi mời nhà cung cấp demo hoặc bắt đầu PoC, có thể ghi lại yêu cầu theo mẫu:

| Nhóm | Nội dung cần điền |
|---|---|
| Mục tiêu | Những rủi ro hoặc điểm nghẽn cần giải quyết. |
| Repository | Số lượng, kích thước, monorepo/service và nhóm owner. |
| Ngôn ngữ/framework | Phiên bản, build tool, runtime và test tool. |
| SCM/CI | Git provider, PR workflow, runner, trigger và merge policy. |
| Phân tích | Bug, vulnerability, code smell, hotspot và rule tùy chỉnh. |
| Metrics | Coverage type/report, duplication, complexity và baseline. |
| Governance | Quality Profile, Gate, exception, ownership và audit. |
| Bảo mật dữ liệu | Mô hình triển khai, vùng lưu trữ, quyền, retention và xóa dữ liệu. |
| Vận hành | Hiệu năng, HA, backup, upgrade, support và owner. |
| Chi phí | License, hạ tầng, CI usage, triển khai và nhân lực. |
| PoC | Repository, kịch bản, bằng chứng và tiêu chí pass/fail. |
| Quyết định | Điểm mạnh, giới hạn, rủi ro còn lại và lý do lựa chọn. |

Mẫu này là tài liệu làm rõ yêu cầu nội bộ, không phải bảng chấm điểm thay thế cho PoC. Những trường chưa biết nên được ghi là cần xác minh, không tự điền bằng giả định.

## Checklist xác định nhu cầu trước khi chọn

- [ ] Đã mô tả vấn đề hiện tại và mục tiêu có thể đo.
- [ ] Đã xác định ngôn ngữ, framework, compiler và build tool thực tế.
- [ ] Đã khảo sát số repository, module, monorepo và tần suất PR.
- [ ] Đã vẽ workflow commit, PR, main branch và scheduled scan.
- [ ] Đã xác định findings, metrics và loại test report cần hỗ trợ.
- [ ] Đã xác định yêu cầu rule, Quality Profile, Quality Gate, baseline và exception.
- [ ] Đã xác định tích hợp SCM/CI, status theo SHA, artifact và API/webhook.
- [ ] Đã phân loại must-have, should-have, could-have và out of scope.
- [ ] Đã ghi yêu cầu bảo mật, quyền, data residency, retention và audit.
- [ ] Đã đánh giá SaaS, self-hosted hoặc hybrid theo nguồn lực vận hành.
- [ ] Đã tính TCO gồm license, CI, hạ tầng, quản trị và đào tạo.
- [ ] Đã xây ma trận tiêu chí/trọng số trước khi chấm điểm.
- [ ] Đã chọn repository và kịch bản PoC đại diện.
- [ ] Đã kiểm tra findings thật, false positive, report thiếu và run bị thay thế.
- [ ] Đã ghi lại bằng chứng, giới hạn và rủi ro còn lại của từng giải pháp.
- [ ] Đã xác định owner duy trì nền tảng và lộ trình triển khai.

Chọn nền tảng kiểm tra liên tục nên bắt đầu từ vấn đề và ràng buộc của tổ chức. Khi hiểu repository, ngôn ngữ, workflow, loại findings, metrics, bảo mật dữ liệu và nguồn lực vận hành, nhóm có thể chuyển nhu cầu thành tiêu chí bắt buộc và thử nghiệm có thể kiểm chứng. Hãy dùng PoC trên dự án thật, đánh giá chất lượng findings cùng chi phí sở hữu và ghi rõ giới hạn còn lại. Quyết định dựa trên bằng chứng sẽ giúp công cụ hỗ trợ commit, PR và CI một cách nhất quán, đồng thời tạo nền tảng cho cải thiện chất lượng mã lâu dài.
