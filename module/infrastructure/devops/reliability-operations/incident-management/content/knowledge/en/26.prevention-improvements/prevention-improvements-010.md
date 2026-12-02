# Theo dõi hành động quá hạn, bị hủy hoặc không còn phù hợp

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Cải tiến phòng ngừa

Sau một incident, nhóm thường tạo ra nhiều hành động cải tiến: bổ sung cảnh báo, sửa runbook, thêm kiểm tra trước khi rollout, cải thiện quyền truy cập, diễn tập quy trình hoặc thay đổi kiến trúc. Việc ghi các hành động vào báo cáo chỉ là bước đầu. Nếu không theo dõi, chúng có thể quá hạn, bị chặn, bị bỏ quên, bị hủy mà không có lý do hoặc tiếp tục tồn tại dù hệ thống đã thay đổi khiến chúng không còn phù hợp.

Một action quá hạn không tự động có nghĩa owner thiếu trách nhiệm; có thể phạm vi chưa rõ, dependency chưa được giải quyết, nguồn lực thay đổi hoặc giả định ban đầu không còn đúng. Ngược lại, đổi deadline liên tục hay đóng action bằng cách xóa khỏi danh sách có thể che giấu rủi ro chưa được xử lý. Cần có cơ chế theo dõi minh bạch để biết **việc nào đang mở, việc nào chậm, vì sao chậm, việc nào cần escalates, việc nào nên hủy hoặc thay thế và rủi ro còn lại được ai chấp nhận**.

Bài học thuộc năng lực quản lý sự cố dịch vụ: từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Theo dõi action là cách biến bài học sau incident thành thay đổi thực tế có thể kiểm chứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái công việc với cờ quá hạn, mức rủi ro và quyết định xử lý action.
2. Duy trì một nguồn dữ liệu thống nhất cho action phát sinh từ incident, postmortem, audit hoặc diễn tập.
3. Phát hiện action quá hạn, bị chặn, không có owner hoặc không còn phù hợp.
4. Đánh giá tác động của việc trì hoãn và ưu tiên xử lý theo rủi ro còn lại.
5. Thực hiện quy trình đổi owner, điều chỉnh deadline, hủy, đánh dấu obsolete hoặc thay thế action có kiểm soát.
6. Ghi nhận lý do, người quyết định, bằng chứng và biện pháp xử lý rủi ro khi action bị đóng mà chưa hoàn thành.
7. Xác minh hiệu quả sau khi action được triển khai, thay vì chỉ kiểm tra trạng thái công việc.
8. Theo dõi xu hướng action backlog và báo cáo trách nhiệm cải tiến cho các bên liên quan.

## 2. Vì sao cần theo dõi action sau incident?

Một báo cáo sau incident có thể xác định rằng alert thiếu phân đoạn, runbook không hướng dẫn rollback khi migration đang chạy hoặc service có một dependency dùng chung gây phạm vi ảnh hưởng lớn. Nếu action tương ứng không được thực hiện, điều kiện góp phần vẫn còn và incident tương tự có thể tái diễn.

Các vấn đề thường gặp gồm:

- Action chỉ được ghi trong báo cáo, không được đưa vào hệ thống quản lý công việc chung.
- Không có một owner chịu trách nhiệm cuối cùng; nhiều người cùng được gắn tên nhưng không ai theo dõi.
- Deadline được đặt theo mong muốn mà không xét dependency, nguồn lực hoặc quy trình phê duyệt.
- Action bị chặn nhưng trạng thái không được cập nhật và không ai escalates.
- Deadline trôi qua nhiều lần nhưng không đánh giá lại rủi ro.
- Action bị hủy để giảm backlog mà không xem xét liệu rủi ro gốc còn tồn tại.
- Hệ thống đã thay đổi nhưng action cũ vẫn mở, gây nhiễu và làm mất tập trung.
- Action được đánh dấu complete ngay khi merge code, dù chưa triển khai hoặc chưa kiểm tra hiệu quả.
- Không có bằng chứng cho thấy thay đổi đã giảm khả năng tái diễn hoặc giảm tác động.

Theo dõi tốt giúp tổ chức nhìn thấy khoảng cách giữa điều đã học và điều đã thay đổi. Nó cũng giúp quản lý ưu tiên nguồn lực, phát hiện rủi ro tồn đọng và tránh tạo cảm giác an toàn giả từ một báo cáo postmortem đã phát hành.

## 3. Phân biệt trạng thái action và tình trạng quá hạn

Điểm quan trọng là **quá hạn không nhất thiết là một trạng thái workflow riêng**. Một action có thể đang In progress nhưng đã quá deadline; cũng có thể đang Blocked và quá hạn. Vì vậy, nên theo dõi trạng thái công việc và các cờ quản lý riêng biệt.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Open / Accepted** | Action đã được chấp nhận, chưa bắt đầu | Owner đã nhận việc, đang chờ lịch triển khai |
| **In progress** | Đang thực hiện | Đang bổ sung alert theo region |
| **Blocked** | Không thể tiếp tục do dependency hoặc trở ngại cụ thể | Chờ cấp quyền hoặc đội nền tảng thay đổi API |
| **Ready for verification** | Đã triển khai, chờ kiểm tra tiêu chí hoàn tất | Rule đã deploy, cần diễn tập test alert |
| **Completed / Verified** | Đã đáp ứng tiêu chí và có bằng chứng xác minh | Test alert đến đúng on-call và được acknowledge |
| **Overdue** | Deadline đã qua nhưng action chưa đạt trạng thái đóng hợp lệ | Action vẫn In progress sau ngày đến hạn |
| **At risk** | Có nguy cơ không đạt deadline hoặc mục tiêu | Dependency chưa xác nhận lịch, thời gian dự phòng thấp |
| **Cancelled** | Có quyết định dừng action trước khi hoàn tất | Action trùng với một chương trình đã được phê duyệt |
| **Obsolete** | Bối cảnh đã thay đổi khiến action không còn giải quyết rủi ro hiện tại | Service được retire, control cũ không còn áp dụng |
| **Superseded** | Action được thay thế bởi action khác có phạm vi hoặc cách xử lý mới | Thay checklist thủ công bằng guardrail tự động |

### Overdue là cờ tính từ dữ liệu

Một quy tắc đơn giản:

- Action chưa đóng và ngày hiện tại đã qua due date: đánh dấu overdue.
- Action chưa tới due date nhưng có dependency hoặc tiến độ cho thấy nguy cơ trễ: đánh dấu at risk.
- Action đã completed, cancelled, obsolete hoặc superseded: không tính là open overdue; vẫn lưu lịch sử và lý do.
- Action thiếu due date: không được xem là đúng hạn; cần bổ sung mốc cam kết hoặc giải thích vì sao chưa thể ấn định.

Nếu tổ chức có trạng thái riêng cho overdue, vẫn cần giữ trạng thái workflow gốc để biết công việc đang ở bước nào. Không để một nhãn overdue che mất việc action đang blocked hay đang chờ verification.

## 4. Nguyên tắc quản lý action

### 4.1. Một action có một owner chịu trách nhiệm

Có thể có nhiều người hỗ trợ, nhưng cần một owner rõ ràng chịu trách nhiệm cập nhật trạng thái, điều phối dependency và báo khi cần hỗ trợ. Owner không nhất thiết tự thực hiện mọi phần việc. Nếu owner rời nhóm hoặc đổi vai trò, phải chuyển ownership có xác nhận.

### 4.2. Theo dõi rủi ro, không chỉ theo dõi deadline

Một action quá hạn sửa lỗi chính tả trong runbook có thể có tác động thấp; action quá hạn bổ sung kiểm tra tính toàn vẹn giao dịch có thể để lại rủi ro nghiêm trọng. Mức ưu tiên phải phản ánh hậu quả nếu action chưa hoàn thành, khả năng tái diễn, phạm vi ảnh hưởng và biện pháp kiểm soát tạm thời.

### 4.3. Không thay đổi deadline để làm đẹp báo cáo

Đổi deadline có thể hợp lý khi phạm vi hoặc dependency thay đổi, nhưng cần ghi deadline cũ, deadline mới, lý do, người phê duyệt và tác động lên rủi ro. Không cập nhật ngày mới mà xóa lịch sử trễ.

### 4.4. Không xóa action bị hủy hoặc obsolete

Giữ record để truy nguyên bài học, quyết định và rủi ro còn lại. Đóng action với disposition phù hợp và liên kết action thay thế nếu có. Backlog hiện tại có thể loại action đã đóng khỏi danh sách đang mở, nhưng lịch sử phải còn.

### 4.5. Đóng việc dựa trên bằng chứng

Hoàn thành code, tạo pull request hoặc cập nhật tài liệu chưa chắc đã đạt mục tiêu. Tiêu chí đóng cần nêu kết quả cần chứng minh, ví dụ test, diễn tập, rollout, metric hoặc xác nhận của service owner.

### 4.6. Chấp nhận rủi ro phải có thẩm quyền và thời hạn xem xét

Nếu tổ chức quyết định không làm một action vì chi phí cao hoặc lợi ích thấp, cần ghi ai chấp nhận rủi ro, căn cứ, biện pháp thay thế và thời điểm xem xét lại. Không dùng trạng thái Cancelled để che một quyết định chấp nhận rủi ro chưa được phê duyệt.

## 5. Nguồn dữ liệu và cấu trúc action register

Duy trì một action register thống nhất hoặc một hệ thống có thể tổng hợp từ các nguồn chính thức. Mỗi action cần có định danh ổn định để liên kết với incident, postmortem, issue kỹ thuật, change record và evidence.

### Trường thông tin khuyến nghị

| Trường | Nội dung |
|---|---|
| **Action ID** | Mã duy nhất, không tái sử dụng |
| **Source** | Incident ID, postmortem, audit, exercise hoặc review |
| **Title / description** | Kết quả cụ thể cần đạt |
| **Risk addressed** | Rủi ro hoặc contributing factor cần xử lý |
| **Owner** | Một người/role chịu trách nhiệm |
| **Accountable owner** | Người chịu trách nhiệm ưu tiên hoặc chấp nhận rủi ro nếu cần |
| **Priority** | Mức ưu tiên theo tiêu chí nội bộ |
| **Workflow status** | Open, in progress, blocked, verification, completed, cancelled, obsolete, superseded |
| **Due date** | Ngày cam kết và múi giờ nếu cần |
| **Created date** | Ngày action được tạo |
| **Last updated** | Lần cập nhật gần nhất |
| **Blocker / dependency** | Điều kiện đang ngăn tiến độ |
| **Completion criteria** | Bằng chứng cần có để đóng |
| **Verification evidence** | Link test, deployment, exercise, metric hoặc review |
| **Disposition** | Lý do hủy, obsolete, superseded hoặc chấp nhận rủi ro |
| **Replacement link** | Action mới thay thế, nếu có |
| **Review date** | Ngày xem xét lại nếu action bị hoãn hoặc rủi ro được chấp nhận |

### Ví dụ action register

| ID | Action | Owner | Status | Due date | Risk / next step |
|---|---|---|---|---|---|
| PIR-101 | Thêm alert checkout timeout theo region | Observability owner | In progress | 2026-12-10 | Kiểm tra routing bằng test alert |
| PIR-102 | Bổ sung rollback khi migration đang chạy | Checkout owner | Blocked | 2026-12-08 | Chờ database owner review |
| PIR-103 | Diễn tập chuyển giao IC qua ca | Incident manager | Overdue flag | 2026-11-28 | Chưa có lịch diễn tập mới |
| PIR-104 | Thêm dashboard provider latency | Payment owner | Ready for verification | 2026-12-12 | Xác minh metric và alert |

Ngày trong bảng chỉ là ví dụ minh họa. Hệ thống thực tế cần dùng deadline được thống nhất theo lịch và chính sách của tổ chức.

## 6. Quy trình phát hiện action quá hạn

### Bước 1 — Xác định dữ liệu đúng

Lấy danh sách action chưa đóng, due date, trạng thái, owner và lần cập nhật cuối. Kiểm tra timezone, định dạng ngày, action trùng lặp và các record đã bị thay thế. Không đánh dấu overdue dựa trên một trường ngày bị thiếu hoặc sai định dạng mà chưa xác minh.

### Bước 2 — Tính trạng thái thời gian

Với mỗi action:

- Due date đã qua và chưa đóng: overdue.
- Due date chưa qua nhưng dependency chưa có kế hoạch hoặc tiến độ không đạt: at risk.
- Không có due date hoặc owner: thiếu kiểm soát, cần xử lý như một ngoại lệ.
- Đã đóng: kiểm tra disposition và bằng chứng; không đưa vào open backlog.
- Đã đổi deadline: giữ cả deadline ban đầu và lịch sử điều chỉnh.

### Bước 3 — Xác định tuổi của action

Không chỉ xem action trễ bao nhiêu ngày. Xem tổng thời gian mở, thời gian blocked, số lần đổi owner/deadline, thời gian không có cập nhật và thời điểm review gần nhất. Action chưa tới deadline nhưng tồn tại quá lâu cũng có thể cho thấy việc định nghĩa hoặc ưu tiên chưa phù hợp.

### Bước 4 — Đánh giá rủi ro còn lại

Hỏi:

- Điều kiện gây incident trước đây đã còn tồn tại không?
- Action có biện pháp kiểm soát tạm thời không?
- Nếu incident tái diễn, phạm vi và tác động có thể là gì?
- Có SLO, dữ liệu, bảo mật hoặc nghĩa vụ khách hàng nào đang chịu rủi ro?
- Action có dependency cần escalates không?
- Có thay đổi hệ thống nào làm giả định ban đầu không còn đúng?

### Bước 5 — Liên hệ owner và xác nhận kế hoạch

Yêu cầu owner cập nhật trạng thái, lý do trễ, việc đã làm, blocker, mốc tiếp theo và hỗ trợ cần thiết. Nếu owner không còn phù hợp, chuyển ownership. Không chỉ gửi một thông báo tự động rồi coi như đã quản lý action.

### Bước 6 — Escalate theo mức rủi ro

Action quá hạn có rủi ro cao cần được đưa tới accountable owner hoặc governance forum theo quy trình. Đề xuất lựa chọn rõ ràng: bổ sung nguồn lực, giảm phạm vi có kiểm soát, triển khai biện pháp tạm thời, đổi deadline có rationale, hoặc chấp nhận rủi ro có thẩm quyền.

~~~mermaid
flowchart TD
    A["Tổng hợp action chưa đóng"] --> B["Kiểm tra owner, due date, status và last update"]
    B --> C{"Quá hạn hoặc có nguy cơ trễ?"}
    C -- "Không" --> D["Theo dõi theo cadence"]
    C -- "Có" --> E["Đánh giá blocker và rủi ro còn lại"]
    E --> F{"Rủi ro cao hoặc kiểm soát tạm thời không đủ?"}
    F -- "Có" --> G["Escalate tới accountable owner"]
    F -- "Không" --> H["Owner cập nhật kế hoạch và mốc mới"]
    G --> I["Quyết định: nguồn lực, mitigation, deadline hoặc risk acceptance"]
    H --> J["Cập nhật register và lịch review"]
    I --> J
    J --> K["Theo dõi đến khi verified hoặc có disposition hợp lệ"]
~~~

## 7. Phân loại lý do action quá hạn

Không nên xử lý mọi action quá hạn theo cùng một cách. Phân loại nguyên nhân giúp chọn giải pháp phù hợp.

| Lý do | Dấu hiệu | Cách xử lý |
|---|---|---|
| **Scope chưa rõ** | Owner không biết kết quả cần đạt hoặc tiêu chí đóng | Làm rõ outcome, chia nhỏ action và xác nhận reviewer |
| **Thiếu nguồn lực** | Owner có việc ưu tiên cao hơn hoặc không có thời gian | Accountable owner điều chỉnh ưu tiên hoặc bổ sung nguồn lực |
| **Dependency bên ngoài** | Chờ team khác, vendor hoặc thay đổi nền tảng | Ghi dependency, người liên hệ, mốc phản hồi và escalation |
| **Thiếu quyền** | Owner không thể thay đổi production hoặc policy | Chuyển tới người có quyền phê duyệt/thực hiện |
| **Kỹ thuật phức tạp hơn dự kiến** | Phát hiện ảnh hưởng kiến trúc hoặc migration | Đánh giá lại scope, rủi ro, estimate và phương án từng bước |
| **Action trùng lặp** | Một action khác đã xử lý cùng rủi ro | Đối chiếu completion evidence rồi quyết định supersede/cancel |
| **Bối cảnh thay đổi** | Service retire, kiến trúc đổi hoặc rủi ro đã được kiểm soát khác | Đánh giá obsolete và ghi rationale |
| **Owner không còn phù hợp** | Người chuyển nhóm, nghỉ việc hoặc vai trò thay đổi | Chỉ định owner mới và xác nhận handover |
| **Không có người theo dõi** | Không ai cập nhật trong thời gian dài | Chỉ định accountable owner và đưa vào governance review |

### Blocked không phải là lý do để bỏ theo dõi

Action blocked vẫn cần owner, blocker cụ thể, bên cần hỗ trợ, ngày cập nhật tiếp và biện pháp giảm rủi ro trong lúc chờ. Nếu dependency kéo dài, accountable owner phải quyết định escalates, đổi cách giải quyết hoặc chấp nhận rủi ro. Không để trạng thái Blocked tồn tại vô thời hạn mà không có review date.

## 8. Xử lý action bị hủy, obsolete hoặc superseded

Đây là các quyết định khác nhau. Chọn đúng disposition giúp lịch sử không bị hiểu sai.

### Cancelled — quyết định dừng action

Dùng khi tổ chức quyết định không tiếp tục thực hiện action trước khi hoàn thành. Lý do có thể là trùng lặp, chi phí/rủi ro thực hiện không tương xứng, có biện pháp khác hiệu quả hơn hoặc ưu tiên đã được thay đổi. Người có thẩm quyền phải xác nhận quyết định theo chính sách.

Một action bị cancelled cần ghi:

- Lý do dừng và ngày quyết định.
- Người đề xuất, người phê duyệt và căn cứ.
- Rủi ro ban đầu action định xử lý có còn không.
- Biện pháp thay thế hoặc lý do chấp nhận rủi ro.
- Action liên quan nếu có.
- Ngày xem xét lại nếu quyết định chỉ có hiệu lực tạm thời.

### Obsolete — không còn phù hợp với bối cảnh hiện tại

Dùng khi điều kiện khiến action cần thiết đã thay đổi. Ví dụ service được retire, dependency đã được loại bỏ hoặc control mới đã làm cho action cũ không còn mục tiêu thực tế.

Cần chứng minh bối cảnh đã thay đổi bằng evidence. Không đánh dấu obsolete chỉ vì action khó làm hoặc đã quá hạn. Nếu rủi ro gốc vẫn còn, cần action thay thế hoặc risk acceptance có thẩm quyền.

### Superseded — đã có action thay thế

Dùng khi cách xử lý hoặc phạm vi action được thay bằng một action mới. Record cũ phải liên kết tới action mới, giải thích vì sao cách mới phù hợp hơn và chỉ đóng sau khi action thay thế được tạo, có owner và được chấp nhận.

### Quy trình disposition

1. Owner đề xuất Cancelled, Obsolete hoặc Superseded và cung cấp rationale.
2. Đối chiếu rủi ro gốc, evidence mới, thay đổi kiến trúc và action liên quan.
3. Accountable owner hoặc người có thẩm quyền review tác động.
4. Nếu cần, tạo action thay thế trước khi đóng action cũ.
5. Ghi disposition, approver, ngày, rủi ro còn lại và liên kết.
6. Cập nhật dashboard/backlog nhưng giữ lịch sử audit.
7. Đặt review date nếu có rủi ro được chấp nhận hoặc điều kiện có thể thay đổi.

Không xóa action record, không đổi thành Completed để tránh hiển thị quá hạn và không dùng Obsolete như một nhãn đóng nhanh.

## 9. Điều chỉnh deadline và ownership có kiểm soát

### Khi nào có thể đổi deadline?

Có thể đổi deadline nếu scope, dependency, nguồn lực hoặc rủi ro thay đổi và người có trách nhiệm chấp thuận. Trước khi đổi, ghi:

- Due date ban đầu và thời gian đã quá hạn.
- Lý do cần thay đổi.
- Công việc đã hoàn thành và phần còn lại.
- Tác động của việc chờ thêm.
- Biện pháp kiểm soát tạm thời.
- Deadline mới, owner và người phê duyệt.
- Ngày review tiếp theo.

Không reset tuổi action hoặc xóa dấu overdue khi đổi deadline. Dashboard nên giữ cả original due date và current due date để phản ánh lịch sử thực.

### Khi nào cần đổi owner?

Đổi owner khi người hiện tại không còn vai trò, thiếu năng lực/quyền hạn hoặc action thuộc trách nhiệm của nhóm khác. Người nhận cần xác nhận scope, deadline, dependency và tiêu chí đóng. Owner cũ bàn giao bằng chứng và trạng thái. Nếu chưa có người nhận, action vẫn cần một accountable owner theo dõi và escalates.

### Chia nhỏ action quá lớn

Nếu action bao gồm nhiều nhóm hoặc kéo dài qua nhiều quý, có thể tách thành các deliverable có thể xác minh. Giữ một parent action liên kết tới các sub-actions và không đánh dấu parent complete khi phần kiểm soát quan trọng còn thiếu. Tránh chia nhỏ chỉ để làm đẹp số lượng action hoàn tất.

## 10. Review cadence và cơ chế governance

Action cần được rà soát theo mức rủi ro và tốc độ thay đổi. Tổ chức có thể dùng các nhịp sau:

- **Owner update:** owner cập nhật khi có tiến triển, blocker, thay đổi scope hoặc rủi ro.
- **Team review:** nhóm service xem action mở, action quá hạn và dependency.
- **Incident / reliability review:** xem các action có rủi ro cao, lặp lại hoặc liên quan nhiều service.
- **Management review:** giải quyết ưu tiên, nguồn lực, risk acceptance và action tồn đọng kéo dài.
- **Post-implementation review:** xác minh action đã tạo ra hiệu quả mong muốn.

Không cần đợi đến cuộc họp định kỳ nếu một action có rủi ro nghiêm trọng. Owner phải escalates ngay theo policy khi kiểm soát tạm thời mất hiệu lực, phạm vi ảnh hưởng tăng hoặc deadline trễ làm thay đổi rủi ro.

### Agenda cho buổi action review

1. Action mới được tạo và cần owner.
2. Action at risk hoặc overdue, sắp xếp theo rủi ro còn lại.
3. Action blocked và dependency cần quyết định.
4. Đề xuất đổi deadline, owner hoặc scope.
5. Đề xuất cancelled, obsolete hoặc superseded.
6. Action đã hoàn thành nhưng đang chờ verification.
7. Action đã verified và bài học về hiệu quả.
8. Risk acceptance và review date.
9. Quyết định, người chịu trách nhiệm và mốc tiếp theo.

### Quyền quyết định

| Quyết định | Người đề xuất | Người chịu trách nhiệm/phê duyệt |
|---|---|---|
| Cập nhật tiến độ thường kỳ | Action owner | Owner theo quy trình nhóm |
| Đổi deadline | Owner | Accountable owner theo policy |
| Đổi owner | Owner hoặc manager | Manager/accountable owner |
| Thay đổi scope/priority | Owner | Service owner hoặc governance forum |
| Cancelled / Obsolete | Owner | Người có thẩm quyền chấp nhận rủi ro |
| Superseded | Owner | Accountable owner; cần action thay thế được ghi nhận |
| Risk acceptance | Risk owner | Người có thẩm quyền theo risk policy |
| Completed / Verified | Owner đề nghị | Reviewer/validator theo tiêu chí action |

Tên vai trò cụ thể phải theo cấu trúc trách nhiệm của tổ chức. Người thực hiện không nên tự phê duyệt risk acceptance cho rủi ro mà họ không có thẩm quyền sở hữu.

## 11. Xác minh hoàn tất và hiệu quả của action

Phân biệt **implementation complete** với **effectiveness verified**:

- Implementation complete: thay đổi đã được tạo, triển khai hoặc tài liệu đã cập nhật.
- Effectiveness verified: có bằng chứng rằng thay đổi đáp ứng mục tiêu và giảm rủi ro trong điều kiện phù hợp.

Ví dụ, thêm alert chưa có nghĩa là cải thiện detection nếu alert không đến đúng on-call hoặc không có thông tin để hành động. Runbook được cập nhật chưa có nghĩa người trực sử dụng được; cần diễn tập hoặc review trong tình huống thực tế phù hợp.

### Tiêu chí xác minh nên được xác định từ đầu

| Loại action | Evidence có thể dùng |
|---|---|
| Thêm alert | Test alert, routing result, acknowledgement và nội dung alert |
| Sửa runbook | Peer review, diễn tập theo kịch bản và kết quả thao tác |
| Thêm guardrail deploy | Test pipeline, canary exercise và hành vi chặn rollout |
| Cải thiện capacity | Load test, saturation metric và headroom trong điều kiện tải phù hợp |
| Cải thiện bàn giao | Tabletop exercise, read-back và xác nhận role ownership |
| Thay đổi kiến trúc | Design review, test failure mode, rollout evidence và telemetry |
| Cải thiện truyền thông | Exercise xác minh đúng người nhận, nội dung và cadence |

Nếu action đã triển khai nhưng chưa có cơ hội kiểm tra trong production, có thể giữ trạng thái Ready for verification hoặc Implementation complete theo workflow của tổ chức. Ghi rõ bằng chứng còn thiếu và ngày kiểm tra. Không tuyên bố rủi ro đã được loại bỏ khi mới chỉ có thay đổi trên giấy.

## 12. Chỉ số theo dõi action backlog

Dashboard cần giúp phát hiện rủi ro và điểm nghẽn, không biến số liệu thành mục tiêu để làm đẹp. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Cách đọc |
|---|---|---|
| Open actions | Tổng action chưa đóng | Phân theo severity, service, owner và tuổi |
| Overdue count / rate | Số lượng hoặc tỷ lệ action quá hạn | Kết hợp mức rủi ro, không chỉ nhìn tổng |
| Aging distribution | Thời gian action đã mở | Tìm nhóm tồn đọng lâu và không có cập nhật |
| Blocked duration | Thời gian action ở trạng thái blocked | Phát hiện dependency hoặc thiếu quyền |
| Repeated due-date changes | Số lần đổi deadline | Có thể cho thấy estimate/scope hoặc ownership yếu |
| Unowned actions | Action chưa có owner | Rủi ro governance trực tiếp |
| Cancelled / obsolete rate | Tỷ lệ action đóng theo disposition | Xem lý do, phê duyệt và rủi ro còn lại |
| Superseded actions | Action được thay bằng action khác | Kiểm tra replacement có owner và được theo dõi |
| Verification completion | Tỷ lệ action có evidence xác minh | Tránh đóng chỉ dựa trên implementation |
| Recurrence after action | Sự cố tương tự sau khi action hoàn tất | Đánh giá hiệu quả thực tế, không mặc định action vô ích |

### Tránh tạo động cơ sai

Nếu chỉ đo tỷ lệ action đúng hạn, nhóm có thể chọn deadline quá dài hoặc đóng action sớm. Nếu chỉ đo số action hoàn tất, action nhỏ dễ được ưu tiên hơn rủi ro lớn. Cần xem cùng lúc mức rủi ro, chất lượng verification, action bị hủy, thời gian blocked và khả năng tái diễn.

Không xếp hạng cá nhân chỉ dựa trên số action overdue. Số liệu cần dùng để phát hiện vấn đề hệ thống về nguồn lực, phụ thuộc, ưu tiên và quản trị.

## 13. Ví dụ thực hành: action quá hạn và action obsolete

### Tình huống A — Action cảnh báo checkout quá hạn

Postmortem xác định alert chưa phát hiện lỗi theo region. Action yêu cầu bổ sung alert theo region có owner là Observability team và deadline đã qua. Owner báo query hiện tại tạo cardinality lớn và cần thay đổi label strategy.

**Cách xử lý:**

1. Giữ action ở trạng thái In progress hoặc Blocked theo tình trạng thực tế và đánh dấu overdue.
2. Ghi blocker kỹ thuật, ảnh hưởng và lựa chọn đang xem xét.
3. Đánh giá rủi ro: hiện chưa có alert theo region nên thời gian phát hiện lỗi phân đoạn vẫn có thể chậm.
4. Accountable owner ưu tiên hỗ trợ thiết kế metric có cardinality phù hợp.
5. Nếu cần thay scope, tạo revision hoặc sub-action, giữ liên kết với action gốc.
6. Chỉ đóng sau khi test alert chứng minh routing và thông tin đủ dùng.

Không đổi deadline mà bỏ mất dấu quá hạn. Cần ghi rõ việc trì hoãn đã ảnh hưởng rủi ro như thế nào.

### Tình huống B — Action trở nên obsolete

Một action yêu cầu bổ sung health check cho service cũ. Trong thời gian chờ thực hiện, service đã được retire và traffic chuyển sang hệ thống mới. Owner đề xuất obsolete.

**Cách xử lý:**

1. Xác minh service cũ đã ngừng nhận traffic và không còn dependency vận hành.
2. Kiểm tra rủi ro ban đầu có còn tồn tại trong service mới không.
3. Nếu service mới đã có control tương đương, liên kết tới evidence và action kiểm soát đó.
4. Accountable owner phê duyệt disposition Obsolete.
5. Ghi lý do, ngày, approver, evidence và action liên quan.
6. Giữ record lịch sử để audit và truy nguyên.

Không đánh dấu obsolete chỉ vì service mới đã được triển khai; cần xác nhận control mới xử lý đúng rủi ro mà action cũ nhằm giải quyết.

### Tình huống C — Action bị cancelled do trùng lặp

Hai postmortem tạo hai action bổ sung cùng một kiểm tra pre-deploy. Một chương trình reliability đã triển khai control tương đương và có bằng chứng test.

**Cách xử lý:**

1. So sánh scope, service, failure mode và tiêu chí của hai action.
2. Xác minh control mới đã triển khai và có owner vận hành lâu dài.
3. Chọn action có record chuẩn làm nguồn theo dõi.
4. Đánh dấu action còn lại Cancelled hoặc Superseded theo quy ước, liên kết tới record chuẩn.
5. Ghi người phê duyệt và evidence chứng minh trùng lặp đã được xử lý.
6. Không xóa action cũ hoặc tính nó như một action đã được implementation riêng.

### Tình huống D — Action không có owner sau khi nhân sự chuyển nhóm

Owner cũ đã chuyển sang nhóm khác, action liên quan quyền truy cập production vẫn mở và gần deadline.

**Cách xử lý:**

1. Đánh dấu ownership cần xử lý, giữ nguyên trạng thái công việc.
2. Báo accountable owner và manager của service.
3. Chọn owner mới có quyền và chuyên môn phù hợp.
4. Bàn giao scope, evidence, deadline, blocker và tiêu chí xác minh.
5. Người nhận xác nhận ownership; ghi ngày và người chuyển.
6. Nếu chưa có người nhận, escalates và đánh giá biện pháp kiểm soát tạm thời.

## 14. Mẫu action record và disposition

Mẫu YAML dưới đây minh họa một action đang quá hạn. Thay các giá trị ví dụ bằng thông tin thật:

~~~yaml
action_id: PIR-EXAMPLE-010
source_incident: INC-EXAMPLE-001
title: "Bổ sung alert checkout timeout theo region"
risk_addressed: "Lỗi phân đoạn có thể không được phát hiện kịp thời"
owner: "Observability owner"
accountable_owner: "Reliability lead"
priority: high
status: blocked
created_at: "2026-11-20"
original_due_date: "2026-11-28"
current_due_date: "2026-11-28"
overdue: true
last_updated: "2026-12-01"
blocker:
  description: "Query hiện tại tạo cardinality quá lớn"
  dependency_owner: "Metrics platform owner"
  next_review: "Theo lịch action review"
risk_while_open:
  description: "Chưa có alert theo region"
  temporary_control: "Theo dõi dashboard và synthetic hiện có"
deadline_change_history: []
completion_criteria:
  - "Alert phân đoạn theo region hoạt động"
  - "Test alert được định tuyến tới on-call"
verification_evidence: []
disposition: null
replacement_action: null
~~~

### Mẫu disposition khi action không tiếp tục

~~~yaml
action_id: PIR-EXAMPLE-011
status: obsolete
disposition:
  type: obsolete
  reason: "Service đã retire và traffic chuyển sang service mới"
  evidence:
    - "Decommission change record"
    - "Dependency inventory xác nhận không còn traffic"
  residual_risk: "Đã kiểm tra control tương đương trên service thay thế"
  proposed_by: "Service owner"
  approved_by: "Accountable owner"
  decided_at: "2026-12-01"
replacement_action: null
review_required: false
~~~

Với action Superseded, trường replacement_action cần trỏ tới ID mới. Với Cancelled do risk acceptance, ghi rõ người có thẩm quyền, rationale, biện pháp thay thế và review date. Không dùng mẫu minh họa như dữ liệu vận hành thực.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Coi overdue là một trạng thái đóng | Không biết action đang tiến hành hay blocked | Tách workflow status và overdue flag |
| Đổi deadline mà không lưu lịch sử | Che giấu thời gian trễ và rủi ro | Giữ original/current due date và rationale |
| Hủy action vì không có nguồn lực | Rủi ro gốc vẫn tồn tại nhưng biến khỏi backlog | Escalate nguồn lực hoặc risk acceptance có thẩm quyền |
| Đánh dấu obsolete vì action khó thực hiện | Đóng giả tạo, không có bằng chứng bối cảnh thay đổi | Chứng minh rủi ro không còn hoặc có control thay thế |
| Đóng action ngay khi merge code | Không biết thay đổi có hiệu quả không | Yêu cầu verification evidence |
| Không có owner duy nhất | Không ai theo dõi tiến độ | Gán một owner, có accountable owner |
| Blocked không có next review | Action bị quên vô thời hạn | Ghi blocker, dependency owner và ngày xem xét |
| Xóa action bị hủy | Mất lịch sử quyết định và audit trail | Giữ record với disposition |
| Chỉ đo tỷ lệ đúng hạn | Tạo động cơ đặt deadline dài hoặc đóng sớm | Kết hợp risk, aging, verification và recurrence |
| Không theo dõi action thay thế | Action cũ đóng nhưng rủi ro chưa được xử lý | Liên kết replacement và kiểm tra owner/status mới |

## 16. Bài tập tự kiểm tra

**Câu 1.** Một action đang In progress, deadline đã qua nhưng owner vẫn làm việc và có kế hoạch mới. Có nên đổi status thành Completed để bỏ cờ overdue không?

**Gợi ý:** Không. Giữ workflow status phản ánh công việc thực tế và đánh dấu overdue riêng. Ghi lý do trễ, rủi ro còn lại, deadline mới nếu được duyệt và lịch sử thay đổi.

**Câu 2.** Một action không còn phù hợp vì service đã retire. Có thể xóa record khỏi action register không?

**Gợi ý:** Không. Xác minh service thực sự retire, rủi ro gốc đã được loại bỏ hoặc có control thay thế, xin phê duyệt disposition Obsolete và giữ lịch sử.

**Câu 3.** Owner muốn Cancelled một action vì không đủ thời gian. Điều gì cần xảy ra trước khi phê duyệt?

**Gợi ý:** Đánh giá rủi ro chưa xử lý, biện pháp thay thế, lựa chọn nguồn lực hoặc thay đổi scope. Người có thẩm quyền phải chấp nhận rủi ro và ghi rationale; thiếu thời gian tự nó không chứng minh action không còn cần thiết.

**Câu 4.** Hai action từ hai incident khác nhau có nội dung gần giống nhau. Có nên đóng một action ngay không?

**Gợi ý:** So sánh failure mode, phạm vi, owner và completion criteria. Xác minh action chuẩn thực sự bao phủ rủi ro của cả hai; liên kết record và dùng Superseded/Cancelled theo quy ước có phê duyệt.

**Câu 5.** Một action đã triển khai alert nhưng chưa test routing. Có thể coi là verified không?

**Gợi ý:** Chưa. Implementation có thể hoàn tất nhưng effectiveness chưa được xác minh. Giữ trạng thái chờ verification và kiểm tra alert tới đúng người, có nội dung hành động được và được acknowledge theo quy trình.

## 17. Checklist quản lý action quá hạn và disposition

- [ ] Action có ID, nguồn incident và mô tả kết quả cần đạt.
- [ ] Có một owner và một accountable owner rõ ràng.
- [ ] Due date, original due date và lịch sử thay đổi được lưu.
- [ ] Workflow status được tách khỏi overdue/at-risk flag.
- [ ] Action thiếu owner, due date hoặc update được phát hiện như ngoại lệ.
- [ ] Action quá hạn được đánh giá theo rủi ro còn lại, không chỉ số ngày trễ.
- [ ] Blocker có dependency owner, next step và review date.
- [ ] Deadline hoặc owner chỉ đổi sau khi có rationale và xác nhận phù hợp.
- [ ] Cancelled có người phê duyệt, lý do và cách xử lý rủi ro.
- [ ] Obsolete có evidence chứng minh bối cảnh hoặc rủi ro đã thay đổi.
- [ ] Superseded liên kết tới action mới có owner và trạng thái theo dõi.
- [ ] Record đã đóng vẫn được lưu để truy nguyên.
- [ ] Action hoàn tất có evidence implementation và effectiveness verification.
- [ ] Dashboard phản ánh aging, blocked duration, overdue, disposition và recurrence.
- [ ] Có cadence review và đường escalates khi rủi ro vượt thẩm quyền.
- [ ] Risk acceptance có người chịu trách nhiệm và ngày xem xét lại.

**Đầu ra của quy trình theo dõi action** là một danh sách cải tiến có trách nhiệm rõ ràng và lịch sử minh bạch: action đang làm được theo dõi tới khi có bằng chứng hoàn tất; action quá hạn được đánh giá theo rủi ro; action bị hủy hoặc obsolete có rationale và phê duyệt; action thay thế được liên kết và theo dõi tiếp. Nhờ đó, bài học sau incident không biến mất trong backlog mà trở thành thay đổi có thể kiểm chứng đối với độ tin cậy của dịch vụ.
