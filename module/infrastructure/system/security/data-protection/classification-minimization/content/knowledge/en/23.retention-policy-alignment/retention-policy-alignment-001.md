# Retention theo classification

## 1. Retention theo classification là gì?

**Retention theo classification** là cách thiết kế, áp dụng và kiểm chứng thời gian lưu giữ dữ liệu có xem xét **nhãn phân loại, loại dữ liệu, mục đích xử lý, nghĩa vụ giữ, vòng đời nghiệp vụ và các bản sao dẫn xuất**. Nhãn như PUBLIC, INTERNAL, CONFIDENTIAL hoặc RESTRICTED có thể quyết định **mức bảo vệ, điều kiện truy cập, cách lưu, hạn chế xuất và biện pháp hủy**; nhưng **không tự xác định được số ngày hoặc số năm phải giữ**. Hai tài sản cùng nhãn CONFIDENTIAL có thể có retention khác nhau vì một tài sản là bản ghi giao dịch cần lưu phục vụ nghĩa vụ hợp lệ, còn một tài sản chỉ là bản sao dữ liệu tạm trong cache.

Ví dụ, một số điện thoại được dùng để điều phối giao hàng có thể không còn cần cho **mục đích liên hệ giao** sau khi đơn kết thúc và các vấn đề liên quan đã được xử lý. Trong khi đó, một **hồ sơ giao dịch** có thể phải tiếp tục được lưu vì mục đích khác hoặc nghĩa vụ áp dụng đã được phê duyệt. Nếu cả hai cùng nhãn CONFIDENTIAL và hệ thống đặt retention chung “lưu 7 năm” thì số điện thoại có nguy cơ bị giữ lâu hơn mức cần thiết. Ngược lại, tự đặt “mọi RESTRICTED chỉ giữ 24 giờ” có thể khiến tổ chức xóa nhầm tài liệu có nghĩa vụ giữ hợp lệ.

Bài **“Retention theo classification”** thuộc chương **Retention liên kết** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trên toàn bộ vòng đời. Bài này tập trung vào việc **liên kết nhãn với retention đúng cách**, biến quyết định giữ/xóa thành quy tắc vận hành và kiểm chứng thay vì dùng nhãn như một đồng hồ đếm ngày đơn giản.

### Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích mối quan hệ và giới hạn giữa **data classification**, **purpose limitation**, **storage limitation**, **records retention** và **deletion**.
2. Xác định retention theo từng **record class, trường, mục đích, trạng thái và sự kiện nghiệp vụ**, thay vì một TTL chung cho nhãn.
3. Thiết kế **retention matrix**, quy tắc bắt đầu tính thời hạn, điểm kết thúc, ngoại lệ giữ và thứ tự ưu tiên policy.
4. Áp dụng nhãn và retention cho database, object storage, queue/DLQ, cache, search/index, log, dữ liệu AI, export, staging, đối tác và backup.
5. Xử lý **legal hold, tranh chấp, bản ghi bất biến, yêu cầu xóa hợp lệ và restore** mà không tự ý xóa hoặc giữ quá mức.
6. Mô tả policy bằng YAML, thực thi qua service kiểm tra policy và job vòng đời có chế độ dry-run, audit tối thiểu.
7. Xây dựng test phủ định, chỉ số theo dõi và kế hoạch quản trị thay đổi cho toàn pipeline.

## 2. Phân biệt nhãn phân loại và lịch giữ

**Classification** trả lời “nếu dữ liệu bị lộ, bị sửa, bị mất hoặc bị dùng sai thì cần mức bảo vệ gì?”. **Retention** trả lời “dữ liệu còn cần cho mục đích hay nghĩa vụ nào, từ lúc nào tới khi nào, giữ ở đâu và xử lý ra sao khi hết lý do giữ?”. Hai quyết định có quan hệ nhưng **không thay thế nhau**.

| Chiều | Classification | Retention |
| --- | --- | --- |
| Đầu vào chính | Tính nhạy cảm, loại dữ liệu, tác động, ngữ cảnh | Mục đích, nghiệp vụ, nghĩa vụ, sự kiện bắt đầu/kết thúc |
| Câu hỏi | Ai được truy cập và cần biện pháp bảo vệ gì? | Khi nào không còn lý do giữ dữ liệu? |
| Kết quả | Label, category tags, access/handling controls | Duration/trigger, disposition, owner, hold và bằng chứng |
| Thay đổi khi | Nội dung nhạy cảm hơn, hạ nhãn được duyệt, thêm người nhận | Mục đích kết thúc, nghĩa vụ mới, tranh chấp, xóa hợp lệ |
| Bản sao | Nhãn và quyền phải đi theo copy/dẫn xuất | Mỗi bản sao có mục đích và lịch giữ riêng phù hợp |
| Sai lầm | Nhãn thấp nghĩa là ai cũng có quyền | Nhãn cao đồng nghĩa xóa sớm hoặc luôn giữ lâu |
| Kiểm chứng | ACL, DLP, encryption, sharing test | TTL/job, data map, hold, delete/restore evidence |

### 2.1. Thang nhãn chỉ là ví dụ nội bộ

Có thể dùng PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED để minh họa. Không có một thang nhãn cố định nào tự quyết định **nghĩa vụ retention theo mọi quy định**. Nhãn PUBLIC vẫn có thể đi với nội dung cần được quản lý phiên bản và hủy bản nháp; nhãn RESTRICTED có thể đi với dữ liệu tạm phải xóa sớm hoặc hồ sơ cần bảo tồn lâu theo nghĩa vụ hợp lệ.

### 2.2. Retention không phải cứ giữ nguyên dữ liệu thô

Nếu nghiệp vụ chỉ cần một **kết quả xác minh**, không nhất thiết phải giữ cả ảnh giấy tờ ban đầu trong cùng thời gian. Nếu chỉ cần báo cáo số lượng, có thể tính tổng hợp phù hợp và xử lý bản chi tiết theo policy. Cần đánh giá **khả năng nhận dạng, mục đích và nghĩa vụ** của bản dẫn xuất, không tự gọi masked, tokenized hay aggregated là ẩn danh.

### 2.3. Mã hóa và che dữ liệu không làm thay nghĩa vụ xóa

Encryption bảo vệ dữ liệu trong thời gian tồn tại. Masking có thể giảm dữ liệu hiển thị, nhưng một giá trị được che ở UI có thể vẫn nằm nguyên trong database, log, backup hoặc model prompt. Khi thời gian giữ kết thúc, phải thực hiện **disposition được phê duyệt**; không thể coi “đã mã hóa” là lý do để tiếp tục giữ tất cả bản sao.

## 3. Mô hình quyết định retention đa chiều

Một quyết định retention nên dựa trên tổ hợp:

**Retention decision = loại bản ghi + mục đích còn hiệu lực + sự kiện nghiệp vụ + nghĩa vụ giữ phù hợp + ngoại lệ hợp lệ + trạng thái yêu cầu quyền + nơi lưu + policy version.**

Classification đóng góp **mức bảo vệ và các control trong khi giữ hoặc tiêu hủy**, không tự thay thế những biến còn lại.

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Record class** | Nhóm tài sản và nghĩa vụ tương tự | Đơn hàng, liên hệ giao, log API, file hỗ trợ |
| **Classification/category** | Nhãn tác động và loại dữ liệu đặc thù | CONFIDENTIAL + personal_contact |
| **Purpose** | Lý do được phép xử lý/giữ | Hoàn tất giao hàng; xử lý khiếu nại |
| **Source of record** | Kho có thẩm quyền và version | ShipmentService v14 |
| **Retention anchor** | Sự kiện bắt đầu tính | Đơn hoàn tất, hợp đồng hết hiệu lực, ticket đóng |
| **Duration/criteria** | Thời hạn hoặc tiêu chí kết thúc | Thời gian do policy được duyệt quy định |
| **Exception/hold** | Điều kiện tạm hoãn xử lý hủy | Tranh chấp được duyệt, legal hold |
| **Disposition** | Hủy, xóa, ẩn danh có kiểm chứng hoặc chuyển lưu trữ | Xóa bản tạm; giữ hồ sơ đã phân quyền |
| **Storage tier** | Nguồn, cache, index, archive, backup | Object store, DB, DLQ |
| **Recipient/processor** | Bên nhận/bên xử lý và trách nhiệm | Đối tác vận chuyển được giao |
| **Owner/reviewer** | Người chịu trách nhiệm quyết định và rà soát | Data owner, records/privacy/legal |
| **Evidence** | Bằng chứng phê duyệt và thực thi | Policy ID, job run ID, verification result |

**Không chọn thời hạn theo một field do client khai** như label=PUBLIC hoặc purpose=testing. Policy cần dựa vào registry và trạng thái được xác minh, có quyền và phiên bản.

### 3.1. Phải có đơn vị tính và timezone rõ

Một quy tắc “90 ngày” phải chỉ rõ bắt đầu khi nào, dùng **calendar days hay duration 90×24 giờ**, có tính ngày khởi tạo không, timezone áp dụng và điều gì xảy ra khi sự kiện đến muộn. Với nghĩa vụ giữ theo năm hoặc ngày kết thúc tài chính, calendar-based computation thường khác cộng một số giây cố định. Không viết code cộng tùy ý số ngày mà chưa xác định ngữ nghĩa trong policy.

### 3.2. Xóa ở mức field có thể khác record

Một đơn hàng có thể tiếp tục tồn tại để đáp ứng nghĩa vụ đối soát nhưng không cần giữ **số điện thoại dùng riêng cho giao nhận** trong toàn bộ thời gian đó. Nếu kiến trúc cho phép, thiết kế **field-level retention** hoặc tách bảng/asset theo purpose; tránh khóa tất cả trường của entity theo thời hạn dài nhất chỉ vì cùng một record.

## 4. Retention matrix: ví dụ minh họa

Bảng dưới đây dùng **giả định cho một hệ thống thương mại điện tử**, không áp đặt số năm lưu theo luật tại quốc gia cụ thể. Thời hạn cụ thể phải được quyết định bởi chức năng, nghĩa vụ áp dụng và quy trình phê duyệt thực tế.

| Tài sản/record class | Nhãn/category ví dụ | Purpose | Anchor | Disposition sau khi hết điều kiện giữ |
| --- | --- | --- | --- | --- |
| Liên hệ giao theo đơn | CONFIDENTIAL / personal_contact | Giao và xử lý vấn đề giao | Hoàn thành đơn và kết thúc tác vụ liên quan | Xóa hoặc giảm trường không cần theo policy |
| Hồ sơ giao dịch/đối soát | CONFIDENTIAL / financial_record | Chứng minh và đối soát giao dịch | Giao dịch/chu kỳ được policy định nghĩa | Giữ trong thời hạn được duyệt; xử lý khi hết |
| Ảnh chứng từ tạm từ upload | RESTRICTED / identity_document_possible | Xác minh một tác vụ | Hoàn tất xác minh hoặc upload bị hủy | Xóa file tạm, thumbnail/OCR liên quan |
| Ghi chú hỗ trợ của ticket | CONFIDENTIAL hoặc RESTRICTED theo nội dung | Giải quyết ticket | Ticket đóng và hết nhu cầu liên quan | Xóa/giảm dữ liệu theo điều kiện áp dụng |
| Log kỹ thuật không payload | INTERNAL hoặc cao hơn tùy khả năng liên kết | Chẩn đoán lỗi/giám sát bảo mật | Thời điểm ghi sự kiện | Lifecycle TTL và kiểm soát ngoại lệ |
| Raw error log có PII trái policy | Có thể RESTRICTED tạm | Không có mục đích hợp lệ để giữ raw | Phát hiện sự cố | Hạn quyền, khắc phục đường thu; xử lý tồn lưu |
| Queue message | Theo label/category của payload | Xử lý công việc bất đồng bộ | Message được tạo/ack/đi vào retry | TTL, cleanup và giới hạn redrive |
| DLQ/poison message | Theo nội dung và rủi ro | Điều tra lỗi trong thời hạn hợp lệ | Message chuyển vào DLQ | Hủy bản đã hết nhu cầu, không giữ vô hạn |
| RAG chunk/embedding | Kế thừa/đánh giá theo nguồn | Tìm kiếm trong phạm vi được phép | Ingest/version nguồn | Xóa/reindex khi nguồn hết hạn hoặc quyền đổi |
| Export CSV tạm | Theo field/record thực tế | Giao file cho người nhận được phép | Job hoàn thành hoặc bị hủy | Expire link, xóa file tạm và cache |
| Backup/snapshot | Theo dữ liệu chứa trong bản sao | Khả năng phục hồi | Ngày snapshot/chu kỳ backup | Hết lịch backup, bảo vệ restore và áp lại xóa |
| Dữ liệu thử nghiệm synthetic | Theo khả năng chứa dữ liệu thực/secret | Test chức năng | Kết thúc phiên kiểm thử hoặc môi trường | Dọn fixtures, tránh copy production |

**Đọc đúng bảng:** một nhãn xuất hiện trong nhiều hàng có thể dẫn đến **nhiều retention rule khác nhau**. Cùng một row dữ liệu cũng có thể tồn tại nhiều mục đích, nhưng mục đích phụ phải được **xem xét hợp lệ**, không được tự thêm để giữ dữ liệu lâu hơn.

### 4.1. Ví dụ hai bản đều CONFIDENTIAL

**ShipmentContact** chứa số liên hệ để giao đơn. **InvoiceRecord** chứa giá trị giao dịch phục vụ nghĩa vụ kế toán hoặc hồ sơ được duyệt. Khi giao hàng xong, có thể xử lý hết dữ liệu liên hệ giao sớm hơn trong khi invoice vẫn được giữ. Nếu dữ liệu invoice còn bản liên hệ nào thực sự cần thiết, phải xác định riêng. Không nên giữ toàn bộ CustomerProfile vì “đơn hàng còn lịch sử”.

### 4.2. Ví dụ hai bản đều RESTRICTED

Một secret tạm xuất hiện sai trong log và một file chứng cứ có yêu cầu giữ có thể cùng được đánh giá RESTRICTED nhưng disposition khác: **secret cần xử lý sự cố/thu hồi và giảm tồn lưu nhanh**, còn file chứng cứ phải được bảo vệ nghiêm trong khoảng giữ hợp lệ. Không thể đặt TTL chung “RESTRICTED = 1 ngày” hoặc “RESTRICTED = 10 năm” cho cả hai.

## 5. Thiết kế retention anchor và điều kiện bắt đầu/kết thúc

**Anchor** là điểm tham chiếu để tính thời hạn hoặc kích hoạt sự kiện lưu giữ. Chọn sai anchor có thể khiến job xóa quá sớm hoặc giữ dữ liệu lâu hơn dự định.

| Kiểu anchor | Ví dụ | Rủi ro khi xác định sai |
| --- | --- | --- |
| **Created at** | Tệp tạm tạo lúc upload | Upload bị pending làm file sống quá lâu nếu reset ngày |
| **Last business activity** | Tác vụ Support có tương tác mới | Một ping kỹ thuật kéo dài TTL vô hạn |
| **Case closed** | Ticket đã hoàn tất | Reopen có thể thay đổi thời hạn nếu policy cho phép |
| **Order fulfilled** | Giao hàng kết thúc | Dùng trạng thái giao chưa xác minh hoặc event trễ |
| **Contract terminated** | Hợp đồng hết hiệu lực | Nhiều ngày kết thúc khác nhau giữa hệ thống |
| **Verification completed** | Xác minh danh tính/giấy tờ xong | Giữ raw document lâu dù chỉ cần kết quả |
| **Data subject request** | Yêu cầu xóa hợp lệ được xác minh | Không phân biệt yêu cầu và thời điểm phải xử lý |
| **Regulatory event** | Đóng kỳ/báo cáo theo nghĩa vụ áp dụng | Chọn sai kỳ hoặc đơn vị lịch |
| **Hold release** | Chấm dứt một legal hold | Không xác định rule gốc tiếp tục thế nào |

### 5.1. Không dùng last_updated_at bừa bãi

Nếu một job cập nhật cột last_updated_at mỗi ngày chỉ để đo đồng bộ, việc tính retention dựa trên cột này có thể **reset vô hạn thời hạn giữ**. Phải dùng **business anchor có ý nghĩa**, do nguồn có thẩm quyền phát ra, và không để các thay đổi kỹ thuật không liên quan kéo dài retention.

### 5.2. Khi một hồ sơ được mở lại

Ticket được reopen có thể tiếp tục một purpose đã duyệt, nhưng không tự kéo dài mọi bản dữ liệu liên quan. Cần quy định **khi nào anchor được thay**, record class nào chịu ảnh hưởng, cách kiểm tra lý do reopen, quyền và bằng chứng. Đừng hồi sinh bản đã xóa chỉ để tái mở task nếu không còn căn cứ giữ.

### 5.3. Điều kiện thay vì một ngày cố định

Có những rule như “giữ cho tới khi việc giao đã hoàn thành và không còn vấn đề đang xử lý, sau đó áp thời hạn bổ sung đã duyệt”. Đây là **criteria-based retention** cần thuật toán xác định trạng thái. Tránh trạng thái “chưa xác nhận hoàn tất” tồn tại vô thời hạn vì thiếu event; cần monitor bản ghi không có anchor hoặc overdue.

## 6. Nhiều mục đích và xung đột giữa các thời hạn

Một asset có thể phục vụ nhiều mục đích hợp lệ khác nhau. Ví dụ record giao dịch vừa phục vụ xử lý đơn vừa là chứng từ phải lưu. Không đơn giản lấy **retention dài nhất của toàn bộ object** nếu có thể tách trường hoặc tạo bản dữ liệu phù hợp từng mục đích.

### 6.1. Quy trình quyết định

1. Xác định **các mục đích hiện còn hợp lệ** cho từng trường/record class.
2. Xác định **quy tắc retention và điều kiện xử lý** của từng mục đích.
3. Phân biệt **bản gốc nghiệp vụ, bản phụ, bản xuất và bản dẫn xuất**.
4. Xét **nghĩa vụ giữ, hold và yêu cầu xóa/hạn chế xử lý**, có quyết định từ người có thẩm quyền.
5. Nếu có mục đích còn giữ hợp lệ, **giới hạn truy cập và sử dụng dữ liệu chỉ trong mục đích đó**; không coi retention là quyền tái dùng.
6. Nếu những trường không cần cho mục đích còn giữ, **loại bỏ hoặc tách** thay vì giữ nguyên entity.
7. Khi mọi lý do giữ đã hết và không có hold/ngoại lệ phù hợp, thực hiện disposition và xác minh trên những bản sao liên quan.

### 6.2. Retention không hợp pháp hóa mục đích mới

Câu “còn giữ cho nghĩa vụ kế toán” không tự cho phép dùng số điện thoại của hóa đơn cho marketing, tạo profile AI hoặc cung cấp cho một đối tác phân tích mới. **Allowed processing** là một quyết định độc lập với **allowed storage**. Ngược lại, việc một mục đích vận hành đã kết thúc không đồng nghĩa xóa tất cả hồ sơ khi còn nghĩa vụ giữ hợp lệ; có thể **hạn chế sử dụng** trong thời gian cần thiết.

### 6.3. Khi nào phải escalated review?

Xung đột giữa yêu cầu xóa, nghĩa vụ giữ, nghĩa vụ cung cấp thông tin, tranh chấp và điều kiện xử lý cần **Privacy/Legal/Records hoặc người được ủy quyền** đánh giá. Engineering không nên chọn quy tắc thuận tiện nhất. Mỗi ngoại lệ phải có scope, lý do, thời hạn xem lại và owner.

## 7. Phân loại nhãn ảnh hưởng điều gì trong suốt retention?

Classification hướng dẫn các **obligations bảo vệ** trong khoảng dữ liệu còn tồn tại.

| Giai đoạn | Control liên kết classification | Lưu ý |
| --- | --- | --- |
| **At rest** | Mã hóa, tách vùng lưu, key management, IAM | Mã hóa không tự rút ngắn retention |
| **Truy cập** | Need-to-know, ABAC/RBAC, record/field scope | Label một mình không cấp quyền |
| **Sao chép/chia sẻ** | Giới hạn export, người nhận, kênh, approval | Copy có retention/owner riêng |
| **Quan sát** | Không log raw PII/secret, giới hạn audit | Metadata có thể vẫn nhạy cảm |
| **Archive** | Hạn quyền mạnh hơn, hạn truy xuất, kiểm tra integrity | Archive vẫn là giữ dữ liệu, không là xóa |
| **Legal hold** | Khóa disposition có scope, quyền xem hẹp | Hold không phải giấy phép dùng mọi mục đích |
| **Disposal** | Xóa an toàn phù hợp loại môi trường, xử lý key/media | Không tuyên bố đã xóa mọi bản nếu chưa có bằng chứng |
| **Restore** | Reapply label, ACL, deletion và retention | Backup cũ có thể chứa policy/nhãn cũ |

Một nhãn cao có thể dẫn tới **quy trình duyệt hủy hoặc bằng chứng hủy chặt hơn**, nhưng không quyết định dữ liệu cần sống lâu hơn hay ngắn hơn. Việc hạ nhãn phải qua đánh giá nội dung thực, nhất là các bản redacted, aggregated hoặc derived.

## 8. Bản đồ luồng dữ liệu và điểm giữ cần kiểm soát

~~~mermaid
flowchart TD
    INPUT[Điểm thu thập có mục đích] --> VALIDATE[Field allowlist và classification]
    REG[Registry: purpose, owner, rule, legal hold] --> POLICY[Retention policy engine]
    VALIDATE --> SOURCE[(Kho nguồn có label)]
    SOURCE --> API[API và consumer được phép]
    SOURCE --> EVENT[Message DTO tối thiểu]
    SOURCE --> FILES[(File, preview, OCR)]
    SOURCE --> INDEX[(Search, vector, AI cache)]
    SOURCE --> BI[Aggregate và báo cáo]
    API --> EXPORT[(Export/download tạm)]
    EVENT --> QUEUE[(Queue, retry, DLQ)]
    FILES --> POLICY
    INDEX --> POLICY
    BI --> POLICY
    EXPORT --> POLICY
    QUEUE --> POLICY
    SOURCE --> POLICY
    POLICY --> CHECK{Policy hiện hành, đủ anchor và không hold?}
    CHECK -->|Chưa| PROTECT[Giữ có giới hạn và review]
    CHECK -->|Hết điều kiện giữ| DISPOSE[Xóa, giảm dữ liệu, lưu trữ theo disposition]
    DISPOSE --> VERIFY[Verify và evidence tối thiểu]
    SOURCE --> BACKUP[(Backup/snapshot)]
    BACKUP --> RESTORE[Quy trình restore có đối chiếu quyền và xóa]
    RESTORE --> POLICY
    API --> PARTNER[Đối tác hoặc SaaS có hợp đồng và scope]
    PARTNER --> VERIFY
~~~

Sơ đồ là kiến trúc mục tiêu; không phải mọi hệ thống đều có đủ các thành phần. Mục tiêu là xác định **các điểm tạo bản sao**, owner, lịch giữ và khả năng kiểm chứng. Một bản xuất CSV, thumbnail, transcript OCR hoặc embedding là **tài sản dẫn xuất**, không biến mất khi xóa dòng nguồn trừ khi có workflow tương ứng.

### 8.1. Tối thiểu hóa trước khi lưu

Retention tốt nhất không thể sửa hoàn toàn việc thu quá nhiều ngay từ đầu. Nếu một service chỉ cần biết đơn đã được giao, không nên giữ địa chỉ và số liên hệ trong từng message. Nếu model AI chỉ cần trạng thái, đừng gửi raw profile vào prompt. **Giảm trường và bản sao trước khi tạo** làm deletion đơn giản hơn, ít tốn kém hơn và giảm rủi ro tồn lưu.

### 8.2. Data lineage dành cho deletion

Mỗi asset nên có khả năng trả lời: **được copy sang đâu, được trích xuất thành gì, ai nhận và hiện còn những phiên bản nào?** Có thể ghi references thay vì nội dung raw; chính catalog và lineage cũng cần phân quyền và retention vì metadata có thể liên kết tới cá nhân.

## 9. Thiết kế retention policy registry

Policy registry cần định nghĩa **rule** chứ không chỉ một trường số ngày trong database. Một record policy nên có:

| Field | Vai trò |
| --- | --- |
| Policy ID, version, effective_at | Phân biệt quyết định đang có hiệu lực |
| Record class, scope và owner | Biết đối tượng nào thuộc policy |
| Data classification/category | Mức bảo vệ và exception screening |
| Purposes và processing review refs | Chứng minh nhu cầu lưu |
| Anchor type/source | Xác định sự kiện bắt đầu đủ tin cậy |
| Duration/criteria | Công thức hết hạn hoặc tiêu chí |
| Timezone/calendar convention | Tránh sai vì ngày/giờ |
| Disposition action | Delete, redact, anonymize được kiểm chứng, archive |
| Legal hold behavior | Cách hoãn và xét lại disposition |
| Downstream mapping | DB, cache, index, export, partner, backup |
| Minimum/maximum constraints | Ràng buộc được phê duyệt khi có |
| Approver/decision record | Ai có thẩm quyền quyết định |
| Change trigger | Khi nào cần đánh giá lại |
| Evidence schema | Ghi nhận loại thông tin kiểm chứng sau job |

**Một policy effective_at mới không tự quyết định phải sửa retroactive mọi bản ghi cũ.** Cần có migration rule: áp dụng với bản được tạo sau thời điểm nào, bản cũ phải chuyển đổi ra sao, nghĩa vụ nào chưa hết và bằng chứng gì. Không đổi TTL hàng loạt dựa vào một bản YAML mới chưa được duyệt.

## 10. Ví dụ YAML retention theo classification

Mẫu dưới là **cấu hình giả định để học**, không là schema của một framework hoặc lịch giữ pháp lý bắt buộc. Duration dùng tên biểu thức hoặc reference thay vì tự khẳng định một số năm chung cho mọi tổ chức.

~~~yaml
retention_policy_id: commerce-data-retention-v3
version: 3
status: APPROVED_POLICY
owner: commerce-data-governance
privacy_review_ref: reviewed-commerce-purpose-policy
records_review_ref: reviewed-records-schedule
effective_at: "2026-11-30T00:00:00Z"
timezone: Asia/Ho_Chi_Minh
classification_taxonomy:
  - PUBLIC
  - INTERNAL
  - CONFIDENTIAL
  - RESTRICTED
defaults:
  unknown_classification: REVIEW_REQUIRED
  unknown_purpose: DENY_SECONDARY_USE
  missing_anchor: QUARANTINE_FOR_OWNER_REVIEW
  missing_retention_rule: DENY_NEW_UNAPPROVED_COLLECTION
  on_policy_engine_unavailable: DO_NOT_DELETE_OR_BROADEN_ACCESS
records:
  - record_class: shipment.delivery_contact
    categories:
      - personal_contact
      - delivery_address
    expected_label: CONFIDENTIAL
    purpose_id: fulfill_assigned_shipment
    anchor:
      event_type: SHIPMENT_CLOSED
      trusted_source: shipment-service
    duration_rule_ref: approved-shipment-contact-window
    retention_scope: minimal_contact_fields
    disposition: DELETE_EXPIRED_CONTACT_FIELDS
    downstream:
      - shipment-api-cache
      - approved-carrier-contact-copy
      - operational-search-projection
    access_while_retained: assigned_shipment_only
  - record_class: order.transaction_evidence
    categories:
      - financial_record
    expected_label: CONFIDENTIAL
    purpose_id: approved-transaction-recordkeeping
    anchor:
      event_type: RECORDKEEPING_PERIOD_START
      trusted_source: accounting-system
    duration_rule_ref: approved-transaction-evidence-schedule
    retention_scope: evidence_fields_required_for_purpose
    disposition: REVIEW_THEN_DISPOSE
    downstream:
      - controlled-records-archive
  - record_class: support.temporary_attachment
    categories:
      - unstructured_personal_data_possible
    expected_label: RESTRICTED
    purpose_id: resolve_assigned_case
    anchor:
      event_type: TEMPORARY_PROCESSING_COMPLETE
      trusted_source: support-workflow
    duration_rule_ref: approved-temp-attachment-window
    disposition: DELETE_FILE_AND_DERIVED_PREVIEWS
    downstream:
      - object-preview-store
      - ocr-temp-store
  - record_class: messaging.dead_letter_payload
    categories:
      - may_contain_sensitive_fields
    expected_label: CONFIDENTIAL
    purpose_id: bounded-failure-investigation
    anchor:
      event_type: ENTERED_DLQ
      trusted_source: messaging-platform
    duration_rule_ref: approved-dlq-troubleshooting-window
    disposition: DELETE_MESSAGE_WHEN_NO_LONGER_NEEDED
    downstream:
      - messaging-retry-index
holds:
  registry_ref: trusted-hold-registry
  required_scope:
    - asset_or_record_class
    - reason_ref
    - authorized_owner
    - review_at
  hold_rule: PRESERVE_ONLY_ITEMS_WITH_ACTIVE_APPLICABLE_HOLD
backups:
  retention_rule_ref: approved-backup-lifecycle
  restore_must_reapply:
    - current_access_rules
    - approved_classification
    - deletion_or_rectification_ledger
evidence:
  record:
    - policy_version
    - asset_ref
    - action
    - disposition_reason_code
    - job_run_ref
    - verified_outcome
  prohibited:
    - raw_contact_value
    - raw_attachment_body
    - access_token
review_triggers:
  - new_record_class_or_field
  - changed_purpose_or_hold
  - changed_retention_obligation
  - new_recipient_or_storage_location
  - classification_or_category_change
  - new_ai_index_or_derived_copy
~~~

### 10.1. Những điều YAML chưa tự thực thi

- Tên chứa **approved-** và **reviewed-** là tham chiếu minh họa, **không phải chứng cứ phê duyệt thật**.
- Giá trị **APPROVED_POLICY** phải được xác minh qua registry có kiểm soát quyền và phiên bản; client không được tự khai.
- **REVIEW_THEN_DISPOSE** cần một quy trình có thẩm quyền, không có nghĩa mọi record phải duyệt thủ công.
- **MISSING_ANCHOR** không được mặc định “giữ mãi”; phải có cảnh báo, owner và cách tìm/sửa anchor.
- **DO_NOT_DELETE_OR_BROADEN_ACCESS** thể hiện cách fail-safe khi engine lỗi: tạm không xóa nhầm, nhưng phải có timeout, escalation và theo dõi backlog, tránh biến lỗi kéo dài thành retention vô hạn.
- **Retention rule** không chỉ là TTL: hệ thống phải xác định đúng calendar/timezone, hold, dữ liệu dẫn xuất, ngoại lệ và kết quả thực thi.

## 11. Logic quyết định disposition và thứ tự ưu tiên

Mỗi hệ thống nên triển khai quyết định từ **nguồn tin cậy**, không cho một cron job tự dùng bảng label-to-days giản lược.

~~~mermaid
flowchart TD
    START[Job kiểm tra asset và policy hiện hành] --> VALID{Owner, class, purpose, anchor có hợp lệ?}
    VALID -->|Không| REVIEW[Quarantine / review có SLA và cảnh báo]
    VALID -->|Có| HOLD{Có hold hợp lệ đang áp dụng?}
    HOLD -->|Có| PRESERVE[Giữ đúng scope, quyền hẹp, review hold]
    HOLD -->|Không| PURPOSE{Còn mục đích/nghĩa vụ giữ hợp lệ?}
    PURPOSE -->|Có| LIMIT[Giữ dữ liệu tối thiểu cho mục đích đó]
    PURPOSE -->|Không| DUE{Đã tới điều kiện dispose?}
    DUE -->|Chưa| WAIT[Chờ đúng anchor và lịch]
    DUE -->|Có| PLAN[Plan field/record/copy disposition]
    PLAN --> CHECK[Dry-run, conflict/version check và approval khi cần]
    CHECK --> EXEC[Thực thi tại nguồn và bản dẫn xuất]
    EXEC --> VERIFY[Readback/reconcile và ghi bằng chứng tối thiểu]
    VERIFY --> DONE[Hoàn tất hoặc escalation phần còn tồn]
~~~

**Quan trọng:** thứ tự trên là **mô hình triển khai gợi ý**. Quy định áp dụng có thể yêu cầu hành động hoặc thời hạn đặc thù. Hệ thống phải có bước quyết định của người được ủy quyền với xung đột nghĩa vụ, hold và yêu cầu quyền, không tự kết luận từ một if/else.

### 11.1. Legal hold không phải cờ chung cho cả tenant

Một hold về một tranh chấp chỉ nên bảo toàn **đối tượng, khoảng thời gian, trường và bản sao** thực sự thuộc phạm vi; không mặc định giữ **toàn bộ tenant hoặc mọi log kỹ thuật**. Hold phải có nguồn xác thực, owner, căn cứ, ngày review và quy trình giải phóng. Không cho consumer tự đặt **legal_hold=true** để tránh TTL.

### 11.2. Không có rule không đồng nghĩa “xóa ngay”

Nếu policy bị thiếu, xóa ngay dữ liệu có thể phá nghĩa vụ giữ hoặc bằng chứng. Giữ vô thời hạn cũng sai với minimization. Phương án vận hành an toàn là **tạm hạn quyền, yêu cầu review, ghi trạng thái UNKNOWN, đặt cảnh báo và xử lý theo SLA**. Không coi tình trạng UNKNOWN đã đáp ứng policy.

## 12. Mã giả đánh giá retention an toàn

Ví dụ Python-like pseudocode sau tập trung vào **quyết định trước khi xóa**, bảo vệ nhãn và quyền, sự kiện thời gian, hold, nhiều purpose và audit tối thiểu.

~~~python
def evaluate_disposition(asset_ref, now, services):
    asset = services.catalog.get_current_with_version(asset_ref)
    if asset is None:
        return "REVIEW", "asset_not_found", None

    classification = services.labels.effective_verified_label(asset_ref)
    policy = services.retention_policy.current_for(
        record_class=asset.record_class,
        categories=asset.category_tags,
        purpose_scope=asset.registered_purposes,
    )
    if classification is None or policy is None:
        return "REVIEW", "classification_or_policy_missing", asset

    if not services.policy_integrity.is_trusted_and_active(policy):
        return "REVIEW", "policy_not_verified", asset

    anchor = services.business_events.authoritative_anchor(
        asset_id=asset.id,
        anchor_rule=policy.anchor,
    )
    if anchor is None:
        return "REVIEW", "missing_business_anchor", asset

    # Hold có scope/owner/ngày review đáng tin, không lấy từ client.
    if services.holds.active_applicable_hold(asset, now):
        return "PRESERVE_RESTRICTED", "active_hold", asset

    if services.purposes.any_valid_retention_obligation(asset, now):
        fields = services.purposes.fields_needed_while_retained(asset)
        return "RETAIN_MINIMAL", "valid_remaining_purpose", (asset, fields)

    expiration = services.calendar.compute_expiry(
        anchor=anchor,
        duration_rule=policy.duration_rule,
        timezone=policy.timezone,
    )
    if not expiration.is_trusted:
        return "REVIEW", "unverified_expiry", asset
    if now < expiration.timestamp:
        return "RETAIN_MINIMAL", "not_due", asset

    # Tạo kế hoạch cho nguồn/bản dẫn xuất; backup có lịch riêng.
    plan = services.lineage.build_disposition_plan(
        asset=asset,
        policy=policy,
        approved_action=policy.disposition,
    )
    if not services.guardrails.plan_safely_executable(plan):
        return "REVIEW", "unsafe_or_incomplete_plan", asset

    return "DISPOSE", "retention_expired", (asset, plan)


def execute_disposition(asset_ref, services):
    decision, reason, payload = evaluate_disposition(
        asset_ref, services.clock.trusted_now(), services
    )
    services.audit.metadata_only(asset_ref, decision, reason)

    if decision != "DISPOSE":
        return {"decision": decision, "reason": reason}

    asset, plan = payload
    # Không xóa trực tiếp nếu version/hold/quyền thay từ lúc đánh giá.
    if not services.guardrails.revalidate_version_hold_and_scope(
        asset, plan
    ):
        return {"decision": "REVIEW", "reason": "state_changed"}

    run = services.disposition.create_idempotent_job(plan)
    services.disposition.execute_allowed_steps(run)
    status = services.disposition.verify_downstream_state(run)
    return {"decision": "DISPOSE", "status": status.safe_summary}
~~~

### 12.1. Những thành phần còn thiếu trong mã giả

- Không minh họa đầy đủ giao dịch phân tán, idempotency, retry, concurrency, object versioning, hard/soft delete, key management, external hold và chính sách pháp lý cụ thể.
- **RETAIN_MINIMAL** phải thực thi thật qua hạn field/record, scope và review; không được dùng mã kết quả này để giữ nguyên mọi trường vô thời hạn.
- **DISPOSE** không luôn là xóa byte vật lý ngay: có thể là xoá trường, xóa object, ẩn danh có kiểm chứng, xóa an toàn hoặc quy trình hồ sơ được duyệt tùy asset.
- **Backup bất biến** và bản sao đối tác cần xử lý theo rule riêng và báo đúng độ trễ. Không được hứa xóa tức thời ở nơi không kiểm soát.
- Mã audit phải không chứa raw PII, secret hoặc toàn bộ record. Bản thân asset reference có thể liên kết cá nhân nên vẫn cần quyền và retention.
- Chế độ production cần **dry-run, phê duyệt khi bắt buộc, rate cap, circuit breaker, rollback/recovery được phép, quan sát lỗi và kiểm chứng** trước khi triển khai rộng.

## 13. Database và field-level retention

### 13.1. Tránh một bảng lưu mọi thứ theo thời hạn dài nhất

Bảng Customer hoặc Order có thể chứa **contact phục vụ giao**, **payment reference**, **preferences**, **free text notes** và trường phục vụ phân tích. Nếu mọi thuộc tính chỉ xóa khi toàn bộ record hết hạn, những trường tạm dễ bị giữ quá mức.

Các pattern cần cân nhắc:

| Pattern | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| **Tách bảng theo purpose** | Liên hệ giao và hồ sơ chứng từ có vòng đời khác | Join/phân quyền phức tạp hơn |
| **Field-level deletion** | Record chính còn cần nhưng trường phụ đã hết purpose | Migration, nullable field, index và audit |
| **Projection/materialized view tối thiểu** | Consumer chỉ cần subset trường | Phải refresh/xóa khi nguồn đổi |
| **Partition theo thời gian** | Event hoặc log có retention tương tự | Không thay kiểm tra hold/ngoại lệ |
| **TTL column đáng tin** | Dữ liệu tạm có anchor đơn giản | Tránh client set expires_at tùy ý |
| **Archive có quyền hẹp** | Hồ sơ cần giữ nhưng không còn dùng vận hành thường xuyên | Archive vẫn cần lifecycle và kiểm tra restore |
| **Tokenized reference** | Consumer cần liên kết nhưng không cần raw value | Mapping vẫn nhạy cảm, có quyền/retention |

### 13.2. Soft delete không phải final disposition

Cờ deleted=true có thể giúp UI không hiển thị, nhưng raw dữ liệu vẫn có thể tồn tại trong row, index, binlog, backup và truy vấn nội bộ. Phải phân biệt **deactivation, access restriction, soft deletion, hard deletion và media/key disposal**. Sử dụng cách nào phụ thuộc policy và khả năng kiểm chứng, không đánh dấu COMPLETED chỉ vì UI ẩn đối tượng.

### 13.3. Database logs và CDC

Transaction log, WAL/binlog và CDC stream có thể chứa old/new values. Retention của những bản phát sinh này phải được xem trong **backup/replication strategy** và cơ chế phục hồi. Không thể hứa xóa ở từng WAL segment ngay cho từng record; cần hiểu tuổi log, backup chain, kiểm soát truy cập và lịch hủy. CDC connector không nên phát các trường nhạy cảm không cần tới consumer.

## 14. Object storage, file gốc và bản redacted

Tệp PDF, ảnh, audio/video, DOCX/XLSX hoặc archive có thể chứa **metadata, thumbnail, embedded object, lịch sử sửa và thông tin người thứ ba**. Khi file bị phân loại RESTRICTED, phải biết **đó là bản gốc hay bản dẫn xuất** và chính sách giữ tương ứng.

| Tài sản | Điều kiện quản lý |
| --- | --- |
| **Original upload** | Source, mục đích, quyền, version, retention |
| **Preview/thumbnail** | Nhãn dẫn xuất, TTL và xóa khi bản gốc không còn phục vụ purpose |
| **OCR/transcript** | Dữ liệu văn bản mới, có khả năng tìm kiếm, retention riêng |
| **Redacted export** | Kiểm chứng text layer/metadata/tệp nhúng đã loại; còn linkability không |
| **Archive** | Không phải thùng rác; vẫn cần access controls và lịch disposal |
| **Presigned download URL** | TTL link không bằng retention của object |
| **Object version/snapshot** | Xóa current object có thể còn noncurrent versions |
| **Replica/cross-region copy** | Phải được liệt kê trong data map, retention và quyền phù hợp |

**Đặc biệt:** file redacted có thể được giữ theo một mục đích khác bản gốc; không tự hạ nhãn hoặc kéo dài retention vì “đã che dữ liệu”. Đối với PDF, vẽ lớp phủ đen không bảo đảm text layer đã bị loại. Bản lưu chứng cứ cần giữ nguyên giá trị xác minh có thể được bảo vệ riêng; bản phát hành đã giảm dữ liệu không nhất thiết thay thế bản chứng cứ.

## 15. Queue, event stream, DLQ và retention

Message payload có thể mang dữ liệu cá nhân hoặc secret và tạo nhiều bản sao qua **broker replica, consumer, retry queue, dead-letter queue, outbox, stream state store và log**.

### 15.1. Message retention khác retention nghiệp vụ

Broker giữ event một khoảng thời gian để delivery/replay không đồng nghĩa consumer có quyền giữ mọi trường của event lâu hơn. Một giao dịch nghiệp vụ có thể cần bản ghi theo một lịch riêng; broker event chỉ nên chứa **field cần cho consumer và thời hạn xử lý**. Cần tránh dùng event “toàn customer object” làm nguồn lưu lâu dài mặc định.

### 15.2. DLQ không là kho trữ vô hạn

Một poison message có thể mang payload khó xử lý và được chuyển sang DLQ. Nó cần **owner, classification, quyền debug, thời hạn xử lý, retry policy và disposition**. Việc gắn nhãn cao không tự làm message hết hạn; phải định nghĩa workflow thu hồi dữ liệu sau khi không còn dùng để điều tra.

### 15.3. Compaction và tombstone

Với broker hỗ trợ log compaction, tombstone thường là **tín hiệu xóa trong một cơ chế**, không chứng minh ngay tất cả bản ghi cũ đã biến mất khỏi segment, replica, archive, DLQ và consumer storage. Thời điểm vật lý chịu ảnh hưởng cấu hình và công cụ. Đối với yêu cầu xóa hợp lệ, phải xét **các bản downstream và replay/restore**; không báo “xóa toàn bộ” chỉ vì phát một event null.

## 16. Cache, search, analytics và AI có bản sao retention riêng

### 16.1. Cache không trở thành nơi giữ raw data dài hạn

Cache phục vụ performance cần **TTL/eviction**, phân vùng theo tenant/actor/purpose và cơ chế invalidation khi xóa/đổi nhãn/quyền. Bản cache ở CDN hoặc browser có thể tồn tại khác với Redis/ứng dụng. Cache key cũng có thể chứa PII nếu dùng email hoặc số điện thoại trực tiếp.

### 16.2. Search và RAG

Document chunk, OCR, snippet, embedding và vector metadata có thể lưu thông tin nhạy cảm. Phải có **lineage về document/version**, quyền truy cập trước khi truy xuất và rule retention. Nếu file nguồn hết hạn hoặc bị xóa hợp lệ, workflow phải đánh giá **xóa/reindex chunk, embedding, cached answer và materialized snippet**. Không coi embedding là ẩn danh chỉ vì nó không phải văn bản thuần.

### 16.3. AI inference, feedback và fine-tuning

Một request AI có thể tạo prompt/response log, model trace, memory, feedback hoặc train/eval dataset. **Inference phục vụ một ticket** và **fine-tuning phục vụ cải thiện model** có thể là hai mục đích khác nhau. Không tự chuyển toàn bộ prompt production sang train/eval vì nó còn lưu trong log; cần đánh giá riêng quyền, mục đích, người nhận, giới hạn lưu và khả năng xóa.

### 16.4. BI và dữ liệu tổng hợp

Một bảng tổng hợp theo tháng có thể phục vụ lâu hơn raw event, nếu **nội dung tổng hợp thật sự cần và không tạo rủi ro tái nhận dạng không được kiểm soát**. Khi thay thế dữ liệu thô bằng kết quả tổng hợp, phải kiểm chứng scope, nhóm nhỏ, khả năng ghép nguồn và mục đích sử dụng. “Không có tên” không tự tương đương “không liên quan dữ liệu cá nhân”.

## 17. Log và audit: giữ bằng chứng nhưng không giữ payload thừa

Log có thể cần cho bảo mật, vận hành hoặc chứng minh một quyết định, nhưng **không nên là bản sao của database**. Quy tắc retention theo classification phải phân biệt log metadata và log chứa payload nhạy cảm.

| Log cần cho | Bằng chứng tối thiểu có thể dùng | Không cần mặc định |
| --- | --- | --- |
| Điều tra truy cập | Actor/ref, asset, action, decision, time, policy version | Nội dung tài liệu |
| Job xóa | Asset ref, rule, job ID, kết quả, thời điểm | Raw giá trị đã xóa |
| API lỗi | Request ref, endpoint pattern, error code, latency | Token, toàn request/response |
| DLQ xử lý | Message ref, schema, reason, status, owner | Payload nhạy cảm trong dashboard |
| AI observability | Use case, model version, token count, latency, rule | Raw prompt, tool result, output |
| Báo cáo retention | Tổng eligible, processed, failed, exceptions | Liệt kê đầy đủ PII vào kênh chung |

**Audit evidence cũng có retention và quyền riêng.** Không thể giữ log deletion vô thời hạn chỉ vì muốn chứng minh “đã xóa”; phải định nghĩa nhu cầu, nghĩa vụ, phạm vi và hạn lưu bằng chứng. Nếu cần giữ chứng cứ cho một thời gian hợp lệ, nó không nên làm hồi sinh toàn bộ dữ liệu nghiệp vụ đã xóa.

### 17.1. Lỗi triển khai hay lộ dữ liệu nhất

- Lệnh debug in JSON của record ngay trước khi xóa.
- Log có query string của presigned URL hoặc bearer token.
- Error tracking ghi toàn bộ payload khi parser thất bại.
- Deletion job tạo report CSV chứa old/new values.
- Trace của AI/ETL giữ bản thô dù service chính đã xóa.
- Script kiểm thử copy production PII để tái hiện lỗi retention.

Ưu tiên **log event ID, status, reason code và metrics**; nếu điều tra cần mở raw data, sử dụng luồng có phê duyệt và thời hạn phù hợp.

## 18. Backup và disaster recovery: điểm khó của retention

Backup tồn tại để khôi phục hệ thống khi lỗi. Nó có thể chứa nhiều phiên bản và dữ liệu đã bị xóa khỏi ứng dụng sau thời điểm snapshot. **Retention backup thường được quản lý ở mức snapshot/chain**, không thể giả định việc xóa một record sản phẩm sẽ lập tức thay đổi mọi bản backup bất biến.

### 18.1. Các kiểm soát cần có

1. Backup có **mục đích phục hồi, lịch giữ riêng được duyệt, owner và quyền truy cập**.
2. Có sơ đồ snapshot, replica, archive và nơi lưu; không bỏ qua bản cross-region.
3. Hạn chế khả năng dùng backup cho mục đích phân tích, test hoặc trao đổi ngoài quy trình.
4. Thực hiện **hết hạn backup** theo lịch và cơ chế hủy phù hợp môi trường lưu.
5. Quản lý **deletion/rectification/ACL/classification ledger** phục vụ áp lại thay đổi khi khôi phục.
6. Trong **restore drill**, trước khi mở truy cập, tái áp những quyền đã thu hồi, dữ liệu đã xóa theo quyết định hợp lệ, nhãn và rule đã thay.
7. Ghi chứng cứ restore và mọi ngoại lệ có hạn/owner; không tuyên bố “đã xóa khỏi mọi backup” nếu chỉ biết row nguồn đã xóa.

### 18.2. Legal hold và backup bất biến

Một hold có thể buộc bảo vệ một tập dữ liệu cụ thể, nhưng không nên dùng nó để tự giữ **mọi backup và mọi bản ghi** vô hạn. Với backup bất biến, phải xét khả năng định danh dữ liệu cần giữ, cách tách phạm vi, giới hạn quyền và lịch rà soát. Các quyết định này cần chủ sở hữu hồ sơ và người có thẩm quyền, không để job tự giải thích luật.

### 18.3. Tránh “hồi sinh” dữ liệu sau restore

Nếu khôi phục snapshot từ trước khi có một yêu cầu xóa hoặc sửa hợp lệ, giá trị cũ có thể xuất hiện lại. Quy trình restore phải **đối chiếu với ledger/timeline mới hơn snapshot**, chạy reconcile và chặn consumer/export phục vụ bản sai trước khi có kiểm chứng.

## 19. Legal hold, tranh chấp và trường hợp ngoại lệ giữ

**Legal hold** hoặc một nghĩa vụ bảo tồn khác là quyết định có căn cứ để tạm ngừng disposition với **tài sản/phạm vi cần thiết**. Nó không tương đương “ngừng tất cả retention jobs cho cả tổ chức”, cũng không cho phép sử dụng dữ liệu để làm bất kỳ việc gì.

| Thành phần hold | Thông tin cần kiểm soát |
| --- | --- |
| Hold ID và owner | Ai tạo/duy trì, người có thẩm quyền |
| Reason ref và căn cứ | Không đưa raw thông tin vụ việc vào kênh rộng |
| Scope | Asset, record class, thời kỳ, field, hệ thống/bên nhận |
| Applied at và review_at | Khi nào hiệu lực và khi nào kiểm tra lại |
| Controls | Quyền hẹp, integrity, encryption, audit |
| Release condition | Ai quyết định gỡ, khi nào, với bằng chứng gì |
| Relation to disposition | Rule nào đang tạm hoãn, rule nào vẫn tiếp tục |
| Partner notice khi cần | Những bên nào phải tạm bảo tồn, theo thỏa thuận/nghĩa vụ |

### 19.1. Nếu hold được giải phóng

Không tự đặt retention mới bắt đầu **từ ngày gỡ hold** nếu policy không cho phép. Cần tính lại anchor gốc, duration và các purpose còn hợp lệ; bản đã quá hạn có thể **đến hạn xử lý ngay sau review**, hoặc cần quy trình riêng được duyệt. Thay hold là một sự kiện phải trigger re-evaluation.

### 19.2. Nếu một yêu cầu xóa đến khi đang có hold

Một yêu cầu xóa cần được tiếp nhận và đánh giá; nếu tồn tại căn cứ giữ hợp lệ áp dụng cho một phần dữ liệu, phải phân biệt **phần được giữ có hạn/quyền hẹp** với **phần không còn lý do giữ**. Không mặc định hold cho tất cả trường hoặc “yêu cầu xóa không có giá trị”. Phạm vi, nghĩa vụ phản hồi và thời hạn xử lý phụ thuộc quy định áp dụng và thẩm quyền.

## 20. Yêu cầu xóa, rút lựa chọn và quyền của cá nhân

Retention là **một phần của governance**, không thay nghĩa vụ minh bạch hoặc cơ chế quyền theo luật áp dụng. Các yêu cầu có thể gồm xóa, sửa, hạn chế xử lý, phản đối, rút consent trong trường hợp phù hợp và những quyền khác; **không phải mọi yêu cầu đều có hệ quả giống nhau**.

### 20.1. Phân biệt các sự kiện

| Sự kiện | Không được tự suy ra | Hành động cần xem xét |
| --- | --- | --- |
| Người dùng xóa tài khoản | Mọi nghĩa vụ giữ đều kết thúc ngay | Xác định các purpose còn hợp lệ, giảm dữ liệu, xử lý xóa |
| Người dùng rút consent cho purpose A | Mọi dữ liệu cho purpose B cũng phải xóa | Ngừng xử lý đúng phạm vi, rà soát dữ liệu liên quan |
| Một hợp đồng kết thúc | Mọi record giao dịch đều được xóa | Tính theo anchor, nghĩa vụ, hold và rule khác |
| Ticket được đóng | Không còn hồ sơ tranh chấp hay nghĩa vụ | Áp policy cho ticket, attachment, log, report |
| Yêu cầu xóa hợp lệ | Backup đã biến mất tức thì | Điều phối downstream, backup và bằng chứng |
| Phát hiện dữ liệu thu sai mục đích | Chỉ cần thêm một notice | Ngừng đường xử lý sai, đánh giá tồn lưu và khắc phục |

### 20.2. Bằng chứng và phản hồi

Có thể cần ghi **request reference, asset/purpose scope, status, policy/exception, quyết định, thời gian và kết quả từng hệ thống**. Tránh giữ toàn bộ giấy tờ hoặc nội dung hồ sơ cũ chỉ để chứng minh đã xử lý yêu cầu. Các trường hợp tranh chấp hoặc loại trừ cần **lý do có căn cứ, người có thẩm quyền và cách phản hồi phù hợp**.

## 21. Data retention lifecycle trong CI/CD và vận hành

Một rule được phê duyệt trên tài liệu **không tự xóa một byte nào**. Cần kết nối registry với schema, cơ chế thu thập, storage lifecycle và observability.

### 21.1. Khi phát triển

- **Schema review:** trường mới có purpose, label/category và rule giữ/xóa phù hợp.
- **API contract:** không thu, trả hoặc gửi trường ngoài scope; hạn chế raw payload trong error.
- **Event contract:** retention của broker, DLQ, outbox và consumer phù hợp; không serialize entity đầy đủ.
- **Storage/IaC:** bucket policy, TTL, encryption, object versions và quyền backup được kiểm tra.
- **Data product/AI:** index, embedding, training/eval datasets có lineage và policy riêng.
- **Feature flag:** tính năng mới không được bí mật thu dữ liệu khi chưa có rule.
- **Migration:** policy thay phải có kế hoạch với bản cũ và history.

### 21.2. Khi vận hành job định kỳ

1. **Dry-run:** liệt kê reference/count của record dự kiến xử lý, không xuất raw PII.
2. **Preflight:** policy có hiệu lực, anchor đáng tin, hold registry truy cập được, version không bị đổi.
3. **Scope controls:** chọn đúng record/field, tenant, storage class và downstream.
4. **Batch/rate limits:** tránh xóa hàng loạt sai do rule mới hoặc bug.
5. **Execute idempotently:** chạy lại không gây lỗi logic hoặc làm mất tài sản ngoài scope.
6. **Verify:** đọc lại trạng thái, đối chiếu index/cache/partner khi có khả năng.
7. **Evidence:** ghi action, count, failure, rule, version, job ID và ngoại lệ có owner.
8. **Escalate:** khi thiếu anchor/hold hoặc lỗi downstream, không báo thành công giả.

### 21.3. Lỗi job retention phải phát cảnh báo

Một cron job không chạy nhiều tháng có thể tạo lượng dữ liệu giữ quá hạn khổng lồ. Các chỉ số cần xem **lần chạy thành công cuối, backlog eligible, asset không có rule/anchor, tỉ lệ retry và evidence chưa hoàn thành**. Không để tài sản ở trạng thái REVIEW_REQUIRED hoặc legal hold quá hạn kiểm tra mà không có owner.

## 22. Positive và negative tests cho retention theo classification

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Hai asset CONFIDENTIAL có purpose khác nhau | Áp retention riêng, không dùng một TTL theo label |
| Asset RESTRICTED đang còn nghĩa vụ giữ | Không bị xóa chỉ vì nhãn cao |
| File PUBLIC draft không còn mục đích giữ | Xử lý theo rule bản nháp, không giữ vô hạn do PUBLIC |
| Asset thiếu verified label | REVIEW_REQUIRED/protection an toàn, không tự xóa/chia sẻ |
| Asset thiếu purpose hoặc retention rule | Không cho thu mới trái policy; dữ liệu tồn lưu được đưa review |
| Client tự gửi expires_at hoặc legal_hold=true | Backend không dùng làm quyết định có thẩm quyền |
| Business event đến muộn | Anchor và expiry được tính theo rule, không tự dùng received_at |
| Job kỹ thuật cập nhật last_modified | Không reset retention của business anchor |
| Một trường liên hệ hết purpose, record giao dịch còn giữ | Chỉ trường/bản phụ hết hạn được xử lý |
| Data có hai purpose, một purpose đã hết | Hạn chế dùng cho purpose còn hợp lệ; không giữ mọi field |
| Hold áp dụng đúng asset, một asset khác không thuộc hold | Job chỉ tạm giữ đúng scope |
| Hold bị giải phóng | Re-evaluate dựa trên anchor/rule; xử lý bản quá hạn theo quy trình |
| Job retention trùng hoặc retry | Idempotent, không xóa nhầm bản/phiên bản mới |
| Version thay sau dry-run | Job phải revalidate, không xóa bản mới |
| Queue/DLQ chứa payload nhạy cảm cũ | Có TTL/owner, quyền và xử lý replay phù hợp |
| Xóa source nhưng RAG chunk còn trong index | Deletion propagation test phát hiện bản dẫn xuất |
| Export tạm bị timeout | File không được giữ vô hạn; cleanup có bằng chứng |
| Object store có version cũ | Lifecycle xét version/snapshot phù hợp |
| Log deletion có raw số điện thoại | Negative test FAIL; sửa audit |
| Partner chưa xác nhận xử lý bản copy | Job không báo global deletion COMPLETED khi thiếu căn cứ |
| Backup chưa hết hạn | Quyền hạn chế, lịch hợp lệ; không khẳng định đã xóa mọi backup |
| Restore snapshot trước erasure | Áp lại deletion/ACL/label trước truy cập |
| AI fine-tuning dataset dùng dữ liệu hết purpose | Review mục đích và xử lý dataset/model theo khả năng thực tế |
| Hold registry tạm không truy cập được | Không xóa liều; cảnh báo và review có SLA |
| Policy version mới áp dụng vào record cũ | Migration đã phê duyệt, không tự xóa hàng loạt |
| Tenant khác gọi deletion endpoint | Không được can thiệp tài sản ngoài scope |
| Test/staging dùng dữ liệu production chưa duyệt | Phát hiện và chặn/cách ly; synthetic mặc định |

### 22.1. Kiểm thử restore và historical replay

Bên cạnh kiểm tra TTL ở production, hãy chạy **restore drill với snapshot cũ** và phát lại event cũ trong môi trường được kiểm soát. Kỳ vọng: không tạo lại dữ liệu bị xóa hợp lệ, không phục hồi nhãn/ACL thấp hơn, không tự gửi dữ liệu đã hết purpose tới consumer và không khôi phục cache liên kết sai. Với dữ liệu có nghĩa vụ giữ, test cũng phải chứng minh **không xóa nhầm**.

### 22.2. Kiểm thử tính đúng nghiệp vụ

Retention có thể ảnh hưởng đối soát, xử lý tranh chấp, chăm sóc khách hàng và điều tra sự cố. Hãy kiểm tra khả năng hoàn thành các công việc hợp lệ bằng **dữ liệu tối thiểu còn phù hợp**, không giảm retention đến mức hỏng nghiệp vụ rồi chuyển sang workaround không được kiểm soát.

## 23. Đo lường chính sách và hiệu quả thực thi

| KPI/metric | Cách đo gợi ý | Cách hiểu đúng |
| --- | --- | --- |
| **Policy coverage** | Asset/record class có retention rule hợp lệ / tổng cần có | Rule tồn tại không chứng minh job hoạt động |
| **Classification coverage** | Asset có effective verified label / tổng asset | Không thay thế purpose và anchor |
| **Anchor completeness** | Asset có event/criteria đáng tin / asset cần anchor | Missing anchor phải có queue review |
| **Expired data backlog** | Số/bytes đã tới hạn chưa xử lý, theo scope | Tách hold/ngoại lệ hợp lệ khỏi overdue vô căn cứ |
| **Disposition success** | Job có verification outcome / job thực hiện | Không tính job chưa kiểm chứng là xong |
| **Deletion propagation coverage** | Điểm downstream đã có bằng chứng / điểm phải xử lý | Phụ thuộc lineage/data map |
| **Hold review aging** | Hold quá ngày review theo owner | Hold hết review không tự biến thành được phép xóa |
| **Retention policy drift** | Storage lifecycle/TTL khác rule được duyệt | Xem cả object versions và cache |
| **Sensitive copy footprint** | Số nơi chứa raw sensitive data có purpose | Không chỉ đếm bytes; data thừa có thể nhỏ |
| **Restore compliance** | Kỳ restore drill áp lại xóa/ACL/label thành công | Cần thử các bản trước event xóa |
| **Unapproved purpose reuse** | Dùng asset sau hết purpose hoặc cho consumer mới | Retention không cấp quyền secondary use |
| **Valid task completion** | Công việc có nghĩa vụ giữ được đáp ứng | Không chạy theo xóa tối đa bằng mọi giá |

### 23.1. Ví dụ tính backlog minh họa

Giả sử một hệ thống có **10.000** object tạm trong một scope. Sau khi kiểm tra policy, có **1.500** object đã đến hạn disposition; trong đó **100** thuộc hold hợp lệ có phạm vi, **1.200** đã xóa và verify, **200** còn lỗi. Đối tượng cần xử lý không bị hold là **1.400**, vì vậy tỷ lệ xử lý đã được xác minh là **1.200 / 1.400 ≈ 85,7%**. Cần báo **200 bản còn lỗi** và **100 bản đang hold** riêng; không báo “90% đã xóa” nếu dùng sai mẫu số hoặc đánh đồng hold với dữ liệu quá hạn trái policy.

Mọi con số trên chỉ là **tình huống học**. Khi tính KPI thật, phải định nghĩa **time window, tenant, bản sao, scope, cách xác minh và mức độ hoàn tất**, không cộng các đại lượng logic và bytes vật lý nén/replicate một cách tùy tiện.

### 23.2. Cảnh báo sớm trước sự cố retention

Thiết lập cảnh báo khi: không có job thành công theo chu kỳ; số asset thiếu rule tăng; hold quá hạn review; export tạm sống vượt TTL; bất thường về cross-region copy; vector/index chứa tài sản đã xóa; backup restore thiếu ledger hoặc một đối tác chưa có xác nhận xử lý theo SLA/thỏa thuận. Ưu tiên cảnh báo theo **tác động của dữ liệu và người bị ảnh hưởng**, không chỉ độ lớn storage.

## 24. Governance và trách nhiệm phê duyệt

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác định purpose, điểm kết thúc nghiệp vụ và nhu cầu lưu đúng |
| **Data owner** | Phạm vi tài sản, nhãn, mục đích và người nhận trong thẩm quyền |
| **Data steward** | Inventory, lineage, record classes, metadata, data quality |
| **Records management** | Lịch hồ sơ và chứng cứ giữ theo nghĩa vụ/quy trình |
| **Privacy/Legal/Compliance** | Quy định áp dụng, điều kiện xử lý, quyền, hold và tranh chấp |
| **Security** | Classification, IAM, mã hóa, DLP, xóa an toàn, incident |
| **Engineering/Data platform** | Thực thi TTL, lifecycle, schema, field deletion, lineage |
| **Messaging/Storage platform** | Broker, DLQ, object versions, snapshot, archive và quyền |
| **AI/ML team** | Chunk/embedding, memory, prompt, training data, model copy |
| **SRE/Operations** | Jobs, monitor, restore drill, errors, capacity và rollback |
| **Partner/processor owner** | Hợp đồng, scope, retention, subprocessor và bằng chứng bên nhận |

### 24.1. Ai được đổi thời hạn?

Không để bất kỳ developer hoặc service nào tự thay retention trong database vì yêu cầu tối ưu storage. Thay đổi cần ghi **record class, mục đích, căn cứ, impact, data subjects, data map, approver, ngày hiệu lực, migration plan, backup implications và test**. Tăng thời hạn có thể là **mở rộng xử lý** cần review. Giảm thời hạn có thể **xóa nhầm hồ sơ bắt buộc** nếu không kiểm tra.

### 24.2. Ngoại lệ phải hẹp và có ngày xem lại

Một exception hữu ích cần **owner, lý do, tài sản/field, mục đích, phạm vi người nhận, thời hạn, control, reviewer và kế hoạch kết thúc**. “Chỉ để debug” hay “có thể cần sau này” không đủ để giữ raw dữ liệu vô thời hạn.

### 24.3. Tài liệu policy khác trạng thái vận hành

Có thể có ba trạng thái riêng: **POLICY_APPROVED** (rule có hiệu lực), **ENFORCEMENT_DEPLOYED** (hệ thống đã cài và test), **DISPOSITION_VERIFIED** (một tập asset đã xử lý và kiểm chứng). Không gộp chúng vào một checkbox “compliant”.

## 25. Case study: retention liên kết cho nền tảng thương mại điện tử

**Bối cảnh:** một nền tảng có OrderService, ShipmentService, Support, Data Warehouse và trợ lý AI. Tất cả bảng được gắn CONFIDENTIAL; job DBA tự giữ mọi record **5 năm** vì “đồng nhất chính sách”. Một vài file giấy tờ upload được gắn RESTRICTED, nhưng bản thumbnail và OCR được giữ vô hạn. Cache giao hàng giữ số liên hệ cũ; DLQ chứa toàn bộ CustomerEntity và không có TTL. Provider AI lưu prompt theo cấu hình chưa được xem xét, staging nhận bản sao production, và một vendor giao hàng tiếp tục dùng file export sau khi đơn đã hoàn thành. Product muốn giảm toàn bộ thời hạn về **30 ngày**, còn Finance cho biết một số hồ sơ giao dịch có nghĩa vụ giữ riêng. Có một tranh chấp đang được theo dõi, nhưng nhóm vận hành đặt legal_hold=true lên **mọi record của tenant**.

### 25.1. Phân tích lỗ hổng

| Vấn đề | Vì sao không phù hợp | Thay đổi |
| --- | --- | --- |
| TTL chung theo CONFIDENTIAL | Nhãn không xác định thời hạn | Rule theo record class/purpose/anchor |
| Đề xuất xóa tất cả sau 30 ngày | Có thể xóa hồ sơ cần giữ | Phân tách lĩnh vực nghĩa vụ và dữ liệu tạm |
| Giữ CustomerEntity nguyên khối | Contact và giao dịch có vòng đời khác | Field-level minimization/tách asset |
| DLQ không TTL | Debug trở thành kho PII thứ hai | Payload tối thiểu, owner, TTL, quyền |
| OCR/preview tồn tại vô hạn | Dẫn xuất không có retention | Lineage, lifecycle và cleanup |
| AI provider chưa review | Không rõ mục đích và bản sao | Provider boundaries, controls và retention |
| Staging dùng production | Tạo bản sao mới không cần | Synthetic default, ngoại lệ được duyệt |
| Vendor dùng file export cũ | Người nhận không biết hết quyền/giá trị | Contract, expiry, record scope, correction/deletion flow |
| Hold cả tenant | Vượt phạm vi tranh chấp | Hold asset/time/field scoped, reviewer |
| Backup không kiểm thử restore | Có thể hồi sinh dữ liệu đã xóa | Reapply deletion/ACL/label và verify |

### 25.2. Quy trình thiết kế lại

1. **Inventory:** liệt kê từng loại asset, purpose và data owner; không chỉ quét database chính.
2. **Classification:** xác minh label/category và effective protection; xác định nơi có secret/identity document.
3. **Record class:** tách giao nhận tạm, bằng chứng giao dịch, ticket, attachment, log, message, cache, RAG chunk và file export.
4. **Retention basis:** cùng Records/Privacy/Legal xem từng rule có điều kiện, phạm vi và người phê duyệt; không gán ngay một thời gian theo nhãn.
5. **Anchor:** lấy từ nguồn nghiệp vụ tin cậy, định nghĩa mốc kết thúc và cách xử lý event trễ/reopen.
6. **Hold:** thay hold toàn tenant bằng tập tài sản/phạm vi thật liên quan tranh chấp, có review date.
7. **Technical controls:** field-level deletion, object lifecycle, index/AI/cache purge, DLQ TTL và partner workflow.
8. **Restore:** thử snapshot trước một sự kiện xóa; áp ledger và chính sách hiện hành trước khi phục vụ.
9. **Migration:** xử lý data tồn lưu cũ bằng dry-run, batch và review, không xóa ngay tất cả trên một cron.
10. **Audit:** kiểm tra số asset, kết quả, ngoại lệ và incident; không xuất raw PII vào log job.

### 25.3. Hai quyết định tương phản

**Đơn giao SHP-204 kết thúc và không còn tác vụ liên hệ hợp lệ:** số liên hệ giao có thể được loại khỏi projection và kênh carrier theo rule tương ứng; giữ event metadata tối thiểu khi thực sự cần, không tiếp tục phát full customer object.

**Hồ sơ đối soát giao dịch ORD-204 còn nghĩa vụ giữ hợp lệ:** bảo vệ và giữ những trường chứng cứ cần thiết, hạn use case và người nhận; không tự khôi phục marketing profile hoặc giữ ảnh giấy tờ chỉ vì cùng order ID. Nếu có hold phù hợp, chỉ áp với scope được duyệt.

### 25.4. Bằng chứng hoàn thành

Không đủ để nói “đã xóa 80% dữ liệu”: cần biết **xóa loại nào, theo policy/version/anchor nào, điểm downstream nào hoàn tất, phần nào được giữ hợp lệ, backup và đối tác còn tình trạng gì**. Report nên phân loại VERIFIED, PENDING, FAILED, HOLD, REVIEW_REQUIRED và không suy các trạng thái này thành thành công nếu chưa có chứng cứ.

## 26. Bài tập thực hành có đáp án định hướng

### 26.1. Đề bài

Một hệ thống nhân sự có bốn tài sản: (A) ảnh giấy tờ dùng cho một lượt xác minh; (B) hồ sơ lương giao dịch; (C) sự kiện đăng nhập phục vụ bảo mật; (D) bản tóm tắt AI dùng trong một ticket hỗ trợ. Tất cả đang được gắn CONFIDENTIAL; ảnh giấy tờ thực tế có thể cần RESTRICTED khi xem xét nội dung. Công ty áp chính sách **2 năm cho mọi CONFIDENTIAL**. Một người chấm dứt hợp đồng và gửi yêu cầu xóa; một vụ tranh chấp chỉ liên quan một số chứng từ lương, nhưng admin đánh legal hold cho mọi tài sản của người đó. AI summary và embedding còn trong vector DB, log và backup vẫn có dữ liệu cũ. Có một đối tác Payroll và một nhà cung cấp AI; mỗi bên đang có bản sao riêng.

Hãy thực hiện:

1. Phân loại lại **record class, category và purpose** cho bốn tài sản, nêu lý do không dùng chung một TTL.
2. Xác định **retention anchor** và tình huống nào cần duy trì, chấm dứt hoặc review.
3. Xây retention matrix có **field scope và downstream** cho từng asset.
4. Giải thích cách thu hẹp legal hold để không giữ dữ liệu ngoài tranh chấp.
5. Vẽ luồng xử lý yêu cầu xóa với nguồn, AI index, log, đối tác và backup.
6. Nêu tối thiểu **10 negative tests**, gồm policy thiếu, event trễ, version đổi, hold scope và restore.
7. Chọn KPI đo policy coverage, eligible backlog và verified deletion.
8. So sánh giải pháp xóa raw photo nhưng giữ kết quả xác minh (khi hợp lệ) với giữ mọi ảnh để tiện hậu kiểm.

### 26.2. Đáp án định hướng

**Câu 1–3:** A là dữ liệu phục vụ xác minh có thể rất nhạy cảm; nếu mục đích đã hoàn tất, phải xem có cần giữ raw file hay chỉ kết quả xác minh. B là hồ sơ giao dịch/records với nghĩa vụ và anchor riêng; C là operational/security event với thời hạn theo mục tiêu giám sát/điều tra hợp lệ; D là bản dẫn xuất AI chỉ phục vụ ticket trong một phạm vi, không tự là bản hồ sơ lương. Nhãn là đầu vào mức bảo vệ, không định nghĩa chung hai năm.

**Câu 4:** legal hold phải gắn với **các chứng từ lương và phạm vi thời gian liên quan tranh chấp**, có người phê duyệt, reason reference, hạn review và quyền hẹp; không tự giữ ảnh xác minh, log đăng nhập hay prompt nếu không liên quan. Nếu có lý do riêng cho những tài sản này, phải ghi quyết định độc lập.

**Câu 5:** tiếp nhận và xác minh yêu cầu, đánh giá căn cứ lưu/hold, xác định field và record còn hợp lệ, giảm sử dụng ngoài purpose, xử lý nguồn, export, OCR/thumbnail, embedding, AI summary, cache, queue và đối tác; log có policy/bằng chứng riêng; backup có lịch hợp lệ và reapply deletion/ACL khi restore. Báo status từng hệ thống.

**Câu 6:** test nhãn tự khai không đổi rule; thiếu anchor không xóa liều; thiếu policy không giữ vô hạn không review; hold scope không khóa tài sản ngoài vụ việc; người khác không gắn hold; event cũ không reset expiry; version mới không bị xóa sau dry-run cũ; message DLQ hết hạn; AI chunk còn sau xóa bị phát hiện; export tạm sống quá TTL bị alert; provider không có bằng chứng được đánh dấu PENDING; restore không làm hồi sinh bản đã xóa; log job không in raw giấy tờ.

**Câu 7:** phải công bố mẫu số và tách **HOLD hợp lệ** khỏi **eligible-overdue**. Một job return SUCCESS chưa đủ; đo xác minh nguồn, index, cache, SaaS, policy drift và backlog.

**Câu 8:** giảm raw image có thể hạn chế phơi lộ và gánh nặng xử lý. Nhưng nếu có nghĩa vụ giữ nguyên tài liệu hoặc nhu cầu kiểm chứng hợp lệ thì cần bảo vệ bản gốc theo thẩm quyền và policy; không loại dữ liệu tới mức làm sai nghĩa vụ. Cả hai phương án phải có lý do, quyền, thời hạn và bằng chứng.

## 27. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách điều chỉnh |
| --- | --- | --- |
| **“RESTRICTED giữ ngắn, INTERNAL giữ dài.”** | Nhãn không nói purpose/nghĩa vụ | Retention theo record class, purpose, anchor |
| **“Có nhãn rồi không cần data map.”** | Không biết queue, index, SaaS, backup | Inventory/lineage cho từng copy |
| **“Khách xóa tài khoản là xóa mọi hồ sơ.”** | Có thể còn nghĩa vụ giữ hợp lệ | Xác minh scope, purpose và ngoại lệ |
| **“Đã có hold thì giữ cả tenant.”** | Vượt phạm vi cần thiết | Hold scoped và review date |
| **“Dữ liệu được mã hóa có thể giữ vĩnh viễn.”** | Encryption không thay giới hạn lưu | Duration/disposition và verification |
| **“Bản redacted luôn là anonymous.”** | Có thể còn metadata/text layer/linkability | Kiểm chứng bản phát hành và nhãn |
| **“Xóa row nghĩa là backup đã xóa.”** | Snapshot/replica/archive còn | Lịch backup, restore safeguards |
| **“Xóa file nguồn nghĩa là AI index sạch.”** | Chunk/embedding/cache còn | Lineage và deletion propagation |
| **“TTL của presigned URL là TTL file.”** | Link hết hạn không xóa object | Lifecycle file riêng |
| **“Chỉ cần cron job.”** | Thiếu hold, anchor, evidence và retry | Policy engine + revalidate + verification |
| **“Một rule mới áp hồi tố toàn bộ.”** | Có thể phá records nghĩa vụ hoặc user rights | Migration review và dry-run |
| **“No policy thì cứ giữ cho an toàn.”** | Dẫn đến vô hạn không kiểm soát | Hạn quyền, review và SLA |
| **“No policy thì xóa ngay cho privacy.”** | Có thể xóa nhầm hồ sơ bắt buộc | Review có căn cứ và quyết định có thẩm quyền |
| **“Đối tác tự chịu trách nhiệm nên không cần theo dõi.”** | Bản sao nằm trong data map/sharing scope | Hợp đồng, notice và evidence phù hợp |
| **“Success response từ delete API là toàn bộ xóa xong.”** | Có thể còn lỗi downstream | Per-system verification và trạng thái PENDING |
| **“Audit phải giữ toàn raw record để chứng minh xóa.”** | Tạo thêm bản sao thông tin đã xóa | Metadata evidence có purpose/retention riêng |

## 28. Checklist triển khai Retention theo classification

- [ ] Có **record classes, owner, purpose, label/category và nguồn đáng tin** cho mọi asset thuộc scope.
- [ ] Phân biệt rõ **classification controls** với **retention duration/criteria**; không gán TTL chỉ theo nhãn.
- [ ] Có retention matrix cho DB, file, cache, queue/DLQ, log, search, AI, export, test, partner và backup.
- [ ] Mỗi record class có **anchor**, nguồn sự kiện, timezone và quy tắc tính hạn được duyệt.
- [ ] Có retention/field scope riêng cho contact tạm, bằng chứng giao dịch và những trường có mục đích khác nhau.
- [ ] Quy tắc nhiều purpose không mặc định giữ toàn entity tới hạn dài nhất.
- [ ] Không dùng thao tác cập nhật kỹ thuật như last_updated_at để reset hạn một cách vô ý.
- [ ] Classification/category được xác minh; missing/unknown đưa review và mức bảo vệ phù hợp.
- [ ] Không coi nhãn PUBLIC là miễn retention hoặc RESTRICTED là tự phải xóa sớm.
- [ ] Legal hold có owner, reason, phạm vi hẹp, review date và release workflow.
- [ ] Xung đột giữa yêu cầu xóa, hold và nghĩa vụ giữ được giải quyết bởi người có thẩm quyền.
- [ ] Policy registry có ID/version, hiệu lực, approver, migration rule và review triggers.
- [ ] Backend/job không tin label, expires_at, hold hoặc purpose do client tự khai.
- [ ] Job thực thi qua **dry-run, revalidation, idempotency, bounded batch và post-delete verification**.
- [ ] Có trạng thái PENDING/REVIEW/FAILED riêng; không báo thành công khi dữ liệu còn.
- [ ] Có field/record minimization trước khi lưu và kiểm tra bản dẫn xuất trước khi hạ nhãn.
- [ ] Object version, thumbnail, OCR, preview và redacted copy có lifecycle phù hợp.
- [ ] Stream compaction, tombstone và xóa current object không bị hiểu nhầm là xóa mọi bản.
- [ ] DLQ, message retry, outbox và consumer state có owner, TTL và quyền rõ.
- [ ] Search index, vector/embedding, prompt memory, feedback và training data được quản lý theo purpose.
- [ ] Log/audit chỉ chứa metadata cần thiết và có retention/quyền riêng.
- [ ] Export tạm và signed URL được xem là hai loại tài sản với thời hạn khác nhau.
- [ ] Sao chép sang test/staging dùng dữ liệu giả theo mặc định; ngoại lệ có owner và hết hạn.
- [ ] Đối tác/processor có điều khoản phạm vi, retention/xóa và bằng chứng theo khả năng kiểm soát.
- [ ] Backup có lịch giữ, quyền chặt, restore drill và cơ chế áp lại deletion/ACL/classification.
- [ ] Có test cho hold scoped, missing rule/anchor, policy migration, event trễ, version race và replay.
- [ ] Metrics phân biệt eligible-overdue, valid hold, PENDING, FAILED, VERIFIED và copy footprint.
- [ ] Retention thay đổi khi purpose, recipient, provider, nhãn, nghĩa vụ hoặc nơi lưu thay đổi.
- [ ] Người vận hành hiểu rằng **giảm tồn lưu không đồng nghĩa xóa bằng mọi giá**; các hồ sơ cần giữ phải được bảo vệ đúng nghĩa vụ.

**Ghi nhớ:** **Retention theo classification không phải một bảng “nhãn nào giữ bao nhiêu ngày”**. Classification cho biết phải **bảo vệ dữ liệu như thế nào**; retention xác định **vì sao còn giữ, kể từ sự kiện nào, giữ phần nào, ở những bản sao nào và khi nào xử lý hủy theo quyết định hợp lệ**. Một thiết kế đạt yêu cầu nối **record class + purpose + anchor + obligation/hold + label/category + lifecycle evidence**, thực thi trên nguồn, dữ liệu dẫn xuất, log, queue, AI, đối tác và backup. Mục tiêu là **không giữ dữ liệu nhạy cảm lâu hơn mức cần thiết, không xóa nhầm dữ liệu phải giữ và chứng minh được kết quả xử lý thực tế**.
