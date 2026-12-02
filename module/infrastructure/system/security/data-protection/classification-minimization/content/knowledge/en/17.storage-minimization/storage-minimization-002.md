# Giới hạn thời gian lưu: storage minimization theo mục đích và toàn bộ bản sao dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **giới hạn thời gian lưu** (*storage limitation*, *retention minimization*) và mối liên hệ với phân loại, tối thiểu hóa thu thập, bảo mật và quyền riêng tư.
2. Phân biệt **retention policy**, **retention period**, **TTL**, **expiration**, **deletion**, **archival**, **restriction**, **anonymization** và **legal hold**.
3. Xác định thời điểm bắt đầu/kết thúc nhu cầu cho từng **purpose, field, record, dataset và bản dẫn xuất**, không mặc định mọi trường trong bảng có cùng vòng đời.
4. Thiết kế **retention schedule** có owner, mục đích, trigger, thời hạn, hành động cuối vòng đời, ngoại lệ và bằng chứng kiểm chứng.
5. Triển khai kiểm soát lưu/xóa cho database, object storage, cache, queue, log, BI, backup, test, AI và dữ liệu được chuyển cho đối tác.
6. Viết chính sách theo metadata, pseudocode, SQL và đặc tả kiểm thử để ngăn dữ liệu hết hạn tiếp tục được truy cập hoặc tái sử dụng.
7. Nhận biết giới hạn kỹ thuật của xóa trong hệ phân tán, sao lưu, snapshot bất biến, dữ liệu dẫn xuất và khôi phục sau sự cố.

> **Nguyên tắc:** Dữ liệu chỉ nên được giữ **trong thời gian cần thiết cho những mục đích đã được xác định và còn căn cứ xử lý**, cùng những nghĩa vụ giữ hợp lệ khác nếu có. **Có khả năng lưu** hoặc **có dung lượng rẻ** không phải lý do để giữ dữ liệu mãi mãi.

Bài thuộc chương **Minimization lưu trữ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ tới masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Giới hạn thời gian lưu là gì?

**Storage limitation** là nguyên tắc quản lý dữ liệu sao cho mỗi tài sản dữ liệu **chỉ tiếp tục tồn tại, có thể truy cập và được xử lý trong thời gian phù hợp với mục đích, điều kiện xử lý và nghĩa vụ được áp dụng**.

Trọng tâm không chỉ là một câu hỏi **“lưu bao nhiêu ngày?”**, mà còn là:

- **Lưu dữ liệu nào?** Bản rõ, bản đã giảm độ chi tiết, dữ liệu dẫn xuất hay toàn bộ bản ghi?
- **Vì sao cần tiếp tục lưu?** Mục đích vận hành, đối chiếu, nghĩa vụ giữ hợp lệ, xử lý yêu cầu hoặc phục hồi?
- **Mốc nào bắt đầu tính?** Lúc thu, lúc hoàn thành giao dịch, lúc đóng ticket hoặc khi kết thúc một quan hệ nghiệp vụ?
- **Khi nào mục đích kết thúc?** Sự kiện hay điều kiện nào cho biết không còn cần dữ liệu?
- **Hết hạn thì làm gì?** Xóa, vô hiệu hóa, hạn chế quyền, chuyển trạng thái archive hay chuyển thành dữ liệu tổng hợp?
- **Tác động tới bản sao nào?** Cache, log, event, backup, BI, export, test, đối tác và AI pipeline?
- **Ai phê duyệt ngoại lệ và kiểm chứng?** Owner, người có thẩm quyền và bằng chứng thực thi.

### 1.1. Retention không đồng nghĩa giữ dữ liệu ở trạng thái hoạt động

Một bản ghi có thể trải qua các trạng thái:

| Trạng thái | Ý nghĩa | Quyền xử lý cần xem |
|---|---|---|
| **ACTIVE** | Dữ liệu còn phục vụ tác vụ hiện hành | Truy cập đúng mục đích và nhiệm vụ |
| **LIMITED_USE** | Mục đích chính đã kết thúc nhưng còn căn cứ giữ hẹp | Chỉ người/luồng được cho phép đối với mục đích còn hiệu lực |
| **ARCHIVED** | Chuyển sang vùng ít truy cập theo chính sách có căn cứ | Quyền, thời hạn, audit và điều kiện truy hồi |
| **HELD** | Tạm giữ theo ngoại lệ hợp lệ, có phạm vi và người phê duyệt | Không dùng cho mục đích mới chỉ vì đang lưu |
| **ELIGIBLE_FOR_DELETION** | Không còn lý do giữ áp dụng | Đưa vào quy trình xóa/giảm nhận diện theo chính sách |
| **DELETED_OR_IRREVERSIBLY_ANONYMIZED** | Hoàn tất hành động theo tiêu chí xác minh | Ghi bằng chứng không chứa lại dữ liệu nhạy cảm |

**Archive không phải là một ngoại lệ cho phép giữ vô thời hạn.** Việc chuyển sang kho lạnh chỉ đổi cách lưu và truy cập; phải có purpose, thời hạn và quy trình kết thúc vòng đời.

### 1.2. Tại sao storage minimization cần thiết?

Giữ dữ liệu lâu hơn có thể làm tăng:

1. Thời gian một bản ghi có thể bị truy cập sai hoặc bị rò rỉ.
2. Khả năng dữ liệu được dùng lại cho mục đích chưa được xét.
3. Số bản sao, bản xuất và nơi phải kiểm soát quyền.
4. Khả năng liên kết các hành vi qua thời gian và suy luận thuộc tính cá nhân.
5. Khối lượng dữ liệu phải xử lý khi có sự cố hoặc yêu cầu xóa hợp lệ.
6. Chi phí vận hành, khôi phục, audit và kiểm tra chính sách.

**Mã hóa vẫn cần**, nhưng mã hóa không trả lời câu hỏi **vì sao dữ liệu còn tồn tại**. Tương tự, masking trên UI không làm bản rõ ở database và backup tự biến mất.

## 2. Phân biệt những thuật ngữ thường bị nhầm

| Khái niệm | Ý nghĩa thực tế | Không nên suy diễn |
|---|---|---|
| **Retention policy** | Quy tắc tổ chức về lý do, thời hạn, chủ thể và hành động giữ/xóa | Một dòng cấu hình TTL là toàn bộ chính sách |
| **Retention period** | Khoảng thời gian giữ theo một mốc sự kiện được xác định | Luôn tính từ ngày tạo row |
| **TTL** | Cơ chế đánh dấu hoặc tự kết thúc giá trị sau một khoảng thời gian | Hết TTL là mọi byte đã được xóa tức thì |
| **Expiration** | Thời điểm dữ liệu/token không còn giá trị sử dụng theo chính sách | Hết hiệu lực là không còn lưu bản sao |
| **Deletion** | Loại dữ liệu khỏi những nơi thuộc phạm vi cần xử lý | Một lệnh DELETE đủ cho cache, log, backup |
| **Soft delete** | Đánh dấu row không còn xuất hiện ở các truy vấn thông thường | Dữ liệu đã bị xóa vật lý |
| **Purge** | Loại bỏ dữ liệu khỏi vùng lưu theo quy trình kỹ thuật | Luôn lập tức loại khỏi mọi replica và bản snapshot |
| **Archival** | Chuyển vào vùng lưu riêng để bảo quản theo lý do cụ thể | Có thể lưu mãi hoặc dùng lại tùy ý |
| **Restriction** | Hạn chế mục đích, thao tác hoặc người truy cập | Tương đương xóa |
| **Pseudonymization** | Thay/giấu định danh trực tiếp nhưng vẫn có khả năng liên kết | Dữ liệu đã chắc chắn ẩn danh |
| **Anonymization** | Giảm khả năng nhận diện tới mức đáp ứng tiêu chí áp dụng | Chỉ cần bỏ tên hoặc hash ID |
| **Legal hold** | Ngoại lệ tạm giữ có căn cứ và phạm vi khi cần cho nghĩa vụ/vụ việc cụ thể | Được miễn mọi retention và dùng cho marketing |
| **Crypto-erasure** | Mất khả năng giải mã bằng cách hủy khóa trong điều kiện kỹ thuật phù hợp | Luôn tương đương xóa dù còn bản khóa hoặc bản rõ khác |

Các thuật ngữ có ý nghĩa kỹ thuật và pháp lý khác nhau theo hệ thống/khuôn khổ áp dụng. Khi có yêu cầu pháp luật hoặc hợp đồng cụ thể, phải dùng đúng định nghĩa và quy trình tương ứng.

### 2.1. TTL có thể là bất đồng bộ

Một database có TTL index có thể dọn tài liệu **sau** thời điểm hết hạn, theo lịch quét và khả năng tải. Cache có thể xóa khi được truy cập hoặc khi tác vụ dọn chạy. Vì vậy:

- **Dữ liệu hết hiệu lực** cần bị chặn sử dụng theo logic, ngay cả trước khi purge hoàn tất.
- Cần đo **deletion lag**: độ trễ từ thời điểm đủ điều kiện xóa đến khi xác minh hoàn tất.
- Không dùng TTL như bằng chứng xóa tức thời nếu công nghệ không bảo đảm điều đó.

### 2.2. Soft delete chỉ là một trạng thái trung gian

~~~text
record.status = "DELETED"
~~~

Việc này có thể giúp ẩn bản ghi khỏi luồng thông thường nhưng **raw data vẫn ở storage**, có thể được backup, đọc bởi admin hoặc xuất qua SQL. Nếu chính sách yêu cầu xóa dữ liệu, cần có bước purge hoặc cách xử lý phù hợp đã được xác minh.

### 2.3. Xóa và ẩn danh hóa không tự thay thế cho nhau

Một tập dữ liệu được **bỏ email** nhưng vẫn có user ID ổn định, vị trí chi tiết và timestamp có thể vẫn cho phép nhận diện lại. Cần đánh giá:

- Có bảng ánh xạ hoặc dữ liệu bổ trợ không?
- Có thể JOIN nhiều bản ghi để suy ra người không?
- Bên nhận có thể tìm lại thông tin gốc không?
- Có kịch bản dữ liệu hiếm, nhóm nhỏ hoặc truy vấn lặp không?

Chỉ coi việc chuyển dữ liệu thành không còn nhận diện được là phương án kết thúc vòng đời khi phương pháp và ngữ cảnh **đáp ứng tiêu chí phù hợp và có bằng chứng**.

## 3. Retention dựa trên mục đích, không dựa vào mức phân loại duy nhất

Mức phân loại nói **cần bảo vệ dữ liệu thế nào**, còn retention nói **được và cần tiếp tục giữ bao lâu, vì mục đích gì**.

| Tài sản | Category | Mức bảo vệ minh họa | Câu hỏi retention |
|---|---|---|---|
| Email khách dùng cho thông báo đơn | PERSONAL_CONTACT | CONFIDENTIAL | Còn nhu cầu thông báo/kênh liên lạc nào được xác định? |
| Địa chỉ giao hàng | PERSONAL_LOCATION | CONFIDENTIAL hoặc cao hơn theo bối cảnh | Còn tác vụ giao, khiếu nại hoặc nghĩa vụ giữ hợp lệ nào? |
| Mã xác minh một lần | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE | Khi nào mã hết hiệu lực và phải không dùng được? |
| Trạng thái đơn | BUSINESS_OPERATIONAL | Theo rủi ro | Còn cần đối chiếu giao dịch hoặc báo cáo? |
| Log lỗi ứng dụng | TECHNICAL_LOG | Theo nội dung thực tế | Metadata nào cần chẩn đoán, bao lâu, có PII vô tình không? |
| Tập tổng hợp theo tháng | AGGREGATED_METRIC | Sau đánh giá dữ liệu dẫn xuất | Có còn khả năng nhận diện hoặc yêu cầu bảo vệ thương mại? |
| Ghi chú hỗ trợ | FREE_TEXT | POTENTIALLY_SENSITIVE | Ticket đã đóng chưa, còn lý do giữ nội dung nào? |

Một bản ghi **ít nhạy cảm** vẫn phải xóa khi không còn lý do giữ; một bản ghi **rất nhạy cảm** có thể phải giữ có giới hạn nếu tồn tại nghĩa vụ được áp dụng. Không được suy từ hai nhãn này ra một số ngày chung.

### 3.1. Một trường, nhiều mục đích

Giả sử địa chỉ được dùng cho:

- **PHYSICAL_DELIVERY:** giao đến nơi nhận.
- **AFTER_SALES_SUPPORT:** xử lý trường hợp giao sai hoặc khiếu nại được xác định.
- **OPERATIONS_REPORTING:** thống kê theo vùng.
- **LEGAL_RECORDKEEPING:** chỉ khi có nghĩa vụ giữ hợp lệ xác định.

Khi giao hàng hoàn tất, **mục đích giao đang hoạt động có thể kết thúc**. Nhưng không được tự xóa hoặc tự giữ mãi: phải đánh giá các mục đích/nghĩa vụ còn hiệu lực và **phạm vi field thực sự cần cho từng mục đích đó**.

Nếu báo cáo chỉ cần mã vùng, không vì purpose reporting còn tồn tại mà tiếp tục giữ **địa chỉ đầy đủ trong BI**.

### 3.2. Vòng đời ở cấp field khác vòng đời ở cấp row

Trong một row đơn hàng có thể có **order_status**, **shipping_address**, **notification_token**, **delivery_note** và **payment_reference**. Mỗi field có mục đích và hạn lưu khác nhau.

Một thiết kế bền vững có thể:

1. Tách dữ liệu có vòng đời rất ngắn sang storage riêng.
2. Dùng foreign key/reference thay bản sao raw.
3. Xóa/null các field hết nhu cầu khi row chính còn cần.
4. Chuyển dữ liệu hạn chế sang vùng riêng nếu có căn cứ.
5. Giữ metadata trạng thái và bằng chứng xóa tối thiểu khi phù hợp.

Không nhất thiết luôn phải xóa cả row mới được coi là giảm lưu.

## 4. Xây retention schedule có thể giải trình

**Retention schedule** là bảng quyết định về **data asset + mục đích + mốc thời gian + hành động**. Đây là cơ sở để cấu hình thực thi và kiểm chứng.

### 4.1. Những trường nên có

| Trường metadata | Ý nghĩa |
|---|---|
| **asset_id / field_id** | Tài sản hoặc trường dữ liệu chịu chính sách |
| **data_category / classification** | Loại và mức nhạy cảm |
| **data_owner / system_owner** | Người quyết định và người thực thi |
| **purpose_id** | Mục đích cụ thể đang tạo nhu cầu giữ |
| **processing_condition_ref** | Tham chiếu đánh giá điều kiện xử lý có liên quan |
| **retention_trigger** | Sự kiện bắt đầu tính hoặc kết thúc nhu cầu |
| **retention_rule** | Khoảng giữ hoặc điều kiện dẫn tới hết hạn đã được duyệt |
| **allowed_operations** | Truy cập nào còn được phép trong các trạng thái |
| **end_of_life_action** | DELETE, RESTRICT, REVIEW_FOR_ARCHIVE, ANONYMIZE... |
| **exception/hold rule** | Điều kiện và thẩm quyền tạm giữ |
| **copy_scope** | Cache, queue, log, BI, backup, export, vendor, test... |
| **evidence** | Bằng chứng triển khai, chạy job và kiểm chứng |
| **policy_version / review_due** | Phiên bản và trigger đánh giá lại |

### 4.2. Mẫu schedule minh họa

| Data asset | Purpose | Trigger | Quyết định vòng đời |
|---|---|---|---|
| Vị trí tìm điểm nhận trong phiên | FIND_PICKUP_POINT | Phiên/tác vụ tìm kết thúc | Không tạo lịch sử lâu dài; dọn tạm theo policy |
| Địa chỉ giao cho một đơn vật lý | PHYSICAL_DELIVERY | Đơn chuyển sang trạng thái kết thúc giao | Review các purpose còn hiệu lực, hạn chế/xóa theo policy |
| Token xác minh một lần | ONE_TIME_VERIFICATION | Đã dùng, bị thu hồi hoặc hết hiệu lực | Vô hiệu hóa ngay theo logic; dọn bản lưu theo policy |
| Log lỗi kỹ thuật | INCIDENT_DIAGNOSTICS | Thời điểm log được tạo hoặc incident đóng, tùy policy | Chỉ metadata cần thiết; purge theo lịch |
| Tập báo cáo vùng/tuần | OPERATIONS_REPORT | Kỳ báo cáo hoàn tất và mục đích quản trị được xác định | Retention riêng sau đánh giá khả năng liên kết |
| Tập test synthetic | TEST_AUTOMATION | Bài test hoặc môi trường kết thúc | Dọn môi trường/artifact theo nhu cầu |
| Bản sao cho đối tác | CONTRACT_FULFILLMENT | Nhiệm vụ/hợp đồng kết thúc | Áp điều kiện trả/xóa/hạn chế đã thỏa thuận |

**Không có số ngày mặc định trong bảng** vì thời hạn cụ thể phải dựa trên mục đích, nghĩa vụ áp dụng và quyết định chính sách thực tế. Khi thực hành có thể tạo các tham số thời hạn **giả định** để kiểm thử công thức, nhưng không được dùng chúng như quy định pháp lý.

### 4.3. Retention schedule cần độ chi tiết đủ dùng

Không nên ghi:

> Customer data: giữ theo quy định.

Nội dung này thiếu **mốc bắt đầu, mục đích, dữ liệu cụ thể, hành động, owner và bên nhận**.

Một phiên bản có thể triển khai:

> Đối với trường address của đơn HOME_DELIVERY, purpose PHYSICAL_DELIVERY bắt đầu khi xác nhận giao. Khi đơn đạt trạng thái kết thúc được xác định, hệ thống kiểm tra các lý do giữ còn hiệu lực; nếu không còn, chuyển sang xóa theo policy. Dữ liệu dùng cho báo cáo chỉ được giữ ở dạng vùng đã đánh giá. Các bản sao tại đối tác/log/backup áp các rule riêng được liên kết.

Đây là **cấu trúc mô tả**, cần bổ sung thời hạn và căn cứ thực tế trước khi phê duyệt.

## 5. Chọn đúng mốc tính thời hạn

### 5.1. Mốc thường gặp

- **collection_time:** thời điểm hệ thống nhận dữ liệu.
- **event_time:** thời điểm sự kiện nghiệp vụ xảy ra.
- **last_active_use:** thời điểm dữ liệu còn được dùng có căn cứ.
- **order_completion_time:** lúc đơn hoàn thành theo trạng thái đã định nghĩa.
- **ticket_closure_time:** thời điểm case hỗ trợ được đóng theo quy trình.
- **account_termination_time:** khi quan hệ dịch vụ kết thúc.
- **contract_end_time:** khi nhiệm vụ của đối tác kết thúc.
- **verification_expiry_time:** khi kết quả xác minh không còn giá trị.
- **hold_release_time:** thời điểm ngoại lệ giữ được giải tỏa.

Không dùng **updated_at** như mốc giữ cho mọi dữ liệu nếu một thao tác sửa nhỏ có thể vô tình **gia hạn retention mãi mãi**.

### 5.2. Cẩn thận với cập nhật làm reset TTL

Giả sử policy quy định dữ liệu được xem xét từ **ngày hoàn tất đơn**. Một job cập nhật trạng thái thống kê mỗi tháng không được phép **làm mới retention start** chỉ vì trường updated_at thay đổi.

Nên lưu một trường mốc nghiệp vụ ổn định:

~~~text
record.completed_at     // mốc nghiệp vụ được xác minh
record.retention_rule_id
record.retention_state
record.next_review_at
~~~

Nếu policy thực sự dựa vào **lần sử dụng cuối được phép**, phải định nghĩa rõ điều gì được tính là sử dụng và tránh một job nền tự gia hạn vô hạn.

### 5.3. Clock và timezone

- Lưu timestamp có mốc thời gian rõ, thường ở dạng UTC khi phù hợp.
- Định nghĩa cách tính ngày/tháng và mốc cắt khi quy định dùng **ngày lịch**, không chỉ giây.
- Xử lý dữ liệu đến muộn, backfill, clock skew và sự kiện xảy ra trước thời điểm ingestion.
- Dùng thời điểm **event đã được xác minh** cho policy dựa trên sự kiện.
- Kiểm thử leap day, cuối tháng và các mốc chuyển giờ nếu hệ thống có khu vực áp dụng.

Một chính sách “kết thúc sau N tháng” cần định nghĩa cách xử lý **ngày cuối tháng**, không tự giả định luôn bằng N×30 ngày.

## 6. Xác định thời điểm đủ điều kiện xóa

Một trường có thể chịu **nhiều quy tắc hợp lệ**, nhưng không được lấy thời hạn dài nhất một cách vô điều kiện để giữ tất cả raw data.

### 6.1. Mô hình quyết định

~~~mermaid
flowchart TD
    A["Asset/record có retention metadata"] --> B["Đọc purpose và event trigger"]
    B --> C["Xác định nhu cầu giữ còn hiệu lực"]
    C --> D{"Có lý do giữ có căn cứ?"}
    D -- "Không" --> E["ELIGIBLE_FOR_DELETION"]
    D -- "Có" --> F["Giữ đúng phạm vi dữ liệu cần cho lý do đó"]
    F --> G{"Có hold/ngoại lệ cụ thể?"}
    G -- "Có" --> H["Giới hạn quyền, scope, owner, thời hạn review"]
    G -- "Không" --> I["Chờ mốc hợp lệ tiếp theo; hạn chế mục đích đã kết thúc"]
    H --> J["Re-evaluate tại mốc review/release"]
    I --> J
    J --> C
    E --> K["Chặn xử lý và truy cập ngoài mục đích"]
    K --> L["Xóa/giảm nhận diện theo policy ở các hệ thống"]
    L --> M["Kiểm chứng và lưu evidence tối thiểu"]
~~~

### 6.2. Khi nhiều mục đích cùng dùng một bản dữ liệu

Một cách diễn đạt logic:

~~~text
Keep a field only if at least one currently valid retention
justification specifically requires that field in that form.

If a valid justification remains:
    restrict use to that justification;
    do not automatically allow all previous purposes.

If none remains:
    apply the approved end-of-life action and verify copies.
~~~

Nếu mục đích A cần một **mã tham chiếu**, mục đích B đã kết thúc và trước đó dùng **địa chỉ đầy đủ**, thì không phải vì A còn hợp lệ mà **địa chỉ bản rõ** cũng được giữ.

### 6.3. Data minimization ngay trong giai đoạn hạn chế

Ngay cả khi phải giữ một tập hồ sơ phục vụ mục đích đặc biệt, có thể:

- Giảm người được truy cập.
- Đóng băng thao tác sửa ngoài phạm vi.
- Chặn dùng lại cho analytics/marketing.
- Chuyển sang vùng lưu riêng có audit.
- Chỉ giữ trường hoặc bản chứng cứ cụ thể cần thiết.

**Giữ hợp lệ không đồng nghĩa toàn bộ hệ thống có quyền tiếp tục sử dụng.**

## 7. Ví dụ metadata retention có thể triển khai

Một bản mô tả chính sách mẫu:

~~~yaml
asset_id: commerce.orders.delivery_destination
data_category: PERSONAL_LOCATION
classification: CONFIDENTIAL
data_owner: order_data_owner
source_system: order_service
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    retention_trigger: DELIVERY_TASK_CLOSED
    retention_policy_ref: RET_DELIVERY_DESTINATION_V1
    allowed_operations_during_active: [READ_ASSIGNED_ORDER, UPDATE_BEFORE_DISPATCH]
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_AGGREGATE_ONLY
    raw_field_retention_required: false
    permitted_representation: APPROVED_DELIVERY_ZONE_COUNT
end_of_life:
  action: DELETE_OR_RESTRICT_AS_APPROVED
  verify_downstream_copies: true
  evidence_ref_required: true
backup_handling_policy_id: BACKUP_ORDER_DATA_V1
partner_handling_policy_id: SHIPPING_PARTNER_DATA_V1
hold:
  permitted_only_with_approved_reference: true
  review_owner: privacy_compliance_owner
review:
  state: NEEDS_REVIEW
  triggers:
    - NEW_RETENTION_PURPOSE
    - NEW_RECIPIENT
    - LEGAL_REQUIREMENT_CHANGE
    - SCHEMA_CHANGE
    - BACKUP_ARCHITECTURE_CHANGE
~~~

**Đây là ví dụ học thuật**, không phải một policy có hiệu lực thực tế. Mã tham chiếu phải trỏ tới quyết định cụ thể, trong đó có điều kiện, mốc, thời gian và người phê duyệt. **NEEDS_REVIEW** không được tự diễn giải là APPROVED.

### 7.1. Metadata không chứa dữ liệu nhạy cảm thật

Không dùng địa chỉ, email, credential hoặc tên người làm **policy ID** hoặc **tên finding**. Hệ quản lý metadata có thể được đồng bộ tới nhiều công cụ; nó cũng phải được kiểm soát quyền.

### 7.2. Tách retention policy khỏi classification

Một trường **PERSONAL_CONTACT/CONFIDENTIAL** có thể được dùng cho thông báo đơn, hỗ trợ và một mục đích khác có căn cứ. Data catalog cần lưu:

- **Category/sensitivity** để điều khiển mức bảo vệ.
- **Purpose và necessity** để điều khiển phạm vi xử lý.
- **Retention rule** để điều khiển thời điểm và điều kiện kết thúc.
- **Lineage/copy map** để biết dữ liệu phải được kiểm tra ở đâu.
- **Review state và evidence** để tránh cấu hình dựa trên quyết định chưa duyệt.

## 8. Thực thi retention trong database quan hệ

Một cơ chế có thể dùng **business event + metadata + lifecycle job**. Dưới đây là SQL và pseudocode minh họa; cú pháp/chiến lược thực tế phụ thuộc database, khóa ngoại, replica, transaction và hiệu năng.

### 8.1. Mẫu schema

~~~sql
-- Ví dụ giản lược, không chứa dữ liệu người thật.
CREATE TABLE delivery_contact (
    order_id VARCHAR(64) PRIMARY KEY,
    shipping_address TEXT,
    contact_phone VARCHAR(64),
    delivery_closed_at TIMESTAMP NULL,
    retention_policy_id VARCHAR(100) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    deletion_eligible_at TIMESTAMP NULL
);
~~~

**deletion_eligible_at** có thể được tính từ trigger và policy đã phê duyệt. Không nên cho client tự nhập mốc này.

### 8.2. Đừng xóa chỉ theo ngày tạo

Anti-pattern:

~~~sql
-- Không nên dùng như chính sách chung.
DELETE FROM delivery_contact
WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '30 days';
~~~

Câu lệnh trên giả định **30 ngày từ ngày tạo** là phù hợp và bỏ qua:

- Đơn chưa hoàn tất.
- Mốc bắt đầu tính sau khi kết thúc giao.
- Hold hoặc nghĩa vụ giữ đang có hiệu lực.
- Dữ liệu chỉ cần một số field.
- Bản sao ở hệ khác.
- Policy khác nhau giữa loại đơn/mục đích.

Thời hạn 30 ngày ở đây **chỉ để minh họa anti-pattern**, không phải thời hạn khuyến nghị hoặc yêu cầu pháp lý.

### 8.3. Trình tự lifecycle job hợp lý

~~~text
for each candidate record where deletion_eligible_at <= now:
    current = reloadRecordAndPolicyVersion(record.id)

    if current.missing:
        markIdempotentCompletion()
        continue

    if current.hasActiveApprovedHold:
        placeInRestrictedState()
        scheduleHoldReview()
        continue

    if current.hasOtherValidJustificationForSpecificFields:
        removeOnlyNoLongerNeededFields()
        restrictRemainingFieldsToActivePurpose()
        recordEvidenceWithoutRawValues()
        continue

    blockNewProcessingAndExports(current.id)
    removeFromActiveStoresAccordingToPolicy(current.id)
    enqueueDownstreamDeletionForKnownCopies(current.id)
    recordLifecycleResultAndRetryFailures()
~~~

Khi kiểm tra các mục đích còn hiệu lực phải dùng policy tại thời điểm thao tác và xử lý race condition: một job không nên xóa dữ liệu đang có **hold mới hợp lệ** chỉ vì đọc snapshot metadata cũ.

### 8.4. Quy trình xóa cần idempotent

**Idempotent** nghĩa là chạy lại tác vụ sau lỗi không gây kết quả sai hoặc vô tình tái tạo dữ liệu. Ví dụ:

- Xóa một bản ghi đã biến mất có thể được xem là thành công kỹ thuật cho store đó.
- Tuy nhiên phải kiểm tra tình trạng bản sao và quyền dùng lại.
- Trạng thái **deleted** không được bị reset bởi event cũ đến muộn.
- Nếu cần giữ tombstone để chống tái tạo, tombstone phải **tối thiểu, có mục đích và vòng đời riêng**.

### 8.5. Xóa vật lý và chỉ số phụ

Tùy database:

- Bản ghi có thể còn ở **WAL, binlog, change stream** trong thời hạn kỹ thuật riêng.
- Replica có độ trễ và cần theo dõi trạng thái đồng bộ.
- Index, materialized view và cache có thể cần cập nhật.
- Storage engine có cơ chế thu hồi không gian không đồng nghĩa mọi bản sao đã biến mất tức thì.
- Backup/snapshot tuân thủ quy tắc riêng.

Không đưa ra cam kết “xóa khỏi toàn hệ thống ngay lập tức” khi chưa có bằng chứng các tầng tương ứng.

## 9. TTL trong cache, session và dữ liệu tạm

Cache và session phù hợp với TTL vì nhiều giá trị **chỉ cần ngắn hạn**, nhưng cần đúng logic.

### 9.1. Ví dụ các trường hợp

| Tài sản | Lý do tồn tại | Điều kiện hết cần |
|---|---|---|
| Mã xác minh một lần | Hoàn thành một bước xác minh | Đã dùng, thu hồi hoặc hết hiệu lực |
| Session tạm | Duy trì tương tác được phép | Đăng xuất, bị thu hồi, quá thời hạn hoặc ngừng tác vụ |
| Dữ liệu vị trí một lượt tìm kiếm | Trả kết quả “gần tôi” | Request/phiên tìm kết thúc |
| Cache địa chỉ cho lệnh giao đang chạy | Giảm truy vấn trong tác vụ | Tác vụ không còn cần hoặc cache hết hạn |
| Kết quả phân tích tạm | Tạo một bản báo cáo | Job hoàn tất và không còn nhu cầu |
| Upload tạm chưa được xác nhận | Hỗ trợ phiên upload | Phiên bị hủy/thất bại hoặc hoàn tất theo policy |

### 9.2. TTL không thay kiểm tra quyền

Giả sử cache lưu địa chỉ với TTL ngắn. Trong khoảng TTL, **ai có thể đọc cache** vẫn là câu hỏi bảo mật và riêng tư. Cần tách key theo tenant/scope, hạn chế người truy cập và không lấy thời hạn ngắn làm biện minh cho cache toàn bộ hồ sơ.

### 9.3. Expire logic trước, purge sau

Một giá trị có **expires_at** cần bị từ chối khi quá hạn ngay cả khi key hoặc row chưa được dọn:

~~~text
function readTemporaryValue(id, actor, now):
    entry = store.get(id)

    if entry is missing:
        return NOT_FOUND

    if now >= entry.expiresAt or entry.revoked:
        queueCleanup(entry.id)
        return NOT_FOUND

    if not authorized(actor, entry.purpose, entry.recordScope):
        return DENY

    return allowedProjection(entry)
~~~

Không trả về nội dung hết hạn rồi mới quyết định xóa, cũng không log giá trị raw trong quá trình cleanup.

## 10. Message queue, event store và dead-letter queue

Hệ thống thường giữ dữ liệu không chỉ ở database mà còn ở **queue, topic, retry store và dead-letter queue (DLQ)**.

### 10.1. Rủi ro retention của event

Một event **OrderCreated** nếu chứa email, địa chỉ và ghi chú khách có thể được giữ trong nhiều ngày/tháng trong log của broker hoặc export để debug, dù consumer chỉ cần order ID.

**Giảm payload ngay khi phát** thường tốt hơn cố xử lý xóa một trường trong event log sau này.

### 10.2. Thiết kế event tối thiểu

Ví dụ thay event chứa nguyên entity bằng:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER_01",
  "state": "CREATED"
}
~~~

Consumer giao hàng có thể truy vấn **giao diện được phân quyền cho đúng đơn** khi cần địa chỉ; không mặc định mọi consumer đều nhận địa chỉ từ event.

### 10.3. Retention ở các tầng queue

Cần kiểm tra:

- **Message TTL** và retention của topic.
- Thời hạn ở **retry queue/DLQ**.
- Payload còn tồn tại trong **consumer log** hay không.
- Bản sao tại **connector/sink** và CDC.
- Event được đưa vào archive/object storage không.
- Trạng thái replay có thể tạo lại bản ghi đã xóa không.
- Trường hợp broker **compaction** không phải lúc nào cũng xóa mọi bản sao ngay.

### 10.4. Replay phải tôn trọng quyết định lifecycle

Một sự kiện cũ đến muộn có thể mang địa chỉ đã đủ điều kiện xóa. Nếu consumer **không kiểm tra tombstone hoặc policy hiện hành**, dữ liệu có thể được tái tạo ở đích.

Cần thiết kế **versioning, record lifecycle state hoặc suppression logic** để event replay không vượt qua quyết định xóa/hạn chế.

## 11. Giới hạn retention của log, trace và audit

Log thường tạo vòng đời thứ cấp ngoài database nghiệp vụ.

### 11.1. Log không nên chứa raw dữ liệu không cần

| Thông tin | Nhu cầu điển hình | Hướng xử lý |
|---|---|---|
| Mã lỗi | Phân loại sự cố | Có thể giữ theo policy kỹ thuật |
| Route chuẩn hóa | Xác định API gặp lỗi | Tránh URL chứa dữ liệu cá nhân |
| Trace ID | Liên kết các bước của request | Truy cập và retention có giới hạn |
| Latency/status | Đo chất lượng dịch vụ | Không cần raw payload |
| Địa chỉ/email khách | Thường không cần cho lỗi hạ tầng | Không log bản rõ mặc định |
| Access token/private key | Không cần | Cấm ghi bản rõ; xử lý sự cố nếu đã lộ |
| Request/response body | Có thể chứa nhiều loại nhạy cảm | Không capture toàn phần trừ ngoại lệ được duyệt |
| Actor reference trong audit | Có thể cần để giải trình | Giới hạn dữ liệu và phân quyền xem |

### 11.2. Giữ audit có giới hạn không đồng nghĩa giữ mọi dữ liệu

Audit log có thể cần chứng minh **ai truy cập, thao tác gì, thời điểm nào và kết quả**. Nhưng thường không cần lưu **bản sao nguyên văn nội dung khách hàng** trong từng sự kiện.

Một event an toàn minh họa:

~~~json
{
  "audit_event": "ORDER_ADDRESS_VIEW",
  "actor_reference": "DEMO_ACTOR",
  "order_reference": "DEMO_ORDER",
  "purpose_id": "PHYSICAL_DELIVERY",
  "decision": "ALLOW",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

Giá trị ví dụ là giả. Actor reference và order reference vẫn có khả năng liên kết nên bản thân audit cũng cần **retention, phân quyền và đánh giá mục đích**.

### 11.3. Sau khi sửa lỗi log cũ thì sao?

Nếu phát hiện log từng lưu **raw token** hoặc địa chỉ:

1. Chặn việc ghi tiếp.
2. Xác định thời gian và chỉ số log liên quan.
3. Đánh giá quyền truy cập và bản export.
4. Nếu là credential có hiệu lực, ưu tiên thu hồi/luân chuyển theo quy trình.
5. Xử lý bản log và bản sao theo retention/sự cố áp dụng.
6. Thêm kiểm thử regression cho thành phần ghi log.

Chỉ sửa code không khiến **bản log lịch sử** tự được làm sạch.

## 12. Backup, snapshot và khả năng xóa thực tế

Backup phục vụ **khôi phục**, không phải nơi mặc định tiếp tục xử lý nghiệp vụ. Nó là một trong những thách thức lớn nhất của storage minimization.

### 12.1. Vì sao không thể coi backup như bảng online?

Một backup có thể:

- Là ảnh chụp của hàng triệu bản ghi và nhiều hệ thống.
- Được nén, mã hóa, lưu bất biến hoặc ghi theo chu kỳ.
- Không hỗ trợ sửa/xóa từng bản ghi mà không tạo lại cả snapshot.
- Có nhiều thế hệ ở những vùng phục hồi khác nhau.
- Phải bảo toàn tính toàn vẹn của quá trình restore.

Do đó chính sách có thể dùng **chu kỳ lưu backup và giới hạn khả năng truy cập**, thay vì tuyên bố mọi yêu cầu xóa sẽ được thực thi tức thời ở từng byte snapshot.

### 12.2. Yêu cầu kiểm soát với backup

1. Xác định **purpose** chỉ cho phục hồi/duy trì tính liên tục.
2. Có **retention schedule** và quy tắc hết hạn riêng cho backup.
3. Hạn chế người có quyền đọc, tải hoặc restore.
4. Mã hóa và quản trị khóa phù hợp.
5. Ghi danh sách bản sao/vùng lưu, trong phạm vi tổ chức có thể quản trị.
6. Không dùng backup để mở BI, marketing hoặc test tùy tiện.
7. Có quy trình xử lý khi backup hết thời hạn.
8. Có cơ chế **reconcile các quyết định xóa/hạn chế** sau phục hồi.

### 12.3. Restore có thể tái tạo dữ liệu đã xóa

Giả sử một địa chỉ đã được xóa khỏi database hoạt động vào thời điểm **T2**, nhưng backup **T1** vẫn chứa địa chỉ. Khi restore T1, địa chỉ có thể xuất hiện lại.

~~~mermaid
flowchart LR
    A["T1: Backup chứa bản ghi"] --> B["T2: Policy quyết định xóa"]
    B --> C["Primary store đã xóa"]
    A --> D["T3: Restore backup cũ"]
    D --> E["Tái áp tombstone, hold, access và policy hiện hành"]
    E --> F["Xóa/hạn chế bản ghi không còn được phép"]
    F --> G["Cho phép hệ thống phục vụ trở lại theo kiểm soát"]
~~~

Vì vậy cần lưu **thông tin quyết định lifecycle tối thiểu** ở một nơi có thể kiểm chứng và được bảo vệ, để phục hồi không làm đảo ngược quyết định đã có. Tombstone/ledger này cũng phải có purpose và hạn lưu riêng.

### 12.4. Crypto-erasure có giới hạn

Một số hệ thống có thể làm dữ liệu không còn giải mã được bằng cách hủy khóa **nếu không có bản khóa/bản rõ khác**. Nhưng phải đánh giá:

- Có bản sao khóa ở backup, KMS replica hoặc escrow không?
- Khóa có dùng chung cho nhiều dữ liệu vẫn cần giữ không?
- Có dữ liệu đã được giải mã, xuất hoặc cache trước đó không?
- Phương pháp được dùng có đáp ứng yêu cầu xác minh tương ứng không?

Không gọi thao tác xoá một key identifier là **đã xóa toàn bộ dữ liệu** nếu dữ liệu vẫn có thể đọc qua đường khác.

## 13. Immutable storage và legal hold

Có hệ thống lưu bất biến phục vụ bảo vệ khỏi sửa/xóa trái phép, đối chiếu hoặc nghĩa vụ lưu giữ hợp lệ. **Tính bất biến là thuộc tính kỹ thuật**, không tự chứng minh mục đích hay thời hạn được phép.

### 13.1. Legal hold là một ngoại lệ có phạm vi

Nếu có căn cứ tạm giữ cho một vụ việc hoặc nghĩa vụ cụ thể, hồ sơ cần ghi:

| Trường | Nội dung |
|---|---|
| hold_id | Mã quyết định |
| authority/reference | Căn cứ/tham chiếu được kiểm tra theo quyền |
| scope | Asset, bản ghi, trường hoặc kỳ dữ liệu nào |
| reason | Mục đích cụ thể của việc tạm giữ |
| owner/approver | Người có thẩm quyền phê duyệt và rà soát |
| start / review date | Thời điểm bắt đầu và mốc rà soát |
| allowed operations | Đọc, xuất, sửa, xóa được phép tới đâu |
| release condition | Khi nào hold được gỡ |
| evidence | Hồ sơ quyết định và việc kết thúc |

**Không dùng legal hold giả định hoặc chung chung** để tạm giữ toàn bộ dữ liệu vô thời hạn.

### 13.2. Hold không cho phép mục đích mới

Một hồ sơ được giữ để phục vụ tranh chấp **không tự được dùng cho tiếp thị, phân tích hành vi hoặc tạo dữ liệu huấn luyện**. Cần áp **purpose restriction** và quyền truy cập hẹp.

### 13.3. Dữ liệu không thuộc hold phải được xem riêng

Nếu chỉ một tập bản ghi liên quan tới vụ việc, không giữ toàn bộ database vì triển khai đơn giản. Cân nhắc cách **scope chính xác**, tách bản chứng cứ và giảm dữ liệu còn lại. Sau khi hold được giải tỏa, phải đánh giá lại các lý do giữ còn hiệu lực rồi xử lý dữ liệu đủ điều kiện xóa.

## 14. Giảm lưu trong data warehouse, BI và dataset dẫn xuất

Warehouse thường chứa bản sao dài hạn phục vụ nhiều nhóm; đây là nơi **purpose creep** dễ xảy ra.

### 14.1. Đừng giữ raw dữ liệu để báo cáo chỉ số

Một báo cáo **số đơn theo vùng/tuần** có thể dùng dữ liệu dẫn xuất:

~~~sql
-- Ví dụ minh họa: vùng đã được suy ra ở boundary được phép.
SELECT
    delivery_zone,
    DATE_TRUNC('week', completed_at) AS reporting_week,
    COUNT(*) AS order_count
FROM approved_order_reporting_source
GROUP BY delivery_zone, DATE_TRUNC('week', completed_at);
~~~

Cú pháp DATE_TRUNC tùy database. Report không cần đưa **địa chỉ nhà và số điện thoại** vào dataset chỉ vì chúng có trong bảng nguồn.

### 14.2. Dữ liệu tổng hợp vẫn cần retention

Đánh giá:

- Kích thước nhóm và tính hiếm.
- Khả năng liên kết với bảng khác.
- Có ID ổn định hoặc timestamp quá chi tiết không?
- Báo cáo còn mục đích vận hành không?
- Cần giữ bao lâu và ai được export?

Một bản tổng hợp đã review có thể có **retention riêng**; không tự sao chép hạn lưu của dữ liệu nguồn cũng không mặc định được giữ mãi.

### 14.3. Lineage để truy bản sao

Một quyết định xóa/hạn chế ở nguồn nên kích hoạt kiểm tra:

~~~text
source customer_email
    -> order_notification_view
    -> event archive
    -> warehouse staging
    -> analyst notebook
    -> export file
    -> third-party destination
~~~

Đường lineage giúp biết **nơi nào phải xóa raw value, nơi nào chỉ cần kiểm tra dataset dẫn xuất**, và nơi nào có thể có điều kiện giữ riêng. Không giả định mọi bản dẫn xuất đều phải xóa hoặc đều được giữ: cần đánh giá theo mục đích và khả năng nhận diện.

## 15. Retention trong test, staging và môi trường phát triển

Dữ liệu sản xuất có thể bị nhân bản sang test hoặc notebook để xử lý lỗi. Nếu không quản lý, dữ liệu có vòng đời **lâu hơn cả bản chính**.

### 15.1. Ưu tiên dữ liệu synthetic

Cho unit/integration test, dùng:

- Email giả thuộc domain dành cho ví dụ.
- Địa chỉ, tên và số liên hệ giả.
- Trường hợp Unicode, null, giới hạn độ dài và trạng thái phức tạp.
- Giá trị vùng/địa điểm không liên kết người thật.
- Token giả không có quyền sử dụng.

Nếu cần xem lỗi chỉ xảy ra với dữ liệu thật, phải xem **phương án giảm nhận diện hoặc trích đặc tính lỗi** trước khi copy row production.

### 15.2. Nếu có ngoại lệ dùng production-derived data

Cần ghi:

1. Mục đích test/incident cụ thể.
2. Tập field và số bản ghi tối thiểu.
3. Cơ chế masking/pseudonymization và nguy cơ còn lại.
4. Người được đọc và nơi đặt môi trường.
5. Thời hạn, điều kiện hết mục đích và cleanup.
6. Đường đi: file tạm, artifact, CI log, notebook output, snapshot.
7. Bằng chứng xóa/quyền sau khi hoàn thành.

Một bản sao test **không tự được miễn chính sách lưu giữ** vì không phải production.

### 15.3. Artifact và notebook output

Ngay cả khi đã xóa input dataset, notebook có thể giữ **output cell**, screenshot, file CSV xuất và history; CI artifact có thể chứa dump. Các đường này cần xuất hiện trong inventory và cleanup policy.

## 16. Retention đối với bên thứ ba và dữ liệu chia sẻ

Một API có thể chuyển địa chỉ cho đối tác giao hàng hoặc công cụ phân tích. Sau khi gửi, vòng đời không còn chỉ ở database của bên gửi.

### 16.1. Điều cần xác định trước khi chia sẻ

| Câu hỏi | Nội dung cần có |
|---|---|
| Bên nhận nào? | Danh tính, vai trò và phạm vi xử lý |
| Vì mục đích nào? | Nhiệm vụ cụ thể, không phải “sử dụng chung” |
| Nhận những field nào? | Field allowlist, biểu diễn tối thiểu |
| Có bản sao hay chuyển tiếp không? | Subprocessor, cache, logs, backups |
| Giữ đến mốc nào? | Policy hoặc điều kiện được thỏa thuận/phê duyệt |
| Khi kết thúc làm gì? | Return/delete/restrict theo nghĩa vụ áp dụng |
| Làm sao xác minh? | Evidence, attestations hoặc cơ chế kiểm tra phù hợp |
| Nếu xảy ra sự cố? | Quy trình phối hợp và thông báo theo nghĩa vụ |

### 16.2. Không hứa kiểm soát tuyệt đối mọi bản sao ngoài tổ chức

Tổ chức có thể thiết kế hợp đồng, quyền API, giới hạn payload và yêu cầu bằng chứng từ đối tác, nhưng **không nên tuyên bố đã xóa mọi bản sao ở bên nhận** nếu chưa có xác nhận hoặc cơ chế kiểm chứng phù hợp.

### 16.3. Giảm dữ liệu từ trước khi chia sẻ

Nếu đối tác chỉ cần địa chỉ của **đơn được phân công**, không nên gửi cả lịch sử địa chỉ của khách. Tối thiểu hóa tại nguồn làm giảm cả rủi ro retention ở bên nhận.

## 17. Retention trong hệ thống AI và dữ liệu dẫn xuất

Các luồng AI có thể tạo ra **nhiều dạng bản sao khó nhìn thấy**:

| Tài sản | Điều cần rà soát |
|---|---|
| Prompt/user input | Có PII hoặc nội dung nhạy cảm không; có cần gửi bản rõ? |
| Tool call payload | Hệ thống ngoài nhận những trường gì? |
| Conversation/trace log | Có lưu input và output để debug không? |
| Training/evaluation dataset | Dữ liệu nguồn có purpose và thời hạn phù hợp? |
| Embedding/vector store | Có thể liên kết hoặc suy ra thông tin cá nhân không? |
| Feature store | Có giữ dữ liệu thô hoặc attribute nhạy cảm theo thời gian? |
| Model artifact/checkpoint | Có nguy cơ tiết lộ dữ liệu huấn luyện không? |
| Cache và file tạm | Khi nào dọn, ai có quyền đọc? |

### 17.1. Xóa bản nguồn chưa chắc xóa dữ liệu dẫn xuất

Ví dụ hệ thống đã đưa ticket khách vào một tập training hoặc embedding. Khi ticket nguồn hết hạn, cần đánh giá **tập dẫn xuất còn chứa thông tin nhận diện hay khả năng suy luận**, cùng phương án xử lý thực tế.

Không tuyên bố chỉ cần xóa ticket là đã xóa thông tin khỏi **mọi model parameter**. Các biện pháp như retraining, filtering, hạn chế truy cập hoặc các phương pháp xử lý phù hợp có giới hạn và chi phí riêng; cần đánh giá với người phụ trách hệ thống/điều kiện áp dụng.

### 17.2. Sử dụng dữ liệu tổng hợp trước khi giữ raw

Nếu mục đích là kiểm thử chất lượng trả lời, có thể dùng **bộ ca synthetic** và các chỉ số tổng hợp thay vì lưu toàn bộ prompt thật. Nếu lưu prompt thực vì mục đích đã duyệt, phải có **scope, masking, retention và người nhận** cụ thể.

## 18. Thiết kế lifecycle service/policy engine

Một hệ thống có thể gồm:

- **Catalog:** asset, field, classification, purpose, lineage.
- **Retention registry:** quy tắc đã duyệt và version.
- **Event/trigger source:** order completed, ticket closed, account terminated.
- **Scheduler:** tìm ứng viên hết hạn.
- **Policy evaluator:** xác minh purpose/hold/ngoại lệ hiện hành.
- **Execution adapters:** DB, cache, object store, queue, BI, vendor.
- **Evidence store:** trạng thái job, lỗi/retry, kết quả xác minh đã giảm dữ liệu.
- **Monitoring:** backlog, deletion lag và kiểm tra phục hồi.

~~~mermaid
flowchart LR
    C["Data Catalog + Classification"] --> P["Retention Policy Registry"]
    E["Business Events"] --> P
    P --> S["Lifecycle Scheduler"]
    S --> V{"Re-evaluate purpose / hold"}
    V -- "Cần giữ có giới hạn" --> R["Restrict + schedule review"]
    V -- "Đủ điều kiện" --> X["Deletion Orchestrator"]
    X --> DB[("Primary / replica")]
    X --> Q[("Cache / queue / event")]
    X --> A[("BI / object / archive")]
    X --> T[("Test / temporary data")]
    X --> D["Approved partner process"]
    X --> M["Evidence + failed retries"]
    R --> M
    M --> O["Monitoring / audit"]
~~~

Sơ đồ mô tả kiến trúc tham khảo; các adapter có thể chỉ hỗ trợ **xóa theo chu kỳ**, **hạn chế**, hoặc **xác nhận thủ công** tùy hệ thống. Phải ghi trạng thái thật và giới hạn, không giả mạo rằng mọi nhánh trả kết quả tức thời.

### 18.1. Tách policy khỏi implementation

Một dòng config:

~~~yaml
policy_id: RET_EPHEMERAL_LOCATION_EXAMPLE
purpose_id: FIND_PICKUP_POINT
start_event: LOCATION_SEARCH_REQUESTED
end_event: LOCATION_SEARCH_COMPLETED
storage_scope: REQUEST_OR_SESSION
end_action: EXPIRE_AND_REMOVE
policy_state: NEEDS_REVIEW
~~~

Policy này mô tả **ý định thiết kế**. Cần code, quyền, job, metric và test để biến nó thành hành động thật.

### 18.2. Xử lý sự cố và retry

Một lifecycle job có thể lỗi vì database lock, đối tác không phản hồi hoặc queue bị gián đoạn. Cần:

- Trạng thái **PENDING/IN_PROGRESS/FAILED/RETRYING/VERIFIED**.
- Retry với giới hạn và idempotency.
- Dead-letter hoặc exception queue có owner.
- Alert khi vượt ngưỡng chậm của chính sách.
- Không ghi raw data vào lỗi, metric hoặc ticket.
- Không đánh dấu VERIFIED chỉ vì đã gửi lệnh xóa.
- Có cơ chế kiểm tra kết quả ở các đích quan trọng.

### 18.3. Chống race condition và dữ liệu được tái tạo

Nếu một job mới ghi lại bản ghi sau khi lệnh xóa đã bắt đầu, cần thiết kế kiểm soát **concurrency, event version, tombstone hoặc state machine** theo kiến trúc. Đặc biệt xem trường hợp replay event cũ và restore snapshot.

## 19. Thiết kế policy với nhiều mục đích: tình huống Order Service

Giả sử hệ thống lưu các field:

~~~text
orders:
  order_id
  order_status
  created_at
  completed_at
  customer_email
  shipping_address
  delivery_note
  payment_reference
  product_group
~~~

Các luồng hoạt động gồm **giao hàng**, **thông báo**, **hỗ trợ sau giao**, **báo cáo vận hành** và **phục hồi hệ thống**.

### 19.1. Ma trận dữ liệu và mục đích

| Field | Mục đích | Điều kiện còn cần | Hướng xử lý sau khi hết |
|---|---|---|---|
| shipping_address | Giao tận nhà | Đơn còn nhiệm vụ giao | Xem purpose còn hiệu lực; xóa/hạn chế bản rõ theo policy |
| customer_email | Thông báo đơn | Cần kênh thông báo được chọn | Không tiếp tục dùng cho mục đích đã kết thúc |
| delivery_note | Hướng dẫn giao | Đơn còn tác vụ có liên quan | Tránh giữ văn bản tự do quá nhu cầu |
| payment_reference | Đối chiếu giao dịch | Còn purpose/điều kiện giữ tương ứng | Hạn chế rồi xử lý theo policy |
| product_group | Vận hành/báo cáo | Cần phân tích đơn hợp lệ | Có thể dùng số liệu tổng hợp |
| order_status | Quản lý và kiểm toán giao dịch | Theo policy về hồ sơ giao dịch | Duy trì đúng phạm vi và thời hạn |
| created_at/completed_at | Tính mốc lifecycle và báo cáo | Cần cho rule và các purpose hợp lệ | Xem thời hạn riêng, tránh giữ toàn hồ sơ để lưu một timestamp |

### 19.2. Không giữ địa chỉ thô chỉ vì cần thống kê

Sau khi giao xong, báo cáo chỉ cần **delivery_zone** và **count**. Có thể xử lý địa chỉ tại boundary có quyền, tính vùng và tổng hợp rồi **không đưa địa chỉ đầy đủ sang BI**.

Nếu một mục đích hoặc nghĩa vụ khác cần giữ địa chỉ tại hệ thống nguồn, quyền đọc địa chỉ vẫn phải bị hạn chế cho purpose đó. Không coi việc BI cần giữ chỉ số là lý do tiếp tục chia sẻ raw address.

### 19.3. Kịch bản chuyển trạng thái

~~~text
Order CREATED
    -> processing/shipping contact may be active

Order DELIVERED/CLOSED
    -> close delivery-purpose access
    -> evaluate other approved retention justifications

If a limited recordkeeping purpose remains
    -> restrict to only required fields and users

If no approved justification remains
    -> mark eligible for deletion
    -> execute deletion/derived-data review
    -> verify known copies and record outcome
~~~

**Tên sự kiện và trạng thái** phải bám hệ thống thực; một đơn bị hủy, hoàn tiền, giao lại hoặc tranh chấp có thể có mốc xử lý khác. Không biến đoạn mô tả thành rule production nếu chưa duyệt và kiểm thử.

## 20. Quy trình xóa trong hệ phân tán

Một lệnh xóa nên được xem là **workflow liên hệ nhiều hệ thống**, không chỉ một câu SQL.

### 20.1. Ví dụ một lệnh lifecycle

~~~json
{
  "lifecycle_event_id": "DEMO_DELETE_EVENT_001",
  "asset_reference": "DEMO_ORDER",
  "policy_id": "RET_DELIVERY_DESTINATION_V1",
  "policy_version": "1.0",
  "decision": "DELETE_ELIGIBLE_FIELDS",
  "requested_at": "2026-01-01T00:00:00Z",
  "scope": [
    "order_store",
    "fulfillment_cache",
    "approved_analytics_stage"
  ]
}
~~~

Giá trị giả; bản thực tế cần xác thực người/nguồn phát lệnh, scope, version và tính toàn vẹn. Không chứa địa chỉ/email/secret raw trong event xóa nếu không cần.

### 20.2. Các bước điều phối

1. Xác minh dữ liệu và policy hiệu lực.
2. Kiểm tra hold, purpose còn hợp lệ và quyền xử lý.
3. Đánh dấu trạng thái để ngừng đọc/chia sẻ ngoài phạm vi.
4. Gửi hành động tới các store và adapter đã biết.
5. Ghi nhận ACK/FAIL/RETRY theo từng đích.
6. Kiểm chứng không còn đường truy cập hoạt động tới dữ liệu cần xóa.
7. Đánh giá bản sao có chu kỳ riêng (backup/đối tác).
8. Ghi bằng chứng ở mức tối thiểu và đóng khi đủ điều kiện.

### 20.3. Eventual consistency không có nghĩa bỏ kiểm chứng

Hệ phân tán có thể cần thời gian để xóa đồng bộ. Chính sách nên xác định **mục tiêu và phạm vi xác minh** phù hợp, theo dõi độ trễ, lỗi và ngoại lệ. Không ghi “xóa toàn bộ” ngay sau khi gửi một message nếu consumer chưa xác nhận.

## 21. Chính sách xóa khi có yêu cầu từ người liên quan

Một yêu cầu xóa hợp lệ có thể kích hoạt quy trình riêng, nhưng **không phải mọi yêu cầu đều dẫn tới xóa mọi dữ liệu vô điều kiện**; có thể tồn tại nghĩa vụ giữ hợp lệ hoặc trường hợp hạn chế được áp dụng.

Cần:

- Xác thực và xác định phạm vi yêu cầu theo điều kiện áp dụng.
- Xác định dữ liệu, mục đích và những bên đang xử lý.
- Đánh giá nghĩa vụ và ngoại lệ có căn cứ.
- Xóa/hạn chế những dữ liệu thuộc phạm vi đủ điều kiện.
- Xử lý bản sao và thông báo đến bên nhận theo nghĩa vụ áp dụng.
- Ghi kết quả, lý do của phần được giữ và cơ chế phản hồi phù hợp.

**Không tự khẳng định mọi quốc gia hoặc loại dữ liệu đều áp dụng một thủ tục/thời hạn yêu cầu xóa giống nhau.** Việc thực hiện phải căn cứ luật, hợp đồng và chính sách có hiệu lực.

## 22. Kiểm thử chính sách giới hạn thời gian lưu

### 22.1. Kiểm thử đủ điều kiện xóa

~~~text
GIVEN an order's delivery purpose has closed
AND   no other approved justification requires raw shipping_address
AND   no valid scoped hold applies
WHEN  the lifecycle evaluator runs
THEN  raw shipping_address becomes deletion-eligible
AND   downstream cleanup tasks are scheduled
~~~

### 22.2. Kiểm thử nhiều mục đích

~~~text
GIVEN delivery purpose is closed
AND   a valid recordkeeping purpose requires payment_reference
WHEN  lifecycle processing runs
THEN  payment_reference is restricted to its remaining purpose
AND   shipping_address is not retained solely for that purpose
~~~

### 22.3. Kiểm thử legal hold

~~~text
GIVEN a valid scoped hold applies to a specific record
WHEN  the normal deletion schedule reaches that record
THEN  deletion is deferred only for held data and duration
AND   access is restricted to hold-related purpose
AND   a hold review/release trigger is recorded
~~~

### 22.4. Kiểm thử expire logic và TTL

~~~text
GIVEN one_time_code has expired or was consumed
WHEN  a client attempts to use the code
THEN  access is denied even if storage cleanup is pending
AND   no raw code is written to log or error output
~~~

### 22.5. Kiểm thử log, cache và event

~~~text
GIVEN a controlled fake address marker appears in a test order
WHEN  normal and error flows execute
THEN  raw marker is absent from unapproved log sinks and traces

GIVEN a delivery address has become deletion-eligible
WHEN  cache and event cleanup workflows complete
THEN  no active cache or consumer view can return that raw address
AND   failures are tracked for retry
~~~

### 22.6. Kiểm thử restore backup

~~~text
GIVEN a backup predates a verified deletion decision
WHEN  the backup is restored to a controlled environment
THEN  deletion/restriction decisions are reconciled before normal serving
AND   data no longer eligible for use cannot be re-exposed
~~~

### 22.7. Kiểm thử retry/idempotence

~~~text
GIVEN a delete command is delivered twice
WHEN  adapters process it
THEN  the second processing does not recreate or expose data
AND   completion evidence is consistent

GIVEN a downstream delete attempt fails
WHEN  retry policy runs
THEN  the failure remains visible until verified resolution
AND   the asset is not falsely reported as globally deleted
~~~

### 22.8. Kiểm thử schema/purpose change

~~~text
GIVEN a new field is added to an order entity
WHEN  it is proposed for persistence
THEN  category, purpose, necessity and retention mapping are required
AND   no indefinite default storage is silently assigned

GIVEN a new analytics recipient wants longer retention
WHEN  the sharing contract changes
THEN  retention and purpose review is required before export expands
~~~

Các kiểm thử trên là **đặc tả mong muốn**. Chỉ báo PASS khi chạy trên luồng dữ liệu và cấu hình thực, có evidence và không dùng dữ liệu khách production thật làm marker.

## 23. Chỉ số vận hành retention và deletion

| Chỉ số | Điều cần đo |
|---|---|
| **Retention mapping coverage** | Bao nhiêu asset/field có purpose, owner, trigger, policy được duyệt |
| **Over-retention count** | Bao nhiêu bản ghi/tài sản còn sau thời điểm đủ điều kiện xóa |
| **Deletion lag** | Thời gian từ eligible đến verified, theo từng loại store |
| **Deletion success rate** | Tỷ lệ action được kiểm chứng, không chỉ đã gửi lệnh |
| **Failed/retry backlog** | Số lượng tác vụ chưa xử lý ở adapter |
| **Unknown copy count** | Bản sao không có owner/retention policy |
| **Hold aging/review** | Ngoại lệ giữ còn phù hợp, có được đánh giá đúng mốc |
| **Backup retention compliance** | Snapshot hết hạn đã xử lý theo policy, quyền restore được kiểm soát |
| **Restore reconciliation pass rate** | Bản ghi đã xóa có bị tái xuất hiện sau restore không |
| **Test data provenance** | Bao nhiêu tập test có dữ liệu giả hoặc ngoại lệ được duyệt |
| **Log data minimization findings** | Log có giữ raw dữ liệu không cần hoặc quá hạn không |
| **Vendor offboarding evidence** | Bản sao được trả/xóa/hạn chế theo điều kiện đã xác nhận |
| **Purpose-change review coverage** | Các mục đích/bên nhận mới có review lại hạn lưu không |

### 23.1. Đếm đúng mẫu số

Không chỉ đếm “1000 job xóa thành công”. Nên biết:

- Có bao nhiêu bản ghi **đủ điều kiện**?
- Bao nhiêu bản ghi đã được xử lý **tại mọi đích thuộc phạm vi**?
- Bao nhiêu tác vụ đang chờ vì hold hợp lệ?
- Bao nhiêu đích không hỗ trợ xóa ngay và có lịch xử lý riêng?
- Bao nhiêu bản ghi được phục hồi và đã reconcile?

Không báo **tỷ lệ 100%** khi chưa tính các bản sao không được kiểm kê hoặc đích chưa phản hồi.

### 23.2. Một metric riêng cho dữ liệu nhạy cảm

Có thể ưu tiên các finding retention của tài sản **HIGHLY_SENSITIVE** hoặc có tác động nghiêm trọng, ngay cả khi số lượng nhỏ. Việc chỉ dùng trung bình thời gian xóa toàn hệ thống có thể che các trường hợp quan trọng bị tồn đọng.

## 24. Sai lầm phổ biến khi giới hạn thời gian lưu

| Sai lầm | Vì sao không đủ | Hướng xử lý |
|---|---|---|
| “Cứ giữ để phòng khi cần” | Không có purpose/necessity cụ thể | Quyết định retention theo mục đích |
| “Lưu rẻ nên không cần xóa” | Tăng bề mặt truy cập và chi phí xử lý rủi ro | Storage minimization từ thiết kế |
| “Dữ liệu CONFIDENTIAL giữ 5 năm, PUBLIC giữ vô hạn” | Mức bảo vệ không tự xác định thời hạn | Retention schedule theo purpose và nghĩa vụ |
| “TTL hết là dữ liệu đã xóa ngay” | Cleanup có thể bất đồng bộ | Logical expiration và verify physical cleanup |
| “Soft delete là xóa” | Bản rõ vẫn còn trong storage/backup | Purge hoặc hạn chế theo policy |
| “Đã xóa bảng nguồn là xóa toàn hệ thống” | Cache, log, BI, queue, vendor vẫn còn | Data map và orchestration |
| “Backup không liên quan retention” | Snapshot có thể giữ nhiều bản ghi cũ | Backup schedule và restore controls |
| “Restore xong dữ liệu đã xóa vẫn hợp lệ” | Khôi phục có thể đảo quyết định lifecycle | Reconcile trước khi phục vụ |
| “Legal hold cho phép giữ mọi thứ vô thời hạn” | Ngoại lệ phải có scope và căn cứ | Hold ID, owner, review, release |
| “Archive là được giữ mãi” | Kho lạnh vẫn là lưu trữ | Purpose, quyền, thời hạn, kết thúc vòng đời |
| “Masking giúp không cần xóa” | Bản rõ còn ở nguồn hoặc có thể tái nhận diện | Omit/delete khi không còn căn cứ |
| “Hash là anonymous” | Có thể đối chiếu hoặc JOIN | Đánh giá khả năng nhận diện thực |
| “Xóa key là đã xóa mọi bản sao” | Có thể còn khóa và plaintext khác | Kiểm tra điều kiện crypto-erasure |
| “Mỗi lần update reset TTL” | Có thể gia hạn vô hạn trái purpose | Mốc nghiệp vụ ổn định |
| “Dùng cùng TTL cho tất cả field của row” | Các trường có vòng đời khác nhau | Field-level retention hoặc tách storage |
| “Event log không cần tính vào bản sao” | Broker/DLQ/replay có thể tái tạo dữ liệu | Retention và replay suppression |
| “AI embedding không chứa PII” | Có thể liên kết/suy luận thông tin | Đánh giá derived data và vòng đời |
| “Test data không phải production” | Có thể là snapshot dữ liệu thật | Synthetic và provenance |
| “Đã gửi lệnh xóa là hoàn tất” | Adapter có thể lỗi hoặc chậm | ACK, retry và verification |
| “Retention policy được phê duyệt là đã triển khai” | Job và quyền có thể chưa chạy | Test/evidence thực tế |
| “Dữ liệu còn giữ thì dùng cho mọi purpose được” | Lý do giữ hẹp không mở mục đích mới | Purpose restriction |
| “Không cần review khi có đối tác mới” | Bên nhận có vòng đời mới | Retention và sharing review |
| “Lưu đủ lâu để không phải tính toán” | Đánh đổi với rủi ro và nghĩa vụ | Thiết kế schedule theo event và giá trị dữ liệu |

## 25. Bài tập thực hành: xây retention schedule cho Order Platform

Một ứng dụng có:

- Đơn hàng vật lý và đơn sản phẩm số.
- Thông báo email theo lựa chọn.
- Giao hàng qua đối tác.
- Ticket hỗ trợ và ghi chú tự do.
- Báo cáo đơn theo vùng/tuần.
- Log API và trace.
- Backup hằng kỳ, staging và notebook phân tích.
- Một dịch vụ AI dùng một phần ticket để đề xuất nhóm yêu cầu.

Một chính sách hiện tại chỉ ghi:

> **“Giữ tất cả customer data vô thời hạn để có thể điều tra nếu cần.”**

### 25.1. Nhiệm vụ

1. Giải thích ít nhất năm vấn đề với chính sách vô thời hạn.
2. Lập inventory cho tối thiểu tám asset, gồm bản chính và bản sao.
3. Với từng asset, ghi **purpose, necessity, retention trigger, owner và end-of-life action**.
4. Phân biệt retention của **shipping_address**, **order_status**, **one-time code** và **weekly aggregate**.
5. Nêu dữ liệu cần giữ cho giao hàng, dữ liệu chỉ cần để báo cáo và dữ liệu không nên thu/lưu.
6. Tạo chính sách riêng cho **backup** và cách tránh phục hồi dữ liệu đã xóa.
7. Tạo quy trình xử lý một **legal hold** giả định chỉ liên quan một số đơn cụ thể.
8. Thiết kế kiểm soát với đối tác giao hàng khi nhiệm vụ kết thúc.
9. Viết ít nhất ba test: TTL, deletion workflow và restore.
10. Nêu bằng chứng để kết luận retention policy đã được thực thi.

### 25.2. Gợi ý ma trận

| Asset | Purpose | Trigger | Hướng xử lý |
|---|---|---|---|
| shipping_address | PHYSICAL_DELIVERY | Giao hàng hoàn tất/đóng tác vụ | Xem purpose còn hiệu lực; hạn chế/xóa theo rule |
| notification_email | ORDER_NOTIFICATION | Chuỗi thông báo hoặc kênh kết thúc | Ngừng mục đích cũ, retention riêng |
| verification_code | ONE_TIME_VERIFICATION | Đã dùng/hết hiệu lực | Vô hiệu hóa và dọn bản lưu |
| order_status | ORDER_MANAGEMENT | Sự kiện kết thúc giao dịch đã xác định | Giữ theo hồ sơ giao dịch có căn cứ |
| ticket_body | ASSIGNED_SUPPORT | Case đóng theo policy | Hạn chế/xóa và kiểm tra bản dẫn xuất |
| weekly_region_count | OPERATIONS_REPORT | Kỳ báo cáo hoàn tất | Retention riêng cho thống kê đã review |
| API trace | INCIDENT_DIAGNOSTICS | Log được tạo hoặc vụ việc đóng | Không giữ raw PII; dọn theo lịch |
| backup snapshot | DISASTER_RECOVERY | Chu kỳ backup và mốc phục hồi | Giữ có giới hạn, quyền restore, expire và reconcile |
| staging fixture | TEST_AUTOMATION | Test/case kết thúc | Dữ liệu giả, cleanup môi trường |
| partner copy | DELIVER_ASSIGNED_ORDER | Nhiệm vụ/điều kiện thỏa thuận kết thúc | Yêu cầu trả/xóa/hạn chế và bằng chứng |
| AI-derived feature | APPROVED_AI_PURPOSE nếu được duyệt | Purpose/review event được xác định | Xem khả năng nhận diện và xử lý bản dẫn xuất |

Học viên cần **đề xuất trigger và logic trước**, rồi bổ sung thời hạn định lượng **chỉ khi có mục đích/nghĩa vụ và thẩm quyền đã xác minh**. Không sử dụng con số mẫu như giá trị pháp lý.

### 25.3. Trường hợp hold

Giả định chỉ các order ID trong một vụ việc được giữ có căn cứ:

- Hold phải ghi **scope, owner, căn cứ, ngày review và release condition**.
- Chỉ giữ những trường/bản ghi cần cho vụ việc, không toàn bộ database.
- Hạn chế truy cập và không cho dùng lại cho mục đích mới.
- Khi gỡ hold, chạy đánh giá retention lại; nếu không còn lý do giữ thì xử lý xóa theo policy.
- Kiểm tra bản sao liên quan; tránh phát tán nội dung trong ticket xử lý hold.

### 25.4. Test minh họa

~~~text
GIVEN a one-time verification code has expired
WHEN it is submitted
THEN it is not accepted even if asynchronous cleanup is pending

GIVEN shipping_address has no remaining retention justification
WHEN the lifecycle worker runs
THEN it is removed/restricted per approved policy
AND downstream copy status is tracked and verified

GIVEN backup snapshot predates a completed deletion
WHEN restore is tested
THEN deletion/restriction decisions are applied before normal access
AND old raw data is not re-exposed
~~~

### 25.5. Evidence cần thu

- Retention schedule đã duyệt, policy version và owner.
- Trigger mapping với trạng thái nghiệp vụ.
- Cấu hình TTL/job và quyền đọc/xóa.
- Kết quả test xóa, retry và quyền truy cập sau hết hạn.
- Dashboard backlog, deletion lag và ngoại lệ.
- Danh sách hệ thống/bản sao trong data map.
- Biên bản/ACK phù hợp từ bên nhận ngoài.
- Kết quả restore rehearsal và reconcile.
- Hồ sơ hold, release và quyết định xóa sau khi kết thúc.

## 26. Checklist triển khai Giới hạn thời gian lưu

- [ ] Có data inventory bao phủ **field, record, dataset, dẫn xuất và bản sao**.
- [ ] Mỗi asset có data category, sensitivity và owner.
- [ ] Mỗi mục đích giữ dữ liệu có lý do, căn cứ và phạm vi được xác định.
- [ ] Không chọn thời hạn chỉ dựa vào dung lượng rẻ hay mức classification.
- [ ] Retention trigger là sự kiện nghiệp vụ rõ, có timestamp và version.
- [ ] Đã đánh giá necessity và mức dữ liệu cần cho từng purpose còn hiệu lực.
- [ ] Có rule cho ACTIVE, LIMITED_USE, ARCHIVED, HELD và ELIGIBLE_FOR_DELETION.
- [ ] Có cơ chế chặn dùng dữ liệu sau expiration trước khi physical cleanup hoàn tất.
- [ ] Dữ liệu không cần được xóa, hạn chế hoặc biến đổi theo policy đã duyệt.
- [ ] Trường trong cùng row có thể có retention khác nhau; kiến trúc đã xem xét điều đó.
- [ ] TTL/cache/session không làm dữ liệu bị tái sử dụng sau khi hết hiệu lực.
- [ ] Event/queue/DLQ/CDC/replay không vô tình tái tạo dữ liệu đã xóa.
- [ ] Log và trace không chứa raw dữ liệu nhạy cảm không cần; có retention riêng.
- [ ] Backup có schedule, quyền restore và quy trình reconcile khi khôi phục.
- [ ] Immutable storage/legal hold có phạm vi, owner, review và release condition.
- [ ] Warehouse, aggregate và derived data có phân loại/retention đã review.
- [ ] Dữ liệu test, notebook và CI artifact có cleanup, ưu tiên synthetic.
- [ ] AI prompt, embedding, feature, training/evaluation dataset có purpose và vòng đời tương ứng.
- [ ] Bên thứ ba có quy định retention, xóa/trả/hạn chế và bằng chứng phù hợp.
- [ ] Deletion workflow có trạng thái, retry, idempotency, audit và kiểm chứng.
- [ ] Không chỉ ghi “đã gửi lệnh xóa”; cần biết kết quả ở từng đích trong phạm vi.
- [ ] Có đo over-retention, deletion lag, lỗi, exception và khả năng phục hồi.
- [ ] Có kiểm thử mốc thời gian, nhiều purpose, legal hold, backup restore và replay.
- [ ] Mọi thay đổi purpose, recipient, schema, dữ liệu dẫn xuất hoặc quy định đều kích hoạt review.
- [ ] Mọi ngoại lệ có người chịu trách nhiệm, lý do và mốc xem lại.
- [ ] Có hồ sơ chứng minh các kiểm soát đã được triển khai, không chỉ tồn tại trên giấy.

**Ghi nhớ:** **Giới hạn thời gian lưu** không phải việc thêm một TTL chung lên bảng dữ liệu. Đó là thiết kế **vòng đời theo purpose, field, sự kiện nghiệp vụ và điều kiện giữ hợp lệ**, kết hợp giảm bản rõ, hạn chế sử dụng, retention schedule và hành động xóa có thể xác minh. Dữ liệu chỉ thực sự được quản trị khi tổ chức biết **nó ở đâu, vì sao còn đó, ai được sử dụng, khi nào hết cần và liệu các bản sao/restore có tôn trọng quyết định lifecycle hay không**.
