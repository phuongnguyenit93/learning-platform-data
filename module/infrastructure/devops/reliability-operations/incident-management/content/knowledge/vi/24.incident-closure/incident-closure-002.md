# Chốt dòng thời gian và phạm vi tác động đã biết

Khi người dùng đã trở lại sử dụng dịch vụ và đội ứng trực chuẩn bị đóng sự cố, thường vẫn tồn tại những câu hỏi chưa được trả lời nhất quán: **Sự cố thực sự bắt đầu lúc nào?** Cảnh báo xuất hiện trước hay sau phản ánh của khách hàng? Rollback đã chạy lúc 09:12, nhưng đến khi nào request của người dùng mới thật sự phục hồi? Những tenant, vùng, chức năng và giao dịch nào đã chịu ảnh hưởng? Có bao nhiêu công việc bị chậm hoặc còn kết quả chưa rõ?

**Chốt dòng thời gian và phạm vi tác động đã biết** là quá trình xây dựng một bản tường thuật *dựa trên bằng chứng*, có thời điểm, nguồn và độ chắc chắn của từng kết luận; đồng thời định lượng hoặc mô tả những đối tượng đã chịu tác động với **mẫu số và giới hạn đo lường rõ ràng**. Đây không phải việc sửa lại nhật ký để câu chuyện trông gọn hơn. Một bản chốt tốt giữ nguyên điều đã biết, đánh dấu điều chỉ mới ước tính và chuyển giao những ngoại lệ chưa giải quyết.

Trong chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng này nối quá trình phát hiện, phân cấp ảnh hưởng, tổ chức *Incident Command*, điều tra, giảm thiểu và xác nhận khôi phục với thông báo cuối, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bản timeline và impact scope giúp cùng một sự cố có **một bộ dữ kiện có thể đối chiếu**, thay vì mỗi nhóm tự nhớ một phiên bản khác nhau.

**Mục tiêu học tập**

1. Phân biệt các mốc **bắt đầu tác động, phát hiện, tuyên bố sự cố, giảm thiểu, phục hồi, đóng sự cố** và thời gian thực thi thao tác.
2. Tổng hợp sự kiện từ monitoring, logs, traces, audit/change record, ticket, thông tin khách hàng và đối soát dữ liệu mà không biến giả thuyết thành sự thật.
3. Gắn thời gian, múi giờ, độ chính xác, nguồn và mức tin cậy cho từng mốc; nhận diện clock skew, event-time và ingestion-time.
4. Xác định phạm vi ảnh hưởng theo hành trình người dùng, API, tenant, region, client, khoảng thời gian và tác động dữ liệu.
5. Định lượng kết quả nghiệp vụ, từ chối, chậm, pending, mất/trùng; tránh đếm lặp do retry hoặc loại bỏ mẫu gây kết luận sai.
6. Chốt snapshot tại closure, có quyền phê duyệt, lưu những điểm chưa rõ và cơ chế cập nhật khi xuất hiện bằng chứng muộn.

## 1. “Chốt” nghĩa là gì — và không có nghĩa là gì?

**Chốt timeline** là xác nhận một phiên bản hồ sơ mà đội ứng trực đủ căn cứ sử dụng để công bố trạng thái, báo cáo tác động và bàn giao sang phân tích sau sự cố. Bản chốt tối thiểu có:

- Các mốc được định nghĩa nhất quán và sắp xếp theo thời gian đã chuẩn hóa.
- Mô tả **điều đã quan sát** tách biệt với **giả thuyết nguyên nhân** và **quyết định của đội**.
- Nguồn bằng chứng, phạm vi áp dụng, độ chính xác và người chịu trách nhiệm xác nhận.
- Ước lượng tác động người dùng/dịch vụ cùng phương pháp tính và giới hạn dữ liệu.
- Những điểm chưa rõ, hậu quả có thể đến muộn, owner và mốc kiểm tra tiếp.
- Dấu phiên bản, thời điểm chốt, người phê duyệt và cách bổ sung/cải chính về sau.

**Không** có nghĩa mọi sự kiện đã được tìm ra, root cause đã được chứng minh hoặc mọi ảnh hưởng ngoài hệ thống đều có con số tuyệt đối. Nếu sau closure phát hiện thêm giao dịch bị ảnh hưởng, hồ sơ nên được **cập nhật có kiểm soát và giữ lịch sử phiên bản**, chứ không âm thầm sửa bản cũ để tạo cảm giác lần đầu đã biết đầy đủ.

### Ba lớp thông tin không được trộn lẫn

| Lớp | Ví dụ | Cách ghi |
|---|---|---|
| **Sự kiện quan sát được** | “09:06 UTC, alert checkout-success-rate chuyển trạng thái firing.” | Timestamp, nguồn, metric/rule, phạm vi |
| **Giả thuyết hoặc diễn giải** | “Có thể lỗi phát sinh từ bản deploy v2 lúc 09:00.” | Gắn nhãn *giả thuyết*, bằng chứng ủng hộ/phản bác và mức tin cậy |
| **Quyết định và hành động** | “09:12 UTC, IC phê duyệt rollback; 09:13 controller nhận lệnh.” | Người duyệt, người thao tác, thay đổi trước–sau, kết quả kiểm chứng |

Một câu “deploy làm checkout lỗi lúc 09:00” có thể sai về cả **quan hệ nhân quả** lẫn **mốc tác động** nếu bản deploy lúc 09:00 nhưng lỗi đầu tiên được quan sát lúc 09:03 và vẫn còn giả thuyết khác. Hãy giữ các sự kiện tách rời cho đến khi có bằng chứng liên kết.

## 2. Bộ mốc thời gian cần định nghĩa nhất quán

Các tổ chức có thể dùng các tên trạng thái khác nhau. Trước khi tính các chỉ số thời gian, Incident Commander (IC) nên xác nhận **định nghĩa chính thức** trong quy trình hiện hành. Bảng dưới là bộ mốc tham khảo.

| Mốc | Định nghĩa làm việc | Bằng chứng thường dùng | Không nên nhầm với |
|---|---|---|---|
| **Tác động bắt đầu (impact onset)** | Thời điểm sớm nhất có bằng chứng đáng tin rằng người dùng/dữ liệu bắt đầu chịu tác động trong phạm vi xác định | Request thất bại, SLI nghiệp vụ, ticket có đối chiếu, giao dịch bất thường | Thời điểm deploy hoặc lỗi nội bộ bắt đầu |
| **Phát hiện (detection)** | Lúc đội/hệ thống có tín hiệu về tác động cần chú ý | Alert firing, báo cáo khách hàng, on-call ghi nhận | Lúc alert được cấu hình hoặc metric được ghi muộn |
| **Xác nhận/phân cấp (triage/declare)** | Lúc đội xác minh và tuyên bố incident theo quy trình | Incident record, phân cấp SEV, chat/audit | Lúc đầu tiên có lỗi |
| **Điều phối bắt đầu** | Incident Command hoạt động, phân vai và thống nhất mục tiêu | IC log, kênh ứng cứu, chỉ định vai trò | Detection nếu lúc ấy chưa có điều phối |
| **Bắt đầu hành động giảm thiểu** | Lệnh/đề xuất được thực thi | Change ticket, flag revision, deploy/audit | Lúc thay đổi thực sự có hiệu lực |
| **Hành động có hiệu lực** | Routing, feature, worker hoặc traffic thật sự đổi | Telemetry traffic, config propagation, replica serving | API quản trị trả thành công |
| **Tác động được giảm (mitigated)** | Có bằng chứng mức thiệt hại đã được kiểm soát xuống trạng thái chấp nhận tạm | SLI người dùng, giảm lỗi, dữ liệu an toàn, guardrail | Hệ thống đã khôi phục đầy đủ |
| **Luồng chính phục hồi** | Hành trình trọng yếu hoạt động đúng và ổn định trong cửa sổ thích hợp | Valid completions, p95/p99, đối soát, tải downstream | Không còn bất kỳ job/tính năng phụ nào bị ảnh hưởng |
| **Phục hồi đầy đủ** | Chức năng/tác động còn tồn đã về mức phục vụ được xác định | Hết suy giảm, backlog và dữ liệu đã xử lý theo policy | Đã hoàn tất mọi cải tiến lâu dài |
| **Đóng sự cố (closure)** | Người có thẩm quyền chốt hồ sơ, rủi ro còn tồn và trách nhiệm đã chuyển giao | Closure decision, biên bản, status update | Impact end hoặc root-cause fix time |

**Một mốc có thể chưa biết chính xác.** Khi không thể tìm ra thời điểm bắt đầu tác động, ghi khoảng giá trị, chẳng hạn “từ 09:02 đến 09:04 UTC, ước tính theo bucket giám sát 1 phút”, không tự điền 09:02:00 như một sự kiện đã xác nhận ở độ chính xác giây.

### 2.1. Thời điểm phát hành không tự động là thời điểm xảy ra sự cố

Một release có thể hoàn tất trước khi traffic đến tính năng lỗi, hoặc lỗi chỉ xuất hiện với một loại payload hiếm. Ngược lại, sự cố có thể đã bắt đầu trước deploy vì dependency đang xuống cấp. Ghi riêng:

- Thời điểm deploy/feature flag thay đổi.
- Thời điểm request có hành vi lỗi đầu tiên được quan sát.
- Thời điểm SLI vượt ngưỡng có ý nghĩa.
- Thời điểm đội nhận được tín hiệu và tuyên bố incident.
- Mốc kiểm chứng cuối cùng xác nhận tác động kết thúc trong phạm vi đó.

Trong postmortem, chuỗi này là đầu vào để điều tra; không dùng thứ tự thời gian một mình để khẳng định quan hệ nhân quả.

### 2.2. Thời điểm rollback không bằng thời điểm phục hồi

Controller có thể nhận lệnh rollback lúc 09:12, pod mới sẵn sàng lúc 09:15, request mới chuyển sang revision khỏe lúc 09:18 nhưng WebSocket/session cũ vẫn tồn tại đến 09:22. Nếu checkout chỉ đạt ngưỡng nghiệp vụ và dữ liệu an toàn từ 09:24, hãy ghi **cả những mốc đó**, thay vì báo “resolved 09:12” vì lệnh rollback đã chạy thành công.

### 2.3. Các công thức thời lượng phải kèm định nghĩa

Ví dụ trong một hệ thống định nghĩa:

\[
T_{\mathrm{detect}} = t_{\mathrm{detect}} - t_{\mathrm{impact\ onset}},
\]
\[
T_{\mathrm{restore}} = t_{\mathrm{core\ recovered}} - t_{\mathrm{impact\ onset}}.
\]

Nếu outage tác động bắt đầu 09:03, phát hiện 09:06, luồng chính phục hồi 09:24 thì độ trễ phát hiện là 3 phút và thời gian tác động tới khi phục hồi luồng chính là 21 phút, **theo định nghĩa minh họa**. Các tổ chức có thể đặt tên MTTD, MTTR, TTR theo các điểm bắt đầu/kết thúc khác nhau; báo cáo phải nêu định nghĩa và không dùng tùy tiện những chữ viết tắt ấy như thể luôn thống nhất.

## 3. Chuẩn hóa thời gian: UTC, timezone, clock skew và ingestion delay

### 3.1. Dùng timestamp có timezone rõ ràng

Ưu tiên định dạng ISO 8601 có offset, chẳng hạn `2026-11-20T09:06:00Z` hoặc `2026-11-20T16:06:00+07:00`. Hai giá trị đó chỉ cùng một thời điểm tuyệt đối trong ví dụ. Khi chốt một timeline xuyên vùng, nên dùng **một mốc chuẩn** (thường UTC) và có thể hiển thị giờ địa phương trong thông báo cho người dùng.

Không viết đơn thuần “09:06” nếu có nhiều vùng hoặc ca trực. Không trộn giờ máy local với giờ Slack, job scheduler và cloud console mà chưa kiểm tra timezone/daylight-saving. **Thứ tự sự kiện có thể đảo ngược giả tạo** nếu nguồn ghi dùng offset khác nhau.

### 3.2. Phân biệt các loại timestamp

| Loại | Nghĩa | Rủi ro khi coi là thời điểm phát sinh |
|---|---|---|
| **Event time** | Lúc sự kiện thực tế phát sinh tại nguồn | Đồng hồ nguồn sai, timestamp bị gắn ở điểm không mong muốn |
| **Ingestion/received time** | Lúc collector/broker nhận được event | Log/telemetry bị buffer, queue, batch hoặc network delay |
| **Observed time** | Lúc người/công cụ quan sát và ghi lại | Có thể muộn hơn sự kiện, thiếu chính xác do phản hồi con người |
| **Decision time** | Lúc IC chốt phương án | Không bằng lúc thao tác được áp dụng |
| **Applied/effective time** | Lúc cấu hình/hành vi thực thay đổi | Có thể khác nhau giữa instance/region/client |
| **Recorded/edited time** | Lúc ai đó cập nhật incident record | Không phải thời điểm tác động thực sự |

Ví dụ logs được gửi lên collector trễ 4 phút sẽ làm mốc “first log received” đến sau tác động. Nếu cần suy onset từ log, dùng **event timestamp** khi nguồn đáng tin, xem event ID/trace và gắn khoảng bất định khi không thể đo chính xác.

### 3.3. Xử lý clock skew và dữ liệu thiếu

Ở hệ thống đa vùng, máy khách và một số service có thể lệch đồng hồ. Khi trace hiển thị response tới trước request hoặc một webhook mang timestamp không phù hợp, không vội chỉnh thứ tự theo trực giác. Hãy:

1. So sánh đồng hồ nguồn với hệ thống time synchronization hoặc các mốc từ log đáng tin.
2. Dùng quan hệ nhân quả từ request ID/trace, queue offset, event sequence, change revision nếu timestamp không đủ chính xác.
3. Ghi **độ chính xác ước tính** và phạm vi sai số, chẳng hạn ±30 giây, khi có căn cứ.
4. Dùng **khoảng thời gian** khi chỉ biết sự kiện diễn ra giữa hai lần đo.
5. Không ngụy tạo độ chính xác giây từ bucket metric 5 phút hoặc timestamp do người dùng nhớ lại.

**Mục tiêu là thứ tự đáng tin và hạn chế sai lệch**, không phải ép mọi nguồn tạo thành một chuỗi giây tuyệt đối hoàn hảo.

## 4. Thu thập bằng chứng mà không làm lẫn quan sát với diễn giải

Nguồn dữ liệu của incident thường không đầy đủ, không có cùng độ trễ và không có cùng phạm vi.

| Nguồn | Thích hợp để xác nhận | Giới hạn cần ghi |
|---|---|---|
| **SLI/metrics ở edge** | Thời gian và tỷ lệ request đến, admitted/rejected, lỗi theo route/region | Có thể không thấy người dùng không kết nối được tới edge |
| **Application logs** | Hành vi API, lỗi ứng dụng, operation ID, trạng thái xử lý | Sampling, dropped logs, clock skew, thiếu client-side failures |
| **Distributed traces** | Chuỗi lời gọi, hop chậm, retry, mốc cụ thể | Không bao phủ mọi request; sampling có thể lệch |
| **Deployment/config audit** | Ai thay cờ/route/revision, controller nhận lúc nào | Chấp nhận lệnh không chứng minh traffic đã đổi |
| **Queue/broker** | Enqueue/dequeue, offsets, ACK, DLQ, oldest age | Queue depth giảm không nhất thiết là xử lý thành công |
| **Database và reconciliation** | Transaction state, replication lag, writer ownership, duplicate/missing | Đối soát có thể trễ, cần quyền truy cập bảo mật |
| **Vendor status/webhook** | Giao dịch với cổng ngoài, sự kiện callback, quota | Thời điểm event và delivery có thể cách nhau |
| **Support tickets/status page** | Trải nghiệm người dùng, vùng/tenant bị báo lỗi, thông điệp đã gửi | Mẫu tự chọn, phản ánh đến muộn hoặc thiếu chi tiết |
| **Incident chat/voice notes** | Mốc quyết định, giả thuyết, người trực quan sát | Ghi nhớ thủ công có thể thiếu/mơ hồ; không chứng minh trạng thái máy |

### 4.1. Dùng bảng chứng cứ có thể truy vết

Mỗi mốc nên có **sự kiện, thời điểm/độ chính xác, nguồn, trạng thái chứng cứ, phạm vi và người xác minh**. Ví dụ:

| ID | Thời gian UTC | Mô tả | Bằng chứng | Mức chắc chắn |
|---|---|---|---|---|
| E01 | 09:00:20 | Rollout revision v2 đạt trạng thái deploy completed | Deployment audit, revision | Cao cho việc deploy; chưa đủ cho tác động |
| E02 | 09:02–09:04 | Checkout errors bắt đầu tăng trong region A | Edge metrics bucket 1 phút, traces chọn mẫu | Ước tính khoảng; không biết giây chính xác |
| E03 | 09:06:10 | Alert checkout-success-rate firing | Alert log | Cao cho detection tại hệ thống cảnh báo |
| E04 | 09:09:00 | IC tuyên bố SEV theo policy | Incident channel/record | Cao |
| E05 | 09:12:30 | IC duyệt rollback và thực hiện thay đổi | Change audit | Cao cho thao tác |
| E06 | 09:18–09:19 | Request mới rời revision v2 | Routing telemetry và traces | Cao trong phạm vi request mới |
| E07 | 09:24–09:26 | Checkout valid completion đạt ngưỡng phục hồi | SLI theo vùng, kiểm tra nghiệp vụ | Phụ thuộc cửa sổ và phương pháp |

Các giá trị chỉ minh họa cách trình bày. **Không tự suy rằng E01 gây E02** nếu chưa có bằng chứng phân biệt các giả thuyết.

### 4.2. Ghi mức tin cậy có căn cứ

Tránh nhãn “cao” theo cảm giác. Một cách đơn giản:

- **Đã xác nhận:** timestamp và nội dung có nguồn trực tiếp đáng tin hoặc nhiều nguồn độc lập phù hợp.
- **Ước tính:** suy từ metric theo bucket, suy từ hai mốc trước/sau hoặc dữ liệu sampling; phải có khoảng sai số/phạm vi.
- **Chưa rõ:** chưa có nguồn đủ tin cậy, dữ liệu mâu thuẫn hoặc còn phụ thuộc đối soát đến muộn.
- **Giả thuyết:** diễn giải nhân quả chưa được kiểm chứng; không tính là sự kiện chắc chắn.

Định nghĩa cụ thể có thể khác nhau giữa các tổ chức. Quan trọng là **tách certainty của timestamp khỏi certainty của nguyên nhân**: mốc deploy có thể chắc chắn nhưng quan hệ deploy → outage còn chưa chắc.

## 5. Dựng timeline thống nhất từ nhiều nguồn

Một quy trình khả thi khi chuẩn bị closure:

1. **Khóa phạm vi sự cố:** dịch vụ, hành trình, region/tenant, khoảng thời gian tìm kiếm ban đầu và loại dữ liệu cần kiểm tra.
2. **Tạo danh sách mốc ứng cứu:** detection, declare/SEV, change, mitigation, recovery, handoff từ incident record.
3. **Bổ sung mốc tác động:** từ SLI, request/transaction logs, báo cáo khách hàng và đối soát; truy ngược trước cảnh báo để tìm onset.
4. **Chuẩn hóa thời gian:** về cùng timezone/định dạng; phân biệt event-time, ingestion-time, observed-time.
5. **Gắn evidence ID/links:** không chỉ chép lời tường thuật; lưu truy vấn, khoảng thời gian và nguồn.
6. **Giải quyết xung đột:** ưu tiên mốc từ nguồn phù hợp với câu hỏi; ghi giới hạn thay vì xóa chứng cứ mâu thuẫn.
7. **Đánh dấu pha và độ chắc chắn:** impact onset, escalation, mitigation applied/effective, recovered, closure.
8. **Cho owner liên quan xác nhận:** ứng dụng, SRE, dữ liệu, hỗ trợ khách hàng, IC theo mức độ sự cố.
9. **Chốt phiên bản và phần chưa rõ:** đóng snapshot với owner của các việc phải kiểm tra sau.

### Quy trình tổng quát

```mermaid
flowchart TD
    A["Tập hợp logs, metrics, audit, tickets, incident notes"] --> B["Chuẩn hóa timezone và loại timestamp"]
    B --> C["Tách FACT / HYPOTHESIS / DECISION"]
    C --> D["Gắn nguồn, mức chắc chắn và khoảng thời gian"]
    D --> E["Dựng timeline onset → detect → declare → mitigate → recover → close"]
    E --> F["Xác minh tác động theo user journey, region, tenant và dữ liệu"]
    F --> G{"Nguồn mâu thuẫn hoặc phạm vi chưa rõ?"}
    G -->|Có| H["Giữ khoảng bất định, giao owner tìm chứng cứ, không suy đoán"]
    H --> I["IC/owner review và ghi ngoại lệ"]
    G -->|Không| I
    I --> J["Chốt phiên bản tại closure với provenance"]
    J --> K["Bổ sung có kiểm soát khi có bằng chứng muộn"]
```

### Tình huống có hai nguồn chỉ giờ khác nhau

Ví dụ audit deploy ghi 09:11:50 UTC nhưng chat có câu “đã rollback” lúc 09:11. Có thể người chat thông báo **ý định hoặc bắt đầu thao tác**, còn audit đánh dấu **kết thúc**, không nhất thiết một nguồn sai. Tách các loại sự kiện:

- Quyết định rollback: chat/incident log 09:11.
- Lệnh gửi: tool audit 09:11:30.
- Controller ghi nhận: audit 09:11:50.
- Request mới thực sự sang revision cũ: routing metrics 09:13–09:14.

Chỉ cần timeline đủ để giải thích quyết định và tác động, không cần ép bốn thời điểm này thành một giá trị.

## 6. Xác định phạm vi tác động: “ai, cái gì, ở đâu, khi nào?”

Một câu “có 5xx tăng 20 phút” không cho biết khách hàng nào đã không hoàn thành công việc. **Phạm vi tác động** (*blast radius/impact scope*) nên mô tả được ít nhất:

| Chiều | Cần làm rõ | Ví dụ |
|---|---|---|
| **Dịch vụ/chức năng** | Thành phần và hành trình người dùng bị hỏng/giảm chất lượng | Checkout, xem trạng thái đơn, tạo báo cáo |
| **Loại tác động** | Lỗi hoàn toàn, chậm, dữ liệu cũ, từ chối có chủ đích, pending, sai kết quả | 503, timeout, đơn chờ, điểm thưởng trễ |
| **Địa lý/hạ tầng** | Region, AZ, cluster, route, revision có tác động | Region A, một AZ, canary v2 |
| **Khách hàng** | Tenant, phân khúc, loại client, phiên bản ứng dụng, tài khoản nếu được phép đo | Một nhóm tenant, ứng dụng mobile phiên bản cũ |
| **Khoảng thời gian** | Bắt đầu/kết thúc tác động của **từng chức năng/nhóm** | Checkout lỗi 21 phút; báo cáo chậm 45 phút |
| **Mức độ** | Số hoặc tỷ lệ thao tác thật bị ảnh hưởng | X giao dịch thất bại, Y pending, tỉ lệ theo yêu cầu gốc |
| **Dữ liệu** | Giao dịch trùng/thiếu/chưa rõ, lag, tính mới dữ liệu | 12 payment statuses chờ đối soát |
| **Phụ thuộc/lan truyền** | Dịch vụ ngoài, queue, hạ nguồn hoặc vùng nhận failover | Writer DB, reporting worker, region B |
| **Tình trạng sau khôi phục** | Workaround, backlog, khách hàng còn được hỗ trợ | Feature flag OFF, queue chưa drain xong |

### 6.1. “Được triển khai ở region A” không có nghĩa “mọi người ở A bị ảnh hưởng”

Một lỗi chỉ xuất hiện với checkout v2 ở một subset request sẽ có phạm vi nhỏ hơn tổng lưu lượng region A. Ngược lại, một database writer chung có thể khiến cả region B gặp lỗi mặc dù chỉ một canary app ở A được thay đổi. Đánh giá **đường phụ thuộc thực và phân phối traffic**, không chỉ vị trí resource gây lỗi.

### 6.2. Phạm vi trực tiếp và gián tiếp

- **Trực tiếp:** request checkout thất bại, timeout, bị từ chối hoặc trả kết quả sai trong khoảng sự cố.
- **Gián tiếp:** report job bị dồn, hỗ trợ khách hàng phải xử lý, cache mất dữ liệu mới, thông báo chậm.
- **Đến muộn:** webhook xác nhận thanh toán, queue message hết hạn, callback tới sau khi luồng chính đã phục hồi.

Các nhóm có thể **chồng lấn**. Một khách hàng vừa bị timeout checkout vừa bị chậm điểm thưởng không nên tự động được tính là hai khách hàng duy nhất; có thể báo theo **số lần gặp tác động** và **số khách hàng duy nhất** riêng, nếu có định danh hợp lệ.

### 6.3. Phạm vi “đã biết” có giới hạn

Đôi khi không đủ telemetry để xác định người dùng không tới được ingress hoặc một client đã tự bỏ cuộc. Khi đó, một báo cáo trung thực nên viết:

> “Đã xác nhận ảnh hưởng với 510 operation có kết quả thất bại trong nhóm 2.400 operation được edge ghi nhận và khử trùng lặp. Số thao tác không tới được edge chưa đo được; đang kiểm tra bổ sung với telemetry phía client và báo cáo hỗ trợ.”

Không chuyển “510 thất bại được ghi nhận” thành “chính xác 510 người dùng bị ảnh hưởng” nếu một người có nhiều thao tác hoặc còn request không quan sát được.

## 7. Chọn mẫu số và đơn vị đo tác động phù hợp

### 7.1. Những đơn vị đo không thể thay thế cho nhau

| Đơn vị | Ý nghĩa | Sai lầm khi diễn giải |
|---|---|---|
| **HTTP request** | Một lời gọi ở một tầng | Retry tạo nhiều request cho một hành động người dùng |
| **Logical operation** | Một thao tác nghiệp vụ có ID hoặc khóa định danh | Không phải mọi người dùng chỉ thực hiện một operation |
| **User/tenant duy nhất** | Số định danh có ít nhất một tác động được xác minh | Phải xử lý bảo mật, định danh thiếu, nhiều thiết bị/tài khoản |
| **Session** | Một phiên sử dụng hoặc kết nối | Session có thể chứa nhiều hành trình hoặc kéo dài sau incident |
| **Transaction** | Giao dịch kinh doanh, thường có kết quả cuối | Pending, committed rồi callback muộn cần đối soát |
| **Message/job** | Công việc bất đồng bộ đã nhận/xử lý | Queue depth giảm không đồng nghĩa job hoàn tất |
| **User-minute / affected-minute** | Thước đo tổng hợp thời lượng chịu tác động nếu có dữ liệu phù hợp | Dễ ước tính sai khi người dùng không hoạt động liên tục |

Tùy mục tiêu, có thể báo **tỷ lệ yêu cầu bị lỗi**, **số logical operations chưa hoàn tất** và **số tenant xác nhận bị ảnh hưởng** cùng lúc. Nhưng phải nêu **đơn vị, nguồn và vùng thời gian** của mỗi chỉ số.

### 7.2. Phân loại kết quả nghiệp vụ để không đếm trùng

Tại một thời điểm chốt cụ thể, mỗi operation gốc nên thuộc một trạng thái theo hợp đồng nghiệp vụ:

1. **Completed correctly:** tác dụng nghiệp vụ xác nhận hoàn tất và đúng.
2. **Failed definitively:** thất bại cuối cùng được xác nhận.
3. **Pending/unknown:** đã nhận/gửi nhưng chưa có kết quả cuối đáng tin.
4. **Rejected/not admitted:** bị từ chối trước khi hệ thống nhận nghĩa vụ xử lý.
5. **Indeterminate/unobserved:** không đủ telemetry để xếp vào các nhóm trên.

Các trạng thái có thể **chuyển theo thời gian**. Một payment pending lúc 09:24 có thể trở thành completed vào 09:40 nhờ callback; báo cáo phải gắn **thời điểm snapshot**. Không cộng pending vào failed rồi sau đó lại cộng completed như hai giao dịch khác nhau.

### 7.3. Ví dụ tính với dữ liệu minh họa

Giả sử trong một khoảng sự cố, edge và nghiệp vụ xác định **2.400 logical checkout operations duy nhất** theo khóa đã kiểm tra. Tại snapshot 09:24 UTC:

| Kết quả | Số operation |
|---|---:|
| Hoàn tất hợp lệ | 1.590 |
| Thất bại cuối cùng | 510 |
| Pending/chưa rõ | 300 |
| **Tổng được quan sát và phân loại** | **2.400** |

Khi ấy tỷ lệ hoàn tất hợp lệ **trong tập được quan sát** là \(1.590/2.400=66{,}25\%\); thất bại cuối cùng là \(510/2.400=21{,}25\%\); chưa rõ là \(300/2.400=12{,}5\%\). **Không** gọi 33,75% còn lại là “thất bại vĩnh viễn”, vì 300 operation vẫn pending. Các con số cũng **không** thể hiện người dùng không kết nối được tới edge nếu nguồn không quan sát họ.

Đến snapshot 10:05 UTC, giả sử đã đối soát tất cả 300 pending: 280 hoàn tất đúng, 20 thất bại cuối. Nếu không có operation mới trong tập gốc, số cuối là:

| Kết quả sau đối soát | Số operation |
|---|---:|
| Hoàn tất hợp lệ | 1.870 |
| Thất bại cuối cùng | 530 |
| Pending còn lại | 0 |
| **Tổng cùng tập gốc** | **2.400** |

Số tác động **không biến mất** khi một operation được hoàn tất muộn: người dùng vẫn có thể đã trải qua khoảng chờ vượt cam kết, cần được ghi nhận là **delayed completion** nếu dữ liệu cho phép. Bản chốt nên lưu **snapshot tại phục hồi** và **kết quả đối soát**, không ghi đè snapshot cũ như thể đã biết ngay từ đầu.

### 7.4. Công thức tỷ lệ và diện tích tác động

Với một cohort và thời gian xác định:

\[
\text{Valid completion rate} =
\frac{\text{số logical operations hoàn tất đúng}}{\text{số logical operations gốc được quan sát}}.
\]

Nếu chỉ có số request từ gateway, cần nêu đó là **request success rate**, không tự gọi là user success rate. Nếu có tải theo khoảng \(i\), có thể ước tính số operation chịu tác động bằng tổng số phần tử được xác nhận lỗi trong các bucket, nhưng phải **khử trùng lặp retry** và dùng cửa sổ phù hợp.

Khi muốn đo “thời lượng ảnh hưởng”, cần nói rõ một người hoặc operation bị tính **từ lúc nào đến lúc nào**; không được lấy tổng 5xx trong từng phút rồi gọi đó là số khách hàng duy nhất. Những phép đo tổng hợp như affected-user-minutes chỉ có ích khi đã định nghĩa chính xác cohort, trạng thái ảnh hưởng và phương pháp xấp xỉ.

## 8. Xác định thời điểm bắt đầu và kết thúc tác động theo từng nhóm

Một sự cố không nhất thiết có một khoảng tác động duy nhất.

### Ví dụ hai nhóm phục hồi khác thời điểm

| Nhóm/hành trình | Bắt đầu ảnh hưởng | Kết thúc tác động chính | Phần còn tồn |
|---|---|---|---|
| Checkout request mới tại region A | Ước tính 09:03 UTC | 09:24 UTC sau khi valid completions ổn định | Một số operation cũ còn pending đối soát |
| Client giữ session/revision cũ | 09:03 UTC với nhóm kết nối đang hoạt động | 09:28 UTC khi reconnect/drain được xác nhận | Một nhóm client không có telemetry trực tiếp |
| Pipeline điểm thưởng | 09:12 UTC từ lúc giảm concurrency | 10:05 UTC hoặc muộn hơn theo tiến độ queue | Báo cáo rõ backlog và deadline |
| Support liên quan thanh toán | Khi có người dùng bắt đầu liên hệ | Theo đóng ticket/đối soát từng case | Không nên coi thời điểm API khỏe là kết thúc mọi hỗ trợ |

**Chốt một mốc “core recovered” vẫn hợp lý** nếu luồng chính đạt tiêu chí, nhưng báo cáo cần phân biệt hậu quả đến muộn. Đừng kéo dài khoảng lỗi checkout đến lúc tất cả công việc phân tích nền xong nếu hai loại tác động có cam kết và định nghĩa khác nhau; cũng đừng xóa phần backlog khỏi impact scope.

### Xác định onset khi không có request đầu tiên

Nếu SLI bucket 09:00–09:05 có lỗi, nhưng không biết request nào thất bại đầu tiên, ghi **onset nằm trong bucket đó** và dùng traces/log đáng tin để thu hẹp nếu có. Nếu một ticket khách hàng lúc 09:01 nói giao dịch đã lỗi từ 08:55, xem đây là dấu hiệu cần kiểm tra, không tự biến 08:55 thành onset đã xác nhận nếu không có log/trạng thái hỗ trợ.

## 9. Xây dựng bảng phạm vi tác động thay vì một con số tổng mơ hồ

Đối với hệ thống đa vùng/đa tenant, một bảng phạm vi thường hữu dụng hơn câu “khoảng 20% khách hàng bị ảnh hưởng”.

| Segment | Tác động được xác minh | Khoảng thời gian | Nguồn bằng chứng | Điều chưa biết |
|---|---|---|---|---|
| Region A / checkout v2 | Tăng timeout và thất bại operation | 09:03–09:24 UTC (onset ước tính) | Edge, traces, operation ledger | Yêu cầu không tới edge |
| Region A / session cũ | Request có thể vẫn tới revision lỗi sau rollback | Đến 09:28 UTC | LB connection metrics, client reconnect logs | Một số client không gửi telemetry |
| Region B / checkout | Không thấy lỗi tăng trong mẫu đã đo; nhận thêm tải từ failover nếu có | Theo cửa sổ quan sát được ghi | Region dashboard, DB capacity | Độ bao phủ của synthetic/client |
| Reporting/loyalty jobs | Xử lý chậm do giảm concurrency | 09:12–mốc resume được xác minh | Queue, scheduler, DLQ, job records | Kết quả muộn đang đối soát |
| Payment callbacks | Một số operation còn trạng thái pending | Đến khi reconcile | Ledger, vendor status, webhook | Trạng thái chưa nhận callback nếu có |

Lưu ý: **“không thấy lỗi tăng” chỉ áp dụng trong phạm vi giám sát đã nêu**, không có nghĩa đã chứng minh không người dùng nào ở region B bị ảnh hưởng. Khi số lượng tenant cụ thể được công bố, cần xác minh định nghĩa “tenant bị tác động”: ít nhất một operation lỗi, tỷ lệ lỗi vượt ngưỡng hay suy giảm tính năng?

### Tác động tập trung và trung bình toàn hệ thống

Một tỷ lệ lỗi toàn hệ thống 1% có thể là 100% lỗi ở một tenant chiếm 1% lưu lượng. Nếu chỉ ghi tổng 1%, bản chốt che khuất trải nghiệm của tenant ấy. Hãy:

- Chia theo **cohort có cơ sở**: tenant/region/phiên bản/operation.
- Báo cả **tỷ lệ** lẫn **mẫu số**, đặc biệt với nhóm ít traffic.
- Tránh công bố dữ liệu nhận diện khách hàng trái quyền; dùng nhóm/tổng hợp và liên kết hệ thống có phân quyền.
- Nêu rõ cách xử lý operation của tenant chạy qua nhiều vùng hoặc retry sang đích khác để tránh đếm hai lần.

## 10. Đối chiếu phạm vi với báo cáo người dùng và tác động ngoài HTTP

Người dùng không phải lúc nào cũng phát ra HTTP request được ghi ở nơi đội ứng trực đang quan sát. Có thể xảy ra:

1. DNS lỗi khiến client không tới ingress.
2. Mobile app mất mạng, báo lỗi ở thiết bị hoặc bị retry SDK che mất.
3. Browser chờ lâu rồi người dùng bỏ cuộc trước khi tạo operation ID.
4. Webhook của nhà cung cấp đến sau cửa sổ sự cố.
5. Batch hoặc queue được tiếp nhận trước outage nhưng tác dụng nghiệp vụ xảy ra sau.
6. Hệ thống hỗ trợ ghi nhận lỗi mà backend không có log do sampling/missing telemetry.

Vì vậy, báo cáo phạm vi nên có **hai mức**:

- **Đã xác nhận bằng dữ liệu trực tiếp:** hành vi có record đủ để đếm và định danh một cách an toàn.
- **Nghi ngờ hoặc chưa đo được:** phản ánh có căn cứ nhưng không đủ dữ liệu để tính số chính xác.

Nếu phải ngoại suy từ sampling, trình bày phương pháp, tỷ lệ sample, giả định và khoảng ước lượng, không trình bày như số đã đếm đầy đủ. Đặc biệt tránh ước lượng doanh thu thất thoát chỉ từ một tỷ lệ HTTP lỗi nếu không có baseline chuyển đổi, giá trị đơn và dữ liệu nghiệp vụ phù hợp.

## 11. Tình huống xuyên suốt: chốt timeline cho lỗi checkout

**Bối cảnh hoàn toàn minh họa:** Ngày 20/11/2026, nền tảng bán hàng phát hành revision `checkout-v2` ở region A. Bản mới có đường gọi đồng bộ đến dịch vụ gợi ý trong bước checkout, một dependency chậm khiến request giữ connection lâu và tạo thêm retry. Đội ứng trực rollback, theo dõi luồng chính, đối soát giao dịch và chuẩn bị closure.

Tất cả thời gian dưới đây viết theo **UTC**, các số liệu chỉ minh họa phương pháp làm hồ sơ, không phải dữ liệu production hay ngưỡng SEV mặc định.

### 11.1. Timeline quan sát và quyết định

| Thời gian UTC | Sự kiện | Loại | Nguồn/độ chắc chắn |
|---|---|---|---|
| 09:00:20 | Revision v2 được rollout controller đánh dấu hoàn tất | Quan sát kỹ thuật | Deployment audit; xác nhận |
| 09:02–09:04 | Checkout failures ở region A bắt đầu tăng, onset ước tính quanh 09:03 | Tác động, khoảng thời gian | Edge bucket + traces; ước tính |
| 09:06:10 | Cảnh báo tỷ lệ hoàn tất checkout kích hoạt | Detection | Alert history; xác nhận |
| 09:09:00 | On-call xác minh, IC tuyên bố incident và SEV theo policy | Quyết định | Incident record; xác nhận |
| 09:10:30 | Trace chỉ ra nhiều checkout chờ đường Recommendation | Bằng chứng chẩn đoán | Sampled traces; mạnh nhưng chưa tự chứng minh root cause duy nhất |
| 09:12:30 | IC phê duyệt rollback v2 và giảm retry từ nhánh tùy chọn | Quyết định | Change log; xác nhận |
| 09:13:10 | Rollback command được controller chấp nhận | Thao tác | Audit; xác nhận |
| 09:18–09:19 | Request mới hầu như không còn tới v2; một số session cũ vẫn còn | Hành vi có hiệu lực | Routing metrics; xác nhận theo phạm vi |
| 09:24–09:26 | Valid checkout completions trở về ngưỡng chấp nhận trong cửa sổ đã chốt | Core recovered | SLI/transaction check; độ chính xác theo cửa sổ |
| 09:28 | Kết nối phiên cũ đến v2 đã drain theo telemetry khả dụng | Tác động tồn dư kết thúc | LB connection metrics; giới hạn phạm vi đo |
| 09:31 | Đội xác nhận danh sách 300 operation pending tại snapshot trước | Hậu quả dữ liệu | Operation ledger; xác nhận ở snapshot |
| 10:05 | 300 operation pending được phân loại nhờ đối soát: 280 hoàn tất, 20 thất bại | Đối soát | Ledger + vendor; xác nhận theo nguồn đối chiếu |
| 10:20 | IC chốt timeline/impact snapshot và chuyển giao follow-up đã kiểm soát | Closure decision | Incident record; xác nhận |

### 11.2. Vì sao có nhiều mốc “kết thúc”?

- **09:18–09:19:** chuyển route có hiệu lực trên request mới, *không* phải tất cả người dùng đã khỏe.
- **09:24–09:26:** luồng checkout chính đạt điều kiện phục hồi trong cửa sổ quan sát.
- **09:28:** phần connection cũ đã drain trong telemetry hiện có.
- **10:05:** backlog *giao dịch chưa rõ* của tập đang đối soát được phân loại.
- **10:20:** quyết định closure được phê duyệt sau bàn giao và thông báo.

Nếu tổ chức dùng thời điểm “resolved” tại 09:24 và “closed” tại 10:20, cần ghi rõ đó là **hai trạng thái có định nghĩa khác nhau**, không phải số liệu mâu thuẫn. Mọi báo cáo thời lượng phải chỉ rõ cặp mốc được dùng.

### 11.3. Tính tác động theo logical operation

Giả sử có 2.400 operation gốc được edge và hệ thống đơn hàng khử trùng lặp trong khoảng tác động đã định. Snapshot tại 09:24 cho 1.590 completed, 510 failed definitively, 300 pending. Sau đối soát lúc 10:05, 280 pending thành completed, 20 pending thành failed. Bản chốt nên báo:

- **2.400 operation gốc được quan sát** trong cohort và khoảng thời gian đã xác định.
- **530 operation thất bại cuối cùng** trong cohort, sau đối soát.
- **1.870 operation hoàn tất cuối cùng**, trong đó **280 hoàn tất muộn** so với snapshot tại phục hồi.
- Những operation chưa đo được do không tới edge hoặc thiếu telemetry được liệt kê như **giới hạn dữ liệu**, không cộng thêm số đoán tùy tiện.
- Tính tổng **không đồng nghĩa 2.400 người dùng**, và 530 failed operations không đồng nghĩa 530 khách hàng duy nhất.

Nếu 280 operation hoàn tất muộn nhưng vượt cam kết thời gian, chúng vẫn là **tác động độ trễ**. Có thể báo thêm một thống kê về thao tác hoàn tất chậm khi có dữ liệu deadline chính xác, tránh xếp hết vào nhóm “không bị ảnh hưởng”.

### 11.4. Phân tích tác động phụ

Sau khi rollback, một pipeline điểm thưởng cũng bị giảm concurrency để bảo vệ database. Nếu backlog còn trong retention và có owner xử lý, có thể ghi **loyalty updates delayed** là tác động gián tiếp, kèm khoảng thời gian, số job, oldest age, deadline và đường theo dõi. Không tự coi hoàn tất checkout đồng nghĩa quyền lợi điểm thưởng đã cập nhật.

### 11.5. Cách viết tóm tắt đã chốt

> “Sự cố ảnh hưởng chủ yếu đến checkout ở region A từ khoảng 09:03 UTC (onset ước tính theo metrics 1 phút) đến khi luồng chính đáp ứng tiêu chí phục hồi trong cửa sổ 09:24–09:26 UTC. Cảnh báo kích hoạt 09:06, incident được tuyên bố 09:09. Rollback được chấp nhận 09:13, request mới rời revision v2 khoảng 09:18–09:19. Trong tập 2.400 logical operations được quan sát và khử trùng lặp, 530 có kết quả thất bại cuối cùng; 280 hoàn tất sau snapshot phục hồi, cần được phản ánh như trải nghiệm chậm. Phạm vi không tới edge chưa đo được. Dữ liệu payment đã được đối soát theo danh sách ghi nhận; backlog điểm thưởng còn được chuyển giao theo owner và deadline. IC đóng điều phối lúc 10:20 UTC theo tiêu chí và quy trình được xác nhận.”

Lời tóm tắt này cho biết **điều gì được xác nhận, điều gì ước tính, cohort nào được đo và điều gì chưa biết**; không cố chứng minh nguyên nhân duy nhất chỉ từ timeline.

## 12. Mã giả khử retry trước khi thống kê impact

Đoạn Python dưới đây chỉ minh họa **cách nghĩ về aggregation**, không chạy trên dữ liệu thật và không phải thư viện production. Trong thực tế, trạng thái operation phải lấy từ nguồn nghiệp vụ đáng tin, xử lý event đến muộn và ranh giới thời gian theo policy.

```python
from collections import defaultdict

# Mỗi row là một attempt/biến cố được liên kết với logical operation.
# Chỉ dùng operation_id khi nó được thiết kế ổn định qua retry.
rows = [
    {"operation_id": "op-101", "attempt": 1, "status": "timeout"},
    {"operation_id": "op-101", "attempt": 2, "status": "completed"},
    {"operation_id": "op-102", "attempt": 1, "status": "failed"},
    {"operation_id": "op-103", "attempt": 1, "status": "pending"},
]

attempts_by_operation = defaultdict(list)
for row in rows:
    attempts_by_operation[row["operation_id"]].append(row)

summary = {"completed": 0, "failed": 0, "pending": 0}
for operation_id, attempts in attempts_by_operation.items():
    states = {attempt["status"] for attempt in attempts}

    # Mô hình tối giản: hệ thống thật phải đối soát kết quả cuối, không
    # chỉ suy từ thứ tự response hoặc trạng thái client.
    if "completed" in states:
        summary["completed"] += 1
    elif "pending" in states or "timeout" in states:
        summary["pending"] += 1
    else:
        summary["failed"] += 1

print("logical_operations", len(attempts_by_operation))
print("classified", summary)
```

**Lưu ý quan trọng:** trong hệ thống thật, logic “có completed thì ưu tiên completed” **không tự bảo đảm dữ liệu đúng**. Hai attempts có thể tạo *hai tác dụng phụ trùng*; một response “completed” có thể không khớp sổ giao dịch cuối; một timeout có thể đã commit. Vì vậy, kết quả cuối phải dựa trên **ledger/source-of-truth, idempotency, đối soát, hợp đồng xử lý** và thời điểm snapshot, không chỉ tập status trong logs. Ví dụ nhằm minh họa rằng hai attempts không nhất thiết là hai operations.

### Không tính số user duy nhất bằng request ID

Request ID thường khác nhau giữa các retry; operation ID cần ổn định theo ý nghĩa nghiệp vụ. Nếu muốn thống kê người dùng/tenant duy nhất, cần định danh hợp lệ, quyền truy cập và quy tắc khử trùng lặp riêng. **Không** đưa user ID, email, số thẻ hoặc dữ liệu cá nhân vào báo cáo công khai; dùng công cụ có phân quyền để đối soát, đưa số tổng hợp và tham chiếu vào hồ sơ.

## 13. Incident Command: ai xác minh phần nào trước khi chốt?

| Vai trò | Trách nhiệm với timeline | Trách nhiệm với impact scope |
|---|---|---|
| **Incident Commander** | Chốt định nghĩa mốc, giải quyết xung đột quan trọng, phê duyệt snapshot và ngoại lệ | Xác nhận phạm vi báo cáo, tính đầy đủ hợp lý, owner phần chưa rõ |
| **Scribe/Incident Recorder** | Thu mốc quyết định/command, chuẩn timezone, dẫn chứng nguồn, giữ phiên bản | Tập hợp bảng tác động và liên kết evidence |
| **Technical Lead/Service On-call** | Chốt mốc deploy, route, config effective, SLI phục hồi | API/region/revision, request/retry, latency, capacity |
| **Data/Domain Owner** | Xác nhận thời gian giao dịch và webhook, độ trễ đối soát | Pending, duplicate, missing, consistency, backlog và dữ liệu cũ |
| **Communications Lead** | Đối chiếu mốc thông báo với thực tế; tránh sai timezone | Mô tả nhóm người dùng/chức năng bị ảnh hưởng chính xác, hạn chế suy đoán |
| **Product/Support** | Cung cấp ticket/nhật ký phản ánh khách hàng với mốc nhận tin | Tác động tới hành trình, quyền lợi, nghĩa vụ và trường hợp ngoài telemetry |
| **SRE/Observability** | Kiểm tra alert firing, collector delay, query time range | Độ bao phủ metric, sampling, mất telemetry, sự cố tại edge |

Ở đội nhỏ, một người có thể kiêm nhiều vai trò. Quan trọng là **ai xác minh dữ kiện và ai có thẩm quyền chốt**; không yêu cầu mọi người đồng ý theo cảm tính khi có khác biệt nguồn chứng cứ.

### Quy trình review ngắn trước closure

1. IC nhắc lại **định nghĩa onset, mitigated, recovered, closed** đang dùng.
2. Scribe trình timeline với dấu **confirmed/estimated/unknown/hypothesis**.
3. Technical lead xác minh những mốc config và hành vi không bị trộn.
4. Data/Business owner xác minh impact scope và kết quả xử lý giao dịch/job trong phạm vi phụ trách.
5. Communications lead kiểm tra câu công bố không nói quá những gì bằng chứng hỗ trợ.
6. IC ghi **snapshot version, as-of timestamp, người phê duyệt, các khoảng bất định và owner còn lại**.

Nếu có một khoảng không biết **làm thay đổi đáng kể mức độ ảnh hưởng, quyền lợi khách hàng hoặc yêu cầu thông báo**, không cố đóng chỉ để hoàn thành giấy tờ. Escalate để xác minh hoặc chấp thuận giới hạn theo đúng chính sách.

## 14. Khi các nguồn bằng chứng mâu thuẫn

Một bảng xử lý xung đột giúp tránh tranh luận vòng tròn trong incident channel:

| Xung đột | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Alert kích hoạt 09:06 nhưng khách hàng báo lỗi từ 09:01 | Detection xảy ra sau onset; ticket có thể trễ/nhớ nhầm | Tìm edge/trace trước alert, giữ khoảng onset nếu chưa xác định |
| Deploy “done” 09:00 nhưng request v2 tăng từ 09:02 | Propagation, canary weights, warm-up | Ghi deploy done và traffic effective là hai mốc |
| Log app timestamp muộn hơn broker enqueue | Clock skew, log buffering, event/ingestion-time | Kiểm tra clock, event ID/offset, ghi độ bất định |
| HTTP errors giảm, Support vẫn báo khách hàng lỗi | Rate limit, session cũ, client-side errors | Đo admitted/rejected, client/region và nghiệp vụ |
| Queue depth giảm, job completed không tăng | TTL, DLQ, ACK sớm, xóa message | Đối soát accepted–completed, giữ cảnh báo dữ liệu |
| Vendor nói giao dịch thành công nhưng app ghi timeout | Request đã commit nhưng response đến muộn | Tra cứu ID/idempotency, xử lý trạng thái cuối có audit |
| Một dashboard cho p95 400 ms, dashboard khác 2 s | Khác phân vị, scope, query, time range, sampling | Ghi định nghĩa, denominator, cửa sổ và nguồn; không chọn số đẹp hơn |

Không áp dụng một **thứ tự ưu tiên nguồn** cho mọi câu hỏi. Audit phù hợp để chứng minh ai đổi config; edge metrics phù hợp để kiểm tra người dùng nhận lỗi; ledger phù hợp hơn HTTP logs khi cần xác nhận giao dịch đã thực hiện. Bản chốt phải liên kết **nguồn đúng với loại khẳng định**.

## 15. Sự kiện đến muộn và hậu quả sau closure

Sau khi đóng, có thể phát hiện:

- Một webhook thanh toán hoặc refund callback đến trễ.
- Người dùng gửi ticket với bằng chứng lỗi trong khoảng incident nhưng chưa nằm trong logs.
- Một batch hoặc scheduled run bị bỏ lỡ, gây dữ liệu báo cáo thiếu sau vài giờ.
- Một tenant ít traffic gặp lỗi mà dashboard tổng thể không bộc lộ.
- Một bản phân tích dữ liệu cho thấy onset sớm hơn mốc ban đầu.

**Không âm thầm sửa timeline/impact scope đã chốt.** Dùng nguyên tắc:

1. Giữ bản chốt v1 với timestamp/phê duyệt.
2. Tạo bản cập nhật v2 hoặc amendment ghi **dữ kiện mới, nguồn, phần thay đổi và lý do**.
3. Xác định ảnh hưởng tới mức SEV, thời gian tác động, báo cáo khách hàng, nghĩa vụ pháp lý và chỉ số vận hành.
4. Thông báo tới các bên theo chính sách khi thay đổi là trọng yếu.
5. Nếu có **tác động đang diễn ra hoặc nguy cơ dữ liệu**, kích hoạt lại ứng cứu theo quy trình; không chỉ sửa tài liệu.
6. Liên kết postmortem và action items tới phiên bản có hiệu lực, giữ khả năng truy vết bản cũ.

**Chốt không phải cam kết không bao giờ thay đổi hồ sơ.** Chốt là có một snapshot chịu trách nhiệm và một quy trình rõ khi bằng chứng thay đổi.

## 16. Mẫu runbook YAML: timeline và impact snapshot

Mẫu sau là **cấu trúc ghi nhận minh họa**, không phải file cấu hình tự thực thi. Thời điểm, ngưỡng và nguồn cần điền từ hệ thống thật, tránh chép nguyên số ví dụ vào báo cáo production.

```yaml
incident_id: "INC-EXAMPLE-2402"
service: "checkout-platform"
phase: "incident-closure"
language: "vi"
chapter: "Đóng sự cố"
subject: "Chốt dòng thời gian và phạm vi tác động đã biết"
record:
  version: 1
  status: "DRAFT_PENDING_IC_APPROVAL"
  timezone: "UTC"
  as_of: "2026-11-20T10:20:00Z"   # Thời điểm snapshot minh họa
  prepared_by: "Incident recorder"
  approved_by: "Chỉ điền khi IC/người có thẩm quyền chấp thuận"
  previous_version: null
definitions:
  impact_onset: "Bắt đầu tác động được chứng minh/ước tính theo SLI"
  detected: "Lúc cảnh báo hoặc báo cáo đầu tiên được đội nhận"
  mitigated: "Ảnh hưởng giảm xuống ngưỡng chấp nhận tạm"
  core_recovered: "Luồng chính phục hồi theo tiêu chí dịch vụ"
  closed: "Quyết định kết thúc điều phối được phê duyệt"
timeline:
  - id: "E01"
    time: "2026-11-20T09:00:20Z"
    event: "Revision v2 rollout completed"
    kind: "OBSERVATION"
    source: "Deployment audit link và revision"
    confidence: "CONFIRMED"
  - id: "E02"
    time_range_utc:
      from: "2026-11-20T09:02:00Z"
      to: "2026-11-20T09:04:00Z"
    event: "Checkout impact onset estimate"
    kind: "IMPACT"
    source: "Edge SLI 1-minute buckets và sampled traces"
    confidence: "ESTIMATED"
  - id: "E03"
    time: "2026-11-20T09:06:10Z"
    event: "Checkout SLI alert fired"
    kind: "DETECTION"
    source: "Alert history"
    confidence: "CONFIRMED"
  - id: "E04"
    time: "2026-11-20T09:09:00Z"
    event: "Incident declared by IC"
    kind: "DECISION"
    source: "Incident record"
    confidence: "CONFIRMED"
  - id: "E05"
    time: "2026-11-20T09:13:10Z"
    event: "Rollback command accepted"
    kind: "CHANGE"
    source: "Controller audit"
    confidence: "CONFIRMED"
  - id: "E06"
    time_range_utc:
      from: "2026-11-20T09:24:00Z"
      to: "2026-11-20T09:26:00Z"
    event: "Core checkout recovery verified"
    kind: "RECOVERY"
    source: "Valid operations SLI và data guardrails"
    confidence: "CONFIRMED_WITH_WINDOW"
  - id: "E07"
    time: "2026-11-20T10:20:00Z"
    event: "Closure decision subject to final approval"
    kind: "CLOSURE"
    source: "Incident record"
    confidence: "PENDING_APPROVAL"
impact_scope:
  cohort: "Logical checkout operations ghi nhận tại edge"
  dedup_key: "Operation ID nhất quán qua retries"
  affected_journey: "Checkout / order placement"
  affected_region: "Region A"
  suspected_other_segments:
    - "Client giữ session cũ"
    - "Operation không đến edge: chưa đo được"
  observed_original_operations: 2400
  snapshot_at_core_recovery:
    completed_correctly: 1590
    failed_definitively: 510
    pending_unknown: 300
  reconciled_snapshot:
    as_of: "2026-11-20T10:05:00Z"
    completed_correctly: 1870
    failed_definitively: 530
    pending_unknown: 0
  note: "Không quy logical operations thành số users duy nhất"
  other_effects:
    - "Một số operation hoàn tất muộn"
    - "Pipeline điểm thưởng giảm concurrency, có backlog"
  methodology: "Khử retry theo operation ID, đối chiếu ledger và vendor"
  exclusions:
    - "Yêu cầu không tới edge do thiếu client telemetry"
    - "Báo cáo khách hàng chưa đủ định danh để gộp"
  data_owners:
    checkout: "Checkout on-call"
    payments: "Payment/Data owner"
    loyalty: "Loyalty owner"
confidence_and_gaps:
  - "Onset là khoảng ước tính, không chính xác tới giây"
  - "Không xác nhận đầy đủ tác động phía client ngoài edge"
  - "Giả thuyết root cause không được nâng thành FACT chỉ từ timeline"
handoff:
  residual_work: "Điểm thưởng và các phản ánh đến muộn"
  monitoring: "Queue age, DLQ, business completion và payment status"
  owner: "Owner được ghi trong incident record"
  review_at: "Mốc theo quy trình của IC"
closure:
  gates_reviewed: "Tham chiếu checklist closure của tổ chức"
  decision: "PENDING_UNTIL_APPROVAL"
  communication: "Link status update đúng phiên bản"
post_incident:
  postmortem_owner: "Owner được giao"
  evidence_location: "Liên kết dashboard/audit có phân quyền"
  amendment_policy: "Bản mới có version, delta, nguồn và phê duyệt"
```

**Điểm lưu ý:** các giá trị `CONFIRMED`/`ESTIMATED` và các field chỉ minh họa cách tổ chức hồ sơ; không giả định công cụ của tổ chức hỗ trợ đúng các enum này. Timeline, số đếm và nguồn phải được điền bằng chứng thật. Tài liệu không được chứa token, email cá nhân, số thẻ, ID bí mật hoặc dữ liệu khách hàng ngoài phạm vi phân quyền.

## 17. Viết bản tóm tắt cho ba nhóm người đọc

Một timeline duy nhất có thể sinh nhiều thông điệp, nhưng **không được thay đổi sự thật theo đối tượng**.

### 17.1. Cho đội kỹ thuật và on-call

Cần chi tiết thời điểm thực thi và có hiệu lực, routing/flag/deploy revision, SLI theo hop, nguồn metric/trace, các điểm chưa biết và phương án phát hiện tái phát. Bản kỹ thuật phải giúp người trực **tái dựng quyết định** và truy lại bằng chứng.

Ví dụ:

> “Rollout v2 hoàn tất 09:00:20 UTC; checkout onset ước tính 09:02–09:04 theo edge SLI. Alert 09:06:10, IC declared 09:09. Rollback accepted 09:13:10; request mới rời v2 09:18–09:19. Valid checkout completion đạt ngưỡng trong cửa sổ 09:24–09:26; tiếp tục theo dõi các kết nối cũ và transaction reconciliation.”

### 17.2. Cho Product, Support và các bộ phận liên quan

Ưu tiên **hành trình người dùng, khoảng tác động, nhóm chịu ảnh hưởng, tình trạng giao dịch chưa rõ và nghĩa vụ còn tồn**, tránh số liệu kỹ thuật không giúp hỗ trợ khách hàng.

Ví dụ:

> “Trong khoảng tác động đã xác minh tại region A, một số thao tác checkout thất bại hoặc phải chờ lâu hơn dự kiến. Đội đã phục hồi luồng đặt hàng chính và đang hoàn tất đối soát những thao tác có kết quả đến muộn. Với khách hàng không rõ trạng thái thanh toán, cần kiểm tra qua kênh hỗ trợ chính thức trước khi tạo giao dịch mới.”

Nếu công bố số lượng, phải nêu đúng đơn vị: “530 logical operations thất bại cuối cùng trong cohort được quan sát”, **không** chuyển thành “530 khách hàng” nếu chưa có dữ liệu user unique đáng tin.

### 17.3. Cho status page hoặc thông báo công khai

Thông điệp ngắn, có **múi giờ**, phạm vi và mức độ xác nhận. Không công bố giả thuyết chưa kiểm chứng như nguyên nhân chính thức. Nếu các tác động còn tồn đáng kể, thông báo điều này thay vì dùng “dịch vụ hoạt động bình thường” một cách tuyệt đối.

Ví dụ:

> “Chúng tôi đã xác nhận chức năng đặt hàng chính hoạt động trở lại sau giai đoạn gián đoạn ảnh hưởng đến một phần yêu cầu trong region A. Một số cập nhật trạng thái có thể đến muộn; đội đang tiếp tục đối soát và hỗ trợ các trường hợp còn tồn. Thời gian và phạm vi trong bản cập nhật này dựa trên dữ liệu hiện có và sẽ được bổ sung nếu phát hiện ảnh hưởng khác.”

Thông báo thực tế phải tuân thủ chính sách công bố, bảo mật và ngôn ngữ mà khách hàng hiểu; chỉ nói “đã khôi phục” sau khi có bằng chứng đủ.

## 18. Các lỗi thường gặp khi chốt timeline và phạm vi

| Sai lầm | Vì sao gây hại | Cách làm đúng |
|---|---|---|
| **Lấy deploy time làm onset** | Deploy có thể có hiệu lực chậm, lỗi xuất hiện sau hoặc trước deploy | Ghi deploy và onset riêng, nguồn cho từng mốc |
| **Lấy alert time làm bắt đầu tác động** | Cảnh báo thường có độ trễ đánh giá hoặc sampling | Truy ngược SLI và bằng chứng người dùng trước alert |
| **Lấy thời điểm bấm rollback làm resolved** | Config propagation, session và job cũ có thể còn lỗi | Ghi command, effective, core recovered, closure riêng |
| **Trộn múi giờ không ghi offset** | Thứ tự sự kiện sai, duration sai | Chuẩn ISO timestamp có offset/UTC |
| **Dùng ingestion time thay event time** | Logs/webhook/queue có thể được gửi trễ | Xem semantics nguồn và ghi độ trễ bất định |
| **Ghi timestamp đến giây từ metric bucket 5 phút** | Chính xác giả, không có bằng chứng | Dùng khoảng thời gian hoặc ước tính có căn cứ |
| **Đếm mọi HTTP attempt thành người dùng** | Retry/fan-out nhân request count | Khử trùng lặp theo logical operation, tách user/tenant nếu đủ dữ liệu |
| **Bỏ pending khỏi thống kê** | Che tác động chậm và trạng thái chưa rõ | Báo completed/failed/pending ở từng snapshot |
| **Đếm queue trống là hết ảnh hưởng** | Message có thể bị drop, hết TTL, vào DLQ | Đối chiếu accepted–completed, quyền lợi và deadline |
| **Chỉ xem vùng lỗi sau traffic shift** | Vùng đích có thể quá tải, session cũ còn lỗi | Đo cả nơi nguồn và đích, downstream capacity |
| **Lấy trung bình che nhóm nhỏ lỗi nặng** | Tenant/phiên bản ít traffic bị bỏ sót | Tách segment, báo mẫu số và phạm vi |
| **Chọn bằng chứng khớp giả thuyết, bỏ nguồn mâu thuẫn** | Tạo timeline sai, postmortem sai hướng | Ghi nguồn mâu thuẫn, giải quyết hoặc để trạng thái chưa rõ |
| **Coi tương quan là root cause** | Triển khai gần thời điểm lỗi chưa chứng minh gây lỗi | Tách FACT, HYPOTHESIS, DECISION |
| **Không lưu “as-of” của tác động** | Số pending thay đổi khi callback muộn, báo cáo tự mâu thuẫn | Chốt snapshot và kết quả đối soát với timestamp riêng |
| **Chốt xong thì không cho sửa dù có chứng cứ mới** | Báo cáo tồn tại sai lệch kéo dài | Amendment/versioning, giữ lịch sử và thông báo phù hợp |
| **Đưa thông tin nhạy cảm vào incident log chung** | Rò rỉ dữ liệu khách hàng/giao dịch | Tổng hợp và dùng liên kết nguồn có phân quyền |

## 19. Bài tập ứng dụng

**Tình huống A — Phân biệt onset và detect.** Alert “checkout latency high” firing 11:08. Dashboard 5-minute buckets cho thấy nhóm lỗi tăng trong cửa sổ 11:00–11:05; khách hàng báo giao dịch lỗi “khoảng 11:02”.

*Gợi ý:* 11:08 là detection từ alert, chưa phải onset. Truy thêm request/trace và ticket để thu hẹp; nếu không đủ dữ liệu, onset chỉ nên là khoảng 11:00–11:05 với mức tin cậy ước tính, không tự chọn chính xác 11:02:00.

**Tình huống B — Request gấp ba do retry.** Edge thấy 1.200 logical operation IDs; service phía sau ghi 3.100 HTTP calls do retry. Có 200 operation thất bại cuối cùng.

*Gợi ý:* Không báo “3.100 người dùng bị ảnh hưởng”. Tỷ lệ thất bại cuối trong tập operation quan sát là \(200/1.200\approx16{,}7\%\), nếu mọi trạng thái còn lại đã được phân loại; số unique users vẫn chưa biết nếu không có mapping hợp lệ.

**Tình huống C — Chốt khoảng tác động sau rollback.** Rollback command accepted 10:10; config effective 10:13; traffic cũ còn tới revision lỗi đến 10:18; checkout completion đạt SLO lúc 10:22.

*Gợi ý:* Ghi đủ bốn mốc, không dùng 10:10 làm thời điểm recovery. Nếu được hỏi “kết thúc tác động người dùng”, cần kiểm chứng SLI và phân đoạn; có thể chọn 10:22 theo định nghĩa phù hợp, kèm phần kết nối tồn dư đã xác minh.

**Tình huống D — Dashboard toàn hệ thống xanh.** Tỷ lệ lỗi tổng là 0,2%; một tenant có 100/120 operations thất bại, còn các tenant khác khỏe.

*Gợi ý:* Tổng quan che ảnh hưởng tập trung. Báo tenant/cohort bị ảnh hưởng (trong phạm vi được phép), tỷ lệ \(100/120\approx83{,}3\%\) của nhóm ấy và mẫu số; không mô tả là “không có khách hàng bị ảnh hưởng đáng kể” chỉ từ trung bình toàn hệ thống.

**Tình huống E — Payment callback đến sau closure.** Bản chốt ghi 50 operation pending. Hai giờ sau vendor xác nhận 48 completed, 2 failed; có một callback tới sớm nhưng ingestion trễ.

*Gợi ý:* Giữ snapshot cũ, tạo amendment với thời điểm và nguồn, phân biệt event-time/received-time; kiểm tra có cần cập nhật tác động, hỗ trợ khách hàng và rủi ro giao dịch không. Nếu có sai dữ liệu tiếp diễn, kích hoạt quy trình ứng cứu, không chỉ sửa biểu đồ.

**Tình huống F — Queue đã về 0.** Sau khi resume consumer, queue depth về 0 nhưng accepted jobs là 80.000 và completed records chỉ 77.500, DLQ tăng.

*Gợi ý:* Chưa thể nói 80.000 job đã hoàn tất. Đối soát 2.500 job chênh lệch với DLQ/TTL/retry và các trường hợp đang xử lý; ghi scope và tác động nghiệp vụ theo công việc đã nhận.

**Tình huống G — Sai timezone.** Audit lưu `2026-11-20T09:00:00Z`, chat ghi “16:05” theo ICT và log khác ghi “09:04” không có timezone.

*Gợi ý:* 16:05 ICT tương ứng 09:05 UTC. Mốc log “09:04” chưa đủ để sắp xếp tuyệt đối, cần biết timezone/clock. Ghi nguồn và điều chưa rõ thay vì giả định log nào cũng UTC.

**Tình huống H — Hai nguồn trái ngược.** Edge báo không có lỗi ở region B, Customer Support có 15 ticket từ khách hàng region B. Logs app B có sampling thấp.

*Gợi ý:* Không xóa ticket vì dashboard xanh. Kiểm tra giao dịch/trace, nguồn route, thời điểm và lỗi client-side; mô tả region B là “chưa xác nhận tác động trong telemetry hiện tại, có phản ánh cần điều tra” cho tới khi đủ bằng chứng.

**Tình huống I — Root cause còn chưa chắc.** Sự cố được giảm sau khi vừa rollback vừa tắt job nặng. Postmortem chưa chứng minh thao tác nào mang lại cải thiện chính.

*Gợi ý:* Timeline vẫn có thể chốt các sự kiện quan sát được và tác động đã xác minh. Ghi cả hai thay đổi với timestamp, tách giả thuyết nguyên nhân và giới hạn attribution. Không gán toàn bộ công trạng cho một lệnh chỉ vì nó xuất hiện ngay trước biểu đồ phục hồi.

## 20. Checklist dùng trong ca trực trước khi chốt

**Dòng thời gian**

- [ ] Định nghĩa rõ onset, detection, declaration, mitigation applied/effective, core recovery, full restoration nếu có và closure.
- [ ] Chuẩn hóa timezone/UTC, định dạng timestamp và nguồn event-time so với ingestion-time.
- [ ] Có evidence ID/link cho mốc quan trọng; phân biệt FACT, HYPOTHESIS, DECISION.
- [ ] Những mốc không chính xác có khoảng bất định/mức tin cậy, không ghi độ chính xác giả.
- [ ] Clock skew, log delay, missing telemetry và các nguồn mâu thuẫn đã được kiểm tra hoặc ghi chú.
- [ ] Timeline có mốc các thay đổi, thứ tự can thiệp và người chịu trách nhiệm.

**Phạm vi tác động**

- [ ] Liệt kê hành trình, API, region, tenant/client/revision và loại ảnh hưởng đúng blast radius.
- [ ] Đo trên mẫu số phù hợp; tách original operations khỏi retry attempts và người dùng duy nhất.
- [ ] Có completed/failed/pending/rejected ở snapshot có timestamp; không cộng trùng kết quả đến muộn.
- [ ] Kiểm tra vùng đích sau traffic shift, kết nối tồn, queue/DLQ và dữ liệu chưa đối soát.
- [ ] Các tác động gián tiếp, độ trễ hoàn tất và nghĩa vụ người dùng đã được đánh giá.
- [ ] Dữ liệu không quan sát được hoặc chỉ ước tính được ghi giới hạn, không suy đoán con số tuyệt đối.
- [ ] Số liệu quan trọng được Data/Business/Service owner đối chiếu theo trách nhiệm.

**Chốt hồ sơ**

- [ ] IC hoặc người được ủy quyền đã review mốc, tác động, nguồn và các điểm chưa rõ trọng yếu.
- [ ] Có snapshot version, as-of timestamp, định nghĩa metric và người phê duyệt.
- [ ] Thông điệp kỹ thuật/nội bộ/khách hàng không mâu thuẫn về trạng thái và phạm vi.
- [ ] Mọi ngoại lệ có owner, hạn, nguồn giám sát và điều kiện escalation.
- [ ] Có chính sách amendment để bổ sung sự kiện/callback/khách hàng bị ảnh hưởng đến muộn.
- [ ] Lưu bằng chứng ở nơi có phân quyền; không đưa dữ liệu nhạy cảm vào báo cáo chung.
- [ ] Kế hoạch postmortem không đổ lỗi, cải tiến runbook và diễn tập được chuyển giao.

## Ghi nhớ

**Chốt dòng thời gian** là xác nhận điều đã quan sát, quyết định nào đã được đưa ra và tác động thực sự thay đổi khi nào — với timestamp, timezone, nguồn và độ chắc chắn. **Chốt phạm vi tác động** là mô tả ai và hành trình nào bị ảnh hưởng, tại đâu, trong bao lâu, mức nào, tính bằng đơn vị gì và phần nào chưa đo được. Hai phần phải hỗ trợ lẫn nhau nhưng không được biến thời điểm đổi cấu hình thành thời điểm phục hồi hay biến số request thành số người dùng.

Trong Incident Command, hãy giữ timeline **dựa trên sự kiện**, tách giả thuyết nguyên nhân khỏi dữ kiện, tính kết quả nghiệp vụ theo cohort/snapshot, kiểm tra hậu quả đến muộn và ghi các hạn chế một cách minh bạch. Khi closure được phê duyệt, giữ phiên bản có thể truy vết và bổ sung có kiểm soát nếu xuất hiện bằng chứng mới. Chính sự trung thực này làm cho thông báo kết thúc, postmortem không đổ lỗi, runbook và diễn tập ứng phó trở nên đáng tin cậy.
