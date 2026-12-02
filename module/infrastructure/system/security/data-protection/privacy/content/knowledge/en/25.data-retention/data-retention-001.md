# Storage limitation là gì

> **Chương:** Lưu trữ và thời hạn  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa việc thu thập, minh bạch, thực hiện quyền, Privacy by Design, quản lý chia sẻ, thời hạn lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Hiểu nguyên tắc **giới hạn lưu trữ** (*storage limitation*) và biến nguyên tắc ấy thành quyết định có căn cứ về **cái gì được giữ, vì sao, trong bao lâu, ở dạng nào, ở đâu, do ai kiểm soát và khi hết nhu cầu phải làm gì**. Không đồng nhất retention với việc đặt một TTL cho database hoặc bấm nút “Xóa”.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **storage limitation** và giải thích cách nguyên tắc này bảo vệ cá nhân khỏi việc lưu dữ liệu định danh quá lâu, dù lúc thu thập dữ liệu có thể có mục đích hợp lệ.
2. Phân biệt **storage limitation**, **purpose limitation**, **data minimization**, **security**, **accuracy** và **quyền xóa dữ liệu**, nhận biết chúng bổ trợ nhau nhưng không thay thế nhau.
3. Hiểu rằng **thời hạn cần thiết** được xác định theo mục đích, nghĩa vụ và ngữ cảnh, chứ không chỉ theo chi phí lưu trữ hoặc khả năng kỹ thuật.
4. Thiết kế **retention schedule** có dữ liệu, mục đích, sự kiện bắt đầu tính hạn, điều kiện kết thúc, ngoại lệ, hành động, người chịu trách nhiệm và bằng chứng.
5. Phân biệt **xóa, làm ẩn danh, giả danh hóa, lưu trữ hạn chế, ngừng xử lý, ẩn trên giao diện và backup**, không tuyên bố các trạng thái này tương đương.
6. Xử lý sự kiện như người dùng đóng tài khoản, khóa học kết thúc, consent bị rút, hợp đồng hết hạn, yêu cầu quyền dữ liệu và nghĩa vụ lưu hồ sơ theo quy định.
7. Áp dụng chính sách vào **database, object storage, logs, telemetry, queue, cache, search index, warehouse, file export, vendor và backup**.
8. Thiết kế thực thi **TTL/job xóa, lifecycle policy, legal hold có phê duyệt, kiểm soát restore, tombstone và idempotency**.
9. Chọn và ghi bằng chứng thực thi với **mức khẳng định phù hợp**: đã lên lịch, đã xóa ở nguồn, đã đối soát bản sao, còn ngoại lệ nào.
10. Xây dựng test, KPI và tình huống thực hành cho một dịch vụ SaaS học trực tuyến.

## 1. Tình huống mở đầu: dữ liệu đã hết mục đích nhưng vẫn được giữ

Nền tảng học trực tuyến giả định **LearningHub** cung cấp khóa học ngắn hạn. Một học viên hoàn thành khóa học, ngừng sử dụng dịch vụ và đề nghị đóng tài khoản. Nhóm Product ẩn tài khoản khỏi giao diện. Họ cho rằng dữ liệu đã được xử lý xong vì người dùng không đăng nhập được nữa.

Tuy nhiên:

- Bảng `learner_profile` vẫn giữ email, số điện thoại và một số thuộc tính không còn cần thiết.
- Bảng `lesson_events` giữ từng lần xem bài trong nhiều năm mà chưa có mục đích/chu kỳ review rõ.
- Warehouse giữ bản sao raw events để “phân tích về sau”.
- Search index còn tên và lịch sử khóa học.
- File báo cáo CSV vẫn nằm trong bucket dùng cho export.
- Crash logs có token hoặc đường dẫn chứa thông tin cá nhân.
- Vendor analytics giữ pseudonymous installation ID và dữ liệu dẫn xuất.
- Backup lưu snapshot theo một chu kỳ khác với DB chính.

Khả năng **đăng nhập đã bị vô hiệu** không chứng minh dữ liệu cá nhân đã được xóa hoặc đã thôi được giữ ở dạng có thể nhận diện. Ngược lại, cũng không thể kết luận mọi dữ liệu phải bị xóa lập tức: có thể tồn tại nghĩa vụ lưu hồ sơ cụ thể, tranh chấp hợp lệ hoặc nhu cầu xử lý tiếp theo có căn cứ khác.

> **Câu hỏi nền tảng:** Với mỗi loại dữ liệu, **mục đích hợp lệ còn tồn tại không, dữ liệu định danh còn cần thiết cho mục đích đó không, và có biện pháp ít xâm phạm hơn việc giữ nguyên hồ sơ không?**

Storage limitation là nguyên tắc bắt buộc ta trả lời câu hỏi này **suốt vòng đời**, không chỉ lúc người dùng nhấn nút “Xóa tài khoản”.

## 2. Định nghĩa: Storage limitation là gì?

**Storage limitation** (*nguyên tắc giới hạn lưu trữ*) yêu cầu dữ liệu cá nhân không được giữ **ở dạng có thể nhận diện cá nhân lâu hơn mức cần thiết cho những mục đích mà dữ liệu được xử lý**, theo quy định áp dụng.

Trong phạm vi **GDPR, Điều 5(1)(e)**, nguyên tắc này được diễn đạt bằng ý tưởng: dữ liệu cá nhân được lưu ở dạng cho phép nhận diện chủ thể dữ liệu **không lâu hơn cần thiết cho mục đích xử lý**. GDPR cũng quy định điều kiện cho một số trường hợp giữ lâu hơn, chẳng hạn khi xử lý chỉ cho mục đích lưu trữ vì lợi ích công, nghiên cứu khoa học/lịch sử hoặc thống kê, theo **Điều 89(1)** và có biện pháp bảo vệ phù hợp.

### 2.1. Năm thành phần của nguyên tắc

| Thành phần | Câu hỏi cốt lõi |
| --- | --- |
| **Dữ liệu cá nhân** | Đối tượng là trường/bản ghi/feature/log nào? Nó có thể nhận diện hoặc liên kết tới một người không? |
| **Mục đích** | Dữ liệu được giữ để hoàn thành mục đích xử lý đã xác định nào? |
| **Tính cần thiết** | Để đáp ứng mục đích ấy, có cần giữ nguyên dữ liệu định danh và mức chi tiết hiện tại không? |
| **Thời gian** | Khi nào nhu cầu bắt đầu, chấm dứt hoặc phải được đánh giá lại? |
| **Hành động sau hạn** | Xóa, thực sự làm ẩn danh, hạn chế xử lý hoặc giữ theo căn cứ/ngoại lệ được xác định thế nào? |

**Không có một thời hạn chung áp dụng cho mọi loại dữ liệu.** “Lưu 30 ngày”, “7 năm” hay “vô thời hạn” chỉ có thể được khẳng định trong ngữ cảnh cụ thể khi có mục đích, nghĩa vụ và nguồn quyết định rõ.

### 2.2. Những điều storage limitation **không** có nghĩa

- Không có nghĩa mọi dữ liệu cá nhân phải bị xóa ngay sau khi thu thập.
- Không cho phép giữ mãi chỉ vì dữ liệu “có thể hữu ích trong tương lai”.
- Không đồng nghĩa dữ liệu phải nằm trong một quốc gia nhất định.
- Không chứng minh đạt nguyên tắc chỉ bằng mã hóa hoặc khóa truy cập.
- Không tự biến dữ liệu thành vô danh khi thay email bằng mã ngẫu nhiên.
- Không đồng nghĩa một yêu cầu xóa là có thể xóa tức thời mọi backup và bản sao ngoài hệ thống.
- Không phải chỉ là vấn đề dung lượng ổ đĩa: **đó là quyết định về quyền riêng tư, mục đích và thời gian**.

## 3. Vì sao giữ quá lâu làm tăng rủi ro?

Thời gian tồn tại của dữ liệu tăng có thể làm tăng **số cơ hội dữ liệu bị sử dụng ngoài mục đích, bị kết hợp, bị lộ hoặc trở nên không còn chính xác**.

### 3.1. Tác động đối với cá nhân

- Hồ sơ hành vi kéo dài cho phép suy luận chi tiết về thói quen và sở thích.
- Dữ liệu cũ có thể không phản ánh hiện trạng nhưng vẫn ảnh hưởng quyết định.
- Một bản sao bị quên trong backup/export có thể tiếp tục làm lộ thông tin sau khi người dùng tưởng tài khoản đã đóng.
- Dữ liệu nhạy cảm, dữ liệu trẻ em hoặc thông tin liên hệ cũ có thể bị lạm dụng khi người có quyền truy cập thay đổi.
- Tập dữ liệu dài hạn có thể tạo khả năng liên kết danh tính cao hơn từng event độc lập.
- Việc thực hiện quyền cá nhân phức tạp hơn khi dữ liệu đã lan sang nhiều dịch vụ và vendor.

### 3.2. Tác động đối với tổ chức

- Tăng phạm vi sự cố và chi phí điều tra khi bị xâm nhập.
- Khó lập data map, đối soát yêu cầu xóa và chứng minh tuân thủ.
- Tăng chi phí lưu, sao lưu, phục hồi và quản trị.
- Dễ tái sử dụng dữ liệu ngoài mục đích mà không có review.
- Có thể vi phạm retention đã cam kết trong hợp đồng hoặc chính sách.
- Gây rủi ro khi restore snapshot làm sống lại dữ liệu hoặc quyền đã thay đổi.

**Kết luận:** Xóa hoặc giảm dữ liệu đúng thời điểm có thể là biện pháp privacy và security mạnh hơn việc chỉ tăng mã hóa/phân quyền cho dữ liệu không còn cần thiết.

## 4. Phân biệt storage limitation với những nguyên tắc gần nó

| Nguyên tắc | Câu hỏi khác biệt | Quan hệ với retention |
| --- | --- | --- |
| **Purpose limitation** | Dữ liệu được dùng cho mục đích gì, có được dùng lại không? | Khi mục đích chấm dứt, nhu cầu lưu cần xem lại. |
| **Data minimization** | Có cần thu và giữ đúng mức dữ liệu/độ chi tiết đó không? | Có thể giữ aggregate thay raw event khi đủ mục đích. |
| **Storage limitation** | Còn cần giữ dạng có thể nhận diện bao lâu? | Thiết kế trigger, thời hạn và end-of-life action. |
| **Accuracy** | Dữ liệu có còn đúng/cần cập nhật không? | Dữ liệu cũ có thể gây hiểu sai; thời gian giữ ảnh hưởng rủi ro. |
| **Integrity & confidentiality** | Dữ liệu được bảo vệ khỏi truy cập/sửa trái phép thế nào? | Dữ liệu giữ lâu vẫn cần bảo mật, nhưng bảo mật không hợp thức hóa giữ vô hạn. |
| **Transparency** | Cá nhân được thông tin thế nào về thời hạn/tiêu chí lưu? | Retention schedule phải hỗ trợ notice có thể hiểu. |
| **Accountability** | Có chứng minh được chính sách và thực thi không? | Cần owner, evidence, monitor, exception review. |
| **Right to erasure** | Trong điều kiện nào cá nhân có quyền yêu cầu xóa? | Có thể kích hoạt xử lý trước retention thông thường; có ngoại lệ khi luật áp dụng. |

### 4.1. Data minimization theo thời gian

Tối thiểu hóa không chỉ là giữ ít cột. Có thể giảm:

- **Thời gian:** ngừng giữ raw event sau khi không còn cần.
- **Độ chi tiết:** từ timestamp từng giây sang tổng hợp theo ngày.
- **Khả năng liên kết:** bỏ identifier không cần.
- **Số bản sao:** không tạo bản raw ở mỗi service.
- **Quyền sử dụng:** chuyển hồ sơ từ vùng vận hành sang kho hạn chế khi có căn cứ.

### 4.2. Giới hạn lưu không thay đánh giá căn cứ thu thập

Một tổ chức thu dữ liệu trái mục đích rồi xóa sau một ngày không tự khiến việc thu hợp lệ. **Mục đích, điều kiện xử lý, tối thiểu hóa và giới hạn lưu** đều phải đáp ứng theo phạm vi luật áp dụng.

## 5. Retention period không phải một con số gắn cho toàn bộ hệ thống

**Retention period** là khoảng thời gian dữ liệu được giữ theo mục đích/chính sách xác định. Nhưng nhiều hoạt động có **sự kiện bắt đầu và kết thúc khác nhau**.

### 5.1. Ví dụ các loại thời hạn

| Loại dữ liệu | Mục đích giả định | Mốc bắt đầu cần xác định | Mốc kết thúc cần xác định |
| --- | --- | --- | --- |
| Tài khoản đang hoạt động | Xác thực, duy trì học tập | Khi tạo tài khoản | Đóng tài khoản hoặc thay điều kiện theo policy |
| Tiến độ khóa học | Học tiếp, cấp chứng chỉ, báo cáo hợp lệ | Enrollment, completion hoặc event liên quan | Theo mục đích học vụ, hợp đồng và nghĩa vụ thực tế |
| Token xác thực | Duy trì session | Phát hành token | Hết hạn/thu hồi và quy trình cleanup |
| Raw click events | Phân tích theo mục đích được duyệt | Thời điểm event được thu | Khi raw detail không còn cần |
| Report aggregate | Đo xu hướng sử dụng | Tạo bản tổng hợp | Khi nhu cầu báo cáo/điều kiện chấm dứt |
| Hóa đơn/hồ sơ giao dịch | Thực hiện nghĩa vụ giao dịch, tài chính | Phát sinh giao dịch hoặc mốc luật xác định | Theo nghĩa vụ lưu liên quan, không sao chép số năm tùy ý |
| Support ticket | Giải quyết yêu cầu/đối soát | Tạo hoặc đóng ticket, tùy policy | Khi hết nhu cầu và nghĩa vụ bảo lưu được đánh giá |
| Security audit | Phát hiện/điều tra, bảo vệ hệ thống | Tạo sự kiện | Theo threat model, nghĩa vụ và policy |
| Backup | Khả năng phục hồi | Tạo snapshot | Theo vòng đời backup và điều kiện restore |
| File export | Cung cấp báo cáo/đáp ứng quyền | Artifact được tạo hoặc giao | Theo nhu cầu giao file, quyền và lưu trữ phù hợp |

**Bảng không đặt thời hạn pháp lý.** Thời điểm và thời hạn cụ thể cần được chủ hoạt động xử lý và bộ phận có thẩm quyền phê duyệt.

### 5.2. Một bản ghi có thể phục vụ nhiều mục đích

Một email của người học có thể dùng cho đăng nhập, thông báo lớp và một mục đích marketing tùy chọn. Khi mục đích marketing kết thúc, **không mặc định xóa email dùng cho đăng nhập** nếu còn điều kiện xử lý hợp lệ; nhưng phải ngừng các bản sao/luồng marketing thuộc mục đích đã chấm dứt.

### 5.3. Không dùng “đợi đến khi khách hàng yêu cầu” làm policy duy nhất

Lưu vô hạn trừ khi có yêu cầu xóa thường không thể thay một **thời hạn được xác định và xem xét từ trước**. Người dùng có thể không biết dữ liệu đã lan tới các bản sao nào.

## 6. Xác định mức “cần thiết” của thời hạn giữ

Một retention schedule tốt không bắt đầu bằng “các doanh nghiệp khác giữ bao lâu?” mà bằng phân tích **mục đích và bằng chứng**.

### 6.1. Câu hỏi cần trả lời

1. Dữ liệu phục vụ **mục đích nào** đang có căn cứ/điều kiện xử lý?
2. Mục đích đó còn hoạt động khi người dùng không còn sử dụng dịch vụ không?
3. Có **nghĩa vụ cụ thể theo luật/hợp đồng** yêu cầu giữ một loại hồ sơ không?
4. Phải giữ **dữ liệu định danh nguyên vẹn**, hay số liệu tổng hợp đã đủ?
5. Cần giữ ở dạng **truy cập thường xuyên** hay chỉ bảo lưu hạn chế?
6. Khoảng thời gian có bị tăng vô hạn do người dùng tạo thêm hoạt động mới không?
7. Dữ liệu có được dùng để lập hồ sơ/suy luận tác động cao không?
8. Có dữ liệu trẻ em hoặc nhóm nhạy cảm đòi xem xét kỹ hơn không?
9. Khi mục đích chấm dứt, cần **xóa, thực sự ẩn danh, lưu hạn chế hay xét ngoại lệ**?
10. Biện pháp nào kiểm tra được quyết định đã được thực hiện?

### 6.2. Chứng minh vì sao cần từng nhóm dữ liệu

**Không rõ:** “Giữ tất cả log để hỗ trợ debug và phát triển sản phẩm”.

**Rõ hơn:** “Giữ error category và latency distribution trong khoảng thời gian được phê duyệt để phát hiện regression theo bản phát hành; không cần full URL, token hoặc lịch sử click từng học viên trong báo cáo cuối”.

Với dữ liệu chi tiết để điều tra security, cần nêu **loại sự cố, khả năng phát hiện, mức định danh thực sự cần và giới hạn truy cập**, không dùng nhãn “security” cho mọi log.

### 6.3. Đánh giá lại khi mục đích thay đổi

Một báo cáo cũ được dùng cho mục đích marketing mới có thể đòi đánh giá việc sử dụng lại dữ liệu, điều kiện xử lý và retention mới. **Không kéo dài thời hạn âm thầm chỉ vì có sản phẩm mới**.

## 7. Retention schedule: văn bản quyết định có thể thi hành

**Retention schedule** là danh mục quyết định về thời gian và cách xử lý dữ liệu theo loại, mục đích, hệ thống và nghĩa vụ. Nó cần là **nguồn điều hành** cho kỹ thuật, Privacy, Data Owner và Operations.

### 7.1. Trường thông tin cần có

| Trường | Tác dụng |
| --- | --- |
| `processing_activity_id` | Gắn với hoạt động và hồ sơ mục đích. |
| `dataset/data_category` | Xác định trường/bản ghi và mức nhạy cảm. |
| `subject_group` | Người học, trẻ em, nhân viên, khách hàng… |
| `purpose_id` | Mục đích giữ dữ liệu. |
| `lawful_condition_ref` | Quyết định điều kiện/căn cứ xử lý khi áp dụng. |
| `retention_trigger` | Khi nào bắt đầu tính, ví dụ event, đóng case. |
| `duration_or_criteria` | Thời hạn hoặc tiêu chí xác định. |
| `end_action` | Xóa, ẩn danh thực sự, hạn chế lưu hoặc quyết định khác. |
| `exceptions/legal_hold` | Điều kiện giữ lâu hơn, cấp phê duyệt và review. |
| `system_locations` | DB, index, broker, warehouse, vendor, backups. |
| `owner` | Người chịu trách nhiệm về chính sách. |
| `executor` | Service/job thực hiện. |
| `verification_evidence` | Kết quả test, reconciliation, audit. |
| `review_on_change` | Trigger đánh giá lại. |

### 7.2. Ví dụ schedule minh họa

| Dữ liệu | Mục đích | Trigger minh họa | Hành động cuối | Điểm cần quyết định |
| --- | --- | --- | --- | --- |
| Raw interaction events | Phân tích tính năng được duyệt | Khi event được thu | Xóa raw hoặc tạo aggregate phù hợp | Hạn raw được phê duyệt; xử lý identifiers còn liên kết được |
| Progress đang học | Duy trì trải nghiệm học | Theo trạng thái enrollment/account | Đánh giá khi khóa học/tài khoản kết thúc | Chứng chỉ, nghĩa vụ học vụ và hợp đồng |
| Support attachments | Giải quyết ticket | Đóng ticket hoặc mốc policy khác | Xóa attachment khi không còn cần | Có case/dispute hoặc ngoại lệ hợp lệ không |
| Security login events | Bảo vệ và điều tra | Khi event phát sinh | Xóa khi hết mục đích | Threat model và nghĩa vụ liên quan |
| Export artifact | Giao báo cáo cho người nhận | Tạo hoặc giao file | Hết hạn link và xử lý bản file trong quyền kiểm soát | Bên nhận có cần giữ tiếp theo mục đích/luật không |
| Backup snapshots | Phục hồi dữ liệu | Lúc tạo backup | Xóa theo backup lifecycle | Restore/tombstone và ngoại lệ được duyệt |

Bảng tránh đưa các con số tùy tiện. Trong production, **“đang xem xét” không được coi là thời hạn đã được duyệt**.

### 7.3. Không ấn định chung cho mọi tenant nếu nghĩa vụ khác nhau

SaaS phục vụ nhiều khách hàng/địa bàn có thể cần lịch lưu tương ứng **loại dữ liệu, vai trò pháp lý, hợp đồng và quy định áp dụng**. Chỉ được dùng policy chung khi đã xác minh nó đáp ứng mọi phạm vi cần thiết; nếu không phải tách rule.

## 8. Mốc bắt đầu và cách tính hạn lưu

Sai thời điểm bắt đầu có thể khiến dữ liệu bị xóa sớm hoặc giữ quá hạn.

### 8.1. Các kiểu trigger

- **Creation-based:** tính từ khi bản ghi được tạo.
- **Event-based:** tính từ khi sự kiện xảy ra, ví dụ lần truy cập bảo mật.
- **Closure-based:** tính từ khi ticket đóng hoặc hợp đồng kết thúc.
- **Completion-based:** tính từ khi khóa học hoàn thành hoặc chứng chỉ được phát hành.
- **Account-lifecycle:** theo hoạt động tài khoản/đóng tài khoản.
- **Supersession-based:** khi một giá trị được thay bằng giá trị mới.
- **Review-based:** cần review định kỳ khi không thể ấn định đơn giản.
- **Legal decision-based:** theo một mốc được quy định/đánh giá riêng.

### 8.2. Ví dụ timeline

~~~text
T0  Học viên bắt đầu khóa học
T1  Hoàn thành và nhận chứng chỉ
T2  Đóng tài khoản
T3  Kết thúc một nghĩa vụ lưu hồ sơ cụ thể (nếu có)
T4  Retention job xác minh không còn căn cứ giữ tiếp
T5  Dữ liệu thuộc phạm vi được xóa/ẩn danh hoặc chuyển xử lý hạn chế
T6  Downstream và backup được đối soát theo policy
~~~

Không có quy tắc phổ quát rằng T2 luôn bắt đầu mọi đồng hồ retention. Một loại hồ sơ có thể tính từ T1 hoặc T3; một bản sao analytics có thể không cần tồn tại tới T2.

### 8.3. Tránh reset thời hạn vô hạn

Nếu mỗi login đều tự làm mới thời hạn lưu mọi event lịch sử, dữ liệu có thể tồn mãi khi tài khoản còn hoạt động. Cần quy tắc cụ thể: **bản ghi nào được gia hạn khi nào, vì sao, và việc gia hạn có thật sự cần thiết không**.

### 8.4. Định nghĩa thời gian kỹ thuật

Trong hệ thống phân tán, nên dùng timestamp chuẩn có timezone/UTC theo quy ước, ghi rõ ngày/giờ hiệu lực và cách xử lý daylight saving, late events. Cần phân biệt `occurred_at`, `ingested_at` và `last_updated_at`; không tự dùng timestamp ingest để kéo dài retention khi event đến muộn.

## 9. Những trạng thái dữ liệu không được nhầm lẫn

| Trạng thái hoặc hành động | Ý nghĩa | Có còn dữ liệu có thể nhận diện? |
| --- | --- | --- |
| **Hide/UI removal** | Không hiển thị nữa | Thường vẫn còn trong hệ thống. |
| **Deactivate/close account** | Dừng sử dụng tài khoản | Có thể vẫn còn hồ sơ, backup và logs. |
| **Archive** | Chuyển sang lưu trữ khác | Có thể vẫn còn nguyên dữ liệu cá nhân. |
| **Restrict processing** | Giới hạn hoạt động được phép | Dữ liệu thường vẫn được giữ theo scope. |
| **Pseudonymize** | Thay/ẩn định danh trực tiếp, giữ khả năng liên kết theo điều kiện | Thường vẫn có thể là dữ liệu cá nhân. |
| **Encrypt** | Chỉ đọc được khi có khả năng giải mã phù hợp | Dữ liệu vẫn có thể là dữ liệu cá nhân. |
| **Aggregate** | Gộp thống kê | Có thể vẫn nhận diện lại nếu nhóm nhỏ hoặc có linkage. |
| **Anonymize effectively** | Giảm khả năng nhận diện lại tới mức phù hợp với chuẩn/đánh giá áp dụng | Phải có đánh giá thực tế; không chỉ đổi tên trường. |
| **Logical delete/soft delete** | Đánh dấu không còn active | Dữ liệu vẫn tồn tại ở nguồn; cần kiểm soát retention. |
| **Physical/secure delete** | Xử lý loại bỏ dữ liệu khỏi tài nguyên được quản trị theo phương pháp xác định | Chỉ chứng minh trong phạm vi tài nguyên/backup/bản sao được kiểm tra. |

### 9.1. Soft delete chỉ là trạng thái trung gian khi chưa có nghĩa vụ lưu rõ

Một trường `deleted_at` có thể hữu ích để dừng sử dụng và lên lịch xóa, nhưng nếu không có bước purge, hệ thống có thể giữ data mãi. **Không ghi “đã xóa hoàn toàn” chỉ vì `deleted_at` có giá trị.**

### 9.2. Lưu trữ hạn chế không tự làm retention hợp lệ

Chuyển dữ liệu sang `archive_database` với quyền rất hẹp có thể là biện pháp bảo vệ khi có căn cứ giữ tiếp, **không phải cách tránh nguyên tắc storage limitation**. Vẫn cần mục đích, thời hạn, review và end action.

### 9.3. Ẩn danh cần xét khả năng liên kết

Giữ cùng installation ID qua nhiều năm và bỏ email không tự tạo ẩn danh; khóa học hiếm và timestamp chi tiết có thể cho phép nhận diện lại. Một phương án anonymization có thể cần kiểm tra nhóm nhỏ, dữ liệu phụ trợ và tính không thể đảo ngược trong bối cảnh thực tế.

## 10. Ngoại lệ và lý do giữ lâu hơn: không được tự đặt

Có trường hợp cần lưu dữ liệu vượt thời gian phục vụ tính năng hằng ngày, ví dụ **nghĩa vụ lưu theo luật, tranh chấp/yêu cầu pháp lý hợp lệ, hoạt động nghiên cứu/lưu trữ/thống kê theo điều kiện được quy định**, hoặc một mục đích khác có căn cứ riêng.

### 10.1. Phân biệt ngoại lệ theo nguồn quyết định

| Nhu cầu | Câu hỏi phải làm rõ |
| --- | --- |
| **Nghĩa vụ luật định** | Văn bản nào, loại hồ sơ nào, phạm vi, mốc bắt đầu và thời hạn theo quy định nào? |
| **Tranh chấp hoặc legal hold** | Vụ việc nào, thẩm quyền nào, dữ liệu nào cần bảo lưu, khi nào xem lại? |
| **An ninh/điều tra** | Mối đe dọa/nhiệm vụ nào, dữ liệu chi tiết nào cần và thời hạn có căn cứ? |
| **Nghiên cứu/thống kê** | Điều kiện xử lý nào, có thể ẩn danh/giảm dữ liệu không, biện pháp bảo vệ? |
| **Hợp đồng và cung cấp dịch vụ** | Nghĩa vụ còn hiệu lực nào, dữ liệu có cần định danh không? |
| **Audit/accountability** | Cần giữ bằng chứng quyết định nào, có thể giữ metadata thay payload không? |

### 10.2. GDPR không cho phép “research” làm nhãn lưu vô hạn

GDPR Điều 5(1)(e) có quy định về việc lưu lâu hơn trong những mục đích nhất định **theo điều kiện và biện pháp bảo vệ phù hợp**, liên hệ Điều 89(1). Không nên kết luận chỉ vì thêm một dashboard “research” là mọi dữ liệu được giữ mãi.

### 10.3. Không nhầm retention vì hợp đồng với mọi nghĩa vụ luật

Khách hàng có thể yêu cầu một chính sách giữ dữ liệu riêng; tổ chức cần đánh giá nó phù hợp luật, mục đích và vai trò các bên. Điều khoản “khách hàng muốn lưu vô hạn” không tự hợp pháp hóa mọi hoạt động và không làm mất quyền của cá nhân khi áp dụng.

### 10.4. Legal hold phải có vòng đời

Một `legal_hold=true` do ai cũng bật được và không bao giờ được xem lại có thể trở thành kênh giữ vô hạn. Cần có **case reference, scope, người có thẩm quyền, mốc review, điều kiện hủy và audit**.

## 11. Quyền xóa dữ liệu và storage limitation liên quan nhưng không đồng nhất

Storage limitation là nguyên tắc **chủ động và liên tục**. Quyền xóa là cơ chế cá nhân có thể yêu cầu xử lý theo luật trong những điều kiện nhất định.

### 11.1. Ba tình huống cần phân biệt

**Tình huống A — Hết retention tự động:** không có ai yêu cầu xóa nhưng dữ liệu đã vượt nhu cầu và hạn được duyệt. Hệ thống phải thực hiện end-of-life action.

**Tình huống B — Người dùng yêu cầu xóa:** cần xác minh, xác định quyền, phạm vi, bản sao và những ngoại lệ theo luật. Kết quả có thể khác với kỳ hạn mặc định.

**Tình huống C — Rút lại consent cho mục đích analytics:** cần dừng xử lý theo consent bị rút trong phạm vi áp dụng; dữ liệu đã xử lý trước đó và những hoạt động có căn cứ độc lập phải được đánh giá riêng. **Không tự suy phải xóa mọi dữ liệu tài khoản**.

### 11.2. Self-service “Delete Account” không nhất thiết là DSAR hoàn chỉnh

Một nút xóa tài khoản có thể vô hiệu đăng nhập và khởi động workflow dọn dữ liệu nghiệp vụ. Nếu người dùng thực hiện quyền theo luật, có thể cần thêm xác minh, quyết định phạm vi, phản hồi và bằng chứng. **Không tuyên bố đáp ứng mọi quyền chỉ từ trạng thái UI**.

### 11.3. Dữ liệu của người khác

Một ticket hỗ trợ hoặc bài học nhóm có thể chứa dữ liệu của nhiều người. Khi xử lý yêu cầu một cá nhân, phải tránh xóa hoặc tiết lộ trái quyền dữ liệu của người khác; cần thiết kế scope theo bản ghi/đối tượng và luật áp dụng.

## 12. Kiến trúc vòng đời retention: nhiều nơi, nhiều trách nhiệm

~~~mermaid
flowchart LR
    UI["Web / Mobile / Admin"] --> API["Application API"]
    API --> PRIMARY[("Primary DB")]
    API --> OBJ[("Object Storage / Exports")]
    API --> LOG["Operational / Security Logs"]
    API --> BROKER["Queue / Event Broker"]
    PRIMARY --> REP[("Replica / Search Index")]
    PRIMARY --> BAK[("Backups / Snapshots")]
    BROKER --> WH[("Warehouse / Feature Store")]
    BROKER --> VEN["Approved Vendor"]
    POL["Retention Schedule<br/>Purpose + Criteria"] --> ORCH["Retention Orchestrator"]
    LEG["Legal Hold / Exception Registry"] --> ORCH
    ORCH --> PRIMARY
    ORCH --> OBJ
    ORCH --> LOG
    ORCH --> BROKER
    ORCH --> REP
    ORCH --> WH
    ORCH --> VEN
    ORCH --> BAK
    ORCH --> AUD[("Minimal Evidence + Reconciliation")]
    AUD --> REV["Review / Incident / Rights Workflow"]
~~~

Sơ đồ cho thấy không có một thao tác `DELETE FROM users` nào tự bao phủ mọi bản sao. Mỗi hệ thống cần **cơ chế retention/end action, người vận hành, kiểm soát quyền và cách xác minh**.

### 12.1. Không phải mọi nơi có thể xóa bằng cùng API

- Database: xóa hoặc cập nhật dữ liệu theo policy và ràng buộc.
- Object storage: lifecycle/expiry và versioned object cleanup.
- Queue/DLQ: TTL, xử lý replay, message expiration.
- Warehouse: scheduled purge, partition retention, data derived.
- Logs: TTL/index lifecycle và loại dữ liệu không cần từ nguồn.
- Search index: delete/update propagation.
- Vendor: instruction có scope và đối soát outcome.
- Backup: retention của snapshot và bảo vệ trạng thái sau restore.

### 12.2. Không để evidence trở thành bản sao đầy đủ

Để chứng minh đã dọn dữ liệu, thường cần **dataset, policy, số lượng/target reference, thời gian, outcome, exception**, không phải sao chép lại toàn bộ PII vào audit.

## 13. Retention policy-as-code: ví dụ không có số hạn tùy tiện

Một retention policy có thể được biểu diễn bằng cấu hình có version và được phê duyệt trước khi thi hành.

~~~yaml
retention_policy:
  policy_id: learner_event_retention
  version: "2026.11"
  processing_activity_id: optional_product_analytics
  purpose_id: feature_usage_measurement

  data:
    sources:
      - client_analytics_collector
      - event_broker
      - analytics_warehouse
    classification: PERSONAL_DATA_WHILE_LINKABLE
    permitted_fields:
      - event_category
      - occurred_at
      - approved_subject_reference

  clock:
    trigger: event_occurred_at
    timezone: UTC
    duration_ref: APPROVED_DURATION_REQUIRED
    late_event_policy_ref: APPROVED_LATE_EVENT_RULE_REQUIRED

  end_of_life:
    raw_events: DELETE_AFTER_APPROVED_PERIOD
    derived_aggregates: SEPARATE_ASSESSMENT_REQUIRED
    linkable_identifiers: REMOVE_WHEN_NOT_NEEDED
    legal_hold_check: REQUIRED
    vendor_instruction: REQUIRED_IF_VENDOR_RECEIVED_DATA

  execution:
    job_owner: analytics_data_platform
    deny_unreviewed_extension: true
    idempotent_task: true
    failed_delete_retry: true
    tombstone_or_deny_reingestion: REQUIRED
    reconciliation: REQUIRED

  governance:
    approved_by_ref: APPROVED_OWNER_REQUIRED
    applicable_legal_review_ref: REVIEW_REQUIRED
    review_on:
      - new_purpose
      - new_vendor
      - new_identifier
      - new_data_source
      - retention_extension
      - legal_requirement_change

  evidence:
    record_policy_version: true
    record_per_target_outcome: true
    avoid_full_personal_payload: true
~~~

Các giá trị `APPROVED_*` và `REQUIRED` là **điểm cần quyết định**, không phải policy hoàn tất. Không triển khai tự động một policy chưa có thời hạn và thẩm quyền được xác minh.

### 13.1. Tách thời hạn nguồn và đầu ra dẫn xuất

Raw clickstream có thể không cần giữ như metric tổng hợp. Nhưng nếu aggregate vẫn dựa trên nhóm rất nhỏ hoặc có ID liên kết, nó có thể vẫn là dữ liệu cá nhân và cần policy riêng.

### 13.2. Tránh “policy tự động mở rộng”

Mỗi schema mới hoặc mục đích mới không được thừa hưởng vô điều kiện thời hạn dài nhất của hệ thống. **Giữ ít nhất theo mục đích cần**, thay vì mặc định chọn thời hạn dài nhất để tiện dùng lại.

## 14. Thi hành retention trong database

Một cách triển khai kỹ thuật là lưu **thời điểm hết hạn đã được tính theo policy** trong dữ liệu hoặc tính từ các mốc đáng tin cậy; job thực hiện xóa khi đủ điều kiện.

### 14.1. Ví dụ SQL minh họa

~~~sql
CREATE TABLE optional_analytics_event (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL,
    subject_ref uuid,
    occurred_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    purpose_id text NOT NULL,
    retention_policy_version text NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);

CREATE INDEX optional_event_expiry_idx
    ON optional_analytics_event (expires_at);

-- Chỉ là truy vấn ứng viên; chưa xét legal hold,
-- các mục đích độc lập hoặc quyền của task thực thi.
SELECT tenant_id, event_id
FROM optional_analytics_event
WHERE expires_at <= now()
ORDER BY expires_at
LIMIT 500;
~~~

**Không chạy DELETE hàng loạt chỉ dựa trên snippet này trong production.** Cần kiểm tra rule, tenant, ngoại lệ có thẩm quyền, tính nhất quán, tác động khóa và cách xử lý downstream.

### 14.2. Mã giả job thực thi

~~~text
function processRetentionBatch(now):
    candidates = findExpiredRecords(limit = approvedBatchSize)

    for record in candidates:
        policy = loadVersionedPolicy(record.retentionPolicyVersion)

        if policy is missing or expiredDecisionIsAmbiguous(record, policy):
            quarantineForReview(record.reference)
            continue

        if hasApprovedLegalHold(record.reference, now):
            markRestrictedAndScheduleHoldReview(record.reference)
            continue

        if otherApprovedPurposeStillRequiresThisData(record.reference):
            applyPurposeSpecificRestrictionOrDecomposition(record)
            continue

        result = executeApprovedEndOfLifeAction(record, policy)

        persistMinimalOutcome(
            record.reference,
            policy.version,
            result,
            timestamp = now
        )

        publishIdempotentDownstreamTaskIfNeeded(record, result)
~~~

Đây là mã giả để **minh họa các quyết định**, không phải thuật toán đầy đủ. Việc kiểm tra nhiều mục đích cần mô hình dữ liệu và policy đã thiết kế trước; không chỉ lấy một flag `still_needed=true` từ caller.

### 14.3. Partition và TTL

Partition theo thời gian hoặc TTL của database có thể giúp dọn nhanh, nhưng cần đánh giá:

- Có dữ liệu thuộc legal hold hoặc mục đích hợp lệ khác trong cùng partition không?
- Timestamp nào tính thời hạn?
- Có index/search/warehouse/backup bên ngoài không?
- Khi drop partition, có cơ chế phục hồi, audit và xử lý dữ liệu dẫn xuất không?
- TTL engine có độ trễ hoặc ngữ nghĩa eventual deletion ra sao?

**TTL là công cụ thực thi, không phải quyết định retention.**

## 15. Object storage, file export và tài liệu đính kèm

Một khóa học có thể có file bài nộp, hình ảnh, chứng chỉ, báo cáo CSV, PDF và tài liệu xác minh. Chúng không nằm trong bảng dữ liệu thông thường nhưng vẫn thuộc vòng đời retention.

### 15.1. Những câu hỏi cho mỗi object

- File được tạo vì mục đích gì?
- Nó có chứa thông tin cá nhân của ai?
- Được lưu ở bucket, prefix, version nào?
- Quyền tải và chia sẻ hiện hành là gì?
- Có object versioning, cross-region replication, object lock không?
- Có lifecycle rule xóa bản gốc và **các version cũ** không?
- Có file tạm/preview/thumbnail ở service khác không?
- Có link hoặc email attachment đã được gửi ra ngoài không?
- Có chứng cứ end action phù hợp với khả năng kiểm soát không?

### 15.2. Link hết hạn khác file bị xóa

Một signed URL hết hạn có thể chặn tải mới từ đường đó nhưng **object vẫn tồn tại** cho tới khi lifecycle/cleanup xử lý. Ngược lại, xóa object khỏi hệ thống không tự xóa những bản copy đã tải.

### 15.3. Không giấu raw data trong file đã “tổng hợp”

Một XLSX có thể chứa sheet ẩn hoặc pivot cache với dữ liệu cá nhân. Một PDF bị che hình có thể còn text gốc. Cần **kiểm tra cấu trúc file** trước khi giữ/chia sẻ, không chỉ dựa trên giao diện.

## 16. Logs, telemetry và những bản sao khó thấy

Một chính sách giữ dữ liệu chính có thể hoạt động đúng nhưng log còn giữ PII không cần thiết.

### 16.1. Các nguồn thường gặp

| Nguồn | Dữ liệu cá nhân có thể xuất hiện | Biện pháp |
| --- | --- | --- |
| Gateway/access logs | IP, user-agent, path, identifiers | Route template, giảm metadata, TTL phù hợp |
| App error logs | Token, email, query string, body | Sanitization trước khi log, schema allowlist |
| Audit logs | Actor ref, resource ref, action | Ghi mức cần để giải trình, quyền và retention riêng |
| Analytics SDK | Installation ID, sự kiện UI, device metadata | Tách purpose, thu tối thiểu, buffer lifecycle |
| Crash monitoring | Stack, breadcrumbs, nội dung form | Tắt autocapture không cần, scrub tại nguồn |
| Security tooling | Access events, risk signals | Threat model, role hạn, thời gian lưu có căn cứ |
| Queue/DLQ | Message payload, retry, failed events | Không nhét full hồ sơ, TTL, quyền replay |
| Notebook/debug | Dataframe, cell output, cache | Dữ liệu giả, môi trường có quản trị, cleanup |
| CI/CD artifacts | Test reports/logs có data production do sai cấu hình | Không dùng raw personal data khi không cần |

### 16.2. “Xóa log để giảm rủi ro” cũng cần xem nghĩa vụ

Có log cần phục vụ điều tra an ninh, đáp ứng nghĩa vụ hoặc audit. Không nên xóa tùy tiện khi có quy trình bảo lưu hợp lệ. Cần **mục đích và thời hạn theo nhóm log**, không giữ tất cả log dài nhất hoặc xóa tất cả theo một nút.

### 16.3. Không cần log toàn bộ payload để chứng minh đã xóa

Một audit deletion thường chỉ cần **policy version, target reference được bảo vệ, action, outcome, thời điểm và ngoại lệ**. Log chứa lại toàn bộ bản ghi vừa xóa sẽ đi ngược tối thiểu hóa.

## 17. Queue, cache, search index và event replay

Trong hệ thống phân tán, dữ liệu có thể sống lâu hơn dự kiến ở một số đường phụ.

### 17.1. Ví dụ sự kiện đến trễ

~~~text
Ngày 1: Event E được tạo ở thiết bị khi offline
Ngày 4: Người dùng thay đổi lựa chọn analytics
Ngày 6: Thiết bị gửi lại E khi có mạng
Ngày 7: Event được đưa vào queue và retry
Ngày 9: Consumer cuối cùng xử lý E
~~~

Khi tính hạn retention, cần biết thời gian tính từ **event xảy ra**, từ **ngày hệ thống nhận** hay mốc khác đã được duyệt. Một cách tính không được giải thích có thể làm dữ liệu được giữ dài hơn vì offline/retry.

### 17.2. Hệ thống thường có đường phụ

- Cache application chứa profile đã xóa.
- Search index còn tên/email do lag đồng bộ.
- Queue retry phát lại sự kiện cũ.
- Dead-letter queue giữ raw message vô hạn.
- Materialized view chưa refresh.
- CDN hoặc preview cache giữ file cũ.
- Feature store giữ dữ liệu suy luận.
- Consumer tạo bản sao mới từ event replay.

### 17.3. Tombstone và ngăn hồi sinh

Một sự kiện xóa hoặc **tombstone** có thể giúp downstream biết bản ghi không nên được tái tạo từ event cũ. Nhưng tombstone bản thân có thể là dữ liệu có liên kết; cần giữ tối thiểu, có mục đích, retention và giới hạn truy cập.

### 17.4. Eventual consistency và bằng chứng

Một xóa ở primary có thể lan sang index/warehouse sau một khoảng thời gian. Cần xác định **SLO nội bộ hoặc cam kết hợp đồng phù hợp**, xử lý failures, retries và trạng thái per destination; không đánh dấu “mọi đích đã xóa” từ một kết quả primary.

## 18. Backup, disaster recovery và bài toán khôi phục

Backup phục vụ mục đích **khả năng phục hồi**. Nó không nên trở thành nơi giữ vô hạn dữ liệu đã hết mục đích.

### 18.1. Backup thường có tính chất khác dữ liệu hoạt động

- Snapshot có thể bất biến trong chu kỳ nhất định.
- Xóa từng bản ghi trong snapshot không phải lúc nào cũng khả thi theo công nghệ.
- Backup có thể tồn tại ở region khác hoặc qua vendor.
- Khôi phục backup cũ có thể đưa dữ liệu và trạng thái quyền đã xóa trở lại.
- Backup dùng cho phục hồi không nên được truy cập tùy ý làm dataset analytics.

### 18.2. Thiết kế vòng đời backup

| Vấn đề | Câu hỏi cần trả lời |
| --- | --- |
| Thời hạn backup | Backup giữ bao lâu theo mục đích DR và nghĩa vụ áp dụng? |
| Vị trí | Ở quốc gia/region nào, có bản sao thêm không? |
| Quyền | Ai được khôi phục, giải mã và đọc dữ liệu? |
| Khả năng xóa | Có thể xóa từng bản ghi hay chỉ hết hạn cả snapshot? |
| Ngăn tái xử lý | Restore có replay trạng thái xóa/withdrawal mới hơn không? |
| Ngoại lệ | Có legal hold hợp lệ nào ảnh hưởng snapshot không? |
| Kiểm chứng | Backup lifecycle, restore drill, logs và kết quả đối soát nào? |

### 18.3. Restore phải đi kèm quyền hiện hành

~~~mermaid
sequenceDiagram
    participant O as Operations
    participant B as Backup Store
    participant R as Restored Environment
    participant P as Retention / Rights Ledger
    participant G as Policy Gate
    O->>B: Chọn snapshot theo runbook
    B-->>R: Khôi phục dữ liệu vào vùng hạn chế
    R->>G: Yêu cầu mở lại phục vụ
    G->>P: Đối soát deletion, withdrawal, hold, policy mới
    P-->>G: Trạng thái mới hơn và task cần replay
    G->>R: Áp quyền/hạn/xóa theo policy trước khi phục vụ
    R-->>O: Kết quả reconciliation
    O->>G: Review và xác nhận mở dịch vụ
~~~

Sơ đồ là kiến trúc minh họa. Tính khả thi phụ thuộc sản phẩm và công nghệ. **Không được tạo một “delete ledger” lưu đầy đủ dữ liệu cá nhân vô hạn** chỉ để kiểm soát restore; ledger cũng cần data minimization và policy riêng.

### 18.4. Backup exception không miễn mọi nghĩa vụ

Có thể tồn tại giới hạn kỹ thuật và ngoại lệ pháp lý đối với việc xóa tức thời từng bản sao; tổ chức vẫn phải **giới hạn sử dụng, quyền, thời gian và bảo đảm không hồi sinh trái chính sách**. Không nói “backup nên chúng tôi giữ mãi”.

## 19. Bên xử lý và nhà xử lý phụ: retention không dừng ở biên công ty

Khi dữ liệu đi tới vendor, retention cần được quản trị ở cả bên nhận và các nhà xử lý phụ có liên quan.

### 19.1. Những điều cần có trong thỏa thuận và chỉ dẫn

- Hoạt động, mục đích và nhóm dữ liệu vendor được nhận.
- Loại dữ liệu **raw, derived, logs, caches và backup**.
- Thời hạn hoặc tiêu chí giữ, nếu cần theo từng nhóm.
- Chỉ dẫn dừng sử dụng và xóa/trả khi hết hợp đồng.
- Cơ chế thực hiện quyền theo phạm vi.
- Nghĩa vụ/điều kiện đối với subprocessors và thay đổi bên nhận.
- Cách xử lý khi luật yêu cầu giữ một nhóm hồ sơ.
- API hoặc quy trình nhận task, xác minh và báo outcome.
- Bằng chứng, quyền audit/review phù hợp.
- Trách nhiệm khi vendor không thực hiện hoặc phản hồi thiếu.

### 19.2. Một phản hồi 202 không phải đã xóa

| Trạng thái | Ý nghĩa có thể chứng minh |
| --- | --- |
| `REQUESTED` | Tổ chức đã tạo yêu cầu. |
| `DISPATCHED` | Đã gửi tới kênh vendor. |
| `RECEIVED` | Kênh xác nhận nhận. |
| `ACCEPTED` | Vendor chấp nhận đưa vào xử lý. |
| `APPLIED_AT_PRIMARY` | Đã thực hiện trên nguồn chính theo chứng cứ. |
| `APPLIED_AT_DOWNSTREAM` | Có kết quả ở những đích liên quan. |
| `EXCEPTION_RECORDED` | Có ngoại lệ/giữ lại được đánh giá. |
| `VERIFIED_IN_SCOPE` | Đối soát hoàn tất trong phạm vi và phương pháp đã nêu. |

**HTTP 202 Accepted** chỉ là tín hiệu giao tiếp theo ngữ nghĩa API; không tự chứng minh dữ liệu đã được xóa ở mọi nơi.

### 19.3. Exit và chấm dứt dịch vụ

Chấm dứt hợp đồng có thể kích hoạt **trả dữ liệu, dừng xử lý, xóa bản sao, thu hồi API keys và kiểm tra backup** theo thỏa thuận/luật. Không đồng nhất việc tắt tích hợp với dữ liệu đã biến mất khỏi vendor.

## 20. Legal hold và trường hợp nhiều căn cứ giữ đồng thời

Một bản ghi có thể phục vụ cả mục đích vận hành và một nghĩa vụ giữ đặc thù. Chẳng hạn hồ sơ giao dịch chứa email của người học còn phải lưu theo yêu cầu luật liên quan dù người dùng đã đóng tài khoản.

### 20.1. Tách bản ghi hoặc trường theo mục đích

Nếu chỉ một phần giao dịch cần giữ, không mặc định giữ toàn bộ profile, lịch sử click và hỗ trợ cùng thời hạn dài. Có thể:

- Tách hồ sơ giao dịch khỏi hồ sơ học tập.
- Giữ những trường cần chứng minh nghĩa vụ.
- Giới hạn quyền vào vùng lưu riêng.
- Ngừng dùng dữ liệu ấy cho marketing/analytics ngoài mục đích.
- Đặt thời hạn/điều kiện review riêng.
- Có end action khi nghĩa vụ kết thúc.

### 20.2. Mẫu legal hold tối thiểu

~~~yaml
hold_id: HOLD-EXAMPLE-013
case_reference: approved-case-ref
authority_reference: authorized-reviewer-ref
data_scope:
  tenant_ref: school-a
  record_categories:
    - approved_transaction_evidence
    - relevant_support_correspondence
  subject_scope_ref: restricted-subject-ref
reason_category: APPROVED_LEGAL_OR_DISPUTE_BASIS_REQUIRED
created_at: "2026-11-30T04:00:00Z"
review_trigger: ON_CASE_STATUS_CHANGE_OR_APPROVED_INTERVAL
permitted_actions:
  - preserve_for_defined_case
  - restricted_access_for_authorized_review
prohibited_actions:
  - marketing_reuse
  - unrelated_product_analytics
release_conditions_ref: APPROVED_RELEASE_RULE_REQUIRED
evidence_access: restricted
~~~

Đây là mẫu học tập, **không phải hồ sơ bảo lưu có hiệu lực**. Phải có thẩm quyền, điều kiện pháp lý và phạm vi được quyết định, không cho phép ai cũng tạo hold.

### 20.3. Legal hold cần được review và gỡ bỏ

Khi tranh chấp kết thúc, một hold không nên mặc định tồn tại mãi. Workflow cần phân biệt **`ACTIVE`, `UNDER_REVIEW`, `RELEASED`**; khi release thì đánh giá lại retention còn áp dụng.

## 21. Dữ liệu ẩn danh, giả danh và báo cáo tổng hợp

Một tổ chức có thể muốn giữ tri thức thống kê lâu hơn dữ liệu cá nhân chi tiết. Điều đó cần phương pháp rõ ràng.

### 21.1. Ba lớp dữ liệu

**Dữ liệu có định danh trực tiếp:** email, số điện thoại, tài khoản, tên hoặc tài liệu định danh.

**Dữ liệu giả danh/pseudonymous:** thay ID trực tiếp bằng mã nhưng có thể nối lại hoặc nhận diện thông qua tổ hợp khác. Vẫn cần đánh giá như dữ liệu cá nhân trong những trường hợp liên quan.

**Dữ liệu đã ẩn danh một cách hiệu quả trong ngữ cảnh áp dụng:** không còn khả năng nhận diện bằng các phương tiện hợp lý được xem trong đánh giá. Điều này không chỉ là xóa cột email.

### 21.2. Tình huống nhận diện lại

Report “tỷ lệ hoàn thành theo lớp” có một lớp chỉ một học viên. Dù không có email, một người biết lớp có thể suy ra kết quả của người ấy. Cần **ngưỡng nhóm phù hợp, hạn filter, xem truy vấn chênh lệch và giảm thông tin**.

### 21.3. Ẩn danh không phải hậu kiểm giấy tờ

Nếu tổ chức tuyên bố dữ liệu đã ẩn danh, nên có **phương pháp, giả định, đánh giá khả năng liên kết, test và review khi bối cảnh thay đổi**. Một mã hash ổn định gắn hàng nghìn sự kiện không tự đủ.

### 21.4. Giữ thống kê thay sự kiện raw

Có thể tính số lượt hoàn thành theo tuần tại nguồn, loại event chi tiết sau khi không còn cần, và chỉ giữ báo cáo tổng hợp theo mục đích đã đánh giá. Đây là một lựa chọn giảm dữ liệu có giá trị, miễn là **đầu ra không vô tình tiết lộ cá nhân**.

## 22. Privacy by Design: giữ ít ngay từ kiến trúc

Storage limitation dễ thực hiện nhất khi hệ thống **không tạo những bản sao không cần thiết ngay từ đầu**.

### 22.1. Những lựa chọn sớm trong thiết kế

- Không bật SDK analytics không cần cho chức năng.
- Không ghi full request/response body vào log.
- Tách dữ liệu theo purpose thay vì một bảng “user profile” vô hạn.
- Dùng event schema allowlist và độ chi tiết tối thiểu.
- Giới hạn destinations và consumer trên broker.
- Dùng báo cáo tổng hợp thay xuất raw data.
- Thiết kế object storage có TTL và owner từ lúc tạo.
- Đặt field `expires_at` hoặc metadata retention theo nguồn policy nếu hữu ích.
- Gắn owner và data lineage trước khi tích hợp vendor.
- Có cơ chế xóa/đối soát trước khi go-live, không bổ sung sau khi đã có hàng triệu bản ghi.

### 22.2. Không tạo “data lake để nghiên cứu tương lai” không giới hạn

Khả năng một bộ phận có thể cần dữ liệu thô về sau không tự là mục đích đủ cụ thể hoặc thời hạn hợp lý. Nên xây **quy trình phê duyệt use case mới** và đánh giá lại dữ liệu cần, không giữ mọi thứ chỉ vì rẻ.

### 22.3. Privacy by Default

Với dữ liệu tùy chọn, lựa chọn mặc định và điều kiện xử lý cần được thiết kế phù hợp. Khi mục đích không cần lưu chi tiết ở server, có thể xử lý cục bộ, rút gọn hoặc không thu. Nhưng **không vì dữ liệu xử lý cục bộ mà tự mặc định hoạt động không chịu nghĩa vụ bảo vệ dữ liệu**.

## 23. Quy trình thực thi retention và đối soát trong hệ thống phân tán

Một retention orchestrator có thể lập task đến nhiều đích, nhưng cần trạng thái và quyền phù hợp.

~~~mermaid
sequenceDiagram
    participant POL as Retention Policy
    participant ORC as Orchestrator
    participant DB as Database
    participant IDX as Search / Warehouse
    participant VEN as Vendor
    participant BK as Backup Policy
    participant AUD as Evidence & Reconciliation
    POL->>ORC: Due records + scope + policy version
    ORC->>ORC: Check legal hold and other valid purpose
    alt Allowed to apply end-of-life action
        ORC->>DB: Delete / minimize by approved rule
        DB-->>ORC: Applied at primary
        ORC->>IDX: Propagate scoped action
        IDX-->>ORC: Applied / exception
        ORC->>VEN: Authorized instruction
        VEN-->>ORC: Accepted then applied outcome
        ORC->>BK: Check snapshot lifecycle / restore safeguards
        BK-->>ORC: Policy outcome / exception
        ORC->>AUD: Per-target evidence + open gaps
    else Valid retention hold or unresolved basis
        ORC->>AUD: Restrict and record exception/review
    end
    AUD-->>POL: Review and reconcile without raw payload
~~~

### 23.1. Status per destination

Một đối tượng có thể có:

~~~json
{
  "retention_task_id": "RET-EXAMPLE-104",
  "policy_version": "2026.11",
  "subject_scope_ref": "restricted-ref-104",
  "purpose_id": "optional_product_analytics",
  "status": "PARTIALLY_APPLIED",
  "targets": [
    {"system": "primary_events", "outcome": "APPLIED"},
    {"system": "search_index", "outcome": "APPLIED"},
    {"system": "analytics_vendor", "outcome": "ACCEPTED_PENDING"},
    {"system": "backup_lifecycle", "outcome": "POLICY_APPLIES_PENDING_EXPIRY"}
  ],
  "raw_personal_payload_logged": false
}
~~~

Đây là ví dụ giả. `PARTIALLY_APPLIED` phải khiến workflow tiếp tục theo policy, không được tự báo thành công toàn bộ.

### 23.2. Idempotency và retry

Một task xóa có thể bị retry; cần tránh tạo duplicate work không kiểm soát hoặc hồi sinh dữ liệu. Có thể dùng `task_id` theo scope và version, nhưng không để task của tenant A được truy cập bằng ID của tenant B.

### 23.3. Đường xử lý lỗi

Nếu vendor tạm thời không phản hồi hoặc job xóa bị lỗi, cần:

- Trạng thái `FAILED_RETRYABLE` hoặc `NEEDS_REVIEW` rõ.
- Retry theo policy, không retry vô hạn mà không giám sát.
- Escalate khi quá mức chấp nhận.
- Lưu evidence về phần đã hoàn tất và phần còn mở.
- Không tự thay bằng “xóa trên UI” để đóng task.

## 24. Ranh giới giữ dữ liệu theo pháp nhân và quốc gia

Dữ liệu có thể được lưu/xử lý ở nhiều khu vực. Retention là một nghĩa vụ xuyên các bản sao và bên nhận trong phạm vi áp dụng.

### 24.1. Thời hạn theo hợp đồng có thể khác theo tenant

Một khách hàng tổ chức có thể có yêu cầu lưu hồ sơ học tập cụ thể, nhưng vẫn phải đánh giá **mục đích, điều kiện luật, nhóm dữ liệu và vai trò**. Không được để yêu cầu một tenant làm tăng thời hạn giữ của mọi tenant khác.

### 24.2. Region không tự thay retention

Database ở Singapore có TTL đúng không chứng minh data warehouse ở region khác, vendor logs hay backup có cùng TTL. Cần data map và kiểm tra từng destination.

### 24.3. Chuyển dữ liệu ra nước ngoài không được giải quyết bằng xóa sớm

Điều kiện chuyển dữ liệu xuyên biên giới là một lớp đánh giá riêng theo luật áp dụng. **Giữ dữ liệu ít ngày hơn** có thể giảm rủi ro nhưng không tự đáp ứng các nghĩa vụ chuyển, chia sẻ, hợp đồng hoặc thông báo.

### 24.4. Khi nhiều luật cùng áp dụng

Legal/Privacy cần xác định nhóm dữ liệu, vai trò, phạm vi luật, nghĩa vụ giữ tối thiểu/tối đa hoặc ngoại lệ cụ thể, và cơ chế xử lý khi chúng khác nhau. Đội kỹ thuật không nên tự chọn “thời hạn dài nhất cho an toàn” vì có thể vi phạm giới hạn lưu ở mục đích khác.

## 25. Retention và sự kiện thay đổi của người dùng

### 25.1. Đóng tài khoản

Cần xác định:

- Dữ liệu cần cho **vô hiệu truy cập**.
- Dữ liệu tiến độ/chứng chỉ có thể phải xử lý theo hợp đồng/quyền/ngoại lệ.
- Marketing profile/analytics nào không còn điều kiện xử lý.
- Bản sao ở support tools, index, warehouse, vendor.
- Export đã giao cho người nhận và giới hạn thu hồi.
- Nhu cầu giữ bằng chứng tối thiểu khi giải quyết yêu cầu.

Không coi một cờ `account_status=CLOSED` là bằng chứng dữ liệu đã hết retention.

### 25.2. Thay đổi consent

Nếu người dùng rút consent cho analytics tùy chọn, phải xác định việc dừng thu/xử lý, buffer/queue đã tồn tại, dữ liệu cũ, vendor và retention theo pháp luật. Không tự trộn với dữ liệu xử lý trên căn cứ độc lập.

### 25.3. Người dùng thay email hoặc thông tin tài khoản

Email cũ có thể cần được xóa khỏi các bản sao không còn cần, nhưng một số audit/giao dịch có thể có quy tắc riêng. Cần tránh giữ mọi giá trị lịch sử chỉ vì bảng có cột `previous_email`.

### 25.4. Người dùng chuyển trường/tenant

Trong SaaS nhiều tổ chức, quyền kiểm soát và retention có thể thay đổi khi học viên chuyển trường. Không để dữ liệu của tenant cũ tự động được sao chép sang tenant mới khi chưa có quyền/điều kiện phù hợp, và không trộn nghĩa vụ giữ hai bên.

## 26. Audit, KPI và bằng chứng retention

Một tuyên bố “policy có TTL” chưa chứng minh hệ thống đang xóa đúng dữ liệu. Cần đo lường hiệu lực kỹ thuật và rủi ro tồn đọng.

### 26.1. Audit event mẫu

~~~json
{
  "retention_action_id": "RET-ACTION-EXAMPLE-209",
  "processing_activity_id": "optional_product_analytics",
  "dataset_ref": "analytics_raw_events",
  "tenant_scope_ref": "school-a",
  "policy_version": "2026.11",
  "action": "DELETE_EXPIRED_RECORDS",
  "trigger": "APPROVED_RETENTION_REACHED",
  "job_started_at": "2026-11-30T02:00:00Z",
  "job_finished_at": "2026-11-30T02:00:30Z",
  "candidate_count": 250,
  "applied_count": 246,
  "held_count": 2,
  "failed_count": 2,
  "outcome": "PARTIAL",
  "evidence_ref": "restricted-reconciliation-ref",
  "full_personal_payload_logged": false
}
~~~

Bản ghi giả định trên **không được gắn nhãn ALL_DONE**, vì còn hai lỗi và hai trường hợp hold. `held_count` cũng cần dẫn tới review hợp lệ, không mặc định đó là giữ vô hạn.

### 26.2. Chỉ số vận hành gợi ý

| Chỉ số | Ý nghĩa | Cần tránh |
| --- | --- | --- |
| **Tỷ lệ dataset có policy/owner** | Độ phủ governance | Đếm policy trống là đã hoàn thành |
| **Số bản ghi quá hạn chưa xử lý** | Retention backlog | Giấu ngoại lệ hoặc tính sai trigger |
| **Thời gian quá hạn đến khi hoàn tất** | Độ trễ thực thi | Đồng nhất với nghĩa vụ luật phổ quát |
| **Tỷ lệ downstream đã đối soát** | Độ phủ bản sao | Chỉ kiểm primary DB |
| **Tỷ lệ task vendor còn Pending** | Rủi ro chưa xác nhận | Coi Accepted là Applied |
| **Số legal hold quá hạn review** | Ngăn bảo lưu vô hạn | Tự gỡ hold khi chưa có thẩm quyền |
| **Số bảng/log không rõ retention** | Khoảng trống cần xử lý | Điền đại một thời hạn |
| **Số restore drill qua kiểm tra xóa** | Khả năng không hồi sinh dữ liệu | Chỉ thử restore mà bỏ reconciliation |

### 26.3. Không dùng metric làm bằng chứng pháp lý toàn diện

Tỷ lệ “99% jobs successful” có thể che một dataset nhạy cảm còn giữ vô hạn. Đánh giá theo **mức tác động, mục đích, data category và phần còn mở**, không chỉ tổng phần trăm.

## 27. RACI: ai quyết định và ai thực thi thời hạn?

| Đầu ra | A gợi ý | R gợi ý | Tham vấn |
| --- | --- | --- | --- |
| Mục đích/nhu cầu giữ | Processing Owner | Product + Data Owner | Privacy, Legal |
| Phân tích nghĩa vụ luật và ngoại lệ | Legal/Privacy Owner | Legal + Privacy | Processing Owner |
| Phê duyệt retention schedule | Data/Processing Owner có thẩm quyền | Data Governance | Legal, Privacy |
| Xây rule TTL/delete và giới hạn dữ liệu | Engineering/Data Platform Owner | Engineering + Platform | Security, Privacy |
| Cleanup logs, files, caches và exports | Respective Service Owner | Operations + Engineering | Data Owner |
| Backup và restore controls | Infrastructure Owner | SRE/Platform | Privacy, Security |
| Vendor/processor retention | Vendor Relationship Owner | Vendor Operations | Legal, Privacy |
| Rights request/withdrawal orchestration | Privacy Rights Owner | Rights Team + Service Owners | Legal |
| Legal hold và release | Authorized Legal Owner | Legal Operations | Privacy, Data Owner |
| Kiểm thử, evidence và reconciliation | Control Owner | QA + Engineering + Operations | Privacy |
| Incident retention failure | Incident Owner | Security + Privacy + Service Owners | Legal |

Bảng là ví dụ điều phối, **không chuyển nghĩa vụ pháp lý của tổ chức sang tên một nhân viên**. Cần trách nhiệm cụ thể cho mỗi dataset, task và vendor.

### 27.1. Ai duyệt gia hạn retention?

Không nên để người quản lý hạ tầng tự tăng TTL vì “ổ đĩa còn trống” hoặc Product tự giữ lịch sử chi tiết cho feature mới. Gia hạn cần **mục đích, điều kiện, tác động, owner và review** tương ứng.

### 27.2. Người thực thi không nên tự thay đổi căn cứ

Một job có quyền DELETE không được tự xác định những hồ sơ nào bắt buộc giữ vì tranh chấp. Ngược lại, Legal phê duyệt hold cũng không nên có quyền vận hành tùy ý trên dữ liệu ngoài phạm vi.

## 28. Ma trận kiểm thử storage limitation từ đầu đến cuối

| Trường hợp | Kỳ vọng |
| --- | --- |
| Dataset mới không có policy/owner | Không tự gán retention chung; mở review/đặt guardrail phù hợp |
| Raw event qua mốc đã duyệt | End action đúng rule, không giữ chỉ vì “dùng sau” |
| Event đến muộn từ thiết bị offline | Clock đúng theo chính sách, không reset vô hạn |
| Cùng subject có hai mục đích độc lập | Xử lý theo mục đích, không xóa thừa hoặc giữ tùy tiện |
| Consent analytics bị rút | Dừng hoạt động liên quan, đánh giá dữ liệu cũ/vendor |
| Người dùng đóng tài khoản | Tách vô hiệu truy cập và retention/deletion workflow |
| Support ticket đóng | Attachment theo trigger được duyệt; exceptions được đánh giá |
| Token hết hạn | Không còn sử dụng được và các bản lưu có policy phù hợp |
| TTL DB đã xóa primary | Search/warehouse/cache/vendor còn task đối soát |
| Queue retry mang event quá hạn | Không tái nhập/xử lý ngoài policy |
| Consumer replay bản ghi đã xóa | Tombstone/authoritative state ngăn hồi sinh phù hợp |
| DLQ chứa message raw quá hạn | Cleanup và retention riêng hoạt động |
| Object versioning | Version cũ và bản sao được xử lý theo lifecycle |
| PDF/CSV export đã hết nhu cầu | Link, artifact và bản sao trong quyền quản trị được xử lý |
| Signed URL hết hạn | Không đồng nhất với xóa object |
| Crash log chứa email hoặc token | Sanitization và log retention test |
| Legal hold hợp lệ đang hiệu lực | Không purge sai; quyền bị hạn và review được lên lịch |
| Legal hold được release | Đánh giá lại retention và chạy end action |
| Vendor API trả HTTP 202 | Chưa đánh dấu Verified khi thiếu outcome |
| Vendor có derived data | Có policy/đối soát theo khả năng liên kết và mục đích |
| Backup snapshot hết hạn | Lifecycle hoạt động và evidence phù hợp |
| Restore snapshot trước yêu cầu xóa | Không phục vụ dữ liệu đã bị xử lý theo quyết định mới hơn |
| Tenant A có chính sách khác tenant B | Không trộn thời hạn hoặc quyền giữa hai tenant |
| Read replica vùng khác | Retention/backup và điều kiện chia sẻ được xem riêng |
| Anonymization pipeline | Đánh giá nhận diện lại, không chỉ hash hoặc bỏ email |
| Aggregate nhóm một học viên | Không coi tự động anonymous |
| User yêu cầu xóa | Identity/scope/exception/reconciliation theo workflow |
| Retention job fail giữa batch | Idempotent retry, không báo ALL_DONE |
| Service mới ghi logs mặc định | Data map và policy được bổ sung trước release |
| Báo cáo KPI 100% success | Đối chiếu cả data inventory và external copies |
| Audit retention có payload thô | Ngăn log tạo bản sao dữ liệu đã xóa |
| Backup chứa consent cũ | Restore đối soát quyết định mới |
| Có tranh chấp chưa rõ | Escalate trước khi xóa/giữ, tránh quyết định tùy tiện |

### 28.1. Những bất biến nên có trong test

~~~text
INVARIANT 1:
  Every personal-data store or relevant derived-data store
  has an identified owner, purpose, retention rule and review trigger.

INVARIANT 2:
  Retention is based on approved purpose and obligations,
  not on an unbounded "might be useful later" exception.

INVARIANT 3:
  UI hide, account deactivation, encryption and pseudonymization
  are not automatically treated as erasure or anonymization.

INVARIANT 4:
  A change in event ingestion time or a queue retry does not
  silently extend retention beyond approved policy.

INVARIANT 5:
  A deletion completion claim must be supported by per-target
  evidence or disclose outstanding targets and lawful exceptions.

INVARIANT 6:
  A legal hold has authorized scope and review/release controls;
  it is not a permanent universal bypass.

INVARIANT 7:
  Restoring a snapshot must not automatically reactivate data
  or processing already ended by newer valid decisions.

INVARIANT 8:
  Audit evidence itself is minimized and subject to retention.
~~~

Đây là **nguyên tắc kiểm thử**, không phải thời hạn hoặc yêu cầu pháp lý đồng nhất cho mọi tổ chức.

## 29. Tình huống tổng hợp: thiết kế retention cho LearningHub

### 29.1. Bối cảnh

LearningHub có Web, Mobile, Learning API, Certificate Service, Support Center, Analytics Collector, Search, Warehouse và các vendor. Khách hàng tổ chức quản lý người học thuộc nhiều tenant. Mỗi chức năng có **mục đích, quyền và dữ liệu** khác nhau.

Ban đầu công ty quy định: “Mọi dữ liệu giữ ít nhất mười năm cho an toàn, trừ khi người dùng yêu cầu xóa”. Đây là chính sách **quá rộng, không gắn từng mục đích và bản sao**.

### 29.2. Bước 1 — Tách dữ liệu

| Data set | Mục đích | Loại dữ liệu | Dữ liệu dẫn xuất/bản sao |
| --- | --- | --- | --- |
| Account & authentication | Đăng nhập và quản lý tài khoản | Email, trạng thái, session metadata | IAM, auth logs |
| Learning progress | Học tiếp và báo cáo học vụ | Enrollment, completion, điểm | Search, warehouse |
| Certificate records | Xác minh chứng chỉ được cấp | Định danh/chứng chỉ | PDF, verification endpoint |
| Support cases | Giải quyết yêu cầu | Email, nội dung trao đổi, attachment | Helpdesk vendor, exports |
| Optional analytics | Phân tích tính năng nếu điều kiện đáp ứng | UI events, installation ID | SDK buffer, event broker, vendor |
| Security monitoring | Phát hiện bất thường | IP, auth events, audit refs | SIEM, logs, incident artifacts |
| Transactions | Hoạt động giao dịch và nghĩa vụ liên quan | Hóa đơn, status thanh toán | Finance system, processor |
| Backups | Phục hồi | Snapshot hỗn hợp | DR copy và archive |

### 29.3. Bước 2 — Định nghĩa retention criteria

Nhóm xử lý từng data set bằng câu hỏi:

- Mục đích còn hoạt động trong bao lâu?
- Có nghĩa vụ giữ cụ thể nào phải ghi nguồn văn bản?
- Sau khi không cần chi tiết, có thể thay bằng metric hoặc bản ít định danh hơn không?
- Trigger hợp lý là event, closure, completion hay account state?
- Những ngoại lệ nào có phê duyệt và hạn review?
- Các bản sao và vendor nào cần cùng end action?
- Bằng chứng nào cho thấy rule đã được thực hiện?

Nhóm **không điền số ngày/năm theo thói quen**; trước khi production, mỗi rule phải có quyết định đủ thẩm quyền.

### 29.4. Bước 3 — Thiết kế các lớp thực thi

**Learning DB:** schema có retention metadata hoặc nguồn thời gian đáng tin, xóa theo scope đã duyệt.  
**Analytics:** raw events có thời gian giới hạn theo mục đích; tạo aggregate được đánh giá độc lập.  
**Search:** xóa/refresh theo authoritative source; không để index giữ profile cũ.  
**Object storage:** lifecycle và versioning cho PDF, CSV, attachments.  
**Logs:** giảm PII tại nguồn và TTL theo loại log.  
**Broker/DLQ:** không để retry/replay hồi sinh dữ liệu đã hết điều kiện xử lý.  
**Warehouse:** chính sách xóa/giảm dữ liệu theo bảng raw và derived.  
**Vendor:** instruction có scope, per-target outcome, subprocessor và retention.  
**Backup:** hạn snapshot và restore reconciliation.

### 29.5. Bước 4 — Tình huống học viên đóng tài khoản

Học viên `L-24` đề nghị đóng tài khoản:

1. UI tiếp nhận yêu cầu, không tuyên bố ngay “đã xóa tất cả”.
2. Workflow xác minh người yêu cầu và mục đích/điều kiện xử lý.
3. Session/tài khoản được hạn chế theo quy trình.
4. Rights/retention service xác định dữ liệu có thể xóa, dữ liệu cần giữ theo căn cứ riêng và các bản sao.
5. Marketing/analytics tùy chọn được đánh giá riêng với dịch vụ học tập và security.
6. Orchestrator gửi task đã được phê duyệt tới DB, index, warehouse, vendor và object storage.
7. Legal hold/retention ngoại lệ được xác định và hạn truy cập.
8. Hệ thống đối soát `APPLIED`, `PENDING` và `EXCEPTION` cho từng đích.
9. Backup chịu vòng đời và cơ chế không tái xử lý sau restore.
10. Phản hồi người học **chính xác trong phạm vi đã thực hiện** và điều kiện luật áp dụng.

### 29.6. Sự cố giả định

Sau một đợt cleanup thành công ở DB chính, LearningHub phát hiện job ETL từ backup cũ đã nạp lại 20.000 sự kiện học tập đã hết hạn vào warehouse.

Đội ứng phó không nên chỉ xóa lại 20.000 sự kiện rồi đánh dấu `SUCCESS`. Cần:

- Dừng hoặc giới hạn luồng ETL gây hồi sinh.
- Xác định loại dữ liệu, tenant, mục đích và bản sao đã được tạo.
- Đánh giá rủi ro/điều kiện xử lý, sự cố và nghĩa vụ thông tin theo quy định.
- Xác định vì sao restore/replay không kiểm tra authoritative retention state.
- Sửa và test cơ chế tombstone/reconciliation trước khi replay.
- Rà các tác vụ hoặc vendor nhận tiếp dữ liệu đã hồi sinh.
- Cập nhật monitor, evidence và runbook.
- Không tuyên bố “đã xóa ở mọi nơi” khi có đích chưa được đối soát.

### 29.7. Bảng đánh giá tiến độ minh họa

| Biện pháp | Trạng thái giả định | Kết luận đúng mức |
| --- | --- | --- |
| Retention schedule cho dữ liệu nghiệp vụ | Đã phê duyệt | Quy tắc có hiệu lực trong phạm vi xác định |
| TTL cho raw analytics | PASS ở môi trường kiểm thử | Cần tiếp tục kiểm chứng production/downstream |
| Search index deletion | PASS với test đã định nghĩa | Có bằng chứng trong phạm vi test |
| Vendor API | ACCEPTED | Chưa đủ kết luận APPLIED |
| Backup restore | FAIL | Chưa thể xem vòng đời hoàn tất |
| Legal hold reviews | PENDING | Cần thẩm quyền quyết định và follow-up |
| Audit evidence | Không chứa full payload | Giảm tạo bản sao nhưng cần retention của audit |
| Warehouse replay guard | Chưa triển khai | Blocker cho kết luận xóa xuyên hệ thống |

**Bài học lớn:** Storage limitation cần **mục đích đúng, thời hạn có căn cứ, end action được thiết kế và bằng chứng xuyên bản sao**. Một job xóa thành công không đủ nếu replay hoặc vendor còn có thể giữ dữ liệu.

## 30. Bài tập thực hành

### Bài tập A — Phân biệt những việc trông giống “xóa”

Với mỗi trường hợp, giải thích còn dữ liệu cá nhân không, mục đích nào có thể còn, và cần biện pháp nào:

1. Đặt `account_active=false`.
2. Đánh dấu `deleted_at` nhưng không purge.
3. Chuyển profile sang archive được mã hóa.
4. Hash email và giữ toàn bộ hành vi chi tiết theo cùng hash.
5. Chỉ giữ tỷ lệ hoàn thành theo một lớp có duy nhất một học viên.
6. Xóa bản ghi primary nhưng giữ search index.
7. Hủy signed URL nhưng object vẫn trong bucket.
8. Vendor trả HTTP 202 cho yêu cầu xóa.
9. Restore snapshot cũ sau khi xóa.
10. Xóa tất cả event thô nhưng giữ audit log có đầy đủ payload.

### Bài tập B — Thiết kế retention schedule

Một nền tảng có các dataset: `learner_profile`, `course_progress`, `lesson_events`, `support_attachments`, `security_login_events`, `certificate_pdf`, `billing_records`.

Hãy lập bảng gồm:

- Mục đích.
- Nhóm chủ thể.
- Trigger tính hạn.
- Tiêu chí hoặc thời hạn **cần phê duyệt**.
- Những nguồn luật/hợp đồng cần kiểm tra.
- Khả năng giảm chi tiết/ẩn danh.
- End action và ngoại lệ.
- Data stores và vendor liên quan.
- Owner, executor, evidence, review trigger.

**Không cần tự bịa số năm lưu theo luật**. Bài tập đánh giá khả năng lập luận và xây decision record.

### Bài tập C — Đọc trạng thái task

Một retention workflow có kết quả:

~~~json
{
  "primary": "APPLIED",
  "search_index": "APPLIED",
  "warehouse": "FAILED_RETRYABLE",
  "vendor": "ACCEPTED",
  "backup": "POLICY_EXCEPTION_PENDING_REVIEW"
}
~~~

Hãy trả lời:

1. Có được báo “đã xóa mọi nơi” không?
2. Đích nào cần retry và bằng chứng nào?
3. Đích nào chỉ mới nhận yêu cầu?
4. Ai có thẩm quyền xem ngoại lệ backup?
5. Khi nào workflow được đóng theo tiêu chí đã duyệt?
6. Audit cần giữ thông tin gì mà không tạo thêm raw copy?
7. Cần test gì để dữ liệu không hồi sinh khi replay?

### Bài tập D — Review một đề xuất

Product muốn giữ toàn bộ clickstream và device IDs của mọi học viên vô thời hạn để “phát triển AI trong tương lai”. Hãy xây phản biện dựa trên:

- Mục đích đủ cụ thể hay chưa.
- Khả năng tái nhận diện.
- Có thể dùng synthetic data, sampling hoặc aggregate không.
- Quyền/consent/điều kiện áp dụng.
- Dữ liệu trẻ em hoặc nhóm dễ bị tổn thương.
- Data flow tới vendor và khu vực khác.
- Tiêu chí retention, review và end action.
- Rủi ro của model outputs và embeddings.
- Biện pháp kỹ thuật để tránh dữ liệu tích lũy vô hạn.

## 31. Checklist triển khai storage limitation

### Mục đích và quyết định

- [ ] Mỗi nhóm dữ liệu cá nhân có mục đích xử lý được xác định.
- [ ] Đã đánh giá dữ liệu định danh còn cần thiết cho mục đích hay không.
- [ ] Không dùng “có thể hữu ích trong tương lai” làm căn cứ giữ vô hạn.
- [ ] Có retention schedule theo dataset, purpose, nhóm chủ thể và trigger.
- [ ] Các thời hạn/tiêu chí có owner, nguồn quyết định, version và review.
- [ ] Đã phân biệt dữ liệu nghiệp vụ, audit, giao dịch, security, analytics và backup.
- [ ] Có đánh giá nghĩa vụ giữ riêng và ngoại lệ được thẩm quyền phê duyệt.
- [ ] Khi nhiều mục đích, không kéo dài mọi bản sao theo mục đích có hạn dài nhất.

### Dữ liệu và kỹ thuật

- [ ] Có inventory primary DB, replica, search, cache, warehouse, queues, logs, files, backups và vendors.
- [ ] Có end action rõ: xóa, ẩn danh phù hợp, hạn chế sử dụng khi có căn cứ.
- [ ] Không coi soft delete, hide, deactivate, encryption hoặc hash là hoàn tất xóa.
- [ ] TTL hoặc job thực thi gắn mốc thời gian đáng tin và policy version.
- [ ] Late events, offline buffer, retry, DLQ và replay không tự gia hạn retention.
- [ ] Search index, derived features và export artifacts được đối soát.
- [ ] Object lifecycle bao phủ versioning, file tạm và link theo phạm vi.
- [ ] Restore backup không tự đưa dữ liệu/consent đã thay đổi trở lại xử lý.
- [ ] Log và audit đã giảm PII tại nguồn và có retention riêng.
- [ ] Có cơ chế giám sát việc xóa thất bại hoặc dữ liệu quá hạn chưa xử lý.

### Quyền, vendor và ngoại lệ

- [ ] Có workflow quyền xóa và withdrawal phù hợp, không đánh đồng mọi trường hợp.
- [ ] Legal hold có case, scope, thẩm quyền, hạn review và điều kiện release.
- [ ] Hợp đồng/chỉ dẫn vendor bao phủ raw, derived, logs, retention và subprocessors.
- [ ] Không đồng nhất `ACCEPTED` với `APPLIED` hoặc `VERIFIED`.
- [ ] Có xử lý ngoại lệ lưu theo luật với quyền hạn chế, không giữ tùy tiện.
- [ ] Khi chấm dứt dịch vụ, có return/delete, thu hồi quyền và đối soát.
- [ ] Các bản sao ở khu vực khác được quản trị theo nghĩa vụ retention riêng.
- [ ] Dữ liệu trẻ em/nhạy cảm và việc dùng AI được đánh giá tác động khi cần.

### Bằng chứng và chất lượng

- [ ] Có outcome theo đích, số task đã hoàn thành/chưa hoàn thành, owner và review.
- [ ] Audit không chép lại hồ sơ cá nhân đã được xử lý.
- [ ] Có negative tests về stale policy, xóa thừa, giữ quá hạn và legal hold.
- [ ] Có thử restore, replay, failover, vendor timeout và data lineage.
- [ ] Có số liệu về backlog, exceptions và độ phủ retention policy.
- [ ] Có cơ chế xác minh anonymization khi dùng làm end action.
- [ ] Có change review khi thêm purpose, field, vendor, region hoặc thời hạn.
- [ ] Notice/hợp đồng phản ánh retention thực tế và tiêu chí khi luật yêu cầu.
- [ ] Các kết luận “đã xóa” luôn nêu đúng phạm vi đã được kiểm chứng.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Tham khảo Điều 5(1)(e) về storage limitation, Điều 5(2) về trách nhiệm giải trình, Điều 17 về quyền xóa trong phạm vi điều kiện, Điều 25 về bảo vệ dữ liệu theo thiết kế và mặc định, Điều 28 về bên xử lý, Điều 32 về an ninh xử lý, Điều 89(1) về biện pháp bảo vệ cho các mục đích quy định.
- **European Data Protection Board (EDPB):** [Hướng dẫn và tài liệu](https://www.edpb.europa.eu/) về nguyên tắc bảo vệ dữ liệu, quyền xóa, vai trò controller–processor và đánh giá tác động khi GDPR áp dụng.
- **NIST Privacy Framework:** [Tài liệu NIST](https://www.nist.gov/privacy-framework) để tham khảo cách kết nối data inventory, lifecycle, kiểm soát và quản trị rủi ro privacy.
- **ISO/IEC 27001 và ISO/IEC 27701:** Các khung/thực hành tham khảo về quản lý tài sản, chính sách lưu, hủy, trách nhiệm, bảo vệ dữ liệu và bằng chứng; cần đối chiếu phiên bản, phạm vi áp dụng.
- **Hướng dẫn của nhà cung cấp công nghệ:** Tài liệu version-specific về TTL, object lifecycle, backup/replication, queue retention, restore và deletion semantics. Không suy ra một chức năng TTL bao phủ mọi bản sao.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, văn bản hướng dẫn và quy định chuyên ngành **có hiệu lực tại thời điểm xử lý**. Nghĩa vụ giữ/xóa hồ sơ có thể khác theo nhóm dữ liệu, mục đích, ngành, chủ thể và pháp nhân; không tự áp một con số năm lưu từ ví dụ chung.

Các tài liệu trên là **tham khảo học tập**, không phải tư vấn pháp lý cho một hoạt động cụ thể. Thời hạn giữ và ngoại lệ phải được xác định theo **quy định thực tế, vai trò tổ chức, mục đích, hợp đồng, rủi ro và quyền của cá nhân**.

## Ghi nhớ

**Storage limitation là nguyên tắc không giữ dữ liệu cá nhân ở dạng cho phép nhận diện lâu hơn mức cần thiết cho mục đích xử lý, trừ những trường hợp có điều kiện giữ tiếp phù hợp.** Hãy quyết định **mục đích → dữ liệu cần → trigger thời gian → thời hạn/tiêu chí → end action → ngoại lệ → chủ sở hữu → bằng chứng** ngay từ thiết kế. **Ẩn giao diện, khóa tài khoản, mã hóa, pseudonymize hoặc soft delete không tự tương đương xóa/ẩn danh**; một bản ghi được xóa ở primary cũng có thể còn trong logs, queue, warehouse, vendor hoặc backup. Thiết kế retention schedule có thẩm quyền, TTL và cleanup theo dữ liệu, kiểm soát replay/restore, review legal hold, đối soát từng đích và thông báo trung thực về phạm vi hoàn tất. **Giữ ít và đúng thời gian là một phần của Privacy by Design**, đồng thời hỗ trợ an ninh, minh bạch, thực hiện quyền và trách nhiệm giải trình trong suốt vòng đời dữ liệu.
