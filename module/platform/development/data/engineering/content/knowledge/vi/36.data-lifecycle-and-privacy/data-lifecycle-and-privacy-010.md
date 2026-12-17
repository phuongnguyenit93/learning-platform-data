# Kiểm thử quy trình lưu giữ, xóa và ngừng sử dụng dataset

Trong Data Engineering, một dataset có thể không còn xuất hiện trên dashboard nhưng dữ liệu của nó vẫn tồn tại ở bảng raw, snapshot lakehouse, file Parquet cũ, vùng staging, cache BI, topic sự kiện hoặc bản sao lưu. Ngược lại, xóa nhầm một bảng còn được pipeline sử dụng có thể làm gián đoạn báo cáo, backfill và quy trình vận hành.

Vì vậy, **vòng đời dữ liệu và quyền riêng tư** cần được kiểm chứng bằng **kiểm thử có bằng chứng**, từ việc xác định thời hạn lưu giữ, thực hiện xóa đúng phạm vi, đến ngừng sử dụng một dataset an toàn. Mục tiêu không chỉ là chạy thành công lệnh xóa, mà là trả lời được: *dữ liệu nào phải giữ, dữ liệu nào phải xóa, còn tồn tại ở đâu, ai được tiếp cận và có thể xuất hiện lại hay không?*

Bài học thuộc chương **Vòng đời và riêng tư** của module **DATA_ENGINEERING**. Các ví dụ sử dụng data warehouse/lakehouse, pipeline theo lô và streaming, Spark, dbt, metadata/lineage và thực hành DataOps. Các mốc thời gian, ngưỡng và chính sách trong bài là **giả định để học kỹ thuật**, không phải mặc định pháp lý cho mọi tổ chức.

## 1. Mục tiêu học tập và phạm vi kiểm thử

Sau bài này, bạn có thể:

1. Phân biệt chính sách lưu giữ, xóa logic, xóa vật lý, ngừng cung cấp và ngừng sử dụng dataset.
2. Chuyển yêu cầu vòng đời thành **tiêu chí chấp nhận kiểm chứng được**, gồm ranh giới thời gian và ngoại lệ.
3. Thiết kế kiểm thử xuyên các bản sao, tầng xử lý, snapshot, backup, hệ thống tiêu thụ và dữ liệu đến muộn.
4. Kiểm tra tính **idempotent**, hành vi khi job thất bại, khả năng khôi phục và nguy cơ dữ liệu đã xóa xuất hiện lại.
5. Lập kế hoạch ngừng sử dụng dataset dựa trên lineage, dependency, ownership, bằng chứng và quy trình phê duyệt.

| Khái niệm | Ý nghĩa | Điều cần kiểm thử |
| --- | --- | --- |
| **Retention** (lưu giữ) | Giữ dữ liệu trong khoảng thời gian xác định theo mục đích/chính sách. | Dữ liệu chưa hết hạn không bị xóa; dữ liệu hết hạn được xử lý đúng hạn. |
| **Expiration** (hết hạn) | Một bản ghi/phiên bản đạt điều kiện ngừng lưu giữ theo chính sách. | Cách tính từ mốc thời gian, múi giờ, điều kiện biên và ngoại lệ. |
| **Logical deletion** (xóa logic) | Đánh dấu xóa, ẩn khỏi truy vấn, hoặc loại bỏ bản ghi khỏi bảng hiện hành. | Reader không còn thấy dữ liệu trong phạm vi phải xóa. |
| **Physical deletion** (xóa vật lý) | Loại byte dữ liệu khỏi vùng lưu trữ/phiên bản áp dụng sau khi vượt ràng buộc an toàn. | File, phiên bản, cache và các bản sao thuộc phạm vi đã được xử lý, hoặc có lý do lưu giữ hợp lệ. |
| **Data-subject deletion** (xóa theo chủ thể) | Xử lý yêu cầu liên quan tới dữ liệu gắn với một người/chủ thể. | Tìm đủ các bản sao/định danh và theo dõi việc xóa qua lineage. |
| **Dataset decommission** (ngừng sử dụng dataset) | Ngừng công bố, ghi/đọc hoặc hỗ trợ dataset theo quy trình có kiểm soát. | Không còn consumer và job phụ thuộc chưa được chuyển đổi; quyền, lịch chạy, đường truy cập và metadata được xử lý đúng. |
| **Legal hold / preservation hold** | Ngoại lệ cần giữ dữ liệu để đáp ứng một nghĩa vụ hoặc vụ việc được phê duyệt. | Dữ liệu trong phạm vi hold không bị hủy trái quy trình, được hạn chế truy cập và có quyết định giải phóng hold. |

**Xóa bảng khỏi catalog không chứng minh đã xóa dữ liệu vật lý.** Ngược lại, việc giữ một bản backup cần thiết không có nghĩa được tiếp tục phục vụ dữ liệu đã hết hạn cho mọi consumer. Mỗi loại dữ liệu/tầng lưu trữ cần có điều kiện và bằng chứng riêng.

## 2. Mô hình vòng đời dataset và các đường dữ liệu có thể còn tồn tại

Xét một ứng dụng gửi sự kiện sử dụng sản phẩm, được nạp vào vùng raw, biến đổi bằng Spark và dbt, sau đó cấp cho bảng tổng hợp báo cáo.

~~~mermaid
flowchart LR
    A["Ứng dụng / event stream"] --> B(["Ingest / CDC"])
    B --> C["lake.raw_events"]
    C --> D(["Spark: chuẩn hóa"])
    D --> E["lake.stg_events"]
    E --> F(["dbt: tổng hợp"])
    F --> G["mart.event_counts"]
    G --> H["Dashboard / API"]

    C -. "Snapshot, version" .-> I["Time travel / file cũ"]
    E -. "Copy" .-> J["Dev / staging / exports"]
    G -. "Cache" .-> K["BI extract / cache"]
    C -. "Backup" .-> L["Backup / archive"]
    M["Metadata + policy + lineage"] -. "Theo dõi phạm vi" .-> C
    M -. "Theo dõi phạm vi" .-> E
    M -. "Theo dõi phạm vi" .-> G
~~~

Đối với một yêu cầu xóa, đừng chỉ đi ngược từ dashboard tới bảng nguồn. Cần xác định **mọi nơi có thể giữ byte dữ liệu, định danh liên kết hoặc bản sao còn khả năng truy vấn**. Lineage mô tả đường đi đã biết, nhưng không luôn phát hiện được file export thủ công, notebook output hay cache. Vì vậy, phải bổ sung kiểm kê tài sản, chính sách lưu trữ và log thực thi.

### 2.1. Danh sách bề mặt cần kiểm thử

| Vị trí | Rủi ro nếu chỉ xóa một bảng | Cách kiểm chứng |
| --- | --- | --- |
| Nguồn vận hành / CDC / topic | Dữ liệu cũ được phát lại từ offset hoặc cơ chế retry. | Xác nhận semantics delete/tombstone, retention của topic, checkpoint và replay. |
| Raw / Bronze | Bản ghi cá nhân còn ở dữ liệu nguồn trong lake. | So với policy, kiểm tra manifest xóa và truy vấn trực tiếp qua quyền kiểm toán. |
| Staging / Silver | Bản copy chuẩn hóa, bảng tạm, chỉ mục còn dữ liệu. | Truy vấn các bảng phụ thuộc, file tạm và artifact đã đăng ký. |
| Mart / Gold / BI | Số liệu hoặc bản chi tiết vẫn hiển thị qua view, cache, materialized view. | Refresh/invalidate và truy vấn từ đường consumer, kiểm tra bản extract. |
| Lakehouse snapshots | DELETE hiện hành không loại mọi file/version cũ ngay. | Kiểm tra lịch sử phiên bản, cơ chế time travel và cleanup an toàn. |
| Object storage | File cũ, versioned object hoặc bản sao giữa các bucket còn tồn tại. | Kiểm kê object/version/prefix có trong phạm vi và trạng thái lifecycle. |
| Backup / disaster recovery | Khôi phục backup có thể đưa dữ liệu đã xóa trở lại. | Chính sách hết hạn backup, nhật ký tombstone và thử restore có kiểm soát. |
| Dev / test / notebooks | Bản copy dùng phân tích và thử nghiệm không đi theo pipeline chính. | Asset inventory, quy định dữ liệu tổng hợp/ẩn danh và rà soát bản sao. |
| Catalog / lineage / logs | Metadata, sample rows hoặc log chứa định danh vẫn còn. | Kiểm tra nội dung nhạy cảm, quyền đọc và chính sách retention metadata. |

Không phải tất cả các tầng phải có cùng thời hạn lưu giữ: dữ liệu raw, tập hợp thống kê không còn nhận diện chủ thể, audit log và backup có thể có mục đích khác nhau. Sự khác biệt phải được **phân loại và phê duyệt rõ**, không được suy rằng dữ liệu phát sinh ở tầng mart tự động được miễn yêu cầu riêng tư.

## 3. Biến chính sách lưu giữ thành điều kiện máy có thể kiểm tra

Một điều khoản như “xóa dữ liệu cũ sau một thời gian hợp lý” không thể kiểm thử. Trước khi viết code, cần xác định:

1. **Phạm vi:** dataset ID, môi trường, phân vùng, loại dữ liệu, chủ thể và những bản sao liên quan.
2. **Mốc bắt đầu (retention basis):** thời điểm phát sinh sự kiện, thu thập, hoàn tất giao dịch hay kết thúc quan hệ; chọn theo quy định thực tế, không chọn tùy tiện.
3. **Thời hạn và đơn vị:** giờ/ngày/tháng, cách tính lịch hay thời lượng, múi giờ chuẩn, ranh giới bằng/nhỏ hơn.
4. **Mục đích và ngoại lệ:** legal hold, dữ liệu phải giữ cho kiểm toán, dữ liệu không thuộc phạm vi, thời gian lưu backup.
5. **Kết quả kỳ vọng:** ẩn khỏi reader từ khi nào, xóa khỏi bảng hiện hành lúc nào, cleanup phiên bản/file lúc nào.
6. **Chủ sở hữu và bằng chứng:** ai phê duyệt, job nào thực thi, SLO nào đo, log nào chứng minh.

### 3.1. Ví dụ chính sách giả định cho bảng sự kiện

Để có bài kiểm thử xác định, giả sử:

- Tài sản: **prod.lake.raw_events** với các cột **event_id**, **subject_id**, **event_at**, **ingested_at**, **payload**; thời gian đều ở **UTC**.
- Chính sách thử nghiệm: giữ bản ghi **30 × 24 giờ** kể từ **event_at**. Khi thời điểm đánh giá **T ≥ event_at + 30 ngày**, bản ghi đủ điều kiện xóa nếu không có ngoại lệ đã phê duyệt.
- Dữ liệu đang có **active legal hold** được giữ ở vùng hạn chế truy cập, không được xem là “xóa hoàn tất”.
- Sau khi đủ điều kiện, dữ liệu phải không còn nhìn thấy ở đường truy vấn sản xuất thuộc phạm vi trong **2 giờ**. Việc cleanup bản snapshot, object, replica và backup có **thời hạn riêng do tổ chức phê duyệt**, cần được theo dõi đến lúc hoàn thành.
- Bảng **prod.lake.stg_events** vẫn chứa bản ghi chi tiết theo sự kiện nên phải được xử lý tương ứng; **mart.event_counts** cần đánh giá mức độ nhận diện/khả năng tái nhận diện trước khi quyết định giữ hay tái tính.

Các giá trị trên **chỉ là giả định kỹ thuật của bài tập**. Khi triển khai thật phải kiểm tra yêu cầu pháp lý, hợp đồng, nhu cầu nghiệp vụ và mức cam kết được phê duyệt; thời hạn xóa logic không thể thay thế lời hứa xóa vật lý.

Ví dụ metadata ở định dạng YAML tùy biến, **không phải cấu hình thực thi trực tiếp** của Spark, dbt hay một công cụ cụ thể:

~~~yaml
policy_id: app-events-retention-v1
asset: prod.lake.raw_events
owner_team: event-data
classification: personal_data
retention:
  basis_field: event_at
  duration_hours: 720      # 30 x 24 giờ
  timezone: UTC
  expires_when: "evaluation_time >= event_at + duration"
exceptions:
  legal_hold_source: governance.active_holds
  hold_requires_approval: true
  restrict_held_data_access: true
visibility_slo:
  max_hours_after_eligibility: 2
physical_cleanup:
  snapshot_and_backup_deadline: "Theo lịch được phê duyệt riêng"
verification:
  require_downstream_check: true
  require_replay_check: true
  retain_audit_evidence: true
~~~

**Phân biệt ba đồng hồ:** **event_at** là mốc chính sách; **ingested_at** cho biết dữ liệu vào hệ thống lúc nào; **deleted_at** hoặc thời điểm đóng yêu cầu cho biết thao tác xử lý lúc nào. Nếu dữ liệu tới muộn, việc dùng nhầm **ingested_at** có thể làm kéo dài lưu giữ ngoài chính sách.

### 3.2. Test điều kiện biên và ngoại lệ

Đặt **T = 2026-12-16T00:00:00Z**. Với thời hạn đúng 30 × 24 giờ, ngưỡng là **2026-11-16T00:00:00Z**.

| event_id | event_at (UTC) | ingested_at (UTC) | Hold đang hiệu lực? | Hành động kỳ vọng tại T |
| --- | --- | --- | --- | --- |
| E01 | 2026-11-15 23:59:59 | 2026-11-15 23:59:59 | Không | **DELETE**: quá 30 ngày. |
| E02 | 2026-11-16 00:00:00 | 2026-11-16 00:00:00 | Không | **DELETE**: vừa chạm hạn. |
| E03 | 2026-11-16 00:00:01 | 2026-11-16 00:00:01 | Không | **KEEP**: chưa đủ 30 ngày. |
| E04 | 2026-11-10 12:00:00 | 2026-11-10 12:00:01 | Có | **HOLD**: không xóa, hạn chế truy cập và đánh dấu ngoại lệ. |
| E05 | 2026-12-10 12:00:00 | 2026-12-10 12:00:01 | Không | **KEEP**. |
| E06 | 2026-11-15 10:00:00 | 2026-12-10 09:00:00 | Không | **DELETE**: đến muộn nhưng hết hạn theo event_at. |

Đầu ra mong đợi của bước **chọn ứng viên**: **E01, E02, E06**; tập giữ bình thường: **E03, E05**; tập ngoại lệ **HOLD: E04**. Các nhóm tách biệt, không được ghi E04 là “đã xóa”.

Với dữ liệu thực tế, cần thêm test cho **event_at NULL**, timestamp sai định dạng, sự kiện nằm trong tương lai, daylight saving time nếu mốc tính theo giờ địa phương, đồng hồ hệ thống sai và dữ liệu nhiều múi giờ. Không âm thầm coi bản ghi thiếu mốc thời gian là “được giữ mãi” hoặc “xóa ngay”: phải đưa vào hàng đợi xử lý ngoại lệ theo chính sách được duyệt.

## 4. Thiết kế pipeline xóa có khả năng kiểm chứng

Quy trình xóa nên tách **xác định phạm vi**, **thực thi**, **xác minh** và **dọn dẹp vật lý** để tránh mất bằng chứng hoặc xóa nhầm.

~~~mermaid
flowchart TD
    A["Policy + owner + danh sách tài sản"] --> B["Inventory và lineage"]
    B --> C["Tính tập bản ghi đủ điều kiện; xét hold/ngoại lệ"]
    C --> D["Dry-run: đếm, đối chiếu, phê duyệt nếu cần"]
    D --> E["Ghi manifest và run ID"]
    E --> F["Xóa/ẩn khỏi bảng hiện hành và đường consumer"]
    F --> G["Kiểm tra truy vấn, bản sao và downstream"]
    G --> H["Cleanup snapshot, object, backup theo lịch an toàn"]
    H --> I["Xác minh vật lý / ngoại lệ, lưu bằng chứng"]
    G --> J{"Có lỗi hoặc dữ liệu xuất hiện lại?"}
    J -- "Có" --> K["Chặn công bố, xử lý và chạy kiểm chứng lại"]
    K --> C
~~~

### 4.1. Dry-run và manifest

**Dry-run** phải trả lời được những câu hỏi trước khi sửa dữ liệu:

- Đợt này có bao nhiêu bản ghi/tệp/partition đủ điều kiện? Các bản ghi nào được giữ vì ngoại lệ?
- Danh sách đối tượng đã tính có đúng asset, môi trường, policy version và khoảng thời gian?
- Có dữ liệu đến muộn, phần dữ liệu chưa có **event_at**, hoặc partition chưa đóng?
- Những job, dashboard, API và bản sao nào sẽ bị tác động?
- Kích thước thay đổi có nằm trong phạm vi dự kiến? Nếu cao bất thường, có dừng và yêu cầu xem xét không?

Manifest nên có **policy_id/policy_version, deletion_run_id, thời gian đánh giá UTC, asset ID, phạm vi, số bản ghi/partition, ngoại lệ, checksum/dấu vết đầu vào** và kết quả phê duyệt. Khi dữ liệu nhạy cảm, không lưu toàn bộ giá trị cá nhân trong log; dùng ID hoặc tham chiếu kiểm soát quyền, có chính sách lưu metadata riêng.

### 4.2. SQL minh họa chọn đối tượng hết hạn

Ví dụ sau chỉ **đọc và phân loại**, không tự xóa dữ liệu. Giả sử đã chuẩn hóa bảng **governance.active_holds(event_id, is_active)** và dữ liệu **sample.raw_events**. Thời điểm đánh giá được cố định phục vụ test; trong production phải truyền dưới dạng tham số đã chuẩn hóa UTC.

~~~sql
-- SQL minh họa, cần điều chỉnh TIMESTAMP/timezone theo engine.
-- T = 2026-12-16 00:00:00 UTC, cutoff = T - 30 ngày.
SELECT
    e.event_id,
    e.event_at,
    e.ingested_at,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM governance.active_holds h
            WHERE h.event_id = e.event_id
              AND h.is_active = TRUE
        ) THEN 'HOLD'
        WHEN e.event_at IS NULL THEN 'QUARANTINE'
        WHEN e.event_at <= TIMESTAMP '2026-11-16 00:00:00'
            THEN 'DELETE'
        ELSE 'KEEP'
    END AS planned_action
FROM sample.raw_events e;
~~~

**Lưu ý quan trọng:** một số SQL engine diễn giải **TIMESTAMP không kèm timezone** theo timezone của session; phải thiết lập timezone hoặc dùng kiểu UTC thích hợp. Với dữ liệu lớn, việc thực thi có thể cần lọc partition hoặc tạo **worklist có khóa/version** để vừa hiệu quả vừa tránh chạy trên snapshot thay đổi giữa lúc xét và lúc xóa.

### 4.3. Nguyên tắc khi thực thi

1. **Đúng đối tượng:** dùng định danh và snapshot/version đã kiểm tra; không xóa bằng điều kiện rộng hơn phạm vi.
2. **Idempotent:** chạy lại với cùng manifest không xóa thêm dữ liệu khác, không phát sự kiện sai lệch hoặc báo thành công giả.
3. **Có điểm dừng:** khi đầu vào không đầy đủ, phát hiện hold, điều kiện quyền sai hoặc số lượng lệch đáng kể, dừng và ghi lỗi.
4. **Có kiểm tra sau ghi:** so tập phải xóa và tập còn có thể đọc; thống kê số bản ghi, phiên bản bảng, job run và thời điểm.
5. **Đồng bộ downstream:** phát delete/tombstone hoặc tái tính model theo ngữ nghĩa; không chỉ xóa raw rồi bỏ qua bảng silver/mart.
6. **Phân biệt phạm vi xóa:** việc xóa khỏi dữ liệu đang phục vụ có thể hoàn tất trước khi vật lý cleanup hoặc backup hết vòng đời, nhưng trạng thái còn tồn tại phải được ghi công khai trong hồ sơ xử lý.

## 5. Kiểm thử ba lớp: chọn đúng, xóa đúng, không xuất hiện lại

Mỗi chính sách cần ít nhất ba nhóm phép thử. Nếu chỉ có kiểm thử “DELETE chạy không lỗi” thì chưa đủ chứng minh tuân thủ vòng đời.

### 5.1. Unit test đối với logic tính hạn và chọn ứng viên

Sử dụng dữ liệu tổng hợp nhỏ từ mục 3.2:

| Test ID | Đầu vào/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| RET-01 | event_at trước ngưỡng 1 giây, không hold | Chọn xóa E01. |
| RET-02 | event_at bằng ngưỡng, không hold | Chọn xóa E02 (điều kiện **≤**). |
| RET-03 | event_at sau ngưỡng 1 giây | Không chọn E03. |
| RET-04 | event_at đã hết hạn nhưng có hold | Không chọn xóa E04; ghi ngoại lệ HOLD. |
| RET-05 | event_at mới hơn ngưỡng | Giữ E05. |
| RET-06 | event_at cũ, ingested_at mới | Chọn xóa E06 theo **event_at**. |
| RET-07 | event_at thiếu/sai định dạng | QUARANTINE và cảnh báo, không tự suy thời hạn. |

Test phải **khóa đồng hồ (fixed clock)** hoặc truyền T; tránh dùng trực tiếp **NOW()** trong test khiến cùng một bộ dữ liệu lúc pass lúc fail. Đối với chính sách ngày lịch thay vì **30 × 24 giờ**, cần test riêng vì cách tính có thể khác.

### 5.2. Integration test tại các bảng và hệ thống tiêu thụ

Chạy thử trên môi trường cách ly có dataset mô phỏng và quyền đủ để kiểm tra. Kiểm tra:

- Trước chạy, các ID E01–E06 hiện diện đúng ở raw/staging và bản dữ liệu thử.
- Sau chạy, E01/E02/E06 **không còn được phục vụ** qua đường truy vấn thuộc phạm vi.
- E03/E05 vẫn truy vấn được; E04 chỉ tồn tại trong vùng giữ có kiểm soát phù hợp chính sách.
- Bảng silver, index, materialized view, BI extract hoặc mart có dữ liệu ở mức chi tiết không còn chứa bản ghi bị xóa.
- Job thử chạy lại với cùng manifest không làm đổi tập KEEP/HOLD; version và audit trail vẫn nhất quán.
- Một consumer không còn thấy dữ liệu đã xóa ngay cả khi dùng **view**, query cache hoặc API, trong phạm vi thời hạn đã cam kết.

Nếu mart chỉ chứa thống kê tổng hợp, quyết định xóa hay giữ phải dựa trên **nguy cơ nhận diện, mục đích lưu giữ và chính sách cụ thể**. Không mặc nhiên xem mọi phép tổng hợp là dữ liệu vô danh hoặc mọi số đếm đều phải xóa.

### 5.3. End-to-end và hồi quy sau replay/restore

Chạy kịch bản xuyên từ nguồn đến bảng đích:

1. Nạp dữ liệu tổng hợp, chạy pipeline, chụp snapshot và tạo một bản export thử.
2. Thực hiện yêu cầu xóa theo policy, chạy xác minh ở raw/silver/gold/cache theo khả năng truy cập.
3. **Replay** một batch/event cũ hoặc chạy lại backfill: dữ liệu bị xóa **không được tái xuất hiện** nếu không có căn cứ hợp lệ.
4. Thử **restore** bản backup trong môi trường cô lập: phục hồi phải áp dụng lại danh sách deletion/tombstone còn hiệu lực trước khi mở quyền truy vấn phục vụ.
5. Kiểm tra log, metadata, thời gian hoàn tất và trạng thái các bản snapshot/backup chưa được cleanup.

Một số nền tảng chỉ có thể đảm bảo dọn backup khi backup hết hạn theo chính sách. Khi đó hồ sơ phải phân biệt **“đã ẩn/xóa khỏi dữ liệu đang phục vụ”** với **“đã xóa vật lý khỏi mọi bản sao thuộc phạm vi”**. Không dùng một trạng thái DONE chung để che phần chưa thực hiện.

### 5.4. Ma trận kiểm thử lỗi

| Sự cố mô phỏng | Điều cần chứng minh |
| --- | --- |
| Job chết giữa lúc xóa raw và silver | Trạng thái PARTIAL/FAILED được ghi, consumer không nhận dữ liệu thiếu nhất quán, retry hoàn tất an toàn. |
| Manifest được phát lại hai lần | Idempotency: không mở rộng đối tượng xóa hoặc tái tạo dữ liệu cũ. |
| Một bảng downstream không truy cập được | Có báo lỗi, retry và cảnh báo; không đánh dấu toàn bộ lineage đã được xử lý. |
| File mới đến sau khi quét ứng viên | Phát hiện/đánh giá ở vòng tiếp theo theo policy; không bỏ sót lâu hơn SLO. |
| Legal hold được thêm hoặc gỡ khi job đang chạy | Có kiểm tra thời điểm thực thi, quy tắc xử lý race condition và audit trạng thái hold. |
| Lịch cleanup snapshot xung đột với reader lâu | Tuân thủ thời gian giữ snapshot tối thiểu của engine; không làm hỏng job đang chạy. |
| IAM của job xóa không đủ quyền | Job fail rõ ràng, không ghi nhận hoàn tất khi chỉ xóa được một phần. |

## 6. Điểm khác biệt giữa DELETE trong lakehouse, snapshot và xóa vật lý

Trong những hệ thống lưu trữ dạng bảng có snapshot/transaction log, **lệnh DELETE có thể chỉ làm dữ liệu biến mất khỏi phiên bản bảng hiện hành**, còn file vật lý và snapshot cũ vẫn tồn tại trong khoảng thời gian được hỗ trợ. Phải hiểu đúng công nghệ lưu trữ và thiết lập retention trước khi công bố rằng dữ liệu đã bị hủy.

| Công nghệ/cơ chế | Điều cần xác minh sau thao tác |
| --- | --- |
| Delta Lake / bảng có transaction log | DELETE ảnh hưởng đến phiên bản hiện hành; kiểm tra cơ chế file cleanup như VACUUM, retention an toàn, tính năng xóa có thể trì hoãn rewrite/physical purge và các snapshot còn đọc được. |
| Apache Iceberg | Xử lý bản ghi ở snapshot hiện hành; kiểm tra snapshot expiration, data/delete files, orphan-file cleanup và reference/branch/tag đang giữ snapshot. |
| Object storage có versioning | Xóa phiên bản hiện hành có thể tạo delete marker, các phiên bản cũ vẫn tồn tại; cần lifecycle hoặc xóa phiên bản theo chính sách. |
| Warehouse truyền thống | DML DELETE, time travel, fail-safe/backup hoặc bản replicate có thể có vòng đời riêng; dựa trên tài liệu và tính năng của hệ thống đang dùng. |
| Streaming/CDC | Tombstone, log retention, compaction và checkpoint có ngữ nghĩa khác nhau; phải kiểm tra cả consumer đang chạy và khả năng replay. |

**Không chạy cleanup cực ngắn một cách tùy tiện** chỉ để test “xóa sạch”: có thể phá vỡ time travel, stream checkpoint, reader đang chạy hoặc khả năng phục hồi. Kiểm thử an toàn nên dùng dữ liệu và môi trường cô lập, đồng thời phải xác minh giới hạn cleanup được sản phẩm và kiến trúc hỗ trợ.

Đối với yêu cầu xóa vì quyền riêng tư, còn có thể phải hạn chế khả năng truy cập snapshot cũ trước khi dọn vật lý. Cần mô tả chính xác **đường nào còn truy cập được**, ai được phép tiếp cận và khi nào hết hạn; chỉ ghi “đã chạy DELETE” là thiếu thông tin.

## 7. Kiểm thử quyền riêng tư khi xóa theo yêu cầu chủ thể dữ liệu

Xóa theo thời hạn lưu giữ và xóa theo **yêu cầu gắn với một chủ thể** là hai loại workflow khác nhau. Với yêu cầu theo chủ thể, phải liên kết nhiều định danh và tài sản mà vẫn giữ phạm vi chính xác.

### 7.1. Xây bộ định danh và phạm vi truy vết

Ví dụ minh họa: một người có **subject_id = S001** nhưng ID xuất hiện ở các bảng khác nhau thông qua **customer_id**, mã pseudonym, event owner hoặc khóa join. Một yêu cầu xử lý phải:

1. Xác thực yêu cầu và cơ sở xử lý theo quy trình được tổ chức phê duyệt.
2. Giải quyết các khóa có liên quan dựa trên bảng ánh xạ được kiểm soát quyền; không suy đoán hai người là một chỉ từ tên hiển thị.
3. Tra data inventory/lineage để tìm raw, staged, mart, stream, export, cache và bản sao trong phạm vi.
4. Phân loại **DELETE**, **ANONYMIZE** (nếu đáp ứng yêu cầu), **RESTRICT/HOLD** hoặc **NOT_APPLICABLE** theo chính sách.
5. Thực thi có run ID, kiểm tra từng tầng, giữ bằng chứng và ngoại lệ được phê duyệt.

Các bản ghi hash hoặc pseudonym vẫn có thể liên hệ lại chủ thể và vì vậy **không mặc định là dữ liệu vô danh**. Không coi thao tác thay tên bằng một mã khác là đáp ứng mọi yêu cầu xóa.

### 7.2. Kiểm thử tính đầy đủ của yêu cầu xóa

| Thử nghiệm | Kỳ vọng |
| --- | --- |
| Có nhiều ID cùng chỉ một chủ thể | Tìm đúng tất cả bản ghi trong phạm vi, không bỏ sót bản dùng pseudonym đã liên kết. |
| Có bản ghi trùng giữa raw và silver | Mỗi bản sao được xử lý/ghi bằng chứng, không chỉ xóa bản nguồn. |
| Có người khác dùng chung một thuộc tính không phải ID duy nhất | Không xóa nhầm bản ghi của người khác. |
| Có legal hold hợp lệ | Phân tách mục phải giữ và mục được xóa, hạn chế truy cập, ghi ngoại lệ. |
| Có dữ liệu stream phát lại sau khi xóa | Chặn tái xuất hiện bằng tombstone/delete registry hoặc biện pháp tương đương đã kiểm chứng. |
| Có bản backup phục hồi dữ liệu cũ | Áp lại trạng thái xóa khi restore, trước khi mở môi trường phục hồi cho người dùng. |

Không đưa **subject_id**, token hoặc nội dung cá nhân thật vào log công khai, test fixtures hoặc pull request. Dùng dữ liệu tổng hợp và ID mô phỏng, lưu audit reference có phân quyền.

## 8. Kiểm thử quy trình ngừng sử dụng dataset (decommission)

**Decommission** khác với xóa một số bản ghi đã hết hạn. Nó là quy trình kết thúc **giao diện dữ liệu** gồm asset, job, consumer, quyền truy cập, tài liệu và các bản sao có liên quan.

Giả sử doanh nghiệp chuyển từ bảng cũ **prod.analytics.events_v1** sang **prod.analytics.events_v2**. Hai dashboard còn tham chiếu **events_v1**; một job Spark vẫn ghi vào bảng cũ mỗi đêm. Nếu DROP bảng ngay, người dùng bị gián đoạn. Nếu chỉ dừng dashboard, job có thể tiếp tục ghi và chiếm dung lượng.

### 8.1. Quy trình ngừng sử dụng có kiểm soát

~~~mermaid
flowchart TD
    A["Đề xuất decommission và xác định owner"] --> B["Inventory + lineage + quyền + lịch sử truy vấn"]
    B --> C["Liên hệ consumer; chốt kế hoạch migration"]
    C --> D["Chuyển dashboard/API/job sang dataset mới"]
    D --> E["Kiểm tra tương đương và chấp thuận"]
    E --> F["Ngừng writes, scheduler và publication cũ"]
    F --> G["Đặt deprecated/read-only hoặc chặn truy cập theo kế hoạch"]
    G --> H["Kiểm chứng không còn phụ thuộc"]
    H --> I["Thu hồi quyền, xử lý bản sao và retention"]
    I --> J["Cập nhật catalog, hợp đồng, runbook và audit"]
~~~

Nên dùng **giai đoạn deprecation** có thông báo trước, owner chấp thuận, thời hạn ngừng hỗ trợ, phương án dữ liệu thay thế và kế hoạch rollback phù hợp. Trong giai đoạn chuyển đổi, theo dõi **query logs và lineage** để tìm consumer bị bỏ sót. Không thể kết luận “không ai dùng” chỉ vì một tuần không có truy vấn: nhiều job chạy theo tháng, quý hoặc chỉ trong kỳ đối soát.

### 8.2. Tiêu chí chấp nhận để đóng decommission

| Hạng mục | Kiểm thử/bằng chứng cần có |
| --- | --- |
| **Consumer** | Danh sách owner/consumer đã được rà soát; mọi phụ thuộc còn hợp lệ đã được chuyển hoặc có ngoại lệ chính thức. |
| **Job và scheduler** | Không còn producer ghi vào asset cũ; không còn task tiêu thụ ẩn trong Spark/dbt/Airflow hoặc backfill. |
| **Chất lượng chuyển đổi** | Bản thay thế có schema, ngữ nghĩa, đối soát dữ liệu và mốc vận hành đạt yêu cầu. |
| **Quyền truy cập** | IAM/SQL GRANT, service account, API và share cũ được thu hồi theo kế hoạch; effective access được kiểm tra. |
| **Đường truy cập** | Query/API/dashboard cũ bị chặn hoặc trả thông báo ngừng hỗ trợ đúng chính sách; không âm thầm trả dữ liệu sai. |
| **Lưu giữ/backup** | Dữ liệu cũ được xử lý theo retention, legal hold và quy trình cleanup vật lý; trạng thái phần còn lại rõ ràng. |
| **Metadata** | Catalog đánh dấu retired/deprecated, chỉ rõ dataset thay thế, contact, thời điểm và thay đổi hợp đồng. |
| **Audit** | Quyết định, chứng cứ trước/sau, log ngừng job, kết quả test, thời hạn xóa và người xác nhận. |

Chú ý: **retire** một bảng không có nghĩa phải xóa ngay toàn bộ dữ liệu liên quan nếu có nghĩa vụ lưu giữ còn hiệu lực. Ngược lại, nghĩa vụ giữ dữ liệu không đồng nghĩa phải tiếp tục công bố dataset cho mọi consumer. Nên có trạng thái **RETIRED_ACCESS_RESTRICTED**, **PURGE_PENDING**, **PURGED_VERIFIED** hoặc trạng thái tương đương để phân biệt.

### 8.3. Kiểm thử âm tính và đối chiếu đường thay thế

Không chỉ kiểm tra **events_v2** hoạt động. Hãy kiểm tra cả:

- Sau ngày ngừng hỗ trợ, **không còn job ghi thêm** vào **events_v1**.
- Tài khoản chỉ được quyền trên **events_v2** không thể đọc **events_v1** theo đường cũ.
- Dashboard dùng bảng mới có kết quả tương đương theo **định nghĩa nghiệp vụ đã chốt**, không chỉ bằng số hàng.
- Các thông báo deprecated và liên kết dataset thay thế được hiển thị đúng ở catalog/tài liệu.
- Một job backfill bị quên không tự tạo lại **events_v1** sau khi bảng bị xóa; build/deploy cần có guard phù hợp.

Nếu vẫn có consumer chưa di trú, không đóng decommission là **hoàn thành**. Ghi rõ ngoại lệ, owner và hạn chuyển đổi rồi xử lý tiếp theo chính sách.

## 9. Thiết kế tự động hóa kiểm thử trong CI/CD và DataOps

Quy trình đủ tin cậy thường chạy ở nhiều thời điểm:

1. **Khi sửa policy/contract:** CI kiểm tra schema policy, quyền sửa, điều kiện biên, cách xử lý hold, drift giữa code và cấu hình.
2. **Trước khi chạy job:** kiểm tra dataset, môi trường, tập ứng viên, legal hold mới nhất, dry-run, ước lượng tác động.
3. **Sau khi xóa logic:** so tập phải xóa/tập còn được phục vụ, kiểm tra đủ tầng và đo thời gian so với SLO.
4. **Sau physical cleanup:** xác minh snapshot, file, object versions, replica và backup theo lịch; ghi rõ phần chưa đạt.
5. **Theo lịch vận hành:** quét dữ liệu quá hạn còn sót, yêu cầu xóa chưa hoàn tất, dataset đã retire nhưng còn truy vấn/ghi mới.
6. **Sau restore/backfill/deploy:** chạy regression chống tái xuất hiện dữ liệu và kiểm tra quyền truy cập.

### 9.1. Metadata cần ghi cho từng lần xử lý

~~~json
{
  "deletion_run_id": "retention-2026-12-16-001",
  "policy_id": "app-events-retention-v1",
  "policy_version": "1.0.0",
  "asset": "prod.lake.raw_events",
  "evaluation_time_utc": "2026-12-16T00:00:00Z",
  "cutoff_utc": "2026-11-16T00:00:00Z",
  "candidate_count": 3,
  "held_count": 1,
  "deleted_from_current_view_count": 3,
  "downstream_verified": true,
  "physical_cleanup_state": "PENDING_BY_POLICY",
  "quality_status": "LOGICAL_DELETE_VERIFIED",
  "evidence_ref": "audit/retention-2026-12-16-001"
}
~~~

Đây là **ví dụ giả định** tương ứng với tập dữ liệu ở mục 3.2; ba bản ghi đủ điều kiện là E01, E02 và E06. Trường **downstream_verified** chỉ được đặt **true** khi đã thực sự chạy phép kiểm tra trên các tầng thuộc phạm vi. Giá trị **PENDING_BY_POLICY** chứng minh đang chờ cleanup vật lý theo kế hoạch, **không** chứng minh đã xóa mọi byte.

### 9.2. Những chỉ số giám sát nên có

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Expired-record backlog** | Số bản ghi hết hạn mà chưa xử lý, trừ ngoại lệ hold hợp lệ. | Tách theo asset và độ trễ, không chỉ tổng. |
| **Deletion SLA compliance** | Số đối tượng xử lý khỏi đường phục vụ đúng hạn / tổng đối tượng đến hạn. | Phải xác định mốc eligible và hoàn thành. |
| **Propagation coverage** | Số tài sản downstream đã xác minh / tổng tài sản nằm trong phạm vi. | Không coi asset chưa kiểm tra là đã an toàn. |
| **Physical cleanup backlog** | Snapshot/object/backup chờ cleanup và thời hạn tương ứng. | Tách tồn đọng được phê duyệt và vi phạm. |
| **Resurrection incidents** | Số lần dữ liệu đã xóa xuất hiện lại do replay/restore/copy. | Mỗi lần cần root-cause và kiểm thử hồi quy. |
| **Decommission closure** | Tỷ lệ asset đã retire và đã đủ tiêu chí đóng. | Tách quyết định retire khỏi xóa vật lý. |

Ví dụ có **20 tài sản downstream** trong phạm vi xóa, mới xác minh **16 tài sản** thì **propagation coverage = 16 / 20 = 80%**. Không được đánh dấu “đã hoàn tất toàn bộ yêu cầu” khi bốn tài sản còn lại chưa có kết quả hoặc ngoại lệ được phê duyệt.

## 10. Bài thực hành: kiểm thử retention và decommission

### Bối cảnh

Nhóm Data Engineering vận hành **prod.lake.raw_events**, **prod.lake.stg_events** và **prod.mart.event_counts**. Quy tắc giữ dữ liệu raw chi tiết của bài tập là **30 × 24 giờ từ event_at (UTC)**; khi đến hạn thì thực hiện xóa logic khỏi đường phục vụ trong **2 giờ**, đồng thời theo dõi cleanup vật lý riêng. Có một bảng ngoại lệ **governance.active_holds**; bản ghi có hold được giữ hạn chế truy cập. Dữ liệu test là **giả lập**, không chứa thông tin cá nhân thật.

Đợt rà soát chạy tại **T = 2026-12-16T00:00:00Z**, với sáu bản ghi E01–E06 và thuộc tính như bảng ở mục 3.2. Một dự án khác đang định ngừng sử dụng **prod.analytics.events_v1** để chuyển sang **prod.analytics.events_v2**, nhưng catalog còn cho thấy hai dashboard và một job Spark hằng đêm phụ thuộc vào **events_v1**.

**Yêu cầu:**

1. Tính ngưỡng hết hạn; phân loại E01–E06 thành **DELETE**, **KEEP**, **HOLD**, và giải thích vì sao E06 được chọn dù ingested_at mới.
2. Viết danh sách ít nhất năm phép kiểm thử để chứng minh xóa đúng ở raw, staging và đường tiêu thụ, kể cả test chống tái xuất hiện.
3. Sau khi DELETE trên bảng lakehouse, một snapshot cũ vẫn chứa E01. Có được ghi **PURGED_VERIFIED** chưa? Cần làm và kiểm chứng gì thêm?
4. Nếu job xóa kết thúc giữa chừng, mới xóa raw nhưng chưa xử lý staging, trạng thái nào đúng? Khi chạy lại cần bảo đảm điều gì?
5. Với **events_v1**, nhóm có thể DROP bảng ngay không? Hãy đề xuất điều kiện đóng decommission và cách kiểm tra một job backfill không tạo lại bảng cũ.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Ngưỡng = **2026-11-16T00:00:00Z**. **DELETE: E01, E02, E06**; **KEEP: E03, E05**; **HOLD: E04**. E06 hết hạn theo **event_at** dù ingested_at là ngày 10/12. Ranh giới bằng ngưỡng được chọn xóa vì điều kiện **T ≥ event_at + 30 ngày**.

**Câu 2.** Ví dụ: (i) unit test điều kiện trước/bằng/sau hạn; (ii) test E04 không bị xóa và chỉ truy cập được đúng chính sách; (iii) kiểm tra E01/E02/E06 không còn trên raw hiện hành; (iv) kiểm tra staging, mart chi tiết, BI cache và API theo phạm vi; (v) E03/E05 không bị xóa nhầm; (vi) chạy retry cùng manifest để kiểm tra idempotency; (vii) replay/restore không làm dữ liệu bị xóa xuất hiện lại. Nếu mart là dữ liệu tổng hợp, trước tiên đánh giá chính sách áp dụng cho nó.

**Câu 3.** **Chưa**. DELETE có thể chỉ xóa khỏi phiên bản bảng hiện hành. Cần kiểm tra khả năng truy cập snapshot cũ, kế hoạch expire snapshot/vacuum/cleanup phù hợp công nghệ, object versions, replica và backup theo chính sách; ghi trạng thái pending và xác minh vật lý khi hoàn tất. Không phá retention an toàn của engine để xóa cưỡng bức.

**Câu 4.** **PARTIAL/FAILED**, kèm danh sách đã thực hiện, phần còn thiếu, run ID và cảnh báo; không ghi DONE. Khi retry phải dùng manifest/version có kiểm soát, idempotent, thực hiện nốt downstream, xác minh toàn bộ và tránh xóa các bản ghi vừa phát sinh ngoài phạm vi.

**Câu 5.** **Không**. Hai dashboard và một job Spark còn phụ thuộc. Cần thông báo, chuyển consumer, kiểm thử tương đương theo định nghĩa nghiệp vụ, dừng writer/scheduler, xác minh không còn đọc/ghi, thu hồi quyền, xử lý retention/snapshot, cập nhật catalog và audit. Bổ sung kiểm tra CI/deploy hoặc guard trong code/job để không tái tạo **events_v1** khi backfill, rồi chạy thử trong môi trường cách ly.

</details>

## 11. Checklist vận hành an toàn

Trước khi đóng một yêu cầu xóa hoặc ngừng sử dụng dataset, kiểm tra:

- [ ] Có **policy ID, owner, mục đích, retention basis, deadline và ngoại lệ** được phê duyệt.
- [ ] Dataset và các bản sao trong phạm vi được kiểm kê; lineage và người sở hữu downstream đã được đối chiếu.
- [ ] Test ranh giới thời gian, dữ liệu đến muộn, thiếu timestamp, legal hold và quyền truy cập được chạy.
- [ ] Có dry-run/manifest trước khi sửa dữ liệu; số lượng đối tượng nằm trong phạm vi được phép.
- [ ] Job xóa idempotent, phân biệt COMPLETED/PARTIAL/FAILED và không chấp nhận thành công giả.
- [ ] Không còn dữ liệu phải xóa trên các đường truy vấn hiện hành trong phạm vi, gồm cache/materialization.
- [ ] Snapshot, object, version, archive và backup đã được xử lý hoặc có hạn cleanup và ngoại lệ minh bạch.
- [ ] Replay, backfill và restore không làm dữ liệu đã xóa xuất hiện lại.
- [ ] Với decommission: owner và consumer đã chuyển đổi; writer, scheduler, API và quyền cũ đã được kiểm tra.
- [ ] Metadata/catalog, tài liệu, runbook, log, bằng chứng trước/sau và các ngoại lệ còn mở được cập nhật có phân quyền.

**Kết luận:** kiểm thử vòng đời dữ liệu phải chứng minh **giữ đúng những gì còn hợp lệ, xóa đúng những gì phải xóa và ngừng đúng những gì không còn được sử dụng**. Trong kiến trúc warehouse/lakehouse, chỉ một phép kiểm tra SQL không thể bao phủ snapshot, backup, stream, BI và workflow; cần kết hợp chính sách, lineage, DataOps, kiểm thử tự động và bằng chứng sau thực thi để tránh xóa nhầm, bỏ sót hoặc tái sinh dữ liệu đã hết vòng đời.
