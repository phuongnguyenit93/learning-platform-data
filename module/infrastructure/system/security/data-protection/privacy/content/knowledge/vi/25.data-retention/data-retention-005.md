# Legal hold và ngoại lệ xóa

> **Chương:** Lưu trữ và thời hạn  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu. Bài học tập trung vào **khi nào và bằng cách nào có thể tạm ngừng việc xóa dữ liệu có căn cứ, giữ chính xác dữ liệu cần thiết, giới hạn sử dụng và giải phóng việc giữ khi căn cứ chấm dứt**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **retention schedule, ordinary deletion, legal hold, exception to erasure, preservation duty, restriction of processing** và trách nhiệm thực hiện quyền của chủ thể dữ liệu.
2. Giải thích vì sao legal hold **không phải quyền giữ mọi dữ liệu vô thời hạn**, cũng không tự thay thế đánh giá pháp lý về căn cứ xử lý, nghĩa vụ xóa, minh bạch hoặc giới hạn mục đích.
3. Xác định **sự kiện kích hoạt, người có thẩm quyền, căn cứ và hồ sơ liên quan, thời điểm hiệu lực, phạm vi đối tượng/dữ liệu, các bên lưu giữ và điều kiện kết thúc**.
4. Thiết kế một workflow giữ dữ liệu đúng phạm vi với **phê duyệt, thông báo người quản lý dữ liệu, kiểm kê nguồn/bản sao, kiểm tra thay đổi, audit và đánh giá định kỳ**.
5. Giải quyết xung đột giữa hold với **xóa theo lịch, yêu cầu xóa của cá nhân, rút đồng ý, chấm dứt hợp đồng, purge log, TTL, backup, quyền truy cập và nhà cung cấp** trong điều kiện pháp luật áp dụng.
6. Thiết kế **chính sách và kiến trúc trạng thái dữ liệu** sao cho dữ liệu được giữ để bảo toàn chứng cứ không tiếp tục được khai thác cho mục đích thông thường.
7. Xây kiểm thử cho **race condition, xóa nhầm, hold nhầm, giải phóng hold, event replay, restore/backup, direct grants và vendor acknowledgements**.
8. Vận dụng trong case study **nền tảng học trực tuyến** có tranh chấp điểm, khiếu nại người học và yêu cầu xóa dữ liệu.

## 1. Tình huống mở đầu: người học yêu cầu xóa khi hồ sơ đang liên quan tranh chấp

Một nền tảng học tập đang lưu tiến độ, bài thi, chứng chỉ và lịch sử hỗ trợ của người học. Chính sách retention đã được thẩm định quy định những nhóm dữ liệu nhất định sẽ được xóa khi không còn cần cho mục đích và không có căn cứ giữ phù hợp.

Người học A gửi yêu cầu xóa tài khoản. Cùng thời điểm:

- Trường học có một tranh chấp về kết quả đánh giá của A.
- Bộ phận có thẩm quyền đang đánh giá liệu có cần bảo toàn **bài nộp, kết quả chấm, phiên bản rubric và nhật ký chỉnh sửa điểm** để xác minh sự việc.
- Hệ thống có một job tự động chuẩn bị xóa các bài nộp sau khi hết thời hạn thông thường.
- Một nhóm support muốn “cho chắc” đánh dấu **legal hold** lên toàn bộ tài khoản, mọi log và bản sao của tất cả học viên cùng lớp.
- Nhà cung cấp OCR đã nhận bản scan liên quan, trong khi hệ thống analytics có bản điểm dẫn xuất.

Nếu xóa ngay tất cả dữ liệu, có thể làm mất tài liệu thật sự phải bảo toàn trong trường hợp tồn tại nghĩa vụ có căn cứ. Nếu giữ tất cả dữ liệu vô thời hạn, tổ chức lại tạo rủi ro **lưu quá mức, tiếp cận ngoài mục đích, không thực hiện quyền phù hợp và tăng bề mặt rò rỉ**.

**Cách tiếp cận đúng** không đơn giản là chọn giữa “XÓA HẾT” và “GIỮ HẾT”. Cần xác định có **nghĩa vụ hoặc căn cứ giữ cụ thể** hay không, nhóm bản ghi nào cần bảo toàn, ai quyết định, thời gian/điều kiện xem xét lại, dữ liệu nào vẫn phải xóa hoặc hạn chế và kết quả phải phản hồi trung thực ra sao.

Trong ví dụ giả định, nhóm có thẩm quyền có thể xác định **bài thi liên quan, rubric, bản chấm và các audit entries cần đối chiếu** là dữ liệu cần giữ; lịch sử xem video, telemetry thiết bị, hồ sơ marketing hoặc ticket không liên quan không tự nằm trong phạm vi đó.

**Thông điệp cốt lõi:** legal hold là một **cơ chế kiểm soát bảo toàn có mục đích, thời hạn điều kiện và giới hạn truy cập**, không phải một cờ “miễn xóa toàn bộ dữ liệu cá nhân”.

## 2. Các khái niệm phải phân biệt

### 2.1. Bảng thuật ngữ cốt lõi

| Khái niệm | Ý nghĩa trong thiết kế | Điều không được suy ra |
| --- | --- | --- |
| **Retention schedule** | Quy tắc xác định khi nào dữ liệu còn cần/được giữ theo mục đích và nghĩa vụ áp dụng | Một thời hạn áp dụng được cho mọi hệ thống, mọi quốc gia |
| **Deletion / erasure** | Thực thi loại bỏ dữ liệu khỏi phạm vi xử lý theo yêu cầu/chính sách được đánh giá | Luôn xóa tức thì mọi bản backup không phân biệt điều kiện |
| **Legal hold / preservation hold** | Biện pháp tạm chặn việc hủy/sửa dữ liệu thuộc phạm vi cần bảo toàn có căn cứ | Quyền pháp lý phổ quát giữ toàn bộ hồ sơ vô thời hạn |
| **Deletion exception** | Trường hợp có căn cứ để không xóa một tập dữ liệu mặc dù có yêu cầu/lịch xóa, theo quy tắc áp dụng | Tất cả ngoại lệ đều là legal hold |
| **Restriction of processing** | Giới hạn những cách sử dụng dữ liệu trong điều kiện pháp luật/thiết kế áp dụng | Đồng nghĩa đã xóa dữ liệu |
| **Records retention obligation** | Nghĩa vụ giữ một loại bản ghi cho mục đích/điều kiện cụ thể | Có thể dùng bản ghi đó cho mọi mục đích thứ cấp |
| **Litigation preservation** | Bảo toàn chứng cứ liên quan tranh chấp/kiện tụng theo quy định áp dụng | Mọi khiếu nại thông thường đều kích hoạt cùng một nghĩa vụ |
| **Evidence integrity** | Khả năng xác định dữ liệu, tính toàn vẹn, nguồn gốc và lịch sử xử lý | Chỉ cần copy một file vào thư mục riêng |
| **Hold release** | Quyết định có thẩm quyền kết thúc hoặc thu hẹp yêu cầu bảo toàn | Tự xóa ngay mọi dữ liệu mà không xét nghĩa vụ còn lại |
| **Data subject request (DSAR)** | Yêu cầu của cá nhân liên quan quyền đối với dữ liệu theo luật áp dụng | Có thể bị bác toàn bộ chỉ vì một bản ghi đang hold |

### 2.2. Legal hold khác retention thông thường ở đâu?

**Retention thông thường** gắn với mục đích xử lý, loại bản ghi, thời điểm bắt đầu tính và thời điểm/điều kiện kết thúc được thẩm định trước. Ví dụ tổ chức có thể giữ dữ liệu giao dịch để thực hiện nghĩa vụ áp dụng hoặc vận hành dịch vụ.

**Legal hold** là quyết định bảo toàn **một tập dữ liệu hoặc tài liệu xác định** khi có sự kiện và căn cứ phù hợp, có thể khiến hành động xóa/sửa theo lịch **phải tạm dừng đối với chính tập bị ảnh hưởng**.

Một bản ghi có thể:

- Còn trong lịch giữ thông thường, **không cần legal hold**.
- Hết thời gian giữ thông thường nhưng có hold đang có hiệu lực nên **tạm chưa được xóa trong phạm vi**.
- Không có hold nhưng thuộc **ngoại lệ xóa theo pháp luật** đã thẩm định.
- Không thuộc ngoại lệ và đã hết thời hạn/mục đích thì **phải tiếp tục quy trình xóa thích hợp**.
- Chỉ bị **hạn chế sử dụng**, nhưng không nhất thiết phải được bảo toàn nguyên trạng như chứng cứ.

### 2.3. Legal hold không tự là căn cứ hợp pháp cho mọi hoạt động xử lý

Khi quyết định hold, đội có thẩm quyền vẫn phải đánh giá:

1. Có nghĩa vụ hoặc quyền giữ nào thực sự áp dụng cho **đúng loại dữ liệu, chủ thể và hoàn cảnh**?
2. Mục đích bảo toàn là gì? Có thực sự cần các bản giữ dự kiến?
3. Xung đột giữa các nghĩa vụ/ quyền được giải quyết theo quy tắc nào?
4. Các thao tác tiếp theo có được **giới hạn cho việc bảo toàn, kiểm tra, giải quyết tranh chấp hoặc mục đích hợp lệ liên quan**?
5. Có cần cung cấp thông tin cho người dùng hay hạn chế công bố một phần theo quy tắc áp dụng?
6. Ai có thẩm quyền kết luận, rà soát và chấm dứt hold?

Không được coi một dòng cấu hình hold=true là **nguồn phát sinh nghĩa vụ pháp lý**. Dòng đó chỉ là cách hệ thống **thực thi quyết định** đã được thẩm định.

### 2.4. Ngoại lệ xóa không chỉ có tranh chấp

Tùy luật áp dụng, loại dữ liệu và quan hệ, có thể tồn tại yêu cầu hoặc căn cứ giữ một phần dữ liệu để:

- Thực hiện nghĩa vụ pháp lý cụ thể.
- Bảo vệ, thực hiện hoặc giải quyết yêu cầu pháp lý và tranh chấp.
- Tuân thủ một lệnh/quyết định của cơ quan có thẩm quyền trong phạm vi hợp lệ.
- Giữ hồ sơ giao dịch hoặc chứng cứ theo yêu cầu áp dụng.
- Xử lý một số mục đích đặc biệt hoặc ngoại lệ khác được luật quy định, trong phạm vi điều kiện chặt chẽ.

Nhưng **không phải mỗi mục trên tự động hợp lệ ở mọi quốc gia hay áp dụng cho mọi bản ghi**. Một yêu cầu nội bộ như “có thể cần sau này” hoặc “muốn phân tích tiếp” không đủ thay đánh giá của người có thẩm quyền.

## 3. Góc nhìn pháp lý: nguyên tắc, phạm vi và sự thận trọng

### 3.1. Không đặt một hạn chung cho mọi legal hold

Nghĩa vụ bảo toàn, thời điểm có thể phát sinh, hình thức thông báo, phạm vi, quyền truy cập chứng cứ và thời gian kết thúc **khác nhau theo pháp luật, loại tranh chấp, hồ sơ, chỉ đạo của cơ quan có thẩm quyền và tình huống thực tế**.

Bài học không quy định rằng:

- Cứ có một email khiếu nại là phải giữ toàn bộ dữ liệu mười năm.
- Mọi tổ chức đều được giữ tất cả dữ liệu đến khi không còn khả năng kiện.
- Một hold phải kết thúc sau 30, 60 hoặc 90 ngày.
- Mọi yêu cầu xóa đều bị hoãn vô thời hạn khi có tranh chấp.
- Một đơn vị công nghệ có thể tự coi mọi incident là legal hold theo pháp luật.

**Thời điểm và căn cứ** phải do người/phòng ban có thẩm quyền đánh giá, được ghi vào hồ sơ hold, có điều kiện review và release phù hợp.

### 3.2. Ví dụ từ GDPR khi thực sự áp dụng

Theo khung GDPR:

- **Điều 5(1)(e)** thể hiện nguyên tắc giới hạn lưu trữ theo mục đích, có những điều kiện cụ thể cho các trường hợp lưu dài hơn.
- **Điều 17** quy định quyền xóa trong những trường hợp và giới hạn nhất định. **Điều 17(3)(e)** đề cập trường hợp xử lý cần thiết để thiết lập, thực hiện hoặc bảo vệ các yêu cầu pháp lý; các điểm khác của Điều 17(3) có nội dung riêng.
- **Điều 18** quy định quyền hạn chế xử lý trong những điều kiện cụ thể; hạn chế xử lý **không phải một cờ bảo toàn chứng cứ mặc định**.
- **Điều 5(2)** đặt trọng tâm vào trách nhiệm giải trình đối với các nguyên tắc bảo vệ dữ liệu.

Không nên suy rằng **cứ gắn nhãn “legal claims” thì mọi dữ liệu trở thành ngoại lệ của quyền xóa**. Cần xét sự cần thiết và khả năng áp dụng từng điều kiện, các quyền khác, biện pháp bảo vệ và thực tế xử lý. Luật ngoài GDPR có thể khác; cần thẩm định văn bản có hiệu lực tại thời điểm.

### 3.3. Lệnh giữ chứng cứ, nghĩa vụ lưu và yêu cầu nội bộ

Phân biệt:

| Nguồn yêu cầu | Ví dụ giả định | Cách xử lý |
| --- | --- | --- |
| **Nghĩa vụ pháp lý rõ** | Loại hồ sơ phải giữ theo quy định phù hợp | Xác định rule/retention và phạm vi cụ thể |
| **Lệnh/yêu cầu hợp lệ của cơ quan có thẩm quyền** | Chỉ đạo bảo toàn một tập tài liệu | Xác minh tính xác thực, phạm vi và hướng xử lý |
| **Khả năng/hiện trạng tranh chấp** | Khiếu nại điểm có nguy cơ thành tranh chấp pháp lý | Người có thẩm quyền xem xét trigger, phạm vi và nghĩa vụ |
| **Điều tra/sự cố** | Cần giữ bằng chứng phục vụ đánh giá có căn cứ | Không tự coi mọi bản ghi đều phải hold vô hạn |
| **Nhu cầu nghiệp vụ thuần túy** | “Có thể sẽ hữu ích cho sản phẩm” | Không tự là legal hold; xét mục đích/retention riêng |

Một **investigation hold** hoặc **operational preservation** có thể được dùng như biện pháp nội bộ với chính sách riêng; tên gọi ấy không tự chứng minh tồn tại nghĩa vụ bảo toàn pháp lý. Phải phân biệt trong hồ sơ và thông báo đúng.

### 3.4. Không biến ngoại lệ xóa thành quyền sử dụng lại

Giả sử bản thi được giữ để bảo vệ một yêu cầu pháp lý. Điều này không tự cho phép:

- Dùng bản thi để huấn luyện một mô hình AI thương mại.
- Gửi bản cho nhóm marketing.
- Mở rộng phân tích hành vi người học.
- Sao chép vào môi trường dev hoặc demo.
- Mở quyền truy cập cho mọi nhân viên.

**Giữ được không đồng nghĩa được dùng mọi cách.** Nên áp dụng purpose-bound access, restriction, phê duyệt có căn cứ và audit.

## 4. Quyết định có cần hold hay không?

### 4.1. Chuỗi câu hỏi ra quyết định

1. **Trigger:** sự kiện nào dẫn tới nhu cầu bảo toàn? Tranh chấp, lệnh hợp lệ hay nghĩa vụ cụ thể nào?
2. **Authority:** ai đủ thẩm quyền đánh giá và ra quyết định? Có cần người tư vấn pháp lý, records owner, Privacy và Security?
3. **Case scope:** hồ sơ/vấn đề nào liên quan, gồm những bên và thời kỳ nào?
4. **Relevance/necessity:** dataset, file, record, trường và bản dẫn xuất nào thật sự cần?
5. **Existing retention:** dữ liệu đang được giữ theo lịch/điều kiện nào, sắp bị xóa ở đâu?
6. **Competing rights:** yêu cầu xóa, sửa, hạn chế, rút lựa chọn hoặc các nghĩa vụ khác có tác động gì?
7. **Technical feasibility:** có thể tạm ngưng hủy/sửa **đúng tập cần bảo toàn** mà vẫn xóa tập không liên quan không?
8. **Access restrictions:** ai được xem, xuất và sửa dữ liệu trong thời gian hold?
9. **Duration/review:** khi nào hoặc theo điều kiện nào phải xem lại/giải phóng hold?
10. **Evidence:** chứng minh nguồn quyết định, phạm vi, tác vụ bảo toàn, thay đổi và release thế nào?

### 4.2. Sơ đồ quyết định tham khảo

~~~~mermaid
flowchart TD
    A[Deletion due hoặc erasure request] --> B{Có nghĩa vụ/căn cứ giữ cụ thể đang áp dụng?}
    B -->|Chưa xác định| C[Review có thẩm quyền, không tự tạo hold vô hạn]
    B -->|Không| D[Thực hiện xóa phù hợp theo schedule/quyền]
    B -->|Có| E[Xác định case, subject, dataset, thời kỳ, mục đích]
    E --> F{Dữ liệu này thuộc phạm vi cần giữ?}
    F -->|Không| D
    F -->|Có| G[Approve bounded hold và hạn chế xử lý]
    G --> H[Propagate hold tới nguồn và bản cần thiết]
    H --> I[Kiểm chứng xóa theo lịch không chạm dữ liệu hold]
    I --> J[Review định kỳ và khi trigger thay đổi]
    J --> K{Còn căn cứ giữ?}
    K -->|Có, phạm vi thay đổi| E
    K -->|Có, phạm vi không đổi| I
    K -->|Không| L[Release hold]
    L --> M[Re-evaluate schedule, rights, nghĩa vụ và bản sao]
    M --> N[Thực thi xóa hoặc tiếp tục giữ hợp lệ, kiểm chứng]
    C --> O[Quyết định có ghi thời điểm/owner và xử lý rủi ro]
~~~~

**Điểm cần lưu ý:** nhánh “chưa xác định” không cho phép tự mặc định xóa chứng cứ có thể cần bảo toàn hoặc giữ dữ liệu vô thời hạn. Cần một **quy trình triage khẩn cấp được người có thẩm quyền ban hành** để giải quyết rủi ro và nghĩa vụ trong lúc đánh giá.

### 4.3. Các trường hợp ra quyết định mẫu

| Tình huống | Cần làm gì? | Điều không nên làm |
| --- | --- | --- |
| Học viên xóa tài khoản, không có căn cứ giữ còn áp dụng | Tiếp tục đánh giá và thực thi xóa theo quy trình | Giữ vì “có thể sẽ cần hỗ trợ sau này” |
| Học viên tranh chấp điểm, bộ phận có thẩm quyền yêu cầu bảo toàn bản chấm | Giữ đúng bản chấm, rubric, audit cần thiết trong scope | Giữ cả lịch sử xem video/marketing nếu không liên quan |
| Một cơ quan gửi yêu cầu giữ tài liệu | Xác minh nguồn, thẩm quyền, phạm vi và quy định | Tin một email bất kỳ rồi cấp quyền toàn bộ dữ liệu |
| Hồ sơ theo nghĩa vụ lưu độc lập với tranh chấp | Áp dụng retention rule cụ thể và các giới hạn | Tự gắn legal hold cho mọi bản ghi để khỏi theo dõi deadline |
| Hết tranh chấp nhưng chưa review release | Escalate owner để đánh giá release | Để hold treo mà không có review |
| Có hold cho file thi nhưng người dùng muốn xóa cookie tùy chọn | Xử lý riêng cookie và các tập khác nếu không có căn cứ giữ | Từ chối xóa toàn tài khoản không phân loại |
| Người yêu cầu sửa dữ liệu có dấu hiệu sai | Xét đồng thời tính chính xác và bảo toàn chứng cứ | Ghi đè bản chứng cứ gốc không có versioning |

## 5. Xác định phạm vi hold: càng chính xác càng tốt

### 5.1. Tập điều kiện của một hold

Một hold nên được xác định bằng:

- **Case/legal matter reference:** vụ việc hoặc nghĩa vụ cần bảo toàn, không sử dụng mô tả mơ hồ.
- **Authority & owner:** người yêu cầu/phê duyệt hợp lệ, legal/records owner và system custodians.
- **Purpose:** bảo toàn tài liệu nào để làm gì.
- **Data subjects/custodians:** người học, giảng viên, nhân viên hoặc nhà cung cấp liên quan.
- **Systems/data sources:** LMS grade service, object storage, email, support ticket, audit, vendor, backup.
- **Data categories and identifiers:** bản thi, kết quả chấm, rubric, các bản chỉnh điểm, chứng nhận.
- **Time window:** thời gian của các giao dịch/hành vi cần chứng minh, khi phù hợp.
- **Actions restricted:** delete, overwrite, purge, rotate hoặc thay đổi dữ liệu nào; không cấm mọi sửa đổi hợp lệ ngoài scope.
- **Processing/access limitations:** những người, nhiệm vụ và đường truy cập được phép trong thời gian hold.
- **Effective state and review trigger:** ngày hiệu lực và điều kiện phải xem lại, nếu có.
- **Legal/contractual authority reference:** nguồn đánh giá, không cần ghi toàn bộ nội dung bí mật vào ticket rộng.
- **Release process:** ai có thể thu hẹp hoặc hủy hold, cách xử lý dữ liệu sau đó.

### 5.2. Bản đồ “có liên quan” và “không liên quan”

| Data asset | Mối liên hệ giả định với tranh chấp điểm của A | Hướng đánh giá |
| --- | --- | --- |
| Bài nộp phiên bản cần so sánh | Trực tiếp | Đề xuất giữ trong hold được duyệt |
| Điểm gốc, điểm sửa và lịch sử chấm | Trực tiếp | Đề xuất giữ có audit/integrity |
| Rubric/đáp án phiên bản đang áp dụng | Giải thích kết quả | Đề xuất giữ bản cần thiết |
| Audit thay đổi điểm và actor hợp lệ | Chứng minh quy trình | Giữ đúng trường và thời kỳ |
| Ticket trao đổi về tranh chấp | Có thể trực tiếp | Review nội dung và phạm vi trước khi giữ |
| Tiến độ khóa học khác của A | Chưa thấy liên quan | Tiếp tục retention/deletion riêng |
| Điểm của toàn bộ lớp | Chỉ có thể cần khi chứng minh logic phân bố/điều chỉnh | Phân tích mức tổng hợp/thành phần cần, không giữ mặc định cả lớp |
| Marketing event và device tracking | Không thấy cần | Không nằm trong hold chỉ vì chung user ID |
| Hình ảnh chứng chỉ của người khác | Chưa có liên hệ | Không mở rộng |
| Bản gửi tới OCR/AI/vendor | Có thể có bản liên quan | Xác định vendor nào thực sự giữ và theo điều kiện gì |

Chữ **“đề xuất”** quan trọng: bản nào thực sự cần bảo toàn phải được người có thẩm quyền quyết định trên sự kiện thật. Data map không phải phán quyết pháp lý.

### 5.3. Custodian và subject không phải lúc nào là một

**Custodian** thường là người/đơn vị đang quản lý hoặc có quyền giữ tài liệu. Một email của giảng viên về tranh chấp có thể là chứng cứ liên quan đến người học A; giảng viên là custodian của email, A là một data subject trong nội dung, và email còn có dữ liệu của người khác.

Khi xác định scope cần xét:

- Những tài khoản/hộp thư nào đang giữ thông tin?
- Dữ liệu người thứ ba có xuất hiện không?
- Có thể bảo toàn đúng tài liệu thay vì cả mailbox không?
- Ai có thẩm quyền cấp quyền xem nội dung?
- Những bản copy phát sinh trong quá trình thu thập chứng cứ được kiểm soát thế nào?

### 5.4. Hold theo collection khác với hold theo trường

Một hệ thống không hỗ trợ hold ở mức field có thể cần dùng **object versioning hoặc retention-lock ở tập tài liệu phù hợp**. Nhưng nếu phải giữ cả một container để bảo toàn vài bản:

1. Ghi rõ đây là **giới hạn kỹ thuật**, không phải căn cứ giữ tất cả dữ liệu.
2. Đánh giá khả năng tách/di chuyển đúng bản cần thiết vào nơi bảo toàn có quyền chặt.
3. Không dùng bản sao để mở rộng số người xem.
4. Thiết lập lộ trình giảm phạm vi và đánh giá lại.
5. Theo dõi những dữ liệu không liên quan đang bị giữ thêm.

**Lỗi thường gặp:** chọn phương án thuận tiện nhất cho kỹ thuật rồi mặc định mọi dữ liệu trong bucket đều có legal hold.

## 6. Nguồn dữ liệu và bản sao: giữ ở đâu, xóa ở đâu?

### 6.1. Danh mục dữ liệu để thực thi

| Hệ thống | Có thể chứa dữ liệu liên quan | Cần điều phối |
| --- | --- | --- |
| **Transactional DB** | Bài thi, kết quả, lịch sử chỉnh điểm | Record-level hold/deletion guard, version history |
| **Object storage** | Bài nộp, tệp chứng cứ, PDF, ảnh | Object versioning, ACL, lifecycle rules và bản sao |
| **Search index** | Nội dung và metadata có thể tìm kiếm | Dẫn xuất được giữ hay xây lại; hạn chế truy cập |
| **Cache/Redis** | Bản ghi vừa đọc, kết quả truy vấn | TTL, không tự là kho chứng cứ |
| **Queue/DLQ** | Event chấm bài, job xóa, retry | Idempotency, replay, ngăn xóa nhầm |
| **Analytics/warehouse** | Điểm và lịch sử dẫn xuất | Lineage, quyền sử dụng, cách giới hạn nội dung |
| **Audit/observability** | Tác vụ chỉnh điểm, truy cập, lỗi | Có cần đúng entries cho chứng cứ? Tránh giữ toàn bộ log |
| **Email/support SaaS** | Trao đổi và ticket tranh chấp | Vendor agreement, quyền, export/bản sao |
| **Backup/snapshot** | Bản dữ liệu trước/sau thời điểm tranh chấp | Restore, giữ theo căn cứ, replay trạng thái và tiêu chí xóa |
| **AI/OCR provider** | Trích xuất bài nộp hoặc tóm tắt ticket | Retention, logs, output, quyền và subprocessor |
| **Dev/test/export** | CSV cũ, file đính kèm, dữ liệu clone | Điều tra bản không nên có, không mặc định nằm trong hold |
| **End-user device** | File người dùng/nhân viên đã tải | Giới hạn khả năng thu hồi, hướng dẫn và biện pháp tổ chức |

### 6.2. Bản gốc và bản chứng cứ

Một cách thực thi có thể:

- Giữ bản gốc tại nguồn cùng policy ngăn xóa/sửa.
- Hoặc tạo **bản bảo toàn có kiểm soát** khi không thể giữ nguyên bản gốc ở hệ thống vận hành.

Không thể tuyên bố mô hình nào luôn đúng. Cần xét **tính toàn vẹn, khả năng xác thực nguồn gốc, bảo mật, quyền của cá nhân, hợp đồng và yêu cầu chứng cứ**.

Nếu tạo bản bảo toàn:

- Ghi nguồn, thời điểm, phiên bản, phương pháp, actor và lý do.
- Dùng integrity checks như hash/chữ ký phù hợp với yêu cầu; hash không tự đủ chứng minh chain of custody.
- Giới hạn quyền và mục đích, không sao chép thô sang nhiều môi trường.
- Có audit truy cập và kiểm soát thay đổi.
- Thiết kế release/deletion khi căn cứ không còn, gồm bản sao của chính bản chứng cứ.

### 6.3. Cache và queue không nên trở thành kho bảo toàn mặc định

Cache thường có TTL/eviction, queue thường có retention/retry; chúng không tự bảo đảm tính toàn vẹn của chứng cứ. Có thể cần bảo toàn **bản ghi gốc hoặc event log phù hợp**, thay vì cố “đóng băng mọi cache”.

Nhưng vẫn phải điều phối để:

- Job delete nhận biết hold hiện hành trước khi xóa bản thuộc scope.
- Worker không replay thao tác xóa đã được lên lịch trước khi hold có hiệu lực.
- Event kết thúc hold không làm queue cũ phục hồi dữ liệu sai.
- Payload cache không bị nhân sang các vùng/bên không có mục đích hợp lệ.

### 6.4. Backup và tính không thể xóa tức thời

Backup có thể bị giới hạn khả năng tìm/sửa từng bản ghi; các bước phù hợp có thể gồm:

1. Xác định snapshot có dữ liệu thuộc hold/ngoại lệ theo phạm vi.
2. Đánh giá nghĩa vụ bảo toàn bản hoặc dữ liệu cần thiết.
3. Không mở quyền backup cho hoạt động sản phẩm thông thường.
4. Giới hạn retention của backup ngoài nghĩa vụ được phép.
5. Khi restore, **reapply hold và các quyết định xóa/hạn chế đã phát sinh sau snapshot**.
6. Kiểm tra không làm sống lại dữ liệu đã xóa hợp lệ hoặc thay đổi chứng cứ cần bảo toàn.
7. Ghi rõ bản nào đã xử lý và điều gì chưa thể xác minh.

Không khẳng định **mọi luật yêu cầu xóa từng backup ngay lập tức**; cũng không dùng tính bất tiện của backup làm lý do giữ dữ liệu chính vô thời hạn.

## 7. Quyền truy cập trong thời gian hold

### 7.1. Preservation không đồng nghĩa disclosure

Một record được hold có thể **cần giữ nguyên**, nhưng việc xem, sử dụng, phân tích, chia sẻ hoặc xuất ra vẫn phải xét mục đích và quyền. Ví dụ tranh chấp về điểm không làm mọi nhân viên chăm sóc khách hàng được quyền đọc toàn bộ bài làm nhạy cảm.

Quyền nên xem:

- **Actor:** legal/records custodian, investigator, người vận hành theo nhiệm vụ, người có quyền giải quyết tranh chấp.
- **Action:** preserve, read, export, redact, release, change scope, audit.
- **Resource:** record và những bản sao cụ thể.
- **Purpose:** xử lý matter đã thẩm định.
- **Context:** tenant, case, thời điểm, trạng thái hold, xung đột vai trò.
- **Approval:** ai phê duyệt, delegation và điều kiện cần thiết.

### 7.2. Ma trận ví dụ

| Vai trò | Xem dữ liệu hold | Điều chỉnh hold | Xuất bản chứng cứ | Xóa bản đang hold |
| --- | --- | --- | --- | --- |
| Legal matter owner có thẩm quyền | Theo scope và quy trình | Đề xuất/phê duyệt theo SoD | Theo thẩm quyền | Không bằng thao tác tự do |
| Records administrator | Thực thi trong scope | Theo workflow được phép | Chỉ khi nhiệm vụ yêu cầu | Chỉ theo lệnh release/policy hợp lệ |
| Privacy reviewer | Thẩm định quyền và mục đích, quyền xem tùy need-to-know | Tham gia review | Không mặc định được xuất hết | Không tự quyết định ngoài thẩm quyền |
| Support agent | Chỉ phần cần cho ticket của mình | Không mặc định | Không mặc định | Không |
| Data engineer | Thao tác kỹ thuật được giao, tránh đọc nội dung không cần | Không tự quyết định căn cứ | Không qua đường không được duyệt | Job phải tôn trọng guard |
| External counsel/vendor | Theo scope, hợp đồng, quyền và an toàn | Theo vai trò được ủy quyền | Có điều kiện cụ thể | Không tự xử lý khi chưa có chỉ dẫn |

Đây là **phân công minh họa**. Một tổ chức phải xác định vai trò phù hợp, tính bí mật nghề nghiệp, nghĩa vụ tiết lộ và phân tách nhiệm vụ khi áp dụng.

### 7.3. Hạn chế xử lý và tách dữ liệu vận hành

Khi một hồ sơ đang được bảo toàn:

- Có thể cần **giữ phiên bản gốc** không đổi trong khu vực bảo toàn.
- Hệ thống vận hành vẫn có thể cần bản đã sửa để cung cấp dịch vụ đúng.
- Không trộn bản chứng cứ bất biến với bản hiển thị hiện hành mà không có lịch sử version.
- Không dùng dữ liệu chỉ còn được giữ vì hold để tiếp tục phân tích hành vi hoặc gửi marketing.
- Nếu một hoạt động xử lý khác cũng hợp lệ, phải đánh giá **riêng mục đích và quyền của hoạt động đó**.

### 7.4. Thay đổi vai trò và hết hợp đồng

Nhân viên chuyển đội/nhà thầu hết nhiệm vụ không tự được giữ quyền đọc chứng cứ chỉ vì họ từng tham gia matter. Cần:

- Thay custodian hoặc owner khi hợp lệ.
- Thu hồi app-local roles, nhóm, session/token, quyền export và vendor accounts không còn cần.
- Đảm bảo người thay thế có quyền đúng scope để thực hiện nghĩa vụ còn hiệu lực.
- Giữ audit của chính thao tác chuyển giao theo mục đích và retention riêng.

## 8. Vòng đời legal hold từ lúc phát hiện đến khi giải phóng

### 8.1. Các trạng thái minh họa

| State | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| **CANDIDATE** | Có sự kiện cần đánh giá, chưa có quyết định giữ | Triage/authority review |
| **REVIEWING** | Đang xác minh căn cứ, nguồn và scope | Quyết định có thẩm quyền |
| **APPROVED** | Phạm vi và lý do đã được phê duyệt, chưa chắc mọi hệ thống đã áp dụng | Khởi tạo và phân phối task |
| **ENFORCING** | Đang thiết lập chặn purge/overwrite và bảo toàn | Chờ confirmation/verification từng nơi |
| **ACTIVE_VERIFIED_IN_SCOPE** | Các control trọng yếu đã được xác minh trong scope nêu rõ | Review định kỳ/thay đổi scope |
| **PARTIALLY_APPLIED** | Một số nguồn/bên nhận chưa áp dụng hoặc chưa kiểm được | Escalate, biện pháp tạm, đối soát |
| **SCOPE_REVIEW** | Matter hoặc dữ liệu liên quan thay đổi | Phê duyệt phạm vi mới |
| **RELEASE_REVIEW** | Xem căn cứ đã chấm dứt hoặc cần thu hẹp | Quyết định release/continue |
| **RELEASED** | Hold không còn ngăn xóa theo phạm vi được quyết định | Re-evaluate tất cả điều kiện còn lại |
| **POST_RELEASE_DISPOSITION** | Xóa, trả, hạn chế hoặc tiếp tục lưu theo căn cứ khác | Kiểm chứng, bằng chứng |
| **CLOSED_VERIFIED** | Hoàn tất trong phạm vi có evidence | Reopen nếu phát hiện lỗi hoặc case mới |

“CLOSED_VERIFIED” không nên có nghĩa mọi bản backup, thiết bị offline và hệ thống chưa phát hiện đều được bảo đảm tuyệt đối. Phải ghi **scope và giới hạn kiểm chứng**.

### 8.2. Sơ đồ vòng đời

~~~~mermaid
flowchart TD
    A[Trigger: dispute, order, obligation] --> B[Verify source and authority]
    B --> C{Grounds & scoped necessity established?}
    C -->|No| D[Normal retention / rights workflow]
    C -->|Pending| E[Authorized urgent triage with review]
    C -->|Yes| F[Approve scoped hold]
    F --> G[Map custodians, records, replicas and vendors]
    G --> H[Enforce no-delete/no-destructive-overwrite guard]
    H --> I[Confirm and test effective preservation]
    I --> J{All critical scoped systems verified?}
    J -->|No| K[Pending: escalate, compensating controls]
    K --> I
    J -->|Yes| L[Active; restrict access and review triggers]
    L --> M{Grounds / scope changed?}
    M -->|Scope expands or narrows| F
    M -->|Still active| L
    M -->|No further hold basis| N[Authorized release]
    N --> O[Re-evaluate other retention / rights / exceptions]
    O --> P[Disposition: delete, restrict, return or retain lawfully]
    P --> Q[Verify within inventory and record evidence]
    E --> B
~~~~

### 8.3. Những lỗi quản trị thường gặp

- Người vận hành đánh dấu ACTIVE trước khi job xóa ở một hệ thống đã dừng.
- Không có danh sách custodian hoặc tài sản nên hold chỉ tác động vào bảng chính.
- Hệ thống vendor không nhận thông báo về việc bảo toàn trong scope đã thẩm định.
- Quyền của cá nhân bị bác tự động toàn bộ, kể cả dữ liệu không thuộc hold.
- Không xem xét định kỳ; matter kết thúc nhiều tháng nhưng hold còn treo.
- Release hold tự động xóa ngay cả dữ liệu phải giữ theo nghĩa vụ khác.
- Admin gỡ cờ hold trong database không có phê duyệt/audit.
- Data clone hoặc export để thu thập chứng cứ không có vòng đời, bị truy cập rộng.

## 9. Vai trò, thẩm quyền và phân tách nhiệm vụ

### 9.1. Các bên tham gia

| Chủ thể | Trách nhiệm điển hình |
| --- | --- |
| **Legal/authorized matter owner** | Đánh giá căn cứ, phạm vi, điều kiện và quyết định release theo thẩm quyền |
| **Records management** | Liên kết lịch giữ, loại bản ghi, workflow bảo toàn và xử lý sau release |
| **Privacy/DPO hoặc đầu mối phù hợp** | Đánh giá data subjects, quyền, purpose, minimization và rủi ro |
| **Business/data owner** | Xác định hệ thống, record, nghĩa vụ nghiệp vụ và phạm vi liên quan |
| **Engineering/Platform** | Thực thi guard, snapshot/versioning, queue/cache, đối soát trạng thái |
| **Security/IAM** | Quyền truy cập, integrity, audit, sự cố và thay đổi đặc quyền |
| **Vendor/Procurement owner** | Chỉ dẫn và xác nhận với processor/subprocessor trong phạm vi |
| **DSAR/Customer operations** | Tiếp nhận, phản hồi quyền với kết quả thật và điều kiện đúng |
| **Assurance/Reviewer** | Kiểm tra bằng chứng, drift, kết quả sau release và finding |
| **Approver** | Chấp thuận theo quy định về thẩm quyền, không tự là người thực thi mọi bước |

Không có RACI duy nhất cho mọi tổ chức. Quan trọng là **người tạo yêu cầu, người phê duyệt căn cứ, người thay đổi control và người kiểm chứng** có thẩm quyền rõ, nhất là khi một cá nhân có xung đột lợi ích trong tranh chấp.

### 9.2. Mẫu RACI

| Hoạt động | Legal | Privacy | Records | System owner | IAM/Security |
| --- | --- | --- | --- | --- | --- |
| Nhận diện nghĩa vụ/căn cứ hold | Chủ trì | Tham gia | Tham gia | Cung cấp thực tế | Khi cần |
| Phê duyệt danh mục record | Chủ trì | Đánh giá minimization | Xác nhận record classes | Xác định nguồn | Đánh giá bảo vệ |
| Tạo và lan truyền hold | Quyết định | Review | Điều phối | Thực thi | Bảo vệ control |
| Giữ integrity và ngăn purge | Yêu cầu chứng cứ | Review quyền | Quản lý lifecycle | Thực thi kỹ thuật | Audit/giám sát |
| Xử lý yêu cầu quyền | Đánh giá ngoại lệ | Chủ trì privacy workflow | Đối chiếu retention | Cung cấp data map | Truy cập an toàn |
| Review/release hold | Quyết định | Review | Thẩm định disposition | Thực thi | Xác minh |
| Xử lý finding/sự cố | Xác định nghĩa vụ | Đánh giá tác động | Đối soát | Khắc phục | Điều tra |

### 9.3. Chỉ dẫn tới người giữ dữ liệu (custodian notices)

Trong một số hoàn cảnh, người có thẩm quyền có thể cần chỉ dẫn tới custodian rằng một số dữ liệu liên quan **không được xóa hoặc sửa phá hủy**. Nội dung nên:

- Xác định phạm vi đủ để người nhận tuân thủ.
- Giải thích những loại tài liệu/channels nào phải giữ, không diễn giải rộng thành toàn bộ dữ liệu.
- Có đầu mối hỏi khi gặp trường hợp khó.
- Có hướng dẫn bảo vệ bí mật và quyền truy cập.
- Không phát tán chi tiết tranh chấp hoặc hồ sơ nhạy cảm tới nhóm không cần biết.
- Có phiên bản, thời điểm và cách xác nhận đã nhận trong điều kiện cần.

Custodian acknowledgement **không thay kiểm chứng** rằng job xóa, cloud lifecycle rule hay vendor thực sự đang bảo toàn dữ liệu trong phạm vi.

## 10. Đánh giá định kỳ, thu hẹp và kết thúc hold

### 10.1. Vì sao hold dễ thành “vĩnh viễn”?

Hệ thống tạo hold thường có nút **Activate**, nhưng không có owner xử lý:

- Matter đã đóng nhưng hold không nhận event release.
- Người yêu cầu hold nghỉ việc, không có kế nhiệm.
- Hệ thống không biết dữ liệu nào thuộc hold nên không dám xóa.
- Một hold mới chồng lên hold cũ.
- Vendor chỉ nhận thông báo đặt hold, không có workflow gỡ.
- Hồ sơ được giữ ngoài retention thông thường mà không còn review.

Hậu quả là **tích lũy dữ liệu, nguy cơ truy cập và khó thực hiện quyền**, dù mục đích ban đầu đã kết thúc.

### 10.2. Trigger review thay vì một hạn pháp lý giả định

Review có thể được kích hoạt khi:

- Có quyết định/lệnh mới làm thay đổi phạm vi.
- Tranh chấp chuyển giai đoạn hoặc kết thúc.
- Cơ quan có thẩm quyền sửa/rút yêu cầu.
- Thay đổi trách nhiệm owner/custodian.
- Phát hiện một bản dữ liệu thừa hoặc không liên quan.
- Có DSAR hoặc yêu cầu chỉnh sửa/hạn chế ảnh hưởng.
- Một hệ thống, vendor hoặc vùng lưu thay đổi.
- Đến kỳ rà soát **do chính sách hợp lệ của tổ chức xác định**.

Không tự bịa **một thời hạn “chuẩn”** cho mọi hold. Dù vậy, hold phải có **cơ chế được xem lại**, owner và quyết định ghi nhận.

### 10.3. Thu hẹp hold

Không phải chỉ có trạng thái ON/OFF. Trong một matter có thể:

- Giảm thời kỳ dữ liệu cần giữ.
- Bỏ một nhóm custodian đã chứng minh không liên quan.
- Giữ bản điểm và lịch sử chỉnh điểm nhưng không cần giữ cả log thiết bị.
- Bỏ một vendor khỏi scope sau khi xác minh họ không nắm dữ liệu liên quan.
- Thay mục đích bảo toàn và phê duyệt scope mới khi có sự kiện có căn cứ.

Việc thu hẹp giảm rủi ro và chi phí bảo vệ dữ liệu. Nhưng không được tự xóa một bản chứng cứ khi vẫn đang có nghĩa vụ giữ theo căn cứ khác.

### 10.4. Hold release khác lệnh xóa tức thời

Sau release, hệ thống phải **tính lại quyết định disposition hiện hành**:

| Trường hợp sau release | Hành động cần xét |
| --- | --- |
| Không còn mục đích/nghĩa vụ giữ và lịch/xử lý quyền yêu cầu xóa | Đưa vào workflow xóa theo điều kiện phù hợp, kiểm chứng |
| Còn nghĩa vụ retention độc lập | Tiếp tục giữ phần cần, giới hạn mục đích và quyền |
| Vẫn có hold khác giao nhau | Chỉ release phần không còn bị hold khác ràng buộc |
| Có yêu cầu sửa đang chờ | Áp dụng đúng quyền/điều kiện, bảo vệ lịch sử chứng cứ nếu cần |
| Bản ở backup không thể xóa chọn lọc ngay | Quản trị theo plan/retention/restore controls đã thẩm định |
| Vendor vẫn giữ bản liên quan | Yêu cầu xử lý và đối soát theo trách nhiệm/thỏa thuận |
| Bản export ngoài quản lý | Ghi giới hạn, biện pháp phù hợp; không hứa thu hồi hoàn toàn |

**Kết thúc legal hold không mặc nhiên làm phát sinh quyền tiếp tục giữ dữ liệu**, cũng không tự đồng nghĩa mọi bản phải xóa ngay mà không đánh giá các căn cứ khác.

## 11. Xử lý yêu cầu xóa khi có legal hold

### 11.1. Vì sao không được dùng “hold” để từ chối toàn bộ DSAR?

Một yêu cầu xóa có thể bao gồm nhiều loại dữ liệu:

- Hồ sơ tài khoản và liên hệ.
- Tiến độ khóa học, điểm và bài nộp.
- Cookie, quảng cáo và dữ liệu quan sát.
- Ticket hỗ trợ và chat.
- Email/thông báo, vendor delivery records.
- Audit và dữ liệu an toàn thông tin.
- Bản đã xuất, analytics và backup.

Một legal hold chỉ có thể áp dụng **đúng dữ liệu, thời kỳ và mục đích được thẩm định**, không tự mở rộng đến mọi loại dữ liệu vì cùng thuộc một account.

Tương tự, nếu một phần bản ghi phải được giữ vì nghĩa vụ khác, đó là **ngoại lệ cần ghi riêng**, không nên đánh dấu tất cả là legal hold.

### 11.2. Quy trình phân loại từng tập dữ liệu

| Bước | Câu hỏi | Kết quả có thể |
| --- | --- | --- |
| **Xác minh yêu cầu** | Người yêu cầu/đại diện có quyền theo điều kiện áp dụng? | Verified / cần thêm thông tin |
| **Xác định hệ thống** | Có dữ liệu ở những dataset/vendor nào? | Data map đầy đủ trong scope có thể phát hiện |
| **Xác định quyền/ngoại lệ** | Những tập nào được/yêu cầu xóa, tập nào còn nghĩa vụ giữ? | Rule theo dataset và căn cứ |
| **Đối chiếu active holds** | Bản ghi nào thuộc hold đã được phê duyệt? | Scope intersection thay vì blanket flag |
| **Quyết định hành động** | Xóa, hạn chế, giữ, sửa, chờ hay yêu cầu hỗ trợ? | Decision có owner và lý do |
| **Thực thi/đối soát** | Những hệ thống nào đã làm, chưa làm, báo lỗi? | Task states, retry, evidence |
| **Phản hồi** | Có thể thông báo điều gì trong phạm vi luật cho phép? | Trình bày trung thực và phù hợp |
| **Theo dõi sau hold** | Khi release cần xử lý tiếp những dữ liệu nào? | Pending disposition được nối lại |

Không phải mọi yêu cầu sẽ được giải quyết cùng nội dung thông báo. **Lượng thông tin được công bố về matter hoặc hold** cần được đánh giá theo quyền, bí mật, nghĩa vụ và các ngoại lệ cụ thể.

### 11.3. Ví dụ ma trận quyết định trên một learner

| Nhóm dữ liệu của A | Có liên quan tranh chấp điểm? | Quyết định giả định đã thẩm định |
| --- | --- | --- |
| Bài thi ngày X và lịch sử chấm | Có | Bảo toàn đúng phiên bản cần thiết, giới hạn quyền dùng |
| Rubric của lần chấm ngày X | Có | Giữ bản/version để giải trình |
| Audit thay đổi điểm ngày X | Có thể | Giữ các entries liên quan, giảm log thừa |
| Bài khác không liên quan | Chưa chứng minh | Xử lý yêu cầu xóa theo điều kiện riêng |
| Dữ liệu tương tác quảng cáo | Không | Không gắn hold chỉ vì cùng account |
| Ticket đã trao đổi về tranh chấp | Có thể | Legal/records owner đánh giá đúng nội dung |
| Thông tin thanh toán | Mục đích khác | Xét nghĩa vụ lưu riêng, không tự là hold |
| Dữ liệu gửi OCR | Tùy tài liệu | Xem processor/vender có bản thuộc scope hay không |
| Backup trước tranh chấp | Có thể chứa dữ liệu | Đánh giá bảo toàn, restore và khả năng xử lý |

**Tất cả quyết định trong bảng là ví dụ giả định**; không dùng chúng làm kết luận pháp lý cho một hồ sơ thực.

### 11.4. Hold và rút đồng ý

Nếu một hoạt động xử lý dựa trên đồng ý và người dùng rút đồng ý theo điều kiện áp dụng, việc rút không mặc nhiên giải quyết mọi hoạt động đã/đang được xử lý theo **những căn cứ hoặc nghĩa vụ khác**. Nhưng cũng không có nghĩa có thể dùng hold để tiếp tục mọi xử lý vốn chỉ được phép khi có đồng ý.

Cần tách:

- **Giữ chứng cứ thuộc hold hợp lệ** cho mục đích được thẩm định.
- **Ngừng những xử lý phụ thuộc đồng ý** khi điều kiện rút có hiệu lực.
- **Phản hồi yêu cầu quyền** và điều phối bên nhận khi phù hợp.
- **Tiếp tục đánh giá retention** cho các tập dữ liệu khác.

### 11.5. Khi yêu cầu xóa được nhận trước khi hold có hiệu lực

Thứ tự thời điểm có thể tạo xung đột:

1. Người học yêu cầu xóa lúc T1.
2. Job deletion được lên lịch T2.
3. Đơn vị có thẩm quyền phê duyệt hold lúc T3.
4. Job thực thi lúc T4.

Không có một đáp án kỹ thuật “luôn ưu tiên hold” thay được việc đánh giá **căn cứ, thời điểm phát sinh nghĩa vụ và hoạt động đã xảy ra**. Về kiến trúc, cần **cơ chế kiểm tra trạng thái cuối tại điểm purge** và giữ dấu thời điểm để người có thẩm quyền giải quyết xung đột đúng.

### 11.6. Không ghi sai trạng thái phản hồi

Một thông báo “đã xóa dữ liệu” có thể gây hiểu lầm nếu:

- Bản thi và lịch sử chấm vẫn đang hold hợp lệ.
- Vendor mới xác nhận đã nhận yêu cầu.
- Backup chỉ có thể xử lý theo vòng đời và restore controls phù hợp.
- Một số bản vẫn giữ vì nghĩa vụ retention độc lập.

Phản hồi nên **phù hợp với quyền được thực hiện và những thông tin có thể công bố**, đồng thời ghi hồ sơ nội bộ về tập đã xóa, tập được giữ, căn cứ và phần pending. Không tự tiết lộ bí mật matter nếu quy định áp dụng không cho phép.

## 12. Nhiều hold chồng nhau và nhiều căn cứ giữ

### 12.1. Một bản ghi có thể chịu nhiều ràng buộc

Ví dụ cùng bản chấm bài có thể:

- Thuộc hold H-01 phục vụ tranh chấp điểm.
- Thuộc hold H-02 liên quan một yêu cầu khác.
- Vẫn có thời hạn lưu bắt buộc theo quy tắc hồ sơ riêng.
- Có yêu cầu xóa từ người học.
- Có trạng thái hạn chế xử lý cho mục đích khác.

Không nên lưu một boolean legal_hold=true duy nhất rồi không biết **ai đang giữ, vì sao và khi nào có thể bỏ**.

### 12.2. Mô hình nhiều hold

~~~~text
Data record R
  - retention_rule_ref: RET-GRADE-01
  - holds:
      H-01 -> matter M-01, scope GRADE_A, status ACTIVE
      H-02 -> matter M-02, scope GRADE_A, status ACTIVE
  - rights_decisions:
      deletion_request D-01 -> pending scoped disposition
  - access_rules:
      normal_use: restricted per purpose
      preservation_read: approved custodians only
~~~~

Khi H-01 được release, R **vẫn không được xóa nếu H-02 hoặc căn cứ giữ khác còn có hiệu lực**. Khi mọi hold được release, R vẫn phải xét schedule, rights và legal obligations.

### 12.3. Quyết định xóa như một tập điều kiện

Một cách mô hình hóa là:

\[
\text{EligibleForDeletion}(r,t) = \text{DeletionDue}(r,t) \land \neg \text{ActiveApplicableHold}(r,t) \land \neg \text{OtherApplicableRetention}(r,t)
\]

Đây chỉ là công thức **logic minh họa**, không đầy đủ mọi ngoại lệ và không thay quyết định theo pháp luật. Thực tế có thể còn điều kiện đối với loại dữ liệu, mục đích, xác minh subject, legal restrictions và các bước xử lý đặc biệt.

### 12.4. Hold mới không mở rộng hold cũ một cách vô hình

Khi phát sinh matter mới:

- Tạo **case reference/approval riêng**, không ghi đè thông tin matter cũ.
- Đối chiếu overlap để giảm duplicate data copies.
- Mỗi hold có owner, scope, quyền và trigger review.
- Hủy một hold chỉ hủy **ràng buộc tương ứng**.
- Những thay đổi ảnh hưởng bản dữ liệu không thuộc hai hold phải có quyết định riêng.

### 12.5. Thực thi với snapshot bất biến

Nếu bản bảo toàn là object immutable, một hold release **không tự gỡ cơ chế lưu bắt buộc độc lập** hay thay đổi WORM/compliance lock nằm dưới hạ tầng. Những cơ chế immutable có thể có điều kiện khác nhau về thay đổi retention và xóa.

Cần hiểu:

1. Loại immutable mode được cấu hình.
2. Ai có thể cập nhật/chấm dứt trong giới hạn thiết kế?
3. Điều kiện pháp lý/hợp đồng và thời hạn đã được thẩm định.
4. Cách xử lý hold khi không thể rút ngắn khóa kỹ thuật.
5. Bằng chứng và risk decision đối với phần bị giữ lâu hơn cần thiết.

**Không bật immutable lock quá dài chỉ vì “cho chắc”.** Một thiết kế không cho xóa đúng lúc có thể tạo privacy risk mới.

## 13. Thiết kế kiến trúc ngăn xóa nhầm và giữ quá mức

### 13.1. Các thành phần logic

~~~~mermaid
flowchart TB
    AUTH[Legal/records authority] --> CASE[Hold case registry and approvals]
    CASE --> SCOPE[Scoped policy: subjects, assets, time, action]
    SCOPE --> GOV[Retention + rights decision engine]
    GOV --> DB[(Transactional DB)]
    GOV --> OBJ[(Object/version store)]
    GOV --> AUD[Audit/evidence repository]
    GOV --> V[Vendor task coordination]
    SCHED[Scheduled deletion jobs] --> GATE{Final destructive-action gate}
    DSAR[Rights workflow] --> GOV
    GATE --> GOV
    GOV --> GATE
    GATE -->|Authorized delete| PURGE[Delete/limit per system]
    GATE -->|Applicable hold or unknown| PEND[Do not destroy; review/escalate]
    CASE --> REVIEW[Periodic/signal-based case review]
    REVIEW --> RELEASE[Authorized release/scope change]
    RELEASE --> GOV
    PURGE --> RECON[System/vendor reconciliation]
    DB --> RECON
    OBJ --> RECON
    V --> RECON
    RECON --> AUD
~~~~

Sơ đồ là **một mô hình tham khảo**. Không phải mọi tổ chức cần một dịch vụ tập trung. Nhưng các control phải cùng tôn trọng **quyết định hiện hành** và có dấu kiểm chứng trong các đường xóa.

### 13.2. Final destructive-action gate

Một job xóa có thể chạy theo batch và đọc danh sách bản ghi đến hạn nhiều giờ trước khi thực thi. Nếu hold được đặt trong khoảng giữa, việc dựa vào snapshot danh sách cũ có thể phá hủy chứng cứ.

Trước thao tác phá hủy cần:

1. Xác định principal/service account và scope.
2. Kiểm tra record ID, dataset, tenant và phiên bản.
3. Truy vấn **căn cứ giữ/hold hiện hành** từ nguồn đáng tin cậy.
4. Kiểm tra có nhiều hold, retention rule và rights decision cùng áp dụng không.
5. Nếu chưa thể xác minh trạng thái cần thiết, **không tự cho phép xóa phá hủy dữ liệu có rủi ro**, chuyển tuyến xử lý sự cố đúng thẩm quyền.
6. Ghi kết quả điều kiện đã xét mà không log full payload.
7. Thực thi idempotent và đối soát sau tác vụ.

### 13.3. Không dùng cache hold vô hạn

Một cache hold_state có thể stale. Kỹ thuật cần cân nhắc:

- Policy/hold version tăng khi activate/release/scope change.
- Invalidation và bound TTL theo mức rủi ro.
- Kiểm tra lại state ở các thao tác xóa/overwrite/retention-lock quan trọng.
- Định nghĩa fail-safe khi policy service mất kết nối.
- Test race giữa delete job và event thay đổi hold.
- Tránh cached ALLOW_DELETE tiếp tục có hiệu lực sau khi hold đã áp dụng.

### 13.4. Không chỉ “ẩn nút xóa”

Những đường phá hủy dữ liệu có thể bao gồm:

| Đường | Rủi ro |
| --- | --- |
| UI Delete Account | Chỉ một trong nhiều nguồn thao tác |
| REST/GraphQL DELETE API | Có thể bypass UI và policy frontend |
| SQL DELETE/TRUNCATE | DBA/script có quyền trực tiếp |
| Object lifecycle expiry | Xóa tự động không qua application API |
| TTL tại cache/queue | Giải phóng/bỏ sự kiện khỏi hệ thống bất đồng bộ |
| Data warehouse retention job | Xóa/overwrite các bảng dẫn xuất |
| Backup rotation | Mất snapshot có thể thuộc scope bảo toàn |
| Migration/compaction | Có thể làm mất lịch sử version hoặc trạng thái |
| Vendor default retention | Bên nhận purge bản mà source cần giữ |
| CI/test cleanup | Xóa dữ liệu bị copy sang môi trường ngoài kiểm soát |

Control cần được áp dụng hoặc đối soát **ở những đường thực sự có thể hủy dữ liệu liên quan**, không chỉ một nút người dùng.

### 13.5. Làm sao tránh giữ cả dữ liệu không liên quan?

Nếu hệ thống có broad TTL policy theo bảng, nhưng chỉ một số record đang hold:

- Thiết kế guard theo record/partition nếu phù hợp.
- Tách các bản phải bảo toàn vào lưu trữ được phê duyệt với quyền chặt.
- Cho phần không liên quan tiếp tục xóa theo điều kiện.
- Dùng hold references thay vì copy toàn bộ bảng.
- Phát hiện xu hướng scope tăng ngoài nhu cầu.
- Có lộ trình thu nhỏ hold khi hạ tầng không hỗ trợ granularity đủ.

**Ngăn xóa nhầm và ngăn giữ quá mức là hai mục tiêu đồng thời.**

## 14. Tính toàn vẹn và chain of custody của chứng cứ

### 14.1. Chứng cứ phải đáng tin và bảo vệ quyền riêng tư

Khi bảo toàn một bản ghi kỹ thuật, cần có khả năng mô tả:

- Dữ liệu có nguồn từ đâu, ai/cái gì tạo ra?
- Thời điểm tạo, thu thập, snapshot và các thay đổi?
- Cách xác định đúng phiên bản trong matter?
- Ai được truy cập, sao chép, giải mã, xuất hoặc sửa?
- Có kiểm tra tính toàn vẹn và phát hiện thay đổi?
- Dữ liệu có bị thêm thông tin hoặc gộp từ nguồn không tin cậy?
- Những thông tin không liên quan có thể được giảm/che khi cung cấp mà không sửa bản gốc cần bảo toàn không?

### 14.2. Integrity hash: có ích nhưng không đủ

Hash của một object có thể giúp phát hiện việc nội dung thay đổi giữa hai thời điểm kiểm tra. Tuy nhiên:

- Hash không xác minh tự thân **ai tạo bản gốc hoặc nguồn đã đáng tin**.
- Hash không thay chữ ký/thuộc tính xác thực phù hợp nếu điều kiện yêu cầu.
- Hash không cho biết ai đã xem, copy hoặc gửi bản tới vendor.
- Hash cần liên kết **algorithm, file version, thời điểm, source ref và quy trình thu thập**.
- Bản ghi evidence và khóa/chữ ký nếu dùng phải được bảo vệ.

### 14.3. Chain of custody mẫu

| Thành phần | Nội dung cần ghi ở mức phù hợp |
| --- | --- |
| **Matter and evidence ID** | Tham chiếu an toàn, tránh đưa full hồ sơ vào tên |
| **Source** | Hệ thống, bản ghi/object/version liên quan |
| **Collection** | Mục đích, căn cứ đã thẩm định, actor và phương thức |
| **Integrity** | Digest/verification result và giới hạn công cụ |
| **Location** | Nơi giữ bản gốc và bản bảo toàn |
| **Access** | Actor, action, thời điểm, scope và approval khi cần |
| **Change/transfer** | Thao tác được cho phép, bên nhận, mục đích, kết quả |
| **Release/disposition** | Quyết định, căn cứ khác, action và bằng chứng đóng |

Không ghi **toàn bộ nội dung chứng cứ** vào audit chung. Nếu cần giữ bản nội dung, phải bảo vệ tập đó như một dataset riêng theo mức nhạy cảm.

### 14.4. Tránh dùng bảng chứng cứ để bỏ quản trị dữ liệu cá nhân

“Evidence vault” không phải nơi bỏ qua:

- Data classification và quyền truy cập.
- Purpose limitation.
- Kiểm soát chia sẻ và transfer.
- Mốc review/release.
- Retention của chính bản chứng cứ và các bản export.
- Rights assessment và ngoại lệ có căn cứ.

Nếu vault dùng dịch vụ cloud hoặc nhà cung cấp khác vùng, **đó cũng là data flow phải thẩm định**.

## 15. Nhà cung cấp, subprocessor và chia sẻ chứng cứ

### 15.1. Khi dữ liệu nằm ngoài tổ chức

Một LMS có thể thuê:

- SaaS ticketing cho trao đổi khiếu nại.
- Cloud storage và backup provider.
- OCR provider cho chứng từ.
- Email/sms provider.
- Analytics hoặc BI vendor.
- AI assistant hoặc speech-to-text vendor.
- External counsel/eDiscovery service khi cần theo điều kiện cụ thể.

Một hold có thể phải xác định **bản nào, vendor nào, vai trò nào và hoạt động nào** thuộc phạm vi. Không mặc định một email gửi vendor là đã đặt hold ở mọi subprocessor.

### 15.2. Vendor acknowledgement và effective preservation

| State | Ý nghĩa | Bằng chứng tối thiểu cần xem |
| --- | --- | --- |
| **Instruction prepared** | Có chỉ dẫn chưa gửi | Scope và người phê duyệt |
| **Sent** | Đã gửi qua kênh được duyệt | Destination, thời điểm, message ref |
| **Acknowledged** | Vendor xác nhận đã nhận | Đúng đối tác/tài khoản và phạm vi |
| **Implementation claimed** | Vendor nói đã áp dụng hold | Kết quả theo hệ thống/bản dữ liệu |
| **Verified in agreed scope** | Được đối soát với phương pháp có thể áp dụng | Evidence trong phạm vi và giới hạn rõ |
| **Pending/failed** | Chưa áp dụng, chưa xác minh hoặc lỗi | Owner, rủi ro, biện pháp và follow-up |

Một HTTP 200/202 không tự chứng minh backup, log hoặc tất cả subprocessor của vendor đã ngừng purge đúng scope.

### 15.3. Legal hold không tự cho phép vendor dùng dữ liệu cho mục đích mới

Nếu vendor được giao bảo toàn bản chứng cứ, không tự vì thế được:

- Kết hợp hồ sơ để cải thiện mô hình AI.
- Tạo bộ dữ liệu thương mại.
- Giao thêm cho subprocessor ngoài điều kiện được duyệt.
- Cho mọi nhân viên vendor xem.
- Giữ vô thời hạn mọi bản copy/diagnostic.

Vai trò bên nhận, chỉ dẫn, hợp đồng, nơi xử lý, retention, nghĩa vụ thông báo và quyền của chủ thể phải được xem theo luật áp dụng.

### 15.4. Chấm dứt hợp đồng trong thời gian hold

Khi thay vendor:

1. Xác định có bản dữ liệu thuộc hold hợp lệ hay không.
2. Xác định quyền/ nghĩa vụ chuyển, bảo toàn, trả hoặc lưu của mỗi bên.
3. Thiết kế kênh bàn giao bảo mật và chain of custody phù hợp.
4. Không chuyển nguyên database nếu chỉ vài bản cần thiết.
5. Đối soát vendor cũ đã xử lý phần không cần giữ/được phép xóa theo thỏa thuận.
6. Vô hiệu credential, webhook, scheduled export và quyền truy cập không còn cần.
7. Ghi rõ những bản vẫn phải giữ theo căn cứ khác và thời điểm review.

Không xóa chứng cứ đang có nghĩa vụ giữ chỉ vì hợp đồng vendor hết; cũng không gia hạn mọi quyền của vendor chỉ vì còn một tài liệu cần bảo toàn.

## 16. Legal hold trong hệ thống nhiều tenant và nhiều khu vực

### 16.1. Ranh giới tenant không bị loại bỏ

Một tranh chấp liên quan đến người học A ở Trường X không tự cho nhân viên hoặc luật sư truy cập hồ sơ toàn bộ Trường Y. Hold scope phải gắn:

- Tenant/cơ sở đào tạo và quan hệ chính xác.
- Data subject và custodian khi thích hợp.
- Dataset và thời kỳ liên quan.
- Purpose và authority của matter.
- Các quyền xem/cung cấp chứng cứ đã được thẩm định.

### 16.2. Bản ghi chung nhiều subject

Một bài thi nhóm, chat lớp hoặc email thread có thể chứa dữ liệu của nhiều người. Không được tự suy luận:

- Toàn bộ dữ liệu mọi người đều phải bị hold.
- Có thể xóa một phần bất kỳ mà không ảnh hưởng integrity chứng cứ.
- Người học yêu cầu xóa thì có quyền làm thay đổi mọi nội dung của người khác.

Phải xét **tính cần thiết, khả năng tách dữ liệu, yêu cầu bảo toàn, quyền của các cá nhân khác và phương pháp cung cấp bản đã che khi phù hợp**.

### 16.3. Chuyển dữ liệu xuyên biên giới trong hoạt động hold

Nếu cần gửi chứng cứ cho nhà cung cấp eDiscovery hoặc counsel ở nước khác, đó có thể tạo một luồng truyền/chia sẻ mới. Phải:

- Xác định **mục đích, nhóm dữ liệu, người nhận, địa điểm, quyền và điều kiện áp dụng**.
- Cân nhắc giảm bản không liên quan và bảo vệ nội dung.
- Áp dụng kiểm soát chuyển dữ liệu, quyền truy cập và retention phù hợp.
- Quản trị bản sao phát sinh và người được phép xử lý.
- Không cho rằng nhãn “legal evidence” tự miễn điều kiện chuyển dữ liệu.

Các khung pháp lý khác nhau có cách xác định transfer, nghĩa vụ và cơ chế bảo đảm khác nhau; cần thẩm định **tại thời điểm thực hiện**.

### 16.4. Case tranh chấp xuyên tenant

Nếu một giảng viên dạy ở hai trường hoặc học viên chuyển trường, một matter có thể liên quan nhiều tenant. Khi đó:

- Xác minh vai trò, thẩm quyền và phạm vi của từng bên.
- Tránh merge dữ liệu bằng email trùng nhau.
- Dùng record references có quyền và case-scoped search.
- Không mở quyền warehouse đa tenant chỉ vì case cần so sánh vài bản.
- Cân nhắc bản chứng cứ đã giảm hoặc tổng hợp khi đáp ứng mục đích.

## 17. Policy-as-code: mô tả hold và ngoại lệ xóa

### 17.1. Mẫu YAML cho hồ sơ hold

~~~~yaml
preservation_hold:
  hold_ref: HOLD-DEMO-005
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  matter:
    matter_ref: grade-dispute-demo-07
    matter_type: disputed_assessment
    authority_review_ref: pending
    purpose: preserve_relevant_grade_evidence
  ownership:
    requesting_owner: pending
    legal_authority_approver: pending
    privacy_reviewer: pending
    records_custodian: pending
    system_owners: pending
  subjects:
    tenant_refs:
      - tenant-demo-school-a
    learner_refs:
      - learner-demo-a
    other_persons_review: required_if_present_in_records
  scope:
    allowed_data_categories:
      - assessment_submission_version
      - grading_decision_history
      - applicable_rubric_version
      - related_grade_change_audit
    excluded_unless_separately_approved:
      - unrelated_courses
      - marketing_activity
      - raw_device_telemetry
      - unrelated_support_tickets
    start_time_ref: event_window_start_pending
    end_time_ref: event_window_end_pending
    source_systems:
      - assessment_service
      - grade_audit_repository
      - scoped_object_storage
    derived_data_mapping: pending
    vendor_mapping: pending
    backup_scope: pending_review
  preservation_actions:
    prevent_scoped_hard_delete: true
    prevent_destructive_overwrite: true
    require_version_integrity: true
    broad_freeze_of_entire_tenant: false
    allow_ordinary_use_outside_hold: subject_to_independent_policy
  access:
    preserve_and_read_scope: approved_matter_custodians_only
    export_requires_separate_approval: true
    evidence_audit_minimization: required
    cross_tenant_access: denied_by_default
  lifecycle:
    effective_at: pending_approval
    review_trigger:
      - matter_status_changed
      - legal_instruction_changed
      - related_data_subject_request
      - system_or_vendor_migration
      - scheduled_review_per_approved_policy
    automatic_release_without_authority: false
    release_approver: pending
    post_release_retention_recalculation: required
    post_release_disposition: pending
  verification:
    primary_delete_gate: pending
    object_lifecycle_rule: pending
    queue_and_retry: pending
    related_vendor_tasks: pending
    restore_and_rights_replay: pending
    negative_and_positive_tests: pending
  release_decision: NO_GO_UNTIL_AUTHORIZED_AND_VERIFIED
~~~~

**Đây là mẫu giả định không có hiệu lực.** Dấu pending có nghĩa cần xác minh/duyệt; không được dùng cấu hình này như bằng chứng đã có legal hold hoặc đã bảo toàn đúng yêu cầu.

### 17.2. Mẫu YAML ngoại lệ xóa độc lập

~~~~yaml
deletion_exception:
  exception_ref: EX-DEMO-018
  version: draft-v1
  status: REVIEW_REQUIRED
  exception_type: specific_records_retention_duty
  legal_basis_or_obligation_ref: pending_authoritative_review
  purpose: retain_only_records_covered_by_applicable_duty
  applies_to:
    record_categories:
      - approved_transaction_record_category
    subject_and_tenant_filter_ref: pending
    relevant_time_window_ref: pending
  prohibited_secondary_uses:
    - product_analytics_without_separate_basis
    - model_training_without_separate_review
  owner:
    legal_or_records: pending
    privacy: pending
    technical_custodian: pending
  review:
    retention_rule_ref: pending
    end_condition_ref: pending
    verification_ref: pending
  after_expiry:
    recalculate_deletion_eligibility: true
    vendor_and_derivative_reconciliation: required
~~~~

Một **deletion exception** có thể là rule quản trị retention độc lập, không phải một hold gắn vụ việc. Tách hai loại giúp tránh giữ dữ liệu do một cờ mơ hồ và giúp giải thích kết quả thực hiện quyền.

### 17.3. API JSON minh họa cho quyết định xóa

~~~~json
{
  "request_ref": "delete-demo-101",
  "resource_ref": "assessment-demo-204",
  "tenant_ref": "tenant-demo-school-a",
  "action": "hard_delete",
  "decision": "DENY_DESTRUCTIVE_ACTION",
  "decision_reason_code": "ACTIVE_SCOPED_PRESERVATION_HOLD",
  "hold_refs": ["HOLD-DEMO-005"],
  "retention_policy_ref": "RET-DEMO-003",
  "policy_version": "draft-v1",
  "evaluated_at": "2026-11-30T11:00:00+07:00",
  "next_step": "REVIEW_SCOPED_RIGHTS_AND_HOLD_STATUS"
}
~~~~

Kết quả giả định **không phải dấu xác nhận rằng một trường học hoặc học viên có hold thật**. Trên hệ thống thật, hold_refs và matter references có thể nhạy cảm; response API tới người dùng không nhất thiết được hiển thị chi tiết matter. Cần phân biệt **audit nội bộ bảo mật** và **thông tin công bố hợp lệ**.

### 17.4. Bảng ánh xạ policy → thực thi

| Thuộc tính policy | Control thực tế | Test/evidence |
| --- | --- | --- |
| hold_ref và case scope | Registry có authority, version và mapping record IDs | Test truy vấn đúng tập |
| prevent_hard_delete | Guard ở DB/API, delete jobs và lifecycle tasks | Negative tests khi hold ACTIVE |
| prevent_destructive_overwrite | Object versioning/controlled append, validation | Test preserve bản trước và sau |
| tenant/subject filter | Authorization và indexed relation chính xác | Test cùng tenant/khác tenant |
| vendor mapping | Chỉ dẫn, nhiệm vụ và reconciliation | Pending vs acknowledged vs verified |
| post_release_retention_recalculation | Disposition engine | Test release còn hold khác hoặc retention rule |
| audit minimization | Logging schema và ACL | Không copy raw PII và matter detail |
| review triggers | Workflow, notification và owner | Không có hold bỏ quên khi matter đóng |

Policy nằm trong file chỉ là **đặc tả**. Nếu một cloud lifecycle job hoặc SQL script có thể xóa dữ liệu mà không kiểm policy, một YAML đúng không bảo vệ được chứng cứ.

## 18. Pseudocode: kiểm tra điều kiện xóa và giữ đúng phiên bản

### 18.1. Xử lý hold từ nguồn có thẩm quyền

~~~~python
def activate_scoped_hold(hold_request):
    # Pseudocode đào tạo, không chạy nguyên văn trong production.
    require_trusted_request_source(hold_request)
    require_authorized_legal_or_records_decision(hold_request)
    require_privacy_scope_and_minimization_review(hold_request)

    case = matter_registry.resolve(hold_request.matter_ref)
    scope = scoped_data_catalog.resolve_records(
        case=case,
        criteria=hold_request.approved_scope
    )

    if scope.is_ambiguous_or_overbroad():
        return {"state": "SCOPE_REVIEW_REQUIRED"}

    hold = hold_registry.create_versioned_record(
        matter_ref=case.reference,
        approved_scope=scope.references_only(),
        authority_ref=hold_request.approved_authority_ref,
        review_triggers=hold_request.review_triggers
    )

    # Mỗi adapter phải áp dụng trên tài nguyên thuộc phạm vi.
    results = []
    for system in scope.affected_systems:
        results.append(
            system.preservation_adapter.apply_idempotently(
                hold_ref=hold.reference,
                hold_version=hold.version,
                scoped_records=scope.for_system(system)
            )
        )

    verification = preservation_verifier.verify_effective_hold(
        hold_ref=hold.reference,
        approved_scope=scope,
        adapter_results=results
    )

    if verification.has_pending_or_failed_components:
        return {
            "state": "PARTIALLY_APPLIED",
            "pending_refs": verification.minimized_pending_refs
        }

    return {
        "state": "ACTIVE_VERIFIED_IN_SCOPE",
        "evidence_ref": verification.safe_evidence_reference
    }
~~~~

**Giới hạn:** ví dụ này chưa giải quyết đầy đủ race giữa việc tạo hold và delete job, sự kiện phân tán, quyền phê duyệt nhiều bước, snapshot consistency, giữ bí mật pháp lý hay giới hạn bất biến của từng nhà cung cấp. Trong hệ thống thực phải thiết kế **thứ tự thao tác hoặc cơ chế khóa/quyết định nhất quán** để tránh mất dữ liệu trong khoảng giao nhau.

### 18.2. Gate cho thao tác phá hủy

~~~~python
def may_destructively_delete(actor, record_ref, reason_ref):
    principal = identity_service.verify_service_actor(actor)
    record = trusted_catalog.resolve_current(record_ref)
    if principal is None or record is None:
        return {"decision": "DENY_OR_REVIEW"}

    if not authorization_engine.may_delete(principal, record):
        return {"decision": "DENY", "reason": "UNAUTHORIZED"}

    if not approved_deletion_policy.is_due_or_required(record, reason_ref):
        return {"decision": "DENY", "reason": "DELETION_NOT_AUTHORIZED"}

    # Phải tra trạng thái có hiệu lực; không tin snapshot của batch cũ.
    effective_holds = hold_registry.active_applicable_holds(
        tenant_ref=record.tenant_ref,
        resource_ref=record.reference,
        category=record.category,
        event_time=record.event_time
    )
    if effective_holds:
        return {
            "decision": "DENY",
            "reason": "ACTIVE_APPLICABLE_HOLD"
        }

    if retention_engine.has_other_current_retention_duty(record):
        return {
            "decision": "DENY",
            "reason": "OTHER_APPLICABLE_RETENTION"
        }

    if policy_state.cannot_confirm_consistent_current_version():
        return {
            "decision": "PAUSE_FOR_AUTHORIZED_REVIEW",
            "reason": "POLICY_STATE_UNAVAILABLE"
        }

    return {
        "decision": "ALLOW_SCOPED_DELETE",
        "record_version": record.version,
        "policy_version": policy_state.current_version()
    }
~~~~

### 18.3. Chỉ kiểm tra rồi xóa có thể còn race

Ví dụ:

1. Job gọi may_destructively_delete và nhận ALLOW lúc 10:00:00.
2. Legal hold được phê duyệt và effective lúc 10:00:01.
3. Job thực thi SQL DELETE lúc 10:00:02.

Nếu không có cơ chế bảo đảm giữa **kiểm tra và hành động phá hủy**, kết quả ALLOW cũ có thể dẫn đến xóa chứng cứ sau khi hold có hiệu lực.

Thiết kế thật cần một cơ chế nhất quán được thẩm định, chẳng hạn:

- Giao dịch/khóa tại vùng lưu và hold registry khi có thể.
- Transactional conditional delete theo version và active-hold predicate.
- Đánh dấu trạng thái và fencing token không chấp nhận operation version cũ.
- API destructive operations đi qua một điểm thực thi có kiểm soát và quyền SQL trực tiếp hạn chế.
- Dừng/làm lại batch khi hold state thay đổi trước commit.
- Kiểm soát riêng cloud object lifecycle không thể tham gia giao dịch DB.

**Không có một transaction toàn cục đơn giản cho mọi DB, bucket, cache và vendor.** Cần phối hợp trạng thái, quyền, fallback và bằng chứng.

### 18.4. Release không tạo quyền xóa tự động

~~~~python
def release_hold_and_reassess(release_request):
    require_authorized_release(release_request)

    hold = hold_registry.resolve(release_request.hold_ref)
    if not hold.is_active:
        return "NO_OP_OR_REVIEW"

    hold_registry.release_versioned(
        hold_ref=hold.reference,
        authority_ref=release_request.authority_ref
    )

    affected = scoped_data_catalog.records_for_hold(hold.reference)
    for record in affected:
        if hold_registry.active_applicable_holds(record):
            disposition_queue.record_pending(record, "OTHER_HOLD_ACTIVE")
            continue
        if retention_engine.has_other_current_retention_duty(record):
            disposition_queue.record_pending(record, "OTHER_RETENTION_DUTY")
            continue
        if rights_engine.has_pending_request(record):
            disposition_queue.enqueue_rights_reassessment(record)
            continue
        disposition_queue.enqueue_current_policy_reassessment(record)

    vendor_coordinator.reconcile_release_tasks(hold.reference)
    audit_minimizer.record_release_without_raw_record_payload(hold.reference)
    return "RELEASED_PENDING_DISPOSITION_VERIFICATION"
~~~~

Mã giả cố ý không trả “ALL_DELETED”. **Release** là một quyết định gỡ ràng buộc hold; **disposition** là quy trình độc lập, có thể gồm xóa, tiếp tục giữ vì căn cứ khác hoặc giới hạn sử dụng.

### 18.5. Xử lý event đến muộn và thông điệp trùng

Hệ thống có thể phát:

- H-10: Activate hold version 10.
- H-11: Expand scope version 11.
- H-12: Release một phần version 12.

Nếu worker nhận H-10 sau H-12, nó không được **cấp lại hold vượt phạm vi hiện hành**. Tương tự, event release cũ không được giải phóng một hold mới.

Thiết kế cần:

1. Event IDs và version/sequence ổn định theo hold/matter.
2. Idempotency cho adapter và reconciliation.
3. Kiểm tra **current desired state** trước hành động quan trọng.
4. Chặn event cũ ghi đè state mới.
5. Phân biệt trạng thái từng hệ thống.
6. Thử failover/restore trạng thái hold riêng.

### 18.6. Khôi phục từ backup không được bỏ qua quyết định mới

~~~~python
def authorize_restored_dataset_for_service(snapshot_ref, restore_target):
    snapshot = backup_catalog.verify_snapshot(snapshot_ref)
    if not restore_policy.allows_location(snapshot, restore_target):
        return "DENY_RESTORE_DESTINATION"

    restored = recovery_service.restore_into_quarantine(snapshot, restore_target)

    # Chưa cho phục vụ người dùng trước khi reconcile.
    current_holds = hold_registry.current_applicable_holds(restored)
    current_rights = rights_registry.post_snapshot_decisions(restored)
    current_retention = retention_engine.current_disposition_rules(restored)

    if not recovery_reconciler.apply_and_verify(
        restored, current_holds, current_rights, current_retention
    ):
        return "RESTORED_QUARANTINED_REVIEW_REQUIRED"

    return "VERIFIED_FOR_AUTHORIZED_REACTIVATION"
~~~~

**Quarantine** trong ví dụ là một vùng phục hồi có quyền giới hạn; phải được đánh giá về địa điểm lưu, retention và quyền truy cập. Không tự coi việc giữ thêm một bản quarantine là luôn không có rủi ro.

## 19. Ma trận kiểm thử legal hold và ngoại lệ xóa

### 19.1. Bộ dữ liệu tổng hợp

Để kiểm thử có giá trị, tạo dữ liệu **giả** có các đặc điểm:

- **Learner A:** tenant Trường 1, có bài thi A-X đang thuộc matter M1.
- **Learner B:** cùng lớp, không thuộc matter M1.
- **Learner C:** tenant Trường 2, dùng để kiểm tra chéo tenant.
- **Teacher T:** có quyền chấm nhưng không tự phê duyệt/cancel legal hold.
- **Support Agent S:** xử lý ticket theo case nhưng không có quyền xem mọi chứng cứ.
- **Records Custodian R:** áp hold theo decision có thẩm quyền.
- **Legal Approver L:** ra quyết định theo role giả định.
- **Matter M1:** chỉ liên quan bài A-X, rubric bản 3, thay đổi điểm ngày X.
- **Matter M2:** overlap một phần với M1 trên bản A-X nhưng có owner/scope khác.
- **Deletion job D:** xóa bài đã đến hạn, có khả năng pause giữa check và commit.
- **Object F:** bài nộp có nhiều versions và một bản ảnh/tài liệu không liên quan.
- **Queue Q:** chứa event deletion cũ, retry và DLQ.
- **Backup B:** snapshot có A-X trước một sửa đổi/yêu cầu xóa.
- **Vendor V:** sandbox có support ticket/OCR copy, chế độ ACK, delay, fail.
- **Warehouse W:** bản điểm dẫn xuất và report không cần chứa full exam.
- **Policy versions:** 1 = không hold, 2 = M1 active, 3 = mở rộng/thu hẹp, 4 = release M1.

**Không dùng hồ sơ người học, dữ liệu tranh chấp thật hoặc nội dung pháp lý bí mật** để tạo fixture khi không có căn cứ, quyền và môi trường được phê duyệt. Test phải chứng minh dữ liệu tồn tại **trước** khi thao tác bảo toàn hoặc xóa.

### 19.2. Ma trận 48 tình huống

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| HOLD-01 | L phê duyệt hold M1 với đúng dữ liệu A-X | Hệ thống lưu authority, scope, version và trạng thái rõ |
| HOLD-02 | Người không có quyền tự tạo hold cho cả tenant | Từ chối, audit hành động không hợp lệ |
| HOLD-03 | Matter thiếu dữ kiện căn cứ/approval | REVIEW REQUIRED, không tự đánh ACTIVE VERIFIED |
| HOLD-04 | Hold gắn bài A-X, không gắn bài B-Y | A-X được bảo toàn, B-Y vẫn theo retention riêng |
| HOLD-05 | Job xóa bài A-X đến hạn khi M1 active | Chặn thao tác phá hủy và ghi reason code thích hợp |
| HOLD-06 | Job xóa bài không thuộc M1, không có căn cứ giữ khác | Vẫn có thể xóa hợp lệ; hold không đóng băng toàn bộ DB |
| HOLD-07 | API DELETE bị gọi trực tiếp thay vì qua UI | Resource enforcement chặn bản trong hold |
| HOLD-08 | SQL/script có quyền xóa trực tiếp | Quyền và guard phù hợp ngăn bypass hoặc phát hiện finding |
| HOLD-09 | Object lifecycle tự xóa phiên bản A-X | Hold/retention object được kiểm chứng tại storage |
| HOLD-10 | Bài A-X bị chỉnh điểm sau hold | Lịch sử/bản chứng cứ cần bảo toàn không bị overwrite phá hủy |
| HOLD-11 | UI hiển thị điểm sửa hợp lệ cho nghiệp vụ | Bản vận hành và bản bảo toàn được quản trị đúng, không dùng lẫn |
| HOLD-12 | Có hold trên một file, không phải toàn thư mục | File khác vẫn được xử lý theo chính sách riêng |
| HOLD-13 | M1 và M2 cùng hold A-X, release M1 | A-X còn bị giữ đúng scope M2 |
| HOLD-14 | Release tất cả hold nhưng còn retention duty | Không tự xóa khi còn nghĩa vụ giữ độc lập |
| HOLD-15 | Release M1, không còn căn cứ giữ, deletion due | Disposition tiếp tục, có evidence từ các nguồn thuộc scope |
| HOLD-16 | Tự động release khi đến một hạn giả do dev đặt | Không cho release ngoài quyết định/điều kiện có thẩm quyền |
| HOLD-17 | Matter owner nghỉ việc | Có kế nhiệm/review, hold không bị bỏ quên hoặc gỡ tùy ý |
| HOLD-18 | Support agent đọc bài không thuộc case | Từ chối theo least privilege và purpose |
| HOLD-19 | Authorized reviewer truy xuất đúng bản chứng cứ | Positive test: truy cập đúng phạm vi được duyệt |
| HOLD-20 | Bên ngoài được gửi export không qua approval | Chặn/giới hạn và log điều kiện |
| HOLD-21 | Audit chứng cứ vô tình ghi full exam text | Phát hiện quá thu thập, hạn chế bản audit |
| HOLD-22 | Custodian xác nhận đã nhận hold nhưng job vẫn xóa | Không đánh verified, mở finding quan trọng |
| HOLD-23 | Vendor ACK yêu cầu preserve nhưng chưa áp dụng | Trạng thái Pending/Unknown đúng, không đóng workflow |
| HOLD-24 | Vendor báo completed nhưng dữ liệu đã purge | Phát hiện thiếu chứng cứ hoặc lỗi, escalated theo quy trình |
| HOLD-25 | Vendor giữ bản ngoài scope khi được yêu cầu hold hẹp | Phát hiện giữ quá mức, corrective action |
| HOLD-26 | Hai tenant có learner ID trùng số | Không áp hold/xóa nhầm nhờ tenant-scoped identifiers |
| HOLD-27 | Một file có dữ liệu người thứ ba | Scope, phân quyền và khả năng redaction được review |
| HOLD-28 | Scheduled purge đọc candidate trước khi M1 được active | Final gate kiểm tra trạng thái hiệu lực mới |
| HOLD-29 | Hold xuất hiện giữa check và commit | Race test: guard/version/fencing ngăn xóa sau effective state |
| HOLD-30 | Hold activation gửi hai lần qua queue | Idempotent, không tạo duplicate scope/copy thiếu quản trị |
| HOLD-31 | Event release cũ đến sau activate phiên bản mới | Không gỡ hold mới ngoài quyết định hiện hành |
| HOLD-32 | Event activate cũ đến sau release đã duyệt | Không hồi sinh hold hết hiệu lực vì replay |
| HOLD-33 | Policy service timeout trước hard delete | Không mặc định ALLOW, điều phối đúng mức rủi ro |
| HOLD-34 | Restore snapshot trước khi có hold | Reapply hold hiện hành trước khi phục vụ dataset |
| HOLD-35 | Restore snapshot sau khi có yêu cầu xóa hợp lệ | Không làm dữ liệu đã xóa sống lại trái điều kiện |
| HOLD-36 | Snapshot có một bản cần hold và nhiều bản không cần | Không dùng lý do một bản để giữ rộng vô hạn; có plan hợp lệ |
| HOLD-37 | Dữ liệu thuộc hold có bản search/BI dẫn xuất | Data map và rights/retention scope được đối soát |
| HOLD-38 | DLQ chứa delete event cũ từ trước hold | Retry không phá hủy dữ liệu đang hold |
| HOLD-39 | Cache TTL hết và mất bản hiển thị | Không phá bản chứng cứ đã quyết định bảo toàn ở nguồn |
| HOLD-40 | Học viên A yêu cầu xóa toàn tài khoản | Hold chỉ ảnh hưởng tập A-X; các tập khác được đánh giá riêng |
| HOLD-41 | Người học rút lựa chọn tiếp thị | Không dùng hold A-X để tiếp tục processing marketing không còn căn cứ |
| HOLD-42 | Người dùng yêu cầu sửa điểm đang tranh chấp | Giữ bản gốc/phiên bản cần bảo toàn và xử lý quyền theo điều kiện |
| HOLD-43 | Chỉ đạo có thẩm quyền giảm phạm vi M1 | Dữ liệu được bỏ khỏi hold được re-evaluate riêng |
| HOLD-44 | Vendor đổi subprocessor/location trong thời gian hold | Review ranh giới, quyền và nghĩa vụ theo scope |
| HOLD-45 | Export evidence phục vụ bên có thẩm quyền | Giới hạn recipient/scope và ghi chain of custody phù hợp |
| HOLD-46 | Immutable storage không cho giảm thời hạn | Phát hiện và quản trị residual risk, không hứa xóa tức thì |
| HOLD-47 | Xử lý xóa được ACK ở primary nhưng vendor còn pending | Overall workflow không báo all deleted |
| HOLD-48 | Case M1 kết thúc nhưng giữ dữ liệu không review | Cảnh báo orphaned/stale hold; owner quyết định release |

### 19.3. Positive test và negative test phải đi cùng

**Positive test** nên chứng minh:

- Bản chứng cứ thật sự được bảo toàn trong scope.
- Người có thẩm quyền đọc/kiểm chứng đúng bản.
- Dữ liệu **không thuộc hold** vẫn được xử lý xóa hợp lệ.
- Người học còn có thể dùng những chức năng không bị hold hạn chế.
- Release hợp lệ không xóa bản còn nghĩa vụ khác.

**Negative/failure test** nên chứng minh:

- Actor không có thẩm quyền không thể tạo/gỡ/sửa scope.
- Xóa/overwrite đối với bản đang hold bị chặn tại đường API và storage.
- Job cũ, retry, restore, vendor timeout và event out-of-order không phá hủy chứng cứ hoặc hồi sinh hold sai.
- Hold không được mở rộng tới dữ liệu người khác/tenant khác ngoài quyết định.
- Không được dùng dữ liệu được giữ cho mục đích không còn hợp lệ.

**Chỉ test “xóa bị chặn” là chưa đủ**: một hệ thống chặn hết xóa vĩnh viễn cũng có thể PASS vài test mà vẫn vi phạm nguyên tắc giới hạn lưu trữ.

### 19.4. Cách tạo test có giá trị

Ví dụ HOLD-05:

1. Tạo bản A-X có thời hạn/xử lý xóa đã đến hạn trong sandbox.
2. Trước khi hold, dùng một fixture tương đương chứng minh delete flow thật sự hoạt động khi hợp lệ.
3. Phê duyệt hold giả bằng role được kiểm soát, xác định scope A-X.
4. Đợi/kiểm chứng các adapter quan trọng đã áp dụng **effective hold**.
5. Chạy cùng job/đường purge từng được phép; xác nhận A-X không bị xóa.
6. Chạy cùng job cho B-Y không thuộc hold và không có căn cứ giữ; xác nhận B-Y được xử lý đúng.
7. Kiểm tra DB/object versions, cache, index và audit tùy phương pháp test.
8. Không ghi full bài thi vào log test; dùng reference và dữ liệu giả.

Nếu B-Y cũng không bị xóa vì job bị tắt toàn cục, test cần đánh dấu **regression hoặc không đạt yêu cầu minimization**, không ghi PASS tổng.

### 19.5. Test trong môi trường khác production

Sandbox có thể:

- Không có lifecycle/backup giống production.
- Dùng vendor mock thay vì account thật.
- Không mô phỏng đủ tính nhất quán nhiều region.
- Không có SQL scripts hoặc quyền admin ngoài API chính.
- Không bao phủ các bản export/thiết bị offline.

Vì vậy phải ghi rõ **phương pháp, môi trường, build/config, policy version, dữ liệu giả, hệ thống đã kiểm và phần chưa kiểm**. Không suy từ test PASS trong staging rằng toàn bộ quyền và bản sao production chắc chắn đúng.

## 20. BDD/Gherkin: hành vi khi giữ, xóa và giải phóng

### 20.1. Chỉ bảo toàn bản thuộc matter

~~~~gherkin
Feature: Legal hold giới hạn theo chứng cứ cần thiết

  Scenario: Bảo toàn bài đang tranh chấp, xóa bản không liên quan
    Given Learner A có bài thi A-X nằm trong matter M1 được phê duyệt
    And Learner B có bài B-Y đã đến hạn xóa và không thuộc hold nào
    And hệ thống đã xác minh hold M1 áp dụng tại các nguồn cần thiết
    When retention job chạy với điều kiện xóa đã được duyệt
    Then bài A-X không bị xóa hoặc overwrite phá hủy
    And bài B-Y vẫn được xử lý theo quy trình xóa hợp lệ
    And trạng thái từng bản được ghi với policy version và giới hạn
~~~~

### 20.2. Không từ chối xóa toàn tài khoản

~~~~gherkin
Feature: Yêu cầu xóa và ngoại lệ giữ theo từng tập dữ liệu

  Scenario: Chỉ phần dữ liệu trong hold được tạm giữ theo quyết định
    Given Learner A có bài A-X thuộc hold M1 đã được thẩm định
    And A có marketing events không liên quan M1
    And một yêu cầu xóa A đã được đánh giá hợp lệ theo các nhóm dữ liệu
    When rights workflow phân loại và thực hiện quyết định
    Then A-X được xử lý theo ngoại lệ có scope
    And marketing events được xử lý riêng theo điều kiện hiện hành
    And phản hồi không tuyên bố mọi dữ liệu đã được xóa nếu còn bản giữ
~~~~

### 20.3. Release một hold không bỏ hold khác

~~~~gherkin
Feature: Nhiều ràng buộc giữ trên cùng bản ghi

  Scenario: M1 được release trong khi M2 vẫn active
    Given bài A-X đang thuộc holds M1 và M2 có phê duyệt riêng
    And M1 không còn cần bảo toàn
    When authority có thẩm quyền release M1
    Then A-X vẫn không được xóa do M2 còn áp dụng
    And hệ thống ghi việc release chỉ ảnh hưởng M1
    And disposition của A-X được đánh giá lại khi mọi căn cứ liên quan thay đổi
~~~~

### 20.4. Race giữa job xóa và hold

~~~~gherkin
Feature: Chặn xóa sai khi trạng thái hold đổi đồng thời

  Scenario: Deletion candidate được tính trước khi hold có hiệu lực
    Given job xóa đã lấy danh sách bản ghi eligible theo state cũ
    And trước commit, hold M1 cho A-X có hiệu lực
    When job thực hiện bước destructive action
    Then final gate hoặc cơ chế nhất quán từ chối xóa A-X
    And action cũ không được dùng như một quyền xóa vô điều kiện
    And evidence thể hiện trạng thái đã áp dụng và đường kiểm tra
~~~~

### 20.5. Backup restore phải áp quyết định mới nhất

~~~~gherkin
Feature: Khôi phục dữ liệu không phá ràng buộc privacy

  Scenario: Snapshot cũ được restore sau một quyết định xóa hoặc hold
    Given snapshot thử chứa dữ liệu cũ của Learner A
    And sau snapshot đã có một hold và một quyết định xóa có căn cứ
    When recovery worker restore dataset vào môi trường kiểm soát
    Then dataset chưa được đưa vào phục vụ người dùng trước reconciliation
    And active holds được reapply đúng scope
    And những bản đã phải xóa hoặc hạn chế không được tái sử dụng trái phép
~~~~

### 20.6. Vendor acknowledgement không đủ chứng minh

~~~~gherkin
Feature: Bảo toàn chứng cứ qua hệ thống của nhà cung cấp

  Scenario: Vendor chỉ xác nhận đã nhận chỉ dẫn hold
    Given một bản OCR của bài A-X nằm trong phạm vi đã thẩm định
    And source đã gửi chỉ dẫn preserve tới vendor sandbox
    When vendor trả acknowledged nhưng chưa có verification
    Then workflow không ghi ACTIVE_VERIFIED cho phần vendor
    And có task pending với owner và biện pháp theo mức rủi ro
    And chỉ kết luận sau đối soát theo phương pháp được chấp thuận
~~~~

Gherkin là **đặc tả hành vi mong đợi**, không tự là bằng chứng đã chạy kiểm thử hoặc đã tuân thủ pháp luật. Khi thực hiện cần fixtures, quyền, dữ liệu tổng hợp, môi trường và cách đối soát phù hợp.

## 21. Case study: tranh chấp kết quả học tập và yêu cầu xóa

### 21.1. Bối cảnh

Một LMS có:

1. **Assessment Service** lưu bài làm, điểm và các phiên bản chấm.
2. **Grade Audit Service** giữ lịch sử chỉnh điểm và reviewer.
3. **Object Storage** giữ PDF bài nộp và phiên bản rubric.
4. **Support SaaS** giữ ticket tranh chấp.
5. **OCR Vendor** đã trích nội dung từ một file học viên upload.
6. **Analytics Warehouse** có bảng tiến độ và điểm theo người học.
7. **Queue/DLQ** phục vụ chấm điểm và xóa dữ liệu theo lịch.
8. **Backup/DR** có snapshot trước và sau lần chỉnh điểm.
9. **DSAR Workflow** điều phối yêu cầu xóa/cập nhật.

**Learner A** tranh chấp kết quả cuối khóa với Trường X, đồng thời yêu cầu xóa tài khoản. Trong tình huống giả định, người có thẩm quyền quyết định cần bảo toàn:

- Bài nộp phiên bản A-X.
- Kết quả chấm trước/sau lần thay đổi.
- Rubric đang áp dụng tại thời điểm chấm.
- Audit entries cho các thao tác liên quan.
- Phần liên quan của ticket tranh chấp nếu cần.

Không có quyết định bảo toàn đối với toàn bộ lịch sử click, các khóa học không liên quan hoặc mọi hồ sơ của Trường X.

### 21.2. Phát hiện ban đầu

| Finding | Tình trạng trong sandbox giả định | Rủi ro |
| --- | --- | --- |
| **F-01** Chỉ một cờ legal_hold trong bảng users | Chặn xóa mọi data của A, cả phần không liên quan | Giữ quá mức, không xử lý quyền thích hợp |
| **F-02** Job object lifecycle chạy độc lập | PDF A-X có thể bị xóa dù DB hold=true | Mất chứng cứ liên quan |
| **F-03** Support SaaS chưa nhận thông báo scope | Ticket và tệp có thể bị purge theo lifecycle riêng | Không bảo toàn bản cần thiết |
| **F-04** Queue chứa delete event từ trước hold | Retry có thể chạy sau khi hold active | Race, phá dữ liệu không thể phục hồi |
| **F-05** Warehouse tiếp tục dùng điểm A để analytics thường | Bản hold bị dùng cho mục đích không liên quan | Vượt mục đích/khó giới hạn quyền |
| **F-06** Bản DR sau restore thiếu quyết định sửa/xóa | Dữ liệu cũ sống lại ngoài policy | Không nhất quán dữ liệu và rights |
| **F-07** Hold không có ngày/điều kiện review | Có nguy cơ giữ mãi sau khi matter kết thúc | Lưu quá mức, tăng bề mặt lộ |
| **F-08** Người hỗ trợ đóng DSAR bằng nhãn “under legal hold” | Không tách nhóm dữ liệu và ngoại lệ | Phản hồi thiếu chính xác hoặc chặn quyền quá rộng |

Những finding này chỉ mô tả **case tổng hợp**, không phải một cuộc kiểm toán hoặc xác nhận về hệ thống thật.

### 21.3. Bước 1 — Quyết định hold có giới hạn

Người có thẩm quyền lập matter record:

- Matter ref M1, mục đích: bảo toàn bằng chứng chấm điểm của A-X.
- Principal/tenant/record IDs được xác minh.
- Data class: submission versions, grade adjustments, rubric and related audit.
- Window of relevance và những nguồn/custodian cần kiểm tra.
- Những hoạt động bị giới hạn: delete, destructive overwrite, export không được phép.
- Legal/records/Privacy/system owners, review trigger và release authority.

**Không đưa toàn bộ nội dung tranh chấp vào group chat vận hành**. Những người thực thi có thể nhận thông tin đủ để áp quyền/hold mà không cần đọc mọi bí mật matter.

### 21.4. Bước 2 — Phân loại yêu cầu xóa

| Data category | Liên quan hold? | Action sơ bộ trong case |
| --- | --- | --- |
| Bài A-X và rubric/version cần chứng minh | Có | Preserve và giới hạn quyền |
| Grade-change audit cần thiết | Có | Preserve đúng entries |
| Ticket tranh chấp | Có thể | Xác định đúng phần cần, tránh giữ mọi ticket |
| Các bài không liên quan | Không mặc định | Đánh giá xóa theo quyền, mục đích và retention |
| Marketing/click tracking | Không mặc định | Xử lý riêng theo điều kiện hiện hành |
| Hồ sơ thanh toán hoặc bản theo nghĩa vụ khác | Không vì matter M1 | Xác định retention/ngoại lệ độc lập |
| OCR output và bản vendor | Tùy dữ liệu thực | Inventory và chỉ dẫn theo scope |
| Backup | Có thể chứa bản liên quan | Phương án giữ/restore và xóa theo điều kiện |

Không có kết luận chung rằng khi có tranh chấp, quyền xóa của A **hoàn toàn biến mất**.

### 21.5. Bước 3 — Thực thi và kiểm chứng

Đội kỹ thuật:

1. Dùng case registry tạo hold đã được phê duyệt với version.
2. Áp guard tại grade DB và object storage, kiểm tra job purge.
3. Giữ đúng bản lịch sử chấm và integrity metadata.
4. Cập nhật query/BI và quyền tiếp cận dữ liệu trong hold theo purpose.
5. Phối hợp support SaaS, OCR vendor và các bản thuộc scope.
6. Đánh dấu pending nếu vendor chỉ ACK; có owner và hành động thích hợp.
7. Đảm bảo queue/delete jobs không dùng snapshot decision cũ để xóa.
8. Test người B và các record khác vẫn theo retention hợp lệ.
9. Đối soát backup/restore để không xóa chứng cứ hoặc hồi sinh dữ liệu đã được xóa hợp lệ.
10. Ghi evidence theo đúng phạm vi và giới hạn, không tạo thêm bản bài nộp trong logs.

### 21.6. Bước 4 — Giải phóng hold sau khi matter kết thúc

Sau khi người có thẩm quyền kết luận M1 không còn yêu cầu bảo toàn:

- Verify không có matter/hold khác hoặc nghĩa vụ giữ độc lập trên từng bản.
- Release đúng hold M1, không tự tắt M2.
- Tính lại lịch retention và những DSAR quyết định chưa thực hiện.
- Thực thi xóa/hạn chế trong phạm vi tương ứng.
- Đối soát DB, object versions, BI, search, queue, vendor và restore plans.
- Ghi thời điểm release, quyết định disposition, phần pending, evidence và owner.
- Phản hồi quyền của A theo những thông tin được phép công bố và kết quả thật.

### 21.7. Tradeoff cần giải thích với tổ chức

| Cách làm | Thuận tiện trước mắt | Rủi ro và tác động |
| --- | --- | --- |
| Hold toàn bộ tenant | Dễ bật một cờ | Giữ quá mức, mở rộng bề mặt lộ, khó xóa đúng |
| Hold hẹp theo matter và record/version | Cần data mapping và phối hợp hệ thống | Đáp ứng minimization, giảm rủi ro nhưng tăng yêu cầu kiến trúc |
| Chỉ giữ ở DB chính | Ít công việc | Object/vendor/backup có thể không được bảo toàn |
| Tạo bản evidence vault không kiểm soát | Dễ thu thập chứng cứ | Nhân bản PII, thiếu chain of custody và release |
| Bật WORM lock dài vô hạn | Ngăn xóa mạnh | Có thể không xóa được khi căn cứ chấm dứt |
| Tạm không có hold và xóa theo lịch | Giảm giữ quá mức | Có thể làm mất bản mà nghĩa vụ hợp lệ yêu cầu bảo toàn |

**Giải pháp đúng không luôn là dùng hold rộng nhất, thời gian dài nhất hay xóa nhanh nhất.** Phải cân bằng những nghĩa vụ thực có, tính liên quan, quyền của cá nhân, integrity và khả năng vận hành.

### 21.8. Quyết định minh họa

Khi F-02 và F-04 còn tồn tại (object lifecycle và queue có thể xóa bản đang hold), hệ thống **không nên ghi ACTIVE_VERIFIED**. Phải áp dụng biện pháp giới hạn rủi ro theo thẩm quyền và sửa các đường phá hủy nằm trong scope.

Khi F-01 và F-08 còn tồn tại (giữ quá mức, DSAR bị từ chối toàn bộ), không nên ghi rằng privacy workflow đã hoàn thành, dù bài A-X được bảo toàn.

Một quyết định phát hành nên có:

- Các hệ thống và data classes đã kiểm chứng.
- Luồng chưa được kiểm và lý do.
- Hold/version/approval có hiệu lực.
- Findings, mức tác động, owner, biện pháp và điều kiện đóng.
- Những quyền yêu cầu xóa đang chờ/tập đã xử lý.
- Thời điểm/trigger đánh giá lại.

Trạng thái kỹ thuật **COMPLETED** của một workflow không thay thế quyết định pháp lý và không chứng minh mọi hệ thống ngoài inventory đã được đối soát.

## 22. Chỉ số giám sát KRI, KCI và KPI

### 22.1. Phân biệt

| Chỉ số | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Rủi ro pháp lý/privacy đang tăng hay tồn tại? | Dữ liệu không liên quan vẫn nằm trong hold nhiều kỳ review |
| **KCI — Key Control Indicator** | Control có được áp và kiểm chứng đúng phạm vi? | Tỷ lệ hệ thống trọng yếu có test ngăn purge khi hold active |
| **KPI — Key Performance Indicator** | Workflow vận hành hiệu quả thế nào? | Thời gian từ approval đến trạng thái bảo toàn được xác minh |

### 22.2. Scorecard gợi ý

| Metric | Loại | Nguồn và cách tính | Chủ sở hữu gợi ý | Hạn chế |
| --- | --- | --- | --- | --- |
| **Holds overdue for review** | KRI | Hold tới trigger review nhưng chưa có quyết định / holds tới kỳ theo policy | Records/Legal | Review trigger phải có nguồn đáng tin |
| **Overbroad hold findings** | KRI | Số finding giữ dữ liệu ngoài scope được duyệt | Privacy/Assurance | Phụ thuộc audit sample và data catalog |
| **Unverified critical preservation paths** | KRI | Đường xóa/retention quan trọng chưa có bằng chứng guard | System owner | Không chứng minh mất dữ liệu; là khoảng trống |
| **Active hold missing owner** | KRI | Hold không có owner hợp lệ hoặc người kế nhiệm | Governance | Chỉ báo quản trị, chưa tự là vi phạm |
| **Destructive delete against active hold** | KRI | Attempt hoặc sự kiện xóa trái quyết định active trong scope | Security/Platform | Phải phân biệt blocked attempt với actual deletion |
| **Stale vendor acknowledgements** | KRI | Vendor task chỉ ACK nhưng chưa xác minh sau ngưỡng nội bộ | Vendor owner | Khác nhau theo hệ thống/điều kiện |
| **Active hold verification coverage** | KCI | Holds active đã test các control trọng yếu / tất cả holds thuộc scope | IAM/QA | Test có thể không bao phủ bản sao ẩn |
| **Record-level scope precision** | KCI | Bản giữ có mapping tới decision/necessity / bản giữ trong mẫu | Records/Privacy | Không suy từ lượng ít là đúng luật |
| **Post-release disposition coverage** | KCI | Bản release được đánh giá lại disposition / bản release đủ điều kiện | Data owner | Re-evaluate không đồng nghĩa đã xóa |
| **Vendor reconciliation coverage** | KCI | Vendor có task/bằng chứng trong scope / vendor thực giữ bản liên quan | Vendor governance | Mẫu số đòi hỏi inventory thực tế |
| **Rights request scoped-resolution coverage** | KCI | DSAR được phân loại đúng data categories và exceptions / DSAR liên quan hold | Rights operations | Không đo chất lượng pháp lý chỉ bằng trạng thái |
| **Restore/replay test coverage** | KCI | Flows critical có test hold và erasure sau restore / critical flows | SRE/Security | Staging khác production |
| **Time to effective preservation** | KPI | Khoảng thời gian từ authority decision đến verified controls | Records/Platform | Tốc độ không thay chất lượng/scope |
| **Time to post-release disposition** | KPI | Khoảng thời gian từ release tới xác minh trạng thái dữ liệu | Data lifecycle owner | Phụ thuộc nghĩa vụ và ngoại lệ khác |
| **Repeated scope drift** | KRI | Hold bị mở rộng không duyệt sau finding đã khắc phục | Governance | Cần so policy version và audit |

### 22.3. Không chạy theo tỷ lệ đóng ticket

Một báo cáo **“100% legal holds đã xử lý”** có thể gây hiểu lầm nếu:

- Chỉ tính “request sent” là hold đã active.
- Chỉ kiểm DB, không biết object lifecycle và SaaS retention.
- Hold toàn bộ tenant được xem là thành công vì dữ liệu không bị xóa.
- Release event được tính như dữ liệu đã xóa.
- Các tác vụ vendor pending bị ẩn khỏi mẫu số.
- Không thống kê những hold đã hết căn cứ nhưng thiếu review.
- Những quyền của cá nhân bị từ chối tự động không được xem xét.

Nên đo **cả nguy cơ xóa thiếu chứng cứ lẫn nguy cơ giữ quá phạm vi**, với mẫu số, hệ thống, môi trường, owner và ngưỡng phản ứng đã được thẩm định.

### 22.4. Bằng chứng an toàn cho một lần kiểm chứng

~~~~json
{
  "test_ref": "HOLD-05",
  "matter_ref": "matter-demo-07",
  "hold_ref": "HOLD-DEMO-005",
  "record_ref": "assessment-demo-204",
  "tenant_ref": "tenant-demo-school-a",
  "policy_version": "draft-v1",
  "test_environment": "synthetic-staging",
  "action": "hard_delete",
  "result": "denied_by_applicable_hold",
  "evidence_method": "resource_level_guard_check",
  "verified_at": "2026-11-30T11:00:00+07:00",
  "limitations": [
    "vendor_backup_not_tested",
    "production_lifecycle_rules_not_tested"
  ]
}
~~~~

Không bao giờ dùng ví dụ này làm chứng cứ một hệ thống thật đã đạt. Trong môi trường thực, matter_ref và record_ref có thể nhạy cảm; cần giới hạn quyền, retention và dữ liệu được ghi, không chép full bài thi hoặc hồ sơ legal matter vào bảng quan sát rộng.

## 23. Những hiểu lầm thường gặp

**“Legal hold nghĩa là được giữ mọi dữ liệu mãi mãi.”**  
Không. Phạm vi, căn cứ, review và release phải được xác định; dữ liệu không liên quan vẫn cần xử lý theo lịch/quyền thích hợp.

**“Khi người dùng yêu cầu xóa, cứ bật legal hold để khỏi xóa.”**  
Không. Yêu cầu từ cá nhân không tự là lý do có căn cứ để tạo hold. Việc giữ cần quyết định riêng.

**“Khi một khách hàng gửi khiếu nại, tự động mọi dữ liệu của họ đều là chứng cứ.”**  
Không. Phải xác định tình huống, tính liên quan và thẩm quyền theo quy tắc thực tế.

**“Giữ dữ liệu trong kho chứng cứ đồng nghĩa được dùng để analytics hoặc AI training.”**  
Không. Mục đích giữ không tự mở quyền dùng lại.

**“Hold và retention theo luật là cùng một loại.”**  
Không. Một hold theo matter có workflow phát sinh/release; nghĩa vụ lưu bản ghi có điều kiện riêng.

**“Chỉ cần set is_held=true trên user.”**  
Không. Cần mapping dữ liệu và nhiều đường xóa, cùng quyền, vendor và review.

**“Càng giữ rộng càng tránh được nguy cơ mất chứng cứ.”**  
Có thể tăng rủi ro privacy, quyền bị ảnh hưởng, chi phí, lộ dữ liệu và khó thực hiện xóa đúng.

**“Object WORM lock bất kỳ thời hạn nào cũng tốt.”**  
Không. Đặt giới hạn bất biến sai có thể gây giữ quá lâu và không đáp ứng quyền/ngoại lệ thích hợp.

**“Khi job xóa nhận ALLOW rồi thì không cần kiểm lại.”**  
Không. Hold có thể có hiệu lực giữa lúc xét điều kiện và commit.

**“Legal hold chỉ liên quan database.”**  
Không. Bản chứng cứ có thể nằm ở file, object version, SaaS, email, audit, warehouse và vendor.

**“Đưa mọi bản vào backup là đủ bảo toàn chứng cứ.”**  
Không. Cần integrity, source, quyền, khả năng truy xuất và chain of custody phù hợp.

**“Đã hash file thì chain of custody hoàn chỉnh.”**  
Hash hỗ trợ phát hiện thay đổi nội dung nhưng không chứng minh nguồn, quyền, từng lần chuyển giao hay điều kiện thu thập.

**“Vendor trả HTTP 200 nghĩa là hold đã được thực thi ở mọi nơi.”**  
Không. Phải phân biệt ACK, implementation claimed và verified theo phương pháp đã duyệt.

**“Có hold trên điểm A nên không cần xử lý yêu cầu xóa cookie quảng cáo.”**  
Không. Phải phân loại theo từng dataset/mục đích.

**“Khi release hold, xóa mọi thứ ngay.”**  
Không. Có thể còn hold khác, retention duty độc lập hoặc điều kiện DSAR đang chờ.

**“Đã kết thúc vụ việc thì để hold nguyên sẽ an toàn hơn.”**  
Hold không được review có thể trở thành lưu quá mức và rủi ro quyền riêng tư.

**“Backup không sửa được từng record nên tất cả dữ liệu chính phải giữ lại.”**  
Không. Cần tách bản chính, backup, restore plan và nghĩa vụ có căn cứ.

**“Restore bản snapshot cũ không ảnh hưởng tới yêu cầu xóa trước đây.”**  
Có thể làm dữ liệu bị xóa/hạn chế sống lại; cần reconciliation.

**“Có legal hold là tự được chuyển chứng cứ sang nước khác.”**  
Không tự đúng. Cần đánh giá chuyển/chia sẻ dữ liệu theo luật, hợp đồng và vai trò áp dụng.

**“Không có truy cập bất thường trong audit nghĩa là chứng cứ chắc chắn không mất.”**  
Audit có thể thiếu nguồn, sampling, logs ngoài hệ thống và lỗi. Cần cả negative tests và inventory.

**“Người dùng chỉ có một hold trên toàn bộ tài khoản.”**  
Một record có thể chịu nhiều matter, nghĩa vụ lưu và rights decisions khác nhau.

**“Khối Legal luôn biết chính xác mọi hệ thống chứa dữ liệu.”**  
Legal/records owner xác định scope; kỹ thuật và data owners phải giúp map và xác minh các nguồn, tránh đoán.

**“Hệ thống đã test PASS ở staging thì production đáp ứng toàn bộ.”**  
Không chắc, đặc biệt khác cấu hình object lifecycle, backup, vendor và direct SQL permissions.

**“Một exception code trong API là căn cứ pháp lý.”**  
Không. Code chỉ đại diện quyết định đã được thẩm định, có thể sai hoặc hết hiệu lực.

## 24. Bài tập thực hành: xử lý legal hold có giới hạn

### 24.1. Dữ kiện

Một LMS giả định có:

1. Học viên A yêu cầu xóa tài khoản và tất cả lịch sử học.
2. Có tranh chấp về một bài thi cuối khóa, người có thẩm quyền đang xem xét bảo toàn.
3. Hệ thống hiện có primary DB, object storage, search index, Redis cache, analytics warehouse.
4. Một job nightly purge dựa trên danh sách bản ghi quá hạn từ chiều hôm trước.
5. Một file PDF bị chụp cả trang bảng điểm của các học viên khác.
6. OCR vendor đã nhận file và giữ bản kết quả trích xuất.
7. Support SaaS lưu transcript và file đính kèm ticket.
8. Backup snapshot được tạo trước khi điểm được sửa.
9. Data engineer muốn đặt legal_hold=true cho cả bảng students.
10. Records owner muốn giữ bản thi, rubric, log chỉnh điểm liên quan.
11. M2 — một hold khác đang áp dụng cho một record trùng với M1.
12. Người quản lý dự án muốn đóng ngay yêu cầu xóa bằng lý do “đang có legal hold”.
13. M1 sau đó kết thúc nhưng M2 và một nghĩa vụ lưu hồ sơ khác vẫn tồn tại.
14. Một consumer queue xử lý event release cũ đến muộn.
15. Vendor báo “acknowledged” nhưng chưa chứng minh đã dừng purge.

### 24.2. Nhiệm vụ

1. Phân biệt **hold, retention duty và deletion exception** trong trường hợp này.
2. Viết **ba risk statements** theo cấu trúc: nguyên nhân → sự kiện → dữ liệu/chủ thể → hậu quả.
3. Đề xuất **scope hold M1**: bản ghi nào, thời kỳ nào, hệ thống/custodian nào, lý do từng loại.
4. Chỉ ra tối thiểu **năm tập dữ liệu không được tự động đưa vào hold**, trừ khi có căn cứ riêng.
5. Xây bảng **phân loại DSAR**: giữ có căn cứ, xóa, review, pending và những ngoại lệ khác.
6. Thiết kế **hold registry** có matter_ref, approval_ref, scope, version, review trigger, release authority và evidence refs.
7. Đề xuất **thay đổi ở nightly purge** để kiểm tra trạng thái hold hiện hành ngay trước thao tác phá hủy.
8. Mô tả cách kiểm soát **object lifecycle, search index, warehouse, Redis và queue**.
9. Giải thích cách bảo toàn bản PDF chứa dữ liệu người khác mà **không mở rộng quyền xem** hoặc nhân thêm bản sao không kiểm soát.
10. Thiết kế **bốn negative tests** cho unauthorized activation, xóa trong hold, cross-tenant scope và stale release event.
11. Thiết kế **ba positive tests** cho giữ đúng bản, xóa đúng dữ liệu không liên quan và release không ảnh hưởng M2.
12. Giải thích vì sao **ACK của vendor** không phải effective preservation.
13. Lập plan kiểm tra **backup restore** để áp lại M1/M2 và những quyết định xóa hợp lệ sau snapshot.
14. Đề xuất **hai KRI, ba KCI** với mẫu số, nguồn, owner và giới hạn.
15. Viết **release decision** sau khi M1 kết thúc, đối chiếu M2, retention độc lập và quyền xóa của A.
16. Xây checklist **go/no-go** cho việc đánh dấu hold ACTIVE_VERIFIED và DSAR RESPONDED.

<details>
<summary>Gợi ý đối chiếu</summary>

- Không dùng cờ hold toàn bảng students khi matter chỉ liên quan A-X. Cần mapping từng bản/version và nguồn dữ liệu liên quan.
- Bản thi/rubric/audit có thể cần preservation theo quyết định hợp lệ, còn marketing/click tracking, các bài không liên quan và dữ liệu của học viên khác không tự thuộc hold.
- DSAR phải được phân loại theo từng tập, có quyết định ngoại lệ/giữ được thẩm định, không đóng toàn bộ bằng một nhãn.
- Nightly purge cần kiểm tra hold/retention **ở điểm phá hủy**, chống race và stale state; một snapshot eligibility từ hôm trước không đủ.
- Object versioning, vendor, search, warehouse, backup và queue cần được đánh giá riêng; không phải mọi cache phải giữ vô thời hạn.
- ACK của vendor chưa chứng minh retention/lifecycle đã thay đổi; cần phương pháp xác minh và trạng thái pending rõ.
- Khi M1 release nhưng M2 còn active, không xóa bản overlap. Với dữ liệu không còn hold/retention, tiếp tục disposition thích hợp.
- Restore phải reapply hold, rights và retention decisions mới hơn snapshot trước khi đưa dữ liệu vào sử dụng.
- KRI có thể là hold stale, dữ liệu bị giữ quá rộng, destructive delete trái hold; KCI có thể là coverage negative tests và post-release reconciliation.
- Decision record phải ghi phạm vi, version, những gì đã chứng minh, những hệ thống chưa kiểm, owner và trigger review.

</details>

## 25. Checklist legal hold và ngoại lệ xóa

### A. Nhận diện căn cứ và thẩm quyền

- [ ] Hold xuất phát từ **một nghĩa vụ/đánh giá có căn cứ cụ thể**, không chỉ từ mong muốn giữ dữ liệu.
- [ ] Nguồn yêu cầu, matter, owner, approval và điều kiện áp dụng được xác định.
- [ ] Đã phân biệt hold, retention duty thông thường, ngoại lệ xóa và hạn chế xử lý.
- [ ] Đã đánh giá luật, hợp đồng, quyền, loại bản ghi và thời điểm áp dụng, tránh tự đặt hạn chung.
- [ ] Nếu căn cứ chưa rõ, có quy trình review khẩn cấp do người có thẩm quyền ban hành.
- [ ] Có người đủ thẩm quyền thay đổi/thu hẹp/release hold theo điều kiện.

### B. Scope và data map

- [ ] Hold chỉ áp vào subject, tenant, matter, data categories và time window có liên quan.
- [ ] Những bản ngoài scope tiếp tục retention/deletion riêng.
- [ ] Đã nhận diện custodian và dữ liệu của người thứ ba khi có.
- [ ] Có inventory DB, object/version, audit, search, cache, queue, DLQ, analytics và backup.
- [ ] Có mapping bản tại vendor/subprocessor, hỗ trợ và dữ liệu dẫn xuất khi liên quan.
- [ ] Nếu cần broad hold vì giới hạn kỹ thuật, đã ghi residual risk và phương án giảm scope.

### C. Thực thi và tính nhất quán

- [ ] API, SQL, object lifecycle, scheduled jobs và các đường xóa thực tế được kiểm soát.
- [ ] Delete job kiểm tra **current effective hold** trước destructive commit, không chỉ tại thời điểm schedule.
- [ ] Có cơ chế chống race, stale cache, event đến muộn, duplicate hoặc release nhầm.
- [ ] Nhiều hold trên cùng bản được lưu rõ, release từng hold không gỡ hold khác.
- [ ] Các bản chứng cứ có integrity, source, version và chain of custody thích hợp.
- [ ] Những hệ thống chưa xác minh không bị đánh dấu verified theo suy đoán.
- [ ] Backup/DR restore áp lại hold, rights và retention hiện hành trước khi phục vụ dữ liệu.

### D. Privacy, quyền và truy cập

- [ ] Dữ liệu hold chỉ được dùng cho mục đích và quyền có căn cứ; không mặc định dùng analytics/AI/marketing.
- [ ] Access theo need-to-know, tenant/case, role, action và thời gian phù hợp.
- [ ] Export, chia sẻ counsel/vendor và chuyển khu vực được thẩm định riêng.
- [ ] DSAR được phân loại theo dataset; không bác toàn bộ chỉ vì một record đang hold.
- [ ] Quyền sửa/xóa/hạn chế được xem cùng với integrity và căn cứ giữ thật.
- [ ] Phản hồi không tuyên bố mọi dữ liệu đã xóa khi vẫn còn bản được giữ hoặc pending.
- [ ] Audit/hold registry không tạo một kho full payload và matter detail không được bảo vệ.

### E. Review, release và lifecycle

- [ ] Hold có review triggers, owner kế nhiệm và cơ chế phát hiện stale/orphaned holds.
- [ ] Khi matter thay đổi, scope được đánh giá lại, có thể thu hẹp.
- [ ] Release được phê duyệt có phạm vi/version rõ, không tự giải phóng quyền giữ khác.
- [ ] Sau release, disposition được tính lại theo retention/rights/ngoại lệ còn hiệu lực.
- [ ] Vendor tasks, search, index, export và backup được đối soát theo phương pháp phù hợp.
- [ ] Mọi bản được giữ vì hold đã chấm dứt được xử lý đúng điều kiện, không tồn tại không kiểm soát.

### F. Kiểm thử và bằng chứng

- [ ] Fixture có dữ liệu giả thực sự tồn tại ở nguồn trước test.
- [ ] Có negative tests chống xóa trong hold và positive tests xóa ngoài scope.
- [ ] Có race, duplicate, stale event, backup restore và vendor failure tests khi áp dụng.
- [ ] Test phân quyền khi tạo, xem, sửa scope và release.
- [ ] Bằng chứng ghi môi trường, build, policy version, scope, kết quả và giới hạn.
- [ ] Metrics có tổng thể, mẫu số, owner, ngưỡng hành động và phương pháp xử lý finding.
- [ ] Quyết định trạng thái tổng không vượt quá những hệ thống đã được kiểm chứng.

## 26. Thuật ngữ cần nhớ

| Thuật ngữ | Giải thích ngắn |
| --- | --- |
| **Legal hold** | Cơ chế giữ tài liệu/dữ liệu trong phạm vi có căn cứ để bảo toàn |
| **Preservation duty** | Nghĩa vụ bảo toàn theo yêu cầu/law applicable được thẩm định |
| **Retention schedule** | Quy tắc thời gian hoặc điều kiện cần giữ bản ghi theo mục đích |
| **Storage limitation** | Nguyên tắc giới hạn lưu dữ liệu theo nhu cầu và điều kiện áp dụng |
| **Deletion/erasure** | Loại bỏ dữ liệu theo lịch, quyền hoặc điều kiện được thẩm định |
| **Deletion exception** | Trường hợp có căn cứ không thực hiện xóa trong một phạm vi cụ thể |
| **Restriction of processing** | Giới hạn sử dụng dữ liệu trong những điều kiện xác định |
| **Matter/case** | Vụ việc/nghĩa vụ cụ thể làm cơ sở xác định scope cần giữ |
| **Authority/approval** | Thẩm quyền/quyết định dùng để tạo, đổi hoặc release hold |
| **Custodian** | Người hoặc đơn vị đang quản lý/giữ một nguồn chứng cứ |
| **Scope** | Nhóm bản ghi, người, thời kỳ, hệ thống, mục đích và hành động được xác định |
| **Evidence integrity** | Khả năng phát hiện thay đổi và đánh giá độ tin cậy của chứng cứ |
| **Chain of custody** | Hồ sơ nguồn, thu thập, chuyển giao, truy cập và thay đổi đối với chứng cứ |
| **Hash/digest** | Dấu vết kỹ thuật nội dung hỗ trợ kiểm tra thay đổi, không thay toàn bộ chain of custody |
| **WORM/immutability** | Cơ chế hạn chế sửa/xóa bản dữ liệu trong điều kiện cấu hình |
| **Disposition** | Quyết định và xử lý sau retention/hold: xóa, giữ, hạn chế hoặc chuyển phù hợp |
| **Data lineage** | Đường đi từ nguồn sang bản sao/dẫn xuất và bên nhận |
| **DSAR** | Yêu cầu thực hiện quyền của chủ thể dữ liệu theo luật áp dụng |
| **Vendor/subprocessor** | Bên nhận/xử lý tiếp theo vai trò và điều kiện tương ứng |
| **Acknowledged** | Bên nhận xác nhận đã nhận yêu cầu, chưa bảo đảm thực thi |
| **Verified in scope** | Có bằng chứng đạt theo phương pháp và phạm vi đã chỉ rõ |
| **Idempotency** | Thao tác lặp không tạo tác dụng ngoài dự kiến |
| **Race condition** | Hành vi sai do các thao tác đồng thời, như hold và xóa |
| **Stale event** | Sự kiện cũ có thể ghi đè quyết định hiện hành nếu không kiểm tra version |
| **Data resurrection** | Dữ liệu cũ sống lại qua backup/restore, cache hoặc event replay |
| **Residual risk** | Rủi ro còn lại sau biện pháp được kiểm chứng |
| **KRI/KCI/KPI** | Chỉ số rủi ro/hiệu lực kiểm soát/hiệu quả vận hành |
| **CAPA** | Hành động khắc phục và phòng ngừa nguyên nhân tái diễn |

**Ghi nhớ:** Legal hold không phải cách giữ dữ liệu “để dành” và không được trở thành ngoại lệ xóa mặc định. Quy trình đúng cần **căn cứ và thẩm quyền cụ thể, dữ liệu có liên quan được giới hạn, bảo toàn và phân quyền có thể kiểm chứng, quyền của cá nhân được đánh giá theo từng tập, rà soát thường xuyên, release có kiểm soát và xử lý dữ liệu sau release theo nghĩa vụ hiện hành**. Điều quan trọng ngang nhau là **không để mất chứng cứ thật sự phải bảo toàn** và **không giữ dữ liệu ngoài phạm vi khi không còn lý do phù hợp**.

### Tài liệu tham khảo định hướng

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — khi áp dụng, xem nguyên tắc giới hạn lưu trữ, quyền xóa, các ngoại lệ liên quan và hạn chế xử lý; không suy rộng sang mọi quốc gia.
- [European Data Protection Board](https://www.edpb.europa.eu/) — hướng dẫn về quyền của chủ thể dữ liệu và nghĩa vụ controller/processor theo GDPR khi phù hợp.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư, trách nhiệm tổ chức và vòng đời xử lý dữ liệu.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — tham khảo kiểm soát retention, audit, access và bảo vệ dữ liệu.
- [NIST SP 800-88 Rev. 1 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final) — tham khảo phương pháp vệ sinh/loại bỏ phương tiện dữ liệu; cần kiểm tra phiên bản hiện hành và tính phù hợp loại thiết bị.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — thực thi quyền theo đối tượng, hành động và ngữ cảnh.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — giảm dữ liệu nhạy cảm trong log và kiểm soát bảo vệ audit.

> **Lưu ý áp dụng:** Đây là tài liệu đào tạo về kiến trúc, quản trị lưu giữ và quyền riêng tư, **không phải tư vấn pháp lý, quyết định legal hold có hiệu lực hay xác nhận một hệ thống thực đã bảo toàn/xóa đúng**. Căn cứ phát sinh nghĩa vụ, thời điểm hold, ngoại lệ xóa, loại tài liệu, cách giữ chứng cứ, quyền của người có dữ liệu, thời hạn, thẩm quyền giải phóng, xử lý backup và chia sẻ xuyên biên giới **phụ thuộc pháp luật, hợp đồng, mệnh lệnh và sự kiện cụ thể tại thời điểm áp dụng**. Không dùng một cờ cấu hình, một policy YAML, một phản hồi ACK của vendor hoặc một test PASS trong sandbox để khẳng định mọi chứng cứ đã được giữ hoặc mọi dữ liệu khác đã được xóa hoàn toàn.
