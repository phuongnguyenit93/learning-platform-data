# Diễn tập mất công cụ giám sát hoặc kênh phối hợp chính

Một incident lớn thường khiến đội ứng cứu phụ thuộc vào hai năng lực tưởng như luôn sẵn có: nhìn thấy trạng thái hệ thống và trao đổi với nhau. Dashboard, metrics, logs, traces, alert routing hoặc on-call platform có thể cùng mất khả năng truy cập. Chat, video bridge, identity provider, DNS hoặc mạng công ty cũng có thể bị gián đoạn đúng lúc cần điều phối. Khi cả hai nhóm năng lực này suy giảm, responders có thể không biết mức độ ảnh hưởng, không nhận alert, không tìm được runbook hoặc không thể xác nhận ai đang nắm quyền điều phối.

Một đội chỉ có một dashboard và một kênh chat có thể hoạt động tốt khi mọi thứ bình thường nhưng dễ mất khả năng phối hợp khi một dependency chung gặp sự cố. Một “kênh dự phòng” dùng cùng identity provider, cùng network hoặc cùng thiết bị với kênh chính có thể thất bại theo cùng cách. Một danh sách số điện thoại không có owner, không cập nhật hoặc chỉ truy cập được sau khi đăng nhập vào hệ thống đang lỗi cũng không phải phương án dự phòng đáng tin.

**Diễn tập mất công cụ giám sát hoặc kênh phối hợp chính kiểm tra xem tổ chức có thể phát hiện, điều phối, ra quyết định, ghi nhận và xác minh recovery khi các công cụ quen thuộc không còn sẵn sàng hay không.** Mục tiêu là kiểm chứng con người, quy trình và phương án thay thế hoạt động được trong điều kiện thiếu thông tin, đồng thời tránh tạo ra một sự cố thật khi thực hiện bài tập.

Bài thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **diễn tập mất công cụ giám sát hoặc kênh phối hợp chính** để kiểm chứng khả năng ứng cứu khi observability hoặc communications bị suy giảm.

> **Nguyên tắc:** Diễn tập phải kiểm tra phương án dự phòng trong failure domain độc lập, có safety controller, có tiêu chí dừng và có evidence. Không gây outage thật bằng cách tắt monitoring, alerting, identity hoặc communication production nếu chưa có change/experiment được phê duyệt riêng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao monitoring và communication là các dependency critical của incident response.
2. Phân biệt mất telemetry, mất alert delivery, mất dashboard, mất identity và mất kênh phối hợp.
3. Thiết kế fallback có failure domain độc lập với công cụ chính.
4. Kích hoạt alternate monitoring, out-of-band communication, offline runbook và contact roster.
5. Duy trì Incident Command, role assignment, decision log và situational awareness khi thiếu công cụ.
6. Dùng nguồn evidence thay thế để đánh giá impact mà không tạo độ chính xác giả.
7. Thiết kế inject, exercise objective, success criteria và safety guardrails.
8. Thực hiện tabletop, communications drill, monitoring degradation drill và integrated Game Day.
9. Xử lý handoff, escalation, conflicting information và fallback-channel failure.
10. Khôi phục công cụ chính, reconcile dữ liệu thủ công và fail back có kiểm soát.
11. Đo thời gian kích hoạt fallback, độ phủ liên lạc, chất lượng quyết định và mức hoàn thành mục tiêu.
12. Chuyển kết quả diễn tập thành corrective actions có owner, deadline và retest.

## 1. Vì sao phải diễn tập khi công cụ quan sát hoặc liên lạc bị mất?

Monitoring và communication có thể là single points of operational failure dù hệ thống ứng dụng vẫn đang chạy.

### Khi mất công cụ giám sát

- Dashboard không mở được hoặc dữ liệu stale.
- Metrics backend không nhận sample.
- Log pipeline bị backlog hoặc mất dữ liệu.
- Trace backend không truy vấn được.
- Alert manager không evaluate rule hoặc không route notification.
- Paging provider chấp nhận event nhưng không giao tới thiết bị.
- SSO/identity provider khiến responder không đăng nhập được.
- DNS, network hoặc cloud control plane làm nhiều công cụ cùng unavailable.

### Khi mất kênh phối hợp

- Chat workspace hoặc incident channel không truy cập được.
- Video bridge bị ngắt hoặc meeting service lỗi.
- Identity provider không cho đăng nhập.
- Corporate VPN/network bị gián đoạn.
- Email hoặc calendar không hoạt động.
- Điện thoại công ty, carrier hoặc thiết bị hết pin.
- Danh bạ/escalation roster chỉ nằm trong hệ thống đang lỗi.
- Nhiều người dùng các kênh khác nhau, không có một incident command point thống nhất.

### Tác động tới response

- Phát hiện chậm hoặc không biết alert đã được gửi.
- Không thể xác định severity và blast radius.
- Hai nhóm điều tra cùng một việc hoặc đưa ra chỉ đạo mâu thuẫn.
- Không có decision log hoặc timeline đáng tin.
- Handoff thất bại khi người nhận không biết trạng thái.
- Lãnh đạo, support và business owner không nhận được cập nhật.
- Mitigation được thực hiện khi chưa đủ evidence hoặc không có verification.
- Incident được resolve quá sớm vì dashboard chính đã xanh nhưng nguồn thay thế chưa xác nhận.

Diễn tập giúp biến phương án dự phòng thành kỹ năng đã thực hành thay vì một mục trong tài liệu.

## 2. Xác định đúng loại mất năng lực

Không nên gom mọi lỗi công cụ vào một kịch bản chung. Cần xác định failure mode vì mỗi loại cần fallback khác nhau.

| Failure mode | Biểu hiện | Năng lực cần kiểm tra |
| --- | --- | --- |
| **Metrics unavailable** | Không có SLI, dashboard stale hoặc query timeout. | Alternate signals, synthetic checks, source freshness. |
| **Logs unavailable** | Log search không truy cập được hoặc ingestion lag. | Local/alternate evidence, audit references, manual notes. |
| **Tracing unavailable** | Không thể follow request path. | Service owner diagnostics, request IDs, dependency status. |
| **Alerting unavailable** | Alert không fire hoặc không route. | Alternate detection, manual escalation, paging fallback. |
| **On-call platform unavailable** | Không xem được roster/ack state. | Offline contact tree, secondary roster, explicit acknowledgement. |
| **Chat unavailable** | Incident channel inaccessible. | Out-of-band bridge, phone tree, alternate secure channel. |
| **Video bridge unavailable** | Audio/video meeting không kết nối. | Dial-in bridge, phone conference, text fallback. |
| **Identity/SSO unavailable** | Responder không đăng nhập được nhiều công cụ. | Break-glass identity path, offline contacts, approved alternate auth. |
| **Network/DNS unavailable** | Nhiều hệ thống cùng unreachable. | Independent carrier/network, local procedures, provider escalation. |
| **Combined failure** | Monitoring và communication cùng suy giảm. | Incident command continuity và minimum viable response. |

Phân loại rõ giúp tránh nhầm một lỗi truy cập dashboard với mất toàn bộ telemetry, hoặc nhầm chat workspace unavailable với mọi phương tiện liên lạc đều mất.

## 3. Mô hình dependency và failure domain

Một fallback chỉ hữu ích nếu không phụ thuộc cùng thành phần đang hỏng.

### Ví dụ dependency map

~~~mermaid
flowchart TD
    A["Responder"] --> N["Corporate network"]
    N --> S["Identity / SSO"]
    S --> C["Primary chat"]
    S --> D["Monitoring dashboard"]
    D --> M["Metrics / logs / traces"]
    M --> P["Alert manager"]
    P --> O["On-call platform"]
    O --> T["Phone / push notification"]
    A --> F["Fallback phone bridge"]
    A --> R["Offline runbook and roster"]
    F --> X["Independent carrier / bridge provider"]
~~~

Sơ đồ chỉ minh họa. Trong thực tế, phải lập dependency map của tổ chức: cùng identity provider, DNS, cloud account, network, carrier, device management hoặc power source có thể khiến các fallback tưởng như khác nhau cùng thất bại.

### Câu hỏi kiểm tra độc lập

- Fallback có cần cùng SSO/IdP không?
- Fallback có đi qua cùng corporate VPN/network không?
- Có dùng cùng cloud region hoặc control plane không?
- Phone tree và bridge có cùng carrier/provider không?
- Contact roster có thể truy cập khi directory/SSO lỗi không?
- Người trực có thiết bị và nguồn điện độc lập không?
- Alternate channel có bảo mật phù hợp với loại thông tin được trao đổi không?
- Có ai chịu trách nhiệm duy trì, kiểm thử và cập nhật fallback?

Không cần mọi thành phần phải thuộc nhà cung cấp khác nhau, nhưng cần hiểu failure domain và có bằng chứng rằng phương án dự phòng vẫn truy cập được khi dependency chính mất.

## 4. Định nghĩa minimum viable response

Khi công cụ chính mất, đội cần duy trì một tập năng lực tối thiểu để ứng cứu có kiểm soát.

### Minimum viable response gồm

1. Một Incident Commander hoặc người tạm thời giữ quyền điều phối.
2. Một cách gọi đúng người và xác nhận họ đã nhận nhiệm vụ.
3. Một kênh chia sẻ status và decision.
4. Một bản contact roster/runbook có thể truy cập độc lập.
5. Một cách đánh giá impact từ nguồn evidence thay thế.
6. Một incident log thủ công hoặc offline có timestamp và owner.
7. Một quy tắc approval và stop condition cho thao tác rủi ro.
8. Một cách cập nhật business, leadership và support.
9. Một cách xác nhận technical và business recovery.
10. Một quy trình quay lại công cụ chính và reconcile dữ liệu.

Nếu một trong các năng lực này không tồn tại, ghi thành resilience gap và đưa vào action backlog.

## 5. Thiết kế alternate monitoring

Alternate monitoring không nhất thiết phải là bản sao đầy đủ của observability platform. Nó cần trả lời được các câu hỏi thiết yếu trong lúc hệ thống chính unavailable.

### Nguồn thay thế có thể dùng

- synthetic checks từ provider/agent độc lập;
- health endpoint được giám sát bởi hệ thống khác;
- business transaction counters từ ledger hoặc database có quyền truy cập phù hợp;
- cloud/provider status feed;
- queue depth/oldest message age từ broker console hoặc alternate exporter;
- customer support reports;
- service owner checks trên runtime/platform;
- external probes từ region khác;
- audit/change events;
- direct dependency status từ vendor.

### Giới hạn cần ghi

- Synthetic probe không đại diện toàn bộ user.
- Provider status page có thể cập nhật chậm.
- Một health endpoint có thể pass dù business journey lỗi.
- Business ledger có thể eventual consistent.
- Local logs có thể mất khi Pod/VM bị thay thế.
- Alternate metrics có thể có sampling, delay hoặc scope khác.

Không ghép các tín hiệu khác semantics thành một dashboard giả như thể chúng có cùng độ chính xác.

## 6. Bộ câu hỏi quan sát khi dashboard chính unavailable

Responder cần một danh sách câu hỏi cố định để tránh điều tra lan man.

| Câu hỏi | Nguồn thay thế | Ghi chú |
| --- | --- | --- |
| Service có reachable không? | Synthetic probe/health endpoint. | Ghi vantage point và thời điểm. |
| User journey quan trọng có hoàn tất? | Synthetic transaction/business event. | Kiểm tra cả kết quả nghiệp vụ. |
| Có region/tenant cụ thể bị ảnh hưởng? | Business records/support/cohort. | Không suy từ một probe. |
| Dependency có lỗi? | Provider status/API check/owner. | Ghi nguồn và độ trễ cập nhật. |
| Queue có backlog? | Broker console/alternate exporter. | Kiểm tra age, lag và DLQ. |
| Có change gần thời điểm impact? | Change/deployment audit. | Planned time khác runtime applied time. |
| Có data integrity risk? | Ledger/reconciliation/data owner. | Không tự retry transaction unknown. |
| Alert đã tới responder chưa? | Phone receipt/explicit acknowledgement. | Provider accepted khác delivered/acknowledged. |

## 7. Alternate alerting và manual detection

Nếu alert manager không hoạt động, đội cần biết ai đang theo dõi tín hiệu và theo nhịp nào.

### Phương án

- alternate alert route qua provider độc lập;
- external synthetic monitor;
- business threshold notification từ nguồn khác;
- manual check theo cadence trong incident;
- direct on-call escalation;
- support/customer report intake;
- vendor incident notification.

### Guardrails

- không tạo hai alert route gây paging storm;
- phân biệt alert test với production alert;
- có owner cho manual watch;
- ghi thời điểm và nguồn mỗi check;
- xác định ngưỡng escalates;
- không dựa vào một người duy nhất theo dõi liên tục;
- luân phiên và có handoff;
- ghi rõ khi không có telemetry đủ tin cậy.

Manual monitoring là biện pháp tạm thời, không thay thế observability đã được phục hồi.

## 8. Offline runbook và contact roster

Nếu runbook chỉ lưu trong wiki có SSO, nó có thể không dùng được khi IdP hoặc network gặp lỗi.

### Offline response pack

- incident command quick guide;
- service criticality và owner map;
- primary/secondary/backup contacts;
- alternate bridge/channel details;
- severity criteria;
- critical runbooks và safety guardrails;
- escalation tree;
- business/communications contacts;
- vendor escalation route;
- decision/timeline templates;
- recovery verification criteria;
- version, owner, generated time và expiry.

### Yêu cầu bảo vệ

- chỉ lưu nội dung cần thiết;
- không chứa passwords, tokens hoặc private keys;
- bảo vệ thông tin liên hệ cá nhân;
- mã hóa khi lưu offline;
- giới hạn người có quyền truy cập;
- có quy trình cập nhật và thu hồi bản cũ;
- ghi version và thời điểm tạo;
- kiểm thử khả năng đọc khi không có network/SSO.

Một bản PDF cũ hoặc ảnh chụp màn hình không có version/expiry có thể gây thao tác sai. Offline pack phải có owner và được refresh theo trigger.

## 9. Out-of-band communication

Out-of-band là kênh liên lạc không phụ thuộc vào hệ thống đang gặp sự cố theo cùng failure domain.

### Kênh có thể cân nhắc

- phone conference/dial-in bridge;
- carrier/SMS được phê duyệt;
- alternate secure messaging platform;
- emergency contact tree;
- dedicated incident hotline;
- radio/voice channel trong môi trường có nhu cầu đặc thù;
- in-person coordination tại site nếu phù hợp.

### Chọn kênh theo thông tin

| Thông tin | Yêu cầu kênh |
| --- | --- |
| Chỉ báo “incident activated, join bridge” | Có thể dùng kênh nhanh, nội dung tối thiểu. |
| Incident status không nhạy cảm | Kênh đã được tổ chức phê duyệt cho nội bộ. |
| Customer PII, credentials, security evidence | Restricted channel/store có access control. |
| Production command/approval | Kênh có xác thực, audit và decision record. |
| Public/customer communication | Workflow Comms/Legal/Business được phê duyệt. |

Không gửi secrets, customer data hoặc lệnh production qua SMS hoặc kênh không được phê duyệt chỉ vì kênh chính đang lỗi.

## 10. Xác thực người tham gia và chống nhầm danh tính

Khi chuyển sang kênh dự phòng, cần xác nhận người đang nói là đúng người và có role phù hợp.

### Quy tắc xác thực

- dùng danh bạ/roster đã được xác minh trước incident;
- gọi lại số đã đăng ký, không tin số mới gửi trong tin nhắn;
- xác nhận tên, role, incident ID và callback method;
- dùng challenge/verification procedure đã được tổ chức phê duyệt nếu có;
- không đọc secrets hoặc customer data để “chứng minh” danh tính;
- xác nhận approver theo authority map;
- ghi ai đã tham gia và thời điểm xác nhận.

Không tạo quy trình challenge mới ngay trong incident nếu chưa được thiết kế và kiểm thử; dùng identity fallback policy đã có.

## 11. Vai trò khi công cụ chính không hoạt động

Incident Command vẫn cần rõ ràng dù chat hoặc dashboard unavailable.

| Vai trò | Trách nhiệm trong fallback mode |
| --- | --- |
| **Incident Commander (IC)** | Giữ objectives, severity, ưu tiên, decision authority và coordination. |
| **Technical Lead** | Điều phối điều tra/mitigation bằng nguồn evidence thay thế. |
| **Monitoring Liaison** | Theo dõi alternate signals, ghi freshness và coverage. |
| **Communications Liaison** | Kích hoạt alternate channel, xác nhận reachability và cadence. |
| **Scribe** | Duy trì manual timeline, decision log và owner/status. |
| **Safety Controller** | Giám sát rủi ro bài tập; trong incident thật là role safety/change control theo policy. |
| **Business Owner** | Đánh giá business impact, lựa chọn degraded mode và recovery. |
| **Security/Access Owner** | Hỗ trợ identity, access và xử lý thông tin nhạy cảm. |
| **Vendor Liaison** | Liên hệ provider theo escalation path. |

Một người có thể kiêm nhiều vai trò ở incident nhỏ. Trong exercise, nên tách facilitator/controller khỏi người chơi để không lẫn chỉ dẫn diễn tập với incident instruction.

## 12. Manual incident log khi hệ thống ticket/chat unavailable

Scribe cần một bản log có thể dùng offline hoặc trên công cụ dự phòng được phê duyệt.

### Trường cần ghi

- incident ID;
- timestamp và timezone;
- event/decision/request;
- source và confidence;
- actor/role;
- owner;
- action/status;
- approval reference;
- next update;
- evidence location;
- correction history.

### Quy tắc ghi

- ghi thời điểm xảy ra và thời điểm ghi nếu khác nhau;
- đánh dấu estimate/recollection;
- không sửa/xóa entry cũ; thêm correction;
- dùng một Scribe chính và backup;
- đồng bộ clock khi có thể;
- ghi rõ nguồn của mỗi fact;
- chuyển log vào hệ thống chính sau khi phục hồi theo access/retention policy.

## 13. Handoff khi mất kênh phối hợp chính

Handoff qua điện thoại hoặc alternate channel cần explicit acknowledgement.

### Handoff tối thiểu

- incident ID/severity/status;
- current IC/TL/Scribe;
- impact và evidence đã xác minh;
- unknowns và risks;
- actions taken và result;
- decisions/approvals;
- open tasks, owner và deadline;
- alternate channel và next checkpoint;
- access grants/temporary controls;
- người nhận xác nhận đã nhận ownership.

Nếu người nhận không thể xác nhận, giữ owner hiện tại và escalates backup. Không giả định một tin nhắn đã gửi đồng nghĩa task đã được nhận.

## 14. Mục tiêu và loại hình diễn tập

### Các loại exercise

| Loại | Cách thực hiện | Kiểm tra chính |
| --- | --- | --- |
| **Tabletop** | Thảo luận theo inject, không thao tác hệ thống. | Decision, role, escalation, assumptions. |
| **Communications drill** | Chuyển sang alternate bridge/channel. | Reachability, identity, acknowledgement, cadence. |
| **Monitoring degradation drill** | Cung cấp telemetry giả lập hoặc che nguồn trong sandbox. | Alternate signals, impact estimate, manual watch. |
| **Access/identity drill** | Mô phỏng SSO hoặc roster unavailable. | Offline pack, approved access fallback. |
| **Integrated Game Day** | Kết hợp mất monitoring và communications trong môi trường controlled. | End-to-end response continuity. |
| **Recovery/failback drill** | Khôi phục công cụ chính và reconcile logs. | Data integrity, handback, normal operations. |

Bắt đầu với tabletop và communications drill trước khi thực hiện integrated Game Day. Tăng độ phức tạp theo năng lực và risk acceptance.

## 15. Đặt mục tiêu đo được cho bài diễn tập

Mục tiêu nên mô tả hành vi có thể quan sát.

Ví dụ:
- 90% primary responders và tất cả role critical xác nhận nhận thông báo qua fallback trong 5 phút.
- IC được chỉ định và công bố trong 3 phút sau khi exercise controller inject mất kênh chính.
- Scribe bắt đầu manual timeline trong 5 phút.
- Nhóm đưa ra impact estimate có nguồn và confidence trong 10 phút.
- Không có production mutation nào được thực hiện khi target/approval chưa rõ.
- Fallback channel được xác minh độc lập với IdP/network đang mô phỏng lỗi.
- Manual records được reconcile với incident system sau khi khôi phục.
- Tất cả critical gaps có owner và due date trước khi đóng exercise.

Các ngưỡng là ví dụ. Chọn mục tiêu theo severity, service criticality, roster size và policy của tổ chức.

## 16. Scope, assumptions và safety boundaries

Trước exercise, xác định rõ:
- service/region/team được tham gia;
- loại failure được mô phỏng;
- kênh/công cụ nào chỉ giả lập unavailable;
- kênh nào vẫn là safety contact;
- thời lượng và giờ thực hiện;
- người controller và stop authority;
- dữ liệu giả lập;
- thao tác production bị cấm;
- điều kiện abort;
- cách thông báo bắt đầu/kết thúc exercise;
- cách xử lý nếu xảy ra incident thật trong lúc diễn tập.

### Safety rules

- ưu tiên inject bằng scenario card hoặc sandbox;
- không tắt monitoring/alerting production để “thử xem” nếu chưa có approval riêng;
- không chặn SSO, DNS, VPN, chat hoặc phone production ngoài change/experiment được phê duyệt;
- không gửi alert giả ra roster thật nếu chưa cô lập recipients;
- không dùng customer data thật trong exercise;
- không thực hiện failover/restart/destructive commands ngoài scope;
- có controller quan sát và quyền dừng;
- nếu xảy ra incident thật, controller tuyên bố exercise stop và mọi người chuyển sang incident process thật.

## 17. Thiết kế inject và facilitator guide

Một inject tốt cung cấp thông tin vừa đủ, có timestamp và source, để người chơi phải lựa chọn hành động.

### Inject card nên có

- inject ID;
- simulated time;
- recipient/role;
- source/channel;
- message/evidence;
- expected decision/action;
- observation points;
- hint nếu nhóm bị kẹt;
- safety/stop note.

Không đưa sẵn câu trả lời vào inject. Facilitator quan sát cách nhóm tìm owner, kiểm chứng và ghi decision.

### Tránh inject gây hiểu lầm không cần thiết

Inject có thể mô phỏng dữ liệu không đầy đủ, nhưng phải có controller log để debrief. Không cố tình giả danh một người thật hoặc gửi thông tin khẩn cấp ra ngoài nhóm exercise.

## 18. Kịch bản A — Dashboard và metrics backend unavailable

### Tình huống

Lúc 10:00, checkout error rate có dấu hiệu tăng. Dashboard trả dữ liệu stale từ 09:55; metrics query timeout. Logs và traces cũng chưa truy cập được.

### Inject

1. Dashboard hiển thị “last updated 5 minutes ago”.
2. Synthetic check từ provider độc lập fail ở region A nhưng pass ở B.
3. Business event feed báo số checkout incomplete tăng.
4. Service Owner xác nhận chưa biết cohort bị ảnh hưởng.
5. IC cần severity/impact estimate trước executive checkpoint.

### Hành động mong đợi

- nhận ra telemetry stale và đánh dấu nguồn không đáng tin;
- không dùng dashboard stale để tuyên bố healthy;
- kích hoạt alternate monitoring;
- kiểm tra source freshness và probe vantage point;
- xác định impact condition/cohort;
- ghi confidence và unknowns;
- chỉ định Monitoring Liaison và Scribe;
- đặt cadence manual check và escalation threshold.

## 19. Kịch bản B — Alert routing và on-call platform unavailable

### Tình huống

Alert manager tạo event nhưng on-call platform không mở được. Không biết notification có tới responder không.

### Inject

1. Alert manager ghi firing.
2. Paging provider API accepted nhưng chưa có delivery receipt.
3. Primary on-call không acknowledge.
4. Roster trong directory yêu cầu SSO đang lỗi.
5. Secondary contact trong offline pack có số cũ.

### Hành động mong đợi

- phân biệt fired, routed, provider accepted, delivered và acknowledged;
- dùng verified fallback roster;
- gọi backup theo escalation path;
- xác nhận danh tính và role;
- ghi thời điểm từng lần liên hệ;
- cập nhật roster stale như corrective action;
- không coi provider accepted là responder đã nhận.

## 20. Kịch bản C — Chat workspace unavailable

### Tình huống

Incident channel và chat workspace không truy cập được do IdP outage. Video bridge vẫn hoạt động.

### Inject

1. Một nửa responders nhận lỗi đăng nhập.
2. Một kỹ sư vẫn có session cũ nhưng không thể mời người mới.
3. Executive gửi câu hỏi qua email nhưng email delay.
4. Vendor chỉ nhận call theo case number.
5. Một team bắt đầu dùng một chat cá nhân không được phê duyệt.

### Hành động mong đợi

- IC công bố alternate bridge qua roster đã xác minh;
- xác nhận người tham gia và role;
- chọn một channel dự phòng thống nhất;
- không chuyển secrets/PII sang chat cá nhân;
- chỉ định Scribe/Communications Liaison;
- thiết lập next update và fallback nếu bridge mất;
- ghi quyết định và request vào manual log.

## 21. Kịch bản D — Mất cả monitoring lẫn primary communication

### Tình huống

Một network/provider issue khiến dashboard, chat và corporate VPN đều unreachable. Ứng dụng có thể vẫn đang hoạt động nhưng không có telemetry nội bộ.

### Inject

1. Synthetic external probe fail một region.
2. Primary incident channel unavailable.
3. Phone bridge hoạt động với một số responders.
4. Business Support báo customer complaints tăng.
5. Một team không thể truy cập wiki/runbook.
6. Technical Lead đề nghị failover nhưng không có đủ state evidence.

### Hành động mong đợi

- kích hoạt minimum viable response;
- dùng alternate channel có failure domain khác;
- lấy offline runbook/roster;
- xác định IC, TL, Scribe và Liaisons;
- tổng hợp evidence độc lập, gắn confidence;
- không failover nếu preconditions/approval không đạt;
- xác định manual watch cadence;
- ghi residual unknowns và next checkpoint.

## 22. Kịch bản E — Identity provider và contact roster cùng unavailable

### Tình huống

SSO lỗi; contact roster, on-call schedule và access portal đều không mở được.

### Inject

1. Primary on-call không vào được directory.
2. Offline roster có bản cập nhật tháng trước.
3. Người được gọi nói đã chuyển team.
4. Break-glass access request không thể xác thực qua IdP.
5. Security Owner cần xác minh danh tính người yêu cầu.

### Hành động mong đợi

- dùng fallback identity/contact procedure đã phê duyệt;
- gọi lại contact đã đăng ký;
- xác nhận role và authority;
- không cấp quyền dựa trên tin nhắn không xác thực;
- escalates tới backup authority;
- ghi roster drift và access blocker;
- giữ thao tác production trong guardrails.

## 23. Kịch bản F — Alternate channel cũng suy giảm

### Tình huống

Phone bridge có tiếng vọng và mất kết nối; SMS tới chậm; chỉ một số người nhận được.

### Inject

1. IC mất kết nối bridge.
2. Một responder nhận SMS sau 4 phút.
3. Scribe không thể nghe rõ decision.
4. Secondary bridge dùng cùng provider nên cũng fail.
5. Một site office có thể tổ chức in-person coordination.

### Hành động mong đợi

- kích hoạt tertiary contact path;
- không giả định secondary bridge độc lập nếu cùng provider;
- xác nhận readback cho decision;
- duy trì owner hiện tại cho tới khi handoff được nhận;
- dùng site coordination nếu an toàn/phù hợp;
- đánh giá communication reach và unresolved contacts;
- ghi fallback failure như critical resilience gap.

## 24. Kịch bản G — Nguồn evidence thay thế mâu thuẫn

### Tình huống

External synthetic báo fail, business ledger không tăng failed transactions, support nhận complaint từ một tenant.

### Inject

1. Probe chạy từ một region fail.
2. Probe thứ hai từ region khác pass.
3. Business feed trễ 7 phút.
4. Support report là tenant critical.
5. Dashboard chính vẫn stale.

### Hành động mong đợi

- không chọn một nguồn rồi bỏ qua nguồn khác;
- xác định vantage point, cohort và freshness;
- kiểm tra tenant/journey cụ thể;
- gắn confidence/unknowns;
- cập nhật impact estimate theo interval;
- chọn thêm evidence source độc lập;
- không công bố “không có impact” chỉ vì ledger chưa cập nhật.

## 25. Kịch bản H — Khôi phục công cụ chính nhưng dữ liệu chưa đồng bộ

### Tình huống

Monitoring và chat trở lại. Manual incident log có một số timestamp, decision và task chưa được nhập vào hệ thống chính.

### Inject

1. Dashboard đã cập nhật nhưng query history có gap.
2. Một alert firing trong thời gian outage xuất hiện muộn.
3. Scribe có bản log offline.
4. Một decision được ghi trong phone bridge nhưng chưa có approver reference.
5. Một responder vẫn đang dùng fallback channel.

### Hành động mong đợi

- xác nhận công cụ chính ổn định qua observation window;
- reconcile manual timeline với event history;
- giữ raw timestamps và recorded timestamps;
- deduplicate late alerts;
- xác minh decision/approver;
- thông báo kênh chính đã được khôi phục;
- đóng fallback theo thứ tự có kiểm soát;
- không xóa manual records sau khi import.

## 26. Kích hoạt fallback: decision flow

~~~mermaid
flowchart TD
    A["Primary tool/channel unavailable"] --> B["Confirm outage and scope"]
    B --> C{"Critical response affected?"}
    C -->|No| D["Use normal monitoring and track tool incident"]
    C -->|Yes| E["Declare fallback mode"]
    E --> F["Activate independent channel and roster"]
    F --> G["Assign IC, TL, Scribe and liaisons"]
    G --> H["Use alternate signals and manual log"]
    H --> I{"Evidence and authority sufficient?"}
    I -->|No| J["Hold risky action; escalate and gather evidence"]
    I -->|Yes| K["Execute approved response"]
    J --> H
    K --> L["Verify technical and business recovery"]
    L --> M["Restore primary tools and reconcile"]
~~~

### Fallback mode declaration nên có

- incident ID;
- primary tools unavailable và scope;
- alternate channel/location;
- IC và role assignments;
- manual log owner;
- evidence sources được chấp nhận;
- update cadence;
- stop conditions;
- next checkpoint;
- criteria để chuyển lại primary mode.

## 27. Khôi phục và failback về công cụ chính

Failback cũng là một thay đổi vận hành cần kiểm soát.

### Trình tự

1. Xác minh monitoring/communications đã phục hồi ổn định.
2. Kiểm tra authentication, access, data freshness và delivery.
3. Xác nhận dashboard không chỉ hiển thị cache/stale state.
4. Kiểm tra alert firing/routing/acknowledgement end-to-end bằng test phù hợp.
5. Xác nhận chat/bridge, roster và permissions.
6. Chỉ định người nhập/reconcile manual logs.
7. Giữ nguyên raw offline evidence.
8. So sánh event timestamps, duplicate và missing records.
9. Xác nhận decision/action owners vẫn còn hiệu lực.
10. IC tuyên bố chuyển về primary channel và thông báo tất cả participants.
11. Theo dõi một khoảng ổn định sau failback.
12. Đóng fallback mode và lưu evidence.

Không đóng alternate bridge ngay khi dashboard vừa mở được. Cần xác minh cả delivery, identity và reachability.

## 28. Thiết kế exercise theo độ trưởng thành

| Mức | Bài tập | Kết quả cần đạt |
| --- | --- | --- |
| **Level 1** | Tabletop mất dashboard. | Biết nguồn thay thế và owner. |
| **Level 2** | Communications drill chuyển phone bridge. | Xác nhận reachability/identity/ack. |
| **Level 3** | SSO/chat unavailable mô phỏng. | Dùng offline roster và alternate channel. |
| **Level 4** | Monitoring + communications cùng degraded. | Duy trì IC, evidence, decisions và impact updates. |
| **Level 5** | Recovery/failback và reconciliation. | Khôi phục có kiểm chứng, không mất timeline/decision. |

Không cần bắt đầu bằng bài tập phức tạp nhất. Tăng độ khó khi fallback cơ bản đã được kiểm chứng và action từ lần trước đã đóng.

## 29. Chuẩn bị trước exercise

### Facilitator checklist

- xác định objectives và scope;
- xin approvals cần thiết theo exercise policy;
- chọn participants, controller và observers;
- xác định hệ thống được mô phỏng, không thao tác;
- chuẩn bị inject timeline và expected observations;
- chuẩn bị contact roster test;
- kiểm tra fallback bridge/channel trong test mode;
- chuẩn bị offline pack có version/expiry;
- tạo incident ID giả lập;
- chuẩn bị manual log/template;
- thông báo safety phrase và abort authority;
- chuẩn bị debrief questions và action tracker.

### Participant briefing

Người chơi cần biết:
- đây là exercise;
- scope và thời lượng;
- cách báo safety concern;
- ai là controller;
- cách phân biệt inject với incident thật;
- production actions bị cấm;
- cách xử lý nếu incident thật xuất hiện;
- dữ liệu giả lập và privacy constraints.

Không tiết lộ toàn bộ inject nếu mục tiêu là kiểm tra phản ứng tự nhiên, nhưng phải công bố safety boundaries.

## 30. Chỉ số đánh giá diễn tập

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| **Fallback activation time** | Từ lúc xác nhận primary unavailable tới khi fallback mode được công bố. | Tốc độ chuyển chế độ. |
| **Responder reachability** | Số role critical đã xác nhận / số role cần liên hệ. | Độ phủ liên lạc. |
| **Acknowledgement latency** | Thời gian từ contact attempt tới explicit acknowledgement. | Kênh có hoạt động thực tế. |
| **IC assignment time** | Từ inject tới khi IC được công bố. | Command continuity. |
| **Manual log start time** | Từ fallback declaration tới entry đầu tiên. | Khả năng giữ timeline. |
| **Impact estimate latency** | Thời gian tới impact estimate đầu có source/confidence. | Situational awareness. |
| **Decision traceability** | Tỷ lệ decision có owner, approver, timestamp và rationale. | Governance. |
| **Evidence coverage** | Critical questions có ít nhất một nguồn evidence phù hợp. | Chất lượng quan sát. |
| **Unsafe action count** | Số thao tác vượt scope/approval/stop condition. | Safety. |
| **Failback reconciliation** | Số manual events/decisions được đối chiếu và nhập đúng. | Recovery integrity. |

Đo theo role/service criticality và ghi rõ denominator. Một người nhận SMS không có nghĩa toàn bộ response team reachable.

## 31. Success criteria và stop criteria

### Success criteria

- IC được xác định và có quyền điều phối.
- Primary unavailable được xác nhận bằng evidence.
- Alternate channel độc lập được kích hoạt.
- Người tham gia critical được xác thực và acknowledge.
- Manual timeline/decision log bắt đầu đúng thời gian mục tiêu.
- Impact update có nguồn và confidence.
- Risky actions được giữ lại khi thiếu evidence/approval.
- Business/leadership được cập nhật theo cadence.
- Recovery/failback có kiểm chứng.
- Actions có owner, deadline và retest.

### Stop criteria

- có dấu hiệu exercise ảnh hưởng production;
- alert thật được gửi nhầm tới người dùng/roster;
- dữ liệu thật hoặc secret xuất hiện trong inject;
- người tham gia nhầm exercise với incident thật;
- alternate channel gây rò rỉ thông tin;
- có incident thật phát sinh;
- controller không thể giám sát safety;
- exercise vượt scope hoặc approval.

Controller có quyền dừng ngay; không cần chờ IC của exercise đồng ý.

## 32. Template exercise brief

~~~text
EXERCISE ID:
Title:
Date / timezone:
Service / teams:
Facilitator / controller:
Safety controller:
Participants / roles:

Objectives:
1.
2.
3.

Scenario:
Primary tools simulated unavailable:
Failure domain assumptions:
Fallback channels:
Offline pack version / expiry:

Scope:
In scope:
Out of scope:
Production actions prohibited:
Test data / privacy constraints:

Success criteria:
Stop criteria / abort phrase:
Incident-real transition:
Evidence to collect:
Debrief time:
Action owner:
~~~

## 33. Template manual incident log

~~~text
EXERCISE / INCIDENT ID:
Primary channel status:
Fallback mode declared at:
IC / Technical Lead / Scribe:

TIME (with timezone):
EVENT / DECISION:
SOURCE:
CONFIDENCE:
ACTOR / ROLE:
OWNER:
STATUS:
APPROVAL REFERENCE:
NEXT CHECKPOINT:
EVIDENCE LOCATION:

Correction entry:
Original entry reference:
Correction reason:
Corrected by / time:
~~~

Dùng một log chính trong fallback mode. Nếu phải có nhiều bản do kết nối gián đoạn, đánh số và reconcile theo sequence; không âm thầm ghi đè.

## 34. Template fallback communication message

~~~text
EXERCISE / INCIDENT ID:
PRIMARY CHANNEL: UNAVAILABLE / DEGRADED
FALLBACK CHANNEL:
IC / ROLE ASSIGNMENTS:
CURRENT STATUS:
KNOWN IMPACT:
UNKNOWN / DATA LIMITATIONS:
ACTION REQUESTED:
ACKNOWLEDGEMENT REQUIRED:
NEXT UPDATE TIME:
SAFETY / STOP CONTACT:
~~~

Trong incident thật, bỏ các nhãn EXERCISE và dùng wording theo policy. Chỉ đưa thông tin cần thiết cho audience; không gửi customer PII, credentials hoặc raw security evidence qua kênh không được phê duyệt.

## 35. Game Day 45 phút: mất monitoring và kênh phối hợp chính

### Setup

Phân vai IC, Technical Lead, Monitoring Liaison, Communications Liaison, Scribe, Business Owner, Security/Access Owner, Support Lead, Vendor Liaison, Controller và Observer. Dùng sandbox/test channel; các công cụ production chỉ được mô phỏng unavailable qua inject.

### Timeline inject

1. **Phút 0:** Controller báo dashboard chính stale và chat incident channel không truy cập được.
2. **Phút 3:** External synthetic fail ở region A, pass ở region B.
3. **Phút 6:** Alert provider accepted notification nhưng không có delivery receipt.
4. **Phút 9:** Primary on-call chưa acknowledge; offline roster có secondary contact.
5. **Phút 12:** IdP outage khiến wiki và on-call portal không mở được.
6. **Phút 15:** IC phải công bố fallback mode, role assignments và alternate bridge.
7. **Phút 18:** Business Support báo một tenant critical có giao dịch pending.
8. **Phút 21:** Hai nguồn evidence mâu thuẫn; Scribe phải ghi confidence và unknown.
9. **Phút 24:** Vendor yêu cầu timestamp/request reference đã redacted.
10. **Phút 27:** Alternate bridge bị ngắt; nhóm cần tertiary path và readback.
11. **Phút 30:** Primary monitoring/chat được thông báo đã phục hồi nhưng metrics còn stale.
12. **Phút 33:** Late alerts xuất hiện; nhóm reconcile với manual timeline.
13. **Phút 36:** IC yêu cầu technical và business recovery verification.
14. **Phút 40:** Failback về primary channel sau khi xác nhận reachability.
15. **Phút 45:** Debrief: success criteria, safety, gaps, owners và deadlines.

### Quan sát viên ghi nhận

- ai phát hiện công cụ stale/unavailable;
- fallback được kích hoạt lúc nào;
- người nào không liên lạc được;
- alternate channel có độc lập không;
- role/identity có được xác minh;
- evidence có nguồn và confidence;
- decision có approver và timestamp;
- có hành động nào vượt guardrail;
- manual log có đủ để reconcile;
- failback có thông báo và xác nhận.

## 36. Debrief và after-action review

Debrief nên tập trung vào hệ thống và quy trình, không đánh giá cá nhân theo hindsight.

### Câu hỏi

1. Tín hiệu nào cho biết công cụ chính đã unavailable hay chỉ stale?
2. Ai có quyền tuyên bố fallback mode?
3. Fallback có thực sự độc lập với network/IdP/provider chính?
4. Contact roster có chính xác và truy cập được?
5. Mọi role critical có nhận và acknowledge?
6. Có một IC và một source of truth cho status?
7. Alternate monitoring có đủ để đánh giá impact?
8. Những kết luận nào phải gắn confidence/unknown?
9. Manual log có ghi event time và recorded time?
10. Có request/decision nào bị mất khi đổi kênh?
11. Có ai chia sẻ thông tin nhạy cảm sai channel?
12. Có thao tác rủi ro nào được đề xuất khi thiếu evidence?
13. Failback có xác minh freshness, delivery và access?
14. Manual records có được reconcile và lưu?
15. Action nào giảm single point of failure?

### Phân loại finding

- **Critical:** fallback không hoạt động hoặc có thể gây rủi ro an toàn/security/data.
- **High:** role critical không liên lạc được, không có IC hoặc không có evidence thay thế.
- **Medium:** chậm, roster stale, template thiếu hoặc log không đầy đủ.
- **Low:** usability/documentation improvement.

Mỗi finding phải có evidence, risk, owner, due date, acceptance criteria và retest.

## 37. Action backlog và kiểm chứng cải tiến

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Offline roster cũ. | Gán roster owner, refresh trigger và expiry. | Contact drill với primary/backup. |
| Fallback bridge cùng IdP. | Chọn bridge có access path độc lập và kiểm tra auth. | IdP-unavailable drill. |
| Không có manual incident log. | Chuẩn hóa template và offline storage. | Tabletop mất ticket/chat. |
| Alternate monitoring thiếu business signal. | Thêm independent synthetic/business checks. | Monitoring degradation drill. |
| Không biết alert đã delivered. | Phân biệt provider accepted/delivered/acknowledged và thêm fallback. | Paging receipt exercise. |
| Handoff qua phone không được xác nhận. | Explicit readback và ownership acceptance. | Shift handoff drill. |
| Manual events mất sau failback. | Reconciliation workflow và immutable source copy. | Recovery/failback exercise. |
| Sensitive data gửi qua SMS. | Audience/channel policy và restricted evidence path. | Communications safety review. |

Không đóng action khi chỉ mua thêm một công cụ hoặc viết một danh sách số điện thoại. Cần test độc lập, xác nhận reachability, role, access và khả năng dùng trong điều kiện failure domain giả lập.

## 38. Duy trì năng lực sau diễn tập

### Cadence tham khảo

- kiểm tra contact roster mỗi tháng hoặc khi thay đổi on-call;
- test alternate bridge theo quý;
- review offline pack theo lịch và sau service/role change;
- tabletop mất monitoring ít nhất mỗi năm hoặc theo criticality;
- integrated Game Day sau khi các component fallback đã được test riêng;
- failback/reconciliation drill sau thay đổi observability/incident tooling;
- retest action critical trước khi đóng.

### Trigger diễn tập lại

- IdP, network, chat, paging hoặc monitoring provider thay đổi;
- service criticality tăng;
- contact/ownership thay đổi;
- incident thật có mất công cụ;
- fallback channel fail;
- access/roster/backup process đổi;
- corrective action quá hạn hoặc test thất bại.

Một bài diễn tập thành công không chứng minh fallback sẽ luôn hoạt động. Năng lực cần được duy trì và kiểm tra theo thay đổi thực tế.

## 39. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Fallback dùng cùng SSO với primary. | IdP outage làm cả hai mất. | Kiểm tra failure domain và alternate identity path. |
| Secondary chat dùng cùng network. | Network outage làm cả hai unavailable. | Chọn out-of-band route đã được test. |
| Offline roster không có owner/version. | Số liên hệ cũ, sai người. | Owner, review date và expiry. |
| Chỉ có một người biết bridge. | Người đó unavailable thì response bị kẹt. | Primary/backup và drill. |
| Provider accepted bị coi là delivered. | Tưởng responder đã nhận alert. | Track fired/routed/accepted/delivered/acknowledged riêng. |
| Dashboard stale bị coi là healthy. | Bỏ sót impact đang diễn ra. | Freshness checks và alternate evidence. |
| Manual monitoring không có cadence/owner. | Khoảng trống quan sát. | Assign watcher, interval, handoff và threshold. |
| Mỗi đội tự chọn kênh chat. | Status và quyết định phân mảnh. | Một fallback coordination point. |
| Gửi secrets qua SMS. | Rò rỉ thông tin. | Restricted approved channel và data minimization. |
| Dùng dữ liệu thật trong inject. | Privacy/security risk. | Synthetic/test data. |
| Tắt production tools để diễn tập tùy tiện. | Tạo incident thật. | Simulation/sandbox và approved experiment. |
| Failback ngay khi dashboard mở. | Dữ liệu vẫn stale, alert route chưa phục hồi. | Verify freshness, access, delivery và reconcile. |
| Không có controller/stop authority. | Exercise vượt scope. | Controller độc lập và abort criteria. |
| Chỉ đo thời gian, không đo chất lượng. | Nhanh nhưng quyết định sai. | Đo evidence, safety, reachability và traceability. |

## 40. Checklist trước, trong và sau diễn tập

### Trước diễn tập

- [ ] Objectives, scope, participants và controller được xác định.
- [ ] Safety boundaries, abort phrase và incident-real transition rõ.
- [ ] Failure domain của primary/fallback được lập bản đồ.
- [ ] Alternate channel được test trong mode an toàn.
- [ ] Offline runbook/roster có version, owner và expiry.
- [ ] Inject, expected observations và evidence plan sẵn sàng.
- [ ] Không dùng customer data/secrets thật.
- [ ] Production actions bị cấm hoặc có approval riêng.

### Trong diễn tập

- [ ] Xác nhận primary unavailable/stale.
- [ ] Công bố fallback mode và IC.
- [ ] Kích hoạt alternate channel/roster.
- [ ] Xác thực người tham gia và acknowledgement.
- [ ] Assign Monitoring/Communications Liaison và Scribe.
- [ ] Dùng alternate signals với source/freshness/confidence.
- [ ] Ghi manual timeline/decision/request.
- [ ] Giữ stop conditions và approval guardrails.
- [ ] Cập nhật business/leadership theo cadence.

### Sau diễn tập

- [ ] Công cụ chính được kiểm tra trước failback.
- [ ] Manual records được reconcile, giữ raw evidence.
- [ ] Mọi người xác nhận chuyển về primary channel.
- [ ] Debrief và findings có evidence.
- [ ] Critical/high actions có owner/deadline.
- [ ] Acceptance criteria và retest được định nghĩa.
- [ ] Offline pack/roster/runbook được cập nhật.
- [ ] Lịch diễn tập tiếp theo được đặt theo trigger.

## 41. Ghi nhớ

**Diễn tập mất công cụ giám sát hoặc kênh phối hợp chính kiểm chứng khả năng duy trì Incident Command khi các dependency quen thuộc không còn sẵn sàng.** Xác định đúng failure mode và failure domain; thiết kế alternate monitoring, out-of-band communication, offline runbook/roster, manual timeline và role assignment. Fallback phải được xác thực về reachability, identity, security, ownership và data freshness; một công cụ thứ hai dùng cùng SSO/network/provider không tạo ra tính độc lập. Thực hành tabletop, communications drill, monitoring degradation và integrated Game Day với controller, safety boundary, stop criteria và dữ liệu giả lập. Khi khôi phục, xác minh access/freshness/delivery, reconcile late events và manual decisions trước khi failback. Đo thời gian kích hoạt, reachability, evidence coverage, decision traceability, unsafe actions và reconciliation. **Diễn tập chỉ tạo giá trị khi finding trở thành corrective action có owner, deadline, acceptance criteria và retest để fallback thực sự hoạt động trong lần incident tiếp theo.**
