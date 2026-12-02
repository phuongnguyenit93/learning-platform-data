# Ghi phần chưa biết và thông tin cần bổ sung sau khi phục hồi

Trong một sự cố dịch vụ, Incident Commander (IC) có thể quyết định rollback hoặc chuyển sang chế độ dự phòng khi **chưa biết chính xác nguyên nhân gốc**. Hệ thống sau đó phục hồi, tỷ lệ lỗi giảm và người dùng lại hoàn thành được giao dịch. Tuy nhiên, đội vẫn có thể chưa biết có bao nhiêu đơn hàng bị xử lý trùng, phiên bản nào thực sự nhận lưu lượng trong vài phút đầu, liệu log có bị mất trong lúc node được thay thế, hay vì sao canary không phát hiện vấn đề. Nếu tài liệu sự cố chỉ ghi “đã khôi phục, kết thúc”, các câu hỏi này rất dễ biến mất giữa lúc bàn giao ca và chuyển sang công việc khác.

Ở chiều ngược lại, một nhóm có thể cố điều tra tất cả câu hỏi để có “root cause chắc chắn” rồi mới cho phép xử lý sự cố. Khi khách hàng còn chịu ảnh hưởng, cách tiếp cận đó có thể kéo dài thời gian gián đoạn không cần thiết. **Phục hồi an toàn không luôn đòi hỏi hiểu biết hoàn toàn về nguyên nhân, nhưng mọi khoảng trống quan trọng phải được nhận diện, theo dõi và xử lý có trách nhiệm.**

Bài học thuộc chương **Thông tin và bằng chứng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khi khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm ở đây là **ghi những điều chưa biết và thông tin cần bổ sung sau khi dịch vụ phục hồi**, để đội có thể ra quyết định kịp thời, nói đúng mức độ chắc chắn và không đánh rơi công việc hậu kiểm.

> **Nguyên tắc:** “Chưa biết” là một trạng thái bằng chứng hợp lệ, không phải một thiếu sót cần che giấu. Mỗi khoảng trống đủ quan trọng nên có **câu hỏi cụ thể, lý do nó quan trọng, bằng chứng hiện có, bằng chứng còn cần, owner, ưu tiên, mốc rà soát và tiêu chí đóng**. Không biến giả thuyết thành sự thật chỉ để làm tài liệu trông hoàn chỉnh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ kiện đã xác minh, quan sát có giới hạn, giả thuyết, dữ liệu mâu thuẫn, thông tin chưa biết và thông tin không thể xác định từ nguồn hiện có.
2. Ghi *Unknowns & Follow-ups Register* với ID, câu hỏi rõ, ảnh hưởng tới quyết định, bằng chứng cần bổ sung, owner, độ ưu tiên và trạng thái.
3. Xác định phần chưa biết nào **phải được làm rõ trước khi xác nhận khôi phục** và phần nào có thể chuyển sang hậu kiểm sau khi tác động đã được giảm thiểu.
4. Tìm nguồn chứng cứ còn khả dụng hoặc sắp hết retention sau rollback, restart, failover, thay node hay thay cấu hình.
5. Liên kết Unknown ID với Incident ID, Evidence ID, timeline, hypothesis, decision, action và postmortem/action items.
6. Tổ chức bàn giao giữa ca trực, nhóm kỹ thuật, đội nghiệp vụ, Security/Privacy và owner hậu kiểm mà không để câu hỏi “chưa có người làm”.
7. Viết cập nhật cho stakeholder với mức độ chắc chắn đúng: đã phục hồi về mặt SLI, đang đối soát tác động, root cause chưa xác nhận.
8. Đóng một khoảng trống bằng bằng chứng, hoặc ghi *accepted uncertainty* có người có thẩm quyền và lý do; không xóa câu hỏi do không tìm được dữ liệu.
9. Dùng khoảng trống kiến thức để cải tiến telemetry, SLO, runbook và diễn tập, thay vì đổ lỗi cho người trực.

## 2. Tại sao cần một danh sách “phần chưa biết”?

Incident document thường có các mục **Status**, **Timeline**, **Evidence**, **Decisions** và **Actions**. Chúng trả lời điều đã diễn ra, điều được quan sát và điều đội lựa chọn. Nhưng các câu hỏi chưa giải quyết thường nằm rải rác trong chat, một comment hoặc trí nhớ của người điều tra.

Một danh sách tập trung giúp:

- **Ra quyết định minh bạch:** IC biết rủi ro chưa xác minh khi chốt rollback, failover, chuyển `MONITORING` hoặc xác nhận `RESOLVED`.
- **Phân công đúng người:** Câu hỏi về tính nhất quán giao dịch tới Payments SME; câu hỏi về clock skew tới SRE/Platform; câu hỏi về dữ liệu cá nhân tới Privacy/Security.
- **Chống mất dữ kiện:** Một số log/trace chỉ giữ ngắn hạn; biết sớm câu hỏi nào cần snapshot trước TTL.
- **Giảm tranh luận lặp lại:** Ca sau đọc được câu hỏi đã kiểm tra bằng nguồn nào, kết quả ra sao và vì sao chưa kết luận.
- **Tạo postmortem có căn cứ:** Root cause có thể chưa biết trong lúc xử lý; hậu kiểm giữ cả giả thuyết ủng hộ và bằng chứng phản bác.
- **Giao tiếp trung thực:** “Đã xác nhận checkout hoạt động trở lại, việc đối soát giao dịch chưa hoàn tất” là hữu ích hơn tuyên bố “mọi thứ đã hoàn toàn bình thường” khi thiếu bằng chứng.
- **Cải tiến có thể đo:** Nếu nguồn telemetry thiếu, tạo action item cụ thể có owner và tiêu chí nghiệm thu.

### 2.1. Không phải mọi câu hỏi đều đáng thành một mục riêng

Một danh sách hiệu quả không phải kho mọi suy nghĩ xuất hiện trong war room. Nên ghi một câu hỏi khi nó ảnh hưởng ít nhất một trong các yếu tố:

| Yếu tố | Câu hỏi minh họa |
| --- | --- |
| **An toàn người dùng/dữ liệu** | Có giao dịch trùng, mất, hỏng hoặc sai trạng thái không? |
| **Phạm vi và mức độ ảnh hưởng** | Những region, tenant, cohort nào thực sự chịu lỗi? |
| **Quyết định giảm thiểu/rollback** | Biện pháp đã áp dụng đủ instance và có rủi ro tái phát ngay không? |
| **Tiêu chí phục hồi** | Luồng thanh toán và backlog đã thực sự ổn định chưa? |
| **Sự thật cần truyền thông** | Tác động bắt đầu trong khoảng nào; có thể khẳng định điều gì với khách hàng? |
| **Nguyên nhân và ngăn tái diễn** | Thay đổi nào góp phần gây lỗi; guardrail nào thiếu? |
| **Chất lượng chứng cứ** | Log/traces còn đủ không; thời gian/nhãn version có đáng tin? |
| **Bảo mật và tuân thủ** | Có dữ liệu nhạy cảm bị ghi/chia sẻ sai quyền cần đánh giá không? |

Các ý tưởng rất xa triệu chứng, không có tác động đáng kể hoặc đã nằm trong backlog chung có thể ghi gọn ở mục “không theo đuổi” với lý do. Không để danh sách mở vô hạn làm loãng các câu hỏi an toàn quan trọng.

## 3. Ngôn ngữ trạng thái: biết, nghi ngờ, chưa xác minh và không thể biết

Sai lầm thường gặp là đặt chung mọi thứ dưới nhãn “TBD” hoặc “đang điều tra”. Điều đó khiến người nhận không phân biệt **chưa ai tra** với **đã tra nhưng nguồn mâu thuẫn**, và **không thể kiểm chứng vì dữ liệu đã mất**.

| Nhãn làm việc | Ý nghĩa | Ví dụ diễn đạt đúng |
| --- | --- | --- |
| **CONFIRMED_OBSERVATION** | Quan sát đã kiểm tra trong phạm vi nguồn và khoảng thời gian nêu | “5xx checkout tại prod/sg tăng trong bucket 10:04–10:05 UTC, theo E04” |
| **PARTIALLY_VERIFIED** | Một phần phạm vi đã kiểm tra; phần còn lại chưa | “Synthetic checkout đạt ở sg; chưa có kết quả cho eu” |
| **HYPOTHESIS** | Giải thích cần phép thử; chưa phải nguyên nhân | “H02: timeout tăng do config revision mới” |
| **UNVERIFIED_REPORT** | Có lời báo hoặc log tham chiếu nhưng chưa kiểm chứng độc lập | “Support báo một khách hàng gặp hai lần charge; chờ đối soát” |
| **UNKNOWN** | Chưa đủ dữ liệu để trả lời câu hỏi | “Chưa biết có request nào chạy image cũ sau cutover” |
| **CONFLICTING_EVIDENCE** | Nguồn có kết quả không khớp và cần đối chiếu | “CD complete 10:03 nhưng runtime telemetry còn pod cũ lúc 10:06” |
| **NOT_OBSERVED** | Đã tìm trong một nguồn/phạm vi mà không thấy sự kiện | “Không thấy lỗi 5xx trong sampled traces E12”; không có nghĩa lỗi không tồn tại |
| **NOT_COLLECTED** | Không thu dữ liệu tại thời điểm có thể thu | “Không có thread dump trước restart do ưu tiên phục hồi” |
| **UNRECOVERABLE_GAP** | Dữ liệu cụ thể không còn khả năng lấy từ nguồn hợp lệ đã kiểm tra | “Previous container log không còn sau pod replacement và log backend không ingest được” |
| **NOT_APPLICABLE** | Câu hỏi không áp dụng, có lý do cụ thể | “Schema rollback không liên quan vì không có migration trong release này, theo manifest E08” |

Các nhãn này là **quy ước bài học**, không phải chuẩn bắt buộc của một phần mềm. Một tổ chức có thể chọn tên khác, nhưng nên giữ tính phân biệt về nội hàm.

### 3.1. Không biết khác với không có vấn đề

- **“Chưa thấy giao dịch trùng”**: có thể hệ thống chỉ kiểm tra một mẫu hoặc queue chưa xử lý xong.
- **“Chưa thể xác định có giao dịch trùng”**: việc đối soát chưa hoàn tất hoặc thiếu dữ liệu; không được suy là có/không.
- **“Không có giao dịch trùng trong tập đã đối soát”**: là nhận định có phạm vi; cần ghi tập dữ liệu, khoảng thời gian và phép đối chiếu.
- **“Đã kiểm tra đầy đủ tập giao dịch trong phạm vi ảnh hưởng, không phát hiện bản ghi trùng theo quy tắc đối soát X”**: có độ tin cậy cao hơn, nhưng vẫn cần định nghĩa “đầy đủ” và nguồn.

Tương tự, “không có log lỗi” có thể do telemetry không được bật, sampling, collector lag, clock skew hoặc log retention; không tự chuyển thành “không có lỗi”.

### 3.2. Một giả thuyết có thể tồn tại sau khi hệ thống phục hồi

Ví dụ, nhóm tắt feature flag và lỗi giảm. Điều đó là **bằng chứng thao tác giảm tác động**, chưa đủ chứng minh flag chính là root cause; có thể nhánh code phía sau flag lỗi, dependency hồi phục đồng thời hoặc routing thay đổi. Nên giữ:

> “H02: nhánh new-payment-routing liên quan tới timeout. Bằng chứng ủng hộ: E12 trace của nhóm flag-on, E17 metric sau khi tắt. Bằng chứng hạn chế: nhóm flag-on có traffic khác; chưa tái lập được trong môi trường kiểm soát. Trạng thái: OPEN_FOR_POSTMORTEM.”

Không phải lúc nào cũng cần tìm một **nguyên nhân duy nhất**. Postmortem có thể xác nhận nhiều điều kiện góp phần và một số điểm còn bất định.

## 4. Xây dựng Unknowns & Follow-ups Register

Đây là nơi ghi những câu hỏi ảnh hưởng quyết định và thông tin cần bổ sung. Nên nằm trong **tài liệu sự cố chuẩn** hoặc được liên kết rõ tới bảng công việc theo dõi của tổ chức. Một câu hỏi phải đủ hẹp để ai nhận cũng biết phải kiểm tra gì.

### 4.1. Các trường cốt lõi

| Trường | Cần ghi | Tại sao |
| --- | --- | --- |
| `incident_id` / `unknown_id` | Mã ổn định, ví dụ `INC-20261014-093` / `U03` | Không mất liên kết khi câu hỏi được chuyển vào ticket |
| `question` | Một câu hỏi có thể kiểm chứng | Tránh “kiểm tra thêm hệ thống” mơ hồ |
| `why_it_matters` | Liên quan an toàn, phạm vi, recovery, thông báo hay root cause | Hỗ trợ IC ưu tiên |
| `current_status` | UNKNOWN, PARTIALLY_VERIFIED, CONFLICTING… | Nhận diện mức độ tiến triển |
| `known_facts` | Điều đã xác minh kèm Evidence IDs và phạm vi | Không bắt người nhận làm lại |
| `hypotheses_or_options` | Các lời giải khả dĩ, đánh dấu rõ chỉ là giả thuyết | Tránh thiên lệch điều tra |
| `evidence_needed` | Nguồn, truy vấn, phương pháp hoặc phép kiểm tra cần thêm | Chuyển câu hỏi thành công việc |
| `collection_risk_and_ttl` | Dữ liệu sắp mất, thao tác có rủi ro hoặc cần quyền | Không bỏ lỡ chứng cứ |
| `priority` | P0/P1/P2 theo ngữ cảnh và tác động | Tập trung tài nguyên |
| `owner` | Một người/vai trò chịu trách nhiệm chính | Không để việc vô chủ |
| `review_at_utc` | Mốc rà soát/cập nhật tiếp, không phải ETA chắc chắn | Tạo nhịp phối hợp |
| `closure_criteria` | Điều kiện xác minh hoặc cách chấp nhận giới hạn | Ngăn đóng vì “có vẻ ổn” |
| `linked_ids` | Evidence, Timeline, Decision, Action, Hypothesis, Ticket | Giữ chuỗi truy vết |
| `updated_at_utc` / `resolution` | Lịch sử thay đổi và kết quả với nguồn | Bảo toàn bối cảnh hậu kiểm |

Không nhất thiết mọi mục đều có một ngày kết thúc dự đoán. Nếu phụ thuộc bên ngoài, ghi **mốc rà soát tiếp** và điều kiện cần để tiến hành. Việc ép ETA không có căn cứ dễ tạo các lời hứa sai và thúc đẩy đóng câu hỏi quá sớm.

### 4.2. Bảng rút gọn dùng ngay trong war room

| ID | Câu hỏi chưa giải quyết | Vì sao quan trọng | Trạng thái / bằng chứng hiện có | Việc tiếp theo / owner | Review |
| --- | --- | --- | --- | --- | --- |
| U01 | Có giao dịch checkout bị tạo hai lần trong 10:04–10:24? | Tính toàn vẹn dữ liệu; có thể cần khắc phục người dùng | UNKNOWN; E04 lỗi tăng, chưa có đối soát | Payments SME đối soát ledger/queue; 11:30Z | 11:30Z |
| U02 | Phiên bản nào nhận request lỗi đầu tiên? | Giới hạn giả thuyết về release | PARTIALLY_VERIFIED; E06 xác nhận 80% traffic trên v2, thiếu 20% | Deployment Owner truy runtime logs; 11:15Z | 11:15Z |
| U03 | Có log container bị mất khi node thay? | Độ đầy đủ chứng cứ | NOT_COLLECTED; pod UID E08, log backend chưa kiểm tra | SRE kiểm tra ingestion/retention; 12:00Z | 12:00Z |
| U04 | Vì sao canary không cảnh báo trước? | Ngăn tái diễn | UNKNOWN; E10 có canary gate nhưng không đủ context | Reliability Lead review guardrail sau recovery; hôm sau | 2026-10-15 |

Mốc thời gian ở bảng là **giả định**. Mỗi tổ chức chọn cadence dựa vào severity, rủi ro, lịch làm việc và chính sách. Với U01, nếu có nguy cơ dữ liệu tiếp tục sai hoặc mất tiền, IC có thể phải nâng thành **điều kiện chặn việc xác nhận hoàn tất** thay vì chờ tới postmortem.

### 4.3. Mẫu YAML của một unknown record

~~~yaml
incident_id: INC-20261014-093
unknown_id: U01
question: "Co giao dich checkout nao bi xu ly trung trong cua so anh huong?"
why_it_matters:
  - "DATA_INTEGRITY"
  - "CUSTOMER_IMPACT"
current_status: UNKNOWN
known_facts:
  - "E04: 5xx checkout tang trong 10:04-10:24Z"
  - "E09: error-rate da ve nguong theo runbook"
working_hypotheses:
  - id: H03
    statement: "Retry co the tao ban ghi trung neu idempotency khong on dinh"
    status: UNVERIFIED
evidence_needed:
  - "Ledger reconciliation theo payment idempotency key"
  - "Queue retries/dead-letter trong cua so co tac dong"
  - "So sanh request IDs va ket qua giao dich"
scope:
  service: checkout-api
  environment: prod
  region: sg
  event_window_utc:
    from: "2026-10-14T10:04:00Z"
    to: "2026-10-14T10:24:00Z"
priority: P0
owner_role: Payments SME
review_at_utc: "2026-10-14T11:30:00Z"
collection_constraints:
  security: "Raw financial data chi xem trong kho duoc cap quyen"
  retention: "Kiem tra theo policy tung source, khong tu xuat raw"
closure_criteria:
  - "Cac giao dich trong scope duoc doi soat theo quy tac da duyet"
  - "Sai lech duoc ghi nhan, co owner va phuong an xu ly"
linked:
  evidence_ids: [E04, E09]
  decision_ids: [D05]
  action_ids: [A03]
  followup_ticket: "TICKET-EXAMPLE-093"
updated_at_utc: "2026-10-14T10:40:00Z"
~~~

Đây là **dữ liệu minh họa** và có sử dụng ASCII không dấu trong một số chuỗi nhằm dễ đưa vào hệ thống kỹ thuật. Không suy từ `priority: P0` rằng mọi tổ chức bắt buộc dùng quy tắc P0/P1/P2 như nhau. Quan trọng là mức ưu tiên được giải thích bằng **rủi ro và tác động**.

## 5. Ưu tiên điều tra: điều gì phải biết ngay, điều gì có thể chờ?

Một sự cố SEV cao có thể sinh hàng chục câu hỏi. Phân loại theo thời điểm cần giải quyết giúp đội không biến điều tra thành nút thắt phục hồi và không bỏ qua rủi ro sau khi dịch vụ xanh.

### 5.1. Ma trận ưu tiên theo nhu cầu quyết định

| Mức làm việc | Đặc điểm | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **P0 — an toàn/khôi phục** | Chưa biết có thể ảnh hưởng trực tiếp đến quyết định an toàn, mất dữ liệu, tiếp tục tác động người dùng hoặc bảo mật nghiêm trọng | Giao dịch trùng, lỗi đang lan sang region khác, rollback có tương thích schema không | IC phân công ngay, theo dõi trong war room; có thể là điều kiện ngăn đóng incident |
| **P1 — xác minh quan trọng** | Cần để mô tả tác động/phục hồi trung thực hoặc hoàn tất bước tiếp theo, nhưng không nhất thiết chặn giảm thiểu an toàn | Phạm vi tenant bị ảnh hưởng, queue đã drain hết chưa, phần lớn traffic ở version nào | Owner và mốc rà soát rõ, có thể chạy song song và tiếp tục sau giảm tác động |
| **P2 — phân tích hậu kiểm** | Chủ yếu phục vụ root cause, prevention hoặc chất lượng observability khi dịch vụ đã ổn định | Vì sao canary gate bỏ lỡ tín hiệu, vì sao alert trễ hai phút | Chuyển sang postmortem/action tracker với điều kiện hoàn tất |
| **OUT_OF_SCOPE / DEFERRED** | Không ảnh hưởng sự cố cụ thể hoặc chi phí điều tra không tương xứng | Ý tưởng tối ưu latency unrelated to symptom | Ghi lý do, chuyển backlog chung khi có ích |

**P0/P1/P2 chỉ là nhãn minh họa.** Nếu hệ thống thanh toán có báo cáo tác động nghiêm trọng chưa xác minh, một mục từng là P2 có thể nâng thành P0. Mức ưu tiên cần **cập nhật theo bằng chứng và tác động**, không cố định theo người đặt câu hỏi.

### 5.2. Quy tắc “không để unknown nguy hiểm thành việc hậu kiểm”

Các câu hỏi về dữ liệu, bảo mật hoặc phục hồi có thể **chặn** xác nhận `RESOLVED` hoặc yêu cầu duy trì chế độ theo dõi đặc biệt:

- Có khả năng **giao dịch bị xử lý lặp** hoặc ledger không nhất quán?
- Một vùng/cohort chưa được kiểm chứng vẫn chịu ảnh hưởng?
- Failover đã khôi phục luồng chính nhưng làm mất khả năng xử lý queue/backlog?
- Biện pháp giảm thiểu tạo rủi ro khác cần owner trực theo dõi?
- Chưa biết credential bị lộ có còn hiệu lực hoặc ai có quyền truy cập?
- SLI “đẹp” vì traffic đã bị chuyển nơi khác hoặc request count giảm gần về 0?

IC cần xem tiêu chí recovery đã được phê duyệt và mức chấp nhận rủi ro của tổ chức. Không phải mọi câu hỏi chưa trả lời đều chặn `RESOLVED`: ví dụ, một giả thuyết root cause chưa phân biệt được hoàn toàn có thể được tiếp tục trong postmortem, miễn recovery và dữ liệu người dùng đã được kiểm chứng theo yêu cầu.

### 5.3. Điều tra có chi phí và rủi ro

Một unknown có thể cần memory dump, truy vấn database, chạy replay hoặc thay cấu hình production. **Không thực hiện thao tác rủi ro trên production chỉ để xóa nhãn UNKNOWN.** Phải có owner, đánh giá tác động, quyền, phương án an toàn và phê duyệt tương ứng. Nếu chỉ có thể kiểm tra trong staging hoặc sau giờ cao điểm, ghi giới hạn và mốc follow-up, không ép thực thi ngay.

## 6. Phân biệt điều kiện giảm tác động, phục hồi, đóng incident và kết luận root cause

Các mốc dưới đây là **trạng thái khác nhau**. Một đội có thể hoàn thành một mốc khi vài câu hỏi về nguyên nhân vẫn mở, nhưng không thể bỏ qua các điều kiện phục hồi thiết yếu.

~~~mermaid
flowchart TD
    A["Triệu chứng được phát hiện"] --> B["IC xác nhận tác động và chọn biện pháp"]
    B --> C["Giảm thiểu: rollback/failover/flag/traffic control"]
    C --> D["Theo dõi SLI, synthetic, dữ liệu, backlog"]
    D --> E{"Tiêu chí khôi phục và rủi ro chấp nhận được?"}
    E -- "Chưa" --> F["Tiếp tục ứng phó, cập nhật P0 unknowns"]
    F --> B
    E -- "Có" --> G["IC ghi recovery decision và chuyển monitoring/resolve theo policy"]
    G --> H["Hậu kiểm: bổ sung chứng cứ, phân tích nguyên nhân"]
    H --> I["Postmortem, action items, close unknowns/accepted gaps"]
~~~

### 6.1. Bốn câu không nên thay thế cho nhau

| Câu | Điều nó khẳng định | Điều nó **không** khẳng định |
| --- | --- | --- |
| “Đã triển khai biện pháp giảm thiểu” | Action được thực hiện trong một phạm vi, có log hoàn tất | Biện pháp đã làm lỗi biến mất |
| “SLI đã về mức yêu cầu” | Metric có scope và cửa sổ đo đạt tiêu chí đã định | Mọi giao dịch, dữ liệu hoặc cohort đều tốt |
| “IC xác nhận phục hồi” | Tiêu chí recovery được kiểm chứng và chấp nhận theo thẩm quyền | Root cause đã biết hoàn toàn |
| “Root cause đã xác nhận” | Có kết luận kỹ thuật được hỗ trợ bằng bằng chứng | Mọi follow-up/action item đã hoàn thành |

Một incident có thể ở `MONITORING` dù khả năng phục vụ đã cải thiện, vì còn cần quan sát cửa sổ ổn định và đối soát backlog. Khi `RESOLVED`, phần lớn điều tra sâu có thể chuyển sang postmortem nhưng những rủi ro dữ liệu/khách hàng cần được theo dõi trong quy trình đúng, có owner và trạng thái rõ.

### 6.2. Recovery acceptance checklist có unknowns

Trong quyết định chuyển trạng thái, IC có thể yêu cầu:

1. **SLI:** error rate/latency/availability trong cửa sổ theo runbook, có lưu traffic count và phạm vi.
2. **Synthetic/business flow:** người dùng có thể hoàn tất hành trình chính, không chỉ pod/health endpoint trả 200.
3. **Backlog/retries:** queue, job, retry và dead-letter ở trạng thái được chấp nhận, người phụ trách các phần tồn đọng.
4. **Dữ liệu:** các kiểm tra toàn vẹn/idempotency/transaction reconciliation cần thiết đã đạt hoặc được quản lý như rủi ro có thẩm quyền.
5. **Rollout/config:** runtime thật sự ở phiên bản/flag/routing dự kiến; tránh nhìn CD job `SUCCESS` thay cho traffic.
6. **Phạm vi:** các region/tenant/cohort quan trọng đã được xác minh; nơi chưa có bằng chứng phải ghi rõ.
7. **Rủi ro còn mở:** unknowns P0 nào còn, ai chốt việc chuyển trạng thái nếu có ngoại lệ, hoạt động theo dõi bổ sung là gì?
8. **Thông báo:** Communications Lead chỉ được dùng những mốc/phạm vi đã có căn cứ; lịch cập nhật tiếp được xác định.

Không tự tạo “thời gian chờ 10 phút” làm tiêu chuẩn chung. Hệ thống thực phải dùng SLO, error budget, tính chất giao dịch và runbook được phê duyệt.

## 7. Tìm và bảo toàn bằng chứng sau khi dịch vụ đã phục hồi

Sau rollback, restart hoặc node replacement, một số nguồn có thể **không còn**. Vì vậy, nên đánh dấu câu hỏi cần dữ liệu dễ mất **ngay trong incident**, rồi thu thập có kiểm soát khi an toàn. Nhưng khi incident đã khôi phục, vẫn có nhiều nguồn để bổ sung.

### 7.1. Bảng nguồn và câu hỏi hậu kiểm

| Câu hỏi | Nguồn có thể sử dụng | Cảnh báo |
| --- | --- | --- |
| Lỗi bắt đầu ở đâu? | Metric trước/trong/sau, log/trace theo request, synthetic | Metric bucket chỉ cho cửa sổ, trace sampling, clock skew |
| Bản nào thực sự chạy? | CI/CD, artifact digest, pod/imageID, ingress traffic split, app version labels | Tag/release job không chứng minh actual serving |
| Có thay đổi cấu hình? | Feature flag/config audit, runtime revision, IaC apply, cloud events | Publish khác effective; một số audit có TTL |
| Có mất log khi pod bị thay? | Centralized logs, container runtime events, node/pod UID, collector error metrics | Log chưa ingest có thể không khôi phục được |
| Ai hoặc cohort nào bị tác động? | Business metrics, service logs, support tickets có phân quyền | PII, sampling và cohort lệch nhau |
| Có giao dịch trùng/mất? | Ledger, idempotency records, queue retries, reconciliation jobs | Cần owner nghiệp vụ và quy trình an toàn; không dump dữ liệu nhạy cảm |
| Vì sao canary không cảnh báo? | Gate config, canary event/audit, metric labels, traffic volume | Có thể do denominator nhỏ, selector hoặc threshold |
| Đã phục hồi từ khi nào? | SLI/cửa sổ ổn định, synthetic, confirmation của owner nghiệp vụ | Mốc alert cleared không tự là impact end |
| Có rủi ro bảo mật? | Access audit, credentials usage, Security case | Quy trình hạn chế; không đưa raw secrets vào incident doc |
| Vì sao triage chậm? | Alert/delivery/ack timestamps, decision log, on-call routing, war room | Tránh quy lỗi cá nhân khi xem quy trình |

### 7.2. Bằng chứng có thời hạn lưu: ưu tiên trước khi mất

Một số nguồn log/trace chỉ được giữ trong kho ngắn hạn, hoặc có độ phân giải bị downsample. Unknown register nên có trường:

- `data_source`: hệ đang giữ bằng chứng.
- `earliest_relevant_time_utc` / `latest_relevant_time_utc`: cửa sổ cần giữ.
- `retention_policy_ref` và **thời điểm dự kiến hết hạn**, nếu được xác nhận từ chính sách.
- `collection_owner` và trạng thái quyền truy cập.
- `safe_export_or_snapshot_needed`: có thật sự cần bản sao không?
- `preservation_approval`: người có quyền chấp thuận trong trường hợp cần.
- `data_sensitivity` và kho lưu được phép.
- `limits_if_missing`: nếu nguồn mất, kết luận nào không thể kiểm chứng?

Không tự xuất hàng GB raw logs ra folder cá nhân chỉ vì muốn “giữ hết cho chắc”. Cần xác định mục đích, lọc phạm vi, che dữ liệu nhạy cảm và đặt retention riêng cho bản xuất theo chính sách. Với data source không còn, ghi `UNRECOVERABLE_GAP` sau khi kiểm tra hợp lệ; không bịa số liệu từ trí nhớ.

### 7.3. Cẩn trọng khi chạy điều tra sau recovery

Hậu kiểm không có nghĩa production trở thành phòng thí nghiệm không giới hạn. Những thao tác như replay giao dịch, thử lại một webhook, chỉnh feature flag để tái hiện lỗi hoặc khởi động database migration có thể tác động người dùng. Nên:

- Ưu tiên phân tích read-only, nguồn quan trắc hoặc môi trường staging/sandbox với dữ liệu phù hợp.
- Đảm bảo mọi replay có kiểm soát idempotency và không gửi giao dịch/tin nhắn thật khi chưa được duyệt.
- Ghi hypothesis, phép thử, điều kiện dừng và owner.
- Nếu cần thao tác production, theo change management/Incident Command hoặc quy trình có thẩm quyền, không hành động chỉ vì “cần hoàn tất postmortem”.
- Phân biệt kết quả mô phỏng với sự kiện đã xảy ra trong production; tái hiện được một lỗi tương tự chưa chắc chứng minh toàn bộ incident có cùng nguyên nhân.

## 8. Ghi đủ độ chắc chắn của dữ kiện, không phát minh số liệu

Một unknown có thể được hỏi ở dạng định lượng: “Mất bao nhiêu request?”, “Có bao nhiêu khách hàng?” hoặc “Hệ thống ngừng hoạt động trong bao lâu?”. Câu trả lời phải phản ánh **định nghĩa phép đo, độ bao phủ và sai số**.

### 8.1. Ví dụ với số lượng giao dịch bị ảnh hưởng

Giả sử log cho thấy 120 request checkout lỗi trong cửa sổ nghi vấn, nhưng hệ có retry và một khách hàng có thể gửi nhiều request.

- **Đã biết:** 120 HTTP requests trả lỗi trong bộ lọc query Q01.
- **Chưa biết:** có bao nhiêu giao dịch riêng biệt, bao nhiêu khách hàng, liệu retry có thành công sau đó không.
- **Không được suy:** “120 khách hàng mất tiền” hoặc “120 giao dịch thất bại cuối cùng”.

Phép kiểm tra tiếp theo có thể đối chiếu request ID → payment idempotency key → transaction outcome trong nguồn nghiệp vụ được phân quyền. Sau khi kiểm tra, ghi rõ **phạm vi tập dữ liệu**, cách loại trùng và các record còn thiếu.

### 8.2. Ví dụ với thời gian ảnh hưởng

Giả sử metric bucket đầu tiên 5xx tăng là `10:04–10:05Z`, synthetic đã thành công trong `10:26–10:27Z`, và chưa biết chính xác ranh giới sự kiện trong mỗi bucket. Khi đó không nên khẳng định downtime chính xác tới giây.

Có thể ghi:

> “Theo metric E01 và synthetic E12, thời gian bắt đầu tác động nằm trong hoặc gần bucket 10:04–10:05 UTC; tiêu chí phục hồi được quan sát trong bucket 10:26–10:27 UTC. Khoảng duration ước tính theo các ranh giới bucket là khoảng **21–23 phút** nếu giả định tín hiệu đầu/cuối đại diện đầy đủ phạm vi ảnh hưởng; mốc chính xác còn chưa xác minh.”

Tính từ ranh giới: tối thiểu `10:26 − 10:05 = 21 phút` và tối đa `10:27 − 10:04 = 23 phút`. Đây chỉ là **mô hình theo bucket**, không phải phép chứng minh downtime nếu alert, traffic hoặc telemetry thiếu. Cần ghi rõ các giả định và clock-skew/aggregation nếu có.

### 8.3. Bằng chứng trái nhau cần được lưu

Ví dụ:

- Dashboard A báo tỷ lệ lỗi đã về dưới ngưỡng lúc 10:21 UTC.
- Dashboard B cho thấy gateway retry còn cao đến 10:27 UTC.
- Support vẫn nhận ticket khách hàng đến 10:35 UTC.

Không tự chọn mốc thuận lợi. Có thể các nguồn đo **những đối tượng khác nhau**: HTTP 5xx, retry rate và thời điểm người dùng gửi phản hồi. Unknown U05 đặt câu hỏi: “Tiêu chí recovery nào cần đủ để xác nhận impact end và cohort nào đang được đại diện?”. Technical Lead, Verification Owner và IC cùng xử lý, với nguồn và mốc rõ.

## 9. Quy trình xử lý unknown sau khi khôi phục

Một câu hỏi cần có **vòng đời rõ**. Nếu tất cả mục đều ở trạng thái “OPEN” cho tới khi ai đó xóa chúng khỏi bảng, đội không thể biết việc nào đã được kiểm tra, việc nào đang chờ quyền và việc nào không thể tiếp tục vì thiếu dữ liệu.

### 9.1. Trạng thái công việc khác với trạng thái tri thức

Nên tách hai chiều:

**Trạng thái tri thức** cho biết đội biết gì: `UNKNOWN`, `PARTIALLY_VERIFIED`, `CONFLICTING_EVIDENCE`, `CONFIRMED_OBSERVATION`, `UNRECOVERABLE_GAP`.

**Trạng thái công việc** cho biết đang xử lý tới đâu:

| Workflow status | Khi nào dùng | Điều kiện chuyển tiếp |
| --- | --- | --- |
| **OPEN** | Câu hỏi mới được ghi, chưa có người xử lý thực tế | Xác định ưu tiên, owner và phép kiểm tra |
| **IN_PROGRESS** | Owner đang đối chiếu hoặc chạy kiểm tra đã được duyệt | Thêm Evidence ID/kết quả và updated_at |
| **BLOCKED** | Thiếu quyền, nguồn, approval hoặc điều kiện an toàn | Ghi blocker cụ thể, escalation owner và mốc rà soát |
| **AWAITING_EXTERNAL** | Chờ provider, khách hàng hoặc nhóm nghiệp vụ | Ghi đã hỏi ai, request ID, mốc follow-up; không bịa ETA |
| **READY_FOR_REVIEW** | Có kết quả và bằng chứng, cần chuyên trách xác nhận | Reviewer kiểm tra nguồn, scope, giả định và kết luận |
| **CLOSED_VERIFIED** | Câu hỏi có câu trả lời đủ theo tiêu chí đóng và nguồn | Ghi resolution, Evidence IDs, người xác nhận, thời gian |
| **CLOSED_ACCEPTED_LIMITATION** | Không thể/không nên điều tra tiếp và rủi ro còn lại được người có thẩm quyền chấp nhận | Ghi lý do, dữ liệu mất, tác động, người quyết định và biện pháp bù |
| **CLOSED_NOT_APPLICABLE** | Câu hỏi không còn phù hợp vì có căn cứ cụ thể | Ghi căn cứ và ai kiểm tra |

Không nên có nút “DONE” trống chỉ để đẹp dashboard. Nếu nguồn log đã mất, **không phải `CLOSED_VERIFIED`**; có thể là `CLOSED_ACCEPTED_LIMITATION` nếu rủi ro được cân nhắc đầy đủ và có owner có quyền chấp thuận. Một câu hỏi đã đóng có thể **mở lại** khi xuất hiện bằng chứng mới, với lịch sử chỉnh sửa rõ ràng.

### 9.2. Chu trình hoạt động

~~~mermaid
flowchart TD
    A["Ghi câu hỏi và lý do ảnh hưởng"] --> B["Gán owner, priority, evidence needed, review time"]
    B --> C{"Có rủi ro ảnh hưởng phục hồi ngay?"}
    C -- "Có" --> D["IC xử lý như P0, không chuyển bừa sang hậu kiểm"]
    C -- "Không" --> E["Chuyển owner hậu kiểm hoặc monitoring"]
    D --> F["Thu thập/đối chiếu bằng chứng an toàn"]
    E --> F
    F --> G{"Đủ chứng cứ theo closure criteria?"}
    G -- "Có" --> H["Reviewer xác minh, CLOSED_VERIFIED"]
    G -- "Chưa: còn cách làm" --> I["BLOCKED / IN_PROGRESS; review lại"]
    I --> F
    G -- "Không thể hoặc không đáng theo đuổi" --> J["Đánh giá rủi ro và mức bất định"]
    J --> K{"Người có thẩm quyền chấp nhận?"}
    K -- "Có" --> L["CLOSED_ACCEPTED_LIMITATION có lý do và biện pháp bù"]
    K -- "Không" --> I
    H --> M["Cập nhật incident/postmortem/action item"]
    L --> M
~~~

Mục `IN_PROGRESS` cần có tiến triển thực: nguồn được kiểm tra, query, kết quả hoặc blocker. Việc di chuyển ticket sang cột “đang làm” không tự chứng minh đã có bằng chứng.

### 9.3. Một unknown có thể sinh nhiều loại hành động

| Kết quả điều tra | Chuyển thành công việc nào? | Ví dụ |
| --- | --- | --- |
| Cần **trả lời một lần** | Investigation task | Đối soát 500 transaction trong scope incident |
| Cần **khắc phục hậu quả** | Remediation task | Hoàn trả/điều chỉnh giao dịch sai theo quy trình nghiệp vụ |
| Cần **sửa hệ thống lâu dài** | Corrective/preventive action | Thêm idempotency guard và test retry failure |
| Thiếu telemetry | Observability improvement | Gắn version/flag cohort vào request metric/trace |
| Quy trình ứng phó thiếu bước | Runbook/drill action | Thêm bước snapshot before restart và diễn tập rollback |
| Rủi ro còn chấp nhận | Risk acceptance/monitoring record | Giữ giám sát ở một cohort tới kỳ đánh giá tiếp |

Không dùng một ticket “Điều tra root cause” để che khuất các hành động cụ thể. Một unknown U01 có thể đã đóng ở mức **phạm vi tác động được xác minh**, trong khi action item “bổ sung idempotency test” vẫn OPEN tới khi triển khai và kiểm thử. Hai việc có tiêu chí đóng khác nhau.

### 9.4. Tiêu chí đóng phải kiểm chứng được

Câu hỏi:

> “Có giao dịch thanh toán bị trùng không?”

Không nên có closure criteria kiểu “team thấy ổn”. Một tiêu chí rõ hơn:

> “Payments SME đã đối chiếu tập giao dịch thuộc cohort/timestamp ảnh hưởng bằng transaction ID và idempotency key với ledger chính, đối chiếu trạng thái settlement/void/refund theo quy trình, ghi số lượng được kiểm tra, sai lệch, các trường hợp chưa kết luận và mã evidence; người có thẩm quyền chấp nhận rủi ro còn lại.”

Nếu chưa có cách đối chiếu toàn bộ tập nhưng có một mẫu đủ phục vụ quyết định, cần ghi độ bao phủ và lý do. Không tự đổi “kiểm tra 10 mẫu” thành “không có giao dịch trùng trong toàn incident”.

## 10. Tổ chức buổi rà soát ngay sau recovery

Sau khi impact đã giảm và IC xác nhận điều kiện phù hợp, nhóm nên dành một vòng rà soát ngắn để **khóa lại những điều đang biết và chưa biết** trước khi giải tán war room. Đây không phải postmortem hoàn chỉnh, mà là **bước chuyển giao giữa ứng phó và học hỏi**.

### 10.1. Họp/đồng bộ ngắn cần trả lời gì?

1. **Đã phục hồi theo tiêu chí nào?** SLI, synthetic, business validation, backlog và phạm vi.
2. **Các P0 còn mở?** Có dữ liệu khách hàng, bảo mật hoặc nhánh traffic nào có rủi ro tức thời?
3. **Câu hỏi nào cần nguồn sắp hết TTL?** Ai có quyền lấy và nơi lưu đúng policy?
4. **Những giả thuyết nào đã thử và kết quả ra sao?** Ghi cả phản bác, thao tác không hiệu quả.
5. **Ai nhận trách nhiệm mỗi unknown?** Ghi một accountable owner, collaborator và reviewer khi cần.
6. **Cần thông báo gì về bất định?** Mốc tác động, số người dùng, mức chắc chắn root cause.
7. **Khi nào rà soát lại?** Theo severity/nguồn/nhóm, không hứa ETA vô căn cứ.
8. **Hồ sơ chuẩn là gì?** Incident document, unknown register, action tracker và bản postmortem.

### 10.2. Mẫu handoff sau recovery

~~~markdown
## Recovery-to-follow-up handoff — INC-20261014-093

Recovery confirmed by IC at: <UTC and decision ID>
Scope verified: <service, route, region, traffic cohort>
Evidence: <SLI, synthetic, business checks, backlog, absolute windows>
Remaining active risks: <P0 items or explicit "none identified within checked scope">

### Open unknowns
| U ID | Question | Priority | Evidence needed | Owner | Review at UTC |
| --- | --- | --- | --- | --- | --- |
| U01 | ... | P0 | ... | ... | ... |
| U02 | ... | P1 | ... | ... | ... |
| U03 | ... | P2 | ... | ... | ... |

### Preservation risks
- Logs/traces/events expiring: ...
- Safe export/snapshot approved by: ...
- Restricted evidence and access: ...
- Known missing evidence: ...

### Postmortem and communications
- Root cause status: CONFIRMED / WORKING_HYPOTHESIS / UNKNOWN
- Customer impact statement approved: ...
- Next stakeholder update: ...
- Postmortem owner, review milestone, action tracker: ...
- Next on-call or business owner acceptance: ...
~~~

Mẫu trên không cần chứa PII/secret. Nếu một U ID liên quan dữ liệu nhạy cảm, tài liệu chung chỉ mô tả **loại rủi ro và Evidence ID hạn chế**, không chép raw account/transaction list.

### 10.3. “Không có owner” là một blocker thực sự

Ví dụ, sự cố kéo dài qua ca đêm; Scribe ghi “cần đối soát queue” nhưng chưa giao ai, người trực mới không biết có thể query nguồn nào. Khi đó U01 phải ở trạng thái `BLOCKED: OWNER_NOT_ASSIGNED` và được IC hoặc nhóm chịu trách nhiệm điều phối xử lý ngay, không coi là một mẩu ghi chú nhỏ.

Nếu owner nghỉ phép hoặc chuyển ca, không chỉ nhắc tên người cũ trong bảng. Cần **bàn giao rõ** người mới đã chấp nhận, quyền truy cập còn hợp lệ, phạm vi công việc và điểm kiểm tra tiếp theo. Đội không nên dùng account cá nhân của người cũ để mở dữ liệu.

## 11. Phân vai giữa đội ứng phó, hậu kiểm và bên liên quan

| Vai trò | Việc họ chịu trách nhiệm với unknowns |
| --- | --- |
| **Incident Commander** | Ưu tiên P0, quyết định rủi ro nào ảnh hưởng recovery/closure, phân giao owner và xác nhận handoff theo thẩm quyền |
| **Scribe** | Ghi U IDs, nguồn, timestamp UTC, trạng thái, liên kết với E/D/A/H, lịch sử đính chính; không tự kết luận chuyên môn |
| **Technical Lead** | Chuyển câu hỏi kỹ thuật thành giả thuyết có dự đoán, phép kiểm chứng, nguồn và điều kiện an toàn |
| **On-call SRE/Observability Owner** | Truy xuất log/metric/trace, kiểm tra nguồn/clock/sampling, cảnh báo TTL và khoảng trống telemetry |
| **Service/Deployment Owner** | Đối chiếu commit/build/artifact/runtime/config/flag, xác định thay đổi có hiệu lực |
| **Business/Data/Payments SME** | Đối soát số giao dịch, dữ liệu, tác động người dùng và tình trạng tồn đọng |
| **Verification Owner** | Xác nhận SLI/synthetic và các điều kiện recovery chưa rõ; không đồng nhất “job xanh” với “dịch vụ xanh” |
| **Communications Lead** | Viết cập nhật phù hợp người nhận, phân biệt điều biết và điều chưa xác nhận, giữ lịch sử nội dung đã phát |
| **Security/Privacy Owner khi có liên quan** | Xử lý unknown về truy cập/dữ liệu nhạy cảm theo kênh chuyên trách, không phát tán raw evidence |
| **Postmortem Owner** | Tổng hợp các U ID còn mở, phân tích điều kiện góp phần, quyết định nơi theo dõi action items dài hạn |
| **Action Owner/Reviewer** | Hoàn thành việc bổ sung evidence, nhận review, cập nhật kết quả và cảnh báo khi không thể đạt closure criteria |

Một người có thể kiêm nhiều vai trò, nhưng mỗi unknown phải có **một đầu mối chịu trách nhiệm**. Nếu một câu hỏi phụ thuộc provider ngoài tổ chức, owner nội bộ vẫn chịu trách nhiệm theo dõi yêu cầu, đánh giá câu trả lời và báo giới hạn; không chuyển toàn bộ trách nhiệm sang một đối tác chưa nhận việc.

### 11.1. Khi ownership chuyển từ IC sang postmortem

Trong phase active, IC là người chốt ưu tiên và người thực hiện cần phản hồi theo cadence incident. Khi incident đã đóng theo quy trình, Postmortem Owner hoặc Service Owner thường quản lý backlog điều tra, nhưng IC vẫn cần bảo đảm **handoff rõ**. Không chờ tới buổi postmortem mới hỏi “ai đang giữ log?” nếu retention có thể hết trước buổi đó.

Unknown U05 về chính sách data retention có thể cần Records Owner, trong khi U06 về root cause nằm ở Technical Lead. Nên tránh một người nhận toàn bộ câu hỏi chỉ vì họ là Scribe.

## 12. Truyền thông điều đã biết, chưa biết và mốc cập nhật

Truyền thông trong incident không chỉ có “đang xử lý” và “đã xong”. Khi xác nhận recovery, stakeholder thường muốn biết: **phạm vi tác động, có hậu quả tồn đọng không, nguyên nhân đã rõ chưa và sẽ nhận cập nhật tiếp lúc nào**. Một câu trả lời tốt thừa nhận bất định nhưng không biến nó thành lời xin lỗi mơ hồ.

### 12.1. Ngôn ngữ theo cấp độ bằng chứng

| Khả năng xác nhận | Cách diễn đạt nên dùng | Cách diễn đạt cần tránh |
| --- | --- | --- |
| Đã đo được một SLI trong scope | “Tỷ lệ lỗi checkout ở prod/sg đã xuống dưới ngưỡng trong cửa sổ theo dõi E17” | “Tất cả người dùng trên toàn cầu đã bình thường” |
| Đã chạy synthetic một hành trình | “Synthetic checkout được kiểm tra thành công ở cohort A” | “Mọi giao dịch và mọi tài khoản đã an toàn” |
| Chưa xác định impact start | “Dấu hiệu đầu tiên trong telemetry thuộc cửa sổ 10:04–10:05 UTC; mốc chính xác đang được rà soát” | “Sự cố bắt đầu chính xác 10:04:00.000 UTC” |
| Chưa kết luận root cause | “Chúng tôi đang kiểm tra các yếu tố góp phần, chưa có kết luận cuối” | “Chắc chắn do deploy mới” |
| Còn đối soát giao dịch | “Dịch vụ đang xử lý được giao dịch; đối soát các yêu cầu trong cửa sổ ảnh hưởng đang tiếp tục” | “Không có dữ liệu bị ảnh hưởng” khi chưa kiểm tra |
| Nguồn bị mất | “Một phần log từ node đã thay không còn, đội đang dùng telemetry tập trung và kiểm thử bổ sung” | “Không có dấu vết vì hệ thống không lỗi” |
| Có phụ thuộc bên ngoài | “Đang chờ xác minh từ nhà cung cấp; cập nhật tiến độ tại mốc…” | “Sẽ có kết quả chính xác sau 15 phút” khi không có cơ sở |

### 12.2. Cập nhật nội bộ mẫu sau khi lỗi giảm

> “10:42 UTC — Error rate và synthetic checkout tại vùng sg đã đạt tiêu chí theo dõi sơ bộ sau khi chuyển traffic về đường thanh toán cũ. IC duy trì trạng thái `MONITORING` trong lúc Payments SME đối soát các giao dịch retry, SRE kiểm tra phiên bản thực tế và nguồn log có retention ngắn. Chưa có kết luận cuối về nguyên nhân gốc. Unknowns U01 (toàn vẹn giao dịch) và U03 (log thiếu) có owner và thời điểm rà soát; các kết quả xác minh sẽ được bổ sung vào tài liệu incident.”

Mẫu này nói **điều đã đạt**, **việc chưa hoàn tất** và **ai làm tiếp**. Không cần công khai mã tài khoản hoặc raw log để stakeholder hiểu tình hình.

### 12.3. Bản cập nhật bên ngoài sau xác nhận khôi phục

> “Dịch vụ thanh toán đã hoạt động trở lại trong phạm vi được giám sát và chúng tôi tiếp tục theo dõi độ ổn định. Chúng tôi đang rà soát các giao dịch phát sinh trong khoảng thời gian bị ảnh hưởng để xác định liệu có trường hợp nào cần xử lý bổ sung. Chúng tôi sẽ cung cấp thông tin tiếp theo qua kênh trạng thái chính thức khi có kết quả được xác minh.”

Thông báo cụ thể cần điều chỉnh theo phạm vi tác động, policy và phê duyệt thực tế. **Không nói “không có giao dịch sai” khi vẫn đang đối soát**. Nếu có tác động cần thông báo riêng tới khách hàng hoặc yêu cầu pháp lý, Communications Lead và đơn vị có thẩm quyền phải xử lý qua quy trình phù hợp.

### 12.4. Mốc cập nhật khác ETA kết luận

Một câu hỏi có thể chưa có ước lượng thời gian hoàn tất đáng tin, nhất là khi phụ thuộc bên ngoài hoặc mất log. Có thể cam kết **thời điểm đội sẽ báo tiến độ tiếp**, không cam kết kết luận khi thiếu cơ sở:

- Hợp lý: “Chúng tôi rà soát lại U04 vào 15:00 UTC và sẽ cập nhật kết quả/tình trạng.”
- Không đủ căn cứ: “Chắc chắn xác định root cause lúc 15:00 UTC.”

Trong báo cáo, nếu một U ID chưa có tiến triển, hãy nói blocker và bước tiếp theo; không bỏ trống vì “không có gì mới”.

## 13. Tình huống xuyên suốt: checkout phục hồi nhưng còn nhiều khoảng trống

Tình huống sau là **giả định để học**, không mô tả hệ thống thật. Ngày 14/10/2026, `checkout-api` vùng Singapore xảy ra HTTP 5xx tăng. Incident ID `INC-20261014-093`. Một feature flag được bật gần thời điểm ảnh hưởng, rollout ứng dụng hoàn tất và một node tự thay trong lúc đội khắc phục.

### 13.1. Các mốc và dữ kiện đã kiểm tra

| UTC ngày 14/10/2026 | Sự kiện | Mã | Mức độ chắc chắn |
| --- | --- | --- | --- |
| 09:54 | CD job deploy checkout v2.7.1 báo hoàn tất | E01 | Job complete, **không** mặc định 100% traffic nhận code |
| 10:01 | Audit ghi rule `new-payment-routing` được publish | E02 | Publish time, cần kiểm tra actual variant |
| 10:04–10:05 | 5xx tăng tại `POST /checkout` vùng sg | E03 | Quan sát trong metric bucket, impact start chính xác chưa biết |
| 10:07 | Alert fired; on-call nhận | E04 | Mốc phát hiện theo monitoring |
| 10:09 | IC khai báo SEV-2 tạm, phân công Scribe, Technical Lead | D01 | Đã tổ chức điều phối |
| 10:12 | SRE xác minh phần lớn traffic dùng v2.7.1 | E05 | Scope đã đo; vài instance còn chưa đối chiếu |
| 10:16 | Trace mẫu nhóm flag-on có timeout ở payment dependency | E06 | Quan sát có sampling, chưa phải root cause |
| 10:18 | Platform báo node cũ đã được thay, previous container log không còn | E07 | Có khoảng trống trạng thái local |
| 10:20 | IC phê duyệt tắt flag có điều kiện sau khi Payments SME kiểm tra rủi ro giao dịch đang xử lý | D02 | Quyết định giảm tác động; chưa kết luận nguyên nhân |
| 10:22 | Audit và telemetry xác nhận nhánh mới đã tắt trong scope được kiểm tra | E08 | Effective variant trong vùng/cửa sổ quan sát |
| 10:35 | SLI 5xx/latency đạt tiêu chí runbook mô phỏng trong cửa sổ theo dõi | E09 | Chỉ số dịch vụ phục hồi trong phạm vi đã đo |
| 10:40 | Synthetic checkout và health của dependency đạt | E10 | Luồng kiểm thử đã thành công |
| 10:50 | Backlog retries giảm và ledger reconciliation bắt đầu | E11 | Chưa có kết quả toàn vẹn giao dịch đầy đủ |
| 11:00 | IC chuyển sang monitoring, yêu cầu rà soát P0 | D03 | Không đồng nhất monitoring với resolved |
| 11:20 | Payments SME xác nhận không phát hiện double settlement trong tập đã đối soát; 4 giao dịch pending có owner và cơ chế kiểm soát rủi ro được duyệt. IC quyết định resolved theo runbook giả định | E12, D04 | Còn follow-up nghiệp vụ và root cause; quyết định resolved chỉ hợp lệ nếu tiêu chí recovery và thẩm quyền cho phép |

Trong ví dụ, các tiêu chí và khoảng thời gian là **giả định**, không phải quy tắc chung cho mọi dịch vụ thanh toán.

### 13.2. Unknown register tại 10:40 UTC

| ID | Câu hỏi | Trạng thái tại 10:40 | Ưu tiên | Owner và bước tiếp theo |
| --- | --- | --- | --- | --- |
| **U01** | Có giao dịch nào trùng/không nhất quán trong cửa sổ lỗi? | UNKNOWN; E11 chưa có kết quả đối soát | P0 | Payments SME kiểm tra ledger/queue, làm rõ trước chốt resolved |
| **U02** | Lỗi bắt đầu chính xác khi nào và ảnh hưởng bao nhiêu khách? | PARTIALLY_VERIFIED; chỉ có bucket và request count | P1 | Data Analyst + SRE dùng metrics và cohort analysis |
| **U03** | Request lỗi đầu tiên có chạy v2.7.1 và flag-on không? | PARTIALLY_VERIFIED; E05/E06 chỉ đại diện một phần | P1 | Deployment Owner + Technical Lead so version/variant theo request |
| **U04** | Vì sao tắt flag làm 5xx giảm? | HYPOTHESIS; E06/E08/E09 hỗ trợ nhưng chưa xác nhận cơ chế | P2 | Technical Lead kiểm tra timeout/retry, so dependency state |
| **U05** | Log container trước khi node thay có còn nguồn hợp lệ nào? | NOT_COLLECTED; E07 ghi local log mất | P1 | Platform SRE kiểm tra collector/central logs, giới hạn retention |
| **U06** | Tại sao canary không phát hiện tín hiệu? | UNKNOWN | P2 | Reliability Lead review threshold/sampling/traffic |
| **U07** | Có credential/PII nào trong bản trace export để war room không? | UNVERIFIED_REPORT | P0 nếu có dấu hiệu chia sẻ sai | Security/Privacy Owner rà soát link/ACL, không phát raw vào chat |

Những ID này độc lập. Không nên “đóng hết” chỉ vì E09 cho thấy error rate giảm. Câu hỏi U04 về root cause có thể chuyển hậu kiểm; U01 về dữ liệu giao dịch có thể ảnh hưởng trực tiếp tới chấp nhận recovery. U07 nếu có dấu hiệu lộ dữ liệu là một luồng rủi ro riêng cần escalation chuyên trách.

### 13.3. Cập nhật sau 11:20 UTC

Giả sử nhóm nhận được những kết quả **giả định** sau:

- **U01:** Payments SME đối soát 4.200 payment attempts trong cửa sổ đã xác định; có 32 retry attempts tương ứng 18 transaction IDs, nhưng **không tìm thấy double settlement** trong tập đã đối soát theo quy tắc R-01. Có 4 giao dịch đang ở trạng thái pending cần theo dõi; việc xử lý pending được giao ticket riêng có owner và tiêu chí hoàn thành.
- **U02:** Data Analyst ước tính cohort bị ảnh hưởng từ metric và transaction store; do user-ID telemetry thiếu một phần, chỉ báo **khoảng ước tính**, không kết luận số khách chính xác.
- **U03:** Application log theo version/flag chỉ bao phủ một phần request, không tái tạo được first-serving chính xác; ghi kết luận hạn chế, cần cải tiến instrumentation.
- **U04:** Root cause chưa được xác nhận; dependency có timeout nhưng chưa xác định vì sao nhánh flag-on bị ảnh hưởng. Chuyển postmortem với H02/H03 cạnh tranh.
- **U05:** Central log backend còn dữ liệu chung và một số pod logs, nhưng không có previous container log trước khi node bị thay; ghi gap và tác động lên kết luận.
- **U06:** Canaries dùng traffic quá ít cho tuyến payment đang gặp vấn đề; đây là **giả thuyết cần xác minh** bằng cấu hình và số request, không kết luận ngay.
- **U07:** Nếu Security xác nhận không có share sai trong đúng phạm vi audit đã xem, đóng bằng kết quả có scope; nếu chưa có dữ liệu đủ, giữ OPEN và owner/next review.

Ở U01, không được diễn đạt “không có giao dịch nào bị ảnh hưởng” vì còn 4 pending và các giả định của phép đối soát. Chuyển action xử lý pending sang hệ ticket có owner; U01 chỉ được đóng khi tiêu chí của chính câu hỏi được đáp ứng hoặc rủi ro còn lại được chấp nhận có thẩm quyền.

### 13.4. Một record chưa đóng dù đã có bằng chứng

~~~yaml
incident_id: INC-20261014-093
unknown_id: U01
question: "Co giao dich nao bi xu ly trung hoac khong nhat quan?"
workflow_status: IN_PROGRESS
knowledge_status: PARTIALLY_VERIFIED
resolution:
  verified_scope: "Payment attempts trong prod/sg, cua so 10:04-10:24Z"
  method: "Doi soat idempotency key, ledger va settlement theo quy tac R-01"
  checked_attempts: 4200
  retry_attempts: 32
  retry_transaction_ids: 18
  double_settlements_found_in_checked_scope: 0
  pending_transactions: 4
  residual_action: "PAYMENTS-TICKET-EXAMPLE-4"
  limitations:
    - "Khong suy ket qua nay sang cac region/period khac"
    - "Pending transactions van co owner va se duoc doi soat tiep"
evidence_ids: [E12, E13]
reviewed_by_role: Payments SME
reviewed_at_utc: "2026-10-14T11:18:00Z"
recorded_at_utc: "2026-10-14T11:20:00Z"
~~~

Bản trên **cố ý không kết luận mọi thứ tuyệt đối**: phép đối soát xác nhận một kết quả hẹp trong tập được kiểm tra nhưng còn 4 giao dịch pending. Vì câu hỏi U01 ban đầu bao gồm cả tính nhất quán, U01 tiếp tục ở trạng thái `IN_PROGRESS / PARTIALLY_VERIFIED` tới khi tiêu chí đóng được đáp ứng hoặc rủi ro còn lại được chấp nhận bởi người có thẩm quyền. Có thể tách U01a về double settlement và U01b về các giao dịch pending, nhưng phải giữ liên kết, lịch sử và owner; **không thu hẹp câu hỏi sau khi xem kết quả chỉ để đánh dấu hoàn tất**. Quyết định incident đã resolved là một quyết định về mức độ phục hồi dịch vụ, không tự động đóng công việc đối soát còn mở.

### 13.5. Cách viết phần kết luận hiện tại cho postmortem

> “Biện pháp tắt `new-payment-routing` trùng với thời điểm error rate giảm trong vùng được giám sát, và telemetry cho thấy nhóm flag-on có timeout cao hơn ở một số request. Đây là những quan sát hỗ trợ giả thuyết nhánh routing mới có liên quan, nhưng bằng chứng hiện có chưa đủ khẳng định nguyên nhân gốc duy nhất. Chúng tôi tiếp tục kiểm tra dependency timeout/retry và guardrail rollout; dữ kiện local của node bị thay không thể tái tạo đầy đủ. Đối soát giao dịch được xử lý trong quy trình nghiệp vụ với owner riêng cho các trường hợp còn pending.”

Cách viết này không đổ lỗi cho cá nhân đã bật flag. Nó mô tả **tác động, dữ kiện, giới hạn, hành động an toàn và hướng cải tiến**.

## 14. Khi dữ liệu không còn hoặc kết luận cuối vẫn bất định

Đôi khi một unknown không thể được giải quyết hoàn toàn: log đã bị rotate, trace sampled không bắt đúng request, đồng hồ nguồn bị lệch mà không có lịch sử sync, provider không lưu event chi tiết, hoặc tái hiện lỗi trên production quá rủi ro.

### 14.1. Điều nên ghi thay cho “không điều tra được”

Một mục `CLOSED_ACCEPTED_LIMITATION` cần có:

1. **Điều chưa biết:** câu hỏi hẹp, ảnh hưởng tới kết luận nào.
2. **Những nguồn đã kiểm tra:** Evidence IDs, query/time range, công cụ và kết quả âm tính nếu có.
3. **Vì sao không thể tiếp tục:** dữ liệu đã hết TTL, không có permission hợp lệ, rủi ro tái tạo không được chấp nhận hoặc chi phí quá lớn so với giá trị.
4. **Rủi ro còn lại:** khả năng tái diễn, hậu quả nếu giả thuyết sai, phạm vi người dùng.
5. **Biện pháp bù:** monitoring bổ sung, guardrail, hạn chế rollout, runbook, cảnh báo hoặc test ở môi trường an toàn.
6. **Người có quyền chấp nhận:** tên vai trò và decision ref, thời điểm UTC.
7. **Điều kiện mở lại:** có bằng chứng mới, sự cố tái diễn hoặc rủi ro tăng.
8. **Lịch đánh giá lại** nếu cần.

Không xóa unknown khỏi lịch sử. Một khoảng trống được ghi tốt có thể quan trọng hơn một root cause thiếu chứng cứ; nó cho biết **đội cần instrument gì cho lần tiếp theo**.

### 14.2. Không dùng “probable root cause” như danh hiệu đóng việc

Khi nhiều giả thuyết đều còn khả dĩ, có thể ghi:

| Giả thuyết | Ủng hộ | Phản bác/thiếu | Tình trạng |
| --- | --- | --- | --- |
| H01: Code v2.7.1 gây timeout | Lỗi tăng sau rollout, một số trace từ version mới | Chưa phân nhóm đầy đủ, có thay đổi flag đồng thời | Chưa kết luận |
| H02: Rule flag bật đường thanh toán mới không chịu được timeout | Lỗi tập trung hơn ở flag-on; giảm sau disable | Cohort khác nhau; dependency cũng biến động | Đang kiểm tra |
| H03: Dependency bên ngoài suy giảm độc lập với release | Traces có dependency timeout | Chưa xem caller không đổi code; provider report chưa có | Chờ bằng chứng |
| H04: Node pressure gây lỗi chung | Node replacement xảy ra cùng cửa sổ | Lỗi chỉ trên một số request, log node cũ mất | Không đủ bằng chứng hiện có |

Postmortem có thể nêu mức tin cậy định tính và điều kiện góp phần, nhưng **không suy xác suất phần trăm** nếu không có mô hình và dữ liệu tương ứng. Mục tiêu là khả năng cải tiến quyết định/thiết kế, không phải gán một nhãn root cause đẹp mắt.

### 14.3. Bảo toàn an toàn và dữ liệu nhạy cảm

Nếu unknown hỏi “Có tài khoản nào bị trùng giao dịch?”, raw ledger hoặc trace có thể chứa dữ liệu khách hàng. Chỉ chia sẻ mã record, số tổng hợp và kết luận theo scope trong incident document. Raw list ở nguồn phân quyền theo policy; không copy sang war room công khai. Unknown về credential exposure cần security workflow riêng; không đặt raw secret trong phần câu hỏi.

Không kéo dài retention trái chính sách chỉ vì một unknown chưa đóng. Nếu cần giữ chứng cứ cho investigation, nhờ Records/Security/Data Owner phê duyệt scope, mục đích, kho và thời hạn; nếu không được, ghi giới hạn và sử dụng nguồn hợp lệ còn lại.

## 15. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| “Incident đã xanh nên không cần theo dõi unknowns” | Mất việc đối soát, khó học từ sự cố | Recovery-to-follow-up handoff, owner và review times |
| Ghi “TBD root cause” không có câu hỏi cụ thể | Không ai biết cần kiểm tra nguồn nào | Viết giả thuyết, dự đoán, evidence needed và reviewer |
| Biến giả thuyết thành fact | Rollback sai, thông báo sai hoặc postmortem thiên lệch | Gắn nhãn HYPOTHESIS, nguồn ủng hộ/phản bác |
| Xóa unknown khi log hết hạn | Che giấu thiếu chứng cứ và không cải tiến telemetry | UNRECOVERABLE_GAP + tác động và action item |
| Đánh dấu DONE vì đã tạo ticket | Ticket chưa được xử lý; câu hỏi chưa có câu trả lời | Theo dõi ticket, owner, closure criteria và evidence |
| Gán một owner cho cả hàng chục câu hỏi khác ngành | Nghẽn xử lý, bỏ sót rủi ro | Phân công theo service/business/security và một accountable owner/mục |
| Không có mốc rà soát | Việc bị quên sau chuyển ca | Review_at UTC và escalation khi quá hạn |
| Hứa ETA kết luận không có căn cứ | Truyền thông kém tin cậy | Hẹn cập nhật tiến độ, ghi dependency/blocker |
| Đóng incident khi chưa kiểm tra business flow | Có thể còn tác động người dùng hoặc dữ liệu sai | Recovery acceptance criteria và P0 unknown review |
| Ngược lại, chờ root cause hoàn hảo mới giảm thiểu | Kéo dài gián đoạn | Cứu dịch vụ an toàn, giữ giả thuyết cho hậu kiểm |
| Chỉ xem 5xx sau failover nhưng không xem traffic | Báo recovery sai khi nguồn không còn request | RPS, target region, synthetic, backlog |
| Nói “120 users lỗi” từ 120 requests | Đánh giá sai tác động và thông báo | Loại trùng/idempotency và ghi scope |
| Dùng timestamp trong metric bucket như một giây chính xác | Dựng sai timeline/MTTR | Ghi interval và clock/instrumentation limits |
| Chỉ lưu bằng chứng ủng hộ lời giải đầu tiên | Confirmation bias | Ghi negative evidence và giả thuyết cạnh tranh |
| Quên TTL của trace/log | Dữ liệu cần thiết bị xóa trước hậu kiểm | Preservation priority, approved snapshot/retention |
| Dump toàn bộ raw log để tránh hết TTL | Lộ PII, tăng rủi ro và chi phí | Export tối thiểu, ACL, policy/approval |
| Thử replay giao dịch thật để xác minh root cause | Có thể tạo tác động production mới | Kiểm thử an toàn, sandbox và phê duyệt cần thiết |
| Bàn giao miệng, không gắn U ID | Người nhận ca phải hỏi lại và lặp điều tra | Register tập trung, linked evidence, acceptance |
| Không tách action item ngăn tái diễn với task điều tra | Hoàn thành một thứ bị hiểu nhầm hoàn thành tất cả | Task types và tiêu chí đóng riêng |
| “Không thể xác định” không ghi lý do | Đội không biết có nên điều tra lại | Sources checked, constraints, risk acceptance và reopen condition |
| Phát thông báo “không có dữ liệu bị ảnh hưởng” quá sớm | Sai sự thật, mất niềm tin | Nêu trạng thái đối soát và giới hạn đã xác minh |

## 16. Bài tập thực hành: lập danh sách phần chưa biết sau khôi phục

### 16.1. Tình huống

Bạn là Scribe trong một incident đăng nhập tại vùng Singapore. Các dữ kiện sau là **giả định**:

~~~text
09:00 UTC | Git/CI: auth-api image v3.4.1 được build.
09:04 UTC | CD: rollout job báo thành công ở prod/sg.
09:06 UTC | Feature service: bật new-auth-flow cho cohort 30%.
09:08-09:09 UTC | Monitoring: 5xx /login tăng trong bucket một phút.
09:10 UTC | Alert fired, on-call được gọi.
09:12 UTC | IC khai báo incident SEV-2, giao Auth TL điều tra.
09:15 UTC | Trace mẫu flag-on: timeout ở identity dependency.
09:18 UTC | Pod lỗi bị platform thay; previous container log không còn.
09:20 UTC | IC cho phép tắt flag theo runbook sau kiểm tra session fallback.
09:22 UTC | Flag audit báo publish OFF; actual evaluation chưa kiểm tra.
09:30 UTC | 5xx tổng quan giảm, nhưng RPS cũng giảm 40%.
09:35 UTC | Synthetic login thành công 3 lần từ điểm kiểm thử sg.
09:40 UTC | IC chuyển MONITORING, chưa xác nhận RESOLVED.
09:45 UTC | Support báo có người dùng vẫn phải đăng nhập lại nhiều lần.
10:00 UTC | Auth SME đề xuất đóng incident vì "dashboard xanh".
~~~

### 16.2. Nhiệm vụ

1. Tạo ít nhất **sáu Unknown IDs** và phân loại P0/P1/P2 theo tác động. Bao gồm flag effective, actual runtime image, số người dùng ảnh hưởng, session consistency, logs bị mất và nguyên nhân root.
2. Chọn những unknown nào **phải kiểm tra trước khi IC xác nhận resolved** theo tiêu chí an toàn/session của hệ đăng nhập. Phân biệt chúng với câu hỏi nghiên cứu trong postmortem.
3. Viết một bảng `Unknowns & Follow-ups Register` có question, current facts/E IDs, evidence needed, owner, review time và closure criteria.
4. Nêu ba phép kiểm tra an toàn cho triệu chứng **5xx giảm nhưng RPS cũng giảm**; tránh kết luận người dùng đã phục hồi chỉ từ tỷ lệ lỗi.
5. Soạn một cập nhật nội bộ năm câu, nêu rõ điều đã biết, điều chưa biết, hành động, owner và mốc cập nhật tiếp.
6. Giả sử log node cũ không thể khôi phục: viết một `UNRECOVERABLE_GAP` entry và action item cải tiến để lần sau không mất chứng cứ.
7. Chỉ ra những điểm có thể tạo **thiên lệch suy luận** khi các timestamp/canary cohorts chưa được đối chiếu.

### 16.3. Đáp án gợi ý: unknown register

| U ID | Câu hỏi | Priority | Bằng chứng cần | Owner và closure |
| --- | --- | --- | --- | --- |
| **U01** | Có phải actual flag evaluations tại prod/sg đã chuyển về OFF toàn bộ cohort mục tiêu? | P0 | Audit rule revision + telemetry actual variant ở các instances; error rate theo variant | Feature Owner; closure khi variant mục tiêu được xác nhận và fallback an toàn |
| **U02** | Có session nào bị mất nhất quán hoặc phải đăng nhập lại liên tục sau rollback flag? | P0 | Session/auth metrics, synthetic qua nhiều session, ticket cohort, data owner confirmation | Auth SME; closure theo session correctness criteria |
| **U03** | Tại sao 5xx giảm khi RPS giảm 40%? Có traffic bị rơi/chuyển hướng? | P0/P1 tùy scope | Ingress request count, client success, region split, conversion/login funnel | SRE/Verification Owner; closure khi biết traffic và user success |
| **U04** | Request lỗi đầu tiên chạy image/config/flag nào? | P1 | Runtime imageID, trace/version, deploy audit, cohort; historical clock uncertainty | Deployment Owner; closure theo mức bao phủ được ghi |
| **U05** | Bao nhiêu user/account bị ảnh hưởng thực sự? | P1 | Request IDs phân biệt user, business metrics, support data có quyền | Data Analyst; nêu phương pháp/độ bất định |
| **U06** | Có thể tái tạo previous container log của pod đã thay không? | P1 | Central log backend, collector health, pod UID, retention | Platform SRE; nếu không, gap và action |
| **U07** | Vì sao new-auth-flow gây nhiều timeout trong mẫu? | P2 | Trace, dependency latency, retry config, canary setup | Auth TL; postmortem |
| **U08** | Vì sao canary/alert không phát hiện trước khi 30% traffic nhận flag? | P2 | Rollout event, canary metric volume, rule threshold | Reliability Lead; improvement action |

Nếu E04/E05 chưa có nguồn kiểm chứng trong đề, người học cần **đặt Evidence IDs mới dự kiến** nhưng không viết như thể đã thu được dữ liệu thật. Tương tự, việc tính P0/P1 tùy rủi ro ứng dụng cần được nêu rõ.

### 16.4. Đáp án gợi ý: recovery acceptance

Dữ kiện “tỷ lệ 5xx giảm” cùng “RPS giảm 40%” chưa đủ kết luận. Verification Owner cần kiểm tra ít nhất:

- Tỷ lệ thành công **và số lượng request thực**, 4xx/5xx, login attempts và successful sessions.
- Traffic có chuyển region/route, bị rate limit, gateway drop hoặc người dùng ngừng thử lại?
- Synthetic login từ nhiều điều kiện phù hợp, không chỉ ba lần tại một điểm.
- Actual flag evaluation OFF trên các instance/cohort, không chỉ trạng thái publish.
- Session correctness, refresh token/reauth loop, support ticket trend và khả năng login end-to-end.
- Backlog/retry và dấu hiệu ảnh hưởng kéo dài sau thao tác.

Nếu còn nhóm người dùng bị reauthentication loop, IC không nên tự đóng incident chỉ vì lỗi 5xx đã giảm. Có thể cần tiếp tục monitoring/điều tra, thay đổi severity theo tác động hoặc xử lý một nhánh sự cố con theo quy trình. Quyết định này phải được **phê duyệt và ghi có căn cứ**.

### 16.5. Bản cập nhật nội bộ mẫu

> “09:45 UTC — 5xx tổng quan của auth-api ở prod/sg đã giảm sau khi publish flag OFF, nhưng RPS đồng thời giảm khoảng 40% nên chưa thể khẳng định mức độ khôi phục người dùng. Synthetic login thành công tại một điểm kiểm thử; Support vẫn có báo cáo reauthentication lặp lại đang được Auth SME kiểm chứng. Feature Owner đang xác nhận actual flag evaluations ở runtime, SRE kiểm tra traffic split và business success theo cohort. Pod cũ đã bị thay nên một phần local log không còn; Platform SRE rà soát log backend và ghi giới hạn chứng cứ. IC duy trì monitoring và rà soát U01–U03 tại mốc đã phân công trước khi quyết định trạng thái tiếp theo.”

Nội dung không suy từ `publish OFF` rằng flag đã hiệu lực ở 100% request; cũng không khẳng định root cause là rollout.

### 16.6. Mẫu gap khi log không còn

~~~yaml
incident_id: INC-EXERCISE-AUTH
unknown_id: U06
question: "Co tai tao duoc previous container logs cua pod da bi thay?"
knowledge_status: UNRECOVERABLE_GAP
workflow_status: READY_FOR_REVIEW
sources_checked:
  - "Centralized logs filter by old pod UID and absolute UTC window"
  - "Collector status/ingestion lag"
  - "Kubernetes pod/event history within accessible retention"
finding: "Local previous logs khong con, nguon tap trung chua day du"
limitations:
  - "Khong the xac minh exception path cua request cu trong pod nay"
  - "Khong suy tu viec thieu log rang request khong bi loi"
compensating_sources:
  - "Aggregated metrics and surviving distributed traces"
action_item:
  type: OBSERVABILITY_IMPROVEMENT
  description: "Kiem tra va cai thien log forwarding truoc pod replacement"
  owner_role: Platform SRE
  acceptance: "Drill cho thay log/event toi backend truoc termination trong scope test"
reviewer_role: Reliability Lead
next_review_at_utc: "2026-10-15T10:00:00Z"
~~~

Nếu các nguồn chưa được kiểm tra thật, **không** gắn `UNRECOVERABLE_GAP`; dùng `NOT_COLLECTED / IN_PROGRESS` cho tới khi owner xác minh không còn đường lấy hợp lệ.

### 16.7. Tiêu chí tự đánh giá

Bài làm đạt khi:

- Unknowns có câu hỏi hẹp, ý nghĩa với recovery, ưu tiên và owner.
- Chưa biết không bị đánh đồng với không xảy ra.
- Có mốc rà soát, nguồn, phép kiểm tra và closure criteria.
- Không để root cause chưa biết chặn mọi phục hồi an toàn, nhưng cũng không bỏ qua session correctness.
- Không báo “đã phục hồi 100%” dựa trên ba synthetic checks hoặc error rate giảm khi traffic giảm.
- Có bằng chứng khác nhau cho flag publish, actual evaluation và người dùng thành công.
- Ghi log gap trung thực, phân quyền/retention hợp lệ và action item cải tiến rõ.
- Nội dung truyền thông nêu mức chắc chắn đúng, không đổ lỗi cá nhân.

## 17. Runbook mẫu và checklist cuối bài

### 17.1. Mẫu runbook “Unknowns after recovery”

~~~markdown
## Unknowns and follow-ups — <INCIDENT_ID>

### A. Trạng thái phục hồi hiện tại
- Impact scope/severity và thời gian UTC đã xác minh:
- Decision giảm thiểu (D IDs), action hoàn tất (A IDs):
- SLI/synthetic/business/backlog verification evidence (E IDs):
- IC recovery decision, status và time:
- P0 risks còn lại và cách đang kiểm soát:

### B. Unknown register
| U ID | Question | Knowledge status | Priority | Owner | Evidence needed | Review |
| --- | --- | --- | --- | --- | --- | --- |
| U01 | ... | UNKNOWN | P0 | ... | ... | ... |
| U02 | ... | PARTIALLY_VERIFIED | P1 | ... | ... | ... |

### C. Gắn nguồn
- Observations đã xác minh, evidence IDs, query/time range:
- Hypotheses + predicted tests, bằng chứng phản bác:
- Conflicting evidence và clock/sampling limitations:
- Volatile/expiring evidence, retention owner, approved snapshot:
- Privacy/security restrictions và kho raw:

### D. Điều kiện đóng mỗi câu hỏi
- Closure criteria / reviewer:
- CLOSED_VERIFIED -> resolution, scope, evidence:
- CLOSED_ACCEPTED_LIMITATION -> rủi ro, authority, compensating controls:
- BLOCKED -> blocker, escalation, review_at:
- Reopen triggers nếu có dữ kiện mới:

### E. Handoff và hậu kiểm
- On-call successor đã chấp nhận các P0:
- Postmortem owner và ticket/action links:
- Customer-impact / data-reconciliation owner:
- Stakeholder update wording và thời điểm cập nhật:
- Action items cho telemetry, runbook và diễn tập:
~~~

### 17.2. Checklist khi chuẩn bị rời war room

- **Tác động:** Có thể mô tả phạm vi và trạng thái hiện tại mà không suy từ một dashboard?
- **Recovery:** IC đã ghi tiêu chí kiểm chứng, traffic count, synthetic, backlog và rủi ro còn lại?
- **Unknowns:** Các câu hỏi quan trọng có ID ổn định và câu chữ kiểm chứng được?
- **Trạng thái:** Phân biệt UNKNOWN, PARTIALLY_VERIFIED, HYPOTHESIS, CONFLICTING và UNRECOVERABLE_GAP?
- **Ưu tiên:** Các mục an toàn, dữ liệu, bảo mật và phục hồi còn ảnh hưởng hiện tại đã được phân công/P0?
- **Owner:** Mỗi mục có một người/vai trò chịu trách nhiệm, người nhận ca đã chấp nhận?
- **Bằng chứng:** Đã gắn E/D/A/H refs, nguồn, UTC, query và giới hạn sampling/clock/coverage?
- **TTL:** Có biết dữ liệu sắp hết retention, owner và quy trình lưu hợp lệ nếu cần?
- **Thao tác:** Những phép kiểm tra rủi ro production được đánh giá/chấp thuận, không replay bừa bãi?
- **Mốc rà soát:** Có next review cho blocker/phụ thuộc bên ngoài, không hứa ETA kết luận giả?
- **Đóng:** Có closure criteria/verification, hoặc rủi ro chấp nhận có thẩm quyền và reopen trigger?
- **Postmortem:** Có cả chứng cứ ủng hộ/phản bác, yếu tố hệ thống, không quy lỗi con người?
- **Truyền thông:** Bản cập nhật phản ánh đúng điều biết/chưa biết và không tiết lộ PII/secret?
- **Cải tiến:** Unknown do thiếu telemetry có chuyển thành action item đo được, có owner và tiêu chí nghiệm thu?

**Ghi nhớ:** Một incident có thể **được phục hồi an toàn trước khi nguyên nhân gốc được xác nhận**, nhưng không nên được “đóng về mặt kiến thức” bằng cách im lặng trước những điều chưa biết. Unknown register với câu hỏi rõ, nguồn, owner, ưu tiên, mốc rà soát và tiêu chí đóng cho phép đội ứng phó tiếp tục cứu dịch vụ, bảo vệ người dùng, giữ lời trong truyền thông, bàn giao có trách nhiệm và tiến hành postmortem không đổ lỗi. Khi chứng cứ không còn, ghi giới hạn trung thực và cải tiến khả năng quan sát/runbook cho lần sau — đó cũng là một kết quả học tập có giá trị của quản lý sự cố.

