# Xác định retention period

Một nền tảng học tập lưu bản ghi đăng ký, bài nộp, điểm thi, lịch sử hỗ trợ, nhật ký API và bản sao lưu. Nhóm sản phẩm nói: “Giữ tất cả trong năm năm cho tiện phân tích”; nhóm hạ tầng đáp: “S3 có lifecycle 90 ngày”; bộ phận học vụ lại cần giữ một số chứng từ phục vụ việc xác minh chứng chỉ theo nghĩa vụ thực tế. Ba câu trả lời này **không thể hoán đổi**. “Giữ trong năm năm” có thể quá lâu đối với file tạm, quá ngắn đối với chứng từ phải giữ lâu hơn theo quy định riêng, và hoàn toàn không xác định **năm năm tính từ sự kiện nào**.

**Retention period** là khoảng thời gian dữ liệu được lưu giữ cho **một mục đích và điều kiện xử lý xác định**, thường được mô tả bằng một **sự kiện khởi phát (trigger)**, **quy tắc thời hạn**, **sự kiện kết thúc/đánh giá lại** và **hành động sau khi hết thời hạn**. Một chính sách đúng phải trả lời được:

> **Dữ liệu nào, vì mục đích gì, được giữ từ mốc nào đến mốc nào, do quy định/căn cứ nào, tại những kho nào, quyền nào còn được dùng trong thời gian giữ, khi nào phải xóa/hủy/khử nhận dạng/hạn chế theo điều kiện, và bằng chứng thực hiện nằm ở đâu?**

Bài thuộc chương **Lưu trữ và thời hạn** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung gắn retention với vòng đời dữ liệu cá nhân: giảm thu thập, giới hạn mục đích, thông báo minh bạch, quyền chủ thể, Privacy by Design, chia sẻ với bên xử lý, xóa dữ liệu và đánh giá tác động quyền riêng tư. **Retention không phải một con số áp dụng cho mọi bảng** mà là quyết định quản trị có thể tính toán, thực thi, giải thích và kiểm thử.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *retention period*, *retention schedule*, *expiration*, *archival*, *deletion*, *sanitization*, *legal hold*, *backup retention* và *purge completion*.
2. Xác định các đầu vào: **mục đích, loại dữ liệu, điều kiện pháp lý, nghĩa vụ lưu giữ, mốc phát sinh, người chịu trách nhiệm và toàn bộ bản sao**.
3. Giải thích nguyên tắc giới hạn lưu giữ theo GDPR Điều 5(1)(e), việc công bố thời hạn hoặc tiêu chí theo Điều 13/14 và đối chiếu nghĩa vụ Việt Nam theo luật áp dụng.
4. Phân biệt thời hạn do **quy định bắt buộc**, thời gian thật sự cần cho mục đích, cam kết hợp đồng, yêu cầu quyền chủ thể và hạn vận hành kỹ thuật.
5. Tính được deadline theo **ngày tạo, ngày hoàn tất khóa, kết thúc hợp đồng, đóng ticket, hủy consent, cuối kỳ tài chính, kết thúc tranh chấp**, không nhầm các sự kiện.
6. Xây **retention matrix** theo *dataset × purpose × trigger × duration × store × action* và xử lý ngoại lệ có owner/expiry.
7. Thiết kế chính sách cho hồ sơ học viên, điểm/chứng chỉ, hỗ trợ, tài chính, sự kiện/log, analytics, AI, trẻ em, export, vendor và backup.
8. Ngăn dữ liệu đã hết hạn hoặc bị hạn chế xuất hiện lại qua **replay, backfill, restore, cache hoặc subprocessor**.
9. Áp dụng hệ thống chính sách có version, job có idempotency, trạng thái partial, kiểm toán tối thiểu và cơ chế báo cáo minh bạch.
10. Kiểm thử hành vi sai với mô hình dữ liệu giả, bảng chính sách YAML, ví dụ SQL/TypeScript và bài tập tình huống.

## 2. Khái niệm nền tảng: retention là một quy tắc theo vòng đời

| Thuật ngữ | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Retention period** | Khoảng thời gian giữ dữ liệu theo một mục đích/điều kiện | Không tự bằng “tất cả dữ liệu trong DB giữ N ngày” |
| **Retention schedule** | Danh mục quy tắc cho từng nhóm dữ liệu, trigger, hạn, owner, hành động | Không chỉ là bảng số năm không có nguồn |
| **Start/trigger event** | Sự kiện bắt đầu đếm thời gian | Không luôn là `created_at` |
| **Expiration/deadline** | Mốc xét kết thúc thời hạn cho scope liên quan | Không đồng nghĩa job xóa đã chạy xong |
| **Deletion/erasure** | Xóa dữ liệu theo phương pháp và phạm vi thích hợp | Không tự bao trùm mọi replica/backup |
| **Destruction/sanitization** | Xử lý môi trường lưu trữ theo mục tiêu không thể truy xuất phù hợp | Không phải lúc nào cũng là thao tác `DELETE` |
| **Anonymization/khử nhận dạng** | Xử lý giảm/loại khả năng nhận diện theo yêu cầu và rủi ro | Hash một ID thường chỉ là pseudonym |
| **Archival** | Chuyển sang kho lưu trữ khác có quyền/mục đích xác định | Không có quyền giữ vô thời hạn |
| **Restriction** | Giữ một phần nhưng hạn chế hoạt động xử lý theo điều kiện | Không giống xóa |
| **Legal hold** | Bảo toàn phần dữ liệu liên quan nghĩa vụ/tranh chấp theo căn cứ cụ thể | Không mở toàn bộ dữ liệu cho mọi mục đích |
| **Backup retention** | Thời gian giữ snapshot/replica phục hồi | Không tự là thời gian giữ bản dữ liệu nghiệp vụ |
| **Purge SLA** | Thời gian vận hành để xử lý dữ liệu sau khi đến hạn theo quy trình | Không thay thế deadline pháp lý hoặc quyền |
| **Deletion evidence** | Dấu vết cho thấy những đích đã xử lý | HTTP 200/queued không tự bằng completed |

**Retention period** trả lời “*được giữ đến khi nào, căn cứ gì*”; **purge process** trả lời “*hệ thống thực hiện như thế nào và khi nào xác minh xong*”. Cả hai phải được thiết kế, nhưng không được dùng SLA của job để tự hợp thức hóa việc lưu thêm.

## 3. Vì sao “giữ mọi thứ 5 năm” thường sai?

Ví dụ cùng một học viên có:

- Địa chỉ email để gửi lịch học;
- Điểm bài kiểm tra và chứng chỉ;
- Bản nháp bài làm và file tải lên;
- Ticket hỗ trợ đã đóng;
- Thẻ thanh toán qua processor;
- Log xác thực chứa địa chỉ IP;
- Lịch sử đồng ý và rút đồng ý tiếp thị;
- File CSV tạm tạo khi học viên tải bản sao;
- Feature AI dự báo nguy cơ nghỉ học;
- Bản sao trong vendor email và backup.

Những nhóm này có **mục đích, mức nhạy cảm, điều kiện và thời điểm kết thúc khác nhau**. Áp một hạn chung có thể dẫn đến:

1. Giữ dữ liệu không còn cần thiết hoặc không còn điều kiện xử lý.
2. Xóa nhầm chứng từ thực sự phải giữ theo luật/hợp đồng hợp lệ.
3. Không thực thi quyền xóa/hạn chế đúng mục đích.
4. Không biết khi nào bắt đầu đếm; người dùng hoạt động lại làm gia hạn sai mọi thứ.
5. Để log, cache, export hoặc vendor sống lâu hơn nguồn.
6. Coi backup có thời hạn dài là lý do cho mọi tác vụ tiếp tục dùng dữ liệu.
7. Không chứng minh được cho chủ thể vì sao thông tin còn được giữ.
8. Tăng hậu quả khi truy cập trái phép hoặc rò rỉ dữ liệu cũ.

**Thiết kế tốt bắt đầu bằng data class và mục đích, không bắt đầu bằng cấu hình TTL của một công nghệ.**

## 4. Nền tảng pháp lý: xác định quy tắc, không bịa thời hạn chung

### 4.1. Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, và **Nghị định 356/2025/NĐ-CP** là những văn bản cần đối chiếu tại thời điểm triển khai. Đặc biệt, **Điều 14 của Luật 91/2025/QH15** về xóa, hủy, khử nhận dạng nêu các trường hợp liên quan đến **hoàn thành mục đích xử lý**, **hết thời hạn lưu trữ theo quy định pháp luật**, yêu cầu của chủ thể và các căn cứ khác theo luật; đồng thời có các điều kiện, giới hạn và ngoại lệ cần đọc đầy đủ. Không được rút một dòng thành kết luận “mọi dữ liệu phải xóa sau N ngày”.

Điều chỉnh thời hạn theo ngành có thể chịu thêm quy định về **hồ sơ giáo dục/đào tạo, chứng chỉ, kế toán/thuế, giao dịch, lao động, an toàn thông tin hoặc hồ sơ giải quyết tranh chấp** nếu thực sự áp dụng. Từng quy định phải được xác định **cụ thể cho tài liệu, chủ thể, sự kiện và pháp nhân**. Không coi thời hạn lưu của hồ sơ kế toán tự động áp dụng cho bản ghi chatbot hay lịch sử lướt bài học.

Một **privacy notice** nên mô tả thời gian lưu hoặc tiêu chí phù hợp thực tế và nhất quán với các hệ thống. Luật riêng của từng loại hoạt động có thể yêu cầu thông tin, điều kiện hoặc thủ tục đặc thù; cần đối chiếu đầy đủ văn bản hiện hành, thay vì mặc định một mẫu GDPR đáp ứng Việt Nam.

### 4.2. GDPR khi thuộc phạm vi áp dụng

- **Điều 5(1)(e) — storage limitation**: dữ liệu ở dạng cho phép định danh không được giữ lâu hơn mức cần cho mục đích; có quy tắc riêng với lưu trữ vì lợi ích công cộng, nghiên cứu khoa học/lịch sử hoặc thống kê **theo điều kiện và biện pháp bảo vệ Điều 89(1)**.
- **Điều 5(1)(b), (c), (f)**: giới hạn mục đích, tối thiểu hóa và bảo đảm tính bảo mật/toàn vẹn.
- **Điều 5(2)**: trách nhiệm giải trình, cần chứng minh cơ sở của chính sách và việc thực thi.
- **Điều 13(2)(a) và 14(2)(a)**: cung cấp thời gian dữ liệu được lưu hoặc **tiêu chí để xác định** khi không thể nêu thời gian cụ thể theo quy định tương ứng.
- **Điều 17**: quyền xóa khi điều kiện áp dụng và các ngoại lệ; retention theo nghĩa vụ khác có thể ảnh hưởng phạm vi.
- **Điều 25/32**: biện pháp theo thiết kế/mặc định và an toàn xử lý.
- **Điều 28**: yêu cầu quản lý processor và nghĩa vụ hỗ trợ, trả/xóa theo chỉ dẫn/hợp đồng.
- **Điều 30(1)(f)**: khi có thể, hồ sơ hoạt động xử lý ghi thời hạn dự kiến xóa các nhóm dữ liệu.

**Không được suy rằng nghiên cứu, thống kê, chống gian lận hay mục đích an ninh là ngoại lệ tự động và vô hạn.** Điều kiện, căn cứ, biện pháp bảo vệ và quyền phải được đánh giá theo hoạt động thật, và GDPR không thay thế việc đối chiếu luật Việt Nam.

### 4.3. NIST và quản trị kỹ thuật

**NIST SP 800-88 Rev. 2 (2025)** hướng dẫn thiết lập chương trình làm sạch/xử lý môi trường lưu trữ theo độ nhạy và yêu cầu bảo vệ. Chuẩn này giúp chọn **phương pháp xử lý vật lý hoặc mật mã**, nhưng **không cung cấp một con số retention mặc định cho dữ liệu học viên** và không thay nghĩa vụ pháp luật.

> **Quy tắc học thuật:** Những thời hạn 7 ngày, 30 ngày, 12 tháng, 3 năm xuất hiện trong ví dụ của bài này là **giả định đào tạo**, không phải yêu cầu luật chung của Việt Nam, GDPR hay NIST. Phải thay bằng kết luận có nguồn theo hoạt động thực.

## 5. Nguyên tắc quyết định thời hạn giữ

Một chính sách retention được thiết kế tốt có sáu trục:

1. **Purpose:** mục đích cụ thể nào cần dữ liệu, có còn hợp lệ không?
2. **Data minimization:** có thể giữ ít trường, ít bản ghi hoặc dữ liệu tổng hợp hơn không?
3. **Legal obligations:** có quy định lưu giữ tối thiểu/tối đa, chứng từ, thời hiệu hoặc nghĩa vụ cụ thể không?
4. **Trigger:** tính từ tạo, hoàn thành giao dịch, kết thúc hợp đồng, khóa học, ticket hay năm tài chính?
5. **Access & use restrictions:** trong thời gian giữ, có được tiếp tục xử lý để cung cấp sản phẩm/marketing/analytics không?
6. **End action & evidence:** xóa, hủy, khử nhận dạng đủ điều kiện, chuyển vào kho hạn chế hoặc đánh giá ngoại lệ, và ai xác nhận?

### 5.1. Tách “được giữ” khỏi “được sử dụng”

Một hóa đơn có thể cần được lưu để đáp ứng nghĩa vụ thực tế trong khi hệ thống tiếp thị **không được dùng** thông tin thanh toán đó làm phân khúc. Một hồ sơ có legal hold có thể cần giữ để chứng minh sự kiện nhưng **không được hiển thị trên dashboard thông thường**. Quyền giữ và quyền sử dụng **là hai quyết định khác nhau**.

### 5.2. Không chọn thời gian theo cảm tính

“Vì bộ nhớ rẻ”, “AI có thể dùng sau này”, “đối tác bảo giữ”, “có thể tranh chấp một ngày nào đó” không tự là căn cứ giữ lâu hơn. Muốn mở rộng retention phải **xác định mục đích, điều kiện, nhu cầu thực, rủi ro và người phê duyệt**. Nếu không chứng minh được cần dữ liệu định danh, nên ưu tiên giảm/khử nhận dạng đủ tiêu chuẩn hoặc xóa theo điều kiện.

## 6. Một công thức tư duy cho retention period

Đối với **một hoạt động xử lý cụ thể**, mô hình thiết kế:

```text
Retention Rule =
  Data Category + Purpose + Controller/Role
  + Law/Obligation/Policy Reference
  + Trigger Event
  + Duration or Deterministic End Condition
  + Review Conditions + End Action
  + Copies/Recipients + Owner + Policy Version
```

Từ đó:

```text
Eligible-for-end-of-purpose =
    purpose fulfilled OR processing condition no longer holds
    OR earlier valid subject-rights decision
    OR policy/retention event reached, as applicable

Physical removal decision =
    no remaining applicable lawful/required retention scope
    AND no valid narrow hold applicable to that data
    AND approved lifecycle action can execute

In all cases:
    STOP unauthorized purposes immediately when their eligibility ends
    even if a narrower copy must remain for another lawful purpose
```

**Không gộp tất cả mục đích thành một hạn lâu nhất rồi cấp mọi consumer dùng dữ liệu tới hạn đó**. Nếu một bản ghi đồng thời phục vụ mục đích A (kết thúc sớm) và B (phải giữ thêm), phải **ngừng quyền dùng cho A đúng mốc**, giữ phần B theo điều kiện, và chỉ xóa vật lý sau khi xử lý được mọi nghĩa vụ còn hiệu lực.

## 7. Đầu vào bắt buộc của một retention decision

| Câu hỏi | Ví dụ trong nền tảng học tập | Nguồn xác minh |
| --- | --- | --- |
| Dữ liệu nào? | Điểm, file bài nhóm, IP đăng nhập | Data inventory/schema |
| Mục đích nào? | Chấm điểm, hỗ trợ, đo chất lượng | Purpose registry |
| Ai quyết định? | Trường/controller, nền tảng, processor | Role analysis/DPA |
| Có cần định danh? | Đếm hoàn thành không cần email | Data minimization review |
| Điều kiện pháp lý nào? | Yêu cầu nghĩa vụ lưu hồ sơ cụ thể | Legal register/văn bản điều khoản |
| Trigger nào? | Ngày hoàn tất khóa/đóng ticket | Source-of-truth event |
| Duration thế nào? | Số ngày/tháng/năm hoặc đến điều kiện kiểm chứng | Rule reference + phê duyệt |
| Khi nào review lại? | Hết dự án, đổi luật, thay vendor | Review cadence |
| Bản sao ở đâu? | OLTP, warehouse, log, cache, backup | Lineage/data map |
| Người nhận nào? | Processor email, đối tác chứng chỉ | Third-party register |
| Quyền chủ thể? | Xóa, hạn chế, phản đối, rút đồng ý | Rights/consent ledger |
| Có hold nào? | Tranh chấp điểm cụ thể | Legal hold registry |
| Ai chạy end action? | Lifecycle worker + data owner | Runbook/IAM |
| Kiểm chứng bằng gì? | Count, state/ack, query probes | Evidence/audit |

Không cần thu lại toàn bộ dữ liệu cá nhân vào một spreadsheet mới để làm inventory; ưu tiên **tên dataset, data class, schema, purpose, IDs có bảo vệ và trạng thái**, giảm bề mặt rủi ro của chính hệ thống quản trị retention.

## 8. Phân loại theo nhóm dữ liệu và mục đích, không theo bảng vật lý

Một bảng `students` có thể chứa cùng lúc thông tin tài khoản, thông tin liên lạc, học vụ và lựa chọn tiếp thị. Quy định “bảng `students` giữ 5 năm” khiến không thể áp thời hạn độc lập cho từng nhóm trường.

### 8.1. Ma trận phân loại

| Nhóm | Trường/dữ liệu thường gặp | Mục đích riêng cần gắn | Gợi ý phân vùng |
| --- | --- | --- | --- |
| Identity | ID, email, xác thực | Cấp và bảo vệ tài khoản | Account profile + auth records |
| Learning | Enrollment, tiến độ | Cung cấp khóa học | Learning operations |
| Assessment | Bài nộp, điểm, đánh giá | Chấm điểm/chứng chỉ | Assessment store |
| Certificates | Mã xác nhận, lịch sử cấp | Xác minh thành tích | Certificate records |
| Support | Ticket, attachment, chat | Xử lý yêu cầu | Helpdesk, attachments |
| Finance | Hóa đơn/chứng từ | Thanh toán, nghĩa vụ kế toán | Finance archive hạn chế |
| Marketing | Chọn nhận tin, lịch sử chiến dịch | Tiếp thị theo điều kiện | Consent/pref + campaigns |
| Security | IP, failed logins, audit | Bảo mật/điều tra | Security logs theo policy |
| Analytics | Events, aggregates, features | Nâng chất lượng hoặc dự báo | Purpose-scoped mart |
| AI | Prompt, vector, model logs | Tác vụ AI được đánh giá | Feature/vector/eval stores |
| Rights | Yêu cầu quyền và kết quả | Đáp ứng/giải trình | Rights case ledger |
| Backups | Snapshot và replicas | Phục hồi tính sẵn có | Backup classes |
| Temporary | Export, ETL staging, upload temp | Hoàn tất một giao dịch | Ephemeral object store |
| Third-party | Bản ở processor và subprocessor | Dịch vụ theo hợp đồng | Vendor destination register |

**Data class có thể thay đổi theo nội dung tự do.** Ticket hỗ trợ có thể chứa dữ liệu sức khỏe, trẻ em hoặc thông tin người thứ ba; phải có cơ chế giảm dữ liệu/đánh giá thay vì chỉ coi ticket là “ordinary support” mãi mãi.

## 9. Trigger: bắt đầu đếm khi nào?

Sai trigger có thể tạo sai lệch nhiều năm dù duration có căn cứ.

| Trigger | Loại dữ liệu ví dụ | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `record_created_at` | File tạm hoặc log sự kiện | Hợp lý chỉ khi nghĩa vụ bắt đầu lúc tạo |
| `last_seen_at` | Một số nhu cầu bảo mật phiên | Mỗi lần đọc làm gia hạn mãi |
| `course_completed_at` | Một số dữ liệu hoàn thành khóa | Không có mốc khi người học bỏ dở |
| `enrollment_ended_at` | Dữ liệu ghi danh | Người học nhiều lần ghi danh cần scope |
| `certificate_issued_at` | Chứng chỉ được cấp | Phải xét đính chính/cấp lại |
| `support_case_closed_at` | Ticket hỗ trợ đã giải quyết | Ticket reopen có làm đổi mốc hợp lệ không? |
| `contract_ended_at` | Dữ liệu processor theo hợp đồng | Phải xét thời hạn chuyển tiếp và nghĩa vụ riêng |
| `payment_completed_at` | Giao dịch | Nghĩa vụ lưu có thể tính từ mốc khác |
| `fiscal_period_end_at` | Hồ sơ năm tài chính | Không lấy timestamp tạo chứng từ thay nếu luật khác |
| `consent_withdrawn_at` | Hoạt động dựa trên consent | Không xóa nhầm chứng từ có căn cứ khác |
| `request_resolved_at` | Case DSAR | Đừng giữ full ID scan nếu không cần |
| `security_incident_closed_at` | Bằng chứng có scope | Không gán hạn chung cho mọi log |
| `legal_hold_released_at` | Hồ sơ bị hold | Không tự khởi động lại retention từ 0 trừ khi có căn cứ |
| `last_approved_activity_at` | Một số phiên/hồ sơ theo policy | Chỉ sự kiện thật sự đủ điều kiện mới được gia hạn |

### 9.1. Trigger phải là sự kiện tin cậy

Không nhận `courseCompletedAt` do client tùy ý sửa rồi dùng gia hạn dữ liệu. Chọn **source-of-truth event** từ dịch vụ có thẩm quyền, có event ID, tenant, version, timestamp, idempotency. Nếu mốc chưa phát sinh (ví dụ khóa vẫn đang mở), cần trạng thái *awaiting trigger* có **review/guard**, không để record tồn tại vô hạn mà không được rà soát.

### 9.2. Trigger khác nhau cho dữ liệu cùng cá nhân

Học viên hoàn tất khóa A ngày 10/03 nhưng khóa B còn học đến tháng 9. Một rule lưu *theo enrollment* không nên kéo dài dữ liệu khóa A chỉ vì học viên vẫn đăng nhập học khóa B, trừ khi mục đích/quy định thực tế đòi vậy.

## 10. Thời hạn tối thiểu, tối đa và giới hạn mục đích

**Thời hạn lưu giữ theo nghĩa vụ** thường xác định **ít nhất phải giữ** một tài liệu trong phạm vi phù hợp; nguyên tắc privacy yêu cầu **không giữ dữ liệu có thể định danh lâu hơn mức cần cho mục đích**. Đôi khi quy định áp **trần lưu giữ** hoặc yêu cầu xóa tại một mốc nhất định. Các trường hợp có thể giao nhau:

1. **Nghĩa vụ tối thiểu** đối với nhóm chứng từ A, cần giữ tới khi đủ hạn.
2. **Mục đích hỗ trợ** đối với một số trường khác, kết thúc khi ticket đóng và hết khoảng xử lý cần thiết.
3. **Nghĩa vụ/điều kiện cho hoạt động tiếp thị** có thể chấm dứt sớm khi người dùng rút đồng ý hoặc phản đối hợp lệ.
4. **Dữ liệu phân tích dẫn xuất** có thể dùng được ở dạng tổng hợp thích hợp mà không cần ID.
5. **Một pháp luật có thể quy định thời hạn tối đa**, không được tự ghi đè bằng “business cần 10 năm”.

### 10.1. Không dùng công thức `MAX(all durations)` một cách mù quáng

Giả sử dữ liệu định danh được giữ cho **hai mục đích hợp lệ** A và B; B có nghĩa vụ dài hơn A. Tại lúc A kết thúc:

- **Ngừng cho các consumer của A xử lý**.
- Nếu B cần giữ, **giữ tối thiểu phần B cần** và hạn chế quyền.
- Xử lý các bản sao riêng của A và những trường không cần cho B.
- Khi B hết thời hạn, rà mọi điều kiện còn hiệu lực và thực hiện end action.

Không vì B còn cần giữ một hóa đơn mà giữ toàn bộ sự kiện lướt khóa học cho marketing.

## 11. Ví dụ retention schedule — tất cả thời hạn dưới đây là GIẢ ĐỊNH

Bảng dùng để tập diễn giải **mốc và rule**, **không phải lịch lưu bắt buộc**. Việc chọn số thực trong doanh nghiệp phải có kết luận pháp lý và owner.

| Dataset / purpose | Trigger giả định | Duration **giả định** | Hành động khi hết hạn |
| --- | --- | --- | --- |
| File export tải một lần | File tạo thành công | **7 ngày** | Xóa object tạm, revoke link, kiểm bản sao |
| Upload staging chưa hoàn tất | Upload bắt đầu | **48 giờ** | Purge chunk/temporary objects theo điều kiện |
| Error/diagnostic log thường | Event được ghi | **30 ngày** | Xóa/aggregate theo policy, kiểm log sink |
| Session token/expired session | Expiry do auth service xác định | **Ngay khi hết hiệu lực**, cleanup theo SLA kỹ thuật | Revoke và dọn bản lưu tương ứng |
| Ticket hỗ trợ thông thường | Case đóng hợp lệ | **12 tháng** | Xóa hoặc xử lý phù hợp nếu không có hold |
| Bản ghi marketing campaign | Kết thúc chiến dịch/mục đích | **90 ngày** để đối soát giả định | Xóa profile/campaign evidence không cần |
| Raw analytics event | Event xảy ra | **60 ngày** | Aggregate phù hợp hoặc xóa raw |
| Dashboard aggregate | Kỳ báo cáo chốt | **24 tháng** nếu vẫn cần | Rà khả năng suy ra cá nhân, xóa/giảm |
| Dữ liệu học cá nhân cho một khóa | Khóa kết thúc | **18 tháng** cho mục đích đánh giá giả định | Tách phần chứng từ có căn cứ khác, xử lý phần còn lại |
| Export tạm từ processor | Bên nhận nghiệm thu | **3 ngày** để sửa lỗi kỹ thuật giả định | Purge staging của cả hai bên |
| Backup ứng dụng | Snapshot tạo | **28 ngày** vòng quay giả định | Xóa theo lifecycle và restore-guard |

**Cố ý không đưa con số cứng cho hóa đơn, chứng chỉ, hồ sơ giáo dục, hồ sơ trẻ em hoặc hồ sơ phải giữ theo luật.** Chúng phải được xác định theo văn bản đúng ngành, nghĩa vụ và mốc thực tế. Thời hạn trong bảng này chỉ minh họa logic kỹ thuật.

### 11.1. Rule định lượng và rule theo điều kiện

- **Duration-based:** “7 ngày từ `export_ready_at`”.
- **Event-based:** “đến khi ticket đóng, sau đó thêm một khoảng được phê duyệt”.
- **Calendar-based:** “đến cuối năm tài chính của sự kiện X rồi theo thời hạn riêng”.
- **Review-based:** “đánh giá lại tại kỳ nêu rõ; nếu thiếu điều kiện tiếp tục, không giữ như mặc định”.
- **Hybrid:** “đến khi hoàn tất khóa nhưng tối đa theo quy định X, với nghĩa vụ lưu chứng từ Y tách biệt”.

Một rule “giữ cho đến khi cần” **không đủ xác định**. Muốn dùng tiêu chí thay một con số phải ghi rõ tiêu chí, người đánh giá, tín hiệu và hạn rà soát, có thể thực thi và giải trình.

## 12. Tính deadline theo ví dụ cụ thể

Giả sử **chính sách giả định**: lưu file export tạm **7 ngày** kể từ khi file hoàn tất tại UTC và dọn ngay trong kỳ job tiếp theo theo SLA nội bộ.

- File hoàn tất: `2026-04-10T08:30:00Z`.
- Mốc hết hạn theo 7 ngày chính xác: `2026-04-17T08:30:00Z`.
- Từ mốc này, cổng tải không được cấp quyền dùng file như trước.
- Nếu job purge chạy sau mốc, trạng thái là **expired/purge pending**, không giả vờ file đã xóa.
- Phải xét logs, temporary objects, CDN cache và storage versions nếu chứa bản sao cần xử lý.

Giả sử ticket đóng ngày **31/01/2026**, chính sách minh họa là “một tháng lịch sau khi đóng”:

- Nếu dùng *calendar months* với quy tắc điều chỉnh cuối tháng, kết quả có thể là **28/02/2026**.
- Nếu dùng “30 × 24 giờ”, kết quả là **02/03/2026** trong ví dụ cùng thời điểm UTC.
- **Hai cách không đồng nhất.** Chính sách phải ghi rõ *calendar month* hay *fixed-day duration*, timezone và quy tắc cuối tháng.

Không được tùy tiện đổi “một năm theo luật từ cuối năm tài chính” thành “365 ngày từ ngày tạo”; sai ở leap year, mốc bắt đầu và định nghĩa thời hạn.

## 13. Bốn mốc phải lưu riêng trong hệ thống

```text
source_trigger_at        -- sự kiện nghiệp vụ được xác minh
retention_deadline_at    -- mốc theo rule/policy version
processing_stop_at       -- khi một purpose/condition đã hết hiệu lực
purge_completed_at       -- khi những đích trong scope đã xác minh
```

Có thể thêm `review_due_at`, `hold_start_at`, `hold_release_at`, `backup_expiry_at` và `exception_expiry_at`. **Không ghi `purge_completed_at = retention_deadline_at` khi job chưa chạy.** Khi xử lý quyền, thời điểm ngừng sử dụng một mục đích có thể **sớm hơn** deadline lưu cho chứng từ hợp lệ khác.

### 13.1. Tách một deadline vật lý khỏi deadline mục đích

Một record chứa nhiều trường có thể còn một mục đích cần lưu nhưng một mục đích khác đã kết thúc. Policy nên quyết định **access/use theo từng purpose**, và quyết định **xóa/khử nhận dạng từng trường/bản sao** khi không còn cần. Nếu thiết kế monolithic khiến không thể làm điều đó, cần phân tách schema hoặc tạo lớp dữ liệu lưu trữ hạn chế thay vì kéo dài quyền truy cập bình thường.

## 14. Những lỗi tính thời gian và timezone

Một retention engine phải xét:

- **UTC instants** cho event kỹ thuật có mốc thời gian chính xác;
- **Local date/cutoff** cho quy định theo ngày địa phương hoặc năm tài chính;
- **Leap day** (29/02) và tháng không có ngày 31;
- **DST** ở quốc gia khác (dù Việt Nam hiện không dùng DST theo lịch phổ biến);
- **Tháng lịch** so với số ngày cố định;
- **Inclusive vs exclusive**: giữ hết ngày hay bắt đầu xóa đầu ngày tiếp theo;
- **Cuối năm tài chính**, kỳ học vụ hoặc hợp đồng;
- **Null trigger** khi khóa chưa kết thúc;
- **Dữ liệu sửa/cập nhật** không tự làm mới toàn bộ thời hạn;
- **Đồng hồ service lệch**, event đến muộn, replay và sắp xếp không đúng thứ tự;
- **Thời gian hiệu lực luật thay đổi** và có quy định chuyển tiếp nếu áp dụng;
- **Timestamp không được xác minh** do client báo thay vì nguồn tin cậy.

**Không để một cron job tự giải thích “đến ngày” khi nghiệp vụ chưa xác định lúc nào kết thúc ngày đó.** Hãy chuẩn hóa contract và test cho cuối tháng/năm, leap year và timezone.

## 15. State machine và cơ chế đánh giá lại

```mermaid
stateDiagram-v2
    [*] --> Active: Data created for approved purpose
    Active --> AwaitingTrigger: Event-based deadline not reached
    AwaitingTrigger --> Scheduled: Verified trigger recorded
    Active --> Scheduled: Fixed validated deadline
    Scheduled --> Restricted: Purpose stopped / rights applied
    Scheduled --> Eligible: Deadline reached, no valid residual scope
    Restricted --> Eligible: Remaining legitimate scopes end
    Scheduled --> Held: Narrow approved hold applies
    Restricted --> Held: Hold required for relevant subset
    Held --> Restricted: Hold released; re-evaluate full policy
    Eligible --> PurgeRunning: Authorized lifecycle job
    PurgeRunning --> Partial: Some sinks fail
    Partial --> PurgeRunning: Retry with verified scope
    PurgeRunning --> Verified: All applicable sinks reconciled
    Verified --> [*]
```

### 15.1. Sự kiện chuyển trạng thái phải có dấu vết

Mỗi transition cần policy version, time, actor/service, scope, reason code và source-of-truth event. **Không cho client đặt `retentionUntil=2100`** để kéo dài dữ liệu; thao tác đổi hạn phải qua policy/owner và điều kiện pháp lý có kiểm chứng.

### 15.2. Ưu tiên khi có nhiều tín hiệu

Một record có thể cùng lúc: đến hạn xóa, có yêu cầu quyền và một legal hold có căn cứ đối với **một tập nhỏ**. Lúc này **không đơn giản chọn action theo câu SQL**:

1. Xác minh yêu cầu, nghĩa vụ và phạm vi.
2. Ngừng mọi hoạt động không còn được phép.
3. Tách phần cần giữ và giới hạn quyền theo lý do hợp lệ.
4. Xử lý các phần không còn cần/không bị hold đúng luật.
5. Đối soát và lập ngoại lệ có hạn/owner.
6. Khi hold hết, xét lại **deadline gốc và những nghĩa vụ còn hiệu lực**, không tự cấp thêm N năm chỉ vì hold vừa giải tỏa.

## 16. Consent và thay đổi lựa chọn ảnh hưởng retention thế nào?

**Rút đồng ý** có thể chấm dứt một hoạt động dựa trên consent theo điều kiện, nhưng không luôn đồng nghĩa xóa **mọi dữ liệu về cùng chủ thể**.

Ví dụ học viên:

- Rút đồng ý quảng cáo qua email.
- Vẫn có tài khoản dùng cho khóa học.
- Có chứng chỉ và hóa đơn hợp lệ cần xử lý theo mục đích/điều kiện khác.
- Có log bảo mật cần giữ trong phạm vi cần thiết.

Quyết định thiết kế:

| Dòng dữ liệu | Hành động cần đánh giá |
| --- | --- |
| Marketing recipient list/profile | Ngừng dùng theo mục đích đã rút; xóa/giảm khi không còn điều kiện |
| Suppression marker | Có thể cần giữ tối thiểu để không gửi lại nếu có điều kiện phù hợp; xem hạn lưu riêng |
| Course account | Tiếp tục theo mục đích dịch vụ hợp lệ nếu còn |
| Finance/chứng chỉ | Giữ trong phạm vi nghĩa vụ độc lập nếu có |
| Analytics dựa trên consent | Ngừng/tính lại/giới hạn theo phạm vi bị ảnh hưởng |
| Vendor email/subprocessor | Truyền trạng thái và xác minh ngừng xử lý đúng mục đích |

**Không cho phép job backfill lấy `consent=true` từ snapshot cũ và khôi phục một đối tượng marketing đã ngừng.** Cần policy theo purpose và trạng thái mới nhất ở điểm dùng.

## 17. Quyền của chủ thể và yêu cầu xóa trước deadline

Khi một chủ thể yêu cầu xóa, hạn chế, phản đối hoặc sửa thông tin, hệ thống cần đánh giá **quyền theo luật áp dụng và từng mục đích**. “Retention 12 tháng” không tự cho phép từ chối mọi yêu cầu xóa trước hạn; “người dùng đòi xóa” cũng không tự bỏ qua nghĩa vụ lưu hợp lệ.

### 17.1. Quy trình xử lý

```mermaid
flowchart TD
    A["Yêu cầu quyền đã xác minh"] --> B["Tìm dữ liệu theo subject + purpose + copies"]
    B --> C{"Quyền/điều kiện và ngoại lệ nào áp dụng?"}
    C -->|"Ngừng một mục đích"| D["Restrict/stop purpose and propagate"]
    C -->|"Xóa trong scope"| E["Issue deletion command with scope"]
    C -->|"Giữ phần hợp lệ"| F["Isolate minimum retained subset"]
    D --> G["Reconciliation across source, warehouse, vendor, backup controls"]
    E --> G
    F --> G
    G --> H{"Tất cả bước bắt buộc có bằng chứng?"}
    H -->|"Chưa"| I["Partial/pending, owner, deadline"]
    H -->|"Đạt"| J["Response reflecting actual scope"]
```

Phải phân biệt **quyền gửi yêu cầu** với **quyền kỹ thuật chạy DELETE**, và không cấp cho nhân viên Support quyền xóa mọi bảng. Trẻ em/người đại diện có quy trình xác minh thẩm quyền theo trường hợp.

## 18. Legal hold và ngoại lệ giữ dữ liệu

**Legal hold** hoặc giữ theo một nghĩa vụ có căn cứ khác có thể tạm thời ngăn xóa tập dữ liệu có liên quan. Nó cần:

- ID case, người phê duyệt có thẩm quyền;
- Phạm vi record/tenant/data class và lý do cụ thể;
- Căn cứ pháp lý và tài liệu tham chiếu;
- Thời điểm bắt đầu, điều kiện/chu kỳ rà soát và người quyết định giải tỏa;
- Mục đích được phép dùng trong thời gian hold;
- Tách vùng lưu, quyền truy cập hẹp và mã hóa phù hợp;
- Cấm tự mở rộng sang marketing, nghiên cứu hoặc AI;
- Bằng chứng khi phát sinh/cập nhật/kết thúc;
- Cơ chế xem lại deadline gốc sau khi hold được giải tỏa;
- Cơ chế xử lý quyền chủ thể và thông báo ngoại lệ khi áp dụng.

### 18.1. Hold không “reset clock”

Nếu retention gốc hết hạn trong lúc hold còn hiệu lực, khi hold giải tỏa cần **tính lại khả năng xóa ngay theo nghĩa vụ còn lại**, không tự đếm lại một retention period mới từ ngày giải tỏa trừ khi có chính sách/căn cứ thực tế quy định như vậy.

### 18.2. Đừng giữ toàn bộ tenant khi chỉ cần một tập chứng cứ

Một tranh chấp điểm của học viên X ở bài thi Y không tự tạo quyền giữ toàn bộ ticket, chat, browsing history và hồ sơ của 50.000 người khác. Hãy có **scope hẹp** và biện pháp ngăn quyền truy cập thông thường.

## 19. Dữ liệu trẻ em, nhạy cảm và các quan hệ nhiều người

Thời hạn lưu không chỉ là câu hỏi về dung lượng. Giữ lâu dữ liệu sức khỏe, liên hệ khẩn cấp, hành vi học tập của trẻ, hình ảnh hay nội dung bài nhóm có thể gây hậu quả lớn nếu bị truy cập sai.

Những yếu tố cần bổ sung:

- Mục đích cần dữ liệu nhận diện thật không, hay có thể dùng tổng hợp?
- Có nghĩa vụ bảo vệ/thủ tục riêng theo luật đối với trẻ em/nhóm dữ liệu nhạy cảm không?
- Người đại diện và chủ thể được xác minh thẩm quyền khi thực hiện quyền?
- Một file bài nhóm chứa dữ liệu của nhiều người: giữ/xóa dựa vào ai?
- Có thông tin nhạy cảm trong free text/log/attachment bị gắn nhãn chung không?
- Có thể giảm hoặc tách trường nhạy cảm sớm hơn phần học vụ còn phải giữ không?
- Khi người học đổi trường/tenant hoặc đủ tuổi, việc thay đổi quan hệ có tạo nhu cầu review, không tự reset time?
- Có chia sẻ vendor, AI hoặc chương trình quảng cáo cần đánh giá tách biệt không?

**Không áp một thời hạn dài chỉ vì hồ sơ “của nhà trường”**; phải truy nguyên đối tượng, mục đích, nhóm dữ liệu và yêu cầu pháp luật cụ thể.

## 20. Tài khoản người học và vòng đời ghi danh

Dữ liệu tài khoản không nhất thiết có cùng retention với toàn bộ lịch sử học. Một tài khoản có thể phục vụ nhiều khóa và nhiều trường, nhưng điểm/chứng chỉ có nghĩa vụ riêng.

### 20.1. Những giai đoạn cần phân biệt

| Giai đoạn | Tín hiệu tin cậy | Quyết định cần xem |
| --- | --- | --- |
| Đăng ký chưa xác minh | `registration_started` | Có cần giữ form chưa hoàn tất? Bao lâu? |
| Đăng ký đã xác minh | `account_verified` | Dữ liệu nào cần để cấp dịch vụ? |
| Đang học | `enrollment_active` | Quyền phục vụ khóa và mục đích liên quan |
| Hoàn thành khóa | `course_completed` | Phần nào chỉ cần trong khóa, phần nào cho chứng chỉ? |
| Bỏ dở/không hoạt động | `enrollment_ended` / inactivity rules | Có lý do gửi nhắc/giữ profile không? |
| Đóng tài khoản | `account_closed` | Ngừng tài khoản, phân loại dữ liệu khác mục đích |
| Giải quyết khiếu nại | `complaint_resolved` | Evidence đúng scope và thời hạn |
| Hết mọi nghĩa vụ liên quan | Verified end event | Xóa/giảm nhận dạng và đối soát bản sao |

### 20.2. Không tự gia hạn từ mọi lần đăng nhập

Một việc đăng nhập để tải chứng chỉ **không tự gia hạn retention của mọi log hành vi đã phát sinh nhiều năm trước**. Nếu chính sách có dựa trên *last meaningful activity*, phải nêu hoạt động nào hợp lệ làm mới đồng hồ, mục đích gì, có thông báo và review không, thay vì viết cron `UPDATE retention_until=NOW()+...` khi bất kỳ API nào được gọi.

### 20.3. Tài khoản thuộc nhiều tenant

Một người có thể học ở trường A và trường B. Khi A kết thúc dịch vụ, không xóa hồ sơ B; khi B còn nghĩa vụ chứng chỉ cũng không dùng nó làm lý do tiếp tục giữ marketing profile của A. **Retention theo relation và tenant** nên tách khỏi lifecycle của tài khoản định danh toàn cục.

## 21. Điểm, bài nộp và chứng chỉ: giữ đúng phiên bản có thẩm quyền

Không nên giả định tất cả dữ liệu học tập là “hồ sơ lưu vĩnh viễn” hoặc có thể xóa ngay khi đóng tài khoản. Cần phân biệt:

- **Bản nháp:** bài làm chưa nộp, file tạm, trạng thái lưu tự động.
- **Bài nộp đã chốt:** nội dung đánh giá, rubric, kết quả chấm.
- **Điểm đã công bố:** điểm, nguồn, lần sửa, người phê duyệt.
- **Chứng chỉ đã cấp:** mã chứng nhận, thời điểm, cơ quan cấp, trạng thái còn hiệu lực.
- **Lịch sử đính chính/thu hồi:** có thể cần để bảo đảm tính chính xác và giải trình.
- **Phân tích hành vi:** lượt xem bài, thời gian học, click events; có mục đích và thời hạn riêng.
- **Bản bên thứ ba:** đơn vị khảo thí/cấp chứng chỉ, SaaS lớp học, đối tác xác thực.

### 21.1. Phân loại theo nghĩa vụ và yêu cầu thật

| Dataset | Trigger cần xem | Câu hỏi retention |
| --- | --- | --- |
| Draft answer | Draft abandoned/submitted | Cần giữ raw draft sau khi nộp không? |
| Final submission | Submission accepted/assessment closed | Phục vụ chấm, phúc khảo hoặc nghĩa vụ nào? |
| Grade record | Result finalized/corrected | Bản chính, lịch sử có cần bảo toàn không? |
| Certificate metadata | Issued/revoked/expired | Điều kiện xác thực về sau, văn bản chuyên ngành nào? |
| Learning telemetry | Event created | Có thể aggregate và xóa raw sớm? |
| Feedback note | Assessment finalized/case resolved | Có chứa thông tin nhạy cảm/người khác không? |

**Không phát minh thời hạn lưu điểm hoặc chứng chỉ chỉ vì sản phẩm là “nền tảng giáo dục”.** Văn bản ngành, loại hình đào tạo, pháp nhân, chứng chỉ và quy trình thực tế có thể khác nhau. Có thể xác định một **policy placeholder ở trạng thái pending**; hệ thống không được coi đó là phê duyệt giữ vô hạn.

### 21.2. Phiên bản và tính chính xác

Nếu điểm bị sửa, retention engine không được lấy bản nhầm `updated_at` mới của điểm để kéo dài toàn bộ lịch sử hành vi học không liên quan. Có thể cần giữ **bản đính chính và dấu vết hợp lệ** theo nghĩa vụ, nhưng cần phân vùng phần thừa, giảm quyền và tránh sao chép mọi bản cũ sang analytics.

## 22. Ticket hỗ trợ, ghi âm, chat và attachment

Một ticket có thể đóng nhưng vẫn có nội dung tự do, ảnh giấy tờ, số điện thoại của phụ huynh, log kỹ thuật hoặc dữ liệu người thứ ba. Retention của:

1. **Ticket metadata** (mã, loại sự cố, ngày đóng),
2. **Nội dung chat**,
3. **File đính kèm**, ảnh giấy tờ,
4. **Bản ghi cuộc gọi/ghi âm**,
5. **Chẩn đoán kỹ thuật**,
6. **Bản gửi sang subprocessor/helpdesk**,

có thể khác nhau dù cùng `ticket_id`.

### 22.1. Sự kiện đóng ticket không luôn là cuối cùng

Một ticket có thể reopen vì giải pháp chưa đủ. Nếu chính sách đếm từ lần **đóng cuối theo quy trình hợp lệ**, cần chỉ rõ cách giải quyết việc reopen có hợp lệ và hạn; không để agent bấm “Reopen” để gia hạn giữ dữ liệu tùy ý. Khi một ticket trở thành **bằng chứng sự cố hoặc khiếu nại**, chỉ giữ phạm vi cần thiết dưới một rule khác được phê duyệt, không đổi tất cả ticket thành “legal hold”.

### 22.2. Tách retention của attachment nhạy cảm

Nếu file ảnh CCCD được dùng để xác minh danh tính rồi không còn cần cho ticket, cần đánh giá xóa/giảm riêng **sớm hơn** phần metadata tối thiểu phục vụ giải trình. Không dùng tổng thời gian lưu ticket để mặc nhiên giữ ảnh giấy tờ.

## 23. Hồ sơ thanh toán, hóa đơn và giao dịch

Dữ liệu tài chính thường có nghĩa vụ pháp luật chuyên ngành, nhưng không thể tự áp một thời hạn hoặc đồng nhất mọi loại dữ liệu liên quan thanh toán.

| Nhóm | Mục đích | Giữ theo |
| --- | --- | --- |
| Invoice/tax document | Kế toán, thuế và nghĩa vụ thực tế | Văn bản và mốc của đúng loại chứng từ |
| Order status | Giao dịch và cung cấp dịch vụ | Nhu cầu dịch vụ/đối soát hoặc nghĩa vụ |
| Payment token | Giao dịch qua processor | Điều kiện dùng token và nhu cầu thực |
| Failed payment diagnostic | Xử lý lỗi ngắn hạn | Log policy giảm dữ liệu |
| Marketing from purchases | Phân khúc giới thiệu khóa | Review mục đích/điều kiện riêng |
| Refund/dispute evidence | Giải quyết hoàn tiền/tranh chấp | Scope, case và nghĩa vụ cụ thể |
| Bank/payment partner copies | Hoạt động của bên khác | Vai trò và trách nhiệm của các bên |

### 23.1. Không giữ dữ liệu thẻ nhạy cảm vì cần giữ hóa đơn

Cần dùng kiến trúc giảm dữ liệu thanh toán và tuân thủ các quy định/chuẩn liên quan khi thực sự áp dụng; **hóa đơn hợp lệ không yêu cầu mặc nhiên lưu toàn bộ thông tin thẻ thanh toán**. Processor thanh toán có thể có vai trò và thời hạn riêng cho hoạt động của họ; không trộn lẫn với retention tại nền tảng.

## 24. Logs, security telemetry và audit

Logs thường bị giữ “vô hạn để truy vết”. Nhưng IP, user ID, device ID, full URL, payload, error trace và request body có thể là dữ liệu cá nhân, bí mật hoặc chứa dữ liệu nhạy cảm.

### 24.1. Phân loại log riêng

| Log class | Dùng để làm gì | Điều cần tránh |
| --- | --- | --- |
| Access log | Vận hành và bảo mật kết nối | Query string có email/token |
| Authentication log | Phát hiện đăng nhập bất thường | Lưu raw credential hoặc secret |
| Application error | Debug tình huống lỗi | Ghi full hồ sơ/chat/điểm |
| Database audit | Ghi truy cập/sửa dữ liệu | Đưa bản sao dữ liệu vào audit |
| Security event | Điều tra tín hiệu nguy cơ | Giữ hết mọi payload không phân loại |
| Privacy decision log | Bằng chứng purpose/rights/retention | Ghi nguyên dữ liệu người học |
| Export/delete job log | Kiểm chứng vòng đời | Copy file export làm evidence |
| Incident evidence | Giữ có scope cho case | Legal hold rộng và không có hạn |

### 24.2. Giảm dữ liệu trước retention

Cách hiệu quả nhất để giảm rủi ro log là **không thu thập nội dung thừa ngay từ đầu**: redact token/cookie/email khi không cần, dùng ID có scope, metric tổng hợp, sampling có chủ đích. **Lưu log ít ngày nhưng chứa toàn bộ PII** có thể vẫn tệ hơn log metadata tối thiểu được quản lý đúng.

### 24.3. Security hold khác routine log policy

Một sự cố an ninh đang điều tra có thể cần bảo toàn các event có liên quan trong phạm vi được duyệt. Không dùng một incident để chuyển mọi log 30 ngày thành 5 năm. Khi case đóng hoặc giữ hết lý do, xét thời hạn/căn cứ còn lại; tránh chạy lại `log_ingested_at=now` để reset retention.

## 25. Analytics, dữ liệu dẫn xuất và AI

Một báo cáo aggregate có thể có vòng đời khác bản ghi raw theo từng người. Feature, embedding, model input và inference output **có thể vẫn là dữ liệu cá nhân** khi còn khả năng liên kết đến một người.

| Dạng | Câu hỏi retention | Hướng giảm dữ liệu |
| --- | --- | --- |
| Raw tracking event | Có còn cần cho metric sau khi đã tổng hợp? | Aggregate sớm, xóa raw đúng điều kiện |
| BI aggregate | Có nhóm quá nhỏ khiến suy ra cá nhân? | Disclosure review, scope và thời hạn |
| Pseudonymous dataset | Còn crosswalk hoặc đường liên kết không? | Token theo purpose/tenant, hạn chế crosswalk |
| Feature store | Feature cá nhân còn cần cho inference? | TTL/recompute/retire theo mục đích |
| Vector embeddings | Có thể tìm ngược tài liệu cá nhân không? | Lineage, index deletion, retention |
| Model training set | Căn cứ/mục đích sử dụng còn hợp lệ? | Dataset version và tiêu chí kết thúc |
| Model artifact | Có mang thông tin cá nhân/khả năng khôi phục? | Đánh giá kỹ thuật và quyền, không tự khẳng định đã “quên” |
| AI prompt/log | Có PII, nội dung ticket hoặc đầu vào nhạy cảm? | Không log thừa; retention ngắn phù hợp |
| Marketing segment | Mục đích và trạng thái consent/objection? | Dừng khi điều kiện hết, xử lý dữ liệu cũ |

### 25.1. Retention không là giấy phép thử mục đích mới

Một bản ghi còn tồn tại trong warehouse vì lý do học vụ không mặc định được dùng để train mô hình marketing. **Data-use policy theo purpose** phải chặn từ điểm xuất sang feature/training; retention dài cho nguồn không hợp thức hóa các bản sao mới.

### 25.2. “Anonymized” cần kiểm chứng

Xóa cột email hoặc hash ID thường chưa đủ. Nếu có crosswalk, hồ sơ hiếm, kết hợp nhóm nhỏ hoặc khả năng liên kết, dữ liệu vẫn có thể nhận diện. Khi tuyên bố ẩn danh và thay đổi retention class, cần **đánh giá khả năng tái nhận diện, truy cập, dữ liệu bổ trợ và môi trường đích**. Đừng đổi tag `personal=false` bằng một lệnh mà không xác minh.

## 26. Lưu trữ dài hạn vì nghiên cứu, thống kê và lưu trữ công ích

Trong GDPR, việc xử lý tiếp vì **lưu trữ vì lợi ích công cộng, nghiên cứu khoa học/lịch sử hoặc thống kê** được xem xét theo **Điều 5(1)(b), 5(1)(e) và Điều 89(1)** với các điều kiện/biện pháp bảo vệ liên quan. Điều này **không phải giấy phép giữ vô hạn dữ liệu định danh hoặc dùng lại bất kỳ dataset nào**.

Các câu hỏi cần quyết định:

- Hoạt động thật có đủ điều kiện thuộc mục đích/ngoại lệ pháp lý đó?
- Có thể đạt mục tiêu bằng aggregate hoặc dữ liệu được khử nhận dạng phù hợp?
- Những trường định danh nào thực sự cần và trong bao lâu?
- Có cơ chế hạn chế truy cập, project/approval, tránh dùng chéo cho marketing?
- Có mốc đánh giá lại, publication/archival completion hoặc điều kiện kết thúc?
- Chủ thể được thông báo và thực hiện quyền theo quy định áp dụng ra sao?
- Có quy định Việt Nam/chuyên ngành khác không cho áp trực tiếp ngoại lệ GDPR?

**Tên bucket `research_archive` không biến dữ liệu thành tài liệu nghiên cứu đủ điều kiện.** Retention theo mục đích nghiên cứu phải có owner, pháp lý, phương pháp giảm nhận dạng và evidence riêng.

## 27. Bên xử lý, vendor và dịch vụ bên thứ ba

Khi dữ liệu ở SaaS/processor, retention của tổ chức **không dừng ở việc xóa tại DB nguồn**. Hợp đồng và hướng dẫn xử lý cần xét:

- Vai trò processor/controller độc lập theo từng hoạt động;
- Mục đích, field/data class và recipient/subprocessor;
- Thời hạn giữ hoặc tiêu chí, trigger và quyền quyết định;
- Thời hạn staging/log/backup của nhà cung cấp;
- Khả năng đáp ứng xóa, hạn chế, sửa và ngừng xử lý;
- Quy trình hoàn trả/xóa khi hợp đồng kết thúc;
- Bản sao đã tải, log, bộ nhớ đệm, AI feature/training nếu có;
- Cách xác minh trạng thái từ từng đích, không chỉ email “done”;
- Region/chuyển dữ liệu xuyên biên giới khi liên quan;
- Vòng đời quyền truy cập, token, URL và file tạm;
- Trường hợp vendor lưu dữ liệu vì nghĩa vụ độc lập;
- Hợp đồng cho subprocessor và kiểm tra danh sách thụ hưởng.

### 27.1. Vendor có thể có nhiều vai trò

Một dịch vụ CRM vừa xử lý danh sách gửi email **theo chỉ dẫn** vừa quản lý hóa đơn riêng. Dữ liệu dịch vụ và dữ liệu billing của vendor có thể theo **vai trò/retention khác**. Không buộc xóa tất cả bằng một mệnh lệnh không có thẩm quyền, nhưng cũng không lấy billing làm lý do giữ mọi contact.

### 27.2. Retention in transit và file export

Một processor có thể giữ export tạm khi bàn giao. Cần TTL đúng phạm vi, kênh có xác thực, manifest/ack và cleanup. **Thu hồi signed URL không có nghĩa bản tải xuống của người nhận biến mất**; nghĩa vụ downstream phải được quản trị.

## 28. Backup, snapshot, replica và disaster recovery

Backup lưu để phục hồi, không nên là nơi analyst dùng dữ liệu cũ cho mục đích mới. Các bản sao cần được xem theo **policy lưu backup**, quyền truy cập và mối liên hệ với các quyết định quyền.

### 28.1. Những câu hỏi quan trọng

1. Backup nào chứa dữ liệu theo tenant/dataset?
2. Thời điểm snapshot, bản full/incremental và dependency chain thế nào?
3. Có thể xóa chọn lọc một record không, có bảo đảm không?
4. Backup có immutable/retention lock và quy định cụ thể không?
5. Chu kỳ luân chuyển, lưu giữ, region/replica và nơi giữ khóa thế nào?
6. Có bản plaintext, export hoặc log không nằm trong backup chính không?
7. Khi restore, làm sao phát lại **correction, erasure, consent withdrawal, restriction** sau snapshot?
8. Khi backup đã hết hạn có bằng chứng lifecycle/physical sanitization gì?
9. Nếu một snapshot chứa dữ liệu phải giữ theo nghĩa vụ khác, có thể hạn chế phần không còn dùng không?
10. Có diễn tập phục hồi đúng scope và không làm dữ liệu cũ bị phục vụ cho API thường không?

### 28.2. Không để retention backup trở thành ngoại lệ vô hạn

Một backup 28 ngày (ví dụ giả định) có thể giữ bản cũ trong cửa sổ luân chuyển, nhưng điều đó **không tự chứng minh phù hợp mọi nghĩa vụ xóa**. Cần thiết kế theo luật áp dụng, giảm khả năng truy cập thông thường, có mốc xoay vòng, kiểm tra restore, và phương án khắc phục khi một quyền/điều kiện yêu cầu xử lý sớm.

```mermaid
flowchart TD
    A["Data change / rights event / retention deadline"] --> B["Policy + source-of-truth ledger"]
    B --> C["Active store lifecycle"]
    B --> D["Warehouse / feature / cache"]
    B --> E["Vendor / subprocessor"]
    B --> F["Backup restore-control registry"]
    C --> G["Reconciliation evidence"]
    D --> G
    E --> G
    F --> G
    H["Restore backup snapshot"] --> I["Quarantine / isolate restored data"]
    I --> J["Replay rights, correction and purpose restrictions after snapshot"]
    J --> K{"Verified current policy at serving point?"}
    K -->|"Không"| L["Stop / partial / investigate"]
    K -->|"Có"| M["Enable service with current scopes"]
```

**Chưa đối soát backup/restore không có nghĩa mọi xóa thất bại**, nhưng cần trạng thái trung thực và biện pháp kiểm soát thực tế; không tuyên bố mọi bản sao đã được xử lý khi chưa chứng minh.

## 29. Event streams, queue, cache, CDN, search index và bản tạm

Lỗi “data resurrection” thường xảy ra sau khi xóa nguồn nhưng pipeline có lịch sử.

| Kho/bản sao | Rủi ro thời hạn | Kiểm soát |
| --- | --- | --- |
| Event topic | Retention broker khác nguồn | Topic TTL, consumer ACL, purpose guard |
| Dead-letter queue | Giữ payload lỗi vô hạn | TTL/cleanup và quyền hẹp |
| Retry queue | Sự kiện cũ phát sau khi quyền đổi | Version/point-of-use checks |
| ETL staging | Raw copy đầy đủ trường | Minimization, TTL và quarantine |
| Cache/Redis | Dữ liệu còn qua key và snapshot | Key expiry/invalidation/restore logic |
| CDN | Response/file cache sai vùng | Purge/headers/tenant cache key |
| Search index | Bản sao raw có ID | Deindex, probe và sync correction |
| BI extract | File CSV/XLSX tải về | Export permission, recipient/retention |
| Object versions | File xóa logic nhưng version còn | Lifecycle, version inventory |
| Notebook checkpoint | Bản tạm trong workspace | Quản lý export/TTL/cleanup |
| Device/download | File ở người nhận/thiết bị | Policy/contract, không hứa thu hồi tức thì |
| Feature/vector index | Dẫn xuất gắn người | Lineage, update/delete theo scope |

### 29.1. Không “reset” deadline bằng replay

Một event `StudentCreated` năm 2024 phát lại năm 2026 **không làm mốc lưu bắt đầu lại năm 2026**. Dùng `original_event_at` và ID/version đáng tin; không dùng `ingested_at` làm trigger mặc định cho dữ liệu nghiệp vụ khi luật/mục đích chọn sự kiện gốc. Bản ETL copy phải mang **policy/lineage reference** và quyền xử lý được kiểm tra tại thời điểm copy.

## 30. Data map và retention registry làm nền để tự động hóa

Một bảng inventory thực tế nên có ít nhất:

| Cột | Ý nghĩa |
| --- | --- |
| `datasetId`/`dataClass` | Nhóm dữ liệu và mức nhạy |
| `controllerRef`/`owner` | Ai chịu trách nhiệm |
| `purposeId`/`conditionRef` | Vì sao giữ và xử lý |
| `sourceSystem`/`schemaVersion` | Nguồn có thẩm quyền |
| `triggerType`/`triggerSource` | Mốc tin cậy |
| `durationUnit`/`durationValue` | Quy tắc thời hạn, nếu định lượng |
| `deadlineCriteria` | Công thức và ranh giới lịch |
| `endAction` | Xóa/hủy/hạn chế/khử nhận dạng có đánh giá |
| `copiesDestinations` | DB, cache, backup, vendor và recipient |
| `legalRetentionRef` | Văn bản/kết luận có nguồn |
| `exceptionHoldRef` | Giới hạn giữ riêng nếu có |
| `rightsHookRef` | DSAR và consent propagation |
| `policyVersion`/`reviewAt` | Lịch rà soát và quản trị thay đổi |
| `evidenceRef` | Bằng chứng thực thi |

### 30.1. Phân biệt registry và dữ liệu cá nhân thật

Registry nên giữ **policy và metadata**, không đưa cả bảng điểm/ticket vào chỉ để tính hạn. Quy tắc có thể áp qua dataset/record references có kiểm soát. Nếu registry chứa ID người học, IP hoặc case nhạy cảm, chính nó cũng cần phân quyền, retention và xử lý quyền.

### 30.2. Một rule chưa có nguồn không được coi là hợp lệ

Các giá trị như `legalAssessmentRef: PENDING` hoặc `reviewStatus: draft` cần chặn **triển khai policy mới/cấp quyền xử lý mới**. Với dữ liệu đang tồn tại mà thiếu rule, cần mở case khắc phục do owner chịu trách nhiệm, kiểm tra nghĩa vụ và giới hạn sử dụng, **không tự xóa hoặc tự giữ vô thời hạn**.

## 31. Ví dụ YAML: retention policy theo mục đích

```yaml
policyId: retention-support-ticket-v3
status: example_not_approved
version: 3
owner:
  business: learner_support
  data: support_data_owner
  privacy: privacy_governance
scope:
  tenantMode: per_tenant
  datasetId: support_tickets
  dataClasses:
    - basic_contact
    - support_text
  excludedClasses:
    - identity_verification_document
    - payment_credential
purpose:
  id: resolve_support_case
  processingAssessmentRef: PRIVACY-REVIEW-REQUIRED
  noticeRef: NOTICE-REVIEW-REQUIRED
trigger:
  name: case_finally_closed_at
  sourceOfTruth: support_case_service
  requireVerifiedEventId: true
rule:
  type: calendar_duration_after_trigger
  duration:
    amount: 12
    unit: calendar_months
  timezone: UTC
  boundary: exclusive_at_start_of_deadline
  exampleOnly: true
  legalSourceRef: LEGAL-ASSESSMENT-PENDING
  nextReviewAt: "2027-01-01"
endOfPurpose:
  action: restrict_then_erase_as_applicable
  subjectRightsMayShorten: true
  crossPurposeRetainRequiresSeparateRule: true
  applicableHold:
    registryRef: scoped_hold_register
    noIndefiniteHold: true
copies:
  - source_support_db
  - support_search_index
  - support_attachment_bucket
  - support_analytics_mart
  - helpdesk_processor
backup:
  lifecycleRef: SUPPORT-BACKUP-POLICY
  requireRightsReapplyOnRestore: true
execution:
  actor: scoped_lifecycle_worker
  requirePolicyVersion: true
  verifyEveryDestination: true
  allowPartialStatus: true
evidence:
  classification: minimal_metadata
  storageRef: protected_lifecycle_audit
approval:
  business: pending
  privacyLegal: pending
  security: pending
```

**Mọi con số và mã ở đây là giả định đào tạo**. Khi vận hành thật phải thay `example_not_approved` và các trạng thái `pending` bằng quyết định có nguồn/đúng thẩm quyền. Một YAML dù hoàn chỉnh về cú pháp **không tạo ra căn cứ pháp lý hoặc tự bảo đảm xóa thật**.

## 32. SQL: lưu mốc, quyết định và truy vấn ứng viên đến hạn

Ví dụ dưới tập trung vào **truy vấn nhận diện ứng viên**, không cấp một lệnh xóa thô cho mọi record.

### 32.1. Mô hình quan hệ đơn giản

```sql
-- Schema minh họa, không phải migration chạy trực tiếp ở production.
CREATE TABLE governance.retention_decisions (
    decision_id          UUID PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    dataset_id           TEXT NOT NULL,
    purpose_id           TEXT NOT NULL,
    policy_id            TEXT NOT NULL,
    policy_version       INTEGER NOT NULL,
    trigger_event_ref    TEXT NOT NULL,
    trigger_at           TIMESTAMPTZ NOT NULL,
    deadline_at          TIMESTAMPTZ NOT NULL,
    state                TEXT NOT NULL,
    end_action           TEXT NOT NULL,
    updated_at           TIMESTAMPTZ NOT NULL,
    CHECK (deadline_at >= trigger_at),
    CHECK (state IN (
        'scheduled', 'restricted', 'held',
        'eligible', 'purge_running', 'partial', 'verified'
    ))
);

CREATE TABLE governance.retention_holds (
    hold_id              UUID PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    purpose_id           TEXT NOT NULL,
    scope_ref            TEXT NOT NULL,
    approval_ref         TEXT NOT NULL,
    active               BOOLEAN NOT NULL,
    review_due_at        TIMESTAMPTZ NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL
);
```

Cấu trúc thực có thể cần thêm **field scope, controller role, legal source, end-action version, destinations và hold scope theo dataset**. Một row per purpose giúp hiểu các mục đích, nhưng muốn xóa vật lý còn phải **xác minh mọi purpose/hold liên quan cùng tài nguyên** trước.

### 32.2. Query ứng viên đã đến hạn

```sql
SELECT
    r.decision_id,
    r.tenant_id,
    r.resource_ref,
    r.dataset_id,
    r.purpose_id,
    r.policy_id,
    r.policy_version,
    r.deadline_at
FROM governance.retention_decisions AS r
WHERE r.state = 'scheduled'
  AND r.deadline_at <= CURRENT_TIMESTAMP
  AND NOT EXISTS (
    SELECT 1
    FROM governance.retention_holds AS h
    WHERE h.active = TRUE
      AND h.tenant_id = r.tenant_id
      AND h.resource_ref = r.resource_ref
      AND h.purpose_id = r.purpose_id
  )
ORDER BY r.deadline_at
LIMIT 200;
```

**Cảnh báo:** Query này chỉ tìm **candidate theo một purpose**, chưa chứng minh được phép xóa vật lý. Không có hold trong bảng này cũng không có nghĩa không có nghĩa vụ pháp lý khác hay một request chưa được đồng bộ. Lifecycle orchestrator cần re-check processing eligibility, các purpose còn hiệu lực, rights, scope, tính mới của policy, row/field authorization và destinations **tại điểm chạy**.

### 32.3. Không tự cấp quyền DELETE

- Query scheduler nên có quyền đọc metadata đúng scope, không phải role superuser.
- Deletion worker cần quyền có hạn, theo dataset/tenant/action, không chung quyền `DROP SCHEMA`.
- Mỗi command có idempotency key, policy version và dấu vết.
- Dùng transaction/row lock khi thích hợp để chống job trùng, nhưng **không khóa DB vô hạn**.
- Xóa tại source không xóa cache, vendor và backup tự động.
- Không dùng `CASCADE` thiếu đánh giá vì có thể ảnh hưởng hồ sơ liên quan người khác.
- Có quy trình partial/retry và kiểm tra sau hành động.

## 33. TypeScript: tính deadline theo ngày lịch có kiểm soát

Đoạn code minh họa cách tính **calendar date** theo một trigger đã được xác minh. Không tự quyết định hoạt động xử lý hợp pháp và không trực tiếp xóa dữ liệu. Mẫu **tách tính deadline** khỏi **quyết định thực thi** để dễ kiểm thử.

```ts
type CalendarDuration =
  | { unit: "days"; amount: number }
  | { unit: "calendar_months"; amount: number }
  | { unit: "calendar_years"; amount: number };

type RetentionPolicy = {
  id: string;
  version: number;
  approved: boolean;
  datasetId: string;
  purposeId: string;
  triggerName: string;
  duration: CalendarDuration;
  action: "erase" | "review_and_restrict";
};

type VerifiedTrigger = {
  datasetId: string;
  purposeId: string;
  eventName: string;
  eventId: string;
  effectiveDateUTC: string; // YYYY-MM-DD, đã chuẩn hóa theo policy.
  verified: boolean;
};

type ScopedHold = {
  datasetId: string;
  purposeId: string;
  active: boolean;
  authorized: boolean;
};

type RetentionResult =
  | { state: "rejected"; reason: string }
  | { state: "scheduled"; deadlineUTC: string }
  | { state: "held"; deadlineUTC: string }
  | {
      state: "eligible_for_workflow";
      deadlineUTC: string;
      proposedAction: RetentionPolicy["action"];
    };

function parseDateOnly(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const [year, month, day] = value.split("-").map(Number);
  // Giới hạn phạm vi ví dụ; production phải có quy tắc thời gian đầy đủ.
  if (year < 1970 || year > 2199 || month < 1 || month > 12) {
    return null;
  }
  const date = new Date(Date.UTC(year, month - 1, day));
  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return null;
  }
  return date;
}

function formatUTCDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function addCalendarMonthsClamped(date: Date, amount: number): Date {
  const firstOfTargetMonth = new Date(
    Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + amount, 1),
  );
  const lastDayOfTargetMonth = new Date(
    Date.UTC(
      firstOfTargetMonth.getUTCFullYear(),
      firstOfTargetMonth.getUTCMonth() + 1,
      0,
    ),
  ).getUTCDate();
  const targetDay = Math.min(date.getUTCDate(), lastDayOfTargetMonth);
  return new Date(
    Date.UTC(
      firstOfTargetMonth.getUTCFullYear(),
      firstOfTargetMonth.getUTCMonth(),
      targetDay,
    ),
  );
}

function addDuration(date: Date, duration: CalendarDuration): Date | null {
  const { amount } = duration;
  if (!Number.isSafeInteger(amount) || amount <= 0 || amount > 1200) {
    return null;
  }
  switch (duration.unit) {
    case "days": {
      const result = new Date(date.getTime());
      result.setUTCDate(result.getUTCDate() + amount);
      return result;
    }
    case "calendar_months":
      return addCalendarMonthsClamped(date, amount);
    case "calendar_years":
      return addCalendarMonthsClamped(date, amount * 12);
  }
}

function evaluateRetention(
  policy: RetentionPolicy,
  trigger: VerifiedTrigger,
  scopedHold: ScopedHold | null,
  todayUTC: string,
): RetentionResult {
  if (!policy.approved || !trigger.verified || !trigger.eventId) {
    return { state: "rejected", reason: "unverified_policy_or_event" };
  }
  if (
    policy.datasetId !== trigger.datasetId ||
    policy.purposeId !== trigger.purposeId ||
    policy.triggerName !== trigger.eventName
  ) {
    return { state: "rejected", reason: "trigger_scope_mismatch" };
  }

  const start = parseDateOnly(trigger.effectiveDateUTC);
  const today = parseDateOnly(todayUTC);
  if (!start || !today) {
    return { state: "rejected", reason: "invalid_calendar_date" };
  }

  const end = addDuration(start, policy.duration);
  if (!end) return { state: "rejected", reason: "invalid_duration" };
  const deadlineUTC = formatUTCDate(end);

  const holdApplies =
    !!scopedHold &&
    scopedHold.authorized &&
    scopedHold.active &&
    scopedHold.datasetId === policy.datasetId &&
    scopedHold.purposeId === policy.purposeId;

  if (holdApplies) return { state: "held", deadlineUTC };
  if (today.getTime() < end.getTime()) {
    return { state: "scheduled", deadlineUTC };
  }
  return {
    state: "eligible_for_workflow",
    deadlineUTC,
    proposedAction: policy.action,
  };
}
```

### 33.1. Mô hình code chưa bao gồm những gì?

- Đây là **date-only UTC**, không phải luật tính hạn theo timezone/quy tắc tài chính của mọi khu vực. Production cần chuyển mốc pháp lý sang cutoff đã duyệt, tránh nhầm **ngày lịch** (`calendar date`) với **thời điểm chính xác** (`instant`).
- Hàm không biết **tập dữ liệu thực có các mục đích khác còn hiệu lực không**. Kết quả `eligible_for_workflow` **không là quyền xóa vật lý**.
- `scopedHold = null` chỉ an toàn nếu registry hold đã được truy vấn đầy đủ từ nguồn tin cậy; không được mặc định không có hold vì dịch vụ hết kết nối.
- Không có logic consent, rights, statutory minimum/maximum, controller role, vendor, backup hay collision record. Những thông tin đó phải được kiểm soát ở workflow.
- `approved`/`verified` phải do **backend registry/source-of-truth** cung cấp, không từ JSON client.
- Có giới hạn giả lập năm và duration để test; không áp vào chính sách pháp lý chưa review.
- Một rule dùng `calendar_years` khác “365 ngày” về leap day và ngày cuối tháng.
- Khi rút consent hoặc có lệnh xử lý quyền sớm, purpose gate có thể chặn **trước deadline**.
- Trigger bị sửa sau khi rule có hiệu lực phải có audit và xác minh; không tự lấy update timestamp làm mốc mới.

### 33.2. Chính sách thiếu trigger không được giữ vô hạn

Một tài khoản chưa có `account_closed_at` không thể tính deadline theo rule đóng tài khoản; nhưng phải có **review date hoặc tín hiệu bất thường** phù hợp để tìm những hồ sơ bị bỏ quên. Khi event thiếu hoặc lỗi, đưa case sang **pending review**, giới hạn quyền tùy điều kiện, không tự kéo dài 100 năm hoặc chọn ngày hiện tại làm trigger.

## 34. Vitest: kiểm tra deadline, scope, legal hold và ngày lịch

Các ví dụ dưới đây có thể dùng làm khởi điểm cho test trong dự án TypeScript; **chưa được chạy trong repository**.

```ts
import { describe, expect, it } from "vitest";

const policy: RetentionPolicy = {
  id: "support-demo",
  version: 1,
  approved: true,
  datasetId: "support_ticket",
  purposeId: "resolve_case",
  triggerName: "case_closed",
  duration: { unit: "calendar_months", amount: 1 },
  action: "review_and_restrict",
};

const trigger: VerifiedTrigger = {
  datasetId: "support_ticket",
  purposeId: "resolve_case",
  eventName: "case_closed",
  eventId: "evt-001",
  effectiveDateUTC: "2026-01-31",
  verified: true,
};

describe("retention deadline evaluator", () => {
  it("clamps January 31 to February 28 in 2026", () => {
    expect(evaluateRetention(policy, trigger, null, "2026-02-27"))
      .toEqual({ state: "scheduled", deadlineUTC: "2026-02-28" });
    expect(evaluateRetention(policy, trigger, null, "2026-02-28"))
      .toEqual({
        state: "eligible_for_workflow",
        deadlineUTC: "2026-02-28",
        proposedAction: "review_and_restrict",
      });
  });

  it("handles leap years without using 365 days as a year", () => {
    expect(evaluateRetention(
      {
        ...policy,
        duration: { unit: "calendar_years", amount: 1 },
      },
      { ...trigger, effectiveDateUTC: "2024-02-29" },
      null,
      "2025-02-28",
    )).toMatchObject({
      state: "eligible_for_workflow",
      deadlineUTC: "2025-02-28",
    });
  });

  it("does not accept another purpose or dataset", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, purposeId: "marketing" },
      null,
      "2026-03-01",
    )).toEqual({
      state: "rejected",
      reason: "trigger_scope_mismatch",
    });
  });

  it("denies unverified input and inactive policy", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, verified: false },
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
    expect(evaluateRetention(
      { ...policy, approved: false },
      trigger,
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
  });

  it("recognizes a scoped authorized hold", () => {
    expect(evaluateRetention(
      policy,
      trigger,
      {
        datasetId: "support_ticket",
        purposeId: "resolve_case",
        active: true,
        authorized: true,
      },
      "2026-03-10",
    )).toEqual({ state: "held", deadlineUTC: "2026-02-28" });
  });

  it("does not expand a hold from another purpose", () => {
    expect(evaluateRetention(
      policy,
      trigger,
      {
        datasetId: "support_ticket",
        purposeId: "marketing",
        active: true,
        authorized: true,
      },
      "2026-03-10",
    )).toMatchObject({ state: "eligible_for_workflow" });
  });

  it("rejects invalid calendar values", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, effectiveDateUTC: "2026-02-30" },
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
  });

  it("does not automatically extend deadline on re-ingestion", () => {
    expect(evaluateRetention(
      policy,
      trigger, // original event remains Jan 31
      null,
      "2026-03-01",
    )).toMatchObject({
      state: "eligible_for_workflow",
      deadlineUTC: "2026-02-28",
    });
  });
});
```

**Tính toán minh họa cần được kiểm tra tích hợp** với chính sách pháp lý, database và job thật. Một unit test về ngày đúng không chứng minh các replica, vendor hoặc backup đã được xử lý; cũng không bảo đảm mốc ngày của nước khác đúng khi yêu cầu dùng timezone địa phương.

## 35. Lifecycle orchestrator: từ “đã đến hạn” đến “đã xử lý”

Một retention engine không nên gộp mọi việc vào cron `DELETE FROM data WHERE created_at < now() - interval 'X days'`. Công việc phải qua **quyết định có thẩm quyền, thực thi theo scope, đối soát và trạng thái từng nơi**.

### 35.1. Luồng đề xuất

```mermaid
flowchart TD
    A["Approved retention rules + verified trigger events"] --> B["Compute deadline + purpose-specific decision"]
    B --> C["Candidate scheduler"]
    C --> D{"Re-check policy, rights, holds, other purposes?"}
    D -->|"Incomplete/unknown"| X["Stop, restricted or needs review"]
    D -->|"Not yet due"| S["Scheduled; review again"]
    D -->|"Eligible scoped subset"| E["Authorized lifecycle command"]
    E --> F1["OLTP / source"]
    E --> F2["Cache / search / CDN"]
    E --> F3["Warehouse / AI features"]
    E --> F4["Temporary exports / object versions"]
    E --> F5["Processor / subprocessor"]
    E --> F6["Backup restoration controls"]
    F1 --> G["Reconcile command+scope+destination"]
    F2 --> G
    F3 --> G
    F4 --> G
    F5 --> G
    F6 --> G
    G --> H{"Required actions verified?"}
    H -->|"No"| I["Partial/failure: retry and owner"]
    I --> D
    H -->|"Yes"| J["Verified completion for approved scope"]
```

### 35.2. Yêu cầu với command

Một lệnh cần các trường: `commandId`, `tenantId`, `resourceRef`, `dataClass`, `purposeId`, `ruleId`, `policyVersion`, `sourceTriggerId`, `deadlineAt`, `action`, `approvedScopeDigest`, `createdAt` và `expiresAt` khi có. Tất cả thuộc tính phê duyệt phải từ **registry phía server**, không từ client.

- Chống trùng bằng idempotency key với scope và version.
- Kiểm tra lại **điều kiện hiện hành ở điểm dùng** trước khi xóa/đưa vào kho hạn chế.
- Từ chối nếu policy thay đổi nhưng job cũ chưa được reconciled.
- Không cho job ở tenant A đổi thành tenant B qua một biến message.
- Không để consumer tự thay thao tác từ restrict sang hard delete.
- Giới hạn batch/chunk, rate và quyền truy cập dữ liệu.
- Chỉ đánh dấu `verified` khi có evidence cho mọi đích thuộc phạm vi cần xử lý.
- Những bản không thể xử lý ngay phải vào **exception register** có owner và deadline, không biến mất khỏi báo cáo.

### 35.3. Không xóa vật lý khi còn purpose hợp lệ khác

Nếu một record còn phục vụ chứng từ học vụ, lifecycle service có thể chỉ **xóa bản sao analytics hoặc chặn mục đích marketing**, không xóa nguồn chứng từ. Xóa vật lý cần quyết định liên kết **toàn bộ purpose scope** và nghĩa vụ liên quan. **Tính đến hạn của một purpose ≠ quyền DELETE tất cả bản ghi**.

## 36. Governance, theo dõi và xử lý ngoại lệ

Một policy retention chỉ đáng tin khi có người chịu trách nhiệm, mốc rà soát và cơ chế phát hiện drift.

### 36.1. Ai làm gì?

| Vai trò | Trách nhiệm |
| --- | --- |
| Product/purpose owner | Giải thích nhu cầu giữ, mốc kết thúc mục đích |
| Data owner | Xác nhận dataset, fields, lineage và source-of-truth |
| Privacy/Legal | Đối chiếu quy định, căn cứ, quyền chủ thể, điều kiện giữ và ngoại lệ |
| Records manager (nếu có) | Hồ sơ lưu trữ chuyên ngành, retention schedule |
| Security | Quyền hạn, key, storage, log và giảm rủi ro |
| Engineering | Trigger, policy engine, cleanup và API/DB |
| Data/AI | Raw/aggregate, feature, embeddings, outputs và TTL |
| SRE/Operations | Backup rotation, restore guard, job reliability |
| Vendor owner/Procurement | DPA, subprocessor, export/delete attestations |
| DSAR/Support | Handoff quyền và phản hồi trung thực |
| QA | Negative tests, boundary dates, test runtime |
| Management | Giải quyết rủi ro, thiếu khả năng kỹ thuật và ưu tiên nguồn lực |

### 36.2. Chính sách thay đổi không được “âm thầm gia hạn”

Một thay đổi từ 30 lên 180 ngày **không phải đơn thuần cấu hình hạ tầng**. Cần:

1. Ghi lý do/mục đích và tập dữ liệu bị ảnh hưởng.
2. Đối chiếu cơ sở pháp lý, hợp đồng, notice và quyền.
3. Rà dữ liệu đã đến hạn hoặc đã được xử lý; **không tự khôi phục dữ liệu đã xóa**.
4. Xem ảnh hưởng tới processor, exports, backup và AI features.
5. Phê duyệt với owner phù hợp, có policy version và effective date.
6. Cập nhật code/schedule, test, monitoring và hồ sơ giải trình.
7. Xem có cần thông báo/cập nhật hồ sơ đánh giá tác động hay không.
8. Khi giảm thời hạn, có lộ trình xử lý dữ liệu **đã quá hạn** và hạn khắc phục.

**Không thực hiện change bằng cách UPDATE mọi `retention_until` lên một ngày xa hơn rồi báo policy đã hợp lệ.**

### 36.3. Chỉ số vận hành có ích

| Chỉ số | Ý nghĩa | Cảnh báo diễn giải |
| --- | --- | --- |
| % datasets có retention policy được duyệt | Mức phủ chính sách | Registry có thể thiếu bản sao thực |
| % records có trigger hợp lệ | Chất lượng mốc thời gian | Không tính từ ingested time mặc định |
| Số bản ghi đến hạn chờ xử lý | Độ trễ job | Phải phân loại hold và lỗi |
| % purge commands reconciled | Mức xác minh thực thi | Không dùng “job queued” thay hoàn tất |
| Số hold quá hạn review | Rủi ro giữ vô hạn | Không tự xóa hồ sơ có nghĩa vụ thật |
| Số vendor chưa trả ACK | Khoảng trống bên nhận | HTTP 200 không là deletion evidence |
| Tuổi bản tạm, DLQ và cache | Phát hiện dữ liệu sống ngoài scope | Dung lượng nhỏ vẫn có thể nhạy cảm |
| Số backup restore drills có rights replay PASS | Đánh giá phục hồi đúng quyền | Restore thành công kỹ thuật chưa đủ |
| Số policy thay đổi không có approval | Phát hiện drift | Mục tiêu là 0 nhưng cần audit thật |
| Số dataset bị gắn “unknown retention” | Lỗ hổng inventory | Không coi unknown là unlimited |
| Tỷ lệ xóa sớm ngoài scope bị chặn | Ngăn mất dữ liệu hợp lệ | Không lấy tỷ lệ deny làm KPI duy nhất |
| Thời gian giải quyết ngoại lệ | Khả năng quản lý backlog | Không auto close để đẹp số liệu |

### 36.4. Bằng chứng cần giữ ít dữ liệu

Có thể lưu **decision ID, policy version, resource ref có bảo vệ, tenant/purpose, command ID, thời điểm, actor/service, số lượng, trạng thái từng đích, lý do/hold ref**. Không cần chép toàn bộ hồ sơ học viên hay tệp bài nộp vào audit log. **Bằng chứng xóa cũng có retention và quyền riêng**; không mặc định giữ vô hạn.

## 37. Ma trận kiểm thử xác định và thực thi retention period

Bộ kiểm thử dưới đây dùng **dữ liệu giả lập**, ít nhất hai tenant, nhiều mục đích và các sự kiện đến không đúng thứ tự. Những con số trong fixture là minh họa, **không phải thời hạn pháp luật**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| RET-01 | Không có purpose cho dataset chứa PII | Không cho policy mặc định “giữ mãi” |
| RET-02 | Có mục đích nhưng không có owner | Chặn phê duyệt, gán người khắc phục |
| RET-03 | Policy đặt `legalRef=unknown` | Không coi policy được duyệt |
| RET-04 | Vận hành muốn kéo dài thời hạn vì storage rẻ | Review mục đích/căn cứ, không tự tăng |
| RET-05 | Một bảng có email, điểm và consent với các mục đích khác | Tách trường/record hoặc phân quyền theo purpose |
| RET-06 | File export được tạo 10/04 08:30Z, rule 7 ngày | Deadline chính xác 17/04 08:30Z |
| RET-07 | Ticket đóng 31/01, rule một tháng lịch | Clamp đến 28/02 ở năm thường |
| RET-08 | Ticket đóng 31/01 năm nhuận, rule một tháng lịch | Clamp đến 29/02 năm nhuận |
| RET-09 | Trigger 29/02/2024, cộng một năm lịch | Đúng rule cuối tháng đã duyệt |
| RET-10 | Lấy 365 ngày thay cho một năm lịch | Boundary regression phát hiện |
| RET-11 | Quy định tính từ cuối năm tài chính, code dùng created_at | Test fail do sai trigger |
| RET-12 | Event có timestamp không hợp lệ 2026-02-30 | Reject và yêu cầu xác minh |
| RET-13 | Event từ client tự chỉnh ngày hoàn tất khóa | Không dùng làm nguồn thời hạn |
| RET-14 | Không có trigger vì hồ sơ chưa kết thúc | Awaiting trigger với review, không giữ vô hạn không kiểm soát |
| RET-15 | Replay event năm 2024 được ingest năm 2026 | Không reset mốc gốc |
| RET-16 | Một lần đọc/đăng nhập làm cập nhật `updated_at` | Không tự gia hạn thời hạn học vụ |
| RET-17 | Người học khóa A đã xong, khóa B còn mở | Không kéo dài bản sao khóa A nếu không có căn cứ |
| RET-18 | Token hết hiệu lực nhưng session vẫn được phục vụ | Revocation/use gate chặn đúng mốc |
| RET-19 | Rule dùng giờ UTC nhưng nghĩa vụ quy định ngày địa phương | Timezone/cutoff conversion phải được duyệt |
| RET-20 | Data source có hai timestamp mâu thuẫn | Reject/đối soát nguồn có thẩm quyền |
| RET-21 | Một purpose hết hạn, purpose B vẫn cần giữ một phần | Ngừng A, chỉ giữ tối thiểu B |
| RET-22 | Công thức `MAX(A,B)` cho phép marketing dùng dữ liệu tới hạn B | Purpose gate deny |
| RET-23 | Chủ thể rút consent tiếp thị trước deadline marketing | Ngừng processing phụ thuộc consent phù hợp |
| RET-24 | Rút consent tiếp thị nhưng phải giữ chứng từ học vụ hợp lệ | Không xóa nhầm bản chứng từ |
| RET-25 | Withdrawal event đến sau batch đã queue | Worker recheck trạng thái hiện hành |
| RET-26 | Snapshot cũ khôi phục `consent=true` | Rights version guard chặn |
| RET-27 | Yêu cầu xóa hợp lệ đến trước scheduled deadline | Tái đánh giá sớm, không từ chối chỉ vì chưa hết hạn |
| RET-28 | Yêu cầu xóa liên quan bài nhóm nhiều người | Phân loại quyền/người thứ ba, không xóa mù |
| RET-29 | Yêu cầu từ người đại diện chưa xác minh thẩm quyền | Không tiết lộ hoặc xóa trước xác minh |
| RET-30 | Chủ thể được quyền hạn chế một mục đích nhưng hold giữ bằng chứng | Hạn chế mục đích thường, giữ phần có căn cứ |
| RET-31 | Hold không có scope, chỉ ghi “all tenant” | Không chấp nhận làm ngoại lệ tự động |
| RET-32 | Hold có deadline review đã qua | Escalation review, không auto kéo dài |
| RET-33 | Hold được giải tỏa sau deadline gốc | Tái đánh giá và xử lý, không reset clock |
| RET-34 | Hold của một người được áp cho người khác | Tenant/subject/record scope chặn |
| RET-35 | Legal requirement áp vào hóa đơn, engine giữ cả raw browsing events | Classification/purpose test fail |
| RET-36 | Dữ liệu thanh toán thô được giữ vì cần hóa đơn | Minimization/segregation review fail |
| RET-37 | Bản nháp bài làm bị giữ như chứng chỉ đã cấp | Rule classification fail |
| RET-38 | Điểm được đính chính nhưng analytics còn bản cũ | Correction propagation kiểm tra |
| RET-39 | File xác minh danh tính trong ticket bị giữ cùng thời hạn metadata | Field/attachment-specific review |
| RET-40 | Ticket reopen vô căn cứ để kéo dài retention | Event authorization và review |
| RET-41 | Error log chứa full API token và email | Data minimization/redaction test fail |
| RET-42 | Một incident gắn hold cho mọi log toàn công ty | Giảm scope tới dữ liệu cần thiết |
| RET-43 | Raw event đã aggregate nhưng còn copy thô ngoài hạn | Expiry/lineage detect |
| RET-44 | Aggregate nhóm một học viên bị gọi là dữ liệu ẩn danh | Disclosure/linkability review fail |
| RET-45 | Feature/vector store còn profile sau kết thúc mục đích | Rights/retention propagation |
| RET-46 | AI vendor nói đã “untrain” mà không có phương pháp/bằng chứng | Review trạng thái, không auto verify |
| RET-47 | Analytics copy có `ingested_at` mới và kéo dài retention | Preserve original trigger/source version |
| RET-48 | Subprocessor lưu contact sau khi processor chính xóa | Vendor branch còn partial |
| RET-49 | Vendor trả HTTP 200 khi nhận delete request | Không đánh dấu complete |
| RET-50 | Signed URL hết hạn nhưng file export còn | Object cleanup và storage version check |
| RET-51 | Cache còn hồ sơ đã quá hạn sau khi source xóa | Cache invalidation/probe |
| RET-52 | Search index trả kết quả sau xóa nguồn | Index cleanup/reconciliation |
| RET-53 | DLQ giữ full payload PII không TTL | Retention exception và cleanup |
| RET-54 | Event broker replay khôi phục bản đã xóa | Point-of-use rights/purpose gate |
| RET-55 | Backup restore trước khi áp rights ledger | Không serving cho tới khi replay verified |
| RET-56 | Immutable backup chưa hết kỳ | Có rule, isolation/expiry/owner, không báo xóa hết |
| RET-57 | Xóa KMS key chung nhiều tenant | Không ảnh hưởng dữ liệu tenant khác |
| RET-58 | Cryptographic erase nhưng plaintext export còn | Không xác nhận sanitization toàn scope |
| RET-59 | Job chạy DELETE cho một purpose, record còn purpose B | No physical delete without full scope review |
| RET-60 | Lệnh xóa thiếu tenant filter | Authorization gate chặn |
| RET-61 | Worker nhận lệnh hết hạn/khác policy version | Từ chối/re-evaluate |
| RET-62 | Job retry cùng command ID | Idempotent, không xóa nhầm |
| RET-63 | Job thành công OLTP nhưng vendor thất bại | Workflow partial và owner |
| RET-64 | Cleanup job quá hạn mà báo “completed” khi mới queued | Evidence trạng thái chính xác |
| RET-65 | Policy update kéo dài retention trên dữ liệu đã xóa | Không khôi phục bản đã xử lý |
| RET-66 | Policy update ngắn hơn nhưng backlog không được quét | Catch-up schedule và kiểm soát |
| RET-67 | Export file trên laptop nhân viên không nằm data map | Data inventory/egress review |
| RET-68 | RLS chỉ bảo vệ DB nhưng storage bucket public | Runtime/ACL integration test fail |
| RET-69 | Một dataset có legal hold ở tenant A, tenant B hết hạn | Không chặn/xóa chéo tenant |
| RET-70 | Audit log chứa full hồ sơ học viên để chứng minh xóa | Audit minimization fail |
| RET-71 | Backup policy được đổi không qua data owner/privacy review | Change-control gate |
| RET-72 | Nhân viên tự chỉnh retention deadline đến năm 2100 | Chặn policy mutation trái thẩm quyền |
| RET-73 | Rule liên quan trẻ em được áp như ordinary dataset | Data class/age-policy review |
| RET-74 | Deadline đến vào ngày DST ở vùng khác | Timezone/instant test theo jurisdiction |
| RET-75 | Processor cũ hết hợp đồng nhưng vẫn nhận dữ liệu mới | Connector offboarding gate |
| RET-76 | Vendor độc lập có nghĩa vụ giữ phần riêng nhưng bị ra lệnh xóa hết | Phân đúng vai trò và xử lý scope |
| RET-77 | Dataset có status `unknown_retention` nhưng không ai review | Alert + accountable owner |
| RET-78 | Sau xóa, hệ thống BI giữ file snapshot cũ | Export/cache lifecycle test |
| RET-79 | Mọi unit test pass nhưng object versions còn PII | Integration/version inventory phát hiện |
| RET-80 | Trạng thái verified khi còn một đích pending | Workflow closure gate chặn |

### 37.1. Test case cần evidence gì?

Mỗi trường hợp cần **data class, tenant, purpose, owner, policy/version, trigger event, source timestamp, calendar rule, legal reference, expected deadline, quyền/hold state, hành động thực tế, destinations, outcome và proof**. Với test liên quan luật, xác định **câu hỏi pháp lý đang được thử**, không giả vờ assert của code chứng minh nghĩa vụ đã đủ.

### 37.2. Không chỉ unit test

- **Unit:** tính ngày, calendar, scope, action state.
- **Contract/schema:** field/purpose/trigger/owner của data map.
- **API:** object-level, tenant, request rights/consent.
- **Storage:** TTL, object versions, ACL, KMS, replication.
- **ETL/BI:** raw/derived retention, search/cache và exports.
- **Queue:** retry, DLQ, replay, idempotency.
- **Vendor:** callback/attestation và khả năng xử lý quyền.
- **Restore drill:** áp dụng lại quyết định sau snapshot.
- **Incident/tabletop:** hold, nhu cầu chứng cứ, khiếu nại.
- **Production monitoring:** backlog, policy drift, quá hạn thật.

**Chỉ chạy test phù hợp phạm vi được phép với dữ liệu giả hoặc dữ liệu đã được phê duyệt sử dụng**, tránh tạo rò rỉ trong chính bài kiểm thử.

## 38. Case study: quyết định retention cho nền tảng học nhiều trường

### 38.1. Bối cảnh

Nền tảng A cung cấp đào tạo cho Trường X và Y. Một học viên có thể học đồng thời ở hai trường. Các hệ thống:

- `identity_db`: tài khoản, email và sự kiện đăng nhập;
- `learning_db`: tiến độ, ghi danh, bài nộp và điểm;
- `certificate_service`: chứng chỉ đã cấp, đính chính/thu hồi;
- `support_crm`: ticket, attachment và các ghi chú;
- `billing_provider`: giao dịch và chứng từ;
- `event_broker`: học tập, consent và lifecycle events;
- `analytics_warehouse`: raw events, dashboard, tính năng cá nhân;
- `ai_feature_store`: feature dự đoán học viên cần trợ giúp;
- `marketing_vendor`: danh sách nhận email theo lựa chọn;
- `object_storage`: CSV export, bài nộp và file tạm;
- `backup_archive`: snapshot và log phục hồi;
- `rights_service`: yêu cầu của chủ thể, trạng thái hạn chế/xóa.

Hiện tại:

1. Mọi bảng đều được gắn `retention=5y` tính từ `created_at`.
2. Mỗi lần học viên đăng nhập, toàn bộ hồ sơ bị cập nhật `updated_at`.
3. Một vendor marketing giữ contact sau khi học viên rút đồng ý.
4. Backup phục hồi hồ sơ đã xóa trước đó.
5. Đội phân tích giữ raw events để “có thể huấn luyện AI”.
6. Hệ thống dùng cùng chính sách cho lớp trẻ em và lớp người lớn.
7. Support được quyền xóa nhanh hồ sơ nhưng chưa có kiểm tra hold/nghĩa vụ chứng chỉ.

**Mục tiêu:** xây chính sách retention đúng scope mà không làm mất dữ liệu bắt buộc cần giữ, không gia hạn ngoài căn cứ và không tái khởi động mục đích đã ngừng.

### 38.2. Phân loại theo mục đích trước khi chọn hạn

| Nhóm/luồng | Mục đích | Trigger cần xác định | Quyết định mẫu |
| --- | --- | --- | --- |
| Tài khoản đang học | Cung cấp dịch vụ | Account/enrollment state | Giữ dữ liệu cần cho tài khoản trong phạm vi hợp lệ |
| Bài nộp nháp | Soạn nội dung | Draft lifecycle | Hạn ngắn riêng, không mặc định theo chứng chỉ |
| Điểm đã xác nhận | Học vụ/chứng chỉ | Finalization/correction event | Đối chiếu luật/tài liệu ngành trước khi đặt duration |
| Chứng chỉ | Xác nhận kết quả | Issue/revoke event | Rule riêng theo điều kiện thực tế |
| Ticket đã đóng | Hỗ trợ | Finally closed event | Có thể minh họa rule theo tháng + attachment riêng |
| Invoice | Kế toán/thanh toán | Mốc chứng từ/kỳ luật quy định | Không chọn số năm tùy ý |
| Routine log | Vận hành/bảo mật | Event UTC timestamp | Có thể giữ ngắn hơn học vụ, giảm payload |
| Marketing profile | Chiến dịch hợp lệ | Campaign/purpose/rights state | Dừng khi điều kiện hết, không reset khi vendor đổi |
| Raw analytics | Chỉ số chất lượng | Event timestamp | Aggregate rồi xóa raw theo rule |
| AI feature | Hỗ trợ theo mục đích được duyệt | Feature validity/purpose end | Review model output và provenance |
| Export tạm | Cung cấp file | Export ready/download policy | TTL rất rõ và cleanup có bằng chứng |
| Backup | Phục hồi | Snapshot timestamp | Rotation và rights replay, không coi là nguồn dùng |

### 38.3. Ba tình huống phải phân giải

**Tình huống A — học viên X đóng tài khoản nhưng còn chứng chỉ.** Ngừng xử lý tài khoản khi điều kiện hết, xóa/giảm các trường không còn cần; giữ **phần chứng từ hợp lệ và dữ liệu tối thiểu** nếu văn bản/điều kiện được xác minh, giới hạn quyền. Không chọn “xóa tất cả” hoặc “giữ toàn bộ hồ sơ” chỉ vì một loại dữ liệu còn cần.

**Tình huống B — học viên rút consent marketing trong lúc event cũ còn ở queue.** Ghi quyền theo mục đích, phát trạng thái tới vendor và CRM, worker kiểm tra tại điểm gửi, đối soát bản copy trong warehouse/feature theo scope. Nếu phần suppression marker cần thiết/được phép giữ, tách data class và retention của marker; không tiếp tục dùng hồ sơ marketing.

**Tình huống C — restore backup để xử lý sự cố.** Khôi phục vào vùng chưa serving, phát lại sự kiện sau snapshot gồm correction, withdrawal, erasure, restriction; kiểm tra trạng thái theo tenant/purpose rồi mới mở API. Không để snapshot 2025 tái tạo dữ liệu bị xử lý hợp lệ trong năm 2026.

### 38.4. Ma trận chấp nhận

Nhóm vận hành chỉ kết luận retention triển khai đúng khi có:

1. Data map chỉ rõ nguồn/bản sao và owner.
2. Legal/business review cho điểm/chứng chỉ/invoice, không dùng số giả định.
3. Trigger tin cậy, đủ sự kiện, không reset vì read/ETL/replay.
4. Bảng policy theo purpose/tenant/data class, trường hợp nhiều mục đích được tách.
5. Quyền/hold/consent gate ở điểm xử lý.
6. Trạng thái backup/processor/subprocessor và lịch đánh giá phần dư.
7. Cleanup tạm/log theo scope và không để quyền export tự mở.
8. Test cuối tháng, năm nhuận, DST khi áp dụng, event đến muộn.
9. Test xóa sớm theo quyền và ngăn xóa nhầm chứng từ.
10. Test restore làm rights replay trước khi phục vụ.
11. Đối soát thực thi với partial/verified rõ ràng.
12. Notice và hồ sơ giải trình thống nhất với quy tắc thật.

### 38.5. Lộ trình khả thi

**Giai đoạn 1:** khóa việc tạo thêm raw copy không cần, lập inventory theo purpose và xem log/exports nguy cơ cao.

**Giai đoạn 2:** thiết kế data contracts và retention policy registry có owner, legal source, version; bổ sung trigger events tin cậy.

**Giai đoạn 3:** triển khai job theo *candidate → eligibility → scoped action → reconciliation* trên subset bằng dữ liệu giả, không chạy bulk delete bất ngờ.

**Giai đoạn 4:** mở rộng cache, BI, vendor, backup/restore và DSAR propagation; theo dõi exception tồn tại.

**Giai đoạn 5:** review định kỳ, phát hiện schema/purpose drift, điều chỉnh khi luật/điều kiện đổi và liên tục kiểm thử restore.

## 39. Phản mẫu phổ biến

| Phản mẫu | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| “Mọi dữ liệu giữ 5 năm” | Không theo mục đích hoặc nghĩa vụ riêng | Matrix theo data class/purpose |
| “Không có ngày hết hạn thì giữ mãi” | Thiếu trigger/review | Pending + owner + review |
| “Lấy `created_at` cho mọi loại” | Sai mốc hợp đồng/khóa/kỳ | Source-of-truth trigger |
| “Lấy `updated_at` để reset TTL” | Mọi lần đọc/sửa gia hạn sai | Tách trigger và update |
| “Tháng = 30 ngày, năm = 365 ngày” | Sai calendar/luật | Quy tắc thời gian rõ |
| “GDPR quy định mọi hồ sơ 5 năm” | Không có mặc định chung như vậy | Đối chiếu Điều 5 và nguồn cụ thể |
| “Luật Việt Nam bắt mọi dữ liệu xóa sau N ngày” | Khái quát sai các trường hợp | Đọc điều khoản và ngành |
| “Nghiên cứu thì giữ vô hạn” | Ngoại lệ có điều kiện, không tự cấp | Review Art89 và pháp luật áp dụng |
| “Đồng ý còn hiệu lực thì giữ mãi” | Purpose/minimization vẫn áp dụng | Necessity + retention review |
| “Rút consent thì xóa cả hóa đơn” | Có thể còn nghĩa vụ hợp lệ khác | Purpose-specific action |
| “Bản ghi có hold nên AI vẫn được dùng” | Hold không cho purpose mới | Restricted storage/access |
| “Hold không cần hạn review” | Tạo lưu vô hạn | Owner và re-evaluation |
| “Xóa DB chính là xóa xong” | Cache/vendor/backup còn | Deletion graph |
| “Dữ liệu được hash là không còn cá nhân” | Có thể liên kết nhận diện | Reidentification assessment |
| “Backup giữ bao lâu cũng được vì an toàn” | Thiếu mục đích/lifecycle | Isolate, rotation, restore controls |
| “Restore chạy trực tiếp production” | Hồi sinh dữ liệu/quyền cũ | Quarantine + rights replay |
| “GDPR Điều 17 luôn cho xóa ngay tất cả” | Quyền có điều kiện và ngoại lệ | Per-scope legal review |
| “Tự động xóa mọi record quá hạn theo SQL” | Có thể xóa nhầm nghĩa vụ/purpose | Eligibility + orchestrator |
| “Job queued nghĩa là deleted” | Chưa xác minh kết quả | Per-destination evidence |
| “Vendor nói done nghĩa là đủ” | Thiếu scope và subprocessor | Attestations và kiểm chứng |
| “Logs không phải PII” | IP/tokens/payload có thể liên kết | Classification + minimization |
| “Retention audit thì giữ vĩnh viễn” | Tạo kho dữ liệu mới | Retention cho evidence |
| “Dùng số liệu năm trước cho AI vì DB còn giữ” | Lẫn lưu giữ với phép sử dụng | Processing purpose gate |
| “Thay policy mà không test” | Drift, xóa sớm/giữ lâu | Change control/regression |
| “Một tenant còn dùng nên tenant khác giữ theo” | Rò rỉ và kéo dài sai phạm vi | Scoped tenant policies |

## 40. Checklist xác định retention period

- [ ] Xác định mục đích/điều kiện xử lý và loại dữ liệu theo từng nhóm/tenant.
- [ ] Đối chiếu đúng luật, văn bản ngành, hợp đồng và nghĩa vụ cụ thể.
- [ ] Không áp một con số chung cho mọi dataset hoặc sao chép số giả định.
- [ ] Có nguồn/owner cho từng duration, trigger, exception và end action.
- [ ] Xác định dữ liệu có cần định danh hay có thể giảm/aggregate/khử nhận dạng phù hợp.
- [ ] Tách retention của tài khoản, điểm, chứng chỉ, ticket, attachment, log, invoice, analytics.
- [ ] Không tự giữ dữ liệu nhạy cảm/trẻ em theo retention mặc định của record thường.
- [ ] Gắn trigger đáng tin: ngày kết thúc dịch vụ, đóng case, chốt kỳ, snapshot, event.
- [ ] Ghi đúng timezone, lịch, inclusive/exclusive, leap year và cuối tháng.
- [ ] Không dùng `updated_at`/`ingested_at` để reset deadline tùy tiện.
- [ ] Policy có version, thời điểm hiệu lực, người phê duyệt và lần review kế tiếp.
- [ ] Có trạng thái pending khi thiếu trigger/source/legal assessment, không tự giữ vô hạn.
- [ ] Tách quyền **giữ** khỏi quyền **sử dụng** theo từng mục đích.
- [ ] Có handling cho consent withdrawal, objection, restriction, rectification và erasure.
- [ ] Có scoped legal hold/retention exception, review date, mục đích giới hạn.
- [ ] Khi hold kết thúc, tính lại deadline gốc, không tự cộng lại thời hạn.
- [ ] Không xóa vật lý nếu một scope hợp lệ khác vẫn cần giữ một phần.
- [ ] Không giữ thêm trường/bản sao không cần chỉ vì có một nghĩa vụ khác.
- [ ] Lập data map với source, cache, index, event, staging, BI, AI, export, vendor, backup.
- [ ] Những bản ở processor/subprocessor có hợp đồng và lifecycle rõ.
- [ ] Export/download files có hạn sử dụng và cleanup đúng nơi.
- [ ] Event/replay/backfill kiểm tra rights/purpose state tại điểm dùng.
- [ ] Restore áp dụng lại rights/deletion/correction trước serving.
- [ ] Cache/CDN/search/warehouse phải có TTL/invalidation hoặc tương đương.
- [ ] Deletion workflow có authorization riêng, idempotency, scope và retry.
- [ ] Quyền technical admin/DBA không tự cho phép đổi retention.
- [ ] Mọi lệnh purge có policy/trigger version, reason, evidence và kết quả từng đích.
- [ ] Không đánh dấu hoàn tất khi còn pending vendor/backup/processor phải xử lý.
- [ ] Audit tối thiểu, không chép hồ sơ cá nhân vào hệ thống bằng chứng.
- [ ] Có chỉ số backlog/holds/vendor ACK/restore drills và người xử lý.
- [ ] Có negative tests boundary dates, tenant, purpose, legal hold, rights và data resurrection.
- [ ] Thay đổi policy phải qua impact/legal/privacy review khi liên quan.
- [ ] Thông báo quyền riêng tư/retention criteria thống nhất với thực tế hệ thống.
- [ ] Bằng chứng đủ giải trình cả những phần đã xử lý và những ngoại lệ có căn cứ.

## 41. Câu hỏi tự kiểm tra và bài tập

### 41.1. Câu hỏi

1. Retention period khác retention schedule và purge SLA ở đâu?
2. Vì sao không thể đặt cùng một số năm cho hóa đơn, log, ticket và chứng chỉ?
3. GDPR Điều 5(1)(e) quy định nguyên tắc gì, có số ngày mặc định cho mọi dữ liệu không?
4. Điều 14 Luật 91/2025/QH15 liên quan những trigger xóa/hủy nào?
5. Nếu luật quy định thời điểm từ cuối năm tài chính, sao không lấy `created_at`?
6. Calendar month khác fixed 30 days thế nào vào ngày 31/01?
7. Một năm lịch từ ngày 29/02 cần quy tắc nào?
8. Vì sao `updated_at` không luôn là trigger hợp lệ?
9. “Giữ dữ liệu” có đồng nghĩa “được dùng để marketing” không?
10. Khi purpose A kết thúc nhưng purpose B còn nghĩa vụ giữ một phần, cần làm gì?
11. Rút consent tiếp thị có tự xóa mọi hồ sơ học tập không?
12. Một chủ thể yêu cầu xóa trước retention deadline phải được đánh giá ra sao?
13. Khi nào legal hold có thể được áp, vì sao phải giới hạn scope?
14. Có nên reset đồng hồ retention khi hold vừa giải tỏa?
15. Nếu dữ liệu trẻ em xuất hiện trong ticket hỗ trợ, cần đánh giá gì?
16. Retention của file attachment xác minh danh tính có nhất thiết bằng metadata ticket?
17. Tại sao raw analytics event có thể không cần giữ lâu như dashboard aggregate?
18. Pseudonymization và anonymization ảnh hưởng phân loại retention thế nào?
19. Model artifact và embedding có thể còn liên kết tới cá nhân không?
20. Các kho nào có thể chứa bản sao sau khi xóa ở OLTP?
21. Vì sao event replay làm dữ liệu “hồi sinh” dù deadline đã qua?
22. Khi restore backup, cần làm gì trước khi mở truy cập sản phẩm?
23. HTTP 200 ở lệnh delete từ vendor chứng minh điều gì và không chứng minh gì?
24. Vì sao một scheduler chỉ nên sinh **candidate** chứ không trực tiếp xóa mọi dòng đến hạn?
25. Bằng chứng nào đủ để phân biệt partial và verified?
26. Nếu policy thiếu legal source, phải làm gì với các bản ghi đang tồn tại?
27. Thời hạn phải được công bố trong privacy notice theo nguyên tắc nào?
28. Một processor có thể có retention khác cho billing riêng của họ không?
29. Tại sao log phục vụ chứng minh xóa cũng cần retention của chính nó?
30. Điều kiện nào khiến thay đổi retention từ 30 ngày lên 180 ngày cần review?

### 41.2. Bài tập tình huống

Một nền tảng phục vụ hai trường A và B. Dữ liệu gồm:

- `identity_db`, email và xác thực;
- `enrollments`, bài nộp, điểm và chứng chỉ;
- `support_tickets` cùng ảnh giấy tờ đính kèm;
- `billing_invoices` qua processor thanh toán;
- `security_logs` lưu IP, user ID và error details;
- `event_broker` có DLQ và chức năng replay;
- `analytics_mart` với raw events, metrics và AI features;
- `marketing_vendor` nhận danh sách người học;
- `export_bucket` tạo ZIP/CSV để học viên tải;
- `backup_archive` chụp snapshot hàng ngày;
- `rights_service` quản lý yêu cầu xóa, rút đồng ý và hạn chế.

Có ba thay đổi: (a) một học viên kết thúc khóa A và đóng tài khoản nhưng chứng chỉ vẫn cần kiểm tra quy định giữ; (b) học viên rút consent marketing trong khi vendor có event chờ; (c) hệ thống restore từ backup trước thời điểm đã xử lý một yêu cầu quyền.

**Yêu cầu:**

1. Phân loại dữ liệu thành ít nhất **12 data classes** và **purpose IDs**.
2. Vẽ luồng **nguồn → bản sao → bên nhận → thời hạn → end action**.
3. Nêu các quy định cần xác minh trước khi quyết định hạn của điểm, chứng chỉ, hóa đơn.
4. Tạo bảng **dataset × purpose × trigger × duration/criteria × legalRef × owner × copies**.
5. Viết tối thiểu ba retention rules minh họa có thời hạn **giả định**, ghi rõ không phải luật.
6. Tính deadline cho file export 7 ngày và ticket cộng một tháng lịch từ 31/01.
7. Giải thích cách xử lý năm nhuận/địa phương và khác biệt UTC instant/date-only.
8. Thiết kế nguồn event tin cậy và bảo vệ chống client sửa trigger.
9. Xử lý trường hợp enrollment ở trường A hết nhưng trường B còn hiệu lực.
10. Thiết kế *purpose stop* trước khi xóa vật lý nếu cần giữ chứng chỉ.
11. Xây trạng thái hold hẹp cho một tranh chấp điểm, có review/expiry.
12. Vẽ rights flow cho withdrawal, deletion, correction và vendor propagation.
13. Thiết kế backup restore gate bảo đảm không hồi sinh consent/record đã xóa.
14. Đề xuất dữ liệu tối thiểu nên ghi trong purge audit và retention của audit.
15. Viết truy vấn chọn candidate an toàn **không tự xóa**.
16. Tạo policy YAML có owner, trigger source, format thời gian, action, hold, destinations.
17. Thiết kế **ít nhất 15 test cases** gồm leap year, month-end, event replay, thiếu trigger, hold, multi-tenant, vendor, cache và restore.
18. Định nghĩa khi nào một case được coi `verified` và khi nào phải là `partial`.
19. Lập KPI phát hiện drift/backlog mà không thu thêm PII không cần.
20. Viết thông báo minh bạch giải thích thời gian/tiêu chí lưu mà không cam kết sai thực tế.

**Tiêu chí:** Lời giải phải thể hiện **nguồn căn cứ rõ, trigger tin cậy, duration/criteria có thể kiểm, scope theo mục đích và bản sao, quyền chủ thể, hold có giới hạn, xử lý sau deadline và bằng chứng đủ để giải trình**. Câu “giữ 5 năm rồi cron xóa” không đáp ứng yêu cầu.

## 42. Ghi nhớ và tài liệu tham khảo

- **Retention period là quy tắc theo mục đích và sự kiện**, không là con số dán lên toàn database.
- **Cần biết nguồn pháp lý/kinh doanh của rule:** nghĩa vụ tối thiểu, giới hạn mục đích, trigger và nhóm dữ liệu.
- **Mốc bắt đầu quan trọng ngang độ dài**; `created_at`, `updated_at` và ngày kết thúc khóa không được dùng lẫn.
- **Giữ không đồng nghĩa được sử dụng.** Khi một mục đích hết hiệu lực phải ngừng hoạt động đó dù một bản thu hẹp vẫn cần giữ theo nghĩa vụ khác.
- **Quyền chủ thể và consent có thể thay đổi retention/use trước deadline**; phải đánh giá điều kiện và ngoại lệ riêng.
- **Legal hold có scope, căn cứ và kỳ rà soát**, không phải tấm vé giữ vô hạn.
- **Backup, vendor, event, cache, AI, export và audit đều có vòng đời**; ngăn replay/restore tái xuất hiện xử lý không hợp lệ.
- **Đến hạn khác đã xóa xong:** scheduler tìm candidate, orchestrator xét điều kiện, mỗi sink trả evidence và có trạng thái partial.
- **Số ngày trong ví dụ không là thời hạn luật**. Chỉ triển khai số thực sau khi đối chiếu văn bản áp dụng và phê duyệt phù hợp.

**Nguồn đối chiếu chính thức:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — đặc biệt Điều 4, Điều 14 và những quy định về xử lý, quyền và nghĩa vụ theo trường hợp.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 5(1)(e), 5(2), 13–14, 17, 25, 28, 30, 32 và Điều 89.
4. [European Commission — Principles of personal data processing under the GDPR](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/principles-gdpr_en) — mục *Storage limitation* giải thích thời gian lưu, nghĩa vụ giữ và rà soát.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization (2025)](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — quy trình làm sạch môi trường lưu trữ và xử lý bản sao.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư theo vòng đời.
7. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — ghi log tối thiểu, tránh bí mật/PII không cần.
8. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, kiểm tra quyền đúng đối tượng và hành động.

Bài là tài liệu **đào tạo và thiết kế hệ thống**, không phải kết luận pháp lý về thời hạn của một loại hồ sơ cụ thể. Với dữ liệu thật, phải xác minh **văn bản hiện hành, vai trò các bên, loại hình đào tạo, mục đích xử lý, nghĩa vụ chuyên ngành, điều kiện giữ, khả năng thực thi và bằng chứng** trước khi định thời hạn.

**Câu hỏi cuối cùng cần trả lời cho mỗi dataset:** “Nếu một học viên hỏi **vì sao dữ liệu này vẫn còn, thời hạn bắt đầu khi nào, hết vào ngày nào, có được tiếp tục dùng không, ai giữ bản sao và ai chứng minh đã xử lý sau khi đến hạn**, hệ thống có thể đưa ra câu trả lời dựa trên policy và bằng chứng hay chỉ có một con số do cron job tự đặt?”
