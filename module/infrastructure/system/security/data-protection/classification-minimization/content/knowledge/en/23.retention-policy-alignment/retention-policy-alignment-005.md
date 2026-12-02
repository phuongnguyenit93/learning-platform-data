# Review hết hạn

## 1. Vì sao dữ liệu “đã quá hạn” vẫn còn trên hệ thống?

Một nền tảng học tập dùng Spring Boot quản lý tài khoản, bài nộp, kết quả chấm, chứng chỉ, ticket hỗ trợ, nhật ký xác thực và báo cáo vận hành. Nhóm kỹ thuật đã cấu hình một số tác vụ xóa dữ liệu cũ nhưng phát hiện:

- Ticket hỗ trợ đã đóng từ lâu vẫn có ảnh chụp màn hình chứa thông tin người học trong object storage.
- Hệ thống tìm kiếm giữ bản index và preview của tài liệu đã được gỡ khỏi ứng dụng chính.
- Báo cáo học tập đã tổng hợp nhưng data lake vẫn giữ bảng trung gian có `learner_id` và email.
- Một số file xuất cho đối tác có signed URL đã hết hiệu lực, trong khi file gốc của bản xuất vẫn được lưu.
- Thông tin sau khi bị xóa khỏi database có thể tái xuất hiện khi phục hồi snapshot cũ.
- Một số record cần giữ để phục vụ nghĩa vụ hoặc sự cố đang điều tra, nên không thể xóa bằng một job quét theo tuổi dữ liệu.

Đội vận hành đặt câu hỏi: “Đến đúng ngày hết hạn thì cứ `DELETE` tất cả được không?”. Câu trả lời là **không**. Cần biết **thời điểm bắt đầu tính hạn, mục đích giữ, chủ sở hữu, phân loại, bản sao liên quan, ngoại lệ có thẩm quyền, dữ liệu được phép chuyển đổi và bằng chứng xử lý**.

**Review hết hạn** là hoạt động có kiểm soát để đánh giá một tài sản dữ liệu hoặc quyền/ngoại lệ đã đến mốc xem xét hay hết hiệu lực, từ đó quyết định: **xóa, giảm dữ liệu, khử định danh khi đủ điều kiện, lưu tiếp theo căn cứ hợp lệ, chuyển kho, hạn chế truy cập, hoặc yêu cầu xác minh thêm**. Review không có nghĩa tự động gia hạn dữ liệu; cũng không phải mọi trường hợp đến hạn đều được xóa tức thời bất chấp nghĩa vụ khác.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này thuộc chương **Retention liên kết**. Nó gắn trực tiếp với mục tiêu thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, kiểm kê và gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên vòng đời.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data expiry**, **retention expiry**, **purpose expiry**, **access/link expiry**, **exception/approval expiry** và **policy review due**.
2. Xác định đúng **trigger bắt đầu tính hạn**, timezone, version của retention rule và điều kiện chuyển trạng thái.
3. Liên kết inventory, label, purpose, owner, dataset, record, field, artifact và **lineage bản dẫn xuất** với retention schedule.
4. Thiết kế **review queue** có owner, quyền quyết định, trạng thái, lý do, thời hạn xử lý và audit.
5. Phân biệt **legal/regulatory hold** hoặc nghĩa vụ giữ có căn cứ với hành vi giữ “just in case”; tránh gia hạn vô thời hạn.
6. Thiết kế các hành động xử lý: delete, purge, redact, aggregate, restrict, archive có mục đích, de-identify nếu đáp ứng điều kiện.
7. Đánh giá xóa thực tế ở DB, cache, search, message broker, log, export, backup, test và bên thứ ba.
8. Triển khai minh họa bằng SQL, Java/Spring Boot và event-driven workflow, bao gồm idempotency, kiểm tra quyền và tính nhất quán.
9. Thiết kế kiểm thử, cảnh báo overdue, bằng chứng đóng và quy trình ứng phó khi dữ liệu hết hạn chưa được xử lý hoặc bị tái xuất hiện.

## 2. Các khái niệm về “hết hạn” cần tách biệt

### 2.1. Không có một đồng hồ chung cho mọi thứ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Retention period** | Khoảng thời gian giữ dữ liệu theo một mục đích/quy tắc | Giữ log vận hành trong khoảng thời gian do tổ chức phê duyệt |
| **Retention trigger** | Sự kiện/mốc bắt đầu tính khoảng giữ | Ticket chuyển `CLOSED`, giao dịch hoàn tất, tài khoản đóng |
| **Retention expiry** | Mốc kết thúc thời gian giữ theo rule áp dụng | `closed_at + approved_retention_duration` |
| **Purpose expiry** | Mục đích xử lý không còn cần dữ liệu ở dạng hiện tại | Kết thúc quá trình xử lý một yêu cầu hỗ trợ |
| **Data validity expiry** | Bản thân giá trị không còn đáng tin để dùng | OTP hết hạn, báo giá hết hiệu lực |
| **Access/link expiry** | Quyền xem, token hoặc signed URL ngừng có hiệu lực | Link tải tài liệu có TTL ngắn |
| **Publication expiry** | Dừng phát hành công khai một nội dung/phiên bản | Lịch tuyển sinh kết thúc |
| **Temporary exception expiry** | Ngoại lệ được phê duyệt hết hiệu lực | Cho phép giữ một bản debug trong thời hạn sự cố |
| **Legal/other preservation hold** | Căn cứ cụ thể yêu cầu tạm dừng xử lý xóa cho phạm vi xác định | Một tập bằng chứng liên quan tranh chấp cần bảo toàn |
| **Policy review due** | Đến kỳ đánh giá lại chính sách, chưa chắc dữ liệu cụ thể đã hết hạn | Rà soát annual retention schedule |
| **Deletion deadline** | Mốc phải hoàn thành hành động theo nghĩa vụ/quy trình áp dụng | Tùy nguồn căn cứ, yêu cầu và quy trình |

**Link hết hạn không đồng nghĩa dữ liệu gốc đã bị xóa.** **Một cuộc review policy đã quá hạn không có nghĩa mọi record phải xóa ngay**, nhưng là rủi ro quản trị cần xử lý. Ngược lại, **bản ghi đã hết retention không được giữ mãi** chỉ vì chưa đến kỳ review chính sách tổng thể.

### 2.2. Ví dụ ba mốc khác nhau cho một báo cáo

Một báo cáo hoàn thành khóa học được tạo từ dữ liệu cá nhân:

1. **Data source:** kết quả học tập gốc, có thời hạn giữ riêng theo nghiệp vụ.
2. **Derived export:** CSV gửi đối tác, chỉ cần trong cửa sổ phục vụ đối soát được phê duyệt.
3. **Signed download link:** có thể hết hiệu lực sớm hơn file export.

Sau khi link hết hạn, file có thể vẫn tồn tại, cần xóa theo retention của export. Sau khi file export bị xóa, dữ liệu nguồn có thể vẫn được giữ hợp lệ theo một rule khác. Không sao chép nguyên TTL nguồn cho mọi sản phẩm dẫn xuất.

### 2.3. Khi nào “quá hạn” không có nghĩa xóa ngay?

Một record có thể ở trạng thái:

- **Đang chịu preservation hold hợp lệ:** phải bảo toàn phạm vi dữ liệu đúng yêu cầu, tránh xóa sai.
- **Chờ kiểm chứng owner:** rule mâu thuẫn, chưa biết mốc bắt đầu tính.
- **Đang trong job xóa chưa hoàn tất:** cần trạng thái, retry và xác minh.
- **Đã giảm định danh hoặc tổng hợp hợp lệ:** xử lý dữ liệu gốc và bản dẫn xuất có thể khác nhau.
- **Có nghĩa vụ lưu độc lập:** một phần audit/transaction có thể có thời hạn khác với payload hỗ trợ.

Phân biệt **ngoại lệ có thời hạn, thẩm quyền và bằng chứng** với việc dùng “không chắc nên cứ giữ” để lách mục tiêu tối thiểu hóa.

## 3. Retention alignment: từ mục đích đến hành động có thể kiểm chứng

### 3.1. Retention không chỉ là một trường `expires_at`

Một chính sách đầy đủ nên trả lời:

1. **Cái gì?** Dataset, record, field, object, bản export, log, backup hay snapshot.
2. **Vì sao giữ?** Mục đích cụ thể, nghĩa vụ hoặc cơ sở xử lý phù hợp.
3. **Bắt đầu khi nào?** Trigger nghiệp vụ hoặc thời điểm phát sinh.
4. **Bao lâu?** Khoảng giữ, điều kiện chấm dứt, lịch rà soát.
5. **Ai quyết định?** Data owner, reviewer, bộ phận security/privacy/legal theo phạm vi.
6. **Khi hết hạn làm gì?** Xóa, giảm dữ liệu, chuyển trạng thái, archive, hủy link hay đánh giá bổ sung.
7. **Ở đâu?** Nguồn, replicas, cache, search, queue, logs, exports, backups, vendor, dev/test.
8. **Bằng chứng nào?** Job/action, policy version, đối tượng, kết quả xác minh và ngoại lệ.

Một TTL không đúng trigger có thể **xóa quá sớm** hoặc **giữ quá lâu**. Một job xóa bảng chính nhưng bỏ mọi bản sao không hoàn thành ý định bảo vệ dữ liệu.

### 3.2. Chuỗi liên kết chính sách

```mermaid
flowchart LR
    I["Data inventory + lineage"] --> C["Classification + data categories"]
    C --> P["Processing purpose + owner"]
    P --> R["Retention rule + trigger + duration"]
    R --> E["Expiry evaluation / review queue"]
    E --> D{"Decision + obligations"}
    D --> A["Delete / minimize / restrict / archive / hold"]
    A --> V["Verify source + copies + destinations"]
    V --> U["Audit evidence + next review"]
```

**Retention liên kết** nghĩa là retention rule có thể truy về **tài sản, chủ sở hữu, mục đích, nhãn, category, luồng dữ liệu và các bản sao**. Nếu thay purpose hoặc nơi nhận, retention không thể tiếp tục vận hành trên giả định cũ mà không đánh giá.

### 3.3. Data category giúp xác định rủi ro, không tự cho ra TTL

| Category | Ví dụ | Câu hỏi riêng khi review |
| --- | --- | --- |
| Authentication data | Session, reset token, OTP, verification log | Giá trị đã hết hiệu lực chưa; có nguy cơ chiếm quyền nếu còn bản sao? |
| Learner profile | Email, phone, dữ liệu hồ sơ | Có còn purpose sử dụng từng field hay chỉ cần account ref? |
| Assessment result | Điểm, kỳ, chấm lại, chứng chỉ | Có nghĩa vụ giữ tính toàn vẹn/hồ sơ học tập không? |
| Support ticket | Nội dung trao đổi, attachment, screenshot | Đóng ticket khi nào; attachment có TTL khác text? |
| Operational telemetry | Request ID, latency, error events | Có cần raw events lâu hay chỉ histogram/aggregate? |
| Security audit | Actor/action/time/outcome | Có nghĩa vụ bảo toàn chứng cứ và điều kiện hạn chế riêng không? |
| Public catalog | Mô tả khóa học và media | Bản công bố còn hợp lệ không, phiên bản cũ đã gỡ đúng chưa? |
| Export/partner copy | CSV/PDF, file giới hạn người nhận | Hết purpose/share link, file và bản sao đối tác xử lý ra sao? |
| Test data | Synthetic, bản copy production có điều kiện | Có thật sự cần production, đến lúc dọn môi trường chưa? |

Không đặt một con số cố định cho mọi dữ liệu “nhạy cảm” hoặc “public”. Mức phân loại quyết định **bảo vệ và review**; thời gian giữ phải dựa trên purpose/nghĩa vụ và chính sách áp dụng, với chủ sở hữu cụ thể.

### 3.4. Mẫu retention schedule

| Stream/asset | Trigger | Đích khi đến hạn | Review đặc biệt |
| --- | --- | --- | --- |
| Temporary upload | Upload bị bỏ dở hoặc workflow chấm dứt | Xóa nội dung tạm và preview/cache | Có artifact được gắn vào hồ sơ chính không? |
| Support attachment | Ticket kết thúc và hết nhu cầu lưu | Xóa/giảm nội dung thừa, kiểm tra object/index | Có investigation hold được duyệt không? |
| Password reset token | Tạo token hoặc kích hoạt token mới | Vô hiệu hóa, xóa/expire credential material | Tránh log token; lưu audit tách biệt |
| Debug export | Tạo artifact theo incident | Xóa file/link/queue bản xuất khi hết scope | Ticket/approval, người nhận và hạn |
| Operational trace | Event time/ingest theo rule | TTL, roll-up khi có purpose | Có field nhạy cảm lộ trong span không? |
| Certificate audit | Phát hành hoặc chấm dứt hiệu lực theo rule | Giữ/xóa theo nghĩa vụ đã xác định | Integrity, phiên bản và sự kiện điều chỉnh |
| Partner report | Delivery và kết thúc kỳ đối soát | Thu hồi quyền, xóa bản công ty kiểm soát | Hợp đồng bên nhận và copies |

Mọi thời hạn ở bảng là **định hướng theo trigger và hành động**, không đưa ra số ngày giả định như quy định bắt buộc.

## 4. Xác định đúng đồng hồ, trigger và khoảng giữ

### 4.1. Các kiểu trigger phổ biến

- **Creation-based:** tính từ `created_at` hoặc `event_time`.
- **Completion-based:** tính từ `closed_at`, `finalized_at`, `delivered_at`.
- **Termination-based:** tính từ kết thúc tài khoản/hợp đồng/dịch vụ.
- **Last-action-based:** tính từ hành động phù hợp đã định nghĩa (cần tránh hoạt động vô nghĩa kéo dài thời hạn).
- **State-dependent:** một số giai đoạn có rule khác, ví dụ `DRAFT`, `ISSUED`, `REVOKED`.
- **Purpose-ended:** tại thời điểm mục đích cụ thể chấm dứt.
- **Fixed review date:** một ngoại lệ cần người có thẩm quyền đánh giá lại vào ngày cụ thể.

**Cần chọn trigger có ngữ nghĩa nghiệp vụ và chống thao túng.** Nếu mỗi lần người dùng mở một trang lại cập nhật `last_accessed_at`, không nên mặc nhiên dùng dấu thời gian đó kéo dài giữ mọi dữ liệu cá nhân.

### 4.2. Công thức khái niệm

Với dữ liệu `d` chịu rule `p`:

\[
t_{\mathrm{expiry}}(d,p)=t_{\mathrm{trigger}}(d,p)+\Delta_{\mathrm{retention}}(p)
\]

Trong đó `t_trigger` là sự kiện có thẩm quyền, `Δ_retention` là khoảng giữ phù hợp. Khi khoảng giữ tính bằng tháng/năm, phải định nghĩa **calendar arithmetic**, ngày cuối tháng, leap year, timezone và daylight-saving semantics phù hợp. Không mặc định “một tháng = 30 ngày” hoặc “một năm = 365 ngày” nếu chính sách dùng lịch.

**Quy tắc:** lưu timestamps dưới dạng tức thời chuẩn hóa khi thích hợp (ví dụ UTC/`Instant`), lưu cả **timezone/calendar policy** khi quyết định theo ngày địa phương và không so sánh chuỗi giờ tùy tiện.

### 4.3. Ngày hết hạn khác mốc review

Một bản ghi có thể có:

- `expires_at`: mốc retention theo rule.
- `review_due_at`: thời điểm cần người kiểm tra điều kiện.
- `delete_by_at`: mốc hành động dự kiến theo quy trình/nghĩa vụ.
- `access_ends_at`: hạn quyền tải/xem.
- `hold_review_at`: ngày rà soát ngoại lệ giữ.

Không gộp chúng vào một trường `end_date` nếu từng loại có trách nhiệm khác nhau.

### 4.4. Dữ liệu đến muộn và sửa mốc

Một event xử lý lại không nhất thiết làm thời hạn bắt đầu lại. Ví dụ một ticket đóng ngày 1, event đến hệ thống lưu trữ ngày 3; nếu retention trigger là `closed_at`, không tự dùng `ingested_at` để nới hạn. Nhưng nếu timestamp nguồn không đáng tin, phải xác định cách xử lý theo policy, không mù quáng tin giá trị client gửi.

Khi trigger bị sửa hợp lệ (ví dụ ticket mở lại vì lỗi chưa xử lý), cần:

1. Định nghĩa liệu retention rule có được tính lại không.
2. Ghi lý do, người/luồng có quyền và version thay đổi.
3. Tránh cho actor bất kỳ kéo dài hạn bằng thao tác giả.
4. Xem các bản sao có lịch xóa riêng đã được tạo.

### 4.5. Policy version thay đổi

Một rule mới có thể rút ngắn hoặc kéo dài thời hạn. Review cần biết **hiệu lực áp dụng**: dữ liệu nào chịu rule cũ/mới, có điều kiện chuyển tiếp hay ngoại lệ nào, và quyền ai phê duyệt. Không âm thầm cập nhật mọi `expires_at` rồi mất lịch sử quyết định.

## 5. Phân biệt “retention review” và “giữ vì legal hold”

### 5.1. Hold phải có phạm vi

Một preservation hold hợp lệ thường cần:

- ID/hồ sơ lý do hoặc căn cứ được lưu trong vùng bảo vệ.
- Người/đơn vị có thẩm quyền quyết định.
- Những dataset, record, thời kỳ và trường bị ảnh hưởng.
- Thời điểm hiệu lực và điều kiện kết thúc/review tiếp.
- Hành động bị tạm dừng, ví dụ purge; những hành động khác còn được phép.
- Audit tạo, sửa, gia hạn, chấm dứt hold.

Không biến một hold cho **hai ticket** thành lý do giữ mọi bản ghi của toàn hệ thống vô thời hạn.

### 5.2. Hold không có nghĩa “ai cũng được xem”

Hold có thể yêu cầu bảo toàn evidence nhưng **không làm giảm yêu cầu bảo mật và phân quyền**. Dữ liệu đang hold cần:

- Truy cập tối thiểu và ghi nhận người truy cập khi phù hợp.
- Bảo vệ integrity/evidence chain.
- Không copy tràn lan sang workspace cá nhân.
- Rà soát phạm vi và quyền khi case kết thúc.

### 5.3. Một record có thể chịu nhiều căn cứ

Ví dụ dữ liệu hỗ trợ đã hết mục đích vận hành nhưng một phần audit cần giữ theo nghĩa vụ khác. Có thể:

1. Xóa attachment và nội dung không cần.
2. Giữ audit event tối thiểu phục vụ căn cứ còn hiệu lực.
3. Hạn chế quyền và loại bỏ bản sao hỗ trợ thừa.
4. Đặt mốc review tiếp cho phần còn giữ.

Không giải quyết mâu thuẫn bằng cách giữ toàn record “cho chắc” khi chỉ một subset cần bảo toàn; cũng không xóa phần có nghĩa vụ giữ mà chưa được phép.

### 5.4. Ghi nhận xung đột chính sách

| Xung đột | Cách xử lý đúng |
| --- | --- |
| Mốc expiry đã qua nhưng có hold hợp lệ | Đánh dấu `BLOCKED_BY_HOLD`, xác minh scope và ngày review |
| Hold đã hết nhưng job xóa chưa chạy | Đưa lại vào queue theo retention hiện hành, không tự gia hạn |
| Hai rule khác nhau áp lên cùng object | Review căn cứ, phân tách dữ liệu hoặc thiết kế composite decision |
| Người tạo dữ liệu muốn gia hạn vì “để phòng khi” | Yêu cầu purpose/authority và phạm vi tối thiểu |
| Yêu cầu xóa và nghĩa vụ giữ có thể xung đột | Phân loại và chuyển người có thẩm quyền, không quyết định ngầm |

Không viết quy tắc pháp lý phổ quát từ ví dụ: luật, hợp đồng và trường hợp cụ thể có thể quy định những thời hạn/ngoại lệ khác nhau.

## 6. Review hết hạn phải xét cả data lineage

### 6.1. Một nguồn tạo nhiều “hậu duệ”

```mermaid
flowchart TD
    DB[("Learner source records")]
    API["Authorized API"]
    LOG[("Operational log/traces")]
    ETL["ETL: selected columns"]
    RAW[("Temporary table / data lake")]
    AGG[("Aggregated completion counts")]
    EXPORT[("Partner CSV/PDF export")]
    SEARCH[("Search index / preview")]
    CACHE[("Cache")]
    BACKUP[("Snapshots / backup")]
    DB --> API --> CACHE
    DB --> LOG
    DB --> ETL --> RAW --> AGG --> EXPORT
    DB --> SEARCH
    DB --> BACKUP
```

Mỗi nhánh có thể có **purpose, recipient, retention và kiểm soát riêng**. Không suy ra rằng xóa ở `DB` đã xóa ở `RAW`, `SEARCH`, `CACHE`, `EXPORT` hoặc `BACKUP`.

### 6.2. Bản dẫn xuất không mặc định có cùng hạn

| Dữ liệu | Có thể khác nguồn ra sao? |
| --- | --- |
| File xuất theo yêu cầu hỗ trợ | TTL có thể ngắn, kết thúc khi ticket/delivery xong |
| Số liệu tổng hợp dài hạn | Có thể giữ lâu hơn nếu còn mục đích hợp lệ và nguy cơ suy luận đã được đánh giá |
| Index tìm kiếm | Phải phản ánh quyền, xóa và label nguồn đủ kịp thời |
| Model features/embeddings | Vẫn có khả năng chứa/tiết lộ thông tin cá nhân; cần purpose và retention riêng |
| Audit truy cập | Có thể có nghĩa vụ/retention khác raw payload |
| Retry/DLQ | Chỉ cần cho khắc phục pipeline, không phải kho archive mặc định |

**Lineage giúp tìm nơi dữ liệu đã đi**, nhưng không tự quyết định rằng mọi bản tổng hợp phải xóa khi một record nguồn hết hạn. Cần xét tính nhận diện, mức aggregate, nghĩa vụ và mục đích của output.

### 6.3. Hai loại liên kết

1. **Data lineage:** nguồn/cột/record nào dẫn tới output và destination nào nhận.
2. **Retention dependency:** khi nguồn đổi trạng thái (xóa, hết purpose, thu hồi consent/approval, đổi label), output nào phải đánh giá lại hoặc xử lý tương ứng.

Không phải mọi lineage edge đều kéo theo lệnh xóa tự động. Ví dụ một báo cáo thống kê đã được khử định danh đúng điều kiện có thể có quyết định khác; một bản export chứa email thì không thể viện dẫn “derived” để thoát quản trị nguồn.

### 6.4. Trường hợp dữ liệu đã bị aggregate

Một báo cáo `completed_count` có thể được phép giữ cho phân tích xu hướng nếu đã được xác minh không còn nhận diện hoặc liên kết với cá nhân theo điều kiện áp dụng. Tuy nhiên:

- Nhóm chỉ một người có thể suy ra kết quả học viên.
- Hiệu số giữa hai báo cáo có thể tiết lộ thay đổi cá nhân.
- Dữ liệu pseudonymous/hashing vẫn có thể liên kết.
- Tổ chức có thể có nghĩa vụ hợp đồng với bản tổng hợp.

Do đó **review content và inference risk** trước khi hạ nhãn hoặc đặt retention mới.

## 7. Inventory phục vụ review hết hạn

### 7.1. Trường dữ liệu cần thiết

| Trường registry | Mục đích |
| --- | --- |
| `asset_ref` / `record_key` | Định danh đối tượng được review, hạn chế chứa PII trực tiếp |
| `dataset_ref`, `schema_version` | Gắn đối tượng vào inventory |
| `category_label` | Biết độ nhạy cảm/obligations |
| `purpose_id`, `retention_policy_ref` | Căn cứ giữ và quy tắc |
| `rule_version` | Biết logic nào tạo expiry |
| `trigger_type`, `trigger_at` | Xác định mốc khởi đầu |
| `expires_at` | Kết quả tính hạn đã chuẩn hóa |
| `review_due_at` | Mốc bắt buộc người/engine rà soát |
| `owner_ref`, `steward_ref` | Người chịu trách nhiệm |
| `current_state` | `ACTIVE`, `DUE`, `ON_HOLD`, `PURGE_PENDING`, ... |
| `hold_ref` | Hold có căn cứ, không chứa toàn nội dung vụ việc trong registry rộng |
| `source_version`, `lineage_ref` | Tìm data products và bản sao |
| `destinations` | Storage, index, cache, partner, export |
| `decision_ref` | Quyết định gần nhất và người có quyền |
| `last_verified_at` | Thời điểm kiểm tra xử lý thực tế |
| `next_action_at` | Mốc xử lý/retry/review tiếp |

Registry không nên chứa password, token, bài làm hoặc raw PII chỉ để quản trị thời hạn. Nếu định danh tham chiếu vẫn liên kết được với người học, registry cũng cần quyền/retention thích hợp.

### 7.2. YAML ví dụ cho một record cần review

```yaml
retention_review_item:
  review_ref: RETREV-2026-019
  asset_ref: support-attachment-817
  dataset_ref: learning-support-attachments
  category: support_content
  classification: CONFIDENTIAL
  purpose_id: resolve_support_ticket
  policy_ref: support-attachment-lifecycle
  policy_version: v3
  trigger_type: TICKET_CLOSED
  trigger_at: "2026-08-01T09:00:00Z"
  expires_at: "2026-10-30T09:00:00Z"
  review_due_at: "2026-10-30T09:00:00Z"
  owner_ref: learner-support-data-owner
  state: DUE_FOR_REVIEW
  candidate_actions:
    - DELETE_SOURCE
    - PURGE_PREVIEW_AND_CACHE
    - CHECK_LINKS_AND_EXPORTS
  lineage_ref: attachment-lineage-817
  preservation_hold_ref: null
  recipient_scope: internal_support
  audit_policy_ref: retention-decision-audit
```

Các mốc và policy trong ví dụ **giả lập cho học tập**, không tuyên bố tổ chức thực tế phải giữ 90 ngày hay áp dụng quy định như thế. Ngày review được lấy từ metadata có quyền, không phải ý kiến của người có thể sửa file tùy ý.

### 7.3. Trạng thái chuẩn hóa

```text
ACTIVE
  -> DUE_FOR_REVIEW
  -> REVIEWING
  -> APPROVED_FOR_DISPOSAL
  -> DISPOSAL_IN_PROGRESS
  -> VERIFYING_COPIES
  -> COMPLETED

REVIEWING
  -> BLOCKED_BY_HOLD
  -> REQUIRES_POLICY_DECISION
  -> APPROVED_FOR_MINIMIZATION
  -> APPROVED_FOR_AUTHORIZED_EXTENSION
```

Một hệ thống thực tế có thể cần thêm retry/failed/partial trạng thái. **Không đánh dấu `COMPLETED` chỉ vì đã gửi lệnh xóa**; cần bằng chứng nơi xử lý và giới hạn đã xác minh.

## 8. Quy trình review hết hạn đầu–cuối

### 8.1. Các bước

```mermaid
flowchart TD
    A["Inventory + retention schedule"]
    B["Detect DUE by trusted clock/trigger"]
    C["Resolve owner, policy version, scope"]
    D{"Valid hold / independent duty?"}
    E["Block disposal for scoped data; set hold review"]
    F{"Purpose still valid and approved?"}
    G["Review extension/exception with evidence"]
    H["Plan minimal disposal/transform by copies"]
    I["Authorize and execute idempotently"]
    J["Verify hot source, indices, caches, exports, backups policy"]
    K{"All controllable actions complete?"}
    L["COMPLETED with evidence + residual limitations"]
    M["RETRY / PARTIAL / ESCALATE with owner and due"]
    A --> B --> C --> D
    D -->|"Có"| E --> C
    D -->|"Không"| F
    F -->|"Có với căn cứ mới"| G --> C
    F -->|"Không"| H --> I --> J --> K
    K -->|"Có"| L
    K -->|"Không"| M --> J
```

Nếu dữ liệu đã bị lộ hoặc cần thu hồi quyền khẩn cấp, **containment** có thể chạy trước review chi tiết. Nếu cần bảo toàn bằng chứng do hold, không hủy dữ liệu trong phạm vi hold khi chưa có quyết định hợp lệ.

### 8.2. P0 — Tạo candidate có căn cứ

Job không tự quét mọi dữ liệu bằng một câu `DELETE WHERE created_at < ...`. Trước tiên:

- Lấy đúng `policy_ref` và version có hiệu lực.
- Xác định trigger đã xảy ra chưa.
- Tính thời điểm hạn/tiến độ với đồng hồ tin cậy.
- Đối chiếu state hiện tại; không lấy bản ghi đang dùng đúng mục đích cho giai đoạn khác.
- Gắn owner và phạm vi xử lý.

Candidate có thể được tạo tự động; quyết định xóa hoặc chuyển trạng thái có thể tự động với loại dữ liệu/rule đã được phê duyệt, nhưng những trường hợp mâu thuẫn hoặc rủi ro cao nên yêu cầu review phù hợp.

### 8.3. P1 — Xác định lý do giữ tiếp hoặc không

Review hỏi:

1. Mục đích ban đầu đã kết thúc thật chưa?
2. Có nghĩa vụ giữ độc lập còn hiệu lực không?
3. Hold có đúng tài sản và khoảng thời gian không?
4. Có thể chỉ giữ một **subset** tối thiểu không?
5. Có thể chuyển sang dạng aggregate/ẩn danh đủ điều kiện không?
6. Nếu giữ tiếp, mốc xem lại và người chịu trách nhiệm là ai?

“Có thể cần sau này” không phải chứng cứ đủ để kéo dài retention vô hạn.

### 8.4. P2 — Lập kế hoạch xử lý bản sao

Với mỗi destination:

| Destination | Hành động cần đánh giá |
| --- | --- |
| Primary DB | Hard delete/crypto-erase/anonymize/restrict theo policy |
| Read replicas | Replication lag và sự kiện delete đã áp dụng |
| Cache/CDN | Invalidate/purge, khóa cache theo quyền |
| Search index | Delete/reindex và preview không còn dữ liệu |
| Object store | Object versions, thumbnails, exports, lifecycle |
| Queue/DLQ | TTL, consumer replay và bản payload còn lại |
| Logs/traces | Retention, token/PII incident xử lý riêng, audit hợp lệ |
| Data lake/warehouse | Bảng staging, snapshot, materialized views, derived products |
| Backup/snapshot | Lịch hết hạn, tính bất biến, quy trình restore an toàn |
| Dev/test | Synthetic replacement, dọn copy production đã cho phép |
| Third party | Recipient, contractual lifecycle, API deletion/request evidence |

### 8.5. P3 — Quyết định và thực thi

Một decision hợp lệ có thể là:

- `DELETE`: xóa nội dung nguồn/copy theo policy.
- `REDACT/REMOVE_FIELDS`: bỏ trường thừa khỏi bản được phép giữ.
- `AGGREGATE`: chỉ giữ thống kê còn purpose và đã review inference.
- `RESTRICT`: tạm khóa quyền trong khi review hoặc bảo toàn.
- `ARCHIVE_WITH_PURPOSE`: chuyển lưu có nghĩa vụ và giới hạn, không phải “đem đi giấu”.
- `EXTEND_WITH_APPROVAL`: giữ theo căn cứ/phạm vi/ngày review mới.
- `BLOCKED_BY_HOLD`: tạm giữ phần có phạm vi bảo toàn.
- `ESCALATE`: rule chưa rõ, cần authority quyết định.

Không có lựa chọn “MARK_REVIEWED” tự động đủ để kết thúc khi chưa có hành động và kiểm chứng.

### 8.6. P4 — Kiểm chứng và đóng review

Sau job:

- Xác minh bản gốc và các copies đã xác định.
- Kiểm tra chưa còn public link/old preview khi có mục tiêu gỡ.
- Không có sự kiện replay hoặc restore tái tạo dữ liệu đã xử lý.
- Lưu audit kết quả và exceptions chưa giải quyết.
- Nếu còn bản sao ngoài kiểm soát, ghi rõ giới hạn và hành động liên hệ bên nhận.
- Đặt mốc kiểm tra lại nếu cần và chỉ đóng khi điều kiện đóng theo policy đạt.

**Không giả định `HTTP 200` từ API xóa, `rows affected > 0` hoặc “job succeeded” là bằng chứng tất cả bản sao đã xử lý.**

## 9. Phân quyền, RACI và ngăn gia hạn tùy tiện

### 9.1. Vai trò

| Vai trò | Quyết định/nhiệm vụ |
| --- | --- |
| Data owner | Xác nhận mục đích, trạng thái dữ liệu và xử lý nghiệp vụ |
| Data steward/governance | Inventory, nhãn, schedule, rule version và lineage |
| Privacy/legal theo trường hợp | Đánh giá nghĩa vụ giữ/xóa, preservation hold, ngoại lệ |
| Security | Bảo vệ truy cập, audit, integrity, incidents và evidence |
| Engineering/platform | Tạo jobs, kiểm tra đúng object, idempotency, retries, ACL |
| SRE/operations | Theo dõi SLA, queue, lỗi pipeline, backup/restore và verification |
| Vendor/partner owner | Theo dõi retention của bên nhận, thỏa thuận và bằng chứng |
| Reviewer/auditor | Xác minh quyết định và hiệu lực kiểm soát theo thẩm quyền |

Một nhóm nhỏ có thể gộp vai trò nhưng vẫn cần quản lý **ai được gia hạn, ai được đặt hold, ai được chạy purge**, và ai kiểm tra kết quả.

### 9.2. Quyền tối thiểu theo hành động

Không phải mọi người xem được record đều được:

- Đổi `expires_at`.
- Đặt `legal_hold=true`.
- Xóa hoặc phục hồi một file có dữ liệu cá nhân.
- Xác nhận “retention completed”.
- Cho phép giữ thêm dữ liệu thô.
- Export danh sách record quá hạn.

Một tài khoản job được phép thực thi purge theo scope có thể **không** được phép thay retention policy. Một reviewer có quyền duyệt có thể **không** cần quyền xem raw bài làm.

### 9.3. Gia hạn có kiểm soát

```yaml
retention_extension_decision:
  decision_ref: RETEXT-2026-004
  asset_scope:
    - support-ticket-042
  prior_policy_ref: support-attachment-lifecycle-v3
  reason_category: approved_incident_investigation
  approved_purpose_ref: security_incident_response
  approving_authority_ref: designated_case_owner
  scope_reduction:
    keep: [audit_event_references, necessary_attachment]
    remove: [unneeded_previews, extra_exports]
  extension_valid_until: "2026-12-31T00:00:00Z"
  review_due_at: "2026-12-15T00:00:00Z"
  access_policy_ref: restricted_incident_evidence
  audit_ref: protected-retention-extension-audit
```

Các mốc là minh họa. Cần xác nhận có quyền phê duyệt cho từng tình huống; giá trị YAML không tự là cơ sở pháp lý. **Gia hạn một phần cần thiết** tốt hơn giữ toàn bộ các bản sao.

## 10. Thiết kế retention policy và rule engine

### 10.1. Policy phải có scope và outcome rõ

```yaml
retention_policy:
  policy_id: support-attachment-lifecycle
  version: v3
  owner: learner-support-data-owner
  purpose_id: support_case_resolution
  dataset_categories:
    - support_attachment
    - support_case_metadata
  rule:
    eligible_status: CLOSED
    trigger_field: closed_at
    duration_ref: approved_support_attachment_duration
    timezone_policy: UTC_INSTANT_WITH_CALENDAR_RULE
  default_for_unknown_trigger: REVIEW_REQUIRED
  allowed_actions_at_expiry:
    - DELETE_ATTACHMENT
    - PURGE_PREVIEW
    - INVALIDATE_LINK
    - VERIFY_DERIVED_COPIES
  preservation_hold:
    require_authorized_record: true
    scope_must_be_explicit: true
    next_review_required: true
  destinations:
    - primary_object_store
    - preview_index
    - app_cache
    - approved_export_location
  audit:
    record_policy_version: true
    record_effective_action: true
    do_not_store_raw_attachment: true
  trigger_review_when:
    - policy_changed
    - purpose_changed
    - source_schema_changed
    - destination_changed
    - hold_created_or_released
```

Đây là schema **minh họa**, không phải cấu hình mặc định cho Spring Boot, object storage hay pháp luật. Giá trị `duration_ref` tham chiếu lịch được phê duyệt ở nơi đáng tin; không tự tạo số ngày làm quy định.

### 10.2. Mô hình quyết định khái niệm

```text
function evaluateRetention(asset, now, policyRegistry):
    policy = policyRegistry.resolveEffectiveRule(asset)
    if policy absent or asset.owner missing:
        return REVIEW_REQUIRED("NO_TRUSTED_POLICY")

    if asset.currentPurpose not compatible with policy:
        return REVIEW_REQUIRED("PURPOSE_MISMATCH")

    trigger = resolveVerifiedBusinessTrigger(asset, policy)
    if trigger missing or conflicting:
        return REVIEW_REQUIRED("UNVERIFIED_TRIGGER")

    expiry = computeExpiryWithCalendarRules(trigger, policy)
    if now < expiry:
        return NOT_DUE(expiry)

    hold = lookupAuthorizedPreservationHold(asset)
    if hold applies to this asset and action:
        return BLOCKED_BY_HOLD(hold.reviewDueAt)

    if unresolvedIndependentRetentionObligation(asset):
        return REQUIRE_AUTHORIZED_DECISION

    plan = minimizeAndDisposeAcrossApprovedDestinations(asset, policy)
    if plan cannot identify required copies:
        return REVIEW_REQUIRED("INCOMPLETE_DESTINATION_INVENTORY")

    return APPROVED_DISPOSAL_PLAN(plan, policy.version)
```

Đây là pseudocode. Không đủ để thực thi trên production mà thiếu authorization, concurrency control, identity, audit, retry, vendor APIs và verification.

### 10.3. Thay policy không được ngầm cấp quyền đọc

Một job review chỉ cần metadata và reference để phát hiện due status. Khi cần kiểm tra nội dung của một file nhạy cảm, mới dùng đường truy cập có phê duyệt và scope. **Retention engine không mặc nhiên cần quyền SELECT toàn bộ dữ liệu nguồn hoặc tất cả secret.**

## 11. SQL: tìm record đến hạn, không xóa bừa

### 11.1. Lược đồ metadata minh họa

Một hệ thống có thể lưu retention metadata độc lập với nội dung nguồn:

```sql
-- PostgreSQL minh họa cho dữ liệu metadata quản trị.
CREATE TABLE retention_items (
    asset_ref           VARCHAR(120) PRIMARY KEY,
    dataset_ref         VARCHAR(120) NOT NULL,
    owner_ref           VARCHAR(120) NOT NULL,
    policy_ref          VARCHAR(120) NOT NULL,
    policy_version      VARCHAR(40)  NOT NULL,
    trigger_type        VARCHAR(50)  NOT NULL,
    trigger_at          TIMESTAMPTZ  NOT NULL,
    expires_at          TIMESTAMPTZ  NOT NULL,
    review_due_at       TIMESTAMPTZ  NOT NULL,
    state               VARCHAR(40)  NOT NULL,
    version             BIGINT NOT NULL DEFAULT 0,
    last_reviewed_at    TIMESTAMPTZ,
    next_action_at      TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE retention_holds (
    hold_ref           VARCHAR(120) PRIMARY KEY,
    asset_ref          VARCHAR(120) NOT NULL,
    hold_state         VARCHAR(40) NOT NULL,
    effective_from     TIMESTAMPTZ NOT NULL,
    effective_until    TIMESTAMPTZ,
    review_due_at      TIMESTAMPTZ NOT NULL,
    authorized_by_ref  VARCHAR(120) NOT NULL
);
```

Đây là lược đồ **rút gọn để học**: chưa có bảng policy registry, scope hold theo field/dataset, evidence tables, tổ chức đa tenant, approvals và ràng buộc pháp lý. Trong thực tế cần thiết kế nhất quán `asset_ref`, `tenant_id` nếu đa tenant, keys, quyền, indexes, migration và dữ liệu lịch sử.

### 11.2. Query candidate không chứa payload

```sql
SELECT i.asset_ref,
       i.dataset_ref,
       i.owner_ref,
       i.policy_ref,
       i.policy_version,
       i.expires_at,
       i.review_due_at,
       i.version
FROM retention_items AS i
WHERE i.review_due_at <= :review_now_utc
  AND i.state IN ('ACTIVE', 'DUE_FOR_REVIEW')
  AND (i.next_action_at IS NULL OR i.next_action_at <= :review_now_utc)
ORDER BY i.review_due_at, i.asset_ref
LIMIT :approved_batch_size;
```

Query chỉ tìm **candidate**; không khẳng định chắc chắn được xóa. Giá trị `review_now_utc` phải lấy từ clock đáng tin trong job, giới hạn `approved_batch_size` và query scope theo tenant/owner của workload có quyền. Trong môi trường lớn cần đánh chỉ mục, phân trang/queue và concurrency theo DBMS.

### 11.3. Kiểm tra hold với đúng phạm vi

```sql
SELECT i.asset_ref,
       i.expires_at,
       CASE
           WHEN EXISTS (
               SELECT 1
               FROM retention_holds AS h
               WHERE h.asset_ref = i.asset_ref
                 AND h.hold_state = 'ACTIVE'
                 AND h.effective_from <= :review_now_utc
                 AND (
                     h.effective_until IS NULL
                     OR h.effective_until > :review_now_utc
                 )
           ) THEN 'BLOCKED_BY_HOLD'
           ELSE 'REQUIRES_FULL_POLICY_EVALUATION'
       END AS preliminary_decision
FROM retention_items AS i
WHERE i.expires_at <= :review_now_utc
  AND i.state NOT IN ('COMPLETED', 'DISPOSAL_IN_PROGRESS');
```

**Quan trọng:** đây là ví dụ hold theo exact `asset_ref`. Một hold theo khoảng ngày, tập hồ sơ hoặc field không thể thay bằng điều kiện bằng nhau này. Việc không thấy hold ở bảng này không chứng minh không còn nghĩa vụ giữ khác; quyết định cuối phải qua policy/evidence gateway.

### 11.4. Dùng transaction và version để tránh quyết định cũ

Một worker có thể lấy candidate lúc 09:00, trong khi người có quyền đặt hold lúc 09:01. Nếu worker dựa vào snapshot cũ rồi xóa lúc 09:02 sẽ vi phạm điều kiện bảo toàn.

Cần:

- Tái kiểm tra hold và rule **ngay trước hành động hủy khó đảo ngược**.
- Có đồng bộ/serialization đáng tin giữa đặt hold và commit disposition.
- Dùng optimistic version, row locking hoặc cơ chế hàng đợi/chuyển trạng thái phù hợp.
- Không coi một transaction của bảng metadata đủ bao trùm mọi object store và vendor API.
- Ghi case/version để review lại khi có xung đột.

```sql
-- Ví dụ optimistic update metadata, không phải lệnh xóa nguồn.
UPDATE retention_items
SET state = 'DISPOSAL_IN_PROGRESS',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE asset_ref = :approved_asset_ref
  AND version = :expected_version
  AND state = 'APPROVED_FOR_DISPOSAL';
```

Kiểm tra số hàng cập nhật **bằng đúng một**. Nếu bằng 0, không giả định thành công: phải refresh decision. **Việc bảo vệ race condition với hold** đòi hỏi workflow đồng bộ hoặc lock/policy decision ở cùng ranh giới nhất quán; câu `UPDATE` trên chưa đủ nếu hold có thể thay đổi độc lập.

### 11.5. Không chọn record để xóa bằng một mốc thời gian duy nhất

Anti-pattern:

```sql
-- Không chạy như retention framework cho mọi dữ liệu.
DELETE FROM learner_records
WHERE created_at < :arbitrary_cutoff;
```

Vì:

- `created_at` có thể không phải trigger.
- Mỗi field/record có purpose và retention khác nhau.
- Hold hoặc nghĩa vụ lưu có thể chặn xóa.
- Xóa nguồn không xử lý cache, search, export.
- Không có chứng cứ record nào bị tác động và chính sách nào được áp dụng.

Không dùng truy vấn trực tiếp thay policy và review; trong tác vụ được duyệt tự động, lệnh xóa có thể là bước thực thi **sau** khi đầy đủ điều kiện và có cơ chế kiểm chứng.

### 11.6. Dry-run trước khi chạy diện rộng

Một dry-run có thể trả:

```json
{
  "policyRef": "support-attachment-lifecycle",
  "candidateCount": 420,
  "blockedByHoldCount": 6,
  "needsReviewCount": 12,
  "eligibleForApprovedDisposalCount": 402,
  "dryRun": true,
  "sourceSnapshotRef": "retention-snapshot-817"
}
```

Các số chỉ minh họa, không phải kết quả quét thực. **402 candidate không đồng nghĩa 402 object đã bị xóa**. Đặc biệt cần phân biệt kế hoạch, đã gửi lệnh, xác minh ở các destination và phần tồn đọng.

## 12. Spring Boot: xây quy trình retention review có thể mở rộng

### 12.1. Nguyên tắc thiết kế

Một service retention nên phân tách:

1. **Policy resolver:** nguồn đáng tin để biết rule/version.
2. **Due candidate finder:** truy vấn metadata ít dữ liệu.
3. **Hold/purpose evaluator:** kiểm tra điều kiện và thẩm quyền.
4. **Decision recorder:** ghi quyết định có version, actor và bằng chứng.
5. **Disposition executor:** chạy từng bước xóa/transform qua connector phù hợp.
6. **Verification service:** xác minh nguồn và các bản sao cần xử lý.
7. **Audit/monitor:** phát trạng thái tối thiểu và cảnh báo overdue.

Không nhồi một cron method vừa truy vấn toàn bộ user, vừa tự đặt hold, vừa xóa storage, vừa báo completed.

### 12.2. Domain model Java tối thiểu

```java
package com.example.learning.retention;

import java.time.Instant;

public record RetentionCandidate(
        String assetRef,
        String policyRef,
        String policyVersion,
        Instant triggerAt,
        Instant expiresAt,
        long version
) {}

public enum ReviewDecision {
    NOT_DUE,
    BLOCKED_BY_HOLD,
    NEEDS_POLICY_REVIEW,
    APPROVED_FOR_DISPOSAL
}
```

Trong Java thực tế, hai public top-level types cần ở các source files riêng hoặc điều chỉnh phạm vi khai báo. Đoạn mã trình bày domain types, **không phải file Java duy nhất có thể biên dịch như đang hiển thị**.

### 12.3. Evaluator không đưa payload vào bộ nhớ

```java
package com.example.learning.retention;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RetentionDecisionService {
    private final Clock clock;
    private final RetentionPolicyGateway policies;
    private final PreservationHoldGateway holds;

    public RetentionDecisionService(
            Clock clock,
            RetentionPolicyGateway policies,
            PreservationHoldGateway holds) {
        this.clock = Objects.requireNonNull(clock);
        this.policies = Objects.requireNonNull(policies);
        this.holds = Objects.requireNonNull(holds);
    }

    public ReviewDecision evaluate(RetentionCandidate candidate) {
        Instant now = Instant.now(clock);

        if (!policies.isEffectivePolicyFor(candidate)) {
            return ReviewDecision.NEEDS_POLICY_REVIEW;
        }
        if (now.isBefore(candidate.expiresAt())) {
            return ReviewDecision.NOT_DUE;
        }
        if (holds.hasApplicableAuthorizedHold(candidate.assetRef(), now)) {
            return ReviewDecision.BLOCKED_BY_HOLD;
        }
        if (!policies.allIndependentObligationsResolved(candidate, now)) {
            return ReviewDecision.NEEDS_POLICY_REVIEW;
        }
        return ReviewDecision.APPROVED_FOR_DISPOSAL;
    }
}
```

`RetentionPolicyGateway` và `PreservationHoldGateway` là **interfaces của ứng dụng cần triển khai**, không phải class Spring có sẵn. Code cố ý chưa xóa dữ liệu; nó chỉ đánh giá metadata ban đầu. Trước khi purge phải tái xác minh atomicity/concurrency và policy thực tế, không để quyết định cũ đi qua khi một hold vừa được đặt.

### 12.4. Scheduler chọn candidate, không tự quyết định luật

```java
package com.example.learning.retention;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.List;

@Component
public final class RetentionReviewScheduler {
    private final RetentionReviewRepository repository;
    private final RetentionReviewOrchestrator orchestrator;

    public RetentionReviewScheduler(
            RetentionReviewRepository repository,
            RetentionReviewOrchestrator orchestrator) {
        this.repository = repository;
        this.orchestrator = orchestrator;
    }

    @Scheduled(cron = "0 0 3 * * *", zone = "UTC")
    public void enqueueDueItems() {
        List<String> assetRefs = repository.findDueAssetRefs(500);
        for (String assetRef : assetRefs) {
            orchestrator.enqueueIdempotently(assetRef);
        }
    }
}
```

Ví dụ cron 03:00 UTC và batch 500 là **giả định kỹ thuật minh họa**, không phải SLA hoặc lịch bắt buộc. Spring Boot thực tế cần bật scheduling, repositories, distributed coordination, health checks và kiểm soát truy cập job. Nếu chạy nhiều instance, `enqueueIdempotently` phải ngăn duplicate work; có thể dùng queue/unique constraint/lock phù hợp.

### 12.5. Tách review của người với tự động xóa

Không phải mọi record đều cần người duyệt thủ công. Có thể tự động hết hạn token tạm hoặc cache ngắn hạn theo policy đã phê duyệt. Với dữ liệu có nghĩa vụ giữ/xóa mâu thuẫn hoặc rủi ro cao, cần workflow review.

| Loại | Mô hình phù hợp |
| --- | --- |
| Cache tạm với TTL đơn giản, không có nghĩa vụ độc lập | Tự động expire + giám sát |
| OTP/session hết hiệu lực | Tự động vô hiệu hóa; log audit riêng |
| Support attachment đã hết hạn theo rule rõ | Job xóa có policy/hold gate và verification |
| Hồ sơ chứng chỉ có thay đổi nghĩa vụ | Review owner/legal theo phạm vi |
| Hold bị thay đổi | Cần action có thẩm quyền, audit và review next due |
| File đã chia sẻ cho đối tác | Kết hợp xử lý nội bộ và lifecycle của recipient |

Không cho `@Scheduled` tự xóa hồ sơ có nghĩa vụ chỉ vì record “đủ cũ”; không trì hoãn TTL của dữ liệu tạm rủi ro cao vô hạn chỉ vì mọi việc phải qua một hội đồng.

## 13. Idempotency, retries và điều phối xóa đa hệ thống

### 13.1. Vì sao cần idempotency?

Một job gửi yêu cầu xóa object, mạng timeout trước khi nhận response. Lần chạy tiếp theo không biết object đã bị xóa hay chưa. Nếu hành động được định nghĩa idempotent, retry an toàn khi trạng thái “đã không còn” cũng được xem là một kết quả cần xác minh.

Nhưng hành động **gửi thông báo thu hồi**, **xóa version** hoặc **cập nhật audit** có thể có semantics khác. Phải thiết kế idempotency key theo `decision_ref + asset_ref + destination + action + version`, tránh tạo sự kiện trùng hoặc báo cáo sai.

### 13.2. Pattern workflow kiểu saga/outbox

```mermaid
sequenceDiagram
    participant R as Retention review
    participant DB as Policy & decision DB
    participant Q as Durable work queue
    participant O as Object storage
    participant S as Search/cache
    participant V as Verifier
    R->>DB: Commit approved scoped disposal + outbox
    DB-->>Q: Publish action from outbox
    Q->>O: Delete approved object/version idempotently
    O-->>Q: Result / already absent / retryable failure
    Q->>S: Purge preview/index/cache
    S-->>Q: Result / pending
    Q->>V: Request verification
    V->>O: Check effective object state
    V->>S: Check copies/index state
    V-->>DB: Evidence + PARTIAL or COMPLETED
```

Một transaction SQL không tự tạo transaction atomic xuyên S3/Blob, search, vendor và CDN. Dùng **bước nhỏ có trạng thái, retry an toàn, audit và reconciliation**, không ẩn lỗi bằng một cờ success duy nhất.

### 13.3. Tombstone/negative cache chống tái sinh

Nếu record nguồn đã bị xóa nhưng event cũ đến muộn hoặc backup cũ được restore, downstream có thể tạo lại dữ liệu. Tùy thiết kế, cần một **deletion tombstone/reference** hoặc một cơ chế reconciliation không chứa lại raw data để:

- Ngăn ingestion cũ tái tạo record.
- Xác nhận các consumer đã áp dụng deletion.
- So sánh snapshot/restore với deletion events xảy ra sau snapshot.

Tombstone bản thân có thể chứa định danh liên kết và cần retention/purpose/quyền riêng. Không coi tombstone là cớ giữ mọi user ID vô thời hạn.

### 13.4. Tránh retry vô hạn

Định nghĩa:

- Giới hạn retry/backoff theo loại lỗi.
- Error category: transient, permanent, permission, policy conflict.
- Đích/tác nhân chịu trách nhiệm nếu nhiều lần lỗi.
- Deadline/cảnh báo overdue.
- Dead-letter/review queue bảo vệ metadata.
- Quy trình khôi phục mà không phải tải lại raw dữ liệu về vùng rộng.

Một record nằm ở `DISPOSAL_IN_PROGRESS` nhiều tháng là **overdue chưa hoàn tất**, không phải đã xóa.

## 14. Xóa, soft-delete, de-identification và crypto-erase

### 14.1. Phân biệt kết quả kỹ thuật

| Cách xử lý | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Hide from UI** | Không còn hiển thị trên màn hình | Dữ liệu vẫn ở API/DB/cache nếu không chặn |
| **Revoke access/link** | Chặn một đường xem/tải | Không xóa file hoặc bản đã tải |
| **Soft-delete** | Đặt cờ trạng thái, ứng dụng bỏ qua | Nội dung vẫn tồn tại; cần retention cho soft-deleted data |
| **Hard-delete** | Xóa record/object ở storage scope xác định | Replicas/backups/versions và bên thứ ba có thể còn |
| **Field redaction** | Bỏ phần nhạy cảm khỏi artifact | Phải kiểm tra layer, metadata, hidden contents |
| **Anonymization/de-identification** | Biến đổi nhằm giảm/tước khả năng nhận diện | Cần đánh giá re-identification và dữ liệu liên kết |
| **Pseudonymization** | Thay danh tính bằng reference/token | Thường vẫn có thể liên kết, không tự là anonymous |
| **Aggregation** | Giữ chỉ số nhóm thay dữ liệu cá nhân | Nhóm nhỏ/difference queries có thể tiết lộ |
| **Crypto-erase** | Mất khả năng giải mã qua quản lý khóa trong phạm vi điều kiện phù hợp | Cần kiểm chứng độc lập khóa, bản plaintext, copies và kỹ thuật |
| **Archive** | Di chuyển sang lưu riêng | Không phải xóa; cần purpose, quyền và hạn rõ |

**Không đánh dấu “deleted” chỉ vì chuyển sang archive, đánh cờ hidden hoặc bỏ khỏi bảng hiển thị**. Cần quyết định rõ trạng thái thực tế nào đáp ứng retention disposition.

### 14.2. Crypto-erase không phải phím xóa vạn năng

Nếu dữ liệu được mã hóa với khóa dùng chung cho nhiều record, hủy khóa có thể phá dữ liệu vẫn phải giữ. Nếu có bản plaintext trong cache, export hoặc bên nhận, hủy một khóa không xử lý các bản đó. Cần thiết kế khóa và phạm vi từ đầu, chứng minh điều kiện kỹ thuật và nghĩa vụ áp dụng trước khi dùng crypto-erase như phương pháp disposition.

### 14.3. De-identification không được khẳng định chỉ bằng hash

Hash email không có salt/pepper hoặc pseudonymous ID ổn định có thể vẫn bị dò/liên kết. Nếu một bản dữ liệu sau chuyển đổi vẫn có khả năng nhận diện, nó tiếp tục cần governance, hạn quyền và retention thích hợp. Không coi “không còn tên” là đủ bằng chứng anonymization.

### 14.4. Retention ngắn có thể làm tăng rủi ro integrity nếu thiết kế sai

Xóa `grading_rule_version` trong khi điểm vẫn được dùng để cấp chứng chỉ có thể làm mất khả năng giải trình tính đúng. Retention alignment không phải **xóa càng nhanh mọi thứ càng tốt**, mà là giữ **đúng phần cần cho purpose/nghĩa vụ**, với bằng chứng và mức bảo vệ phù hợp.

## 15. Backup, immutable storage và restore

### 15.1. Không nói “xóa khỏi mọi nơi” nếu backup còn

Backup thường có các tính chất:

- Snapshot nguyên khối khó hoặc không hỗ trợ xóa từng record.
- Bản sao ở nhiều vùng/tầng storage.
- WORM/immutable retention được cấu hình theo quy tắc riêng.
- Lịch full/incremental không trùng retention của ứng dụng.
- Thao tác restore có thể đưa dữ liệu đã xóa trở lại.

Phải định nghĩa rõ **chiến lược quản lý backup trong lifecycle**, điều kiện không thể xóa riêng, thời gian hết hạn backup, quyền đọc và kiểm soát restore. Không hứa xóa tức thời từng record khỏi một snapshot bất biến nếu nền tảng không hỗ trợ.

### 15.2. Kế hoạch thực tế

1. Phân loại backup theo loại nguồn, region, encryption, owner và hạn.
2. Đặt retention phù hợp cho từng lớp backup, kiểm soát thay đổi.
3. Hạn chế quyền restore và truy cập raw backup.
4. Lưu deletion/label/access changes cần reconcile sau snapshot.
5. Khi restore, đưa dữ liệu vào **vùng cách ly** hoặc pipeline kiểm chứng trước khi re-expose.
6. Áp lại tombstone/deletion events và policy mới hơn snapshot.
7. Kiểm tra dữ liệu quá hạn và quyền cũ không tự tái phát hành.
8. Xác nhận bản backup hết hạn được xử lý theo khả năng hạ tầng và nghĩa vụ.

### 15.3. Snapshot cũ không đương nhiên là source of truth hiện tại

Giả sử dữ liệu learner đã được xóa tháng 10 theo quy trình, nhưng snapshot tháng 9 được restore tháng 11. Không coi việc “record xuất hiện lại” là khôi phục thành công. Cần đối soát:

- Deletion requests và retention disposals sau snapshot.
- Revoked permissions, labels, approvals, signed links.
- Event correction và state changes mới hơn.
- Schema migration và chính sách hiệu lực.

Chỉ sau khi đạt kiểm soát mới được mở phục vụ, không tự đưa snapshot ra production vì backup được gắn nhãn “an toàn”.

### 15.4. Kiểm chứng backup mà không làm lộ dữ liệu

Không cần phục hồi mọi backup vào môi trường dev rộng để “xem có còn record không”. Có thể dùng manifest và kiểm tra metadata trước; nếu cần khôi phục kiểm tra kỹ thuật, dùng vùng bảo vệ, tối thiểu quyền/field và dữ liệu giả lập khi khả thi.

## 16. Bản sao tại bên thứ ba và hợp đồng chia sẻ

### 16.1. Quyền kiểm soát không dừng ở hệ thống của mình

Một tập CSV đã gửi cho nhà kiểm định có thể tồn tại ở:

- Cổng chia sẻ do công ty quản lý.
- Thiết bị người nhận sau tải.
- SaaS collaboration.
- Email attachment.
- Backup và archive của bên nhận.
- Quy trình kiểm toán hoặc hồ sơ của đối tác.

Không thể tự xác nhận việc xóa một bản ngoài hệ thống chỉ vì đã thu hồi signed URL nội bộ.

### 16.2. Lập quy tắc chia sẻ từ đầu

Với mỗi dữ liệu chia sẻ, cần:

| Trường | Câu hỏi |
| --- | --- |
| `recipient_ref` | Ai nhận, đã xác minh danh tính/quyền chưa? |
| `purpose_ref` | Dùng vào việc gì, có được phép sử dụng thứ cấp không? |
| `shared_fields` | Chỉ những field cần cho người nhận? |
| `classification` | Nhãn của bản được chia sẻ đã review chưa? |
| `link_expires_at` | Link hết hạn lúc nào, có cơ chế revoke không? |
| `artifact_retention` | File bên phát và bên nhận dự kiến giữ thế nào? |
| `recipient_obligations` | Hợp đồng/chính sách yêu cầu xử lý gì khi hết purpose? |
| `deletion_request_process` | Cách gửi và xác minh yêu cầu nếu cần |
| `evidence_ref` | Bằng chứng hợp lý và giới hạn xác minh |

### 16.3. Không nhầm evidence và bảo đảm tuyệt đối

Một email của đối tác xác nhận đã xóa có thể là **một bằng chứng của quy trình**; không phải bằng chứng kỹ thuật tuyệt đối mọi backup hoặc bản đã chia sẻ tiếp đều biến mất. Nên ghi cụ thể yêu cầu, phản hồi, phạm vi và điều kiện của nghĩa vụ.

### 16.4. Trường hợp bên nhận có nghĩa vụ giữ riêng

Một đối tác có thể có nghĩa vụ riêng khác với bên gửi. Review cần xem hợp đồng, phạm vi dữ liệu, cách giảm bản sao và người có thẩm quyền; không tự đưa ra mệnh lệnh xóa trái nghĩa vụ hoặc giả định hai bên dùng một TTL giống nhau.

## 17. Review hết hạn trên log, telemetry và security audit

### 17.1. Phân biệt raw telemetry với audit cần thiết

| Tín hiệu | Mục đích | Review hết hạn nên xét |
| --- | --- | --- |
| HTTP request log | Debug và vận hành | Có chứa URL, query, request body hay token thừa không; có cần raw lâu không? |
| Metrics | SLO, availability | Có thể roll-up độ phân giải cao theo thời kỳ không? |
| Trace | Điều tra performance | TTL và span attributes có PII/secret không? |
| Product analytics | Đo hành vi tính năng | Mục đích còn hiệu lực? Có cần record theo cá nhân? |
| Session replay | Chẩn đoán tương tác | Có thật sự cần, trang nào, retention và masking? |
| Security audit | Phát hiện, trách nhiệm giải trình | Có nghĩa vụ giữ/hold riêng, integrity và quyền hạn chế? |
| Crash dump | Phân tích sự cố | Có local vars/heap chứa thông tin nhạy cảm không? |

Không áp `DROP ALL LOGS` cho sự kiện an ninh quan trọng khi cần bảo toàn bằng chứng; không dùng nhu cầu security audit làm lý do để giữ vô hạn raw HTTP body của mọi request.

### 17.2. Hạn lưu của raw và aggregate

Một dashboard dài hạn có thể cần histogram/aggregate theo ngày thay raw trace từng request. Sau mốc nhất định, có thể:

- Dừng lưu high-resolution series đã hết purpose.
- Giữ aggregate được phép theo độ hạt phù hợp.
- Kiểm tra nhóm nhỏ và khả năng liên kết.
- Xóa raw log/trace ở những backend và bản sao tương ứng.

Việc tổng hợp không nhất thiết làm dữ liệu hoàn toàn vô danh; đánh giá output và quyền.

### 17.3. Job retention không được tự ghi dữ liệu phải xóa vào log

Anti-pattern:

```java
// Không làm: sao chép payload thô vào nơi giữ dữ liệu lâu hơn.
log.info("Deleting learner profile: {}", learnerEntity);
```

Ví dụ an toàn hơn:

```java
log.info(
    "event=retention_disposition assetRef={} policyRef={} outcome={}",
    approvedOpaqueAssetRef,
    effectivePolicyRef,
    "VERIFICATION_PENDING"
);
```

Ngay cả tham chiếu opaque vẫn có thể liên kết tới cá nhân khi có mapping; log cần quyền, hạn lưu và bảo vệ integrity. Không ghi password, reset token, URL ký hay raw hồ sơ trong ticket/xác nhận xóa.

## 18. Public exposure, file xuất và vòng đời quyền xem

### 18.1. Publication review phải gắn với expiry

Một nội dung công khai như catalog khóa học có thể có:

- `publication_valid_until`: kết thúc cửa sổ hiển thị.
- `artifact_retention_until`: thời điểm xử lý file ở origin.
- `cdn_cache_ttl`: lịch cache.
- `search_index_policy`: quy trình cập nhật/gỡ trang.
- `source_retention`: độc lập với bản công khai.

Đến hạn ngừng công bố cần xử lý **origin, CDN, search, preview, link** và bản version cũ; không chỉ sửa cờ `published=false` trong CMS.

### 18.2. Signed URL hết hạn không xóa đối tượng

Một file chứng chỉ có link tải ngắn hạn. Khi link hết hạn:

- Link có thể không dùng được nữa theo semantics provider.
- File có thể còn ở bucket.
- Bản đã tải nằm ngoài kiểm soát của hệ thống phát link.
- Một URL khác hoặc quyền origin sai có thể vẫn mở file.

Review phải xác định rõ nhiệm vụ là **vô hiệu hóa quyền**, **xóa bản export**, **xử lý nguồn chứng chỉ**, hay cả ba. Chúng là các công việc khác nhau.

### 18.3. Preview và index tồn tại ngoài file gốc

Một PDF đã xóa ở origin nhưng thumbnail, text extract hoặc search snippet vẫn còn có thể tiếp tục lộ nội dung. Cần test từng kênh theo tài sản/phiên bản và quản lý thời gian refresh của hệ thống. `robots.txt`/`noindex` không là cơ chế authorization hoặc công cụ xóa tức thời.

### 18.4. Review tài sản public đã đổi chủ

Khi owner chuyển đội hoặc không còn phụ trách, một public artifact có thể không có người duyệt gia hạn/cập nhật. Retention registry cần có quy trình **reassign owner và escalate overdue**, không tự cấp trạng thái `PUBLIC_FOREVER` cho nội dung không ai kiểm soát.

## 19. Data test, clones, notebook và môi trường phi production

### 19.1. Dữ liệu test thường có vòng đời bị bỏ quên

Một bản sao production dùng để tái hiện lỗi có thể tiếp tục nằm ở:

- Dev database, local machine và workspace notebook.
- Bucket staging và CI artifacts.
- Snapshot của môi trường test.
- Log pipeline kiểm thử hoặc báo cáo lỗi.
- Image/container volume và file dump.

Nhãn `test` không làm dữ liệu cá nhân bớt nhạy cảm. Nếu chỉ cần thử tính năng retention, có thể dùng **synthetic fixtures** với ngày hết hạn và hold giả lập.

### 19.2. Quy trình tạo dữ liệu thử có thời hạn

1. Xác định có thật sự cần dữ liệu thực không; ưu tiên synthetic.
2. Nếu phải dùng production, phê duyệt purpose, trường và môi trường.
3. Làm giảm dữ liệu phù hợp trước khi tạo bản copy.
4. Gắn owner, `created_at`, `expires_at` và thông tin nguồn.
5. Hạn quyền, egress, logs và bản sao.
6. Tự động nhắc và xử lý hết hạn theo workflow.
7. Kiểm chứng không còn volume, snapshot, CI artifact và file tải sau xử lý.

### 19.3. Một case test không cần cả cơ sở dữ liệu

Để test hold/review chỉ cần các tình huống:

- Một record có trigger chưa đến hạn.
- Một record đến hạn không có hold.
- Một record đến hạn có hold hiệu lực.
- Một hold vừa hết và cần re-evaluate.
- Một record có policy/owner chưa xác định.
- Một object xóa thành công nhưng cache purge lỗi.
- Một event cũ có thể replay record đã xóa.

Có thể dựng chúng bằng ID giả lập và payload không mang dữ liệu thật.

## 20. AI, RAG và dữ liệu dẫn xuất từ tài liệu

### 20.1. Bản sao mới có thể bị bỏ quên

Một nền tảng học tập đưa ticket hỗ trợ và nội dung bài giảng vào search/RAG để tăng khả năng hỗ trợ. Những nơi cần retention review có thể gồm:

- Source document và bản trích xuất text.
- Chunks được tạo từ tài liệu.
- Embeddings hoặc vector index.
- Prompt/response logs và traces.
- Search cache, retrieval results, eval datasets.
- Bản copy tại nhà cung cấp dịch vụ được phê duyệt.

Embedding không tự động vô danh. Nó có thể liên kết đến tài liệu gốc, chứa dấu vết thông tin hoặc hỗ trợ suy luận tùy thiết kế. Khi source hết purpose hoặc bị xóa theo quyền hợp lệ, cần đánh giá những bản dẫn xuất liên quan.

### 20.2. Review không mặc định “xóa cả model”

Với mô hình đã được huấn luyện từ dữ liệu nào đó, khả năng xử lý dữ liệu nguồn và ảnh hưởng model phụ thuộc kiến trúc, cách training, retention của dataset và yêu cầu áp dụng. Không tự khẳng định việc xóa document là đủ để xóa mọi ảnh hưởng trong model, cũng không mặc định mọi xóa source buộc xóa toàn mô hình. Cần **data lineage, phân loại dữ liệu, đánh giá nguy cơ và quyết định có thẩm quyền**.

### 20.3. Loại bản sao không cần ngay từ đầu

Nếu trợ lý chỉ cần câu hỏi FAQ tổng quát, không cần đưa raw ticket có email/điểm cá nhân vào RAG. **Minimization khi thu và xử lý** giảm gánh nặng review hết hạn sau này. Nếu vẫn cần dữ liệu theo case, giới hạn index/tenant/actor và TTL rõ.

## 21. Monitoring, overdue và bằng chứng review

### 21.1. Một bảng điều khiển retention có thể hiển thị gì?

| Chỉ số | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| `items_due_count` | Số item đến review theo rule/scope | Không tính thành “đã xóa” |
| `items_overdue_count` | Số item quá mốc hành động | Mốc phải phù hợp với điều kiện/hold |
| `oldest_overdue_age` | Tuổi của backlog tồn đọng lâu nhất | Không lấy ngày tạo thay ngày due |
| `items_blocked_by_hold` | Số item có hold có căn cứ | Không đánh đồng với job lỗi |
| `holds_past_review_due` | Hold cần rà soát lại | Không tự xóa hold chỉ vì due |
| `unknown_policy_items` | Data không map được retention policy | Phải review, không tự chọn TTL |
| `disposal_in_progress_age` | Job xóa kéo dài bao lâu | Tránh `IN_PROGRESS` vô thời hạn |
| `partial_disposal_count` | Số item xóa một phần/bản sao còn | Không báo completed |
| `verified_disposal_count` | Số item có bằng chứng xử lý đạt phạm vi | Phải định nghĩa verification criteria |
| `stale_export_count` | Artifact export còn sau purpose/expiry | Link expired chưa chứng minh file deleted |
| `replica_index_lag` | Trễ xử lý deletion tới nơi nhận | Tùy hệ thống có thể không đo trực tiếp |
| `backup_restore_reconciliation_failures` | Restore tạo sai dữ liệu/quyền | Cần thử trong môi trường có phép |
| `vendor_ack_pending_count` | Bên nhận chưa phản hồi theo quy trình | Bằng chứng có giới hạn kiểm chứng |
| `policy_change_unreviewed_count` | Tài sản chưa đối chiếu rule mới | Không âm thầm migrate mọi expiry |

Chỉ số có thể đo theo **category, dataset, owner, severity và môi trường**; không đưa email/hồ sơ học viên vào dashboard quản trị chung. Một `asset_ref` liên kết được với người vẫn là metadata cần phân quyền.

### 21.2. SLO của review hết hạn

Một SLO có thể định nghĩa:

> “Các candidate được đánh giá và chuyển sang trạng thái quyết định phù hợp trong cửa sổ xử lý do owner phê duyệt; trường hợp xóa phải có xác minh các destination thuộc phạm vi kiểm soát, trường hợp bị hold phải có mốc xem lại; item quá hạn phải có chủ sở hữu và cảnh báo.”

Không thể đưa một số giờ/ngày chung như quy định bắt buộc cho tất cả dataset. **SLO vận hành** phải phù hợp nghĩa vụ, khả năng hệ thống và mức rủi ro, và không được dùng để nới lỏng deadline bắt buộc.

### 21.3. Tách backlog theo nguyên nhân

```text
overdue:
  23 = WAITING_FOR_OWNER_REVIEW
  12 = DISPOSAL_JOB_RETRYING
   7 = SEARCH_INDEX_PURGE_PENDING
   4 = VENDOR_CONFIRMATION_PENDING
   2 = POLICY_CONFLICT_REQUIRES_DECISION

on_hold:
   6 = AUTHORIZED_HOLD_NOT_YET_REVIEW_DUE
   1 = HOLD_REVIEW_OVERDUE
```

Con số giả lập. **Không gộp tất cả thành “29 lỗi”** hoặc dùng hold làm cách ẩn backlog cần xử lý. Các item đang hold có thể vẫn cần kiểm tra scope, quyền và ngày review.

### 21.4. Khi nào cần cảnh báo ngay?

- Phát hiện credential hay secret vẫn còn trong public logs/export đã hết hạn.
- Object lộ công khai ngoài purpose hoặc link không revoke được theo yêu cầu.
- Backup restore tái tạo dữ liệu từng bị xóa hợp lệ.
- Tác vụ purge chạm nhầm dataset hoặc vượt scope.
- Policy metadata bị thay đổi trái thẩm quyền.
- Hold quan trọng biến mất hoặc bị bỏ qua khi job xóa.
- Vendor được phép lưu dữ liệu nhưng mất kiểm soát bản sao ngoài thỏa thuận.

Đây có thể là **incident/security/privacy response** chứ không chỉ item backlog định kỳ.

## 22. Review evidence: chứng minh hành động, không ghi lại payload

### 22.1. Bằng chứng cần ở mức nào?

Một review có thể cần:

- ID review, policy/version, asset reference và category.
- Mốc trigger, expiry, ngày review.
- Decision, lý do và người phê duyệt/authority reference.
- Hold hoặc exception liên quan.
- Các destination trong scope.
- Action ID, attempt, outcome, timestamp.
- Trạng thái xác minh source, cache, index, export, partner.
- Kết quả chưa xác minh và hành động follow-up.

Không cần copy nguyên bài nộp, ảnh giấy tờ, email hoặc token vào log/evidence chỉ để chứng minh đã xử lý retention.

### 22.2. JSON audit event minh họa

```json
{
  "eventType": "retention_review_closed",
  "reviewRef": "RETREV-2026-019",
  "assetRef": "support-attachment-817",
  "policyRef": "support-attachment-lifecycle",
  "policyVersion": "v3",
  "decision": "DISPOSE",
  "dispositionRef": "RETDISP-019",
  "destinationsVerified": [
    "primary_object_store",
    "preview_index",
    "application_cache"
  ],
  "remainingDependencyStatus": "BACKUP_LIFECYCLE_APPLIES",
  "outcome": "CLOSED_WITH_SCOPED_EVIDENCE",
  "reviewedAt": "2026-11-30T07:00:00Z"
}
```

Đây là ví dụ **về bằng chứng trong phạm vi**: trạng thái `BACKUP_LIFECYCLE_APPLIES` cần được diễn giải theo chính sách backup, không có nghĩa đã xóa bit trên mọi snapshot. Đừng đánh dấu `ALL_COPIES_ERASED` nếu còn bản sao chưa thể xác minh.

### 22.3. Integrity của bằng chứng

Bằng chứng review cần:

- Chống sửa/xóa trái phép theo mức rủi ro.
- Version hóa các quyết định khi thay đổi.
- Thông tin actor, action, time và source đáng tin.
- Phân biệt evidence thuộc hồ sơ đang được bảo toàn với log vận hành thường.
- Kiểm soát truy cập, export và retention riêng.

Không đặt retention của audit bằng “vĩnh viễn” theo mặc định. Audit chính nó là dataset có purpose và kỳ review.

### 22.4. Evidence của việc xóa không được tái tạo dữ liệu đã xóa

Một chứng thư xóa chứa toàn email, nội dung hồ sơ và tệp đính kèm sẽ **tái nhân bản dữ liệu nhạy cảm** mà chính quy trình đang cố giảm. Ưu tiên opaque references, counts, hashed manifests khi thích hợp với ngữ cảnh và bằng chứng từ hệ thống, không lưu raw payload.

Hash hoặc reference có thể vẫn liên kết cá nhân; phải đánh giá và giữ theo purpose/permission riêng.

## 23. Kiểm thử retention review: không làm giả thành công

### 23.1. Ma trận test

| Case | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Chưa đến expiry | `now < expires_at` | `NOT_DUE`, không purge |
| Đến đúng expiry | `now = expires_at` | Được đưa vào review/evaluation theo policy |
| Trigger chưa được xác minh | `closed_at=NULL` | `REVIEW_REQUIRED`, không đoán ngày |
| Hold hợp lệ đang hiệu lực | Asset nằm trong hold scope | Không xóa phạm vi hold |
| Hold đã release hợp lệ | Policy expiry đã qua | Đánh giá lại disposition, không gia hạn vô hạn |
| Hold đang đến kỳ review | `hold.review_due_at <= now` | Alert/owner review, không tự xóa hold |
| Policy owner không rõ | Missing owner/policy version | Không tự chọn retention default rồi purge |
| Policy vừa thay version | Candidate tính theo version cũ | Re-evaluate applicability và hiệu lực |
| Ticket mở lại hợp lệ | Trigger/state thay đổi | Tính lại theo policy được duyệt, ghi audit |
| Job purge chạy lại | Duplicate work item | Idempotency, không ghi completed trùng |
| Xóa object thành công, index purge lỗi | Multi-destination | `PARTIAL/RETRY`, không `COMPLETED` |
| Replication lag | Source đã xóa, replica còn | Verification pending theo kiến trúc |
| Object version cũ còn | Bucket versioning | Review/lifecycle versions, không chỉ current object |
| Signed link hết hạn | Object vẫn tồn tại | Link expired ≠ deleted |
| Account access bị thu hồi | Cache còn bản cũ | Purge và xác minh không phục vụ lại |
| Event cũ replay | Đã có deletion tombstone | Không tái tạo data trái policy |
| Restore snapshot cũ | Có deletion sau snapshot | Reconcile trước khi mở quyền |
| Vendor chưa ack | Internal deletion xong | Follow-up/partial evidence theo nghĩa vụ |
| Record chỉ cần giữ audit | Raw support payload expired | Giữ audit tối thiểu, xóa payload thừa |
| Dataset test là bản production copy | Mục đích test đã kết thúc | Dọn dev/test, CI artifacts, snapshots |
| Không có eligible items | Empty batch | Không tự gán “mọi dữ liệu đã xử lý” |
| Actor thiếu quyền gia hạn | Request `extend_until` | Deny và audit phù hợp |
| Two workers xử lý một item | Concurrent processing | Lock/version/idempotent decision |
| Bulk job sai tenant | Candidate ngoài scope | Không xử lý; kiểm tra authorization |

### 23.2. Sử dụng đồng hồ giả lập trong test

Để test boundary:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-30T00:00:00Z"),
    ZoneOffset.UTC
);

// Inject fixedClock vào RetentionDecisionService khi test.
// Kiểm tra các thời điểm trước, bằng và sau expires_at.
```

Đây là fragment minh họa. Trong ứng dụng thật, phần tính expiration theo calendar date/timezone cần được test riêng, đặc biệt qua cuối tháng, năm nhuận và quy tắc địa phương.

### 23.3. Negative test chống xóa sai

```text
given:
  assetRef = "attachment-test-001"
  expiresAt = yesterday
  applicableHold = ACTIVE

when:
  retentionReviewJob evaluates assetRef

then:
  decision = BLOCKED_BY_HOLD
  no objectDelete request is issued
  nextHoldReview is recorded
  audit contains no raw attachment body
```

### 23.4. Positive test đạt mục tiêu xóa

```text
given:
  assetRef = "attachment-test-002"
  expiresAt = yesterday
  applicableHold = NONE
  policy = valid
  approvedCopies = [source, preview, cache]

when:
  scopedDisposition is executed idempotently

then:
  source = absent according to storage semantics
  preview = removed from approved search scope
  cache = no longer serves the object
  reviewDecision = closed with evidence
  future replay cannot recreate the asset
```

Đối với object storage có versioning, “absent” cần được định nghĩa theo công cụ (current version bị xóa chưa đủ nếu versions cũ vẫn có thể đọc). Dùng **synthetic canaries** trong test, không upload hồ sơ thật để kiểm tra xóa.

### 23.5. Integration tests thay vì chỉ unit test

Unit test evaluator chưa chứng minh:

- Bucket có xóa version cũ.
- CDN đã purge đúng object.
- Search index đã xóa text/snippet.
- Queue/DLQ không còn payload có thể re-ingest.
- Service account có đủ nhưng **không quá nhiều** quyền.
- Backup restore không khôi phục record đã xóa.
- Vendor áp dụng điều kiện lưu/xóa phù hợp.

Chỉ kết luận đã có kiểm soát ở những đường đã được kiểm tra; ghi rủi ro/phụ thuộc còn lại.

## 24. Case study: ticket hỗ trợ hết hạn và dữ liệu dẫn xuất

### 24.1. Bối cảnh

Hệ thống học tập có ticket `T-817` do học viên báo lỗi nộp bài. Ticket gồm:

- `ticket_ref`, `learner_ref`, `created_at`, `closed_at`, `resolution_code`.
- Nội dung hội thoại có thể chứa email hoặc thông tin cá nhân.
- File PDF đính kèm là ảnh chụp giao diện có điểm học viên.
- Preview thumbnail phục vụ giao diện hỗ trợ.
- Search index chứa text trích xuất.
- Debug export từ log/trace theo request ID.
- Một bản sao dùng trong môi trường test để tái hiện lỗi.

Nhóm hỗ trợ kết thúc xử lý ticket. Chính sách phân loại xác định phần payload/attachment cần review và có thời gian lưu riêng; audit tối thiểu về việc xử lý ticket có thể chịu policy khác.

### 24.2. Data inventory

| Asset | Purpose | Label minh họa | Review điều gì? |
| --- | --- | --- | --- |
| Ticket metadata | Hỗ trợ và trách nhiệm xử lý | INTERNAL/CONFIDENTIAL tùy fields | Các trường nào cần giữ sau đóng? |
| Conversation body | Điều tra lỗi/giải quyết khiếu nại | CONFIDENTIAL | Có còn purpose, có thể redact phần không cần? |
| Attachment PDF | Phân tích lỗi nộp bài | CONFIDENTIAL | Đến hạn xóa object và versions? |
| Preview image | Hiển thị ticket | Theo nội dung source | Có được purge đồng thời không? |
| Search index | Tìm ticket khi còn phục vụ | Theo source/ACL | Còn text/snippet đã hết purpose không? |
| Trace/debug export | Debug một sự cố | Có thể chứa PII | Có hạn riêng và copies nào? |
| Test clone | Tái hiện lỗi đã xử lý | Không hạ nhãn chỉ vì test | Có thể thay bằng synthetic và dọn copy? |
| Security audit | Ai truy cập/sửa ticket | Theo nghĩa vụ audit | Có thể giữ reference, không raw nội dung? |

### 24.3. Quá trình review

**Ngày giả lập:** ticket đã đóng, retention engine phát hiện phần attachment đến hạn theo rule `support-attachment-lifecycle-v3`. Owner xác minh purpose debug đã kết thúc. Không có hold áp dụng cho attachment; một audit event xử lý ticket vẫn có căn cứ giữ riêng.

Quyết định:

1. Giữ metadata/audit tối thiểu theo policy tương ứng.
2. Xóa attachment PDF tại object store, xét versions.
3. Purge preview và text index.
4. Xóa debug export/raw trace nếu đã hết hạn của stream tương ứng.
5. Dọn test clone và file temp không còn dùng.
6. Xác minh đường API hỗ trợ không còn trả nội dung gốc.
7. Ghi kết quả theo từng destination và điều kiện backup.

Không xóa `learner_ref` ở mọi bảng chỉ vì một attachment hết hạn; không giữ attachment chỉ vì “audit cần bằng chứng” khi audit có thể được bảo toàn bằng metadata đủ mục đích.

### 24.4. Sơ đồ quyết định

```mermaid
flowchart LR
    A["Ticket T-817 CLOSED"] --> B["Retention review: attachment due"]
    B --> C{"Hold applicable?"}
    C -->|"Có"| H["Preserve scoped portion + review hold"]
    C -->|"Không"| D["Approved disposal plan"]
    D --> O["Object + versions"]
    D --> P["Preview / search index"]
    D --> T["Test clone / debug export"]
    O --> V["Verification"]
    P --> V
    T --> V
    V --> E["Scoped evidence + audit"]
```

### 24.5. Sự cố trong lúc thực thi

Object store đã trả thành công nhưng index purge bị timeout. Worker:

- Không đánh dấu ticket `COMPLETED`.
- Đặt trạng thái `PARTIAL_VERIFICATION_PENDING`.
- Retry riêng destination search theo idempotency key.
- Kiểm tra endpoint search sau xử lý.
- Nếu không thể xử lý trước deadline, cảnh báo owner và ghi rủi ro.

Nếu một event từ queue cũ sau đó tái tạo preview, hệ thống phải có cơ chế nhận biết source không còn được phép publish, rồi loại hoặc quarantine metadata an toàn thay vì tạo lại nội dung.

### 24.6. Báo cáo đóng

```json
{
  "reviewRef": "RETREV-2026-019",
  "assetRef": "support-attachment-817",
  "policyVersion": "support-attachment-lifecycle-v3",
  "decision": "DISPOSE",
  "verifiedOutcomes": [
    {"destination": "object_store", "outcome": "VERIFIED_IN_SCOPE"},
    {"destination": "preview_index", "outcome": "VERIFIED_IN_SCOPE"},
    {"destination": "test_clone", "outcome": "VERIFIED_IN_SCOPE"}
  ],
  "backupHandling": "MANAGED_BY_APPROVED_BACKUP_LIFECYCLE",
  "retainedAuditRef": "protected-support-audit-817",
  "status": "CLOSED_WITH_SCOPED_EVIDENCE"
}
```

Đây là JSON giả lập. Không tuyên bố xóa hoàn toàn bản tải của bên ngoài nếu không xác định được; bằng chứng đóng cần diễn giải rõ những gì tổ chức đã xác minh.

## 25. Case study: quyền tải chứng chỉ hết hạn khác hồ sơ chứng chỉ hết hạn

### 25.1. Ba loại đối tượng

Một học viên được cấp chứng chỉ `CERT-101`. Hệ thống:

- Lưu metadata cấp chứng chỉ trong kho nghiệp vụ.
- Cho học viên tải bản PDF qua link có hạn.
- Cung cấp trang verify cho đơn vị tuyển dụng theo scope đã phê duyệt.

Khi link hết hạn:

| Đối tượng | Quyết định |
| --- | --- |
| Signed link | Vô hiệu hóa theo hạn |
| PDF tại origin | Vẫn chịu retention rule của artifact; không tự xóa chỉ vì link hết hạn |
| Metadata chứng chỉ | Chịu nghĩa vụ nghiệp vụ riêng |
| Public verification view | Có thể hết hạn/sửa nội dung, cần review quyền và dữ liệu tối thiểu |
| Logs tải file | TTL riêng, không ghi token link |

### 25.2. Lỗi thiết kế

1. Lưu `link_expires_at` làm `record_expires_at` cho chứng chỉ → có thể xóa hồ sơ quá sớm.
2. Để `link_expires_at` vô hạn vì chứng chỉ vẫn có hiệu lực → bearer link tồn tại ngoài nhu cầu.
3. Ẩn nút tải nhưng signed URL vẫn hoạt động → quyền chưa được revoke.
4. Xóa PDF nhưng CDN còn bản cũ → chưa kiểm chứng thực tế.
5. Log toàn URL ký → tạo bản sao credential trong hệ thống quan sát.

### 25.3. Bài học

**Expiration review theo object và action.** Không dùng một mốc cho chứng chỉ, link tải, phiên bản public verify, bản export và audit. Mỗi đối tượng có purpose, ràng buộc và thời điểm kết thúc khác nhau.

## 26. Xử lý các tình huống xung đột và sự cố

### 26.1. Tình huống A — retention policy thiếu owner

Một dataset mới được tạo trong warehouse, chứa ID học viên và email nhưng không có `policy_ref` hoặc owner. Job retention không nên tự gán một TTL tùy ý rồi xóa; cũng không nên tiếp tục giữ vô hạn không ai chịu trách nhiệm.

Xử lý: hạn chế sử dụng/chia sẻ nếu cần, tìm owner và purpose qua inventory/lineage, tạo case `REQUIRES_POLICY_DECISION`, đặt deadline review và giảm phạm vi dữ liệu sớm khi được phép.

### 26.2. Tình huống B — hold được tạo giữa kiểm tra và purge

Worker đã đọc `expires_at` và thấy không có hold. Một người có quyền đặt hold cho tài sản liên quan trước bước xóa.

Xử lý: policy/hold state phải được kiểm tra ở **ranh giới commit** của hành động khó đảo ngược, có lock/version/coordination để tránh race. Nếu xóa đã xảy ra trước khi hold có hiệu lực thì cần đánh giá theo timeline và quy trình, không suy đoán lỗi chỉ từ hai timestamps chưa xác minh.

### 26.3. Tình huống C — job báo xóa thành công nhưng CDN vẫn phục vụ file

Xóa object không đủ nếu CDN cache còn. Xử lý: restrict origin, purge theo provider, kiểm tra các URL/kênh có quyền, cập nhật trạng thái `PARTIAL` cho đến khi điều kiện hoàn thành đã xác minh. Nếu bản đã tải nằm ngoài kiểm soát, ghi giới hạn và trách nhiệm liên hệ bên nhận.

### 26.4. Tình huống D — backup restore tái xuất hiện dữ liệu

Sau khi phục hồi snapshot, record cá nhân đã xóa theo retention lại hiện ra. Hệ thống cần tạm cách ly nguồn restore và áp deletion/tombstone/label changes sau snapshot trước khi mở phục vụ, rồi kiểm tra các index/cache downstream.

### 26.5. Tình huống E — lỗi timezone khiến job xóa sớm

Policy định nghĩa giữ đến hết ngày theo một timezone nghiệp vụ, nhưng code tính hạn bằng ngày UTC hoặc cộng một số giờ cố định. Cần định nghĩa calendar semantics, kiểm thử DST/leap day/end-of-month, dùng clock tin cậy và so sánh đúng `Instant`. Khi đã xóa nhầm cần ứng phó/đánh giá khôi phục theo nghĩa vụ, không tự restore toàn bộ snapshot không kiểm tra.

### 26.6. Tình huống F — bên nhận chưa xác nhận xóa

Nội bộ đã xóa file export, nhưng đối tác chưa phản hồi yêu cầu xử lý hết hạn. Không báo `ALL_DESTINATIONS_VERIFIED`. Đánh dấu `RECIPIENT_FOLLOW_UP_PENDING`, ghi request/response và phạm vi, escalation theo hợp đồng; không tự tuyên bố dữ liệu bên ngoài biến mất.

### 26.7. Tình huống G — retention quá dài bị phát hiện qua minimization review

Đội phân tích dùng full raw interaction logs trong nhiều năm dù chỉ cần xu hướng số lượt xem theo tháng. Cần đánh giá:

- Có thể giảm thu thập raw field ở nguồn không?
- Có thể chuyển sang aggregate theo mục đích không?
- Có còn dữ liệu cá nhân trong batch/warehouse/backup?
- Có yêu cầu phân tích hoặc phát hiện an ninh khác cần raw data riêng không?
- Policy, người nhận và lịch xóa nào phải thay đổi?

Việc cắt giảm dữ liệu **đã có** và **ngăn tạo dữ liệu thừa mới** nên được phối hợp, không chỉ chạy purge một lần.

## 27. Những nhầm lẫn phổ biến

| Nhầm lẫn | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Đã có expires_at thì không cần review.” | Trigger/version/hold/bản sao có thể thay đổi | Có policy evaluator, review exceptions và verification |
| “Link hết hạn là file đã xóa.” | Link là quyền, object và bản tải vẫn có thể còn | Quản trị link/object/copies riêng |
| “Xóa ở DB là xóa hết.” | Cache/index/backup/exports vẫn tồn tại | Data lineage và disposition per destination |
| “Backup bất biến nên retention không áp dụng.” | Backup vẫn cần lifecycle và restore controls | Chính sách retention của backup và reconcile |
| “Có hold thì mọi dữ liệu được giữ vô thời hạn.” | Hold có scope, thẩm quyền và review | Bảo toàn phần cần, giới hạn quyền, xem lại |
| “Tới hạn thì mọi record đều DELETE.” | Có obligation/hold/need khác | Quyết định theo policy và actor có quyền |
| “Giữ thêm vì có thể một ngày cần.” | Thiếu purpose có căn cứ | Yêu cầu review/approval phạm vi tối thiểu |
| “Chuyển sang archive là đã xóa.” | Archive vẫn là lưu dữ liệu | Purpose, quyền, hạn và verification riêng |
| “Soft-delete là hard-delete.” | Dữ liệu vẫn trong storage | Phân biệt trạng thái và bước purge |
| “Hash email thì có thể giữ mãi.” | Pseudonymous vẫn có thể liên kết | Đánh giá mục đích, rủi ro và retention |
| “Quality log cần toàn payload để chứng minh xóa.” | Tạo bản sao mới của dữ liệu nhạy cảm | Audit bằng references/counts và policy version |
| “Thành công HTTP 200 là hoàn tất.” | Có thể chỉ gửi job hoặc thay một index | Verification per destination |
| “Xóa dữ liệu audit cùng lúc với payload.” | Audit có thể có nghĩa vụ riêng | Tách stream và bảo vệ integrity |
| “Gia hạn policy bằng sửa thủ công ngày kết thúc.” | Mất lý do/authority và version | Workflow extension và review due |
| “Cron ngày nào cũng chạy thì không có overdue.” | Job có thể lỗi, skip hoặc partial | Monitor age/status và fail alerts |
| “Xóa test clone không quan trọng.” | Bản copy có thể là production PII | Kiểm kê và purge môi trường phi production |
| “Source delete tự propagate tới model/vector store.” | Lineage và connector có thể khác | Đánh giá dữ liệu dẫn xuất và điểm nhận |
| “Restore backup thành công là dữ liệu đúng.” | Có thể tái tạo bản đã xóa hoặc quyền cũ | Reconcile sau snapshot |
| “Không có log truy cập nghĩa là không có bản sao.” | Log không đầy đủ hoặc hệ ngoài kiểm soát | Ghi giới hạn xác minh, không khẳng định tuyệt đối |

## 28. Bài tập thực hành

Một nền tảng đào tạo có `learner_profiles`, `assessment_results`, `certificates`, `support_tickets`, `attachments`, `operational_logs`, `security_audit`, `completion_warehouse`, `search_index`, `backup_snapshots` và các bản `partner_exports`. Nhóm quản trị muốn tạo tính năng **Review hết hạn** thay vì chạy lệnh xóa theo tuổi dữ liệu.

### Yêu cầu

1. Phân biệt data expiry, access expiry, purpose expiry, review due và policy expiry bằng ví dụ.
2. Chọn trigger phù hợp cho attachment support, reset token, certificate PDF và báo cáo export.
3. Giải thích vì sao không dùng `created_at` cho mọi retention.
4. Định nghĩa data inventory/registry tối thiểu để tìm item đến hạn.
5. Thiết kế retention policy YAML có owner, purpose, trigger, action và destination.
6. Xác định khi nào cần owner review và khi nào có thể tự động expire theo policy có sẵn.
7. Tạo ma trận decision cho `NOT_DUE`, `BLOCKED_BY_HOLD`, `DISPOSE`, `MINIMIZE` và `REVIEW_REQUIRED`.
8. Phân biệt hold có scope hợp lệ với quyết định giữ “just in case”.
9. Nêu cách review khi hai retention obligations có thời hạn khác nhau trên cùng object.
10. Viết SQL lấy metadata candidate đến hạn mà không cần `SELECT *` nội dung hồ sơ.
11. Thiết kế concurrency kiểm tra hold vừa được tạo trước bước purge.
12. Giải thích ý nghĩa của optimistic version và vì sao nó không tự đồng bộ với vendor API.
13. Thiết kế idempotency key để retry xóa object mà không tạo audit trùng.
14. Đưa ra workflow xóa DB, object store, preview, search và cache theo trạng thái.
15. So sánh soft-delete, hard-delete, archive, redaction, aggregation và crypto-erase.
16. Nêu ba tình huống hash/tokenization chưa tạo dữ liệu vô danh.
17. Thiết kế kiểm tra backup restore không tái tạo dữ liệu đã xóa.
18. Lập kế hoạch giảm retention của debug logs nhưng giữ audit security đủ purpose.
19. Phân biệt hạn của signed URL với thời hạn lưu PDF chứng chỉ.
20. Nêu cách giám sát file export quá hạn ở bên phát và theo dõi nghĩa vụ bên nhận.
21. Thiết kế một audit event đóng review không ghi raw PII.
22. Xây test trước, bằng và sau `expires_at`, gồm timezone và ngày cuối tháng.
23. Viết test đối với hold đang hiệu lực, hold release, policy không rõ và job partial.
24. Xử lý khi data lake có bảng staging đã hết purpose, còn trong backup và test clone.
25. Đề xuất KPI thể hiện backlog overdue theo owner/destination/severity.
26. Nêu cách rà soát data lineage của một kết quả aggregate và một embedding.
27. Trình bày quy trình xử lý sự cố một bản ghi đã xóa xuất hiện lại sau restore.
28. Xác định loại dữ liệu cần owner review trước khi xóa vì có ảnh hưởng integrity/khả năng giải trình.
29. Xây kế hoạch thay đổi policy version v3→v4 và kiểm tra hiệu lực trên dữ liệu cũ.
30. Đưa ra tiêu chí kỹ thuật để đánh dấu `COMPLETED` mà không hứa mọi bản ngoài hệ thống đã biến mất.

### Đáp án định hướng

Giải pháp tốt phải:

- Chỉ ra **asset/field/record và purpose cụ thể**, không dùng một retention rule cho tất cả.
- Có trigger, rule version, ngày expiry và mốc review minh bạch.
- Kiểm tra nghĩa vụ/hold có thẩm quyền, phạm vi và hạn review.
- Xác định data copies theo lineage; **xóa nguồn không tự xóa bản sao**.
- Dùng quyết định có bằng chứng, job idempotent, retry và verification.
- Không dùng “xóa” như cách hợp thức hóa mất audit bắt buộc hoặc lưu dữ liệu quá hạn.
- Không tái thu dữ liệu đã xóa để làm đủ báo cáo hoặc tăng chất lượng.
- Tách quyền truy cập, retention của bản lưu và hạn link.
- Xác nhận xử lý ở điểm thuộc quyền kiểm soát và ghi rõ giới hạn bên ngoài.

### Checklist triển khai Review hết hạn

- [ ] Đã xác định business purpose và owner cho mỗi nhóm dữ liệu.
- [ ] Có inventory/source/lineage của dữ liệu gốc, dẫn xuất và bản sao.
- [ ] Có classification/category và chính sách rõ cho secret, PII, audit, exports.
- [ ] Phân biệt thời hạn lưu, thời hạn link, thời hạn công bố, hạn review và nghĩa vụ bảo toàn.
- [ ] Có trigger đáng tin và quy tắc tính calendar/timezone cụ thể.
- [ ] Có policy_ref/version và điều kiện áp dụng khi chính sách thay đổi.
- [ ] Không dùng `created_at` hoặc `last_accessed_at` làm trigger chung thiếu căn cứ.
- [ ] Có rule cho unknown trigger, owner và policy: review thay vì đoán.
- [ ] Có decision workflow theo action, purpose, authorization và hold.
- [ ] Hold có scope, authority, trạng thái, audit và ngày review.
- [ ] Không gia hạn dữ liệu vô hạn vì “để phòng khi”.
- [ ] Đánh giá khả năng giữ chỉ subset tối thiểu khi còn nghĩa vụ.
- [ ] Phân biệt source data và data products/aggregate theo khả năng suy luận.
- [ ] Kiểm kê DB, replicas, object versions, cache, CDN, search, logs, queue, DLQ.
- [ ] Kiểm kê partner exports, signed links và bên nhận có nghĩa vụ xử lý.
- [ ] Có kế hoạch retention/restore cho backup và snapshot bất biến.
- [ ] Có kế hoạch dọn staging, notebook, dev/test clone, CI artifacts.
- [ ] Có đánh giá prompt/chunks/embeddings/feature store khi là dữ liệu dẫn xuất.
- [ ] Dùng metadata-only candidate scan; không tải full PII vào review service.
- [ ] Có chống race giữa quyết định purge và hold hoặc policy change.
- [ ] Job disposition dùng idempotency, retry, backoff, trạng thái per destination.
- [ ] Không coi soft-delete, hide UI, link expired hoặc archive là hard-delete.
- [ ] Có bước verification đúng semantics storage/versioning.
- [ ] Chưa xác minh hết thì ghi `PARTIAL` hoặc `FOLLOW_UP_REQUIRED`, không báo completed.
- [ ] Audit ghi actor/decision/policy/version/action/time, không raw payload/credential.
- [ ] Có KPI overdue, hold review due, policy conflicts, partial jobs và vendor pending.
- [ ] Có test với clock cố định, cuối tháng, policy changes và synthetic data.
- [ ] Có test replay/restore để không tái tạo dữ liệu đã hết hạn/xóa hợp lệ.
- [ ] Có review trigger khi purpose, nhãn, schema, kênh chia sẻ hoặc nơi nhận thay đổi.
- [ ] Có quy trình xử lý incident khi public exposure, secret hoặc deletion bị bỏ sót.

## 29. Ghi nhớ

**Review hết hạn là quá trình ra quyết định và xác minh trạng thái vòng đời dữ liệu, không phải chạy cron `DELETE` dựa trên một ngày duy nhất.** “Đúng hạn” chỉ có ý nghĩa khi biết **đúng mục đích, trigger, chính sách, owner, nghĩa vụ, phạm vi và nơi dữ liệu đã đi**. Một record cần xóa có thể tồn tại ở nhiều bản sao; một record đang chịu preservation hold có thể cần giữ nhưng vẫn phải bị hạn chế quyền và rà soát định kỳ.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **kiểm kê và phân loại → xác định purpose và retention schedule → tính hạn từ trigger tin cậy → đối chiếu legal/other hold → quyết định giữ phần tối thiểu hay disposition → thực thi idempotent theo lineage/destination → xác minh nguồn, cache, index, backup và bên nhận trong phạm vi có thể → lưu bằng chứng, xử lý overdue và review khi thay đổi**.

Thành công không được đo chỉ bằng số record đã xóa, mà bằng **giảm dữ liệu không còn cần thiết mà không xóa sai nghĩa vụ, không làm mất tính toàn vẹn, không tạo bản sao mới trong log và không tái phát lộ dữ liệu qua restore hoặc sharing link**.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework về privacy engineering, purpose limitation và data minimization; NIST SP 800-53 về kiểm soát truy cập, audit, data lifecycle và bảo vệ thông tin; OWASP Logging Cheat Sheet, Authorization Cheat Sheet và các hướng dẫn quản lý dữ liệu bí mật; các khái niệm records retention, disposal verification, legal/preservation hold; tài liệu chính thức của Spring Boot/Spring Scheduling, DBMS, message broker và dịch vụ object storage/backup đang dùng. Những số liệu, ngày giờ, JSON/YAML, SQL, Java và sơ đồ trong bài **chỉ phục vụ học tập**, không thay thế retention schedule, tư vấn pháp lý, policy/contract hoặc kiểm chứng công nghệ thực tế.
