# Đo thời gian phát hiện, xác nhận và khắc phục

## 1. Vì sao thời gian xử lý quan trọng hơn một con số cảnh báo?

Trong **DevSecOps**, số cảnh báo của công cụ SAST/DAST chỉ phản ánh một phần quá trình bảo vệ sản phẩm. Một nhóm có thể chạy **Semgrep**, **CodeQL** và **OWASP ZAP** thường xuyên nhưng vẫn mất nhiều tuần để xác nhận một lỗ hổng có thật; hoặc sửa mã trong một ngày nhưng không triển khai bản sửa lên ứng dụng đang chạy. Nếu chỉ đo "đã có bao nhiêu alert" hoặc "đã đóng bao nhiêu ticket", tổ chức không biết **rủi ro tồn tại trong bao lâu** và điểm nghẽn nằm ở đâu.

**Đo thời gian phát hiện, xác nhận và khắc phục** nhằm trả lời ba câu hỏi có thể kiểm chứng:

1. **Phát hiện:** một điểm yếu nằm trong phạm vi cần kiểm tra được nhận diện thành tín hiệu có thể hành động sau bao lâu?
2. **Xác nhận:** từ khi có tín hiệu, nhóm mất bao lâu để xác định đó là rủi ro thực, cảnh báo sai hay bằng chứng chưa đủ?
3. **Khắc phục:** từ lúc xác nhận, cần bao lâu để sửa nguyên nhân gốc, kiểm chứng bản sửa và đưa bản sửa vào đúng môi trường cần bảo vệ?

Bài thuộc chương **Đo lường hiệu quả** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt **SAST** (phân tích source/build) và **DAST** (kiểm thử ứng dụng đang chạy), đọc và xác minh findings, xử lý false positives, rồi tích hợp kiểm tra với **CI/CD**. Trong bối cảnh đó, **thời gian xử lý chỉ có ý nghĩa khi đi kèm phạm vi, bằng chứng, định nghĩa đồng hồ và trạng thái triển khai**.

**Nguyên tắc:** Không gọi một alert biến mất khỏi dashboard là đã khắc phục nếu scanner không chạy, rule bị tắt, route không được quét hoặc production vẫn chạy bản lỗi.

## 2. Kết quả học tập

Sau bài học, người học có thể:

1. Định nghĩa mốc **vulnerability introduction**, **scan opportunity**, **tool detection**, **ingestion**, **triage**, **confirmation**, **fix**, **verification** và **deployment**.
2. Tính các khoảng thời gian rõ ràng thay vì dùng nhãn **MTTD/MTTR** không có định nghĩa.
3. Phân biệt thời gian **chờ scanner**, **chờ reviewer**, **chờ sửa mã**, **chờ kiểm chứng** và **chờ phát hành**.
4. Tổ chức dữ liệu theo finding identity, source SHA, release artifact, môi trường, scanner version, actor/route và policy.
5. Phân tích median, p90/p95, trung bình, tỷ lệ đạt mục tiêu và **backlog aging** với mẫu số đúng.
6. Xử lý trường hợp **đang mở, chưa xác nhận, false positive, duplicate, reopened, accepted risk** mà không làm méo số liệu.
7. Lập báo cáo theo **risk/severity, team, nguồn phát hiện, loại lỗ hổng, cohort và môi trường**.
8. Thiết kế pipeline thu thập event từ Semgrep/CodeQL/ZAP, ticketing và CI/CD một cách có kiểm chứng.
9. Dùng số liệu tìm bottleneck, đề xuất hành động và đánh giá lại sau thay đổi.
10. Xây checklist, bài tập và tiêu chí nghiệm thu cho dashboard hiệu quả DevSecOps.

## 3. SAST và DAST có "thời điểm phát hiện" khác nhau

| Câu hỏi | SAST — Semgrep, CodeQL | DAST — OWASP ZAP/API tests |
|---|---|---|
| Đối tượng được kiểm | Source tree, dependency/build context, file và queries | Artifact đang triển khai, HTTP routes, sessions, runtime config |
| Khi nào có cơ hội phát hiện? | Khi source revision được scan đúng ruleset | Khi app version/route/actor được truy cập bằng test phù hợp |
| Tín hiệu sớm nhất | Finding trong output/report của scanner | Alert hoặc security assertion thất bại từ request/response |
| Xác minh điều gì? | Source→sink, guard, reachability, dataflow, configuration | Response/state và quyền actor trên đúng artifact |
| Sửa mã đã xong chưa? | Fix commit có thể tồn tại mà chưa qua build | Runtime có thể vẫn chạy image cũ |
| Điểm mù phổ biến | Module không phân tích; query timeout; ruleset thiếu | Route không tới; session hết hạn; passive scan không kiểm business logic |

**Không so MTTD SAST và DAST bằng một biểu đồ đơn giản** nếu hai tool bắt đầu "đồng hồ" ở các mốc khác nhau. Ví dụ CodeQL có thể thấy lỗi ở pull request trước khi merge, trong khi ZAP chỉ nhìn thấy endpoint sau khi deploy lên staging. Cả hai kết quả hữu ích nhưng không đại diện cùng loại độ trễ.

## 4. Thuật ngữ: sự kiện, trạng thái, độ trễ và chỉ tiêu

| Khái niệm | Định nghĩa dùng trong bài | Ví dụ |
|---|---|---|
| **Event** | Một thay đổi có timestamp và bằng chứng | Finding được ingest lúc 11:00Z |
| **State** | Trạng thái hiện tại của case | `CONFIRMED`, `FIXED_CANDIDATE` |
| **Duration / elapsed time** | Chênh lệch giữa hai mốc cùng clock quy chuẩn | 4 giờ từ alert đến confirm |
| **Metric** | Phép đo có định nghĩa, đơn vị, cohort, denominator | Median time-to-confirm của findings được xác nhận |
| **SLO/target nội bộ** | Mục tiêu đo lường do tổ chức duyệt | 90% Critical được triage trong X giờ |
| **SLA** | Cam kết theo hợp đồng/quy định cụ thể nếu thực sự có | Thời hạn xử lý đã thỏa thuận với khách hàng |
| **Case/finding identity** | Định danh logic của vấn đề qua các runs | ID gắn cùng root cause qua commits |
| **Source of truth** | Hệ thống ghi sự kiện đáng tin cho mỗi mốc | CI build record, scanner task, ticket audit log |

**Mục tiêu nội bộ không tự là SLA pháp lý.** Trước khi đưa KPI vào hợp đồng hoặc đánh giá nhân sự, cần thống nhất chính xác mốc, ngoại lệ, trọng số và trách nhiệm.

## 5. Trục thời gian chuẩn của một lỗ hổng

```mermaid
flowchart LR
    A["t0: introduced / first reachable"] --> B["t1: first eligible scan"]
    B --> C["t2: first scanner signal"]
    C --> D["t3: alert ingested"]
    D --> E["t4: triage started"]
    E --> F["t5: finding confirmed"]
    F --> G["t6: fix commit / config change"]
    G --> H["t7: SAST retest or build evidence"]
    H --> I["t8: staging deploy + verify"]
    I --> J["t9: production deploy + verify"]
```

Các mốc này là **mô hình nội bộ để học và thiết kế báo cáo**, không phải trạng thái mặc định của Semgrep, CodeQL hay ZAP.

- `t0` — lỗ hổng được đưa vào code/config hay bắt đầu reachable. **Không phải lúc nào cũng biết chính xác**; cần evidence commit/feature rollout hoặc ghi `unknown`.
- `t1` — lần đầu có **cơ hội quét đủ phạm vi**: đúng code/target, rules/query pack, route, actor và trạng thái.
- `t2` — công cụ hoặc security test sinh tín hiệu đầu tiên có thể truy vết.
- `t3` — hệ thống quản lý findings nhận alert để xử lý; tách độ trễ ingest khỏi scan.
- `t4` — người/cơ chế triage thật sự bắt đầu review.
- `t5` — có quyết định **confirmed** với bằng chứng theo threat model (hoặc disposition khác).
- `t6` — fix candidate được commit/merge hoặc cấu hình được thay; **chưa tự là đã bảo vệ runtime**.
- `t7` — build/SAST/rescan có kết quả trên đúng candidate, chưa chắc runtime fix.
- `t8` — deployment staging đúng artifact và kiểm chứng an toàn phù hợp.
- `t9` — **production** chạy bản/config đã sửa và evidence xác minh có hiệu lực, nếu scope yêu cầu production.

### 5.1. Không ép mọi case có đủ t0–t9

Với **false positive**, không có remediation của vulnerability thật. Với một sai cấu hình edge, fix có thể là **configuration revision** chứ không có code commit. Với một vấn đề chỉ tồn tại trong branch chưa deploy, mốc production deploy có thể **not applicable**. Ghi trạng thái "unknown/not applicable" minh bạch, không đặt timestamp giả để hoàn thiện sơ đồ.

## 6. MTTD: "phát hiện" bắt đầu ở lúc nào?

**Mean Time To Detect (MTTD)** thường được dùng rộng rãi, nhưng mẫu số, đối tượng và đồng hồ có thể khác theo tổ chức. Thay vì ghi một nhãn duy nhất, nên định nghĩa rõ ít nhất hai biến:

\[
T_{\mathrm{introduction\to signal}}=t_2-t_0
\]

\[
T_{\mathrm{eligible\ scan\to signal}}=t_2-t_1
\]

**Khoảng thứ nhất** liên quan thời gian điểm yếu tồn tại trước khi scanner nhận diện, nhưng `t0` có thể không biết, nên nhiều case không tính được. **Khoảng thứ hai** mô tả tốc độ phát hiện sau khi đã có một cơ hội scan hợp lệ; nó **không tính thời gian chờ cho tới khi ứng dụng được đưa vào scope**.

Nếu đo SAST ở PR, người ta còn có thể chọn **push/PR-open → available finding**; nếu đo DAST, chọn **eligible staging deployment → first relevant alert**. Mọi dashboard phải công khai định nghĩa, không trộn hai clock dưới nhãn MTTD.

### 6.1. Tại sao "scan đã chạy" chưa đủ tính t1?

Một scan ZAP chỉ nhìn `GET /login`, dù hoàn tất, **không phải cơ hội phát hiện** BOLA trên `GET /api/orders/{id}` với actor Alice/Carol. Một Semgrep scan thiếu ruleset hoặc CodeQL database không có module Java tương ứng cũng **không đủ điều kiện t1** cho finding đó. Ghi **coverage eligibility** theo rule/path/actor, tránh làm đẹp MTTD bằng các run không hề có cơ hội phát hiện.

## 7. Thời gian từ tín hiệu tới hệ thống quản lý findings

Nếu scanner phát alert lúc `t2` nhưng SARIF/JSON chỉ được ingest lúc `t3`, độ trễ:

\[
T_{\mathrm{ingest}}=t_3-t_2
\]

Nguyên nhân có thể gồm CI queue, network/upload, server-side analysis pending, SARIF parser hoặc ticket integration. Đo riêng để:

- Phân biệt **tool detection latency** với **pipeline publication latency**.
- Điều tra reports đến trễ khiến reviewer không thể hành động.
- Kiểm tra scanner task status, source SHA, result completeness và target identity.
- Không dùng thời điểm ticket tạo làm giả định thời điểm scanner phát hiện.

**Ví dụ:** CodeQL query tìm được issue trong build lúc 09:20 UTC nhưng hệ thống ticket chỉ ingest lúc 13:20 vì queue lỗi; `T_ingest = 4 giờ`. Nếu đo MTTD từ ticket creation, nhóm đã **che 4 giờ trễ của luồng dữ liệu**.

## 8. Triage bắt đầu và phản hồi lần đầu

Các chỉ số này cần phân biệt:

| Tên đề xuất | Công thức | Câu hỏi |
|---|---|---|
| **Time to first triage** | `t4 − t3` | Alert nằm chờ bao lâu trước khi có người/automation thực sự review? |
| **Time to first response** | `t_ack − t3` | Bao lâu có người nhận trách nhiệm hoặc phản hồi? |
| **Time to assignment** | `t_assigned − t3` | Bao lâu case có owner? |
| **Time to disposition** | `t_disposition − t3` | Bao lâu case có kết luận rõ ràng? |

**Acknowledged/assigned không đồng nghĩa reviewed/confirmed**. Một bot tự gán ticket ngay lập tức không nên làm time-to-triage bằng 0 nếu chưa có phân tích evidence.

### 8.1. Bắt đầu triage cần event thực

Ví dụ event hợp lệ: reviewer mở source-to-sink trace, so raw HTTP, kiểm auth context, ghi câu hỏi/bằng chứng. Chỉ có thao tác chuyển ticket từ `NEW` sang `IN_PROGRESS` mà không làm gì có thể là một workflow event nhưng **không phải bằng chứng thực hiện triage**. Có thể dùng automation hỗ trợ gắn timestamp, nhưng phải audit được.

## 9. Time to Confirm: mất bao lâu để có quyết định có căn cứ?

Đề xuất hai thước đo bổ sung:

\[
T_{\mathrm{signal\to confirm}}=t_5-t_2
\]

\[
T_{\mathrm{ingest\to confirm}}=t_5-t_3
\]

**Khoảng thứ nhất** phản ánh thời gian từ tín hiệu scanner tới xác nhận. **Khoảng thứ hai** đo quy trình xử lý sau khi findings đã vào hàng đợi của tổ chức.

Khi một case được kết luận **FALSE_POSITIVE/NOT_APPLICABLE**, nên tính **time to disposition** cho tất cả cases được triage, nhưng **không** đưa nó vào **time to confirm của true vulnerabilities**. Nếu trộn hai quần thể, đội bị nhiều false positives có thể trông "xác nhận nhanh" vì đóng FP rất nhanh.

### 9.1. Một quyết định `NEEDS_REVIEW` chưa phải confirmed

Nếu chưa có source–sink path, actor/tenant, build/route hoặc policy, trạng thái `NEEDS_REVIEW` chỉ cho biết **chưa đủ evidence**. Không ghi timestamp confirm vì có một comment "đang kiểm tra". Ghi các dependency chờ logs, test credentials hoặc môi trường vào event riêng.

## 10. Time to Remediate: sửa code, xác minh hay đưa lên production?

**MTTR** có thể được mở rộng là Mean Time To Repair/Remediate/Resolve/Recover tùy bối cảnh. Để tránh ngộ nhận, trong bài này tách:

| Thước đo | Công thức | Chứng minh điều gì? |
|---|---|---|
| **Engineering fix lead time** | `t6 − t5` | Từ xác nhận đến thay code/config candidate |
| **Static retest lag** | `t7 − t6` | Chờ kiểm code/build/query lại |
| **Staging verification lag** | `t8 − t6` | Chờ kiểm candidate trên staging |
| **Production verified remediation** | `t9 − t5` | Thời gian từ confirmed tới xác minh bản sửa ở production |
| **Total observed exposure** | `t9 − t0`, nếu biết t0 và production đã affected | Khoảng từ điểm yếu xuất hiện tới khi fix có hiệu lực |

**Không đặt một ticket “FIXED” chỉ vì PR merge** khi production còn chạy image cũ; ít nhất phải có trạng thái `FIXED_IN_CODE` và `DEPLOYED_VERIFIED` khác nhau. Mặt khác, nếu lỗi chỉ ở branch chưa merge, mốc production có thể không có ý nghĩa: đặt đối tượng cần bảo vệ đúng.

## 11. Ví dụ xuyên suốt: một lỗ hổng giả định qua 10 mốc

Một API đơn hàng của hệ thống nhiều tenant có lỗi authorization được phát hiện và sửa trong môi trường học tập. Các mốc UTC (hoàn toàn tổng hợp):

| Event | Thời điểm UTC | Mô tả |
|---|---|---|
| `t0` introduced | 2026-11-01 08:00 | Bản lỗi bắt đầu có hiệu lực ở production trong giả định, có deployment evidence |
| `t1` eligible scan | 2026-11-02 08:00 | Lần đầu scan/test đủ route và actor |
| `t2` first signal | 2026-11-02 10:00 | API security test báo thiếu object authorization |
| `t3` ingested | 2026-11-02 11:00 | Finding được nhập vào hệ triage |
| `t4` review started | 2026-11-02 12:00 | Reviewer bắt đầu kiểm evidence |
| `t5` confirmed | 2026-11-02 14:00 | Test với synthetic actor chứng minh policy violation |
| `t6` fix commit | 2026-11-03 14:00 | Guard authorization đã được sửa, review |
| `t7` SAST/build retest | 2026-11-03 16:00 | Build/test/scan trên candidate pass |
| `t8` staging verified | 2026-11-03 18:00 | Image mới được test trên staging |
| `t9` production verified | 2026-11-04 13:00 | Đã kiểm đúng release/config ở production theo policy |

### 11.1. Tính từng khoảng, không đánh đồng tên KPI

- Introduction → eligible scan: **24 giờ**.
- Eligible scan → signal: **2 giờ**.
- Introduction → signal: **26 giờ** (chỉ đáng tin nếu biết mốc introduced).
- Signal → ingest: **1 giờ**.
- Ingest → first triage: **1 giờ**.
- Signal → confirmed: **4 giờ**.
- Ingest → confirmed: **3 giờ**.
- Confirmed → fix candidate: **24 giờ**.
- Fix candidate → static retest: **2 giờ**.
- Fix candidate → staging verified: **4 giờ**.
- Confirmed → production verified: **47 giờ**.
- Introduction → production verified: **77 giờ**.

**Sai lầm phổ biến:** Báo "MTTR = 24h" bằng mốc confirm→fix commit trong khi ứng dụng chạy thật chưa được verified thêm **23 giờ**. Có thể báo cả hai số nếu dán nhãn đúng; không chọn số nhỏ hơn rồi gọi đó là full remediation.

### 11.2. Độ chính xác của mốc introduced là vấn đề riêng

Nếu chỉ biết lúc đầu scanner báo mà không biết commit gây lỗi hoặc thời điểm feature thực sự bật, **`t0` không được suy bằng `t2`**. Khi đó báo các khoảng có dữ liệu (signal→confirm, confirm→deploy) và ghi **introduction time unknown**, không ép tính "total exposure = 0".

## 12. Sơ đồ phân tách thời gian xử lý theo trách nhiệm

```mermaid
flowchart LR
    A["Đưa vào phạm vi"] -->|"Scan opportunity wait"| B["Eligible scan"]
    B -->|"Detection delay"| C["Tool signal"]
    C -->|"Ingestion delay"| D["Finding queue"]
    D -->|"Triage wait"| E["Review started"]
    E -->|"Investigation"| F["Confirmed / disposed"]
    F -->|"Engineering lead time"| G["Fix candidate"]
    G -->|"CI / retest wait"| H["Verification"]
    H -->|"Release lead time"| I["Production verified"]
```

Các khoảng chờ này thường có **owners khác nhau**. Nếu tắc ở `t2→t3`, cải thiện runtime của Semgrep chưa chắc giúp; nếu tắc ở `t6→t9`, tăng tần suất scan cũng không thay đổi việc release candidate đang chờ deployment window. Phân tích **time decomposition** giúp chọn đúng loại cải tiến.

## 13. Dùng UTC timestamps có timezone, không chỉ chuỗi ngày tháng

Khi CI, developers và staging nằm ở nhiều múi giờ, các sự kiện phải lưu bằng **timestamp chuẩn có offset**, ưu tiên UTC:

```json
{
  "event": "finding_confirmed",
  "caseId": "FIND-1042",
  "occurredAt": "2026-11-02T14:00:00Z",
  "sourceSystem": "appsec-triage",
  "actorRole": "reviewer",
  "evidenceRef": "redacted-evidence/FIND-1042-confirm",
  "recordedAt": "2026-11-02T14:03:11Z"
}
```

**`occurredAt` khác `recordedAt`** nếu events đến trễ. Không tự coi time nhập ticket là thời gian sự việc xảy ra. Khi cần hiển thị giờ Việt Nam, có thể đổi từ UTC sang **Asia/Ho_Chi_Minh (UTC+07:00)** ở presentation layer, nhưng giữ định dạng timestamp và offset chuẩn trong storage.

### 13.1. Clock skew và event ordering

Máy scanner, CI server và ticket service có thể lệch đồng hồ hoặc batch upload trễ. Event store nên ghi **source timestamp, ingestion timestamp, clock synchronization status**; nếu `confirmed_at < detected_at` do sai lệch, đừng đổi thành duration âm hoặc clamp về 0 im lặng. Đánh dấu **DATA_QUALITY_ERROR** để sửa provenance/clock.

## 14. Đồng hồ lịch và đồng hồ làm việc: phải chọn rõ

Hai cách đo:

- **Calendar elapsed time (24/7):** giờ thực từ event A đến event B; hữu ích để hiểu khoảng tồn tại rủi ro.
- **Business working time:** chỉ đếm trong lịch trực/giờ làm đã công bố, loại một số khoảng ngoài giờ theo policy; hữu ích cho đo thời gian xử lý nội bộ.

Không cộng trừ tùy ý. Lỗ hổng Critical phơi nhiễm qua cuối tuần vẫn tồn tại trong **calendar time**, ngay cả khi nhóm không làm việc. Nếu doanh nghiệp cần cả hai, báo **hai đường riêng** kèm múi giờ, ngày nghỉ, on-call exception và lịch có hiệu lực.

### 14.1. Đồng hồ tạm dừng phải minh bạch

Nếu case chờ khách hàng cung cấp môi trường test, có thể ghi **waiting_external_dependency** và duration. Không xóa các giờ đó khỏi "time to remediation" mà không nêu rõ; nên báo **gross elapsed**, **net internal handling time** và **dependency wait** theo cách tách biệt. Điều này ngăn việc chuyển ticket sang `ON_HOLD` để đạt KPI.

## 15. Chuẩn hóa event model thay vì đo từ ghi chú tự do

Một event record nội bộ có thể chứa:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_id` | ID duy nhất để tránh ingest trùng | `EVT-3201` |
| `case_id` | Finding logic được đo | `FIND-1042` |
| `event_type` | Loại mốc chuẩn | `FIRST_SIGNAL`, `CONFIRMED` |
| `occurred_at` | Thời điểm sự kiện theo hệ gốc | ISO 8601 UTC |
| `recorded_at` | Thời điểm event đi vào event store | ISO 8601 UTC |
| `source_system` | CI, scanner, ticket, deployment controller | `security-ticketing` |
| `source_event_id` | Audit reference bản gốc | `ticket-transition-93` |
| `actor_type` | Human reviewer, scanner, CI controller | `human` |
| `artifact_identity` | Source SHA/build digest hoặc config revision | `sha256:...` |
| `scope` | Service, environment, route/rule, tenant class | `orders-api/staging` |
| `evidence_ref` | Link được bảo vệ tới bằng chứng | `evidence/FIND-1042` |
| `policy_version` | Định nghĩa metric/triage lúc sự kiện xảy ra | `metrics-v2` |

Sự kiện nên **append-only** hoặc có audit history. Khi sửa timestamp vì nguồn nhập sai, tạo **correction event** với lý do/người duyệt, không sửa âm thầm để làm thay đổi KPI lịch sử.

### 15.1. Không phải mọi thay đổi ticket đều là milestone

Một ticket có thể chuyển `OPEN → IN_PROGRESS → BLOCKED → IN_PROGRESS` nhiều lần, nhưng t4 "triage started" thường là **lần đầu có bằng chứng bắt đầu review**. Việc đổi assignee không nhất thiết tạo một confirmed event mới. Mô hình sự kiện phải diễn giải **transitions hợp lệ**, đồng thời lưu lịch sử để phân tích chờ.

## 16. Định danh finding ổn định qua nhiều lần quét

Trong CI/CD, cùng một lỗi có thể xuất hiện:

- Trên nhiều commits vì code chưa sửa.
- Ở nhiều file locations do refactor hoặc build transformations.
- Trong Semgrep, CodeQL và ZAP với metadata khác nhau.
- Ở nhiều môi trường cho **cùng release artifact**.
- Trong nhiều scanner runs do nightly/PR/release checks.

**Đếm mỗi occurrence là một case mới sẽ làm sai số lượng và thời gian.** Cần correlation dựa trên những bằng chứng như **rule/CWE, source–sink path, endpoint/method, root cause, service/tenant context và commit provenance**. Fingerprint scanner là gợi ý hữu ích nhưng không tuyệt đối ổn định khi paths, rulesets hoặc tool versions thay đổi.

### 16.1. Hai lớp định danh

| Mức | Định danh | Mục đích |
|---|---|---|
| **Tool occurrence** | Alert ID + scanRunID + rule/path | Lưu thông điệp gốc theo từng lần quét |
| **Logical security case** | Case ID theo root cause/asset | Theo dõi triage, remediation và reopen qua thời gian |

Không gộp bừa hai findings có cùng CWE nhưng **root causes hoặc remediation owners khác nhau**. Ví dụ nhiều thiếu-header ở một gateway có thể là một fix, nhưng hai dịch vụ có cấu hình độc lập có thể cần hai cases. Quy tắc dedup phải có review và trail.

## 17. Lúc nào tính một finding là "đã phát hiện"?

Một thiết kế phù hợp có **t2 = earliest valid, actionable security signal** của cùng logical case từ một nguồn đã được chấp thuận. Gắn kèm:

- Scanner/tool version và rule/query pack.
- Source SHA hoặc target image/config digest.
- Alert evidence hợp lệ; không chỉ raw match thiếu metadata.
- Scope/route/module và trạng thái scan đầy đủ.
- Timestamp lần đầu xuất hiện, không phải mỗi lần nightly re-report.

Nếu **Semgrep báo lúc 08:00** và **CodeQL báo cùng root cause lúc 10:00**, logical case có một `first_signal_at=08:00`. Cũng nên giữ `first_signal_by_tool` cho mỗi công cụ để phân tích **lead time/overlap**, nhưng không đổi t2 thành 10:00 chỉ vì CodeQL có confidence cao hơn.

### 17.1. Phát hiện sớm không có nghĩa công cụ kia hoạt động kém

Một rule Semgrep có thể chỉ thấy cú pháp nguy hiểm; CodeQL phát hiện path có dữ liệu không tin cậy qua nhiều hàm. **Hai signals khác độ chính xác và phạm vi**; so tốc độ phải điều chỉnh theo **những lỗ hổng mà cả hai thật sự có khả năng tìm** và điều kiện scan opportunity.

## 18. Cohort: báo cáo thời gian của những case nào?

**Cohort** là tập case chọn theo một sự kiện/mốc nhất quán:

| Cohort | Ví dụ câu hỏi | Rủi ro sai lệch |
|---|---|---|
| **First detected in month** | Trong tháng 11, bao nhiêu case mới và đã được xác nhận? | Cases cuối tháng chưa đủ thời gian xử lý |
| **Confirmed in month** | Những case xác nhận trong tháng mất bao lâu từ signal? | Loại bỏ alerts chưa được disposition |
| **Remediated in month** | Các case vừa đóng có fix lag thế nào? | Bias: chỉ những case xử lý nhanh lọt vào tập đóng |
| **Released/deployed in month** | Production có bao nhiêu fixes đã verify? | Cases fix code nhưng chưa deploy bị bỏ qua |
| **Currently open at snapshot** | Backlog còn mở đã bao nhiêu ngày? | Không phải resolution time |
| **Introduced in release** | Những lỗi mới của phiên bản tồn tại bao lâu? | t0 có thể unknown hoặc phát hiện trễ |

**Không thể so "median MTTR của những ticket đóng trong tháng A" với "những findings mới tháng B"** mà không nêu sự khác biệt cohort. Một nhóm có backlog lớn có thể đóng nhanh các ticket mới và làm resolved-cohort trông tốt dù những case cũ vẫn phơi nhiễm.

## 19. Trung bình, median và phân vị — khi nào dùng chỉ số nào?

**Mean (trung bình)**:

\[
\overline{T}=\frac{1}{n}\sum_{i=1}^{n}T_i
\]

Mean dễ hiểu nhưng nhạy với một vài case rất lâu. **Median (p50)** cho thấy giá trị giữa; **p90/p95** làm lộ đuôi chậm và phù hợp thảo luận về rủi ro tồn đọng. Tất cả cần ghi **số mẫu n, phương pháp percentiles và giai đoạn thống kê**.

### 19.1. Ví dụ năm case đã verified (đơn vị giờ)

Các durations giả định `[2, 4, 7, 24, 48]`:

- **Mean:** \((2+4+7+24+48)/5 = 17\) giờ.
- **Median:** **7 giờ**.
- **Nearest-rank p95:** `rank = ceil(0.95 × 5) = 5`, tức **48 giờ**.
- **Max:** **48 giờ**.

Chỉ nói "MTTR 17 giờ" sẽ không cho thấy một case dài 48 giờ. Với mẫu **n=5**, p95 thực tế **không ổn định**; các thư viện có nhiều kiểu nội suy percentiles khác nhau, nên dashboard phải ghi phương pháp. Không áp dụng một p95 nhỏ mẫu như bằng chứng hiệu suất dài hạn.

### 19.2. Một dashboard tối thiểu nên có

Cho mỗi metric: **count, eligible count, unresolved count, median, p90/p95 nếu đủ mẫu, mean khi hữu ích, target attainment rate, data-quality rate, thời gian quan sát và cohort definition**. Không dùng một số mean duy nhất làm thước đo chất lượng.

## 20. Case chưa đóng: tại sao không được bỏ khỏi báo cáo?

Giả sử trong tháng có 10 case confirmed; 3 case đóng trong 2 giờ, 7 case còn mở sau 20 ngày. Nếu chỉ lấy 3 case đã đóng, "mean time-to-remediate = 2 giờ" trông rất tốt nhưng **không phản ánh backlog**.

Một case còn mở có:

- `start_at` đã biết.
- `end_at = null`.
- `observed_at` = thời điểm chụp snapshot.
- `age_so_far = observed_at − start_at`, nhưng **chưa phải time-to-remediate hoàn chỉnh**.

**Báo riêng:** completed-case durations **và** open-case ages/backlog. Không đưa ages của cases chưa đóng trực tiếp vào trung bình của completed durations như thể đã giải quyết; cũng không loại hẳn khỏi dashboard.

### 20.1. Right-censoring (kiểm duyệt phải) là gì?

Trong phân tích time-to-event, một case chưa remediation tại thời điểm thống kê là **right-censored**: ta biết thời gian sống **ít nhất bằng age đang quan sát**, chưa biết thời điểm kết thúc. Khi dữ liệu đủ và nhóm có năng lực thống kê, có thể dùng **survival analysis** để ước lượng xác suất chưa được xử lý sau X ngày. Nhưng không tự đưa median Kaplan–Meier vào dashboard nếu cohort nhỏ, censoring pattern không được giải thích hoặc giả định không phù hợp.

## 21. Kaplan–Meier ở mức khái niệm và giới hạn

Với dữ liệu case có thời điểm bắt đầu và event "production verified", Kaplan–Meier có thể ước lượng hàm xác suất **còn chưa đạt event** theo thời gian:

\[
\hat{S}(t)=\prod_{t_j\leq t}\left(1-\frac{d_j}{n_j}\right)
\]

Trong đó \(d_j\) là số cases kết thúc ở mốc \(t_j\), \(n_j\) là số đang có nguy cơ ngay trước mốc. Các cases chưa có event đến cutoff thường được **right-censor**.

**Lưu ý chuyên môn:** Phương pháp cần giả định/cách diễn giải về censoring; khi nhóm thường xuyên đóng sớm các case dễ và giữ case khó lâu, kết luận cần cẩn trọng. Một biểu đồ survival không thay dashboard **open backlog tuổi cao**, cũng không thay việc phân tích severity/asset.

### 21.1. Đơn giản hóa nếu chưa cần survival analysis

Đối với nhóm nhỏ, trước hết báo:

1. Số new/confirmed/resolved cases trong kỳ.
2. Phân bố durations của cases đã đóng.
3. Số cases còn mở, **tuổi hiện tại** và case quá hạn theo risk.
4. Các trường hợp **chưa có mốc/kết quả do thiếu evidence**.

Không giả vờ tính **median time-to-remediate của tất cả 10 cases** khi 7 cases còn mở.

## 22. Định nghĩa SLA/SLO dựa trên risk, không dựa duy nhất scanner severity

Một alert "High" của công cụ chưa nhất thiết là business-critical. Cần review **impact dữ liệu/tài khoản/nghiệp vụ, exploitability, exposure, confidence và controls** rồi gán **risk priority** theo policy.

| Nhóm risk nội bộ minh họa | Mục tiêu triage | Mục tiêu remediation | Ghi chú |
|---|---|---|---|
| **Critical / khẩn** | Nhanh, theo on-call policy | Điều phối khẩn và containment nếu cần | Không chờ sprint thường |
| **High** | Trong cửa sổ phản hồi ngắn đã duyệt | Theo deadline risk-based | Owner và escalation rõ |
| **Medium** | Trong backlog triage có lịch | Ưu tiên theo risk/asset | Không bỏ mặc không hạn |
| **Low** | Theo lịch định kỳ | Hợp nhất với kế hoạch cải tiến | Vẫn cần tracking và scope |
| **Informational/Hotspot** | Review theo bối cảnh | Không tự có remediation deadline | Có thể cần hardening |

**Bảng không đưa con số giờ cố định**, vì những hạn đó phải đến từ policy hợp đồng/đơn vị vận hành. Khi áp KPI theo severity, lưu cả **scanner severity ban đầu**, **risk priority đã review** và **thời gian mỗi lần thay đổi** để tránh thay nhãn tùy tiện.

### 22.1. Khi risk được tăng từ Medium lên Critical

Phải xác định quy tắc clock: có áp deadline mới từ **thời điểm phát hiện đầu tiên**, **thời điểm biết thông tin mới** hay điều khoản khác? Không thay đổi mốc và "reset đồng hồ" tùy ý. Ghi event `RISK_RECLASSIFIED`, lý do và thời điểm; report cả policy cũ/mới khi so tuân thủ.

## 23. Target attainment rate: mẫu số phải đúng

Ví dụ đo tỷ lệ **confirmed Critical findings được verified production trong deadline quy định**:

\[
\mathrm{Attainment}=
\frac{\text{Số case đủ điều kiện đạt mốc đúng hạn}}
{\text{Tổng case đủ điều kiện cần đạt mốc trong kỳ}}
\times100\%
\]

**"Đủ điều kiện" phải được định nghĩa**: service nào, environment nào, policy version nào, mốc bắt đầu, deadline được chốt khi nào, case còn mở quá hạn xử lý ra sao. Tránh chỉ tính những case **đã đóng**: unfinished overdue cases phải xuất hiện trong denominator phù hợp, nếu không dashboard có thể bị thao túng bằng cách không đóng ticket.

### 23.1. Không nhầm compliance và risk exposure

Một case quá SLA có thể được **mitigate bằng feature flag** trước khi fix gốc; cần mô hình các mốc containment/mitigation/recovery riêng. Chỉ số thời gian tới containment có thể tốt, trong khi remediation lag vẫn còn. Báo cả hai; không thay "fix" thành "mitigated" để đạt KPI.

## 24. Reopened findings: không reset thời gian giải quyết tự động

Một case có thể được đóng nhầm, sau đó:

- Scanner mới vẫn báo cùng root cause.
- Fix chỉ chặn một code path nhưng thiếu path khác.
- Staging PASS nhưng production triển khai thiếu cấu hình.
- Regression tái xuất hiện sau deployment.

Nếu reopen vì **lỗi chưa từng được sửa đầy đủ**, không coi đó là case mới với t2 mới; giữ **original first-signal** và ghi `REOPENED`, `REOPEN_REASON`, `VERIFICATION_INVALIDATED`. Báo:

| Metric | Ý nghĩa |
|---|---|
| **Reopen rate** | Tỷ lệ cases đã closed bị mở lại trong cửa sổ xác định |
| **False closure count** | Đóng khi chưa có evidence đạt định nghĩa |
| **Time from false closure to reopen** | Độ trễ phát hiện việc đóng sai |
| **True remediation duration** | Đến lần verify hợp lệ cuối cùng |

Nếu lỗ hổng **đã thực sự được sửa và sau đó được tái đưa vào bằng một thay đổi độc lập**, có thể tạo **new regression case liên kết lineage** thay vì kéo toàn bộ thời gian của case cũ. Quy tắc phải được mô tả và audit.

## 25. Duplicate, false positive và accepted risk: ba kiểu kết thúc khác nhau

| Disposition | Có vulnerability thật? | Có time-to-confirm/remediate? | Cách ghi |
|---|---|---|---|
| **CONFIRMED** | Đã chứng minh theo scope | Có thể đo time-to-confirm; remediation khi complete | Giữ evidence, owner và risk |
| **FALSE_POSITIVE** | Không, theo evidence/điều kiện đã review | Đo time-to-disposition; không đo fix lag | Lưu lý do, rule tuning scope |
| **DUPLICATE** | Là cùng logical root cause | Gộp vào parent, không nhân case | Giữ original detection và occurrences |
| **ACCEPTED_RISK** | Có vấn đề thật nhưng được chấp nhận có hạn | Không tự là remediated | Approval, scope, expiry/review date |
| **MITIGATED** | Root cause còn nhưng risk giảm | Đo time-to-mitigation riêng | Compensating control và monitoring |
| **NOT_APPLICABLE** | Finding ngoài asset/route/context | Đo time-to-disposition nếu cần | Không tự FP cho mọi occurrences |
| **UNVERIFIED/NEEDS_REVIEW** | Chưa rõ | Clock confirm chưa hoàn tất | Còn mở, không biến thành resolved |

Một nhóm có thể tạo nhiều **false positives** do rule tuning kém. Tính time-to-disposition chung có ích để biết cost của triage, nhưng nếu đánh đồng với remediation, tỷ lệ false positives cao có thể làm "MTTR" giả tạo giảm.

## 26. Đo các khoảng chờ mà không che những giai đoạn khác

| Giai đoạn | Sự kiện vào/ra | Chủ sở hữu thường gặp | Tín hiệu nghẽn |
|---|---|---|---|
| Scan scheduling | eligible → scanner signal | CI/AppSec platform | PR scan queue/runner thiếu |
| Ingestion | signal → normalized alert | Security platform | Parser/fingerprint/report lỗi |
| Assignment | ingested → owner set | AppSec/engineering leads | Ticket không có đội sở hữu |
| Investigation | triage started → disposition | AppSec/dev | Thiếu reproducer, logs, test actor |
| Engineering | confirmed → fix candidate | Dev owner | Code complexity, dependency |
| Verification | fix candidate → valid security retest | QA/AppSec | Route/session/build chưa đúng |
| Release | verified candidate → production verified | Release/SRE | Deployment window/config drift |

Không dùng bảng này để "đổ lỗi" cá nhân. Thời gian lâu có thể do **thay đổi có rủi ro lớn cần review chặt**. Mục tiêu là **xác định chỗ có thể cải tiến quy trình mà không giảm chất lượng xác nhận/sửa lỗi**.

## 27. Một hệ thống nhiều tool tạo dữ liệu trễ và khác nghĩa

Ví dụ giả định:

- **Semgrep** báo finding trong PR pipeline lúc 08:00.
- **CodeQL** query trả một path tương tự lúc 08:45.
- Ticket được tạo tự động lúc 09:00.
- Người review xác nhận vulnerability lúc 11:00.
- **ZAP** không báo vì staging lúc đó chưa deploy đúng route.

Nên ghi **first signal = 08:00** của logical case; giữ CodeQL là **corroborating signal**; không coi ZAP absence là false-positive evidence khi **DAST chưa có scan opportunity**. Đồng thời đo **ingestion delay = 1 giờ** nếu ticket nhận lúc 09:00. Chỉ khi ZAP kiểm đúng artifact/route/actor mới có thể đánh giá DAST detection delay riêng.

### 27.1. Một scanner không phát hiện không có nghĩa "time-to-detect vô hạn"

Đối với tool không hỗ trợ loại rule, module chưa scan hoặc endpoint chưa đến được, metric nên dùng **NOT_ELIGIBLE/NOT_ASSESSED**. Không điền số 0 hay `∞` vào dữ liệu latency như một duration có ý nghĩa. Khi muốn đo năng lực phát hiện, dùng **recall trên tập benchmark có ground truth** và báo đúng giới hạn.

## 28. Detection coverage là mẫu số sống còn

Một dashboard thời gian phát hiện cần hiển thị **độ bao phủ của cơ hội phát hiện**:

| Lớp | Mẫu số cần tính | Bằng chứng |
|---|---|---|
| Semgrep SAST | Files/modules/rules bắt buộc | Scan manifest, rulepack revision, skipped counts |
| CodeQL SAST | Database modules/languages/query packs | Extraction/build logs, query completion |
| SonarQube nếu dùng | Source/bytecode & server analysis complete | Task ID, project, gate, scanner/version |
| ZAP passive | Responses thật đã quan sát; rule queue đã hết | History, route/actor/content type, passive status |
| ZAP active/API | Endpoints/methods/actors đã chạy test | Request/response oracle, status, side effects |
| Burp manual | HTTP exchanges người kiểm thử đã thực hiện | History đã redact và scope |
| Release verification | Deploy artifact/config mục tiêu | Image digest, deployment trace, runtime assertion |

**Nhanh nhưng thiếu 30% scan scope** không phải time-to-detect được cải thiện. Nếu một route chưa từng được quét, đừng đưa route đó vào nhóm "không phát hiện gì trong 2 giờ" như một true negative.

## 29. Phân biệt mới được phát hiện và mới được đưa vào

Một issue xuất hiện lần đầu trên dashboard hôm nay có thể do:

1. Hôm nay code/config thực sự thay đổi và tạo lỗ hổng.
2. Code cũ tồn tại nhưng **rule/query pack mới** nhận ra pattern.
3. Scanner mở rộng module coverage hoặc bỏ exclusion trước đây.
4. ZAP hôm nay mới đăng nhập đúng actor/route.
5. Report import bị lỗi trong những runs cũ.
6. Một refactor làm scanner fingerprint thay đổi dù root cause không đổi.

Định nghĩa riêng **newly introduced**, **newly detected**, **first assessed**. Không gán lỗi cho pull request mới nếu finding thực chất là **newly detected pre-existing debt**. Ngược lại, nếu PR thêm path mới khiến lỗ hổng cũ reachable, có thể phải cập nhật impact/risk và deadline, dù code sink đã có từ trước.

### 29.1. Tại sao phân biệt này ảnh hưởng thời gian phát hiện?

Nếu tính `t0` là ngày scanner lần đầu nhìn ra issue, thời gian introduction→signal luôn bằng 0 và **MTTD bị vô nghĩa**. Nếu không thể truy nguồn t0, đánh dấu **unknown**; có thể dùng thời điểm đầu tiên có eligible scan **t1** cho một metric riêng, không giả định là t0.

## 30. Đo tỷ lệ false positive để giải thích thời gian xác nhận

Một phép đo nội bộ có thể là:

\[
\mathrm{FP\ disposition\ rate}
=\frac{\text{Số unique alerts được review và kết luận FP}}
{\text{Số unique alerts đã có quyết định đủ bằng chứng}}
\times100\%
\]

**Lưu ý:** tỷ lệ này phụ thuộc cách chọn alerts để review, dedup, ruleset và dữ liệu nào chưa disposition. Nó **không tự là false positive rate thống kê theo mọi negatives của một detector**. Đừng dùng làm metric "độ chính xác của Semgrep" nếu chỉ review những alerts đội ngũ dễ xác minh.

### 30.1. Báo cả tỷ lệ cần review, không chỉ thời gian

Hai nhóm đều có median time-to-disposition 4 giờ, nhưng nhóm A có 20 alerts/tháng và nhóm B có 2.000 alerts/tháng sẽ có **workload** khác nhau. Nên báo **alerts ingested, unique cases, confirmed findings, FP decisions, unresolved alerts, reviewer hours** cùng time metrics. Tần suất scan cao mà tuning kém có thể khiến confirm lag tăng vì nhiễu.

## 31. MTTR không phải mean time to restore service của vận hành sự cố

Trong vận hành hạ tầng/SRE, **MTTR** có thể được dùng cho **Mean Time To Restore/Recover**, tức thời gian khôi phục dịch vụ sau incident. Trong quản lý lỗ hổng, người khác dùng **Mean Time To Remediate/Resolve**.

| Cụm từ | Event bắt đầu | Event kết thúc | Không nên đánh đồng |
|---|---|---|---|
| Vulnerability remediation time | Finding confirmed hoặc policy start | Fix verified trên target liên quan | Service incident recovery |
| Service restoration time | Incident bắt đầu/được ghi nhận | Service đáp ứng trở lại | Code security issue đã fix |
| Containment time | Incident/vulnerability risk identified | Biện pháp giảm thiểu có hiệu lực | Root cause đã xóa |
| Release lead time | Fix candidate ready | Deploy/verified | Scanner detection |

Trong tài liệu/dashboard, ưu tiên **tên đầy đủ kèm mốc và đơn vị**, ví dụ `median_confirm_to_prod_verified_hours` thay vì một trường `mttr` thiếu ngữ nghĩa.

## 32. Không tối ưu bằng cách "đóng ticket" mà bỏ verification

Một case chỉ được đánh dấu **FIXED_VERIFIED** khi bằng chứng thỏa chính sách:

- Code/config thay đúng **root cause**, không chỉ suppress rule.
- Fix đã được build/test trên đúng **source SHA**.
- Scanner/queries/route coverage đủ để so với finding ban đầu.
- Staging runtime (nếu áp dụng) dùng đúng **immutable artifact digest**.
- API/browser security assertion và side-effect oracle hợp lệ khi cần.
- Production deployment/rollout đã xong và được xác minh nếu metric là **production remediation**.
- Có evidence, reviewer và thời điểm thực tế.

Nếu một **Semgrep finding biến mất** vì file bị exclude khỏi scan, không tạo verified event. Nếu **ZAP không thấy alert** vì login hết hạn hoặc URL không được crawl, không thể coi đó là dấu hiệu fix.

### 32.1. Fix chưa deploy vẫn cần được báo

Có thể sử dụng các trạng thái `FIX_READY`, `STATIC_RETEST_PASS`, `STAGING_VERIFIED`, `PRODUCTION_PENDING` và `PRODUCTION_VERIFIED`. Mỗi trạng thái có event timestamp riêng. Điều này cho thấy bottleneck nằm ở kỹ thuật sửa code hay ở release engineering, thay vì gom tất cả vào "issue resolved".

## 33. Dữ liệu tối thiểu của một case để tính metrics

```yaml
# Schema nội bộ minh họa, không phải output native của Semgrep/CodeQL/ZAP.
case_id: FIND-1042
service: orders-api
environment: staging-and-production
asset: /api/orders/{id}
finding_class: BOLA
original_scanner_severity: High
reviewed_business_priority: High
source_sha_first_seen: "<FULL_SHA_1>"
source_sha_fix: "<FULL_SHA_2>"
release_artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
first_eligible_scan_at: "2026-11-02T08:00:00Z"
first_signal_at: "2026-11-02T10:00:00Z"
ingested_at: "2026-11-02T11:00:00Z"
triage_started_at: "2026-11-02T12:00:00Z"
confirmed_at: "2026-11-02T14:00:00Z"
fix_candidate_at: "2026-11-03T14:00:00Z"
static_retest_passed_at: "2026-11-03T16:00:00Z"
staging_verified_at: "2026-11-03T18:00:00Z"
production_verified_at: "2026-11-04T13:00:00Z"
disposition: FIXED_VERIFIED
evidence_refs:
  - "private-evidence/FIND-1042-raw-redacted"
  - "ci/commit-and-artifact-provenance"
  - "deployment/verified-runtime"
metric_policy_version: metrics-v2
```

**Tất cả timestamp, URLs và IDs trong YAML đều là dữ liệu giả định**, không phải một phát hiện thật. Một pipeline cần validate event provenance và quan hệ thời gian, không chỉ tin nội dung file do pull request tự khai.

## 34. Python minh họa: tính duration và kiểm dữ liệu đầu vào

Đoạn code dưới đây chỉ xử lý timestamps tổng hợp **không gọi scanner, không gửi HTTP requests**:

```python
from datetime import datetime


def parse_utc(value: str) -> datetime:
    """Parse một timestamp ISO 8601 có timezone offset."""
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Timestamp phải có timezone")
    return instant


def elapsed_hours(start: str, end: str) -> float:
    a, b = parse_utc(start), parse_utc(end)
    if b < a:
        raise ValueError("Timestamp kết thúc đứng trước bắt đầu")
    return round((b - a).total_seconds() / 3600, 3)


finding = {
    "signal": "2026-11-02T10:00:00Z",
    "confirmed": "2026-11-02T14:00:00Z",
    "fix": "2026-11-03T14:00:00Z",
    "prod_verified": "2026-11-04T13:00:00Z",
}

assert elapsed_hours(finding["signal"], finding["confirmed"]) == 4
assert elapsed_hours(finding["confirmed"], finding["fix"]) == 24
assert elapsed_hours(finding["confirmed"], finding["prod_verified"]) == 47
```

**Ví dụ chỉ minh họa cách tính giờ lịch với timezone-aware datetimes.** Dữ liệu thật cần validation mạnh hơn: event type, source signature, case dedup, incomplete/reopen logic, production artifact identity và policy-specific clocks. **Không gộp null hoặc unknown timestamp thành chuỗi ngày mặc định** để code không lỗi.

## 35. SQL minh họa: median confirmed-to-verified của cases đã hoàn tất

Giả định tổ chức có bảng nội bộ `security_cases` (không phải bảng của scanner) và dùng PostgreSQL:

```sql
-- Chỉ đo verified cases trong tập đã lọc. Không đại diện open backlog.
SELECT
    COUNT(*) AS completed_cases,
    AVG(EXTRACT(EPOCH FROM (
        production_verified_at - confirmed_at
    )) / 3600.0) AS mean_hours,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (
            production_verified_at - confirmed_at
        )) / 3600.0
    ) AS median_hours
FROM security_cases
WHERE disposition = 'FIXED_VERIFIED'
  AND confirmed_at IS NOT NULL
  AND production_verified_at IS NOT NULL
  AND production_verified_at >= confirmed_at
  AND metric_policy_version = 'metrics-v2';
```

**Giới hạn của query:** nó đo cohort `FIXED_VERIFIED` **không giới hạn tháng hay severity**, và có **completed-case bias**. Để làm dashboard thật, thêm time window/cohort rõ ràng, logical-case dedup, environment scope và **bảng open backlog riêng**. `PERCENTILE_CONT` dùng nội suy liên tục, **không giống nearest-rank p95** ở mục 19; phải chọn thống nhất trước khi so số.

## 36. SQL minh họa: backlog hiện mở và tuổi case

```sql
-- :snapshot_utc là tham số timestamptz do hệ báo cáo cung cấp.
-- Không chứa các case false positive hoặc duplicate child nếu policy loại.
SELECT
    case_id,
    reviewed_business_priority,
    confirmed_at,
    EXTRACT(EPOCH FROM (
        :snapshot_utc::timestamptz - confirmed_at
    )) / 3600.0 AS open_age_hours
FROM security_cases
WHERE confirmed_at IS NOT NULL
  AND production_verified_at IS NULL
  AND disposition IN (
      'CONFIRMED', 'MITIGATED', 'ACCEPTED_RISK', 'FIXED_IN_CODE'
  )
  AND confirmed_at <= :snapshot_utc::timestamptz
ORDER BY open_age_hours DESC;
```

**SQL là ví dụ thiết kế, chưa chạy trên database nào.** Danh sách states trong tổ chức có thể khác; `ACCEPTED_RISK` cần policy riêng, không mặc nhiên tồn tại vô hạn trong backlog remediation. Nếu một case có event closure bị invalidated rồi reopen, projection phải tính **closure validity** đúng thay vì chỉ nhìn null.

## 37. Data quality là một KPI của chính dashboard

Một hệ thống metrics có thể có duration trung bình đẹp nhưng 40% records thiếu `confirmed_at` hoặc `artifact_digest`. Đó là vấn đề dữ liệu. Nên hiển thị:

| Kiểm tra | Cách phát hiện |
|---|---|
| **Missing event timestamps** | Tỷ lệ cases có mốc bắt buộc null |
| **Invalid ordering** | End < start, trừ trường hợp đã giải thích/corrected |
| **Untrusted source event** | Không có event ID/audit reference |
| **Duplicate event ingestion** | Cùng source_event_id ghi nhiều lần |
| **Clock drift** | Chênh lệch occurredAt/recordedAt bất thường |
| **Wrong artifact identity** | Scan source SHA khác build/deploy |
| **Missing severity/risk context** | Có scanner label, không có business priority |
| **Incomplete scans** | Tool failed, report malformed, queue pending |
| **Orphan alerts** | Alert không gắn được logical case/owner |
| **Policy version mismatch** | Tính lại dữ liệu theo luật mới mà không ghi |

### 37.1. Đừng sửa duration âm bằng `max(0, end-start)`

Clamping thời gian âm về 0 giúp biểu đồ không lỗi nhưng **che clock skew, out-of-order events hoặc data corruption**. Hãy báo tỷ lệ records bất hợp lệ, điều tra source và lưu correction event. Có thể loại tạm các records đó khỏi thống kê durations với **số lượng loại trừ minh bạch**, không xóa dấu vết.

## 38. Dashboard theo vai trò: người dùng khác nhau cần câu hỏi khác nhau

| Người xem | Câu hỏi chính | Visual/KPI nên có |
|---|---|---|
| **AppSec** | Có giảm queue chờ review và FP burden không? | Signal→confirm, triage backlog, disposition mix |
| **Engineering lead** | Fix bottleneck ở team/framework nào? | Confirm→fix, open age, root-cause categories |
| **Release/SRE** | Candidate được verify/deploy nhanh và đúng không? | Fix→production verified, deployment identity failures |
| **Security management** | Risk-critical exposure và SLA attainment thế nào? | Critical overdue, calendar elapsed, long-tail |
| **CI/platform** | Detection/ingest latency ở pipeline nào? | Scan opportunity→signal, ingestion latency, failed scans |
| **Product owner** | Những rủi ro nào còn ảnh hưởng nghiệp vụ? | Confirmed impacted assets, exceptions/mitigations |

**Đừng xếp hạng cá nhân theo mean MTTR mà không kiểm case mix**. Team sở hữu hệ thống legacy, API quan trọng hoặc quy trình phát hành chặt sẽ có baseline khác. Dùng metrics để phân bổ nguồn lực và cải tiến hệ thống; công khai giả định, không biến số đơn lẻ thành thưởng-phạt dễ bị thao túng.

## 39. Một scorecard nhiều lớp thay vì một KPI "MTTR"

Ví dụ scorecard hằng tháng (toàn bộ số liệu minh họa):

| Nhóm | Chỉ số | Giá trị giả định | Cần diễn giải gì? |
|---|---|---:|---|
| Scanner health | Runs đủ scope / runs bắt buộc | 92/100 | 8 runs còn incomplete |
| Discovery | Median eligible-scan→first-signal | 1,5 giờ | Chỉ trên cases xác định đủ t1/t2 |
| Ingestion | Median signal→ingested | 0,2 giờ | Một số integration có thể trễ lâu |
| Triage | Median ingested→confirmed | 8 giờ | Trên confirmed cohort, không bao gồm FP |
| Disposition | FP share among adjudicated alerts | 28% | Không là detector specificity theo statistical ground truth |
| Engineering | Median confirmed→fix commit | 30 giờ | Chưa bao gồm chờ deploy |
| Verification | Median fix→staging verified | 9 giờ | Test scope phải hợp lệ |
| Release | Median confirmed→prod verified | 72 giờ | Dữ liệu chỉ từ completed cases |
| Open risk | Confirmed High/Critical quá hạn | 7 cases | Xem oldest ages và business impact |
| Data quality | Case đủ event evidence bắt buộc | 96% | 4% chưa đủ điều kiện dùng duration |

**Không suy một con số tốt từ bảng khi có 8 incomplete runs hoặc 7 overdue cases.** Hiệu quả là sự kết hợp của **detection eligibility, correctness, speed và residual risk**; điểm số tổng hợp tùy ý có thể che vấn đề quan trọng.

### 39.1. Chọn visualization phù hợp câu hỏi

Để phát hiện bottleneck, dùng **stacked duration breakdown** theo các giai đoạn (ingest wait, triage, engineering, verification, release). Để nhận ra tail risk, dùng **age distribution** hoặc **p90/p95** theo severity/cohort. Để phân tích case đang mở, dùng backlog count/age hoặc survival curve khi hợp lệ. Một biểu đồ đường trung bình đơn lẻ khó cho thấy vấn đề.

## 40. Kiến trúc thu thập dữ liệu SAST/DAST → ticket → deployment

```mermaid
flowchart TD
    A["Git / source SHA + PR metadata"] --> B["Semgrep + CodeQL analysis"]
    C["Artifact digest + staging runtime"] --> D["ZAP / authorized API security tests"]
    B --> E["Normalized scanner occurrences"]
    D --> E
    E --> F["Dedup/correlation + event store"]
    F --> G["Case owner / triage / confirmed / FP"]
    G --> H["Fix commit + CI regression tests"]
    H --> I["Staging / production deployment events"]
    I --> J["Valid verification evidence"]
    F --> K["Cohorts + metric calculator"]
    G --> K
    J --> K
    K --> L["Dashboard: durations, open ages, SLA, coverage"]
    L --> M["Process improvement + policy review"]
```

Các connectors/integrations có thể mang events tới một **event store hoặc security finding system**. Không viết parser thẳng vào dashboard rồi chỉ giữ status mới nhất; sẽ mất lịch sử, event đến trễ và khả năng điều tra khi rule/metric definition đổi.

### 40.1. Phân biệt máy phát sự kiện và hệ hiển thị

Source of truth cho `fix_commit` thường là Git/CI; cho `deployment` là deployment controller/registry; cho `confirmed` là triage có evidence và quyền reviewer; cho `first_signal` là raw scanner report/task, chứ không phải **thời gian dashboard render**. Hệ tổng hợp phải xác nhận **identity tương ứng**, không tin timestamp/ID do bất kỳ PR không tin cậy tự ghi.

## 41. Semgrep: dữ liệu nào dùng để tính first signal?

Khi Semgrep quét repository, report có thể chứa thông tin như **rule ID, file/line, finding evidence, scan status và source revision context** tùy lệnh/version/config. Một adapter nội bộ cần lưu:

1. `scan_run_id`, scanner version và ruleset revision.
2. **Exact source SHA**, branch/PR context và files/modules được scan.
3. Rule IDs/các results đủ metadata, với timestamps **được gắn từ source job/report**.
4. Skipped files, timeouts, parser issues và non-zero exits.
5. Fingerprint/correlation reference và report hash.
6. Earliest valid occurrence của logical case; không ghi lại mỗi nightly scan thành case mới.

**Không suy thời gian scanner phát alert từ file mtime** sau khi được upload vào artifact store. Tốt hơn có event/task log timestamp và theo dõi upload delay riêng. Nếu tool không cung cấp **per-finding emission time**, có thể dùng **scan completion time làm một approximation được gắn nhãn**, không khẳng định đó là thời điểm rule chính xác match.

## 42. CodeQL: query result và SARIF không phải lịch triage

CodeQL thường tạo **analysis database**, chạy queries/qls suites và xuất SARIF hoặc kết quả được upload vào một code scanning platform. Cần tách:

- **Database extraction/build time:** thời gian để tạo representation phù hợp.
- **Query evaluation time:** thời gian chạy các queries.
- **Report ready time:** khi kết quả đã được ghi đầy đủ và hợp lệ.
- **Alert ingestion time:** khi hệ thống findings nhận events.
- **Human confirmation time:** khi reviewer chứng minh/đánh giá security issue.

Một SARIF file có result không tự nói **reviewer đã xác nhận** vào lúc file được tạo. Nếu database thiếu Java module hoặc query timeout, báo incomplete scan và **không suy no finding**. Để so CodeQL với Semgrep, cần cùng source SHA và eligibility/rule capability, không chỉ lấy mỗi tool "time-to-first-report".

## 43. OWASP ZAP: runtime identity và authenticated coverage

DAST latency phải gắn với **bản đang chạy**, không chỉ repository. Một ZAP run nên có:

| Metadata | Vì sao ảnh hưởng time metrics? |
|---|---|
| Target origin/environment | Không nhầm staging với production |
| Immutable image digest và config revision | Biết được lỗi thuộc phiên bản nào |
| Scan start/end và passive queue status | Report đã thực sự hoàn tất chưa? |
| Auth actor, role, tenant test | Route có đúng quyền/ngữ cảnh không? |
| Route/method/operation inventory | Có cơ hội phát hiện trong scope? |
| Passive vs spider vs active vs API test | Công cụ có kiểm được lỗi cần đo không? |
| Raw HTTP evidence đã redact | Alert đúng response hoặc chỉ login page? |
| ZAP version/add-on/policy | Phạm vi rules và finding classification |

ZAP Baseline có thể chạy **spider để tạo traffic** rồi passive analysis, nhưng **không tự kiểm BOLA**. Một alert xuất lúc 10:00 trên `/login` không phải "detection time" của BOLA ở `/api/orders`. Khi target chưa triển khai fix candidate, ZAP absence không giúp đo thời gian verification của commit mới.

### 43.1. Burp manual evidence có thể làm first signal

Nếu một chuyên gia dùng **Burp Suite** phát hiện được issue đầu tiên trong phạm vi có quyền, thời điểm đó có thể là **first_signal_at**; nguồn phát hiện là **manual DAST**. Cần lưu ticket, redacted HTTP evidence, scope và người xác nhận event. **Không gán mặc định detection source cho ZAP** chỉ vì chạy ZAP sau đó.

## 44. CI/CD: metric về thời gian phải tách khỏi quality gate

Một pipeline có thể sử dụng:

```yaml
# Hợp đồng nội bộ minh họa, KHÔNG phải cú pháp chạy ngay của CI vendor.
pipeline: devsecops-findings-and-timing
on_source_change:
  - checkout_source_sha
  - run_semgrep_and_codeql
  - validate_full_rule_and_module_coverage
  - archive_reports_with_hashes
  - publish_scanner_events_with_source_timestamps
on_release_candidate:
  - identify_immutable_artifact_digest
  - deploy_isolated_staging
  - execute_authorized_zap_and_api_tests
  - validate_actor_route_coverage_and_scan_health
on_confirmed_case:
  - assign_owner_and_business_risk_priority
  - record_review_evidence_and_event_timestamps
on_fix:
  - link_fix_commit_and_build
  - recheck_scanner_findings_and_security_regression
  - verify_staging_and_production_using_artifact_identity
metrics:
  - emit_append_only_events
  - compute_completed_and_open_cases_separately
  - publish_data_quality_and_coverage
release_gate:
  on_missing_required_scan: BLOCKED
  on_missing_required_verification: BLOCKED
  on_new_blocking_finding: FAIL
  on_valid_pass: PASS
```

**Đây là contract thiết kế để triển khai bằng CI jobs thật**, không phải lệnh trực tiếp mà Semgrep/CodeQL/ZAP có thể đọc. Một hệ thống có thể **PASS quality gate nhưng vẫn có open legacy risks** theo policy, hoặc **FAIL do thiếu scan** dù số alerts là 0. Không dùng metric duration để cho phép ship khi security gate vẫn FAIL.

### 44.1. Không chờ tới production mới đo

Nếu risk priority cao và có bản fix trên PR, nên thu **code-fix timeline** ngay; staging/production verification theo sau. Nhờ nhiều mốc, dashboard chỉ ra tình huống "fix sẵn nhưng chờ deploy" thay vì giữ ticket ở trạng thái chung chung.

## 45. Escalation: phát hiện Critical cần hành động chứ không chỉ thu KPI

Khi một phát hiện có thể ảnh hưởng tài khoản/dữ liệu hoặc workflow quan trọng:

1. Tạo alert/case với source SHA/target identity và evidence tối thiểu.
2. Xác minh nhanh **scope và confidence**, không đợi dashboard batch cuối ngày.
3. Chỉ định owner AppSec + service team, dùng on-call nếu policy yêu cầu.
4. Đánh giá containment: feature flag, tắt route có kiểm soát, policy gateway hoặc thu hồi token khi thực sự cần và được duyệt.
5. Ghi `CONTAINMENT_APPLIED` độc lập với `FIX_CANDIDATE` và `PROD_VERIFIED`.
6. Nếu có dấu hiệu **incident hoặc compromise thực tế**, chuyển quy trình incident response tương ứng, không chỉ đặt ticket vulnerability.
7. Sau khi xử lý, dùng timeline để tìm điểm chậm và cập nhật detection rules/tests.

**Thời gian phát hiện rủi ro khác thời gian xác nhận một vụ tấn công đã diễn ra.** SAST/DAST finding không tự chứng minh incident. Không dùng chỉ số MTTD vulnerability để mô tả thời gian phát hiện kẻ tấn công nếu không có incident event model riêng.

## 46. Cải tiến dựa trên số liệu: xác định một nút thắt, thay một quy trình

Ví dụ một service có median:

| Giai đoạn | Trước cải tiến (giờ, giả định) | Biện pháp |
|---|---:|---|
| Eligible scan → first signal | 3 | Chạy scan trên PR và bảo đảm module coverage |
| First signal → ingest | 6 | Sửa SARIF/webhook ingestion queue |
| Ingest → confirmed | 30 | Chuẩn hóa evidence template, phân công reviewer |
| Confirmed → fix candidate | 24 | Tạo regression reproducer và code owner |
| Fix candidate → staging verified | 20 | Dùng ephemeral staging với artifact digest |
| Staging verified → production verified | 48 | Quy trình release có ưu tiên theo risk |

**Bước cải tiến có tác động:** nếu đội giảm scanner runtime từ 3 giờ xuống 1 giờ nhưng chờ release 48 giờ, lợi ích tồn tại nhưng chưa giải bottleneck lớn nhất. Thay vào đó có thể ưu tiên **deployment verification pipeline** hoặc triage evidence/ownership. Tuy nhiên không phải luôn tối thiểu hóa mọi khoảng: fix Critical phức tạp đôi khi cần review kỹ và kiểm thử rộng hơn.

### 46.1. Đánh giá sau cải tiến phải cùng cohort và chính sách

Trước/sau nên giữ **risk mix, service scope, ruleset, triage definition, artifact types và thời gian observation** đủ so sánh. Nếu sau cải tiến chỉ nhận ít loại findings hơn hoặc gần như không xác nhận các case khó, median giảm không đủ chứng minh cải tiến. Báo cả **open ages, overdue count, coverage, FP burden, deployment verification**.

## 47. Bài tập A: tính các khoảng thời gian từ bảng sự kiện

Sử dụng timeline ở mục 11:

1. Tính `eligible_scan_to_signal` và `signal_to_ingest`.
2. Tính `ingest_to_confirm` và `confirmed_to_fix_candidate`.
3. Tính `confirmed_to_production_verified`.
4. Nếu báo cáo chỉ cho "remediation = 24 giờ", điều gì còn thiếu?
5. Nếu production không có evidence triển khai, có thể lấy t9 làm null và công bố "production remediated" không?
6. Nếu phát hiện t0 chỉ là suy đoán, metric nào phải gắn `unknown`?

### 47.1. Đáp án gợi ý

- `eligible_scan_to_signal = 2h`; `signal_to_ingest = 1h`.
- `ingest_to_confirm = 3h`; `confirmed_to_fix = 24h`.
- `confirmed_to_production_verified = 47h`.
- "24 giờ" chỉ đo **engineering fix lead time**, chưa tính verification và release.
- Nếu t9 chưa được xác minh, `production_verified_at=null`; case thuộc open/unverified cohort tương ứng, **không thể đánh dấu completion**.
- Nếu t0 unknown, **introduction_to_signal** và **total exposure** không tính được; các khoảng t1/t2/t3/t5/t6/t9 vẫn có thể tính nếu evidence hợp lệ.

## 48. Bài tập B: thống kê năm durations và một case chưa đóng

Cho năm completed durations (giờ) `[2,4,7,24,48]` và một case thứ sáu được confirmed **72 giờ trước** nhưng chưa production verified.

**Yêu cầu:**

1. Mean và median của 5 completed cases?
2. Nearest-rank p95 của 5 completed cases?
3. Có thể đưa tuổi 72 giờ vào mẫu completed và tính median của 6 "MTTR" không?
4. Case thứ sáu nên hiển thị ở đâu?
5. Mô tả hai điều dễ sai khi so tháng có nhiều case chưa đóng với tháng có ít case chưa đóng.

### 48.1. Đáp án gợi ý

- Mean **17 giờ**, median **7 giờ**, nearest-rank p95 **48 giờ** ở completed cohort.
- **Không** đưa 72 giờ như một duration completed: đó chỉ là **open age tối thiểu tới snapshot**, case right-censored.
- Báo **completed: 5, open: 1, longest open age: 72h** (nếu chỉ một open case).
- Việc chỉ chọn resolved cases gây **selection bias**; việc tính percentile trên cohort nhỏ/timestamps không rõ dẫn tới **giả chính xác**.

## 49. Bài tập C: chọn một cải tiến có tác động thực

**Bối cảnh giả định:** các case High/Critical trong service cho thấy median durations:

```text
eligible scan -> first signal:   2 h
first signal -> ingested:        0.5 h
ingested -> confirmed:           30 h
confirmed -> fix commit:        10 h
fix -> staging verified:         8 h
staging -> production verified:  60 h
open backlog: 11 confirmed cases, 4 overdue
data quality: 7% cases thiếu timestamp xác minh
```

**Thảo luận:**

1. Nên tăng tần suất Semgrep scan, tuyển người triage, hay cải thiện release verification trước? Dữ liệu nào còn thiếu?
2. Nếu giảm `signal→ingested` từ 0,5 giờ xuống 0,1 giờ, kết luận nào là phù hợp?
3. Nếu đổi policy để coi fix commit là resolved, median "MTTR" có thể giảm nhưng security posture thực có đổi không?
4. Làm gì với 11 open cases và 7% incomplete timestamps?
5. Những thay đổi nào cần kiểm trong một tháng sau cải tiến?

### 49.1. Hướng xử lý

Có hai khoảng nghẽn nổi bật: **ingested→confirmed (30h)** và **staging→production verified (60h)**. Tùy risk và release windows, ưu tiên evidence/owner workflow và release verification automation có thể đem lại hiệu quả lớn hơn tối ưu scanner vài phút. Nhưng cần xem **severity mix, incident constraints, workload, deploy approval và open cases** trước khi kết luận. Không thay định nghĩa completion để đánh bóng số; sửa data quality và ghi lịch sử.

## 50. Gherkin: điều kiện nghiệm thu cho pipeline đo thời gian

```gherkin
Feature: Đo thời gian phát hiện, xác nhận và khắc phục có thể kiểm chứng

  Scenario: Hai nguồn phát hiện cùng root cause không tạo hai cases
    Given Semgrep tạo signal cho source SHA c1 lúc 08:00
    And CodeQL tạo signal tương ứng cùng root cause lúc 10:00
    When nền tảng chuẩn hóa và correlation hai occurrences
    Then chỉ một logical security case được tạo
    And first signal của case là 08:00 nếu cả hai signals hợp lệ
    And provenance của từng scanner vẫn được giữ

  Scenario: Chỉ có eligible scan mới là cơ hội phát hiện
    Given ZAP Baseline chỉ quan sát GET /login của target staging
    And BOLA test yêu cầu GET /api/orders/order-c với actor alice-blue
    When hệ thống tính detection opportunity cho BOLA
    Then Baseline run đó không được tính là eligible BOLA scan
    And route/actor thiếu được ghi NOT_ASSESSED

  Scenario: Không dùng giờ import alert thay giờ signal
    Given CodeQL signal xảy ra lúc 09:20Z
    And report được ingest lúc 13:20Z
    When bảng đo tính ingestion latency
    Then ingestion latency được tính là 4 giờ
    And first signal không bị thay thành 13:20Z

  Scenario: Bắt đầu triage phải là hành động có bằng chứng
    Given một bot tự gán ticket ngay sau khi import
    And chưa có review source hoặc raw HTTP evidence
    When tính time to first triage
    Then auto-assignment không tự được tính là triage started
    And time to assignment được báo riêng

  Scenario: False positive không được tính như đã remediation
    Given một alert đã được reviewer chứng minh là false positive
    When tính time-to-disposition và time-to-remediation
    Then alert được tính vào disposition metrics theo policy
    And không được tính vào sample time-to-remediate của confirmed vulnerabilities

  Scenario: Chưa xác minh production không được đóng verified
    Given fix commit đã được merge và SAST retest PASS
    And production vẫn chạy image digest của bản trước
    When đo thời gian confirmed đến production verified
    Then case chưa có production verified event
    And công cụ báo FIXED_IN_CODE hoặc PRODUCTION_PENDING

  Scenario: Case đang mở không được lọc khỏi backlog
    Given năm cases đã verified có durations 2 4 7 24 48 giờ
    And case thứ sáu đã confirmed 72 giờ trước nhưng chưa verified
    When hiển thị dashboard
    Then median của five completed cases là 7 giờ
    And case thứ sáu được báo open age 72 giờ ở snapshot
    And không được dùng 72 giờ như completed remediation duration

  Scenario: Reopen vì fix sai giữ first signal ban đầu
    Given finding F1 phát hiện ở scan run R1
    And F1 đã bị đóng nhưng fix không giải quyết root cause
    When cùng root cause được tìm lại sau deployment
    Then event REOPENED tham chiếu F1 và run mới
    And thời điểm first signal của F1 không bị reset
    And lần verified sai được ghi lại trong audit history

  Scenario: Missing scanner coverage ngăn kết luận nhanh hơn
    Given Semgrep run mới đã bỏ qua module bắt buộc
    And run mới mất ít thời gian hơn run trước
    When hệ thống so sánh detection latency
    Then run mới bị đánh dấu incomplete hoặc blocked
    And không được tuyên việc phát hiện đã được cải thiện nhờ giảm scope

  Scenario: Timestamp không hợp lệ phải có data quality event
    Given confirmed_at của case nhỏ hơn first_signal_at do clock skew
    When metric calculator tính duration
    Then duration âm không được clamp thành 0 một cách âm thầm
    And record bị gắn DATA_QUALITY_ERROR để điều tra

  Scenario: Severity reclassification có audit
    Given finding F2 được triage Medium
    And risk priority đổi sang Critical do thông tin ảnh hưởng mới
    When hệ thống đánh giá deadline
    Then giữ cả hai sự kiện phân loại và thời gian tương ứng
    And tính deadline theo policy version hiện hành được duyệt

  Scenario: Incident và vulnerability metrics không đồng nhất
    Given một lỗi authorization đã được confirmed
    And không có bằng chứng rằng attacker đã khai thác
    When bảng điều hành xuất các metric về security findings
    Then time-to-remediate được tính theo vulnerability event model
    And không được khẳng định intrusion detection time từ finding đó
```

Đây là **tiêu chí kiểm chứng, chưa phải automated tests đã chạy**. Để triển khai phải có step definitions, fixture events, policy schema, scanner report adapters, finding correlation, deployment provenance và một test environment an toàn. Không sửa dữ liệu thật hoặc gửi DAST traffic ngoài phạm vi để làm bài tập.

## 51. Quyền riêng tư, bảo mật và quyền truy cập dữ liệu KPI

Sự kiện triage có thể tham chiếu **lỗ hổng chưa công bố, paths nội bộ, source snippets, screenshots, test accounts, ticket owners và deployment records**. Chỉ số tổng hợp có thể được chia rộng hơn, nhưng raw evidence cần kiểm soát:

| Dữ liệu | Rủi ro | Thực hành phù hợp |
|---|---|---|
| Raw HTTP request/response từ ZAP/Burp | Cookie, token, PII, business data | Redact, lưu secure evidence store, retention |
| Scanner source snippet | Có thể chứa secrets/source nhạy cảm | Quyền truy cập theo repo/project |
| Source SHA và image digest | Tiết lộ build/provenance nội bộ | Lưu trong hệ audit có access control |
| Ticket assignee/reviewer | Có thể tạo pressure khi dùng làm individual KPI | Dùng aggregate theo team/risk, chỉ xem chi tiết khi cần |
| Security case classification | Có thể tiết lộ khu vực dễ tấn công | Quyền tối thiểu và logging truy cập |
| Alert timestamps/event logs | Hình thành lịch sử phản ứng security | Chống sửa, hạn lưu, audit event corrections |

### 51.1. Lưu thời gian, không nhất thiết lưu credential

Để tính `t2→t5` chỉ cần timestamps đã xác minh và case IDs; không cần nhúng **Bearer token hoặc session cookie** vào bảng dashboard. Evidence có thể dùng **secure reference** trỏ tới bản đã redact với quyền hạn riêng. Không đưa raw vulnerable payload hoặc thông tin nhận dạng khách hàng vào KPI export nếu không phục vụ mục đích kiểm toán được duyệt.

### 51.2. Chống thao túng bằng quyền dữ liệu

Người tạo pull request không nên có quyền trực tiếp đặt `production_verified_at` hoặc xóa audit events. Sự kiện verified production nên đến từ **trusted deployment system + authorized security verification**, có evidence tương ứng. Người quản trị metric policy có thể cần dual review khi thay clock definition hoặc điều kiện đóng case.

## 52. Goodhart's Law: khi KPI trở thành mục tiêu dễ bị thao túng

Khi một đội bị đánh giá chỉ bằng "MTTR càng nhỏ càng tốt", có thể xuất hiện hành vi không mong muốn:

- Đóng ticket ngay khi PR merge, trước khi deploy.
- Đặt nhiều findings thật thành **FALSE_POSITIVE** hoặc **ACCEPTED_RISK** để tránh remediation clock.
- Reset timestamp bằng cách tạo ticket mới hoặc split/gộp case không đúng.
- Loại case tồn lâu khỏi báo cáo, chỉ tính completed fast cases.
- Tắt rule, giảm scan scope hoặc bỏ DAST authenticated routes để giảm số phát hiện.
- Thay severity từ Critical xuống Low mà không có business risk review.
- Thêm `ON_HOLD` để dừng clock mà không cho thấy gross elapsed.
- Chỉ ưu tiên easy fixes, để các rủi ro ảnh hưởng lớn tồn đọng.

### 52.1. Biện pháp chống làm đẹp KPI

Một bộ metric lành mạnh cần các phép đo **cân bằng**:

| Time metric | Guardrail bắt buộc |
|---|---|
| Detection latency | Scan opportunity/coverage, ruleset stability |
| Time to triage | Tỷ lệ dispositions có evidence, FP/review burden |
| Time to fix | Regression tests và fix root cause |
| Time to verified remediation | Runtime artifact identity, reopen rate |
| Target attainment | Open overdue count, risk exceptions/expiry |
| Number of findings closed | Backlog aging, repeat findings, unresolved risk |
| Pipeline scan duration | Successful reports, required modules/routes covered |

**Số liệu tốt là số liệu mô tả thực trạng đủ để hành động**, không phải số nhỏ nhất có thể tạo ra bằng thay đổi cách ghi nhận.

## 53. Checklist trước khi công bố dashboard hiệu quả DevSecOps

### 53.1. Định nghĩa và tính toán

- [ ] Tên metric ghi rõ start/end events, đơn vị, cohort và policy version.
- [ ] Không dùng MTTD/MTTR chung chung khi chưa định nghĩa.
- [ ] `t0 introduced` chỉ được gán nếu có bằng chứng, không dùng scanner date để suy ngược.
- [ ] `t1 eligible scan` yêu cầu đúng scope/rules/route/actor để có cơ hội phát hiện.
- [ ] `t2 first signal` đến từ event scanner/manual test thật, không phải giờ ticket import.
- [ ] Ingestion delay và triage wait được báo riêng khi cần.
- [ ] `CONFIRMED` chỉ ghi khi đủ evidence/reviewer theo policy.
- [ ] Fix commit, static retest, staging verify và production verify là các mốc riêng.
- [ ] Case chỉ ở `FIXED_IN_CODE` không được tính production remediated.
- [ ] UTC timestamps có timezone, không trộn local times không offset.
- [ ] Business working hours và calendar elapsed hours được hiển thị riêng.
- [ ] Pause/blocked/waiting states có audit và gross elapsed, không xóa thời gian im lặng.
- [ ] Duration âm/inconsistent events được gắn data quality error.
- [ ] Mean, median, p90/p95 được dùng cùng định nghĩa percentile và sample size.
- [ ] Dashboard có open-case count/ages, không chỉ completed-case MTTR.
- [ ] Phương pháp xử lý censored cases được giải thích nếu dùng survival analysis.

### 53.2. Findings, severity và trạng thái

- [ ] Dedup dùng logical-case identity, không đếm scanner occurrences như cases riêng.
- [ ] Có lịch sử source scan/tool/ruleset/deployment cho mọi finding.
- [ ] Newly detected được phân biệt newly introduced.
- [ ] Scanner severity được phân biệt reviewed business risk priority.
- [ ] Reclassification có event và quy tắc deadline rõ.
- [ ] FALSE_POSITIVE có bằng chứng, không nhập vào remediation sample.
- [ ] DUPLICATE liên kết parent với earliest first signal khi phù hợp.
- [ ] ACCEPTED_RISK có approval, scope, expiry và không tính như fixed.
- [ ] MITIGATED có metric riêng, chưa được xem là root cause remediated.
- [ ] Reopened do false closure giữ original case lineage và first signal.
- [ ] Regression thực sau fix có case mới liên kết nguyên nhân khi đúng.
- [ ] Có owner cho những findings được xác nhận và quá hạn.

### 53.3. SAST/DAST và CI/CD evidence

- [ ] Semgrep scan đủ source, ruleset; skipped/timeouts được thống kê.
- [ ] CodeQL database extraction/query completion hợp lệ; SARIF không rỗng do lỗi.
- [ ] ZAP scan đúng origin, actor, route, method, artifact digest.
- [ ] ZAP passive queue hoàn tất trước khi xuất report cuối.
- [ ] Burp manual detection có timestamp và raw evidence đã redact nếu là nguồn đầu tiên.
- [ ] DAST không biến `302 /login` thành authenticated endpoint coverage.
- [ ] Scanner error hoặc report missing không được tính `0 findings` sạch.
- [ ] Tất cả findings liên kết source SHA, build artifact/config revision khi cần.
- [ ] Fix verification dựa trên đúng production/staging deployment và security regression.
- [ ] Quality gate PASS được tách khỏi việc "nội dung dashboard không có alerts".
- [ ] Pipeline thu event append-only/auditable từ nguồn được quyền, không tin dữ liệu PR tùy ý.
- [ ] Các giả định của metric được công bố khi thay scanner/CI/triage policy.

### 53.4. Báo cáo, rủi ro và tính liêm chính

- [ ] Mỗi biểu đồ có time window/cohort/denominator/unknown count.
- [ ] Số case còn mở quá hạn theo risk được hiển thị cạnh median durations.
- [ ] Data quality có tỷ lệ missing timestamps, duplicates, stale scans.
- [ ] Incident response metrics không nhầm vulnerability remediation metrics.
- [ ] Dashboard cho phép phân tích bottleneck theo đội/service chứ không chỉ blame individuals.
- [ ] Không dùng một KPI để thúc đẩy suppress rules, giảm scan coverage hoặc đóng sớm.
- [ ] Có chính sách bảo vệ raw alerts, traffic, secrets, PII và source snippets.
- [ ] Có cơ chế correction events và audit review khi sửa dữ liệu quá khứ.
- [ ] Có định kỳ đánh giá metric definitions, severity policy và reopen criteria.
- [ ] Các báo cáo minh họa trong tài liệu được ghi rõ là dữ liệu tổng hợp.

## 54. Tổng kết

**Đo thời gian phát hiện, xác nhận và khắc phục** trong DevSecOps yêu cầu một **trục sự kiện có thể kiểm chứng**: lỗ hổng xuất hiện nếu biết mốc, lần quét đủ điều kiện, scanner/manual test phát tín hiệu, report được nhập, reviewer xác nhận, bản sửa được tạo, CI kiểm lại và môi trường được bảo vệ thực sự triển khai–xác minh fix. Không nên gọi tất cả các khoảng này là **MTTD** hay **MTTR** mà không nói rõ **mốc đầu, mốc cuối, cohort, mẫu số và đơn vị thời gian**.

Khi thống kê, **mean/median/p95** phản ánh những khía cạnh khác nhau; các case **còn mở** phải được báo bằng backlog age hoặc phương pháp censored data phù hợp thay vì biến mất khỏi dữ liệu. False positive, duplicate, accepted risk, mitigated và reopened findings có ngữ nghĩa riêng; không tự tính chúng như lỗ hổng đã khắc phục. Một dashboard chỉ đo cases đã đóng, bỏ qua verification production hoặc thay definitions theo ý muốn có thể **đẹp về số nhưng sai về rủi ro**.

Trong **DEVSECOPS_SAST_DAST**, dữ liệu từ **Semgrep, CodeQL, OWASP ZAP, Burp và CI/CD** cần được liên kết bằng **logical case ID, source SHA, deployment artifact/config identity, phiên bản ruleset, coverage, timestamp và evidence**. Nhờ vậy nhóm biết bottleneck nằm ở scanner, ingestion, triage, engineering, retest hay release; ưu tiên cải tiến đúng chỗ và duy trì security gate đáng tin. **Một quy trình đo lường tốt không chạy theo thời gian nhỏ nhất, mà rút ngắn thời gian phơi nhiễm thực mà vẫn giữ đủ phạm vi, độ chính xác và khả năng xác minh bản sửa.**
