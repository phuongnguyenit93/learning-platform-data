# Duy trì bức tranh chung giữa nhiều nhóm và nhiều múi giờ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bức tranh vận hành chung** (*Common Operational Picture — COP*) trong Incident Management: tình trạng người dùng, tác động, giả thuyết, quyết định, công việc, rủi ro và nguồn thông tin nào đang có hiệu lực.
2. Phân biệt **một nguồn sự thật có thẩm quyền** với một dashboard duy nhất hoặc một kênh chat duy nhất; thiết kế mối liên kết giữa incident record, SITREP, timeline, decision log, task board và nguồn metric.
3. Tạo bản cập nhật **có thời điểm, phiên bản, nguồn và mức độ chắc chắn**, để người tham gia từ các vùng và múi giờ khác nhau hiểu cùng một thực tại mà không phải có mặt liên tục trên một bridge.
4. Dùng timestamp **UTC, offset và múi giờ IANA** đúng cách; tránh nhầm giờ địa phương, ngày hôm trước, chuyển giờ mùa hè (DST), `as_of`, thời điểm xảy ra sự kiện và thời điểm bản tin được gửi.
5. Điều phối các luồng Investigation, Operations, Verification, Communications và Incident Command bằng **báo cáo theo thay đổi (delta)**, owner đã ACK, điểm báo lại và cơ chế báo sự kiện khẩn.
6. Xử lý **dữ kiện cũ hoặc mâu thuẫn**, quyền truy cập khác nhau, nguồn trạng thái bị gián đoạn, nhiều incident dùng chung thành phần, và quyết định thay đổi production từ nhiều vùng.
7. Thiết kế ca trực **follow-the-sun**, bàn giao vai trò có xác nhận, bảo vệ những công việc và cam kết thông tin còn mở; kiểm chứng khả năng hiểu đúng của người nhận.
8. Đánh giá hiệu quả bức tranh chung bằng chất lượng quyết định, khả năng phát hiện rủi ro và tính liên tục khi đổi ca; thực hành diễn tập nhiều nhóm, nhiều múi giờ.

Bài thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực này rèn kỹ năng quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời gồm truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài này giải quyết câu hỏi cụ thể: **làm sao để đội APAC, châu Âu, châu Mỹ và các nhóm chuyên môn thấy đúng một tình hình, nhưng vẫn giữ quyền và lịch công việc của từng người?**

> **Nguyên tắc:** **Một bức tranh chung không có nghĩa mọi người ở cùng một cuộc gọi hoặc nhìn cùng một dashboard.** Nó là một tập thông tin **có nguồn, có chủ, có thời điểm và có quyết định chính thức**. Người mới vào lúc nào cũng phải trả lời được: *Sự cố ảnh hưởng ai? Đang làm gì? Còn rủi ro gì? Ai quyết định? Khi nào có tin tiếp?*

Các mốc, giá trị số, tên hệ thống và incident ID trong ví dụ đều **mô phỏng**. Severity, quyền phê duyệt, tiêu chí khôi phục, SLA và cadence thực tế phải theo chính sách/runbook của tổ chức, không lấy các con số trong bài làm chuẩn.

---

## 1. “Bức tranh chung” là gì và vì sao nó bị phân mảnh?

Một ứng phó nghiêm trọng có thể có:

- Nhóm **Gateway APAC** theo dõi lỗi ở route A.
- Nhóm **Payments** điều tra retry và transaction idempotency.
- Nhóm **Database** đối soát các request timeout đã commit.
- Nhóm **Operations châu Âu** chuẩn bị một phương án traffic shift.
- Nhóm **SRE châu Mỹ** bắt đầu ca, chưa biết quyết định nào đã NO-GO.
- Nhóm **Comms/CS** cần cập nhật khách hàng trước một mốc đã hứa.
- **Incident Commander (IC)** cần quyết định ưu tiên và ngăn những thay đổi production xung đột.

Mỗi nhóm có một lát cắt đúng với chuyên môn nhưng **chưa chắc đủ để đưa ra quyết định toàn cục**. Đặc biệt, một biểu đồ “5xx giảm” có thể đúng ở Gateway nhưng không chứng minh người dùng Checkout đã hoàn tất giao dịch; một thông tin “rollback được duyệt” có thể chỉ áp dụng cho một vùng.

### 1.1. Những dạng phân mảnh phổ biến

| Phân mảnh | Dấu hiệu | Hậu quả |
| --- | --- | --- |
| **Theo công cụ** | Chat nói MITIGATING, ticket nói INVESTIGATING, status page nói MONITORING | Người nhận không biết trạng thái nào có thẩm quyền. |
| **Theo workstream** | Ops thấy 5xx giảm, DB thấy backlog tăng | IC có thể tuyên bố hồi phục quá sớm. |
| **Theo vùng** | EU báo ổn, APAC vẫn lỗi; biểu đồ global bị trung bình hóa | Bỏ sót một khu vực hoặc hiểu sai quy mô người dùng. |
| **Theo thời gian** | Một bên dùng metric 10 phút trước, bên kia dùng synthetic vừa chạy | Tranh luận từ dữ kiện không cùng cửa sổ. |
| **Theo quyền truy cập** | Security có bằng chứng nhạy cảm, IC chỉ nhìn một cảnh báo chung | Người không được phép có thể đoán quá mức hoặc làm hỏng chứng cứ. |
| **Theo ca trực** | IC mới chỉ nghe “đang ổn”, không biết guardrail và approval | Mất trách nhiệm hoặc phát lệnh trái quyết định cũ. |
| **Theo ngôn ngữ/thuật ngữ** | “Fixed”, “mitigated”, “recovered”, “resolved” được dùng lẫn | Comms công bố vượt quá bằng chứng. |

**COP** giúp gộp những gì cần thiết để **quyết định và hành động an toàn** mà không buộc đưa mọi log, mọi cuộc thảo luận và mọi quyền vào cùng một nơi.

### 1.2. COP cần trả lời bảy câu hỏi

1. **WHAT:** sự cố nào, dịch vụ/hành trình nào đang suy giảm?
2. **WHO / WHERE:** ai hoặc vùng/tenant/client nào bị ảnh hưởng, phạm vi đã xác minh tới đâu?
3. **WHEN:** dữ liệu này phản ánh thời điểm nào, đã cũ chưa, update tiếp lúc nào?
4. **NOW:** trạng thái hiện tại là gì và trend thay đổi như thế nào?
5. **WHY / UNKNOWN:** điều đã biết, giả thuyết, dữ kiện mâu thuẫn và điều chưa rõ?
6. **ACTION / AUTHORITY:** ai đang làm gì, decision nào hiệu lực, hành động nào bị BLOCKED, ai phê duyệt?
7. **NEXT / RISK:** điều kiện dừng, blocker, mục tiêu gần nhất, người có trách nhiệm và mốc báo lại?

Nếu người kế nhiệm phải gọi lại từng đội để trả lời bảy câu này, bức tranh hiện tại **chưa đủ khả dụng**, dù số dashboard và tin nhắn rất nhiều.

## 2. Kiến trúc một nguồn tình hình chung

**Một nguồn sự thật có thẩm quyền (source of truth)** không có nghĩa nhét mọi loại thông tin vào một trang. Nó nghĩa là **mỗi loại dữ kiện có nơi chuẩn**, liên kết bằng **incident ID**, phiên bản và timestamp.

### 2.1. Phân vai nguồn dữ liệu

| Nguồn | Thẩm quyền chính | Cách các đội sử dụng |
| --- | --- | --- |
| **Incident record** | Incident ID, severity/state chính thức, IC, lifecycle và các liên kết | Cửa vào khi nhận ca hoặc truy tìm bản tình hình hiện hành. |
| **SITREP / COP snapshot** | Tình trạng tác động và mục tiêu đã được IC xác nhận tại `as_of` | Hiểu nhanh toàn cảnh mà không nghe lại bridge. |
| **Timeline / event log** | Điều gì xảy ra, được phát hiện, quyết định và thực hiện lúc nào | Truy vết thay đổi, khôi phục lịch sử và postmortem. |
| **Action board** | Task, owner ACK, trạng thái, `report_by`, phụ thuộc, blocker | Theo dõi ai làm gì và việc nào đang chờ. |
| **Decision / approval log** | GO/NO-GO/DEFER, người có quyền, phạm vi, rủi ro và điều kiện | Ngăn quyết định mâu thuẫn hoặc hành động vượt quyền. |
| **Change/job/audit system** | Thao tác production đã thực sự được nhận/chạy/xong hay chưa | Xác minh trạng thái từ hệ thống, không từ chat. |
| **Metrics/logs/traces/synthetic** | Bằng chứng kỹ thuật có cửa sổ và phạm vi | Hỗ trợ impact, safety gate, before/after và recovery. |
| **Comms / status channel** | Bản tin đã duyệt, người nhận và lịch cập nhật đã hứa | Giao tiếp đúng đối tượng, không sao chép giả thuyết kỹ thuật. |

Một điểm rất quan trọng: **nếu chat nói job “chắc xong” nhưng control plane còn báo RUNNING, nguồn trạng thái job là control plane**. Ngược lại, nếu control plane báo thay đổi thành công nhưng synthetic Checkout còn lỗi, **job có thể thành công nhưng incident chưa recovered**.

### 2.2. Sơ đồ luồng thông tin

```mermaid
flowchart TD
    A["Gateway / Payments / DB / SRE: evidence và task reports"] --> B["Workstream Leads: xác minh, tách facts / hypotheses"]
    B --> C["Scribe: timeline, action board, delta digest"]
    C --> D["Incident Commander: xác nhận impact, priorities, SITREP"]
    D --> E["Incident record / COP snapshot đã công bố"]
    E --> F["APAC on-call"]
    E --> G["EU on-call"]
    E --> H["Americas on-call"]
    E --> I["Communications Lead"]
    I --> J["CS / status page / stakeholder theo quyền"]
    K["Change & approval records"] --> C
    L["Metrics / logs / synthetic"] --> B
    M["Security / Privacy evidence có quyền"] --> N["Thông tin điều phối đã lọc"]
    N --> D
    F -->|"Phát hiện mới, blocker, ACK"| B
    G -->|"Phát hiện mới, blocker, ACK"| B
    H -->|"Phát hiện mới, blocker, ACK"| B
    D -->|"Quyết định, nhiệm vụ, guardrails"| B
```

Sơ đồ minh họa **đường thông tin**, không ngụ ý IC/Scribe có quyền đọc mọi chứng cứ Security hoặc tự phê duyệt mọi thay đổi production. Quyền hạn theo policy của tổ chức.

### 2.3. Bảng nào là “chuẩn” khi có dữ liệu trái ngược?

Để tránh tranh cãi trên bridge, xác định từ đầu:

- **Severity/state:** tra incident record được phân quyền cập nhật.
- **Owner/ACK:** tra action board hoặc incident tool.
- **Quyết định production:** tra decision + approval record.
- **Trạng thái job:** tra job/audit/control plane.
- **Tác động người dùng:** xem SITREP đã có bằng chứng, không chỉ một chart.
- **Lịch Comms:** tra bản ghi đã duyệt và lịch đã cam kết.
- **Thông tin nhạy cảm:** tra kênh/kho được cấp quyền, chia sẻ chỉ phần cần điều phối.

Nếu công cụ mất đồng bộ, ghi **STATUS CONFLICT** với owner giải quyết; không lặng lẽ chọn bản thuận tiện hơn.

## 3. Bản COP tối thiểu: đủ cho quyết định, không biến thành báo cáo dài

Một **snapshot** là bức tranh tại một thời điểm; **timeline** là lịch sử; **digest** là thay đổi từ snapshot trước. Ba thứ bổ sung nhau.

### 3.1. Hợp đồng nội dung của bản SITREP/COP

| Thành phần | Trường thông tin đề nghị | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Identity** | Incident ID, service, severity/state, IC, version | Đúng sự cố và bản nào có hiệu lực? |
| **Temporal context** | `as_of`, `published_at`, UTC + vùng địa phương, freshness | Bức tranh này mới tới đâu? |
| **Impact** | User journey, region/tenant, trend, confidence, source | Ai còn bị ảnh hưởng? |
| **Delta** | Phát hiện mới, phương án, thay đổi kể từ bản trước | Điều gì đã đổi mà ảnh hưởng quyết định? |
| **Current objectives** | 1–3 mục tiêu đang ưu tiên, guardrails | Nhóm đang cố đạt điều gì trước? |
| **Workstreams** | Lead ACK, task nổi bật, outcome, `report_by` | Ai chịu trách nhiệm cho từng nhánh? |
| **Decisions** | GO/NO-GO/DEFER, owner/authority, link | Những điều gì đã được chốt, chưa chốt? |
| **Risks / unknowns** | Dữ liệu, security, capacity, pending approvals | Điều gì nếu quên sẽ gây hại? |
| **Next** | Action, owner, due/report-by, next SITREP/Comms | Việc gì cần xảy ra và khi nào kiểm tra? |
| **Evidence** | Link metrics, timeline, board, approval | Người khác tự kiểm chứng được không? |

Không cần nhồi mọi bảng vào một tin chat. Bản ngắn có thể chứa **điểm mới và các liên kết**, miễn người kế nhiệm không phải hỏi mỗi nhóm để biết quyết định quan trọng.

### 3.2. Mẫu snapshot

```text
[COMMAND SITREP v8] INC-20260416-0042 | as_of 2026-04-16T15:00:00Z
Published: 15:02 UTC | IC: @ic-eu | Severity/state: SEV-2 / VERIFYING
Impact: Một phần Checkout APAC chưa hoàn tất; EU chưa thấy lỗi cùng dạng
        trong phạm vi synthetic hiện hành. User count UNKNOWN.
Trend: Gateway APAC 5xx giảm ~16% -> ~5%; synthetic Singapore còn lỗi.
Delta since v7: Traffic shift MIT-07 hoàn tất trong phạm vi duyệt;
                DB có thêm mẫu timeout đã commit, vẫn NO-GO replay.
Objectives:
  O1: Xác minh Checkout end-to-end @ops-verifier (ACK), report_by 15:12Z.
  O2: Đối soát transaction/backlog @db-oncall (ACK), report_by 15:15Z.
Decisions/guardrails:
  D-04: traffic shift giới hạn; không tự tăng weight.
  D-05: NO-GO callback replay cho tới khi điều kiện data được xác minh.
Risks/unknowns: capacity pool B hạn chế; callback integrity chưa xác nhận.
Pending: INV-DB-03 cần queue-oncall, escalation đang chờ ACK.
Next SITREP: 15:15Z | CS update commitment: 15:30Z.
Source: <incident> <metrics> <synthetic> <task-board> <decision-log>.
```

Bản tin vẫn dùng UTC chuẩn và **có thể hiển thị giờ địa phương** cho người đọc. Timestamp UTC giúp tránh nhập nhằng; giờ địa phương chỉ hỗ trợ lịch làm việc.

### 3.3. Snapshot, digest và thông điệp khẩn khác nhau

- **Snapshot:** “trạng thái đúng tại thời điểm X”; dùng khi nhận ca, vào bridge, mở trang sự cố.
- **Delta digest:** “điều gì đổi kể từ v7”; ưu tiên các thay đổi về impact, giả thuyết có chứng cứ, blocker, quyết định và owner.
- **Event-driven alert:** “rủi ro dữ liệu vừa xuất hiện” hoặc “mitigation chạm guardrail”; phải báo ngay, không chờ snapshot kế tiếp.
- **Thông báo stakeholder:** chỉ dùng mức chi tiết và dữ kiện được phép, có lịch/approval riêng; không sao chép nguyên văn debug.

Một bản snapshot **không vô hiệu hóa thông điệp khẩn mới hơn**. Khi event mới làm thay đổi quyết định, IC/Scribe phải gắn nhãn snapshot trước **đang stale** và công bố thông tin mới.

## 4. Thời gian là dữ liệu: UTC, offset, múi giờ, DST và ngày trước đó

Trong incident nhiều vùng, một câu “báo lúc 8 giờ” có thể khiến người nhận hiểu sai **ngày**, **múi giờ** hoặc **đường đi của event**.

### 4.1. Bốn khái niệm không nên nhập làm một

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Instant UTC** | `2026-04-16T15:00:00Z` | Một thời điểm tuyệt đối, thích hợp cho timeline và máy móc. |
| **Local time có UTC offset** | `2026-04-16T22:00:00+07:00` | Cùng thời điểm, hiển thị theo offset của một nơi. |
| **IANA time zone** | `Asia/Ho_Chi_Minh`, `Europe/London`, `America/Los_Angeles` | Vùng quy tắc thời gian, dùng để chuyển đổi đúng theo ngày, kể cả DST. |
| **`as_of` / `occurred_at` / `published_at`** | Ba timestamp có thể khác nhau | Thời điểm dữ kiện có hiệu lực, sự kiện xảy ra và bản tin được phát. |

**Offset cố định không thay thế múi giờ IANA khi lập lịch tương lai.** London có thể theo GMT hoặc BST tùy ngày; Los Angeles có thể theo PST hoặc PDT. Cùng “9:00 giờ London” không phải luôn cùng offset quanh năm.

### 4.2. Một instant, ba ngày/giờ hiển thị

Lấy thời điểm minh họa **16/04/2026 lúc 15:00 UTC**. Ở ngày này, London đang dùng BST (UTC+01) và Los Angeles dùng PDT (UTC−07):

| Đội | Vùng IANA | Giờ địa phương tương ứng |
| --- | --- | --- |
| APAC Việt Nam | `Asia/Ho_Chi_Minh` | **22:00, 16/04/2026 (ICT, UTC+07)** |
| London | `Europe/London` | **16:00, 16/04/2026 (BST, UTC+01)** |
| Los Angeles | `America/Los_Angeles` | **08:00, 16/04/2026 (PDT, UTC−07)** |
| Mốc chuẩn | `UTC` | **15:00, 16/04/2026 (Z)** |

Cùng một event **không phải ba sự kiện khác nhau**. Khi ca APAC kết thúc, EU và Americas có thể cùng quan sát một incident với ca/nghĩa vụ khác.

Ví dụ khác: `2026-04-16T02:20:00Z` là **09:20 ICT ngày 16/04**, **03:20 BST ngày 16/04**, nhưng **19:20 PDT ngày 15/04**. Nếu chỉ ghi “19:20” mà bỏ ngày, timeline dễ bị đảo thứ tự.

### 4.3. Các lỗi thời gian thường làm sai quyết định

- Ghi `09:30` không có múi giờ, khiến Comms EU tưởng là giờ London.
- Dùng tên viết tắt `CST` vốn có thể ám chỉ nhiều múi giờ khác nhau.
- Dùng offset London `+00:00` cho cả năm, quên thay đổi DST.
- Cộng/trừ số giờ cố định trên lịch ca trong nhiều tháng thay vì dùng timezone database.
- Sắp xếp log theo **chuỗi giờ địa phương** thay vì UTC.
- Dùng thời điểm ghi vào ticket thay cho **thời điểm sự kiện đã xảy ra**.
- Bỏ mất ngày khi ở Los Angeles còn là **ngày hôm trước**.
- Lịch theo giờ địa phương bị **trùng hoặc không tồn tại** vào ngày chuyển DST.
- Nhầm đồng hồ máy sai lệch với thời gian hoạt động thực của sự cố.
- Coi `next_sitrep_at` là ETA recovery.

**Quy tắc:** Lưu instant chuẩn dưới dạng UTC/RFC 3339 hoặc timestamp có offset; nếu đặt lịch theo giờ văn phòng của một vùng, lưu thêm **tên timezone IANA**. Hiển thị giờ địa phương cho người xem; **không tự tính offset tương lai theo trí nhớ**.

### 4.4. Checklist khi ghi một mốc quan trọng

Một event quan trọng nên có các trường:

```yaml
event_id: EVT-184
incident_id: INC-20260416-0042
occurred_at: "2026-04-16T15:00:00Z"
observed_at: "2026-04-16T15:00:23Z"
recorded_at: "2026-04-16T15:01:10Z"
reported_by_timezone: "Asia/Ho_Chi_Minh"
source: "<control-plane-job>"
summary: "MIT-07 hoàn tất theo control plane; chưa chứng minh recovery"
confidence: confirmed_execution_only
```

Trong dữ liệu minh họa, sự kiện diễn ra lúc 15:00Z, công cụ phát hiện sau 23 giây và Scribe ghi vào timeline sau hơn một phút. **Không thay `occurred_at` bằng `recorded_at` chỉ để đồ thị và log trông khớp**. Nếu hai máy có đồng hồ lệch, ghi hạn chế và đối chiếu nguồn tin cậy.

## 5. Tính mới của thông tin: dữ kiện đúng nhưng quá cũ cũng có thể gây hại

Một bản cập nhật đúng tại 14:40Z có thể không còn là cơ sở an toàn để phát GO lúc 15:00Z nếu vừa có traffic shift, telemetry lag hoặc lỗi mới ở vùng khác.

### 5.1. Ghi freshness thay vì dùng màu xanh/đỏ đơn thuần

Mỗi nguồn quan trọng cần có:

- `observed_at` hoặc khoảng thời gian metric được lấy.
- `ingested_at` nếu pipeline có thể trễ.
- `as_of` của bản tổng hợp sử dụng nguồn.
- `source_url` và scope (region, environment, endpoint, tenant...).
- `freshness_state`: CURRENT / STALE / UNAVAILABLE / UNKNOWN theo tiêu chí runbook.
- Owner kiểm tra lại và **điều kiện sử dụng cho quyết định**.

Không có ngưỡng “dữ liệu cũ sau 5 phút” dùng chung. Một chỉ số capacity cần mới ngay trước failover, trong khi báo cáo đối soát cuối ca có thể dùng cửa sổ dài hơn. Độ mới phải phù hợp **rủi ro của quyết định đang xét**.

### 5.2. Ma trận tình trạng thông tin

| Dữ kiện | Có thể kết luận | Điều chưa được phép suy ra |
| --- | --- | --- |
| Gateway 5xx giảm theo metric APAC 14:55–15:00Z | Lỗi kỹ thuật của luồng đo đã cải thiện | Tất cả khách hàng checkout đã thành công. |
| Synthetic EU 10/10 đạt 14:50–15:00Z | Hành trình thử nghiệm EU thành công trong phạm vi test | APAC cũng khỏe hoặc không còn backlog. |
| Callback queue depth thấp hơn trước | Công việc tồn đọng giảm theo nguồn đo | Không có giao dịch xử lý trùng/mất. |
| Data reconciliation còn chờ quyền đọc | Chưa thể xác minh transaction integrity | Dữ liệu đã an toàn vì không thấy alert. |
| Dashboard không cập nhật 12 phút | Nguồn quan sát có vấn đề | Hệ thống dịch vụ đã ổn định. |
| Operator nói “đã chạy xong” nhưng job không rõ state | Có thông tin từ người thao tác | Job phía server đã kết thúc, được phép retry. |

Nếu một chỉ số hết hạn cho quyết định, COP phải nói rõ **“chưa xác minh bằng nguồn đủ mới”**, không tiếp tục dùng trạng thái cũ như một lời khẳng định mới.

### 5.3. Mẫu ghi nhận nguồn stale

```text
[EVIDENCE FRESHNESS WARNING] INC-20260416-0042 | 15:04Z
Metric: Pool B capacity dashboard đang hiển thị tới 14:50Z.
Live control plane: MIT-07 đã cập nhật route lúc 15:00Z.
Risk: Chưa có bằng chứng capacity pool đích sau thay đổi.
Decision impact: Không mở rộng traffic weight dựa trên metric cũ.
Owner: @ops-verifier (ACK), kiểm tra nguồn độc lập/synthetic.
Next check: 15:09Z hoặc NGAY khi latency/saturation xấu đi.
COP: giữ trạng thái VERIFYING, không tuyên bố recovered.
```

## 6. Ngôn ngữ chung: sự thật, giả thuyết, quyết định và mức độ ảnh hưởng

Đội nhiều vùng có thể dùng từ vựng khác nhau; ngay cả cùng ngôn ngữ, chữ “fixed” vẫn có nhiều nghĩa.

### 6.1. Taxonomy trạng thái cần thống nhất

| Thuật ngữ | Cách hiểu trong bài | Điều cần tránh |
| --- | --- | --- |
| **DETECTED** | Có tín hiệu cần triage | Không đồng nghĩa incident đã tuyên bố. |
| **DECLARED** | Đã có incident ID và trách nhiệm ban đầu theo policy | Không đồng nghĩa đã biết root cause. |
| **INVESTIGATING** | Đang xác minh impact và giả thuyết | Không dùng thay cho việc chưa có owner. |
| **MITIGATING** | Đang giảm tác động theo phương án được phép | Không chắc đã hết lỗi. |
| **VERIFYING** | Kiểm tra user journey, dữ liệu, phụ thuộc và ổn định sau hành động | Không tự đánh dấu recovered vì job thành công. |
| **MONITORING** | Theo dõi sau cải thiện theo điều kiện của runbook | Không mặc nhiên resolved. |
| **RECOVERED / RESOLVED** | Được người có quyền xác nhận theo tiêu chí nội bộ | Không suy từ một chart “green”. |
| **PENDING_APPROVAL** | Phương án chưa được người có quyền GO | ACK nhận tin không phải approval. |
| **BLOCKED** | Task không thể/không được làm vì điều kiện cụ thể | Không mặc định đang được ai đó xử lý. |

Tên trạng thái trong công cụ có thể khác. **Quy tắc chuyển trạng thái và quyền chốt phải được ghi trong runbook**, không do bản tin học tập định nghĩa thay.

### 6.2. Hợp đồng mức chắc chắn

Tối thiểu dùng các nhãn:

- **CONFIRMED:** đã kiểm chứng trong phạm vi và thời gian nêu rõ.
- **ESTIMATED:** ước lượng có phương pháp, giới hạn và độ tin cậy.
- **HYPOTHESIS:** giả thuyết cần phép thử, không dùng làm kết luận chính thức.
- **UNKNOWN:** chưa có hoặc không thể có bằng chứng đủ.
- **CONFLICTING:** hai nguồn hợp lệ có kết quả khác; cần so sánh phạm vi và thời điểm.
- **SUPERSEDED:** một thông tin/quyết định đã được thay thế bằng bản mới có lịch sử.

**Không sửa thầm từ HYPOTHESIS sang CONFIRMED**. Ghi event hoặc phiên bản mới với nguồn, người xác nhận và thay đổi trong cách hiểu.

### 6.3. Các câu diễn đạt chuẩn cho nhiều nhóm

```text
Không nên: "DB đã ổn."
Nên: "Connection saturation DB giảm trong 14:50–14:55Z; callback integrity
      chưa xác minh; @db-oncall báo tiếp 15:15Z."

Không nên: "Rollback đã được chấp thuận rồi, ai rảnh chạy hộ."
Nên: "Approval D-12 chỉ cho rollback service X ở region Y, chờ executor
      có quyền ACK và kiểm tra job thay đổi đang chạy."

Không nên: "Khoảng 10% khách bị lỗi."
Nên: "Khoảng 10% request checkout APAC bị lỗi trong cửa sổ 14:45–14:50Z;
      chưa quy đổi thành số khách hàng duy nhất."

Không nên: "EU xong rồi, đóng sự cố."
Nên: "Synthetic EU đạt trong phạm vi kiểm tra; APAC và đối soát dữ liệu
      còn mở, incident chưa đủ điều kiện resolved."
```

Những chuẩn viết này làm giảm xung đột do **khác đơn vị và suy đoán**, chứ không loại bỏ nhu cầu chuyên gia diễn giải các số liệu khó.

## 7. Quy trình cập nhật theo tầng giữa nhiều nhóm

Để bức tranh được duy trì mà kỹ sư vẫn tập trung, dùng **mô hình tổng hợp theo đầu mối**:

1. **SME** cập nhật task hoặc luồng kỹ thuật riêng với bằng chứng.
2. **Workstream Lead** chọn các thay đổi làm đổi tác động, rủi ro hoặc quyết định.
3. **Scribe** gộp delta vào timeline/digest, kiểm tra timestamp và nguồn.
4. **IC** xác nhận ưu tiên, decision và SITREP.
5. **Comms Lead** chuyển phần đã duyệt thành bản tin phù hợp đối tượng.
6. **Đội ở vùng khác** đọc cùng SITREP, tiếp tục task đã ACK và báo delta mới.

### 7.1. Mẫu DELTA – IMPACT – NEXT – HELP

```text
[WORKSTREAM PROGRESS][INV-DB-03] INC-20260416-0042
As_of: 2026-04-16T15:03:00Z | Owner: @db-eu | State: IN_PROGRESS
DELTA: Đối soát thêm 50 request timeout; 7 request đã commit backend.
IMPACT: Không thể suy tất cả request timeout thất bại; replay vẫn rủi ro.
CONFIDENCE: Confirmed in sample only.
EVIDENCE: <reconciliation-query>, phạm vi 14:45–15:00Z.
NEXT: Đối chiếu idempotency/callback; report_by 15:13Z.
HELP: Cần @queue-oncall cung cấp callback metadata theo quyền.
URGENT: Báo IC ngay nếu thấy ghi trùng/mất dữ liệu.
```

**Không yêu cầu từng SME kể lại toàn bộ lịch sử** trong mỗi vòng SITREP. “Chưa có kết luận mới” vẫn hợp lệ nếu nói đã thử gì, blocker, người nhận và điểm báo tiếp.

### 7.2. Rõ trách nhiệm khi có nhiều người cùng nghiên cứu

Một task có thể có nhiều contributor nhưng cần **một owner chịu trách nhiệm kết quả và điểm báo**. Nếu owner theo vùng khác đang ngủ hoặc hết ca, cần bàn giao có ACK hoặc backup.

| Vai trò | Trách nhiệm duy trì COP |
| --- | --- |
| **IC** | Chốt ưu tiên/tác động chính thức, quyết định điều phối, review severity, giữ mốc SITREP. |
| **Investigation Lead** | Chuẩn hóa facts/hypotheses, bảo toàn bằng chứng, báo điều làm đổi phương án. |
| **Operations Lead** | Báo plan, approval, job state, effect, guardrail, change conflict. |
| **Verifier** | Cung cấp before/after, end-to-end/data integrity theo phạm vi. |
| **Scribe** | Giữ timeline/version, chỉ rõ nguồn, điểm chưa xác minh và người nhận còn thiếu. |
| **Comms Lead** | Quản lý bản đã duyệt, người nhận, mốc, tránh công bố root cause/ETA chưa biết. |
| **Cross-region liaison** | Dẫn các phát hiện/nhu cầu liên vùng, không tự phê duyệt thay IC. |
| **Security/Data liaison** | Chỉ chuyển ràng buộc cần thiết, giữ evidence nhạy cảm đúng quyền. |

### 7.3. Khi cần đồng bộ trực tiếp

Ưu tiên cập nhật bất đồng bộ khi nhiệm vụ độc lập và có mốc báo. Gọi cuộc đồng bộ **ngắn, đúng người** khi có quyết định liên luồng, xung đột production changes hoặc nguy cơ an ninh/dữ liệu cần xử lý tức thì.

Ví dụ có hai vùng cùng muốn đổi Gateway:

```text
[DECISION SYNC] INC-20260416-0042 | 15:06Z
Question: Có mở rộng traffic shift khi pool B telemetry stale không?
Participants: IC, Ops Lead, Gateway SME, capacity verifier, approver,
              Scribe; không yêu cầu toàn bộ DB/Comms vào call.
Required output: GO/NO-GO/DEFER, scope, guardrails, executor/verifier,
                 cách đo và next review.
Sources: <change-job> <metrics> <current-SITREP>.
Sau call, Scribe đăng kết luận vào decision log và kênh chính.
```

Kết thúc call với **quyết định có người chốt hoặc blocker có owner**, không chỉ “đã đồng bộ”. Người vắng call vẫn đọc kết luận tại nguồn chuẩn.

## 8. Nhịp COP xuyên múi giờ: event-driven và cadence định kỳ

Một đội ở châu Á, châu Âu và châu Mỹ có lịch ca khác nhau; **nhịp chung phải gắn với mức tác động và diễn biến, không gắn cứng với giờ làm việc của một văn phòng**.

### 8.1. Phân biệt các mốc

| Mốc | Ai chịu trách nhiệm | Ý nghĩa |
| --- | --- | --- |
| `report_by` | Task owner | Báo tiến độ hoặc blocker, kể cả chưa hoàn thành. |
| `next_sitrep_at` | IC/Scribe | Công bố snapshot chính thức mới nhất. |
| `next_stakeholder_update_at` | Comms | Phát thông tin đã duyệt cho đối tượng hẹn trước. |
| `decision_review_at` | IC/approver | Kiểm tra GO/NO-GO/DEFER và các điều kiện còn thiếu. |
| `handoff_effective_at` | Vai trò được ủy quyền | Thời điểm trách nhiệm mới có hiệu lực sau ACK. |
| `recheck_at` | Verifier/monitor | Kiểm tra hậu quả sau mitigation hoặc stability window. |

Ví dụ tại thời điểm **15:00Z**: DB báo lúc 15:05Z, Ops báo 15:07Z, Scribe tổng hợp 15:10Z, IC công bố SITREP 15:15Z, Comms cập nhật CS 15:30Z. Các khoảng này **minh họa luồng thông tin**, không phải cadence bắt buộc.

### 8.2. Sự kiện phải báo ngay, không chờ SITREP

- Tác động lan vùng, số người dùng/chức năng quan trọng bị ảnh hưởng tăng, severity cần rà.
- Bằng chứng nguy cơ **mất, ghi trùng, lộ hoặc sai lệch dữ liệu**.
- Mitigation làm lỗi lan rộng, chạm điều kiện dừng hoặc giả định an toàn bị bác bỏ.
- Có lệnh production xung đột, job state không rõ, hoặc thay đổi bị automation ghi đè.
- Incident mới cần dùng chung tài nguyên/SME đang giữ hành động rủi ro.
- Mất đường liên lạc, mất monitoring hoặc chủ việc quan trọng không còn khả dụng.
- Tình trạng khôi phục/tái phát được xác minh theo tiêu chí.

**Lịch cập nhật không phải trần tốc độ báo sự kiện nguy hiểm.** Điều kiện khẩn cần được truyền rõ trong packet nhận việc và kênh liên vùng.

### 8.3. Không có báo cáo đúng mốc thì xử lý thế nào?

Không tự điền “no change” khi task owner chưa gửi. Ghi rõ:

```text
[STATUS GAP] INC-20260416-0042 | 15:15Z
INV-DB-03 due 15:13Z; chưa nhận báo cáo từ @db-eu.
Last confirmed state: IN_PROGRESS as_of 15:03Z.
Risk: transaction integrity chưa đủ bằng chứng; replay guardrail giữ nguyên.
Action: gọi owner đúng đường on-call, backup nếu thiếu ACK theo policy.
Next check: 15:20Z hoặc ngay khi có tín hiệu data risk.
COP: trạng thái INV-DB-03 = REPORT_OVERDUE, không suy DONE/no-change.
```

Trạng thái quá hạn là **khoảng trống thông tin**, không chứng minh người đó không làm việc. Hậu kiểm nên xem liệu deadline, số lượng task, công cụ và đường paging có phù hợp không.

## 9. Bàn giao follow-the-sun: chuyển trách nhiệm, không chỉ chuyển giờ

**Follow-the-sun** là tổ chức ca trực qua các vùng để khả năng ứng phó duy trì khi một đội kết thúc ngày làm. Mô hình này giúp giảm mệt mỏi và giữ chuyên môn đúng ca, nhưng cũng tạo nhiều điểm bàn giao.

### 9.1. Nguyên tắc thiết kế ca

- **Có một IC/lead chịu trách nhiệm rõ ở từng thời điểm**, theo mô hình tổ chức.
- Có khoảng chồng ca vừa đủ để người mới **đọc nguồn và ACK**; không giả định mọi vùng có giờ làm trùng.
- Mọi deadline lưu UTC và timezone IANA cho nơi cần theo lịch địa phương.
- Công bố **người nhận, effective time và đường paging dự phòng**.
- Handoff tách phần **trạng thái có bằng chứng** khỏi **giả thuyết và quyết định đang chờ**.
- Không thay owner trên board trước khi có người nhận hợp lệ, trừ takeover khẩn theo policy.
- Không chuyển operator khi job production chưa được kiểm chứng hoặc có writer xung đột.
- Giữ **cam kết Comms** xuyên ca; người mới cần biết bản nào đã phát và bản nào chờ duyệt.

### 9.2. Handoff có thể là role, task hoặc quyền

| Loại | Điều gì chuyển | Điều phải kiểm tra riêng |
| --- | --- | --- |
| **IC handoff** | Chỉ huy, ưu tiên, SITREP, escalation và quyền điều phối theo policy | Mọi quyết định/guardrail còn hiệu lực, thời điểm chính thức, người kế nhiệm ACK. |
| **Ops handoff** | Hành động đang chạy, monitor, executor/verifier | Job state phía server, revision, approval, quyền mới, conflict. |
| **Investigation handoff** | Giả thuyết, phép thử, bằng chứng, data risk | Phép thử nào bắt buộc cho safety gate, điều nào chưa biết. |
| **Comms handoff** | Người nhận, bản đã gửi/chờ duyệt, lịch hẹn | Nguồn SITREP mới nhất, approver, trigger thông báo khẩn. |
| **Task handoff** | Một nhiệm vụ, đầu ra và `report_by` | Owner mới ACK, phụ thuộc và quyền phù hợp. |
| **Authority transfer** | Thẩm quyền phê duyệt/thực thi | Ủy quyền và audit theo policy, không chỉ một tin nhắn. |

### 9.3. Protocol “propose → ACK → effective → verify”

```mermaid
sequenceDiagram
    participant A as IC APAC (outgoing)
    participant B as IC EU (incoming)
    participant S as Scribe / Incident Record
    participant O as Ops / Control Plane
    A->>S: Công bố handoff packet v12, as_of UTC
    A->>B: Đề xuất nhận IC, link SITREP/decision/risk/task
    B->>S: Kiểm tra dữ kiện, quyền, mốc Comms và backup
    B->>O: Xác minh in-flight job, revision và guardrail
    O-->>B: Trạng thái hệ thống có thẩm quyền
    B-->>A: ACK phạm vi, trách nhiệm và mốc dự kiến
    A->>S: Công bố effective_at theo quyền được giao
    S-->>B: Cập nhật IC, pager/board và timeline
    B->>S: POST-HANDOFF CHECK, xác nhận owner/task/next
    B->>O: Tiếp tục giám sát, không tự tạo action ngoài approval
```

Quy trình hai pha trên minh họa bàn giao bình thường. Nếu người cũ **mất kết nối hoặc không còn năng lực**, người có thẩm quyền kích hoạt **takeover theo runbook**: kiểm tra trạng thái hệ thống, chỉ định đầu mối tạm, bảo vệ guardrail và ghi minh bạch vì sao không thể có lời xác nhận từ người cũ.

### 9.4. Mẫu bàn giao đa vùng

```text
[FOLLOW-THE-SUN HANDOFF] INC-20260416-0042 | packet v12
Prepared/as_of: 2026-04-16T15:00:00Z
Display: 22:00 ICT (16/04) | 16:00 BST (16/04) | 08:00 PDT (16/04)
Role: IC @ic-apac -> proposed @ic-eu; planned effective_at 15:05Z

STATE:
  Severity/state: theo record SEV-2 / VERIFYING.
  Impact: Checkout APAC còn lỗi trong một số synthetic; EU không được
          dùng làm bằng chứng rằng APAC recovered.
  Metric: Gateway 5xx APAC ~5% trong 14:55–15:00Z.
  Unknown: callback integrity và số lượng giao dịch ảnh hưởng thực.
DECISIONS:
  D-04 limited traffic shift GO trong scope đã duyệt.
  D-05 callback replay NO-GO khi chưa xác minh idempotency.
  D-06 rollback Gateway DEFER chờ job/revision.
ACTIONS:
  MIT-07 VERIFYING, job <id>, revision <id>, Ops @ops-eu (ACK).
  INV-DB-03 @db-oncall, report_by 15:15Z, cần queue support.
  COM-01 @comms-eu (ACK), next customer update 15:30Z.
RISKS:
  Không mở rộng route nếu capacity pool B chưa có dữ kiện mới.
  Không replay; dữ liệu timeout/commit còn đang đối soát.
  Không chạy writer xung đột khi trạng thái controller chưa xác minh.
NEXT:
  SITREP 15:15Z; Ops 15:12Z; DB 15:15Z; Comms 15:30Z.
  Page ngay nếu synthetic xấu đi, rủi ro data hoặc region mới lỗi.
LINKS: <incident> <dashboard> <decision-log> <board> <audit>
ACTION: @ic-eu kiểm tra và gửi [ACK IC HANDOFF]; IC công bố giờ hiệu lực.
```

### 9.5. Mẫu xác nhận trách nhiệm

```text
[ACK IC HANDOFF] INC-20260416-0042 | 15:03Z
Tôi @ic-eu đã đọc SITREP v12, decision D-04/D-05/D-06,
action queue, guardrails và mốc Comms.
Đã kiểm tra owner/ACK, job MIT-07, dữ kiện còn thiếu và quyền điều phối.
Nhận IC theo effective_at được công bố; giữ NO-GO replay.
Tôi sẽ phát SITREP lúc 15:15Z và báo sớm nếu impact/risk thay đổi.

[ROLE TRANSFER] INC-20260416-0042 | 15:05Z
IC @ic-apac -> @ic-eu; quyền điều phối có hiệu lực từ 15:05Z.
Incident record, pager và task board đã cập nhật.
Các approval và quyết định cũ **không tự mở rộng phạm vi**.
```

**ACK không đồng nghĩa phê duyệt GO production.** Người mới có thể nhận IC mà vẫn cần change authority riêng cho một failover hoặc xử lý dữ liệu.

## 10. Giữ sự nhất quán khi bằng chứng xung đột

Cùng một thời điểm, hai nhóm có thể báo thông tin khác nhau mà **cả hai đều đúng trong phạm vi riêng**.

### 10.1. Ví dụ metric toàn cầu đánh lạc hướng

Giả sử global request error rate giảm khi traffic từ EU tăng, trong khi tỷ lệ lỗi APAC vẫn cao. Nếu chỉ dùng global average, IC có thể bỏ sót vùng bị ảnh hưởng. Cần phân đoạn theo **region, route, client/version và user journey** với mẫu số rõ.

Một trường hợp khác: DB replication lag đã giảm nhưng synthetic checkout vẫn thất bại do callback backlog. Hai chỉ số **không cùng đối tượng đo**.

### 10.2. Quy trình giải quyết bất nhất

1. Ghi **CONFLICTING EVIDENCE** với hai nguồn, thời điểm, cửa sổ, phạm vi và độ mới.
2. Xác định mâu thuẫn về **đơn vị, phạm vi, tầng kỹ thuật, clock skew hay trạng thái thật**.
3. Giao **một owner** để kiểm tra, đặt mốc, dẫn nguồn của cả hai.
4. Đánh giá **quyết định nào bị tác động**: severity, GO/NO-GO, recovery, Comms?
5. Trong lúc chờ, áp dụng **guardrail thận trọng** nếu một kết luận sai có thể gây hại.
6. Khi phân giải, phát bản SITREP mới ghi **điều nào đã thay đổi trong cách hiểu**, không xóa lịch sử.
7. Nếu không phân giải kịp và quyết định cần ngay, escalate đúng SME/authority, không cho nhiều người tự chọn nguồn.

### 10.3. Mẫu xử lý dữ liệu trái ngược

```text
[CONFLICTING EVIDENCE] INC-20260416-0042 | as_of 15:08Z
Source A: Gateway APAC 5xx ~5%, 15:02–15:07Z.
Source B: Synthetic Checkout Singapore thất bại 3/5 lần, cùng cửa sổ.
Assessment: Không nhất thiết là lỗi số liệu; API và end-to-end khác tầng.
Decision impact: KHÔNG xác nhận recovered; giữ monitoring + DB checks.
Owner: @verification-lead (ACK), đối chiếu route/region/client và telemetry.
Next result: 15:14Z hoặc báo ngay nếu tỷ lệ lỗi tăng.
COP version: v12 vẫn VERIFYING; tình trạng conflict được ghim.
```

Mâu thuẫn không phải lý do tự động “tạo thêm incident”; trước tiên cần xem scope và policy, tuy nhiên nếu xuất hiện **tác động mới độc lập**, phải triage và gắn owner.

## 11. Duy trì quyết định và guardrail nhất quán giữa các vùng

Một trong những rủi ro lớn nhất của đội phân tán là **quyết định đã chốt ở vùng A không tới được người thực thi ở vùng B**.

### 11.1. Decision log có ngữ cảnh đầy đủ

Mỗi quyết định quan trọng cần:

- Decision ID và incident ID chính thức.
- Vấn đề cần chốt, lựa chọn và bằng chứng.
- Kết luận **GO/NO-GO/DEFER**, scope, điều kiện áp dụng và thời điểm.
- Người có **thẩm quyền** theo policy, link approval.
- Executor/verifier đã ACK hoặc trạng thái đề xuất.
- Guardrail, điều kiện dừng/đảo ngược, thời điểm đánh giá lại.
- Những quyết định/action nào bị thay thế hoặc bị chặn.
- Cách thông báo cho các đội ở múi giờ khác.

Ví dụ:

```text
[DECISION D-05] INC-20260416-0042 | 14:48Z
Outcome: NO-GO callback replay.
Reason: Một số request timeout đã commit; idempotency/đối soát chưa đủ.
Scope: Callback backlog của luồng Payments liên quan incident này.
Authority: <data/change approver theo policy>.
Blocked actions: REPLAY-01, BACKFILL-02.
Required evidence: transaction reconciliation và retry safety review.
Owner: @db-oncall (ACK), report_by 15:15Z.
Guardrail: Không replay/sửa dữ liệu, không dùng quyền ngoài quy trình.
Review: Khi có bằng chứng mới; thông báo IC và Comms nếu impact thay đổi.
```

Người ở Los Angeles nhận ca lúc 08:00 PDT không được suy “NO-GO cũ từ ca APAC” đã hết hiệu lực. Chỉ quyết định hợp lệ mới **thay thế** nó.

### 11.2. Cơ chế ngăn production change xung đột

Khi nhiều nhóm ở các vùng cùng có quyền thao tác, cần:

- **Một change coordinator** cho tập resource xung đột.
- Hàng đợi active/blocked actions hiển thị theo incident ID, người nhận và job.
- Kiểm tra automation, GitOps/controller, pipeline và các thao tác đang chạy.
- Cơ chế kỹ thuật nếu được hỗ trợ: revision check, compare-and-swap, lock/lease có fencing, serialized workflow, idempotency.
- Không retry sau timeout khi chưa xác minh **server-side job/audit/revision**.
- Approval theo đúng scope, không dùng giấy phép thay đổi vùng A cho vùng B.
- Trước/sau mitigation phải đo impact của **những dịch vụ phụ thuộc**, không chỉ nhóm ra lệnh.

Tin chat “đã khóa” **không phải mutex kỹ thuật**. Và “operator cũ đã hết ca” **không tự chứng minh automation/job của họ đã dừng**.

## 12. Phân tầng quyền và bảo mật: cùng bức tranh, không nhất thiết cùng chứng cứ thô

Một COP tốt phải đủ minh bạch để điều phối nhưng **không phân phát chứng cứ nhạy cảm cho mọi người**.

### 12.1. Các lớp hiển thị

| Lớp | Người nhận | Thông tin phù hợp |
| --- | --- | --- |
| **Incident Command** | IC, Ops/Investigation/Comms leads | Tác động, severity, rủi ro, quyết định, task, blocker và links. |
| **Technical workstream** | SME có quyền | Log/traces/queries, dữ liệu cần thiết theo quyền tối thiểu. |
| **Security/Privacy restricted** | Người có thẩm quyền | Bằng chứng nhạy cảm, audit, điều tra và quyết định riêng. |
| **Internal stakeholder/CS** | Người liên quan vận hành/khách hàng | Tình hình người dùng đã xác minh, workaround và lịch cập nhật được phép. |
| **External status** | Khách hàng/đối tác theo quy định | Tác động, biện pháp đã làm, tiến trình và mốc tin tiếp đã duyệt. |

Dùng cùng incident ID hoặc liên kết có quyền để đồng bộ **trạng thái điều phối**, không buộc copy PII/token/log giao dịch vào kênh rộng.

### 12.2. Điều cần thông báo khi có điều tra Security

```text
[RESTRICTED COORDINATION] INC-20260416-0042 | 15:10Z
Security/Data đang triage một tín hiệu chưa xác minh.
Không kết luận lộ dữ liệu trong COP công khai.
Guardrail Ops: không xóa log hoặc chạy cleanup tại resource X
               trước khi phối hợp đầu mối Security có thẩm quyền.
Liaison: @security-lead qua kênh được phê duyệt, đã ACK.
Decision impact: MIT-08 cleanup giữ BLOCKED.
Next review: <mốc theo playbook>; báo ngay nếu rủi ro an toàn tăng.
```

Bản này cho người cần điều phối biết **không được làm gì**, nhưng không lộ chứng cứ hoặc tạo kết luận an ninh thiếu căn cứ.

## 13. Truyền thông đa vùng: nội bộ và khách hàng có lịch riêng

Đội EU có thể muốn một bản tin cho quản lý vào giờ làm London, trong khi CS APAC đã hứa cập nhật khách hàng vào một mốc Việt Nam. IC không nên biến lịch họp của một vùng thành lịch cập nhật duy nhất cho mọi đối tượng.

### 13.1. Một cơ chế Comms bền vững

- Giữ **mỗi đối tượng/nhóm nhận tin** với owner, kênh, quyền duyệt và `next_update_at`.
- Lưu **mốc tuyệt đối UTC** để không bỏ lịch qua ngày hoặc DST.
- Dùng SITREP có `as_of` và nguồn được IC xác nhận; không phát giả thuyết như sự thật.
- Khi đổi Comms Lead, bàn giao **bản đã gửi, bản nháp đang chờ duyệt, mốc và approver**.
- Có event update nếu tác động/severity/rủi ro thay đổi trước lịch.
- Không hứa ETA recovery từ lịch cập nhật; nếu không có ETA có căn cứ, nói rõ chưa có.
- Nếu một vùng bị lỗi còn vùng khác ổn, **phân biệt scope**, không dùng câu “dịch vụ đã hồi phục” chung.

### 13.2. Ví dụ bảng lịch phát tin đa vùng

| Đối tượng | Owner | `next_update_at` UTC | Giờ địa phương tương ứng ngày 16/04/2026 |
| --- | --- | --- | --- |
| IC / kỹ thuật toàn cầu | @ic-eu | **15:15Z** | 22:15 ICT / 16:15 BST / 08:15 PDT |
| CS APAC | @comms-apac-backup | **15:30Z** | 22:30 ICT / 16:30 BST / 08:30 PDT |
| Đối tác EU | @comms-eu | **15:45Z** | 22:45 ICT / 16:45 BST / 08:45 PDT |
| Handoff/backup châu Mỹ | @comms-us | **16:00Z** | 23:00 ICT / 17:00 BST / 09:00 PDT |

Các mốc trên là **lịch giả lập**. Trong vận hành thật, nội dung và nhịp cập nhật theo severity, hợp đồng và chính sách; không tạo yêu cầu mọi đội phải phát tin trong vài phút.

### 13.3. Mẫu thông báo đã lọc

```text
[INTERNAL SERVICE UPDATE] 2026-04-16T15:15:00Z
Checkout ở APAC vẫn ảnh hưởng một phần yêu cầu.
Các biện pháp giảm lỗi đã giúp cải thiện một số chỉ số; nhóm đang
xác minh khả năng hoàn tất Checkout end-to-end và tình trạng giao dịch.
Nguyên nhân gốc chưa được xác nhận; chưa có ETA khôi phục đáng tin cậy.
Bản cập nhật tiếp theo: 2026-04-16T15:30:00Z (22:30 ICT).
```

Thông điệp cho khách hàng **phải được duyệt** và tùy phạm vi ảnh hưởng; mẫu trên là ví dụ nội bộ. Nếu chưa thực sự triển khai mitigation, thay “đã giúp” bằng trạng thái chuẩn bị/đánh giá để tránh thông tin sai.

## 14. Tình huống xuyên suốt: ba vùng cùng xử lý Checkout và Payments

Tình huống sau là **mô phỏng dùng cho đào tạo**, không phải incident thực tế. Dịch vụ gồm Gateway, Checkout API, Payments, Transaction DB và Callback Queue. Đội hoạt động ở Việt Nam (ICT), London (BST ở ngày ví dụ) và Los Angeles (PDT ở ngày ví dụ).

### 14.1. Bối cảnh và vai trò

- `INC-20260416-0042` được tuyên bố lúc **13:10Z (20:10 ICT, 14:10 BST, 06:10 PDT)** do Checkout APAC tăng lỗi.
- IC APAC điều phối ban đầu; Gateway APAC kiểm tra routing, Payments/DB theo dõi idempotency.
- Ops EU đang đánh giá traffic shift có giới hạn; Comms giữ lịch cập nhật CS.
- Đội Americas bắt đầu ca chính lúc khoảng **15:00Z (08:00 PDT)**, cần đọc COP trước khi can thiệp.
- Severity ví dụ `SEV-2` là giá trị mô phỏng; policy thực tế mới quyết định mức và quyền tương ứng.

### 14.2. Timeline có ba múi giờ

| UTC | ICT (Việt Nam) | BST (London) | PDT (Los Angeles) | Diễn biến |
| --- | --- | --- | --- | --- |
| **13:10** | 20:10 | 14:10 | 06:10 | Checkout APAC lỗi, tuyên bố incident, IC ACK. |
| **13:20** | 20:20 | 14:20 | 06:20 | Gateway thấy 5xx tập trung route A; root cause chưa rõ. |
| **13:34** | 20:34 | 14:34 | 06:34 | DB phát hiện một số timeout đã commit; NO-GO replay. |
| **14:00** | 21:00 | 15:00 | 07:00 | Ops EU đề xuất chuyển traffic từng phần, kiểm tra capacity và approval. |
| **14:18** | 21:18 | 15:18 | 07:18 | Change authority chốt scope, executor/verifier ACK. |
| **14:35** | 21:35 | 15:35 | 07:35 | Traffic shift hoàn tất phạm vi được duyệt; 5xx giảm, synthetic còn lỗi. |
| **14:47** | 21:47 | 15:47 | 07:47 | Scribe phát COP v11, ghi data risk và recovery chưa xác nhận. |
| **15:00** | 22:00 | 16:00 | 08:00 | Bàn giao IC APAC → EU, Americas đọc COP v12 và nhận task. |
| **15:07** | 22:07 | 16:07 | 08:07 | Metric pool B stale; IC giữ NO-GO mở rộng traffic shift. |
| **15:15** | 22:15 | 16:15 | 08:15 | IC phát SITREP v13, DB vẫn đang đối soát. |
| **15:30** | 22:30 | 16:30 | 08:30 | Comms gửi CS theo nội dung đã xác minh; chưa báo recovered. |
| **16:00** | 23:00 | 17:00 | 09:00 | Đội Americas nhận trách nhiệm verification phù hợp và tiếp tục monitoring. |

Các chuyển đổi trên dựa vào **ngày cụ thể 16/04/2026**. Nếu diễn tập vào mùa đông tại London hoặc Los Angeles, offset thay đổi; cần quy đổi lại bằng timezone IANA, không sao chép bảng như một lịch vĩnh viễn.

### 14.3. Bức tranh bị lệch như thế nào?

Lúc 15:07Z, một kỹ sư Americas mới vào đọc tin Ops EU “traffic shift successful”, còn dashboard pool B hiện ảnh cũ từ 14:50Z. Người đó định mở rộng traffic để giảm tiếp 5xx.

Sự thật đang có:

- Change job **thực thi xong** trong phạm vi D-04.
- Gateway error rate **cải thiện** trong cửa sổ quan sát.
- Synthetic Checkout ở một điểm APAC **vẫn lỗi**.
- DB **chưa chứng minh an toàn replay**.
- Capacity pool B **chưa có dữ liệu đủ mới sau thay đổi**.
- Approval D-04 **không cho phép tự mở rộng phạm vi**.

Không có COP, mỗi thông điệp riêng có thể dẫn người mới tới một hành động sai.

### 14.4. Cách Scribe và IC sửa bức tranh

```text
[DELTA DIGEST v12] INC-20260416-0042 | 15:08Z
New:
- MIT-07 job completed at 14:35Z; scope limited APAC subset.
- Gateway 5xx đã giảm theo request metric, nhưng synthetic Singapore còn lỗi.
- Pool B capacity dashboard stale (last observed 14:50Z).
Unchanged guardrails:
- D-04 không tự mở rộng traffic weight.
- D-05 callback replay vẫn NO-GO.
Risks: Data integrity/backlog chưa xác minh; telemetry lag.
Decision needed: Có thể mở rộng traffic shift không? Hiện DEFER.
Owners:
- @ops-verifier xác minh capacity/synthetic, report_by 15:14Z.
- @db-oncall đối soát idempotency, report_by 15:15Z.
Next SITREP: 15:15Z; CS update 15:30Z.
Sources: <incident> <change-job> <metrics> <synthetic> <decisions>.
```

IC mới xác nhận snapshot, giao workstream rõ, người ở Americas **không tự chạy** một thay đổi mới vì đã hiểu đúng điều kiện GO. Bản tin khách hàng giữ câu “đang cải thiện và xác minh”, không hứa đã phục hồi.

### 14.5. Tình huống mới giữa hai lần SITREP

Giả sử lúc **15:11Z**, DB phát hiện dấu hiệu hai callback cùng tham chiếu một giao dịch:

```text
[URGENT DATA RISK] INC-20260416-0042 | observed 15:11Z
DB sample cho thấy hai callback có thể cùng một transaction.
Chưa xác minh ghi trùng thực tế; rủi ro cần kiểm tra ngay.
Do not replay / backfill. Security/Data/Payments theo playbook.
IC @ic-eu và Ops đã được báo; task INV-DB-03 tăng ưu tiên.
SITREP v12 đã stale với rủi ro mới; Scribe phát event update ngay.
Bằng chứng chi tiết: <restricted-link>.
```

Không chờ tới 15:15Z để báo. COP được cập nhật dấu thời gian và Comms đánh giá nội dung cần thay đổi theo policy. Người ở Americas chỉ nhận **ràng buộc cần biết**, không được mở link nhạy cảm nếu chưa có quyền.

### 14.6. Đến điểm đổi ca của châu Âu

Nếu IC EU sắp rời vai, đội Americas có thể nhận. Trước khi chuyển, cần gói:

- Snapshot mới có rủi ro dữ liệu 15:11Z.
- D-04 và D-05 còn hiệu lực; pending decision về route.
- Job/revision, trạng thái EXECUTING/VERIFYING thật theo control plane.
- Các task chưa xong, owner, blocker và mốc.
- Comms đã phát, bản tiếp theo hứa lúc nào.
- Khả năng người nhận mới, quyền, ACK và effective time.
- Đường gọi nhanh nếu có data risk hoặc telemetry mất.
- Kênh bổ sung cần hạn chế quyền theo playbook.

Handoff được công bố trên kênh chính và timeline, **không đổi người trong im lặng**. Đây là cách bức tranh chung sống qua nhiều vùng, không phụ thuộc ai nhớ mọi điều trong đầu.

## 15. Khi có nhiều incident hoặc một phụ thuộc chung

Một sự cố mới có thể xuất hiện trong lúc incident Checkout đang mở: ví dụ Auth Login EU tăng lỗi do một thay đổi riêng, hoặc một shared Gateway đang bị quá tải.

### 15.1. Giữ ranh giới sự cố và liên kết

- **Duplicate alert:** có thể liên kết vào incident cũ nếu đúng cùng tác động đã xác minh.
- **Scope expansion:** cập nhật impact/severity/workstream của incident cũ nếu là cùng sự cố theo policy.
- **Related/cascading incident:** có thể giữ record/link riêng khi tác động, owner hoặc recovery khác.
- **Independent incident:** tạo record và chỉ huy phù hợp, không gộp chỉ vì cùng thời gian.

Bức tranh cross-incident có thể hiển thị **ID, severity/state từng bên, dependency chung, resource contention và change conflict** nhưng không thay thế SITREP/recovery criteria riêng.

### 15.2. Mẫu cross-incident digest

```text
[CROSS-INCIDENT DIGEST] 15:20Z
A: INC-20260416-0042 — Checkout APAC còn VERIFYING.
   DB transaction integrity OPEN; replay NO-GO.
B: INC-20260416-0043 — Auth Login EU đang INVESTIGATING.
   Impact Login đã quan sát; quan hệ với A CHƯA XÁC MINH.
Shared: Gateway route và capacity pool B, có thể xảy ra change conflict.
Liaison @gateway-lead (ACK); change coordinator @ops-eu (ACK).
Decision: Auth rollback Gateway giữ BLOCKED tới khi job A/revision rõ
          và người có quyền đánh giá rủi ro của cả A/B.
Next A SITREP <UTC time> | B SITREP <UTC time>.
Sources: <A-record> <B-record> <change-log>.
```

Không để một chuyên gia giữ đồng thời hai task P0 toàn thời gian mà không xem năng lực còn lại. Nếu xung đột người hoặc quyền, chuyển cấp theo chính sách; không ưu tiên tự động incident tạo trước hay nhóm nhắn nhiều.

## 16. Khi công cụ hoặc đường liên lạc gặp sự cố

Bức tranh chung không được phụ thuộc vào **một ứng dụng chat đang hoạt động**. Nếu chat, incident tool, metrics pipeline hoặc paging hỏng giữa ca:

1. Xác định **kênh dự phòng** đã được runbook phê duyệt (bridge, pager, hệ thống khác).
2. Công bố **incident ID, IC tạm, Scribe, owner và nguồn trạng thái tạm**.
3. Kiểm tra job production đang chạy từ nguồn control plane nếu có; giữ action xung đột chờ khi trạng thái không rõ.
4. Ghi timeline tạm với **event time và recorded time**; hạn chế quyền.
5. Xác nhận người nhận ca qua kênh dự phòng; không dựng ACK giả.
6. Comms duy trì mốc đã hứa hoặc công bố đổi lịch theo quyền.
7. Khi công cụ hồi phục, nhập dữ kiện có lịch sử và công bố **nguồn chuẩn đã hoạt động lại**.

```text
[FALLBACK COORDINATION] INC-20260416-0042 | 15:22Z
Primary incident tool/chat unavailable; using <approved-bridge>.
Interim IC: @ic-eu (ACK) | Scribe: @scribe-backup (ACK).
State source: <secure-temp-log>, last confirmed SITREP v13 as_of 15:15Z.
Urgent changes: route expansion BLOCKED until live job state/approval verified.
Owners report by bridge with incident ID and UTC timestamp.
Next check 15:30Z; Comms owner retains customer update commitment.
When restored: backfill event times + recorded times, reconcile board/decisions,
announce return to official source.
```

Không coi sự im lặng của công cụ là dấu hiệu “không có thay đổi”. **Khoảng trống telemetry** cần được truyền thành thông tin rủi ro.

## 17. Dữ liệu vận hành có cấu trúc cho một COP

Đây là **YAML ví dụ** để luyện cách biểu diễn bức tranh chung, **không phải metadata của bài học** và không phải schema bắt buộc của incident tool.

```yaml
incident_id: INC-20260416-0042
snapshot_version: 13
as_of: "2026-04-16T15:15:00Z"
published_at: "2026-04-16T15:16:00Z"
canonical_timezone: "UTC"
display_timezones:
  - "Asia/Ho_Chi_Minh"
  - "Europe/London"
  - "America/Los_Angeles"
service: Checkout
severity:
  value: SEV-2
  source: "<official-incident-record>"
lifecycle_state: VERIFYING
commander:
  owner: ic-eu
  ack_at: "2026-04-16T15:03:00Z"
  effective_at: "2026-04-16T15:05:00Z"
  backup: ic-us
impact:
  summary: "Một phần Checkout APAC còn thất bại"
  trend: improving_in_gateway_metric
  confirmation_scope: "Gateway request metrics, APAC"
  not_confirmed:
    - "Checkout end-to-end toàn bộ vùng"
    - "Transaction integrity và callback backlog"
  evidence:
    - source: "<gateway-metrics>"
      observed_window: "2026-04-16T15:02:00Z/2026-04-16T15:07:00Z"
      confidence: confirmed_in_scope
    - source: "<synthetic-sg>"
      observed_window: "2026-04-16T15:02:00Z/2026-04-16T15:08:00Z"
      confidence: confirmed_in_scope
  telemetry_gaps:
    - source: "<pool-b-capacity>"
      last_observed_at: "2026-04-16T14:50:00Z"
      status: STALE_FOR_ROUTE_EXPANSION
workstreams:
  - id: mitigation
    owner: ops-eu
    acknowledged: true
    status: VERIFYING
    task_id: MIT-07
    report_by: "2026-04-16T15:20:00Z"
  - id: investigation
    owner: db-oncall
    acknowledged: true
    status: IN_PROGRESS
    task_id: INV-DB-03
    report_by: "2026-04-16T15:25:00Z"
  - id: communications
    owner: comms-eu
    acknowledged: true
    status: IN_PROGRESS
    task_id: COM-01
    next_update_at: "2026-04-16T15:30:00Z"
decisions:
  - id: D-04
    result: "GO limited traffic shift"
    scope: "APAC subset only"
    approval_url: "<approved-change>"
  - id: D-05
    result: "NO-GO callback replay"
    review_when: "Idempotency/reconciliation evidence available"
    decision_url: "<decision-log>"
actions:
  - id: MIT-07
    job_url: "<control-plane-job>"
    job_state: COMPLETED_EXECUTION
    verification_state: OPEN
    configuration_revision: "<revision>"
  - id: MIT-08
    job_state: NOT_STARTED
    verification_state: BLOCKED
risks:
  - "Không mở rộng traffic shift khi capacity evidence stale"
  - "Không replay/sửa giao dịch nếu chưa đủ điều kiện an toàn"
  - "Báo ngay nếu synthetic xấu đi hoặc dữ liệu bất nhất"
next_sitrep_at: "2026-04-16T15:30:00Z"
next_customer_update_at: "2026-04-16T15:30:00Z"
source_links:
  incident_record: "<incident>"
  timeline: "<timeline>"
  action_board: "<tasks>"
  decision_log: "<decisions>"
  monitoring: "<metrics>"
  handoff_packet: "<handoff-v12>"
```

Giá trị `job_state: COMPLETED_EXECUTION` chỉ nói **job hoàn tất**, còn `verification_state: OPEN` cho biết **hiệu quả với người dùng chưa được đóng**. Cách tách này ngăn tool tự tuyên bố `RESOLVED` chỉ từ thành công của command.

### 17.1. Kiểm soát phiên bản, hợp nhất và lịch sử

- Mỗi snapshot có **version và `as_of`**; phiên bản mới không xóa toàn bộ lịch sử.
- Event log là append-only về mặt ý nghĩa: nếu phải sửa một sự kiện, ghi ai sửa, lý do, thời điểm và giá trị cũ trong audit.
- Khi hai người cùng cập nhật, dùng kiểm tra phiên bản hoặc cơ chế đồng bộ của công cụ thay vì ghi đè im lặng.
- Nếu nguồn stale, hiển thị cảnh báo và không dùng làm điều kiện GO.
- Khi auto-tóm tắt hoặc AI hỗ trợ, **người có trách nhiệm xác minh** facts/owner/approval/confidence trước khi công bố.
- Không sao chép dữ liệu nhạy cảm vào bản chung; dùng link phân quyền và ràng buộc điều phối.
- Khi công cụ không thống nhất severity hoặc owner, chọn nguồn có thẩm quyền và ghi việc hòa giải.

## 18. Đo hiệu quả của bức tranh chung

Một dashboard đẹp chưa chứng minh COP tốt. Mục tiêu là **người tiếp nhận có thể đưa ra quyết định đúng dựa trên dữ kiện mới**, không làm gián đoạn đội còn lại.

| Chỉ số hoặc câu hỏi | Ý nghĩa | Cảnh báo khi đánh giá |
| --- | --- | --- |
| **Thời gian từ event quan trọng tới IC biết** | Khả năng báo sớm rủi ro | Phân biệt event time, detection time, message time. |
| **Tỷ lệ SITREP có `as_of`, nguồn và scope** | Khả năng truy vết dữ kiện | Điền đủ trường không đảm bảo số liệu đúng. |
| **Tỷ lệ quyết định có authority, scope và guardrail** | Tránh GO/NO-GO mâu thuẫn giữa các vùng | Cần kiểm tra thực tế quyền và hành động. |
| **Số lần người nhận ca phải hỏi lại thông tin đã có** | Độ dễ tìm và tính đầy đủ của packet | Có thể do thiếu quyền chứ không phải lỗi người nhận. |
| **Tỷ lệ handoff có ACK và effective time** | Độ liên tục ownership | ACK không chứng minh job đã được kiểm chứng. |
| **Tỷ lệ metric/stakeholder update bị stale** | Phát hiện nguồn thông tin quá cũ | Freshness phù hợp với loại quyết định, không một threshold chung. |
| **Số change production xung đột giữa vùng** | Chất lượng change coordination | Bao gồm controller/automation, không chỉ con người. |
| **Độ trễ của bản tin Comms so với cam kết** | Tính liên tục qua múi giờ | Đúng giờ nhưng nội dung sai vẫn gây hại. |
| **Số lần recovery bị tuyên bố khi thiếu end-to-end/data check** | Khả năng phân biệt mitigation với recovery | Cải tiến tiêu chí và quyền chốt, không quy kết cá nhân. |
| **Tỷ lệ task P0 có owner ACK và report_by** | Biết ai chịu trách nhiệm trong mọi ca | Một owner quá tải vẫn là lỗ hổng. |

### 18.1. Câu hỏi hậu kiểm không đổ lỗi

- Tại sao có hai nhóm dùng hai version SITREP mà không biết?
- Ai có quyền sửa severity, ai có thể sửa dashboard/board, cơ chế ghi đè ra sao?
- Timezone hoặc DST đã gây hiểu sai lịch Comms hay job không?
- Có một chỉ số global che đi tác động vùng cụ thể không?
- Vì sao quyết định NO-GO của APAC không tới được operator Americas?
- Khi tool mất kết nối, kế hoạch fallback và import timeline có đủ không?
- Handoff có kiểm tra **quyền, job state và guardrail**, hay chỉ chuyển người?
- Có thể tự động nhắc owner, cảnh báo dữ kiện stale, bảo vệ version và links ra sao?
- Cần thay đổi runbook, dữ liệu quan sát, dashboard, routing hay diễn tập gì?

Kết quả nên thành action items có owner, bằng chứng nghiệm thu và mốc review; mục tiêu là **cải thiện hệ thống điều phối**, không tìm người để đổ lỗi vì đã làm việc với dữ liệu thiếu dưới áp lực.

## 19. Những phản mẫu thường gặp

| Phản mẫu | Rủi ro | Cách làm thay thế |
| --- | --- | --- |
| “Mọi người cứ ở trên bridge là có common picture.” | Người không tham gia không xem được; quyết định không được ghi | SITREP/timeline/decision log có nguồn và version; bridge chỉ cho quyết định cần đồng bộ. |
| “Ghim một dashboard global là đủ.” | Che tác động vùng, end-to-end và data integrity | Segment theo region/journey, nguồn metric + synthetic + dữ liệu. |
| “Đã báo 9 giờ rồi.” | Không rõ timezone/ngày | Dùng UTC + offset/IANA, giờ địa phương chỉ để hiển thị. |
| “London luôn UTC.” | Sai khi DST | Chuyển đổi theo `Europe/London` và ngày sự kiện. |
| “Cứ dùng metric mới nhất trên chart.” | Telemetry có thể bị trễ hoặc thiếu scope | Ghi observed window, freshness và điều kiện dùng. |
| “Đã nói trên call, tất cả chắc biết.” | Người nhận ca khác bỏ lỡ quyết định | Scribe ghi decision/authority/guardrail vào nguồn chuẩn. |
| “Owner đã được tag là đang làm.” | Không có người nhận thực sự | ACK task, backup khi thiếu người. |
| “GO từ ca trước áp dụng mọi vùng.” | Approval sai scope và rủi ro data | Kiểm tra approval theo action/region/executor/thời hạn. |
| “Job thành công nghĩa là incident resolved.” | Bỏ synthetic, backlog hoặc rủi ro dữ liệu | Tách job execution, mitigation effect và recovery verification. |
| “Có dữ liệu trái ngược thì lấy trung bình.” | Trộn số liệu khác đơn vị/vùng | Ghi CONFLICTING, owner xác minh phạm vi/cửa sổ. |
| “Bản mới cứ sửa thẳng bản cũ.” | Mất audit và khả năng tái dựng quyết định | Versioned snapshot, append event và dấu sửa. |
| “Không có gì mới thì im lặng.” | Mất cam kết, kéo theo nhiều câu hỏi | Owner báo ngắn theo `report_by` với blocker/next. |
| “Ca tới tự đọc log là hiểu.” | Thiếu decision, guardrail và mốc Comms | Handoff packet, ACK, effective time và post-check. |
| “Copy nguyên Security logs để mọi nhóm cùng biết.” | Lộ dữ liệu và sai quyền | Chia sẻ constraint cần điều phối và link hạn chế quyền. |
| “Tool chat lỗi là incident không tiến triển.” | Mất trạng thái/owner | Fallback bridge, event log tạm và reconcile sau. |

## 20. Checklist điều phối nhiều nhóm, nhiều múi giờ

**Thiết lập nguồn chung:**

- [ ] Có incident ID chính thức, severity/state theo nguồn có quyền, IC đã ACK.
- [ ] SITREP/COP có `as_of`, version, impact, phạm vi và mức chắc chắn.
- [ ] Action board có owner ACK, next action, blocker và `report_by`.
- [ ] Decision/approval log ghi quyền, scope, GO/NO-GO/DEFER và guardrail.
- [ ] Timeline có event time và recorded time; metrics có source/window/denominator.
- [ ] Comms có đối tượng, approver, bản đã gửi/chờ duyệt và next update.

**Khi phối hợp giữa nhóm/vùng:**

- [ ] Quy đổi giờ bằng UTC/offset/IANA; không viết mốc mơ hồ hoặc bỏ ngày.
- [ ] Không dùng offset cố định cho vùng có DST khi lên lịch tương lai.
- [ ] Mỗi workstream có một đầu mối tổng hợp, delta và điều kiện báo khẩn.
- [ ] Dữ kiện stale/unknown/conflicting được gắn nhãn và giao người kiểm tra.
- [ ] Các thay đổi production có change coordinator, job state và conflict check.
- [ ] Không suy owner được tag là đã ACK; không suy ACK approval = GO.
- [ ] Quyết định được đăng trong nguồn chính để người vắng bridge vẫn biết.
- [ ] Dữ liệu Security/PII được phân quyền, bản COP chỉ chứa điều phối cần biết.

**Khi đổi ca hoặc thay vai:**

- [ ] Gói handoff có state, decision, actions, risks, owner, các link và deadlines.
- [ ] Người nhận đã kiểm tra quyền, job/audit/revision và guardrail liên quan.
- [ ] Có ACK và `effective_at` được công bố; old writer không còn gây xung đột.
- [ ] Pager, incident record, board, Comms và các mốc được cập nhật.
- [ ] Nếu người cũ mất liên lạc, takeover theo policy; không bịa ACK.
- [ ] Sau transfer, IC/Scribe kiểm tra task P0, Comms và nguồn đang stale.
- [ ] Monitoring và tiêu chí recovery vẫn có owner; không đóng chỉ vì đổi người.

**Khi kết thúc vòng cập nhật:**

- [ ] Snapshot mới không công bố vượt quá bằng chứng.
- [ ] Tình trạng cải thiện, phục hồi và resolved được phân biệt rõ.
- [ ] Thông điệp đã hứa được phát đúng nội dung và quyền hoặc cập nhật lịch minh bạch.
- [ ] Quyết định/rủi ro thay đổi được lưu và phục vụ postmortem không đổ lỗi.

## 21. Bài tập thực hành

### Bài tập A — Chuẩn hóa giờ của một bản tin

Một tin nhắn viết: “IC EU báo 16:00, Comms US lúc 8:30, APAC báo 22:00”, không ghi múi giờ. Bài diễn tập diễn ra ngày **16/04/2026** và cả ba thời điểm được cho là cùng một instant hoặc cách nhau 30 phút.

**Yêu cầu:** Viết lại bằng timestamp UTC và giờ địa phương có ngày/offset. Nêu vì sao không được sao chép offset BST/PDT cho tháng mùa đông.

*Gợi ý đáp án:* `16:00 BST` = `15:00Z` = `22:00 ICT` = `08:00 PDT` ngày 16/04. `08:30 PDT` = `15:30Z` = `22:30 ICT` = `16:30 BST` cùng ngày. Các vùng có DST thay offset theo ngày, cần dùng IANA timezone database.

### Bài tập B — Global error giảm, APAC còn lỗi

Global checkout 5xx giảm còn 2% vì EU traffic tăng, nhưng APAC vẫn có 15% request lỗi. Synthetic Singapore tiếp tục thất bại.

**Yêu cầu:** Viết phần impact/trend của SITREP, nêu điều có thể xác nhận và những điều không thể kết luận.

*Gợi ý đáp án:* Ghi global giảm nhưng APAC vẫn có tỷ lệ lỗi cao theo cửa sổ và mẫu số cụ thể; synthetic APAC còn lỗi. Không nói “98% khách hàng đã bình thường”, vì request rate không phải số người dùng duy nhất và global average che vùng. Giao owner theo dõi APAC và cập nhật recovery criteria.

### Bài tập C — Hai quyết định cùng tên “approved”

APAC đã GO traffic shift 10% ở route A. Americas nhận ca và muốn chuyển 100% ở region B, cho rằng approval D-04 vẫn hợp lệ.

**Yêu cầu:** Chỉ ra điều phải xác minh trước hành động mới và cách ghi vào COP.

*Gợi ý đáp án:* Xem phạm vi action, region, weight, quyền approver, thời gian/phiên bản, capacity, data consistency, writer đang chạy và guardrail. D-04 không tự mở rộng sang 100% hoặc region B. Task mới ở PENDING_APPROVAL/NO-GO đến khi đủ điều kiện; ghi decision cần chốt, owner và next review.

### Bài tập D — Dữ kiện cũ được coi là hiện tại

Lúc 15:05Z, control plane báo traffic shift đã hoàn tất lúc 15:00Z, nhưng dashboard pool B mới nhất chỉ có dữ liệu tới 14:50Z. Một operator đề nghị tăng traffic vì dashboard vẫn “green”.

**Yêu cầu:** Viết `[EVIDENCE FRESHNESS WARNING]` và quyết định tạm.

*Gợi ý đáp án:* Chỉ rõ observed window 14:50Z cũ hơn change 15:00Z, không dùng nó để chứng minh headroom hiện tại. Giao verifier lấy metric mới/synthetic độc lập; DEFER mở rộng route, giữ job state và guardrail. Không suy “dashboard green” là dữ liệu sau thay đổi.

### Bài tập E — Bàn giao có ACK nhưng chưa đúng quyền

IC APAC đã gửi packet; IC EU ACK thông tin nhưng chưa được cập nhật pager, còn operator APAC đang chạy một job chưa xác minh.

**Yêu cầu:** Có nên công bố handoff hoàn tất không? Đề xuất trình tự chính xác.

*Gợi ý đáp án:* ACK đọc packet chưa đủ. Kiểm tra quyền/pager, xác minh job/revision và change coordinator; người có quyền công bố effective time; cập nhật nguồn chuẩn, công bố role transfer và post-check. Nếu người cũ không thể tiếp tục, takeover theo runbook và ghi rõ lý do.

### Bài tập F — Một cảnh báo Security giữa hai lần SITREP

DB tìm thấy dấu hiệu callback ghi trùng lúc 15:11Z, SITREP tiếp theo dự kiến 15:15Z. Security có bằng chứng chi tiết trong kênh riêng.

**Yêu cầu:** Phát một event update đúng độ chắc chắn và chỉ rõ phần nào đưa vào COP chung, phần nào để trong kênh hạn chế.

*Gợi ý đáp án:* Báo IC/Ops ngay rủi ro giao dịch, giữ NO-GO replay, giao Data/Security/Payments theo playbook, đánh dấu chưa xác minh có ghi trùng thực tế và làm stale các kết luận cũ liên quan. Đưa guardrail, owner, thời điểm và tác động cần quyết định vào COP; chi tiết transaction/token/PII giữ nguồn được phân quyền.

### Bài tập G — Cùng một nguồn nhưng hai bản SITREP khác version

Scribe APAC đang xem v11, IC EU đã công bố v12, Comms Americas chuẩn bị gửi bản tin theo v10 từ ngày hôm trước.

**Yêu cầu:** Thiết kế cách chặn công bố stale và cách lưu lịch sử mà không xóa bản cũ.

*Gợi ý đáp án:* Nguồn incident record trỏ tới bản v12 có `as_of` và `published_at`; đặt flag SUPERSEDED cho v10/v11; Comms đối chiếu delta/rủi ro mới, xin duyệt bản mới; lưu link phiên bản cũ cùng audit. Bổ sung cảnh báo bản stale trước khi send, không âm thầm sửa lịch sử.

### Bài tập H — Diễn tập follow-the-sun ba vùng

Chia nhóm thành IC APAC, IC EU, Ops châu Âu, Gateway SRE Americas, DB/Payments, Comms APAC, Scribe và Verifier. Người hướng dẫn phát bốn gói tình huống:

1. Checkout APAC lỗi 5xx; có một rollout gần thời điểm lỗi.
2. Ops giảm lỗi bằng traffic shift trong scope được duyệt; DB phát hiện timeout có thể đã commit.
3. Tới mốc đổi ca, metric pool B bị stale; Americas định mở rộng traffic vì dashboard cũ xanh.
4. Có cảnh báo dữ liệu giữa hai bản SITREP; Comms vẫn hứa cập nhật khách hàng, một IC cũ mất kết nối.

**Ở mỗi vòng**, nhóm cần:

- Duy trì **một SITREP phiên bản mới** có `as_of` UTC, impact, confirmed/unknown, decisions, risks, next.
- Tạo **delta digest** thay vì kể lại mọi việc.
- Kiểm tra job execution, approval scope và change conflict.
- Đặt `report_by`/`next_sitrep_at`/`next_customer_update_at` riêng.
- Thực hiện handoff **propose → ACK → effective → verify** hoặc takeover hợp lệ.
- Báo event khẩn ngay không chờ cadence; hạn chế quyền Security evidence.
- Ghi quyết định GO/NO-GO/DEFER với owner, thẩm quyền và guardrail.
- Xác minh recovery dựa trên user journey, data integrity và ổn định theo runbook.

**Tiêu chí chấm:** Một người không tham gia các cuộc gọi có thể đọc record và trả lời: **Tình trạng hiện tại? Dữ kiện nào mới/cũ? Ai đang chỉ huy và có quyền thay đổi gì? Quyết định/rủi ro nào còn hiệu lực? Các nhóm và stakeholder nhận tin lúc nào theo UTC và giờ vùng? Điều kiện nào để tuyên bố recovered?**

## 22. Câu hỏi ôn tập

1. COP khác một dashboard giám sát hoặc một cuộc bridge liên tục như thế nào?
2. Vì sao “một nguồn sự thật” không nhất thiết là một công cụ chứa tất cả dữ liệu?
3. Phân biệt `as_of`, `occurred_at`, `observed_at`, `recorded_at` và `published_at`.
4. Khi nào cần dùng múi giờ IANA thay vì offset cố định?
5. Vì sao Los Angeles có thể đang là **ngày hôm trước** so với Việt Nam khi hai đội nhìn cùng một sự kiện?
6. Những trường nào giúp một SITREP tránh bị stale và có thể kiểm chứng?
7. Vì sao Gateway 5xx giảm không đủ để tuyên bố Checkout recovered?
8. Một incident có nhiều nhóm, ai có quyền chốt severity/GO/NO-GO và ai ghi timeline?
9. Làm sao một workstream lead tổng hợp delta mà không ngắt mọi SME?
10. Trigger nào phải báo ngay dù đã có lịch SITREP?
11. Khi hai nguồn dữ liệu khác nhau, tại sao không được lấy trung bình để “hòa giải”?
12. Khi chuyển IC giữa APAC và EU, ACK khác hiệu lực chuyển vai ở điểm nào?
13. Tại sao approval từ vùng A không tự cho phép thao tác rộng hơn ở vùng B?
14. Khi chat/tool hỏng, làm sao duy trì bản ghi tình hình và lịch Comms?
15. Làm sao một COP phục vụ điều phối mà vẫn hạn chế chứng cứ Security/Privacy?
16. Nếu incident B mới xuất hiện, cross-incident digest khác gì SITREP riêng của A/B?
17. Những chỉ số nào đánh giá chất lượng COP mà không chỉ đếm số tin nhắn hoặc dashboard?
18. Những thay đổi runbook/diễn tập nào làm cơ chế follow-the-sun bền vững hơn?

**Kết quả mong đợi:** Người học có thể duy trì **bức tranh chung chính xác, có phiên bản và thời điểm rõ** cho nhiều workstream và nhiều múi giờ; người nhận ca đọc được cùng một tác động, quyết định, giới hạn và rủi ro; các thay đổi production và thông điệp khách hàng không mâu thuẫn. Cơ chế cập nhật theo delta, báo sự kiện khẩn, bàn giao có ACK, xác minh nguồn mới và hậu kiểm không đổ lỗi giúp Incident Command phối hợp liên tục mà không phụ thuộc vào một người hoặc một cuộc họp kéo dài.
