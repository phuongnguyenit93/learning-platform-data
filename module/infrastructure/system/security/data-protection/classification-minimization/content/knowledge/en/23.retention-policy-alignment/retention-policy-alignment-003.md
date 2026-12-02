# Retention theo record type: liên kết thời hạn lưu với loại hồ sơ và mục đích xử lý

**Retention theo record type (lưu giữ theo loại hồ sơ/bản ghi)** là cách xác định và thi hành **thời hạn, điều kiện và hành động kết thúc vòng đời** đối với từng nhóm bản ghi có cùng ý nghĩa nghiệp vụ, thay vì đặt một TTL chung cho toàn bảng, toàn hệ thống hoặc toàn bộ dữ liệu có cùng nhãn bảo mật. Mỗi loại record cần được gắn với **mục đích sử dụng, sự kiện bắt đầu thời hạn (retention trigger), căn cứ/điều kiện giữ, nguồn chính, bản dẫn xuất, trách nhiệm phê duyệt và cách xử lý khi hết hạn**.

Bài thuộc chương **Retention liên kết** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Phạm vi module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm và mục đích xử lý/phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử** trên toàn bộ vòng đời. Liên kết retention với record type giúp biến tuyên bố “chỉ giữ dữ liệu trong thời gian cần thiết” thành **quy tắc có owner, mốc thời gian, điều kiện kiểm tra, cơ chế thực thi và bằng chứng**.

> **Nguyên tắc cốt lõi:** **Không giữ dữ liệu chỉ vì dễ lưu, không xóa dữ liệu chỉ vì nhãn ít nhạy cảm, và không ấn định cùng một thời hạn cho mọi record.** Chính sách phải giải thích được vì sao record còn cần, **thời hạn tính từ sự kiện nào**, phần nào cần giữ, phần nào có thể xóa sớm và cách xử lý các bản sao khi bản nguồn hết hạn.

**Kết quả học tập:** Người học có thể thiết kế taxonomy record type, ma trận retention theo mục đích, cơ chế tính ngày hết hạn trên từng record, phân biệt retention với classification và access, xử lý ngoại lệ/hold, thực hiện lifecycle trên database, event, log, object storage và backup; kiểm thử tính đúng đắn, giám sát tồn lưu và giải quyết tình huống xóa/khôi phục mà không làm mất hồ sơ cần giữ hợp lệ.

**Lưu ý phạm vi:** Mọi số ngày/năm trong bài nếu xuất hiện chỉ là **giả định minh họa**, không phải kết luận thời hạn lưu theo pháp luật Việt Nam hay bất kỳ quốc gia/ngành nào. Thời hạn thực tế phải được xác lập bởi chủ sở hữu nghiệp vụ phối hợp pháp chế, bảo mật/quyền riêng tư và nhóm vận hành dựa trên quy định, hợp đồng và nhu cầu được phê duyệt.

## 1. Retention là chính sách vòng đời, không phải một cron xóa dữ liệu

**Retention** giải quyết câu hỏi **dữ liệu được giữ cho mục đích nào, đến thời điểm nào, với quyền gì và điều gì xảy ra sau đó**. Một bản ghi có thể có các mốc:

1. Được tạo hoặc nhận.
2. Được dùng để hoàn tất một tác vụ.
3. Chuyển sang trạng thái ít được truy cập, chỉ còn phục vụ tranh chấp/đối soát hoặc nghĩa vụ.
4. Hết một hay nhiều mục đích lưu giữ.
5. Được kiểm tra còn căn cứ giữ riêng hoặc hold không.
6. Bị xóa, ẩn danh theo tiêu chí thích hợp, archive/hạn chế dùng hoặc chuyển qua cơ chế xử lý được duyệt.
7. Các bản dẫn xuất và bản sao được đối soát, không tự tái phục vụ sau restore.

**Retention period** là khoảng thời gian lưu theo chính sách; **retention trigger** là sự kiện làm đồng hồ bắt đầu chạy; **expiry/eligibility date** là thời điểm record trở thành ứng viên xử lý; **disposition** là hành động được phép sau khi kiểm tra. Không nên suy rằng `now >= expires_at` luôn có nghĩa được `DELETE` ngay.

Ví dụ một `shipment_contact` có thể chỉ cần cho hoạt động giao hàng, trong khi `invoice_record` thuộc hồ sơ kế toán cần giữ riêng; một file export chứa cả hai có thể đang **sao chép thừa dữ liệu liên hệ** nếu mục đích chỉ là đối soát.

## 2. Vì sao không nên dùng một TTL chung cho toàn database?

Giả sử một bảng `orders` chứa:

- Trạng thái xử lý đơn hàng và các dòng hàng.
- Địa chỉ/số điện thoại giao nhận.
- Tham chiếu hóa đơn và thanh toán.
- Ghi chú hỗ trợ, có thể chứa dữ liệu cá nhân không cấu trúc.
- Trạng thái tranh chấp, hoàn tiền hoặc khiếu nại.
- Metadata kỹ thuật, event và lịch sử cập nhật.

Nếu chọn `delete_everything_after_30_days`, hệ thống có thể xóa **chứng từ hoặc bút toán cần giữ**. Nếu chọn `keep_everything_for_many_years`, lại giữ **số điện thoại giao hàng, file tạm và log lỗi** ngoài nhu cầu.

Giải pháp là:

- Phân biệt **record type** (loại hồ sơ) ngay cả khi cùng bảng/aggregate.
- Xác định **purpose và nghĩa vụ** cho từng loại.
- Tách **field/attachment** có vòng đời khác nhau nếu cần.
- Liên kết **trạng thái nghiệp vụ** với mốc bắt đầu retention.
- Xác định nơi bản sao và derived data còn sống.
- Chỉ thực hiện disposition khi các điều kiện kỹ thuật/nghiệp vụ được xác minh.

### Classification không phải retention

| Thuộc tính | Trả lời | Ví dụ |
| --- | --- | --- |
| **Record type** | Bản ghi thuộc loại nghiệp vụ nào? | `INVOICE`, `SHIPPING_CONTACT`, `AUTH_EVENT`. |
| **Data category** | Chứa loại thông tin nào? | `PERSONAL`, `FINANCIAL`, `CREDENTIAL`. |
| **Classification** | Cần mức bảo vệ nào? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. |
| **Purpose** | Vì sao dữ liệu được xử lý/giữ? | Fulfillment, accounting, fraud investigation. |
| **Retention trigger** | Tính hạn từ sự kiện nào? | Shipment closed, invoice finalized, ticket resolved. |
| **Retention rule** | Giữ bao lâu và disposition ra sao? | Tham chiếu tới chính sách được phê duyệt. |
| **Hold/restriction** | Có điều kiện tạm chặn xóa/hạn chế dùng? | Tranh chấp đang xử lý, legal hold hợp lệ. |
| **Access rule** | Ai có thể xem/sửa/xuất khi còn giữ? | Finance chỉ xem chứng từ đúng phạm vi. |

Một `CONFIDENTIAL` có thể cần lưu lâu theo nghĩa vụ hoặc rất ngắn nếu là file debug tạm. Một `PUBLIC` đã công bố cũng có lifecycle, quyền sửa và yêu cầu gỡ nội dung. **Nhãn càng cao không có nghĩa phải giữ càng lâu**.

## 3. Record type là khái niệm nghiệp vụ, không phải chỉ tên bảng

**Record type** mô tả **vai trò và vòng đời** của một tập thông tin. Nó không nhất thiết trùng với tên database table, class Java, extension file hay cloud bucket.

Ví dụ:

| Record type | Tài sản có thể chứa | Điều khác biệt về vòng đời |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Order aggregate, dòng hàng, trạng thái. | Liên quan hoàn tất giao dịch và các mục đích sau giao dịch. |
| `SHIPPING_CONTACT` | Tên, địa chỉ, điện thoại trong order/label. | Có thể không cần sau kết thúc giao hàng, tùy nghĩa vụ. |
| `INVOICE_RECORD` | Hóa đơn, dữ liệu phục vụ kế toán. | Mốc và căn cứ giữ riêng, không nên xóa theo TTL đơn hàng. |
| `PAYMENT_RECONCILIATION` | Settlement, PSP reference, bút toán đối soát. | Mốc sau finalization/settlement theo quy tắc được duyệt. |
| `SUPPORT_TICKET` | Nội dung trao đổi, attachment, ghi chú. | Mốc giải quyết/đóng ticket; có thể có tranh chấp. |
| `AUTH_SECURITY_EVENT` | Event đăng nhập/thất bại, cảnh báo bảo mật. | Thời hạn theo mục đích bảo vệ và nhu cầu điều tra. |
| `DEBUG_TRACE` | Trace, span, exception/stack trace. | Nhu cầu kỹ thuật ngắn, không mặc định giữ PII. |
| `EXPORT_ARTIFACT` | CSV/PDF/XLSX tải về, share link. | Thời hạn theo mục đích chia sẻ, khác source. |
| `SEARCH_INDEX_ENTRY` | Index, snippet, OCR text. | Bản dẫn xuất thường cần cập nhật/xóa theo nguồn. |
| `TEST_FIXTURE` | Synthetic data hoặc bản test được duyệt. | Theo chiến dịch test; không được giữ production clone vô hạn. |
| `BACKUP_RECOVERY_POINT` | Snapshot, backup, transaction log. | Theo mục tiêu phục hồi và cửa sổ giữ, có xử lý restore riêng. |

**Một bảng có thể chứa nhiều record type.** Ngược lại, một loại record có thể trải trên **nhiều bảng, file object và event**. Cần data map và lineage để triển khai không bỏ sót.

### Ví dụ tách record type trong một đơn

```text
Order aggregate
  order_core            -> ORDER_TRANSACTION
  delivery_contact      -> SHIPPING_CONTACT
  invoice_snapshot      -> INVOICE_RECORD
  payment_reference     -> PAYMENT_RECONCILIATION
  free_text_notes       -> SUPPORT_TICKET hoặc ORDER_NOTE theo mục đích
  uploaded_attachment   -> ATTACHMENT (gắn parent + subtype)
  request_debug_log     -> DEBUG_TRACE
```

Phân loại `order_core` và `invoice_snapshot` cần dựa trên **chức năng thật**, không đổi tên một record để né retention. Việc “tách” có thể là tách vật lý, tách trường hoặc tách policy với cơ chế xóa trường; hãy chọn theo rủi ro và khả năng kỹ thuật.

## 4. Retention liên kết là gì?

**Retention policy alignment** nghĩa là quy tắc lưu giữ ở mỗi điểm xử lý/bản sao phải **phù hợp với mục đích, loại hồ sơ, nghĩa vụ và vòng đời của nguồn**, đồng thời có cơ chế kiểm tra khi dữ liệu thay đổi.

Một thiết kế đúng phải trả lời:

1. **Source of truth:** Ai sở hữu thông tin về record type, trạng thái và thời điểm trigger?
2. **Policy registry:** Mỗi record type có retention rule nào, phiên bản nào và ai duyệt?
3. **Binding:** Record cụ thể tham chiếu policy nào và ngày đủ điều kiện xử lý được tính ra sao?
4. **Exceptions:** Có lawful hold, investigation, dispute hoặc quy định giữ riêng nào? Phạm vi tới đâu?
5. **Action:** Xóa, hạn chế, archive, redact trường hay pseudonymize theo tiêu chí thích hợp?
6. **Downstream:** Search, cache, queue, export, partner, log, backup áp chính sách nào?
7. **Evidence:** Có chứng minh được quyết định/hành động mà không chép lại dữ liệu nhạy cảm vào log?
8. **Change:** Khi rule mới được phê duyệt hoặc schema đổi, dữ liệu cũ có được đánh giá lại không?

**Alignment không đồng nghĩa áp một thời hạn giống nhau cho mọi bản sao**. Ví dụ source `INVOICE_RECORD` cần giữ theo nghĩa vụ, nhưng file CSV xuất tạm cho đối tác có thể cần xóa sớm hơn. Alignment nghĩa là **không nơi nào giữ vượt căn cứ độc lập của mình**, và việc xóa/hạn chế ở nguồn được lan truyền đúng nơi cần.

## 5. Xây ma trận record type – purpose – trigger – disposition

Mỗi dòng phải có **record type cụ thể**, **mục đích**, **trigger có thể kiểm chứng** và **hành động kết thúc**.

| Record type | Purpose chính | Trigger minh họa | Hành động sau khi hết căn cứ giữ |
| --- | --- | --- | --- |
| `ORDER_TRANSACTION` | Thực hiện giao dịch, hồ sơ giao dịch. | Order finalized/closed theo quy tắc nghiệp vụ. | Đánh giá giữ phần hồ sơ cần, xóa trường/bản sao thừa. |
| `SHIPPING_CONTACT` | Liên hệ và giao hàng. | Delivery completed + giai đoạn xử lý hậu giao được xác định. | Xóa/rút gọn contact ở nơi không còn dùng, nếu không có nghĩa vụ khác. |
| `INVOICE_RECORD` | Kế toán/chứng từ. | Invoice finalized hoặc mốc khác theo quy định áp dụng. | Archive/hủy theo lịch được pháp chế xác minh; có bằng chứng. |
| `PAYMENT_RECONCILIATION` | Đối soát, tranh chấp thanh toán. | Settlement finalized hoặc dispute closed. | Giữ reference/bút toán cần, bỏ PII ngoài mục đích. |
| `SUPPORT_TICKET` | Giải quyết yêu cầu khách hàng. | Ticket resolved/closed, có xử lý reopen. | Đánh giá xóa ticket/attachment và bản dẫn xuất, trừ scope còn căn cứ. |
| `AUTH_SECURITY_EVENT` | Bảo mật và điều tra. | Event timestamp theo lịch đã duyệt. | Xóa/giảm dữ liệu log hết hạn; ngoại lệ điều tra có phạm vi. |
| `DEBUG_TRACE` | Chẩn đoán sự cố kỹ thuật. | Event captured hoặc incident closed theo policy. | Xóa nhanh theo mục đích, không log raw payload mặc định. |
| `EXPORT_ARTIFACT` | Chia sẻ tập dữ liệu cho bên nhận. | Artifact created hoặc share purpose completed. | Revoke link, xóa file tạm/private, kiểm tra nơi nhận/backup. |
| `TEST_FIXTURE` | Kiểm thử trong chiến dịch cụ thể. | Test campaign completed hoặc TTL đã duyệt. | Cleanup fixture/artifact; dùng synthetic theo mặc định. |
| `BACKUP_RECOVERY_POINT` | Khôi phục sau sự cố. | Snapshot/recovery point creation và window theo BIA. | Provider-aware pruning, bảo toàn khả năng restore. |

**Không đặt số năm cụ thể theo suy đoán.** Record type `INVOICE_RECORD` thường chịu yêu cầu hồ sơ kế toán nhưng thời hạn và mốc chính xác phải được xác định từ **quy định áp dụng, loại tài liệu và điều kiện nghiệp vụ**.

### Một hồ sơ có thể phục vụ nhiều purpose

`ORDER_TRANSACTION` có thể cùng lúc phục vụ fulfillment, customer dispute và accounting. Khi một purpose kết thúc, cần **hạn chế sử dụng cho mục đích đã hết** ngay cả khi record còn phải giữ vì mục đích khác. Không suy “còn một mục đích giữ” thành “tiếp tục dùng record cho mọi purpose”.

## 6. Retention trigger: mốc bắt đầu mới quyết định hạn thực tế

Một quy tắc “giữ N ngày” vô nghĩa nếu không nói rõ **N ngày từ khi nào**.

| Trigger | Ý nghĩa | Rủi ro nếu chọn sai |
| --- | --- | --- |
| `CREATED_AT` | Thời điểm record được tạo/nhận. | Có thể hết hạn khi giao dịch vẫn đang mở. |
| `LAST_UPDATED_AT` | Thời điểm có cập nhật gần nhất. | Một thay đổi metadata nhỏ kéo dài retention vô hạn. |
| `ORDER_CLOSED_AT` | Nghiệp vụ đơn hoàn tất. | Cần định nghĩa closed khác cancelled/refunded. |
| `DELIVERED_AT` | Giao hàng đã hoàn tất. | Không phù hợp với đơn giao thất bại/trả hàng. |
| `INVOICE_FINALIZED_AT` | Chứng từ đã hoàn thành/ban hành. | Hóa đơn nháp và bản phát hành có lifecycle khác. |
| `SETTLEMENT_FINALIZED_AT` | Đối soát khoản thanh toán đã chốt. | Event đến muộn hoặc refund làm thay đổi phạm vi. |
| `TICKET_RESOLVED_AT` | Vụ việc hỗ trợ được kết luận. | Ticket reopen nếu không xử lý có thể xóa nhầm dữ liệu. |
| `INCIDENT_CLOSED_AT` | Điều tra/sự cố đã được đóng. | Chỉ hợp lệ khi incident ID, quyền và scope rõ. |
| `EXPORT_CREATED_AT` | File dẫn xuất được tạo. | Không đồng nhất với thời điểm bên nhận hoàn tất nhu cầu. |
| `RECOVERY_POINT_AT` | Snapshot/backup được tạo. | Không đại diện thời điểm nội dung record nguồn phát sinh. |

### Phân biệt event time và processing time

Một event `order_closed` có thể xảy ra vào ngày D0 nhưng đến hệ thống lifecycle vào D1 do queue delay. Với chính sách lấy mốc **thời điểm nghiệp vụ**, phải lưu event time đáng tin và event ID, không dùng `now()` ở consumer rồi vô tình kéo dài thời hạn.

Ngược lại, với record type được định nghĩa retention từ **ingestion** theo mục đích, processing time có thể là mốc đúng. Điều quan trọng là **định nghĩa và kiểm thử minh bạch**, không chọn một timestamp chung cho tất cả.

### Không tự reset retention khi metadata thay đổi

Nếu rule tính từ `created_at` hoặc `closed_at`, việc sửa nhãn, đổi người phụ trách hoặc thêm cột audit không được tự làm đồng hồ khởi động lại. Trường hợp nghiệp vụ thật sự cần trigger mới phải có **sự kiện và lý do có thể kiểm toán**.

## 7. Tính ngày đủ điều kiện xử lý theo record

Một mô hình logic:

\[
\text{eligible\_at} = \text{trigger\_at} + \text{retention\_duration}
\]

Đây chỉ là **bước tính thời điểm**, chưa bao gồm ngoại lệ hoặc nghĩa vụ còn hiệu lực. Trên mỗi record có thể lưu:

```yaml
record_id: ord_demo_137
record_type: ORDER_TRANSACTION
record_version: 12
tenant_id: tenant_demo
lifecycle_state: CLOSED
retention_policy_id: order_transaction_policy
retention_policy_version: 6
retention_trigger: ORDER_CLOSED
trigger_event_ref: evt_close_demo_137
trigger_at: "2026-11-14T10:20:00Z"
eligible_at: "Tính theo policy đã phê duyệt"
hold_state: NONE
disposition_state: ACTIVE
```

Dữ liệu giả và chuỗi `eligible_at` mang tính mô tả; hệ thống thật phải lưu **mốc thời gian cụ thể**, không phải câu chữ. `retention_policy_version` nên được ràng buộc với rule đã được phê duyệt, và việc áp phiên bản mới cần quy trình migration/re-evaluation.

### Cần phân biệt múi giờ, tháng và năm

- Dùng **instant có timezone/UTC** cho sự kiện, đồng thời giữ timezone nghiệp vụ khi quy tắc phụ thuộc ngày địa phương.
- “Một tháng” theo lịch **không luôn bằng 30 ngày**; năm nhuận và cuối tháng phải được định nghĩa.
- `expires_at` hoặc `eligible_at` nên có semantics rõ: **thời điểm bắt đầu đủ điều kiện**, không phải mốc xóa chắc chắn.
- Khi yêu cầu retention dựa trên **năm tài chính, hết hợp đồng, kết thúc vụ việc** hoặc sự kiện khác, không thay thành một số giây cố định nếu làm sai quy định.
- Không để client tự gửi `eligible_at` để đặt thời hạn ngắn/hạ chính sách.

## 8. Record type cần được xác định từ nguồn đáng tin

Có thể nhận biết record type từ:

- **Business event/state**: hóa đơn đã finalized, ticket đã resolved.
- **Schema/record discriminator**: `record_type` do service sở hữu ghi.
- **Asset registry**: file/object có classification và parent record ID.
- **Document workflow**: văn bản được review và phê duyệt là chứng từ hay bản nháp.
- **Data classification/DLP**: tín hiệu gợi ý cần review, không tự quyết định retention hợp pháp.

**Không tin một trường `record_type=TEMPORARY` do client tự khai** khi nó có thể làm dữ liệu bị xóa sớm. Tương tự, classifier tự động dự đoán “không phải hóa đơn” không đủ để loại hồ sơ khỏi nghĩa vụ lưu giữ.

### Trường hợp UNKNOWN

Nếu không phân loại được record:

1. Gắn `RECORD_TYPE_UNKNOWN` và **owner review**.
2. Áp **chế độ bảo vệ/giới hạn truy cập** phù hợp, không tự công khai.
3. Không tự xóa không thể đảo ngược dựa trên policy gần đúng.
4. Không coi UNKNOWN là lý do **giữ vô hạn không có chủ sở hữu**: cần SLA xử lý và cảnh báo tồn đọng.
5. Khi xác định loại record, tính lại trigger và retention theo rule có thẩm quyền, lưu bằng chứng.

**Fail safely** nghĩa là không làm mất dữ liệu cần giữ hoặc mở lộ dữ liệu chưa được đánh giá; đồng thời có kế hoạch giải quyết UNKNOWN để không biến vùng cách ly thành kho vĩnh viễn.

## 9. Record type, field và attachment có thể có vòng đời khác nhau

Một record type không nhất thiết là đơn vị nhỏ nhất để xóa. `ORDER_TRANSACTION` có thể phải giữ phần chứng từ, nhưng `delivery_phone`, địa chỉ giao, attachment xác minh hoặc ghi chú tự do có thể **không cần giữ cùng thời gian**.

| Thành phần | Mục đích riêng | Hướng thiết kế |
| --- | --- | --- |
| Order core | Hồ sơ giao dịch/trạng thái. | Giữ phần cần theo quy tắc đơn và nghĩa vụ. |
| Shipping contact | Liên hệ giao hàng. | Tách/cắt quyền/giảm trường khi mục đích kết thúc. |
| Invoice | Chứng từ kế toán. | Chính sách record type riêng, không xóa theo TTL của contact. |
| Payment reference | Đối soát và giải quyết hoàn/chargeback. | Chỉ giữ reference/metadata cần; không thu hoặc lưu secret ngoài mục đích. |
| Support note | Xử lý ticket cụ thể. | Gắn ticket lifecycle, kiểm soát PII/secret trong nội dung tự do. |
| Ticket attachment | Chứng cứ hoặc file do khách gửi. | Metadata riêng, phát hiện file quá hạn và bản preview/OCR. |
| Export CSV/PDF | Phân phối dữ liệu đúng người nhận. | Policy riêng cho artifact/URL, khác source. |

**Lựa chọn kiến trúc** có thể là tách bảng theo purpose, lưu structured sections, tách object storage prefix hoặc dùng field-level redaction. Mục tiêu là có thể xử lý một phần **mà không làm hỏng record bắt buộc phải còn nguyên vẹn**.

### Không làm mất integrity khi redaction

Không được sửa nội dung chứng từ đã phát hành theo cách phá tính toàn vẹn nếu hồ sơ phải giữ nguyên. Với tài liệu cần bảo toàn, thiết kế có thể phải **giữ bản gốc có quyền hạn chế** và tạo bản dẫn xuất đã redaction cho mục đích chia sẻ; không tự quyết định tẩy dữ liệu khỏi nguồn có nghĩa vụ.

## 10. Chính sách ưu tiên: nhiều căn cứ và xung đột retention

Một record có thể gắn nhiều purpose/obligation. Cách xử lý không đơn giản là **chọn TTL ngắn nhất** hay **giữ theo TTL dài nhất vô điều kiện**.

Một **decision framework minh họa**:

1. **Xác định purpose/obligation thật sự áp dụng** đối với record và từng thành phần.
2. **Kiểm tra nguồn quy tắc và thẩm quyền**: pháp lý, hợp đồng, chính sách tổ chức và ngoại lệ có hiệu lực.
3. **Tách phạm vi**: nếu một mục đích chỉ cần vài trường, không kéo dài toàn bộ PII ngoài nhu cầu.
4. **Giữ phần phải giữ** trong đúng khoảng/thẩm quyền và hạn chế sử dụng cho mục đích đã hết.
5. **Xóa/giảm phần hết căn cứ** theo quyền và quy trình; không để “một nghĩa vụ” kéo dài mọi derived copy.
6. **Đánh giá hold** có phạm vi và thời hạn review, chỉ ngăn disposition trong phần bị ràng buộc.
7. **Tạo quyết định có chứng cứ** cho record/version/field và cập nhật lineage/backup.

### Ví dụ xung đột

Một đơn đã giao xong nhưng đang có **tranh chấp thanh toán hợp lệ**:

- Thông tin giao nhận có thể không cần cho dashboard.
- Một tập chứng cứ liên quan vụ tranh chấp có thể cần giữ theo quy trình có thẩm quyền.
- Các file debug chứa số điện thoại trong log **không tự thuộc chứng cứ** nếu chưa được xác định/hold đúng scope.
- Sau khi tranh chấp kết thúc, phải **đánh giá lại** thời hạn và những nghĩa vụ còn lại; không giữ mãi theo cờ `dispute=true`.

**Bảo toàn phần cần không đồng nghĩa tiếp tục cho phép mọi truy cập.** Có thể chuyển sang `RESTRICTED_USE` và chỉ cho mục đích còn hiệu lực.

## 11. Legal hold, dispute hold và restriction không phải nút “giữ mãi”

**Hold** là cơ chế **tạm ngăn xử lý disposition đối với dữ liệu nằm trong phạm vi cần bảo toàn**, thường gắn với một vụ việc, nghĩa vụ hoặc hoạt động xác minh. Nó phải có:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `hold_id` | ID có thể kiểm toán. |
| `authority_ref` | Căn cứ/thẩm quyền xác lập. |
| `case_ref` | Vụ việc/tranh chấp hoặc lý do hợp lệ. |
| `scope` | Record, field, tài liệu, tenant và version liên quan. |
| `applied_at` | Thời điểm có hiệu lực. |
| `review_due_at` | Mốc review bắt buộc, không đồng nghĩa tự gỡ hold. |
| `released_at` | Thời điểm có quyết định gỡ hợp lệ. |
| `owners` | Người phê duyệt và vận hành theo trách nhiệm. |
| `access_restriction` | Quyền sử dụng trong thời gian giữ. |

**Quan trọng:** Một hold hết mốc review không được **tự gỡ** nếu chưa có xác minh/ủy quyền; nhưng cũng không nên giữ vô thời hạn chỉ vì không ai kiểm tra. Hệ thống phải cảnh báo quá hạn review.

Không phải mọi record liên quan đến cùng một khách đều thuộc phạm vi hold. Một tranh chấp của hóa đơn A không mặc định giữ toàn bộ lịch sử duyệt web hoặc tài khoản của khách.

### Khi hold được gỡ

Gỡ hold làm record trở lại **quy trình đánh giá retention**, không đồng nghĩa phải xóa ngay; có thể còn mục đích/ nghĩa vụ giữ khác. Ngược lại, việc gỡ hold không được tự mở quyền truy cập dữ liệu đã bị hạn chế.

## 12. Thiết kế retention registry và policy-as-code

Một **policy registry** tập trung giúp các service tra cùng định nghĩa record type, duration, trigger và disposition, có quản lý version.

Mẫu **YAML thiết kế minh họa** (không chạy trực tiếp trong một retention engine cụ thể):

```yaml
policy_id: commerce_record_retention
version: 7
status: APPROVED
owner: data_governance
reviewers:
  - legal_or_compliance
  - data_owner
  - security_privacy
default_for_unknown_record_type: HOLD_FOR_CLASSIFICATION_REVIEW
rules:
  - record_type: SHIPPING_CONTACT
    purpose: ORDER_FULFILLMENT
    trigger_event: DELIVERY_WORKFLOW_CLOSED
    duration_ref: approved_shipping_contact_schedule
    disposition: DELETE_OR_REDACT_FIELDS
    obligations:
      - respect_active_holds
      - reconcile_search_and_cache
      - verify_no_unapproved_copies
  - record_type: INVOICE_RECORD
    purpose: ACCOUNTING_RECORDKEEPING
    trigger_event: INVOICE_FINALIZED
    duration_ref: approved_accounting_schedule
    disposition: POLICY_REVIEW_THEN_ARCHIVE_OR_DELETE
    obligations:
      - preserve_integrity_while_required
      - restrict_non_accounting_use
      - respect_active_holds
  - record_type: DEBUG_TRACE
    purpose: TECHNICAL_DIAGNOSTICS
    trigger_event: LOG_CAPTURED
    duration_ref: approved_short_diagnostics_schedule
    disposition: DELETE
    obligations:
      - prevent_raw_pii_logging
      - delete_indexed_and_exported_copies
  - record_type: EXPORT_ARTIFACT
    purpose: APPROVED_DATA_SHARING
    trigger_event: ARTIFACT_CREATED
    duration_ref: approved_export_artifact_schedule
    disposition: REVOKE_LINK_AND_DELETE_ARTIFACT
    obligations:
      - verify_recipient_and_download_scope
      - reconcile_object_versions_and_cache
```

**Duration references** liên kết tới lịch retention đã được phê duyệt, không phải số năm do lập trình viên đoán. Các nhãn `DELETE_OR_REDACT_FIELDS` và `POLICY_REVIEW_THEN_ARCHIVE_OR_DELETE` phải có **định nghĩa thực thi**; nếu không xác định được hành động an toàn, system đưa vào review chứ không tự xóa.

### Policy registry cần những thuộc tính nào?

- `record_type`, `subtype` và schema/version.
- Purpose/processing activity và căn cứ giữ (reference, không tự suy).
- Trigger, calendar/time semantics, duration reference.
- Jurisdiction/tenant applicability nếu thực sự có khác biệt.
- Disposition/field scope, archive/restriction và các nghĩa vụ downstream.
- Owner, approver, effective version, change history.
- Rule combining và hành vi khi dữ liệu thiếu.
- Cơ chế đánh giá lại khi policy đổi, không chỉ áp cho record mới.
- Bằng chứng restore, deletion và hạn review.

## 13. Gắn chính sách vào record khi tạo và khi chuyển trạng thái

Có hai điểm rủi ro lớn:

1. **Create/ingest:** record không được gắn đúng type/policy nên sống vô hạn hoặc bị xóa nhầm.
2. **Lifecycle transition:** trigger không được phát/nhận nên `eligible_at` sai hoặc null.

### Ví dụ metadata record

```json
{
  "record_id": "ticket_demo_57",
  "record_type": "SUPPORT_TICKET",
  "tenant_id": "tenant_demo",
  "lifecycle_state": "RESOLVED",
  "record_version": 9,
  "retention_policy_ref": "support_ticket_policy",
  "retention_policy_version": 4,
  "trigger_event_ref": "evt_ticket_resolved_57",
  "trigger_at": "2026-11-30T06:30:00Z",
  "eligible_at": null,
  "hold_state": "NONE",
  "disposition_state": "WAITING_FOR_POLICY_EVALUATION"
}
```

`eligible_at=null` trong ví dụ có nghĩa **chưa tính/đánh giá** chứ không phải hết hạn hoặc được giữ mãi. Cần job reconcile, cảnh báo và người chịu trách nhiệm.

### Reopen hoặc version thay đổi

Một ticket `RESOLVED` bị reopen có thể khiến trigger cũ **không còn phù hợp**. Phải có quy tắc rõ: hủy eligible_at, tạo mốc mới sau khi đóng lại hoặc giữ lịch sử theo một nghĩa vụ khác, tùy chính sách. Không đơn giản dùng `last_updated_at` để kéo dài thời hạn mỗi khi ghi comment.

### Data consistency

Ghi trạng thái nghiệp vụ và event cần phối hợp (ví dụ outbox pattern) để tránh DB đã đóng ticket nhưng event trigger không phát. Consumer retention phải idempotent và bỏ qua event cũ/sai version.

## 14. Kiến trúc: policy control plane và lifecycle enforcement

Một hệ thống retention quy mô lớn có thể phân tách:

- **PAP / policy registry:** người có thẩm quyền quản lý rule và phiên bản.
- **PIP / trusted metadata:** data inventory, record type, purpose, label, trigger, hold, owner, lineage.
- **Decision service:** xác định trạng thái `NOT_DUE`, `DUE_FOR_REVIEW`, `ELIGIBLE`, `BLOCKED_BY_HOLD`, `UNKNOWN`.
- **PEP / lifecycle executors:** xóa trường/record, archive, thu hồi link, prune snapshot, xóa index/cache.
- **Evidence/audit:** ghi quyết định và kết quả tối thiểu, theo dõi bản sao chưa xử lý.

```mermaid
flowchart LR
    GOV["Data owner + Legal/Compliance + Security"] --> PAP["Retention policy registry / version"]
    EVENT["Business lifecycle event"] --> META[("Record metadata + trigger")]
    INV[("Data inventory + labels + lineage")] --> DEC["Retention decision service"]
    HOLD[("Authorized holds + restrictions")] --> DEC
    META --> DEC
    PAP --> DEC
    DEC -->|"ELIGIBLE + obligations"| EXEC["Disposition coordinator / PEP"]
    DEC -->|"HOLD / UNKNOWN / NOT_DUE"| REVIEW["Hold, defer or classification review"]
    EXEC --> DB[("Source DB")]
    EXEC --> DER[("Search, cache, file/export, queue")]
    EXEC --> BK["Backup lifecycle / restore reconciliation"]
    EXEC --> AUD[("Minimal evidence + reconciliation")]
```

**Decision service không được chỉ đọc ngày trong một cột rồi xóa.** Trước hành động khó đảo ngược phải kiểm tra trạng thái record mới nhất, rule version, hold, quyền, phụ thuộc nghiệp vụ và trạng thái các bản sao theo chính sách.

### Bốn nguyên tắc an toàn

1. **Fail closed cho hành động không thể đảo ngược** khi thiếu policy, hold hoặc type.
2. **Không biến fail closed thành giữ vô hạn**: có queue review và cảnh báo.
3. **Không dùng lifecycle service làm backdoor truy cập**: chỉ cấp quyền xóa/đọc dữ liệu thật sự cần.
4. **Đối soát kết quả**, không đánh đồng status `DELETE_REQUESTED` với `DELETED_VERIFIED`.

## 15. PostgreSQL schema minh họa: registry, binding, hold và audit

Một mô hình tối thiểu cần tách **policy definition**, **record-level binding**, **hold** và **evidence**.

```sql
-- Chỉ là thiết kế minh họa: khóa ngoại, lịch hiệu lực, quyền RLS,
-- mã hóa, phân vùng và quy tắc quyết định cần điều chỉnh theo sản phẩm.
CREATE TABLE retention_policies (
    policy_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    record_type TEXT NOT NULL,
    trigger_event_type TEXT NOT NULL,
    duration_ref TEXT NOT NULL,
    disposition_action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('DRAFT', 'APPROVED', 'RETIRED')),
    approved_by_ref TEXT,
    PRIMARY KEY (policy_id, policy_version)
);

CREATE TABLE record_retention_bindings (
    tenant_id TEXT NOT NULL,
    record_id TEXT NOT NULL,
    record_type TEXT NOT NULL,
    record_version BIGINT NOT NULL,
    policy_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    trigger_event_ref TEXT,
    trigger_at TIMESTAMPTZ,
    eligible_at TIMESTAMPTZ,
    state TEXT NOT NULL CHECK (
        state IN ('ACTIVE', 'PENDING_EVALUATION', 'DUE_FOR_REVIEW',
                  'DISPOSITION_PENDING', 'DISPOSITION_VERIFIED')
    ),
    PRIMARY KEY (tenant_id, record_id),
    FOREIGN KEY (policy_id, policy_version)
        REFERENCES retention_policies (policy_id, policy_version)
);

CREATE TABLE retention_holds (
    hold_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    record_id TEXT NOT NULL,
    authority_ref TEXT NOT NULL,
    hold_scope_ref TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ
);

CREATE INDEX retention_due_idx
    ON record_retention_bindings (state, eligible_at);

CREATE INDEX retention_hold_scope_idx
    ON retention_holds (tenant_id, record_id, released_at);
```

**Giới hạn ví dụ:**

- `record_id` không mặc nhiên duy nhất qua mọi subtype/asset; schema thật cần khóa định danh chuẩn.
- Một hold có thể áp phạm vi field, nhóm record hoặc document, không chỉ một `record_id`.
- `eligible_at` là **kết quả tính từ rule được xác minh**, không phải trường input tự do từ client.
- Row-level security, quyền tenant, approval version, state transitions, audit/outbox và policy evaluation logic phải được xây thêm.
- Không lưu payload nhạy cảm trong metadata hoặc audit chỉ để chứng minh retention.

## 16. Tính hạn ở application layer: quyết định trước khi ghi

Ví dụ **pseudocode theo phong cách Java/Spring Boot**, không phải service sản xuất hoàn chỉnh:

```java
RetentionBinding bindOnLifecycleEvent(
        TrustedBusinessEvent event, AuthorizedServiceIdentity caller) {

    verifyEventProducerAndTenant(event, caller);

    RecordMetadata record = metadataRepository.loadCurrent(
        event.tenantId(), event.recordId()
    );

    if (record == null || event.recordVersion() < record.version()) {
        throw new InvalidLifecycleEvent("Missing or stale record");
    }

    RetentionPolicy policy = policyRegistry.findApprovedPolicy(
        record.recordType(),
        record.purposeRefs(),
        record.tenantContext()
    );

    if (policy == null || !policy.acceptsTrigger(event.eventType())) {
        return retentionReviewQueue.add(
            record.recordId(), "POLICY_OR_TRIGGER_UNRESOLVED"
        );
    }

    Instant triggerAt = event.verifiedBusinessEventTime();
    Instant eligibleAt = retentionClock.compute(
        triggerAt,
        policy.calendarAwareDuration(),
        policy.businessTimezone()
    );

    return bindingRepository.applyIfVersionMatches(
        record.tenantId(),
        record.recordId(),
        record.version(),
        policy.id(),
        policy.version(),
        event.id(),
        triggerAt,
        eligibleAt
    );
}
```

**Không tin `event_time` hoặc `record_type` từ client không xác thực.** Event phải có provenance, schema và sequence/version; đừng dùng `now()` tùy tiện khi quy tắc đòi mốc nghiệp vụ. Việc tính tháng/năm theo lịch cần rõ timezone và không thể luôn thay bằng `Duration.ofDays(n)`.

### Policy mới có hiệu lực với bản ghi cũ như thế nào?

- `NEW_RECORDS_ONLY`: chỉ áp cho record mới nếu quy trình có căn cứ và được phê duyệt.
- `RECALCULATE_EXISTING`: backfill lại `eligible_at` trên record bị ảnh hưởng với migration và review.
- `GRANDFATHERED`: giữ rule trước cho một nhóm record có điều kiện, phải có lý do và thời điểm kết thúc review.

Đó là **các chiến lược quản trị** chứ không phải giá trị được chọn ngẫu nhiên trong code. Đổi rule không được âm thầm xóa sớm hàng loạt hồ sơ cũ khi chưa kiểm tra tác động.

## 17. Chọn ứng viên disposition: không xóa trực tiếp theo expires_at

Câu lệnh tìm ứng viên có thể như sau:

```sql
-- Chỉ là candidate discovery; KHÔNG DELETE.
SELECT
    b.tenant_id,
    b.record_id,
    b.record_type,
    b.record_version,
    b.policy_id,
    b.policy_version,
    b.eligible_at
FROM record_retention_bindings b
WHERE b.state = 'ACTIVE'
  AND b.eligible_at IS NOT NULL
  AND b.eligible_at <= now()
  AND NOT EXISTS (
      SELECT 1
      FROM retention_holds h
      WHERE h.tenant_id = b.tenant_id
        AND h.record_id = b.record_id
        AND h.released_at IS NULL
  )
ORDER BY b.eligible_at
LIMIT :batch_limit;
```

**Không dùng câu query này như quyết định cuối**: nó chưa đánh giá hold theo nhóm/field, legal obligations từ bên ngoài, record status, source version drift, child records, object copies hoặc khả năng thực thi disposition. Nó chỉ giúp xây **candidate queue** để **revalidate** ngay trước xử lý.

### Điều kiện chống xóa nhầm

- Không có hold/obligation còn hiệu lực trên đúng scope cần xử lý.
- Trigger và `eligible_at` được tính từ policy đúng version.
- Record vẫn thuộc type và trạng thái được phép disposition.
- Không có thao tác nghiệp vụ đang chuyển trạng thái cần được bảo toàn.
- Mục đích còn lại đã được tách phần dữ liệu cần giữ.
- Xác định downstream copies và kế hoạch xử lý chúng.
- Có cách rollback/hạn chế hoặc bảo đảm cho những hành động có hậu quả khó đảo ngược.
- Mỗi thao tác có idempotency, retry, audit và kết quả thực tế.

**Không dùng `DELETE FROM orders WHERE created_at < now() - interval '30 days'`** như “retention policy” chung cho một bảng đa mục đích.

## 18. State machine: “đến hạn” chưa phải “đã xóa”

Nên tách **trạng thái nghiệp vụ** (đơn đã giao, ticket đã giải quyết, hóa đơn finalized) với **trạng thái retention**. Một state machine minh họa:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SCHEDULED: trigger hợp lệ và policy đã xác định
    ACTIVE --> NEEDS_REVIEW: thiếu trigger hoặc record type
    SCHEDULED --> DUE_FOR_REVIEW: eligible_at đến hạn
    SCHEDULED --> BLOCKED_HOLD: hold có hiệu lực
    DUE_FOR_REVIEW --> BLOCKED_HOLD: phát hiện hold/nghĩa vụ
    BLOCKED_HOLD --> DUE_FOR_REVIEW: release hold rồi đánh giá lại
    DUE_FOR_REVIEW --> DISPOSITION_PENDING: guards đạt
    DUE_FOR_REVIEW --> SCHEDULED: policy/mốc đổi
    DISPOSITION_PENDING --> EXECUTING: worker nhận việc
    EXECUTING --> PARTIAL: còn bản sao/chưa xác minh
    EXECUTING --> VERIFIED: kết quả được xác minh
    PARTIAL --> EXECUTING: retry có kiểm soát
    PARTIAL --> DUE_FOR_REVIEW: phát sinh ràng buộc mới
    NEEDS_REVIEW --> SCHEDULED: phân loại và phê duyệt
    VERIFIED --> [*]
```

State machine này **mở rộng** so với cột `state` tối giản trong SQL ở phần trước; implementation thật phải định nghĩa các state và transition tương thích. Không cho phép client tự đổi `VERIFIED`, không tự động xóa chỉ vì `eligible_at` đã qua.

| Trạng thái | Điều đã biết | Điều chưa được phép kết luận |
| --- | --- | --- |
| `SCHEDULED` | Có policy, trigger và hạn cần xét. | Record chưa chắc được xóa tại mốc đó. |
| `DUE_FOR_REVIEW` | Đã tới thời điểm cần đánh giá. | Chưa loại trừ mọi nghĩa vụ và hold. |
| `BLOCKED_HOLD` | Có điều kiện giữ trên scope được xác định. | Không cho phép mọi mục đích khác dùng dữ liệu. |
| `DISPOSITION_PENDING` | Quyết định đang chờ thực thi. | Dữ liệu chưa biến mất. |
| `PARTIAL` | Một số nơi đã xử lý, nơi khác còn lỗi. | Không được báo đã xóa toàn bộ. |
| `VERIFIED` | Outcome trong phạm vi kiểm soát được xác minh. | Không chứng minh bên nhận đã tải file không còn copy. |

## 19. Batch disposition với concurrency, idempotency và retry

Một job cleanup phải an toàn khi nhiều worker chạy, lifecycle event đến muộn hoặc record thay đổi giữa lúc chọn ứng viên và lúc thực thi.

Ví dụ lấy ứng viên rồi **đưa vào review**, chưa thực hiện `DELETE`:

```sql
-- Chạy trong transaction. Không phải lệnh xóa.
WITH picked AS (
    SELECT tenant_id, record_id
    FROM record_retention_bindings
    WHERE state = 'ACTIVE'
      AND eligible_at IS NOT NULL
      AND eligible_at <= now()
    ORDER BY eligible_at, tenant_id, record_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_limit
)
UPDATE record_retention_bindings b
SET state = 'DUE_FOR_REVIEW'
FROM picked p
WHERE b.tenant_id = p.tenant_id
  AND b.record_id = p.record_id
RETURNING
    b.tenant_id, b.record_id, b.record_type, b.record_version,
    b.policy_id, b.policy_version, b.eligible_at;
```

Sau khi lấy batch, **vẫn phải revalidate**: hold theo record hoặc nhóm, nghĩa vụ còn lại, phiên bản record hiện tại, rule version, tình trạng child records và phạm vi field được xử lý. `FOR UPDATE SKIP LOCKED` giúp worker không tranh cùng row, nhưng **không đồng bộ** mọi object store, partner và index bên ngoài database.

### Idempotency và saga

Một thao tác disposition nên có `operation_ref` gắn với record/version/action/policy; job retry phải xử lý được kết quả `already_deleted`. Khi cần phối hợp DB và event, cân nhắc **transactional outbox**; với nhiều hệ thống không có transaction phân tán, áp **workflow/saga và reconciliation**, không giả vờ mọi bước commit nguyên tử.

```text
operation_ref: disp_demo_204
tenant_ref: tenant_demo
record_ref: ticket_demo_57
expected_record_version: 9
policy_ref: support_ticket_policy_v4
action: DELETE_APPROVED_ATTACHMENT
source_status: PENDING
search_index_status: PENDING
object_storage_status: PENDING
backup_restore_reconciliation: REGISTERED
```

**Không lưu payload nhạy cảm cần xóa vào bản ghi thao tác**; ID cũng có thể liên kết cá nhân nên có quyền/retention riêng. Nếu xóa source thành công nhưng index còn dữ liệu, chuyển `PARTIAL`, retry và cảnh báo thay vì tuyên bố thành công.

## 20. Disposition: delete, field removal, archive và restriction khác nhau

| Outcome | Ý nghĩa | Khi cần xét | Giới hạn |
| --- | --- | --- | --- |
| **Hard delete** | Xóa nguồn trong phạm vi được phép. | Hết căn cứ giữ, guards đạt. | Khó đảo ngược; có thể còn backup và bản ngoài hệ thống. |
| **Field deletion/redaction** | Loại trường/đoạn ngoài mục đích. | Order core còn giữ nhưng contact hết nhu cầu. | Không phá integrity của hồ sơ phải bảo toàn nguyên vẹn. |
| **Restricted use** | Giữ nhưng chặn mục đích/người đọc không còn được phép. | Chứng từ/tranh chấp còn nghĩa vụ. | Dữ liệu vẫn còn và phải bảo vệ. |
| **Archive** | Chuyển sang kho ít truy cập. | Hồ sơ có lịch lưu dài và quyền hạn chế. | Archive không phải xóa, vẫn cần retention và key. |
| **Pseudonymization** | Thay ID bằng tham chiếu có thể còn mapping. | Phân tích cần liên kết dưới quyền. | Không tự trở thành dữ liệu ẩn danh. |
| **Anonymization có đánh giá** | Biến đổi để không còn khả năng nhận diện theo tiêu chí/bối cảnh phù hợp. | Khi phương pháp và kết quả được thẩm định. | Hash, masked email, nhóm nhỏ có thể còn nhận diện. |
| **Revoke + delete export** | Chặn tải mới và xử lý file server. | Export artifact hết mục đích. | Không thu hồi file người nhận đã tải. |
| **Backup pruning** | Xóa recovery point hết hạn bằng công cụ phù hợp. | Theo lịch DR và dependency. | Không phá chain hoặc mục tiêu RPO/RTO. |

**Outcome phải có phép kiểm chứng riêng.** Chuyển `archived=true` không đáp ứng yêu cầu xóa nếu không còn căn cứ giữ. Một `anonymize` script chỉ thay email bằng dấu sao không đủ chứng minh ẩn danh.

### Source và bản dẫn xuất độc lập về lifecycle

`INVOICE_RECORD` có thể được giữ theo nghĩa vụ, trong khi `EXPORT_ARTIFACT` tạo từ invoice để gửi đối tác chỉ cần tồn tại trong phạm vi chia sẻ đã duyệt. Chúng liên kết nguồn qua lineage, nhưng **không đương nhiên kế thừa cùng ngày hết hạn**.

## 21. Yêu cầu xóa dữ liệu cá nhân và record type

Khi có yêu cầu xóa hoặc hạn chế sử dụng đã được xác minh, retention engine **không thể chỉ chạy một câu SQL xóa toàn bộ theo customer ID**.

Quy trình tham khảo:

1. Xác minh yêu cầu, đúng chủ thể và phạm vi theo quy trình phù hợp; không thu thừa dữ liệu để xác minh.
2. Tra inventory và lineage để biết các record types, fields và bản sao.
3. Đánh giá **purpose nào kết thúc, nghĩa vụ giữ nào còn** và điều kiện áp dụng độc lập.
4. Xóa/giảm phần đã hết căn cứ trong phạm vi cho phép; nếu phải giữ hồ sơ, hạn chế mục đích và người truy cập.
5. Xử lý bản dẫn xuất ở cache, index, export, event, file, partner trong phạm vi kiểm soát.
6. Đánh dấu bản backup cần **reapply deletion/restriction** khi restore.
7. Ghi quyết định tối thiểu, ngoại lệ và giới hạn thực tế thay vì chép nội dung phải xóa vào audit.

**Không đồng nhất “người dùng rút consent cho marketing” với “mọi chứng từ kế toán đều được xóa”**, nhưng cũng không dùng một nghĩa vụ giữ chứng từ làm lý do tiếp tục marketing bằng dữ liệu ấy. Đánh giá phải theo loại record và **mục đích cụ thể**, với sự tham gia của người có thẩm quyền.

## 22. Record type cho dữ liệu phi cấu trúc và attachment

Một file PDF/DOCX/XLSX hoặc ảnh có thể chứa:

- Nội dung tài liệu chính.
- Dữ liệu cá nhân/financial trong nội dung.
- Comment, Track Changes, hidden sheet hoặc speaker notes.
- Metadata tác giả, thời gian, vị trí, tên file.
- OCR text, thumbnail, preview hoặc index.
- File nhúng, phiên bản trước hoặc backup của object.

**Extension không phải record type.** Cùng là PDF nhưng có thể là hóa đơn, hợp đồng, file debug, ảnh hồ sơ hỗ trợ hoặc tài liệu public đã được duyệt. Mỗi loại có trigger và rule khác.

Metadata mẫu cho một attachment giả:

```yaml
document_id: doc_demo_002
parent_record_ref: ticket_demo_57
record_type: SUPPORT_ATTACHMENT
document_subtype: REPRO_SCREENSHOT
classification: CONFIDENTIAL
categories: [PERSONAL, UNSTRUCTURED]
content_version: 3
retention_policy_ref: support_attachment_policy_v4
trigger_ref: ticket_resolved_event
derived_assets:
  - preview_ref
  - ocr_text_ref
  - search_index_ref
```

Một attachment có thể **kế thừa trigger từ ticket** nhưng có override được phê duyệt nếu nó là chứng cứ thuộc scope tranh chấp; không cho đổi subtype từ client để né retention. Khi disposition cần tìm cả object gốc, OCR/index, preview và bản copy test. Che chữ trên PDF bằng hình khối không phải xóa dữ liệu nếu text layer còn trích xuất được.

**Không tự chỉnh sửa chứng từ phải bảo toàn** theo cách phá tính toàn vẹn. Có thể giữ bản gốc với quyền hạn chế và tạo bản dẫn xuất redacted riêng cho chia sẻ.

## 23. Event, CDC và queue có đồng hồ retention riêng

Trong hệ thống event-driven cần phân biệt:

- **Record retention** theo business trigger.
- **Message retention** theo thời gian publish/ingest trên broker.
- **Retry/DLQ retention** theo nhu cầu xử lý sự cố.
- **Replay/archive retention** theo nhu cầu phục hồi.
- **Audit history retention** theo loại hồ sơ kiểm toán.

**TTL của queue không phải TTL của order.** Event `order_closed` đến muộn không tự kéo dài lifecycle của source; một message đã hết TTL cũng không có nghĩa được xóa chứng từ từ database.

| Nơi dữ liệu đi qua | Vấn đề | Yêu cầu |
| --- | --- | --- |
| Producer/outbox | Phát event chứa cả raw entity. | Schema allowlist, version, purpose và tenant. |
| Consumer | Dùng timestamp lúc nhận thay event time. | Trigger semantics được xác minh. |
| Retry/DLQ | Lưu raw PII vô hạn vì job lỗi. | Quyền, hạn lưu, giảm payload và cleanup. |
| Replay | Ghi lại record đã xóa từ event cũ. | Tombstone/change ledger, idempotency, version. |
| CDC | Truyền mọi cột đến mọi consumer. | Field/purpose filtering và downstream policy. |
| Deletion notification | Chỉ phát `DELETE` event mà không kiểm tra đích. | Reconciliation, acknowledgment và trạng thái `PARTIAL` khi cần. |

Tombstone hoặc sự kiện `RECORD_RESTRICTED` có thể giúp consumer xử lý bản sao, nhưng **không tự chứng minh bản sao đã biến mất**. Sổ tombstone nên chứa tham chiếu tối thiểu đủ xử lý, có quyền/retention riêng và không tái lưu payload phải xóa.

## 24. Search, cache, warehouse và dữ liệu dẫn xuất

```mermaid
flowchart TD
    ORDER["Order source"] --> CONTACT["Shipping contact"]
    ORDER --> INVOICE["Invoice record"]
    ORDER --> EVENT["Minimal event"]
    ORDER --> WAREHOUSE["Analytics fact"]
    ORDER --> EXPORT["Temporary export"]
    CONTACT --> CACHE["Delivery cache"]
    CONTACT --> PARTNER["Approved carrier"]
    EXPORT --> LINK["Share link"]
    EXPORT --> OBJECT["Object versions / backups"]
    ORDER --> SNAP["Recovery snapshot"]
    INVOICE --> ARCHIVE["Restricted accounting archive"]
```

**Các nhánh không có nghĩa cùng TTL.** Record contact có thể hết mục đích vận chuyển trước invoice; export phải được dọn theo mục đích chia sẻ, còn snapshot có cửa sổ phục hồi riêng.

| Dẫn xuất | Cần theo dõi | Khi source thay đổi hoặc hết hạn |
| --- | --- | --- |
| **Search index** | Text/snippet, ACL, OCR, source version. | Xóa/reindex, kiểm tra cached snippets. |
| **Cache** | DTO chứa PII và quyền/nhãn cũ. | Invalidate theo record/purpose, không để cross-tenant. |
| **Warehouse** | Raw copy, join, fact, aggregate. | Retention theo use case và re-identification risk. |
| **Feature/vector store** | Định danh, embedding và bản liên kết. | Có lineage và policy riêng, không mặc định là anonymous. |
| **Preview** | Ảnh/metadata có thể chứa nội dung nhạy cảm. | Xóa đúng object/version/CDN. |
| **Export** | File CSV/PDF/JSON, recipient và grant. | Hết quyền tải khác với xóa artifact. |

Mục tiêu alignment là **không có bản sao bị quên** và mỗi bản dẫn xuất chỉ giữ phần cần cho purpose/obligation của nó. Nếu nguồn được giữ hợp lệ, downstream analytics vẫn có thể phải xóa field không cần.

## 25. Log và audit phải có record type độc lập

Log kỹ thuật không thể kế thừa thời hạn của chứng từ nghiệp vụ chỉ vì chúng cùng nhắc đến một giao dịch.

| Record type | Mục đích | Cách thiết kế |
| --- | --- | --- |
| `DEBUG_TRACE` | Chẩn đoán lỗi ngắn hạn. | Không raw request body, TTL phù hợp. |
| `SECURITY_EVENT` | Phát hiện và điều tra bảo mật. | Quy tắc riêng và hold đúng incident scope. |
| `BUSINESS_AUDIT` | Giải trình thay đổi nghiệp vụ. | Metadata cần theo hồ sơ, không lưu thừa PII. |
| `RETENTION_AUDIT` | Chứng minh disposition/hold. | Chỉ record/policy/operation ref và outcome. |
| `ACCESS_LOG` | Vận hành và kiểm soát truy cập. | Quyền, trường được phép và hạn lưu riêng. |

Log có thể lộ query parameters, bearer share URL, token, địa chỉ hoặc stack trace chứa payload. **Không thêm dữ liệu nhạy cảm vào audit để chứng minh đã xóa.**

```json
{
  "event": "retention_disposition_verified",
  "operation_ref": "disp_demo_204",
  "record_type": "SUPPORT_ATTACHMENT",
  "policy_ref": "support_attachment_policy_v4",
  "action": "DELETE_OBJECT",
  "outcome": "VERIFIED",
  "derived_copy_check": "COMPLETED"
}
```

Các ID vẫn có thể liên kết cá nhân; phải bảo vệ bản audit và có schedule của chính nó.

## 26. Export, share link và đối tác nhận dữ liệu

Một `EXPORT_ARTIFACT` phải có lifecycle riêng dù nguồn là `INVOICE_RECORD`.

**Ba thời hạn khác nhau:** thời hạn giữ **source**, thời hạn giữ **file export trên server**, và thời gian **share grant/link có hiệu lực**. Link hết hạn không tự xóa CSV đã xuất; xóa file trên server không tự xóa các bản mà đối tác đã tải.

Điểm review quan trọng:

- Chỉ tạo row/field projection cần thiết cho recipient/purpose.
- File xuất private từ đầu, không tạo ở public bucket rồi đổi ACL.
- Kiểm tra PDF/Office hidden content, CSV formula injection và metadata trước phát hành.
- Ràng buộc approval vào artifact version/content digest phù hợp, không chia sẻ file thay đổi sau review.
- Chọn authenticated gateway khi cần ràng buộc danh tính và revoke nhanh; presigned/bearer URL có giới hạn thu hồi và rủi ro chuyển tiếp.
- Có retention cho file tạm, chunk, object version, cache, CDN, log và backup.
- Ghi tình trạng xử lý ở bên nhận theo phạm vi hợp đồng/khả năng thực tế, không hứa thu hồi file đã tải.

**Nếu dữ liệu có căn cứ giữ ở source, bản copy dùng để giao nhận hoặc đối soát không mặc nhiên được giữ cùng thời hạn.** Đây là kết quả trực tiếp của retention theo record type và purpose.

## 27. Backup và snapshot: cần chính sách riêng và restore reconciliation

Snapshot/backup có thể lưu **bản lịch sử của record đã bị xóa hoặc hạn chế sử dụng ở production**. Một số nền tảng không cho xóa chọn lọc một record trong snapshot bất biến; xóa thủ công một file incremental có thể làm đứt chuỗi phục hồi.

Vì thế phải tách:

- **Operational source disposition:** xử lý record/field tại hệ thống đang phục vụ.
- **Recovery-point retention:** giữ snapshot/base backup/transaction logs theo RPO/RTO, BIA và nghĩa vụ phù hợp.
- **Provider-aware pruning:** dọn recovery points hết hạn mà vẫn khôi phục được các điểm bắt buộc.
- **Restore reconciliation:** áp lại trạng thái xóa, quyền, nhãn và hạn chế xử lý **phát sinh sau mốc snapshot** trước khi dữ liệu được phục vụ.
- **Independent DR copy:** bản phục hồi có vị trí, encryption, quyền restore/delete và retention riêng.

### Kịch bản tái xuất hiện dữ liệu

```text
D0: Snapshot chứa hồ sơ cust_demo_3.
D1: Yêu cầu xóa hợp lệ được thực hiện tại source.
D2: Database gặp sự cố; restore từ snapshot D0.
Risk: cust_demo_3 có thể được phục vụ lại nếu mở API ngay.

Required:
  1. Restore vào phạm vi cô lập có kiểm soát
  2. Đọc sổ change/deletion/restriction tối thiểu đáng tin
  3. Áp lại trạng thái sau snapshot và kiểm tra kết quả
  4. Đồng bộ search/cache/queue và quyền
  5. Đối soát dữ liệu nghiệp vụ, RPO/RTO và security
  6. Chỉ đưa dịch vụ vào phục vụ khi điều kiện đạt
```

Sổ thay đổi dùng cho restore **không được trở thành một database chứa toàn bộ dữ liệu đã xóa**; chỉ giữ tham chiếu/timestamp/action và bằng chứng cần thiết, với quyền và retention riêng.

**Không giảm retention của backup nếu chưa chứng minh vẫn đáp ứng mục tiêu phục hồi.** Giảm snapshot phải theo dependency graph, version, retention lock, vùng lưu và restore drills. Khi còn bản backup theo căn cứ được duyệt, mô tả trung thực phạm vi còn giữ và cách ngăn dữ liệu đã xóa tái phục vụ; không tuyên bố dữ liệu đã bị xóa vật lý ở mọi nơi nếu chưa xác minh.

## 28. Thay đổi policy, migration và backfill cho record cũ

Retention schedule có thể đổi vì chính sách/ nghĩa vụ mới, sản phẩm thay đổi, phát hiện một record type bị phân loại nhầm, hoặc vì hệ thống tạo bản sao không cần. Thay rule phải xét dữ liệu **đang tồn tại** chứ không chỉ các record được tạo mới.

### Quy trình triển khai thay đổi

1. **Impact analysis:** tìm record types, source/tenant, version và derived assets bị ảnh hưởng.
2. **Review policy:** xác minh purpose, nghĩa vụ, trigger, mốc lịch, disposition và người duyệt.
3. **Snapshot metadata:** lấy danh sách record/version/eligible_at và hold, không copy payload nhạy cảm.
4. **Dry-run:** tính số record sẽ đến hạn, không còn rule, bị hold hoặc xung đột nghĩa vụ.
5. **Diff:** so kết quả policy mới/cũ, đặc biệt những record **bị xóa sớm hơn**.
6. **Approval:** reviewer có thẩm quyền xác nhận tác động, separation of duties khi cần.
7. **Canary:** thử một nhóm nhỏ đủ đại diện, đo dữ liệu và downstream thực tế.
8. **Migration/backfill:** cập nhật binding có version/concurrency guard, không tự ghi đè quy tắc cũ.
9. **Reconciliation:** tìm record cũ chưa có trigger hoặc `eligible_at` null, tránh giữ vô hạn do migration thiếu.
10. **Monitoring:** theo dõi early deletion, backlog, hold review, lỗi bản sao và chất lượng restore.

### Ví dụ sai lệch cần tránh

Một chính sách `SUPPORT_TICKET` cũ dùng `created_at`, chính sách mới dùng `resolved_at`. Nếu chỉ áp cho ticket tạo sau ngày triển khai, ticket cũ có thể vẫn hết hạn **trước khi được giải quyết**.

Phải xác định effective period, đánh giá lại ticket còn mở và có cơ chế backfill; không ghi `trigger_at=now()` cho mọi record để dễ chạy, vì sẽ kéo dài hoặc làm sai hạn một cách thiếu căn cứ.

## 29. Đổi record type và chống dùng nhãn để né retention

Một tài liệu bắt đầu là `DRAFT_DOCUMENT`, sau khi ký/phát hành trở thành `SIGNED_CONTRACT`. Nếu không chuyển policy, job dọn bản nháp có thể xóa nhầm hợp đồng có nghĩa vụ giữ.

**Quy tắc khi đổi type:**

- Chỉ workflow có thẩm quyền được gán lại record type.
- Ghi `old_type`, `new_type`, business event, source version, người duyệt và reason code.
- Tính lại retention binding theo rule đã được duyệt; kiểm tra trigger thực tế.
- Không để client gọi `record_type=TEMPORARY` nhằm rút ngắn hạn.
- Kiểm tra các bản cũ/bản dẫn xuất vì chúng có thể cần type và chính sách khác nhau.
- Nếu classifier hoặc schema mâu thuẫn, **chặn hành động xóa khó đảo ngược**, đưa review có SLA.
- Việc phân loại lại nhãn nhạy cảm **không tự đổi record type**; đó là hai trục metadata khác nhau.

Một hợp đồng đã được redact để công bố có thể tạo **derived public artifact** riêng. Bản nguồn vẫn có record type và classification theo nghĩa vụ của nó; không hạ nhãn/hạn giữ cho toàn bộ source chỉ vì một bản dẫn xuất được phép công bố.

## 30. KPI và observability cho retention theo record type

| KPI | Câu hỏi cần trả lời | Cách dùng an toàn |
| --- | --- | --- |
| **Policy coverage** | Có bao nhiêu record types có owner, rule, trigger, disposition hợp lệ? | Phát hiện type thiếu policy/approver. |
| **Unknown/misclassified type rate** | Có bao nhiêu record chưa biết hoặc gắn sai type? | Review theo tác động, không xóa liều. |
| **Binding without eligible_at** | Bao nhiêu record đã có trigger nhưng không tính được hạn? | Reconcile và báo SLA review. |
| **Trigger propagation lag** | Event nghiệp vụ đến lifecycle engine trễ bao lâu? | Tìm queue/outbox lỗi và missed transitions. |
| **Policy version drift** | Bao nhiêu binding hoặc worker dùng rule không còn đúng? | Theo dõi backfill và canary. |
| **Overdue disposition backlog** | Bao nhiêu record đủ điều kiện nhưng chưa xử lý? | Tách hold, exception, lỗi kỹ thuật và chờ review. |
| **Hold review overdue** | Có hold quá hạn đánh giá mà chưa có quyết định? | Escalation, không tự gỡ hold. |
| **Verified disposition rate** | Bao nhiêu thao tác hoàn tất đúng outcome ở source/downstream? | Không coi `DELETE_REQUESTED` là thành công. |
| **Partial deletion / copy drift** | Cache/index/export vẫn còn sau khi source đã xử lý? | Cảnh báo và retry theo lineage. |
| **Unnecessary sensitive retention** | Những field/asset nào còn ngoài purpose? | Đo scope, không chỉ số row. |
| **Early deletion incident count** | Có xóa trước khi hết nghĩa vụ/trước trigger hợp lệ? | Chỉ tiêu an toàn nghiêm trọng. |
| **Restore reappearance incidents** | Record đã xóa/hạn chế có tái phục vụ từ backup? | Kiểm tra restore ledger và drills. |
| **Unknown external copies** | Có file/clone/export nằm ngoài inventory? | Rà soát data map và quyền. |

**Đếm số gigabyte đã xóa không đủ.** Có thể tối ưu dung lượng nhưng làm mất chứng từ cần giữ, hoặc xóa source mà bỏ sót PII trong search index. KPI phải đo đồng thời **minimization, giữ đủ hồ sơ hợp lệ, tính toàn vẹn, khả năng phục hồi và mức hoàn thành ở downstream**.

Audit retention chỉ nên ghi **decision ID, record type, policy/version, operation ref, action, outcome, timestamps và bản sao còn chờ** ở mức đủ, không tạo thêm một nơi chứa raw dữ liệu cá nhân.

## 31. Negative tests và property-based tests

Bộ kiểm thử retention cần chứng minh cả **không xóa sớm** lẫn **không giữ thừa**.

| Test case | Đầu vào/tình huống | Kết quả cần có |
| --- | --- | --- |
| Hóa đơn còn nghĩa vụ | Cleanup job đơn hàng chạm invoice. | Chặn xóa theo TTL order; bảo toàn hồ sơ đúng rule. |
| Shipping contact hết purpose | Đơn đã giao và hết cửa sổ được duyệt. | Xóa/rút gọn phần contact, không xóa chứng từ cần. |
| Ticket reopened | Ticket từng resolved rồi mở lại. | Re-evaluate trigger, không xóa theo mốc cũ nếu không còn phù hợp. |
| Event đến muộn | `CLOSED` event nhận sau ngày xảy ra. | Dùng đúng event time/trusted trigger, không reset tùy tiện. |
| Event trùng | Cùng close event được phát hai lần. | Idempotent, không kéo dài hạn hay tạo hai thao tác. |
| Record type giả | Client tự khai `TEMPORARY` cho invoice. | Không tin client; cần nguồn phân loại có thẩm quyền. |
| UNKNOWN type | Không có approved policy. | Không xóa; đưa review có owner/SLA. |
| Policy rút ngắn hạn | Đổi rule làm nhiều record due ngay. | Dry-run, review, migration, không xóa không có kiểm soát. |
| Hold scope hẹp | Hold cho invoice A, không cho invoice B. | Giữ A đúng scope, không giữ B vô hạn vì hold của A. |
| Hold quá hạn review | Chưa có lệnh release hợp lệ. | Escalation, không tự bỏ hold. |
| Record đa mục đích | Fulfillment hết, accounting còn. | Hạn chế mục đích cũ; giữ phần bắt buộc. |
| TOCTOU | Record/version đổi giữa review và delete. | Hủy hoặc tính lại quyết định khi version mismatch. |
| Worker chạy đồng thời | Hai worker cùng chọn record due. | Không thực hiện disposition trùng/sai scope. |
| Backup incremental | Prune một điểm còn dependency. | Không phá chuỗi phục hồi. |
| Queue replay | Message cũ cố tái tạo record đã xóa. | Tombstone/restriction được áp. |
| Search/OCR | Source đã xóa nhưng snippet còn. | Trạng thái `PARTIAL`, có xử lý tiếp và verification. |
| Export link | Link hết hạn nhưng file object còn. | Áp retention artifact riêng, không báo file đã xóa. |
| Restore snapshot | Record bị xóa sau mốc snapshot. | Reapply deletion/restriction trước phục vụ. |
| Log audit | Disposition ghi raw PII trong event log. | Test fail; chỉ metadata tối thiểu. |
| Calendar edge | Trigger cuối tháng, năm nhuận, timezone khác. | Eligible_at đúng định nghĩa lịch đã phê duyệt. |
| Nonproduction clone | Staging giữ PII quá hạn. | Có owner, scope, cleanup và cảnh báo. |

### Các bất biến

```text
A. No irreversible deletion without trusted record type and approved rule.
B. eligible_at must derive from a verified trigger and policy version.
C. Hold blocks disposition only for its applicable scope.
D. Ending one purpose never grants access for another purpose.
E. Changes to record/version invalidate stale deletion decisions.
F. Source disposition triggers reconciliation of controllable copies.
G. Restored data cannot bypass post-snapshot deletion/restriction.
H. Retention audit never stores the sensitive payload being disposed.
I. Obligatory records remain available and intact for the required purpose.
J. Missing policies cannot silently become indefinite retention.
```

Dùng **synthetic fixtures** để kiểm thử mọi trạng thái và biên thời gian; không sử dụng dữ liệu khách thật cho thử nghiệm destructive delete.

## 32. Anti-pattern thường gặp

**“Một TTL cho toàn bảng orders là đủ.”** Bảng chứa invoice, contact, payment, tranh chấp và trạng thái với vòng đời khác nhau.

**“Nhãn Restricted phải lưu lâu hơn.”** Classification nói về bảo vệ, không ấn định retention.

**“Public thì có thể xóa ngay.”** Bản công bố có thể có nghĩa vụ/hồ sơ công bố riêng.

**“Lấy mọi mốc từ created_at.”** Ticket, hóa đơn, settlement hoặc hợp đồng có trigger nghiệp vụ khác.

**“Cứ update metadata là reset expires_at.”** Một sửa đổi nhỏ có thể kéo dài giữ vô hạn.

**“Chọn thời hạn dài nhất luôn an toàn.”** Có thể giữ PII/derived copies ngoài mục đích thật sự.

**“Chọn thời hạn ngắn nhất để tối thiểu hóa.”** Có thể làm mất hồ sơ cần giữ, phá integrity.

**“Bật legal_hold=true cho mọi record của khách.”** Hold cần thẩm quyền, scope, review và mục đích.

**“Hold quá hạn review thì tự gỡ.”** Quá hạn review không đồng nghĩa có quyền release.

**“Type UNKNOWN thì giữ mãi.”** Dễ tạo backlog vô chủ; phải review có SLA.

**“DELETE trong database xong là xóa hết.”** Index, preview, event, export, object versions và backup có vòng đời riêng.

**“Mask vài ký tự là đã ẩn danh/xóa.”** Masking hoặc pseudonymization vẫn có thể liên kết cá nhân.

**“Archive nghĩa là không còn giữ dữ liệu.”** Archive vẫn là storage, cần quyền/retention riêng.

**“Job reported success nghĩa là hoàn toàn verified.”** Cần kiểm tra kết quả source, downstream và giới hạn với bên nhận.

**“Restore từ snapshot cũ không cần kiểm tra quyền/xóa.”** Có thể tái phục vụ dữ liệu đã xử lý sau snapshot.

## 33. Case study: retention cho nền tảng bán hàng đa mục đích

**Bối cảnh:** Hệ thống có `orders`, `payments`, `invoices`, `support_tickets`, `audit_logs`, `analytics`, `exports`, `snapshots` và môi trường staging. Bảng `orders` có contact, shipping address, invoice reference, trạng thái và ghi chú. Job đêm đang xóa toàn bộ `orders` theo `created_at`; mặt khác `support_tickets`, export và log không có expiry. Một số giao dịch còn tranh chấp. Event hoàn tất đơn có thể đến muộn, còn staging thỉnh thoảng clone production.

### Bài tập

1. Thiết kế taxonomy ít nhất **8 record types**, liên kết nguồn, purpose, owner và classification.
2. Viết retention matrix với `ORDER_TRANSACTION`, `SHIPPING_CONTACT`, `INVOICE_RECORD`, `PAYMENT_RECONCILIATION`, `SUPPORT_TICKET`, `DEBUG_TRACE`, `EXPORT_ARTIFACT` và `BACKUP_RECOVERY_POINT`.
3. Định nghĩa trigger từng type; chỉ ra lỗi khi dùng `created_at` chung.
4. Xác định field/attachment có thể xóa/rút gọn sớm hơn whole record.
5. Thiết kế dispute hold có scope, authority, review, release và hạn chế quyền.
6. Viết quy trình từ candidate selection đến `VERIFIED`, có idempotency, version check và xử lý `PARTIAL`.
7. Liệt kê cache, index, DLQ, export, CDN, backup, clone và partner cần đối soát.
8. Mô tả **restore reconciliation** khi snapshot có record đã bị xóa sau mốc backup.
9. Nêu tám negative tests và năm KPI đo đúng retention.
10. Trình bày vì sao yêu cầu xóa dữ liệu cho một purpose không tự đồng nghĩa xóa mọi chứng từ có nghĩa vụ giữ.

### Hướng giải tham khảo

| Record type | Trigger minh họa | Hành động/kiểm soát |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Order finalized/closed theo nghiệp vụ. | Giữ phần hồ sơ cần, xử lý derived copies. |
| `SHIPPING_CONTACT` | Delivery workflow closed. | Rút gọn/xóa contact sau khi không còn căn cứ sử dụng. |
| `INVOICE_RECORD` | Invoice finalized hoặc mốc bắt buộc đã xác minh. | Bảo toàn chứng từ và hạn chế truy cập. |
| `PAYMENT_RECONCILIATION` | Settlement/dispute finalized. | Giữ reference cần, hold đúng phạm vi khi tranh chấp. |
| `SUPPORT_TICKET` | Ticket resolved/closed, có xử lý reopen. | Xử lý note, attachment, OCR và preview. |
| `DEBUG_TRACE` | Log captured hoặc incident closed theo mục đích. | Giảm payload, xóa theo schedule riêng. |
| `EXPORT_ARTIFACT` | File created / share purpose complete. | Revoke grant, xóa file private/cache/object versions theo rule. |
| `BACKUP_RECOVERY_POINT` | Snapshot creation + recovery window. | Provider-aware prune, restore reconciliation. |

**Với yêu cầu xóa:** phân biệt phần phục vụ marketing/hỗ trợ đã hết căn cứ với phần hồ sơ giao dịch đang có nghĩa vụ giữ. Chỉ cho phép mục đích còn hợp lệ; không kéo dài mọi PII vì một invoice cần bảo toàn.

**Negative tests:** hóa đơn bị chọn nhầm bởi order cleanup; hold sai scope; ticket reopened; trigger event đến muộn; năm nhuận; rule missing; event replay hồi sinh record; export link expired nhưng file chưa xóa; backup restore tái hiện record; staging clone quá hạn.

**KPI:** coverage, null eligible_at backlog, early deletion incidents, overdue disposition, hold review backlog, verified copy cleanup, restore reappearance incidents và unnecessary sensitive retention.

**Tiêu chí đạt:** Có thể trả lời **giữ phần nào, vì sao, tính từ khi nào, ai được dùng, lúc nào xử lý và cách biết bản sao đã được kiểm soát**.

## 34. Checklist retention theo record type

- [ ] Taxonomy record type rõ nghĩa nghiệp vụ, không chỉ theo tên bảng/extension.
- [ ] Inventory/data map bao gồm source, field, attachment, log, event, export, backup và clone.
- [ ] Phân biệt record type, category, classification, purpose, retention rule và access policy.
- [ ] Mỗi type có owner, schedule, trigger, disposition và người duyệt.
- [ ] Không suy thời hạn lưu từ mức nhạy cảm hoặc một TTL cho mọi bảng.
- [ ] Trigger có event semantics, timezone và timestamp đáng tin; không reset do sửa metadata.
- [ ] Hỗ trợ tháng/năm lịch, effective time và as-of khi cần.
- [ ] Binding lưu policy/version và eligible_at; trạng thái null/UNKNOWN có SLA xử lý.
- [ ] Có quy tắc cho đổi type, reopen, event trễ/trùng và policy version change.
- [ ] Record đa purpose có thể giữ phần cần và ngừng mục đích hết hiệu lực.
- [ ] Field/attachment với vòng đời khác có scope disposition riêng.
- [ ] Legal/dispute hold có authority, phạm vi, review/release; không giữ mọi thứ vô hạn.
- [ ] Không tự gỡ hold chỉ vì review date đã qua.
- [ ] Phân biệt hard delete, restriction, archive, field redaction và anonymization.
- [ ] Lifecycle dùng candidate → revalidate → execute → verify, không `DELETE` trực tiếp theo created_at.
- [ ] Có concurrency/version guard, idempotency, retry và xử lý `PARTIAL`.
- [ ] Index, cache, OCR, preview, event, DLQ, warehouse và feature store được reconcile.
- [ ] Export artifact và link có thời hạn riêng; link expiry không đồng nghĩa file deletion.
- [ ] Log, audit và telemetry có record type/TTL riêng; không lưu raw payload.
- [ ] Backup/DR bảo toàn RPO/RTO, dependency-aware pruning và restore drills.
- [ ] Restore áp lại deletion, restrictions và rights phát sinh sau snapshot.
- [ ] Test/staging dùng synthetic; production clone ngoại lệ có owner, scope và expiry.
- [ ] Policy change có dry-run, impact review, backfill, canary và theo dõi.
- [ ] Test cả xóa sớm và giữ quá hạn, gồm edge cases về thời gian/hold/DR.
- [ ] Metrics đo policy coverage, unknown type, overdue disposition, copy cleanup và early deletion.
- [ ] Data subject request được xử lý theo record/purpose và điều kiện áp dụng.
- [ ] Báo cáo chính xác trạng thái xóa và những nơi còn dữ liệu/bản sao.

## 35. Tổng kết

**Retention theo record type** biến nguyên tắc “chỉ giữ trong thời gian cần” thành **quy tắc gắn với loại hồ sơ, mục đích, sự kiện bắt đầu, thời hạn, quyền và hành động kết thúc**. Cùng một giao dịch có thể tạo **contact giao hàng, chứng từ kế toán, tham chiếu thanh toán, ticket hỗ trợ, export tạm và log kỹ thuật** với các lịch giữ khác nhau.

Thiết kế hiệu quả cần **taxonomy, data inventory/data map, policy registry có version, record-level binding, hold đúng scope, lifecycle workflow có kiểm tra đồng thời và evidence**, cùng cơ chế xử lý **search/index, queue, export, dữ liệu kiểm thử, backup và restore**. Phần phải giữ theo nghĩa vụ được bảo toàn với quyền phù hợp; phần không còn mục đích được xử lý an toàn và có kiểm chứng.

**Mục tiêu cuối không phải xóa nhanh nhất hoặc giữ lâu nhất**, mà là **chỉ giữ đúng phần dữ liệu cần thiết cho đúng loại hồ sơ và căn cứ, trong đúng khoảng thời gian đã được phê duyệt, đồng thời chứng minh được việc xử lý an toàn ở nguồn và những bản sao thuộc phạm vi quản lý**.



