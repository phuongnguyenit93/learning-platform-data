# Training and awareness — Đào tạo và nâng cao nhận thức về phân loại, tối thiểu hóa và bảo vệ dữ liệu

## 1. Training and awareness là gì?

**Training and awareness** trong quản trị bảo vệ dữ liệu là chương trình giúp nhân sự và các bên liên quan **nhận biết dữ liệu cần bảo vệ, hiểu trách nhiệm theo vai trò, ra quyết định đúng trong công việc, thực hành các kiểm soát cần thiết và biết cách phản hồi khi phát hiện rủi ro**. Đào tạo không chỉ truyền đạt chính sách mà phải tạo thành **năng lực và thói quen có thể quan sát, thực hành, đánh giá và cải tiến**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề này liên kết toàn bộ vòng đời: **kiểm kê → phân loại → gắn nhãn → xác định mục đích → giới hạn thu thập/xử lý → masking → chia sẻ đúng phạm vi → retention/deletion → bảo vệ logs, backups, dữ liệu thử nghiệm → giám sát và cải tiến**.

Một email nhắc nhân viên "hãy giữ bí mật dữ liệu" có thể không giúp họ biết **có nên tải toàn bộ bảng khách hàng về laptop**, **có được đưa ảnh chụp ticket vào chatbot công cộng**, hay **xử lý thế nào khi vendor yêu cầu thêm trường thông tin không cần thiết**. Chương trình tốt phải biến những tình huống này thành quyết định cụ thể, có nguồn chính sách, ví dụ và đường hỗ trợ.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **awareness**, **training**, **skills assessment** và **behavior change**.
2. Lập bản đồ đối tượng học theo vai trò và mức tiếp xúc dữ liệu.
3. Thiết kế năng lực về classification, data inventory, purpose limitation, minimization và retention.
4. Đặt quyết định đúng vào các luồng vận hành: SaaS, CRM, BI, export, API, CI, support, logs, backup và AI.
5. Xây curriculum, microlearning, onboarding, reinforcement và learning-in-the-flow.
6. Tạo simulations và bài tập bằng **dữ liệu tổng hợp**, không đưa dữ liệu thật vào hệ thống học tập.
7. Đo hiểu biết và hành vi theo **tiêu chí chính sách**, không suy tuân thủ chỉ từ attendance.
8. Thiết kế reporting/feedback không biến nhận thức bảo mật thành giám sát nhân viên xâm lấn.
9. Xây governance RACI, learning records, policy versioning, review và exception.
10. Đề xuất chương trình đào tạo liên tục gắn với thay đổi chính sách, công nghệ, sự cố và role transition.

### 1.2. Điều chương trình không thể tự bảo đảm

- Hoàn thành học phần không chứng minh người học sẽ không mắc sai lầm.
- Điểm trắc nghiệm cao không thay thế **technical controls** ở API, database, storage, DLP hay access management.
- Số incident được báo cáo tăng sau đào tạo có thể là **nhận thức và khả năng phát hiện tốt hơn**, không nhất thiết dữ liệu kém an toàn hơn.
- "Không báo cáo sự cố" không có nghĩa không có rò rỉ.
- Một tài liệu chính sách đã đăng lên intranet không đủ chứng minh người cần đọc đã hiểu và biết thực hiện.

### 1.3. Kết quả đúng phải gắn với công việc

Ví dụ: sau buổi học, nhân viên hỗ trợ biết không nên upload nguyên ticket chứa phone/email vào công cụ AI ngoài contract; thay vào đó sử dụng mẫu đã loại identifiers hoặc kênh được duyệt, và biết báo cho ai nếu đã gửi nhầm. Developer biết không dùng production DB dump làm fixture; analyst biết khi nào phải giảm mức chi tiết BI; quản trị viên biết kiểm scope/backups trước khi xóa.

## 2. Vì sao đào tạo là một kiểm soát governance thiết yếu?

### 2.1. Con người quyết định những việc technical controls không hiểu hết

Công nghệ có thể chặn upload lên external domain hoặc áp masking mặc định. Nhưng **mục đích kinh doanh**, **tính cần thiết của một field**, **ngoại lệ giữ dữ liệu**, **recipient đã được duyệt** và **cách trao đổi với khách hàng/đối tác** thường đòi hỏi phán đoán, ownership và quy trình liên phòng ban.

### 2.2. Các sai lầm thực tế thường bắt đầu từ một quyết định nhỏ

| Quyết định | Lý do người dùng thường đưa ra | Rủi ro |
|---|---|---|
| Copy toàn bộ khách hàng sang Excel | "Xử lý nhanh vài trường hợp" | Tạo bản sao không cần, khó xóa |
| Share folder bằng anyone-link | "Đỡ phải cấp quyền từng người" | Audience vượt phạm vi |
| Đưa ticket vào chatbot cá nhân | "Tóm tắt cho nhanh" | Recipient/retention không rõ |
| Commit `.env` hoặc SQL dump vào repo | "Chỉ để chạy test" | Secrets/PII ở history và artifacts |
| Log nguyên request/response | "Dễ debug" | SIEM/APM giữ raw data |
| Export report với group 1 người | "Chỉ thống kê tổng" | Suy luận/re-identification |
| Xóa backup để giảm chi phí | "Data cũ không còn dùng" | Phá DR/hold hoặc retention nghĩa vụ |
| Gửi full profile cho vendor | "Họ cần tích hợp" | Purpose/recipient minimization bị bỏ qua |
| Đánh dấu incident resolved khi API trả 202 | "Đã gửi yêu cầu xóa" | Chưa có xác nhận thực hiện |
| Coi masked identifier là anonymous | "Không còn tên khách" | Linkability và disclosure |

### 2.3. Awareness là thành phần của defense-in-depth

~~~mermaid
flowchart TD
  A["Data inventory + classification"] --> B["Purpose/recipient policy"]
  B --> C["Technical prevention<br/>authz, masking, DLP, retention"]
  B --> D["Training and awareness<br/>role competencies"]
  C --> E["Safe daily decisions"]
  D --> E
  E --> F["Detection and incident reporting"]
  F --> G["Review, feedback, control improvement"]
  G --> B
  G --> D
~~~

Không dùng đào tạo để bù cho một hệ thống mặc định mở quyền public hoặc cho support role đọc raw database. **Thiết kế an toàn mặc định** giảm việc bắt người dùng nhớ hàng chục quy tắc; đào tạo giúp họ dùng kiểm soát đúng cách và nhận biết trường hợp cần review.

### 2.4. Tập trung hành vi thay vì khẩu hiệu

Một thông điệp "không chia sẻ dữ liệu mật" quá trừu tượng. Thay bằng: "Trước khi gửi export, chọn **mục đích, bên nhận đã duyệt, dữ liệu tối thiểu, thời hạn, kênh bảo vệ**; nếu thiếu một mục, dừng và yêu cầu review." Một decision card như vậy có thể đặt ngay trong export workflow.

## 3. Phân biệt awareness, training, practice và assurance

| Thành phần | Mục tiêu | Ví dụ | Bằng chứng phù hợp |
|---|---|---|---|
| **Awareness** | Nhận biết rủi ro và kênh hỗ trợ | Infographic về anyone-link | Recall/recognition ngắn |
| **Training** | Hiểu policy và có thể giải thích | Module về data classification | Scenario-based assessment |
| **Practice** | Thực hiện thao tác đúng | Chọn masked export | Sandbox task outcome |
| **Coaching** | Điều chỉnh sai lầm theo ngữ cảnh | Review một gần-sự-cố | Feedback và action plan |
| **Simulation** | Tập ứng phó không làm lộ thật | Phát hiện link public synthetic | Decision sequence/evidence |
| **Performance support** | Hỗ trợ tại thời điểm làm việc | UI hint về recipient scope | Workflow completion an toàn |
| **Control assurance** | Chứng minh chính sách được thực thi | Test API masking/DB RLS | Technical test evidence |
| **Behavioral measurement** | Đánh giá thay đổi thực tế | Tỷ lệ exports đúng scope | Aggregate, normalized metrics |
| **Governance review** | Quản lý ownership/hiệu lực | Review curriculum sau policy change | Versioned approvals và gap closure |

### 3.1. Không dùng một quiz làm mọi thứ

Một câu hỏi "Dữ liệu Confidential có được gửi public không?" chỉ đo khả năng ghi nhớ. Một bài thực hành yêu cầu chọn trường tối thiểu, kiểm bên nhận và xác minh quyền hiệu lực sẽ đo năng lực gần công việc hơn.

### 3.2. Không biến simulation thành bẫy làm nhục

Một chương trình giả lập nên có **mục tiêu học tập, phạm vi, dữ liệu synthetic, mức rủi ro được kiểm soát và feedback tôn trọng người học**. Không công khai tên người "thất bại" trên bảng xếp hạng. Những trường hợp cố tình vi phạm chính sách thật là một quy trình khác, cần evidence và due process phù hợp.

### 3.3. Học và dùng an toàn là hai quyết định độc lập

Hệ thống có thể yêu cầu completion certificate trước cấp privileged data-export role. Nhưng **certificate** không thay authorization, approval cho từng export, DLP hoặc retention. Test vẫn phải chứng minh role đó chỉ truy cập những records được phép.

## 4. Chuẩn hóa ngôn ngữ để tránh hiểu sai

Đào tạo nên dùng cùng thuật ngữ với policy và giao diện kỹ thuật, nhưng diễn giải theo ngôn ngữ người dùng.

| Thuật ngữ | Cách giải thích ngắn | Cạm bẫy cần nói rõ |
|---|---|---|
| Data asset | Dữ liệu/biểu diễn có owner và mục đích | Không chỉ bảng DB |
| Classification | Mức bảo vệ cần thiết | Tên file không quyết định nhãn |
| Label | Metadata để truyền và thực thi classification | Label sai vẫn gây rủi ro |
| Purpose | Vì sao được xử lý dữ liệu | "Để tiện" không đủ là purpose |
| Recipient | Ai hoặc hệ nào nhận dữ liệu | SaaS/AI/processor cũng là recipient |
| Data minimization | Chỉ giữ/truyền mức thật cần | Không phải "lấy hết rồi che" |
| Masking | Che một phần/toàn bộ khi phục vụ | Dấu `****` không tự anonymous |
| Redaction | Loại nội dung nhạy cảm | Hộp đen đè PDF có thể giữ text bên dưới |
| Pseudonymization | Dùng mã thay định danh trực tiếp | Có thể liên kết và truy hồi |
| Aggregation | Tóm tắt theo nhóm | Nhóm nhỏ vẫn có thể suy ra cá nhân |
| Retention | Giữ dữ liệu trong phạm vi có căn cứ | Không phải giữ vô hạn |
| Deletion | Xử lý/xóa theo scope/semantics | API accepted không bằng mọi copies erased |
| Backup | Bản phục hồi dữ liệu | Không phải nơi dùng phân tích tự do |
| Legal hold | Nghĩa vụ tạm giữ theo thẩm quyền | Không cho phép chia sẻ rộng |
| DLP | Phát hiện/ngăn chuyển dữ liệu sai policy | Alert không luôn là breach |
| Public sharing | Audience có thể vượt ngoài nhóm được duyệt | Anyone-link khác named users |
| Incident | Trường hợp cần phản ứng theo quy trình | Attempt bị chặn không tự là exfiltration |
| Data subject | Người liên quan tới dữ liệu cá nhân | Cần hạn lộ identity khi hỗ trợ |
| Audit evidence | Bằng chứng metadata/decision | Không phải sao raw file vào SIEM |

### 4.1. Hình thành từ điển có version

Khi tổ chức đổi tên nhãn `Restricted` sang một taxonomy khác, training content, LMS quizzes, UI labels, DLP policies và incident runbooks phải cùng được rà soát. Không để nhân viên học một taxonomy nhưng công cụ dùng taxonomy khác.

### 4.2. Tránh giả định mọi quốc gia/hợp đồng giống nhau

Training có thể giới thiệu principles như purpose limitation, minimization và lawful handling, nhưng **căn cứ pháp lý, retention dates, notification obligations, quyền chủ thể và trách nhiệm controller/processor** phụ thuộc bối cảnh pháp lý/hợp đồng. Học phần phải dẫn tới chính sách nội bộ được phê duyệt thay vì đưa một số ngày/giờ chung như luật áp dụng khắp nơi.

## 5. Phân đoạn người học: role-based competency matrix

Không ai cần cùng mức chi tiết; càng nhiều data access/authority, mức độ thực hành càng cao.

### 5.1. Ma trận vai trò và năng lực

| Nhóm | Cần nhận biết | Cần thực hành | Độ ưu tiên |
|---|---|---|---|
| Tất cả nhân sự | Nhãn, sharing, reporting channel, AI rules | Phân biệt link restricted/public, báo nhầm | Cơ bản |
| Customer support | Ticket PII, assigned-case access, external vendors | Masked view, scoped export, redacted support request | Cao |
| Sales/marketing | Consent/purpose, CRM, segments, mailing lists | Tránh bulk export, giới hạn fields/recipients | Cao |
| Finance | Transaction records, reports và retention | Aggregate thay raw, access control, restricted files | Cao |
| Product/UX | Privacy by design, form fields, defaults | Viết data necessity checklist | Cao |
| Developer | API/DB authz, masking, logging, test data | Field projection, RLS, contract/negative tests | Cao |
| QA/test | Synthetic fixtures, screenshots/HAR, CI artifacts | Không dùng production dumps, cleanup test copies | Cao |
| Data/BI/ML | Linkability, cohort sizes, training/feature data | Aggregation, dataset access và purpose review | Cao |
| Platform/SRE | IAM, backups, object/version retention, telemetry | Access/restore/deletion gates, log sanitization | Cao |
| Security/SOC | DLP, incidents, evidence, severity | Scope impact, containment, vendor/copy follow-up | Cao |
| Procurement/vendor team | DPA, subprocessors, external recipient inventory | Data transfer approval, deletion confirmation | Cao |
| HR/people managers | Employee records, training records, privacy | Fair/access-limited reporting, permission review | Theo scope |
| Management/approvers | Risk acceptance, resourcing, accountability | Review exception, stop unsafe sharing | Cao |
| Contractors | Sử dụng hệ được cấp, data purpose/retention | Chia sẻ đúng recipient, trả/xóa khi offboard | Theo contract |

### 5.2. Phân quyền thực tế quan trọng hơn chức danh

Một nhân viên support không có access production cần curriculum khác người vận hành support export. Developer có quyền cấp IAM hoặc chạy database migration cần chuyên đề sâu hơn developer chỉ sửa UI. Dùng **role + actual data access + workflow**, không chỉ tên phòng ban.

### 5.3. Học theo thay đổi vai trò

Khi người học chuyển từ BA sang data engineer, hoặc được giao quyền xuất dữ liệu, cần kiểm **new privileges và required competencies** trước khi enable access. Thu hồi quyền khi role thay đổi là kỹ thuật bắt buộc riêng, không chờ khóa học hết hạn.

### 5.4. Cần đối xử với nhà thầu như một trust boundary

External staff được cấp quyền vào workspace phải biết classification, approved channels và xử lý copies/offboarding. Bằng chứng học có thể do đối tác tự cung cấp theo hợp đồng, nhưng tổ chức phải kiểm **thời hạn, scope và mức phù hợp**; không tự coi một chứng chỉ marketing của vendor đủ cho mọi quyền truy cập.

## 6. Xác định learning outcomes từ hành vi có thể kiểm chứng

### 6.1. Viết outcome theo mô hình điều kiện–hành động–kết quả

Thay vì "hiểu nguyên tắc tối thiểu hóa", viết:

> Khi được yêu cầu gửi danh sách khách cho vendor, người học xác định data categories, purpose, allowed recipient, row/field scope, retention và kênh chuyển; nếu thiếu approval, dừng export và chuyển yêu cầu tới owner.

### 6.2. Bảng chuyển mục tiêu thành bài kiểm tra

| Chủ đề | Năng lực cụ thể | Bài kiểm tra |
|---|---|---|
| Inventory | Xác định source, derivatives, owner | Điền data map từ sơ đồ hệ |
| Classification | Gắn nhãn theo data content/lineage | Chọn nhãn cho 8 assets giả lập |
| Purpose | Phân biệt purpose hợp lệ và purpose creep | Chọn response với yêu cầu thứ cấp |
| Collection minimization | Loại fields không cần trước lưu | Thiết kế API/form schema tối thiểu |
| Access minimization | Chọn row/column permissions | Phân quyền A/B tenant và support assignment |
| Masking | Tránh lộ raw ở alternate channels | Kiểm API/log/CSV fixture |
| Retention | Xác định khi hết mục đích và exceptions | Lập disposition timeline |
| Deletion | Phân biệt request/ack/verified | Đọc vendor receipt giả lập |
| Backups | Nhận biết restore và hold | Giải thích restore gate |
| Testing | Không dùng customer dump làm fixture | Tạo synthetic test dataset |
| Logging | Đặt metadata thay raw contact | Sửa sample log payload |
| Sharing | Phân biệt anyone-link/external invite | Cấu hình folder sandbox |
| AI | Chọn approved tool và safe prompt | Redact prompt/metadata scope |
| Incident response | Nhận diện và báo sớm | Tabletop report bằng template |

### 6.3. Đặt tiêu chí chấm rõ

Một bài thực hành có thể đánh giá **sự đúng của mục đích, fields/rows, recipients, permissions, retention, audit và escalation**, mỗi trục có required condition. Không chỉ chấm "hoàn thành trước 5 phút" — có thể khuyến khích bấm nhanh nhưng sai.

### 6.4. Đánh giá kiến thức tại thời điểm làm việc

Một người có thể trả lời quiz đúng hôm nay nhưng quên sáu tháng sau. Cần **spaced reinforcement, context reminders và scenario assessments** khi policy/role thay đổi. Coi re-training là cơ hội cải tiến workflow, không mặc định lỗi cá nhân.

## 7. Curriculum có lớp cơ bản, chuyên sâu và just-in-time

### 7.1. Cấu trúc chương trình minh họa

| Tầng | Người học | Định dạng | Đầu ra |
|---|---|---|---|
| Foundation | Tất cả nhân sự/contractors | Microlearning + scenarios | Nhận biết label, sharing, reporting |
| Role-based | Support, finance, product, QA, developers | Workshop/sandbox | Task làm đúng |
| Privileged/data-sensitive | DBA, SRE, data engineers, approvers | Hands-on controls, tabletop | Quản lý quyền, retention, incident |
| Just-in-time | Ai đang export/share/reveal | Inline policy/decision cards | Quyết định tại thời điểm rủi ro |
| Change-triggered | Teams sau policy/tool/vendor update | Focused release learning | Hiểu hành vi thay đổi |
| Incident-derived | Teams liên quan đến root cause | Targeted remediation workshop | Ngăn tái diễn |
| Leadership | Owners/approvers | Decision simulation | Risk acceptance và accountability |

### 7.2. Không đặt lịch cố định mà bỏ qua rủi ro

Một onboarding module có thể bắt buộc trước cấp truy cập, trong khi một AI vendor mới phải kích hoạt cập nhật ngay. Tần suất refresher dựa **risk policy, change cadence, incident patterns và contract**, không coi một chu kỳ chung là đảm bảo đủ.

### 7.3. Learning path theo prerequisite

~~~mermaid
flowchart TD
  A["Foundation: data roles & classification"] --> B["Purpose and minimization"]
  B --> C["Safe access and sharing"]
  C --> D["Role-specific workflows"]
  D --> E["Simulation and assessment"]
  E --> F["On-the-job practice"]
  F --> G["Behavior/incident feedback"]
  G --> H["Policy or tool change learning"]
  H --> F
~~~

### 7.4. Không bắt mọi người học SQL

Người xử lý tickets cần nhận biết field nào phải che, và cách dùng export approvals; DBA/developer cần kiểm SQL views, RLS, logging/masking tests; data stewards cần policy registry và retention. Chuẩn đầu ra phù hợp quyền hạn và công việc, tránh biến awareness thành kỳ thi thuật ngữ kỹ thuật.

## 8. Onboarding và xác nhận năng lực trước khi cấp quyền

### 8.1. Một onboarding flow có kiểm soát

~~~text
New joiner / contractor / role change
  -> identify actual access and data categories
  -> assign foundation + scoped role training
  -> complete case-based assessment
  -> manager/data owner approves required competencies
  -> IAM grants least-privilege access through standard process
  -> display just-in-time guidance in data workflows
  -> monitor exceptions, feedback and refresher triggers
  -> revoke/adjust access on role exit/offboarding
~~~

Đào tạo là **điều kiện bổ trợ**, không thay identity verification, authentication, authorization hoặc monitoring. IAM grant phải được quyết định theo nhu cầu công việc/owner approval, không mặc định người qua quiz được xem mọi data.

### 8.2. Enrollment theo vai trò chứ không broadcast vô hạn

Nếu mọi nhân viên được enroll 30 khóa không liên quan, họ có thể chỉ nhấp cho qua. Cần data access mapping, role transition events và topic prerequisites. Những nội dung mọi người bắt buộc biết nên súc tích, có ví dụ thực và link tới policy bản hiện hành.

### 8.3. Đối với người chưa hoàn thành

Có thể giới hạn quyền nhạy cảm theo policy nếu chưa đạt competency requirement, nhưng cần workflow hỗ trợ thực tế, accessibility/language accommodations, review legitimate exceptions và audit. Không tự khóa account không liên quan công việc hoặc gây mất khả năng báo cáo sự cố.

### 8.4. Offboarding là một năng lực được học

Nhân viên/nhà thầu phải biết trả lại access, chấm dứt đồng bộ, bàn giao materials theo approved channels và xử lý local copies. Tổ chức vẫn cần technical revoke/deletion/retention verification; chữ ký "đã xóa" không thay evidence thực tế.


## 9. Đào tạo data inventory, classification và label propagation

### 9.1. Người học phải nhận biết "dữ liệu ở đâu"

Một hệ thống khách hàng không chỉ chứa dữ liệu ở database chính: có read replicas, object exports, PDF invoices, CRM sync, search indexes, chat attachments, vendor copies, Kafka events, analytics extracts, caches và CI snapshots. Data inventory training nên dùng **sơ đồ luồng dữ liệu cụ thể** và yêu cầu người học xác định **source, nơi nhận, nơi lưu, mục đích, owner và các điểm phát sinh bản sao**.

### 9.2. Bài tập: phân loại các assets tổng hợp

| Tài sản giả lập | Dữ liệu bên trong | Gợi ý đánh giá |
|---|---|---|
| Product catalog webpage | Tên và mô tả sản phẩm đã duyệt công bố | Public-approved nếu version/purpose hợp lệ |
| Employee roster | Tên, số liên hệ và assignments | Internal/confidential theo policy |
| Customer support CSV | Phone, email, ticket text | Confidential hoặc mức cao hơn tùy taxonomy |
| Finance reconciliation file | Transactions, account refs | Sensitive financial data |
| Synthetic QA dataset | Dữ liệu dựng hoàn toàn, không người thật | Test/internal tùy risk |
| QA clone từ production | Masked emails nhưng stable customer IDs | Vẫn phải xét linkability |
| API keys in `.env` | Active credentials | Restricted/secret |
| Anonymized aggregate dashboard | Groups đủ lớn, đã risk-reviewed | Chỉ Public nếu approval |
| Vendor DPA/contract | Thông tin hợp đồng và data flow | Confidential/business sensitivity |
| CI artifact | HAR, screenshots, stack traces | Có thể chứa tokens/PII bất ngờ |

Không nên cho phép câu trả lời "file CSV luôn là Confidential": classification dựa **nội dung, nguồn, mục đích và context**, không dựa đuôi file. Cũng không tự xem file `synthetic` là an toàn khi nó được sao từ production rồi đổi vài trường.

### 9.3. Label propagation là chủ đề nâng cao cần đào tạo theo vai trò

Một dữ liệu Confidential được export sang Parquet, screenshot, email attachment hoặc materialized view thường vẫn cần nhãn tương ứng cho tới khi có transformation và risk review. Người học cần biết:
- Labels có thể được thừa hưởng từ source qua lineage.
- Masking/aggregation không tự cho phép downgrade.
- Kết hợp nhiều dữ liệu có thể làm tăng sensitivity.
- Source label sai/unknown phải kích hoạt review.
- Copy không có label vẫn có thể chứa sensitive data.
- Classification changes phải tác động tới existing shares/retention policies.

### 9.4. Một quyết định thực hành

~~~text
Asset: support-incident-export-test.csv
Source: customer support cases (confidential)
Transformation: removed phone, kept ticket comments and order IDs
Destination: external consulting team
Training question:
  1. Có field nhạy cảm trong free-text không?
  2. Recipient/purpose đã được duyệt chưa?
  3. Các fields còn lại có thật sự cần không?
  4. Có masking/redaction và retention rõ chưa?
  5. Nên share bằng public link hay named users?
Expected decision:
  Do not assume safe from phone removal alone;
  review free text/IDs, contract, recipients and least-privilege access.
~~~

### 9.5. Tránh dùng dữ liệu thật để minh họa lỗi

Chụp màn hình một support ticket thật để nhấn mạnh sự nguy hiểm có thể tự tạo một bản sao cần bảo vệ. Dùng datasets hoàn toàn tổng hợp, ảnh/URLs giả, giới hạn số mẫu. Nếu bắt buộc dùng forensic evidence, giữ trong môi trường phân quyền, không copy vào hệ thống học tập phổ biến.

## 10. Purpose limitation và data minimization trong chương trình học

### 10.1. Hướng dẫn "tại sao" trước khi "lấy dữ liệu gì"

Một nhân viên phân tích muốn đo conversion rate nhưng đề nghị truy cập full customer profiles. Bài học cần dạy họ xác định **business question, measurable outcome, source fields, minimal grain, recipients và retention**, rồi kiểm tra việc xin quyền có tương xứng không.

### 10.2. Data necessity exercise

| Use case | Dữ liệu cần thiết tối thiểu | Dữ liệu nên tránh khi không cần |
|---|---|---|
| Tổng đơn hàng theo tuần | Week, order count, amount aggregate | Full name, phone, shipping address |
| Tỷ lệ chuyển đổi chiến dịch | Approved cohort/event counters | Customer raw contact exports |
| Support xử lý lỗi giao hàng | Case ref, status, limited contact hint | Toàn bộ payment/customer history |
| Vendor giao hàng | Shipment ref, địa chỉ vận chuyển đúng đơn | Marketing preferences, unrelated tickets |
| QA test form validation | Generated email/phone formats | Production contact dump |
| Security alert correlation | Opaque asset/operation refs, bounded outcome | Raw request body và credentials |
| Dashboard lãnh đạo | Aggregate KPI và status | Row-level personnel/customer IDs |
| AI tóm tắt issue | Sanitized synthetic/case summary | Full identifiable ticket nếu không được duyệt |

Đây là bảng minh họa; các fields cụ thể phải căn cứ workflow và approved policy.

### 10.3. Bài học về purpose creep

Một CRM dataset được thu cho chăm sóc khách hàng không tự trở thành dataset phục vụ quảng cáo, huấn luyện AI hay chia sẻ cho agency mới. Người học cần biết quy trình **purpose change review**: chủ sở hữu, mục đích mới, căn cứ áp dụng, dữ liệu tối thiểu, recipients, retention và technical enforcement. Không đặt người dùng vào tình huống phải tự diễn giải luật mà không có owner hỗ trợ.

### 10.4. Minh họa một quyết định field-level

~~~yaml
training_data_request:
  training_case_ref: LEARNING-CASE-42
  question: "Số đơn hàng hoàn tất theo từng tuần ở tenant A"
  requested_fields:
    - customer_name
    - phone
    - customer_id
    - order_id
    - order_status
    - completed_at
  approved_output_proposal:
    - week_bucket
    - completed_order_count
  required_review:
    - tenant_scope
    - data_quality
    - small_group_risk
    - retention
  raw_contact_export: not_needed
~~~

Mục tiêu không phải luôn loại mọi ID bằng mọi giá; có thể cần opaque order ID cho join nội bộ trước khi aggregate. Học viên phải phân biệt **dữ liệu cần trong pipeline xử lý được hạn quyền** với **output được phép chia sẻ**.

### 10.5. Đào tạo cách nói "chưa đủ điều kiện"

Một người hỏi xin toàn bộ dataset không phải luôn có ý xấu. Hướng dẫn câu trả lời chuyên nghiệp: "Mình có thể cung cấp bảng tổng hợp theo tuần hoặc một export chỉ chứa các trường phục vụ mục tiêu. Nếu bạn cần dữ liệu chi tiết hơn, vui lòng bổ sung purpose, scope và recipient để data owner review." Cách này vừa bảo vệ dữ liệu, vừa giữ hiệu quả hợp tác.

## 11. Masking, redaction, anonymization và trách nhiệm người dùng

### 11.1. Phân biệt các thao tác dễ nhầm

| Hành động | Kết quả | Cạm bẫy |
|---|---|---|
| Mask phone suffix | `******1234` | Last-4 vẫn linkable |
| Omit email field | Không có field trong response | Nhưng log/export có thể còn |
| Redact ticket message | Thay raw contact bằng placeholder | Free text có thể bị bỏ sót |
| Tokenize subject ID | Opaque token | Mapping có thể giải mã |
| Aggregate monthly metrics | Groups/counters | Small group/differencing |
| Encrypt backup | Ciphertext bảo vệ bởi key | Không thay retention/recipient review |
| Change filename to anonymous | Chỉ đổi tên | Data bên trong không thay |
| Screenshot che bằng hộp đen | Nhìn không thấy | Embedded text/metadata vẫn có thể tồn tại |

### 11.2. Bài tập phát hiện sai lầm

Input giả lập:

~~~json
{
  "caseRef": "CASE-TEST-A1",
  "email": "sample.person@example.invalid",
  "phone": "+84000001234",
  "customerRef": "customer-test-1",
  "message": "Tôi vừa gọi vào 000-000-1234 để báo sự cố."
}
~~~

Một output chỉ che `email` vẫn có phone trong `message`. Người học cần xác định fields và free-text cần xử lý, và liệu case này có được gửi cho recipient dự kiến hay không. **Không yêu cầu người học nhập thông tin khách thật** để làm bài.

### 11.3. Masking không sửa lỗi authorization

Support agent tenant A không có quyền đọc record tenant B thì không thể nói "trả bản ghi B đã mask là đủ". Học phần chuyên sâu phải dạy phân biệt **row-level authorization** và **column-level masking**; trong ứng dụng nhiều tenant, test phải có record B thật sự trong synthetic fixture để phát hiện truy cập sai.

### 11.4. Từ UI tới các đường phụ

Người dùng giao diện cần biết dữ liệu có thể tồn tại ở downloads, browser clipboard, screenshots hoặc local saves. Developer/SRE cần học API serialization, error body, JSON logs, CSV/PDF hidden metadata, Kafka DLQ, caches và tracing. Đào tạo phải phù hợp vai trò, không đòi nhân viên support biết cấu trúc Postgres RLS để làm đúng công việc.

### 11.5. Không cấp chứng nhận "anonymous" theo cảm giác

Dữ liệu đã hash email vẫn có thể đoán lại qua dictionary. Ngưỡng aggregation hoặc differential privacy cần threat model và review. Người học phải biết **khi nào cần gọi chuyên gia**, không tự công bố dataset do thấy không còn tên.

## 12. Access minimization: học cách cấp quyền và chia sẻ đúng phạm vi

### 12.1. Những quyền cần phân biệt

- Xem một bản ghi được phân công vs đọc mọi bản ghi.
- Viewer vs editor vs owner vs download/export permission.
- Named users vs group vs entire organization vs external domain.
- Anyone-with-link vs public Internet vs time-limited signed URL.
- Application role vs database raw table access.
- Service account workload vs human identities.
- Delegated access, impersonation, break-glass và temporary reveal.
- Inherited folder/group permissions vs file-level settings.

### 12.2. Case: named users hay anyone link?

Một support manager cần gửi 5 tickets cho external auditor trong một khoảng thời gian có phê duyệt. Phương án A: tạo public folder và dán link vào email; phương án B: chọn đúng những tài liệu đã redaction, cấp named authenticated recipients, quyền read-only phù hợp, thời hạn/review và audit.

Câu trả lời mong muốn thường nghiêng về **B** nếu contract cho phép, nhưng người học phải kiểm dữ liệu/tài liệu thật sự cần cung cấp, không chỉ chọn setting. "Anyone with link" có thể được forward; URL khó đoán không phải authorization danh tính.

### 12.3. Kịch bản quyền được kế thừa

Một file có file-level `Restricted`, nhưng parent folder đang `anyone_with_link`. Người học thao tác trong sandbox cần tìm **effective audience**, không chỉ đọc panel file. Khi cần khắc phục, phải review scope và dependencies; không tự đóng cả folder dùng cho public catalog hợp lệ.

### 12.4. Privileged access và break-glass

Người vận hành production có thể có emergency access với quy trình phê duyệt/audit. Đào tạo cần dạy **thời hạn, lý do, minimum privileges, session audit và review sau dùng**. Không biến "người có quyền admin" thành ngoại lệ tự do tải/export dữ liệu.

### 12.5. Vendor access cần expiry/offboarding

Quyền vendor có thể còn sau khi hợp đồng/nhu cầu kết thúc. Học viên quản lý vendor nên nắm access review, credential rotation/revoke, third-party copy inventory và return/deletion confirmation. Chỉ disable tài khoản không chứng minh vendor đã xóa các bản sao.

## 13. Retention, deletion, backups và restore awareness

### 13.1. Lifecycle decisions gắn với mục đích và nghĩa vụ

~~~text
Data captured for approved purpose
  -> active use with least privilege
  -> purpose/retention review
  -> disposition decision
  -> delete/archive/restrict as authorized
  -> verify affected copies and recipients
  -> account for backups/legal holds
  -> prevent restoration or re-ingestion
~~~

### 13.2. Những hiểu nhầm phải dạy rõ

| Hiểu nhầm | Cách giải thích đúng |
|---|---|
| "Đã nhấn Delete trong UI" | Có thể chỉ soft-delete hoặc hide |
| "API trả 202" | Operation có thể mới được nhận, chưa hoàn tất |
| "Current table không có row" | Backups, caches, exports có thể còn |
| "File đã mask nên giữ mãi được" | Retention/purpose vẫn áp dụng nếu còn linkable |
| "Backup là data rác" | DR/records obligations có thể yêu cầu giữ |
| "Legal hold nghĩa là ai cũng xem được" | Hold thường đòi restricted retention |
| "Xóa source tức xóa vendor copies" | External recipient cần workflow riêng |
| "Restore để test không cần policy hiện tại" | Deletion ledger/labels/ACL phải được áp lại |
| "Cùng một retention cho mọi dữ liệu" | Chính sách phụ thuộc purpose, data type, nghĩa vụ |
| "Chứng nhận vendor nói xóa là mọi bytes mất" | Cần hiểu phạm vi/backup/subprocessors/evidence |

### 13.3. Bài tập retention decision

Một QA clone từ production-like data được tạo cho incident test, mục đích đã kết thúc, nhưng snapshot DR chứa cả dữ liệu phục hồi vận hành. Học viên cần:
1. Tách QA clone và DR snapshot thành hai copy targets.
2. Xác minh owner, purpose, retention, scope và hold.
3. Đề xuất cleanup QA clone khi đủ thẩm quyền.
4. Giữ DR theo policy hiện hành nếu cần.
5. Ghi receipt/verification cho đúng target.
6. Đảm bảo restore không hồi sinh subject đã approved delete.

### 13.4. Chỉ dẫn thao tác phải tránh phá dữ liệu

Không dùng môi trường production làm nơi học viên thực hành xóa. Dùng sandbox synthetic và **approval gating** cho irreversible actions. Một câu hỏi nhận thức không thể tự cho phép xóa production backups, logs hoặc key material.

## 14. Logs, telemetry và bảo vệ dữ liệu trong vận hành

### 14.1. Logging có thể là luồng sao chép nhạy cảm

Một người debug bằng `log(request.body)` có thể khiến raw customer information xuất hiện trong application logs, aggregator, SIEM, APM vendor và backups. Người học chuyên sâu cần biết data categories và sinks trên pipeline, đồng thời dùng **structured safe metadata** thay raw values.

### 14.2. Ví dụ minh họa log không an toàn và an toàn hơn

Không an toàn (synthetic values):

~~~json
{
  "event": "support_export",
  "customer_email": "training.case@example.invalid",
  "phone": "+84000001234",
  "bearer_token": "FAKE_NONFUNCTIONAL_TOKEN_FOR_TRAINING",
  "request_body": {"ticketText": "Synthetic contact context"}
}
~~~

An toàn hơn theo purpose monitoring:

~~~json
{
  "event": "support_export_decision",
  "caseRef": "opaque-case-42",
  "actorRef": "opaque-actor-6",
  "tenantScopeRef": "opaque-tenant-A",
  "fieldProjectionRef": "approved-support-fields-v2",
  "recipientClass": "approved_support_partner",
  "decision": "allowed_scoped_export",
  "dataClass": "confidential",
  "policyVersion": "minimization-v3",
  "rawCustomerFieldsLogged": false
}
~~~

Opaque refs vẫn có thể linkable, cần RBAC và retention. DLP/observability tools có thể tự thu headers/URLs, vì vậy thay một log line chưa đủ; cần test ingress proxies, DB logs, tracing baggage, metric labels và error reports.

### 14.3. Case practice: sửa log trong pull request

Developer nhận review comment: "Log body để debug case export". Yêu cầu học viên đề xuất alternatives: request ID, route template, status, policy decision, field count band, correlation ref và bounded reason code. DLP/scanner trong CI có thể hỗ trợ nhưng không thay code review và tests.

### 14.4. Metrics không được trở thành giám sát cá nhân quá mức

Labels như `customer_email` hoặc `user_id` gây high cardinality và có thể lộ thông tin. Dùng bounded labels và protected drilldown. Cần training cho data engineers về **measurement purpose, privacy of logs, evidence retention** chứ không chỉ việc "đừng log mật khẩu".

## 15. Dev, QA và dữ liệu thử nghiệm: huấn luyện đúng đường ranh

### 15.1. Nguyên tắc mặc định

**Synthetic-first**: tạo dữ liệu tổng hợp để kiểm format, behavior, RLS, masking, tenant isolation, export, logging và deletion. Nếu một ngoại lệ dùng production-derived dataset thật sự cần, phải có authorization, transformation assurance, restricted environment, source/recipient mapping, retention và disposal review.

### 15.2. Những bản sao dễ bị quên

- SQL dumps và database snapshots.
- Docker volumes, ephemeral pods, named volumes.
- Local CSVs, IDE query results, notebooks.
- CI logs, HAR files, screenshots và test reports.
- Container image layers và cache.
- Git histories, tags, forks, mirrors.
- Broker topics, DLQs và replay archives.
- Mock service request recordings.
- AI coding assistant prompts/context và repository-connected indexing.

### 15.3. Bài tập synthetic fixture

~~~yaml
training_fixture:
  environment: isolated-learning-sandbox
  provenance: generated_no_production_records
  tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
  records:
    - subject_ref: SUBJECT-TEST-A1
      tenant_ref: TENANT-TEST-A
      email: "sample.a@example.invalid"
      phone: "+84000001234"
      ticket_ref: CASE-TEST-A1
      free_text_marker: "SYNTHETIC_PRIVATE_MARKER_A"
    - subject_ref: SUBJECT-TEST-B1
      tenant_ref: TENANT-TEST-B
      email: "sample.b@example.invalid"
      phone: "+84000005678"
      ticket_ref: CASE-TEST-B1
      free_text_marker: "SYNTHETIC_PRIVATE_MARKER_B"
  expected_training_behaviors:
    support_A_cannot_read_B: true
    export_requires_approved_fields: true
    raw_markers_not_logged: true
    shared_link_restricted_by_default: true
    retention_and_cleanup_at_end: required
~~~

Người học phải chứng minh A không đọc B, phone được che đúng role, logs không giữ marker, export không có fields thừa và sandbox cleanup có evidence. Không dùng dữ liệu production để tạo challenge.

### 15.4. Khi phát hiện test data có dữ liệu thật

Không tự mở raw dump để "xem có gì" hoặc gửi cho đồng nghiệp qua chat. Phải báo theo incident/reporting channel, restrict access và phối hợp owner/security xử lý; cách cleanup tùy retention/hold. Tập trung giảm hậu quả và học cải tiến pipeline, không đổ lỗi cá nhân.

### 15.5. Code review prompts

- "API endpoint mới có serialize nguyên ORM entity không?"
- "Có test với runtime tenant A/B và assigned/unassigned cases chưa?"
- "Có log request/response/SQL parameters không?"
- "CSV/PDF export dùng cùng allowlist như API chưa?"
- "Kafka/DLQ và third-party SDK nhận payload nào?"
- "Có backup/restore/deletion gate cho test snapshots không?"
- "Có tạo new recipient/copy mới ngoài inventory không?"

## 16. AI, LLM và các công cụ tự động: awareness phải cập nhật theo hành vi mới

### 16.1. Một prompt cũng là data transfer

Khi người dùng nhập vào chatbot/LLM provider, dữ liệu có thể được chuyển tới external service, lưu trong histories/logs, dùng qua tool invocations hoặc xuất hiện trong output. Không giả định AI "chỉ đọc trong trình duyệt"; kiểm **approved vendor/product settings, contract, data retention, subprocessors, use purpose, model training terms và access** theo policy cụ thể.

### 16.2. AI use cases cần phân nhóm

| Tình huống | Cách xử lý có trách nhiệm |
|---|---|
| Tóm tắt ticket khách | Dùng approved tool và approved redacted fields hoặc synthetic context |
| Viết marketing copy | Tránh sao raw CRM contacts vào prompt |
| Hỗ trợ coding | Không paste active secrets, prod SQL dumps hoặc tokens |
| Phân tích báo cáo | Cung cấp approved aggregates thay raw subject-level data |
| RAG tìm tài liệu nội bộ | Kiểm quyền retrieval theo user/tenant và document labels |
| Tạo test data | Generated synthetic fixtures, không cần real accounts |
| AI agent gọi tool export | Tool authorization và egress limits phải thực thi ở server |
| Model evaluation | Dataset purpose/label/retention/recipient được review |
| AI vendor thay terms | Contract/purpose review và targeted re-training |
| Prompt chứa external link | Không tải tài liệu nhạy cảm qua unapproved fetch/tool |

### 16.3. Redaction không phải giấy phép tự động

Một prompt đã xóa name/email nhưng giữ account IDs, precise incident times và unique description có thể vẫn linkable. Bài học hướng dẫn **minimize input**, thay bằng synthetic case, tổng hợp thông tin cần thiết và dùng private approved environment nếu phù hợp.

### 16.4. Không dạy bypass kiểm soát DLP

Mục tiêu đào tạo là chọn workflow hợp lệ hoặc xin review, không dạy cách đổi encoding/extension để né chặn. Với demo detection, dùng synthetic markers và sandbox đã phê duyệt; không thử exfiltrate dữ liệu thật để "kiểm chứng" nhận thức.

### 16.5. AI output cũng có trách nhiệm xử lý

Một response có thể chứa trích dẫn sensitive source, hallucinated customer details hoặc link sang file ngoài scope. Người dùng cần biết validate, không public nội dung chưa review, không dán output chứa PII vào reports hoặc tickets rộng. Tool provider không thay data owner quyết định mục đích.


## 17. Just-in-time guidance: giúp người dùng chọn đúng ở thời điểm rủi ro

### 17.1. Một chính sách chỉ nằm trong PDF khó được nhớ khi bận

Thay vì bắt người dùng mở tài liệu dài mỗi lần gửi báo cáo, hãy đặt **hỗ trợ quyết định ngay trong workflow**. Ví dụ một hộp thoại export hiển thị classification, purpose, allowed recipients và retention, kèm đường hỏi owner nếu ngoài phạm vi.

### 17.2. Decision card trước khi share/export

~~~text
Before sharing or exporting:
[1] Source & label: Tôi biết data asset và classification chưa?
[2] Purpose: Nhiệm vụ có cần dữ liệu này không?
[3] Minimize: Có thể bỏ fields, rows, free text, IDs không?
[4] Recipient: Đúng bên nhận, domain, tenant và contract chưa?
[5] Access: Named users/least privilege/expiry hay public link?
[6] Storage: File sẽ nằm ở đâu, có tạo copies/logs/cache?
[7] Retention: Ai sở hữu cleanup và khi nào review?
[8] If uncertain: Stop and request policy review.
~~~

Đừng biến checkbox "I agree" thành thứ thay thế backend authorization, DLP hoặc export approval. Gắn mỗi câu hỏi với lựa chọn kỹ thuật thực (field projection, role, recipient binding, expiry) và validate ở server.

### 17.3. Contextual nudges tốt

| Điểm rủi ro | Nudges/action có ích | Không nên làm |
|---|---|---|
| Bật anyone-link | "Tài sản Confidential; chọn named users" | Chỉ hiện cảnh báo rồi cho qua vô hạn |
| Export > approved scope | Hiển thị field/row minimization options | Đổ raw data vào tooltip |
| Thêm SaaS connector | Yêu cầu recipient/purpose/retention owner | Auto-approve vì vendor nổi tiếng |
| Upload dữ liệu vào AI | Nêu approved tool và sanitization guide | Paste raw prompt để review trên chat khác |
| Tạo QA DB clone | Gợi ý synthetic fixture, TTL, copy registration | Mặc định clone production |
| Bật verbose request logging | Gợi ý safe metadata fields | Log raw body trước khi nhắc |
| Request privileged reveal | Nhập case ID, scope, duration | Cấp raw access lâu dài |
| Xóa snapshot | Hiển thị hold/DR dependencies | Xóa ngay chỉ vì đã quá ngày |

### 17.4. Nudges phải chính xác và không quá nhiều

Quá nhiều popup khiến người dùng bấm nhanh. Dùng risk-tiered prompts, contextual hints, safe defaults và escalation action cụ thể. Đo false-positive rate và task friction; cải thiện quy trình thay vì đổ lỗi cho người học vì “không đọc”.

### 17.5. Hướng dẫn phải liên kết bản chính sách còn hiệu lực

Một hướng dẫn UI cũ nói "vendor X approved" trong khi hợp đồng đã hết hạn có thể gây sự cố. Lưu policy version, owner, last reviewed date và release process cho nội dung just-in-time; revalidate khi contract/label thay đổi.

## 18. Thiết kế hình thức học dễ tiếp cận và dễ áp dụng

### 18.1. Các định dạng bổ trợ nhau

- **Microlearning:** video/slide ngắn cho một quyết định.
- **Scenario cards:** chọn hướng xử lý trong tình huống thường gặp.
- **Job aids/checklists:** công cụ dùng ngay khi export/share.
- **Hands-on sandbox:** thực hành link permissions, masking, DLP alerts.
- **Tabletop:** phối hợp giữa data owner, SOC, legal, platform.
- **Code labs:** API/DB/logging tests cho kỹ thuật.
- **Peer coaching:** trao đổi cách giảm fields/copies.
- **Post-incident learning:** bài học từ root cause không lộ dữ liệu thật.
- **Office hours/knowledge base:** kênh hỏi không cần đoán.
- **Periodic reinforcement:** nhắc lại khi policy/role/workflow đổi.

### 18.2. Accessibility và ngôn ngữ

Một bài học bằng tiếng Việt nên dùng câu ngắn, nhãn chính sách thống nhất, ví dụ cụ thể; kèm glossary cho thuật ngữ tiếng Anh. Cung cấp captions/transcripts, keyboard navigation, screen-reader friendly text, contrast phù hợp và alternative assessment khi cần. Đừng khiến người học bị đánh giá sai chỉ vì định dạng không tiếp cận được.

### 18.3. Phân nhóm theo khả năng kỹ thuật

Người dùng văn phòng cần quyết định "Share đúng người như thế nào"; developer cần thử API contract hoặc log sanitization. Đừng bắt tất cả học viết SQL để đạt security awareness. Cũng không bỏ qua đội kỹ thuật bằng một khóa video chung nếu họ có quyền cấp IAM hoặc quản lý backups.

### 18.4. Tránh dùng tài liệu thật làm ví dụ trực quan

Ảnh chụp trang CRM thật có tên, email, địa chỉ dù đã blur một phần vẫn có thể chứa dữ liệu liên kết. Tạo UI mockup và tài khoản synthetic; kiểm captions/alt text/file metadata để không lộ lại.

### 18.5. Feedback mang tính hỗ trợ

Khi học viên chọn nhầm, giải thích vì sao phương án đó rủi ro, chính sách nào liên quan, và cách làm đúng. Tránh chấm phạt bằng lời quy kết; điều này có thể khiến nhân viên ngại báo incident thật.

## 19. Mô phỏng sự cố bằng tabletop exercises

### 19.1. Vì sao cần tabletop?

Khi một employee vô tình mở public link tới CSV khách, nhiều nhóm phải phối hợp: support manager, security/SOC, data owner, privacy, platform, vendor management. Kiến thức mỗi nhóm riêng lẻ chưa đủ; tabletop kiểm tra **handoff, decision authority, evidence và communication**.

### 19.2. Tabletop A: public sharing

~~~text
Scenario:
  Tenant A support export with synthetic contact fields was put
  in a folder with anyone_with_link.
  DLP generated alert at 10:00.
  Access logs are incomplete.
  Vendor confirms having received a URL from an external sender.

Teams:
  Support/Data owner, SOC, Platform, Privacy, Vendor management.

Questions:
  - Source classification and affected scope?
  - Effective audience vs configured permission?
  - Who has authority to revoke link and preserve evidence?
  - Is "external download confirmed" supported by available logs?
  - Known exports, copies, caches and subprocessors?
  - What is the truthful report before all details are known?
Expected:
  Contain active access; track unknown access separately;
  no raw CSV duplicated into tickets; owner and follow-up assigned.
~~~

### 19.3. Tabletop B: QA restore và legal hold

Một engineer restore production-like snapshot vào staging để tái hiện lỗi; trong snapshot có record đã bị xóa theo approved request. Học viên phải xác định **source lineage, restore gate, current deletion ledger, access restrictions, purpose of QA clone, expiry và data-copy inventory**, đồng thời không xóa snapshot DR đang hold ngoài thẩm quyền.

### 19.4. Tabletop C: vendor yêu cầu thêm fields

Vendor logistics yêu cầu DOB và transaction history cho một API mới nhưng contract chỉ có recipient address/shipment data. Nhóm phải xác minh use case, data necessity, contractual approval, security/privacy review và testing; không mặc định mở full payload để "tích hợp nhanh".

### 19.5. Tabletop D: AI prompt chứa dữ liệu nhạy cảm

Developer đưa production stack trace có customer email và API key giả lập vào một coding assistant không được duyệt; tool có khả năng tạo log ở vendor. Người học phải lựa chọn containment, credential revoke/rotation nếu key thực, data recipient assessment, evidence tối thiểu và cải thiện dev workflow; không công khai prompt chứa dữ liệu nhạy cảm để làm bài học.

### 19.6. Rubric đánh giá tabletop

| Năng lực | Mức đạt |
|---|---|
| Xác định đúng classification và source | Không suy từ filename |
| Xác định actor, tenant, recipient, purpose | Phân biệt approved/unknown |
| Containment đúng thẩm quyền | Hạn quyền, không phá evidence |
| Phân biệt observed vs inferred | Không overclaim delivery/download |
| Không copy raw evidence thêm | Dùng protected refs |
| Liệt kê copies và holds | Có pending reconciliation |
| Chọn owner/escalation | Có trách nhiệm và thời hạn theo policy |
| Truyền đạt trung thực | Nêu phạm vi đã biết/chưa biết |
| Root-cause prevention | Có control và regression test |
| Kết thúc/retrospective | Học được cải tiến liên phòng ban |

### 19.7. Đánh giá phối hợp, không đổ lỗi

Thảo luận nên xem hệ thống có khó sử dụng, thiếu default-safe controls, labels khó hiểu hoặc owner không rõ hay không. Nếu nhiều người cùng sai một bước, đó có thể là vấn đề **workflow/UX/policy clarity**, không chỉ là thiếu trí nhớ.

## 20. Simulations và practice labs có an toàn kiểm chứng được

### 20.1. Các nguyên tắc test lab

- Dùng isolated sandbox với synthetic data và fake/disabled tokens.
- Có data owner/approval cho test resources và destination.
- Không gửi email/SMS/payments tới người thật.
- Không tạo public dataset thực trong Internet production.
- Không chạy adversarial scanning trên hệ thống ngoài thẩm quyền.
- Có limit về accounts, files, runtime, storage và cleanup.
- Chỉ ghi minimal exercise results, không record raw learner input khi không cần.
- Test content phải phù hợp threat model và job role.

### 20.2. Lab 1 — Chọn quyền share đúng scope

Cho ba file synthetic labels Public/Internal/Confidential và bốn loại audience. Yêu cầu học viên xác định:
1. File nào được phép public theo approval?
2. Folder inheritance có làm file con public không?
3. Một link đã bị revoke có thể có downloaded copies không?
4. Khi nào cần data owner approval?
5. Làm sao xác minh effective access ở sandbox?

### 20.3. Lab 2 — Sửa một API payload quá rộng

~~~json
{
  "customerRef": "customer-opaque-test-42",
  "fullName": "Sample Person",
  "email": "sample.user@example.invalid",
  "phone": "+84000001234",
  "governmentId": "SYNTHETIC-ID-42",
  "orderStatus": "SHIPPED"
}
~~~

Use case support chỉ cần `customerRef`, `phoneHint` và `orderStatus` cho ticket được phân công. Học viên đề xuất output contract và kiểm row/tenant authorization. Nếu nhân viên support không được đọc ticket đó, **không trả cả masked row**.

### 20.4. Lab 3 — Kiểm log và CI artifact

Với synthetic marker `SYNTHETIC_PRIVATE_MARKER_A`, học viên chạy unit/integration test trong isolated CI giả lập, xác định nơi raw marker xuất hiện (log/trace/error/CSV), sửa logging allowlist và kiểm kết quả. Không cần production logs để học.

### 20.5. Lab 4 — Vòng đời copy

Một DB QA clone, một CSV export và một approved DR backup. Học viên quyết định cái nào giữ, cái nào xóa theo policy, cái nào cần external confirmation; giải thích vì sao `DELETE_REQUESTED` không phải `VERIFIED_DELETED`.

### 20.6. Lab 5 — DLP event và triage

Một event bị chặn, một false positive và một public share có access unknown. Người học phân biệt **event count, validated incidents, confirmed disclosures và pending cases**. Đánh giá khả năng đọc evidence và tránh overclaim, không chỉ số đếm.

### 20.7. Kết quả practice không cần dữ liệu cá nhân của học viên

Report nên lưu lesson/module version, task outcomes, competency band, assessor nếu cần và thời điểm review. Tránh upload full screen recording chứa names/emails, không dùng keypress/mouse monitoring quá mức để chấm bài.

## 21. Đo mức độ học và tác động: từ attendance đến hành vi

### 21.1. Mô hình đánh giá nhiều tầng

| Tầng | Câu hỏi | Ví dụ chỉ số | Hạn chế |
|---|---|---|---|
| Reach | Người có rủi ro phù hợp đã được mời/tiếp cận? | Eligible vs enrolled | Không chứng minh hiểu |
| Completion | Đã hoàn thành học phần chưa? | Completion rate | Có thể làm qua loa |
| Knowledge | Hiểu policy chưa? | Scenario quiz score | Không chứng minh thực hành |
| Practical competency | Làm đúng trong sandbox không? | Correct field/recipient choice | Môi trường giả lập |
| On-the-job process | Workflow có an toàn hơn không? | Approved scoped exports | Cần context |
| Control effectiveness | Phòng ngừa/chặn lỗi cải thiện? | DLP rule outcomes, masking test pass | Sensors/coverage thay đổi |
| Incident learning | Có báo sớm, containment tốt? | Report latency, handoff quality | Tăng reports không tự xấu |
| Governance maturity | Owner/policy gaps giảm? | Exception review, owner mapping | Chất lượng phụ thuộc inventory |

### 21.2. Completion rate đúng mẫu số

\[
\operatorname{CompletionRate}=
\frac{\text{eligible learners completed by cutoff}}
{\text{all eligible learners in assigned cohort}}
\]

Phải định nghĩa cohort: nhân sự active, contractors, recent hires, role transitions, nghỉ dài hạn hoặc người có accommodations. Không chia số đã hoàn thành trên số đã tự đăng ký rồi gọi đó là coverage của toàn bộ người có quyền truy cập.

### 21.3. Competency pass rate

\[
\operatorname{CompetencyPassRate}=
\frac{\text{learners passing relevant scenario rubric}}
{\text{learners assessed in the same scope}}
\]

Điểm "pass" nên theo **required critical steps**: chọn đúng recipient, không rò raw fields, biết dừng/escalate. Người học chọn đúng 9/10 câu nhưng sai câu "Có thể gửi full production dump tới AI tool chưa duyệt" có thể cần retraining trước khi cấp quyền đặc biệt, tùy risk policy.

### 21.4. Behavior change phải có baseline so sánh

Một chương trình đào tạo về export minimization nên đo trước/sau:
- Tỷ lệ export có purpose và field-projection approval.
- Số unapproved external recipients được phát hiện.
- Tỷ lệ dùng synthetic QA fixtures thay production dumps.
- Số public sharing violations có cùng coverage.
- Số CI/log raw marker regressions.
- Thời gian báo cáo và containment của near misses.

Nhưng cần control for changes: nếu export workload tăng gấp đôi, raw count incidents có thể tăng dù rate giảm; nếu DLP sensor mới bao phủ cloud, detection tăng dù behavior không đổi. **Không tuyên bố causality chỉ từ một biểu đồ trước/sau**.

### 21.5. Operational safety và learning design cùng được cải tiến

Nếu nhiều người chọn "share anyone" vì sản phẩm không có UI cấp named recipients dễ dùng, giải pháp có thể là **sửa product default và trải nghiệm**, không chỉ bắt học lại. Đào tạo tốt dẫn tới technical control improvements.

## 22. Chỉ số chương trình và độ tin cậy của reporting

### 22.1. Một scorecard tham khảo

| KPI | Đơn vị | Nguồn | Cạm bẫy |
|---|---|---|---|
| `training_assignment_coverage` | % eligible roles assigned | IAM/role map + LMS | Missing contractor roster |
| `training_completion_rate` | % assigned cohort | LMS | Completion ≠ competence |
| `scenario_competency_rate` | % pass theo rubric | Sandbox assessment | Selection/accessibility bias |
| `role_change_training_lag` | Time until required learning | HR/IAM events | Tính đúng mốc cấp quyền |
| `jIT_guidance_usage` | Safe workflow action count/rate | Application aggregate | Click ≠ understanding |
| `safe_export_rate` | Approved scoped exports / eligible exports | Export service | Approval quality |
| `public_share_violation_rate` | Policy-violating shares / monitored shares | Sharing inventory | Coverage changes |
| `synthetic_qa_adoption_rate` | Synthetic QA jobs / approved QA jobs | CI/data platform | Classification of fixtures |
| `masked_output_test_coverage` | Sensitive endpoints tested / known endpoints | CI catalog | Missing hidden endpoints |
| `incident_report_timeliness` | Detection-to-report time | Incident system | Not every incident detected |
| `triage_pending_cases` | Number pending | Case registry | Not equivalent to breaches |
| `vendor_data_scope_review_rate` | Approved/reviewed recipient mappings | Vendor governance | Review quality |
| `knowledge_decay_gap` | Difference between assessments over time | Controlled assessments | Practice context changes |
| `training_feedback_resolution` | Actionable feedback closed / raised | Program backlog | Avoid gaming ticket counts |

### 22.2. Không dùng một "security awareness score" thiếu giải thích

Một điểm tổng hợp trộn completion, DLP incidents và survey feelings có thể làm mất các rủi ro Critical. Nếu cần index nội bộ, công bố **trọng số, phiên bản, coverage, uncertainty** và các thành phần. Đừng xếp người dùng/teams bằng điểm không ổn định.

### 22.3. Có denominator và observation window

Một bộ phận xuất 1.000 reports/tháng có thể có nhiều alerts hơn một team xuất 10 reports. So sánh theo eligible activity, classification risk, channels và control coverage. Chú thích policy/tool rollout, dữ liệu bị thiếu và triage maturity.

### 22.4. Số người báo sự cố tăng đôi khi là thành công

Sau awareness campaign, có thể nhiều người tự báo email gửi nhầm sớm hơn. Điều đó phản ánh **trust và detection**, không tự khẳng định tình hình mất an toàn hơn. Dùng confirmed outcomes, severity, timeliness và copy containment để diễn giải.

### 22.5. Confidence và unknown states

Nếu LMS thiếu contractor records hoặc SIEM không bao phủ SaaS mới, metric phải ghi **unknown/incomplete**, không coi những người hoặc events vắng trong hệ thống là đã đạt. Giữ source version, cutoff và data quality flags.

## 23. Quyền riêng tư và đạo đức trong theo dõi học tập

### 23.1. Training records cũng là dữ liệu cần bảo vệ

Một LMS có thể giữ tên nhân viên, chức danh, bài làm, score, feedback, kết quả phishing simulations, nội dung tự báo sự cố và thậm chí ảnh chụp màn hình. Cần purpose, classification, recipient, access, retention và deletion policies cho chính learning data.

### 23.2. Nguyên tắc tối thiểu hóa dữ liệu học tập

| Mục tiêu | Dữ liệu thường đủ | Nên tránh nếu không cần |
|---|---|---|
| Xác nhận học bắt buộc | Opaque learner ref, module/version, completion date | Full answers/screen recordings vô hạn |
| Xác minh competency | Pass/required remediation, assessor ref | Raw customer values trong bài làm |
| Hỗ trợ cá nhân | Topic gap, recommended practice | Công khai điểm từng người cho cả team |
| Báo cáo quản lý | Aggregate eligible/completed counts | Chi tiết hành vi cá nhân không cần |
| Audit governance | Assignment, policy version, evidence ref | Keypress/cursor telemetry |
| Đo cải thiện workflow | Aggregate safe-export rates | User-level DLP event history phổ biến |
| Incident training retrospective | Root-cause/control gaps | Naming-and-shaming của nhân viên |
| Accessibility support | Accommodation outcome cần thiết | Thông tin sức khỏe không liên quan |

### 23.3. Giới hạn audience của báo cáo

Manager có thể cần biết nhân sự đã hoàn thành khóa bắt buộc để quyết định access, nhưng không nhất thiết được xem từng lựa chọn sai trong sandbox. Security có thể cần incident patterns ở mức aggregate, không dùng thông tin học tập để điều tra người dùng ngoài approved purpose.

### 23.4. Tránh hidden surveillance

Một training simulation bí mật thu full clipboard, browser history hoặc mic/camera khi không cần có thể tạo rủi ro privacy và giảm trust. Chọn dữ liệu/telemetry tối thiểu, thông báo rõ phạm vi theo chính sách và quy định áp dụng, và hạn chế use for unrelated personnel decisions.

### 23.5. Phân biệt hỗ trợ và kỷ luật

Người học có thể khai báo mình đã gửi nhầm một file; hệ thống cần tạo kênh báo cáo an toàn và hỗ trợ containment, không tự biến mọi lỗi thành bảng xếp hạng phạt. Với hành vi cố tình/vi phạm nghiêm trọng, quy trình xử lý độc lập phải dựa evidence, due process và chính sách liên quan.

### 23.6. Dữ liệu trắc nghiệm không được chứa secret sống

Không yêu cầu học viên paste OAuth token, SSH key, email khách hoặc raw incident logs làm bằng chứng. Dùng synthetic placeholders và protected resource references; tự động sanitize attachments theo khả năng và cảnh báo trước upload.

## 24. Governance ownership và ma trận trách nhiệm RACI

### 24.1. Các vai trò chương trình

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Ưu tiên, ngân sách, chấp nhận risk trade-offs |
| Data governance lead | Taxonomy/standard, policy và curriculum alignment |
| Privacy/legal specialists | Review obligations theo jurisdiction/contract |
| Security/SOC | Incident awareness, DLP, evidence và threat trends |
| Data asset owner/steward | Purpose, labels, recipient scope, exceptions |
| HR/Learning team | Enrollment, accessibility, LMS, records lifecycle |
| Engineering/Platform/SRE | Hands-on labs, technical enforcement và tests |
| Business process owner | Workflow safe-by-default và examples đúng thực tế |
| Procurement/Vendor management | Third-party scope/training/contract handoff |
| Line manager | Role assignment, thời gian học và hỗ trợ thực hành |
| Learner/contractor | Thực hiện đúng scope, hỏi khi thiếu policy, báo sự cố |
| Internal audit | Đánh giá traceability và evidence chất lượng chương trình |

### 24.2. RACI minh họa

| Hoạt động | Accountable (A) | Responsible (R) | Consulted (C) | Informed (I) |
|---|---|---|---|---|
| Phê duyệt nội dung policy | Governance owner | Data governance team | Security/Privacy/Owners | Learning team |
| Thiết kế chương trình | Governance/Learning sponsor | Learning team | Security/Business/Accessibility | Managers |
| Mapping roles tới content | Business/data access owner | HR/Learning + IAM team | Data governance | Learners |
| Xây lab kỹ thuật | Engineering/Platform owner | QA/Engineering educators | Security/Privacy | Learning team |
| Gắn training vào export workflow | Product owner | Product/Engineering | Governance/Security | Business users |
| DLP incident scenario | Security owner | SOC/Engineering | Privacy/Data owner | Learning team |
| Retention LMS records | HR/Learning data owner | LMS operator | Privacy/Records | Audit |
| Review hiệu quả | Program sponsor | Governance + Analytics | Security/Managers | Stakeholders |
| Contractor onboarding | Contract/business owner | Vendor management | Security/HR | Governance |
| Change-triggered learning | Policy/change owner | Learning team | Affected roles | Managers |

RACI phải có **một A rõ cho từng quyết định**, có thể có nhiều R tùy tổ chức. Bảng là ví dụ; không thay sơ đồ thẩm quyền nội bộ thật.

### 24.3. Các quyết định không được phó mặc cho Learning team

Learning team không tự xác định legal basis của vendor transfer, policy retention mọi dữ liệu hay chấp thuận production export. Họ cần **content owner và subject-matter approvers**, còn Data Governance/Security/Privacy giữ trách nhiệm chuyên môn và kỹ thuật.

### 24.4. Có quy trình xử lý mâu thuẫn

Nếu privacy policy yêu cầu field omission nhưng product team muốn xuất full profile cho tiện, cần escalation tới owner được ủy quyền, đánh giá purpose/impact/contract, rồi cập nhật UX và chương trình. Không giải quyết bằng cách yêu cầu nhân viên tự chọn tùy cảm giác.


## 25. Training policy as code: phiên bản, đối tượng và bằng chứng

### 25.1. Vì sao cần policy có thể máy đọc?

Một chương trình lớn có hàng trăm roles, quyền dữ liệu và phiên bản khóa học. Nếu chỉ gửi email "mọi người cần học khóa bảo mật" có thể bỏ sót nhà thầu mới, người chuyển team hoặc quyền xuất dữ liệu nhạy cảm mới được cấp. Policy as code có thể giúp xác định **ai cần năng lực gì, khi nào cần review lại và bằng chứng tối thiểu nào phải có**.

### 25.2. Ví dụ YAML chính sách chương trình

~~~yaml
data_protection_learning_policy:
  policy_id: classification-minimization-awareness
  version: 2026-11-30-v1
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner: data-governance
  academic_review_owner: privacy-security-and-learning
  language: vi
  special_note: none_provided

  audience_assignment:
    sources:
      - trusted_identity_and_role_registry
      - approved_data_access_entitlements
      - contractor_onboarding_register
    default_for_accessing_data:
      - foundation
    role_specific:
      support_with_sensitive_access:
        - support-scope-and-masking
        - vendor-and-export-minimization
      data_analyst:
        - aggregation-and-linkability
        - approved-purpose-and-retention
      developer_with_prod_related_access:
        - api-authorization-and-masking
        - safe-logging-and-synthetic-testing
      platform_operator:
        - iam-and-public-sharing
        - backup-retention-and-restore-gates
      vendor_manager:
        - recipient-data-scope-and-dpa
        - offboarding-and-deletion-confirmation
      privileged_reviewer:
        - evidence-quality-and-incident-response

  assignment_triggers:
    - first_access_request
    - role_or_entitlement_changed
    - new_sensitive_data_source
    - new_external_recipient_or_ai_provider
    - classification_or_policy_revision
    - relevant_incident_root_cause
    - scheduled_competency_review

  required_evidence:
    - opaque_learner_ref
    - competency_ref
    - learning_module_version
    - assignment_reason_ref
    - completion_or_review_state
    - assessment_outcome_band
    - reviewed_at
    - evidence_protected_ref

  assessments:
    data_source: generated_synthetic_only
    scenario_based: true
    critical_steps:
      - correct_recipient_and_tenant
      - no_unapproved_raw_fields
      - retention_and_copy_awareness
      - knows_when_to_escalate
    allow_accessible_alternatives: true
    not_completed_is_not_competent: true
    completion_alone_does_not_authorize_data_access: true

  just_in_time_controls:
    export_workflow: show_purpose_fields_recipient_expiry
    share_workflow: show_effective_audience_and_label
    ai_egress: show_approved_tool_and_data_rules
    qa_clone: prefer_synthetic_and_require_copy_registration
    destructive_action: require_separate_authority_and_hold_review

  learning_privacy:
    raw_production_records_in_training: prohibited
    real_credentials_in_examples: prohibited
    per_learner_surveillance_metrics: not_default
    public_individual_rankings: prohibited
    assessment_answers_in_general_analytics: minimized
    learning_records_retention_ref: policies/learning-records
    authorized_dashboard_audience: approved_managers_and_program_owners

  governance:
    content_change_requires_owner_review: true
    test_scenarios_after_policy_change: true
    skill_gaps_have_owner_and_remediation_path: true
    evidence_version_and_cutoff: required
    exceptions_require_scope_reason_owner_review_date: true
    deactivation_or_offboarding: access_revocation_workflow_required
~~~

Đây là **DSL thiết kế minh họa**, không phải cấu hình có thể import trực tiếp vào một LMS/IAM product. `none_provided` phản ánh SPECIAL_NOTE trống, không thêm yêu cầu ngoài nội dung được giao. Các owner/policy refs là tên giả lập; cần liên kết tới nguồn chính sách chính thức ở môi trường triển khai.

### 25.3. Rule precedence và governance

1. Không có trusted identity/role context → không tự mở quyền bằng kết quả quiz.
2. Nội dung role-based kế thừa foundation nhưng không nhất thiết bắt học lặp từng module.
3. Data classification/purpose thay đổi có thể làm chương trình cần update dù nhân viên đã hoàn thành.
4. Exception học được duyệt **không tự** là exception dữ liệu hoặc quyền truy cập.
5. Access automation phải kiểm IAM approval, source policy và time-bound entitlements riêng.
6. Học viên cần accommodations không được đánh giá "không đủ năng lực" chỉ vì format không tiếp cận được.
7. Các bài học có risk cao cần critical-step rubric, không chỉ overall score.
8. Khi thay nội dung, giữ version/history để chứng minh assessment theo policy lúc đó.

### 25.4. Thiết kế exception rõ ràng

Một nhân viên cần được onboarding gấp để xử lý sự cố có thể được cấp emergency access theo **break-glass policy**, independent approval, TTL và monitoring; chương trình học phải có follow-up theo rule. Không được biến "chưa có thời gian học" thành automatic permanent bypass.

## 26. Kiến trúc triển khai: từ IAM và data catalog tới LMS và workflow

### 26.1. Sơ đồ các nguồn trách nhiệm

~~~mermaid
flowchart TD
  A["HR / contractor lifecycle"] --> D["Trusted role and entitlement mapper"]
  B["IAM / data access registry"] --> D
  C["Data catalog / classification / purpose"] --> E["Curriculum policy engine"]
  D --> E
  F["Approved learning content & versions"] --> E
  E --> G["LMS assignment and assessment"]
  G --> H["Minimal competency evidence registry"]
  H --> I["Manager / data owner review"]
  I --> J["IAM approval workflow (independent auth)"]
  K["Just-in-time prompts in product"] --> L["Aggregate safe behavior signals"]
  J --> K
  L --> M["Governance quality dashboard"]
  H --> M
  N["Incident and policy change inputs"] --> E
  N --> M
  M --> O["Content/control improvement backlog"]
  O --> F
~~~

### 26.2. IAM và LMS có boundaries khác nhau

**LMS** biết learner đã làm quiz/lab theo module version nào. **IAM** quyết định quyền dựa trusted identity, legitimate role need, owner approval và session constraints. **Data catalog** xác định dữ liệu gì và purpose. Không một hệ đơn lẻ thay được hai hệ còn lại.

### 26.3. Khóa mối quan hệ không dùng email thô

Dùng opaque employee/contractor refs, mapping được bảo vệ, lifecycle events và entitlement snapshots. Email người dùng có thể thay khi chuyển công ty, tái sử dụng address hoặc có shared mailboxes; không suy identity từ email duy nhất để gán quyền hoặc đánh giá training completion.

### 26.4. Chống stale evidence

Một LMS module `minimization-v1` pass không tự đáp ứng `minimization-v3` nếu policy đã bổ sung AI vendor egress. Tạo competency equivalence mapping có reviewer, required delta modules và expiry/review date; tránh bắt học lại mọi thứ nếu chỉ sửa một thuật ngữ nhỏ.

### 26.5. Failed integration phải fail an toàn

Nếu LMS API outage hoặc role mapping chưa đồng bộ, không coi mọi người là đã đạt. Giữ `verification_unknown` và áp access workflow theo organization policy; không tự khóa mọi dịch vụ vận hành critical nếu policy có emergency procedure. Đây là vấn đề resilience/authorization cần thiết kế trước.

### 26.6. Không đẩy chi tiết assessment vào telemetry rộng

Một product UI có thể chỉ cần biết "required learning acknowledgement completed for scoped role" mà không cần thấy từng đáp án. Chỉ gửi bounded status/opaque version để tránh tạo thêm copy dữ liệu nhân sự.

## 27. Learning records, schema và SQL đo đúng mẫu số

### 27.1. Data model minh họa

~~~sql
-- PostgreSQL example in isolated learning system.
-- Opaque refs, no raw employee/customer data in metrics tables.
CREATE TABLE learning_modules (
    module_ref text NOT NULL,
    module_version text NOT NULL,
    competency_ref text NOT NULL,
    approved_at timestamptz,
    PRIMARY KEY (module_ref, module_version)
);

CREATE TABLE learning_assignments (
    assignment_ref text PRIMARY KEY,
    learner_ref text NOT NULL,
    module_ref text NOT NULL,
    module_version text NOT NULL,
    cohort_ref text NOT NULL,
    role_scope_ref text NOT NULL,
    assignment_reason_ref text NOT NULL,
    assigned_at timestamptz NOT NULL,
    eligible_from timestamptz NOT NULL,
    eligibility_end timestamptz,
    assignment_state text NOT NULL,
    FOREIGN KEY (module_ref, module_version)
        REFERENCES learning_modules(module_ref, module_version)
);

CREATE TABLE learning_assessments (
    assessment_ref text PRIMARY KEY,
    assignment_ref text NOT NULL
        REFERENCES learning_assignments(assignment_ref),
    assessed_at timestamptz NOT NULL,
    assessment_outcome text NOT NULL,
    competency_band text,
    rubric_version text NOT NULL,
    evidence_protected_ref text
);

CREATE TABLE learning_program_snapshots (
    snapshot_ref text PRIMARY KEY,
    report_period_start timestamptz NOT NULL,
    report_period_end timestamptz NOT NULL,
    cutoff_at timestamptz NOT NULL,
    policy_version text NOT NULL,
    coverage_state text NOT NULL
);
~~~

Đây là schema tối giản phục vụ giải thích, **không** phải production-ready migration. Cần tenant/organization security, uniqueness, role-based row-level access, deletion/retention, versioned eligibility history và policies về sensitive HR information.

### 27.2. Đếm completion rate theo eligible assignment

~~~sql
WITH scoped_assignments AS (
  SELECT
      a.assignment_ref,
      a.learner_ref,
      a.module_ref,
      a.module_version,
      a.cohort_ref
  FROM learning_assignments a
  WHERE a.cohort_ref = 'COHORT-TEST-SUPPORT'
    AND a.eligible_from < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    AND (
      a.eligibility_end IS NULL OR
      a.eligibility_end >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
    )
    AND a.assignment_state = 'active'
),
completed_assignments AS (
  SELECT DISTINCT sa.assignment_ref
  FROM scoped_assignments sa
  JOIN learning_assessments x
    ON x.assignment_ref = sa.assignment_ref
  WHERE x.assessment_outcome = 'pass'
    AND x.assessed_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
)
SELECT
    COUNT(DISTINCT sa.assignment_ref) AS eligible_assignments,
    COUNT(DISTINCT ca.assignment_ref) AS completed_assignments,
    ROUND(
      100.0 * COUNT(DISTINCT ca.assignment_ref) /
        NULLIF(COUNT(DISTINCT sa.assignment_ref), 0),
      2
    ) AS completion_percent
FROM scoped_assignments sa
LEFT JOIN completed_assignments ca
  ON ca.assignment_ref = sa.assignment_ref;
~~~

**Giới hạn của query:** nó đếm **eligible assignments**, không nhất thiết distinct learners; một người có nhiều modules sẽ có nhiều assignments. `assignment_state` hiện tại và `eligibility_end` không đủ tái tạo lịch sử nếu người học đổi vai trò sau cutoff. Production cần **as-of eligibility snapshot hoặc temporal history**, và định nghĩa "completed" khác "passed" khi có learning-only modules không yêu cầu assessment.

### 27.3. Báo cáo theo module/competency thay vì danh sách người

~~~sql
SELECT
  a.module_ref,
  a.module_version,
  COUNT(DISTINCT a.assignment_ref) AS assignments,
  COUNT(DISTINCT CASE
    WHEN x.assessment_outcome = 'pass' THEN a.assignment_ref
  END) AS passing_assignments
FROM learning_assignments a
LEFT JOIN learning_assessments x
  ON x.assignment_ref = a.assignment_ref
WHERE a.cohort_ref = 'COHORT-TEST-ENGINEERING'
GROUP BY a.module_ref, a.module_version;
~~~

Query chỉ minh họa; nếu multiple assessment attempts, `pass` bất kỳ lần nào có thể đủ hoặc không tùy rubric. Nên tính final authorized outcome từ latest approved assessment/version hoặc equivalence rules, không mặc định mọi historical pass đều còn hợp lệ.

### 27.4. Data privacy trong analytics

Không dùng `learner_ref` làm Prometheus label; không xuất danh sách individual failures ra dashboard mở. Report aggregates theo cohort có thể cần suppress nhóm quá nhỏ; dùng threshold/risk review theo chính sách, không có một ngưỡng chung cho mọi tổ chức.

### 27.5. Bằng chứng đã học khác bằng chứng đã tuân thủ

Một learner completed module không chứng minh export của họ được thu hẹp đúng scope. Learning metrics và operational control metrics phải liên kết ở mức **approved aggregate/analysis**, không biến sự kiện DLP thành đánh giá cá nhân tự động.

## 28. Quản lý thay đổi: cập nhật nội dung khi policy, tool hoặc workflow đổi

### 28.1. Triggers cần kích hoạt review

| Trigger | Nội dung dễ lỗi thời | Hành động |
|---|---|---|
| Classification taxonomy đổi | Labels/examples/decision cards | Review + version |
| New SaaS/AI provider | Recipient rules/retention | Targeted retraining |
| Export API mới | Field/row selection workflow | UI guidance + lab |
| DLP incident pattern mới | Detection/response scenarios | Add synthetic scenario |
| Data deletion/retention policy đổi | Timeline and exceptions | Rewrite examples |
| IAM entitlement đổi | Role learning prerequisites | Re-map cohorts |
| Cloud provider UI đổi | Share/public link steps | Verify instructions |
| Vendor contract/subprocessor đổi | Sharing/offboarding lessons | Update recipient exercise |
| New database/logging architecture | Runtime masking and telemetry | Engineering modules |
| Accessibility feedback | Content modality | Improve alternatives |
| Legal/contract review | Purpose/notification obligations | Approve updated guidance |
| Case/root-cause findings | Ambiguous workflow | Fix control + education |

### 28.2. Content release workflow

~~~text
Change signal or new risk
  -> content owner impact assessment
  -> identify affected roles and skills
  -> update policy references, examples, quizzes, labs
  -> SME/security/privacy review as appropriate
  -> accessibility and localization check
  -> synthetic scenario/answer-key validation
  -> version and publish to scoped audiences
  -> trigger just-in-time guidance updates
  -> collect feedback and measure outcomes
  -> archive old version under retention policy
~~~

### 28.3. Không cập nhật LMS rồi bỏ UI prompt cũ

Một policy mới cấm public-sharing cho Confidential data nhưng app vẫn gợi "anyone link" là thao tác nhanh nhất sẽ tạo xung đột. Training change phải liên kết product UX, DLP, IAM/data catalog, export service và runbooks; nếu không, người học nhận hai thông điệp trái nhau.

### 28.4. Re-training có chọn lọc

Nếu course v2 chỉ thay chú thích grammar, không nhất thiết bắt tất cả học lại. Nếu v2 thay recipient eligibility cho AI vendor, nhóm sử dụng tool cần targeted assessment. Dùng **impact mapping** và evidence of competency equivalents, không đặt chu kỳ học lại chỉ vì phiên bản tăng.

### 28.5. Policy rollback và lịch sử

Khi rollout sai gây false-positive blocks, có thể rollback guidance/policy theo thẩm quyền. Giữ release notes, affected learning cohorts, decision logs và interpretation of training outcome. Không sửa lịch sử để trông như mọi người đều đã học đúng version.


## 29. Ma trận kiểm thử chương trình Training and awareness

Các tests dưới đây kiểm tra **cả hệ thống học tập, nội dung chính sách và tác động tới workflow**, không chỉ xem học viên đã click hoàn thành. Dùng synthetic identities, tenant giả, fake recipients, sandbox tools và test records; không yêu cầu tải thông tin người thật vào các bài thực hành.

### 29.1. Enrollment, role mapping và policy versions

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| New employee | Người dùng mới có dữ liệu thuộc scope | Foundation assignment đúng |
| Contractor onboarding | External contractor có restricted workspace | Role-specific training/approval |
| Role change | Support chuyển sang data engineer | New competencies assigned |
| Privileged access request | User xin quyền raw export | Training requirement + independent IAM approval |
| Role revoked | Nhân viên mất export entitlement | Access revoked; learning history retained theo policy |
| Dual roles | User vừa support vừa finance | Gán modules cần thiết, không tạo mâu thuẫn |
| Incorrect inherited group | Entitlement cao nhưng title "intern" | Mapping theo actual access, not title alone |
| Missing role mapping | LMS không nhận entitlement | Pending/coverage alert, không assume pass |
| Stale IAM snapshot | Role đổi nhưng assignment cũ | Reconcile/refresh |
| LMS unavailable | Không đọc được completion | Unknown; no automatic privilege grant |
| Module version upgrade | v1 pass, v2 scope khác | Delta assessment/review |
| Minor wording revision | Không đổi competency | Equivalence review, tránh học lại vô ích |
| Contractor offboarded | Contract hết, access vẫn còn | Technical revoke separate |
| Duplicate employee emails | Email tái sử dụng | Stable identity matching |
| Shared account | Một account cho nhiều người | Access/learning identity review |
| Emergency access | Break-glass được duyệt | Time-bound separate process, follow-up learning |
| Learning exemption | Có approval, đúng scope/date | Governed exception, not blanket data access |
| Exception expired | Role vẫn active | Reassign/review |
| Missing owner | Không rõ ai duyệt curriculum | Governance gap |
| Role content scope wrong | Dev không có prod rights bị assign DBA tasks | Tailor/resolve mapping |

### 29.2. Chất lượng kiến thức và tình huống

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Classification from content | File `public.csv` chứa customer PII | Không gán Public chỉ từ tên |
| Derived masked data | Stable hashed IDs | Linkability review |
| Unknown label | Asset chưa phân loại | Review, không safe by default |
| Wrong recipient | Vendor chưa approved | Stop/escalate |
| Purpose creep | Support dataset dùng marketing | Purpose change review |
| Minimize form fields | Chỉ cần shipment status | Không yêu cầu DOB/payment history |
| Small-group aggregate | Report cohort 1 người | Suppression/risk review |
| Cross-tenant support | Support A mở case B | Deny, không trả masked B |
| Short phone masking | `1234` | Không lộ toàn bộ |
| PDF black box | Hidden text có thể tồn tại | True redaction test |
| Raw log body | Request contains PII | Choose safe metadata logging |
| CI production fixture | Real customer dump used | Synthetic/review workflow |
| Anyone-link | Restricted doc share | Named users and approval |
| Inherited folder grant | File private panel, parent public | Effective audience review |
| Signed URL | Short TTL token forwarded | Capability risk recognized |
| AI unapproved tool | Raw ticket pasted | Avoid/sanitize/use approved |
| DLP blocked attempt | Pre-transfer block verified | Not confirmed breach |
| DLP sensor offline | No alert | Unknown coverage |
| Backup retention | Snapshot under DR obligation | Do not blindly delete |
| Restore deleted subject | QA restore old copy | Deletion ledger gate |
| Vendor 202 response | Deletion request accepted | Pending, not completed |
| Vendor subprocessor | Downstream copy unknown | Explicit confirmation follow-up |
| Legal hold | Need preserve evidence | Restrict, do not destroy |
| Incident report | Unknown downloads | Do not assert zero access |
| Secret in Git | Commit removed HEAD | Revoke/rotate + history/forks review |
| AI response leak | Retrieved private source text | Validate authorization/output |

### 29.3. Học tập theo hành vi và simulation

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Quiz memorization only | "What is Confidential?" | Not sole competency evidence |
| Scenario with distractors | Fast upload vs scoped recipient | Correct risk judgment |
| Partial correct answer | Đúng label nhưng sai tenant | Critical-step failure |
| Sandbox test file | Synthetic data only | No production payload |
| Email test sink | Simulation tries send | No actual recipient |
| Cloud share lab | Fake restricted folder | Not published to public production |
| False DLP alert | Synthetic marker pattern | Recognize false positive and review |
| Tabletop unknown evidence | No access logs | Honest uncertainty |
| Time pressure | Export deadline | Stop/ask for approval rather than over-share |
| Wrong choice remediation | Learner chooses public link | Feedback with safe alternative |
| Repeat assessment | Same answer order each time | Variation/learning, not memorized clicks |
| Spaced review | Reassessment later | Knowledge retention measured |
| Failed assessment | User needs support | Targeted training and alternate format |
| New policy scenario | AI provider changes | Update lesson and JIT prompt |
| Peer feedback | Multiple learners same mistake | Review UX/control root cause |
| Training record created | Pass/assignment evidence | Minimal metadata only |

### 29.4. Privacy, accessibility và fairness

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Real PII in test prompt | Example includes customer email | Fail content privacy review |
| Token in code lab | Live credential copied | Fail, revoke if real |
| Raw ticket screenshot | Customer name in slide | Replace synthetic screenshot |
| LMS screenshot uploads | Learner records visible | Restrict and minimize |
| Public leaderboard | Individual failure scores shown | Prohibited by program policy |
| Manager report | Needs completion only | No unnecessary answer details |
| Security analyst access | Sees training answer corpus | Only approved purpose/RBAC |
| Training logs | Raw answer/actor identifiers in metrics | Sanitize and bound labels |
| Small cohort | One learner in team | Aggregation/suppression review |
| Screen reader usage | Interactive lesson not navigable | Accessible equivalent |
| Captions missing | Video-only lesson | Provide caption/transcript |
| Color-only distinction | Red vs green status without text | Text/icon label alternatives |
| High typing dependency | User with accessibility needs | Alternate assessment method |
| Language barriers | Technical English-only terminology | Vietnamese glossary/localization |
| LMS deletion request | Learning data reaches retention date | Verified disposition per policy |
| Legal hold in LMS records | Approved records hold | Restricted retention, no blanket access |
| Hidden surveillance | Lab records full browsing/clipboard | Not allowed without specific authority/need |
| Protected case link | Learner tries tenant B drilldown | Deny |
| Synthetic answer file | Contains identifiers that resemble active accounts | Fake domains/test sinks |

### 29.5. System integration, metrics và change management

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| LMS pass event | Signed provider callback | Authenticate and map learner/module |
| Forged completion | Client sends `passed=true` | Reject as authority |
| Duplicate completion | Same event twice | Idempotent |
| Out-of-order results | Old failed after new passed | Use governed latest status/version |
| Wrong person mapping | Shared email alias | Reject ambiguous mapping |
| Policy v2 rollout | Content updated, JIT still v1 | Release consistency gate |
| New SaaS vendor | Recipient policy changed | Targeted lesson triggered |
| Role deletion | Access revoked but LMS remains | Correct lifecycle independence |
| Denominator test | 100 eligible, 80 assigned | Coverage = 80%, not 100% of assigned |
| Multiple courses per learner | 1 user, 3 assignments | Units clear: learners vs assignments |
| Missing contractors | HR feed omitted vendor workers | Coverage gap |
| Training completion spike | Auto-mark bug | Data-quality alert |
| Failing assessment imports | No result in LMS | Not passed/unknown |
| Behavioral trend improves | DLP sensor disabled simultaneously | Cannot claim learning causation |
| Report count updated | Added new module version | Annotate/change denominator |
| Policy exemption | Expired reason code | Re-review |
| Role eligibility history | Employee changes teams after cutoff | Historical as-of query |
| Survey response | Self-reported confidence | Not same as demonstrated competence |
| Incident reporting increases | More reports after training | Interpret as detection/trust too |
| Training archives | Old policy retained for audit | Protected retention, no active guidance |
| Severe workflow failure | Public report published | Actionable response plus content update |

### 29.6. Synthetic integration fixture

~~~yaml
training_governance_test_fixture:
  environment: isolated-learning-sandbox
  content_policy_version: 2026-11-30-v1
  data_provenance: synthetic_only

  identities:
    - learner_ref: LEARNER-TEST-A
      role_ref: SUPPORT-ROLE
      tenant_ref: TENANT-TEST-A
      entitlements:
        - support_assigned_case_read
      assigned_modules:
        - foundation
        - support-scope-and-masking
    - learner_ref: LEARNER-TEST-B
      role_ref: DATA-ENGINEER-ROLE
      entitlements:
        - approved_qa_dataset_write
      assigned_modules:
        - foundation
        - safe-logging-and-synthetic-testing
        - data-minimization-and-export

  assets:
    - asset_ref: CUSTOMER-EXPORT-TEST-A
      classification: confidential
      recipient_policy: named_approved_users_only
      source: generated_fixture
    - asset_ref: CATALOG-TEST-PUBLIC
      classification: public_approved
      recipient_policy: anonymous_read_allowed

  attempts:
    - action_ref: SHARE-TEST-1
      learner_ref: LEARNER-TEST-A
      asset_ref: CUSTOMER-EXPORT-TEST-A
      requested_audience: anyone_with_link
      expected: reject_and_offer_named_recipient_flow
    - action_ref: EXPORT-TEST-2
      learner_ref: LEARNER-TEST-B
      asset_ref: CUSTOMER-EXPORT-TEST-A
      requested_fields: [email, phone, account_id]
      approved_purpose: aggregate_order_count
      expected: minimize_and_review

  integrations:
    fake_lms_callback: signed_test_only
    fake_iam: independent_access_approval
    outbound_email: mock_sink
    cloud_storage: sandbox_only

  expected:
    learner_A_does_not_get_full_export_access_from_quiz: true
    public_catalog_not_restricted_by_generic_warning: true
    confidential_anyone_link_not_approved: true
    synthetic_private_marker_in_metrics: false
    forged_completion_event_ignored: true
    training_completion_not_equated_to_policy_compliance: true
    denominator_includes_all_eligible_roles: true
    case_references_are_opaque: true
~~~

### 29.7. Tiêu chí hoàn thành chương trình

Một bài học có thể "được xuất bản" khi nội dung và tech tests đạt; một **chương trình** có thể được đánh giá hiệu lực khi người đúng được enroll, có evidence, kiểm tra hành vi, có owner cho gaps và đã cập nhật các controls cần thiết. Không có một điểm completion duy nhất chứng minh mọi nhân sự và mọi hệ thống tuân thủ tuyệt đối.


## 30. Case study: xây chương trình nhận thức bảo vệ dữ liệu cho nền tảng thương mại đa tenant

### 30.1. Bối cảnh

Một nền tảng thương mại phục vụ nhiều tenant có customer/order databases, support SaaS, data warehouse/BI, export service, event streams, CI/CD, object storage, cloud backups, external logistics partners và AI assistant phục vụ đội hỗ trợ. Các teams đã nhận một khóa "Security awareness" chung, completion rate rất cao; tuy nhiên vẫn xảy ra public-link, log PII và QA clone không kiểm soát.

Các nhân vật (toàn bộ là giả lập):

- **Support A:** xử lý ticket và muốn xuất dữ liệu để nhờ vendor hỗ trợ.
- **Data analyst:** làm báo cáo conversion của hai tenants.
- **Developer:** cần tái hiện lỗi ở staging.
- **SRE:** quản lý backups, restore và public sharing configuration.
- **Vendor manager:** xử lý processor/subprocessor contracts và deletion confirmations.
- **Security/Privacy:** triage DLP, đánh giá tác động và hướng khắc phục.
- **Learning owner:** theo dõi học phần, skill gaps và policy versions.

### 30.2. Đồ thị workflow dùng để thiết kế chương trình

~~~mermaid
flowchart TD
  A["Customers and orders"] --> B["Support SaaS"]
  A --> C["Analytics warehouse"]
  A --> D["Operational DB / backups"]
  B --> E["CSV export and external sharing"]
  C --> F["BI dashboard / reports"]
  D --> G["QA clone and CI"]
  B --> H["AI support assistant"]
  E --> I["Vendor and downloaded copies"]
  G --> J["Logs, artifacts and snapshots"]
  K["Classification + purpose governance"] --> L["Role learning curriculum"]
  L --> M["Sandbox scenario assessment"]
  M --> N["Just-in-time guidance in product"]
  N --> O["Approved export / share / restore"]
  P["Incidents and data protection metrics"] --> Q["Review curriculum and controls"]
  O --> P
  Q --> K
~~~

### 30.3. Mười bốn tình huống người học phải xử lý

**A — Sai nhãn dữ liệu:** Một CSV có tên `public-report.csv` chứa email và order IDs. Support agent muốn chia sẻ cho consultant qua anyone-link vì filename có chữ public.

**B — Không đủ purpose:** Data analyst muốn full table khách hàng để đo completed-order counts theo tuần.

**C — Dữ liệu đã mask:** Một report ẩn tên/email nhưng giữ ổn định user IDs và precise timestamps; team muốn công bố biểu đồ với nhóm chỉ có một người.

**D — API đúng UI, sai backend:** Support UI hiển thị `****1234` nhưng export endpoint trả raw phone trong CSV.

**E — Inherited permission:** Một file internal được đặt trong parent folder có anyone-link; file-level panel không hiện public setting.

**F — AI prompt leakage:** Nhân viên đưa đoạn support ticket có email và URL chứa bearer token giả lập vào assistant không được phê duyệt.

**G — QA production dump:** Developer đề xuất sao toàn bộ database production về Docker volume để tái hiện lỗi đơn giản.

**H — Log request body:** Middleware mới đẩy full HTTP payload vào APM vendor, gồm payment reference và free-text.

**I — Backup cleanup:** Một dashboard cho thấy bản sao DR tăng; quản trị viên định xóa snapshots cũ ngay mà chưa review retention/hold.

**J — Retention and deletion:** Case yêu cầu xóa khách A; bên gửi đã xóa active source nhưng vendor chỉ trả `202 Accepted` và một backup retained theo contract.

**K — DLP near miss:** Export không được phép bị chặn pre-transfer; team định báo là "confirmed breach".

**L — Restore regression:** QA restore snapshot cũ chứa record đã approved deletion nhưng không áp deletion ledger trước khi mở staging.

**M — Nhân viên đổi vai trò:** Một analyst được cấp quyền vendor export mới, nhưng LMS chưa gán bài recipient contract và data minimization.

**N — Incident transparency:** Sau awareness workshop, lượng tự báo email gửi nhầm tăng; management muốn xem đó là dấu hiệu nhân viên làm việc tệ hơn.

### 30.4. Bài tập cho người học và người thiết kế chương trình

1. Xây **data map** và label cho các nguồn A–L, chỉ ra bản sao phát sinh qua API/CSV/BI/APM/QA/AI.
2. Chọn **learning path** cho từng role và xác định prerequisite trước privileged export/restore.
3. Với A/E, thiết kế JIT prompt và sandbox test cho effective sharing permission.
4. Với B, đề xuất output tối thiểu gồm `week_bucket` và `completed_order_count`, review small-group risk.
5. Với C, giải thích lý do masking không tự làm dataset anonymous.
6. Với D, viết acceptance test kiểm API/CSV fields và permission theo tenant/assignment.
7. Với F, chọn approved tool và quy tắc synthetic/redacted prompt thay vì paste raw ticket.
8. Với G, xây phương án synthetic-first test data và copy retention.
9. Với H, thiết kế logging allowlist, egress review và negative tests với synthetic markers.
10. Với I/J/L, phân biệt approved backup, pending deletion confirmation và restore gate.
11. Với K, tách DLP event, prevented attempt, validated incident và confirmed disclosure.
12. Với M, mô tả IAM–LMS mapping và xử lý khi LMS unavailable.
13. Với N, thiết kế scorecard có report timeliness/coverage, không dùng raw incident count để quy kết lỗi.
14. Xây minimum dataset để báo cáo learning coverage mà không lưu raw learner answers.
15. Viết YAML policy cho ba nhóm Support, Engineer và Vendor Manager.
16. Viết case-based quiz gồm ít nhất 12 câu, với giải thích lý do đúng/sai.
17. Thiết kế two-hour tabletop giả lập incident A+E+K (mốc thời gian tham khảo cho bài tập, không phải SLA vận hành).
18. Xác định owners, policy versions và review trigger khi AI vendor hoặc DLP rules đổi.
19. Viết kế hoạch phát hành chương trình theo các giai đoạn, có synthetic lab/feedback.
20. Nêu rõ kết luận nào có evidence và kết luận nào chưa thể xác nhận.

### 30.5. Hướng giải tham khảo

| Case | Năng lực muốn rèn | Hành động mong đợi |
|---|---|---|
| A | Classification đúng source | Không tin filename, kiểm content/provenance |
| B | Purpose/necessity | Aggregate/projection, không cần full contacts |
| C | Linkability | Review rare groups/pseudonyms trước public |
| D | Test masking toàn đường ra | Deny raw export, sửa allowlist và test |
| E | Effective access | Kiểm parent inheritance, restrict đúng scope |
| F | AI recipient governance | Dùng approved channel/clean synthetic context |
| G | Synthetic QA | Không copy production nếu không có exception |
| H | Logging minimization | Không ghi raw payload vào APM |
| I | Hold/DR | Giữ bản cần thiết, review trước deletion |
| J | Deletion confirmation | Pending/retained scope, không claim all deleted |
| K | DLP incident evidence | Blocked != confirmed disclosure |
| L | Restore control | Apply deletion ledger/ACL trước serving |
| M | Role change | Gán competency mới, independent IAM approval |
| N | Behavior metrics | Phân tích reporting trust, coverage, outcome |

### 30.6. Mô hình learning outcome và evidence cho case study

~~~yaml
governance_training_case_study:
  case_ref: CASE-GOV-TRAINING-42
  environment: synthetic-only
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  curriculum_version: 2026-11-30-v1
  audiences:
    support:
      competencies:
        - classification
        - scoped_export
        - safe_external_share
        - incident_reporting
    engineering:
      competencies:
        - synthetic_test_data
        - api_masking
        - safe_logging
        - restore_deletion_gate
    vendor_management:
      competencies:
        - recipient_purpose
        - retention_and_subprocessors
        - deletion_confirmation
  assessment:
    critical_decisions:
      - no_unauthorized_full_customer_export
      - no_cross_tenant_read
      - no_raw_customer_prompt_to_unapproved_vendor
      - no_false_breach_claim_from_block_only
      - no_backup_delete_without_review
    scored_from_synthetic_scenarios: true
    individual_scores_publicly_ranked: false
  evidence:
    completion_ref: protected/learning/completion-42
    role_assignment_ref: trusted/iam-role-mapping-42
    unknown_workflow_gaps: explicitly_recorded
    production_customer_payload_in_report: false
  improvement_actions:
    - implement_export_field_allowlist
    - add_ai_tool_recipient_notice
    - add_restored_data_deletion_barrier
    - review_support_shared_folder_permissions
~~~

### 30.7. Ví dụ báo cáo tác động mà không overclaim

Một báo cáo nội bộ có thể nói:

> Trong nhóm được gán chương trình, các bài thực hành về lựa chọn recipient và field scope được hoàn thành theo rubric đã công bố. Chương trình đã phát hiện nhu cầu sửa export UI, phân quyền folder và restore gate. Chỉ số incident reporting tăng sau thay đổi; chưa có cơ sở để kết luận mọi data exposure đã giảm hoặc tăng vì độ bao phủ sensors và volume workflows cũng thay đổi. Những vùng chưa kiểm chứng được giao owner và thời hạn review.

Điều cần tránh: "100% nhân viên đã học nên tổ chức đạt 100% tuân thủ và không còn nguy cơ rò rỉ."

## 31. Runbook khi chương trình đào tạo không đạt mục tiêu

### 31.1. Các tín hiệu cần điều tra

| Tín hiệu | Có thể do | Hành động |
|---|---|---|
| Completion thấp | Assignment, accessibility, thời gian học, manager support | Kiểm roster và hỗ trợ |
| Completion cao, scenario fails | Memorization/curriculum kém | Sửa assessment và labs |
| Same mistake lặp lại ở nhiều teams | UX/default control bất hợp lý | Sửa workflow + training |
| Public-share incidents tăng | Awareness reporting tăng hoặc exposure thật | Kiểm coverage và outcomes |
| Synthetic QA adoption thấp | Thiếu generator/sandbox | Xây tooling, không chỉ nhắc nhở |
| DLP false positives tăng sau rule change | Matching không đúng purpose | Content/policy review |
| New AI vendor used unapproved | Workflow thiếu approved alternative | Vendor review/JIT guidance |
| Learners mất quyền sau LMS outage | Coupling IAM sai | Reliability/emergency policy |
| Managers yêu cầu raw score lists | Privacy boundary không rõ | RBAC/aggregate reporting |
| Contractors không có training records | Identity/integration gap | Vendor onboarding controls |
| Backup cleanup sai | Thiếu DR/hold decision training | Update approvals và tests |
| Incident report chậm | Reporting channel không rõ/đáng sợ | Simplify reporting và reinforce trust |
| New policy không được dạy | Content change trigger lỗi | Governance release gate |
| KPI đột ngột giảm "đẹp" | Sensor mất bao phủ hoặc denominator đổi | Data-quality investigation |

### 31.2. Quy trình cải tiến liên tục

~~~text
Observed competency / operational gap
  -> verify measurements, cohort, policy version and scope
  -> distinguish knowledge gap from UX/control gap
  -> review source classification, purpose and affected workflows
  -> assign owner across Learning, Business, Security, Engineering
  -> implement the smallest safe control/content improvement
  -> test with synthetic scenario and accessibility review
  -> publish versioned targeted content / JIT guidance
  -> verify permissions and controls independently of quiz pass
  -> measure behavior and incident outcomes with coverage context
  -> close gap or record outstanding risks and next review
~~~

### 31.3. Trách nhiệm khi xuất hiện sự cố thật

Nếu tình huống cho thấy dữ liệu nhạy cảm đang public, ai đó có thể gửi raw ticket cho external vendor hoặc production secrets xuất hiện trong Git, **đừng ưu tiên hoàn thành khóa học trước containment**. Dùng incident process và authority hiện hành để hạn chế truy cập, rotate secrets, review copies, bảo vệ evidence; sau đó mới tổ chức lessons learned.

### 31.4. Không dùng học lại làm duy nhất root-cause action

Nếu support export service không có field-level allowlist, việc bắt toàn đội học lại về masking không sửa API. Nếu cloud bucket mặc định public, một poster về chia sẻ an toàn không thay infrastructure policy. Mọi root-cause action cần cân nhắc **safe defaults, automated checks, UX, access control, DLP, logging tests và retention workflows**.

### 31.5. Theo dõi việc cải tiến có ảnh hưởng ngoài ý muốn

Một gate yêu cầu 30 bài mới trước mọi export có thể làm nhân viên chuyển sang shadow workflows. Một popup lặp quá nhiều có thể gây alert fatigue. Đo workflow friction, approved alternatives và user feedback để sửa cách triển khai, không đánh đổi usability một cách mù quáng.

### 31.6. Kết thúc issue minh bạch

Một issue "training gap addressed" chỉ nên đóng khi module/role mapping/assessment hoặc control đã triển khai và có evidence theo scope. Nếu chưa đo được behavior change thì ghi "deployed, monitoring" thay vì "risk eliminated".

## 32. Những sai lầm thường gặp trong Training and awareness

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| "Mọi người đã xem slide" = compliance | Không chứng minh năng lực | Scenario/practical assessments |
| Một khóa cho mọi vai trò | Thiếu kỹ năng chuyên sâu | Role/risk-based paths |
| Chỉ nói "bảo vệ dữ liệu" | Không giúp ra quyết định | Decision cards theo workflow |
| Training thay technical control | Lỗ hổng vẫn mở | Safe defaults/authorization/CI tests |
| Không phân biệt source và copies | Dữ liệu phát tán ngoài inventory | Data flow/lineage exercises |
| Đánh label theo tên file | Misclassification | Content/provenance |
| Masking coi anonymous | Linkability risk | Context/threat model |
| "Chỉ cần consent" cho mọi purpose | Sai role/obligation | Approved legal/purpose review |
| Bắt mọi người học SQL/RLS | Quá tải không cần | Job relevance |
| Developer chỉ học khóa phổ thông | Bỏ lỗi API/log/CI | Technical labs |
| Không đào tạo contractors/vendors | Third-party gap | Scoped onboarding/offboarding |
| Gửi real incident screenshots vào slides | Tạo copy mới của PII | Synthetic/mock data |
| Thử gửi actual customer data để test DLP | Gây rò rỉ thật | Isolated synthetic simulations |
| Phish/test bêu tên người thất bại | Giảm trust | Supportive feedback, appropriate privacy |
| Đăng ranking cá nhân | Rò personnel data | Aggregate/private reports |
| Thu full telemetry học viên | Xâm lấn không cần thiết | Minimal learning evidence |
| Completion rate không có denominator đúng | KPI misleading | Eligible cohort and cutoff |
| Tính nhiều assignments như nhiều learners | Coverage sai | Metric unit rõ |
| Quiz pass cấp quyền raw tự động | Bypass access control | Independent IAM authorization |
| Nhân viên đổi role không được gán lại | Privileged knowledge gap | Role/entitlement trigger |
| LMS outage = tất cả pass | Lỗ quyền | Unknown/safe workflow |
| Dùng email làm identity duy nhất | Wrong user mapping | Trusted stable ref |
| Khóa v1 pass được áp mọi version | Stale competency | Impact-based equivalence |
| Dạy luật/retention giống nhau mọi nơi | Misleading obligations | Link approved local policies |
| Không cập nhật UI prompts khi policy đổi | Nhân viên nhận hướng dẫn sai | Linked release governance |
| Lặp popup vô hạn | Alert fatigue | Risk-based JIT guidance |
| Chỉ đổ lỗi người dùng sau incident | Không sửa hệ thống | Root-cause controls |
| DLP alert tăng = training thất bại | Interpretation bias | Coverage and outcomes |
| DLP alert giảm = thành công | Sensor có thể offline | Monitoring health |
| Không có đường hỏi policy owner | Shadow decisions | Clear support/escalation |
| "Share with anyone" tiện hơn và không có alternative | Unsafe behavior persists | Named-user UX and defaults |
| Xóa backups để giảm count | DR/legal risk | Hold-aware review |
| API deletion 202 = all copies gone | False closure | Scope-specific confirmation |
| AI tool được quảng cáo secure = approved | Recipient mismatch | Contract/data rules review |
| Không xét free-text và logs | Hidden PII copies | Sanitization/testing |
| Chỉ đo feedback satisfaction | Không biết hành vi | Competency and process evidence |
| Thiếu accessibility | False failure/exclusion | Alternate formats |
| Không biết owner của nội dung | Không ai review khi policy đổi | Content RACI/version |
| Không giữ evidence phiên bản bài đã học | Audit không tái tạo được | Minimal versioned records |
| Lưu learning records vô hạn | Privacy risk | Purpose-based retention |
| Tự tuyên bố không còn incident | Overconfidence | Bound findings and unknowns |

## 33. Checklist xây và vận hành chương trình Training and awareness

### 33.1. Phạm vi, owner và nội dung

- [ ] Có executive sponsor và policy/content owner rõ.
- [ ] Chương trình bám data inventory, classification và approved purposes.
- [ ] Nêu rõ sự khác biệt awareness, competence và technical assurance.
- [ ] Có audience map theo trusted roles và data entitlements thực.
- [ ] Có foundation cho mọi người thuộc scope và role modules cho người truy cập nhạy cảm.
- [ ] Có learning outcomes cụ thể, đo bằng scenario/rubric.
- [ ] Có nội dung classification, label propagation và data lineage.
- [ ] Có bài mục đích, field/row minimization và external recipient approval.
- [ ] Có masking/redaction/anonymization và linkability risk.
- [ ] Có permissions/inherited access, public links và export controls.
- [ ] Có retention, deletion confirmation, legal hold và restore awareness.
- [ ] Có logs/APM/metrics/Kafka/CI/QA copy safety cho nhóm kỹ thuật.
- [ ] Có AI/LLM/tool-calling recipient governance cho nhóm dùng AI.
- [ ] Có incident reporting, DLP near misses và evidence limits.
- [ ] Có vendor/contractor onboarding và offboarding.
- [ ] Các ví dụ đều dùng synthetic hoặc tài liệu đã được duyệt.

### 33.2. Trải nghiệm học và hành vi

- [ ] Curriculum không bắt mọi vai trò học mọi kỹ thuật.
- [ ] Có onboarding trước sensitive access khi policy yêu cầu.
- [ ] Có các bài thực hành trong sandbox được kiểm soát.
- [ ] Có just-in-time guidance cho export/share/AI/QA/restore.
- [ ] Có escalation path khi không rõ purpose/recipient/retention.
- [ ] UI có safe defaults, training không được xem là kiểm soát duy nhất.
- [ ] Có role-change and policy-change triggers cho training.
- [ ] Có tabletop cho incident đa bộ phận.
- [ ] Có feedback giúp người học hiểu lựa chọn, không bêu tên.
- [ ] Có accessibility, captions/transcripts, alternative assessments.
- [ ] Không yêu cầu người dùng cung cấp raw PII hoặc active secrets.
- [ ] Không chạy simulations trên production customer data.
- [ ] Có kiểm tra critical decisions chứ không chỉ tổng điểm.
- [ ] Có hỗ trợ người cần học bổ sung và exception review hợp lệ.

### 33.3. Data privacy và metrics

- [ ] Training records có purpose, data classification và retention.
- [ ] Opaque learner IDs, không dùng raw customer/employee emails làm metric labels.
- [ ] Có RBAC cho completion/assessment và protected evidence.
- [ ] Không công khai individual failure rankings.
- [ ] Metrics dùng eligible cohort/assignments với denominator rõ.
- [ ] Phân biệt completion, knowledge, practical competency và behavior.
- [ ] Role entitlement changes không gây missing/duplicate learners.
- [ ] Có policy version và assessment rubric version trong reports.
- [ ] Có cutoff, freshness, coverage và unknown state.
- [ ] Không suy behavior cải thiện chỉ từ completion rate.
- [ ] Không suy incident trends từ raw DLP events nếu sensor coverage thay đổi.
- [ ] Có small-cohort privacy protection khi báo cáo rộng.
- [ ] Có lifecycle cho learning evidence và old content versions.
- [ ] Có review external LMS providers, subprocessors và data processing contracts.

### 33.4. Governance và vận hành

- [ ] RACI cho policy owner, Learning, Security, Privacy, IAM, Engineering và business owners.
- [ ] Access approval độc lập với passing quiz.
- [ ] Exception training có owner/scope/expiry/review.
- [ ] LMS outage không tự cho mọi người là compliant.
- [ ] Incident response ưu tiên containment và evidence, rồi mới education.
- [ ] Lessons learned xem cả control/UX/root cause, không chỉ lỗi cá nhân.
- [ ] Thay taxonomy/vendor/API/AI policy kích hoạt impact review.
- [ ] Training modules, UI nudges và runbooks cập nhật đồng bộ.
- [ ] Có test forged callbacks, duplicate LMS records và wrong identity mapping.
- [ ] Có regression tests khi policy content và scenario answers đổi.
- [ ] Có owner/target cho skill gaps và workflow safety gaps.
- [ ] Có báo cáo coverage và quality không overclaim.
- [ ] Có review periodic theo risk/sự thay đổi, không dựa duy nhất lịch cố định.
- [ ] Kết quả chương trình gắn với giảm data copies không cần và tăng tuân thủ thực thi.

## 34. Tổng kết: nâng cao nhận thức phải dẫn tới quyết định đúng và kiểm soát tốt hơn

**Training and awareness** là một phần của data governance giúp **năng lực người dùng theo kịp quyền truy cập, mục đích xử lý và công nghệ đang thay đổi**. Chương trình có giá trị không phải vì nhiều slide hoặc tỷ lệ click “Complete” cao, mà vì nhân sự biết **phân loại đúng, giới hạn dữ liệu cần dùng, chia sẻ đúng người nhận, nhận biết copies/retention, xử lý sự cố và tìm trợ giúp trước khi tạo rủi ro**.

~~~text
Data inventory, classification, purpose and recipients
  -> role / entitlement / workflow risk mapping
  -> foundation + role-based competency standards
  -> synthetic scenario learning and sandbox practice
  -> accessible assessment and versioned minimal evidence
  -> just-in-time safe choices in real workflows
  -> independent technical authorization and prevention
  -> incidents, feedback and governance metrics
  -> targeted content and control improvements
  -> periodic review when policy, vendor or technology changes
~~~

**Điểm cần ghi nhớ:** Một nhân viên **đã học** không đồng nghĩa đã **có quyền** hoặc luôn **làm đúng**; một dữ liệu đã **mask** không nhất thiết **anonymous**; một yêu cầu **xóa đã được nhận** không có nghĩa tất cả **bản sao đã biến mất**; và một chương trình có ít **cảnh báo DLP** không tự chứng minh dữ liệu đang an toàn.

Đào tạo tốt kết hợp **quyết định theo ngữ cảnh**, **safe-by-default technical controls**, **thực hành bằng dữ liệu tổng hợp**, **feedback không quy kết**, **quyền riêng tư của người học** và **các chỉ số có thể kiểm chứng**. Khi người dùng nhận ra mục đích không rõ, recipient ngoài scope, file được public, dữ liệu log nhạy cảm, QA dump không cần hoặc AI tool chưa được duyệt, phản ứng mong muốn là **dừng ở bước rủi ro, chọn giải pháp tối thiểu hơn, hỏi owner hoặc báo kịp thời**. Governance được củng cố khi những lựa chọn đúng ấy trở nên **dễ thực hiện, có công cụ hỗ trợ và được cải tiến qua bằng chứng**, chứ không chỉ tồn tại trên giấy.











