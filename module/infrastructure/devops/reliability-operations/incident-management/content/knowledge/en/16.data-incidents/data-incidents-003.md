# Tạm dừng luồng ghi hoặc tác vụ xử lý theo thẩm quyền

Trong một sự cố dữ liệu, quyết định **dừng một luồng ghi, job hoặc consumer** có thể ngăn hàng nghìn bản ghi tiếp tục bị sửa sai. Nhưng lệnh dừng không đúng điểm cũng có thể làm mất request đang xử lý, gây trùng thanh toán, làm queue tăng đến giới hạn, phá cơ chế failover hoặc khiến dịch vụ quan trọng không còn hoạt động. Điều nguy hiểm là **“đã bấm Pause” không đồng nghĩa “không còn ghi sai”**, và **“đã chạy lại” không đồng nghĩa “dữ liệu đã phục hồi”**.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Người học sẽ thực hành nhận diện thời điểm cần ngăn tổn hại, chọn đúng **điểm khống chế**, xác định **ai có quyền ra quyết định và thực thi**, bảo vệ giao dịch đang chạy, lưu bằng chứng, xác minh trạng thái thực tế, truyền thông tác động, và mở lại một cách có kiểm soát. Kỹ năng này liên hệ trực tiếp với phân cấp severity, Incident Command, điều tra, giảm thiểu, khôi phục, postmortem không đổ lỗi, runbook và diễn tập.

> **Nguyên tắc trung tâm:** Mục tiêu không phải “dừng càng nhiều càng tốt”, mà là **ngăn các thao tác gây hại mới với phạm vi nhỏ nhất đủ an toàn**. Quyết định có thẩm quyền phải nêu rõ **đối tượng dừng, loại hoạt động bị dừng, thời điểm, giao dịch đang chạy, tác động phụ, cách kiểm chứng và điều kiện cho phép mở lại**.

Các tên `SEV1–SEV4`, `P0–P3`, thời gian, YAML và mã giả là **ví dụ đào tạo**. Không dùng chúng như chính sách hoặc lệnh thao tác production. Mọi hành động thay đổi luồng ghi, tài chính, dữ liệu nhạy cảm, quyền truy cập hay thành phần an toàn phải tuân theo quy trình và phân quyền thực tế của tổ chức.

## 1. Hiểu đúng “tạm dừng” trước khi hành động

### 1.1. Pause, quiesce, fence, disable và kill không giống nhau

| Khái niệm | Ý nghĩa | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|---|
| **Pause admission** | Không nhận công việc mới vào một đường xử lý | Tạm từ chối yêu cầu ghi của chức năng lỗi hoặc dừng scheduler phát job mới | Request đã nhận và worker cũ vẫn có thể ghi |
| **Quiesce / drain** | Ngừng nhận mới, cho công việc đang chạy kết thúc hoặc về điểm checkpoint an toàn | Drain batch trước khi đổi phiên bản consumer | Công việc quá dài, deadline và giao dịch không thể kết thúc nhanh |
| **Pause consumption** | Ngừng lấy thêm message từ queue/stream | Consumer tạm dừng fetch ở partition mục tiêu | Producer vẫn ghi vào queue; message in-flight và retry chưa dừng |
| **Fence writer** | Ngăn writer cũ hoặc không hợp lệ tiếp tục commit bằng cơ chế phân quyền/epoch/lease | Tăng generation của writer hợp lệ; backend từ chối commit từ generation cũ | Cần server-side enforcement đáng tin; một feature flag riêng không đủ |
| **Disable scheduled task** | Ngăn đợt chạy mới của cron/batch | Tắt trigger của job nightly reconciliation | Job đã khởi chạy hoặc bản sao trên node khác có thể vẫn chạy |
| **Read-only/degraded mode** | Giữ đọc hoặc chức năng an toàn nhưng hạn chế ghi | Chỉ cho xem đơn, tạm ngưng xác nhận đơn mới | Read có thể stale; một số đường ghi vẫn tồn tại qua job/triggers |
| **Terminate/kill** | Buộc dừng tiến trình hay task đang chạy | Dừng worker treo khi quiesce không hiệu quả | Có thể để lại trạng thái nửa chừng, mất ACK, gây chạy lại hoặc trùng side effect |

**Ưu tiên phương pháp có thể kiểm chứng và đảo ngược** phù hợp tình huống. Một lệnh dừng cưỡng bức chỉ vì “nhanh hơn” có thể làm tăng thiệt hại dữ liệu; ngược lại, chờ drain vô hạn trong khi writer đang xóa dữ liệu có thể nguy hiểm hơn. Quyết định cần xem hậu quả của cả **làm** và **không làm**.

### 1.2. Dừng ở lớp nào?

Một luồng ghi nghiệp vụ thường có nhiều tầng:

```mermaid
flowchart LR
    U["Client / API"] --> G["Admission / Gateway"]
    G --> C["Command / Writer"]
    C --> DB["Transaction DB"]
    C --> O["Outbox / Event"]
    O --> Q["Queue / Stream"]
    Q --> W["Worker / Consumer"]
    W --> P["Projection / Report"]
    W --> X["Đối tác / Side effect"]
    S["Scheduler / Batch"] --> C
    S --> W
```

**Chặn ở API** không chặn các job đã được lên lịch hoặc event đang trong queue. **Dừng consumer** không chặn writer cập nhật DB hoặc producer tiếp tục thêm message. **Đặt DB read-only** có thể gây lỗi hàng loạt ở dịch vụ khác mà không kiểm soát side effect đã gọi bên ngoài. Vì vậy phải lập **bản đồ mọi đường ghi** liên quan trước khi kết luận containment.

### 1.3. Ba mức kết quả cần phân biệt

1. **Command acknowledged:** hệ thống điều khiển cho biết đã nhận lệnh pause.
2. **Execution stopped:** đã chứng minh không còn instance/job/consumer vi phạm phạm vi đang tiếp tục ghi hoặc nhận việc.
3. **Harm stopped:** bất biến nghiệp vụ và dữ liệu mới xác nhận **không còn phát sinh sai**; các hậu quả trước khi dừng vẫn phải kiểm tra.

Một sự cố có thể đạt (1) nhưng chưa đạt (2) do cache, worker in-flight, leader cũ hoặc scheduler khác; có thể đạt (2) mà chưa đạt (3) vì message lỗi đã gửi sang hệ thống đối tác hoặc event cũ vẫn chờ xử lý ở nơi khác.

## 2. Khi nào việc tạm dừng được xem là cần thiết?

### 2.1. Dấu hiệu tổn hại có thể tăng theo thời gian

| Tín hiệu | Tổn hại nếu tiếp tục chạy | Hành động cần xem xét |
|---|---|---|
| Batch `DELETE/UPDATE` chạm ngoài phạm vi | Mất/ghi sai thêm bản ghi nguồn | Chặn job/đường ghi gây sai, bảo toàn log và bản tốt |
| Worker mới tạo kết quả tiền sai | Sai số dư, giao dịch, hoá đơn tiếp tục phát sinh | Tạm ngưng đường ghi tiền liên quan, đối soát trạng thái trước retry |
| Replay consumer áp event cũ lên phiên bản mới | Trạng thái hợp lệ bị ghi đè, số bản sai tăng | Pause đúng consumer/partition, kiểm tra ordering và version |
| Job phát file chưa đúng cho đối tác | Side effect có thể không thể thu hồi sau khi gửi | Chặn bước xuất/gửi có điều kiện, xác nhận dữ liệu và nghĩa vụ |
| Migration schema nguy hiểm đang chạy | Vi phạm ràng buộc hoặc phá tương thích | Escalate chủ DB, xác định điểm có thể dừng an toàn |
| Sai ánh xạ tenant hoặc quyền truy cập | Dữ liệu có thể bị ghi sai chủ hoặc phơi nhiễm | Cô lập luồng lỗi và mời security/privacy theo policy |
| Retry storm sau timeout | Một ý định nghiệp vụ có thể được thực thi nhiều lần | Chặn/restrict retry có kiểm soát, đối soát idempotency |

Bằng chứng có thể **chưa đủ để biết tổng phạm vi** nhưng đã đủ để khởi động **khống chế khẩn đã được ủy quyền** nếu nguy cơ mất dữ liệu, sai tiền hoặc lộ thông tin lớn và cửa sổ ngăn hại ngắn. Đồng thời cần đánh dấu mức chắc chắn: “đã xác nhận”, “nguy cơ có căn cứ” hay “chưa biết”.

### 2.2. Quyết định dựa vào thiệt hại nếu trì hoãn

Trong vòng triage đầu, IC và người phụ trách kỹ thuật nên trả lời:

- **Điều gì tiếp tục hỏng nếu không dừng?** Số bản ghi, giá trị tiền, dữ liệu nhạy cảm, nghĩa vụ và người dùng.
- **Bộ phận nào thực sự gây hại?** Một job, một writer version, một tenant, một partition hay toàn bộ đường ghi?
- **Khi nào đợt ghi tiếp theo xảy ra?** Trong vài giây, batch hằng giờ hay một mốc nghiệp vụ?
- **Hành động dừng có thể đảo ngược không?** Có ảnh hưởng người dùng khác, hệ thống an toàn, nhật ký kiểm toán hoặc transaction đang chạy không?
- **Phương án giảm hại ít phá vỡ hơn có sẵn không?** Dừng rollout, fence writer v17, chuyển sang read-only cho tập đối tượng cụ thể, cô lập output lỗi?
- **Ai có quyền phê duyệt hoặc kích hoạt emergency control?** Thời gian ACK theo policy là bao lâu?

**Severity** là đánh giá tác động incident; **priority của thao tác** phản ánh cần làm gì trước để ngăn tổn hại. Ví dụ chỉ 0,5% traffic canary ghi sai nhưng sắp rollout 100% thì dừng mở rộng có thể là ưu tiên `P0`, còn severity hiện tại phải được phân theo tác động đã xác nhận và policy.

### 2.3. Không tạm dừng chỉ để khiến dashboard “xanh”

Nếu traffic bị từ chối ở ingress, 5xx ở DB giảm có thể vì **không còn request đến DB**, không chứng minh hệ thống đã khỏe. Nếu dừng consumer, queue lag có thể tăng; nếu đặt chế độ read-only, write availability giảm. Đây có thể là **hậu quả có chủ đích để bảo vệ correctness**, nhưng phải đo và truyền thông đúng.

Không tắt **audit, monitoring, alert bảo mật, backup hoặc nguồn ghi bằng chứng** chỉ để giảm tải hay xóa tín hiệu. Những hệ thống này có thể là nền tảng để xác định phạm vi và khôi phục.

## 3. Xác định phạm vi tạm dừng nhỏ nhất đủ an toàn

### 3.1. Phân chia theo đường ghi và miền ảnh hưởng

| Phạm vi có thể chọn | Dùng khi | Điều phải chứng minh |
|---|---|---|
| **Phiên bản writer / feature flag** | Bug xuất hiện ở bản phát hành hoặc cấu hình mới | Các instance/version cũ không còn commit; flag propagation được kiểm chứng |
| **Một tenant hoặc loại giao dịch** | Lỗi tập trung, có cơ chế tenant isolation thực | Không có bảng/job dùng chung có thể làm lan lỗi |
| **Tập entity/key** | Một nhóm record nguy hiểm và routing ghi theo khóa | Không có side effect lên bản ghi khác hay transaction nhiều entity |
| **Queue partition / consumer group** | Lỗi ở partition, schema hoặc consumer cụ thể | Producer tiếp tục làm gì, backlog/retention ra sao, consumer khác có side effect không |
| **Một job / workflow** | Lỗi từ batch hoặc scheduler | Có run đang sống, retry, worker clone, job phụ thuộc hay không |
| **Một bảng / database write mode** | Không cô lập an toàn ở lớp ứng dụng, mọi ghi liên quan đều nguy hiểm | Rủi ro availability và luồng ghi hợp lệ bị chặn có được phê duyệt |
| **Một đường publish ra bên ngoài** | Nguồn dữ liệu chưa chắc đúng, phải ngăn phát tán | Có thể giữ dữ liệu nội bộ mà không vi phạm deadline hoặc retention không |

**Chọn phạm vi theo nguyên tắc:** Thu hẹp khi có bằng chứng về ranh giới cô lập; mở rộng containment khi không thể chứng minh writer nguy hiểm không vượt ranh giới. Không vì mong muốn giữ dịch vụ xanh mà tự kết luận những tenant khác an toàn.

### 3.2. Không được làm biến mất dữ liệu đã nhận

Một yêu cầu đã được API nhận (`202 Accepted`) có thể còn ở hàng đợi hoặc đang chạy transaction. Khi pause admission, cần xác định **ý nghĩa của việc đã nhận**: có cam kết xử lý eventual hay chỉ ghi nhận yêu cầu? Với request giao dịch tiền, không trả kết luận thất bại hoặc cho retry bừa bãi khi phía đối tác có thể đã xử lý thành công.

Nếu không thể hoàn thành ngay, có thể chuyển trạng thái **pending/temporarily unavailable** theo hợp đồng API đã phê duyệt, lưu idempotency key và hướng dẫn người dùng bằng thông tin chính xác.

### 3.3. Biện pháp tạm dừng có thể làm hỏng phần còn tốt

Giả sử bug tính giá chỉ ảnh hưởng `price-worker-v17` của tenant A. Đặt toàn bộ order database về read-only có thể dừng 20.000 giao dịch hợp lệ ở các tenant khác. Nếu routing và writer fencing đáng tin, dừng riêng v17 có thể an toàn hơn; nếu writer dùng chung và không thể chứng minh isolation, dừng phạm vi rộng hơn có thể cần thiết.

IC phải ghi rõ **trade-off**: số giao dịch có thể bị chặn để ngăn sai dữ liệu, thời hạn nghiệp vụ, khả năng phục hồi và người có quyền chấp thuận.

## 4. “Theo thẩm quyền”: ai quyết định, ai thực hiện, ai xác minh?

### 4.1. Không đồng nhất quyền truy cập hệ thống với quyền phê duyệt

Một kỹ sư có thể có quyền chạy lệnh nhưng **không có thẩm quyền quyết định** dừng luồng thanh toán toàn bộ vùng. Ngược lại, người quản lý có thể phê duyệt rủi ro nhưng không trực tiếp thực hiện thao tác kỹ thuật. Runbook cần tách:

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Duy trì bức tranh hậu quả, điều phối, đặt ưu tiên, xác nhận/đề xuất quyết định theo phạm vi ủy quyền, giữ timeline |
| **Technical Lead / On-call** | Xác định điểm dừng an toàn, cách thực thi, rollback, làm rõ tác động kỹ thuật và xác minh |
| **Service / Data Owner** | Xác định nguồn chuẩn, transaction semantics, bất biến, tác động tới dữ liệu và điều kiện cho ghi lại |
| **Business / Finance Owner** | Đánh giá và phê duyệt rủi ro gián đoạn nghiệp vụ, thanh toán, mốc chót, bù trừ theo chính sách |
| **Security / Privacy Lead** | Quyết định liên quan quyền, bí mật, audit và dữ liệu nhạy cảm theo quy trình chuyên trách |
| **Scribe / Communications Lead** | Ghi quyết định, người thực hiện, timestamps, người nhận thông báo và những điều chưa biết |
| **Approver / Manager on-call** | Phê duyệt những thao tác vượt quyền on-call, điều phối nguồn lực và chính sách ngoại lệ |

Một người có thể kiêm vai trò trong incident nhỏ, nhưng **lời phê duyệt và bằng chứng thực thi vẫn phải truy vết được**. Với thao tác rủi ro cao, chính sách có thể yêu cầu **bốn mắt (two-person review)** hoặc phê duyệt từ data owner trước khi áp dụng.

### 4.2. Ma trận quyền hạn minh họa

| Tình huống | Cấp quyết định gợi ý | Bắt buộc lưu |
|---|---|---|
| Pause canary rollout có runbook đã ủy quyền, phạm vi nhỏ và đảo ngược dễ | Release on-call/Technical Lead theo policy | Điều kiện kích hoạt, người thao tác, rollout status, kiểm chứng |
| Dừng job xử lý dữ liệu sai đang diễn ra bằng emergency control đã định nghĩa | On-call/IC có ủy quyền khẩn, thông báo data owner | Nguy cơ hại nếu chậm, lệnh/tính năng đã dùng, in-flight, audit |
| Chuyển toàn hệ thống thành read-only hoặc chặn giao dịch quan trọng | IC phối hợp chủ nghiệp vụ/chủ dịch vụ hoặc người được ủy quyền | Phân tích trade-off, chấp thuận, phạm vi, thời gian, kế hoạch khôi phục |
| Pause luồng liên quan dữ liệu nhạy cảm/quyền sai | Security/privacy owner với IC kỹ thuật | Chứng cứ đã bảo toàn, quyết định bảo mật và giới hạn chia sẻ |
| Dừng xử lý với hệ thống bên thứ ba | Service/partner owner và người có quyền cam kết nghiệp vụ | Hiệu ứng bên ngoài, rủi ro mất/trùng giao dịch, xác nhận đối tác |
| Mở lại ghi sau khi đã có corruption | Technical + data + business owner theo các cổng runbook | Tiêu chí pass, đối soát, rollback, theo dõi và phê duyệt |

Bảng trên là gợi ý thiết kế. **Chỉ policy đã ban hành** mới quyết định ai có quyền trong tổ chức cụ thể.

### 4.3. Break-glass trong tình huống khẩn

Một số tổ chức thiết kế **quyền khẩn đã phê duyệt trước** để on-call có thể ngăn mất dữ liệu hoặc lộ thông tin khi chờ phê duyệt thông thường sẽ làm thiệt hại tăng. Sử dụng break-glass chỉ khi:

1. Điều kiện khẩn được policy mô tả đủ rõ và có lý do bằng chứng.
2. Người thực thi có quyền khẩn hợp lệ, đúng phạm vi, không mượn tài khoản.
3. Chọn hành động ít phá vỡ nhất có thể và biết cách xác minh.
4. Ghi audit **ai, lúc nào, vì sao, phạm vi gì**, kể cả khi phê duyệt diễn ra theo quy trình hậu kiểm.
5. Thông báo cho IC/chủ dữ liệu/bảo mật hoặc manager on-call theo nhánh bắt buộc.
6. Tháo hoặc thu hồi quyền khẩn khi hết tình huống, theo quy định.

**Break-glass không phải quyền bỏ qua mọi kiểm soát** hay khuyến nghị cho người chưa được ủy quyền thực hiện lệnh nguy hiểm. Nếu action nằm ngoài quyền có sẵn, hãy chuyển cấp qua đường dự phòng được định nghĩa.

### 4.4. Thất bại ACK và đường chuyển cấp

Sự cố ghi sai có thể lan mỗi giây. Nếu người có quyền chưa xác nhận yêu cầu, cần gọi **secondary / backup / manager on-call** theo policy, không chỉ gửi tin nhắn rồi coi là “đã được phê duyệt”.

Lời gọi chuyển cấp nên trả lời: **điều gì đang bị ghi sai, tổn hại có thể tăng thế nào, quyết định cần ai ký, hạn ngăn hại, phương án khống chế và rủi ro của việc dừng**. IC duy trì một danh sách người giữ quyền/backup cập nhật và phân công người theo dõi phản hồi.

## 5. Preflight trước khi thao tác trên production

### 5.1. 12 thông tin phải thu thập nếu có thể

1. **Incident ID, mức tác động, mục tiêu tạm dừng và người ra quyết định.**
2. **Luồng cụ thể:** tên service, namespace, deployment, queue/group, job, tenant/region, phiên bản.
3. **Điểm commit dữ liệu:** bản ghi nào được xem đã bền vững; ACK có nghĩa gì?
4. **Đang xử lý:** active transactions, workers, jobs, leases, in-flight RPC, outstanding retries.
5. **Phụ thuộc:** upstream còn gửi công việc? downstream còn xử lý từ outbox/event đã phát?
6. **Khả năng dừng mềm:** admission gate, quiesce, feature flag, scheduler disable, fencing có thật không?
7. **Tác động khi dừng:** read/write availability, deadline nghiệp vụ, queue retention, khách hàng/đối tác.
8. **Dữ liệu cần giữ:** logs, WAL/CDC, audit, snapshot, event offset, DLQ, transaction IDs.
9. **Đường dự phòng:** failover, read-only mode, manual workaround đã kiểm chứng hay không.
10. **Xác minh thực thi:** signal nào chứng minh không còn bad commit và tác động không tăng?
11. **Khôi phục:** ai cho phép resume, điều kiện bắt buộc và rollback nếu mở lại sai?
12. **Truyền thông:** ai phải được báo, nhịp cập nhật, người bàn giao khi đổi ca.

**Thứ tự có thể thay đổi khi nguy hiểm cận kề**: một hành động containment khẩn đã được ủy quyền có thể triển khai trước khi có đầy đủ số liệu, nhưng những câu hỏi chưa trả lời phải được ghi và xử lý song song.

### 5.2. Mẫu yêu cầu pause

> **Incident:** INC-WRITE-EXAMPLE — đang điều tra sai giá trong đơn hàng.
>
> **Mục tiêu:** Ngăn writer `price-recalc-v17` tiếp tục commit giá sai cho tập tenant có feature flag mới; không ảnh hưởng đường thanh toán của tenant khác nếu có thể cô lập.
>
> **Bằng chứng:** Có giao dịch sai theo bất biến đã xác nhận, từ 09:07; writer v17 vẫn nhận job.
>
> **Đề xuất:** Dừng nhận job mới, chặn writer v17 bằng cơ chế được ủy quyền và cho tác vụ an toàn hoàn tất nếu có thể; không xóa queue.
>
> **Tác động phụ:** Tenant trong scope có thể không cập nhật giá; backlog tăng; lịch batch cần xét lại.
>
> **Quyền:** Data owner xác nhận hậu quả; IC phê duyệt phạm vi; Technical Lead thực thi; scribe ghi timestamp.
>
> **Xác minh:** Không còn `bad_commits` mới, mọi worker cũ đã ACK trạng thái dừng hoặc bị fence hợp lệ, backlog được bảo toàn.
>
> **Mở lại:** Chỉ sau khi kiểm chứng code đúng, bản ghi sai xử lý, queue/replay plan và phê duyệt resume.

Mẫu không chỉ định một công cụ cụ thể; mỗi hệ thống cần **runbook có lệnh và điều kiện an toàn đã thử nghiệm**.

## 6. Xử lý giao dịch và công việc đang chạy: điểm khó nhất

### 6.1. Vì sao “đã pause” vẫn có commit mới?

Các nguyên nhân điển hình:

- Một request đã qua admission gate trước khi flag cập nhật.
- Worker đang giữ message và đã gửi RPC sang DB.
- Scheduler đã phát nhiều bản sao job trước khi bị disable.
- Process cũ không nhận tín hiệu vì mất kết nối control plane.
- Replica/leader cũ tiếp tục ghi do lease chưa hết hạn.
- Một đường retry/outbox không đi qua điểm pause đã chọn.
- Transaction được commit sau thời điểm lệnh dừng, dù logic nghiệp vụ bắt đầu trước đó.
- Đối tác đã thực hiện side effect trong khi service nội bộ vẫn hiển thị pending.

Do vậy, **mốc containment** phải là thời điểm **được chứng minh không còn ghi sai mới**, có thể muộn hơn thời điểm gửi lệnh.

### 6.2. Quiesce có kiểm soát

Một thủ tục quiesce thường gồm:

1. **Ngừng nhận mới** qua admission gate hoặc scheduler đúng phạm vi.
2. **Đóng hoặc tước quyền của writer lỗi** nếu cần ngăn commit sai ngay; không dựa vào thông báo thiện chí của process.
3. **Theo dõi công việc đang chạy** bằng transaction IDs, task IDs, leases và số lượng in-flight.
4. **Cho hoàn tất những phần có thể hoàn tất an toàn**, hoặc sử dụng cơ chế hủy có transaction rollback đã kiểm thử.
5. **Duy trì durable state** cho công việc chưa kết thúc: queue message, checkpoint, idempotency keys và outbox.
6. **Chứng minh điểm yên tĩnh (quiescence)**: active writer của scope về trạng thái kiểm soát, không có commit vi phạm mới qua khoảng kiểm tra có ý nghĩa.

Trong một số trường hợp, không thể chờ in-flight kết thúc vì chúng **chính là ghi sai**. Khi đó cần fencing hoặc revoke quyền đã chuẩn bị sẵn, kết hợp kiểm tra những giao dịch bị hủy/được retry. Không diễn giải quiesce thành “đợi mọi lỗi tự hết”.

### 6.3. Fencing ngăn writer cũ

Một cách tiếp cận kiến trúc là gắn mỗi writer với **epoch/generation/lease token**, và chỉ chấp nhận commit từ writer hợp lệ ở phía tài nguyên bảo vệ. Khi đổi chủ hoặc pause:

- Control plane tăng generation hoặc thu hồi lease của writer nguy hiểm.
- Bất kỳ ghi nào từ generation cũ **phải bị từ chối ở lớp cưỡng chế**.
- Worker cũ có thể vẫn chạy, nhưng không còn quyền thay đổi nguồn chuẩn.
- Các kết quả bị từ chối được ghi log/metric, không âm thầm bỏ qua.
- Khi resume, writer mới chỉ hoạt động với generation và quyền đúng.

**Chú ý:** Feature flag hiển thị `disabled` hoặc đóng một pod **không tương đương fencing** nếu writer khác vẫn có credential, lease hoặc một đường ghi khác không kiểm tra generation. Cơ chế fencing chỉ có hiệu lực khi được triển khai đúng ở nơi ghi.

### 6.4. Những thao tác dừng có nguy cơ cao

| Cách dừng | Rủi ro |
|---|---|
| Kill process giữa transaction | Transaction có thể rollback ở DB nhưng external side effect đã xảy ra; retry có thể trùng |
| Scale worker về 0 không xét grace period | Message đang xử lý có thể được giao lại; scheduler/autoscaler có thể tạo worker mới |
| Đặt toàn DB read-only | Chặn ghi lành mạnh của dịch vụ khác, tạo hàng đợi và deadline miss |
| Bỏ offset/ACK message để làm lag giảm | Có thể mất công việc chưa xử lý, làm sai tính đầy đủ |
| Xóa queue/DLQ | Mất dữ liệu và chứng cứ phục hồi, phá cam kết at-least-once |
| Tắt audit/CDC khi pause | Mất nguồn chứng minh phạm vi và kiểm tra containment |
| Cắt mạng quá rộng | Làm mất cả kênh điều phối, monitoring, backup, khiến tình trạng khó quan sát |

Không nên dùng một lệnh thao tác dừng hạ tầng làm giải pháp mặc định cho mọi loại sự cố dữ liệu.

## 7. Đặc thù hệ thống queue/stream/consumer

### 7.1. Pause consumer không có nghĩa producer cũng pause

Ở hệ thống kiểu Kafka hoặc queue tương tự, cần phân biệt:

- **Producer** tiếp tục phát message hay đã ngừng?
- **Broker** còn nhận và lưu message không?
- **Consumer** chỉ dừng fetch hay đã dừng xử lý in-flight?
- **Offset/ACK** được xác nhận lúc nhận message hay sau khi nghiệp vụ commit?
- **Retry/DLQ** có writer độc lập nào vẫn chạy không?
- **Retention/quota** có đủ chứa backlog trong thời gian pause?
- **Consumer group membership/lease** có được duy trì, cần heartbeat hoặc có thể rebalance?
- **Order** theo partition/key có bị phá khi resume hoặc replay không?

Ví dụ với một Kafka consumer, thao tác pause partition là **kiểm soát việc lấy thêm dữ liệu**, không ngăn producer và không tự rollback việc consumer đã làm. Trong một số client, vẫn cần duy trì polling/heartbeat để tránh timeout và rebalance; cách làm cụ thể tùy thư viện và triển khai.

### 7.2. Không cam kết offset quá sớm

Một message có thể được coi là:

1. **Fetched** từ queue;
2. **Processed** trong ứng dụng;
3. **Committed** vào DB hoặc tạo side effect;
4. **Acknowledged/offset committed** để broker không giao lại.

Nếu ACK trước khi ghi bền vững, crash có thể làm **mất xử lý**. Nếu ACK sau khi ghi nhưng trước khi hệ thống nhận ACK, message có thể bị giao lại và tạo **trùng**, trừ khi idempotency đúng. Pause không tự giải quyết những khoảng rủi ro này.

Khi dừng consumer để điều tra corruption, cần biết **last fetched, last successfully applied và last committed offset** theo từng partition, chứ không chỉ một con số lag tổng hợp. Không đổi offset bằng tay để bỏ lỗi nếu thiếu phương án xử lý các event cần phải được áp dụng.

### 7.3. Mẫu trạng thái pause pipeline

| Thành phần | Trạng thái ghi nhận | Phép xác minh |
|---|---|---|
| Producer | Đang chạy, giảm tốc hoặc đã ngừng theo scope | Số message mới, quyền và nguồn phát |
| Consumer | Dừng fetch hoặc đã quiesce | Active tasks, fetch rate, consumer assignment |
| Commit sink | Có còn ghi mới từ consumer lỗi? | DB audit, event ID/transaction ID |
| Retry/DLQ | Có message chưa xử lý, có job độc lập? | Queue depth, age, retry scheduler |
| Checkpoint | Mốc xử lý thành công cuối theo partition | Đối chiếu sink với source ID |
| Broker retention | Còn đủ thời gian/dung lượng lưu backlog? | Storage, retention, quota, dự báo |
| Downstream | Bản sai có còn chờ phát tán? | Outbox, cache, index, external delivery status |

**Backlog tăng khi pause có thể là đúng thiết kế**, nhưng nếu vượt retention hoặc hạn nghiệp vụ thì phương án pause phải được thay đổi sớm hơn, có người duyệt và thông báo.

## 8. Đặc thù scheduler, batch và workflow có nhiều bước

### 8.1. Dừng lịch chạy không dừng run hiện tại

Một batch có thể gồm:

```mermaid
flowchart TD
    S["Scheduler / Cron"] --> J["Job run đã phát"]
    J --> A["Task A: đọc dữ liệu"]
    A --> B["Task B: tính toán"]
    B --> C["Task C: ghi DB"]
    C --> D["Task D: xuất file / thông báo"]
    P["Disable schedule"] -.-> S
    Q["Pause workflow tại checkpoint an toàn"] -.-> B
    F["Fencing write / outbound"] -.-> C
```

Tắt scheduler chỉ ngăn **run tương lai** nếu scheduler được cấu hình đúng. Run đã tồn tại vẫn có thể thực hiện Task C hoặc Task D. Ngoài ra, trigger thủ công, retry và các deployment scheduler dự phòng có thể phát thêm run.

### 8.2. Chọn checkpoint an toàn theo side effect

Mỗi bước workflow nên có:

- **Idempotency key** hoặc mã công việc để chống chạy lại trùng;
- **Checkpoint bền vững** sau từng bước nghiệp vụ;
- **Đầu vào và đầu ra đã được xác minh**, không chỉ `task=SUCCEEDED`;
- **Phép hủy bù trừ hoặc rollback** nếu có thể, phân biệt với việc xóa log;
- **Đánh dấu bước không thể đảo ngược**, như thu tiền, gửi chứng từ chính thức hoặc xóa nguồn dữ liệu;
- **Cơ chế resume từ checkpoint** có kiểm tra phiên bản workflow/config.

Một job `COMPLETED` có thể đã ghi sai dữ liệu. Một job `FAILED` có thể đã thực hiện một phần side effect bên ngoài. Không suy trạng thái dữ liệu từ trạng thái scheduler đơn lẻ.

### 8.3. Khi có nhiều workflow phụ thuộc nhau

Dừng batch upstream có thể khiến downstream vẫn đọc snapshot cũ; dừng downstream có thể làm upstream tiếp tục tạo backlog. Với DAG, nên dựng **đồ thị phụ thuộc** và xác định:

- Các tác vụ downstream nào phải ngừng để tránh tiêu thụ dữ liệu chưa tin cậy?
- Có thể giữ các phần đọc/chuyển đổi an toàn mà không ghi hay không?
- Có sự kiện đến muộn khi mở lại gây ghi đè kết quả mới không?
- Có deadline giao báo cáo hoặc đối tác yêu cầu không?
- Ai chịu trách nhiệm một mốc khôi phục end-to-end, không chỉ từng job?

## 9. Đặc thù database, replication và distributed writer

### 9.1. Read-only không phải phương án “miễn phí”

Đưa một database sang read-only có thể:

- Chặn transaction ghi hợp lệ của nhiều dịch vụ;
- Làm ứng dụng retry liên tục nếu không biết tình trạng mới;
- Tạo backlog ở queue và tăng nguy cơ vượt retention;
- Không ngăn các side effect đã xảy ra bên ngoài;
- Không tự sửa bản ghi sai hoặc khôi phục dữ liệu mất;
- Phụ thuộc cơ chế thực thi và quyền hạn của từng DB; một số ghi hệ thống vẫn tồn tại.

Nếu cần read-only, phải xác định phạm vi, mức tác động tới người dùng, rollback/khôi phục, quyền phê duyệt và cách thông báo để client không retry vô hạn.

### 9.2. Leader, replica và split-brain

Trong hệ thống phân tán, pause một leader không nhất thiết ngăn leader cũ tiếp tục ghi nếu mất kết nối control plane. Chuyển leader/failover thiếu fencing có thể tạo **hai writer hợp lệ theo nhận thức riêng**. Cần kiểm tra:

- Cơ chế election, lease, epoch và quorum;
- Điểm áp quyền commit ở storage hay lớp ứng dụng;
- Replication lag và các ghi đã ACK nhưng chưa nhân bản;
- Cơ chế xử lý in-flight transaction và cache;
- Các service có kết nối trực tiếp tới writer cũ;
- RPO/RTO thực tế và tính nhất quán khi resume.

Không coi `pod Ready` hoặc `leader changed` là bằng chứng đã dừng ghi từ writer cũ. Cần kiểm tra **commit mới và fencing** ở điểm nguồn.

### 9.3. Không restore hoặc chỉnh offset khi chỉ mới cần pause

Tạm dừng là **biện pháp containment**; restore, selective repair, replay/backfill là các **hoạt động khôi phục** riêng, có thẩm quyền và cổng kiểm chứng khác. Trình tự có thể là:

1. Ngừng nguồn tạo ghi sai.
2. Bảo toàn bản hiện tại và chứng cứ.
3. Xác định tập đã bị tác động.
4. Chuẩn bị bản ứng viên phục hồi ở môi trường cô lập.
5. Phê duyệt sửa có kiểm soát.
6. Xác minh bản sai được sửa, bản lành không bị ghi đè.
7. Mở lại dòng ghi/consumer sau các cổng an toàn.

Việc pause thành công **không cấp quyền tự động** cho một thao tác khôi phục có khả năng phá dữ liệu.

## 10. Bảo toàn dữ liệu, audit và bằng chứng trong khi tạm dừng

### 10.1. Cần lưu gì?

- Incident ID, SEV tạm thời, bằng chứng và mục tiêu containment.
- ID luồng ghi/worker/job, version/feature flag, tenant/region/partition.
- Ai yêu cầu, ai phê duyệt, ai thực hiện và ai xác minh.
- Thời điểm `decision_at`, `command_sent_at`, `control_ack_at`, `last_bad_commit_at`, `containment_verified_at`.
- Transaction IDs, job run IDs, event IDs, queue offsets/checkpoints và số in-flight.
- Log audit, WAL/CDC, outbox, DLQ, snapshot/backup và dấu kiểm chứng toàn vẹn.
- Trạng thái producer, consumer, scheduler, writer, downstream và external side effects.
- Phần dữ liệu đã xác nhận sai, tập nguy cơ, tập chưa biết và tập đã xác minh sạch.
- Các quyết định thay đổi phạm vi pause hoặc quyền khẩn, mốc đánh giá tiếp.
- Nguồn sự thật nghiệp vụ, deadline và yêu cầu dữ liệu trước khi resume.

### 10.2. Một phép đo sau pause có thể “đẹp” vì mất tín hiệu

Kiểm tra **freshness/coverage của telemetry** trước khi kết luận không còn ghi sai:

- `bad_write_count=0` nhưng audit pipeline cũng đứng thì không chứng minh containment.
- `queue_lag=0` nhưng consumer skip message lỗi có thể che mất dữ liệu.
- `request_count=0` sau chặn ingress không chứng minh availability.
- `active_jobs=0` tại một scheduler nhưng scheduler dự phòng vẫn chạy có thể là số liệu thiếu.
- `replica healthy` không bảo đảm replication có đầy đủ ghi cuối.

Dùng **nguồn độc lập** khi có thể: DB commit audit, job execution events, outbox status, synthetic/business invariants và xác nhận từ owner. Với bảo mật, dữ liệu nhạy cảm chỉ được chia sẻ ở kênh có quyền.

### 10.3. Đánh giá “khi nào thực sự đã dừng?”

Một bản ghi tốt có thể nêu:

> “10:05 ICT gửi lệnh pause; 10:06 control plane ACK; 10:08 hai worker hoàn tất drain; 10:09 writer epoch cũ bị fence; 10:12 kiểm tra commit audit và bất biến ở các partition liên quan không còn ghi sai mới. **Containment verified: 10:12**, trong phạm vi kiểm tra đã ghi. Các giao dịch commit từ 10:05 đến 10:09 vẫn thuộc tập nghi ngờ cần đối soát.”

Không dùng thời điểm 10:05 như mốc cuối chắc chắn của ảnh hưởng khi chưa kiểm tra in-flight hoặc log nguồn. Nếu không biết thời điểm cuối, ghi rõ **chưa xác định**.

## 11. Quy trình ứng cứu chuẩn: quyết định, tạm dừng, xác minh, bảo vệ

### 11.1. Luồng điều phối

```mermaid
flowchart TD
    A["Phát hiện nguy cơ ghi hoặc xử lý sai"] --> B["IC + owner xác định tác động, phạm vi và cửa sổ ngăn hại"]
    B --> C{"Có biện pháp dừng an toàn theo quyền hạn?"}
    C -->|"Có"| D["Phê duyệt đúng policy / break-glass hợp lệ"]
    C -->|"Chưa rõ hoặc vượt quyền"| E["Chuyển cấp người có thẩm quyền + phương án giảm hại trong quyền"]
    E --> D
    D --> F["Ngừng nhận mới / quiesce / fence đúng scope"]
    F --> G["Giữ audit, queue, checkpoint, snapshot và in-flight IDs"]
    G --> H{"Đã xác minh không còn bad commit mới?"}
    H -->|"Chưa"| I["Kiểm tra retry, worker khác, đường ghi bypass và độ tươi log"]
    I --> F
    H -->|"Đã, trong scope xác định"| J["Đo tập sai, bảo vệ phần sạch, đánh giá availability"]
    J --> K["Lập kế hoạch repair / replay và cổng resume"]
    K --> L{"Đủ điều kiện và có phê duyệt mở lại?"}
    L -->|"Chưa"| J
    L -->|"Đủ"| M["Resume có kiểm soát + xác minh end-to-end"]
    M --> N{"Correctness, backlog, user outcome ổn định?"}
    N -->|"Không"| F
    N -->|"Có"| O["Chuyển monitoring/resolved theo policy và hậu kiểm"]
```

Với incident cần khống chế trong vài giây, bước E không được hiểu là phải **chờ một cuộc họp lớn** trước mọi hành động. Dùng quyền khẩn **đã được chính sách cấp trước** khi điều kiện đáp ứng; nếu không có quyền, phải chuyển cấp theo đường đã thiết kế. Đội ngũ có thể **thu chứng cứ song song** với containment.

### 11.2. Tám bước thực hiện có thể ghi vào runbook

**Bước 1 — Mô tả nguy cơ:** Nêu writer/job/consumer nào đang gây điều gì; confirmed/potential/unknown, ảnh hưởng dữ liệu và thời hạn.

**Bước 2 — Chọn điểm kiểm soát:** Chặn admissions mới, pause consumer, disable scheduler, fence writer hoặc read-only. Xác định phạm vi và các đường bypass.

**Bước 3 — Kiểm tra thẩm quyền:** Người phê duyệt theo policy; quyền khẩn nếu phù hợp; ghi lý do, tác động phụ và người chịu trách nhiệm.

**Bước 4 — Thực thi có dấu vết:** Chỉ người được giao thao tác, ưu tiên công cụ đã được thử; ghi request ID, timestamp và trạng thái điều khiển.

**Bước 5 — Xử lý công việc còn chạy:** Liệt kê in-flight transaction/job, leases, retries, offset và side effects; drain hoặc fence theo phương pháp an toàn.

**Bước 6 — Chứng minh containment:** Dùng audit/commit/invariant độc lập với nguồn điều khiển; ghi mốc đã xác minh và giới hạn độ bao phủ.

**Bước 7 — Bảo vệ khả năng phục hồi:** Giữ logs, queue, snapshot và dữ liệu sạch; không xóa backlog, sửa dữ liệu hoặc restore khi chưa có kế hoạch và quyền tương ứng.

**Bước 8 — Cập nhật và đặt mốc review:** SEV/priority, ảnh hưởng người dùng, backlog/retention, người có quyền mở lại, tiêu chí phục hồi và thông điệp cho stakeholder.

### 11.3. Trạng thái nên ghi tách

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `requested_action` | `pause_price_worker_v17` | Hành động được đề nghị |
| `authorization` | `approved_by_data_owner` | Bằng chứng quyền quyết định |
| `control_state` | `PAUSE_ACKNOWLEDGED` | Control plane đã nhận lệnh |
| `execution_state` | `IN_FLIGHT_DRAINING` | Công việc đang chạy còn tồn |
| `write_fence_state` | `ENFORCED` | Server-side fence đã áp dụng |
| `harm_state` | `NO_NEW_BAD_COMMIT_VERIFIED` | Đã kiểm tra mục tiêu chặn sai trong phạm vi |
| `data_correctness` | `RECONCILIATION_PENDING` | Dữ liệu cũ chưa được xác minh phục hồi |
| `business_availability` | `DEGRADED` | Người dùng có thể đang bị chặn ghi |
| `resume_authorization` | `NOT_GRANTED` | Chưa được phép mở lại |

Một status duy nhất `PAUSED=true` che quá nhiều trạng thái, dễ khiến đội khác tưởng công việc đã dừng sạch và tự ý cho chạy lại.

## 12. Ví dụ mã giả của control plane có kiểm soát

Mã giả dưới đây chỉ mô tả **thứ tự và các cổng an toàn**, không phải API, command hoặc policy đã triển khai:

```text
request = {
    "incident_id": "INC-DATA-PAUSE-EXAMPLE",
    "scope": {
        "writer_version": "price-recalc-v17",
        "tenants": ["tenant-a"],
        "operations": ["update_price"]
    },
    "reason": "credible_incorrect_writes",
    "requested_mode": "stop_new_and_fence",
    "requested_by": "technical-lead"
}

impact = assess_read_write_and_data_effects(request.scope)
authorization = verify_authorized_decision(
    action=request.requested_mode,
    impact=impact,
    policy=approved_policy,
    emergency_route_if_applicable=True
)

if not authorization.allowed:
    escalate_to_authorized_owner()
    do_not_execute_unapproved_change()
else:
    preserve_initial_audit_and_ids()
    stop_new_admission(request.scope)
    fence_invalid_writers(request.scope)
    inspect_in_flight_transactions_and_retries()
    retain_queue_messages_and_checkpoints()

    if commit_audit_is_fresh_and_no_new_bad_writes_in_scope():
        record_containment_verified_time_and_coverage()
        start_scoped_reconciliation()
    else:
        widen_investigation_and_reassess_containment()

    set_resume_gate_to_manual_authorized_review()
    communicate_confirmed_impact_and_unknowns()
```

**Ý nghĩa:** người có quyền xác nhận quyết định, hành động đủ hẹp, kết quả được kiểm tra độc lập, và quyền mở lại **không tự phát sinh** khi lệnh pause ACK. Khi khống chế bằng emergency route, phải có audit và hậu kiểm quyền khẩn theo policy.

## 13. Mẫu YAML runbook và incident record

Ví dụ dưới đây có ý định làm rõ **phân biệt quyền, điểm dừng, dữ liệu còn tồn và điều kiện mở lại**. Các tên, giờ và nhãn chỉ là tình huống huấn luyện.

```yaml
incident_id: INC-PAUSE-WRITES-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating
severity:
  current: "Theo policy tổ chức"
  provisional: true
  confidence: medium

risk:
  suspected_harm: "Writer v17 có thể tính sai subtotal của đơn"
  confirmed_entities: 42
  potential_entities: "Đang đối soát"
  next_risky_run: "10:15 ICT"
  affected_journey: order_pricing

pause_request:
  scope:
    service: pricing
    writer_version: v17
    tenant_group: feature_flag_new_pricing
    operations: [recalculate_price]
  mode: stop_new_and_fence_existing
  requested_at: "10:03 ICT"
  requested_by: technical-lead
  approved_by: "Vai trò được policy ủy quyền"
  approval_ref: "Decision-D017"
  authorized_emergency_control: false
  reason: "Có bằng chứng ghi sai và rủi ro tiếp diễn"

execution:
  control_ack_at: "10:04 ICT"
  old_writer_fenced_at: "10:07 ICT"
  in_flight_status: "Còn 3 transaction đang xác minh"
  scheduler: disabled_for_target_scope
  retry_jobs: quarantined_without_deletion
  queue_messages_preserved: true
  commit_audit_freshness: "Đã kiểm tra"
  containment_verified_at: pending

business_effects:
  new_pricing_updates: paused
  checkout_other_tenants: "Đang xác minh vẫn hoạt động"
  queue_retention_risk: "Review trước thời điểm giới hạn lưu trữ"
  partner_notification: "Theo kênh phê duyệt nếu cần"

evidence:
  transaction_ids: "Kho chứng cứ có kiểm soát quyền"
  source_snapshot: "Ứng viên được bảo vệ, chưa coi là bản sạch"
  audit_log: "Giữ commit/write events theo cửa sổ nguy cơ"
  downstream: [search-index, reports, partner-feed]

resume_gates:
  bad_writer_removed_or_fixed: pending
  known_bad_data_reconciled: pending
  in_flight_and_offsets_explained: pending
  idempotency_and_ordering_checked: pending
  replay_plan_approved: pending
  canary_and_rollback_ready: pending
  required_approvals: [technical-lead, data-owner]
  authorization: not_granted

incident_command:
  decision_owner: incident-commander
  next_review: "Sau khi có bằng chứng không còn bad commit"
```

Trong thực tế, thêm **timestamp tuyệt đối có timezone, version policy, ID bằng chứng, chữ ký/phê duyệt và phân quyền truy cập**. Các trường `pending` không được ngầm hiểu là `PASS`. Cũng không mặc định số 42 là toàn bộ ảnh hưởng nếu mới có 42 entity được xác nhận sai.

## 14. Khi nào và bằng cách nào cho luồng chạy lại?

### 14.1. Resume là quyết định mới, không phải đảo ngược lệnh Pause

Việc “bật lại” không đơn giản là đưa flag từ false sang true. Cần đảm bảo:

- Đường lỗi gây ghi sai đã được sửa, tách biệt hoặc không còn có quyền.
- Dữ liệu bị ảnh hưởng trước pause đã được phân loại, đối soát; phần còn chưa rõ có owner và cách xử lý theo policy.
- In-flight, retry, DLQ, queue offsets, checkpoint và các side effects được hiểu đủ để tránh mất/trùng.
- Có kế hoạch **xử lý backlog** với retention, throughput, giới hạn tốc độ và ưu tiên nghiệp vụ.
- Consumer có idempotency/ordering/version guard đúng; stream không phát lại các event sai đã biết.
- Nguồn đúng, replica và dữ liệu projection đủ nhất quán cho hành trình.
- Cơ chế trở lại hoạt động có **canary, giám sát, trigger dừng lại** và quyền thực thi rõ ràng.
- Người có thẩm quyền đã xem xét **rủi ro dữ liệu và hậu quả nghiệp vụ**, cấp quyền resume theo policy.

### 14.2. Mở lại có kiểm soát theo từng giai đoạn

Một trình tự minh họa:

1. **Chuẩn bị ứng viên đúng:** sửa code/config, kiểm chứng bất biến trên dữ liệu thử/snapshot, không dựa chỉ vào unit test.
2. **Đối soát phần đã dừng:** xác định job nào đã hoàn tất, job nào cần retry, event nào cần replay, những giao dịch nào có side effect bên ngoài.
3. **Chấp thuận resume:** IC cùng data/technical/business owner đúng quyền xác nhận điều kiện.
4. **Mở giới hạn:** một tenant/partition/canary nhỏ với đường rollback, không lập tức mở toàn bộ.
5. **Kiểm tra outcome:** không phát sinh ghi sai, dữ liệu đủ/đúng/mới, user journey thành công, queue age giảm theo hướng dự kiến.
6. **Mở rộng có kiểm soát:** tăng lưu lượng/tần suất theo kết quả kiểm chứng và capacity.
7. **Theo dõi sau mở:** backlog, retry, dead-letter, replication, partner acknowledgements, thời điểm job tiếp theo.
8. **Kết thúc containment:** cập nhật trạng thái theo policy, giữ timeline, peak severity và các việc hậu quả tồn dư.

**Không xóa queue hoặc bỏ qua offset để đạt chỉ số lag=0.** Nếu phải loại message sai hoặc bù trừ giao dịch, đó là một quyết định dữ liệu riêng, cần chứng cứ và phê duyệt phù hợp.

### 14.3. Điều kiện dừng lại khi resume

| Trigger | Vì sao cần phản ứng |
|---|---|
| Bất biến dữ liệu bị vi phạm trở lại | Writer/consumer vẫn có thể tạo sai |
| Ghi mới xuất hiện từ writer/epoch cũ | Fencing không hiệu lực hoặc còn đường bypass |
| Duplicate/idempotency conflicts tăng | Replay hoặc retry có thể tạo tác động mới |
| Queue/backlog tăng vượt năng lực an toàn | Retention và deadline có nguy cơ bị vi phạm |
| Replication/consumer lag hoặc dữ liệu stale vượt objective | Mở lại đang làm kém chất lượng |
| Tác động người dùng/đối tác lan rộng | Cần xét lại severity, resources và comms |
| Audit/telemetry mất độ tươi | Không thể chứng minh an toàn để tiếp tục mở rộng |

Trigger không nhất thiết luôn là “dừng ngay mọi thứ”: IC và owner phải có **hành động đã chuẩn bị theo chính sách**, ví dụ ngừng mở rộng, quay lại scope trước, chuyển degraded mode hoặc escalate.

## 15. Sáu tình huống thực tế để luyện quyết định

### Tình huống A — Batch cập nhật sai một phần giá sản phẩm

**Bằng chứng:** `price-recalc-v17` đang cập nhật giá cho tenant A; 63 bản ghi đã xác nhận sai; job chạy mỗi 5 phút. Các tenant khác vẫn có đơn mới.

**Quyết định cần xét:** Dừng lịch chạy mới và fence các worker v17 trong phạm vi đã xác minh; kiểm tra các run hiện tại và event đã phát. Không restore toàn DB để “dọn sạch” vì có hàng nghìn ghi hợp lệ khác.

**Thẩm quyền:** IC phối hợp owner giá/dữ liệu; on-call chỉ thực thi control đã được ủy quyền, lưu quyết định về gián đoạn cập nhật giá.

**Xác minh:** Mốc last bad commit, run đang sống, retry và downstream price feed; chỉ mở lại sau khi công thức đúng và bản sai đã có kế hoạch xử lý.

### Tình huống B — Consumer replay làm trạng thái đơn quay ngược

**Bằng chứng:** Event `OrderCreated` cũ ghi đè trạng thái `Paid` của một số order; queue lag giảm nhưng số invariant violations tăng.

**Quyết định cần xét:** Pause **consumer gây sai**, không xóa queue; xác định partition, event IDs và offset cuối đã áp dụng thành công. Có thể tiếp tục producer nếu retention/capacity đáp ứng và policy cho phép.

**Thẩm quyền:** Technical Lead/stream owner và data owner xem thứ tự/idempotency; IC ghi phạm vi và mốc xem lại.

**Xác minh:** Không có bản ghi trạng thái quay ngược mới, backlog được lưu, phiên bản mới có version guard và replay có dry-run/đối soát.

### Tình huống C — Thanh toán timeout nhưng side effect đã xảy ra

**Bằng chứng:** Service gọi payment partner rồi timeout; nhóm định dừng worker và retry lại mọi yêu cầu sau đó.

**Nguy cơ:** Partner đã thu tiền nhưng phản hồi bị mất. Retry thiếu idempotency có thể thu trùng; kill worker không thu hồi giao dịch ở đối tác.

**Quyết định cần xét:** Tạm ngưng retry tự động cho tập nghi ngờ theo quyền, bảo vệ `payment_intent_id`, tra cứu/đối soát trạng thái với đối tác trước khi reprocess.

**Thẩm quyền:** Chủ thanh toán/nghiệp vụ và Technical Lead; việc hoàn/bù trừ cần quy trình có phê duyệt, không tự làm bằng script tùy tiện.

**Xác minh:** Tập transaction IDs được đối soát; không có thu trùng mới; đường xử lý lại đã kiểm tra idempotency.

### Tình huống D — Tắt scheduler nhưng job đã chạy

**Bằng chứng:** Một job dọn dữ liệu chạy theo lịch; scheduler đã disable lúc 09:10, nhưng log ghi job tiếp tục `DELETE` đến 09:13.

**Nguy cơ:** Control plane ACK chỉ cho biết lịch mới bị dừng; run in-flight còn có quyền ghi.

**Quyết định cần xét:** Tìm job IDs đang chạy, đánh giá khả năng hủy an toàn hoặc fence quyền ghi của run nguy hiểm. Lưu before/after và nguồn khôi phục.

**Thẩm quyền:** IC, data owner/DBA và người có quyền quản lý scheduler/DB.

**Xác minh:** Không còn `DELETE` sai mới theo commit audit; đánh giá các bản ghi đã xóa và kế hoạch phục hồi riêng.

### Tình huống E — Đặt read-only quá rộng gây backlog nghiệp vụ

**Bằng chứng:** Một writer lỗi chỉ ảnh hưởng cập nhật kho của một tenant, nhưng on-call đề xuất read-only toàn database. Hệ thống chung còn các tenant thanh toán bình thường.

**Rủi ro:** Dừng rộng sẽ chặn giao dịch hợp lệ và queue tăng, có thể gây trễ hạn giao dịch trong ngày.

**Quyết định cần xét:** Nếu tenant isolation/writer fencing đáng tin, khoanh điểm dừng hẹp hơn. Nếu không chứng minh cô lập, có thể cần read-only rộng theo quyết định đúng thẩm quyền, ghi rõ hậu quả và kế hoạch giảm hại.

**Xác minh:** Dữ liệu sạch không bị writer lỗi chạm, giao dịch hợp lệ còn được xử lý ở nơi được phép, backlog/retention được theo dõi.

### Tình huống F — Mở lại consumer quá nhanh sau pause

**Bằng chứng:** Lỗi schema đã sửa nhưng queue tồn 1,8 triệu message; một số consumer không hỗ trợ idempotent replay. Nhóm muốn bật tất cả workers để “đuổi kịp”.

**Rủi ro:** Trùng bản ghi, thiếu thứ tự theo entity, quá tải database và lan dữ liệu lỗi cũ tới downstream.

**Quyết định cần xét:** Kiểm tra message scope, checkpoint, idempotency, capacity, version guard; resume theo canary/batch nhỏ, giám sát bất biến và backlog age.

**Thẩm quyền:** Technical Lead, data owner và IC phê duyệt mở rộng theo policy; không xem quyền pause cũ là phê duyệt tự động resume.

**Xác minh:** Không có duplicate mới, queue age giảm, data contract đạt, user journey bình thường ở tập đã mở.

## 16. Truyền thông và bàn giao khi hệ thống cố ý tạm dừng

### 16.1. Phân biệt “đã khống chế” và “đã phục hồi”

Một cập nhật nội bộ tốt có thể là:

> **10:12 ICT — INC-DATA-PAUSE-EXAMPLE — Đang giảm thiểu**
>
> **Đã xác nhận:** Writer v17 đã gây sai dữ liệu giá trong một nhóm order. Đã dừng phát job mới, đã fence writer v17 theo scope và không còn quan sát bad commit mới trong cửa sổ kiểm tra đến 10:12.
>
> **Tác động đang diễn ra:** Cập nhật giá cho nhóm tenant liên quan đang tạm ngưng; queue tiếp tục giữ message, tuổi backlog tăng.
>
> **Chưa biết:** Tổng số order sai, còn event lỗi ở downstream hay không, khả năng xử lý hết backlog trước hạn.
>
> **Hành động:** Data owner đối soát source; Technical Lead xác minh in-flight và fix; IC đánh giá lại severity/priority; comms lead cập nhật các bên.
>
> **Mốc tiếp:** Sau khi có kết quả đối soát và thử resume trên tập nhỏ. Chưa có phê duyệt mở lại toàn bộ.

Với khách hàng, cần mô tả **hành trình nào đang tạm gián đoạn**, có cần người dùng tránh retry hay không *nếu đã được nghiệp vụ xác nhận*, tình hình kiểm chứng và lần cập nhật tiếp. Không đưa chi tiết bảo mật hoặc dữ liệu thô cho kênh không được phép.

### 16.2. Khi cần thông báo về deadline hoặc nghĩa vụ

Có những công việc không thể tạm dừng vô hạn: gửi báo cáo trước hạn, xử lý thanh toán cuối ngày, cập nhật trạng thái giao nhận hoặc công việc an toàn. Khi pause sẽ làm trễ deadline:

- Gọi chủ nghiệp vụ để xác minh **thời hạn và hậu quả**, không đoán theo lịch hệ thống.
- Ghi phương án dự phòng đã được phê duyệt, thông lượng tối đa và rủi ro tính đúng đắn.
- Không gửi dữ liệu chưa kiểm chứng chỉ để đáp ứng giờ giấc.
- Nếu deadline không thể giữ, truyền thông điều đã xác nhận và kế hoạch xử lý hậu quả theo thẩm quyền.
- Cập nhật priority của các công việc khác khi một workaround cần nhân lực đáng kể.

### 16.3. Handoff giữa ca trực

Một luồng paused qua ca cần bản ghi bàn giao tối thiểu:

- Scope chính xác và các control đang kích hoạt;
- Lý do, nguồn chứng cứ và người phê duyệt;
- Bằng chứng đã dừng thực sự, in-flight và các phần chưa biết;
- Job/consumer/queue nào tiếp tục nhận dữ liệu và retention còn bao lâu;
- Trạng thái data reconciliation, dữ liệu sạch, side effects và backlog;
- Ai có quyền resume, các cổng chưa đạt, trigger tái escalation;
- Liên hệ backup/secondary on-call và lần review tiếp;
- Người tiếp nhận xác nhận có ngữ cảnh và quyền truy cập cần thiết.

Không để “cờ pause” phụ thuộc vào việc một người duy nhất nhớ phải bật lại sau ca.

## 17. Phản mẫu và lỗi vận hành thường gặp

| Phản mẫu | Hậu quả | Cách cải tiến |
|---|---|---|
| **Pause rồi coi là đã hết ghi sai** | In-flight/worker khác tiếp tục commit | Xác minh commit audit và fencing, không chỉ control ACK |
| **Người có shell access tự dừng toàn hệ thống** | Vượt thẩm quyền và gây outage không cần thiết | Ma trận quyền, emergency route hợp lệ, quyết định có audit |
| **Không biết queue retention** | Backlog bị hết hạn trong lúc pause | Dự báo retention/capacity, owner và mốc kiểm tra |
| **Kill worker khi side effect chưa rõ** | Retry trùng giao dịch hoặc workflow nửa chừng | Idempotency, transaction ID, drain/fence phù hợp |
| **Xóa message/offset để giảm lag** | Mất dữ liệu hoặc che việc chưa xử lý | Giữ queue và lập kế hoạch xử lý từng tập |
| **Tắt audit cùng với writer** | Mất bằng chứng ranh giới và thời điểm dừng | Giữ kênh chứng cứ độc lập, quyền truy cập hạn chế |
| **Pause ở một pod nhưng có nhiều writer** | Writer khác vẫn ghi sai | Bản đồ đường ghi, lease/epoch fencing và scan phiên bản |
| **Chỉ tắt scheduler** | Job đang chạy không bị ảnh hưởng | Kiểm tra run hiện tại, retry và task hậu kỳ |
| **Đặt read-only toàn DB mặc định** | Chặn luồng ghi lành mạnh, backlog tăng | Cô lập theo phiên bản/tenant khi có căn cứ hoặc phê duyệt dừng rộng |
| **Resume khi metric 5xx xanh** | Dữ liệu sai cũ còn tồn, replay gây hại thêm | Cổng correctness, offsets, idempotency và user outcome |
| **Người trực đổi ca không bàn giao quyền resume** | Pause kéo dài ngoài dự kiến hoặc mở sai | Runbook handoff, owner, expiry và trigger |
| **Không ghi quyết định giữ pause** | Stakeholder tưởng bị bỏ quên | Ghi `NO_CHANGE` với lý do, chưa biết và mốc review |

## 18. Diễn tập và postmortem không đổ lỗi

### 18.1. Bốn bài diễn tập tabletop

**Diễn tập A — Writer ghi sai nhanh, phê duyệt chưa ACK.** Cung cấp log có 20 bad commits/phút, primary approver không phản hồi và policy có emergency control giới hạn. Nhóm cần chọn quyền phù hợp, escalation, thao tác ngăn hại và bằng chứng audit.

**Diễn tập B — Pause consumer nhưng producer vẫn phát.** Queue depth tăng nhanh, retention có nguy cơ bị vượt. Yêu cầu phân biệt pause fetch với pause producer, chọn biện pháp giảm tải/giữ dữ liệu theo thẩm quyền và lập kế hoạch resume.

**Diễn tập C — Scheduler đã disable, run in-flight vẫn xóa.** Nhóm phải xác định mốc containment thật và phương án quiesce/fence, không chỉ lấy thời điểm control ACK.

**Diễn tập D — Resume sau sửa code nhưng thiếu idempotency.** Batch sẽ xử lý lại message đã gửi đối tác. Nhóm cần xác minh ID, offset, side effect, cơ chế bù trừ và canary trước khi cho chạy.

Đánh giá theo **tính đúng của phạm vi, bằng chứng đã khống chế, quyền hạn, bảo toàn dữ liệu, hậu quả người dùng và chất lượng handoff**, không chỉ tốc độ bấm lệnh.

### 18.2. Câu hỏi postmortem

- Tại sao writer gây hại **không có kill switch/fence** đủ hẹp, đã thử nghiệm?
- Có thiếu tài liệu về **ACK/commit semantics**, in-flight hoặc đường retry không?
- Vì sao đội trực nhầm `scheduler disabled` với `all jobs stopped`?
- Lệnh dừng có vượt quyền, hoặc policy yêu cầu chờ phê duyệt không phù hợp cửa sổ ngăn hại?
- Vì sao không thấy một worker còn ghi sau pause; telemetry hay audit nào thiếu?
- Các cổng resume đã kiểm tra **data correctness, idempotency, ordering và downstream** chưa?
- Có pause quá rộng khiến giao dịch lành mạnh không hoàn thành đúng hạn?
- Kênh truyền thông có phân biệt containment với recovery và nêu khách hàng bị gián đoạn không?
- Đội có giữ evidence và mức severity đỉnh cùng timeline trung thực không?
- Có cần diễn tập quy trình cấp quyền khẩn, nhánh backup hoặc kênh liên lạc độc lập không?

Đầu ra hậu kiểm nên là cải tiến **có owner, hạn và tiêu chí nghiệm thu**: writer fencing, versioned kill switch, audit commit, job checkpoint, idempotency, backup/restore rehearsal, kiểm thử quiesce, cảnh báo backlog retention, cổng resume và lịch diễn tập. Mục đích là sửa **điều kiện hệ thống và quy trình**, không quy lỗi cho người trực khi họ thiếu thông tin hoặc quyền cần thiết.

## 19. Checklist ứng cứu tạm dừng luồng ghi hoặc tác vụ

- [ ] Đã xác định **hậu quả đang xảy ra hoặc có nguy cơ**, phạm vi và deadline ngăn hại.
- [ ] Đã phân biệt severity của incident với priority của hành động pause.
- [ ] Đã lập bản đồ **mọi đường ghi**: API, job, scheduler, consumer, retry, outbox, downstream và đối tác.
- [ ] Đã chọn **điểm dừng và phạm vi nhỏ nhất đủ an toàn**, nêu lý do nếu phải mở rộng.
- [ ] Đã kiểm tra **quyền phê duyệt và thực thi**, emergency route nếu được policy cho phép.
- [ ] Có **owner, backup và đường escalation khi không ACK**.
- [ ] Đã tính tới **transaction in-flight, lease, worker cũ, retry và side effects**.
- [ ] Đã xác định rõ **ngừng nhận mới, quiesce, fence, disable scheduler hay read-only**, không dùng nhãn “pause” mơ hồ.
- [ ] Đã giữ **audit, transaction IDs, queue/offset, checkpoint, snapshot, logs** và phân quyền chứng cứ.
- [ ] Đã đo **hậu quả tạm dừng** đối với người dùng, backlog, retention, deadline và dữ liệu sạch.
- [ ] Lệnh pause đã **ACK**, nhưng còn kiểm tra **quiescence/fencing và last bad commit** bằng nguồn phù hợp.
- [ ] Đã phân loại dữ liệu **đã sai, có nguy cơ, chưa rõ và đã xác minh sạch**; không sửa hàng loạt thiếu căn cứ.
- [ ] Không xóa message, chỉnh offset hoặc restore production thiếu kế hoạch và thẩm quyền riêng.
- [ ] Có **kế hoạch resume** với bugfix, data reconciliation, idempotency, ordering, canary và rollback.
- [ ] **Quyền resume** được cấp theo policy, tách biệt với quyền pause ban đầu.
- [ ] Sau resume đã xác minh **không có ghi sai mới, backlog tiến triển, dữ liệu đúng/mới và hành trình người dùng phục hồi**.
- [ ] Truyền thông nêu **đã khống chế hay chưa, tác động đang còn, điều chưa biết và lần cập nhật tiếp**.
- [ ] Timeline ghi **người quyết định, phạm vi, mốc gửi lệnh, mốc đã xác minh, những lần thay đổi kế hoạch**.
- [ ] Có bàn giao rõ nếu pause kéo dài, và postmortem không đổ lỗi cùng hành động cải tiến.

**Ghi nhớ:** Tạm dừng đúng thẩm quyền là một **quyết định khống chế tổn hại có kiểm chứng**, không phải chỉ một nút Pause. Hãy chọn điểm dừng đủ hẹp, biết điều gì còn chạy, dùng quyền được giao, giữ dữ liệu và bằng chứng, chứng minh không còn ghi sai mới, rồi chỉ mở lại sau khi đã đối soát và sẵn sàng xác nhận kết quả nghiệp vụ.
