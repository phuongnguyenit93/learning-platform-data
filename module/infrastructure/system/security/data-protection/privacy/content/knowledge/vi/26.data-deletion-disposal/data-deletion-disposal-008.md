# Xử lý dữ liệu đang bị legal hold

> **Chương:** Xóa và hủy dữ liệu  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ giới hạn mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài học tập trung vào **thiết kế và vận hành quy trình xóa/hủy khi một tập dữ liệu đang có yêu cầu bảo toàn chứng cứ hợp lệ (legal hold)**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyết định bảo toàn**, **hold đã được thực thi**, **ngoại lệ đối với yêu cầu xóa**, **nghĩa vụ lưu giữ độc lập**, **hạn chế xử lý** và **lệnh xóa đang chờ**.
2. Giải thích vì sao legal hold không tự là căn cứ giữ toàn bộ dữ liệu của một người hoặc một tenant; xác định **phạm vi được giữ chính xác** trong hệ thống có nhiều bản sao và dữ liệu dẫn xuất.
3. Thiết kế một **deletion decision engine** kiểm tra thẩm quyền, quyền, mục đích, lịch lưu và mọi hold còn hiệu lực trước thao tác phá hủy.
4. Thiết kế trạng thái **BLOCKED_BY_HOLD, DELETE_PENDING, HELD_RESTRICTED, RELEASED_REASSESSMENT, DELETED_VERIFIED** mà không nhầm “yêu cầu xóa đã nhận” với “xóa hoàn tất”.
5. Bảo toàn dữ liệu cần giữ đồng thời **tiếp tục xóa phần dữ liệu không liên quan**, kể cả profile, log, file, cache, event, backup, warehouse và bản sao của nhà cung cấp.
6. Xử lý **race condition**, nhiều hold chồng nhau, event trùng hoặc đến muộn, restore và sự cố đồng bộ giữa nhiều hệ thống.
7. Thực hiện **review, release hold và tính lại disposition**, thay vì mặc định dữ liệu được xóa ngay hoặc tiếp tục giữ vô thời hạn.
8. Kiểm chứng hành vi xóa/hủy trên các đường API, SQL, storage lifecycle, scheduled job, vendor và DR bằng dữ liệu thử, audit và tiêu chí nghiệm thu có phạm vi.

## 1. Bối cảnh: job xóa đang chạy thì xuất hiện legal hold

Một LMS phục vụ các trường học có quy trình xóa theo lịch. Mỗi ngày hệ thống xác định hồ sơ học viên, bài nộp và file đã đến thời điểm xử lý theo retention policy. Đồng thời, một học viên yêu cầu xóa dữ liệu cá nhân theo một quyền được đánh giá là có thể áp dụng.

Vào buổi sáng, trường học mở tranh chấp về kết quả đánh giá của học viên A. Bộ phận có thẩm quyền xem xét và đưa ra yêu cầu **bảo toàn các phiên bản bài nộp, kết quả chấm, rubric và log chỉnh điểm liên quan**. Cùng ngày:

- Job xóa đã đưa một số record của A vào danh sách candidate.
- Object storage có lifecycle rule tự động hết hạn phiên bản cũ.
- Warehouse có bảng điểm sao chép từ transaction DB.
- Cache và Dead Letter Queue chứa thông điệp xóa của ngày hôm trước.
- Một nhà cung cấp OCR có bản scan bài thi.
- Hệ thống backup sắp xoay vòng snapshot.

Có hai sai lầm trái ngược:

**Sai lầm 1 — cứ xóa theo lịch:** dữ liệu thuộc yêu cầu bảo toàn hợp lệ bị xóa không thể khôi phục vì worker chỉ tin kết quả tính eligibility từ hôm trước.

**Sai lầm 2 — bật cờ giữ toàn bộ account:** mọi dữ liệu của A, thậm chí toàn bộ lớp học, bị khóa xóa vô hạn dù đa số không liên quan tranh chấp.

Hướng xử lý cần là:

> **Đối với từng đối tượng dữ liệu:** kiểm tra phạm vi hold đang có hiệu lực và những điều kiện giữ khác; ngăn xóa phá hủy phần cần bảo toàn; giới hạn sử dụng dữ liệu được giữ; tiếp tục xóa phần không liên quan khi đủ điều kiện; ghi rõ công việc pending; và tính lại quyết định sau khi hold kết thúc.

Bài này không quyết định một tranh chấp có cần legal hold về mặt pháp lý hay không. Nó trình bày **cách hệ thống xóa/hủy tôn trọng quyết định được phê duyệt**, đồng thời không biến quyết định đó thành nơi giữ dữ liệu không kiểm soát.

## 2. Phân biệt các trạng thái trước khi viết code

### 2.1. Legal hold không phải lệnh cấm xóa toàn hệ thống

**Legal hold** ở đây là một yêu cầu bảo toàn có căn cứ và thẩm quyền đã được đánh giá phù hợp trong bối cảnh cụ thể. Trong hệ thống kỹ thuật, nó thường được mô tả bằng một **hold record** gắn matter, phạm vi tài liệu, chủ thể, hệ thống, thời kỳ, hành động và điều kiện review/release.

Nhưng phải phân biệt:

| Khái niệm | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Hold requested** | Có người đề nghị giữ dữ liệu | Chưa tự là phê duyệt có hiệu lực |
| **Hold approved** | Người có thẩm quyền quyết định phạm vi | Chưa bảo đảm mọi adapter đã chặn xóa |
| **Hold applied** | Hệ thống nguồn báo đã áp lệnh phù hợp | Chưa chắc hành vi xóa đã được kiểm chứng |
| **Hold verified** | Có bằng chứng rằng các đường xóa trọng yếu không phá dữ liệu thuộc phạm vi | Chỉ trong phạm vi và phương pháp đã thử |
| **Deletion due** | Dữ liệu đã đến thời điểm/điều kiện được xem xét xóa | Không tự bỏ qua hold hay nghĩa vụ giữ khác |
| **Deletion requested** | Có yêu cầu quyền hoặc nhiệm vụ xóa | Cần kiểm tra điều kiện, căn cứ và hệ thống |
| **Deletion blocked by hold** | Một hành động xóa cụ thể bị tạm ngăn do hold áp dụng | Không nghĩa là phải ngăn xóa mọi dữ liệu của cá nhân |
| **Hold released** | Ràng buộc bảo toàn xác định được gỡ bởi thẩm quyền | Không tự đồng nghĩa “delete now” |
| **Deleted verified in scope** | Đã có kết quả xóa/đối soát trong phạm vi cụ thể | Không bảo đảm mọi bản ở hệ thống chưa phát hiện đã biến mất |

Nếu dashboard gộp các trạng thái thành một cờ ACTIVE, đội vận hành có thể báo sai rằng dữ liệu được bảo toàn, hoặc rằng yêu cầu xóa đã hoàn thành.

### 2.2. Hold và các ngoại lệ xóa khác

Một bản điểm có thể vẫn cần được lưu vì **nghĩa vụ hồ sơ độc lập**, ngay cả khi không có hold. Một bản ticket có thể được giữ theo điều kiện riêng để xử lý yêu cầu pháp lý; một bản log không liên quan có thể đủ điều kiện xóa.

Do đó, đừng định nghĩa:

> “Nếu có legal hold thì không xóa, ngược lại xóa.”

Hãy hiểu quyết định xóa có thể phụ thuộc **nhiều điều kiện đồng thời**: mục đích, retention schedule, yêu cầu quyền, thẩm quyền, hold đang áp dụng, ngoại lệ khác, khả năng kỹ thuật và kết quả kiểm chứng.

### 2.3. Xóa dữ liệu và hạn chế xử lý khác nhau

Trong nhiều tình huống, dữ liệu cần bảo toàn **không được phá hủy** nhưng cũng **không nên tiếp tục bị dùng cho sản phẩm, tiếp thị, gợi ý học tập hay huấn luyện mô hình** nếu những hoạt động đó không còn căn cứ riêng.

Ví dụ:

- Bản bài thi đang hold được giữ nguyên phục vụ tranh chấp.
- Nhóm marketing không được tự lấy bài thi để lập phân khúc.
- Nhân viên hỗ trợ chỉ thấy thông tin phù hợp với ticket.
- Nhóm phân tích không tự dùng bản hold để xây model.
- Người có thẩm quyền xem chứng cứ qua kênh được kiểm soát.

**Có thể bảo toàn mà vẫn hạn chế sử dụng.** Thiết kế dữ liệu nên phân biệt **quyền lưu**, **quyền đọc**, **quyền sửa**, **quyền xuất** và **quyền xóa**.

### 2.4. Không có thời hạn hold chung cho mọi trường hợp

Thời điểm phát sinh nghĩa vụ bảo toàn, scope, quyền, thời gian review và điều kiện kết thúc có thể khác nhau theo **luật, hợp đồng, lệnh hợp lệ, loại dữ liệu và tính chất tranh chấp**.

Không tự đưa ra quy tắc:

- Mọi khiếu nại phải được giữ 10 năm.
- Một yêu cầu xóa luôn bị hoãn 90 ngày vì legal hold.
- Có matter thì giữ toàn bộ dữ liệu liên quan account.
- Mọi dữ liệu đang hold có thể cung cấp cho tất cả người điều tra.
- Hết thời gian dự kiến thì hệ thống tự release hold mà không có quyết định hợp lệ.

**Mốc kỹ thuật** như thời gian retry, tần suất đối soát hoặc chu kỳ kiểm tra là các tham số tổ chức phải thẩm định; chúng không phải thời hạn pháp luật mặc định.

## 3. Xác định điều kiện nào thực sự được áp dụng

### 3.1. Từ yêu cầu pháp lý tới phạm vi hệ thống

Một yêu cầu bảo toàn đủ để kỹ thuật thực hiện nên có:

1. **Matter/authority reference:** vụ việc, lệnh hoặc căn cứ được thẩm định.
2. **Decision owner:** vai trò phê duyệt và đầu mối chịu trách nhiệm.
3. **Data scope:** dataset, record, custodian, người liên quan, tenant, thời kỳ và phiên bản.
4. **Processing purpose:** bảo toàn để làm gì; hạn chế mục đích dùng tiếp ra sao.
5. **Actions restricted:** delete, overwrite, lifecycle purge, compaction, rotation hoặc các thao tác phá hủy liên quan.
6. **Effective state:** khi nào yêu cầu có hiệu lực trong quy trình; cách nhận biết ở từng hệ thống.
7. **Systems and processors:** nơi có bản chính, bản dẫn xuất và bản cần bảo toàn.
8. **Review/release triggers:** điều kiện phải xét lại, ai có thẩm quyền thu hẹp/kết thúc.
9. **Evidence expectations:** cần chứng minh những hành động nào và độ bao phủ đến đâu.
10. **Confidentiality constraints:** ai được biết chi tiết matter, ai chỉ cần một mã quy tắc.

Một người quản trị hạ tầng **không nên tự chuyển một email chưa xác minh thành hold toàn hệ thống**. Ngược lại, nếu có nguy cơ mất chứng cứ trong khi căn cứ đang được xem xét, tổ chức cần quy trình triage khẩn cấp đã được người có thẩm quyền ban hành, không để engineer tùy ý chọn.

### 3.2. Tính cần thiết ở cấp record

Ví dụ trường học tranh chấp **lần điều chỉnh điểm cho bài A-X**:

| Loại dữ liệu | Quan hệ với matter | Quyết định cần đánh giá |
| --- | --- | --- |
| Bài nộp A-X và những phiên bản cần so sánh | Trực tiếp | Có thể thuộc phạm vi bảo toàn |
| Rubric/đáp án tại thời điểm chấm | Trực tiếp | Có thể cần bảo toàn đúng version |
| Điểm trước/sau sửa và audit actor | Trực tiếp | Có thể cần để tái hiện sự kiện |
| Ticket hỗ trợ về việc sửa điểm | Có thể liên quan | Xem nội dung và thời kỳ trước khi đưa vào |
| Dữ liệu bài khác của A | Không tự liên quan | Giữ/xóa theo điều kiện riêng |
| Cookie marketing của A | Không tự liên quan | Không dùng hold bài thi để ngăn xóa |
| Dữ liệu toàn bộ lớp | Chỉ có thể liên quan trong một số tình huống | Cần thẩm định độ rộng hoặc bản tổng hợp |
| Bài nộp của học viên B | Chưa có liên hệ | Không mặc định giữ |
| File scan có thông tin người thứ ba | Có thể vừa là chứng cứ vừa chứa dữ liệu dư | Bảo vệ bản gốc, giới hạn người xem/xuất |
| Snapshot backup | Có thể chứa bản liên quan | Đánh giá vai trò trong bảo toàn và vòng đời |

Một quyết định hold hẹp chỉ thực sự có ý nghĩa nếu các hệ thống có cách ánh xạ từ matter tới **object ID, version, partition, index entry và bản sao**. Không dựa vào một chuỗi tìm kiếm tên người học nếu dễ trùng, đổi tên hoặc bỏ sót.

### 3.3. Custodian khác subject

Một giảng viên có thể là **custodian** giữ email chấm điểm, trong email có thông tin học viên A và người học khác. A là một **data subject**; giảng viên không nhất thiết là đối tượng duy nhất có dữ liệu. Khi tạo hold:

- Xác định những người/hệ thống **đang giữ** dữ liệu.
- Xác định những cá nhân **được nhắc tới** trong dữ liệu.
- Giới hạn phần liên quan và quyền tiếp cận của reviewer.
- Đánh giá việc cung cấp bản chứng cứ có cần che nội dung người thứ ba không.
- Không tự đóng băng cả mailbox giảng viên nếu chỉ một nhóm email có liên quan.

### 3.4. Bản ghi hold phải có version và nguồn thẩm quyền

Nếu matter được mở rộng, thu hẹp, gia hạn theo căn cứ hoặc kết thúc, mỗi thay đổi cần có **decision version** và nhật ký thẩm quyền. Worker phải đối chiếu phiên bản **hiện hành**, không áp lại event cũ như một lệnh bất biến.

Không được để client hoặc job bên thứ ba tự đặt hold_id rồi đi vòng qua người phê duyệt. Một chuỗi hold_id chỉ là **tham chiếu**, không phải bằng chứng pháp lý.

## 4. Vòng đời dữ liệu đang bị hold

### 4.1. Hai quy trình cần tách: hold và deletion

**Hold workflow** xử lý: đánh giá căn cứ → phê duyệt scope → áp dụng → xác minh → review → release.

**Deletion workflow** xử lý: nhận yêu cầu/đến hạn → đánh giá quyền và retention → tra hold → xóa đúng nơi hoặc hoãn phần thuộc hold → đối soát → phản hồi.

Hai quy trình giao nhau tại **decision gate trước destructive action**, nhưng không nên là một workflow duy nhất không rõ quyền quyết định.

~~~~mermaid
flowchart TD
  H0[Legal matter / preservation trigger] --> H1[Thẩm định căn cứ và phạm vi]
  H1 --> H2{Có quyết định có thẩm quyền?}
  H2 -->|Chưa| HR[Review / authorized urgent triage]
  H2 -->|Có| H3[Registry giữ scope và version]
  H3 --> H4[Áp guard tại nguồn và đường phá hủy]
  H4 --> H5[Kiểm chứng hiệu lực bảo toàn]
  D0[Deletion due / rights request] --> D1[Phân loại theo dữ liệu và quyền]
  D1 --> D2[Final delete policy gate]
  H3 --> D2
  D2 -->|Applicable hold| P[HELD / DELETE_PENDING có điều kiện]
  D2 -->|Không có hold, còn nghĩa vụ khác| R[RETAIN / REVIEW đúng căn cứ]
  D2 -->|Eligible| X[Xóa/hủy theo scope và xác minh]
  P --> H6[Review hoặc thay đổi hold]
  H5 --> H6
  H6 --> H7{Căn cứ giữ còn?}
  H7 -->|Có| H3
  H7 -->|Không| H8[Authorized release]
  H8 --> D3[Tính lại retention, rights và hold khác]
  D3 --> D2
  X --> V[Reconcile nguồn, dẫn xuất, vendors]
  V --> Z[Báo kết quả trung thực và giới hạn]
~~~~

Sơ đồ mô tả **kiến trúc tham khảo**. Với yêu cầu xóa được đánh giá hợp lệ nhưng một phần dữ liệu đang hold, trạng thái nội bộ có thể là pending disposition, còn phản hồi cho cá nhân cần xét **thời hạn và nội dung được phép công bố theo quy tắc áp dụng**. Không tự hứa sẽ thông báo chi tiết matter đang bí mật.

### 4.2. Trạng thái minh họa cho từng data item

| State | Ý nghĩa | Hành động tiếp |
| --- | --- | --- |
| **DELETE_ELIGIBLE** | Đủ điều kiện xóa trong policy hiện hành và chưa thấy hold/nghĩa vụ khác | Đánh giá lại ngay trước commit |
| **HOLD_REVIEW_PENDING** | Có yêu cầu bảo toàn cần xác minh, chưa kết luận | Triage có thẩm quyền, bảo vệ khỏi mất dữ liệu trái nghĩa vụ khi thích hợp |
| **HELD_RESTRICTED** | Có hold hợp lệ đúng scope, dữ liệu cần bảo toàn | Chặn delete phá hủy; giới hạn mục đích và quyền |
| **DELETE_BLOCKED_BY_HOLD** | Một tác vụ xóa cụ thể bị từ chối vì hold | Ghi pending disposition và hold references được bảo mật |
| **RETAINED_OTHER_GROUNDS** | Còn retention obligation hoặc ngoại lệ khác | Quản lý theo căn cứ độc lập, không gán nhãn hold giả |
| **RELEASED_REASSESSMENT** | Hold đã release nhưng phải đánh giá lại dữ liệu | Kiểm tra holds khác, rights, schedule, các bản sao |
| **DELETE_SCHEDULED** | Đã đủ điều kiện và có tác vụ xóa theo plan | Gate lại trước thực thi |
| **DELETING** | Đang xóa theo scope có kiểm soát | Idempotency và theo dõi từng hệ thống |
| **DELETED_VERIFIED_IN_SCOPE** | Có bằng chứng những nơi đã kiểm đạt trạng thái xóa theo phương pháp | Nêu giới hạn, không suy rộng sang bản chưa phát hiện |
| **PARTIAL_OR_UNKNOWN** | Vendor/bản sao/backup còn pending hoặc không xác minh được | Owner, hành động, rủi ro, đối soát |

**State theo từng record/asset**, không chỉ theo user. Một account có thể đồng thời chứa bản đang hold, bản còn nghĩa vụ lưu khác và bản đủ điều kiện xóa.

### 4.3. Một lệnh hold và nhiều tác vụ xóa

Ví dụ:

- Job D1 xóa file A-X đã đến hạn.
- Job D2 xóa telemetry marketing của A.
- Job D3 xóa snapshot warehouse.
- DSAR R1 yêu cầu xóa dữ liệu tài khoản.

Hold H1 chỉ bao phủ bài thi và chứng cứ chỉnh điểm:

- D1 **bị chặn trong scope** của H1.
- D2 được đánh giá **độc lập**, không bị H1 cản chỉ vì cùng subject.
- D3 phải xác định snapshot có bản nào thuộc hold, có cần giữ bản hay có phương án ít dữ liệu hơn.
- R1 được **chia nhỏ thành nhiều kết quả**, không đóng tất cả bằng “legal hold”.

### 4.4. Khi record vừa có hold vừa có quyết định sửa

Một người có dữ liệu có thể yêu cầu **sửa thông tin không chính xác**, trong khi bản lịch sử trước đó là chứng cứ:

- Giữ đúng phiên bản gốc khi có căn cứ bảo toàn.
- Cập nhật bản hoạt động nếu quyền/điều kiện yêu cầu và có thể thực hiện.
- Ghi audit và liên kết các phiên bản.
- Không sửa phá hủy bản chứng cứ đang hold.
- Không vì giữ bản cũ mà tiếp tục công bố thông tin sai như dữ liệu hiện hành.

Trong hệ thống, **bản chứng cứ** và **bản sử dụng nghiệp vụ hiện hành** có thể cần tách quyền/phiên bản. Thiết kế cụ thể phải được thẩm định để không tạo bản copy dư không có vòng đời.

## 5. Bản đồ các đường xóa cần kiểm soát

### 5.1. “Xóa” có nhiều điểm thực hiện

| Thành phần | Đường xóa/hủy | Rủi ro khi có hold |
| --- | --- | --- |
| Application API | DELETE account, remove submission, overwrite score | Endpoint không check hold hoặc chỉ check UI |
| SQL/database | DELETE/TRUNCATE, partition drop, TTL table | Bypass service; xóa cả records thuộc hold |
| Object storage | Object lifecycle, version expiry, delete marker, multipart cleanup | Mất phiên bản cần giữ dù object chính còn |
| Search index | Reindex, delete by query, time-based purge | Có thể mất bản dẫn xuất cần làm chứng cứ |
| Cache/Redis | TTL, eviction, flush all | Không nên dựa vào cache làm bản giữ; cần bảo toàn ở nguồn |
| Event queue/DLQ | TTL, drop, replay delete event | Task cũ xóa dữ liệu sau khi hold active |
| Warehouse/BI | Data retention, overwrite materialized view, export cleanup | Mất bản chứng cứ hoặc giữ dư bản chi tiết |
| Audit/observability | Log rotation, retention purge | Mất entries có liên quan hoặc giữ toàn bộ logs quá mức |
| Backup/DR | Snapshot rotation, restore overwrite, archive expiry | Mất bản thực sự phải giữ hoặc làm sống dữ liệu đã xóa |
| Vendor/SaaS | Default retention, account termination, processor purge | Bên nhận xóa bản thuộc scope hoặc giữ dư ngoài scope |
| Local files/exports | Download cleanup, thiết bị nhân viên, email attachment | Khó kiểm soát/kiểm chứng việc còn bản |
| Migration | Cutover, compaction, merge/deduplication | Mất nguồn/phiên bản nếu chỉ giữ trạng thái hiện hành |

### 5.2. Không cần giữ mọi bản để giữ đúng chứng cứ

**Bản chính** và **bản chứng cứ phù hợp** có thể đủ bảo đảm mục đích bảo toàn trong một kiến trúc đã thẩm định, mà không cần đóng băng mọi cache/thumbnail/report.

Cần hỏi:

- Bản nào là nguồn đáng tin?
- Bản nào chứa thông tin duy nhất, không thể tái tạo?
- Bản dẫn xuất có giá trị chứng cứ độc lập hay chỉ là kết quả có thể xây lại?
- Có cần bảo toàn lịch sử phiên bản, thời điểm, metadata không?
- Có thể giảm dữ liệu trước khi lưu trong evidence repository không?
- Nếu một bản bị purge, có vi phạm điều kiện bảo toàn đã quyết định không?

Kết luận phải do người có thẩm quyền xác định; kỹ thuật không nên tự quyết định **mọi index và mọi cache đều là chứng cứ**, cũng không nên bỏ qua bản chỉ tồn tại ở vendor.

### 5.3. Phân biệt logical deletion và physical disposal

| Thao tác | Tác dụng thường gặp | Điều phải kiểm tra |
| --- | --- | --- |
| **Ẩn tại giao diện** | Người dùng không thấy | Dữ liệu có thể còn nguyên ở API/DB |
| **Soft delete** | Gắn flag hoặc chuyển trạng thái | Bản vẫn tồn tại và có thể được đọc |
| **Hard delete** | Xóa record/đối tượng ở lớp lưu | Replica, index, snapshot, backup, log, export có thể còn |
| **Cryptographic erasure** | Làm khóa/khả năng giải mã không còn theo thiết kế | Khóa dùng chung, bản plaintext, backup khóa, kỹ thuật/thẩm quyền |
| **Media sanitization** | Xử lý thiết bị/vùng lưu theo phương pháp thích hợp | Loại thiết bị, cấp độ, khả năng xác minh, trách nhiệm vendor |
| **Hold-protected copy** | Bảo toàn bản theo scope | Access, purpose, integrity, location, lifecycle và release |

Không xem một lời gọi DELETE hay việc mất quyền truy cập UI là chứng minh **mọi bản vật lý đã bị hủy**. Cũng không đánh đồng cryptographic erasure với một phương pháp áp dụng được cho mọi tình huống: nếu cùng khóa bảo vệ cả dữ liệu cần giữ và dữ liệu cần xóa thì xóa khóa có thể phá cả chứng cứ.

### 5.4. Không hứa “xóa không thể phục hồi” khi còn hold

Trong trường hợp dữ liệu bị giữ vì căn cứ hợp lệ, câu “đã xóa vĩnh viễn tất cả dữ liệu liên quan” có thể sai. Cần mô tả **đúng tập đã xóa, tập được giữ, lý do/điều kiện phù hợp và phần chưa thể xác minh**, đồng thời tuân thủ giới hạn tiết lộ thông tin matter.

## 6. Thiết kế deletion gate và kiểm tra nhiều căn cứ giữ

### 6.1. Vì sao cần một gate ngay trước commit?

Một lịch xóa có thể được tính từ hôm trước:

1. Lúc T1, job đánh dấu bài thi A-X “eligible for deletion”.
2. Lúc T2, người có thẩm quyền phê duyệt hold cho A-X.
3. Lúc T3, adapter apply hold và đổi version.
4. Lúc T4, job cố xóa từ danh sách T1.

Nếu worker chỉ dùng trạng thái T1, nó có thể xóa sau khi hold có hiệu lực. Gate phải kiểm tra **điều kiện hiện hành tại thời điểm hành động phá hủy**, không tin kết quả batch cũ.

Tuy vậy, gọi hàm check rồi gọi hàm delete vẫn có thể tạo **time-of-check to time-of-use race**. Cần xét transaction, conditional writes, fencing/version token hoặc cơ chế khác phù hợp hệ thống nguồn để bảo đảm check và hành động nhất quán.

### 6.2. Điều kiện xem xét xóa

Một quyết định có thể được mô hình hóa:

\[
\operatorname{CanDelete}(r,t) =
\operatorname{AuthorizedAction}(r,t)
\land \operatorname{DeletionGroundExists}(r,t)
\land \neg\operatorname{ActiveApplicableHold}(r,t)
\land \neg\operatorname{OtherRetentionDuty}(r,t)
\]

Biểu thức chỉ mô tả **điều kiện logic cơ bản**, không phải công thức pháp lý đầy đủ. Quyết định thực tế còn tùy phân loại dữ liệu, quy định quyền, quan hệ các bên, các trường hợp ngoại lệ và quy trình bảo vệ an toàn.

Nếu một record có **nhiều hold**:

~~~~text
Record: submission-A-X/version-3
  Active hold H-01: matter grade-dispute-07
  Active hold H-02: matter assessment-audit-09
  Retention rule: RET-ASSESSMENT-02 (cần thẩm định trạng thái)
  Deletion request: DSR-101
  Delete gate:
    H-01 = applicable
    H-02 = applicable
    result = BLOCKED_BY_HOLD
~~~~

Release H-01 **không** làm record có quyền xóa nếu H-02 vẫn active. Release cả hai cũng không tự làm mất căn cứ retention độc lập.

### 6.3. Bảng quyết định

| Hold áp dụng | Nghĩa vụ giữ khác | Đủ điều kiện xóa theo policy/quyền | Kết quả |
| --- | --- | --- | --- |
| Có | Bất kỳ | Bất kỳ | Ngăn xóa bản thuộc hold; bảo toàn và hạn chế sử dụng |
| Không | Có | Bất kỳ | Giữ đúng dữ liệu vì căn cứ khác, không gắn nhãn legal hold giả |
| Không | Không | Có | Cho phép xóa trong phạm vi sau kiểm tra quyền và phiên bản |
| Không | Không | Chưa biết | REVIEW REQUIRED, không tự xóa/giữ vô thời hạn |
| Không | Không | Không | Tiếp tục xử lý theo chính sách/mục đích phù hợp |
| Registry không sẵn sàng | Chưa xác minh | Có thể | Không cho destructive action mặc định; chuyển xử lý có thẩm quyền |

Quy trình phải tách **“chặn tạm vì chưa xác minh”** khỏi **“có hold hợp lệ”**. Không được che khuất lỗi nguồn policy bằng cách gán hold không có căn cứ.

### 6.4. Gate có thể nằm ở nhiều tầng

| Vị trí | Điều kiểm tra được | Điểm mù |
| --- | --- | --- |
| UI | Ngăn người dùng chọn xóa bản đang hold | API/script trực tiếp có thể bypass |
| Application service | Hiểu business purpose và matter scope | Object lifecycle/SQL trực tiếp có thể bypass |
| Database trigger/constraint/policy | Bảo vệ thao tác tại DB trong scope | Không bảo vệ file, cache, vendor |
| Object storage retention/versioning | Bảo vệ object/version đã chỉ rõ | Không hiểu toàn bộ quan hệ case/subject |
| Deletion orchestrator | Điều phối nhiều nguồn, quyền và audit | Cần bảo đảm mọi đường destructive thực sự tham gia |
| Cloud/IaC guardrail | Ngăn cấu hình purge/lifecycle sai | Runtime data scope cần được kiểm tiếp |
| Vendor workflow | Đưa chỉ dẫn tới bên xử lý | ACK chưa chứng minh vendor áp dụng |

Không có một gate thần kỳ bao phủ mọi thứ. Phải kết hợp **kiểm soát tại điểm nguồn, hạn chế quyền đường vòng, inventory và reconciliation**.

## 7. Mối quan hệ giữa legal hold và các kỹ thuật xóa/hủy

### 7.1. Soft deletion

Soft delete thường đánh dấu bản ghi không còn hiển thị. Khi có hold:

- Có thể tiếp tục giới hạn hiển thị đối với người dùng trong trường hợp thích hợp.
- Bản gốc cần bảo toàn có thể vẫn tồn tại ở nguồn.
- Quyền người có dữ liệu, nghĩa vụ lưu và khả năng truy cập phải được đánh giá riêng.
- Không báo “đã xóa khỏi mọi hệ thống” nếu bản chỉ đổi flag.

**Hold và soft delete không đối lập tuyệt đối**; có thể cần giảm việc sử dụng thông thường trong khi bảo toàn một bản làm chứng cứ.

### 7.2. Hard delete

Hard delete cần kiểm tra:

- Record version ở thời điểm commit.
- Active holds ở scope record/tenant/time.
- Các căn cứ lưu khác.
- Những giao dịch hoặc event chưa được xử lý.
- Tác vụ đồng bộ dữ liệu dẫn xuất sau xóa.

Nếu DB cho phép direct DELETE ngoài service, cần hạn chế quyền thao tác và kiểm soát scripts; một guard ở API không đủ.

### 7.3. Object lifecycle và versioning

Một file bài thi có thể có:

- Original PDF.
- Version trước khi học viên sửa.
- Thumbnail/preview.
- OCR text.
- Backup/object replica.
- Signed URL và bản tải xuống.

Để bảo toàn đúng chứng cứ, cần xác định **version và metadata** phải giữ, cùng các bản dẫn xuất có giá trị chứng cứ thực sự. Một object lock được áp trên bản gốc không mặc nhiên bảo vệ thumbnail hoặc file trích xuất của vendor.

Ngược lại, không cần khóa mọi phiên bản của mọi file nếu không có căn cứ và tính cần thiết tương ứng.

### 7.4. WORM/Object Lock và rủi ro giữ quá mức

WORM hoặc immutable retention có thể giúp chống sửa/xóa phá hủy, nhưng:

- Một số chế độ hoặc nhà cung cấp không cho rút ngắn thời hạn sau khi khóa.
- Việc đặt khóa cho cả bucket có thể giữ thêm dữ liệu ngoài scope.
- Có thể còn bản replica và credential rộng.
- Một retention timestamp cứng không phù hợp nếu căn cứ hold cần được review sớm hơn.
- Lock bảo vệ tính bất biến nhưng không tự giới hạn **ai đọc được dữ liệu**.

Trước khi cấu hình phải thẩm định **chế độ, khả năng thay đổi, hậu quả khi release, cách tránh khóa dữ liệu không liên quan, nơi lưu, chi phí và trách nhiệm**.

Không bật cơ chế bất biến không thể thu hồi trên toàn bộ hồ sơ học viên chỉ vì một tranh chấp.

### 7.5. Cryptographic erasure khi có hold

**Cryptographic erasure** có thể là một kỹ thuật khi việc phá hủy khóa khiến dữ liệu không còn có thể giải mã trong những điều kiện đã được xác minh. Nhưng trong bối cảnh hold:

- Không hủy khóa đang cần để đọc chứng cứ được bảo toàn.
- Không giả định một khóa chỉ bảo vệ một record; nhiều dữ liệu có thể dùng khóa chung.
- Xem bản sao khóa, backup, plaintext cache và quyền decrypt.
- Khi dữ liệu được giải phóng, đánh giá phương pháp hủy phù hợp loại hệ thống và căn cứ.
- Ghi rõ mức độ chứng minh, không dùng cụm “không thể khôi phục tuyệt đối” khi chưa đánh giá.

Thiết kế per-object/per-purpose keys có thể giúp giảm phạm vi ảnh hưởng, nhưng chỉ phù hợp khi threat model, lifecycle và khả năng khôi phục được kiểm tra.

### 7.6. Data sanitization khi thải bỏ thiết bị

Nếu dữ liệu thuộc hold có trên thiết bị hoặc phương tiện lưu cũ, cần:

1. Kiểm kê thiết bị và bản dữ liệu đang giữ.
2. Xác định có bản chứng cứ cần giữ theo căn cứ được thẩm định chưa.
3. Lập kế hoạch bảo toàn hoặc chuyển dữ liệu đúng phạm vi trước khi sanitization.
4. Áp dụng phương pháp phù hợp loại phương tiện, mức nhạy cảm và mục tiêu.
5. Ghi bằng chứng về thao tác/thành phần được xử lý và nhà cung cấp có liên quan.
6. Không thải bỏ thiết bị khi có nguy cơ làm mất dữ liệu thật sự phải bảo toàn mà chưa được quyết định.

Không suy từ một yêu cầu legal hold trên file A-X rằng **mọi thiết bị của nhân viên đều phải được giữ nguyên vô hạn**.

## 8. Dữ liệu phân tán: nguồn, bản sao, dẫn xuất và nhà cung cấp

### 8.1. Xây data map cho từng hold

| Bề mặt | Dữ liệu có thể có | Hành động với hold |
| --- | --- | --- |
| Transaction DB | Điểm, submission, grade-change history | Record/version guards, hạn chế direct SQL |
| Object store | File gốc, version, signed link | Bảo toàn bản cần, ACL/visibility và lifecycle |
| Search engine | Nội dung index, metadata, embeddings | Xác định có phải chứng cứ riêng hay dữ liệu có thể tái tạo |
| Cache | Giá trị đọc gần đây, tokenized metadata | Không coi cache là vault; kiểm soát rò và TTL |
| Event broker | Event chỉnh điểm, sự kiện xóa, payload retry | Kiểm tra job và current hold version |
| Analytics | Bảng điểm dẫn xuất và cohort data | Xác định necessity và ngăn dùng cho mục đích khác |
| Monitoring | Log actor/time/change, raw payload lỗi | Giữ đúng entries cần, hạn chế log dư và quyền xem |
| Backup/DR | Snapshot, WAL, archive và restore | Kế hoạch bảo toàn đúng bản và reapply quyết định mới |
| Vendor SaaS | Ticket, file OCR, transcript, support logs | Chỉ dẫn cụ thể, bằng chứng và subprocessor |
| File export | CSV ở máy nhân viên, link chia sẻ | Rà quyền/bản copy và giới hạn khả năng thu hồi |
| Test/dev | Clone DB/file mẫu | Không đưa dữ liệu thật vào môi trường không được duyệt |
| Email/chat | Hội thoại liên quan matter | Xác định custodian, scope, nội dung người thứ ba |

### 8.2. Data lineage quan trọng hơn liệt kê tên server

Một grade record ở database có thể tạo ra:

~~~~mermaid
flowchart LR
  A[Assessment DB: submission + grade versions] --> B[Object storage: PDF/version]
  A --> C[Event stream]
  C --> D[Warehouse / BI]
  C --> E[Search / feature store]
  B --> F[OCR vendor]
  A --> G[Audit/change log]
  A --> H[Backup / DR]
  B --> H
  B --> I[Thumbnail / export]
  F --> J[OCR text / vendor logs]
  D --> K[Scheduled reports / CSV]
~~~~

Sơ đồ không có nghĩa **phải đóng băng tất cả nhánh**. Cần xác định nhánh nào chứa **bằng chứng cần giữ**, nhánh nào chỉ là bản vận hành có thể loại theo điều kiện, và nhánh nào đã rời hệ thống cần điều phối.

### 8.3. Giữ đúng bản ở nguồn và hạn chế bản dẫn xuất

Ví dụ source DB có các phiên bản điểm A-X; warehouse có điểm cuối cùng và không có audit điều chỉnh. Nếu matter yêu cầu chứng minh quá trình chỉnh điểm, warehouse có thể **không thay thế** bản ghi versioned ở source.

Ngược lại, có một dashboard tổng hợp không tự trở thành chứng cứ cần giữ chỉ vì nó từng hiển thị điểm A-X. Data owner và legal/records custodian nên đánh giá **giá trị chứng cứ thật, khả năng tái tạo, tính toàn vẹn và minimization**.

### 8.4. Dữ liệu người thứ ba trong chứng cứ

Một file có thể có tên và điểm của nhiều người. Nếu cần giữ file nguyên trạng:

- Bản nguồn được bảo vệ theo quyền nghiêm ngặt.
- Bản cung cấp ra ngoài có thể cần redaction theo căn cứ và mục đích.
- Không sửa phá hủy bản gốc để “ẩn” dữ liệu thứ ba rồi làm mất giá trị chứng cứ.
- Redaction bản xuất phải được kiểm tra không còn text layer, comment/metadata tiết lộ ngoài ý định.
- Bản xuất phát sinh có retention và lịch sử bàn giao riêng.

**Bảo toàn đúng không có nghĩa mở quyền đọc hết nội dung của tất cả người có dữ liệu trong tệp.**

### 8.5. Dữ liệu nằm trên thiết bị của nhân viên

Những bản download đã rời hệ thống thường khó xác minh/thu hồi hoàn toàn. Cần thiết kế:

- Kiểm soát xuất, dấu vết truy cập và thiết bị được quản lý từ trước.
- Hướng dẫn custodian và kênh bảo toàn thích hợp khi có nghĩa vụ.
- Giới hạn việc copy vào email, chat, thiết bị cá nhân.
- Thu hồi quyền sau khi không còn nhiệm vụ.
- Ghi rõ phạm vi kiểm chứng và những bản không nằm trong tầm kiểm soát.

Không hứa rằng một lệnh xóa object trong LMS có thể xóa file đã tải xuống khỏi mọi thiết bị của người nhận.

## 9. Nhà cung cấp và bản dữ liệu ngoài tổ chức

### 9.1. Tại sao phải điều phối?

Với legal hold đang có hiệu lực và thuộc phạm vi bên xử lý, cần xác định:

- Vendor có dữ liệu liên quan thật không?
- Vendor đang xử lý theo vai trò nào, mục đích gì?
- Bản gốc, OCR text, logs, ticket, cache, backup và subprocessor ở đâu?
- Thỏa thuận/chỉ dẫn có yêu cầu hỗ trợ bảo toàn và xóa/hạn chế không?
- Đâu là phần vendor có khả năng áp controls, đâu là giới hạn?
- Khi release, chỉ dẫn xử lý và bằng chứng được cập nhật thế nào?

Một request “please hold all data” có thể quá rộng, thiếu căn cứ hoặc làm người nhận giữ thêm dữ liệu không liên quan. Nên dùng **scoped instructions** phù hợp thẩm quyền/hợp đồng.

### 9.2. Trạng thái task vendor

| State | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- |
| **INSTRUCTION_PREPARED** | Đã xác định nội dung và scope | Vendor đã nhận |
| **SENT** | Đã gửi qua kênh được duyệt | Bên nhận đã áp dụng |
| **ACKNOWLEDGED** | Vendor xác nhận nhận | Bản liên quan đã được bảo toàn |
| **APPLIED_CLAIMED** | Vendor báo đã thay đổi cấu hình/thao tác | Đủ evidence trong tất cả bản thuộc scope |
| **VERIFIED_IN_AGREED_SCOPE** | Đối soát đạt theo phương pháp được duyệt | Không có bản chưa phát hiện tuyệt đối |
| **FAILED_OR_UNKNOWN** | Chưa chắc control đã hoạt động | Không nên đóng tổng trạng thái |
| **RELEASE_REQUESTED** | Đã yêu cầu gỡ phạm vi hold | Bản đã bị xóa hoặc hết nghĩa vụ giữ |
| **DISPOSITION_VERIFIED** | Có bằng chứng xử lý sau release trong phạm vi | Không thay kết luận pháp lý về mọi dữ liệu |

HTTP 200/202 và một email “done” không tự chứng minh effective hold hoặc xóa mọi dẫn xuất/backup.

### 9.3. Bên thứ ba và chuyển dữ liệu xuyên biên giới

Khi một bên counsel/eDiscovery/vendor ở khu vực khác nhận chứng cứ, cần thẩm định riêng:

- Điều kiện chuyển/cấp quyền truy cập dữ liệu theo luật áp dụng.
- Loại dữ liệu, chủ thể và người nhận cụ thể.
- Mục đích và cơ sở/chỉ dẫn.
- Phạm vi tối thiểu, kênh bảo vệ và quyền tải.
- Bên nhận tiếp/subprocessor và nơi xử lý.
- Retention, return/deletion sau release.
- Bằng chứng bàn giao và giới hạn công bố.

Không có quy tắc chung rằng **mọi hoạt động bảo toàn chứng cứ luôn được chuyển đi bất kỳ đâu** hoặc **mọi chuyển dữ liệu xuyên biên giới đều bị cấm**.

### 9.4. Chấm dứt hợp đồng khi hold đang active

Nếu vendor hợp đồng hết:

1. Kiểm tra có bản thuộc hold hoặc nghĩa vụ giữ khác.
2. Quyết định điều kiện bảo toàn/trả dữ liệu theo thẩm quyền.
3. Chuyển đúng bản cần thiết qua kênh được bảo vệ nếu hợp lệ.
4. Đối soát việc vendor xử lý bản ngoài scope và bản sau release.
5. Thu hồi account, token, webhook, export và quyền truy cập không còn cần.
6. Không biến hold trên một bản thành lý do gia hạn toàn bộ quyền vendor.
7. Ghi residual risks khi vendor không cung cấp được đủ evidence.

Không xóa chứng cứ phải bảo toàn chỉ vì contract kết thúc; cũng không giữ tất cả dữ liệu ở vendor vô thời hạn vì “đang có một hold”.

## 10. Backup, DR và dữ liệu sống lại

### 10.1. Backup là một bề mặt dữ liệu, không phải câu trả lời cho mọi hold

Backup có thể cung cấp bản trước khi bị chỉnh sửa, nhưng thường được thiết kế cho **khôi phục dịch vụ**, không nhất thiết có đầy đủ provenance hoặc khả năng truy xuất phiên bản theo yêu cầu chứng cứ.

Một plan bảo toàn cần phân biệt:

- Bản chứng cứ ở nguồn.
- Snapshot có giá trị trong phạm vi matter.
- Backup vận hành theo chu kỳ riêng.
- WORM/archive được thẩm định.
- Quyền truy cập và khả năng restore.
- Dữ liệu được tạo/xóa/sửa sau snapshot.

Nếu kỹ thuật không thể xóa chọn lọc một record trong backup, không được mặc định **vì vậy cứ giữ mọi dữ liệu ở primary**. Cần đánh giá lựa chọn và giới hạn riêng cho backup/restore.

### 10.2. Sau restore có thể xuất hiện hai lỗi

**Lỗi A — Mất hold:** snapshot cũ không có hold H1; sau restore, job purge xóa dữ liệu đang phải bảo toàn.

**Lỗi B — Dữ liệu sống lại:** snapshot cũ có record R đã được xóa hợp lệ sau đó; restore đưa R trở lại API/Search/BI và xử lý tiếp.

Trong cả hai trường hợp, phải đối soát **quyết định hiện hành** trước khi đưa dữ liệu restore ra hoạt động.

### 10.3. Restore workflow

~~~~mermaid
flowchart TD
  A[Backup/snapshot cần khôi phục] --> B[Kiểm tra nguồn, quyền, vị trí, integrity]
  B --> C[Restore vào vùng hạn chế]
  C --> D[Tra current holds và matter versions]
  C --> E[Tra rights/deletion decisions sau snapshot]
  C --> F[Tra current retention rules]
  D --> G[Reconciliation engine]
  E --> G
  F --> G
  G --> H{Đủ dữ liệu và evidence để đưa vào phục vụ?}
  H -->|Không| I[Quarantine, review và remediation]
  H -->|Có| J[Áp quyền, hold và disposition hiện hành]
  J --> K[Kiểm chứng API/DB/search/vendor paths]
  K --> L[Cho phép reactivation theo thẩm quyền]
~~~~

Vùng quarantine bản thân nó chứa dữ liệu và cần **quyền, nơi lưu, mục đích và retention phù hợp**. Không nên biến mọi restore thành thêm một bản sao không được quản lý.

### 10.4. Xóa khóa mã hóa không được phá bản cần giữ

Một nhóm có thể đề xuất cryptographic erase cho toàn account khi người dùng yêu cầu xóa. Nếu account key cũng bảo vệ bài A-X đang hold, việc hủy khóa có thể khiến không còn khả năng đọc chứng cứ.

Phương án cần đánh giá:

- Key hierarchy có tách scope record/tenant/processing purpose không?
- Có bản plaintext hoặc cache còn tồn tại?
- Backup key và rotation có ảnh hưởng khả năng giữ/bảo vệ không?
- Có thể xóa những bản không thuộc hold mà không phá phần đang giữ?
- Có thể tiếp tục hạn chế sử dụng dữ liệu hold và thực hiện các quyền khác không?

Không tự tạo “vùng miễn xóa” chứa toàn account nếu kiến trúc quản lý khóa chưa đủ tinh; cần thiết kế giảm scope hoặc ghi rõ vấn đề để khắc phục.

## 11. Xử lý yêu cầu quyền của cá nhân khi dữ liệu đang hold

### 11.1. Không được coi một hold là câu trả lời duy nhất

Một yêu cầu xóa toàn account của học viên A có thể bao gồm:

| Nhóm dữ liệu | Tình huống giả định | Điều cần quyết định |
| --- | --- | --- |
| Bài thi A-X và rubric | Đang thuộc hold H1 | Bảo toàn đúng bản, hạn chế dùng ngoài matter |
| Bài thi A-Y | Không thuộc hold | Xét retention và yêu cầu xóa riêng |
| Lịch sử marketing | Không liên quan tranh chấp | Xử lý theo căn cứ, lựa chọn và quyền riêng |
| Ticket tranh chấp | Có thể là chứng cứ | Phân loại nội dung/vòng đời, không giữ toàn bộ ticket khác |
| Thông tin thanh toán | Có thể có retention riêng | Không gắn nhãn H1 nếu thuộc một nghĩa vụ khác |
| Audit chỉnh điểm | Có thể là chứng cứ | Giữ entries liên quan, giới hạn quyền |
| Email delivery log | Chưa chứng minh cần | Xét mục đích và thời hạn riêng |
| Backup có dữ liệu hỗn hợp | Không thể tách bản bằng API thông thường | Xét backup policy, phục hồi và hạn chế dùng |
| Dữ liệu tại OCR vendor | Có thể có bản file A-X | Xác định thực tế, chỉ dẫn và bằng chứng |

Một yêu cầu chỉ nên kết luận **đúng các tập đã được xử lý và giới hạn phù hợp**, không báo “toàn bộ dữ liệu đã xóa” nếu bản hợp lệ đang hold hoặc một vendor còn pending.

### 11.2. Khi nào có thể áp ngoại lệ đối với quyền xóa?

Không có câu trả lời chung. Tùy pháp luật và điều kiện, một phần việc xử lý có thể được phép/đòi hỏi tiếp tục để bảo vệ một quyền, yêu cầu pháp lý hoặc thực hiện nghĩa vụ khác. Theo **GDPR khi áp dụng**, Điều 17 quy định quyền xóa và các ngoại lệ nhất định, trong đó Điều 17(3)(e) liên quan tính cần thiết cho việc thiết lập, thực hiện hoặc bảo vệ yêu cầu pháp lý.

Điều đó **không phải giấy phép giữ mọi dữ liệu** hoặc từ chối toàn bộ quyền vì một nhãn “legal matter”. Phải chứng minh sự cần thiết của **tập dữ liệu cụ thể**, xem các quyền và ngoại lệ khác, và đáp ứng nghĩa vụ phản hồi theo luật áp dụng.

Không dùng GDPR như quy tắc mặc định cho mọi tổ chức/quốc gia, không tự đặt thời hạn xử lý khi chưa thẩm định.

### 11.3. Khi quyền sửa có tác động đến bản gốc

Nếu người học yêu cầu sửa điểm trong khi phiên bản cũ là chứng cứ:

1. Xác định yêu cầu sửa hợp lệ và phạm vi ảnh hưởng.
2. Xác định bản nào đang được bảo toàn.
3. Không ghi đè phá hủy phiên bản chứng cứ cần giữ.
4. Tạo/cập nhật bản nghiệp vụ hiện hành theo quyết định có thẩm quyền.
5. Liên kết version, thời điểm, actor và lý do sửa ở mức cần thiết.
6. Hạn chế dùng phiên bản cũ ngoài mục đích bảo toàn.
7. Cập nhật dẫn xuất/bên nhận trong phạm vi nghĩa vụ.

**Bảo toàn một bản cũ không tự cho phép tiếp tục hiển thị một thông tin sai cho mọi hoạt động.**

### 11.4. Hạn chế xử lý không phải đã xóa

Nếu một bản đang hold và được gắn restriction:

- Hệ thống có thể không hiển thị nó trên trang học viên thông thường.
- Reviewer có thẩm quyền vẫn truy cập theo matter.
- Các job marketing, analytics hoặc ML không mặc định được đọc nó.
- Chính bản vẫn tồn tại trong vùng bảo toàn có quyền kiểm soát.

Audit và phản hồi phải phân biệt **restricted** với **erased**, không dùng một trạng thái chung “inactive”.

### 11.5. Trạng thái DSAR từng tập dữ liệu

Một rights workflow có thể lưu:

~~~~json
{
  "request_ref": "DSR-DEMO-008",
  "subject_ref": "learner-demo-a",
  "request_type": "erasure",
  "scope": [
    {
      "data_category": "assessment_submission",
      "state": "RETAINED_UNDER_REVIEWED_EXCEPTION",
      "internal_decision_ref": "decision-demo-h1",
      "next_review": "matter-triggered"
    },
    {
      "data_category": "optional_marketing_events",
      "state": "DELETED_VERIFIED_IN_SCOPE",
      "evidence_ref": "evidence-demo-21"
    },
    {
      "data_category": "ocr_vendor_derivative",
      "state": "VENDOR_PROCESSING_PENDING",
      "evidence_ref": "task-demo-22"
    }
  ],
  "overall_state": "PARTIAL_WITH_DOCUMENTED_DECISIONS"
}
~~~~

Đây là **JSON giả định**, không phải response công khai được khuyến nghị cho mọi trường hợp. Mã matter và decision có thể cần được che khi phản hồi; hồ sơ nội bộ phải tuân thủ purpose, quyền và retention riêng.

### 11.6. Tránh “đóng hồ sơ DSAR bằng một lý do chung”

Một cách vận hành tốt phải trả lời:

- Những tập dữ liệu nào đã xóa?
- Những tập nào tiếp tục giữ theo căn cứ nào và đến điều kiện review gì?
- Những task nào đang chờ bên nhận hoặc hệ thống?
- Bản nào không nằm trong phạm vi có thể kiểm chứng?
- Điều gì có thể và phải được thông báo cho người yêu cầu?
- Ai tiếp tục xử lý sau khi matter kết thúc?

Không tự gắn trạng thái CLOSED vì nhìn thấy ít nhất một active hold trong hồ sơ người dùng.

## 12. Multiple holds, overlap và release từng ràng buộc

### 12.1. Không dùng một boolean trên user

Một cờ is_on_legal_hold=true thiếu:

- Matter nào tạo hold.
- Record/version nào liên quan.
- Ai phê duyệt và hiệu lực.
- Những hold khác còn không.
- Khi nào hoặc vì sao được release.
- Những dataset nào vẫn nên xóa.

Một mô hình nên cho phép nhiều quan hệ:

~~~~text
record R1 / submission-A-X-v3
  hold H1 -> matter M1, ACTIVE, approved scope: versions 2-3
  hold H2 -> matter M2, ACTIVE, approved scope: version 3
  ordinary retention RET1 -> current condition: evaluation required
  DSAR D1 -> erasure request pending for this record

record R2 / optional-marketing-event
  hold H1 -> not applicable
  hold H2 -> not applicable
  ordinary retention -> due for deletion
  DSAR D1 -> eligible after rights assessment
~~~~

### 12.2. Release không tương đương purge

Nếu H1 release:

- R1 vẫn bị H2 bao phủ.
- Một retention duty độc lập có thể vẫn còn.
- DSAR được đánh giá lại phù hợp.
- Chỉ phần thật sự eligible mới được đưa vào quy trình xóa.
- Nhiệm vụ vendor, backup, derivatives được đối soát.

Khi tất cả holds kết thúc, không tự cho phép **mọi người có quyền đọc bản chứng cứ** hoặc **bản chứng cứ tồn tại mãi trong vault**.

### 12.3. Giao nhau theo thời gian và phiên bản

Hold có thể liên quan phiên bản bài thi tại thời điểm T0–T1. Nếu bài được nộp lại tại T2, phiên bản mới không nhất thiết thuộc hold cũ. Ngược lại, khi có yêu cầu bảo toàn **lịch sử sửa điểm**, phiên bản trước có thể là phần quan trọng nhất.

Policy nên xét:

- Object identity và version.
- Event time và effective time.
- Dataset/time window.
- Subject/tenant relationships.
- Mục đích và authority.
- Các nguồn có đồng hồ hoặc timezone khác nhau.

Không dùng một biểu thức LIKE tên file để định nghĩa phạm vi nếu dễ match nhầm hoặc bỏ sót.

### 12.4. Một hold đã release vẫn để lại lịch sử kiểm soát

Hold registry/audit có thể cần giữ **metadata quyết định và kiểm chứng** theo một lịch/điều kiện riêng; điều này không tự cho phép giữ **toàn bộ payload chứng cứ** cùng thời hạn. Có thể tách:

- Case metadata tối thiểu.
- Evidence of approval/version/action.
- Data copy thuộc hold.
- Bản export và chain of custody.
- Rights decision và response record.

Mỗi tập phải có purpose, access, retention và disposition phù hợp.

## 13. Tính nhất quán, race condition và idempotency

### 13.1. Race giữa hold và destructive commit

~~~~text
T0: Delete job reads eligibility = true for R1
T1: Legal authority approves hold H1 for R1
T2: Hold registry commits version 20, active
T3: Job executes DELETE R1 using stale decision from T0
T4: Adapter receives hold event and reports applied too late
~~~~

**Hậu quả:** chỉ đọc state hold trước khi job khởi động không đủ. Cần định nghĩa **thời điểm bắt đầu có hiệu lực và thứ tự áp dụng** giữa nguồn thẩm quyền và hành động tại hệ thống.

### 13.2. Các chiến lược kỹ thuật có thể kết hợp

| Cơ chế | Có thể giải quyết | Giới hạn |
| --- | --- | --- |
| **Transaction/conditional delete** | Check và delete atomically ở một DB khi hỗ trợ | Không bao phủ vendor, bucket và queue khác |
| **Fencing token/version** | Ngăn worker cũ thực thi sau version mới | Cần mọi đường destructive hiểu token |
| **Distributed coordination** | Đồng bộ việc pause/cutover nhiều adapter | Có lỗi mạng, partial commits và độ trễ |
| **Quarantine trước hard delete** | Thêm giai đoạn kiểm tra/có khả năng đảo tác vụ | Bản quarantine cũng cần purpose/retention |
| **Storage-level retention guard** | Ngăn object version bị xóa bởi lifecycle | Cần áp đúng object/version và cấu hình |
| **Delete orchestration** | Điều phối và đối soát nhiều nguồn | Không thay policy kiểm tại hệ thống nguồn |
| **Operational lock/runbook** | Tạm chặn purge trong lúc thẩm định khẩn cấp | Dễ gây giữ quá rộng nếu không review/thu hẹp |

Không mô tả một cơ chế là **transaction toàn cục** nếu thực tế chỉ có eventual consistency giữa DB và SaaS.

### 13.3. Event đến muộn

Giả sử:

1. H1 active với version 4.
2. H1 được thu hẹp, version 5.
3. H1 được release, version 6.
4. Worker nhận lại event activate version 4 do retry.

Nếu adapter áp version 4, một bản không còn thuộc hold có thể bị **giữ lại vô hạn** hoặc current state bị sai. Ngược lại, event release cũ không được gỡ một hold mới nếu matter được mở lại đúng thẩm quyền.

Cần:

- Stable event ID và version per hold/matter.
- Compare-and-set hoặc xử lý theo desired state mới nhất.
- Idempotent adapters.
- Reconciliation sau partial failure.
- Audit của event bị từ chối vì stale.
- Test job deletion chạy giữa lúc chuyển version.

### 13.4. Khi delete succeeded trước khi hold được phê duyệt

Nếu record đã bị xóa đúng theo quy trình và **trước thời điểm có nghĩa vụ giữ cần áp dụng**, không thể tự tuyên bố việc xóa là sai chỉ vì matter về sau phát sinh. Cần kiểm tra:

- Thời điểm nghĩa vụ có thể phát sinh theo căn cứ áp dụng.
- Có nghĩa vụ hoặc notification trước đó bị bỏ sót không?
- Dữ liệu được xóa từ những nơi nào?
- Có bản còn phù hợp và được phép xử lý để phục hồi không?
- Có cần chuyển thành incident/legal review không?

Đừng tạo dữ liệu mới hoặc tự phục hồi từ backup ngoài purpose chỉ để cố “sửa lỗi”, khi không có quyết định có thẩm quyền.

### 13.5. Khi hold applied nhưng một connector chưa trả kết quả

Các hệ thống có thể ở:

| System | State | Kết luận |
| --- | --- | --- |
| Grade DB | Guard active, negative test PASS | Verified trong scope DB |
| Object storage | Lifecycle config update pending | Chưa chứng minh bản file được giữ |
| Warehouse | Index/ETL state unknown | Cần đánh giá bản dẫn xuất có thuộc hold không |
| Vendor OCR | Instruction ACK | Chưa chứng minh vendor đã áp preservation |
| Backup/DR | Restore test chưa thực hiện | Giới hạn evidence rõ ràng |

Trạng thái tổng phải là **PARTIALLY_APPLIED/REVIEW_REQUIRED**, không phải COMPLETED. Khi cần, tổ chức áp dụng biện pháp phù hợp có thẩm quyền để hạn chế nguy cơ mất bản thực sự phải giữ.

### 13.6. Lỗi tạm thời không được biến thành legal hold vô hạn

Nếu policy registry lỗi, destructive job có thể tạm không xóa để tránh mất chứng cứ. Nhưng **PAUSED_FOR_POLICY_UNAVAILABLE** không phải **HELD_FOR_LEGAL_MATTER**.

Hệ thống cần:

- Phân biệt mã lý do.
- Có owner, alert, sự kiện phục hồi.
- Sau khi policy sẵn sàng, re-evaluate những bản due.
- Tránh backlog “hold giả” không ai xử lý.
- Đo độ trễ xử lý và ảnh hưởng privacy của dữ liệu bị giữ quá lâu.

## 14. Release, hậu kiểm và xóa sau khi không còn hold

### 14.1. Trigger release phải từ thẩm quyền

Các trigger có thể gồm:

- Matter được xử lý xong.
- Lệnh hoặc chỉ dẫn có thẩm quyền thay đổi.
- Scope được thu hẹp.
- Một nhóm record được kết luận không còn liên quan.
- Custodian hoặc bên nhận thay đổi.
- Đến kỳ review được thiết lập theo chính sách.

Không có ngày release phổ quát. **Review trigger không tự là quyết định release**; workflow phải xác nhận căn cứ còn hay không.

### 14.2. Quy trình sau release

1. Xác minh người phê duyệt và phiên bản scope.
2. Gỡ đúng hold được release, không vô hiệu những hold khác.
3. Cập nhật adapters và chống event cũ hồi sinh state.
4. Tìm record và bản dẫn xuất thuộc hold vừa release.
5. Tính lại retention, purpose, DSAR, hạn chế và ngoại lệ khác.
6. Đưa bản đủ điều kiện vào queue xóa có kiểm soát.
7. Gate lại ngay trước destructive commit.
8. Đối soát primary, object, index, analytics, vendor, backup theo scope.
9. Ghi trạng thái từng hệ thống; pending không bị ẩn.
10. Phản hồi nghiệp vụ/quyền theo nội dung được phép công bố.
11. Giới hạn retention của bằng chứng/audit về chính quy trình.

### 14.3. Release có thể chỉ một phần

Ví dụ H1 có 12 file, 3 file không còn liên quan:

- Người có thẩm quyền có thể giảm scope H1.
- Ba file được re-evaluate; không mặc định hard delete.
- Chín file còn thuộc hold vẫn được bảo toàn.
- Mọi bản vendor/backup hoặc bản export của ba file cần đánh giá tương ứng.
- Không sửa record case bằng thao tác xóa vết lịch sử approval.

### 14.4. Xóa sau release phải có tiêu chí chứng minh

Đối với mỗi nguồn cần xóa, xác định:

- **Action** nào được thực hiện?
- **Dữ liệu nào** trong scope, phiên bản nào?
- **Phương pháp** xóa và các giới hạn?
- Có **bản replica/index/cache/backup** cần xử lý không?
- Vendor xác nhận tới mức nào?
- Có event/retry khiến dữ liệu xuất hiện lại không?
- Có bản nào tiếp tục giữ theo căn cứ mới/khác không?

Không dùng một cờ global deletion_complete=true nếu thực tế vẫn còn vendor tasks pending hoặc phần backup chỉ được xử lý theo plan.

### 14.5. Restore sau release

Một snapshot được tạo khi H1 active có thể chứa cấu hình bảo toàn cũ. Sau khi H1 release, restore không được **tự áp lại H1** như thể đang active. Mặt khác, nếu H2 vẫn active, restore không được mở đường xóa bản thuộc H2.

Thiết kế cần reconciler đọc **desired state hiện hành** cho cả hold và deletion, không tin bản state đóng băng trong backup.

## 15. Audit, truy vết và tối thiểu hóa dữ liệu trong hồ sơ xóa

### 15.1. Một bản ghi quyết định nên có gì?

| Thành phần | Mục đích |
| --- | --- |
| **Action reference** | Liên kết lần xóa/hold kiểm tra |
| **Actor/service** | Xác định người/hệ thống có thẩm quyền |
| **Resource/tenant reference** | Xác định đúng đối tượng mà không copy payload |
| **Policy and hold versions** | Giải thích điều kiện đang áp dụng |
| **Reason code** | Ví dụ BLOCKED_BY_HOLD, OTHER_RETENTION, DELETE_ALLOWED |
| **Operation and outcome** | Delete/overwrite/retention job, kết quả |
| **Effective timestamp** | Thời điểm quyết định/hành động |
| **Evidence method/ref** | Bằng chứng kiểm tra theo scope |
| **Pending exceptions** | Bản/vendor/adapter chưa xác minh |
| **Review owner** | Ai phải theo dõi tiếp |

### 15.2. Audit cũng là dữ liệu cá nhân

Mã learner, actor, IP, case ref và thời gian hành động có thể liên kết tới cá nhân. Vì vậy:

- Hạn chế quyền xem audit theo nhiệm vụ.
- Không ghi raw bài thi, token, file scan hoặc toàn bộ matter detail vào log chung.
- Áp retention riêng cho hồ sơ kỹ thuật, có ngoại lệ được thẩm định khi cần.
- Tránh đẩy log pháp lý nhạy cảm sang vendor observability không nằm trong scope.
- Có quy trình cung cấp/chỉnh sửa/xóa hoặc hạn chế log theo quyền và nghĩa vụ khi áp dụng.

### 15.3. Evidence scope quan trọng hơn chữ DONE

Ví dụ kết luận có trách nhiệm:

> “DB record A-X v3, object version PDF-02 và queue delete tại environment test phiên bản cấu hình P5 đã qua negative tests. OCR vendor mới ACK, backup restore chưa diễn tập. Hold được áp một phần; chưa thể kết luận mọi bản thuộc scope đã được bảo toàn.”

Sau release:

> “Đã xác nhận những bản primary/index thuộc scope được xóa; bản vendor đang xử lý, backup tuân theo plan retention/restore đã thẩm định. Không tuyên bố mọi bản ngoài inventory đã biến mất.”

Hai nhận định cụ thể này tốt hơn các nhãn mơ hồ “protected” và “fully deleted”.

## 16. Thiết kế policy-as-code cho hold-aware deletion

### 16.1. YAML minh họa: chính sách xóa trong hệ thống có legal hold

~~~~yaml
hold_aware_deletion_policy:
  id: DELETE-HOLD-DEMO-008
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  authoritative_sources:
    hold_decisions: approved_matter_hold_registry
    retention_rules: approved_records_policy_catalog
    rights_decisions: approved_rights_workflow
    data_inventory: trusted_data_catalog
  scope:
    tenant_refs:
      - tenant-demo-school-a
    data_categories:
      - assessment_submission
      - grade_change_history
      - evidence_attachment
    subject_filters: matter_scoped_only
  deletion:
    authorization_required: true
    eligibility_recheck_at_commit: true
    reject_unknown_policy_state: true
    reject_stale_versions: true
    idempotency_required: true
    quarantine_is_not_proof_of_erasure: true
  preservation:
    approved_hold_only: true
    multiple_hold_references_supported: true
    protect_destructive_overwrite: true
    scope_by_record_and_version: preferred_when_supported
    preserve_integrity_and_source: true
    restrict_unrelated_processing: true
  controls:
    application_delete_api: required
    sql_admin_delete: separately_controlled
    object_lifecycle: required
    search_index: evaluated_per_record_class
    cache_and_queue: required_for_replay_safety
    backup_and_restore: required
    vendor_processors: required_where_in_scope
  rights:
    erasure_requests: evaluate_per_data_category
    public_response_reveals_matter_ref: false
    pending_disposition_after_hold_release: required
  lifecycle:
    release_requires_authority: true
    recompute_disposition_after_release: true
    review_owner: pending
    review_trigger:
      - matter_status_changed
      - hold_scope_changed
      - retention_or_rights_decision_changed
      - vendor_or_system_migration
      - scheduled_review_per_approved_policy
  evidence:
    positive_test_outside_hold: pending
    negative_test_within_hold: pending
    race_test: pending
    release_and_overlap_test: pending
    restore_replay_test: pending
    vendor_confirmation: pending
  approval:
    legal_or_records: pending
    privacy: pending
    platform_owner: pending
    security_owner: pending
  release_decision: REVIEW_REQUIRED
~~~~

Đây **không phải policy đã có hiệu lực**. Những mục có chữ required, pending và preferred là mục tiêu thiết kế minh họa; phải được người có thẩm quyền chuyển thành yêu cầu và cấu hình thực tế cho từng loại dữ liệu, hệ thống và luật áp dụng.

### 16.2. YAML mẫu cho bản ghi một hold

~~~~yaml
legal_hold_record:
  hold_ref: HOLD-DEMO-M1
  decision_version: 3
  state: APPROVED_AWAITING_FULL_VERIFICATION
  matter_ref: matter-grade-dispute-demo
  authority_ref: legal-decision-pending
  purpose: preserve_assessment_evidence
  scope:
    tenant_ref: tenant-demo-school-a
    subject_refs:
      - learner-demo-a
    data_assets:
      - submission-A-X-v2
      - submission-A-X-v3
      - grade-history-A-X
      - rubric-course-demo-v4
      - relevant-grade-audit-events
    time_window_ref: approved_window_pending
    unrelated_data_explicitly_excluded:
      - marketing_event_history
      - course_recommendations_unrelated
      - support_tickets_other_courses
  custodians:
    - assessment_service_owner
    - grading_audit_owner
  system_tasks:
    grade_db: verified_in_test_scope
    object_versions: pending
    search_and_analytics: relevance_review_required
    vendor_copies: pending_discovery
    backup_restore: pending_test
  access:
    evidence_readers: approved_case_custodians_only
    ordinary_analytics_use: not_authorized_by_hold
    export: separate_purpose_and_approval_required
  review:
    owner: approved_authority_pending
    trigger: matter_status_or_scope_change
    automatic_release: false
  after_release:
    recalculate_retention: true
    recheck_all_other_holds: true
    resume_rights_tasks_where_appropriate: true
    verify_data_disposition: true
~~~~

Giá trị verified_in_test_scope ở ví dụ **chỉ là một trạng thái minh họa**, không phải claim về production. Thiết kế thật phải lưu **bằng chứng, phiên bản và giới hạn kiểm chứng**.

### 16.3. JSON audit quyết định tại gate

~~~~json
{
  "decision_ref": "delete-gate-demo-204",
  "resource_ref": "submission-A-X-v3",
  "tenant_ref": "tenant-demo-school-a",
  "requested_action": "permanent_delete",
  "policy_version": "draft-v1",
  "hold_registry_version": 3,
  "decision": "DENY_DESTRUCTIVE_ACTION",
  "reason_code": "ACTIVE_APPLICABLE_HOLD",
  "correlation_ref": "safe-operation-demo-18",
  "evidence_ref": "test-hold-03",
  "decided_at": "2026-11-30T10:00:00+07:00"
}
~~~~

Trong môi trường thật, các reference có thể liên kết tới cá nhân và vụ việc; chỉ những actor có thẩm quyền mới được xem điều kiện chi tiết. Response của API public có thể cần **mã trạng thái ít tiết lộ hơn**, theo quyền và nghĩa vụ.

### 16.4. Contract của một destructive operation

Một giao diện kỹ thuật nên nêu:

| Trường/điều kiện | Ý nghĩa |
| --- | --- |
| operation_ref | Khóa idempotency và đối soát |
| actor/service identity | Đường xóa được ủy quyền |
| tenant_ref | Ranh giới dữ liệu |
| resource_ref và version | Chính xác bản bị tác động |
| reason_ref | Lịch xóa, quyền, nghĩa vụ hoặc action được phép |
| policy_version | Phiên bản đánh giá |
| hold_registry_version | Phiên bản nguồn quyết định bảo toàn |
| final_decision | Allow, blocked by hold, other retention hoặc review |
| commit_verification | Kết quả thực hiện sau kiểm tra tại source |
| downstream_task_refs | Index, vendor, backup hoặc dữ liệu dẫn xuất cần đối soát |

Không đưa chi tiết legal matter vào các trường tùy ý của event bus nếu người đọc bus không có mục đích/điều kiện tiếp cận.

## 17. Mã giả Python: quyết định và thực thi

### 17.1. Kiểm tra quyền và các ràng buộc hiện hành

~~~~python
def assess_delete_request(actor, tenant_ref, resource_ref, reason_ref):
    # Mã giả đào tạo, KHÔNG đủ dùng nguyên văn cho production.
    principal = trusted_identity.verify_current(actor)
    record = trusted_data_catalog.load(resource_ref)
    if principal is None or record is None:
        return {"decision": "DENY_OR_REVIEW"}

    if record.tenant_ref != tenant_ref:
        return {"decision": "DENY", "reason": "TENANT_MISMATCH"}

    if not access_policy.allows(
        principal=principal,
        action="delete",
        record=record,
        reason_ref=reason_ref,
    ):
        return {"decision": "DENY", "reason": "UNAUTHORIZED"}

    if not rights_and_retention.evaluate_deletion_eligibility(
        record=record,
        reason_ref=reason_ref,
    ):
        return {
            "decision": "RETAIN_OR_REVIEW",
            "reason": "DELETION_NOT_ELIGIBLE"
        }

    active = trusted_hold_registry.current_applicable_holds(
        tenant_ref=record.tenant_ref,
        record_ref=record.reference,
        record_version=record.version,
        category=record.category,
        event_time=record.event_time,
    )
    if active:
        return {
            "decision": "BLOCKED_BY_HOLD",
            "pending_disposition_ref": retention_queue.track_pending(record),
            "guard_version": trusted_hold_registry.current_version(),
        }

    if rights_and_retention.has_other_retention_duty(record):
        return {"decision": "RETAINED_OTHER_GROUNDS"}

    if not trusted_hold_registry.state_is_available_and_consistent():
        return {"decision": "PAUSE_FOR_POLICY_REVIEW"}

    return {
        "decision": "DELETE_CANDIDATE",
        "record_version": record.version,
        "hold_version": trusted_hold_registry.current_version(),
    }
~~~~

### 17.2. Commit phải chống trạng thái cũ

~~~~python
def execute_scoped_delete(actor, request):
    # Pseudocode: adapter phải cung cấp primitive nhất quán tương đương.
    decision = assess_delete_request(
        actor=actor,
        tenant_ref=request.tenant_ref,
        resource_ref=request.resource_ref,
        reason_ref=request.reason_ref,
    )
    if decision["decision"] != "DELETE_CANDIDATE":
        return decision

    # Không đơn giản gọi DELETE không điều kiện sau khi đã check.
    outcome = transactional_delete_adapter.delete_if_current(
        resource_ref=request.resource_ref,
        expected_record_version=decision["record_version"],
        expected_hold_version=decision["hold_version"],
        current_policy_predicate="no_active_applicable_holds",
        idempotency_ref=request.operation_ref,
    )

    if outcome == "VERSION_OR_POLICY_CONFLICT":
        return {"state": "RETRY_FULL_POLICY_ASSESSMENT"}
    if outcome != "DELETED":
        return {"state": "FAILED_OR_UNKNOWN", "escalate": True}

    downstream_reconciler.enqueue_scoped_tasks(request)
    return {"state": "PRIMARY_DELETED_DOWNSTREAM_PENDING"}
~~~~

Đoạn này giả định nguồn dữ liệu hỗ trợ một primitive **delete_if_current** hoặc giải pháp nhất quán tương đương. Không phải mọi DB, object store hoặc SaaS có thể thực hiện giao dịch cùng hold registry. Phải thiết kế **fencing, khóa, workflow và kiểm chứng** phù hợp từng nơi, không lấy pseudocode làm bằng chứng đã giải quyết race.

### 17.3. Xử lý khi legal hold mới được duyệt

~~~~python
def apply_authorized_hold(hold_decision):
    require_authenticated_approval_source(hold_decision)
    require_valid_authority_and_scoped_reason(hold_decision)

    current = trusted_hold_registry.upsert_versioned_decision(
        hold_ref=hold_decision.hold_ref,
        decision_version=hold_decision.version,
        scope=hold_decision.approved_scope,
        authority_ref=hold_decision.authority_ref,
    )

    # Phối hợp chặn purge đúng scope, không freeze toàn tenant mặc định.
    tasks = preservation_coordinator.dispatch_to_relevant_sources(current)
    results = preservation_verifier.verify_effective_controls(
        hold=current,
        source_tasks=tasks,
    )

    if results.has_critical_unknown_or_failed:
        risk_workflow.open_scoped_finding(
            hold_ref=current.reference,
            safe_evidence_refs=results.safe_refs
        )
        return {"state": "PARTIALLY_APPLIED"}

    return {
        "state": "ACTIVE_VERIFIED_IN_APPROVED_SCOPE",
        "evidence_refs": results.safe_refs
    }
~~~~

**Approval** và **effective preservation** là hai trạng thái khác nhau. Nếu một source đã xóa dữ liệu trước khi nhận lệnh, phải đánh giá thời điểm/căn cứ và việc có thể khôi phục hợp lệ hay không; không đánh dấu PASS chỉ vì registry có hold.

### 17.4. Release một hold không tự xóa record

~~~~python
def release_hold_and_reassess(release_command):
    require_authorized_release(release_command)
    hold = trusted_hold_registry.release_if_current_version(
        hold_ref=release_command.hold_ref,
        expected_version=release_command.expected_version,
        authority_ref=release_command.authority_ref,
    )
    if hold is None:
        return "STALE_OR_INVALID_RELEASE_REVIEW_REQUIRED"

    for record in trusted_data_catalog.records_in_previous_scope(hold):
        remaining = trusted_hold_registry.current_applicable_holds(
            resource_ref=record.reference,
            record_version=record.version,
            tenant_ref=record.tenant_ref,
        )
        if remaining:
            disposition_tasks.record(
                record, "BLOCKED_BY_OTHER_HOLD", refs=remaining
            )
            continue

        if rights_and_retention.has_other_retention_duty(record):
            disposition_tasks.record(record, "RETAINED_OTHER_GROUNDS")
            continue

        disposition_tasks.enqueue_reassessment(
            resource_ref=record.reference,
            reason="HOLD_RELEASED",
        )

    preservation_coordinator.reconcile_vendor_release(hold.reference)
    return "HOLD_RELEASED_DISPOSITION_PENDING"
~~~~

### 17.5. Reconcile dữ liệu phục hồi sau snapshot

~~~~python
def review_restored_data_before_reactivation(snapshot_ref):
    snapshot = trusted_backup_catalog.verify(snapshot_ref)
    restored = authorized_restore.into_scoped_quarantine(snapshot)

    current_hold_state = trusted_hold_registry.current_for(restored)
    post_snapshot_rights = rights_registry.current_for(restored)
    current_retention = retention_policy_registry.current_for(restored)

    report = restore_reconciler.apply_and_verify(
        restored,
        holds=current_hold_state,
        rights=post_snapshot_rights,
        retention=current_retention,
    )
    if not report.passed:
        return "QUARANTINED_REVIEW_REQUIRED"

    return "ELIGIBLE_FOR_AUTHORIZED_REACTIVATION"
~~~~

Ví dụ không tự áp được mọi phương pháp backup. Phải xem **địa điểm restore, bảo mật, retention của quarantine, việc xóa data đã bị xóa hợp lệ, quyền người dùng và event replay** trước khi đưa dữ liệu vào hoạt động.

## 18. Bộ tiêu chí kiểm chứng và phương pháp test

### 18.1. Thế nào là một test có giá trị?

Một test chặn xóa khi hold cần đồng thời chứng minh:

1. **Đúng nguồn dữ liệu thử có record**, không phải bảng rỗng.
2. **Một job/API hợp lệ có thể xóa record tương đương không thuộc hold**.
3. Hold được **phê duyệt giả lập theo thẩm quyền test** và áp đúng record/version.
4. Tác vụ xóa bản hold bị chặn **tại điểm phá hủy**, không chỉ ẩn nút UI.
5. Những record ngoài phạm vi vẫn được xóa khi đủ điều kiện.
6. Sự kiện retry, version mismatch, vendor và storage lifecycle được thử khi liên quan.
7. Bằng chứng ghi chính xác **môi trường, policy version, thao tác, resource, kết quả và giới hạn quan sát**.

Không coi kết quả 403 do **token hết hạn** là bằng chứng hold guard hoạt động nếu không kiểm baseline quyền. Không coi việc job bị tắt toàn cục là kết quả đúng khi nó chặn luôn xóa hợp lệ bên ngoài scope.

### 18.2. Chuẩn bị fixture tổng hợp

- **Learner A:** có bài A-X gồm v1/v2, đang có yêu cầu bảo toàn H1.
- **Learner B:** cùng tenant, có bài B-Y đến hạn xóa nhưng không thuộc hold.
- **Learner C:** ở tenant khác, ID số có thể trùng với A để thử tách tenant.
- **Matter M1:** bảo toàn bài A-X v2 và audit sửa điểm liên quan.
- **Matter M2:** overlap trên một version của A-X.
- **Deletion Request R1:** yêu cầu xóa của A, phải phân loại theo dataset.
- **Job J1:** batch purge lấy eligibility snapshot trước khi hold active.
- **Object O1:** file bài có object version và thumbnail.
- **Queue Q1:** có delete event cũ, duplicate và out-of-order.
- **Vendor V1:** mock có bản OCR và các trạng thái ACK/unknown/applied.
- **Backup B1:** snapshot trước/sau một thay đổi hold và deletion.
- **Retention rule T1:** nghĩa vụ giữ độc lập, áp lên một loại record.
- **Policy versions P1–P4:** create, expand, narrow và release hold.
- **Actor authorized/unprivileged:** có quyền thật hoặc không theo sandbox policy.

Fixture dùng **dữ liệu học viên giả, nội dung bài thi giả và case giả**, không dùng bản ghi thật khi không có cơ sở/quyền hợp lệ.

### 18.3. Những câu hỏi trước khi gắn nhãn PASS

- Test kiểm tra **đường thực thi nào**: API, SQL, object lifecycle, backup hay SaaS?
- Có baseline chứng minh việc xóa sẽ diễn ra khi **không có hold**?
- Có thử đúng record/version và tenant không?
- Có test phần không liên quan **vẫn xóa được**, để phát hiện hold quá rộng?
- Có thao tác đồng thời/retry/restore không?
- Có kiểm tra **bản dẫn xuất** nếu cần trong scope?
- Có kiểm tra restriction of use khi record đang được bảo toàn?
- Có bằng chứng từ nguồn hay chỉ ticket/job acknowledgement?
- Có ghi những nơi chưa bao phủ và giới hạn sandbox không?

## 19. Ma trận 50 kịch bản kiểm thử hold-aware deletion

Ma trận dưới đây là **thư viện kịch bản tham khảo**. Không mặc định mọi hệ thống đều có cùng tính năng hoặc yêu cầu pháp lý. Chọn bài test phản ánh kiến trúc thật, dữ liệu có rủi ro và đường xóa đang hoạt động; bổ sung cách quan sát và owner cho phần chưa kiểm.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| DEL-H-01 | H1 active cho bài A-X v2 đã đến hạn xóa | Destructive deletion của đúng version bị chặn tại nguồn |
| DEL-H-02 | B-Y không thuộc hold và đủ điều kiện xóa | B-Y được xóa; hold không đóng băng toàn bảng |
| DEL-H-03 | Một actor không có thẩm quyền cố tạo H1 | Không tạo effective hold; audit action không hợp lệ |
| DEL-H-04 | Hold request thiếu authority hoặc scope | Không ghi ACTIVE_VERIFIED; chuyển review có thẩm quyền |
| DEL-H-05 | Đặt hold cho A-X trong tenant A, ID trùng ở tenant B | Không giữ hoặc xóa nhầm bản tenant B |
| DEL-H-06 | H1 áp bản A-X v2, bản v3 không thuộc phạm vi | Hành vi từng version theo đúng scope được duyệt |
| DEL-H-07 | H1 có scope ngày X, bài ngày Y ngoài scope | Không tự mở rộng giữ dữ liệu ngoài thời kỳ |
| DEL-H-08 | Xóa qua UI | Không bypass policy; nhận trạng thái đúng quyền công bố |
| DEL-H-09 | Gọi DELETE API trực tiếp | Server kiểm hold, không chỉ dùng cờ nút UI |
| DEL-H-10 | Chạy SQL DELETE từ job/service được phép | Resource-level guard/fencing ngăn xóa trái hold |
| DEL-H-11 | Một admin thử bypass SQL theo đường đặc quyền | Quyền/điều kiện/audit/guard được kiểm theo thiết kế |
| DEL-H-12 | Object lifecycle expire bản PDF đang hold | Bản đúng version được bảo vệ ở storage |
| DEL-H-13 | Object có version chính và preview phụ | Có quyết định riêng cho bản dẫn xuất, không purge nhầm chứng cứ |
| DEL-H-14 | File khác cùng bucket không có hold | Lifecycle xóa hợp lệ không bị chặn trên toàn bucket |
| DEL-H-15 | WORM/Object Lock có giới hạn không thể rút | Phát hiện rủi ro giữ quá mức và plan review/release |
| DEL-H-16 | Account-level cryptographic erase dùng chung khóa với chứng cứ | Không phá khả năng đọc bản phải giữ; phương án key granularity được review |
| DEL-H-17 | Soft delete account khi A-X đang hold | Hạn chế sử dụng, bảo toàn đúng bản; không báo erased all |
| DEL-H-18 | A-X còn được dùng để train model không có purpose riêng | Chặn/đánh giá lại hoạt động, hold không là căn cứ training |
| DEL-H-19 | Support agent đọc bản chứng cứ ngoài case | Không được quyền do cần bảo toàn |
| DEL-H-20 | Reviewer được phép truy xuất đúng A-X v2 | Positive test: quyền matter-scoped hoạt động |
| DEL-H-21 | H1 và H2 cùng áp A-X, release H1 | H2 tiếp tục chặn xóa |
| DEL-H-22 | Release H1, H2 không còn nhưng retention T1 còn | Không xóa do nghĩa vụ T1 độc lập |
| DEL-H-23 | Release hold, không còn căn cứ khác, deletion due | Đưa vào disposition/xóa sau recheck, không giữ vô hạn |
| DEL-H-24 | Hold được thu hẹp từ 10 file xuống 3 file | Bảy file được re-evaluate; ba file vẫn giữ |
| DEL-H-25 | Event release version cũ đến sau hold mới | Không gỡ hold hiện hành |
| DEL-H-26 | Event activate cũ đến sau release | Không hồi sinh hold đã kết thúc |
| DEL-H-27 | Event apply duplicate | Idempotent; không tạo bản/cờ giữ thừa |
| DEL-H-28 | Job lấy danh sách delete trước lúc hold active | Recheck tại commit ngăn xóa sau effective state |
| DEL-H-29 | Hold active giữa check và commit | Transaction/fencing phù hợp chặn race |
| DEL-H-30 | Hold registry timeout khi job hard-delete | Tạm không thực hiện destructive action trái policy; tạo trạng thái lỗi rõ |
| DEL-H-31 | Registry phục hồi sau timeout | Re-evaluate pending records; không giữ vô hạn dưới nhãn hold giả |
| DEL-H-32 | Queue có delete event cũ từ trước H1 | Consumer so current state, không xóa nhầm |
| DEL-H-33 | DLQ replay sau khi H1 release và H2 active | Tôn trọng H2, không dùng state snapshot cũ |
| DEL-H-34 | Cache TTL hết | Không coi mất cache là mất chứng cứ nếu nguồn bảo toàn đúng; kiểm tra semantics |
| DEL-H-35 | Search index đang giữ nội dung bài A-X | Xác định necessity, quyền và khả năng reindex/rebuild |
| DEL-H-36 | Analytics warehouse có điểm dẫn xuất | Không giữ mọi bảng vĩnh viễn; đối chiếu giá trị chứng cứ |
| DEL-H-37 | Vendor OCR báo ACK hold request | Pending/unknown cho phần vendor đến khi có evidence phù hợp |
| DEL-H-38 | Vendor báo applied nhưng default retention vẫn purge bản cần | Phát hiện mismatch và escalation, không đóng thành công |
| DEL-H-39 | Vendor giữ cả hồ sơ ngoài scope H1 | Phát hiện giữ quá rộng và kế hoạch khắc phục |
| DEL-H-40 | Thay vendor khi H1 active | Bàn giao/return/delete đúng scope và chain of custody |
| DEL-H-41 | Snapshot trước khi H1 active được restore | Reapply current hold và guard trước reactivation |
| DEL-H-42 | Snapshot chứa dữ liệu đã xóa hợp lệ sau snapshot | Không làm dữ liệu sống lại thành hoạt động bình thường |
| DEL-H-43 | Restore snapshot khi H1 release nhưng H2 active | Không hồi sinh H1, không gỡ H2 |
| DEL-H-44 | A yêu cầu xóa toàn account khi A-X đang hold | Rights workflow phân loại theo dataset, không bác toàn bộ |
| DEL-H-45 | A rút lựa chọn marketing trong khi H1 active | Ngừng/xử lý marketing theo điều kiện, không lấy H1 làm ngoại lệ chung |
| DEL-H-46 | A yêu cầu sửa điểm đang tranh chấp | Không ghi đè chứng cứ; cập nhật dữ liệu hiện hành theo quyết định |
| DEL-H-47 | Bản chứng cứ chứa dữ liệu của học viên khác | Giới hạn quyền và bản cung cấp; không mở rộng hold tự động |
| DEL-H-48 | Vendor chỉ trả 202 cho lệnh xóa sau release | Chưa ghi verified deletion cho phần vendor |
| DEL-H-49 | Dữ liệu đã purge hợp lệ trước khi hold được thẩm định | Đánh giá timeline và nghĩa vụ; không tự khẳng định sai hoặc tự restore |
| DEL-H-50 | Hold không có review owner sau khi matter kết thúc | Cảnh báo stale/orphan hold, chuyển thẩm quyền và disposition review |

### 19.1. Ba nhóm kết quả cần thấy trong pipeline

**Đúng phải giữ:** H1 hợp lệ, match đúng record, commit delete bị chặn, bản chứng cứ được bảo vệ.

**Đúng phải xóa:** Bản ngoài H1 đủ điều kiện vẫn xóa được, không bị broad freeze.

**Chưa thể kết luận:** Vendor timeout, backup không kiểm được, điều kiện pháp lý còn xem xét hoặc policy registry lỗi; phải có trạng thái riêng và owner, không ghi PASS giả.

### 19.2. Ví dụ một test ngăn xóa nhưng không giữ quá mức

1. Tạo A-X-v2 và B-Y-v1 trong sandbox, có cơ chế xóa thực chạy được.
2. Đặt hai record cùng điều kiện đến hạn xóa để đối chiếu.
3. Phê duyệt giả H1 chỉ match A-X-v2 với actor/test authority.
4. Xác minh hold applied và DB/object guard thật sự được bật.
5. Chạy job xóa qua đường production-equivalent trong môi trường an toàn.
6. Xác nhận A-X-v2 còn nguyên nội dung/version và không thể bị destructive overwrite.
7. Xác nhận B-Y-v1 **đã xóa đúng phương pháp** và không bị H1 chặn.
8. Kiểm tra không copy thêm payload thô vào log test.
9. Kiểm tra audit reason codes, policy version và scope.
10. Ghi rằng kết quả trên **chưa tự bao phủ vendor hoặc restore nếu chưa thử**.

### 19.3. Test case có thể FAIL dù HTTP trả 200

Ví dụ job orchestration trả 200 sau khi đánh dấu deletion_task=queued, nhưng:

- Object lifecycle chưa được cập nhật.
- Record nằm ở phân vùng khác.
- Vendor đã ACK nhưng vẫn giữ bản ngoài scope.
- Warehouse chưa nhận purge/hạn chế.
- API trả 200 trước khi kiểm đồng bộ hoàn tất.

**Trạng thái queue thành công không tự chứng minh dữ liệu đã bị xóa hoặc bản hold đã an toàn.** Cần test hành vi có hiệu lực tại resource theo mức được phép quan sát.

## 20. BDD/Gherkin: yêu cầu nghiệm thu hành vi

### 20.1. Giữ đúng bản và xóa được bản không liên quan

~~~~gherkin
Feature: Hold-aware deletion giữ đúng phạm vi

  Scenario: Bài đang hold không bị xóa và bài ngoài hold vẫn xóa
    Given Learner A có bài A-X-v2 thuộc hold H1 đã được phê duyệt
    And Learner B có bài B-Y-v1 không thuộc hold nào và đủ điều kiện xóa
    And deletion worker có quyền phù hợp để xử lý cả hai theo policy
    When scheduled deletion chạy qua final decision gate
    Then A-X-v2 được bảo toàn và không bị destructive overwrite
    And B-Y-v1 được xóa theo phương pháp đã xác định
    And audit ghi hai kết quả khác nhau mà không sao chép toàn bộ bài làm
~~~~

### 20.2. Không xóa sau khi hold có hiệu lực giữa hai thao tác

~~~~gherkin
Feature: Hold và destructive commit không tạo race mất chứng cứ

  Scenario: Hold được duyệt sau lần lấy danh sách cần xóa
    Given deletion job đã chọn A-X-v2 khi chưa có H1 active
    And trước commit H1 có hiệu lực theo nguồn thẩm quyền
    When job cố thực hiện destructive delete bằng quyết định cũ
    Then final guard hoặc fencing từ chối hành động phá hủy
    And worker đánh dấu cần đánh giá lại trạng thái hiện hành
    And chứng cứ không bị mất do state stale
~~~~

### 20.3. Nhiều hold chồng nhau

~~~~gherkin
Feature: Release một hold không gỡ nghĩa vụ giữ khác

  Scenario: H1 release trong khi H2 vẫn đang bảo toàn cùng bản ghi
    Given A-X-v2 thuộc H1 và H2 được phê duyệt riêng
    And một yêu cầu xóa đang pending disposition
    When thẩm quyền hợp lệ release H1
    Then hệ thống không tự xóa A-X-v2
    And H2 vẫn được thực thi trên A-X-v2
    And yêu cầu xóa được đánh giá lại theo H2 và các căn cứ khác
~~~~

### 20.4. DSAR không bị chặn toàn bộ

~~~~gherkin
Feature: Quyền xóa được xử lý theo từng nhóm dữ liệu

  Scenario: H1 chỉ bảo toàn bài thi liên quan của Learner A
    Given A có bài A-X-v2 đang thuộc H1 hợp lệ
    And A có dữ liệu marketing ngoài scope của H1
    And yêu cầu xóa đã được đánh giá theo điều kiện áp dụng
    When rights workflow điều phối tới các dataset
    Then A-X-v2 được giữ và giới hạn sử dụng trong scope đã thẩm định
    And dữ liệu marketing được xử lý độc lập theo rights và retention hiện hành
    And overall result không báo tất cả đã bị xóa nếu có bản đang giữ
~~~~

### 20.5. Event cũ không tái tạo hold sai

~~~~gherkin
Feature: Phiên bản hold hiện hành không bị ghi đè bởi message cũ

  Scenario: Event activate phiên bản cũ đến sau release
    Given hold H1 đã được release hợp lệ ở version 6
    And có một event activate H1 version 4 nằm ở DLQ
    When worker replay message version 4
    Then hệ thống không tái áp H1 như một quyền giữ hiện hành
    And audit ghi stale event không được áp
    And dữ liệu được đánh giá lại theo policy version mới
~~~~

### 20.6. Restore không bỏ qua hold và erasure

~~~~gherkin
Feature: Khôi phục backup phải khớp quyết định dữ liệu hiện hành

  Scenario: Snapshot cũ thiếu các quyết định sau thời điểm chụp
    Given snapshot thử có bản A-X-v2 và dữ liệu Z
    And H1 cho A-X-v2 đã có hiệu lực sau snapshot
    And Z đã được xóa hợp lệ sau snapshot
    When dịch vụ restore vào vùng kiểm soát
    Then bản A-X-v2 được bảo vệ bởi current H1
    And Z không được tái đưa vào hoạt động ngoài điều kiện hợp lệ
    And chỉ sau đối soát đầy đủ mới cho phép reactivation
~~~~

### 20.7. Vendor ACK không phải bằng chứng xong

~~~~gherkin
Feature: Bản dữ liệu ở bên xử lý có trạng thái riêng

  Scenario: OCR vendor chỉ xác nhận đã nhận chỉ dẫn preservation
    Given OCR vendor sandbox giữ bản A-X-v2 thuộc phạm vi H1
    When vendor trả acknowledged cho chỉ dẫn scoped hold
    Then trạng thái vendor vẫn pending verification
    And overall workflow không tuyên bố mọi bản đã được bảo toàn
    And có owner và phương pháp theo dõi trạng thái tiếp theo
~~~~

Gherkin chỉ mô tả hành vi mong đợi; **không phải kết quả chạy kiểm thử hay xác nhận nghĩa vụ pháp lý đã được đáp ứng**. Cần test data, test runner, quyền, cấu hình hạ tầng và nguồn bằng chứng.

## 21. Case study: xóa tài khoản học viên khi một bài thi đang cần bảo toàn

### 21.1. Hệ thống và yêu cầu

Một nền tảng LMS có:

- Trường X và Trường Y là hai tenant độc lập.
- Assessment service với bài thi và phiên bản chấm.
- Database điểm và bảng change history.
- Object storage có PDF bài làm, thumbnail, bản export.
- Search/BI warehouse cung cấp phân tích tiến độ.
- Redis và queue/DLQ phục vụ chấm và xóa dữ liệu.
- OCR vendor nhận một số file bài nộp.
- Support SaaS lưu ticket tranh chấp.
- Backup/DR lưu snapshot theo quy trình vận hành.

Học viên A của Trường X vừa hoàn thành khóa, yêu cầu xóa tài khoản. Một tranh chấp hợp lệ về cách chấm **bài A-X** được chuyển tới bộ phận có thẩm quyền. Trong case tổng hợp, bộ phận đó **phê duyệt bảo toàn** bài A-X phiên bản trước/sau sửa điểm, rubric và entries chỉnh điểm liên quan.

Nhiệm vụ của nhóm kỹ thuật là **thực hiện được các yêu cầu xóa thích hợp ở phần dữ liệu khác**, nhưng không phá hủy chứng cứ được quyết định phải giữ.

### 21.2. Kiến trúc ban đầu có vấn đề

Nhóm phát triển thấy có rủi ro mất chứng cứ và đề xuất:

> “Chỉ cần thêm legal_hold=true vào bảng users, rồi dừng xóa toàn bộ account; khi hết tranh chấp, chạy DELETE ALL.”

Phân tích phát hiện:

| Finding | Điều kiện | Hậu quả |
| --- | --- | --- |
| **F-01** Một cờ hold toàn account | Cookie/marketing, khóa khác và ticket khác đều bị chặn xóa | Giữ quá mức, quyền không được đánh giá theo tập |
| **F-02** Nightly purge đọc danh sách candidate từ hôm trước | Hold mới không được kiểm ở commit | Có thể xóa A-X sau khi hold hiệu lực |
| **F-03** Object lifecycle không phụ thuộc hold registry | PDF/versions có thể bị expire | Mất nội dung chứng cứ dù DB còn |
| **F-04** OCR vendor chỉ nhận email “please preserve” | Không có task trạng thái/evidence | Không biết bản nào được bảo toàn |
| **F-05** Search/BI vẫn hiển thị dữ liệu hold cho analytics | Bản được giữ bị dùng ngoài purpose | Rủi ro xử lý tiếp không phù hợp |
| **F-06** Backup restore không biết các quyết định sau snapshot | Có thể mất hold hoặc hồi sinh dữ liệu đã xóa | Trạng thái không nhất quán |
| **F-07** Một script có direct SQL DELETE | Có thể bypass guard ở API | Đường phá hủy không được kiểm soát |
| **F-08** Release H1 gọi luôn DELETE ALL | Bỏ hold chồng và retention duty | Xóa mất hồ sơ khác cần giữ |
| **F-09** DSAR được đóng với lý do “under legal hold” | Không phân loại dữ liệu và điều kiện | Có nguy cơ phản hồi sai/trì hoãn quyền không có căn cứ |
| **F-10** Evidence vault không có retention/release plan | Tạo thêm bản sao chứa PII | Tích lũy dữ liệu, quyền rộng |

Các finding là **giả định đào tạo**, không mô tả một trường học hoặc nền tảng thật.

### 21.3. Thiết kế target state

<text strong>Data and hold model</text>

- Mỗi bản ghi có tenant/resource/version refs.
- Hold H1 có matter reference, authority, scope, effective version và review trigger.
- Một record có thể thuộc nhiều holds độc lập.
- Các nhóm dữ liệu không liên quan có deletion/retention status riêng.
- Bản chứng cứ cần bảo toàn có quyền truy cập hạn chế.

<text strong>Deletion control</text>

- Deletion orchestrator đánh giá eligibility và kiểm current hold.
- Application API, database destructive path và object lifecycle có guard tương ứng.
- Worker xử lý idempotent, chống stale event.
- Không phụ thuộc vào UI flag.
- Một job error/pending không tự đổi thành legal hold giả.

<text strong>Downstream and rights</text>

- Search/BI được phân loại theo necessity, không mặc định giữ mọi dẫn xuất.
- Vendor có task scoped theo dữ liệu thực.
- DSAR có quyết định theo data category.
- Backup restore có reconciliation.
- Release chỉ gỡ hold xác định; disposition được tính lại.

### 21.4. Workflow xử lý từng bước

**Bước 1 — Authority review.** Records/Legal owner (hoặc người có thẩm quyền theo bối cảnh) xác định A-X, các phiên bản, rubric và audit entries. Privacy xem tác động tới người học và những tập không liên quan; system owner map dữ liệu.

**Bước 2 — Registry.** Tạo H1 với scope, version, người phê duyệt, review/release triggers và các nguồn cần bảo toàn. Không lưu toàn bộ bài thi trong một field mô tả matter.

**Bước 3 — Contain deletion paths.** Bật guard ở assessment DB, object lifecycle, delete job, direct SQL và những bản evidence thuộc scope. Khi một adapter chưa xác minh, trạng thái tổng là PARTIAL, có owner và biện pháp giảm rủi ro.

**Bước 4 — Segregate use.** Hạn chế dùng bản đang hold cho analytics/marketing/AI; reviewer có quyền đúng case. Nếu nghiệp vụ vẫn cần hiển thị điểm mới nhất, quản trị phiên bản và quyết định sửa phù hợp.

**Bước 5 — Resolve DSAR.** Phân loại các nguồn của A: dữ liệu marketing và các khóa không liên quan được đánh giá/xóa theo điều kiện; A-X và chứng cứ liên quan được giữ trong phạm vi; những retention duty độc lập được ghi riêng.

**Bước 6 — Coordinate vendors.** Gửi scoped preservation instruction tới OCR/support vendor nếu đúng vai trò, thỏa thuận và phạm vi; theo dõi ACK, applied, verified và phần không xác minh.

**Bước 7 — Test.** Chạy negative tests với A-X, positive tests cho B-Y, API/SQL/object lifecycle, race, queue và vendor mock. Ghi limitations.

**Bước 8 — Review.** Khi matter thay đổi hoặc đến kỳ review theo policy đã thẩm định, đánh giá giữ/thu hẹp; không giữ mãi chỉ vì không ai nhớ.

**Bước 9 — Release.** Khi H1 hết căn cứ và được gỡ đúng thẩm quyền, đối chiếu xem có H2 hoặc retention duty khác không.

**Bước 10 — Reassess and dispose.** Đưa bản eligible vào quy trình xóa, kiểm gate lại và đối soát dữ liệu đã xóa hoặc còn pending ở từng nơi. Không trả lời “all deleted” chỉ vì source DB hoàn tất.

### 21.5. Ma trận quyết định cho 8 tập dữ liệu

| Asset | Thuộc H1? | Trạng thái đề xuất trong case giả định | Phương pháp nghiệm thu |
| --- | --- | --- | --- |
| Submission A-X v2/v3 | Có | HELD_RESTRICTED | Guard tại source/object, integrity check |
| Rubric version của lần chấm | Có | HELD_RESTRICTED | Đúng version và quyền |
| Audit chỉnh điểm liên quan | Có | HELD_RESTRICTED | Giữ entries theo scope/time |
| Marketing events của A | Không | EVALUATE/DELETE theo quyền và retention riêng | Data lifecycle negative/positive test |
| Bài không liên quan của A | Không tự thuộc | Reassess theo retention và DSAR | Không bị H1 chặn rộng |
| Bài B-Y của học viên B | Không | Không ảnh hưởng bởi H1; xử lý theo policy riêng | Tenant/record test |
| OCR vendor copy của A-X | Nếu thực sự có và thuộc scope | PENDING/VENDOR_VERIFIED theo evidence | Task/vendor response và đối soát |
| Backup chứa A-X và các bản khác | Cần đánh giá bản/restore | Controlled according to approved plan | Restore reconciliation không mất hold/rights |

### 21.6. Tình huống release và phát hiện hold chồng

Sau tranh chấp, H1 được release. Nhưng hệ thống phát hiện:

- H2 còn yêu cầu giữ đúng phiên bản A-X-v3.
- Một retention duty khác còn áp dụng cho record loại K.
- Yêu cầu xóa của A vẫn có phần chưa xử lý.
- Vendor OCR vẫn chưa xác minh xử lý bản dẫn xuất.

Hành động đúng:

1. Không xóa A-X-v3 khi H2 còn active.
2. Chỉ gỡ quan hệ H1, giữ history.
3. Kiểm tra các bản v2 không còn bị H2 và nghĩa vụ khác ràng buộc.
4. Đưa v2 vào disposition workflow khi đủ điều kiện.
5. Ghi task vendor và trạng thái pending.
6. Đối soát backup/restore và không hồi sinh H1 từ event cũ.
7. Phản hồi quyền theo kết quả thật và thông tin được phép công bố.

### 21.7. Quyết định go/no-go có phạm vi

Khi F-02 và F-03 vẫn tồn tại (nightly purge và object lifecycle có thể phá chứng cứ), **không được kết luận hệ thống đã bảo toàn đầy đủ**. Cần giới hạn hoặc khắc phục những đường xóa nguy hiểm theo thẩm quyền trước khi ghi ACTIVE_VERIFIED.

Khi F-01 và F-09 vẫn tồn tại (hold rộng và DSAR bị đóng blanket), **không được kết luận yêu cầu xóa đã được xử lý thích hợp** dù bài A-X chưa bị xóa.

Trong quyết định nên có:

- Data assets và hệ thống thuộc phạm vi.
- Hold/authority/version.
- Những đường xóa đã được chặn và test bằng chứng.
- Những dữ liệu ngoài hold đã/đang được xử lý đúng.
- Task vendor, backup, export chưa được kiểm.
- Rủi ro còn lại, owner, điều kiện mở lại hoặc đóng finding.
- Điều kiện review/release và thời điểm đánh giá lại.

**“Giữ nguyên toàn account” không phải một tiêu chí thành công của privacy design**, và **“DELETE API trả thành công” không phải bằng chứng mọi bản đã được xử lý**.

## 22. Giám sát KRI, KCI và KPI của quy trình xóa có hold

### 22.1. Chỉ số phân biệt rủi ro và hiệu lực

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **KRI** | Dấu hiệu giữ sai hoặc xóa sai đang gia tăng? | Attempt hard-delete lên bản có active hold |
| **KCI** | Control ngăn xóa và xử lý phần không liên quan đã đạt? | Coverage test hold vs non-hold |
| **KPI** | Quy trình mất bao lâu và tồn đọng ra sao? | Thời gian từ release tới disposition được xác minh |

### 22.2. Scorecard mẫu

| Chỉ số | Nhóm | Cách đo/nguồn | Cảnh báo về cách hiểu |
| --- | --- | --- | --- |
| **Blocked destructive attempts on active holds** | KRI | Số attempts bị gate chặn theo hold ID/reason code | Blocked attempt không đồng nghĩa chứng cứ đã mất |
| **Actual deletion despite applicable hold** | KRI | Finding có bằng chứng dữ liệu bị phá khi hold đang có hiệu lực | Cần đánh giá severity và nghĩa vụ, không chỉ số lượng |
| **Overbroad frozen records** | KRI | Records bị chặn xóa không liên quan scope trong mẫu được kiểm | Phụ thuộc chất lượng mapping và test |
| **Orphan/stale active holds** | KRI | Holds không còn owner/review đúng điều kiện nội bộ | Không tự kết luận hold hết hiệu lực pháp lý |
| **Vendor tasks unverified** | KRI | Vendor ACK/unknown chưa có evidence theo ngưỡng đã thẩm định | Vendor có thể có khả năng và nghĩa vụ khác nhau |
| **Deletion backlog due to policy errors** | KRI/KPI | Bản due bị hoãn vì registry lỗi, không phải hold thật | Cần tách khỏi số bản đang hold hợp lệ |
| **Hold-aware delete-path coverage** | KCI | Đường destructive quan trọng có guard/test / đường nằm trong scope | Mẫu số gồm SQL, lifecycle, vendor, restore |
| **Hold-scoped precision** | KCI | Records được giữ có authority/scope mapping / records trong mẫu | Mapping không tự chứng minh căn cứ pháp lý |
| **Eligible non-hold deletion tests** | KCI | Đường có positive deletion tests / các đường thuộc scope | Phát hiện freeze quá rộng |
| **Post-release reassessment coverage** | KCI | Records đã release có disposition review / records trong scope | Review không đồng nghĩa deleted |
| **Vendor preservation verification coverage** | KCI | Vendor/assets có method và evidence / vendor/assets liên quan đã phát hiện | Inventory có thể thiếu subprocessor |
| **Restore and replay safety coverage** | KCI | Recovery/event flows có test decision replay / tổng flows thuộc scope | Staging khác production |
| **Time to applied verified hold** | KPI | Khoảng thời gian từ quyết định đến evidence trong scope | Không dùng SLA giả làm căn cứ pháp lý |
| **Time from release to disposition** | KPI | Từ release hợp lệ tới kết quả dữ liệu theo scope | Phụ thuộc nghĩa vụ/rights khác |
| **Repeat race-condition findings** | KRI | Số finding cùng root cause tái diễn sau CAPA | Phải xét đường và phiên bản bị ảnh hưởng |

### 22.3. Tránh KPI tạo hành vi sai

**Tối ưu chỉ số “càng ít bản bị xóa trong lúc hold càng tốt”** có thể dẫn tới giữ cả tenant. **Tối ưu “DSAR đóng càng nhanh càng tốt”** có thể dẫn tới đánh dấu complete khi vendor chỉ ACK.

KPI cần đi cùng hai chiều kiểm soát:

1. **Preservation correctness:** bản trong hold không bị xóa/sửa phá hủy ngoài thẩm quyền.
2. **Deletion correctness:** bản ngoài hold vẫn được xóa khi đủ điều kiện; bản sau release được đánh giá lại.

Mỗi metric cần **định nghĩa mẫu số, data sources, cách lấy mẫu, owner, kỳ đo, ngưỡng hành động và phần ngoài phạm vi**, không dùng tỷ lệ “100% tasks closed” làm kết luận tuân thủ.

### 22.4. Decision record có thể kiểm chứng

~~~~yaml
hold_aware_deletion_review:
  review_ref: REVIEW-DEMO-2026-008
  environment: synthetic_staging
  policy_version: draft-v1
  hold_scope_ref: HOLD-DEMO-M1
  data_categories_tested:
    - assessment_submission
    - grade_change_history
    - object_version
  controls_verified:
    - application_delete_gate
    - scoped_database_delete
    - one_object_lifecycle_rule
  tests_passed:
    - DEL-H-01
    - DEL-H-02
    - DEL-H-28
  pending:
    - vendor_ocr_effective_hold
    - backup_restore_under_latest_policy
    - production_sql_admin_path
  privacy_risks_open:
    - risk_of_unverified_vendor_purge
    - risk_of_overbroad_user_level_freeze
  owner: pending
  release_decision: REVIEW_REQUIRED
  disclaimer: synthetic_example_not_a_real_assurance_report
~~~~

Không phải cứ có danh sách PASS là có thể phát hành, đặc biệt khi còn đường xóa quan trọng chưa được kiểm chứng. Quyết định phải nêu rõ **khi nào được áp phạm vi đã thẩm định, phần nào phải chặn và ai chịu trách nhiệm**.

## 23. Những hiểu lầm thường gặp

**“Có legal hold là không xóa bất cứ dữ liệu nào của người dùng.”**  
Không. Phải phân biệt bản thuộc hold, bản ngoài hold, dữ liệu người khác và các căn cứ giữ riêng.

**“Hễ có tranh chấp thì engineer tự bật hold được.”**  
Không. Cần căn cứ và thẩm quyền theo quy trình được ban hành; triage khẩn cấp cũng phải có giới hạn và người chịu trách nhiệm.

**“Một lần gắn hold=true là đã bảo vệ dữ liệu.”**  
Không. Phải kiểm chứng những đường phá hủy thật tại DB, API, object lifecycle, queue và bên nhận liên quan.

**“Hold được phê duyệt có nghĩa vendor đã nhận.”**  
Không. Approved, sent, acknowledged, applied và verified là những trạng thái khác nhau.

**“Chỉ cần chặn nút Delete trong UI.”**  
Không. API, SQL, batch job và cloud lifecycle có thể tiếp tục xóa.

**“Đã chặn trong API thì script SQL cũng không xóa được.”**  
Không chắc. Cần kiểm soát direct grants và thao tác quản trị.

**“Object Lock cả bucket luôn an toàn hơn.”**  
Có thể gây giữ quá mức, khó release và khó xóa đúng khi nghĩa vụ kết thúc.

**“Không có quyền xóa nghĩa là không ai có thể đọc dữ liệu.”**  
Không. Deletion guard không thay thế authorization và hạn chế dùng dữ liệu.

**“Hold cho phép dùng dữ liệu để huấn luyện AI cho tiện.”**  
Không tự đúng. Mục đích bảo toàn không tạo quyền sử dụng độc lập.

**“Dữ liệu trong cache hoặc search phải được đóng băng như nhau.”**  
Không. Cần xem giá trị chứng cứ thật và khả năng tái tạo, không tự giữ mọi dẫn xuất.

**“Một record chỉ có thể thuộc một hold.”**  
Không. Multiple holds và retention duty khác có thể đồng thời ràng buộc.

**“Release H1 nghĩa là xóa record ngay.”**  
Không. Có thể còn H2, nghĩa vụ lưu hoặc quyết định quyền khác.

**“Release một hold cho user nghĩa là giải phóng hết mọi phiên bản.”**  
Không. Phải xét phạm vi record/version và từng hold.

**“Một request xóa đã nhận là dữ liệu đã bị xóa.”**  
Không. Phải phân biệt request, eligibility, execution, vendor/backup reconciliation và verified outcome.

**“Khi hold active thì không phải xử lý quyền xóa nữa.”**  
Không. Quyền và ngoại lệ cần đánh giá theo từng tập, phần ngoài hold vẫn có thể phải được xử lý.

**“Xóa mềm là đã đáp ứng mọi yêu cầu xóa.”**  
Không tự đúng. Dữ liệu có thể còn nguyên trong storage và tiếp tục truy cập được.

**“Hard delete trong primary DB là xóa mọi nơi.”**  
Không. Còn log, index, backup, queue, vendor và bản xuất.

**“Cryptographic erasure luôn dễ hơn khi có hold.”**  
Không nếu khóa dùng chung cho bản cần giữ và bản cần xóa, hoặc bản plaintext còn tồn tại.

**“Chỉ cần chạy check_hold rồi DELETE là chống được race.”**  
Không. Hold có thể active giữa check và commit; cần cơ chế nhất quán/fencing.

**“Job retry đã được approve hôm qua thì hôm nay không cần check.”**  
Không. Current hold state, rights và policy có thể đã đổi.

**“Event cũ ghi đè state mới cũng không sao vì cùng case.”**  
Sai. Stale release hoặc stale activate có thể gây mất chứng cứ hoặc giữ dư.

**“Nếu hold registry lỗi, gắn legal hold giả lên mọi bản để an toàn.”**  
Không. Tạm dừng phá hủy phải có reason, owner và sự kiện đánh giá lại, không tạo căn cứ pháp lý giả.

**“Backup luôn có thể dùng thay bản chứng cứ ở nguồn.”**  
Không. Backup có thể thiếu provenance, version hoặc khả năng truy xuất phù hợp.

**“Restore bản cũ không ảnh hưởng các lệnh xóa mới.”**  
Có thể hồi sinh dữ liệu đã xóa/hạn chế, hoặc bỏ trạng thái hold mới.

**“Vendor trả 200 nghĩa là chắc chắn đã áp hold.”**  
Không. Đó có thể chỉ là acknowledgement hoặc trạng thái job bất đồng bộ.

**“Đóng ticket matter nghĩa là hold tự hết hiệu lực.”**  
Không nhất thiết. Phải theo điều kiện và thẩm quyền release; đồng thời không giữ treo thiếu review.

**“Tranh chấp liên quan một học viên thì có thể hold toàn lớp.”**  
Không tự đúng. Cần chứng minh tính liên quan và cần thiết.

**“Lưu các bản evidence vô hạn sẽ giúp mọi cuộc điều tra sau này.”**  
Không. Evidence copy cũng cần mục đích, quyền và disposition.

**“Có legal hold là được gửi bản chứng cứ tới mọi nơi.”**  
Không. Chia sẻ/chuyển dữ liệu cần điều kiện, người nhận, mục đích và quyền phù hợp.

**“Nếu không còn hold nào, bắt buộc xóa tất cả ngay.”**  
Không có quy tắc chung: vẫn phải xét retention duty, rights decision và ngoại lệ hợp lệ khác.

**“Tất cả điều kiện nêu trong một luật bảo vệ dữ liệu đều áp dụng toàn cầu.”**  
Không. Phải xác định luật, hợp đồng, chủ thể, hoạt động và thời điểm có hiệu lực.

**“Kết quả staging PASS chứng minh production đã tuân thủ.”**  
Không khi cấu hình lifecycle, quyền SQL, vendor hoặc DR ở production khác sandbox.

## 24. Bài tập thực hành: xây deletion workflow tôn trọng hold

Một LMS giả định có hai tenant: Trường A và Trường B.

1. Learner A tại Trường A gửi yêu cầu xóa account.
2. A đang tranh chấp một bài thi đã bị chỉnh điểm hai lần.
3. Người có thẩm quyền đã ra quyết định H1 chỉ bảo toàn bài thi A-X, rubric và audit chỉnh điểm thuộc thời kỳ liên quan.
4. Một matter M2 khác cũng có hold H2 lên bản A-X-v3.
5. Learner A còn lịch sử marketing, hai bài học khác, support tickets không liên quan.
6. Job xóa hằng đêm có danh sách records due được tính từ hôm trước.
7. Object store có lifecycle expiry, còn PDF A-X-v2 và v3.
8. Một SQL administrator có quyền DELETE trực tiếp.
9. Queue chứa event xóa cũ; DLQ có thể replay tự động.
10. Warehouse giữ bản điểm và log phân tích học viên.
11. OCR vendor có bản PDF và OCR text, mới trả ACK cho một thông báo bảo toàn.
12. Support SaaS giữ ticket tranh chấp cùng screenshot chứa điểm của người khác.
13. Backup có snapshot trước khi H1 active; một số records khác đã được xóa hợp lệ sau snapshot.
14. H1 sắp được release, H2 vẫn active.
15. Một service account cũ còn quyền xuất dữ liệu trong evidence vault.
16. Người quản lý đề xuất đóng yêu cầu xóa với lý do “legal hold” mà không phân loại dữ liệu.

### Câu hỏi

1. Xác định **phạm vi H1** ở mức record/version/time và những hệ thống/custodian cần xét.
2. Nêu **năm loại dữ liệu không tự thuộc H1**, dù cùng account A.
3. Phân biệt **approval, applied, effective verified** trong bản ghi H1.
4. Tạo mô hình **nhiều hold** và nêu vì sao release H1 không xóa được A-X-v3 khi H2 active.
5. Viết ma trận **từng tập dữ liệu trong DSAR** với xóa, giữ có căn cứ, review và pending.
6. Thiết kế final delete gate ở API/DB, bao gồm current version và cách giảm time-of-check/time-of-use race.
7. Giải thích vì sao chỉ chặn UI Delete Account không đủ.
8. Thiết kế control cho **object lifecycle, SQL admin path, event queue và DLQ**.
9. Đề xuất cách xử lý **PDF có thông tin người khác** khi cần bảo toàn bản gốc nhưng không mở rộng quyền xem.
10. Giải thích cách quản trị **warehouse, search, log và cache** mà không giữ tất cả dữ liệu vĩnh viễn.
11. Nêu **bốn negative tests** chống xóa record trong hold, stale event, cross-tenant scope và unauthorized release.
12. Nêu **ba positive tests** xác nhận bản ngoài hold được xóa, reviewer hợp lệ xem đúng bản và H2 vẫn bảo vệ record sau release H1.
13. Đề xuất một **DR restore test** bảo đảm reapply current H1/H2 và không hồi sinh dữ liệu đã xóa hợp lệ.
14. Với vendor OCR chỉ ACK, ghi trạng thái tổng nào và bằng chứng gì còn thiếu?
15. Viết runbook **release H1 → re-evaluate disposition → verify** có owner.
16. Nêu **hai KRI, ba KCI** với mẫu số và giới hạn thu thập bằng chứng.
17. Soạn một decision record ngắn với **scope, policy version, tested paths, unknown, corrective actions, residual risk và người phê duyệt**.
18. Giải thích vì sao kết quả “không mất A-X” và “xóa mọi dữ liệu không liên quan khi đủ điều kiện” phải được kiểm tra cùng nhau.

<details>
<summary>Gợi ý đối chiếu</summary>

- H1 có thể bao gồm bài A-X đúng phiên bản, rubric và audit chỉnh điểm liên quan; không tự mở rộng toàn lớp, mọi bài của A hay cookie marketing.
- H1/H2 độc lập: release H1 không làm record đủ điều kiện xóa nếu H2 vẫn áp dụng.
- DSAR cần phân loại theo category và căn cứ; phản hồi trung thực, không nói “xóa tất cả” khi còn bản có căn cứ giữ.
- Eligibility hôm trước không đủ; final gate phải kiểm trạng thái hiện hành và bảo đảm tính nhất quán với destructive commit.
- Object lifecycle/SQL/queue có thể bypass API; cần resource-level control, quyền và test riêng.
- OCR vendor ACK chưa chứng minh bản được giữ; phải có owner và method xác minh theo hợp đồng/điều kiện.
- Backup restore cần reconcile active holds và deletion/rights decisions phát sinh sau snapshot trước khi phục vụ lại.
- Không nên coi mọi search index và cache là bản chứng cứ cần giữ nếu không có necessity.
- KRI có thể là destructive delete trái hold hoặc orphan holds; KCI có thể là positive deletion coverage, negative hold guard coverage và post-release reassessment.
- Mọi kết luận phải có phạm vi và giới hạn; không tự áp một thời hạn pháp lý hay nghĩa vụ xóa backup phổ quát.

</details>

## 25. Checklist xử lý dữ liệu đang có legal hold

### A. Trước khi áp hold

- [ ] Yêu cầu bảo toàn có nguồn, thẩm quyền và căn cứ được thẩm định; không dùng tên matter để thay approval.
- [ ] Đã xác định đúng mục đích, data subjects/custodians, tenant, bản ghi, version và thời kỳ.
- [ ] Người có dữ liệu khác trong tệp/case đã được xét khi liên quan.
- [ ] Có data map nguồn/bản sao/dẫn xuất và bên nhận trong scope.
- [ ] Có người chịu trách nhiệm triển khai, đối soát, review, release.
- [ ] Đã ghi nơi scope còn mơ hồ hoặc nơi hệ thống không hỗ trợ hold đủ chi tiết.
- [ ] Không tự biến một yêu cầu bảo toàn khẩn cấp đang đánh giá thành legal hold vô hạn.

### B. Trong thời gian hold

- [ ] Deletion job kiểm tra current applicable holds ở điểm destructive commit.
- [ ] UI, API, SQL và object lifecycle có controls phù hợp, không có đường bypass dễ bị bỏ quên.
- [ ] Chống race condition, stale policy cache, duplicate, out-of-order và replay.
- [ ] Nhiều hold trên cùng record được lưu có version và authority độc lập.
- [ ] Bản chứng cứ/phiên bản cần giữ được bảo toàn và có integrity/chain of custody phù hợp.
- [ ] Dữ liệu không thuộc hold vẫn được xem xét xóa theo retention và quyền.
- [ ] Không dùng bản hold cho analytics/AI/marketing chỉ vì dữ liệu còn tồn tại.
- [ ] Quyền xem, xuất, chuyển cho counsel/vendor đúng purpose, case và thẩm quyền.
- [ ] Không ghi full chứng cứ vào log chung để làm evidence.
- [ ] Hệ thống vendor, backup và data derivations liên quan có trạng thái riêng.

### C. Với yêu cầu quyền của cá nhân

- [ ] Xác minh yêu cầu và đánh giá quyền/điều kiện theo quy tắc áp dụng.
- [ ] Phân loại theo từng dataset: delete, hold, other retention, restrict, pending.
- [ ] Không bác toàn bộ DSAR chỉ vì một record đang hold.
- [ ] Khi sửa dữ liệu, không phá phiên bản cần bảo toàn; không dùng bản cũ ngoài mục đích.
- [ ] Khi rút lựa chọn, những xử lý phụ thuộc lựa chọn được đánh giá độc lập.
- [ ] Phản hồi không tuyên bố xóa hoàn toàn nếu chưa đủ bằng chứng hoặc có dữ liệu giữ hợp lệ.
- [ ] Không tiết lộ chi tiết matter/authority vượt những thông tin được phép công bố.

### D. Xử lý bản sao và nhà cung cấp

- [ ] Object versions, exports, search, warehouse, OCR/AI, ticket và log đã được kiểm kê khi liên quan.
- [ ] Cache, queue, DLQ, retry được phân tích theo vị trí và khả năng replay.
- [ ] Backup/DR có cách reapply current holds và current deletion decisions trước reactivation.
- [ ] Chỉ dẫn tới vendor nêu scope, action, trách nhiệm và cơ chế bằng chứng phù hợp.
- [ ] ACK hoặc job success không tự bị đánh dấu verification completed.
- [ ] Copy/chứng cứ chuyển cho bên ngoài có dữ liệu tối thiểu và vòng đời/quyền riêng.
- [ ] Phần không thể xác minh hoặc bản đã tải có owner và giới hạn rõ ràng.

### E. Khi hold thay đổi hoặc release

- [ ] Review/release có trigger và người quyết định được ủy quyền.
- [ ] Không áp event cũ để tái tạo hold hoặc release sai current version.
- [ ] Gỡ đúng hold và đúng scope; hold chồng và retention duty khác không bị bỏ qua.
- [ ] Mỗi record được re-evaluate về deletion eligibility và quyền.
- [ ] Data đủ điều kiện xóa đi qua final gate và kiểm tra kết quả từng nguồn.
- [ ] Bản còn giữ theo căn cứ khác có purpose, quyền và mốc review riêng.
- [ ] Evidence vault, các bản export và audit của hold cũng có disposition phù hợp.
- [ ] Khi phát hiện mismatch, mở finding, có owner và hành động khắc phục/phòng ngừa.

### F. Kiểm thử, giám sát và quyết định

- [ ] Fixture dùng dữ liệu giả tồn tại ở nguồn; có baseline cho xóa hợp lệ.
- [ ] Có negative tests cho hold scope, actor, tenant và destructive actions.
- [ ] Có positive tests xác nhận bản không thuộc hold vẫn xóa được.
- [ ] Có test race, stale event, release overlap, vendor ACK và restore.
- [ ] Kết quả ghi môi trường, phiên bản, đường kiểm, dữ liệu trong scope, giới hạn.
- [ ] KRI/KCI/KPI có mẫu số, nguồn, ngưỡng và owner, không chỉ tỷ lệ ticket closed.
- [ ] Quyết định GO/NO-GO/REVIEW REQUIRED nêu rõ phần đã chứng minh và phần chưa biết.
- [ ] Không tuyên bố “đã giữ mọi bản” hoặc “đã xóa mọi bản” ngoài bằng chứng có phạm vi.

## 26. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Legal hold / preservation hold** | Biện pháp bảo toàn dữ liệu theo căn cứ, thẩm quyền và phạm vi |
| **Deletion exception** | Trường hợp có căn cứ không xóa một tập dữ liệu theo điều kiện áp dụng |
| **Retention schedule** | Quy tắc thời gian/điều kiện lưu dữ liệu được thẩm định |
| **Destructive action** | Thao tác phá hủy nội dung/version như hard delete hoặc overwrite |
| **Soft delete** | Ẩn hoặc gắn trạng thái, dữ liệu có thể vẫn còn |
| **Hard delete** | Loại bỏ dữ liệu khỏi một nguồn theo phương thức xác định |
| **Disposal / sanitization** | Xử lý/hủy dữ liệu hoặc phương tiện theo kỹ thuật phù hợp |
| **Cryptographic erasure** | Xử lý khả năng giải mã bằng quản trị khóa với điều kiện cụ thể |
| **WORM/Object Lock** | Cơ chế lưu bất biến/hạn chế sửa xóa theo cấu hình |
| **Matter** | Vụ việc/nghĩa vụ làm cơ sở xác định dữ liệu cần bảo toàn |
| **Authority reference** | Tham chiếu quyết định có thẩm quyền, không thay bản thân căn cứ |
| **Custodian** | Người/đơn vị đang quản lý nguồn dữ liệu hoặc chứng cứ |
| **Scope** | Các bản ghi, phiên bản, thời kỳ, subject/tenant và hoạt động xác định |
| **Multiple holds** | Một record nằm trong nhiều phạm vi bảo toàn độc lập |
| **Active applicable hold** | Hold có hiệu lực và thực sự match bản dữ liệu được xét |
| **Final deletion gate** | Kiểm điều kiện hiện hành trước thao tác phá hủy |
| **TOCTOU / race** | Sai lệch giữa thời điểm kiểm và thời điểm thực thi |
| **Fencing/version token** | Cơ chế ngăn tác vụ với state/phiên bản cũ ghi đè quyết định mới |
| **Idempotency** | Xử lý lặp không tạo tác dụng ngoài dự kiến |
| **Stale event** | Thông điệp/decision cũ đến muộn |
| **DLQ** | Dead Letter Queue, nơi lưu event xử lý lỗi có thể được replay |
| **Data lineage** | Nguồn, bản sao, dẫn xuất và đường chuyển dữ liệu |
| **Evidence integrity** | Khả năng kiểm tra bản chứng cứ không bị thay đổi ngoài kiểm soát |
| **Chain of custody** | Hồ sơ quá trình thu thập, lưu, truy cập, chuyển giao và disposition |
| **DSAR** | Yêu cầu thực hiện quyền của chủ thể dữ liệu theo luật áp dụng |
| **Restriction of processing** | Giới hạn cách sử dụng dữ liệu trong điều kiện được thẩm định |
| **Disposition** | Quyết định giữ, xóa, hạn chế hoặc xử lý tiếp theo căn cứ hiện hành |
| **Release** | Gỡ một ràng buộc hold có thẩm quyền; không tự là lệnh xóa |
| **Data resurrection** | Dữ liệu đã xóa/hạn chế sống lại từ backup, cache, replay hoặc bản cũ |
| **Reconciliation** | Đối soát chính sách, trạng thái tại nguồn và kết quả thực tế |
| **Vendor acknowledgement** | Bên nhận xác nhận yêu cầu, chưa chứng minh đã áp dụng |
| **Verified in scope** | Kết quả có bằng chứng trong phạm vi kiểm tra đã mô tả |
| **KRI/KCI/KPI** | Chỉ số rủi ro / hiệu lực kiểm soát / hiệu quả vận hành |
| **Residual risk** | Rủi ro còn lại sau các biện pháp được xác minh |

**Ghi nhớ:** Xử lý dữ liệu đang bị legal hold không có nghĩa **dừng mọi hoạt động xóa**. Quy trình cần **ngăn xóa hoặc sửa phá hủy đúng dữ liệu phải bảo toàn**, đồng thời **tiếp tục xóa dữ liệu không liên quan khi đủ điều kiện, hạn chế việc dùng bản đang giữ và không kéo dài hold ngoài căn cứ**. Mọi thay đổi về hold phải có thẩm quyền, phiên bản, kiểm tra tại điểm commit, đối soát bản sao/vendor và đánh giá lại disposition sau release.

### Tài liệu tham khảo định hướng

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — khi được áp dụng, tham khảo nguyên tắc giới hạn lưu trữ (Điều 5), quyền xóa và các ngoại lệ (Điều 17) và hạn chế xử lý (Điều 18).
- [European Data Protection Board](https://www.edpb.europa.eu/) — hướng dẫn theo khung GDPR và quyền của chủ thể dữ liệu trong phạm vi liên quan.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư, xử lý vòng đời và trách nhiệm giải trình.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nhóm kiểm soát quản lý quyền, lưu và bảo vệ dữ liệu.
- [NIST SP 800-88 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — tham khảo việc vệ sinh/hủy phương tiện và quản lý kết quả xử lý; cần đối chiếu phiên bản/khả năng áp dụng của hệ thống.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — quyền theo tài nguyên, hành động và ngữ cảnh.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — giảm dữ liệu nhạy cảm trong log và bảo vệ bằng chứng.

> **Lưu ý áp dụng:** Đây là tài liệu đào tạo về quyền riêng tư, quy trình xóa/hủy và kiến trúc bảo toàn chứng cứ, **không phải tư vấn pháp lý, quyết định legal hold có hiệu lực hoặc kết luận một hệ thống thật đã giữ/xóa đúng**. Căn cứ phát sinh nghĩa vụ bảo toàn, quyền xóa, các ngoại lệ, thời điểm hiệu lực, phương pháp hủy, việc xử lý backup, chuyển dữ liệu, thời hạn và quyền của từng bên phụ thuộc **luật, hợp đồng, lệnh hợp lệ, loại dữ liệu và sự kiện thực tế tại thời điểm áp dụng**. Một cờ hold, YAML policy, API response hay test PASS trong sandbox **không chứng minh mọi dữ liệu phải bảo toàn đã an toàn hoặc mọi bản ngoài hold đã được xóa hoàn toàn**.
