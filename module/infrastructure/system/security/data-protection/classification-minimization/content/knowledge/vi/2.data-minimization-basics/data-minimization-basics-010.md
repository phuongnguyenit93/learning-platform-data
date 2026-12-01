# Tối giản thời gian lưu trữ

Dữ liệu không chỉ cần được **thu thập ít nhất có thể** mà còn phải được **lưu trong khoảng thời gian ngắn nhất phù hợp với mục đích sử dụng và các nghĩa vụ hợp lệ**. Một hệ thống ngừng sử dụng thông tin cá nhân nhưng vẫn giữ dữ liệu đó trong bảng chính, log, bản sao lưu hoặc môi trường kiểm thử nhiều năm sẽ tiếp tục tạo ra rủi ro, dù lúc thu thập chỉ yêu cầu một vài trường.

Đây là nội dung thuộc chương **Khái niệm tối giản** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Giải thích *storage limitation* (giới hạn thời gian lưu giữ) và mối quan hệ với *data minimization* (tối thiểu hóa dữ liệu).
- Thiết lập một chính sách thời hạn lưu giữ (*retention policy*) có mục đích, điểm bắt đầu tính thời gian, điều kiện hết hạn và quy trình xóa.
- Phân biệt thời hạn lưu trong hệ thống chính với thời hạn tồn tại ở cache, log, bản sao, kho phân tích và backup.
- Thiết kế xử lý ngoại lệ được kiểm soát như yêu cầu lưu giữ bắt buộc hoặc *legal hold*.
- Kiểm chứng dữ liệu thực sự được xử lý khi hết hạn, thay vì chỉ gắn cờ "đã xóa" trên giao diện.

## 1. Tối giản thời gian lưu trữ là gì?

**Tối giản thời gian lưu trữ** là nguyên tắc chỉ giữ dữ liệu ở dạng còn nhận diện được trong khoảng thời gian cần thiết cho một mục đích sử dụng cụ thể hoặc để đáp ứng một nghĩa vụ hợp lệ, sau đó **xóa, chuyển sang dạng không còn nhận diện được nếu phù hợp, hoặc ngừng giữ theo cách có căn cứ**.

Ví dụ: một dịch vụ tạo mã xác nhận đăng nhập cần lưu trạng thái của mã trong khoảng thời gian rất ngắn. Sau khi mã hết hiệu lực, hệ thống không có lý do mặc định để giữ mã gốc mãi trong cơ sở dữ liệu và log. Ngược lại, một số hồ sơ giao dịch có thể phải lưu lâu hơn để giải quyết tranh chấp hoặc đáp ứng nghĩa vụ áp dụng. Hai loại dữ liệu không nên dùng cùng một thời hạn chỉ vì cùng thuộc một ứng dụng.

Ba khái niệm cần tách bạch:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Data minimization** | Cần thu thập, xử lý và chia sẻ những trường dữ liệu nào? | Chỉ lấy email, không lấy ngày sinh nếu chức năng không cần |
| **Storage limitation** | Mỗi trường/tập dữ liệu cần được giữ đến khi nào? | Xóa mã xác nhận sau khi hết hiệu lực và kết thúc nhu cầu chống lạm dụng tương ứng |
| **Retention policy** | Ai quyết định thời hạn, sự kiện kích hoạt, ngoại lệ, cách xóa và cách chứng minh? | Xóa nội dung ticket sau một khoảng thời gian kể từ khi đóng vụ việc, trừ trường hợp có căn cứ phải giữ lại |

Tối giản thời gian lưu trữ **không nhất thiết là xóa ngay sau khi sử dụng lần đầu**. Một mục đích còn hiệu lực, thời gian giải quyết hỗ trợ, nhu cầu khôi phục kỹ thuật hoặc nghĩa vụ lưu trữ cụ thể có thể tạo căn cứ lưu tiếp. Căn cứ này phải được xác định và rà soát, thay vì mặc nhiên chọn "lưu vô thời hạn".

## 2. Tại sao giữ dữ liệu quá lâu là một rủi ro?

Một bản ghi càng tồn tại lâu, càng có nhiều cơ hội bị truy cập nhầm, lộ qua bản sao, bị sử dụng cho mục đích mới không phù hợp hoặc trở thành đối tượng của sự cố bảo mật. Dữ liệu cũ cũng có thể sai lệch và làm hệ thống đưa ra quyết định không chính xác.

Việc giới hạn thời gian lưu giữ tạo ra các lợi ích thực tế:

1. **Giảm phạm vi ảnh hưởng khi có sự cố.** Ít bản ghi không còn cần thiết nghĩa là ít dữ liệu có nguy cơ bị lộ.
2. **Giảm cơ hội dùng sai mục đích.** Những dữ liệu không còn phục vụ chức năng sẽ không tiếp tục sẵn có để truy vấn hay xuất ngoài.
3. **Giảm chi phí và độ phức tạp.** Hệ thống ít phải lưu, sao lưu, lập chỉ mục, đồng bộ và kiểm soát dữ liệu đã hết giá trị.
4. **Tăng khả năng đáp ứng yêu cầu vòng đời.** Có thể xác định rõ bản ghi nào cần rà soát, xóa và thông báo đến hệ thống nhận dữ liệu.
5. **Tạo căn cứ kiểm toán.** Đơn vị vận hành giải thích được dữ liệu còn tồn tại vì mục đích gì, chính sách nào và đến thời điểm nào.

Tuy nhiên, việc rút ngắn retention một cách tùy tiện cũng có thể làm mất khả năng vận hành hoặc vi phạm nghĩa vụ lưu giữ đang áp dụng. Vì vậy cần tìm **thời hạn ngắn nhất có thể chứng minh được**, theo từng loại dữ liệu và ngữ cảnh.

## 3. Những thành phần bắt buộc của chính sách retention

Một chính sách hữu ích phải đủ cụ thể để người vận hành và hệ thống tính được thời điểm xử lý:

| Thành phần | Câu hỏi chính | Ví dụ minh họa |
|---|---|---|
| Tài sản dữ liệu/phạm vi | Áp dụng cho bảng, cột, bản ghi, tệp nào? | Nội dung và tệp đính kèm ticket hỗ trợ |
| Phân loại và chủ sở hữu | Độ nhạy cảm, đơn vị chịu trách nhiệm là gì? | `CONFIDENTIAL`, nhóm hỗ trợ |
| Mục đích giữ dữ liệu | Cần dữ liệu để làm gì? | Giải quyết vấn đề và hỗ trợ khiếu nại liên quan |
| Điểm bắt đầu tính hạn | Mốc sự kiện nào quyết định hạn? | `case_closed_at` |
| Quy tắc thời hạn | Bao lâu sau mốc sự kiện thì hết nhu cầu? | 30 ngày sau khi đóng ticket |
| Điều kiện kết thúc sớm | Khi nào mục đích không còn hiệu lực? | Yêu cầu xóa hợp lệ, hết nhu cầu trước lịch dự kiến |
| Ngoại lệ hợp lệ | Điều gì có thể ngăn việc xóa đúng lịch? | Hồ sơ thuộc phạm vi lưu giữ bắt buộc hoặc legal hold |
| Hành động khi hết hạn | Xóa, ẩn, giảm định danh hay chuyển dạng nào? | Xóa nội dung ticket và tệp đính kèm |
| Phạm vi hệ thống | Bản sao nào phải được xử lý? | DB, object storage, search index, cache, backup |
| Kiểm chứng và trách nhiệm | Ai phê duyệt, theo dõi và xử lý thất bại? | Owner duyệt chính sách, job tạo số liệu/audit |

Các giá trị thời gian trong bài là **ví dụ thiết kế**, không phải thời hạn pháp lý mặc định. Thời hạn thực tế phải được xác nhận theo mục đích, hợp đồng, yêu cầu hoạt động và quy định có hiệu lực trong bối cảnh cụ thể. Nên quản lý chúng ở một nguồn chính sách có phiên bản thay vì rải các hằng số như `365` hoặc `forever` khắp mã nguồn.

### 3.1. Chọn đúng mốc thời gian

"Tự xóa sau 30 ngày" chưa đầy đủ nếu không biết 30 ngày tính từ đâu.

- **Từ lúc tạo:** phù hợp với dữ liệu chỉ cần trong một khoảng kể từ khi sinh, chẳng hạn một mã tạm.
- **Từ lần sử dụng cuối:** có thể phù hợp với một số trạng thái phiên, nhưng cần tránh việc cập nhật liên tục làm thời hạn kéo dài vô hạn.
- **Từ lúc đóng vụ việc:** hợp lý hơn cho ticket hỗ trợ, vì một vụ việc mở lâu không nên tự xóa dữ liệu cần cho quá trình xử lý.
- **Từ lúc chấm dứt quan hệ:** có thể là mốc cho một số dữ liệu tài khoản, hợp đồng; các thành phần khác nhau vẫn có thể có thời hạn khác nhau.
- **Theo sự kiện nghiệp vụ hoặc nghĩa vụ:** hết thời hạn liên quan đến giao dịch, khiếu nại hoặc sự kiện được quy định cụ thể.

Cần xác định hành vi khi bản ghi **được mở lại, cập nhật hoặc tái sử dụng**. Không được âm thầm cập nhật `last_updated_at` để kéo dài hạn cho mọi thao tác kỹ thuật; chỉ sự kiện có căn cứ và đã định nghĩa mới được thay đổi mốc retention.

### 3.2. Phân biệt giới hạn giữ dữ liệu và yêu cầu lưu bắt buộc

Một dữ liệu có thể chịu đồng thời: thời gian thực sự cần cho mục đích xử lý; khoảng lưu tối thiểu theo nghĩa vụ áp dụng; và giới hạn tối đa theo chính sách hoặc cam kết. Khi các điều kiện này xung đột, owner phải xử lý và ghi căn cứ, không chọn tùy tiện con số lớn nhất.

**Legal hold** là trạng thái tạm ngăn xóa những dữ liệu xác định khi có yêu cầu bảo toàn chứng cứ hợp lệ. Legal hold cần phạm vi, người phê duyệt, thời điểm bắt đầu, điều kiện kết thúc và lịch rà soát. Không dùng nhãn "legal hold" chung chung như lý do giữ toàn bộ kho dữ liệu vô thời hạn.

## 4. Cách xác định thời hạn lưu trữ hợp lý

Có thể thực hiện theo luồng quyết định sau:

```mermaid
flowchart TD
    A["Kiểm kê tập dữ liệu và các bản sao"] --> B["Xác định mục đích được phép"]
    B --> C["Xác định mốc thời gian và nhu cầu tối thiểu"]
    C --> D["Kiểm tra nghĩa vụ lưu giữ và ngoại lệ"]
    D --> E["Phê duyệt policy có phiên bản"]
    E --> F["Tính hạn cho từng đối tượng"]
    F --> G{"Đã hết hạn và không có ngoại lệ?"}
    G -- "Chưa" --> H["Hạn chế truy cập, theo dõi, rà soát"]
    H --> G
    G -- "Có" --> I["Xóa hoặc xử lý theo policy"]
    I --> J["Lan truyền thao tác đến các bản sao"]
    J --> K["Kiểm chứng, ghi dấu vết và xử lý lỗi"]
```

Các bước thiết kế cụ thể:

1. **Kiểm kê dữ liệu theo trường/tập dữ liệu.** Lập danh mục nguồn, nơi lưu, người dùng, mức phân loại và các bản sao; kiểm tra có dữ liệu không cần thu thập từ đầu hay không.
2. **Gắn mục đích cụ thể.** Tránh lý do mơ hồ như "có thể hữu ích sau này". Một trường dùng cho nhiều mục đích cần theo dõi phạm vi nào còn được phép.
3. **Xác định sự kiện đóng nhu cầu.** Ví dụ hoàn thành giao dịch, hết phiên, đóng ticket, rút yêu cầu hoặc kết thúc hợp đồng.
4. **Kiểm tra nghĩa vụ và điều kiện ngoại lệ.** Ghi chính sách được áp dụng, đơn vị có thẩm quyền, giới hạn thời gian và thủ tục xử lý bất đồng.
5. **Chọn thời hạn ngắn có căn cứ.** Định nghĩa thời điểm hết hạn và thời gian xử lý xóa; cân nhắc tách một số trường có thể xóa sớm hơn.
6. **Áp dụng xuống hệ thống.** Dữ liệu mới phải có thời điểm hết hạn hoặc cách suy ra hạn; dữ liệu lịch sử cần kế hoạch phân loại và xử lý.
7. **Đo, kiểm tra và rà soát định kỳ.** Khi quy trình nghiệp vụ thay đổi, phải đánh giá lại cả độ dài retention và tập dữ liệu liên quan.

## 5. Ma trận retention theo loại dữ liệu

Bảng dưới đây minh họa cách mô tả chính sách, **không áp dụng mặc định cho mọi sản phẩm**.

| Loại dữ liệu | Mục đích | Mốc bắt đầu | Quy tắc minh họa | Hành động |
|---|---|---|---|---|
| Mã xác nhận tạm | Xác nhận một hành động | Khi tạo mã | Hết hiệu lực sau vài phút; trạng thái chống lạm dụng có thể theo chính sách riêng | Xóa mã gốc/tránh log giá trị mã |
| Phiên đăng nhập | Duy trì trạng thái truy cập | Lúc cấp hoặc gia hạn phiên hợp lệ | Hạn ngắn theo rủi ro, có hết hạn tuyệt đối | Hủy token/session và dữ liệu liên quan |
| Ticket hỗ trợ | Giải quyết yêu cầu | Khi đóng vụ việc | Ví dụ 30 ngày sau đóng, nếu không có căn cứ giữ thêm | Xóa nội dung, tệp đính kèm và bản tìm kiếm |
| Log truy cập đã hạn chế nội dung | Giám sát, phát hiện lạm dụng | Thời điểm ghi sự kiện | Ví dụ 14 ngày trong một trường hợp cần điều tra ngắn hạn | Xóa hoặc tổng hợp có kiểm soát |
| Dữ liệu báo cáo tổng hợp | Theo dõi xu hướng | Theo kỳ báo cáo | Đánh giá khả năng nhận diện và nhu cầu báo cáo riêng | Giữ số liệu thực sự cần; xử lý dữ liệu chi tiết |
| Dữ liệu kiểm thử | Thử chức năng | Khi tạo môi trường test | Theo thời gian tồn tại môi trường và nhu cầu thử | Xóa môi trường; ưu tiên dữ liệu tổng hợp/giả lập |

Ví dụ, tài khoản có thể phải giữ mã định danh giao dịch theo một nghĩa vụ riêng trong khi ảnh đại diện, thiết bị cũ hoặc lịch sử vị trí đã hết mục đích cần được xóa sớm hơn. **Không nên vì một trường cần giữ lâu mà giữ nguyên toàn bộ hồ sơ người dùng**.

## 6. Thiết kế cơ chế hết hạn và xóa dữ liệu

### 6.1. Biểu diễn chính sách và thời điểm hết hạn

Ví dụ một cấu hình nghiệp vụ:

```json
{
  "policy_id": "SUPPORT_TICKET_CONTENT_V1",
  "scope": ["support_ticket.message", "support_ticket.attachments"],
  "classification": "CONFIDENTIAL",
  "purpose": "customer_support",
  "anchor_event": "case_closed",
  "retention_after_anchor_days": 30,
  "deletion_execution_window_hours": 24,
  "exceptions": ["approved_legal_hold", "mandatory_retention"],
  "owner": "support-data-owner",
  "version": 1
}
```

Các thời hạn **30 ngày** và **24 giờ** chỉ để làm rõ cách triển khai. Trong sản phẩm thật, thông số cần đi qua quy trình xác định mục đích, đánh giá nghĩa vụ và phê duyệt. `deletion_execution_window_hours` là khoảng tối đa để job hoàn tất xóa sau khi dữ liệu đủ điều kiện theo chính sách; không phải lý do tự động kéo dài thời gian giữ dữ liệu gốc.

Mỗi bản ghi có thể lưu `retention_policy_id`, `retention_policy_version`, `case_closed_at` và `delete_due_at` (hoặc tính động từ một nguồn sự kiện đáng tin cậy). Nếu tính sẵn `delete_due_at`, cần cơ chế tính lại khi sự kiện hoặc chính sách thay đổi có thẩm quyền.

**Lưu ý:** Một policy được sửa từ V1 sang V2 không nhất thiết có quyền tùy ý thay đổi hạn của toàn bộ dữ liệu cũ. Phải có quy tắc chuyển tiếp, quyết định của owner và audit cho việc áp dụng hồi tố.

### 6.2. Vòng đời của bản ghi

```text
COLLECTED -> ACTIVE -> PURPOSE_COMPLETED -> ELIGIBLE_FOR_DELETION
                                                  |
                                   scoped hold?  / \  no hold
                                               v     v
                                        ON_HOLD    DELETING
                                           |          |
                                     hold released    v
                                           |       DELETED
                                           +------> eligible again
```

Sơ đồ là mô hình khái niệm; trên thực tế, các hệ thống con có thể xóa bất đồng bộ. Vì vậy nên có trạng thái tác vụ hoặc sổ theo dõi xóa (*deletion ledger*) cho từng tài sản và từng nơi nhận, để thất bại ở một hệ thống không bị che khuất bởi trạng thái "đã xóa" ở hệ thống chính.

Pseudocode cho một lượt xử lý theo lô:

```text
for record in selectDueRecords(batchSize):
    policy = lookupApprovedPolicy(record.policyId, record.policyVersion)

    if policy is missing or record.provenance is invalid:
        quarantineForReview(record.id)
        continue

    if scopedRetentionObligationStillApplies(record, policy):
        limitAccessAndScheduleReevaluation(record.id)
        continue

    if hasActiveApprovedHold(record.id):
        scheduleRecheckAfterHoldReview(record.id)
        continue

    if not isDeletionDue(record, policy, now):
        continue

    taskId = createOrReuseDeletionTask(record.id, policy.version)

    removeFromPrimaryStorage(record.id, taskId)
    requestDeletionFromDependentStores(record.id, taskId)
    recordStoreResults(taskId)
    verifyDeletionOrEscalate(taskId)
```

Một triển khai đáng tin cậy cần xử lý thêm các trường hợp cụ thể: tác vụ bị chạy lại, mạng lỗi, dịch vụ nhận không phản hồi, bản ghi mới được tạo lại, dữ liệu được khôi phục từ backup, hoặc thay đổi legal hold trong lúc job đang chạy. Hành động xóa nên **idempotent** (lặp lại không gây sai trạng thái), có cơ chế retry và giám sát kết quả, đồng thời tránh đưa nội dung nhạy cảm vào audit.

### 6.3. Phân biệt các hành động thường gặp

| Hành động | Thực tế xảy ra | Có đủ để kết luận đã tối giản retention? |
|---|---|---|
| Ẩn trên UI | Người dùng không nhìn thấy | **Không**, dữ liệu vẫn có thể nằm ở DB và bản sao |
| Soft delete | Gắn `deleted_at` hoặc `is_deleted` | **Chưa**, cần quy tắc purge hoặc nghĩa vụ giữ có thời hạn |
| Hết TTL trong cache | Cache ngừng trả dữ liệu sau hạn | **Chỉ đối với cache đó**; nguồn chính và bản khác vẫn tồn tại |
| Masking/pseudonymization | Giá trị được che hoặc thay bằng mã liên kết | **Chưa chắc**, nếu vẫn có thể tái nhận diện hoặc khôi phục |
| Anonymization được kiểm chứng | Dữ liệu không còn liên hệ tới cá nhân bằng những phương tiện hợp lý trong ngữ cảnh áp dụng | Có thể phục vụ nhu cầu thống kê sau khi không cần dữ liệu nhận diện; phải kiểm chứng rủi ro tái nhận diện |
| Purge/xóa có kiểm chứng | Đối tượng bị xử lý ở những hệ thống thuộc phạm vi và theo khả năng nền tảng | Là cơ chế chính, nhưng cần xét replica, backup, phiên bản lưu và lịch hoàn tất |

Không thể coi một lệnh `DELETE FROM ...` trên bảng chính là bằng chứng đủ để kết luận dữ liệu không còn ở mọi nơi. Đối tượng có thể còn trong search index, log, export, bộ nhớ đệm, file tạm, snapshot và bản sao dự phòng.

## 7. Retention xuyên suốt hệ sinh thái dữ liệu

Tối giản thời gian lưu trữ phải xét **toàn bộ nơi dữ liệu tồn tại**:

| Nơi lưu | Nguy cơ thường gặp | Kiểm soát đề xuất |
|---|---|---|
| Database chính | Bản ghi hết hạn vẫn truy vấn được | Cột/mốc hết hạn, job purge, phân quyền, index phục vụ kiểm tra |
| Cache và session store | TTL không tương ứng với nguồn | TTL ngắn phù hợp, hủy theo sự kiện, không cache dữ liệu thừa |
| Search index | Xóa DB nhưng kết quả tìm kiếm cũ vẫn còn | Sự kiện xóa/đồng bộ có xác nhận, kiểm tra truy vấn |
| Message broker, DLQ | Sự kiện gốc tồn tại lâu trong queue hoặc dead-letter queue | Giới hạn retention, giảm payload, kiểm soát replay và purge |
| Log, trace, audit | Dữ liệu nhạy cảm bị đưa vào thông báo lỗi | Masking/redaction từ lúc ghi, giới hạn retention theo loại log, phân quyền |
| Data warehouse và export | Bản sao CSV, báo cáo chi tiết được giữ mãi | Truy vết lineage, tách báo cáo tổng hợp và dữ liệu chi tiết, chính sách xuất/xóa |
| Object storage | File, phiên bản cũ và tệp đính kèm bị bỏ quên | Lifecycle rule, xử lý versioning, khóa liên kết và kiểm tra phiên bản |
| Replica và backup | Bản ghi xóa ở nguồn nhưng còn trong bản sao/khôi phục | Đồng bộ xóa, vòng quay backup, kiểm soát truy cập, quy trình xử lý sau restore |
| Dev/test/staging | Sao chép dữ liệu thật rồi lưu lâu | Ưu tiên dữ liệu giả lập, dữ liệu được giảm định danh; tự hủy môi trường và bản dump |

### 7.1. Những giới hạn đặc biệt của backup

Backup thường phục vụ khôi phục toàn hệ thống và có thể không hỗ trợ xóa riêng từng bản ghi một cách tức thì. Vì vậy cần ghi rõ **thời gian backup còn tồn tại, lịch luân chuyển, cơ chế bảo vệ và cách xử lý dữ liệu đã xóa khi khôi phục**.

Một chính sách có thể quy định: dữ liệu hết hạn được xóa khỏi hệ thống đang hoạt động theo lịch; backup được bảo vệ và hết hạn theo chu kỳ riêng đã phê duyệt; khi khôi phục backup cũ, phải áp dụng lại danh sách tác vụ xóa/retention trước khi dữ liệu được đưa vào phục vụ truy vấn bình thường. Không được diễn đạt "đã xóa vĩnh viễn" nếu còn những bản sao phục hồi được mà quy trình chưa xử lý.

Nếu dùng hủy khóa mã hóa để khiến dữ liệu không thể đọc (*cryptographic erasure*), cần bảo đảm không còn bản sao khóa có thể giải mã dữ liệu; phương pháp này cũng cần được đánh giá theo hạ tầng, quy định và phạm vi yêu cầu xóa.

### 7.2. Quy tắc đồng bộ dữ liệu và lineage

Khi một trường được sao chép hoặc biến đổi, hệ thống cần biết **nguồn nào đã đóng góp dữ liệu cho kết quả**. Metadata lineage giúp liệt kê các bảng trung gian, pipeline và hệ thống nhận liên quan khi cần xóa hoặc giới hạn retention. Kết quả tổng hợp có thể được giữ theo policy riêng nếu đã đánh giá mức độ nhận diện, nhưng chỉ đổi tên bảng hay băm một định danh không đủ để khẳng định dữ liệu không còn nhạy cảm.

## 8. Tình huống thực hành: giữ nội dung ticket hỗ trợ

Giả sử một nền tảng nhận ticket hỗ trợ qua API. Một ticket có email liên hệ, nội dung trao đổi, tệp ảnh đính kèm và các sự kiện hệ thống. Nhóm sản phẩm xác định nội dung chi tiết chỉ cần trong thời gian xử lý và khoảng theo dõi ngắn sau khi đóng. Quy tắc giả định được phê duyệt là **30 ngày kể từ `closed_at`** cho nội dung và tệp đính kèm, nếu không có nghĩa vụ hoặc hold hợp lệ.

Luồng xử lý:

1. **Khi mở ticket:** hệ thống ghi mục đích `customer_support`, phân loại và mapping retention cho từng nhóm trường.
2. **Khi đóng ticket:** lưu `closed_at` và tính `delete_due_at`; dữ liệu chỉ được những người có nhu cầu hợp lệ truy cập.
3. **Trước khi hết hạn:** nếu ticket được mở lại theo quy trình, cập nhật căn cứ và tính lại mốc một cách có audit. Việc chỉ có job cập nhật hàng ngày không phải lý do gia hạn.
4. **Khi đủ điều kiện xóa:** kiểm tra nghĩa vụ giữ hoặc legal hold theo đúng phạm vi; tạo tác vụ xóa nội dung, ảnh đính kèm, cache, search index và các bản sao khác.
5. **Sau khi xóa:** chỉ giữ metadata tối thiểu thật sự cần cho chứng minh tác vụ và các nghĩa vụ còn lại, không giữ nguyên nội dung ticket trong log audit.
6. **Nếu khôi phục backup:** áp dụng danh sách xóa đã thực hiện trước khi mở hệ thống khôi phục cho người dùng.

Giả sử ticket **A** được đóng lúc 10:00 ngày 01/10 và không bị giữ theo ngoại lệ, thì với policy minh họa 30 ngày, mốc bắt đầu xử lý xóa là 10:00 ngày 31/10 theo múi giờ/quy tắc thời gian của hệ thống. Nếu job có thời gian thực thi cho phép, phải theo dõi được việc hoàn thành trong khoảng đó. Ticket **B** được đóng cùng thời điểm nhưng đang có legal hold có phạm vi rõ ràng: chỉ dữ liệu thuộc hold được giữ theo căn cứ và phải được đánh giá lại khi hold chấm dứt.

Đừng áp dụng thời hạn của nội dung ticket cho mọi bản ghi liên quan một cách máy móc. Chẳng hạn một chỉ số tổng hợp không còn nhận diện cá nhân có thể có vòng đời khác, còn nhật ký truy cập có thể phục vụ mục đích kiểm soát an ninh với chính sách riêng. Mỗi phần phải có căn cứ cụ thể.

## 9. Xử lý yêu cầu xóa và các ngoại lệ

Có những thời điểm người dùng yêu cầu xóa trước ngày retention dự kiến. Quy trình cần:

- Xác minh yêu cầu và xác định dữ liệu nào thuộc chủ thể và phạm vi yêu cầu.
- Đối chiếu mục đích còn hiệu lực, quyền và nghĩa vụ áp dụng, cũng như các ngoại lệ hợp lệ.
- Xóa hoặc hạn chế sử dụng những phần đủ điều kiện; tách riêng các phần cần giữ vì nghĩa vụ rõ ràng.
- Thông báo đến hệ thống nhận/xử lý dữ liệu trong phạm vi trách nhiệm và cơ chế đã xác định.
- Theo dõi kết quả, thất bại và thời điểm hoàn tất; phản hồi theo quy trình được áp dụng.

**Ngoại lệ phải có tính giới hạn.** Ví dụ legal hold chỉ áp dụng cho một nhóm ticket liên quan vụ việc đang xử lý, không cho phép giữ mọi email khách hàng. Khi ngoại lệ hết hiệu lực, hệ thống phải đánh giá lại thời điểm xóa ngay theo chính sách hiện hành. Các bản ghi được giữ vì nghĩa vụ còn tồn tại nên bị giới hạn quyền truy cập và mục đích sử dụng tương ứng.

Dữ liệu đã được chia sẻ cho bên khác cũng tạo ra trách nhiệm phối hợp, nhưng khả năng xóa ở hệ thống bên thứ ba phụ thuộc quan hệ xử lý dữ liệu, hợp đồng, giao diện kỹ thuật và nghĩa vụ thực tế. Chính sách phải chỉ rõ phạm vi kiểm soát và cơ chế xác minh; không tuyên bố đã xóa ở nơi mình không có chứng cứ.

## 10. Đo lường và kiểm thử retention

Một job chạy thành công không đồng nghĩa toàn bộ dữ liệu hết hạn đã được xóa. Nên đo kết quả theo dữ liệu và hệ thống:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản dữ liệu có policy và owner | Có bao phủ được nguồn dữ liệu thực tế không? |
| Số bản ghi quá hạn nhưng còn truy cập được | Phát hiện backlog hoặc sai logic retention |
| Độ trễ xóa (từ `delete_due_at` đến khi hoàn tất) | Đánh giá khả năng đáp ứng thời hạn |
| Tỷ lệ tác vụ xóa thất bại / đang retry | Phát hiện lỗi đồng bộ và vận hành |
| Số legal hold quá kỳ rà soát | Phát hiện ngoại lệ bị treo vô hạn |
| Số bản sao thiếu mapping xóa | Đo phạm vi lineage và độ đầy đủ của hệ thống |
| Tỷ lệ bản ghi tái xuất hiện sau restore | Kiểm tra an toàn khi khôi phục backup |

Các kiểm thử trọng yếu:

1. **Mốc thời gian:** bản ghi chưa đóng không bị xóa bởi rule "30 ngày sau khi đóng"; bản ghi đóng đến hạn được xử lý.
2. **Biên thời gian:** kiểm tra timezone, UTC, giờ mùa hè nếu có, tháng có số ngày khác nhau và độ chính xác timestamp; dùng đồng hồ kiểm thử để xác định kết quả.
3. **Thay đổi trạng thái:** ticket được mở lại có căn cứ thì lịch xóa được đánh giá lại; việc cập nhật metadata vô hại không tự gia hạn retention.
4. **Ngoại lệ:** bản ghi trong legal hold hợp lệ không bị xóa; sau khi hold kết thúc, hệ thống xác định lại quyền xóa.
5. **Lặp và thất bại:** chạy job hai lần, giả lập lỗi mạng ở search index hoặc object storage; hệ thống tiếp tục retry an toàn và thể hiện trạng thái chưa hoàn tất.
6. **Lan truyền xóa:** xác nhận sau thao tác, dữ liệu không còn được truy xuất ở API, DB, cache, search và export được quản lý.
7. **Khôi phục:** restore một backup chứa bản ghi đã hết hạn; kiểm tra cơ chế tái áp dụng tác vụ xóa trước khi cho phép sử dụng.
8. **Bảo vệ log và dữ liệu kiểm thử:** kiểm tra giá trị email, nội dung ticket và tệp đính kèm không bị sao chép ngoài policy.

Kiểm thử nên bao gồm bản ghi đủ điều kiện, bản ghi chưa đến hạn, bản ghi có ngoại lệ và bản ghi có nhiều bản sao. Với môi trường lớn, dùng dữ liệu kiểm thử giả lập để tránh làm lộ thông tin thật khi xác minh.

## 11. Những sai lầm thường gặp

- **Đặt một thời hạn duy nhất cho mọi dữ liệu.** Nhu cầu của mã xác nhận, hồ sơ giao dịch, nội dung hỗ trợ và log không giống nhau.
- **Chỉ tính từ ngày tạo bản ghi.** Sự kiện thật sự kết thúc nhu cầu có thể là ngày đóng, ngày hết phiên hoặc ngày hoàn thành nghĩa vụ.
- **Xem soft delete là xóa hoàn tất.** Cờ `is_deleted` ẩn dữ liệu trên UI nhưng không xử lý bản ghi, index và backup.
- **Chỉ xóa database chính.** Kho dữ liệu phân tích, log, object storage, cache và dead-letter queue vẫn có bản sao.
- **Lạm dụng lý do "để phòng khi cần".** Không có mục đích, quy tắc rà soát và giới hạn thì việc giữ lâu trở thành mặc định.
- **Kéo dài hạn theo mọi lần cập nhật.** Một tác vụ đồng bộ kỹ thuật có thể khiến hạn không bao giờ tới.
- **Giữ dữ liệu gốc vì muốn báo cáo dài hạn.** Nên đánh giá liệu thống kê tổng hợp, loại bỏ định danh hoặc phương án thu thập ít hơn có đáp ứng mục đích không.
- **Lưu nội dung nhạy cảm trong audit xóa.** Bằng chứng xóa cần trạng thái, mốc thời gian, định danh tối thiểu và policy, không cần sao chép toàn bộ dữ liệu đã bị xóa.
- **Tuyên bố xóa toàn bộ khi backup còn khả năng phục hồi.** Phải minh bạch phạm vi, lịch hết hạn backup và quy trình sau restore.
- **Không đo backlog.** Job không báo lỗi nhưng có thể bỏ qua hàng triệu bản ghi thiếu `delete_due_at` hoặc sai phiên bản policy.

## 12. Bài tập áp dụng

**Bối cảnh:** Một dịch vụ quản lý sự kiện thu thập tên, email, câu trả lời đăng ký và một số ghi chú tự do. Ứng dụng tạo ticket hỗ trợ, lưu log truy cập, gửi dữ liệu sang hệ thống báo cáo và tạo backup hàng ngày. Nhóm sản phẩm đề xuất lưu tất cả dữ liệu trong 5 năm vì "có thể dùng để phân tích".

Hãy thiết kế một bản retention policy sơ bộ:

1. Chia dữ liệu thành những nhóm nào nên có thời hạn hoặc điều kiện kết thúc khác nhau?
2. Trường nào có thể loại bỏ ngay tại bước thu thập hoặc xóa sớm hơn?
3. Với từng nhóm, đâu là mục đích, mốc bắt đầu tính hạn, sự kiện kết thúc và nơi lưu liên quan?
4. Nếu người tham dự yêu cầu xóa dữ liệu, cần làm gì với ticket, báo cáo và backup?
5. Cần đo chỉ số nào để chứng minh hệ thống xử lý dữ liệu hết hạn đúng thực tế?

**Gợi ý lời giải:** Không chấp nhận "5 năm cho tất cả" khi chưa có căn cứ. Cần tách thông tin liên hệ, ghi chú tự do, nội dung hỗ trợ, log bảo mật và số liệu tổng hợp; kiểm tra liệu ghi chú tự do có thật sự cần thiết; xác định hạn theo sự kiện như kết thúc sự kiện, kết thúc nhu cầu hỗ trợ hoặc hết thời hạn giám sát. Ghi metadata về nguồn và đích dữ liệu; thiết kế xử lý xóa lan truyền và quy trình backup. Sau cùng, định nghĩa tiêu chí hoàn tất có thể đo thay vì dựa vào thành công của một tác vụ đơn lẻ.

**Ghi nhớ:** Tối giản thời gian lưu trữ là một quyết định **theo mục đích, loại dữ liệu và vòng đời**, được chuyển thành chính sách có thể thực thi và kiểm chứng. Chỉ giữ dữ liệu khi còn căn cứ rõ ràng; khi hết căn cứ, phải xử lý dữ liệu ở hệ thống chính và những bản sao thuộc phạm vi, đồng thời quản lý ngoại lệ, log, dữ liệu kiểm thử và backup một cách có kiểm soát.
