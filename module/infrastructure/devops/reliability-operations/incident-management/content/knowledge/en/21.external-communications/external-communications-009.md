# Thông báo phục hồi và phần công việc còn tiếp tục xử lý

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt mitigation, partial recovery, service recovery, stable recovery, resolution và incident closure.
2. Xác định tiêu chí và bằng chứng cần thiết trước khi thông báo một dịch vụ hoặc hành trình đã phục hồi.
3. Công bố đúng phạm vi phục hồi theo component, region, client, tenant và user journey; tránh tuyên bố “mọi thứ đã bình thường” khi chỉ một phần được xác minh.
4. Nêu rõ công việc còn tiếp tục sau khi dịch vụ hoạt động lại, như backlog drain, transaction reconciliation, data repair, partner callback, security review hoặc follow-up.
5. Gán owner, trạng thái, mức ảnh hưởng, ETA hoặc next update cho từng workstream còn mở.
6. Viết thông báo phục hồi phù hợp cho status page, Customer Support, Account Management, merchant, enterprise customer và partner.
7. Xử lý các trạng thái chuyển tiếp, phục hồi từng phần, theo dõi ổn định, tái phát, rollback và mở lại incident.
8. Đồng bộ thông điệp, macro, help article, account update và lịch sử audit; retire hướng dẫn cũ đúng thời điểm.
9. Trả lời câu hỏi về dữ liệu, giao dịch hoặc công việc còn tồn đọng mà không suy diễn ngoài bằng chứng và thẩm quyền.
10. Đánh giá chất lượng thông báo phục hồi và cải tiến recovery criteria, runbook, ownership và postmortem không đổ lỗi.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **thông báo phục hồi chính xác và quản lý minh bạch phần công việc vẫn tiếp tục sau khi dịch vụ hoạt động trở lại**.

> **Nguyên tắc:** Chỉ tuyên bố phần nào đã phục hồi khi có bằng chứng cho đúng scope và tiêu chí. Phần việc còn mở phải có trạng thái, owner và cách cập nhật riêng. “Dịch vụ đã phục hồi” không đồng nghĩa “mọi tác động đã được xử lý” hoặc “incident đã đóng”.

Các incident ID, tên dịch vụ, số liệu, mốc giờ, trạng thái và tổ chức trong bài là **ví dụ giả định để đào tạo**. Không xem chúng là SLA, policy hoặc hướng dẫn vận hành trực tiếp. Tiêu chí recovery, thẩm quyền công bố và nghĩa vụ thông báo thực tế phải theo quy định của tổ chức, hợp đồng và service owner.

---

## 1. Vì sao thông báo phục hồi cần nói cả điều đã xong và điều còn mở?

Khi người dùng thấy dịch vụ hoạt động trở lại, họ cần biết có thể tiếp tục công việc hay không. Tuy nhiên, một incident có thể để lại những việc chưa hoàn tất: giao dịch cần đối soát, webhook còn backlog, dữ liệu cần kiểm tra, một nhóm tenant vẫn bị ảnh hưởng hoặc security review chưa kết thúc.

Nếu thông báo chỉ nói “dịch vụ đã phục hồi”, người nhận có thể hiểu rằng mọi giao dịch đều đã xử lý, dữ liệu đã đầy đủ và không còn rủi ro. Nếu thông báo chỉ nói “incident vẫn đang xử lý”, người dùng lại có thể nghĩ dịch vụ vẫn không sử dụng được dù hành trình chính đã hoạt động.

Thông báo tốt cần trả lời hai nhóm câu hỏi:

- **Điều gì đã phục hồi?** Phần nào, ở đâu, cho ai, dựa trên bằng chứng nào và từ thời điểm nào?
- **Điều gì còn tiếp tục?** Công việc nào còn mở, có ảnh hưởng người dùng hay không, ai phụ trách và khi nào có thông tin tiếp?

### 1.1. Tránh hai cách diễn đạt gây hiểu nhầm

**Tuyên bố quá rộng:**

> “Checkout đã phục hồi hoàn toàn.”

Trong khi Web đã hoạt động, Mobile vẫn lỗi và transaction reconciliation chưa xong.

**Giữ trạng thái outage quá lâu:**

> “Checkout vẫn đang gián đoạn.”

Trong khi Web đã đạt recovery criteria, chỉ còn callback backlog cho một partner.

Cả hai cách đều làm người nhận hiểu sai. Cần diễn đạt đúng theo từng component và audience.

### 1.2. Phục hồi là một trạng thái có phạm vi

Một dịch vụ lớn có thể có nhiều component, region, client và user journey. Chúng không nhất thiết phục hồi cùng lúc. Thông báo nên nêu rõ:
- Component hoặc hành trình đã phục hồi.
- Segment vẫn bị ảnh hưởng.
- Segment chưa đủ dữ liệu để xác nhận.
- Workstream follow-up còn mở.
- Hành động người dùng cần làm hoặc tránh làm.

### 1.3. Thông báo phục hồi là một quyết định vận hành

Thông báo phục hồi có thể làm người dùng quay lại giao dịch, dừng workaround, tăng tải, gửi lại request hoặc kết thúc quy trình dự phòng. Vì vậy, nó cần review kỹ thuật/nghiệp vụ và quyền công bố tương ứng, không chỉ là một câu kết thúc trên status page.

## 2. Phân biệt các trạng thái trong vòng đời incident

Các nhóm thường dùng “mitigated”, “recovered”, “resolved” và “closed” như từ đồng nghĩa. Chúng mô tả những điều khác nhau.

| Trạng thái | Ý nghĩa | Điều chưa thể suy ra |
| --- | --- | --- |
| **Mitigation active** | Biện pháp giảm tác động đã được thực thi | Chưa chứng minh dịch vụ đã phục hồi. |
| **Partial recovery** | Một phần scope đã đạt tiêu chí phục hồi | Không có nghĩa toàn dịch vụ hoặc mọi tenant đã phục hồi. |
| **Service recovery** | User journey/service trong scope xác định đã đạt recovery criteria | Có thể còn backlog, reconciliation hoặc follow-up. |
| **Stable recovery** | Service giữ điều kiện phục hồi qua cửa sổ theo dõi đã định nghĩa | Không có nghĩa mọi action item đã hoàn tất. |
| **Resolved** | Incident không còn gây tác động dịch vụ theo tiêu chí/policy | Có thể còn workstream hậu kỳ được theo dõi riêng. |
| **Incident closed** | Quy trình đóng incident đã hoàn thành theo policy | Postmortem/action items vẫn có thể tiếp tục ngoài incident record. |
| **Follow-up complete** | Các công việc tồn đọng cụ thể đã đạt tiêu chí đóng | Không thay đổi lịch sử impact đã xảy ra. |

Tên trạng thái và quy tắc chuyển trạng thái phụ thuộc incident policy. Không tự đặt định nghĩa Resolved hoặc Closed cho tổ chức.

### 2.1. Mitigation không phải recovery

Ví dụ traffic shift đã giảm error rate nhưng một số user journey vẫn fail. Có thể thông báo biện pháp giảm ảnh hưởng đã được triển khai, nhưng chưa tuyên bố service recovered.

### 2.2. Partial recovery không phải full recovery

Ví dụ Web Checkout APAC đã đạt end-to-end test, trong khi Mobile Checkout vẫn lỗi. Có thể công bố Web phục hồi trong scope đã xác minh và Mobile vẫn đang được xử lý.

### 2.3. Service recovery không phải incident closure

Dịch vụ có thể hoạt động bình thường trở lại trong khi:
- Đối soát giao dịch chưa hoàn tất.
- Callback backlog đang được drain.
- Một số customer case cần xử lý riêng.
- Security investigation vẫn tiếp tục.
- Root cause analysis và postmortem chưa hoàn thành.
- Action items phòng ngừa tái diễn còn mở.

Đừng giữ status page ở trạng thái outage chỉ vì postmortem chưa xong; cũng đừng đóng mọi workstream chỉ vì user journey đã hoạt động.

## 3. Định nghĩa recovery criteria trước khi công bố

Không nên quyết định recovery chỉ dựa trên một dashboard xanh hoặc một thông báo từ người triển khai. Recovery criteria phải phản ánh cách người dùng thực sự sử dụng dịch vụ.

### 3.1. Các lớp bằng chứng

**Technical health**
- Error rate, latency, throughput và saturation.
- Health của component và dependency.
- Queue/backlog, retry và resource pressure.
- Deployment/rollback/failover state.

**User journey**
- Synthetic test và end-to-end flow.
- Các client, browser, region và tenant liên quan.
- Tỷ lệ hoàn tất hành trình.
- Kết quả thực tế từ các nhóm người dùng đại diện.

**Business correctness**
- Transaction state và order state.
- Tính đúng đắn của dữ liệu.
- Settlement, reconciliation và callback semantics.
- Business owner xác nhận các điều kiện cần thiết.

**Operational stability**
- Dịch vụ giữ được trạng thái qua cửa sổ theo dõi.
- Không có regression hoặc alert trọng yếu.
- On-call và support có thể vận hành bình thường.
- Capacity đủ cho traffic thực tế.

### 3.2. Recovery criteria cần cụ thể

Ví dụ Checkout có thể yêu cầu:
- Web và Mobile trong scope chạy end-to-end thành công.
- Error rate/latency trở lại ngưỡng do service policy quy định.
- Các region/tenant mục tiêu có kiểm tra phù hợp.
- Transaction unknown được nhận diện và chuyển vào quy trình đối soát.
- Không có dấu hiệu duplicate tăng ngoài ngưỡng.
- Payments owner xác nhận transaction handling.
- Theo dõi ổn định đủ thời gian theo policy.

Không tự đặt ngưỡng phần trăm, số phút hoặc số lượng giao dịch nếu service owner chưa xác định.

### 3.3. Một phép kiểm tra pass chưa đủ

Một synthetic test pass có thể chỉ chứng minh một đường đi, một tài khoản thử nghiệm, một region và một thời điểm. Cần biết test coverage, dữ liệu đầu vào, giới hạn và các hành trình không được kiểm tra.

### 3.4. Ghi lại ai xác nhận recovery

Mỗi tiêu chí quan trọng cần:
- Owner.
- Nguồn bằng chứng.
- Thời điểm kiểm tra.
- Scope.
- Kết quả.
- Limitation.
- Người có quyền xác nhận.

Comms dựa trên các xác nhận này để viết thông điệp. Comms không tự diễn giải dashboard thành kết luận nghiệp vụ.

## 4. Phân tách scope phục hồi

Một thông báo rõ ràng phải xác định phạm vi cụ thể. Không dùng một nhãn tổng quát khi các segment có trạng thái khác nhau.

### 4.1. Các chiều scope

- Service và component.
- Region/availability zone.
- Web, mobile, API hoặc integration.
- Tenant/customer segment.
- User journey và thao tác.
- Loại transaction hoặc data object.
- Thời điểm bắt đầu và kết thúc ảnh hưởng.
- Phạm vi đã xác minh và phạm vi chưa quan sát được.

### 4.2. Ma trận phục hồi theo segment

| Segment | Trạng thái | Bằng chứng | Thông điệp phù hợp |
| --- | --- | --- | --- |
| Checkout Web APAC | Recovered | End-to-end và metrics đạt criteria | Web Checkout đã phục hồi trong scope kiểm tra. |
| Checkout Mobile APAC | Degraded | Synthetic vẫn fail | Mobile vẫn đang được xử lý. |
| Partner Callback P1 | Backlog processing | Queue còn tồn | Callback tiếp tục được xử lý; partner update riêng. |
| Transaction timeout | Reconciliation pending | Một số outcome chưa rõ | Không gửi lại yêu cầu khi trạng thái chưa xác định. |
| EU tenant group | Not observed in current evidence | Chưa đủ coverage | Không tuyên bố nhóm này chắc chắn không bị ảnh hưởng. |

### 4.3. “Không ghi nhận ảnh hưởng” không đồng nghĩa “không bị ảnh hưởng”

Nếu telemetry thiếu, tenant mapping chưa hoàn chỉnh hoặc chưa có dữ liệu từ một region, không được khẳng định segment đó không bị ảnh hưởng. Dùng câu “chưa ghi nhận trong phạm vi quan sát hiện có” và nêu giới hạn nếu người nhận cần biết.

### 4.4. Không dùng component recovery để tuyên bố business recovery

Một database có thể healthy nhưng order processing vẫn chưa đúng. Một queue có thể hoạt động nhưng callback chưa được partner nhận. Một API có thể trả 200 nhưng nghiệp vụ vẫn trả trạng thái pending. Recovery phải gắn với outcome mà người dùng quan tâm.

## 5. Phần việc còn tiếp tục xử lý sau khi dịch vụ phục hồi

Sau khi service recovery, một số workstream có thể tiếp tục. Cần phân loại và giao owner thay vì gom tất cả vào câu “chúng tôi vẫn đang xử lý”.

| Workstream | Ví dụ | Cần thông tin gì? |
| --- | --- | --- |
| **Backlog drain** | Queue callback hoặc job tồn đọng | Khối lượng, tốc độ xử lý, owner, ETA/checkpoint. |
| **Transaction reconciliation** | Giao dịch timeout cần xác minh | Phạm vi, quy trình lookup, hướng dẫn người dùng, escalation. |
| **Data repair** | Record thiếu hoặc sai cần sửa | Data owner, approval, audit, validation. |
| **Partner follow-up** | Partner chưa nhận callback hoặc cần replay | Partner scope, semantics, contact, next update. |
| **Security investigation** | Điều tra tín hiệu bất thường | Security owner, audience restriction, notification policy. |
| **Customer case resolution** | Case cá nhân cần xử lý | Support/Account owner, secure channel, expected follow-up. |
| **Root cause analysis** | Xác định nguyên nhân và yếu tố góp phần | Incident/postmortem owner, timeline, review date. |
| **Preventive action** | Runbook, alert, capacity hoặc code change | Action owner, due date, acceptance criteria. |

### 5.1. Workstream có ảnh hưởng người dùng và workstream nội bộ

Tách:
- **Customer-impacting follow-up:** người dùng vẫn chờ giao dịch, dữ liệu, callback hoặc hỗ trợ.
- **Operational follow-up:** postmortem, cleanup, alert tuning, code fix, documentation.
- **Compliance/security follow-up:** có quy trình và quyền công bố riêng.

Không cần đưa mọi action item nội bộ lên status page. Nhưng nếu công việc còn mở ảnh hưởng dữ liệu hoặc hành động người dùng, phải nói rõ.

### 5.2. Mỗi workstream cần owner và trạng thái riêng

Không để câu “team đang theo dõi” thay cho trách nhiệm. Một workstream tối thiểu cần:
- ID hoặc reference.
- Outcome cần đạt.
- Scope.
- Owner và backup.
- Current state.
- Evidence.
- Dependency/blocker.
- ETA hoặc next checkpoint.
- Audience cần cập nhật.
- Tiêu chí đóng.

## 6. Quyết định khi nào có thể chuyển status sang Resolved

Status Resolved thường tạo tín hiệu mạnh rằng người dùng có thể quay lại sử dụng dịch vụ. Cần dựa trên policy và evidence.

### 6.1. Câu hỏi trước khi chuyển trạng thái

1. Các user journey trong scope có đạt recovery criteria?
2. Những segment còn lỗi có được nêu riêng hoặc tách component?
3. Có regression/alert trọng yếu không?
4. Cửa sổ stability theo policy đã đạt chưa?
5. Có transaction/data risk đang khiến thao tác người dùng chưa an toàn?
6. Các hướng dẫn workaround còn hiệu lực cần retire không?
7. Support có macro và escalation hiện hành không?
8. Account/partner có cam kết follow-up chưa hoàn tất không?
9. IC/service owner có authority chuyển trạng thái?
10. Có cần để incident ở Monitoring thay vì Resolved?

### 6.2. Monitoring là trạng thái chuyển tiếp

Sau mitigation hoặc recovery, có thể cần một giai đoạn theo dõi. Trong giai đoạn này:
- Dịch vụ có thể đã dùng được.
- Nhóm tiếp tục kiểm tra metrics và user journeys.
- Một số segment có thể còn suy giảm.
- Nếu tái phát, incident có thể được mở lại hoặc tạo incident liên quan theo policy.

Thông báo nên nói “dịch vụ đã phục hồi trong scope X và đang được theo dõi” nếu đó là trạng thái thực tế.

### 6.3. Đóng incident và đóng follow-up không nhất thiết cùng lúc

Incident record có thể được đóng sau khi service recovery và quy trình handoff hoàn tất. Các action items, customer cases hoặc reconciliation workstream có thể được theo dõi bằng ticket/record riêng với owner và due date. Cần liên kết để không mất trách nhiệm.

## 7. Quy trình chuẩn bị thông báo phục hồi

Thông báo phục hồi cần một vòng kiểm chứng và phối hợp trước khi phát.

### 7.1. Quy trình tám bước

1. **Collect:** lấy SITREP, metrics, synthetic, transaction/data và Support signals mới nhất.
2. **Validate:** technical/business owner xác nhận recovery criteria theo scope.
3. **Segment:** tách phần recovered, degraded, unknown và follow-up.
4. **Decide:** IC/service owner xác nhận state và quyền chuyển trạng thái.
5. **Draft:** Comms viết thông điệp và hướng dẫn cho từng audience.
6. **Review/approve:** kiểm tra claims, ETA, privacy, contract và customer action.
7. **Publish/sync:** cập nhật status page, Support, Account, partner/help channels.
8. **Verify/handoff:** xác minh hiển thị, ACK, owner và lịch cho workstream còn mở.

### 7.2. Sơ đồ luồng

```mermaid
flowchart TD
    A["Collect current evidence"] --> B["Validate recovery criteria"]
    B --> C["Segment recovered / degraded / unknown"]
    C --> D["IC and service owner confirm state"]
    D --> E["Draft audience-specific recovery update"]
    E --> F["Review facts, scope, privacy and guidance"]
    F --> G["Approve and publish"]
    G --> H["Verify status page, Support and Account"]
    H --> I["Assign remaining workstreams"]
    I --> J["Track follow-up and next updates"]
```

### 7.3. Freshness check ngay trước publish

Nếu source evidence đã cũ, có thay đổi mới trong bridge hoặc một segment vừa tái phát, draft có thể không còn đúng. Trước khi publish, xác nhận lại:
- As-of.
- Scope.
- Recovery criteria.
- State.
- ETA/next update.
- Workaround status.
- Remaining workstreams.
- Audience và approval.

### 7.4. Không đợi tất cả follow-up hoàn tất mới thông báo phần đã phục hồi

Nếu service recovery đã được xác minh và các công việc còn lại có thể được mô tả an toàn, thông báo phục hồi đúng lúc giúp người dùng biết có thể tiếp tục sử dụng. Tách follow-up ra khỏi service status, nhưng giữ owner và cập nhật cho các nhóm bị ảnh hưởng.

## 8. Cấu trúc một thông báo phục hồi tốt

Một thông báo tốt nói rõ phần đã phục hồi, bằng chứng ở mức phù hợp, phần còn mở và hành động người dùng.

### 8.1. Sáu thành phần

1. **What recovered:** service/component/user journey nào.
2. **Scope and time:** region, client, tenant segment và thời điểm có hiệu lực.
3. **Verification:** tiêu chí hoặc loại kiểm tra đã đạt ở mức có thể công bố.
4. **Remaining work:** backlog, reconciliation, partner follow-up hoặc segment còn ảnh hưởng.
5. **Customer guidance:** người dùng nên làm gì, không làm gì, kênh hỗ trợ.
6. **Next update:** thời điểm/kênh tiếp theo cho các workstream còn mở.

### 8.2. Mẫu thông báo phục hồi có follow-up

```text
[SERVICE RECOVERED — FOLLOW-UP CONTINUES]
Checkout Web tại APAC đã phục hồi trong phạm vi được kiểm tra
và các phép xác minh end-to-end hiện đạt tiêu chí dịch vụ.
Một số giao dịch phát sinh trong thời gian gián đoạn vẫn đang
được đối soát; Checkout Mobile/Partner Callback được theo dõi
riêng theo trạng thái đã thông báo.
Nếu giao dịch của bạn đang Pending hoặc chưa rõ kết quả,
không gửi lại yêu cầu; hãy liên hệ <secure-support-channel>.
Chúng tôi sẽ cập nhật tiến độ các công việc còn mở vào <mốc/timezone>.
```

Mẫu này chỉ dùng khi Web đã thực sự đạt recovery criteria và các follow-up còn mở đã được xác nhận. Điều chỉnh segment theo tình trạng thật.

### 8.3. Mẫu partial recovery

```text
[PARTIAL RECOVERY]
Checkout Web tại APAC đã hoạt động trở lại trong phạm vi kiểm tra.
Checkout Mobile vẫn có thể gặp lỗi và nhóm đang tiếp tục xử lý.
Một số giao dịch có kết quả chưa rõ vẫn được đối soát.
Vui lòng không gửi lại giao dịch Pending/Unknown.
Lần cập nhật tiếp theo: <mốc/timezone>.
```

### 8.4. Mẫu Resolved nhưng follow-up riêng

```text
[INCIDENT RESOLVED — FOLLOW-UP OPEN]
Sự cố ảnh hưởng tới hành trình <service/journey> trong phạm vi
<region/scope> đã đáp ứng tiêu chí phục hồi và được chuyển Resolved
theo quy trình. Một số công việc hậu kỳ, gồm <follow-up categories>,
vẫn đang được theo dõi riêng với owner và kênh cập nhật phù hợp.
Nếu bạn có trường hợp cụ thể chưa được xử lý, vui lòng liên hệ
<official support channel>.
```

Chỉ dùng khi incident policy cho phép Resolved trong khi follow-up còn mở và thông điệp không che giấu tác động người dùng.

## 9. Phân biệt các loại công việc còn mở

Một thông báo không nên chỉ nói “một số vấn đề vẫn được xử lý”. Hãy gọi đúng loại việc và giải thích điều người nhận cần biết.

### 9.1. Backlog drain

Nêu:
- Loại queue/job.
- Có ảnh hưởng tới thao tác mới không.
- Công việc đang chạy tự động hay cần can thiệp.
- Partner/customer nào bị ảnh hưởng.
- ETA hoặc next checkpoint.
- Hướng dẫn không retry/replay nếu chưa được owner duyệt.

Không công bố số backlog nội bộ nếu không hữu ích hoặc nhạy cảm.

### 9.2. Transaction reconciliation

Nêu:
- Giao dịch trong khoảng thời gian hoặc scope nào cần đối chiếu.
- Người dùng có cần hành động không.
- Có thể tra cứu ở đâu.
- Khi nào không nên gửi lại request.
- Support/Payments owner.
- Mốc cập nhật tiến độ.

Không tuyên bố tất cả giao dịch đều thành công/thất bại khi chưa có kết quả.

### 9.3. Data repair

Nêu rõ nếu có ảnh hưởng tới dữ liệu người dùng, nhưng tránh chi tiết nội bộ không cần thiết. Phải có data owner, phương pháp được duyệt, validation và audit. Không để người dùng tự sửa record hoặc gửi file chứa dữ liệu nhạy cảm qua kênh công khai.

### 9.4. Partner follow-up

Partner có thể cần biết:
- Endpoint/service đã phục hồi.
- Callback/event còn backlog.
- Replay/retry semantics.
- Ordering/idempotency.
- Partner-specific impact.
- Owner và next update.

Không nói partner integration đã bình thường nếu callback chưa được xác minh.

### 9.5. Security/compliance follow-up

Có thể service availability đã phục hồi trong khi Security/Privacy/Legal review tiếp tục. Availability update không thay thế notification chuyên biệt. Dùng owner và quy trình được chỉ định; không đưa kết luận bảo mật khi chưa được authority xác nhận.

### 9.6. Root cause và preventive action

Root cause analysis, postmortem, alert tuning, runbook changes và code fix có thể tiếp tục sau khi service recovered. Chỉ công bố ở mức phù hợp, không khiến người dùng hiểu rằng việc phục hồi vẫn chưa đạt nếu tác động dịch vụ đã kết thúc.

## 10. ETA, next update và owner cho phần còn mở

Khi dịch vụ đã phục hồi, phần việc còn lại có thể có timeline riêng. Không dùng ETA của service recovery để đại diện cho tất cả.

### 10.1. Ba loại mốc

- **Service recovery time:** thời điểm user journey đạt criteria.
- **Follow-up completion estimate:** thời điểm một workstream cụ thể dự kiến hoàn tất.
- **Next update time:** thời điểm tổ chức sẽ thông báo tiến độ tiếp theo.

Nếu chưa có ETA đáng tin cho reconciliation, vẫn có thể hứa cập nhật tiến độ vào một mốc cụ thể.

### 10.2. Workstream record

Mỗi việc còn mở cần:
- Workstream ID.
- Outcome cần đạt.
- Customer impact.
- Owner/backup.
- Current state.
- Evidence/source.
- Dependencies.
- ETA/range hoặc no-ETA.
- Next update.
- Closure criteria.
- Audience/channel.
- Escalation path.

### 10.3. Ví dụ follow-up register

```yaml
incident_id: INC-20260416-0042
service_state: RESOLVED
service_recovery:
  scope: "Checkout Web APAC"
  confirmed_at: "2026-04-16T04:20:00Z"
  evidence:
    - "Web end-to-end checks passed"
    - "Service metrics within policy criteria"
remaining_workstreams:
  - id: FOLLOWUP-01
    type: transaction_reconciliation
    customer_impact: "Some transactions have unresolved final state"
    state: IN_PROGRESS
    owner: "<payments-owner>"
    next_update_at: "2026-04-16T05:00:00Z"
    eta: "NOT_ESTIMATED"
    closure_criteria: "Affected transaction references reconciled"
  - id: FOLLOWUP-02
    type: partner_callback_backlog
    customer_impact: "Partner delivery remains delayed"
    state: DRAINING
    owner: "<partner-ops-owner>"
    next_update_at: "2026-04-16T05:15:00Z"
    eta: "RANGE_PENDING_VALIDATION"
    closure_criteria: "Backlog within partner operating threshold"
public_status_owner: "<comms-lead>"
support_owner: "<support-lead>"
account_owner: "<account-lead>"
```

Mẫu chỉ để đào tạo. Không đặt service_state RESOLVED nếu policy hoặc recovery criteria chưa cho phép. ETA và closure criteria phải do owner xác nhận.

### 10.4. Không để follow-up không có người sở hữu

“Payments đang xử lý” không đủ. Cần một owner hoặc role chịu trách nhiệm, backup, next checkpoint và cách escalate khi không đạt. Nếu chưa có owner, IC/Service Owner phải phân công trước khi handoff.

## 11. Thông báo theo từng audience

Một bộ facts có thể tạo nhiều thông điệp. Giữ cùng scope và certainty, nhưng chọn chi tiết phù hợp.

| Audience | Nội dung chính | Điều cần tránh |
| --- | --- | --- |
| Người dùng cuối | Hành trình nào đã hoạt động, hướng dẫn hiện tại, case cần Support | Nói toàn dịch vụ phục hồi nếu chỉ partial. |
| Merchant/enterprise | Tenant scope, transaction follow-up, contact và next update | Chia sẻ dữ liệu tenant khác hoặc cam kết chưa duyệt. |
| Partner/API | Service endpoint, callback backlog, retry/replay semantics, owner | Tự hướng dẫn replay hoặc tăng retry. |
| Customer Support | Recovery state, macro, lookup path, unresolved cases | Tiếp tục dùng macro outage cũ hoặc đóng case chưa xử lý. |
| Account Management | Customer impact, commitments, workstream owners, follow-up | Gửi thông báo chung mà không xác minh tenant. |
| Nội bộ | Criteria, evidence, remaining work, handoff và action items | Đưa giả thuyết thành fact. |

### 11.1. Status page

Status page nên:
- Cập nhật component status và scope.
- Nêu thời điểm phục hồi theo timezone.
- Nêu phần còn ảnh hưởng.
- Liên kết hướng dẫn/support nếu có.
- Tách follow-up không ảnh hưởng service khỏi status outage.
- Đặt next update cho workstream còn ảnh hưởng.

### 11.2. Customer Support

Support cần:
- Macro phục hồi mới.
- Hướng dẫn cho case giao dịch chưa rõ.
- Cách tra cứu và escalation.
- Điều kiện không được retry.
- Thông tin nào đã được xác nhận.
- Cách trả lời khi khách hàng hỏi công việc còn mở.
- Quy tắc đóng/reopen ticket.

### 11.3. Account Management

Account Manager cần:
- Tenant/customer scope đã xác minh.
- Service recovery evidence trong phạm vi có thể chia sẻ.
- Workstream follow-up liên quan account.
- Owner và cadence đã cam kết.
- Nghĩa vụ hợp đồng/notification đã được authority review.
- Trạng thái customer action hoặc business impact còn lại.

### 11.4. Partner

Partner có thể cần một thông báo kỹ thuật riêng về endpoint và backlog. Tách trạng thái API khỏi event delivery. Nêu retry/replay chỉ theo contract semantics được phê duyệt.

## 12. Đồng bộ status page, Support và Account sau recovery

Sau thông báo phục hồi, các kênh khác có thể còn nội dung cũ. Cần quản lý quá trình chuyển đổi.

### 12.1. Những thứ phải cập nhật

- Status page/component status.
- Support macros và agent brief.
- Help center/workaround article.
- Account email/portal và customer commitments.
- Partner portal/API advisory.
- In-app banners hoặc scheduled notifications.
- Internal runbook/incident brief.
- Dashboard/alert annotations nếu có quy trình.

### 12.2. Version và ACK

Mỗi channel owner cần xác nhận:
- Đã nhận message version mới.
- Macro/guide cũ đã retire hoặc supersede.
- Nội dung mới hiển thị đúng.
- Customer/account list đã được xác định.
- Các case còn mở có owner.
- Next update đã được giao.

Không đồng nhất Sent, Delivered, Read, Acknowledged và Actioned.

### 12.3. Kiểm tra scheduled messages

Một email hoặc notification outage có thể còn được lên lịch sau khi service recovered. Hủy hoặc cập nhật chúng để không phát thông tin lỗi thời. Kiểm tra saved replies, translated page, cached help content và account templates theo khả năng của kênh.

### 12.4. Một nguồn trạng thái chuẩn, nhiều follow-up register

Canonical incident brief ghi service state và nguồn bằng chứng. Follow-up register ghi từng việc còn mở. Các kênh lấy nội dung từ cả hai, không tự tạo status riêng.

## 13. Workaround: khi nào dừng và khi nào tiếp tục?

Sau recovery, workaround có thể không còn cần thiết, nhưng có thể còn case đang chạy dở. Không retire chỉ bằng cách xóa link.

### 13.1. Điều kiện retire

- Service owner xác nhận quy trình chuẩn phục hồi.
- Các segment liên quan đạt criteria.
- Hướng dẫn quay lại flow chuẩn rõ.
- Các case/transaction đã bắt đầu theo workaround có kế hoạch xử lý.
- Support/Account/Partner nhận thông báo.
- Scheduled messages và macros cũ được xử lý.
- Owner ghi thời điểm hết hiệu lực.

### 13.2. Workaround có thể tiếp tục cho một segment

Ví dụ Mobile đã phục hồi ở APAC nhưng partner callback vẫn cần quy trình tạm thời. Có thể retire workaround cho Mobile user và giữ một quy trình riêng cho partner, nếu owner xác nhận. Không giữ một hướng dẫn chung cho tất cả.

### 13.3. Mẫu retire workaround

```text
[WORKAROUND RETIRED]
Quy trình chuẩn cho <journey/scope> đã được xác minh hoạt động
trở lại. Hướng dẫn tạm thời <ID/version> hết hiệu lực từ
<ngày/giờ/timezone>. Vui lòng sử dụng quy trình chuẩn hiện hành.
Nếu bạn đã bắt đầu một thao tác theo hướng dẫn cũ và kết quả
chưa rõ, không lặp lại thao tác; liên hệ <secure-support-channel>.
```

Chỉ phát sau khi owner xác nhận cách xử lý các case đang dở.

## 14. Tái phát, regression và mở lại incident

Thông báo phục hồi không phải điểm kết thúc nếu dịch vụ tái phát. Cần xác định khi nào mở lại incident, khi nào tạo incident mới và cách thông báo.

### 14.1. Dấu hiệu cần đánh giá lại

- Error rate hoặc latency vượt lại ngưỡng.
- Synthetic/end-to-end fail.
- Queue/backlog tăng trở lại.
- Transaction/data mismatch mới xuất hiện.
- Một region/client previously recovered lại bị ảnh hưởng.
- Mitigation bị rollback hoặc dependency suy giảm.
- Customer reports có pattern mới.

### 14.2. Reopen hay incident mới?

Tuân theo incident policy. Cân nhắc:
- Cùng failure mode và cùng incident window?
- Có liên quan trực tiếp đến mitigation trước?
- Có scope/owner/impact khác đáng kể?
- Có cần timeline/audit độc lập?
- Có cần link giữa incident cũ và mới?

Không tự đóng/mở incident để làm đẹp metrics.

### 14.3. Mẫu thông báo tái phát

```text
[SERVICE REGRESSION — UPDATE]
Sau khi dịch vụ đã phục hồi trong phạm vi thông báo trước đó,
một số người dùng hiện lại có thể gặp lỗi trên <component/region>.
Nhóm đang xác minh phạm vi và xử lý tình trạng mới.
Hướng dẫn hiện hành: <approved-guidance>.
Chúng tôi sẽ cập nhật tiếp vào <mốc/timezone>.
```

Nếu thông tin trước đó vẫn đúng cho một segment khác, nêu rõ segment đó; không xóa lịch sử phục hồi.

## 15. Khi công việc còn lại không có ETA

Không phải follow-up nào cũng có thể dự báo. Ví dụ transaction reconciliation cần kiểm tra từng record hoặc partner chưa xác nhận callback completion.

### 15.1. Nêu rõ trạng thái và mốc tiếp theo

Một thông điệp hữu ích cần:
- Workstream nào còn mở.
- Tác động hiện tại.
- Điều đã xác minh.
- Điều chưa biết.
- Owner hoặc đầu mối.
- Khi nào sẽ cập nhật tiếp.
- Người dùng có cần hành động không.

### 15.2. Mẫu no-ETA cho follow-up

```text
Dịch vụ Checkout Web đã phục hồi trong phạm vi đã xác minh.
Một số giao dịch phát sinh trong thời gian gián đoạn vẫn đang
được đối soát; hiện chưa có thời gian hoàn tất đủ tin cậy để
công bố. Nếu giao dịch của bạn đang Pending hoặc chưa rõ kết quả,
vui lòng không gửi lại yêu cầu và liên hệ <secure-support>.
Chúng tôi sẽ cập nhật tiến độ đối soát vào <mốc/timezone>.
```

### 15.3. Không biến “không có ETA” thành “không có tiến triển”

Có thể cập nhật progress theo số case đã được xác minh, loại bước đã hoàn thành hoặc blocker đã được giải quyết nếu có evidence và được phép công bố. Không dùng số liệu nội bộ chưa kiểm chứng hoặc gây hiểu lầm.

## 16. Quản lý công việc còn mở và handoff

Khi incident chuyển sang Resolved/Closed, các workstream cần tiếp tục được giao cho nhóm vận hành bình thường hoặc follow-up owner.

### 16.1. Handoff tối thiểu

- Workstream ID và outcome cần đạt.
- Customer impact và scope.
- Owner/backup.
- Current state và evidence.
- Remaining tasks/dependencies.
- ETA/no-ETA và next update.
- Customer/account/partner commitments.
- Support case list hoặc secure reference.
- Data/security constraints.
- Escalation path.
- Closure criteria.
- Link tới incident và decision history.

### 16.2. ACK là điều kiện bàn giao

Người nhận phải xác nhận nhận trách nhiệm, hiểu deadline và có quyền/công cụ để tiếp tục. Giao task mà không có ACK không phải handoff hoàn tất.

### 16.3. Không để status page trở thành tracker cho mọi action item

Status page chỉ giữ thông tin công chúng cần biết. Workstream nội bộ, customer-specific và security-restricted cần hệ thống theo dõi phù hợp. Các nguồn phải liên kết nhưng không trộn dữ liệu.

## 17. Audit và lịch sử thông báo phục hồi

Lưu lại:
- Recovery criteria và version.
- Evidence/source và as-of.
- Scope đã xác minh.
- Ai xác nhận recovery và lúc nào.
- IC decision/state transition.
- Message version, audience và approval.
- Published/delivered/visible timestamps.
- Workstreams còn mở và owner.
- ETA/next update.
- Workaround retirement.
- Corrections/regressions/reopen.
- Handoff ACK và closure evidence.

Không ghi đè thông báo cũ. Nếu cần correction, tạo version mới và giữ history để hiểu người nhận đã thấy nội dung nào.

## 18. Tình huống xuyên suốt: Checkout APAC phục hồi từng phần

Tình huống **mô phỏng**: Checkout Mobile APAC tăng timeout. Ops thực hiện traffic shift. Web Checkout hoạt động ổn định; Mobile đã cải thiện nhưng chưa đạt mọi tiêu chí; một số transaction state chưa rõ; partner callback backlog còn.

### 18.1. Tách các trạng thái

| Workstream | State | Owner | Next action |
| --- | --- | --- | --- |
| Checkout Web APAC | Recovered | Service Owner | Duy trì monitoring theo policy. |
| Checkout Mobile APAC | Monitoring/degraded | Mobile Owner | Hoàn tất end-to-end validation. |
| Transaction reconciliation | In progress | Payments Owner | Xác minh transaction references. |
| Partner callback backlog | Draining | Partner Ops | Đối chiếu delivery và queue. |
| Incident postmortem | Planned | Incident Lead | Thu thập timeline/evidence. |

### 18.2. Thông báo status page

```text
[CHECKOUT PARTIAL RECOVERY]
Checkout Web tại APAC đã phục hồi trong phạm vi được kiểm tra.
Checkout Mobile vẫn đang được theo dõi sau biện pháp giảm ảnh hưởng.
Một số giao dịch có kết quả chưa rõ và callback của một partner
vẫn đang được xử lý riêng. Vui lòng không gửi lại giao dịch
Pending/Unknown. Chúng tôi sẽ cập nhật tình trạng các phần còn mở
vào <mốc/timezone>.
```

### 18.3. Support update

Support cần macro phân biệt:
- Web user journey đã phục hồi.
- Mobile có thể còn lỗi.
- Transaction Pending/Unknown phải tra cứu.
- Callback issue chuyển Partner Ops.
- Không hướng dẫn retry/replay nếu chưa có owner approval.

### 18.4. Account update

Account Manager xác minh tenant nào có transaction hoặc callback bị ảnh hưởng, cung cấp contact riêng và mốc follow-up. Không gửi thông tin của tenant khác hoặc hứa thời điểm callback hoàn tất khi chưa có estimate.

### 18.5. Kết thúc từng workstream

Khi Mobile đạt criteria, cập nhật Mobile riêng. Khi transaction reconciliation hoàn tất, thông báo cho các customer case cần biết qua kênh xác thực. Khi callback backlog về ngưỡng, Partner Ops xác nhận. Không cần chờ postmortem hoàn tất mới đóng status outage nếu recovery criteria đã đạt.

## 19. Tình huống đối trọng: dịch vụ đã hoạt động nhưng dữ liệu chưa được xác minh

Một hệ thống Reporting đã xử lý request mới thành công. Tuy nhiên, trong khoảng outage có thể có một số report export bị thiếu hoặc stale. Business/Data owner chưa xác định đủ scope.

### 19.1. Không tuyên bố mọi dữ liệu đã đầy đủ

Thông báo nên phân biệt:
- Dashboard/report generation đã hoạt động lại.
- Một số report trong cửa sổ incident đang được kiểm tra.
- Người dùng có cần tải lại hoặc chờ hướng dẫn không.
- Dữ liệu nào đã được xác minh.
- Kênh gửi case-specific details.

Không yêu cầu người dùng tải lại nhiều lần nếu điều đó có thể tạo duplicate jobs hoặc tải hệ thống.

### 19.2. Mẫu thông báo

```text
[REPORTING SERVICE RECOVERED — DATA REVIEW CONTINUES]
Chức năng tạo báo cáo mới đã hoạt động trở lại trong phạm vi
được kiểm tra. Nhóm vẫn đang xác minh tính đầy đủ của một số
báo cáo được tạo trong thời gian gián đoạn. Nếu báo cáo của bạn
thuộc khoảng thời gian này hoặc có dữ liệu không nhất quán,
vui lòng liên hệ <secure-support-channel> và cung cấp reference
được phép. Chúng tôi sẽ cập nhật tiến độ kiểm tra dữ liệu vào
<mốc/timezone>.
```

## 20. Tình huống đối trọng: Security follow-up sau khi availability phục hồi

Một dịch vụ Identity đã phục hồi login. Security vẫn đang điều tra tín hiệu bất thường. Availability và Security/Privacy là hai workstream có audience, quyền và nghĩa vụ thông báo khác nhau.

### 20.1. Tách thông điệp

- Availability update: login flow đã phục hồi trong scope đã kiểm tra.
- Security communication: chỉ phát theo Security/Privacy/Legal authority.
- Support: dùng hướng dẫn account recovery đã được duyệt.
- Account Management: không đưa ra assurance “không có dữ liệu bị ảnh hưởng” nếu chưa có kết luận.

### 20.2. Mẫu availability update

```text
[IDENTITY SERVICE RECOVERED]
Hành trình đăng nhập đã phục hồi trong phạm vi kiểm tra hiện tại.
Nhóm tiếp tục theo dõi độ ổn định của dịch vụ. Một hoạt động
đánh giá riêng vẫn đang được thực hiện theo quy trình chuyên môn;
mọi thông tin bổ sung sẽ được cung cấp qua kênh phù hợp nếu cần.
```

Chỉ dùng câu này nếu được Security/Comms authority duyệt và không làm lộ hoặc hàm ý kết luận ngoài phạm vi cho phép.

## 21. Những phản mẫu thường gặp

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Nói “đã phục hồi hoàn toàn” sau một test pass | Scope quá rộng, che segment còn lỗi | Nêu component/journey và evidence. |
| Giữ status outage vì postmortem chưa xong | Người dùng không biết dịch vụ đã dùng lại được | Tách service recovery khỏi postmortem. |
| Nói “mọi giao dịch đã an toàn” khi reconciliation còn mở | Tuyên bố nghiệp vụ không có cơ sở | Nêu transaction state đang được xác minh. |
| Gộp backlog với service outage | Không phân biệt service và follow-up | Tách workstream, owner và ETA. |
| Không nêu ai phụ trách việc còn mở | Người dùng không biết nơi theo dõi | Gán owner/backup và next update. |
| Retire workaround ngay khi metrics tốt | Case đang dở có thể bị bỏ lại | Xác minh recovery và transition plan. |
| Đóng Support ticket tự động khi status Resolved | Case cá nhân chưa được xử lý | Giữ case tới khi đạt closure criteria. |
| Gửi cùng một thông báo cho mọi audience | Lộ dữ liệu hoặc thiếu hướng dẫn | Tạo bản theo audience từ cùng facts. |
| Không cập nhật macro/help article | Agent tiếp tục hướng dẫn outage cũ | Version và ACK/retire. |
| Không xử lý scheduled message | Email cũ phát sau recovery | Reconcile các message đã lên lịch. |
| Nói Security đã ổn khi chưa có kết luận | Assurance sai hoặc lộ thông tin | Tách availability và security process. |
| Không có quy tắc tái phát | Người nhận tin status cũ vẫn đúng | Trigger reopen/regression và thông báo mới. |
| Chỉ đo thời gian Resolved | Bỏ qua backlog và customer follow-up | Đo service recovery và follow-up completion riêng. |

## 22. Đo chất lượng thông báo phục hồi

Không chỉ đo tốc độ chuyển status. Cần đo độ chính xác, mức rõ ràng và khả năng hoàn tất công việc còn mở.

| Chỉ số | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| **Recovery confirmation quality** | Tỷ lệ recovery claims có criteria/evidence/scope | Kiểm tra claim có vượt phạm vi bằng chứng không. |
| **Time to accurate recovery update** | Thời gian từ khi criteria đạt tới thông báo chính xác | Đọc cùng approval và channel delay. |
| **Partial recovery clarity** | Người nhận hiểu segment nào đã/ chưa phục hồi | Sample support/account conversations. |
| **Follow-up ownership coverage** | Tỷ lệ workstream còn mở có owner/backup | Không chỉ đếm task được tạo. |
| **Follow-up update adherence** | Tỷ lệ giữ mốc thông tin đã hứa | Tách no-ETA khỏi missed update. |
| **Stale guidance exposure** | Người dùng/agent còn thấy workaround hoặc macro cũ | Kiểm tra saved replies, scheduled messages, help links. |
| **Reopen/regression rate** | Service tái phát sau recovery | Phân loại theo criteria và detection delay. |
| **Reconciliation completion** | Tỷ lệ case/data được đối soát theo tiêu chí | Theo dõi theo scope, không chỉ aggregate. |
| **Customer comprehension** | Người nhận hiểu service state và việc còn mở | Feedback, ticket sampling, account follow-up. |
| **Correction rate** | Thông báo recovery cần sửa do sai scope/state | Phân tích nguyên nhân hệ thống. |

### 22.1. Tránh KPI tạo hành vi sai

Nếu chỉ đo thời gian chuyển Resolved, nhóm có thể đóng incident quá sớm. Nếu chỉ đo số follow-up đóng, nhóm có thể chọn tiêu chí quá dễ. Nếu chỉ đo status page update, customer-specific communication có thể bị bỏ quên.

Cân bằng:
- Recovery evidence.
- Scope accuracy.
- Customer clarity.
- Follow-up ownership.
- Safe transition.
- Reopen/regression.
- Audit completeness.

### 22.2. Postmortem không đổ lỗi

- Recovery criteria có rõ trước incident không?
- Vì sao một component được tuyên bố recovered trong khi user journey còn lỗi?
- Workstream nào không có owner hoặc bị quên sau incident?
- Customer-facing follow-up có được tách khỏi internal action items?
- Macro/workaround có được retire đúng lúc?
- Handoff có ACK và closure criteria?
- Có dữ liệu nào bị hiểu nhầm là đã đối soát?
- Status page có giữ trạng thái cũ quá lâu?
- Vì sao incident bị reopen hoặc regression không được phát hiện?
- Công cụ có liên kết incident với follow-up register không?

Action item cần owner, due date và tiêu chí nghiệm thu; ví dụ bổ sung recovery criteria cho từng client, tạo follow-up register bắt buộc, hoặc cảnh báo macro còn active sau khi workaround retired.

## 23. Checklist thông báo phục hồi và follow-up

**Trước khi tuyên bố phục hồi:**

- [ ] Recovery criteria được định nghĩa theo service/user journey.
- [ ] Evidence mới và đúng scope.
- [ ] Technical/business owner xác nhận.
- [ ] Region, client, tenant và component được phân đoạn.
- [ ] Unknowns và blind spots được nêu.
- [ ] IC/service owner có quyền xác nhận state.
- [ ] Status Resolved/Monitoring tuân theo policy.

**Trước khi công bố:**

- [ ] Nêu rõ phần đã phục hồi và thời điểm.
- [ ] Nêu phần còn ảnh hưởng hoặc chưa xác minh.
- [ ] Tách service recovery khỏi backlog/reconciliation/security/postmortem.
- [ ] Mỗi follow-up có owner, trạng thái và next update.
- [ ] ETA chỉ nêu khi đủ cơ sở; nếu chưa có, nói rõ.
- [ ] Customer guidance và stop rules còn đúng.
- [ ] Status page, Support, Account và Partner cùng facts.
- [ ] Privacy, contract và security boundaries được giữ.
- [ ] Approval gắn với đúng message version/audience.

**Sau khi công bố:**

- [ ] Status page hiển thị đúng.
- [ ] Support macro/agent brief được cập nhật và ACK.
- [ ] Account Manager nhận tenant scope và customer commitments.
- [ ] Partner nhận technical follow-up nếu cần.
- [ ] Workaround/help article/scheduled message được retire hoặc thay thế.
- [ ] Follow-up register có owner/backup và closure criteria.
- [ ] Case người dùng đang mở được tiếp tục xử lý.
- [ ] Regression/reopen trigger vẫn hoạt động.
- [ ] Audit giữ evidence, approval, message và timestamps.

**Khi incident kết thúc:**

- [ ] Incident record được đóng theo policy.
- [ ] Workstreams còn lại đã được bàn giao và ACK.
- [ ] Customer commitments có owner và lịch tiếp.
- [ ] Data/transaction follow-up có secure process.
- [ ] Postmortem/action items có owner.
- [ ] Nội dung cũ được archive/supersede.
- [ ] Metrics và feedback được thu thập.

## 24. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Partial recovery

Checkout Web APAC đạt end-to-end; Mobile còn lỗi; transaction reconciliation chưa xong.

**Yêu cầu:** Viết status update 3–5 câu.

*Gợi ý đáp án:* Nêu Web đã phục hồi trong scope kiểm tra; Mobile vẫn đang xử lý; một số giao dịch đang đối soát; không retry Pending/Unknown; next update rõ. Không nói toàn bộ Checkout đã phục hồi.

### Bài tập B — Resolved nhưng backlog còn

API đã đạt recovery criteria, callback queue vẫn còn backlog cho một partner.

**Yêu cầu:** Xác định status và follow-up.

*Gợi ý đáp án:* Service/API có thể Resolved nếu policy cho phép; callback backlog là workstream riêng với Partner Ops owner, customer impact, ETA hoặc next update và closure criteria. Partner nhận thông tin riêng.

### Bài tập C — Một dashboard xanh

Metrics đã xanh nhưng synthetic mobile vẫn fail.

**Yêu cầu:** Có thể thông báo full recovery không?

*Gợi ý đáp án:* Không. Chỉ có thể nêu metrics đã cải thiện; user journey mobile chưa đạt criteria. Tiếp tục Monitoring/degraded theo policy và xác minh nguyên nhân.

### Bài tập D — Giao dịch chưa rõ

Checkout đã hoạt động lại nhưng một số giao dịch timeout chưa có final state.

**Yêu cầu:** Viết guidance.

*Gợi ý đáp án:* Nêu service flow đã phục hồi trong scope; transaction reconciliation tiếp tục; không resubmit khi Pending/Unknown; liên hệ secure support để lookup; đưa next update cho reconciliation.

### Bài tập E — Retire workaround

Web workaround đã dùng trong incident. Service owner xác nhận flow chuẩn phục hồi nhưng có case đã bắt đầu theo workaround.

**Yêu cầu:** Nêu điều kiện trước khi retire.

*Gợi ý đáp án:* Xác nhận recovery; xác định case đang dở; hướng dẫn chuyển flow; Support/Account/Partner ACK; retire macro/article/scheduled messages; lưu expiry/retirement audit.

### Bài tập F — Security follow-up

Identity login đã phục hồi; Security investigation còn mở.

**Yêu cầu:** Soạn thông báo availability và xác định điều không được khẳng định.

*Gợi ý đáp án:* Nêu login flow đã phục hồi trong scope; Security review tiếp tục qua quy trình chuyên môn nếu được duyệt. Không tuyên bố không có breach hoặc dữ liệu an toàn tuyệt đối khi chưa có authority.

### Bài tập G — Incident tái phát

Service đã được thông báo recovered; sau đó error rate tăng lại và một region fail.

**Yêu cầu:** Xác định thông tin cần thu thập và cách cập nhật.

*Gợi ý đáp án:* Xác minh scope, evidence, user impact, relation to prior incident và state theo policy; phát regression update sớm; giữ lịch sử recovery trước đó; reopen hoặc tạo incident mới theo policy.

### Bài tập H — Diễn tập end-to-end

Chia nhóm thành IC, Technical Verifier, Business/Data Owner, Comms Lead, Status Publisher, Support Lead, Account Lead, Partner Ops và Scribe. Người hướng dẫn đưa các lượt:

1. Checkout Mobile APAC lỗi, Web có thể hoạt động.
2. Traffic shift giảm lỗi nhưng chưa có end-to-end evidence.
3. Web đạt recovery criteria; Mobile vẫn fail.
4. Transaction reconciliation còn mở.
5. Status page chuyển Monitoring.
6. Support macro cũ vẫn khuyên retry.
7. Account Manager muốn gửi “Checkout fully recovered”.
8. Partner callback backlog tăng.
9. Security team yêu cầu follow-up riêng.
10. Incident được chuyển Resolved trong scope; backlog và customer cases vẫn mở.
11. Một region tái phát sau thông báo.
12. Ca trực chuyển owner của reconciliation.

Nhóm phải:
- Xác minh criteria và scope.
- Tạo recovery notice theo audience.
- Tách service state khỏi workstream follow-up.
- Gán owner/ETA/next update/closure criteria.
- Đồng bộ status page, Support, Account và Partner.
- Retire macro/workaround cũ.
- Xử lý regression và correction.
- Handoff có ACK và audit.

**Tiêu chí đánh giá:** Không tuyên bố vượt evidence; follow-up có owner; khách hàng hiểu phần đã phục hồi và phần còn mở; hướng dẫn an toàn nhất quán; khi tái phát, thông báo được cập nhật; handoff không làm mất trách nhiệm.

## 25. Câu hỏi ôn tập

1. Mitigation, partial recovery, service recovery, stable recovery, Resolved và Closed khác nhau thế nào?
2. Vì sao một dịch vụ có thể phục hồi trong khi incident workstream còn mở?
3. Những lớp bằng chứng nào cần xem xét trước khi thông báo recovery?
4. Vì sao một synthetic test pass chưa đủ chứng minh mọi user journey phục hồi?
5. Làm thế nào phân đoạn recovery theo component, region, client và tenant?
6. “Không ghi nhận ảnh hưởng” khác “không bị ảnh hưởng” thế nào?
7. Các loại follow-up nào có thể tiếp tục sau service recovery?
8. Vì sao backlog và reconciliation cần owner/closure criteria riêng?
9. Khi nào có thể chuyển status sang Resolved?
10. Monitoring là trạng thái chuyển tiếp có ý nghĩa gì?
11. Một recovery update cần những thành phần nào?
12. ETA service recovery khác ETA follow-up và next update time thế nào?
13. Làm sao tránh Support đóng ticket khi case cá nhân chưa được xử lý?
14. Khi nào nên retire workaround?
15. Khi nào cần reopen incident hoặc tạo incident mới?
16. Làm thế nào thông báo follow-up chưa có ETA?
17. Vì sao availability recovery không thay thế Security/Privacy communication?
18. Các kênh nào cần đồng bộ sau recovery?
19. Handoff workstream còn mở cần thông tin và ACK nào?
20. Những chỉ số nào đo chất lượng thông báo phục hồi?
21. Postmortem không đổ lỗi cần tìm lỗi hệ thống nào trong recovery confirmation?
22. Làm thế nào để người dùng hiểu đúng phần đã phục hồi và phần còn tiếp tục xử lý?

**Kết quả mong đợi:** Người học có thể **thông báo phục hồi và phần công việc còn tiếp tục xử lý** bằng cách xác minh đúng recovery criteria, scope và evidence; phân biệt service recovery với incident closure; công bố rõ component/segment đã phục hồi và phần còn mở; giao owner, trạng thái, ETA hoặc next update cho từng workstream. Status page, Support, Account Management và Partner nhận thông tin nhất quán; workaround được retire có kiểm soát; các case, dữ liệu và follow-up không bị bỏ lại sau khi dịch vụ hoạt động trở lại.
