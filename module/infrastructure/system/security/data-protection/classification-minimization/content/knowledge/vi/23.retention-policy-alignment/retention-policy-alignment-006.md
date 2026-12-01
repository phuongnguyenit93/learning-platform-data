# Legal hold: bảo toàn dữ liệu có căn cứ mà không phá vỡ retention và minimization

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **legal hold** (yêu cầu tạm giữ/bảo toàn dữ liệu phục vụ mục đích pháp lý) và vị trí của nó trong **retention policy alignment** và **storage minimization**.
2. Phân biệt legal hold với **retention schedule, archive, backup, immutable storage, incident preservation, access restriction và yêu cầu xóa của chủ thể dữ liệu**.
3. Xác định **sự kiện kích hoạt, căn cứ, thẩm quyền, phạm vi dữ liệu, người quản lý, điều kiện giải tỏa và lịch rà soát** cho một hold cụ thể.
4. Thiết kế **legal-hold lifecycle** có phê duyệt, thông báo, preservation, đối soát, kiểm toán và giải tỏa mà không đình chỉ chính sách xóa cho toàn hệ thống.
5. Xây quy tắc xử lý **nhiều hold chồng lấn**, dữ liệu bị giữ vì các mục đích khác nhau, trạng thái mâu thuẫn và race condition với job xóa.
6. Bảo vệ **tính toàn vẹn, nguồn gốc, khả năng giải trình và quyền truy cập** của dữ liệu/chứng cứ được giữ; nhận diện giới hạn của snapshot, hash, WORM và audit log.
7. Kiểm soát hold tại **database, file/object storage, email/ticket, queue, log, backup, warehouse, thiết bị, test và bên thứ ba** theo phạm vi có thể thực thi.
8. Viết ví dụ **metadata YAML, SQL, Java/Spring Boot-style pseudocode, sơ đồ Mermaid và bộ test** để triển khai và kiểm chứng.
9. Đánh giá giao điểm với **quyền riêng tư, mục đích xử lý, minimization, retention/xóa, security incident và yêu cầu của người liên quan** mà không suy diễn một ngoại lệ pháp luật áp dụng cho mọi tình huống.

> **Nguyên tắc trung tâm:** Legal hold là một **ngoại lệ giữ dữ liệu có căn cứ, được phê duyệt và có phạm vi**. Nó có thể tạm ngăn xóa thông thường đối với **dữ liệu cần bảo toàn**, nhưng **không tự tạo quyền đọc, xuất, phân tích, tiếp thị hoặc giữ vô thời hạn** mọi dữ liệu khác.

Bài thuộc chương **Retention liên kết** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích/phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

**Lưu ý phạm vi:** Thuật ngữ, điều kiện phát sinh nghĩa vụ bảo toàn, người có thẩm quyền, thời điểm thông báo và việc xử lý yêu cầu xóa thay đổi theo pháp luật, loại vụ việc, ngành và hợp đồng. Tài liệu này trình bày **kiến trúc quản trị và kiểm soát kỹ thuật minh họa**, không đưa ra ý kiến pháp lý cho một vụ việc hoặc một quốc gia cụ thể.

## 1. Legal hold là gì?

**Legal hold** là quá trình có kiểm soát nhằm **bảo toàn những tài liệu, dữ liệu hoặc hồ sơ có liên quan** tới một yêu cầu/vụ việc/nghĩa vụ pháp lý đã được xác định, sao cho chúng không bị xóa hay thay đổi không phù hợp trong thời gian nghĩa vụ bảo toàn còn hiệu lực.

Ví dụ minh họa:

- Một tranh chấp giao hàng liên quan tới **một nhóm order ID và khoảng thời gian cụ thể**.
- Một yêu cầu điều tra hoặc kiểm tra hợp lệ cần **nhật ký truy cập của một tài nguyên trong kỳ xác định**.
- Một vụ việc nhân sự cần bảo toàn **thông điệp, tài liệu hoặc giao tiếp liên quan trực tiếp**.
- Một tình huống có yêu cầu bảo toàn chứng cứ điện tử đã được bộ phận có thẩm quyền xác nhận.

Dữ liệu có thể đang chịu quy tắc retention thông thường. Hold yêu cầu hệ thống **không thực hiện bước xóa làm mất dữ liệu thuộc phạm vi**, trong khi tiếp tục thực hiện kiểm soát tối thiểu hóa đối với phần không liên quan.

### 1.1. Hai câu hỏi độc lập

**Câu hỏi retention:** Dữ liệu thường được giữ trong bao lâu, vì mục đích nào, và hết hạn phải làm gì?

**Câu hỏi legal hold:** Có quyết định bảo toàn hợp lệ nào đang áp dụng cho **đúng bản ghi/field/version/tài sản** này không, và quyết định đó yêu cầu điều gì?

Một row đã hết thời hạn giữ thông thường vẫn có thể **tạm chưa xóa** nếu thuộc một hold hiệu lực. Nhưng bản ghi không thuộc hold phải tiếp tục theo retention policy bình thường.

### 1.2. Hold không thay cho kiểm kê dữ liệu

Nếu tổ chức không biết dữ liệu nằm ở đâu, hold có thể chỉ dừng xóa ở database chính mà bỏ qua:

- Log, ticket và email.
- Bản sao phục vụ BI.
- File export và attachment.
- Cache, event archive và queue.
- Snapshot, backup và môi trường phục hồi.
- Hệ thống bên nhận/đối tác.
- Tài liệu phi cấu trúc, ghi chú hoặc thiết bị được quản lý.

Vì vậy một hold cần **data map và copy scope** phù hợp, không chỉ một cờ HOLD trên row.

## 2. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Mục đích chính | Có thay thế legal hold không? |
|---|---|---|
| **Retention schedule** | Định nghĩa lý do/thời hạn/hành động giữ bình thường | Không; hold là ngoại lệ liên kết với schedule |
| **Deletion policy** | Chỉ ra khi nào và cách xóa dữ liệu | Phải xét hold trước khi thực hiện |
| **Legal hold** | Tạm bảo toàn dữ liệu có liên quan cho nghĩa vụ/vụ việc | Không mặc định là nơi lưu hoặc quyền truy cập |
| **Archive** | Lưu dữ liệu ít truy cập theo mục đích | Không; archive vẫn cần căn cứ và vòng đời |
| **Backup** | Khôi phục khả năng vận hành | Không; backup không phải mặc định là kho chứng cứ |
| **Immutable/WORM storage** | Hạn chế sửa/xóa trong thời gian cấu hình | Công cụ có thể hỗ trợ, nhưng không tạo căn cứ hoặc scope |
| **Soft delete** | Ẩn hoặc đánh dấu không còn hoạt động | Không bảo đảm bảo toàn tính toàn vẹn hoặc xóa thật |
| **Incident preservation** | Bảo toàn dữ liệu phục vụ điều tra sự cố | Có thể liên quan, nhưng chưa chắc là legal hold đã được phê duyệt |
| **Access restriction** | Chỉ người/mục đích phù hợp được dùng | Cần áp cùng hold, nhưng không thay yêu cầu bảo toàn |
| **Anonymization** | Giảm khả năng nhận diện theo tiêu chí phù hợp | Có thể phá chứng cứ cần thiết nếu làm trước khi xác định scope |
| **Chain of custody** | Truy vết nguồn gốc và thao tác đối với chứng cứ | Hỗ trợ độ tin cậy của bảo toàn; không phải căn cứ giữ |
| **eDiscovery** | Quy trình tìm, thu thập, xem xét và cung cấp tài liệu điện tử | Một số bước có thể dùng dữ liệu legal hold; cần quyền riêng |

### 2.1. Hold không phải một TTL rất dài

Thời gian hold phụ thuộc điều kiện của vụ việc và quyết định có thẩm quyền; không nên thay nó bằng **TTL 100 năm** rồi quên rà soát. Cần ghi **review date, release condition và owner**, dù chưa biết ngày kết thúc chính xác.

### 2.2. Chuyển sang archive không tự đáp ứng hold

Một archive có thể đã:

- Loại metadata gốc.
- Nén hoặc biến đổi format.
- Mất revision history.
- Không lưu attachment.
- Cho phép sửa hoặc overwrite.

Nếu những thuộc tính đó cần được bảo toàn theo scope, phải thiết kế preservation cụ thể. Mặt khác, **không cần tạo raw copy mới** chỉ để chứng minh đã “archive” nếu có phương án bảo toàn phù hợp ngay trong hệ thống.

### 2.3. Mã hóa và WORM là biện pháp bổ sung

Một snapshot được mã hóa hoặc đánh dấu immutable không chứng minh rằng:

- Dữ liệu đúng đối tượng đã được giữ.
- Nguồn gốc và thời điểm chính xác.
- Người không có thẩm quyền chưa xem dữ liệu.
- Không có bản sao khác bị chỉnh sửa.
- Thời hạn hold có căn cứ.
- Khóa giải mã còn được quản lý và có thể truy cập hợp lệ.

Cần nhìn **quy trình quản trị cùng cấu hình kỹ thuật**.

## 3. Mối liên hệ Legal hold với Retention liên kết

**Retention policy alignment** là việc giữ cho những quyết định về dữ liệu, mục đích, căn cứ, thời gian, hệ thống và bản sao **nhất quán** khi có một nghĩa vụ ngoại lệ.

### 3.1. Retention mặc định và hold

~~~mermaid
flowchart TD
    A["Dữ liệu + purpose + retention policy"] --> B["Tính mốc review / deletion eligibility"]
    B --> C{"Có hold hiệu lực áp đúng dữ liệu?"}
    C -- "Không" --> D["Áp retention / purge thông thường"]
    C -- "Có" --> E["Chỉ preserve phần thuộc scope"]
    E --> F["Restrict access và purpose"]
    F --> G["Review hold định kỳ/sự kiện"]
    G --> H{"Hold còn hiệu lực?"}
    H -- "Có" --> E
    H -- "Không" --> I["Release hold và tái đánh giá tất cả retention rules"]
    I --> B
~~~

Sơ đồ mô tả **ý định quản trị**. Trong hệ thống thật cần thêm trạng thái lỗi, multiple holds, concurrency, backup, approvals và audit.

### 3.2. Không có quyền ưu tiên tuyệt đối cho mọi trường hợp

Không xây quy tắc đơn giản kiểu:

~~~text
IF legal_hold=true THEN ignore every other policy forever
~~~

Thay vào đó:

- Hold phải được tạo và duy trì theo **căn cứ và quyết định hợp lệ**.
- Chỉ **tạm hoãn thao tác không phù hợp với nghĩa vụ bảo toàn** cho dữ liệu thuộc scope.
- Có thể vẫn cần **hạn chế xử lý khác**, masking ở những người không phục vụ vụ việc và bảo mật nghiêm ngặt.
- Xác định những nghĩa vụ khác có thể xung đột và **chuyển tới người có thẩm quyền đánh giá**, không tự kết luận bằng một flag.

### 3.3. Còn nhiều purpose khác nhau

Một hồ sơ đơn hàng có thể phục vụ:

1. Giao hàng.
2. Hỗ trợ khiếu nại.
3. Nghĩa vụ lưu hồ sơ cụ thể.
4. Legal hold cho một tranh chấp riêng.
5. Báo cáo tổng hợp không cần địa chỉ.

Khi hold xuất hiện, **không cho phép tự phục hồi mọi mục đích đã hết hiệu lực**. Purpose reporting không được quyền lấy raw address chỉ vì hồ sơ đang held.

### 3.4. Hold là ngoại lệ của thao tác xóa, không phải của data governance

Data catalog vẫn phải ghi category, sensitivity, purpose, owner, recipient, retention policy và lineage. Hold chỉ thêm một **lớp nghĩa vụ bảo toàn có scope** và kiểm soát tương ứng.

## 4. Khi nào xem xét tạo legal hold?

Những trigger có thể cần **đánh giá có phải bảo toàn hay không**, ví dụ:

- Thông báo tranh chấp hoặc yêu cầu chính thức.
- Yêu cầu bảo toàn dữ liệu/chứng cứ từ chủ thể có thẩm quyền.
- Một thủ tục hoặc quá trình xem xét pháp lý đã được tổ chức xác nhận.
- Thông tin về khả năng phát sinh nghĩa vụ bảo toàn trong bối cảnh cụ thể.
- Yêu cầu nội bộ của bộ phận pháp chế/compliance có tham chiếu vụ việc.

**Không phải mỗi khi có complaint hoặc incident là tự động tạo một legal hold vô hạn.** Trước khi kích hoạt cần quy trình xác định căn cứ, phạm vi và thẩm quyền phù hợp.

### 4.1. Intake tối thiểu

| Câu hỏi | Mục đích |
|---|---|
| **Ai yêu cầu?** | Xác minh requester và authority |
| **Liên quan vụ việc nào?** | Case ID và loại nhu cầu |
| **Căn cứ bảo toàn là gì?** | Tham chiếu quyết định/đánh giá |
| **Tài sản nào liên quan?** | Dataset, row, field, tài liệu, version |
| **Mốc thời gian nào?** | Khoảng dữ liệu cần bảo toàn |
| **Ai đang quản lý?** | Data owner, custodian, system owner |
| **Có dữ liệu đặc biệt nhạy cảm?** | Kiểm soát truy cập phù hợp |
| **Có bên nhận/đối tác?** | Data map và phối hợp |
| **Có tác vụ xóa sắp chạy?** | Urgent preservation controls |
| **Ai phê duyệt và review?** | Tách yêu cầu, phê duyệt và thực thi |

### 4.2. Quyết định phải được tạo trước khi thay policy

Một helpdesk ticket chưa được xác minh không nên tự làm toàn bộ retention scheduler dừng chạy. Quy trình có thể có trạng thái **REQUESTED** và **APPROVED**, có đường xử lý khẩn cấp theo thẩm quyền khi cần.

### 4.3. Yêu cầu về pháp luật cụ thể phải được xác nhận

Thẩm quyền, thời điểm phát sinh nghĩa vụ và phạm vi bắt buộc phụ thuộc khuôn khổ áp dụng. Worker, developer hoặc policy engine không được tự suy từ từ khóa “dispute” ra một quy tắc pháp luật chung.

## 5. Scope: giữ đúng dữ liệu cần thiết

Bước quan trọng nhất của minimization là **thu hẹp scope** đủ đáp ứng nghĩa vụ mà không giữ cả hệ thống.

### 5.1. Các chiều của hold

| Chiều | Ví dụ minh họa |
|---|---|
| **Case** | DISPUTE_DEMO_2026_01 |
| **Asset/system** | orders, delivery_events, support_tickets |
| **Record identity** | Một tập order ID đã xác minh |
| **Field/category** | Địa chỉ giao, trạng thái, chứng từ cần thiết |
| **Version** | Trạng thái tại thời điểm giao hoặc revision liên quan |
| **Time window** | Các sự kiện trong khoảng được duyệt |
| **Custodian** | Nhân viên/đơn vị quản lý thông tin liên quan |
| **Recipient** | Bộ phận/cơ quan xử lý theo nhiệm vụ |
| **Copy location** | Primary, log, archive, attachment, backup |
| **Purpose** | Evidence preservation cho case cụ thể |
| **Access operations** | Preserve, view, review, export theo quyền |
| **Review/release** | Mốc đánh giá lại và điều kiện kết thúc |

### 5.2. Không đồng nhất row với chứng cứ

Một order row có thể chứa:

~~~text
order_id
created_at
delivery_closed_at
recipient_name
shipping_address
payment_reference
customer_email
support_notes
marketing_preferences
~~~

Vụ việc liên quan tới việc giao một kiện hàng có thể cần **địa chỉ, mốc giao và nhật ký giao nhận**, nhưng không mặc định cần giữ **toàn bộ marketing_preferences** hoặc lịch sử khách khác.

Tuy nhiên, việc chọn bớt field **không được làm sai lệch chứng cứ cần bảo toàn**. Phải xác định scope cùng người có thẩm quyền trước khi tách hoặc biến đổi dữ liệu có ý nghĩa chứng cứ.

### 5.3. Scope theo identity phải ổn định

Một bộ filter như **status = DELIVERED** quá rộng và có thể thay đổi theo thời gian. Nên dùng tập record được xác định theo dữ kiện đáng tin cậy, case ID, mốc, version và quy tắc mở rộng scope đã duyệt.

### 5.4. Hold theo thời gian không đồng nghĩa giữ mọi dữ liệu của kỳ

Khoảng 01–31 của một tháng chỉ là một chiều. Cần thêm **asset/record/custodian/content relevance** để tránh bảo toàn mọi dữ liệu cá nhân của toàn bộ khách hàng.

### 5.5. Scope có thể phải mở rộng

Nếu qua review xác định dữ liệu liên quan mới, scope cần được **amend** với version, lý do, approver và impact đến các adapter. Không âm thầm sửa query filter rồi coi là quyết định cũ.

### 5.6. Scope có thể được thu hẹp

Khi một phần vụ việc không còn liên quan, có thể release **một phần hold** theo quyết định có thẩm quyền. Những bản ghi vẫn thuộc hold khác hoặc retention khác phải được xử lý đúng, không xóa hàng loạt.

## 6. Legal hold record và những trường cần có

Một bản ghi hold có thể cần:

~~~text
hold_id
case_reference
authority_reference
approved_purpose
approved_by
requested_by
effective_at
status
scope_version
asset_ids / record_selector_ref
data_categories
source_systems
known_copy_scope
custodian_ids
preservation_method
review_owner
next_review_at
release_conditions
release_decision_ref
created_at / modified_at
audit_reference
~~~

### 6.1. Tách metadata và nội dung chứng cứ

Hold registry nên lưu **tham chiếu, scope, policy và trạng thái**, không tự nhân bản raw email, địa chỉ hoặc nội dung hồ sơ vào mỗi bản ghi metadata.

### 6.2. Bảo vệ registry

Đây là tài nguyên nhạy cảm vì có thể tiết lộ:

- Ai hoặc đối tượng nào liên quan tới một vụ việc.
- Loại tài liệu/chứng cứ đang được giữ.
- Thời gian và phạm vi điều tra.
- Người phê duyệt và đơn vị tham gia.

Registry cần quyền, audit, retention và chống sửa trái phép như các dữ liệu nhạy cảm khác.

### 6.3. Hold ID không được thay thế chứng cứ căn cứ

Một chuỗi **HOLD_DEMO_001** chỉ là định danh. Quyết định thực tế phải liên kết tới hồ sơ được phê duyệt, điều kiện và scope xác minh được.

### 6.4. Không đặt ngày hết hold cố định khi chưa có căn cứ

**next_review_at** khác **auto_release_at**. Có thể cần rà soát đúng kỳ mà vẫn chưa đủ điều kiện giải tỏa; không tự giải tỏa legal hold khi đến ngày review mà chưa có quyết định.

## 7. Vòng đời legal hold

Một workflow tổng quan:

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B["Legal/compliance evaluation"]
    B --> C{"Approved?"}
    C -- "Không" --> R["REJECTED / documented"]
    C -- "Có" --> D["APPROVED + scope/version"]
    D --> E["PRESERVATION_IN_PROGRESS"]
    E --> F{"All required assets addressed?"}
    F -- "Không" --> G["PARTIAL / FAILED + escalation"]
    G --> E
    F -- "Có" --> H["ACTIVE + access restrictions"]
    H --> I["Review scope, custodians, copies"]
    I --> J{"Hold still required?"}
    J -- "Có / amended" --> K["Update scope/version & preserve"]
    K --> H
    J -- "Không / partial release" --> L["RELEASE_AUTHORIZED"]
    L --> M["Re-evaluate other holds and retention rules"]
    M --> N["RELEASED + evidence / lifecycle resume"]
~~~

### 7.1. REQUESTED

Tiếp nhận và phân loại. Có thể tồn tại yêu cầu khẩn cấp, nhưng không được coi mọi request là authorization cuối cùng. Theo quy trình phù hợp, cần bảo đảm không làm mất chứng cứ trong khi xử lý yêu cầu có căn cứ; cách làm cụ thể phải được phê duyệt.

### 7.2. APPROVED

Ghi người phê duyệt, purpose, scope, effective event và chính sách xử lý.

### 7.3. PRESERVATION_IN_PROGRESS

Xác định source/copies, áp biện pháp ngăn xóa và bảo toàn tính toàn vẹn. Cần theo dõi từng đích; không báo ACTIVE đầy đủ nếu chỉ một phần asset đã được xử lý.

### 7.4. ACTIVE

Giữ đúng scope, có quyền hẹp, audit, kiểm tra những bản sao liên quan và xử lý thay đổi ở upstream/downstream.

### 7.5. REVIEW/AMEND

Xem case còn hoạt động không, scope có phù hợp không, có thêm custodian/record hay dữ liệu đã hết liên quan không. Tạo version, không xóa lịch sử quyết định.

### 7.6. RELEASE

Người có thẩm quyền xác nhận phần nào được giải tỏa, các hold khác còn hiệu lực không và retention thông thường yêu cầu gì. **Release không mặc định xóa ngay**, nhưng có thể làm record trở thành đủ điều kiện xóa.

### 7.7. EVIDENCE

Ghi kỹ thuật nào đã chạy, khi nào, trên những asset nào, bởi ai, thành công hay lỗi. Evidence phải giảm raw payload và bảo vệ tính toàn vẹn.

## 8. Nhiều legal hold chồng lấn

Một record có thể thuộc **hai hoặc nhiều hold hiệu lực**. Xóa hoặc thay đổi dữ liệu phải tính đến **tập holds đang áp dụng**, không chỉ một cờ boolean.

### 8.1. Ví dụ

- **HOLD_A**: bảo toàn order_001 vì tranh chấp giao hàng.
- **HOLD_B**: bảo toàn order_001 và order_002 vì một nghĩa vụ khác.
- **HOLD_C**: bảo toàn attachment của order_001.

Khi **HOLD_A** được release:

- order_001 vẫn chịu HOLD_B.
- attachment của order_001 vẫn có thể chịu HOLD_C.
- order_002 vẫn chịu HOLD_B.
- Các dữ liệu khác không thuộc hold được đánh giá theo retention thường.

### 8.2. Quy tắc điều kiện

~~~text
canDelete(assetOrFragment):
    if any currently effective approved hold
       requires preservation of this exact asset/fragment/version:
        return false

    return normalRetentionAndOtherObligationsPermitDeletion(assetOrFragment)
~~~

Đây là mô hình khái niệm; trong hệ thống có nhiều loại nghĩa vụ hoặc xung đột pháp lý cần **decision policy với người có thẩm quyền** chứ không chỉ một hàm bool.

### 8.3. Không xóa chỉ vì một hold kết thúc

Một lệnh **release HOLD_A** phải gỡ **quan hệ HOLD_A ↔ asset**, không xóa trực tiếp tất cả asset từng thuộc A.

### 8.4. Hold cùng record nhưng khác field/version

HOLD_A có thể cần version giao hàng, HOLD_B cần một bản chứng từ. Cần ghi scope đủ chi tiết để bảo toàn phần cần mà không vì đơn giản kỹ thuật mà mở quyền hoặc giữ toàn bộ dữ liệu ngoài phạm vi.

### 8.5. Một hold hết review không tự hết hiệu lực

Mốc review quá hạn là **tín hiệu cần escalation**, không phải điều kiện tự động purge, trừ khi quy trình đã xác định rõ quyền và điều kiện giải tỏa hợp lệ.

## 9. State machine retention kết hợp hold

Để tránh boolean trạng thái nhập nhằng, có thể mô hình:

| Trạng thái dữ liệu | Điều kiện | Hành động |
|---|---|---|
| ACTIVE | Purpose nghiệp vụ còn hiệu lực | Truy cập đúng nhiệm vụ |
| LIMITED_USE | Purpose chính kết thúc nhưng lý do giữ hẹp còn | Hạn chế quyền và thao tác |
| DELETION_ELIGIBLE | Không còn lý do giữ và không có hold hiệu lực | Đưa vào lifecycle purge |
| HOLD_PENDING_REVIEW | Có yêu cầu mới cần đánh giá khẩn theo quy trình | Kiểm soát tạm phù hợp thẩm quyền |
| HELD | Có hold được duyệt và đang áp scope | Bảo toàn và hạn chế sử dụng |
| HOLD_RELEASED | Hold cụ thể đã giải tỏa | Tái đánh giá các hold/nghĩa vụ khác |
| PURGE_IN_PROGRESS | Hợp lệ để thực hiện xóa | Idempotent workflow, retry/verification |
| PURGED_OR_TRANSFORMED | Hoàn tất hành động theo policy | Lưu evidence tối thiểu nếu phù hợp |

### 9.1. Không ghi đè state duy nhất

Nếu trạng thái nghiệp vụ **ACTIVE** và hold cùng tồn tại, một trường **status=HELD** có thể làm mất thông tin rằng đơn đang hoạt động. Tốt hơn là tách:

- Business lifecycle.
- Retention eligibility.
- Effective hold associations.
- Access/purpose restrictions.
- Deletion workflow progress.

### 9.2. Cần lịch sử hiệu lực

Một hold tạo tại T2 cho dữ liệu từ T1 cần ghi **mốc hiệu lực và phạm vi dữ liệu hồi cứu** rõ. Không suy ngược rằng mọi bản ghi từng tồn tại đều đã được preserve nếu đã xóa trước khi nhận và áp dụng hold.

### 9.3. Dữ liệu đã xóa trước hold

Không tự tuyên bố có thể phục hồi mọi dữ liệu đã xóa. Phải đánh giá các bản sao còn tồn tại, backup/retention và nghĩa vụ áp dụng; nếu không thể phục hồi, cần **ghi hạn chế và xử lý theo quy trình** thay vì tạo dữ liệu giả làm chứng cứ.

## 10. Purpose restriction và least privilege trong hold

Một hồ sơ giữ để bảo toàn **không trở thành data lake nội bộ cho mọi nhóm**.

### 10.1. Những vai trò thường cần tách

| Vai trò | Quyền phù hợp với nhiệm vụ | Không nên mặc định |
|---|---|---|
| Legal/compliance approver | Duyệt scope, review, release | Trực tiếp sửa raw evidence không kiểm soát |
| Data owner | Xác định asset, field, data map | Tự phê duyệt mọi quyền xuất nhạy cảm |
| Preservation operator | Thực thi bảo toàn theo approved scope | Xem mọi chứng cứ hoặc mở rộng scope tùy ý |
| Case reviewer | Đọc đúng evidence được phân công | Bulk export toàn bộ hồ sơ |
| Security auditor | Xem metadata/audit cần thiết | Đọc nguyên văn nội dung cá nhân không cần |
| System/DB operator | Giữ dịch vụ và triển khai policy | Dùng backup để nghiên cứu dữ liệu |
| External recipient | Nhận đúng tài liệu theo quyết định | Onward share và giữ ngoài scope |
| Retention worker | Tôn trọng hold khi purge | Thay legal approval hoặc xóa hold record |

### 10.2. Hạn chế thao tác riêng biệt

Được phép **PRESERVE** không đồng nghĩa **READ_RAW**, **EXPORT**, **MODIFY**, **DELETE**, **SHARE** hay **GRANT_ACCESS**.

### 10.3. Just-in-time và two-person control

Đối với việc tải raw evidence hoặc thay scope quan trọng, có thể áp dụng **temporary elevation, approval độc lập, session audit và expiry** theo mức rủi ro.

### 10.4. Bảo mật không được hy sinh khi có hold

Vẫn cần:

- Mã hóa trong lưu/truyền và quản lý khóa.
- IAM theo nhiệm vụ.
- Kiểm soát tenant, record, field.
- Hạn chế log/raw payload.
- Truy cập có audit.
- DLP hoặc kiểm tra export khi phù hợp.
- Retention của audit/evidence.
- Kiểm soát bản sao ở vùng khác.

### 10.5. Thu hồi quyền người review

Khi case được chuyển cho người khác hoặc họ rời tổ chức, quyền từng được cấp phải được xét lại. Hold còn hiệu lực không tự kéo dài mọi quyền con người.

## 11. Bảo toàn chứng cứ và tính toàn vẹn

**Preservation** phải tránh dữ liệu bị thay đổi/biến mất ngoài chính sách nhưng cũng cần chứng minh **dữ liệu nào đã được thu và xử lý**.

### 11.1. Một hồ sơ provenance có thể gồm

- Asset/custodian/source system.
- Scope version và case reference.
- Mốc thu thập, timezone, snapshot point.
- Người hoặc workload thực hiện.
- Phương pháp capture.
- Hash/checksum của artifact nếu phù hợp.
- Metadata version, định dạng và quan hệ attachment.
- Danh sách chuyển giao/truy cập.
- Môi trường lưu, chính sách quyền và khóa.
- Kết quả kiểm tra toàn vẹn sau di chuyển/restore.

### 11.2. Hash có tác dụng gì?

Hash có thể giúp kiểm tra artifact **có thay đổi so với một bản đối chiếu đã được tạo hay không**, nếu cách tính và bảo vệ mốc đối chiếu phù hợp.

Hash **không tự chứng minh**:

- Artifact vốn được thu đúng.
- Nguồn không bị giả mạo trước khi hash.
- Người thu có thẩm quyền.
- Timestamp không sai.
- File đầy đủ mọi version/custodian.
- Dữ liệu không có bản sao khác đã thay đổi.

Vì vậy cần chain of custody, controls và context.

### 11.3. Chain of custody

Mỗi lần **thu, chuyển, tạo bản sao phục vụ review, mở, xuất hoặc xử lý** có thể cần dấu vết:

~~~text
event_id
case_id
hold_id
artifact_reference
actor_reference
action
timestamp
source_location
destination_location
authorization_reference
integrity_check_reference
outcome
~~~

Metadata audit nên đủ giải trình nhưng không chứa raw evidence không cần.

### 11.4. Bản gốc và bản làm việc

Nếu review đòi tìm kiếm/highlight/redact, nên phân biệt:

- **Preserved original** hoặc representation giữ tính toàn vẹn theo yêu cầu.
- **Working copy** dùng để review.
- **Disclosure/export copy** được chuẩn bị theo quyền và phạm vi.

Không sửa bản gốc chỉ để tạo một bản che thông tin cho bên nhận, nếu việc đó làm sai mục đích preservation.

### 11.5. Clock và các hệ thống khác nhau

Thời điểm trong log, DB, email và file có thể dùng múi giờ và nguồn đồng hồ khác. Khi đối chiếu event cần metadata về **event time, ingest time, timezone và độ chính xác**, không tự coi mọi timestamp là một chuẩn hoàn hảo.

## 12. Thiết kế legal hold trong database quan hệ

Một cách tiếp cận là tách bảng **hold registry** và **hold–asset associations**.

### 12.1. Schema minh họa

~~~sql
-- PostgreSQL-style illustrative DDL.
CREATE TABLE legal_hold (
    hold_id VARCHAR(80) PRIMARY KEY,
    case_reference VARCHAR(120) NOT NULL,
    scope_version INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL,
    approved_by VARCHAR(100),
    approved_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ,
    release_reference VARCHAR(120)
);

CREATE TABLE legal_hold_asset (
    hold_id VARCHAR(80) NOT NULL REFERENCES legal_hold(hold_id),
    asset_reference VARCHAR(160) NOT NULL,
    fragment_scope VARCHAR(120) NOT NULL,
    association_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (hold_id, asset_reference, fragment_scope)
);
~~~

**Không phải schema production đầy đủ.** Trong thực tế cần tenant, classification, immutable audit, referential integrity, encryption, access control, event version và những trường theo hệ thống.

### 12.2. Không chỉ có cờ held=true

Một flag đơn:

~~~text
orders.legal_hold = true
~~~

không cho biết **hold nào, vì sao, ai duyệt, giữ những field nào, tới khi nào review, có hold khác không**. Nó dễ dẫn tới xóa sai khi có nhiều hold hoặc mở rộng scope quá mức.

### 12.3. Query kiểm tra effective holds

~~~sql
-- Ý định logic: tìm hold đang hiệu lực cho asset cụ thể.
SELECT COUNT(*) AS active_hold_count
FROM legal_hold_asset ha
JOIN legal_hold h ON h.hold_id = ha.hold_id
WHERE ha.asset_reference = :asset_reference
  AND ha.association_state = 'ACTIVE'
  AND h.status = 'ACTIVE';
~~~

Query chỉ minh họa; phải xét **fragment scope, tenant, policy version, time window, trạng thái đang preserve, quyết định tạm thời và race** ở implementation.

### 12.4. Không xóa theo một câu SQL chỉ xét expired_at

Anti-pattern:

~~~sql
DELETE FROM orders
WHERE retention_eligible_at < CURRENT_TIMESTAMP;
~~~

Lệnh này bỏ qua hold và các nghĩa vụ giữ có hiệu lực. Một cách an toàn hơn là **eligibility evaluator** tái kiểm tra trong transaction/lock phù hợp, áp scope và gọi lifecycle workflow.

### 12.5. Retention field-level

Nếu row phải còn vì status giao dịch nhưng **shipping_address** chỉ bị hold cho một số đơn, job không nên mặc định giữ mọi field của mọi row. Tuy nhiên, nếu bản ghi cần bảo toàn nguyên trạng để bảo vệ tính chứng cứ, phải đánh giá **không chỉnh sửa bản preserved original** và xử lý các biểu diễn phục vụ nghiệp vụ riêng.

## 13. Object storage, tài liệu và dữ liệu phi cấu trúc

Hold không chỉ áp cho bản ghi có cấu trúc; có thể áp cho:

- PDF/ảnh chứng từ giao hàng.
- File ghi âm, video hoặc ảnh sự cố.
- Email và attachment.
- Chat/ticket thread.
- Tài liệu cộng tác có revision history.
- File xuất hoặc báo cáo.
- Cấu hình, log kỹ thuật có liên quan.
- Notebook hoặc artifact đang chứa chứng cứ.

### 13.1. Scope tài liệu

Đối với tài liệu, cần xem:

- Content bản gốc.
- Revision history.
- Attachment và linked files.
- Metadata tác giả/thời điểm.
- Thông tin phiên bản và access history.
- Các tài liệu nằm trong cùng bộ nhưng không liên quan.
- Liên kết và quyền chia sẻ tiếp.

Không giả định chỉ giữ nội dung hiện tại của file là đủ cho mọi vụ việc.

### 13.2. Object versioning

Bucket có versioning hoặc object lock có thể giúp giữ version đã xác định. Tuy nhiên phải kiểm tra:

- Policy quyền xóa/thay version.
- Thời gian giữ và khả năng release phù hợp.
- Lifecycle cleanup có skip held object không.
- Các bản sao khác hoặc replication.
- Chi phí và giới hạn kỹ thuật khi mở rộng hold.
- Thao tác export/download được kiểm soát.

### 13.3. Không đặt retention không thể giải tỏa một cách tùy tiện

Nếu bật immutable retention quá dài và hệ thống không cho giảm trước hạn, dữ liệu có thể tồn tại vượt nhu cầu sau release. Cần thiết kế thời hạn và chế độ bảo toàn **phù hợp pháp lý và khả năng kỹ thuật**, không lựa chọn “giữ mãi” vì triển khai dễ.

### 13.4. Search/index

Một index có thể chứa trích đoạn hoặc metadata của tài liệu. Preservation có thể cần xem version và tác động của reindex; access minimization phải tránh search index trở thành đường xem chứng cứ ngoài scope.

## 14. Email, log và audit dưới legal hold

### 14.1. Email và collaboration

Hold có thể liên quan tới mailbox hoặc những thread cụ thể, nhưng không tự cho phép đọc toàn bộ thư cá nhân/nhân viên. Cần xác định **custodian, thời gian, scope và nền tảng bảo toàn**, cùng quyền cho reviewer.

### 14.2. Log cần được giữ đến đâu?

Một vụ việc có thể cần **audit event của một resource hoặc một thời kỳ**. Không đồng nghĩa cần giữ mọi access log của toàn tổ chức vô hạn.

Có thể bảo toàn:

~~~json
{
  "event_type": "ORDER_ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "order_reference": "DEMO_ORDER",
  "purpose_id": "PHYSICAL_DELIVERY",
  "decision": "ALLOW",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

Ví dụ này không dùng thông tin người thật. Bản thân actor/order reference vẫn có thể liên kết nên cũng cần classification, access và retention.

### 14.3. Không nhân raw evidence vào audit

Audit nên ghi **mã artifact, operation, actor, thời điểm, quyết định và evidence reference**, không copy toàn bộ email/địa chỉ/token vào log mỗi lần reviewer mở file.

### 14.4. Log bị ghi sai trước khi hold

Nếu log trước đây chứa secret hoặc PII không cần, không tự ý xóa bằng một job dọn khi log đã thuộc hold. Cần phân loại incident/risk và trao đổi với người có thẩm quyền về việc **bảo toàn đúng scope đồng thời hạn chế truy cập hoặc tạo bản review đã redacted**.

### 14.5. Audit có thể bị thay đổi không?

Các bản ghi audit quan trọng nên có kiểm soát tính toàn vẹn, quyền sửa/xóa và chính sách bảo quản. Tuy nhiên **append-only log** không tự chứng minh mọi sự kiện đã được ghi; cần giám sát khả năng thiếu event và nguồn nhận.

## 15. eDiscovery, review và chia sẻ chứng cứ

**Bảo toàn** và **công bố/chuyển giao** là hai hành động khác nhau.

### 15.1. Những giai đoạn có thể gặp

1. Xác định nguồn và phạm vi.
2. Bảo toàn dữ liệu.
3. Thu thập hoặc lập representation phù hợp.
4. Lọc, tìm kiếm và đánh giá liên quan.
5. Review tính nhạy cảm/quyền và nội dung cần bảo mật.
6. Tạo tập disclosure/export theo phê duyệt.
7. Chuyển giao đúng recipient và kênh.
8. Lưu chain-of-custody/evidence và retention tương ứng.

### 15.2. Review copy không phải original

Có thể cần mask/redact trong bản cung cấp, nhưng không làm mất phiên bản nguyên bản cần bảo toàn. Mức disclosure phải theo quyết định và nghĩa vụ cụ thể; không mặc định mọi tài liệu trong hold đều được xuất.

### 15.3. Kiểm soát xuất dữ liệu

| Hành động | Kiểm soát cần xem |
|---|---|
| Search within case | Role/case permission, query scope |
| View preview | Viewer được giao, masking nếu phù hợp |
| Download working copy | Purpose và thời hạn, watermark nếu phù hợp |
| Export evidence | Approval, manifest, encryption, recipient |
| External transfer | Kênh an toàn, xác minh người nhận, provenance |
| Onward sharing | Phạm vi cho phép và nghĩa vụ liên quan |
| Delete disclosure copy | Retention của bản nhận và evidence |

### 15.4. Rủi ro từ export folder

Một tệp ZIP chứa 100 tài liệu có thể vô tình giữ cả 10 tài liệu không liên quan do query quá rộng. Cần **manifest**, review số lượng/file/type và quyền recipient trước khi gửi.

### 15.5. Không nhầm năng lực tìm kiếm với quyền truy cập

Một reviewer có thể cần tìm theo metadata nhưng không cần xem tất cả nội dung raw. Có thể áp field projection, hạn chế xem tài liệu nhạy cảm hoặc approval bổ sung cho nhóm đặc biệt.

### 15.6. Không coi legal hold là giấy phép cho AI/analytics

Trích nội dung chứng cứ vào một mô hình AI hoặc công cụ phân tích ngoài là **luồng xử lý và recipient** cần review riêng, không tự được phép chỉ vì evidence đang held.

## 16. Backup, snapshot và DR khi có legal hold

Backup được tạo để **phục hồi dịch vụ**, không tự động thay thế kho evidence. Nhưng một hold có thể yêu cầu xem xét các bản sao còn tồn tại.

### 16.1. Vì sao khó xóa/giữ từng bản ghi trong backup?

Một snapshot có thể:

- Chứa hàng triệu bản ghi trong một image chung.
- Được mã hóa/nén và không hỗ trợ chỉnh sửa từng record.
- Bị khóa không thể xóa trước thời hạn cấu hình.
- Có chuỗi backup incremental phụ thuộc nhau.
- Được replica qua vùng khác theo chính sách DR.
- Khi restore sẽ đưa các row đã xóa về trạng thái cũ.

Vì vậy không hứa **xóa từng record ở mọi snapshot ngay lập tức**, nhưng cũng không lấy lý do backup để giữ bản sao vô hạn mà không đánh giá.

### 16.2. Hai tình huống khác nhau

**A. Evidence cần nằm trong backup cụ thể:** Cần quyết định có căn cứ về **snapshot/version nào phải preserve**, quyền, chi phí, khóa giải mã, review và eventual release.

**B. Backup vận hành thông thường có chứa record held:** Không mặc định toàn bộ chuỗi backup phải được chuyển thành kho hold không thời hạn. Đánh giá phương án preservation phù hợp và backup policy cùng người có thẩm quyền.

### 16.3. Restore cần reconcile

~~~mermaid
flowchart LR
    S["Backup T1 có dữ liệu"] --> R["Controlled Restore"]
    H["Active hold + deletion policy T2"] --> V["Reconciliation gate"]
    R --> V
    V --> X["Preserve scoped held records"]
    V --> Y["Reapply deletion / restriction decisions"]
    X --> O["Open service only after checks"]
    Y --> O
~~~

Nếu sau restore, record đã được purge ở thời điểm T2 xuất hiện lại, phải áp quyết định lifecycle hiện hành trước khi mở truy cập. Ngược lại, **record đang thuộc hold hợp lệ không được bị job purge cũ xóa nhầm** trong quá trình recovery.

### 16.4. Backup retention có scope riêng

Bản backup có policy, owner, vòng đời và quyền riêng. Khi hold được release, cần đánh giá:

- Snapshot nào chỉ được giữ vì hold?
- Có snapshot đang chịu nghĩa vụ khác không?
- Có thể xóa khi không còn lý do hợp lệ không?
- Có vấn đề phụ thuộc incremental chain không?
- Restore test đã bảo đảm không hồi sinh dữ liệu bị xóa chưa?

### 16.5. Không làm hỏng bằng chứng khi restore

Một bản preserved evidence có thể cần giữ nguyên version; bản restored working database có thể phải áp data minimization/restriction. **Phân biệt bản gốc bảo toàn, bản phục hồi vận hành và bản sao review**.

## 17. Event stream, CDC, queue và replay

Hệ thống event-driven có thể lưu data tại:

- Topic event và broker logs.
- Consumer group offsets và replay.
- Retry/DLQ.
- CDC, changelog, binlog, WAL.
- Event archive trong object store.
- Search index và downstream warehouse.

### 17.1. Vì sao hold không chỉ là một row?

Một vụ việc có thể cần chuỗi sự kiện **trước/sau một trạng thái**, không chỉ giá trị hiện tại của row. Ví dụ thời điểm giao hàng đổi, ai sửa trạng thái, phiên bản nào được phát cho partner.

### 17.2. Preserve đúng event scope

Một hold không mặc nhiên yêu cầu giữ mọi topic của cluster. Cần xác định **topic/event type, key/reference, time window, offset hoặc artifact liên quan** theo quyết định.

### 17.3. CDC không phải nguồn chứng cứ duy nhất

CDC có thể không giữ mọi trạng thái hoặc không duy trì vô hạn; một event có thể đã bị compact, xóa hoặc chuyển archive. Cần xác minh **cơ chế thực**, không giả định topic luôn cho phép tìm lại mọi version.

### 17.4. Replay sau release/deletion

~~~text
GIVEN order_A is eligible for deletion under current policy
WHEN an old OrderCreated event is replayed
THEN downstream consumers check lifecycle decisions
AND do not recreate raw fields that are no longer allowed
~~~

Nếu order_A vẫn thuộc hold, consumer cần tránh **vô tình xóa bản bảo toàn** nhưng không nên mở raw cho mọi consumer.

### 17.5. Event payload tối thiểu

Tốt hơn là không phát raw contact/location vào một topic chỉ cần order_reference và trạng thái. Hold không thể sửa hoàn toàn một **kiến trúc đã nhân bản dữ liệu quá rộng**; data minimization ở nguồn vẫn cần.

## 18. Cache, search index và dữ liệu tạm

### 18.1. Cache có thực sự cần preserve?

Cache thường chỉ là bản sao phục vụ hiệu năng. Trong nhiều trường hợp có thể bảo toàn **bản gốc đáng tin cậy** mà không giữ mọi cache entry. Tuy nhiên nếu một cache/version/log cụ thể là phần chứng cứ cần thiết, phải được đánh giá theo scope.

**Không tự động dừng dọn toàn bộ Redis cluster** chỉ vì một legal hold trên một order.

### 18.2. Search index

Search index có thể chứa:

- Văn bản trích từ ticket.
- Metadata đã suy ra.
- ID liên kết.
- Cache search result.
- Snapshot index.

Nếu một phần cần preserve, xử lý theo policy; không để quyền search của nhóm không liên quan mở vào dữ liệu held.

### 18.3. Temporary file và notebook

Một file làm việc có thể chứa thông tin rất nhạy cảm. Khi được giữ vì vụ việc, phải xác định **owner, nơi lưu, quyền, evidence và khi nào review**; không để tệp trên máy cá nhân hoặc thư mục share không kiểm soát.

### 18.4. Sau release

Tái đánh giá những bản cache, index, staging và output đã thuộc hold. Có thể purge theo retention policy, nhưng cần tránh xóa dữ liệu vẫn được giữ vì mục đích hoặc hold khác.

## 19. Bên thứ ba, SaaS và đối tác

Một tổ chức có thể đã chia sẻ dữ liệu với:

- Đối tác giao hàng.
- Payment processor.
- Nhà cung cấp ticketing, collaboration hoặc email.
- Cloud storage/backup provider.
- Công cụ quan sát/analytics.
- Công cụ AI hoặc bên cung cấp mô hình.
- Vendor hỗ trợ điều tra.

### 19.1. Hold có thể liên quan hệ thống ngoài

Cần hỏi:

- Dữ liệu nào đã được gửi?
- Vendor giữ bản sao nào, ở vùng nào, trong bao lâu?
- Vendor có chức năng preservation/hold theo hợp đồng không?
- Việc gửi hold notice có cơ sở, người nhận và phạm vi đúng không?
- Bản sao có thể được xem/thu theo quyền nào?
- Có thể xác minh thao tác preservation và release bằng gì?

### 19.2. Không giả định quyền kiểm soát tuyệt đối

Một lệnh trong API nội bộ **không chứng minh** vendor đã giữ/xóa chính xác mọi bản sao. Cần evidence, xác nhận hoặc quy trình kiểm tra phù hợp; ghi rõ hạn chế chưa xác minh.

### 19.3. Giảm dữ liệu trước khi có vụ việc

Nếu đối tác chỉ cần địa chỉ của đơn được phân công, việc gửi toàn customer profile tạo nhiều bản sao phải xét trong legal hold, retention và incident. **Sharing minimization từ đầu** làm scope hold dễ quản trị hơn.

### 19.4. Hold notice phải được kiểm soát

Thông báo tới vendor không nên chứa nhiều dữ liệu nhạy cảm hơn mức cần để xác định scope. Có thể dùng case reference, tập ID được truyền qua kênh an toàn và người nhận phù hợp.

### 19.5. Kết thúc hợp đồng không tự giải tỏa mọi hold

Hợp đồng kết thúc có thể kéo theo quy tắc xóa/trả dữ liệu; một hold hiệu lực có thể tạo yêu cầu đặc thù. Cần **đánh giá đồng thời các nghĩa vụ** và lên kế hoạch chấm dứt quyền truy cập/retention theo quyết định thích hợp.

## 20. Legal hold và yêu cầu xóa dữ liệu của chủ thể

### 20.1. Đây là giao điểm cần thẩm quyền

Một cá nhân yêu cầu xóa dữ liệu trong khi dữ liệu thuộc hold. Không nên tự chọn:

~~~text
Legal hold always overrides every deletion request.
~~~

Cũng không nên chọn:

~~~text
Every deletion request must immediately erase evidence on hold.
~~~

Quyết định phụ thuộc pháp luật, hoàn cảnh, loại dữ liệu, căn cứ cụ thể và nghĩa vụ có hiệu lực.

### 20.2. Quy trình xử lý đề xuất

1. Xác minh yêu cầu và người liên quan theo quy trình.
2. Xác định tài sản, field, bản sao và mục đích xử lý.
3. Tra cứu **mọi hold áp dụng**, scope và người chịu trách nhiệm.
4. Chuyển phần có xung đột cho bộ phận có thẩm quyền đánh giá.
5. Xử lý các field **không thuộc hold** theo quy tắc xóa phù hợp.
6. Với phần phải giữ, áp **purpose restriction, quyền hẹp và review trigger**.
7. Ghi quyết định, lý do, phạm vi và cách phản hồi phù hợp.
8. Khi hold được giải tỏa, đánh giá lại yêu cầu và các nghĩa vụ hiện hành.

### 20.3. Không nhân dữ liệu vào hồ sơ xử lý yêu cầu

Ticket xử lý yêu cầu xóa không cần chứa toàn bộ nội dung hồ sơ bị tranh chấp. Dùng reference và evidence metadata được bảo vệ.

### 20.4. Tạm giữ khác sử dụng lại

Nếu một hồ sơ đang held, không tiếp tục dùng nó cho recommendation, marketing, phân tích hành vi hoặc AI training chỉ vì nó còn tồn tại.

## 21. Legal hold và security incident

Một sự cố có thể đòi bảo toàn log và evidence theo quy trình ứng phó. Nhưng cần phân biệt:

- **Incident evidence preservation:** bảo toàn để điều tra sự cố kỹ thuật/bảo mật.
- **Formal legal hold:** quyết định có căn cứ, thẩm quyền và scope theo nghĩa vụ phù hợp.
- **Operational retention exception:** quy tắc tạm thời có phê duyệt khác.

### 21.1. Khi nghi ngờ token bị lộ

Nếu một access token lộ trong log và log liên quan tới vụ việc, cần cân bằng:

- Bảo toàn evidence theo quyết định phù hợp.
- **Thu hồi/rotate token có hiệu lực** để ngăn tiếp tục bị lạm dụng.
- Hạn chế người xem raw log.
- Không nhân token sang incident ticket/chat.
- Cân nhắc bản review đã redacted và bản gốc bảo toàn riêng.

**Legal hold không có nghĩa phải duy trì credential đang nguy hiểm ở trạng thái có hiệu lực.**

### 21.2. Chặn tác hại mà không hủy evidence

Có thể vô hiệu hóa quyền truy cập, cô lập hệ thống, giữ representation phù hợp và ghi chain of custody theo quy trình được duyệt; không tự ý sửa xóa bản chứng cứ khi nó cần được preserve.

### 21.3. Incident log cũng có retention

Không tự mở rộng logging raw toàn hệ thống vô hạn để “phòng điều tra”. Tạo scope, purpose, owner và mốc review cho dữ liệu bổ sung.

## 22. Data map và classification trong legal hold

### 22.1. Data catalog không biến mất khi có hold

Một field **PERSONAL_LOCATION/CONFIDENTIAL** vẫn cần kiểm soát ngay cả khi thuộc evidence. Hold record nên tham chiếu category, source, owner và data lifecycle.

### 22.2. Ma trận minh họa

| Asset | Category | Purpose giữ | Scope hold | Hướng bảo vệ |
|---|---|---|---|---|
| Địa chỉ của đơn đang tranh chấp | PERSONAL_LOCATION | CASE_PRESERVATION | Đúng order IDs/version | Hạn chế raw và export |
| Trạng thái giao hàng | BUSINESS_OPERATIONAL | CASE_PRESERVATION | Các event mốc đã duyệt | Giữ provenance, audit |
| Ghi chú hỗ trợ | FREE_TEXT_POTENTIALLY_SENSITIVE | CASE_PRESERVATION | Ticket liên quan | Quyền hẹp, review copy |
| Payment reference | FINANCIAL_REFERENCE | Nếu vụ việc thực sự cần | Field/transaction scope | Tách khỏi người không cần |
| Audit event | TECHNICAL_AUDIT | Chứng minh thao tác | Actor/resource/time scope | Tránh raw body |
| Marketing preference | PERSONAL_PREFERENCE | Không có liên quan giả định | Ngoài scope | Retention thông thường |
| Aggregate vận hành | DERIVED_REPORT | Nếu có quyết định riêng | Metric/period scope | Disclosure review, retention riêng |

Các category và quyết định là ví dụ; không tự áp vào một vụ việc thật.

### 22.3. Cần lineage giữa bản gốc và bản phát sinh

~~~text
order source
  -> fulfillment event
  -> partner delivery response
  -> support attachment
  -> BI report
  -> snapshot/backup
  -> case review export
~~~

Lineage giúp nhận diện bản sao **có thể liên quan**; không tự kết luận tất cả nhánh phải preserve. Phải phân biệt **bản sao chứng cứ, bản dẫn xuất và dữ liệu không liên quan**.

### 22.4. Nhãn của bản evidence

Một artifact chứa cùng raw dữ liệu có thể cần mức bảo vệ nghiêm hơn khi gắn với một vụ việc nhạy cảm. Quyền và classification nên được review theo bối cảnh, không tự động hạ nhãn vì chuyển vào kho “legal”.

## 23. YAML: mô tả legal hold theo chính sách

Ví dụ metadata để biểu diễn scope, approval, review và các điểm thực thi:

~~~yaml
hold_id: HOLD_DEMO_ORDER_DELIVERY_001
case_reference: CASE_DEMO_001
policy_version: "1.0"
state: NEEDS_APPROVAL
purpose_id: LEGAL_EVIDENCE_PRESERVATION
authority_reference: APPROVED_LEGAL_REVIEW_REQUIRED
requested_by: legal_requester_reference
approved_by: null
effective_at: null
scope:
  tenant_reference: DEMO_TENANT_A
  assets:
    - commerce.orders
    - commerce.delivery_events
    - commerce.support_tickets
  record_selector:
    type: APPROVED_ID_SET
    reference: CASE_DEMO_ORDER_IDS
  time_window:
    from: "2026-01-01T00:00:00Z"
    to_exclusive: "2026-02-01T00:00:00Z"
  field_scope:
    mode: PURPOSE_REVIEW_REQUIRED
    include_if_relevant:
      - order_status
      - delivery_destination
      - proof_of_delivery
  version_scope: REVIEW_REQUIRED
preservation:
  strategy_ref: PRESERVATION_WORKFLOW_V1
  preserve_original_where_required: true
  integrity_evidence_required: true
  copy_scope_review_required: true
access:
  raw_read: CASE_REVIEWER_WITH_APPROVED_SCOPE
  bulk_export: SEPARATE_APPROVAL
  other_purposes_allowed: false
  audit_required: true
review:
  owner: legal_compliance_owner
  next_review_at: null
  release_requires_approval: true
on_release:
  action: REEVALUATE_ALL_ACTIVE_HOLDS_AND_RETENTION
  direct_delete_all: false
evidence:
  require_adapter_results: true
  require_scope_version: true
  raw_values_in_audit: false
~~~

**Cảnh báo:** Đây là cấu hình minh họa **chưa duyệt**; state NEEDS_APPROVAL không thể được xem là legal hold hiệu lực. Các mốc thời gian và ID là giả. Trong hệ thống thật phải liên kết tham chiếu căn cứ và người phê duyệt có hiệu lực.

### 23.1. Tránh chính sách ngầm

Không dùng mặc định kiểu:

~~~yaml
if_uncertain: preserve_everything_forever
~~~

Nếu scope chưa rõ, cần escalation và quyết định có thẩm quyền, cùng hành động bảo vệ tạm nếu quy trình cho phép, chứ không tạo quyền giữ vô thời hạn cho toàn hệ thống.

### 23.2. Version và change control

Khi thêm custodian, đổi khoảng thời gian hoặc giải tỏa một phần, tạo **scope version** và audit. Tránh overwrite metadata mà không còn lịch sử đã bảo toàn gì.

### 23.3. Policy-as-code không tự enforce

Một trường YAML **preserve_original: true** không có giá trị nếu DB retention job, object lifecycle và backup adapter không đọc/thi hành policy đó. Cần test đường thực.

## 24. Decision engine: kết hợp hold và retention

Một công cụ ra quyết định có thể đánh giá:

~~~text
function evaluateLifecycle(asset, fragment, now):
    policy = approvedRetentionPolicy(asset, fragment)
    reasons = validRetentionJustifications(asset, fragment, now)
    holds = effectiveApprovedHolds(asset, fragment, now)

    if holds are unknown because a required source is unavailable:
        return SAFE_DEFER_WITH_ESCALATION

    if holds is not empty:
        return PRESERVE_IN_SCOPE_AND_RESTRICT(
            activeHoldIds = holds.ids,
            permittedUses = scopeSpecificOperations(holds)
        )

    if reasons is not empty:
        return RETAIN_ONLY_REQUIRED_FIELDS_AND_PURPOSES(reasons)

    if policy.eligibleForDeletion(asset, fragment, now):
        return DELETE_ELIGIBLE_WITH_VERIFICATION

    return RETAIN_UNTIL_NEXT_APPROVED_REVIEW
~~~

Đây là mô hình logic, chưa thay transaction, locking, validation của căn cứ hoặc conflict resolution theo thẩm quyền.

### 24.1. Unknown không tự đồng nghĩa approved hold

Khi registry lỗi, **không được purge mù** nếu có khả năng hold chưa truy vấn được. Có thể đặt candidate vào trạng thái trì hoãn an toàn kèm alert và retry, nhưng không dùng tình trạng lỗi kéo dài để biện minh cho giữ dữ liệu vô hạn không review.

### 24.2. Không kết luận eligible dựa trên cached decision cũ

Nếu policy check tại T1 nói không có hold, nhưng HOLD_A được phê duyệt tại T2 trước khi purge thực hiện, job phải xử lý **race** qua version/transaction/lock hoặc cơ chế thích hợp.

### 24.3. Không dùng hold thay các retention justifications khác

Một record có thể còn lý do giữ hợp lệ ngay cả khi không có hold; ngược lại có hold với field hẹp không làm mọi field trong record được giữ cho mọi purpose.

### 24.4. Release là re-evaluation

Không viết:

~~~text
onHoldReleased -> deleteWholeRecord()
~~~

Hãy tái đánh giá **holds khác, purpose còn hiệu lực, retention policy và field/version scope** trước khi xóa.

## 25. Thực thi tại database: tránh race giữa hold và purge

### 25.1. Tình huống race

1. Retention job xác định order_001 đủ điều kiện xóa.
2. Legal/compliance duyệt HOLD_A cho order_001.
3. Job xóa chạy dựa trên quyết định cũ.
4. Evidence cần preserve có thể bị mất.

Do đó check-and-delete phải được thiết kế **nguyên tử hoặc có cơ chế đồng bộ tương đương** phù hợp với hệ thống.

### 25.2. Định hướng transaction

~~~text
BEGIN transaction

  lock or version-check the asset lifecycle coordination record

  re-read effective hold associations from trusted current state
  re-read approved retention decision relevant to this fragment

  if active approved hold applies:
      mark PRESERVE/RESTRICT and do not purge
  else if any other retention justification remains:
      limit retained representation to required fields
  else:
      perform authorized lifecycle step for eligible data
      register downstream cleanup and evidence

COMMIT
~~~

Các hệ thống phân tán không thể giữ một transaction chung cho database, Kafka, vendor và backup. Cần orchestration, idempotency, trạng thái/retry và cơ chế giải quyết race ở từng adapter.

### 25.3. SQL candidate query chỉ là bước đầu

~~~sql
-- PostgreSQL-like syntax for preselection, not the final deletion.
SELECT order_id
FROM orders
WHERE retention_eligible_at <= CURRENT_TIMESTAMP
  AND lifecycle_state = 'ACTIVE'
ORDER BY retention_eligible_at
LIMIT :batch_size;
~~~

**Không xóa ngay** chỉ vì query trả record. Cần kiểm tra holds trong thao tác có tính nhất quán và giới hạn fragment/tenant.

### 25.4. Chọn khóa đồng bộ phù hợp

Có thể cân nhắc:

- Row lock trên một coordination record.
- Optimistic version check trên lifecycle state.
- Transactional outbox cho deletion command.
- Compare-and-swap state transition.
- Per-asset serialized event processing.
- Gating tại adapter khi nhận delete command.

Không có một primitive phù hợp mọi database hoặc mọi distributed system. Cần chứng minh với test concurrency và failure injection.

### 25.5. Nếu delete đã bắt đầu trước khi hold đến?

Không giả định một lệnh có thể được đảo ngược ở mọi storage. Cần biết **mốc quyết định, trạng thái thực thi và nơi dữ liệu còn tồn tại**; xử lý theo quy trình có thẩm quyền và ghi sự thật thay vì tuyên bố “hold applied” mà không xác minh.

## 26. Java/Spring Boot: service và quyền theo scope

Ví dụ sau là **pseudocode Java/Spring-style**, không phải ứng dụng chạy độc lập hoặc bảo đảm an toàn đồng thời tự động.

### 26.1. Model đơn giản

~~~java
record HoldScope(
    String holdId,
    String caseReference,
    java.util.Set<String> assetReferences,
    String scopeVersion
) {}

enum LifecycleDecisionType {
    PRESERVE_AND_RESTRICT,
    RETAIN_FOR_APPROVED_PURPOSE,
    ELIGIBLE_FOR_DELETION,
    DEFER_AND_ESCALATE
}
~~~

### 26.2. Service đánh giá

~~~java
// Illustrative pseudocode. Implement transaction/version checks per DB.
public LifecycleDecisionType decideLifecycle(
        AuthenticatedWorkload worker,
        String assetRef,
        String fragmentRef,
        java.time.Instant now) {

    if (!worker.hasPermission("RUN_RETENTION_LIFECYCLE")) {
        throw new AccessDeniedException("Not authorized");
    }

    var policy = retentionRegistry.getEffectivePolicy(assetRef);
    var activeHolds = holdRegistry.findEffectiveApprovedHolds(
        assetRef, fragmentRef, now);

    if (!activeHolds.isAvailable() || policy == null) {
        alertOwner(assetRef, "RETENTION_POLICY_UNAVAILABLE");
        return LifecycleDecisionType.DEFER_AND_ESCALATE;
    }

    if (!activeHolds.value().isEmpty()) {
        return LifecycleDecisionType.PRESERVE_AND_RESTRICT;
    }

    if (policy.hasAnotherCurrentJustification(fragmentRef, now)) {
        return LifecycleDecisionType.RETAIN_FOR_APPROVED_PURPOSE;
    }

    if (policy.isDeletionEligible(fragmentRef, now)) {
        return LifecycleDecisionType.ELIGIBLE_FOR_DELETION;
    }

    return LifecycleDecisionType.RETAIN_FOR_APPROVED_PURPOSE;
}
~~~

**Giới hạn:** đoạn này trả decision; chưa lock, chưa xóa, chưa kiểm tra tenant, scope version, permissions của từng adapter hoặc xử lý race. Không copy vào production nếu chưa thiết kế và test.

### 26.3. API tạo hold

Một API đề xuất tạo hold không nên cho phép mọi user gửi JSON rồi tự bật flag. Cần:

- Authenticated requester.
- Approved workflow/authority.
- Validated scope.
- Approval identity tách biệt khi phù hợp.
- Policy version.
- Audit và notification.
- Quyền sửa/hủy/thu hẹp scope.
- Chống mass assignment trong DTO.

### 26.4. API kiểm tra quyền đọc evidence

Ngay cả reviewer thuộc case, service vẫn phải kiểm tra **case membership, artifact scope, action và thời hạn grant**. Có tên trong hold record không tự là quyền đọc tất cả evidence.

### 26.5. Không phản chiếu dữ liệu bị từ chối

Nếu một request yêu cầu artifact ngoài scope, error response và log không nên in nội dung chứng cứ hoặc danh sách tài liệu nhạy cảm.

## 27. Lỗi, retry và consistency của hold propagation

### 27.1. Hold phải tới nhiều adapter

Ví dụ:

~~~text
Hold registry
  -> Orders DB adapter
  -> Document store adapter
  -> Email/ticket system adapter
  -> Object/archive adapter
  -> Backup policy coordination
  -> Partner notice (if required)
~~~

Một đích có thể thất bại. Không đánh dấu **PRESERVATION_VERIFIED** nếu các asset quan trọng chưa được kiểm tra.

### 27.2. Trạng thái per destination

| State | Ý nghĩa |
|---|---|
| PENDING | Chưa gửi hoặc chưa thực thi |
| SENT | Đã gửi yêu cầu, chưa xác nhận |
| ACKNOWLEDGED | Bên nhận xác nhận đã tiếp nhận |
| APPLIED | Đích báo thao tác đã áp |
| VERIFIED | Đã đối chiếu hiệu lực trong phạm vi kiểm tra |
| FAILED | Có lỗi cần retry/escalation |
| NOT_APPLICABLE | Scope được xác minh không liên quan |
| UNKNOWN | Không đủ dữ kiện; không đánh dấu hoàn thành |

**ACKNOWLEDGED không luôn bằng VERIFIED.** Với đối tác ngoài, có thể chỉ có xác nhận theo hợp đồng; phải nêu giới hạn.

### 27.3. Idempotent propagation

~~~text
GIVEN HOLD_A with scope version 3 was already applied
WHEN the adapter receives the same command again
THEN it does not duplicate evidence or expand the scope
AND result remains consistent
~~~

### 27.4. Version khi scope thay đổi

Nếu scope v4 được duyệt trong lúc v3 đang chạy, adapter cần xử lý thứ tự/phiên bản để không rollback scope mới về cũ. Có thể dùng command id và monotonic policy version.

### 27.5. Không giữ vô hạn vì network lỗi

Một adapter lỗi cần alert, retry, owner và phương án theo quy trình, không tự ghi “hold active globally” hoặc “never delete anything again” mà thiếu review.

## 28. Testing legal hold và retention alignment

### 28.1. Không xóa record đang held

~~~text
GIVEN order_A is past its normal retention trigger
AND HOLD_A is approved, effective and applies to order_A
WHEN retention worker evaluates order_A
THEN no conflicting purge is executed for held fragments
AND preserve/restrict status is recorded
~~~

### 28.2. Record không thuộc hold vẫn được xử lý

~~~text
GIVEN order_A is held
AND order_B has no hold or other retention justification
AND order_B is eligible for deletion
WHEN lifecycle job runs
THEN order_B is not retained solely because order_A is held
~~~

### 28.3. Nhiều hold chồng lấn

~~~text
GIVEN HOLD_A and HOLD_B both apply to order_A
WHEN HOLD_A is released
THEN order_A remains preserved for HOLD_B
AND access to unrelated data is not expanded
~~~

### 28.4. Release cuối cùng

~~~text
GIVEN the final active hold on a field is released
WHEN lifecycle policy is re-evaluated
THEN other valid retention justifications are checked
AND the field is deleted/restricted only if eligible
~~~

### 28.5. Hold có field scope

~~~text
GIVEN HOLD_A applies to delivery evidence only
WHEN a different unrelated field reaches its deletion trigger
THEN that field follows approved retention policy
UNLESS preservation of the complete original is independently required
~~~

Điều kiện cuối rất quan trọng: không làm biến đổi artifact nguyên gốc được yêu cầu bảo toàn chỉ để đạt field minimization.

### 28.6. Sai scope và sai tenant

~~~text
GIVEN hold request references tenant_A assets
WHEN an unauthorized actor tries to include tenant_B assets
THEN scope modification is denied
AND no tenant_B raw evidence is disclosed
~~~

### 28.7. Missing approval

~~~text
GIVEN a hold request has state NEEDS_APPROVAL
WHEN a normal user tries to activate it directly
THEN activation is denied
AND the request enters an approved review workflow
~~~

Một quy trình bảo toàn tạm thời khẩn cấp nếu được cho phép phải có **state, quyền và kiểm soát riêng**, không coi NEEDS_APPROVAL là phê duyệt hoàn chỉnh.

### 28.8. Review date không tự giải tỏa

~~~text
GIVEN HOLD_A is still effective
AND its next_review_at has passed without a release decision
WHEN scheduler runs
THEN owner is alerted for review
AND no automatic purge occurs solely due to overdue review
~~~

### 28.9. Concurrency: hold và purge

~~~text
GIVEN a deletion candidate is selected at T1
WHEN a valid hold becomes effective before the deletion commit
THEN the deletion step re-checks synchronized state
AND does not purge evidence that must be preserved
~~~

### 28.10. Adapter lỗi

~~~text
GIVEN DB preservation is verified
AND document-store preservation fails
WHEN orchestration reports status
THEN global preservation is not falsely VERIFIED
AND the failed adapter remains visible for retry/escalation
~~~

### 28.11. Backup restore

~~~text
GIVEN snapshot T1 predates a hold and a deletion decision
WHEN a controlled restore is performed
THEN the current hold/deletion ledger is reconciled
AND held evidence is preserved while no-longer-allowed data is restricted
BEFORE normal service access resumes
~~~

### 28.12. Replay event

~~~text
GIVEN an old event contains a field already purged under current policy
WHEN broker replays that event
THEN consumer does not resurrect raw value outside valid scope
~~~

### 28.13. Export permission

~~~text
GIVEN operator can apply hold but is not an authorized case reviewer
WHEN operator requests download of raw evidence
THEN the request is denied and audited without raw content
~~~

### 28.14. Chain-of-custody

~~~text
GIVEN an approved artifact is captured
WHEN a copy is moved for review
THEN artifact reference, actor, timestamp, operation and integrity
     verification are recorded according to evidence policy
~~~

### 28.15. Partner evidence

~~~text
GIVEN a vendor is in the known copy scope
WHEN a hold notice is sent
THEN status is not VERIFIED without the evidence type required
     by approved vendor coordination policy
~~~

### 28.16. Privacy request

~~~text
GIVEN a valid deletion request concerns a record with active scoped hold
WHEN privacy operations evaluates it
THEN the conflict is routed to authorized review
AND unrelated data follows its normal deletion obligations
AND held data is purpose-restricted pending decision
~~~

### 28.17. Phân biệt kiểm thử và chứng minh tuân thủ

Những ca trên là **test specifications**. Chỉ kết luận PASS khi chạy với môi trường, dữ liệu giả, effective policy và adapter trong scope. Không coi test PASS là tư vấn pháp lý hay bằng chứng toàn bộ hệ thống đã đáp ứng mọi nghĩa vụ.

## 29. Metrics, monitoring và evidence

| Metric | Mục đích |
|---|---|
| **Active hold count** | Biết số hold còn hiệu lực |
| **Hold asset/fragment coverage** | Tài sản trong scope đã được xác nhận bảo toàn tới đâu |
| **Unverified preservation adapters** | Các đích chưa có evidence đầy đủ |
| **Overdue review count** | Hold chưa được đánh giá lại đúng lịch |
| **Average review age** | Phát hiện hold kéo dài thiếu kiểm soát |
| **Hold scope growth** | Kiểm tra scope bị mở rộng bất thường |
| **Unrelated over-retention** | Dữ liệu bị giữ sai chỉ vì có hold ở hệ thống |
| **Release-to-retention lag** | Thời gian từ giải tỏa tới tái đánh giá/cleanup |
| **Multiple-hold conflicts** | Cần xử lý chồng lấn và release an toàn |
| **Unauthorized evidence access** | Những nỗ lực đọc/xuất sai scope |
| **Restore reconciliation success** | Dữ liệu held và deleted có được xử lý đúng sau restore |
| **Vendor confirmation status** | Bản sao ngoài đang chờ hoặc đã xác minh theo quy trình |
| **Evidence integrity failures** | Hash/provenance hoặc manifest không khớp |
| **Policy drift** | Effective retention/hold policy khác quyết định đã duyệt |

### 29.1. Đo đúng mẫu số

Đừng báo “100% holds protected” chỉ vì 10/10 database flags được bật. Cần biết **tổng asset/custodian/copy destination trong approved scope** và mức độ xác minh mỗi nơi.

### 29.2. Evidence tối thiểu, không raw contents

Ví dụ:

~~~json
{
  "hold_reference": "HOLD_DEMO_001",
  "scope_version": "3",
  "asset_reference": "DEMO_ORDER_001",
  "adapter": "order_store",
  "action": "PRESERVE",
  "status": "VERIFIED",
  "evidence_reference": "DEMO_EVIDENCE_001",
  "checked_at": "2026-02-01T10:00:00Z"
}
~~~

Mã và timestamp ví dụ không có dữ liệu người thật. Evidence có thể vẫn nhạy cảm vì liên kết tới vụ việc; cần IAM/retention riêng.

### 29.3. Đánh giá ngoại lệ đúng lúc

Một hold lâu năm không có review cần được escalation, không lặng lẽ coi “đang active” là quyết định không cần xem lại.

## 30. Case study: tranh chấp giao hàng có nhiều bản sao

### 30.1. Bối cảnh

Order Platform có:

- Order Service và PostgreSQL.
- Fulfillment Service và delivery_events.
- Support tickets và attachments.
- Partner API.
- Redis cache.
- Kafka/DLQ và object event archive.
- BI/warehouse báo cáo.
- APM/logging.
- Backup theo chu kỳ.
- Test/staging sử dụng synthetic fixtures.

Một tranh chấp liên quan tới **DEMO_ORDER_101 và DEMO_ORDER_102** trong một giai đoạn đã xác định. Data owner biết có yêu cầu bảo toàn chứng cứ giao hàng được đánh giá bởi người có thẩm quyền. Trong lúc đó retention worker sắp xóa một số field đã đủ điều kiện.

### 30.2. Rủi ro ban đầu

- Job purge không kiểm tra hold.
- Partner giữ bản copy địa chỉ ngoài Orders DB.
- Email/ticket attachment có thể bị auto-delete.
- Trạng thái đơn hiện tại không thể hiện mọi lần thay đổi.
- BI xuất raw address không cần cho báo cáo.
- Backup chứa phiên bản cũ và có khả năng phục hồi dữ liệu đã xóa.
- Operator có quyền đọc toàn bộ evidence vì sở hữu DB role.

### 30.3. Thiết kế hold scope

| Hạng mục | Quyết định minh họa |
|---|---|
| Case | CASE_DEMO_DELIVERY_001 |
| Orders | 101 và 102, phiên bản/trạng thái cần thiết |
| Events | Những event giao nhận trong kỳ liên quan |
| Ticket | Case support có liên hệ trực tiếp |
| Attachments | Proof-of-delivery liên quan |
| Partner | Evidence bản sao theo phạm vi hợp đồng/decision |
| Warehouse | Không tự giữ tất cả raw BI rows; đánh giá phần liên quan |
| Cache | Không mặc định preserve toàn Redis nếu có original phù hợp |
| Backup | Review nhu cầu và phương án preservation riêng |
| Access | Case reviewers với scope đúng; operator không mặc định READ_RAW |
| Review | Mốc theo case owner, không phải giữ mãi |
| Release | Approval, multiple-hold check, retention re-evaluation |

Đây chỉ là một bài toán học tập; scope thực phải được duyệt dựa trên vụ việc thật.

### 30.4. Trình tự thực hiện

1. **Intake:** xác minh yêu cầu, căn cứ, case và người phê duyệt.
2. **Catalog lookup:** tìm source/field/copies, xác định tính nhạy cảm.
3. **Preservation plan:** chọn artifact/version/mốc và method, làm rõ phần không liên quan.
4. **Coordinate deletion:** bảo vệ dữ liệu trong scope tại điểm race với retention job.
5. **Propagate:** DB, document store, event archive và vendor theo quyết định.
6. **Verify:** ghi kết quả từng adapter, integrity/provenance và lỗi.
7. **Restrict:** case review RBAC/ABAC, không mở quyền BI/marketing.
8. **Operate:** theo dõi phát sinh dữ liệu, multiple holds, permissions và review.
9. **Release:** quyết định scope được giải tỏa và mốc có hiệu lực.
10. **Resume lifecycle:** tái đánh giá retention, purge/limit phần không cần, cập nhật evidence.

### 30.5. Một dòng thời gian

~~~text
T1: Order 101 hoàn tất giao; retention trigger được ghi.
T2: Một tranh chấp liên quan được tiếp nhận để đánh giá.
T3: Hold được phê duyệt cho scope cụ thể.
T4: Retention worker rà soát; thấy effective hold và không purge phần held.
T5: Partner/document adapter áp preservation, một adapter báo lỗi.
T6: Retry và escalation; chỉ khi đủ evidence mới xác nhận phần tương ứng.
T7: Hold A được giải tỏa; Hold B trên attachment vẫn hiệu lực.
T8: Retention worker re-evaluate; không xóa attachment vẫn thuộc Hold B.
T9: Hold B được release; phần không còn lý do giữ được xử lý theo policy.
~~~

### 30.6. Case này dạy điều gì?

- Hold có thể xuất hiện **sau retention trigger**.
- Không dùng boolean chung cho toàn DB.
- Copy scope quan trọng nhưng không tự buộc preserve mọi bản sao.
- Một adapter lỗi không được báo success giả.
- Multiple-hold release cần tính chồng lấn.
- BI và partner access không tự mở rộng.
- Evidence và policy retention phải được tái đánh giá sau release.

## 31. Sai lầm phổ biến

| Sai lầm | Vì sao không đủ | Hướng xử lý |
|---|---|---|
| “Hold tức giữ tất cả mãi mãi” | Không có scope/review | Căn cứ, asset/field/time scope và release |
| “Có complaint là tự legal hold” | Thiếu kiểm tra thẩm quyền | Intake và legal review |
| “Bật held=true trên row là xong” | Không biết multiple holds và copies | Registry + associations |
| “Hold luôn hợp thức hóa mọi xử lý” | Giữ không đồng nghĩa cho phép mục đích mới | Purpose/access restriction |
| “Mọi nhân viên pháp chế đều đọc tất cả evidence” | Có thể quá quyền | Case/role/field scope |
| “Archive = preserve” | Có thể mất version/provenance | Preservation plan và verification |
| “Backup chắc chắn có đủ chứng cứ” | Có thể hết hạn hoặc thiếu dữ liệu | Inventory, test restore, scoped preservation |
| “Hash chứng minh nguồn gốc” | Hash không xác minh source/authority | Chain of custody và audit |
| “WORM tức compliance” | Cơ chế kỹ thuật không xác lập căn cứ | Owner, scope và retention |
| “Release một hold thì xóa row” | Có thể còn hold khác/purpose khác | Re-evaluate effective holds và policy |
| “Review date = auto-release” | Chưa có quyết định giải tỏa | Escalation và authority |
| “Tắt retention scheduler toàn hệ thống” | Giữ thừa dữ liệu không liên quan | Scope-specific exceptions |
| “Log mọi nội dung evidence vào audit” | Nhân bản raw nhạy cảm | Safe metadata |
| “Legal hold giúp không cần masking” | Reviewer khác nhau có quyền khác nhau | Raw original + redacted review copy |
| “Operator preserve thì cũng được export” | Trộn các operation | Separate permissions |
| “Đã gửi yêu cầu cho vendor là đã giữ” | Chưa có evidence thực thi | ACK/verification thích hợp |
| “Một event cũ có thể replay vô hạn” | Có thể tái tạo dữ liệu đã xóa | Reconcile lifecycle policy |
| “Không cần xét hold ở job xóa” | Purge có thể phá preservation | Atomic check/coordination |
| “Check hold một lần ở bước candidate” | Race trước commit | Revalidation/version/lock |
| “Hold có scope field nhưng giữ cả database” | Over-retention | Fragment/version scope |
| “Đã có hold thì bỏ qua data subject request” | Cần đánh giá nghĩa vụ cụ thể | Authorized conflict review |
| “Không có hold nghĩa là xóa ngay” | Có thể còn retention khác | Normal retention re-evaluation |
| “Restore backup rồi cho dùng ngay” | Có thể đảo quyết định xóa/hold | Restore reconciliation |
| “Test primary PASS nghĩa mọi bản sao PASS” | Các sink có vòng đời riêng | Adapter/scope test |
| “Căn cứ nằm trong tên hold” | Identifier không chứng minh phê duyệt | Decision references |
| “Policy YAML đủ để enforce” | Job/DB có thể không đọc policy | Runtime tests và evidence |

## 32. Bài tập thực hành: xây legal hold lifecycle cho Order Service

Một tổ chức sử dụng:

~~~text
orders(
  order_id,
  customer_id,
  order_status,
  shipping_address,
  payment_reference,
  completed_at,
  deletion_eligible_at
)

delivery_events(
  event_id,
  order_id,
  event_type,
  event_time,
  metadata
)

support_tickets(
  ticket_id,
  order_id,
  note_body,
  attachment_reference,
  closed_at
)
~~~

Dữ liệu tiếp tục được xử lý ở cache, broker, object storage, backup, BI và đối tác giao hàng.

Giả sử:
- **HOLD_A** được phê duyệt cho order_101 và order_102 liên quan giao nhận.
- **HOLD_B** được phê duyệt cho attachment của order_101.
- Một số trường địa chỉ đã đến mốc retention bình thường.
- Partner có bản sao proof-of-delivery.
- Một bản backup cũ còn chứa order_101.
- Đội hỗ trợ muốn dùng hồ sơ held để huấn luyện AI tóm tắt ticket.
- Một người liên quan gửi yêu cầu xóa dữ liệu.

### 32.1. Nhiệm vụ

1. Viết rõ **purpose, scope và legal review placeholders** cho HOLD_A/HOLD_B.
2. Thiết kế bảng hold registry, association và audit tối thiểu.
3. Đề xuất quyền riêng cho requester, approver, operator, reviewer và auditor.
4. Lập danh sách source/copies phải **đánh giá**, không mặc định preserve tất cả.
5. Định nghĩa cách phân biệt bản original, working copy và disclosure copy.
6. Xác định cơ chế ngăn race giữa approval hold và purge.
7. Nêu cách xử lý khi một document adapter thất bại.
8. Mô tả release HOLD_A nhưng HOLD_B còn hiệu lực.
9. Mô tả tái đánh giá retention khi release hold cuối.
10. Thiết kế quy trình restore backup không tái phơi dữ liệu đã xóa.
11. Phân tích yêu cầu xóa của cá nhân và nơi cần authorized review.
12. Giải thích vì sao **AI training không được tự phép** chỉ vì ticket đang held.
13. Thiết kế tối thiểu 8 test gồm denial, multiple hold, concurrent deletion, adapter failure và restore.
14. Đưa ra metrics và evidence phục vụ nghiệm thu.
15. Nêu residual risks và giới hạn khi vendor chỉ có confirmation, không có technical verification.

### 32.2. Ma trận gợi ý

| Asset | HOLD_A | HOLD_B | Decision sau release A |
|---|---|---|---|
| Order_101 delivery fields | Có | Tùy scope cụ thể | Tái đánh giá retention nếu không còn lý do giữ |
| Order_102 delivery fields | Có | Không | Tái đánh giá retention |
| Attachment của order_101 | Có thể theo scope đã duyệt | Có | Tiếp tục preserve vì B |
| Marketing preference | Không mặc định | Không | Retention bình thường |
| BI aggregate | Cần đánh giá riêng | Không mặc định | Chỉ giữ nếu có purpose/nghĩa vụ khác |
| Partner proof-of-delivery | Xem theo scope/hợp đồng | Có thể tùy case | Kiểm tra vendor/decision |
| Backup snapshot | Đánh giá preservation strategy | Không tự giữ toàn bộ | Theo backup/hold policy |

### 32.3. Các test mẫu

~~~text
GIVEN HOLD_A is approved for order_101
WHEN the retention worker attempts a purge
THEN scoped evidence is preserved

GIVEN order_999 is not held
AND its retention policy marks it deletion eligible
WHEN the same worker runs
THEN order_999 is not retained solely because HOLD_A exists

GIVEN HOLD_A and HOLD_B protect an attachment
WHEN HOLD_A is released
THEN the attachment remains protected by HOLD_B

GIVEN a purge candidate was selected before HOLD_A became effective
WHEN deletion commit is attempted
THEN effective hold state is revalidated and scoped deletion is blocked

GIVEN a vendor preservation request is acknowledged but not verified
WHEN compliance dashboard reports status
THEN it does not claim a verified technical hold without evidence

GIVEN the last hold is released
WHEN lifecycle decision is recalculated
THEN other valid retention justifications are evaluated before deletion

GIVEN an old snapshot is restored
WHEN current hold/deletion ledger is reconciled
THEN held evidence remains protected and deleted data is not re-exposed

GIVEN an AI pipeline asks to reuse held support notes for training
WHEN purpose authorization is evaluated
THEN no automatic authorization is granted from hold status alone
~~~

### 32.4. Bằng chứng nghiệm thu

- Hold approval/case/scope version.
- Source/copy inventory và custodian review.
- Per-adapter preservation result.
- Integrity/provenance/chain-of-custody references.
- Access/role and export audit.
- Multiple-hold test và release record.
- Retention re-evaluation results.
- Backup restore rehearsal.
- Vendor evidence và limitation notes.
- Monitoring overdue review, failed adapters, deletion lag.
- Quyết định xử lý conflict khi có yêu cầu xóa.

Không sử dụng hồ sơ khách thật trong bài tập; các ID đều là minh họa.

## 33. Checklist triển khai Legal hold

- [ ] Có intake với requester, case, authority và mục đích rõ.
- [ ] Có người có thẩm quyền phê duyệt, không tự tạo hold từ keyword.
- [ ] Hold scope được xác định theo asset, record, field, version, thời gian và custodian.
- [ ] Có review date và release condition phù hợp, không giữ vô hạn vì quên review.
- [ ] Hold registry lưu decision references và policy versions.
- [ ] Không đưa raw evidence không cần vào registry/audit.
- [ ] Data catalog và classification vẫn được áp dụng với held data.
- [ ] Quyền PRESERVE, READ, REVIEW, EXPORT, RELEASE được tách phù hợp.
- [ ] Case reviewer chỉ xem evidence liên quan và theo scope được phép.
- [ ] Có chain-of-custody, provenance và integrity evidence khi cần.
- [ ] Original và working/disclosure copies được phân biệt.
- [ ] Không sửa bản preserved original khi tạo bản review đã masking.
- [ ] Mọi known copy location được đánh giá thay vì mặc định giữ toàn bộ.
- [ ] Backup, snapshot và immutable object được xử lý theo preservation plan.
- [ ] Email, logs, attachments và nonstructured data được kiểm kê.
- [ ] Queue/CDC/replay không tái xuất dữ liệu bị xóa hoặc phá preservation.
- [ ] Retention worker kiểm tra effective holds trước purge, có concurrency control.
- [ ] Unknown state được xử lý an toàn kèm retry/escalation, không fail open.
- [ ] Multiple holds được biểu diễn bằng associations; release một hold không xóa sai.
- [ ] Release luôn kích hoạt đánh giá lại các hold khác và retention/purpose.
- [ ] Các purpose ngoài scope không tự được phép đọc/AI train/marketing.
- [ ] Yêu cầu xóa của người liên quan được review khi có xung đột nghĩa vụ.
- [ ] Đối tác/SaaS có scope, notice, quyền và evidence phù hợp.
- [ ] Per-adapter status phân biệt SENT, ACK, APPLIED và VERIFIED.
- [ ] Retry/idempotence và scope version được kiểm thử.
- [ ] Không đánh dấu global success khi có adapter quan trọng thất bại.
- [ ] Restore rehearsal re-apply hold/deletion/access decisions hiện hành.
- [ ] Có metrics cho overdue review, over-retention, release lag và access violations.
- [ ] Test sử dụng synthetic data, không sao chép chứng cứ thật vào CI logs.
- [ ] Có audit/evidence về ai quyết định, ai thực thi và còn gap gì.
- [ ] Các yêu cầu pháp lý cụ thể được đánh giá theo vùng/vụ việc bởi người có thẩm quyền.
- [ ] Policy được kiểm chứng ở runtime, không chỉ đúng trong tài liệu hoặc YAML.

**Ghi nhớ:** **Legal hold** là cơ chế **bảo toàn có căn cứ và phạm vi**, liên kết với retention policy chứ không thay thế data minimization. Hệ thống phải biết **vì sao giữ, giữ phần nào, ai có quyền, những bản sao nào liên quan, bao giờ rà soát và ai được giải tỏa**. Cần bảo toàn tính toàn vẹn/chứng cứ, đồng thời tránh giữ hoặc sử dụng dữ liệu ngoài scope. Khi hold kết thúc, **tái đánh giá mọi hold, mục đích và nghĩa vụ còn hiệu lực rồi mới tiếp tục lifecycle**, với test và evidence bao phủ database, log, tài liệu, backup, đối tác và replay.
