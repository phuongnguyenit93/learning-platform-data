# Ghi nhận thời điểm phát hiện và nguồn thông tin ban đầu

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Trọng tâm:** Ghi nhận kịp thời và có thể kiểm chứng **khi nào tổ chức nhận biết một sự cố**, **tín hiệu nào dẫn đến nhận biết đó**, **ai tiếp nhận**, và **bằng chứng đến từ đâu**. Thực hành phân biệt thời điểm sự cố bắt đầu với thời điểm cảnh báo, phản ánh, xác nhận và công bố incident; dùng dữ liệu này để triage, phối hợp Incident Command, truyền thông khẩn cấp, xác nhận khôi phục và viết postmortem không đổ lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thời điểm bắt đầu tác động**, **thời điểm sự kiện xảy ra**, **thời điểm nguồn đo nhìn thấy**, **thời điểm gửi/nhận cảnh báo**, **thời điểm phát hiện có thể hành động**, **thời điểm xác nhận**, **thời điểm mở incident** và **thời điểm xác nhận phục hồi**.
2. Chọn và ghi nhận **nguồn thông tin ban đầu** từ SLI, metrics, logs, traces, synthetic, RUM, kết quả nghiệp vụ, hỗ trợ khách hàng, đối tác hoặc nhân viên trực mà không suy đoán quá mức.
3. Chuẩn hóa timestamp theo **UTC/ISO 8601**, giữ múi giờ gốc, nguồn đồng hồ, độ trễ thu thập, độ tin cậy và những mốc chưa xác định.
4. Thiết kế một **phiếu tiếp nhận tối thiểu** và **timeline sự kiện không làm mất lịch sử**: ai báo, đã quan sát điều gì, phạm vi nào bị ảnh hưởng, giả thuyết nào còn chưa kiểm chứng.
5. Đánh giá chứng cứ và liên kết nhiều phản ánh trùng nhau nhưng vẫn bảo toàn **mốc phát hiện đầu tiên** và mọi nguồn độc lập.
6. Tính, diễn giải và chỉ ra giới hạn của **detection latency, acknowledgment latency, MTTD, MTTA** khi thời điểm bắt đầu tác động chỉ là ước lượng.
7. Chuyển bản ghi phát hiện thành quyết định severity/Incident Command, truyền thông có mức độ chắc chắn rõ ràng, handoff giữa ca trực và dữ liệu phục vụ postmortem.
8. Diễn tập ghi nhận sự cố có nguồn cảnh báo đến trễ, đồng hồ lệch, một cohort bị lỗi âm thầm và hệ giám sát mất tín hiệu.

## 2. Vì sao vài phút đầu cần được ghi đúng?

Một dịch vụ checkout trả HTTP 202 và các pod đều `Ready`. Một số giao dịch thanh toán không được xác nhận trong thời hạn. Khách hàng đầu tiên nhìn thấy đơn bị treo lúc 09:06; hệ thống SLI phát một alert lúc 09:12; on-call nhận page lúc 09:13, xác nhận lúc 09:17; Incident Commander tuyên bố incident lúc 09:21. Đến 10:10, đối soát phát hiện sự cố đã bắt đầu từ 09:03.

Nếu chỉ ghi “Incident bắt đầu 09:21”, ta đánh mất khoảng tác động trước khi tổ chức mở incident. Nếu chỉ ghi “Phát hiện 09:03” sau hậu kiểm, ta **đánh đồng thời điểm bắt đầu tác động với thời điểm tổ chức thực sự biết**, làm sai đánh giá khả năng phát hiện. Nếu ghi “Đã biết nguyên nhân từ 09:12”, ta có thể đang biến một giả thuyết ban đầu thành sự thật.

Một bản ghi phát hiện tốt trả lời:

- **Tín hiệu xuất hiện lúc nào?** Theo đồng hồ của hệ nào, với độ trễ nào?
- **Đội vận hành biết lúc nào?** Ai/đường cảnh báo nào nhận và có thể hành động?
- **Nguồn đầu tiên là gì?** Alert SLI, synthetic, support, partner hay một người kiểm tra thủ công?
- **Tín hiệu nói lên điều gì?** Triệu chứng và nhóm ảnh hưởng; nó chưa chắc nói lên nguyên nhân.
- **Bằng chứng nào kèm theo?** Dashboard, event ID, ticket, trace/log, phiên bản, khoảng đo.
- **Còn điều gì chưa biết?** Mốc bắt đầu tác động, số người dùng, correctness hay phạm vi lan rộng.

Những thông tin này phục vụ **phản ứng ngay**, đồng thời cho phép đánh giá công bằng đường phát hiện sau sự cố.

## 3. Từ sự kiện kỹ thuật đến nhận biết sự cố: các mốc thời gian

Một incident không chỉ có một timestamp. Cần thống nhất từ điển mốc thời gian để người trực, hệ thống điều phối và postmortem không sử dụng cùng một tên cho những sự kiện khác nhau.

| Trường gợi ý | Định nghĩa vận hành | Nguồn chứng cứ thường gặp |
| --- | --- | --- |
| `impact_started_at` | Thời điểm sớm nhất được xác minh/ước lượng khi người dùng bắt đầu chịu tác động | Domain events, SLI, RUM, synthetic, lịch sử hỗ trợ, đối soát |
| `signal_occurred_at` | Khi sự kiện mà một nguồn mô tả thực sự xảy ra theo đồng hồ nguồn | Timestamp request, browser event, partner event |
| `signal_observed_at` | Khi probe/agent/ứng dụng quan sát được triệu chứng | Probe run, metric sample, log event |
| `signal_emitted_at` | Khi hệ thống nguồn gửi alert/report/event ra ngoài | Alert rule transition, webhook, ticket submitted |
| `signal_received_at` | Khi hệ nhận thông tin của tổ chức ghi nhận được nó | Alert gateway, helpdesk API, incident ingestion |
| `detected_at` | Khi tín hiệu đáng tin đủ để tổ chức/hệ điều phối **nhận biết một nghi vấn có thể hành động**, theo định nghĩa đã thống nhất | Incident event được nhận, alert chuyển vào tuyến trực, triage tiếp nhận |
| `acknowledged_at` | Khi người có trách nhiệm xác nhận đã nhận và bắt đầu sở hữu việc xử lý | Pager ACK, helpdesk assignment, on-call handoff |
| `incident_declared_at` | Khi người có thẩm quyền quyết định mở/quy định mức incident | Nhật ký Incident Commander, incident tool |
| `impact_confirmed_at` | Khi tác động người dùng được xác minh đủ rõ | Synthetic/domain reconciliation, RUM, ticket đối chiếu |
| `mitigation_started_at` | Khi biện pháp giảm thiểu bắt đầu được thực thi | Change/audit log, incident timeline |
| `impact_ended_at` | Thời điểm tác động mới chấm dứt theo bằng chứng | SLI, synthetic, trạng thái nghiệp vụ |
| `residual_cleared_at` | Khi backlog/giao dịch tồn/hậu quả sai dữ liệu được giải quyết hoặc chuyển owner theo policy | Đối soát, checklist khôi phục |
| `incident_closed_at` | Khi incident được chính thức đóng trong hệ thống điều phối | Incident tool, IC decision |

Không phải incident nào cũng có đủ mọi mốc, nhất là trong vài phút đầu. **Để trống kèm lý do “chưa biết” tốt hơn tự bịa thời điểm**. Các mốc tác động quá khứ có thể được bổ sung sau nhưng phải ghi nguồn chứng cứ và thời điểm sửa.

### 3.1. Một timeline minh họa

```mermaid
timeline
    title Ví dụ: tác động xảy ra trước khi đội trực biết
    09:03 : Tác động checkout bắt đầu (xác minh sau)
    09:06 : Người dùng đầu tiên quan sát lỗi
    09:12 : Cảnh báo SLI phát
    09:13 : Pager nhận notification
    09:17 : On-call ACK
    09:21 : IC tuyên bố incident
    09:33 : Bắt đầu biện pháp giảm thiểu
    10:10 : Xác nhận hết tác động mới
    10:35 : Xử lý xong giao dịch tồn
```

Mọi mốc trên đều **giả định**. Trong production, cần gắn múi giờ và độ tin cậy cho từng mốc. Không lấy timeline mô tả lại sau sự cố thay cho bản ghi nguồn nguyên thủy.

### 3.2. “Phát hiện” phải có quy ước nhất quán

Có ít nhất ba cách tổ chức dùng từ “detect”:

1. **Máy quan sát:** một rule lần đầu đánh giá điều kiện bất thường.
2. **Hệ thống nhận alert có thể hành động:** alert được nhận bởi tuyến điều phối/pager hoặc một ticket hỗ trợ đã được intake theo quy tắc.
3. **Con người hiểu sự cố:** on-call đọc, kiểm chứng và nhận trách nhiệm.

Chọn một định nghĩa **chuẩn cho `detected_at`**, đồng thời lưu mốc còn lại dưới tên riêng. Ví dụ bài này đề xuất `detected_at` là **lúc hệ tiếp nhận incident/on-call nhận được tín hiệu đủ liên quan để hành động**, dù chưa xác nhận root cause. `acknowledged_at` là lúc người chịu trách nhiệm xác nhận. Tổ chức dùng định nghĩa khác cần ghi rõ trong data contract trước khi so sánh MTTD.

**Không đẩy `detected_at` lùi về `impact_started_at` sau khi postmortem** chỉ để số liệu đẹp hơn. Mốc bắt đầu tác động và mốc nhận biết là hai điều khác nhau.

## 4. Nguồn thông tin ban đầu: phân loại và ý nghĩa

Nguồn đầu tiên được tổ chức nhận biết có thể không phải nguồn đo sớm nhất về mặt thời gian vật lý. Nó chỉ là **kênh đầu tiên đem đến tín hiệu có thể hành động** trong phạm vi điều phối.

| Nguồn ban đầu | Ví dụ tín hiệu | Ưu điểm | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| **Alert SLI/SLO** | Checkout completion dưới SLO, burn rate cao | Đo tác động định lượng theo hành trình | Định nghĩa `good/bad`, mẫu số, số mẫu, delay, cohort |
| **Metrics hạ tầng** | Disk đầy, saturation, queue age cao | Phát hiện nguy cơ sớm | Chưa chứng minh người dùng chịu lỗi |
| **Logs** | Schema mismatch hoặc exception tăng | Có ngữ cảnh kỹ thuật | Có thể là retry nội bộ; log đến trễ hoặc nhiều log/operation |
| **Traces** | Timeout ở dependency, lỗi một span | Thấy đường xử lý và cơ chế | Sampling, trace rời rạc, không đo quy mô |
| **Synthetic E2E** | Không hoàn tất login/checkout ở vùng A | Chủ động kiểm tra từ ngoài vào | Fixture/token/probe có thể lỗi; phạm vi kiểm thử hẹp |
| **RUM/client** | Crash, JS error, login loop của app v5.4 | Gần trải nghiệm người dùng thật | Mất telemetry khi client không tải được |
| **Domain/đối soát** | Thanh toán đã chấp nhận nhưng đơn quá hạn | Phản ánh kết quả nghiệp vụ | Có thể cần cutoff và độ trễ đồng bộ |
| **Hỗ trợ khách hàng** | Ticket “đã trả tiền nhưng chưa có đơn” | Phát hiện lỗi khó thấy qua metrics | Báo muộn, trùng ticket, thời điểm người dùng có thể ước lượng |
| **Đối tác** | Callback gửi thất bại, batch settlement lệch | Quan sát ngoài ranh giới dịch vụ | Clock/định nghĩa trạng thái khác, báo cáo có thể tới trễ |
| **Nhân viên vận hành/kiểm tra thủ công** | Phát hiện dashboard trống, thử dịch vụ lỗi | Linh hoạt phát hiện góc khuất | Cần giữ quy trình tái hiện và timestamp khách quan |

### 4.1. “Nguồn ban đầu” không phải “nguyên nhân gốc”

Một ticket từ khách hàng có thể là **nguồn phát hiện đầu tiên**, trong khi nguyên nhân sau đó được xác định là lỗi schema deploy. Tương tự, alert `DatabaseConnectionsHigh` là nguồn báo ban đầu nhưng thực tế sự cố có thể do mạng, chưa chắc database hỏng.

Bản ghi cần phân tách:

- `initial_source_type`: loại nguồn nhận biết đầu tiên.
- `initial_source_reference`: tham chiếu đến bản ghi nguồn.
- `initial_symptom`: triệu chứng được báo, không suy đoán.
- `root_cause_hypothesis`: giả thuyết kỹ thuật, có thể thay đổi.
- `root_cause_confirmed`: chỉ có sau điều tra đủ bằng chứng.

Nếu nguồn đầu tiên sai nhưng dẫn đến điều tra một incident thật, vẫn cần giữ nguyên nó như **bằng chứng lịch sử của cách tổ chức nhận biết**, đồng thời ghi giới hạn hoặc kết luận về độ tin cậy.

### 4.2. Nguồn đầu tiên có thể là hỗ trợ/đối tác

Không nên ưu tiên mặc định “alert tự động” hơn báo cáo từ người dùng. Một lỗi chỉ ảnh hưởng một tenant hoặc phiên bản client nhỏ có thể được khách hàng báo trước khi hệ giám sát có đủ mẫu để alert. Về vận hành:

1. Ghi **thời điểm hệ hỗ trợ nhận ticket** (server timestamp).
2. Ghi **thời điểm người dùng nói lỗi xảy ra** dưới dạng một quan sát riêng, có mức độ tin cậy.
3. Lưu **triệu chứng và nhóm ảnh hưởng**, không biến lời kể thành kết luận root cause.
4. Escalate theo rủi ro thay vì chờ alert metrics thứ hai nếu tính đúng đắn, mất dữ liệu hay quyền truy cập có nguy cơ cao.
5. Khi alert tự động đến sau, thêm vào bảng chứng cứ và xác định liệu đó là cùng incident hay sự cố độc lập.

### 4.3. Khi nhiều nguồn đồng thời

Nếu synthetic thất bại lúc 10:04:30, alert đến pager lúc 10:05:10 và ticket hỗ trợ vào lúc 10:05:25, có thể ghi:

- `initial_detection_source = "synthetic"` **nếu** synthetic đã đưa thông tin có thể hành động vào kênh điều phối lúc 10:04:30.
- `first_alert_received_at = 10:05:10` nếu pager là mốc đầu tiên có thể hành động thật.
- `first_support_report_received_at = 10:05:25` là nguồn xác nhận bổ sung.

Quyết định phụ thuộc **kênh nhận biết thực tế**, không chỉ timestamp từ một backend mà không ai nhìn thấy. Phải giữ tất cả các nguồn có ích, cùng các mốc đầu tiên theo loại, thay vì ghi đè mọi thứ bằng nguồn mới đến.

## 5. Tính nguyên gốc và khả năng kiểm chứng của bằng chứng

Một bản ghi nguồn cần trả lời: **ai hoặc hệ nào nói điều gì, vào thời điểm nào, chúng ta nhận được khi nào và lưu bản gốc ở đâu?**

### 5.1. Các trường tối thiểu cho một quan sát

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `observation_id` | ID duy nhất cho quan sát trong incident log | `OBS-0042` |
| `incident_id` | Incident liên kết; có thể chưa có khi intake | `INC-2026-018` |
| `source_type` | Alert, RUM, synthetic, support, partner, domain... | `support_ticket` |
| `source_system` | Hệ tạo ra thông tin | `helpdesk` |
| `source_record_id` | ID bản ghi gốc để khử trùng | `TICKET-1048` |
| `occurred_at` | Mốc sự kiện nguồn tuyên bố xảy ra | `2026-12-01T02:06:00Z` |
| `observed_at` | Mốc nguồn thực sự quan sát | `2026-12-01T02:07:00Z` |
| `received_at` | Mốc hệ intake ghi nhận bằng server clock | `2026-12-01T02:10:16Z` |
| `time_source` | Nguồn đồng hồ / timezone ban đầu | `customer_local_time_UTC+07` |
| `time_confidence` | Độ chắc chắn hoặc khoảng sai số | `approximate ±5m` |
| `symptom` | Triệu chứng không suy đoán nguyên nhân | “Checkout pending sau 2 phút” |
| `scope` | Service, môi trường, region, provider, app version | `checkout / prod / provider-b` |
| `evidence_ref` | Tham chiếu nguồn có phân quyền | `ticket://TICKET-1048` |
| `recorded_by` | Hệ thống/người ghi và vai trò | `support-oncall` |
| `recorded_at` | Khi quan sát được thêm vào incident timeline | `2026-12-01T02:11:00Z` |

Không phải hệ thống nào cũng thu đủ mọi trường ngay khi phát hiện. Nhưng ít nhất phải có **nguồn, triệu chứng, thời gian tiếp nhận, phạm vi ban đầu và người/nhóm chịu trách nhiệm kiểm chứng**.

### 5.2. Mẫu JSON minh họa

```json
{
  "observation_id": "OBS-0042",
  "incident_id": "INC-2026-018",
  "source_type": "support_ticket",
  "source_system": "helpdesk",
  "source_record_id": "TICKET-1048",
  "occurred_at": "2026-12-01T02:06:00Z",
  "observed_at": null,
  "received_at": "2026-12-01T02:10:16Z",
  "time_provenance": "customer_reported_local_time",
  "time_confidence": "approximate_5_minutes",
  "symptom": "Checkout vẫn pending quá 2 phút",
  "scope": {
    "service": "checkout",
    "environment": "production",
    "region": "region-a",
    "provider": "provider-b"
  },
  "evidence_ref": "ticket://TICKET-1048",
  "triage_status": "needs_verification",
  "recorded_by": "support-oncall",
  "recorded_at": "2026-12-01T02:11:00Z"
}
```

Đây là cấu trúc **học tập**, không phải schema triển khai bắt buộc. Trong bản ghi thực, không đưa số thẻ, token, email, payload giao dịch thô hay dữ liệu nhạy cảm vào trường mô tả công khai. Tham chiếu chứng cứ phải được phân quyền phù hợp.

### 5.3. Độ tin cậy của nguồn cần tách khỏi mức độ nghiêm trọng

Một khách hàng mô tả “đã bị trừ tiền hai lần” chưa đủ để khẳng định có hai charge cuối cùng; nhưng đây là **nguy cơ nghiêm trọng cần điều tra khẩn**. Nên ghi:

- **Observed:** người dùng báo thấy hai giao dịch trong ứng dụng ngân hàng.
- **Hypothesis:** hệ checkout retry không có idempotency.
- **Unknown:** giao dịch đang giữ tiền tạm thời hay đã settlement hai lần.
- **Next verification:** đối soát payment intent/charge với nhà cung cấp theo khóa nghiệp vụ.

Không dùng nhãn `unverified` như lý do tự động bỏ qua một tín hiệu có hậu quả tiềm ẩn lớn.

## 6. Chuẩn hóa thời gian, múi giờ và sai số

### 6.1. Dùng UTC làm mốc trao đổi chung

Mỗi timestamp máy nên được lưu ở dạng **ISO 8601 có offset** hoặc chuẩn hóa UTC, ví dụ:

```text
2026-12-01T09:13:00+07:00  # giờ địa phương UTC+07
2026-12-01T02:13:00Z       # cùng thời điểm theo UTC
```

Khi hiển thị cho người trực ở các khu vực khác nhau, có thể hiển thị múi giờ địa phương nhưng phải giữ giá trị UTC/offset chuẩn. Không lưu chỉ chuỗi “09:13” không ngày, timezone và không biết nó đến từ đâu. Tránh giả định mọi quốc gia đều có offset cố định quanh năm; một số vùng sử dụng giờ mùa hè.

### 6.2. Phân biệt thời gian sự kiện và thời gian intake

Một log có timestamp `02:00Z` được backend nhận lúc `02:08Z` vì queue bị kẹt. Nếu đội trực lần đầu thấy nó lúc 02:08, không thể nói hệ điều phối “đã phát hiện lúc 02:00” chỉ vì log có thời gian cũ.

Nên giữ cả:

- `occurred_at`: event xảy ra tại nguồn theo đồng hồ nguồn.
- `received_at`: receiver đáng tin nhận.
- `detected_at`: lúc có tín hiệu có thể hành động theo policy.
- `recorded_at`: lúc người/ứng dụng đưa observation vào nhật ký.

Dùng độ trễ thu thập để đánh giá **sự chậm của đường phát hiện**, không đánh tráo mốc thời gian.

### 6.3. Lệch đồng hồ và độ không chắc chắn

Các hệ phân tán có thể có:

- Client chỉnh đồng hồ sai hoặc dùng timezone cục bộ.
- Đối tác lưu thời gian theo định dạng không rõ offset.
- Máy chủ chưa đồng bộ NTP hoặc bị lệch.
- Logs được batch upload sau khi sự kiện xảy ra.
- Trace bị sampling, span async thiếu context.
- Thời điểm user “bắt đầu thấy lỗi” là hồi tưởng và thường xấp xỉ.

Nếu chỉ biết sự cố bắt đầu **trong khoảng 09:00–09:05**, hãy ghi một **khoảng ước lượng** hoặc trường `earliest_possible_at / latest_possible_at` thay vì giả một timestamp chính xác tới giây. Ghi `confidence` và nguồn lập luận.

Ví dụ:

```yaml
impact_start_estimate:
  earliest: "2026-12-01T02:00:00Z"
  latest: "2026-12-01T02:05:00Z"
  confidence: moderate
  basis: "Synthetic 02:00 pass, RUM bắt đầu báo lỗi 02:05"
```

Khoảng ước lượng không tự có nghĩa mọi thời điểm bên trong đều có lỗi; đây là cách biểu diễn **giới hạn chứng cứ**.

### 6.4. Tính độ trễ bằng đồng hồ đáng tin

Khi đo khoảng thời gian giữa hai timestamp từ **hai thiết bị khác nhau**, phải kiểm tra đồng bộ đồng hồ hoặc chấp nhận sai số. Với phép đo thời gian trôi qua **trên cùng tiến trình**, dùng monotonic clock nếu ứng dụng hỗ trợ; không dùng wall clock thay đổi do NTP điều chỉnh cho timeout chính xác.

Trong timeline incident nhiều hệ thống, chọn một nguồn thời gian intake đáng tin làm mốc so sánh, giữ đồng hồ nguồn để điều tra; đừng âm thầm sửa timestamp nguồn mà không lưu lịch sử.

## 7. Phiếu tiếp nhận incident: ghi ít nhưng đủ hành động

Giai đoạn đầu thường bận rộn; phiếu quá dài khiến người trực chậm phản ứng. Mẫu tối thiểu nên hoàn tất trong vài câu, cho phép bổ sung sau.

### 7.1. Mẫu intake tối thiểu

```text
Incident candidate: [ID hoặc trạng thái chưa mở]
Detected at (UTC/offset): [thời điểm đội/hệ nhận tín hiệu]
Initial source: [loại nguồn + ID/link có phân quyền]
Observed symptom: [người dùng không làm được gì; không phán root cause]
Affected scope: [service / environment / region / cohort; mức chắc chắn]
Evidence: [SLI, số mẫu, probe, ticket, partner event]
Impact start: [known / estimated interval / unknown]
Risk: [mất dữ liệu, correctness, security, tài chính, availability...]
Owner: [on-call hoặc nhóm nhận triage]
Next action/check: [phép xác minh + thời điểm]
Incident declaration/severity: [pending hoặc người quyết định + mốc]
```

Phiếu này **không thay thế** ticket đầy đủ của incident sau khi mở. Nó đảm bảo khi chuyển ca hoặc nhờ một đội khác hỗ trợ, không phải hỏi lại “đã thấy lỗi từ lúc nào, ai báo, kiểm tra gì rồi?”.

### 7.2. Điều nên ghi ngay và điều có thể bổ sung

**Ngay lúc tiếp nhận:**

- Timestamp **receiver** (tự động nếu có), source ID, triệu chứng, phạm vi sơ bộ.
- Dẫn chứng sẵn có và độ mới: số mẫu, vùng, phiên bản, điểm synthetic.
- Người nhận, owner, bước kiểm chứng tiếp theo và trigger escalation.

**Sau khi có thêm thời gian/bằng chứng:**

- Mốc bắt đầu tác động được ước lượng hoặc xác minh.
- Tập người dùng/giao dịch ảnh hưởng, severity chính thức.
- Root cause, mitigation, khôi phục, hậu quả tồn.
- Bài học và action items.

Tránh buộc người trực phải **điền nguyên nhân** hoặc **thời gian bắt đầu chính xác** trong lúc chưa có dữ liệu; điều đó khuyến khích suy đoán được ghi thành sự thật.

## 8. Timeline phải giữ lịch sử, không ghi đè bằng kết luận mới

### 8.1. Ba lớp thông tin

1. **Raw event:** cảnh báo, ticket, log, webhook, quyết định, giao dịch, thao tác triển khai được ghi nhận từ nguồn.
2. **Incident timeline:** một chuỗi sự kiện được chuẩn hóa, có liên kết tới raw event và chú thích của người điều phối.
3. **Reconstructed timeline:** kết luận sau đối soát/postmortem, có thể bổ sung mốc tác động sớm hơn hoặc sửa giả thuyết.

Không làm biến mất sự thật rằng đội trực **lần đầu nhận tín hiệu lúc 09:13** chỉ vì hậu kiểm tìm được một log lúc 09:02.

### 8.2. Nhật ký theo mô hình append-only

```text
09:13Z OBSERVED:
  Pager nhận alert CheckoutCompletionDegraded (alert ID A-210).
  Detected_at theo policy = 09:13Z.
  Chưa xác định impact_started_at.

09:17Z ACKNOWLEDGED:
  On-call nhận việc, đang kiểm chứng provider B.

09:21Z DECLARED:
  Incident Commander mở incident INC-018, severity theo đánh giá sơ bộ.

10:10Z RECOVERY_VERIFIED:
  Không còn checkout mới quá hạn theo SLI và synthetic đại diện.

10:35Z RESIDUAL_CLEARED:
  Giao dịch tồn được đối soát.

11:20Z RECONSTRUCTED:
  Domain outcome cho thấy impact_started_at ước lượng 09:03Z.
  Bằng chứng: reconciliation batch X và trace có quyền.
  Không sửa detected_at = 09:13Z.
```

Nếu một entry sai, ghi entry **correction** tham chiếu bản cũ, lý do, người sửa và bằng chứng. Một hệ thống có thể cho phép sửa trực tiếp trong giao diện, nhưng nên giữ **audit log/version history** để truy được nội dung ban đầu.

### 8.3. Xử lý nguồn tới muộn

Giả sử đối tác gửi webhook lúc 09:40, payload ghi lỗi đã bắt đầu lúc 09:01. Người trực trước đó đã nhận alert SLI lúc 09:13.

- `partner_event_occurred_at = 09:01` theo tuyên bố của đối tác.
- `partner_report_received_at = 09:40` theo server nhận.
- `detected_at = 09:13` vẫn giữ nếu đó là tín hiệu có thể hành động đầu tiên.
- `impact_started_at` có thể được điều chỉnh sau xác minh, không mặc định lấy 09:01 chỉ vì đối tác báo.
- `initial_source` vẫn là alert SLI, còn partner được thêm vào **bằng chứng tái dựng phạm vi**.

Mốc “sớm nhất trong payload” không phải lúc tổ chức biết.

## 9. Khử trùng phản ánh mà không đánh mất nguồn phát hiện đầu tiên

Một incident có thể tạo 50 ticket, 12 cảnh báo, 3 thông báo đối tác và 20 lượt synthetic fail. Nếu ghi tất cả thành incident riêng, lịch sử bị phân mảnh; nếu gộp hết và chỉ giữ một dòng “Alert storm”, nguồn đầu tiên và độ tin cậy biến mất.

### 9.1. Hai loại khóa khác nhau

- **`source_event_key`:** nhận diện đúng bản ghi nguồn, ví dụ `helpdesk:TICKET-1048` hoặc `alertmanager:fingerprint+startsAt` để tránh ingest trùng.
- **`incident_correlation_key`:** liên hệ các quan sát theo hành trình, thời gian, failure domain và triệu chứng có bằng chứng; có thể cần con người đánh giá.

Một email được hỗ trợ chuyển tiếp ba lần có thể có ba message ID nhưng vẫn là **một phản ánh gốc**; phải giữ đường dẫn tới nguồn nguyên thủy. Hai ticket độc lập từ hai người dùng khác nhau về cùng lỗi không nên xóa mất như “duplicate vô ích” vì chúng bổ sung bằng chứng phạm vi.

### 9.2. Ví dụ xử lý sự kiện

```mermaid
flowchart TD
    A[Alert / ticket / partner webhook / synthetic] --> B[Receiver đóng dấu received_at]
    B --> C[Chuẩn hóa timestamp, source ID, scope]
    C --> D{Đã nhận cùng source event?}
    D -- Có --> E[Link duplicate, không tạo observation mới]
    D -- Không --> F[Tạo observation, giữ bản gốc]
    F --> G{Có incident candidate phù hợp?}
    G -- Có --> H[Liên kết có bằng chứng, giữ timestamp nguồn]
    G -- Chưa --> I[Tạo candidate hoặc escalate theo rủi ro]
    H --> J[Đánh giá earliest actionable detection]
    I --> J
    J --> K[Owner triage / IC / timeline]
```

Tương quan chỉ theo khoảng thời gian có thể gộp nhầm: cùng 09:10 có thể xảy ra lỗi mạng region-a **và** sự cố tính đúng đắn region-b độc lập. Giữ khả năng tách incident, lưu mọi observation và nguyên nhân thay đổi liên kết.

### 9.3. Khi nhập hai incident thành một

Nếu hai đội mở incident riêng rồi xác nhận chung một tác động:

1. Ghi cả hai incident ID ban đầu và thời điểm mỗi đội nhận biết.
2. Chọn incident điều phối chính theo quy trình, không xóa lịch sử.
3. Khi tính `detected_at` của incident hợp nhất, dùng **mốc có thể hành động sớm nhất được chứng minh thuộc cùng tác động** theo policy.
4. Ghi việc hợp nhất, người quyết định và căn cứ.
5. Không lấy một thông báo chỉ “warning tài nguyên” từ nhiều giờ trước làm phát hiện của outage nếu tại thời điểm đó nó không đủ liên hệ hoặc không được hệ điều phối tiếp nhận theo định nghĩa detection.

Ngược lại, nếu phải tách một incident thành hai, cần phân bổ nguồn và tác động đúng cho từng sự cố, tránh quy chụp mọi mốc phát hiện về một alert ban đầu.

## 10. Tự động hóa nguồn thời gian từ alert và helpdesk

### 10.1. Receiver nên đóng dấu độc lập

Khi hệ thống nhận webhook hoặc event, receiver có thể lưu:

```json
{
  "event_id": "alert-210",
  "source": "alertmanager",
  "source_fingerprint": "checkout-region-a-completion",
  "source_started_at": "2026-12-01T02:12:00Z",
  "transport_received_at": "2026-12-01T02:13:04Z",
  "intake_recorded_at": "2026-12-01T02:13:05Z",
  "owner_route": "payments-oncall",
  "delivery_status": "accepted",
  "alert_state": "firing",
  "labels": {
    "service": "checkout",
    "region": "region-a",
    "severity": "critical"
  },
  "evidence_ref": "alert://alert-210"
}
```

`source_started_at` mô tả thời điểm alert source báo rằng alert bắt đầu firing, **không phải** `impact_started_at` của dịch vụ. `transport_received_at` được đóng bởi receiver gần đường điều phối nên hữu ích để đo chậm giao thông báo. `delivery_status="accepted"` chỉ cho thấy hệ tiếp nhận đã nhận; **không chứng minh on-call đã đọc hoặc ACK**.

### 10.2. Tách các đoạn trễ của hệ cảnh báo

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Dịch vụ/SLI
    participant R as Rule evaluator
    participant A as Alert router
    participant P as Paging provider
    participant O as On-call
    participant IC as Incident Commander
    U->>S: Tác động bắt đầu
    S->>R: Telemetry được thu thập
    R->>A: Alert firing
    A->>P: Notification gửi đi
    P->>O: Page được giao
    O-->>P: ACK
    O->>IC: Báo cáo ảnh hưởng và chứng cứ
    IC-->>O: Incident declared
```

Các đoạn trễ khác nhau cần cách cải tiến khác nhau:

- **Impact → có telemetry:** instrument, sampling, scrape interval, client coverage.
- **Có telemetry → alert firing:** rule threshold, cửa sổ thời gian, `for`, evaluation interval.
- **Alert firing → nhận notification:** group_wait, route, silence/inhibit, network, paging provider.
- **Được báo → ACK:** lịch trực, khả năng giao page, quy trình và con người.
- **ACK → quyết định incident:** độ rõ của chứng cứ, owner, kênh điều phối.

Không dùng một chỉ số “mất 20 phút để phát hiện” để quy trách nhiệm cá nhân nếu phần lớn thời gian bị mất ở telemetry hoặc notification delivery.

### 10.3. Alert bị silence hoặc không giao

Một rule firing lúc 09:10 nhưng bị silence ngoài ý muốn cho đến 09:40. Nếu on-call lần đầu nhận ticket support lúc 09:22, trong định nghĩa **phát hiện có thể hành động**, nguồn phát hiện ban đầu là **support**, không phải alert bị silence. Vẫn phải giữ event rule firing để phân tích điểm mù và cách cải tiến alerting.

Để xác định câu trả lời chính xác, cần lưu:

- `alert_firing_at` — rule trạng thái.
- `notification_attempted_at` — có cố gửi không.
- `notification_delivered_at` — receiver/pager nhận.
- `acknowledged_at` — người trực xác nhận.
- `silence/inhibition_state` — lý do alert không được chuyển đi.

Phân biệt **alert được tạo** với **tổ chức phát hiện** là điều kiện để đánh giá đúng chất lượng hệ phát hiện.

## 11. Kiểm tra độ tin cậy của timestamp từ nhiều nguồn

| Vấn đề | Tác động lên timeline | Cách xử lý |
| --- | --- | --- |
| **Client clock sai** | RUM báo thời gian trước/sau thực tế | Giữ timestamp client + thời gian server nhận, đánh dấu độ tin cậy |
| **Partner dùng local time không offset** | Không so sánh chính xác với server UTC | Yêu cầu timezone, ghi phần chưa rõ; không tự đoán offset |
| **Queue ingest chậm** | Log/event tới incident sau nhiều phút | Lưu `occurred_at` và `received_at` riêng; đo lag |
| **NTP/clock skew** | Mốc ACK có thể “sớm hơn” event firing | Kiểm tra đồng bộ đồng hồ, nguồn timestamp và khoảng sai số |
| **Dashboard refresh chậm** | Người trực tưởng alert xảy ra khi mở trang | Dùng timestamp sự kiện từ backend, không dùng giờ mở dashboard thay thế |
| **Alert grouping** | Notification đầu tiên chứa nhiều alert có `startsAt` khác nhau | Giữ startsAt từng alert và thời gian notification nhóm |
| **RUM sampling** | Sự kiện đầu tiên quan sát muộn hơn tác động thật | Xem như lower-confidence bound; bổ sung nguồn khác |
| **Ticket tạo từ email chuyển tiếp** | Thời gian ticket tạo khác thời gian người dùng gửi | Giữ email original date và thời gian helpdesk nhận, kiểm tra provenance |
| **Kết quả đối soát batch đến trễ** | Mốc tác động được tái dựng sau khi hồi phục | Chỉnh impact estimate có audit, không backdate detected_at |
| **Timestamp tự do không ngày** | Trùng 09:00 hôm nay và hôm qua | Bắt buộc ngày, timezone và nguồn để so sánh |

### 11.1. Một cặp bằng chứng có vẻ mâu thuẫn

Synthetic ghi fail ở `2026-12-01T02:08:30Z`, còn support nói “từ khoảng 09:00 giờ Việt Nam”, tức khoảng `02:00Z` nếu đúng ngày và UTC+07. Hai mốc **không nhất thiết mâu thuẫn**: người dùng có thể gặp lỗi sớm hơn probe, hoặc hồi tưởng bị lệch.

Không chọn mốc sớm nhất rồi ghi thành “chắc chắn”. Có thể ghi:

```text
First precise synthetic failure: 02:08:30Z (source log)
First customer-reported symptom: about 02:00Z ± 10m
First on-call actionable detection: 02:09:10Z (pager receiver)
Impact start: estimated 01:50Z–02:08:30Z, needs verification
```

Khoảng trên chỉ minh họa cách diễn đạt; ranh giới thực tế phải xuất phát từ **last-known-good**, first-known-bad và độ phủ của nguồn, không từ phép suy tùy ý.

## 12. Tính detection latency, MTTD và MTTA

### 12.1. Ba khoảng trễ quan trọng

Với thời gian UTC đã đối chiếu:

\[
\text{Detection latency} = t_{\mathrm{detected}} - t_{\mathrm{impact\ start}}
\]

\[
\text{Acknowledgment latency} =
t_{\mathrm{acknowledged}} - t_{\mathrm{notification\ delivered}}
\]

\[
\text{Time to declare} =
t_{\mathrm{incident\ declared}} - t_{\mathrm{detected}}
\]

Đây là **định nghĩa minh họa**; các tổ chức có thể chọn MTTA tính từ alert firing hoặc incident creation thay vì notification delivery. Trong dashboard phải ghi chính xác điểm bắt đầu/kết thúc. Không trộn các định nghĩa khi so sánh đội hoặc thời kỳ.

Ví dụ:

- Tác động bắt đầu 09:03.
- Hệ tiếp nhận nhận cảnh báo có thể hành động 09:13.
- Page được giao 09:14.
- On-call ACK 09:17.
- Incident tuyên bố 09:21.

Khi đó **detection latency = 10 phút**, **acknowledgment latency = 3 phút** tính từ pager delivery, **time to declare = 8 phút** tính từ detection.

### 12.2. Khi thời điểm bắt đầu chưa chắc chắn

Giả sử impact start chỉ được biết nằm giữa **09:00 và 09:05**, detected_at là **09:13**. Detection latency nằm trong khoảng:

\[
8\text{ phút} \leq \text{Detection latency} \leq 13\text{ phút}
\]

Có thể báo khoảng **8–13 phút** kèm mức chắc chắn và nguồn. Không làm tròn thành “10,5 phút chính xác” nếu không có bằng chứng chọn giữa các giá trị. Nếu hoàn toàn không xác định được impact start, ghi latency **unknown**, không gán 0.

### 12.3. MTTD và MTTA là thống kê trên tập incident

Với \(n\) incident có dữ liệu nhất quán:

\[
\mathrm{MTTD}=
\frac{1}{n}\sum_{i=1}^{n}
\bigl(t_{\mathrm{detected},i} - t_{\mathrm{impact\ start},i}\bigr)
\]

Tương tự, MTTA là trung bình các khoảng ACK theo **quy ước chung**. Cần ghi số incident đủ điều kiện, tách các trường hợp không biết thời điểm tác động và cách xử lý số liệu bị thiếu.

**Không âm thầm loại bỏ** những incident lâu mới phát hiện chỉ vì không có timestamp đẹp. Việc đó làm chỉ số lạc quan giả. Có thể báo tỷ lệ incident thiếu mốc, median/p90 latency và phân bố theo nguồn phát hiện, journey, severity để nhìn thấy điểm mù.

### 12.4. MTTD thấp chưa chắc là hệ thống tốt

- Một alert CPU sớm không đồng nghĩa đã nhận biết **sự cố người dùng** nếu không có liên hệ đủ hành động.
- Một sự cố được phát hiện rất nhanh nhưng paging không được ACK vẫn có thể kéo dài.
- Một incident có impact start khó xác định có thể làm MTTD ước lượng sai.
- Nhiều alert giả tạo MTTD “gần 0” trong thống kê alert nhưng khiến người trực kiệt sức.
- Một nhóm nhỏ khách hàng bị lỗi âm thầm có thể bị bỏ sót nếu chỉ đo incident phát hiện tự động.

Cần kết hợp MTTD với **detection coverage/recall, actionable page rate, time to first useful action, MTTA, kết quả nghiệp vụ và mức hậu quả**.

## 13. Từ ghi nhận ban đầu đến quyết định Incident Command

Ngay khi có tín hiệu đáng tin, cần phân cấp theo **tác động và rủi ro**, không phải theo loại nguồn.

### 13.1. Bảng triage ngắn

| Điều đã ghi được | Việc cần làm | Không nên chờ |
| --- | --- | --- |
| SLI checkout giảm mạnh, số mẫu đủ | Đánh giá số giao dịch lỗi và deadline, page on-call | Root cause trước khi xác minh tác động |
| Khách hàng báo thanh toán trùng | Escalate rủi ro tài chính, đối soát giao dịch an toàn | “Đủ 100 ticket” mới điều tra |
| Synthetic login fail chỉ ở một vùng | Thử vị trí thứ hai, đối chiếu RUM/support và xác định scope | Kết luận outage toàn phần từ một probe |
| Partner báo batch dữ liệu thiếu | Ghi source time, cutoff, chứng cứ đối tác và đối soát nguồn–đích | Giả định giờ đối tác trùng UTC |
| Dashboard không có mẫu trong lúc hỗ trợ tăng | Đánh dấu monitoring degraded/unknown, dùng nguồn độc lập | Tuyên bố dịch vụ khỏe vì error rate trống |
| CPU cao nhưng SLI đạt | Theo dõi saturation/rủi ro capacity và escalation thích hợp | Tự gọi incident ảnh hưởng người dùng nếu chưa có bằng chứng |

### 13.2. Bàn giao cho Incident Commander

Một handoff 60–90 giây nên nói được:

1. **Từ khi nào tổ chức biết:** `detected_at` và nguồn ban đầu.
2. **Điều biết chắc:** triệu chứng, hành trình, cohort, số mẫu hoặc phản ánh đã xác minh.
3. **Tác động bắt đầu khi nào:** confirmed/estimated/unknown, nguồn và sai số.
4. **Nguy cơ cần bảo vệ:** correctness, mất dữ liệu, thanh toán, privacy, availability, lan rộng.
5. **Điều chưa biết:** root cause, quy mô, mốc bắt đầu chính xác, telemetry thiếu.
6. **Đội đã làm gì:** ACK, kiểm chứng, thay đổi gần đây, biện pháp giảm thiểu.
7. **Đề xuất:** severity theo policy, owner, kiểm tra tiếp theo, nhịp cập nhật.

**Lưu ý:** nguồn phát hiện đầu tiên không tự quyết định severity. Một ticket khách hàng có thể báo lỗi cực kỳ nghiêm trọng; một alert 5xx có thể chỉ là thử nghiệm ở staging.

### 13.3. Quyền quyết định và thời điểm ghi nhận

Trong hệ có nhiều vai trò, phân biệt:

- **Detector/source:** sinh hoặc gửi tín hiệu.
- **Intake/on-call:** nhận, ghi nhận, xác minh nhanh và chuyển tuyến.
- **Incident Commander:** quyết định điều phối, severity, phân vai, nhịp cập nhật.
- **Investigation lead:** thử giả thuyết và ghi evidence.
- **Communications lead:** thông báo điều đã xác minh.
- **Recorder/scribe:** duy trì timeline và quyết định trong khi mọi người đang bận.

Một người có thể đảm nhiệm nhiều vai trò khi quy mô nhỏ, nhưng không nên để trách nhiệm **ghi thời điểm nhận biết và quyết định quan trọng** vô chủ.

## 14. Mẫu thông điệp phát hiện và cập nhật có độ chắc chắn rõ

### 14.1. Tin nhắn nội bộ đầu tiên

```text
Incident candidate: Checkout confirmation delayed
Detected at: 2026-12-01T02:13:04Z
Initial source: Alert SLI completion, alert ID A-210
Observed: 180/12.000 checkout hợp lệ quá hạn trong 1 giờ
Affected: provider B / region-a (đang kiểm chứng phạm vi)
Impact started: unknown; earliest observed failed completion 02:06Z
Acknowledged: 02:17Z bởi payments on-call
Root cause: chưa xác định
Next check: domain outcomes, synthetic provider B và callback logs
Decision owner: Incident Commander / pending declaration
Next update: [time with timezone]
```

Các con số và mốc trong mẫu chỉ để minh họa; nếu 180/12.000 là tỷ lệ trên **một giờ**, không được lấy “earliest failed event 02:06” làm bằng chứng chỉ bắt đầu ảnh hưởng lúc 02:06 mà bỏ qua toàn bộ cửa sổ.

### 14.2. Thông điệp bên ngoài

Người dùng không cần biết mọi timestamp nội bộ, nhưng cần biết **chức năng nào bị ảnh hưởng, từ khoảng khi nào theo bằng chứng, mức độ chắc chắn, workaround an toàn và mốc cập nhật**.

```text
Chúng tôi đang điều tra tình trạng một số giao dịch thanh toán
chưa nhận được xác nhận đơn hàng đúng hạn. Các báo cáo ban đầu
tập trung ở một phương thức thanh toán; phạm vi đầy đủ vẫn đang
được xác minh.

Đội vận hành đang kiểm tra trạng thái giao dịch và phối hợp với
đối tác. Vui lòng không tự thanh toán lại giao dịch đang pending
trước khi kiểm tra trạng thái theo hướng dẫn hỗ trợ.

Bản cập nhật tiếp theo: [thời điểm, múi giờ].
```

Không đưa `source_record_id` có thông tin khách hàng, logs chứa PII hay các chi tiết hạ tầng nhạy cảm vào thông báo công khai. Không tự khẳng định giờ bắt đầu tác động hoặc root cause khi còn là giả thuyết.

## 15. Case study: support báo sớm, monitoring chỉ báo sau

### 15.1. Bối cảnh giả định

Một nền tảng bán hàng có API checkout, đối tác thanh toán B và consumer callback. Cảnh báo dựa trên API HTTP 5xx; domain completion SLI chưa phân nhóm provider. Một thay đổi cấu hình khiến vài giao dịch qua B bị pending. Đội hỗ trợ nhận báo cáo đầu tiên trước khi alert SLO mới được kích hoạt.

**Tất cả mốc thời gian và số liệu bên dưới là ví dụ giả định.**

| Mốc UTC | Sự kiện và nguồn | Điều có thể ghi ngay | Điều chưa chắc |
| --- | --- | --- | --- |
| **02:01** | Callback mapping thay đổi | Có một change marker | Chưa chứng minh change gây lỗi |
| **02:03** | Giao dịch đầu tiên sau đó xác minh bị quá hạn | Có thể đưa vào `impact_started_at` sau hậu kiểm | Lúc 02:03 chưa ai biết |
| **02:06** | Khách hàng A gặp đơn pending, lưu trong thiết bị | `signal_occurred_at` nếu timestamp client đáng tin | Clock client có thể lệch |
| **02:09** | Khách hàng gửi yêu cầu hỗ trợ | `report_submitted_at` theo hệ client/email | Ticket chưa chắc được hệ hỗ trợ nhận |
| **02:10** | Helpdesk nhận ticket `T-1048` | `signal_received_at` từ server intake | Chưa có đủ quy mô |
| **02:12** | Support triage nhận trách nhiệm và xác định nguy cơ thanh toán | `detected_at` theo policy nếu đây là tín hiệu có thể hành động đầu tiên | Root cause và mức severity |
| **02:14** | Synthetic provider B thất bại từ ngoài vào | Bằng chứng kỹ thuật bổ sung | Synthetic fixture có vấn đề không? |
| **02:17** | Domain completion SLI theo provider có tỷ lệ quá hạn tăng | Tác động đang diễn ra được đo định lượng | Mốc bắt đầu chính xác |
| **02:19** | IC tuyên bố incident, phân công payments/support | `incident_declared_at` | Chưa thể công bố root cause |
| **02:28** | Traces và callback logs hỗ trợ giả thuyết cấu hình sai | Thu hẹp nguyên nhân, đề xuất giảm thiểu | Chưa biết mọi pending được xử lý chưa |
| **02:33** | Cấu hình được khôi phục có kiểm soát | `mitigation_started/completed` theo audit | Chưa chắc người dùng đã hết lỗi |
| **02:45** | Synthetic và SLI cohort cho thấy lỗi mới đã hết | `impact_ended_at` theo cửa sổ kiểm chứng | Có thể còn giao dịch tồn |
| **03:05** | Đối soát hoàn tất xử lý giao dịch pending | `residual_cleared_at` | Cần kiểm tra hỗ trợ khách hàng còn ca riêng không |
| **04:00** | Post-incident review tìm lại giao dịch quá hạn từ 02:03 | Bổ sung `impact_started_at=02:03` có bằng chứng | Không sửa `detected_at=02:12` |

### 15.2. Chọn nguồn phát hiện đầu tiên

Trong ví dụ này, **helpdesk/support triage** là nguồn phát hiện có thể hành động đầu tiên theo policy: lúc **02:12**, support biết có triệu chứng nghiêm trọng và tiếp nhận điều tra. Ticket được helpdesk nhận lúc **02:10**, nhưng cần phân biệt “inbox có thông tin” với “tuyến trực đã nhận biết” theo định nghĩa. Synthetic 02:14 và domain SLI 02:17 là nguồn **xác nhận bổ sung**, không ghi đè nguồn ban đầu.

Nếu tổ chức định nghĩa phát hiện ở **ngay khi hệ helpdesk tự động chuyển ticket nghiêm trọng vào hàng đợi incident**, mốc phát hiện có thể là **02:10** thay vì 02:12. Điều cần thiết là **quy tắc nhất quán, có audit**, không phải chọn mốc đẹp nhất sau sự cố.

### 15.3. Các con số phát hiện

Chọn `detected_at=02:12` và tác động sau hậu kiểm bắt đầu `02:03`:

\[
\mathrm{Detection\ latency}=9\text{ phút}
\]

Nếu on-call chính thức nhận page lúc `02:16` và ACK lúc `02:18`, acknowledgment latency theo notification delivery là **2 phút**, còn khoảng từ phát hiện ở support tới ACK của on-call chính là **6 phút**. Hai khoảng có ý nghĩa khác nhau; không gọi chung là “MTTA” mà không nêu định nghĩa.

### 15.4. Nhận xét sau sự cố

- **Điều hoạt động tốt:** support báo đúng kênh, symptom rõ, IC nhận được thời gian và bằng chứng sớm.
- **Khoảng mù:** HTTP 5xx không đo kết quả sau 202; domain SLI thiếu alert theo provider hoặc cảnh báo quá muộn.
- **Cần cải tiến:** instrument completion SLI theo phương thức thanh toán, liên kết helpdesk→incident, ghi timestamp tự động tại receiver, kiểm thử synthetic E2E.
- **Cần diễn tập:** support nhận báo cáo trước metrics; on-call phải ghi initial source là support, xác minh bằng nguồn độc lập và không thay đổi detected_at sau khi tái dựng tác động.
- **Postmortem không đổ lỗi:** xem thiết kế hệ đo và quy trình phối hợp, không quy trách nhiệm cho nhân viên hỗ trợ vì người dùng thấy lỗi trước khi hạ tầng đỏ.

## 16. Case study đối lập: alert phát sớm nhưng không đến on-call

### 16.1. Kịch bản giả định

Lúc 11:00 UTC, rule SLO phát cảnh báo cho một dịch vụ đăng nhập ở region-c. Alertmanager có silence vô tình khớp rule, nên không có page. Lúc 11:08, nhân viên hỗ trợ nhận ticket về login loop và chuyển đến on-call; on-call xác nhận lúc 11:10. Lúc 11:20, đội điều tra phát hiện silence đã làm alert không được thông báo.

Đừng ghi `detected_at=11:00` **nếu** định nghĩa phát hiện của tổ chức là lúc tuyến vận hành nhận tín hiệu có thể hành động. Trong trường hợp này:

| Trường | Mốc | Nguồn |
| --- | --- | --- |
| `alert_firing_at` | 11:00 | Rule evaluation |
| `notification_delivered_at` | **Không có** | Alert bị silence |
| `support_received_at` | 11:08 | Helpdesk |
| `detected_at` | 11:08 hoặc 11:10 theo policy intake | Hệ support / on-call |
| `acknowledged_at` | 11:10 | On-call |
| `silence_discovered_at` | 11:20 | Kiểm tra Alertmanager |

Bài học là **độ trễ không chỉ ở metric/rule** mà còn ở đường thông báo. Nếu gộp mốc firing và detection, đường paging bị hỏng có thể bị che khỏi phân tích.

### 16.2. Hành động hệ thống

1. Ghi rõ mốc firing, silence, route và notification trong incident timeline.
2. Kiểm tra vì sao silence quá rộng hoặc quá hạn; audit người tạo, mục đích, matcher và expiry mà không đổ lỗi cá nhân.
3. Bổ sung watchdog canary kiểm tra toàn tuyến alert → receiver độc lập nếu phù hợp.
4. Tạo kiểm soát expiry/scope của silences và runbook xử lý support-first incident.
5. Kiểm thử luồng nhận biết khi một cảnh báo kỹ thuật có thật **nhưng con người không được báo**.

## 17. Bảo mật và quản trị dữ liệu chứng cứ

Dữ liệu ban đầu thường chứa thông tin nhạy cảm: ID giao dịch, email, số điện thoại, token, địa chỉ IP, dữ liệu thiết bị hoặc nội dung hỗ trợ.

### 17.1. Chia hai lớp thông tin

**Lớp điều phối incident (rộng nhưng kiểm soát):**

- Incident ID, source type, timestamp, triệu chứng tổng hợp.
- Service/region/cohort, mức độ ảnh hưởng, đường dẫn bằng chứng.
- Owner, severity, quyết định và mốc cập nhật.

**Lớp bằng chứng chi tiết (phân quyền chặt):**

- Các record chứa operation/customer ID, payload, traces/logs chi tiết.
- Dữ liệu đối soát, hợp đồng đối tác và audit history.
- Điều tra quyền truy cập, lộ dữ liệu hoặc thanh toán.

Không đưa token, số thẻ hay PII vào annotation alert chung, tên nhóm chat, metric label hoặc thông báo tình trạng công khai. Mọi liên kết chứng cứ phải tuân theo phân quyền, retention và quy trình bảo vệ dữ liệu của tổ chức.

### 17.2. Bảo toàn tính nguyên gốc

- Lưu link/ID nguồn và dấu thời gian tiếp nhận từ hệ thống đáng tin.
- Khi trích một đoạn log, giữ đường dẫn đến bản gốc; không chỉ copy ảnh thiếu timestamp và selector.
- Ghi ai đã sửa/tái phân loại observation, thời gian và lý do.
- Khi hợp nhất/tách incident, giữ quan hệ với bản ghi cũ.
- Với chứng cứ cần bảo toàn pháp lý/bảo mật, áp dụng quy trình chuyên biệt; không tự chuyển dữ liệu nhạy cảm sang công cụ không được phép.

### 17.3. Một nguồn không đáng tin vẫn có thể hữu ích

Một phản ánh mạng xã hội không có account xác minh có thể là manh mối để **tăng cường kiểm tra**, không phải bằng chứng chốt nguyên nhân. Một báo cáo đối tác có độ tin cậy cao về hệ của họ nhưng vẫn có thể thiếu thông tin ảnh hưởng đến dịch vụ mình.

Đánh giá **mức độ liên quan và độc lập với câu hỏi đang kiểm chứng** thay vì gắn nhãn nguồn “luôn đáng tin” hoặc “luôn vô giá trị”.

## 18. Bài thực hành: tái dựng phát hiện từ bốn nguồn không đồng bộ

### 18.1. Dữ liệu đầu vào giả định

Một dịch vụ SSO cho phép người dùng đăng nhập từ web và mobile. Sau rollout app v5.4, một số người dùng mobile mắc vòng lặp chuyển hướng. Các mốc sau dùng giờ UTC và đều **giả định**:

| ID | Nguồn | Thời gian do nguồn khai báo | Thời gian hệ nhận | Nội dung |
| --- | --- | --- | --- | --- |
| A | RUM mobile v5.4 | 07:02 | 07:07 | 30% phiên thuộc cohort không hoàn tất |
| B | Synthetic web desktop | 07:04 | 07:04 | Pass; không thử mobile |
| C | Support ticket T-31 | Người dùng nói “khoảng 14:00 giờ Việt Nam” | 07:05 | Login loop trên Android v5.4 |
| D | Alert login SLI toàn cục | Rule firing 07:10 | Pager 07:11 | Success giảm còn 99,4% |
| E | Partner SSO | Callback failed 07:01–07:08 | 07:18 | Redirect URI bị từ chối ở client mới |
| F | On-call ACK | — | 07:13 | Đã nhận page D |
| G | IC declare | — | 07:16 | Mở incident login |
| H | Nhóm hỗ trợ chuyển ticket C tới on-call | — | 07:06 | Có triệu chứng và người chịu trách nhiệm |

Giả sử policy tổ chức định nghĩa `detected_at` là **lúc tín hiệu có thể hành động đầu tiên vào kênh on-call được người chịu trách nhiệm tiếp nhận**, bao gồm ticket support có tuyến khẩn. Ticket C được support gắn cờ và gửi vào kênh trực lúc 07:06; RUM A được lưu trong backend từ 07:07 nhưng chỉ xuất hiện trên dashboard, chưa có alert tới on-call.

**Nhiệm vụ:**

1. Chọn `detected_at` và nguồn thông tin ban đầu theo policy; giải thích vì sao không lấy timestamp nguồn RUM 07:02.
2. Phân biệt các mốc `reported/received/acknowledged/declared`.
3. Viết mô tả triệu chứng chắc chắn và ba điều chưa đủ bằng chứng.
4. Đánh giá vì sao synthetic web pass không bác bỏ triệu chứng mobile.
5. Nêu cách lưu báo cáo partner đến muộn và liệu nó có làm thay đổi `detected_at` không.
6. Nếu xác minh impact start nằm trong **07:00–07:03**, tính khoảng detection latency.
7. Soạn mẫu handoff cho IC, gồm nguồn ban đầu, mức chắc chắn, owner và kiểm chứng kế tiếp.
8. Đề xuất hai cải tiến đường phát hiện và một ca diễn tập.

### 18.2. Gợi ý lời giải

**Câu 1:** `detected_at=07:06`, initial source là **support ticket T-31** nếu lúc 07:06 nó thực sự được chuyển vào tuyến trực như đề bài. RUM event 07:02 là **thời điểm client quan sát**, và hệ backend mới nhận nó lúc 07:07; nó chưa cung cấp tín hiệu có thể hành động tới on-call trước 07:06.

**Câu 2:** Người dùng báo khoảng 14:00 giờ Việt Nam, tức khoảng 07:00 UTC **nếu** đúng ngày và UTC+07, nhưng đây là thời điểm hồi tưởng. Ticket được hệ hỗ trợ nhận 07:05, được chuyển on-call 07:06, pager D giao 07:11, on-call ACK 07:13, IC declare 07:16. Không gộp các mốc này thành một.

**Câu 3:** Có bằng chứng mobile v5.4 xuất hiện login loop; RUM cohort không hoàn tất tăng và support có phản ánh. Chưa rõ: tổng số người dùng ảnh hưởng, impact start chính xác, nguyên nhân cuối ở app redirect hay partner/config, và phạm vi ngoài cohort v5.4.

**Câu 4:** Synthetic desktop thử hành trình khác; một phép thử web pass không nói mobile SSO redirect hoạt động đúng. Cần synthetic mobile, kiểm thử thiết bị v5.4 và xác minh session cuối.

**Câu 5:** Partner báo lúc 07:18 về lỗi trong khoảng 07:01–07:08: lưu `partner_event_time_range` và `partner_received_at=07:18`, giữ dẫn chiếu. Nó có thể giúp tái dựng impact start hoặc cơ chế lỗi, **không tự backdate detected_at**.

**Câu 6:** Với detected 07:06 và impact start trong 07:00–07:03, detection latency nằm trong **3–6 phút**. Nếu không biết mốc chính xác, báo khoảng cùng nguồn và độ chắc chắn, không chọn một giá trị “đẹp”.

**Câu 7 — handoff ví dụ:**

```text
Detected: 07:06Z qua support ticket T-31 chuyển on-call.
Observed: Login loop ở Android app v5.4; RUM cohort báo 30%
không hoàn tất trong khoảng đo. Web synthetic pass nhưng khác flow.
Impact start: khoảng 07:00–07:03Z, đang kiểm chứng.
Unknown: quy mô tuyệt đối, root cause, các thiết bị khác.
Owner: login on-call; IC đã mở incident 07:16Z.
Next: synthetic mobile, partner redirect logs, kiểm tra rollout v5.4.
```

**Câu 8:** Tạo login completion SLI phân nhóm `app_version/platform` và synthetic mobile E2E; liên kết helpdesk ticket có nhãn login loop vào kênh trực với timestamp chuẩn. Diễn tập ca “RUM đến trễ, ticket được hỗ trợ chuyển sớm, partner report muộn, desktop synthetic xanh” để luyện chọn nguồn phát hiện đúng.

## 19. Checklist triển khai thực tế

- [ ] Tổ chức đã định nghĩa rõ `detected_at`, `impact_started_at`, `acknowledged_at`, `incident_declared_at` và mốc khôi phục.
- [ ] Có cách lưu mốc alert firing, notification delivery và ACK **riêng biệt**.
- [ ] Receiver của alert/helpdesk/partner đóng dấu `received_at` bằng đồng hồ hệ thống đáng tin.
- [ ] Mọi timestamp trao đổi có **ngày, UTC/offset, nguồn và độ tin cậy**.
- [ ] Có trạng thái `unknown` hoặc khoảng ước lượng cho impact start chưa xác minh.
- [ ] Nguồn ban đầu được phân loại rõ: SLI, metrics, logs, traces, synthetic, RUM, business event, support, partner, manual.
- [ ] Có source ID, reference/bằng chứng, triệu chứng và phạm vi ban đầu.
- [ ] Ghi tách **observed fact**, giả thuyết root cause, severity/decision và phần chưa biết.
- [ ] Có cách khử trùng ingest event nhưng không xóa phản ánh độc lập có ích.
- [ ] Khi nguồn đến muộn, timeline được bổ sung/audit, không lùi `detected_at` tùy tiện.
- [ ] Khi hợp nhất/tách incident, giữ bản ghi gốc, mốc phát hiện của từng luồng và lý do.
- [ ] Ticket hỗ trợ/đối tác có đường escalation cho hành trình trọng yếu, không phụ thuộc toàn bộ vào metrics.
- [ ] On-call có phiếu tiếp nhận ngắn và handoff đủ thông tin cho Incident Commander.
- [ ] Khi telemetry thiếu hoặc alert bị silence, có cách kiểm chứng nguồn ngoài và ghi rõ khoảng mù.
- [ ] MTTD/MTTA dashboard nêu rõ định nghĩa, số mẫu, trường hợp missing, mức chắc chắn và nguồn phát hiện.
- [ ] Thông điệp khẩn cấp tách điều đã xác nhận với điều đang điều tra, không công bố PII.
- [ ] Điều kiện đóng incident kiểm chứng tác động người dùng, backlog, correctness và hậu quả còn tồn.
- [ ] Postmortem không đổ lỗi đánh giá đường phát hiện, chậm notification, support-first cases và cải tiến runbook.
- [ ] Đã diễn tập ít nhất một ca nhiều nguồn timestamp mâu thuẫn và một ca alert không đến người trực.

## 20. Runbook rút gọn: ghi nhận phát hiện và nguồn ban đầu

```text
TRIGGER
- SLI/alert, synthetic, RUM, business outcome hoặc phản ánh từ người dùng/đối tác
- Dấu hiệu rủi ro mất dữ liệu, correctness, bảo mật hoặc availability
- Monitoring mất tín hiệu trong khi nguồn khác báo tác động

INTAKE
1. Receiver đóng dấu received_at; lưu source_type + source_record_id.
2. Ghi symptom, journey, environment, cohort và evidence ref.
3. Phân biệt occurred_at, observed_at, emitted_at, received_at.
4. Chọn detected_at theo policy về tín hiệu có thể hành động;
   không dùng impact_started_at chưa xác minh để thay thế.
5. Ghi owner, next check, thời hạn và điều chưa biết.

TRIAGE & DECLARE
6. Kiểm tra độ mới, mẫu số, telemetry health và nguồn độc lập.
7. Ước lượng tác động/rủi ro, đặc biệt mất dữ liệu, charge trùng,
   sai quyền; escalate theo quy định dù chưa rõ root cause.
8. On-call ACK; IC quyết định mở incident và severity.
9. Ghi ACK/declare/mitigation vào timeline với nguồn và timestamp.

EVIDENCE MANAGEMENT
10. Giữ raw event và linked observations, khử trùng cùng source key.
11. Khi report đến muộn: lưu occurred_at và received_at riêng.
12. Khi sửa impact start: bổ sung chứng cứ và audit; không backdate detection.
13. Giữ dữ liệu nhạy cảm trong hệ phân quyền, chỉ chia sẻ link an toàn.

RECOVERY
14. Kiểm chứng user-facing SLI, synthetic, domain outcome theo cohort.
15. Ghi impact_ended_at và residual_cleared_at riêng.
16. Chốt timeline, nguồn ban đầu, mốc missing và mức chắc chắn.
17. Postmortem: detection gap, notification gap, ownership, runbook,
    action item có owner và kiểm thử nghiệm thu.
```

## 21. Ghi nhớ

**Ghi nhận thời điểm phát hiện là ghi lại khi nào tổ chức thực sự có thông tin có thể hành động — không phải khi lỗi bắt đầu, khi log cũ được phát hiện sau đó, hoặc khi Incident Commander chính thức tuyên bố incident.** Nguồn ban đầu là đường đã đưa triệu chứng tới tuyến xử lý, có thể là alert SLI, synthetic, dữ liệu nghiệp vụ, hỗ trợ khách hàng hoặc đối tác. Hãy giữ riêng timestamp sự kiện, lúc quan sát, lúc receiver nhận, lúc on-call ACK và lúc IC quyết định; chuẩn hóa UTC/offset, ghi sai số, bảo toàn nguồn và lịch sử sửa. Khi phát hiện bằng chứng sớm hơn sau sự cố, hãy cập nhật **ước lượng bắt đầu tác động**, không viết lại lịch sử phát hiện. Cách ghi nhận này giúp triage nhanh, truyền thông có căn cứ, đánh giá MTTD/MTTA công bằng, xác nhận khôi phục đúng và cải tiến năng lực Incident Command qua postmortem không đổ lỗi.
