# Review dữ liệu tồn: Rà soát để tối thiểu hóa dữ liệu đang lưu trữ

Một hệ thống đặt lịch có thể đã ngừng thu thập số giấy tờ tùy thân từ năm trước, nhưng các bản ghi cũ vẫn nằm trong cơ sở dữ liệu, bản xuất CSV, log ứng dụng, snapshot và môi trường staging. Nhóm sản phẩm khẳng định tính năng hiện tại không dùng trường đó nữa, song điều ấy **chưa chứng minh dữ liệu đã hết nghĩa vụ lưu hoặc có thể xóa ngay**. Ngược lại, việc dữ liệu được giữ lại “phòng khi cần” không phải là bằng chứng nó vẫn cần thiết.

**Review dữ liệu tồn** là hoạt động rà soát có hệ thống những dữ liệu **đã được thu thập, tạo ra hoặc sao chép và hiện còn được lưu giữ**, để kiểm tra mục đích, mức cần thiết, phân loại, người có quyền, thời hạn, các bản sao và nghĩa vụ liên quan; từ đó quyết định có căn cứ: **tiếp tục giữ, giảm độ chi tiết, tách/tổng hợp, hạn chế sử dụng, chuyển phương thức lưu hoặc xóa**. Đây là bước chủ động của **storage minimization** — tối thiểu hóa dữ liệu trong khâu lưu trữ.

Bài học thuộc chương **Minimization lưu trữ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong suốt vòng đời.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa **kiểm kê dữ liệu**, **review dữ liệu tồn**, **retention**, **xóa**, **lưu trữ lạnh** và **bảo toàn chứng cứ**.
- Lập hồ sơ dữ liệu tồn có owner, purpose, classification, nguồn gốc, tuổi dữ liệu, tình trạng sử dụng và các bản sao.
- Phát hiện dữ liệu thừa, trùng lặp, quá hạn, không còn mục đích, mất owner, hoặc đang tồn tại trong log, cache, backup, test và vendor.
- Đưa ra quyết định dựa trên **mục đích còn hiệu lực + nghĩa vụ lưu giữ + điều kiện xóa + khả năng triển khai**, thay vì dựa riêng vào ngày tạo hoặc lần truy cập cuối.
- Xây workflow phân vai data owner, security owner, privacy/legal, engineering và người quản lý bản sao.
- Thiết kế kế hoạch xử lý có phê duyệt, dry run, batching, audit metadata, kiểm chứng xóa và bảo vệ khi restore.
- Đo hiệu quả tối thiểu hóa và xây các bài kiểm thử ngăn dữ liệu đã xóa xuất hiện trở lại.

> **Phạm vi:** Bài trình bày phương pháp quản trị và kỹ thuật. Không có một thời hạn retention, điều kiện xóa hay nghĩa vụ thông báo pháp lý chung cho mọi loại dữ liệu. Các quyết định cụ thể phải căn cứ mục đích, hợp đồng, quy định và thẩm quyền áp dụng cho tổ chức. Ví dụ chính sách và số ngày trong bài chỉ dùng để minh họa.

## 1. “Dữ liệu tồn” bao gồm những gì?

**Dữ liệu tồn** trong bài học là dữ liệu đang có mặt tại một hoặc nhiều hệ thống tại thời điểm rà soát. Nó bao gồm cả dữ liệu đang dùng tích cực lẫn dữ liệu lịch sử, bản sao tạm thời, dữ liệu dẫn xuất và phần không còn được sử dụng.

Không nên hiểu “dữ liệu tồn” chỉ là những dòng cũ trong bảng chính.

| Nhóm tài sản đang tồn | Ví dụ | Câu hỏi cần review |
|---|---|---|
| **Dữ liệu nghiệp vụ chính** | Hồ sơ tài khoản, đơn hàng, ticket, lịch hẹn | Còn phục vụ mục đích nào? Những trường nào còn cần? |
| **Dữ liệu lịch sử** | Bản ghi đã đóng, trạng thái quá khứ | Có nghĩa vụ giữ, mục đích phân tích hoặc yêu cầu chứng cứ không? |
| **Bản export** | CSV, Excel, JSON, file download, email attachment | Ai nhận, giữ ở đâu, có cần giữ bản gốc không? |
| **Cache và file tạm** | Redis key, temp object, local spool | Có TTL? Tồn tại quá lâu? Có chứa payload nhạy cảm không? |
| **Log, trace, audit, telemetry** | Request log, event, trace, security record | Có ghi dữ liệu thừa? Retention theo đúng mục đích? |
| **Backup, snapshot, replica** | Backup database, object version, snapshot disk | Có được bảo vệ? Chu kỳ hết hạn? Restore có tái đưa dữ liệu đã xóa không? |
| **Search/index/analytics** | Search index, warehouse, BI extract | Có bản chi tiết không cần và có lineage không? |
| **AI/ML artifacts** | OCR text, transcript, chunks, embedding, cache prompt | Có dữ liệu nguồn nhạy cảm và cách đồng bộ xóa không? |
| **Non-production** | Database staging, test fixture, notebook | Có sao chép production thật để thử nghiệm không? |
| **Bên nhận ngoài** | SaaS, nhà cung cấp hỗ trợ, bên xử lý | Ai kiểm soát bản sao, thời hạn và cơ chế yêu cầu xóa? |
| **Kho “bỏ quên”** | Bucket cũ, share folder, notebook, dump trên máy | Ai sở hữu, có quyền công khai/sai quyền hoặc không có chính sách? |

Một asset có thể xuất hiện nhiều lần dưới dạng **các phiên bản, vật liệu hóa, export hoặc snapshot**. Review phải theo dõi quan hệ nguồn–bản dẫn xuất thay vì chỉ đếm tổng số database.

### 1.1. “Không ai dùng” chưa đủ để xóa

Một bản ghi ít truy cập vẫn có thể cần vì:

- Nghĩa vụ giữ hồ sơ hoặc đáp ứng yêu cầu pháp lý/hợp đồng cụ thể.
- Khả năng xử lý tranh chấp, hoàn tiền hoặc bảo hành còn hiệu lực.
- Phân tích đã được phê duyệt cần dữ liệu lịch sử ở **mức chi tiết phù hợp**.
- Mục đích khôi phục thảm họa hoặc kiểm toán có căn cứ.

Ngược lại, một bản ghi được truy cập thường xuyên có thể chỉ vì dashboard hoặc job cũ đang tự động đọc toàn bảng, **không chứng minh từng trường còn cần thiết**.

**Trạng thái sử dụng là một tín hiệu**, không phải quyết định duy nhất.

## 2. Storage minimization khác retention và deletion như thế nào?

Ba khái niệm có liên quan nhưng không đồng nhất:

- **Collection minimization:** giới hạn dữ liệu được nhận ngay từ nguồn, trước khi hình thành bản ghi.
- **Storage minimization:** giới hạn lượng dữ liệu **tiếp tục tồn tại** và độ chi tiết của nó theo nhu cầu còn hiệu lực.
- **Retention policy:** quy tắc xác định thời gian/điều kiện giữ và kết thúc vòng đời theo mục đích, nghĩa vụ và ngoại lệ.
- **Deletion/disposal:** hành động xử lý dữ liệu ở cuối vòng đời hoặc theo một yêu cầu hợp lệ, bao gồm những bản sao có liên quan.
- **Review dữ liệu tồn:** quy trình kiểm tra dữ liệu hiện có, đối chiếu chính sách rồi quyết định và tổ chức thực hiện các hành động thích hợp.

Ví dụ: bộ phận phân tích không còn cần lịch sử thao tác từng người sau khi tạo thống kê. Review có thể quyết định **giữ số liệu tổng hợp** và **xóa event chi tiết** sau khi điều kiện và nghĩa vụ được thẩm định. Chuyển toàn bộ bản ghi thô sang storage giá rẻ chỉ giảm chi phí; nó **không tự chứng minh đã tối thiểu hóa**.

### 2.1. Các hành động khác nhau trong quyết định

| Hành động | Khi nào cân nhắc | Rủi ro cần kiểm tra |
|---|---|---|
| **KEEP** — giữ nguyên | Có mục đích và nghĩa vụ rõ, nội dung hiện tại là cần thiết | Quyền, phân loại, mốc retention và review sau |
| **RESTRICT** — hạn chế | Đang chờ xác minh, ít người cần, có tranh chấp hoặc rủi ro | Không biến hạn chế thành giữ vô thời hạn |
| **REDUCE** — giảm | Chỉ cần một số trường/độ chi tiết | Dữ liệu gốc và bản sao có được xử lý không? |
| **AGGREGATE** — tổng hợp | Chỉ cần thống kê | Nhóm nhỏ hoặc khả năng join có thể tiết lộ thông tin |
| **PSEUDONYMIZE** | Cần liên kết mà không dùng định danh rõ | Vẫn có thể tái nhận diện; quản lý bảng ánh xạ |
| **ARCHIVE** — chuyển lưu trữ | Cần giữ nhưng ít truy cập, có policy rõ | Không phải xóa; quyền và retention vẫn áp dụng |
| **DELETE** — xóa | Hết mục đích/đủ điều kiện xóa và không có yêu cầu giữ khác | Lineage, replica, backup, hệ thống nhận và restore |
| **ESCALATE** — chuyển thẩm định | Thiếu owner, thiếu căn cứ, nghĩa vụ mâu thuẫn | Cần bảo vệ tạm và thời hạn xử lý |

**Quy tắc quan trọng:** không dùng một hành động chung cho cả asset khi một số trường hoặc bản ghi có nghĩa vụ khác nhau. Cần tách phạm vi quyết định khi có thể.

## 3. Khi nào nên thực hiện review dữ liệu tồn?

Không chỉ review khi có sự cố hoặc khi ổ đĩa đầy. Những trigger thường hữu ích:

1. Đến lịch rà soát retention theo policy.
2. Kết thúc một tính năng, chiến dịch, dự án, hợp đồng hoặc mục đích đã xác định.
3. Loại bỏ trường nhạy cảm khỏi schema thu thập mới nhưng dữ liệu cũ vẫn tồn tại.
4. Dừng sử dụng nhà cung cấp, tắt service, ngừng cron job hoặc chuyển hệ thống.
5. Phát hiện dữ liệu sản xuất trong staging/test hoặc trong file export không quản lý.
6. Thay đổi classification, chủ sở hữu, nguồn, người nhận hoặc chính sách mục đích.
7. Có yêu cầu xóa hợp lệ, thay đổi quyền hoặc ngoại lệ lưu giữ cần xử lý.
8. Sự cố lộ dữ liệu, audit phát hiện nguồn copy, hoặc cảnh báo DLP.
9. Tạo data lake, hệ thống BI, search index, OCR hoặc pipeline AI mới.
10. Dữ liệu tăng bất thường: số object, thời gian lưu, dung lượng hoặc trường nhạy cảm vượt dự kiến.
11. Chuyển data center hoặc kiến trúc backup, khôi phục và cold storage.
12. Hợp nhất nhiều hệ thống dẫn đến dữ liệu trùng và không rõ source of truth.

Có thể kết hợp **review định kỳ** với review theo thay đổi. Tuy nhiên, không đặt lịch review quá thưa cho các luồng nhiều dữ liệu nhạy cảm hoặc thay đổi liên tục; cũng không cần kiểm tra thủ công mọi asset mỗi ngày nếu có công cụ và policy đủ tốt.

## 4. Phân vai: review là quyết định liên chức năng

Storage review cần dữ kiện từ nghiệp vụ, kỹ thuật, bảo mật và nghĩa vụ xử lý.

| Vai trò | Trách nhiệm chính | Điều không được tự kết luận |
|---|---|---|
| **Data owner / business owner** | Xác nhận mục đích còn hiệu lực, trường cần giữ, người dùng và quyết định nghiệp vụ | Không tự bỏ qua nghĩa vụ lưu có hiệu lực |
| **Data steward / catalog owner** | Cập nhật inventory, classification, purpose mapping, lineage, review state | Không tự ý hạ nhãn hoặc xóa dữ liệu thiếu phê duyệt |
| **Security owner** | Đánh giá rủi ro lộ dữ liệu, quyền, các bản sao, masking, kiểm soát xóa | Không thay quyết định nghiệp vụ hoặc kết luận pháp lý |
| **Privacy/legal/compliance** | Xác định nghĩa vụ giữ/xóa, quyền chủ thể, legal hold và điều kiện xử lý áp dụng | Không thay thế xác minh bản sao kỹ thuật |
| **Engineering / storage owner** | Đo phạm vi, thiết kế migration/purge, retry, rollback phù hợp, kiểm chứng | Không xóa hàng loạt chỉ vì ít truy cập |
| **Vendor manager / bên phụ trách hợp đồng** | Xác nhận bản sao bên ngoài, quyền yêu cầu, trạng thái xử lý và chứng cứ | Không mặc định nhà cung cấp tự xóa hết dữ liệu |
| **Risk owner có thẩm quyền** | Phê duyệt ngoại lệ hoặc chấp nhận rủi ro trong phạm vi được giao | Không miễn trừ nghĩa vụ bắt buộc |

### 4.1. Ví dụ RACI

Trong RACI, `R` thực hiện, `A` chịu trách nhiệm cuối cùng, `C` tham vấn và `I` được thông báo. Phân công cụ thể cần theo cơ cấu từng tổ chức.

| Công việc | Data owner | Security | Privacy/legal | Engineering |
|---|---|---|---|---|
| Xác định mục đích còn hiệu lực | A/R | C | C | C |
| Kiểm kê nơi lưu và bản sao | A/C | C | I | R |
| Xác nhận nghĩa vụ/ngoại lệ retention | C | C | A/R | I |
| Quyết định hành động theo asset đã rõ điều kiện | A/R | C | C | C |
| Thiết kế và thực hiện purge/migration | C | C | C | A/R |
| Kiểm chứng an ninh/không còn bản truy cập sai | C | A/R | I | R |
| Đóng hồ sơ review với bằng chứng | A | C | C | R |

Cần tránh **xung đột thẩm quyền**: người triển khai kỹ thuật không mặc nhiên có quyền quyết định xóa chứng cứ có thể đang bị giữ vì nghĩa vụ hợp lệ.

## 5. Lập inventory dữ liệu tồn

Không thể tối thiểu hóa thứ chưa biết đang ở đâu. Review bắt đầu từ **đăng ký tài sản và đường đi dữ liệu**.

Một hồ sơ asset nên có:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `asset_id` / `asset_version` | Định danh ổn định cho tập dữ liệu | `booking/appointments-v2` |
| `owner` / `custodian` | Người phụ trách nghiệp vụ/kỹ thuật | Booking owner / DBA |
| `purpose_ids` | Những mục đích được phê duyệt còn liên quan | Confirm appointment |
| `data_categories` / `classification` | Loại và mức nhạy cảm | PERSONAL_CONTACT, CONFIDENTIAL |
| `sources` / `lineage` | Nguồn gốc, bản sao hoặc dẫn xuất | Booking API, BI export |
| `storage_locations` | Kho chính, replica, snapshot, đối tác | PostgreSQL, S3, vendor |
| `record_count` / `volume` | Phạm vi, dung lượng, độ tin cậy của số liệu | Ước lượng có nguồn |
| `retention_policy_ref` | Chính sách giữ và mốc áp dụng | Booking retention policy |
| `time_anchor` | Mốc bắt đầu tính vòng đời | `closed_at`, `event_at` |
| `last_use_evidence` | Dữ kiện về người/luồng dùng hợp lệ | Query audit, job dependency |
| `holds` / `exceptions` | Những điều kiện cần giữ hoặc tạm dừng xóa | Legal hold ref có thời hạn review |
| `review_state` | Trạng thái kiểm tra và quyết định | PENDING, APPROVED |
| `candidate_action` | Hướng xử lý đang đề xuất | REDUCE, DELETE |
| `verification_refs` | Chứng cứ hoàn tất | Batch/job ID, report ref |

**Inventory không nên chứa dữ liệu thô nhạy cảm.** Mô tả category, nơi lưu, phạm vi và mã tham chiếu là đủ cho nhiều bước review. Khi cần kiểm tra nội dung thật, dùng vùng đã phân quyền, không sao chép mọi bản ghi vào ticket hay spreadsheet để tiện kiểm kê.

### 5.1. Dữ liệu tồn ở cấp field, record và asset

Một bảng có thể cần giữ vì phần thông tin giao dịch nhưng chứa các trường bổ sung không còn cần. Khi đó:

- **Asset-level:** xem toàn bộ bảng còn cần không.
- **Field-level:** kiểm tra các cột không còn thuộc mục đích, đặc biệt dữ liệu nhạy cảm.
- **Record-level:** kiểm tra từng nhóm theo mốc vòng đời: chưa hoàn tất, đã đóng, tranh chấp, hết hạn.
- **Derived-level:** kiểm tra bản sao, báo cáo, cache, search index, OCR text và vector index.
- **Recipient-level:** kiểm tra dữ liệu đã chuyển cho bên ngoài hoặc người dùng tải về.

Không xóa cả bảng vì một vài cột hết mục đích; cũng không coi “bảng còn cần” là lý do giữ mọi cột mãi mãi.

## 6. Data map cho review: tìm bản sao và dữ liệu dẫn xuất

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu / collection"] --> B["Primary database"]
    B --> C["API / service"]
    B --> D["ETL / data warehouse"]
    C --> E["Log / trace / cache"]
    C --> F["Export / download"]
    B -. "Replica / backup" .-> G["Snapshot / cold storage"]
    D --> H["BI / analytics"]
    C --> I["Search / OCR / AI index"]
    F --> J["Vendor / recipient"]
    E -. "Backup / DLQ" .-> K["Bản sao vận hành"]
    B --> L["Non-production copy"]
~~~

Để data map hữu ích cho xóa, mỗi luồng nên ghi:

1. Asset nguồn và **phiên bản**.
2. Đầu ra là exact copy, projection, join, aggregation, OCR, transcript hay embedding.
3. Hệ thống nhận, người quản lý và vùng bảo vệ.
4. Purpose và quyền truy cập của bản sao.
5. Thời gian giữ riêng hoặc cách kế thừa retention của nguồn.
6. Cơ chế xóa/tái phân loại/cập nhật khi dữ liệu gốc thay đổi.
7. Khả năng kiểm chứng xóa; giới hạn của backup hoặc hợp đồng bên nhận.

Một **lineage thiếu dữ liệu** là phát hiện cần xử lý, không phải bằng chứng không có bản sao. Nếu không thể chứng minh một luồng đã ngừng dùng dữ liệu, cần xác minh dependency trước khi xóa nguồn.

### 6.1. Những nguồn thường bị bỏ sót

- Bản CSV xuất một lần để xử lý sự cố.
- File trên máy phát triển hoặc trong notebook; cần quy trình phát hiện phù hợp quyền và môi trường.
- Attachment trong ticket, email hoặc chat nội bộ.
- Object storage version history và multipart upload chưa hoàn tất.
- Queue, dead-letter queue, retry buffer, local spool.
- Snapshot của BI dashboard và extract ở hệ thống SaaS.
- Bản backup đã được nhân bản sang địa điểm khôi phục.
- Dữ liệu kiểm thử được sinh từ production nhưng không có lineage.
- Transcript, OCR cache, embedding và prompt/result cache từ tài liệu nguồn.

**Chỉ xóa một hàng trong database không bảo đảm toàn bộ những vị trí này được xử lý.**

## 7. Đánh giá sự cần thiết: purpose, usage và retention

Một review phải trả lời **vì sao còn giữ** trước khi quyết định **giữ đến bao giờ**.

### 7.1. Mục đích còn hiệu lực

Với mỗi asset hoặc phần dữ liệu, kiểm tra:

- Mục đích ban đầu là gì; đã được mô tả đủ cụ thể chưa?
- Mục đích đó đã kết thúc hay còn quy trình đang chạy?
- Những người hoặc hệ thống nào thực sự cần dữ liệu hiện tại?
- Có thể hoàn thành mục đích bằng ít trường hơn, độ chi tiết thấp hơn hoặc kết quả tổng hợp?
- Có mục đích sử dụng lại mới được **đánh giá và phê duyệt**, hay chỉ là mong muốn “để dành”?
- Những bản sao downstream có mục đích độc lập hay chỉ là tiện ích tạm?

Một mục đích đã kết thúc có thể là tín hiệu mạnh để xem xét xóa, nhưng vẫn cần đánh giá nghĩa vụ và ngoại lệ trước khi thực thi.

### 7.2. Dữ kiện sử dụng thực tế

Có thể xem:

- Lịch truy cập ở mức metadata đã được kiểm soát.
- Tham chiếu của API, scheduled job, ETL, báo cáo hoặc index.
- Kết quả kiểm tra dependency trong source/config theo quy trình được phép.
- Lần cập nhật/đọc gần nhất và số người dùng thực tế.
- Mốc kết thúc nghiệp vụ: ticket closed, order fulfilled, account deactivated.
- Ngày hết hạn theo retention và các ngoại lệ đang hiệu lực.

**Không dùng riêng `last_access_at` để kết luận có thể xóa**: audit có thể thiếu, một số chức năng chỉ chạy hàng quý, dữ liệu có thể được giữ mà không cần đọc thường xuyên, hoặc job lỗi đang truy cập một cách không cần thiết.

### 7.3. Xác định mốc retention đúng

| Loại dữ liệu | Mốc thời gian có thể cần xét | Vì sao không nên chỉ dựa `created_at` |
|---|---|---|
| Ticket hỗ trợ | Khi đóng ticket hoặc kết thúc yêu cầu | Ticket có thể mở lâu và tái mở |
| Lịch hẹn | Khi hoàn thành/hủy và hết nghĩa vụ liên quan | Dữ liệu được tạo trước thời gian diễn ra |
| Log ứng dụng | Thời điểm sự kiện hoặc ingest theo policy | Không phải thời gian tạo asset log |
| Token hoặc session | Hết hiệu lực/thu hồi và quy tắc ghi nhận liên quan | Vòng đời khác tài khoản |
| Dữ liệu hợp đồng | Sự kiện kết thúc hoặc mốc do nghĩa vụ xác định | Không phải ngày bắt đầu soạn hợp đồng |
| File export tạm | Khi hoàn tất yêu cầu/đợt chia sẻ | Có thể xóa sớm hơn dữ liệu nguồn |
| Backup | Chu kỳ backup và chính sách khôi phục | Không phù hợp tính theo từng record đơn lẻ |
| Asset dẫn xuất | Mốc của mục đích dẫn xuất hoặc liên kết nguồn | Có thể cần xóa sớm hơn khi nguồn đổi/xóa |

Ví dụ retention **30 ngày** trong một môi trường test không chứng minh một asset production phải giữ 30 ngày. Con số cụ thể phải được quyết định từ mục đích và nghĩa vụ áp dụng; không sao chép ví dụ học tập thành chính sách của tổ chức.

## 8. Ma trận quyết định cho từng nhóm dữ liệu tồn

Một cách review thực tế là phân loại asset hoặc record theo **tình trạng mục đích** và **nghĩa vụ giữ**.

| Mục đích hiện tại | Nghĩa vụ/ngoại lệ giữ | Quyết định sơ bộ | Điều kiện bổ sung |
|---|---|---|---|
| Còn cần nguyên bản | Có hoặc không | KEEP, nhưng xét giảm trường thừa | Bảo vệ nhãn, quyền và review định kỳ |
| Còn cần nhưng chỉ cần kết quả tổng hợp | Không đòi bản chi tiết | AGGREGATE/REDUCE, rồi đánh giá xóa nguồn chi tiết | Kiểm tra nhóm nhỏ, độ chính xác và kết quả |
| Không còn mục đích | Không có điều kiện giữ | DELETE theo kế hoạch được duyệt | Xác minh bản sao, downstream và restore |
| Không còn mục đích nghiệp vụ | Có yêu cầu giữ hợp lệ | RESTRICT/ARCHIVE với phạm vi hẹp | Không dùng lại cho mục đích khác |
| Chưa rõ mục đích hoặc owner | Chưa xác minh | PENDING_REVIEW, hạn chế truy cập | Giao trách nhiệm và hạn review |
| Có khả năng vi phạm/sự cố | Có thể cần bảo toàn chứng cứ | ISOLATE/ESCALATE | Không tự xóa chứng cứ; legal/security review |
| Bản sao test từ production | Không có nhu cầu thật | REPLACE_WITH_SYNTHETIC rồi DELETE | Kiểm tra CI artifact, snapshot và môi trường phụ |
| Duplicate export | Bản chính còn cần, export không cần | DELETE bản export | Xác định người nhận và các file sao chép |
| Chuyển lưu trữ lạnh | Vẫn có nghĩa vụ hoặc mục đích | ARCHIVE có TTL và quyền | Đây không phải phép giảm dữ liệu tự thân |

Một bảng quyết định không thay thế **kiểm chứng thực tế**. Không tự động xóa ngay khi job thấy record có tuổi lớn hơn ngưỡng mà không kiểm tra trạng thái vòng đời, ngoại lệ và phiên bản chính sách.

## 9. Quy trình review end-to-end

~~~mermaid
flowchart TD
    A["Chọn phạm vi và trigger review"] --> B["Kiểm kê asset, field, record và bản sao"]
    B --> C["Xác minh owner, classification, purpose, lineage"]
    C --> D["Đối chiếu usage, retention, ngoại lệ và nghĩa vụ"]
    D --> E{"Thông tin đủ để ra quyết định?"}
    E -- "Không" --> F["PENDING_REVIEW + giới hạn quyền + người xử lý"]
    F --> C
    E -- "Có" --> G["Đề xuất KEEP / REDUCE / ARCHIVE / DELETE"]
    G --> H["Data owner + security + privacy/legal review theo policy"]
    H --> I{"Được phê duyệt?"}
    I -- "Không" --> J["Sửa phạm vi / giữ bảo vệ / chuyển cấp"]
    I -- "Có" --> K["Dry run, impact check và kế hoạch rollback phù hợp"]
    K --> L["Thực thi theo batch có checkpoint"]
    L --> M["Xác minh DB, index, log, export, vendor, backup lifecycle"]
    M --> N["Cập nhật inventory, quyết định và evidence"]
    N --> O["Giám sát tái phát sinh và trigger review tiếp"]
~~~

### Bước 1. Khóa phạm vi và tránh xung đột sở hữu

Xác định rõ **asset nào, môi trường nào, thời điểm review nào**. Ví dụ: “Các bản export tạm từ luồng booking đã hoàn tất trước mốc chính sách, ở bucket phân tích và vendor liên quan”. Không khởi động bằng yêu cầu “xóa hết dữ liệu cũ trong công ty”.

### Bước 2. Thu metadata thay vì sao chép payload

Đo số bản ghi, phân bố thời gian, phân loại, trạng thái, vị trí, quyền, lineage và retention. Tránh tạo thêm một file chứa toàn bộ hồ sơ chỉ để review xem có cần xóa hay không.

### Bước 3. Data owner đánh giá mục đích và phương án ít dữ liệu hơn

Một báo cáo có thể chỉ cần `month` và `completed_count`. Nếu đang giữ nguyên bản danh sách khách hàng, owner cần giải thích vì sao chưa chuyển sang dataset tổng hợp hoặc vì sao còn yêu cầu chi tiết.

### Bước 4. Privacy/legal xác định nghĩa vụ và ngoại lệ

Kiểm tra các điều kiện giữ theo hợp đồng, quy định, quyền của chủ thể và các yêu cầu bảo toàn đang có. Ngoại lệ cần **phạm vi, căn cứ, người phê duyệt, thời điểm và lịch rà soát**, không phải cờ `never_delete=true` vô thời hạn.

### Bước 5. Security đánh giá phân loại và nơi lưu

Một bản sao chứa dữ liệu CONFIDENTIAL/SECRET phải có quyền, mã hóa và hạn chế chia sẻ tương ứng trong lúc review. Việc chờ xóa không phải lý do cho phép mọi nhân viên tải về.

### Bước 6. Engineering lập kế hoạch và kiểm thử

Xác minh dependency, khối lượng, transaction, batching, khả năng resume, dead-letter, index, cache, replica, vendor, restore và ảnh hưởng SLA. Dùng dry run với **metadata/số lượng và sample được kiểm soát**, không dùng sản phẩm chạy lệnh xóa ngay từ báo cáo sơ bộ.

### Bước 7. Phê duyệt và thực thi có theo dõi

Lưu trạng thái và phạm vi đã duyệt. Mỗi batch cần checkpoint, giới hạn tốc độ, log kết quả bằng metadata và xử lý lỗi rõ. Không dùng fallback “bỏ qua record không chắc chắn rồi đánh dấu xong”.

### Bước 8. Kiểm chứng và đóng review

Sau khi xử lý, đo lại phạm vi; kiểm tra nơi dữ liệu có thể tái xuất hiện; xác nhận ngoại lệ, những bản sao chưa thể xóa và việc theo dõi tới hạn. **Chỉ đóng hồ sơ khi biết rõ phần đã xử lý và phần còn tồn**.

## 10. Dùng SQL để khảo sát dữ liệu tồn an toàn

Ví dụ một bảng giả định trong PostgreSQL:

~~~sql
CREATE TABLE booking_temp_exports (
    export_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    export_status TEXT NOT NULL,
    storage_object_ref TEXT NOT NULL,
    purpose_id TEXT NOT NULL
);
~~~

Giả sử đây là **metadata của những file export tạm**, không chứa nội dung khách hàng. Trước khi cân nhắc xóa file, nhóm kỹ thuật có thể khảo sát phân bố:

~~~sql
-- Chỉ thống kê metadata; KHÔNG trả nội dung file.
SELECT
    date_trunc('month', created_at) AS created_month,
    export_status,
    COUNT(*) AS export_count
FROM booking_temp_exports
GROUP BY 1, 2
ORDER BY created_month, export_status;
~~~

Có thể khảo sát những mục đích đang tạo nhiều export:

~~~sql
SELECT
    purpose_id,
    COUNT(*) AS export_count,
    MIN(created_at) AS earliest_export,
    MAX(created_at) AS latest_export
FROM booking_temp_exports
GROUP BY purpose_id
ORDER BY export_count DESC;
~~~

**Hai truy vấn trên chỉ dùng để hiểu phạm vi, không xác định record nào có thể xóa.** Ngay cả metadata như object reference hay purpose ID có thể nhạy cảm nếu liên kết tới cá nhân, vì vậy quyền query và nơi chứa kết quả vẫn cần kiểm soát.

### 10.1. Không biến một mốc tuổi tùy tiện thành lệnh DELETE

Cách làm nguy hiểm:

~~~sql
-- KHÔNG CHẠY: ví dụ phản diện.
DELETE FROM booking_temp_exports
WHERE created_at < now() - interval '30 days';
~~~

Vấn đề: mốc `created_at` chưa chắc là retention anchor; bảng có thể chứa export vẫn cần, có ngoại lệ giữ, file ở object storage chưa bị xóa hoặc audit chưa ghi được. Lệnh SQL chỉ xóa metadata, không tự xử lý file và các bản sao.

### 10.2. Tách bước xác định ứng viên khỏi bước thực thi

Một thiết kế an toàn hơn:

1. Lấy **policy đang hiệu lực** theo purpose và loại asset.
2. Kiểm tra `completed_at` hoặc mốc vòng đời phù hợp, nếu policy định nghĩa.
3. Loại những record đang mở, còn dependency, yêu cầu giữ hoặc legal hold hợp lệ.
4. Ghi **candidate set có version** và đếm số lượng; không ghi payload.
5. Data owner và các vai trò liên quan xem báo cáo, phê duyệt phạm vi.
6. Chạy job theo batch có checkpoint và idempotency.
7. Kiểm tra việc xóa file/object thực tế, index, cache, vendor và trạng thái khôi phục.
8. Lưu evidence: `planned_count`, `completed_count`, lỗi, exception và lần xác minh.

Trong hệ phân tán, không có transaction duy nhất bao trùm database, object storage, search index và vendor. Cần **quy trình nhiều bước có retry/đối soát** thay vì giả định lệnh SQL thành công là toàn bộ dữ liệu đã biến mất.

## 11. Mẫu hồ sơ review và quyết định theo asset

Ví dụ YAML sau chứa **metadata giả định**, không chứa dữ liệu thật. Tên policy, khoảng thời gian và quyết định phải được thay bằng kết quả review được phê duyệt khi triển khai thực tế.

~~~yaml
review_id: STORAGE-REVIEW-EXAMPLE-010
review_type: scheduled_storage_minimization
state: PENDING_APPROVAL
scope:
  asset_id: booking/temporary-customer-exports
  environment: production
  as_of: "2026-11-30"
  source_system: booking-exports-service

ownership:
  data_owner: booking-data-owner
  technical_owner: data-platform
  security_reviewer: security-data-protection
  legal_reviewer: privacy-legal-team

classification:
  level: CONFIDENTIAL
  categories:
    - PERSONAL_CONTACT
    - TRANSACTION_CONTEXT
  policy_version: CLASSIFICATION_V3

processing_context:
  original_purpose: fulfill_customer_export_request
  current_purpose_status: requires_validation
  approved_recipients:
    - customer-export-delivery-service

inventory:
  primary_storage: controlled-object-storage
  metadata_database: booking-export-metadata
  known_derivatives:
    - delivery-cache
    - short-lived-download-links
  backups:
    - export-storage-backup-policy
  external_copies: review_required

retention:
  policy_ref: CUSTOMER_EXPORT_LIFECYCLE_V2
  anchor: export_completed_at
  hold_check_required: true
  obligations_review_state: pending

proposed_action:
  type: DELETE_WHEN_ELIGIBLE
  candidate_count: not_yet_verified
  dry_run_required: true
  execution_requires_approval: true

controls:
  access_restricted_during_review: true
  no_payload_in_review_logs: true
  downstream_deletion_required: true
  restore_suppression_required: true

approvals:
  data_owner: pending
  security: pending
  privacy_legal: pending

evidence:
  inventory_ref: restricted-review-inventory-010
  candidate_manifest_ref: pending
  execution_job_ref: null
  verification_ref: null

next_review_trigger:
  - approvals_completed
  - inventory_or_lineage_updated
  - retention_policy_changed
~~~

Tại thời điểm chưa xác minh nghĩa vụ giữ, `DELETE_WHEN_ELIGIBLE` chỉ là **hướng đề xuất**, không cho phép hệ thống tự chạy purge. Trạng thái `pending` phải được hiểu là chưa đủ chứng cứ.

### 11.1. Decision record nên tách khỏi dữ liệu cần xóa

Hồ sơ review có thể cần được giữ như một **bằng chứng quản trị** ngay cả khi payload đã xóa. Nhưng nó không nên chứa bản sao dữ liệu thô. Giữ các thông tin như asset ID, policy ID, điều kiện, số lượng, người duyệt và job result theo retention riêng, không tạo kho hồ sơ khách hàng mới.

## 12. Pseudocode: lập kế hoạch xóa sau review

~~~text
reviewExistingData(assetId, reviewDate):
    asset = inventory.getVerified(assetId)
    if asset is missing or asset.owner is missing:
        return pendingReview("UNKNOWN_ASSET_OR_OWNER")

    purpose = purposeRegistry.getCurrent(asset.purposeIds)
    retention = retentionRegistry.getEffective(asset.retentionPolicyRef)

    if purpose is uncertain or retention is missing:
        return pendingReview("PURPOSE_OR_RETENTION_NOT_VERIFIED")

    copies = lineage.getKnownCopiesAndDerivatives(asset.id)
    if copies.areIncomplete:
        return pendingReview("INCOMPLETE_LINEAGE")

    candidates = selectCandidatesWithoutPayload(
        asset = asset,
        timeAnchor = retention.approvedAnchor,
        eligibility = retention.conditions,
        reviewDate = reviewDate
    )

    candidates = excludeKnownActiveDependencies(candidates)
    candidates = excludeRecordsWithVerifiedHolds(candidates)

    proposal = buildProposal(
        assetId = asset.id,
        policyVersion = retention.version,
        eligibleReferences = candidates,
        affectedCopies = copies,
        plannedAction = "DELETE_OR_REDUCE"
    )

    if not governance.approvalsComplete(proposal):
        return pendingReview("AWAITING_APPROVAL", proposal.id)

    if not dryRunAndSafetyChecksPass(proposal):
        return blocked("EXECUTION_NOT_SAFE")

    execution = deletionCoordinator.runIdempotentBatches(proposal)
    verification = verifyAcrossManagedCopies(execution, copies)

    if not verification.complete:
        return partialWithOpenIssues(proposal, execution, verification)

    persistMetadataOnlyEvidence(proposal, execution, verification)
    return completed(proposal.id)
~~~

Đây là **pseudocode để mô tả thứ tự quyết định**, chưa phải một implementation dùng ngay. Khi vận hành thật phải xử lý:

- Thay đổi dữ liệu giữa lúc tạo candidate và lúc xóa.
- Phiên bản policy thay đổi hoặc legal hold được ban hành trong lúc job chạy.
- Record mới được ghi vào một asset đang bị xử lý.
- Hệ thống downstream tạm ngưng hoặc trả kết quả không chắc chắn.
- Sự khác biệt giữa xóa logic và xóa vật lý.
- Retry lặp lại, idempotency và kiểm tra tính toàn vẹn của backup.
- Trách nhiệm đối với những bản sao do người dùng/đối tác đã nhận ngoài hệ thống được quản lý.

**Không nên chỉ kiểm tra hold tại thời điểm lập kế hoạch**. Cần bảo đảm điều kiện có thể được **kiểm tra lại trước từng batch hoặc theo ranh giới an toàn tương đương**, tránh xóa sau khi có yêu cầu giữ mới.

## 13. Các phương án giảm dữ liệu tồn thay vì xóa toàn bộ

Review không phải lúc nào cũng dẫn đến DELETE. Nhiều trường hợp có thể giữ giá trị nghiệp vụ mà giảm thông tin chi tiết.

### 13.1. Xóa cột/field không cần

Một bảng lịch hẹn còn cần để phục vụ khách hàng, nhưng trường `identity_document_number` không còn mục đích ở luồng đặt lịch thông thường.

Hướng xử lý:

1. Chặn **thu mới** trường đó ở UI, API, SDK và webhook.
2. Xác minh dữ liệu cũ có nghĩa vụ giữ cụ thể hay không.
3. Đối chiếu dùng thực tế và các consumer phụ thuộc.
4. Chuyển đổi hoặc xóa trường trên những record đủ điều kiện.
5. Cập nhật schema và loại bỏ code đọc/ghi trường.
6. Kiểm tra bản export, warehouse, index, log và bản sao.
7. Cập nhật data catalog và test tránh trường tái xuất hiện.

### 13.2. Giữ số liệu tổng hợp thay cho bản chi tiết

Ví dụ dashboard chỉ cần **số cuộc hẹn theo tháng**. Thay vì giữ file CSV chứa email và thời gian từng người, có thể tính `month` và `completed_count`.

Tuy nhiên, phải kiểm tra **nhóm quá nhỏ, phân tách theo nhiều chiều hoặc khả năng join** gây suy luận. Việc tạo bảng tổng hợp không tự bảo đảm vô danh; có thể cần gộp nhóm hoặc hạn chế người xem.

### 13.3. Pseudonymization và masking

Nếu thực sự cần liên kết bản ghi qua phiên nhưng không cần định danh rõ, có thể cân nhắc pseudonymization hoặc mã tham chiếu có kiểm soát. Vẫn phải quản lý bảng ánh xạ/khả năng tái nhận diện, mục đích và quyền.

**Masking tại UI không giảm lượng dữ liệu đang lưu** nếu giá trị gốc vẫn còn trong database. Để đạt storage minimization cần xử lý bản gốc hoặc giảm số nơi lưu theo quyết định đã duyệt.

### 13.4. Giảm độ chi tiết địa lý/thời gian

Nếu báo cáo chỉ cần vùng, có thể xóa tọa độ chính xác sau khi tạo mã vùng đã được duyệt. Nếu chỉ cần xu hướng tuần, có thể không cần giữ timestamp chính xác của mọi sự kiện quá thời hạn cần chẩn đoán.

Cần cân bằng khả năng tổng hợp, nhu cầu nghiệp vụ còn thực và độ chính xác. Không áp dụng biến đổi không thể đảo ngược lên dữ liệu vẫn phải giữ bản chi tiết theo nghĩa vụ.

## 14. Backup, snapshot và khả năng dữ liệu quay lại

Backup và snapshot thường là phần khó nhất của storage minimization vì thiết kế phục hồi có thể không hỗ trợ xóa từng record ngay.

Phải phân biệt:

- **Primary deletion:** bản ghi không còn trong hệ thống phục vụ chính.
- **Replica propagation:** các bản sao đồng bộ có nhận được thay đổi không?
- **Backup expiration:** snapshot cũ hết hạn theo lịch vòng quay được duyệt chưa?
- **Restore behavior:** khi khôi phục backup cũ, dữ liệu đã được xóa có bị đưa trở lại phục vụ không?
- **Cryptographic erasure:** nếu dùng xóa khóa, liệu còn bản sao khóa đủ để giải mã hay không?

Một thiết kế có thể dùng **deletion ledger/tombstone** chứa ID và phiên bản cần xử lý ở mức tối thiểu để phát lại quyết định xóa khi restore. Ledger này cũng là dữ liệu phải bảo vệ và có retention phù hợp; không lưu nhiều thông tin cá nhân hơn cần.

~~~mermaid
flowchart TD
    A["Quyết định xóa được phê duyệt"] --> B["Purge kho chính"]
    B --> C["Đồng bộ replica / cache / index"]
    B --> D["Ghi deletion reference tối thiểu"]
    D --> E["Backup vẫn trong chu kỳ bảo vệ"]
    E --> F{"Restore backup cũ?"}
    F -- "Có" --> G["Phát lại quyết định xóa + quyền hiện hành"]
    G --> H["Kiểm chứng trước khi mở truy cập"]
    F -- "Không" --> I["Backup hết hạn theo vòng đời"]
    H --> J["Đối soát và evidence"]
    I --> J
~~~

**Không tuyên bố “đã xóa hoàn toàn khỏi mọi bản sao”** nếu còn backup có thể phục hồi mà chưa xử lý theo chính sách. Ngược lại, cũng không tự kết luận mọi backup phải lập tức bị phá hủy; yêu cầu cần được xác định theo bối cảnh và điều kiện áp dụng.

### 14.1. Object versioning và delete marker

Trong kho object có versioning, thao tác “delete object” có thể chỉ tạo **delete marker** trong khi các phiên bản trước vẫn tồn tại. Review cần kiểm tra semantics của nền tảng lưu trữ, lifecycle rule, quyền đọc các version và cơ chế hết hạn.

**Chi phí lưu trữ giảm hoặc file biến mất khỏi giao diện không phải bằng chứng xóa dữ liệu tại tất cả các version.**

## 15. Log, cache, export và dữ liệu test

### 15.1. Log và telemetry tồn quá hạn

Một trường đã bị loại khỏi database có thể vẫn nằm trong log từ trước, đặc biệt nếu request body, headers, SQL parameters hoặc exception message từng được ghi thô.

Review cần đánh giá:

- Các event schema có chứa dữ liệu không cần không.
- Log store, trace backend, collector, buffer và DLQ có giữ bản sao không.
- Retention theo loại signal, không dùng một TTL chung cho audit và application log.
- Người nào có quyền query, export và chia sẻ logs.
- Việc thay cấu hình logging đã **ngăn ghi tiếp** hay mới che trên dashboard.

Nếu một credential thật xuất hiện trong log, cần xem đây là **sự kiện bảo mật tiềm tàng**, đánh giá hiệu lực và xử lý thu hồi/rotation theo quy trình. Xóa log không tự làm token hết hiệu lực.

### 15.2. Cache và bản sao tạm

Cache có TTL không có nghĩa chắc chắn không tồn tại bản sao khác. Cần xét disk persistence, snapshot, message retries, file tạm và key không có TTL. Đừng chỉ đặt TTL mới rồi bỏ qua cache entries cũ chưa có thời hạn.

### 15.3. Non-production và dữ liệu kiểm thử

Một bản dump production đưa vào staging/test có thể chứa dữ liệu cá nhân hoặc secret dù môi trường chỉ phục vụ thử nghiệm. Việc chuyển dữ liệu sang test **không tự hạ mức phân loại**.

Khi review:

1. Xác định có nhu cầu bắt buộc dùng dữ liệu production hay không.
2. Ưu tiên dữ liệu **giả lập/synthetic** hoặc bản giảm dữ liệu đã kiểm chứng.
3. Xem các quyền, tài khoản, logging và artifact CI ở môi trường test.
4. Tìm snapshot, branch database, file dump và test fixture không còn dùng.
5. Đảm bảo dữ liệu production không tự được copy lại sau lần xử lý.
6. Theo dõi việc xóa/hết hạn của bản sao theo policy.

### 15.4. Bản export và nơi nhận ngoài

Khi một bộ dữ liệu được gửi cho nhà cung cấp BI hoặc support, **retention của nguồn không tự áp dụng cho bên nhận** nếu thiếu thỏa thuận và cơ chế thực thi. Cần rà soát phạm vi hợp đồng, trách nhiệm, các bản export, việc tái sử dụng dữ liệu, quy trình yêu cầu xóa và bằng chứng bên nhận xử lý.

Không nói “vendor đã xóa” chỉ dựa trên việc xóa link chia sẻ ở hệ thống mình.

## 16. AI, search index và dữ liệu dẫn xuất

Một kho tài liệu đã giảm dữ liệu vẫn có thể còn nội dung cũ trong:

- OCR text của PDF/ảnh.
- Transcript từ ghi âm hoặc video.
- Search index và keyword caches.
- Chunks, embeddings và vector database.
- Tập dữ liệu huấn luyện/đánh giá, notebooks và model input logs.
- Prompt cache, response cache, kết quả xuất/tóm tắt được lưu.

Đặc biệt, một vector không **mặc nhiên** vô danh hoặc không thể làm lộ thông tin nguồn. Cần xem mục đích, khả năng truy xuất, quyền, khả năng suy luận và dữ liệu metadata liên kết.

Khi review dữ liệu tồn trong pipeline AI:

1. Lập lineage `source_id → derived_asset_id` với phiên bản và loại biến đổi.
2. Kiểm tra nguồn có còn được phép sử dụng cho mục đích index/inference không.
3. Xem **nhãn phân loại, quyền và retention** ở mỗi dạng dẫn xuất.
4. Khi nguồn thay đổi hoặc phải xóa, phát sự kiện đến tất cả index, cache và bản sao thuộc phạm vi.
5. Kiểm tra truy vấn sau xóa không còn trả dữ liệu cũ; xét các bản sao vật lý/backup riêng.
6. Với dữ liệu đã đưa vào mô hình được huấn luyện, không khẳng định một lệnh xóa source sẽ loại sạch ảnh hưởng khỏi tham số mô hình. Cần đánh giá thiết kế và các giới hạn xử lý thực tế.

**RAG retrieval phải áp dụng quyền trước khi đưa chunk vào ngữ cảnh**, nhưng quyền tốt không thay thế việc xóa tài sản dẫn xuất đã hết mục đích.

## 17. Tình huống xuyên suốt: nền tảng đặt lịch

**Bối cảnh giả định:** Một nền tảng có `appointments`, `support_tickets`, logs, warehouse, file export, backup và staging. Trước đây biểu mẫu yêu cầu ngày sinh và số giấy tờ. Hiện tại chức năng đặt lịch thông thường đã bỏ hai trường, nhưng dữ liệu lịch sử vẫn tồn tại.

Một đợt review phát hiện:

| Vị trí | Phát hiện | Quyết định cần cân nhắc |
|---|---|---|
| `appointments` production | Hai cột cũ có dữ liệu | Kiểm tra trường nào có thể xóa theo từng record/purpose |
| `monthly_appointment_report` | Báo cáo đang giữ cả email | Chỉ cần tháng, trạng thái và tổng số; tạo bản tối thiểu |
| Log API | Một số bản ghi lỗi chứa raw request | Ngăn ghi mới và xử lý log cũ theo policy |
| Staging DB | Bản sao dữ liệu production từ lần thử nghiệm | Thay bằng synthetic; đánh giá xóa bản sao cũ |
| File CSV hỗ trợ | File tải về nhưng không có owner rõ | Tìm người nhận, mục đích, retention, giới hạn quyền |
| Backup | Snapshot trước khi bỏ hai cột | Kiểm tra vòng đời/restore suppression |
| Search index | Có trích nội dung ticket | Đồng bộ quyền, retention, xóa theo lineage |
| Nhà cung cấp BI | Giữ bản extract từ kỳ trước | Đối chiếu hợp đồng, mục đích và yêu cầu xử lý bản sao |

### 17.1. Các quyết định không nên làm vội

**Không nên:** xóa hai cột trong production rồi khẳng định đã giải quyết toàn bộ vấn đề.

Vì:

- Dữ liệu có thể còn trong backup và bản CSV.
- Một số record có nghĩa vụ giữ riêng cần được xác minh.
- Job cũ hoặc ứng dụng mobile cũ có thể tiếp tục gửi hai trường.
- Vendor hoặc index có thể vẫn giữ bản sao.
- Một thao tác schema migration không tự xóa dữ liệu khỏi mọi file/snapshot đã tồn tại.

**Cách hợp lý hơn:** ngăn phát sinh mới, review điều kiện giữ, tạo candidate set, xử lý theo phạm vi được duyệt và kiểm chứng các bản sao.

### 17.2. Ví dụ kế hoạch triển khai

| Giai đoạn | Việc làm | Tiêu chí hoàn thành |
|---|---|---|
| **Contain** | Chặn field cũ ở API/SDK và thu hẹp quyền | Không xuất hiện dữ liệu mới ở ingest/log |
| **Inventory** | Đo phạm vi production, export, BI, log, backup, staging | Data map có owner và phát hiện khoảng trống |
| **Assess** | Data owner xác định mục đích, legal kiểm tra nghĩa vụ, security đánh giá rủi ro | Quyết định KEEP/REDUCE/DELETE theo từng nhóm |
| **Plan** | Dry run, kiểm thử dependency, batch, retry, phương án restore | Có phê duyệt và kịch bản lỗi |
| **Execute** | Xử lý nơi chính và downstream, yêu cầu vendor thực hiện | Có kết quả từng job/đích |
| **Verify** | Query xác minh, scan schema, test API, đối soát backup | Phạm vi được xử lý đúng và phần còn lại minh bạch |
| **Prevent** | Bổ sung policy và test khi thêm field/SDK/vender | Không tái phát sinh dữ liệu thừa |

### 17.3. Chú ý về chứng cứ và rủi ro

Nếu trong quá trình review phát hiện bucket export có quyền truy cập rộng, cần **xử lý rủi ro truy cập hiện tại và đánh giá sự kiện**, không chỉ cho bucket vào danh sách purge cuối tháng. Tuy nhiên, quyền sai không tự động chứng minh dữ liệu đã được truy cập trái phép; cần xác minh và ghi rõ các điều chưa biết.

## 18. Kiểm thử kế hoạch review và xử lý dữ liệu tồn

Một kế hoạch storage minimization có thể “đẹp trên bảng” nhưng thất bại ở ranh giới giữa các hệ thống. Cần thử trong môi trường kiểm soát bằng dữ liệu giả lập.

| Kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Thiếu owner** | Asset không có người quản trị xác minh | PENDING_REVIEW, không chạy xóa tự động |
| **Sai purpose** | Một bản copy dùng cho mục đích chưa duyệt | Chặn dùng tiếp và chuyển đánh giá |
| **Retention chưa rõ** | Không có policy hoặc anchor được duyệt | Không đoán số ngày rồi tự xóa |
| **Hold mới phát sinh** | Legal hold có hiệu lực sau dry run | Không xóa record thuộc hold; kiểm tra lại trước xử lý |
| **Record chưa hoàn tất** | Đơn hàng/ticket còn mở | Không xóa chỉ vì record cũ |
| **Dependency chưa cập nhật** | Một job định kỳ vẫn dùng trường cũ | Review nhận diện, không làm hỏng chức năng im lặng |
| **Schema client cũ** | Mobile app tiếp tục gửi field đã bỏ | API không tiếp nhận/ghi log giá trị |
| **Candidate set thay đổi** | Dữ liệu mới hoặc version đổi trước batch | Xác minh lại điều kiện, không dựa vào danh sách lỗi thời |
| **Dry run** | Chạy báo cáo ứng viên | Không thay đổi dữ liệu; chỉ metadata và count |
| **Quyền thực thi** | Tài khoản không có quyền chạy purge | Bị từ chối, có audit |
| **Batch lỗi giữa chừng** | Job ngưng sau một phần số record | Retry idempotent, báo trạng thái PARTIAL |
| **Cơ sở dữ liệu + object** | Metadata xóa thành công, object xóa lỗi | Không đánh dấu COMPLETE; có retry/đối soát |
| **Search index** | Xóa dữ liệu nguồn nhưng chưa cập nhật index | Detect và xử lý nội dung vẫn tìm được |
| **Cache** | Cache chưa hết TTL | Có invalidation/xử lý theo phạm vi được duyệt |
| **Object versioning** | File biến mất ở bản hiện tại nhưng version cũ còn | Báo phần chưa xử lý, không kết luận xóa hoàn toàn |
| **Backup restore** | Khôi phục snapshot cũ có dữ liệu đã xóa | Phát lại deletion và quyền trước khi mở dịch vụ |
| **Log thô** | Dữ liệu bị loại vẫn có trong error log | Ngăn ghi mới; xử lý bản cũ theo policy |
| **Vendor** | Bên nhận không xác nhận xử lý yêu cầu | Giữ trạng thái OPEN/ESCALATE, không tự đánh dấu xong |
| **Staging** | Pipeline tạo lại bản dump production | Test phát hiện và chặn bản sao trái policy |
| **AI index** | Tài liệu bị xóa nhưng chunks vẫn truy xuất được | Không trả về qua retrieval; tracking xử lý index/cache |
| **Aggregate nhỏ** | Báo cáo chỉ có một cá nhân trong một nhóm | Cần đánh giá nguy cơ suy luận trước hạ nhãn |
| **Bằng chứng** | Reviewer xem báo cáo job | Chỉ có metadata, count, exception; không lộ payload |
| **Audit** | Có người đổi retention policy giữa review | Có version và phê duyệt; job không dùng âm thầm policy mới |
| **Dữ liệu đã xóa quay lại** | Replication/restore tạo bản cũ | Giám sát phát hiện và xử lý tái phát sinh |

### 18.1. Chỉ số vận hành hữu ích

- Tỷ lệ asset tồn có **owner, classification, purpose, retention và lineage**.
- Số asset chưa rõ mục đích, không owner hoặc thiếu time anchor.
- Phân bố tuổi dữ liệu theo nhóm mục đích và trạng thái vòng đời.
- Số/tỷ lệ record hoặc byte đủ điều kiện đã được xử lý **theo chính sách đã duyệt**.
- Số quyết định KEEP có lý do và mốc review, không chỉ lý do “để dành”.
- Số bản export, cache, test copy không có retention được phát hiện.
- Số batch purge lỗi/quá hạn, thời gian khắc phục và backlog verification.
- Tỷ lệ xóa downstream được xác nhận với search, cache và vendor.
- Số bản backup quá hạn theo vòng đời và số lần restore gây tái xuất hiện dữ liệu.
- Tỷ lệ field cũ bị ngăn thu mới ở API/SDK.
- Số phát hiện nhạy cảm trong log, staging và kho không quản lý.
- Tỷ lệ review có quyết định, approver và bằng chứng đầy đủ.

**Không lấy “đã xóa được nhiều TB” làm thước đo duy nhất.** Xóa dữ liệu cần thiết hoặc vi phạm nghĩa vụ có thể gây hậu quả lớn; một thay đổi nhỏ làm ngừng thu thêm field nhạy cảm đôi khi mang lại giá trị bảo vệ lớn hơn nhiều.

## 19. Sai lầm thường gặp

1. **Xem review là công việc xóa dữ liệu cũ theo tuổi.** Bỏ qua mục đích, nghĩa vụ và trạng thái nghiệp vụ.
2. **Dùng last access như tiêu chí duy nhất.** Dữ liệu ít đọc vẫn có thể cần giữ hợp lệ.
3. **Chỉ quét database chính.** Quên export, log, cache, backup, vendor, index và test.
4. **Không phân biệt bản gốc và dẫn xuất.** Không biết xóa nguồn cần tác động tới đâu.
5. **Chuyển cold storage rồi báo đã tối thiểu hóa.** Dữ liệu vẫn tồn tại và cần policy.
6. **Cho rằng mã hóa làm việc giữ dữ liệu thừa hợp lý.** Mã hóa giảm nguy cơ, không tạo mục đích.
7. **Xóa không có review nghĩa vụ.** Có thể xóa hồ sơ đang phải bảo toàn.
8. **Giữ vô thời hạn vì “phòng tranh chấp”.** Thiếu phạm vi, thẩm quyền và thời hạn rà soát ngoại lệ.
9. **Không kiểm tra bản backup có version.** Delete marker không chắc xóa phiên bản cũ.
10. **Không kiểm soát restore.** Dữ liệu đã xóa quay lại sau khôi phục.
11. **Tin schema hiện tại phản ánh toàn bộ dữ liệu cũ.** Những file dump và snapshot có thể chứa cột đã bỏ.
12. **Xóa metadata trước khi có kế hoạch xóa object.** Mất tham chiếu để xử lý file thực.
13. **Không có retry/checkpoint.** Job xóa một phần nhưng vẫn ghi trạng thái hoàn thành.
14. **Không theo dõi vendor.** Đường link bị thu hồi nhưng dữ liệu bên nhận vẫn còn.
15. **Đưa payload thật vào hồ sơ review.** Tạo thêm một kho nhạy cảm.
16. **Đồng nhất pseudonymization với dữ liệu vô danh.** Vẫn có thể liên kết và tái nhận diện.
17. **Quên mục đích analytics khác với mục đích gốc.** Dùng lại lịch sử dữ liệu mà chưa đánh giá.
18. **Không kiểm tra AI/RAG index và cache.** Nội dung vẫn có thể được truy xuất sau khi nguồn xóa.
19. **Không ngừng nguồn phát sinh trước khi purge.** Dữ liệu bị xóa liên tục được ghi lại.
20. **Thiếu owner cho dữ liệu dẫn xuất.** Không ai có thẩm quyền xác nhận tiếp tục giữ hay xóa.
21. **Đóng review quá sớm.** Bỏ qua bản sao chưa xử lý hoặc thiếu chứng cứ.
22. **Không hồi quy sau thay đổi SDK/schema.** Dữ liệu đã loại xuất hiện trở lại.

## 20. Bài tập thực hành: review kho dữ liệu tồn

**Bối cảnh:** Một nền tảng đặt lịch dùng Spring Boot, PostgreSQL, object storage, Redis, message broker, data warehouse, công cụ observability, backup và môi trường staging. Trong những năm trước, ứng dụng đã thu ngày sinh, số giấy tờ và ghi chú tự do. Sau khi tối thiểu hóa form, các trường này không còn được nhận trong phần lớn luồng mới.

Nhóm kỹ thuật khảo sát và ghi nhận **tình huống giả định**:

- Bảng `appointments` vẫn có cột ngày sinh và số giấy tờ ở record cũ.
- Một báo cáo BI theo tháng còn lưu email từng người dù dashboard chỉ dùng số lượng.
- Redis và các retry queue có entries không rõ TTL.
- Bucket export chứa CSV đã gửi một số đối tác trước đây.
- Staging DB từng được tạo bằng dump production.
- Trace lỗi của phiên bản cũ có request body.
- Backup bất biến còn giữ những phiên bản trước khi sửa schema.
- Một search index và vector index chứa nội dung ticket được trích xuất.
- Một số hồ sơ có thể chịu nghĩa vụ giữ riêng, nhưng hiện chưa có kết luận từ nhóm phụ trách.

### Yêu cầu

1. Lập **data inventory** cho mỗi asset: owner, mục đích, classification, nơi lưu, nguồn, bản sao và time anchor.
2. Vẽ data map từ API/database tới logs, cache, queue, warehouse, export, vendor, staging, index và backup.
3. Phân biệt asset còn mục đích vận hành, asset chỉ cần số liệu tổng hợp, bản copy không có nhu cầu, và asset chưa đủ căn cứ quyết định.
4. Thiết kế một **review checklist** về purpose, usage, retention, nghĩa vụ, legal hold và quyền truy cập.
5. Chọn hành động sơ bộ KEEP/RESTRICT/REDUCE/AGGREGATE/ARCHIVE/DELETE/ESCALATE cho từng nhóm, ghi rõ lý do và điều kiện.
6. Viết một hồ sơ YAML cho bản export có `review_id`, `asset_id`, `owner`, `retention_policy_ref`, `candidate_action`, `approvals`, `evidence_refs` và `verification`.
7. Thiết kế **dry run** chỉ dùng metadata và thống kê số lượng; giải thích vì sao một query theo tuổi không đủ làm điều kiện DELETE.
8. Lập kế hoạch xóa/migration theo batch có checkpoint, quyền thực thi giới hạn, retry idempotent và rollback/khôi phục phù hợp.
9. Mô tả cơ chế không làm dữ liệu đã xóa quay lại khi restore snapshot cũ.
10. Trình bày cách kiểm chứng bản sao ở vendor, object version history, logs, staging, search và vector index.
11. Thiết kế tối thiểu mười test gồm hold mới, dependency còn chạy, partial purge, schema client cũ, backup restore, vendor chưa xác nhận và AI retrieval.
12. Đề xuất các KPI đo tỷ lệ asset có owner/retention, backlog dữ liệu quá hạn, độ bao phủ lineage, thất bại purge và tái xuất hiện dữ liệu.

**Gợi ý hướng giải:** Trước hết phải ngừng thu trường không cần ở UI/API/SDK và không ghi raw payload. Không xóa hàng loạt nếu chưa xác minh nghĩa vụ lưu, owner hoặc mốc retention. Phần báo cáo BI có thể chuyển sang dữ liệu tổng hợp nhưng cần xem nguy cơ suy luận nhóm nhỏ. Bản staging nên chuyển sang dữ liệu synthetic. Khi xử lý bản export, phải xác định bên nhận, file object, bản version và mốc xóa. Backup cần vòng đời bảo vệ và cơ chế áp lại các quyết định xóa khi restore. Với AI index, cần xóa chunks, vectors và cache thuộc phạm vi thay vì chỉ xóa tài liệu nguồn.

**Ghi nhớ:** *Review dữ liệu tồn* là quá trình đối chiếu **dữ liệu thực sự đang lưu** với **mục đích còn hiệu lực, mức cần thiết, nghĩa vụ giữ, phân loại, quyền và thời hạn** để ra quyết định có chứng cứ. Tối thiểu hóa lưu trữ không đồng nghĩa xóa mọi bản ghi cũ hoặc chuyển chúng sang archive; nó có thể là giảm trường, tổng hợp, hạn chế, hoặc xóa đúng phạm vi. Chỉ khi kiểm soát được các bản sao, hậu kiểm, restore và sự tái phát sinh của dữ liệu thừa, một quyết định storage minimization mới có giá trị trong vận hành.
