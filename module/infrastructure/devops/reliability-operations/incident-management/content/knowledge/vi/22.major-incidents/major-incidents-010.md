# Đánh giá lại chiến lược khi các biện pháp giảm thiểu không hiệu quả

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Nhận biết các dấu hiệu cho thấy biện pháp giảm thiểu không đạt mục tiêu, chỉ có tác dụng một phần, làm phát sinh tác động mới hoặc không còn phù hợp với tình hình incident.
2. Phân biệt mitigation failure với độ trễ của telemetry, sai lệch phép đo, thời gian lan truyền, dao động tự nhiên và việc tiêu chí thành công chưa được xác định rõ.
3. Đánh giá lại impact, blast radius, xu hướng, giả thuyết nguyên nhân, dependency và rủi ro trước khi quyết định thay đổi chiến lược.
4. Tổ chức một vòng reassessment có cấu trúc: nhận diện tín hiệu, cập nhật tình hình, xác định mục tiêu, tạo phương án, đánh giá trade-off, ra quyết định, thực thi và xác minh.
5. So sánh các lựa chọn như tiếp tục điều chỉnh mitigation, rollback, failover, traffic shift, degradation có kiểm soát, cô lập thành phần, hạn chế tải, tạm dừng queue hoặc kích hoạt quy trình dự phòng.
6. Đặt guardrail, stop condition, owner, approval, rollback path và tiêu chí thành công/thất bại trước khi triển khai thay đổi có rủi ro.
7. Phân định quyền quyết định giữa Incident Commander, Technical Lead, Service Owner, Business/Data Owner, Security và các nhóm phụ trách dependency.
8. Thực hiện thử nghiệm có kiểm soát trong major incident, giới hạn phạm vi, quan sát kết quả và tránh nhiều thay đổi đồng thời làm mất khả năng xác định nguyên nhân.
9. Truyền thông kịp thời khi chiến lược thay đổi, nêu rõ điều gì đã thử, điều gì chưa đạt, tác động hiện tại, hành động mới và mốc cập nhật tiếp theo.
10. Ghi decision log, cập nhật runbook và postmortem không đổ lỗi để giảm khả năng lặp lại cùng một kiểu mitigation failure.

Bài thuộc chương **Sự cố nghiêm trọng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **đánh giá lại chiến lược khi các biện pháp giảm thiểu không hiệu quả** trong major incident.

> **Nguyên tắc:** Khi mitigation không đạt mục tiêu, hãy cập nhật tình hình và đánh giá lại giả thuyết trước khi tiếp tục tăng mức can thiệp. Một quyết định mới cần có mục tiêu, bằng chứng, owner, rủi ro, điều kiện dừng và cách xác minh. Không tiếp tục một biện pháp chỉ vì đã đầu tư nhiều công sức vào nó.

Tên dịch vụ, incident ID, ngưỡng, thời gian, số liệu, hành động và tổ chức trong bài là **ví dụ giả định để đào tạo**. Không xem ví dụ là lệnh vận hành, policy, SLA hoặc ngưỡng mặc định. Thay đổi thực tế phải theo runbook, change authority, safety/security control và Incident Command process của tổ chức.

---

## 1. Vì sao cần đánh giá lại chiến lược?

Trong major incident, nhóm thường chọn một biện pháp đầu tiên dựa trên dữ kiện chưa đầy đủ. Mitigation có thể là rollback, traffic shift, failover, scale capacity, disable feature, rate limit hoặc cô lập dependency. Biện pháp ban đầu là một giả thuyết hành động: nếu tác động đến từ cơ chế X, thay đổi Y sẽ làm triệu chứng giảm mà không tạo rủi ro lớn hơn.

Nếu kết quả không như dự kiến, nhóm cần đánh giá lại:
- Giả thuyết nguyên nhân có đúng không?
- Biện pháp đã được thực thi đầy đủ chưa?
- Tác động có giảm trong đúng scope và cửa sổ đo không?
- Có metric nào chưa cập nhật hoặc không đại diện cho user journey?
- Biện pháp có chuyển lỗi sang component khác?
- Scope incident có mở rộng?
- Dependency hoặc capacity đã thay đổi?
- Còn lựa chọn nào an toàn và hiệu quả hơn?

### 1.1. Mitigation không phải mục tiêu cuối cùng

Mục tiêu của mitigation là giảm tác động tới người dùng và hệ thống, tạo điều kiện phục hồi an toàn. Một thay đổi kỹ thuật có thể hoàn tất nhưng không đạt mục tiêu. Ví dụ:
- Rollback hoàn tất nhưng lỗi vẫn xảy ra vì nguyên nhân nằm ở dependency.
- Traffic shift giảm lỗi ở một region nhưng làm region đích quá tải.
- Scale consumer làm queue drain nhanh hơn nhưng database bắt đầu saturation.
- Disable feature giảm lỗi nhưng làm hỏng một hành trình nghiệp vụ khác.
- Failover khôi phục availability nhưng dữ liệu chưa đồng bộ.

Đừng đánh giá thành công chỉ bằng việc change/job hoàn tất. Hãy đánh giá outcome theo recovery/mitigation criteria.

### 1.2. Reassessment là một phần bình thường của Incident Command

Thay đổi chiến lược không phải dấu hiệu thiếu năng lực. Trong incident phức tạp, các quyết định đầu tiên thường dựa trên xác suất và dữ liệu không đầy đủ. Điều quan trọng là:
- Nhận ra khi bằng chứng thay đổi.
- Không bám vào giả thuyết cũ.
- Ghi lại lý do đổi hướng.
- Kiểm soát rủi ro của phương án mới.
- Truyền thông cho đúng nhóm.
- Xác minh kết quả sau mỗi bước.

### 1.3. Không nhầm kiên trì với tiếp tục lặp lại

Kiên trì là tiếp tục theo đuổi mục tiêu phục hồi bằng cách thích ứng với bằng chứng. Lặp lại cùng một thao tác không thay đổi điều kiện, không có tiêu chí mới và không đánh giá tác động là hành vi có thể kéo dài incident hoặc làm sự cố nặng hơn.

## 2. Phân biệt mitigation, workaround và recovery

Trước khi đánh giá hiệu quả, phải xác định biện pháp đang thực hiện nhằm đạt kết quả gì.

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Mitigation** | Giảm mức độ hoặc phạm vi tác động | Chuyển traffic khỏi pool lỗi. |
| **Workaround** | Cung cấp đường thao tác tạm thời có điều kiện cho người dùng/đội vận hành | Dùng web thay mobile trong scope đã kiểm chứng. |
| **Containment** | Ngăn tác động lan rộng hoặc ngăn một hành vi nguy hiểm tiếp diễn | Cô lập một thành phần hoặc tạm dừng xử lý một loại request. |
| **Recovery** | Đưa user journey/service về trạng thái đáp ứng criteria | Checkout end-to-end đạt tiêu chí. |
| **Rollback** | Đưa thay đổi về phiên bản/trạng thái trước theo quy trình | Revert release gây regression. |
| **Failover** | Chuyển sang thành phần/vùng dự phòng | Chuyển workload sang region dự phòng. |
| **Resolution** | Xác nhận incident không còn gây tác động trong scope theo policy | Incident chuyển Resolved sau xác minh. |

Một mitigation có thể thành công dù chưa phục hồi toàn bộ dịch vụ. Ví dụ giảm blast radius trong khi nhóm điều tra tiếp. Ngược lại, một mitigation có thể hoàn tất về mặt thao tác nhưng không đạt mục tiêu tác động.

### 2.1. Định nghĩa outcome trước khi thực hiện

Mỗi biện pháp cần nói rõ:
- Tác động nào muốn giảm?
- Segment nào được bảo vệ?
- Metric/user journey nào sẽ thay đổi?
- Trong khoảng thời gian nào kỳ vọng thấy kết quả?
- Tác dụng phụ nào có thể xuất hiện?
- Điều kiện nào cho thấy biện pháp không hiệu quả?
- Điều kiện nào cho phép chuyển sang bước tiếp?

Nếu không có outcome đo được, nhóm sẽ khó phân biệt hiệu quả với cảm giác “có vẻ tốt hơn”.

## 3. Nhận biết dấu hiệu mitigation không hiệu quả

Mitigation failure không chỉ là error rate không giảm. Có nhiều kiểu thất bại khác nhau, và mỗi kiểu dẫn tới một cách reassessment khác nhau.

### 3.1. Không tạo ra hiệu quả mong đợi

- Error rate hoặc latency không thay đổi sau cửa sổ quan sát hợp lý.
- User journey vẫn fail.
- Queue/backlog không giảm như dự kiến.
- Số lượng customer reports không thay đổi.
- Impact vẫn tiếp tục ở đúng segment mà biện pháp nhắm tới.

### 3.2. Hiệu quả chỉ một phần

- Web phục hồi nhưng Mobile không.
- Một region tốt hơn nhưng region khác xấu đi.
- Một loại request được xử lý nhưng transaction reconciliation vẫn mở.
- Error rate giảm nhưng latency vẫn khiến thao tác không thể hoàn tất.
- Tác động chuyển sang downstream dependency.

Đây có thể là partial mitigation, không nhất thiết là hoàn toàn thất bại. Cần cập nhật scope và quyết định có tiếp tục hay cần chiến lược bổ sung.

### 3.3. Tác dụng ngược hoặc tạo tác động mới

- Traffic shift làm quá tải vùng đích.
- Retry tăng gây retry storm.
- Scale worker làm database saturation.
- Failover tạo replication lag hoặc data consistency issue.
- Disable feature làm hỏng một workflow khác.
- Rate limit bảo vệ backend nhưng chặn cả traffic hợp lệ quan trọng.
- Manual process tạo duplicate hoặc mất audit.

Khi mitigation tạo tác động nghiêm trọng hơn, ưu tiên containment/stop theo quyền đã định nghĩa.

### 3.4. Tình hình xấu đi dù biện pháp đang chạy

- Blast radius mở rộng.
- Số tenant/client bị ảnh hưởng tăng.
- Saturation hoặc dependency failure tăng.
- Mức độ incident phải nâng theo severity policy.
- Có thêm tín hiệu data integrity/security.
- On-call/Support không thể xử lý volume phát sinh.

Không đợi tới khi toàn bộ mitigation kết thúc mới reassess nếu tín hiệu cho thấy rủi ro đang tăng.

### 3.5. Không thể xác minh hiệu quả

- Monitoring thiếu hoặc stale.
- Metrics mâu thuẫn.
- Không có synthetic cho user journey bị ảnh hưởng.
- Thay đổi chưa lan tới toàn bộ instance.
- Traffic quá thấp để kết luận.
- Dữ liệu quan sát chỉ bao phủ một region.
- Chưa biết cửa sổ đo phù hợp.

Không có bằng chứng hiệu quả không đồng nghĩa chắc chắn biện pháp thất bại; nhưng cũng không đủ cơ sở để tuyên bố thành công. Cần bổ sung quan sát hoặc dùng một cách xác minh khác.

## 4. Phân biệt mitigation failure với độ trễ đo lường

Trong hệ thống phân tán, metrics, logs, cache, replication và customer reports có độ trễ khác nhau. Nếu nhóm kết luận quá sớm, có thể đổi chiến lược không cần thiết; nếu chờ quá lâu, có thể kéo dài tác động.

### 4.1. Các loại độ trễ

- Telemetry ingestion delay.
- Dashboard aggregation window.
- Cache/edge propagation.
- DNS/configuration propagation.
- Queue processing lag.
- Replication lag.
- Client retry/backoff window.
- Delayed customer reports.
- Synthetic schedule interval.

### 4.2. Câu hỏi kiểm tra

1. Biện pháp đã thực sự được áp dụng trên toàn bộ scope chưa?
2. Có xác nhận từ change/job status không?
3. Metric được đo theo cửa sổ nào?
4. Có đủ traffic/sample để kết luận?
5. Có nguồn độc lập như synthetic hoặc transaction record không?
6. Có phân biệt lỗi mới và request bắt đầu trước mitigation không?
7. Có segment nào chưa nhận config mới?
8. Có dependency cần thời gian ổn định?

### 4.3. Dùng nhiều nguồn evidence

Ví dụ traffic shift vừa hoàn tất:
- Load balancer cho thấy traffic đã chuyển.
- Gateway error rate giảm.
- Mobile synthetic vẫn fail.
- Queue backlog tiếp tục tăng.

Kết luận hợp lý có thể là mitigation đã giảm một phần lỗi gateway nhưng chưa phục hồi toàn bộ user journey và backlog. Không dùng một metric tốt để che phần còn lại.

### 4.4. Đặt cửa sổ quan sát phù hợp

Cửa sổ quan sát phụ thuộc loại thay đổi và tốc độ hệ thống. Không có một số phút mặc định cho mọi mitigation. Dựa vào:
- Propagation time.
- Request volume.
- Retry behavior.
- Queue drain rate.
- Stability criteria.
- Risk nếu chờ thêm.
- Policy/runbook.

Nếu tác động đang tăng hoặc có nguy cơ dữ liệu/an toàn, không chờ hết cửa sổ thông thường mới hành động.

## 5. Thiết lập trigger và stop condition trước khi triển khai

Một mitigation có kiểm soát cần biết lúc nào tiếp tục, lúc nào dừng, lúc nào rollback và lúc nào gọi escalation.

### 5.1. Trigger reassessment

- Kết quả không đạt mục tiêu sau cửa sổ quan sát.
- Metric/user journey vượt ngưỡng xấu hơn đã định.
- Dependency không sẵn sàng.
- Scope hoặc severity tăng.
- Giả thuyết chính bị bằng chứng bác bỏ.
- Tác dụng phụ xuất hiện.
- Owner không thể xác nhận trạng thái.
- Mitigation vượt thời gian/volume/impact guardrail.
- Một phương án mới có thể giảm rủi ro đáng kể.

### 5.2. Stop condition

Ví dụ:
- Data integrity có dấu hiệu suy giảm.
- Duplicate transaction tăng.
- Security control bị ảnh hưởng.
- Region đích tiến gần capacity limit theo policy.
- Error rate của user journey khác tăng ngoài ngưỡng.
- Queue/backlog vượt khả năng phục hồi.
- Rollback path không còn an toàn.
- Thay đổi tạo blast radius lớn hơn.

Ngưỡng phải do service owner/runbook/risk authority xác định. Không tự lấy số minh họa trong tài liệu làm ngưỡng thật.

### 5.3. Quyền dừng khẩn cấp

Xác định trước ai được phép:
- Pause rollout.
- Revert change.
- Stop traffic shift.
- Disable workaround.
- Isolate component.
- Escalate tới IC/Service Owner/Security.

Trong một số quy trình, on-call có thể được trao quyền emergency stop để ngăn tác động tăng, sau đó phải báo IC và ghi audit. Quyền này phải được định nghĩa, không tự suy ra.

## 6. Vòng reassessment có cấu trúc

Khi mitigation không hiệu quả, đừng nhảy ngay sang một thay đổi lớn. Thực hiện vòng đánh giá ngắn, có owner và thời hạn quyết định.

### 6.1. Tám bước reassessment

1. **Recognize:** ghi nhận trigger và thời điểm phát hiện.
2. **Stabilize:** bảo vệ người dùng/hệ thống, dừng hành động gây hại nếu cần.
3. **Rebuild situation picture:** cập nhật impact, scope, trend, dependencies và uncertainty.
4. **Recheck hypothesis:** xác định giả thuyết nào còn đúng, sai hoặc chưa đủ bằng chứng.
5. **Define objective:** chốt outcome ưu tiên của bước tiếp theo.
6. **Generate and compare options:** đưa ra phương án khả thi và đánh giá trade-off.
7. **Decide and execute:** IC/authority quyết định, owner triển khai theo guardrail.
8. **Verify and communicate:** kiểm chứng kết quả, cập nhật incident record và audience.

### 6.2. Sơ đồ vòng reassessment

```mermaid
flowchart TD
    A["Mitigation signal or stop trigger"] --> B["Stabilize and contain risk"]
    B --> C["Update impact, scope and evidence"]
    C --> D["Reassess hypothesis and objective"]
    D --> E["Generate feasible options"]
    E --> F["Compare risk, benefit, time and reversibility"]
    F --> G["IC / authorized owner decides"]
    G --> H["Execute with guardrails"]
    H --> I["Verify technical and user outcomes"]
    I --> J{"Criteria met?"}
    J -->|Yes| K["Continue monitoring / recovery"]
    J -->|No| A
    K --> L["Update SITREP, decision log and communications"]
```

### 6.3. Đặt timebox cho quyết định, không timebox giả tạo cho recovery

Trong major incident, reassessment cần diễn ra nhanh. IC có thể đặt checkpoint để nhóm cung cấp dữ kiện và lựa chọn. Nhưng không nên ép team hứa một thời điểm phục hồi không có cơ sở chỉ vì cần kết thúc cuộc họp.

### 6.4. Giữ một situation picture thống nhất

Trước khi chọn phương án, đảm bảo các nhóm đang nhìn cùng:
- Current impact.
- Timeline và trend.
- Mitigation state.
- Known/unknown.
- Dependency health.
- Customer action/risk.
- Resource/owner availability.
- Current severity và escalation.

Nếu các nhóm dùng các dashboard hoặc scope khác nhau, ghi rõ điểm khác biệt.

## 7. Cập nhật impact và blast radius

Mitigation không hiệu quả có thể là dấu hiệu nhóm hiểu chưa đúng phạm vi hoặc cơ chế lan truyền.

### 7.1. Cập nhật theo nhiều chiều

- Region/zone.
- Component/service dependency.
- Client/version.
- Tenant/customer segment.
- API/operation.
- Data type/transaction type.
- User journey.
- Time window.
- Downstream/upstream dependency.

### 7.2. Xác định impact trực tiếp và gián tiếp

Ví dụ:
- Gateway timeout là triệu chứng trực tiếp.
- Queue backlog là hậu quả downstream.
- Support volume tăng là tác động vận hành.
- Transaction state unknown là rủi ro nghiệp vụ.
- Partner callback delay là tác động tích lũy.

Một mitigation chỉ giải quyết triệu chứng trực tiếp có thể không giải quyết tác động gián tiếp.

### 7.3. Reassess severity theo policy

Nếu impact tăng, ảnh hưởng critical customer, dữ liệu hoặc security, IC phải đánh giá lại severity/escalation theo incident policy. Không giữ severity cũ vì muốn tránh huy động thêm nguồn lực.

### 7.4. Không để aggregate che segment xấu

Error rate tổng thể có thể giảm nhưng một tenant hoặc region quan trọng vẫn lỗi. Xem metrics theo segment có ý nghĩa với người dùng và hợp đồng.

## 8. Kiểm tra lại giả thuyết nguyên nhân

Khi mitigation không hiệu quả, có thể nguyên nhân ban đầu sai, chỉ đúng một phần hoặc còn một yếu tố góp phần chưa được xem xét.

### 8.1. Tách symptom, mechanism và root cause

- **Symptom:** điều người dùng/hệ thống quan sát được, ví dụ timeout.
- **Mechanism:** cơ chế kỹ thuật gần gây symptom, ví dụ connection pool exhausted.
- **Root cause/contributing factors:** điều kiện hệ thống khiến cơ chế xảy ra và không được ngăn chặn/phát hiện sớm.

Không nhầm việc giảm symptom với xử lý nguyên nhân. Một mitigation có thể chỉ che symptom tạm thời.

### 8.2. Revisit giả thuyết bằng bằng chứng

Hỏi:
- Bằng chứng ban đầu có đại diện cho toàn scope?
- Có correlation bị nhầm thành causation?
- Có dependency khác cùng thay đổi?
- Có traffic pattern hoặc data condition mới?
- Có sự cố thứ hai trùng thời điểm?
- Mitigation có thực sự tác động vào mechanism được giả định?
- Có thể có nhiều nguyên nhân đồng thời?

### 8.3. Tránh tunnel vision

Đừng để một nhóm tiếp tục điều tra một giả thuyết chỉ vì họ đã đầu tư nhiều thời gian. IC có thể yêu cầu một nhóm độc lập review evidence, tạo competing hypotheses hoặc phân chia workstream để kiểm tra song song mà không tạo nhiều thay đổi production đồng thời.

### 8.4. Ghi rõ confidence

Dùng:
- Confirmed.
- Strongly supported.
- Plausible/under investigation.
- Disproved.
- Unknown.

Định nghĩa theo quy trình. Không gắn xác suất phần trăm tùy ý.

## 9. Xác định mục tiêu ưu tiên trước khi chọn biện pháp mới

Một major incident có thể có nhiều mục tiêu cạnh tranh: bảo vệ dữ liệu, duy trì availability, giảm customer impact, bảo toàn evidence, khôi phục transaction processing và ngăn lan rộng.

### 9.1. Thứ tự ưu tiên cần được chốt

Tùy policy và incident:
1. Bảo vệ con người, dữ liệu và security.
2. Ngăn tác động lan rộng hoặc không thể đảo ngược.
3. Duy trì các hành trình critical đã xác định.
4. Khôi phục service trong scope ưu tiên.
5. Xử lý backlog/reconciliation an toàn.
6. Giảm tác động tới khách hàng và partner.
7. Khôi phục hoạt động bình thường và đóng follow-up.

Không coi availability là ưu tiên tuyệt đối nếu cách khôi phục có thể làm sai dữ liệu hoặc phá vỡ security control.

### 9.2. Nêu rõ mục tiêu của vòng tiếp theo

Ví dụ:
- “Giảm timeout của Checkout Mobile APAC mà không tăng duplicate transaction.”
- “Ngăn queue backlog tiếp tục tăng trong khi bảo vệ database capacity.”
- “Khôi phục read-only access trước; tạm giữ write path cho tới khi data consistency được xác nhận.”

Mục tiêu cụ thể giúp đánh giá phương án và trade-off.

## 10. Tạo các phương án thay thế

Khi biện pháp hiện tại không hiệu quả, nhóm cần có danh sách lựa chọn khả thi thay vì chỉ nói “thử cách khác”.

### 10.1. Nhóm phương án thường gặp

| Nhóm | Mô tả | Khi có thể cân nhắc |
| --- | --- | --- |
| **Adjust current mitigation** | Điều chỉnh scope/parameter/rollout | Cơ chế vẫn đúng nhưng mức áp dụng chưa đủ hoặc quá rộng. |
| **Rollback** | Hoàn nguyên thay đổi gần nhất | Có bằng chứng change góp phần gây lỗi và rollback an toàn. |
| **Failover** | Chuyển sang vùng/hệ thống dự phòng | Dependency dự phòng đủ khỏe, dữ liệu và routing được xác minh. |
| **Traffic shift** | Chuyển/giới hạn traffic giữa pool/region | Có capacity và blast radius rõ. |
| **Controlled degradation** | Tắt chức năng phụ hoặc giới hạn hành trình | Giữ được chức năng critical với rủi ro được chấp nhận. |
| **Isolation/containment** | Cô lập thành phần hoặc loại request | Ngăn lỗi lan rộng hoặc bảo vệ data/security. |
| **Rate limiting/load shedding** | Giới hạn tải có chủ đích | Bảo vệ dependency và giữ ưu tiên cho traffic critical. |
| **Pause queue/processing** | Tạm dừng consumer/replay | Ngăn xử lý sai hoặc overload; cần quản lý backlog. |
| **Capacity adjustment** | Tăng/giảm worker/resource | Bottleneck và downstream headroom đã được hiểu. |
| **Vendor/partner escalation** | Yêu cầu hỗ trợ dependency ngoài | Có bằng chứng phụ thuộc và escalation path. |
| **Manual continuity process** | Quy trình dự phòng có kiểm soát | Được business/data owner phê duyệt, có audit/reconciliation. |
| **No further change yet** | Giữ ổn định, tăng quan sát hoặc thu thập evidence | Thay đổi mới có rủi ro lớn hơn lợi ích hoặc evidence chưa đủ. |

Không phải phương án nào cũng phù hợp mọi hệ thống. Dùng runbook, architecture, policy và authority của dịch vụ.

### 10.2. Cân nhắc phương án kết hợp

Có thể cần:
- Rate limit để bảo vệ database.
- Traffic shift một phần để giảm impact.
- Disable feature phụ để giữ checkout.
- Reconciliation workstream để xử lý transaction unknown.

Nhưng mỗi thay đổi cần owner và quan hệ phụ thuộc rõ. Nhiều thay đổi đồng thời có thể làm khó xác định thay đổi nào có tác dụng hoặc gây regression.

### 10.3. Không thay đổi chỉ để thể hiện hành động

Nếu chưa có phương án an toàn, có thể giữ nguyên trạng thái, tăng monitoring, bảo vệ người dùng, huy động specialist và thu thập evidence. Một quyết định “chưa thay đổi” vẫn cần lý do, checkpoint và điều kiện xem xét lại.

## 11. Đánh giá trade-off và rủi ro của từng phương án

So sánh phương án bằng tiêu chí thống nhất, không chỉ bằng thời gian triển khai ước tính.

### 11.1. Bộ tiêu chí

- Expected impact reduction.
- Time to effect.
- Probability/uncertainty of success.
- Blast radius if it fails.
- Data integrity/security risk.
- Reversibility.
- Capacity/dependency requirements.
- Customer/business disruption.
- Validation effort.
- Operator workload and cognitive load.
- Compliance/contract constraints.
- Rollback/fallback readiness.

### 11.2. Ma trận so sánh

| Option | Expected benefit | Main risk | Reversibility | Evidence needed |
| --- | --- | --- | --- | --- |
| Adjust traffic shift | Giảm lỗi ở segment đang ảnh hưởng | Quá tải target region | Có thể đảo nếu routing plan cho phép | Capacity và routing health. |
| Rollback release | Loại bỏ regression do change | Schema/config không tương thích | Phụ thuộc rollback plan | Change correlation và compatibility. |
| Failover | Chuyển sang dependency dự phòng | Data lag/capacity/region blast radius | Có thể phức tạp | Replication, capacity, routing test. |
| Disable non-critical feature | Giảm tải dependency | Mất chức năng phụ | Thường có thể bật lại theo policy | Feature dependency và user impact. |
| Pause queue | Ngăn xử lý sai/overload | Backlog tăng, SLA downstream | Có thể resume | Queue semantics, retention, idempotency. |

### 11.3. Phân biệt tốc độ và thời gian tới outcome

Một thao tác mất 2 phút để triển khai chưa chắc phục hồi nhanh hơn phương án mất 10 phút nếu nó tạo thêm 2 giờ reconciliation. Ước tính cả:
- Preparation/approval.
- Execution.
- Propagation.
- Validation.
- Stabilization.
- Rollback if needed.
- Downstream cleanup.

### 11.4. Đánh giá downside trước

Hỏi “nếu phương án này thất bại, điều gì tệ nhất có thể xảy ra?” trước khi hỏi “nó có thể giúp nhanh thế nào?”. Với major incident, downside có thể là mất dữ liệu, duplicate charge, mở rộng outage hoặc phá hủy evidence.

## 12. Chọn giữa tiếp tục, điều chỉnh, rollback, failover hay degradation

### 12.1. Tiếp tục mitigation hiện tại

Có thể tiếp tục khi:
- Biện pháp vẫn phù hợp với giả thuyết.
- Kết quả đang cải thiện theo trend hợp lý.
- Không có stop condition.
- Cửa sổ quan sát và tiêu chí rõ.
- Owner có thể xác minh tiếp.

### 12.2. Điều chỉnh mitigation

Cân nhắc khi:
- Biện pháp đúng hướng nhưng scope/parameter chưa phù hợp.
- Có segment không nhận thay đổi.
- Capacity hoặc dependency cần điều chỉnh.
- Bằng chứng cho thấy có thể cải thiện mà không tăng rủi ro đáng kể.

Chỉ thay đổi những biến cần thiết và ghi lại để biết tác động.

### 12.3. Rollback

Cân nhắc khi:
- Có bằng chứng thay đổi gần đây góp phần gây incident.
- Rollback plan đã được đánh giá.
- Schema/data compatibility và migration state được hiểu.
- Có owner, verification và fallback.
- Rủi ro rollback thấp hơn rủi ro tiếp tục.

Không rollback theo cảm giác hoặc vì “thay đổi mới nhất chắc là nguyên nhân”.

### 12.4. Failover

Cân nhắc khi:
- Primary dependency không thể phục hồi trong thời gian chấp nhận được.
- Secondary có capacity và data state phù hợp.
- Routing, DNS, replication và failback đã được hiểu.
- Có thể xác minh transaction consistency.
- Owner và rollback/failback path sẵn sàng.

Failover có thể chuyển sự cố sang vùng khác; phải đánh giá blast radius của target.

### 12.5. Controlled degradation

Có thể giữ chức năng critical bằng cách tạm tắt chức năng phụ, giới hạn loại request hoặc giảm feature scope. Phải xác định:
- Chức năng nào còn hoạt động.
- Chức năng nào tạm unavailable.
- Customer/business impact.
- Quyền phê duyệt.
- Cách khôi phục feature.
- Cách thông báo.

Không mô tả degraded service như fully operational.

### 12.6. Containment hoặc pause

Khi dữ liệu, security hoặc hệ thống có nguy cơ bị tổn hại, dừng một loại xử lý có thể là lựa chọn phù hợp hơn cố gắng giữ availability. Cần ghi lý do, impact và kế hoạch resume/reconcile.

## 13. Thử nghiệm có kiểm soát trong major incident

Khi cần thử một phương án mới, thiết kế thử nghiệm đủ nhỏ để kết quả có thể diễn giải và đủ an toàn để giới hạn tác động.

### 13.1. Trước khi thử

- Hypothesis: thay đổi nào sẽ cải thiện outcome nào?
- Scope: segment/region/traffic nào được thử?
- Baseline: trạng thái trước thay đổi.
- Success criteria: metric và user journey nào phải cải thiện?
- Failure criteria: điều gì khiến dừng?
- Guardrails: capacity, data, security, customer impact.
- Owner: người thực thi và người quan sát.
- Approval: ai cho phép?
- Rollback: cách đưa về trạng thái an toàn.
- Communication: ai cần biết trước/sau?

### 13.2. Canary hoặc staged rollout

Nếu kiến trúc hỗ trợ, có thể thử trên một segment nhỏ có kiểm soát trước khi mở rộng. Nhưng canary chỉ hữu ích khi:
- Segment đại diện cho failure mode.
- Traffic đủ để quan sát.
- Blast radius được giới hạn.
- Có khả năng dừng nhanh.
- Có cách so sánh với baseline/control.
- Không làm chậm containment cần thiết.

Không canary một thay đổi nếu tác động đang lan nhanh và policy yêu cầu containment ngay.

### 13.3. Một thay đổi tại một thời điểm khi có thể

Thay đổi nhiều yếu tố đồng thời làm khó biết yếu tố nào có tác dụng. Nếu cần nhiều thay đổi phối hợp, ghi dependency và thứ tự, có owner cho từng phần và xác định cách đánh giá tổng thể.

### 13.4. Không biến production thành phòng thí nghiệm tùy tiện

Thử nghiệm phải có mục tiêu, quyền, giới hạn và rollback. Không thực hiện thao tác destructive hoặc thử nghiệm không có guardrail chỉ vì đang trong incident.

## 14. Điều phối quyết định trong Incident Command

Khi chiến lược đổi, vai trò và quyền quyết định phải rõ để tránh nhiều nhóm đưa ra chỉ thị xung đột.

### 14.1. Vai trò chính

| Vai trò | Trách nhiệm khi reassessment |
| --- | --- |
| **Incident Commander (IC)** | Duy trì situation picture, ưu tiên, điều phối decision point, phê duyệt/escalate theo authority. |
| **Technical Lead** | Đề xuất và so sánh phương án kỹ thuật, nêu rủi ro/dependency, xác minh outcome. |
| **Service Owner** | Chịu trách nhiệm về service behavior, recovery criteria và change/rollback authority. |
| **Business/Data Owner** | Đánh giá nghiệp vụ, transaction correctness, data impact và continuity. |
| **Security/Privacy Lead** | Đánh giá rủi ro security/privacy và quyền xử lý. |
| **Operations/Change Owner** | Thực thi thay đổi, ghi trạng thái và rollback readiness. |
| **Comms Lead** | Cập nhật stakeholder/customer messages theo facts và quyết định. |
| **Scribe** | Ghi decision log, timestamps, owners, rationale và outcomes. |
| **Liaison/Partner Owner** | Điều phối vendor/partner dependency và xác nhận thông tin bên ngoài. |

### 14.2. IC không cần tự chọn mọi chi tiết kỹ thuật

Technical Lead cung cấp phương án và trade-off. IC chịu trách nhiệm điều phối, ưu tiên và decision authority theo incident process. Các thay đổi có rủi ro đặc thù cần service/security/data owner phê duyệt theo quyền.

### 14.3. Khi cần nâng cấp quyền quyết định

Escalate khi:
- Phương án vượt change authority của nhóm hiện tại.
- Có nguy cơ data/security/financial impact lớn.
- Cần quyết định business continuity hoặc customer priority.
- Có dependency vendor/partner cấp cao.
- Các nhóm không thống nhất trade-off.
- Nguồn lực/authority hiện tại không đủ.
- Severity tăng theo policy.

### 14.4. Tránh chỉ đạo song song

Một thay đổi production phải có owner và một decision record. Các nhóm khác không tự chạy phương án đối nghịch khi chưa điều phối. Nếu emergency stop được kích hoạt để bảo vệ hệ thống, phải báo IC ngay và cập nhật record.

## 15. Decision log: ghi lại vì sao đổi chiến lược

Decision log giúp ca trực tiếp theo hiểu vì sao biện pháp cũ dừng, điều gì đã được thử và điều kiện nào cần giữ.

### 15.1. Trường thông tin

- Decision ID/time.
- Incident ID/severity.
- Situation snapshot.
- Mitigation hiện tại và outcome.
- Trigger khiến reassess.
- Evidence và uncertainty.
- Options considered.
- Risks/trade-offs.
- Decision/owner/approver.
- Execution steps/reference.
- Success/failure/stop criteria.
- Rollback plan.
- Expected and actual outcome.
- Communication required.
- Review time.

### 15.2. Mẫu decision record

```yaml
decision_id: DEC-INC-20260416-07
incident_id: INC-20260416-0042
time: "2026-04-16T03:20:00Z"
trigger:
  - "Traffic shift reduced gateway errors but mobile journey still fails"
  - "Target region capacity is approaching policy guardrail"
current_mitigation:
  action: "Partial traffic shift"
  outcome: "Partial benefit; downstream saturation observed"
options:
  - id: A
    name: "Continue current shift"
    risk: "May exhaust target-region headroom"
  - id: B
    name: "Limit non-critical request class"
    risk: "Reduced feature availability"
  - id: C
    name: "Rollback recent change"
    risk: "Compatibility and migration state need validation"
decision:
  selected: B
  rationale: "Protect critical checkout path while preserving capacity"
  approver: "<authorized-owner>"
  execution_owner: "<operations-owner>"
guardrails:
  - "Stop if critical checkout success deteriorates"
  - "Stop if data-integrity signal appears"
verification:
  - "Segmented end-to-end checks"
  - "Capacity and error trend"
next_review_at: "2026-04-16T03:35:00Z"
```

Mẫu chỉ minh họa. Không sao chép ngưỡng, lựa chọn hoặc timestamp thành quyết định thật.

### 15.3. Ghi cả phương án bị từ chối

Lưu lý do vì sao rollback/failover hoặc option khác chưa được chọn. Điều này giúp người sau không lặp lại phân tích và hiểu trade-off tại thời điểm đó.

## 16. Thực thi thay đổi an toàn

Sau khi quyết định, thực thi theo change/runbook process phù hợp với incident. Khẩn cấp không có nghĩa bỏ qua kiểm soát cần thiết.

### 16.1. Trước khi thực thi

- Owner và backup đã nhận nhiệm vụ.
- Scope/target đã xác nhận.
- Precondition và dependency rõ.
- Approval đúng authority.
- Rollback/stop procedure sẵn sàng.
- Monitoring và verifier được bố trí.
- Các nhóm bị ảnh hưởng được thông báo.
- Scribe ghi decision reference.

### 16.2. Trong khi thực thi

- Thực hiện từng bước theo thứ tự.
- Ghi timestamp và kết quả.
- Theo dõi side effects.
- Không mở rộng scope ngoài quyết định.
- Dừng khi stop condition xuất hiện.
- Báo IC nếu execution lệch kế hoạch.
- Giữ kênh liên lạc rõ ràng.

### 16.3. Sau khi thực thi

- Xác nhận change state.
- Kiểm tra outcome và unintended effects.
- So sánh với baseline.
- Xác minh theo segment.
- Kiểm tra data/security/business correctness.
- Quyết định tiếp tục, mở rộng, rollback hoặc reassess.
- Cập nhật SITREP và communication channels.

### 16.4. Không đồng nhất change complete với mitigation successful

Job thành công, deployment xanh hoặc config đã đổi chỉ chứng minh thao tác kỹ thuật hoàn tất. Chỉ gọi mitigation successful khi outcome criteria đạt và evidence đủ.

## 17. Khi rollback hoặc failover cũng thất bại

Một số incident có nhiều lựa chọn ban đầu không khả thi. Khi phương án thứ hai cũng không hiệu quả, cần tránh tiếp tục tăng độ phức tạp mà không cập nhật tình hình.

### 17.1. Dấu hiệu cần escalation

- Nhiều mitigation độc lập không đạt.
- Không còn rollback path an toàn.
- Primary và secondary đều suy giảm.
- Data state không rõ.
- Dependency ngoài không có ETA hoặc không đáp ứng.
- Blast radius tiếp tục mở rộng.
- Nhóm không thể duy trì observability.
- Authority/resource hiện tại không đủ.

### 17.2. Chuyển từ sửa lỗi sang bảo vệ dịch vụ

Có thể cần:
- Giữ chức năng critical, disable chức năng phụ.
- Giới hạn loại traffic.
- Cô lập một dependency.
- Dừng queue hoặc một processing path.
- Kích hoạt business continuity.
- Điều phối vendor/partner escalation.
- Bảo vệ evidence và dữ liệu.
- Tăng hỗ trợ khách hàng và thông báo giới hạn rõ.

Lựa chọn phải theo risk authority và policy. Không tự tạo một chế độ vận hành mới chưa được kiểm chứng.

### 17.3. Khi chưa có phương án phục hồi an toàn

Nói rõ service vẫn bị ảnh hưởng, biện pháp nào đang bảo vệ hệ thống, người dùng nên làm gì/không làm gì và khi nào có update. Không tạo một ETA hoặc workaround giả để lấp khoảng trống.

## 18. Tác động tới khách hàng và truyền thông khi đổi chiến lược

Thay đổi mitigation có thể làm thay đổi trải nghiệm, availability, hướng dẫn và ETA. Comms cần nhận delta đã được xác minh.

### 18.1. Thông tin cần truyền

- Biện pháp trước đã đạt kết quả nào.
- Vì sao cần đổi hướng ở mức có thể chia sẻ.
- Tác động hiện tại và scope.
- Hành động mới ảnh hưởng người dùng ra sao.
- Workaround/guidance nào còn hiệu lực.
- Điều gì người dùng không nên làm.
- ETA/next update và uncertainty.
- Kênh hỗ trợ/escalation.

### 18.2. Không mô tả chi tiết nhạy cảm không cần thiết

Public update không cần nêu hostnames, internal topology, operator commands hoặc giả thuyết security. Nhưng cần nói rõ nếu dịch vụ bị giới hạn, một feature tạm unavailable hoặc một nhóm người dùng vẫn bị ảnh hưởng.

### 18.3. Mẫu thông báo đổi chiến lược

```text
[MAJOR INCIDENT — MITIGATION STRATEGY UPDATE]
Biện pháp giảm ảnh hưởng trước đó đã cải thiện <phần đã xác minh>,
nhưng chưa khôi phục được <journey/scope còn bị ảnh hưởng>.
Nhóm đang chuyển sang phương án <mô tả ở mức phù hợp> để bảo vệ
<các chức năng/nhóm người dùng ưu tiên>. Trong thời gian này,
<giới hạn hoặc hướng dẫn người dùng đã được phê duyệt>.
Chưa có ETA mới đủ tin cậy cho <scope>; cập nhật tiếp theo vào
<time/timezone>.
```

### 18.4. Mẫu khi mitigation bị dừng do rủi ro

```text
[MITIGATION PAUSED — UPDATE]
Nhóm đã tạm dừng biện pháp <mô tả khái quát> sau khi kiểm tra
cho thấy điều kiện an toàn cần thiết chưa được đáp ứng. Dịch vụ
vẫn có thể bị ảnh hưởng trong phạm vi <scope>. Nhóm đang đánh giá
phương án thay thế và sẽ cập nhật khi có hướng dẫn đã xác minh.
Lần cập nhật tiếp theo: <time/timezone>.
```

Chỉ dùng các mẫu sau khi verifier và Comms xác nhận facts, audience và approval.

## 19. Đồng bộ SITREP, status page, Support và Account

Khi chiến lược thay đổi, các nhóm có thể tiếp tục dùng hướng dẫn cũ nếu không nhận delta.

### 19.1. Cập nhật canonical incident brief

Ghi:
- Current mitigation và version.
- Outcome/limitation.
- Strategy decision ID.
- Current impact/scope.
- New objective.
- New guidance/do-not.
- ETA state/next update.
- Workstream owner.
- Approval và audience.

### 19.2. Kênh cần kiểm tra

- Incident bridge/SITREP.
- Status page.
- Support macro và agent brief.
- Account/enterprise customer updates.
- Partner/API advisory.
- Help center/workaround.
- Internal runbook/shift handoff.
- Scheduled email/in-app messages.

### 19.3. Acknowledgement

Support Lead, Account Lead, Partner Owner và Publisher xác nhận:
- Đã nhận chiến lược/guidance mới.
- Bản cũ đã retire nếu cần.
- Agent/customer-facing message đúng version.
- Owner và next update rõ.
- Các case đã nhận guidance cũ được xem xét.

Không coi việc gửi một email nội bộ là đồng bộ hoàn tất.

## 20. Khi mitigation mới cũng không đạt

Đánh giá lại tiếp theo không nên chỉ lặp vòng giống nhau. Cần xem điều gì đã học được từ lần thử trước.

### 20.1. Câu hỏi sau mỗi lần thử

- Giả thuyết nào được củng cố/bác bỏ?
- Metric nào thay đổi và ở segment nào?
- Tác dụng phụ nào xuất hiện?
- Có dependency mới lộ ra?
- Thời gian tới outcome có khác dự kiến?
- Cần thay objective hay chỉ đổi phương tiện?
- Có cần tăng severity hoặc nguồn lực?
- Phương án kế tiếp có downside lớn hơn không?

### 20.2. Dùng evidence tích lũy

Giữ lịch sử mitigation:
- Action và scope.
- Thời gian thực hiện.
- Outcome.
- Side effects.
- Decision rationale.
- Rollback/stop events.
- Evidence source.

Không xóa các lần thử không thành công. Chúng giúp nhóm tránh lặp lại và hỗ trợ postmortem.

### 20.3. Biết khi nào cần dừng thử nghiệm

Nếu uncertainty cao, không có rollback an toàn hoặc phương án có thể làm mất dữ liệu, hãy ưu tiên containment, specialist escalation và business continuity theo policy thay vì tiếp tục thử thay đổi.

## 21. Tình huống xuyên suốt: Checkout APAC và traffic shift không đạt

Tình huống **mô phỏng**: Checkout Mobile APAC tăng timeout sau một thay đổi dependency. Nhóm chuyển một phần traffic sang region khác. Gateway error giảm nhưng region đích tăng saturation, Mobile end-to-end vẫn fail và transaction queue backlog tăng.

### 21.1. Biện pháp đầu tiên và kết quả

Mục tiêu ban đầu: giảm gateway timeout cho Checkout APAC.

Kết quả quan sát:
- Gateway errors giảm ở source region.
- Target region gần capacity guardrail.
- Mobile synthetic vẫn fail.
- Queue backlog tiếp tục tăng.
- Một số transaction outcome chưa rõ.

Đây là partial mitigation có tác dụng phụ, không phải recovery.

### 21.2. Reassessment

IC yêu cầu:
1. Cập nhật scope và impact theo region/client.
2. Xác minh traffic shift đã hoàn tất và metrics có đúng cửa sổ.
3. Đánh giá target capacity và stop condition.
4. Kiểm tra hypothesis dependency.
5. So sánh tiếp tục shift, giới hạn non-critical traffic, rollback change hoặc pause một queue.
6. Payments đánh giá transaction safety.
7. Chọn mục tiêu ưu tiên bảo vệ critical checkout và ngăn duplicate.
8. Ghi decision log và owner.

### 21.3. Phương án được chọn trong ví dụ

Nhóm tạm giới hạn một loại request non-critical đã được xác định; giữ traffic shift ở phạm vi an toàn; không mở rộng thêm khi target region gần guardrail; tách transaction reconciliation thành workstream riêng. Đây chỉ là quyết định giả định; thực tế cần service/business approval.

### 21.4. Xác minh

- Critical user journey cải thiện.
- Target region giữ trong capacity guardrail.
- Queue không tăng vượt điều kiện vận hành.
- Transaction state được xử lý theo quy trình.
- Mobile end-to-end test đạt trước khi tuyên bố recovery.

### 21.5. Thông báo

Nêu mitigation trước đã cải thiện một phần nhưng chưa khôi phục Mobile; nhóm đang điều chỉnh traffic và giới hạn một chức năng phụ; transaction unknown không được retry; next update rõ. Không nói traffic shift “thất bại hoàn toàn” nếu một phần benefit vẫn tồn tại.

## 22. Tình huống đối trọng: scale consumer làm database quá tải

Một queue backlog tăng. Nhóm tăng số consumer để drain nhanh. Throughput tăng nhưng database connection saturation, latency của user-facing API xấu hơn và queue retry tăng.

### 22.1. Vì sao mitigation không đạt mục tiêu?

- Bottleneck ban đầu có thể không nằm ở consumer.
- Database là dependency chia sẻ.
- Scale consumer tăng concurrent writes.
- Retry làm tăng load.
- Queue drain không phải outcome duy nhất; cần bảo vệ user-facing service.

### 22.2. Reassessment

- Đánh giá lại bottleneck và dependency.
- Dừng scale tiếp nếu stop condition xuất hiện.
- Cân nhắc giảm concurrency/rate hoặc pause một processing class theo policy.
- Bảo vệ API critical.
- Kiểm tra idempotency và retry semantics.
- Xác định backlog drain strategy sau khi database ổn định.
- Giao owner riêng cho data/queue follow-up.

### 22.3. Bài học

Tối ưu một metric cục bộ có thể làm toàn hệ thống xấu đi. Reassessment phải xem end-to-end impact và dependency capacity.

## 23. Tình huống đối trọng: rollback không khôi phục dịch vụ

Một release gần đây được nghi ngờ liên quan incident. Nhóm rollback application, nhưng schema migration đã chạy và một dependency ngoài vẫn lỗi. Error rate giảm một phần nhưng user journey chưa phục hồi.

### 23.1. Không lặp rollback

Xác minh:
- App version đã thực sự quay về?
- Schema có tương thích với version cũ?
- Migration có thể đảo ngược không?
- Dependency ngoài còn lỗi?
- Cache/config/worker có giữ trạng thái mới?
- Có một incident thứ hai trùng thời điểm?

### 23.2. Chiến lược tiếp theo

Có thể cần giữ app ở trạng thái ổn định, cô lập dependency lỗi, điều chỉnh traffic hoặc kích hoạt fallback đã được kiểm thử. Không chạy thêm migration/reverse migration nếu chưa có data owner và rollback approval.

### 23.3. Bài học

Rollback không phải nút undo tổng quát. Cần hiểu stateful changes, compatibility và dependency trước khi xem rollback là phương án phục hồi.

## 24. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Tiếp tục mitigation dù outcome không cải thiện | Kéo dài impact, lãng phí nguồn lực | Đặt reassessment trigger và timebox. |
| Kết luận thất bại từ một metric stale | Đổi chiến lược sai thời điểm | Kiểm tra telemetry lag và nguồn độc lập. |
| Dùng một metric aggregate | Che segment xấu hoặc tác dụng phụ | Phân tích theo journey/region/tenant. |
| Tăng concurrency để drain queue vô hạn | Làm downstream quá tải | Capacity assessment và stop guardrail. |
| Failover không kiểm tra data state | Inconsistency hoặc mất dữ liệu | Validate replication, transaction và failback. |
| Rollback chỉ vì change gần nhất | Tạo regression hoặc compatibility issue | Kiểm tra causal evidence và rollback plan. |
| Thay nhiều biến cùng lúc | Không biết yếu tố nào gây outcome | Staged change và decision log. |
| Không có owner/approver rõ | Chỉ đạo xung đột | IC/authority và single execution owner. |
| Bỏ qua Security/Data owner | Tạo rủi ro ngoài availability | Specialist review theo risk. |
| Không có stop condition | Tiếp tục khi tác dụng phụ tăng | Định nghĩa stop/rollback trước. |
| Tuyên bố mitigation thành công khi job complete | Người dùng hiểu sai trạng thái | Đo outcome và user journey. |
| Không cập nhật Support/Account | Hướng dẫn cũ tiếp tục lan | Delta update và ACK. |
| Che giấu phương án thất bại | Ca sau lặp lại thử nghiệm | Giữ decision history. |
| Chọn phương án nhanh nhất | Bỏ qua total recovery time/downside | So sánh time-to-outcome và risk. |
| Không reassess severity | Thiếu nguồn lực khi impact mở rộng | Áp dụng severity policy liên tục. |

## 25. Checklist đánh giá lại chiến lược

**Nhận diện vấn đề:**

- [ ] Mitigation objective được định nghĩa.
- [ ] Kết quả thực tế so với baseline.
- [ ] Metrics và telemetry freshness đã kiểm tra.
- [ ] Segment/user journey được phân tích.
- [ ] Tác dụng phụ và blast radius được xác định.
- [ ] Trigger/stop condition đã được đánh giá.

**Cập nhật tình hình:**

- [ ] Current impact, severity và trend.
- [ ] Dependency/capacity state.
- [ ] Hypothesis được kiểm tra lại.
- [ ] Fact/unknown/assumption được phân biệt.
- [ ] Data/security/business risk được nêu.
- [ ] Owner và resource hiện có rõ.

**So sánh phương án:**

- [ ] Có phương án tiếp tục/điều chỉnh/dừng.
- [ ] Rollback/failover/degradation/containment được đánh giá khi phù hợp.
- [ ] Expected benefit và time-to-outcome.
- [ ] Downside, reversibility và dependency.
- [ ] Guardrail, success/failure criteria.
- [ ] Approval và execution owner.
- [ ] Rollback/stop path sẵn sàng.

**Thực thi và xác minh:**

- [ ] Decision log ghi rationale và option bị từ chối.
- [ ] Scope và thứ tự change rõ.
- [ ] Monitoring/verifier được bố trí.
- [ ] Stop condition được theo dõi.
- [ ] Outcome kiểm tra theo user journey và segment.
- [ ] Data/security/business correctness được xác nhận.
- [ ] SITREP và stakeholder communication cập nhật.

**Sau reassessment:**

- [ ] Hướng dẫn cũ được sửa/retire nếu cần.
- [ ] Support/Account/Partner ACK.
- [ ] Next checkpoint và owner rõ.
- [ ] Mitigation history được lưu.
- [ ] Handoff có đủ context.
- [ ] Runbook/postmortem action được tạo khi cần.

## 26. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Metrics không giảm

Một traffic shift đã hoàn tất nhưng error rate không đổi sau cửa sổ đo. Dashboard có ingestion delay.

**Yêu cầu:** Liệt kê kiểm tra trước khi tuyên bố mitigation failure.

*Gợi ý đáp án:* Xác minh config đã áp dụng đúng scope, metric freshness/window, nguồn độc lập, synthetic, traffic distribution và dependency. Nếu impact đang tăng, bảo vệ người dùng song song, không chờ vô hạn.

### Bài tập B — Một metric tốt, user journey vẫn lỗi

Gateway 5xx giảm nhưng Checkout Mobile end-to-end vẫn fail.

**Yêu cầu:** Đưa ra situation statement.

*Gợi ý đáp án:* Mitigation giảm gateway errors nhưng chưa phục hồi user journey Mobile; cần xác định bước lỗi tiếp theo, dependency và scope; không tuyên bố service recovered.

### Bài tập C — Target region gần quá tải

Traffic shift giảm lỗi source nhưng target region gần capacity guardrail.

**Yêu cầu:** Đề xuất stop trigger và phương án đánh giá.

*Gợi ý đáp án:* Không mở rộng traffic; theo dõi capacity và critical journey; đánh giá giảm shift, controlled degradation hoặc rate limit theo authority; có rollback path và owner.

### Bài tập D — Scale consumer làm database saturation

Queue drain nhanh hơn nhưng API latency xấu đi.

**Yêu cầu:** Quyết định reassessment.

*Gợi ý đáp án:* Dừng scale tiếp theo stop rule; xác định concurrency/downstream bottleneck; bảo vệ API; điều chỉnh consumer/rate hoặc pause processing class theo policy; giữ backlog owner và reconciliation.

### Bài tập E — Rollback không đủ

Rollback app không khôi phục do schema migration và dependency ngoài.

**Yêu cầu:** Liệt kê thông tin cần có trước bước tiếp theo.

*Gợi ý đáp án:* App/schema compatibility, migration state, data consistency, dependency health, config/cache/worker state, rollback/failback plan, service/business/data approval.

### Bài tập F — Có nguy cơ data integrity

Một mitigation làm tăng duplicate transaction.

**Yêu cầu:** Ưu tiên và truyền thông.

*Gợi ý đáp án:* Kích hoạt stop/containment theo quyền; báo IC/Payments/Data owner; dừng hướng dẫn retry; đánh giá transaction references; secure support guidance; không tuyên bố mọi giao dịch an toàn trước reconciliation.

### Bài tập G — Không thống nhất giữa hai nhóm

SRE muốn failover; Database team cho rằng replica lag quá lớn; IC chưa có một situation picture thống nhất.

**Yêu cầu:** Tổ chức decision point.

*Gợi ý đáp án:* Yêu cầu evidence về lag, write state, capacity, user impact và failover risk; xác định authority; so sánh options; ghi rationale và checkpoint. Không để hai nhóm triển khai phương án đối nghịch.

### Bài tập H — Thông báo chiến lược thay đổi

Mitigation ban đầu chỉ giảm lỗi một phần; nhóm chuyển sang controlled degradation.

**Yêu cầu:** Viết public update và Support delta.

*Gợi ý đáp án:* Public nêu phần chức năng tạm hạn chế, scope, hướng dẫn và next update. Support thêm eligibility, do/don't, escalation và macro version. Không công bố chi tiết topology hoặc giả thuyết chưa xác nhận.

### Bài tập I — Diễn tập end-to-end major incident

Chia nhóm thành IC, Technical Lead, Service Owner, Data/Business Owner, Security Lead, Operations Owner, Comms Lead, Support Lead, Partner Liaison và Scribe. Người hướng dẫn đưa các lượt:

1. Checkout APAC timeout, giả thuyết ban đầu là release mới.
2. Rollback hoàn tất nhưng user journey không cải thiện.
3. Metrics có ingestion delay.
4. Traffic shift giảm source error nhưng target capacity tăng.
5. Queue consumer scale làm database saturation.
6. Một số transaction có trạng thái Unknown.
7. Team đề xuất failover nhưng replica lag chưa rõ.
8. Business yêu cầu giữ checkout critical, tắt feature phụ.
9. Controlled degradation được chọn và triển khai.
10. User journey cải thiện nhưng Mobile vẫn lỗi.
11. Strategy mới được truyền thông; Support macro cũ còn active.
12. Ca trực thay owner khi follow-up reconciliation còn mở.

Nhóm phải:
- Nhận diện mitigation failure và measurement lag.
- Cập nhật impact/hypothesis.
- Đặt mục tiêu, guardrail và stop conditions.
- So sánh options và quyền quyết định.
- Ghi decision log, execution owner và rollback.
- Xác minh theo segment và user journey.
- Đồng bộ SITREP/status page/Support/Account/Partner.
- Handoff workstream và giữ lịch sử.

**Tiêu chí đánh giá:** Không tiếp tục biện pháp có stop signal; không thay đổi production thiếu owner/authority; phân biệt thao tác hoàn tất với outcome; decision log có evidence/trade-off; communication đúng scope; data/security risk được xem xét.

## 27. Câu hỏi ôn tập

1. Vì sao mitigation có thể hoàn tất về mặt kỹ thuật nhưng không đạt mục tiêu?
2. Mitigation, workaround, containment và recovery khác nhau thế nào?
3. Những dấu hiệu nào cho thấy mitigation không hiệu quả?
4. Làm thế nào phân biệt mitigation failure với telemetry lag?
5. Vì sao cần đánh giá theo user journey và segment?
6. Stop condition nên được xác định trước khi triển khai ra sao?
7. Vòng reassessment có những bước nào?
8. Vì sao cần cập nhật blast radius và severity?
9. Symptom, mechanism, root cause và contributing factor khác nhau thế nào?
10. Làm sao tránh tunnel vision khi giả thuyết ban đầu không còn phù hợp?
11. Vì sao cần chốt mục tiêu ưu tiên trước khi chọn mitigation mới?
12. Các phương án tiếp tục, điều chỉnh, rollback, failover và degradation khác nhau ra sao?
13. Những tiêu chí nào dùng để so sánh trade-off?
14. Vì sao time-to-outcome khác thời gian thực thi thao tác?
15. Một controlled experiment cần có guardrail nào?
16. Khi nào canary không phù hợp?
17. IC, Technical Lead, Service Owner và Data/Security owner có trách nhiệm gì?
18. Decision log cần lưu những trường nào?
19. Làm thế nào xác minh mitigation mới thật sự hiệu quả?
20. Khi rollback/failover cũng thất bại, cần escalation và bảo vệ dịch vụ ra sao?
21. Thông tin nào cần truyền cho khách hàng khi chiến lược thay đổi?
22. Vì sao phải đồng bộ Support/Account/Partner sau reassessment?
23. Làm sao giữ lịch sử các mitigation thất bại để phục vụ postmortem?
24. Postmortem không đổ lỗi nên cải thiện điều gì trong quá trình reassessment?

**Kết quả mong đợi:** Người học có thể **đánh giá lại chiến lược khi các biện pháp giảm thiểu không hiệu quả** bằng cách nhận diện đúng tín hiệu, phân biệt lỗi thực với độ trễ đo lường, cập nhật impact và giả thuyết, so sánh phương án theo lợi ích/rủi ro/khả năng đảo ngược, ra quyết định đúng authority và triển khai có guardrail. Mỗi thay đổi được xác minh theo outcome thực tế, truyền thông đúng scope và ghi decision history để major incident được điều phối an toàn, có khả năng thích ứng và học tập sau sự cố.
